"""Ingest the 10-Q filings: parse -> chunk (two strategies) -> embed -> Pinecone.

Strategy "fixed" (baseline): the whole filing as plain text, split every ~800
tokens with 100 overlap. Tables get cut wherever the token limit falls.

Strategy "semantic" (structure-aware + semantic):
  * text is grouped by the filing's own sections (Item / Note / sub-heading);
    long sections are split at meaning shifts with SemanticChunker;
  * every table is kept whole as one chunk (split by rows, header repeated,
    only if very large), with its caption/intro sentence attached;
  * every chunk starts with a context header: company, period, section.

Both strategies carry the same filing metadata (ticker, fiscal/calendar period),
so retrieval filters work identically and the comparison isolates chunking.

Usage:
    uv run python -m chip_10k_rag.ingest --strategy both
    uv run python -m chip_10k_rag.ingest --strategy semantic --dry-run
"""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path

import tiktoken
from langchain_text_splitters import RecursiveCharacterTextSplitter

from chip_10k_rag import config
from chip_10k_rag.parsing import Block, linearize, parse_filing, render_table

ENC = tiktoken.get_encoding("cl100k_base")
CHUNKS_DIR = config.PROJECT_ROOT / "data" / "chunks"
MANIFEST = config.PROJECT_ROOT / "data" / "manifest.json"

FIXED_SIZE, FIXED_OVERLAP = 800, 100
SEM_MAX = 1000          # max tokens for a text chunk before semantic splitting
SEM_MIN_FLUSH = 200     # don't cut at a sub-heading until the buffer has this many tokens
TABLE_MAX = 1200        # tables above this are split by rows (header repeated)

COMPANY_NAMES = {"NVDA": "NVIDIA", "AMD": "AMD", "INTC": "Intel"}


def ntok(s: str) -> int:
    return len(ENC.encode(s))


def load_manifest() -> list[dict]:
    return json.loads(MANIFEST.read_text())


def base_metadata(m: dict) -> dict:
    return {
        "ticker": m["ticker"],
        "company": COMPANY_NAMES.get(m["ticker"], m["company"]),
        "form_type": m["form_type"],
        "fiscal_year": m["fiscal_year"],
        "fiscal_quarter": m["fiscal_quarter"],
        "period_end": m["period_end"],
        "calendar_quarter": m["calendar_quarter"],
        "source_file": m["file"],
    }


def context_header(meta: dict, section: str, subsection: str) -> str:
    path = " > ".join(p for p in (section, subsection) if p)
    return (
        f"[{meta['company']} ({meta['ticker']}) {meta['form_type']} | fiscal {meta['fiscal_quarter']} "
        f"FY{meta['fiscal_year']}, quarter ended {meta['period_end']} (calendar {meta['calendar_quarter']})"
        + (f" | {path}" if path else "")
        + "]"
    )


# ---------------------------------------------------------------- strategy A
def chunk_fixed(blocks: list[Block], meta: dict) -> list[dict]:
    splitter = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
        encoding_name="cl100k_base", chunk_size=FIXED_SIZE, chunk_overlap=FIXED_OVERLAP
    )
    return [
        {"text": t, "metadata": {**meta, "chunk_type": "text", "section": "", "subsection": ""}}
        for t in splitter.split_text(linearize(blocks))
    ]


# ---------------------------------------------------------------- strategy B
def _semantic_splitter():
    from langchain_experimental.text_splitter import SemanticChunker

    return SemanticChunker(
        config.get_embeddings(),
        breakpoint_threshold_type="percentile",
        breakpoint_threshold_amount=90,
    )


_size_guard = RecursiveCharacterTextSplitter.from_tiktoken_encoder(
    encoding_name="cl100k_base", chunk_size=SEM_MAX, chunk_overlap=50
)


def _split_long_text(text: str, sem) -> list[str]:
    if ntok(text) <= SEM_MAX:
        return [text]
    pieces = sem.split_text(text) if sem else [text]
    out: list[str] = []
    for p in pieces:  # SemanticChunker has no max size: enforce one
        out.extend(_size_guard.split_text(p) if ntok(p) > SEM_MAX else [p])
    # merge tiny fragments into their neighbour
    merged: list[str] = []
    for p in out:
        if merged and (ntok(p) < 120 or ntok(merged[-1]) < 120) and ntok(merged[-1] + p) <= SEM_MAX:
            merged[-1] = merged[-1] + "\n\n" + p
        else:
            merged.append(p)
    return merged


def _row_labels(rows: list[list[str]]) -> str:
    """Natural-language line listing the table's row labels, so dense search and the
    reranker can tell what a mostly-numeric table is about."""
    labels = [r[0] for r in rows if len(r) > 1 and re.search(r"[A-Za-z]{3}", r[0])]
    return "Table rows: " + "; ".join(dict.fromkeys(labels[:25])) if labels else ""


def _split_table(rows: list[list[str]]) -> list[str]:
    full = render_table(rows)
    if ntok(full) <= TABLE_MAX:
        return [full]
    header = rows[:3]
    parts, cur = [], list(header)
    for r in rows[3:]:
        if ntok(render_table(cur + [r])) > TABLE_MAX and len(cur) > len(header):
            parts.append(render_table(cur))
            cur = list(header)
        cur.append(r)
    parts.append(render_table(cur))
    return parts


def chunk_semantic(blocks: list[Block], meta: dict, sem) -> list[dict]:
    chunks: list[dict] = []
    buf: list[str] = []
    buf_sec = ("", "")

    def emit(text: str, kind: str, sec: tuple[str, str]):
        content = "\n".join(l for l in text.splitlines() if not l.startswith("## "))
        if ntok(content) < 12:  # heading-only / cover-page fragments carry no answerable content
            return
        hdr = context_header(meta, *sec)
        chunks.append({
            "text": f"{hdr}\n{text}",
            "metadata": {**meta, "chunk_type": kind, "section": sec[0], "subsection": sec[1]},
        })

    def flush():
        nonlocal buf
        text = "\n\n".join(buf).strip()
        buf = []
        if text:
            for piece in _split_long_text(text, sem):
                emit(piece, "text", buf_sec)

    for b in blocks:
        if b.kind == "heading":
            if b.level == 1 or ntok("\n\n".join(buf)) >= SEM_MIN_FLUSH:
                flush()
            if not buf:
                buf_sec = (b.section, b.subsection)
            buf.append(f"## {b.text}")
        elif b.kind == "text":
            if not buf:
                buf_sec = (b.section, b.subsection)
            buf.append(b.text)
        else:  # table: kept whole, with its intro text as caption
            pending = "\n\n".join(buf).strip()
            if pending and ntok(pending) < 150:
                caption, buf = pending, []
            else:
                flush()
                caption = ""
            labels = _row_labels(b.rows)
            for part in _split_table(b.rows):
                pre = "\n".join(x for x in (caption, labels) if x)
                emit((pre + "\n" if pre else "") + part, "table", (b.section, b.subsection))
    flush()
    return chunks


# ---------------------------------------------------------------- pipeline
def build_chunks(strategy: str) -> list[dict]:
    sem = _semantic_splitter() if strategy == "semantic" else None
    all_chunks: list[dict] = []
    for m in load_manifest():
        blocks = parse_filing(config.RAW_DIR / m["file"])
        meta = base_metadata(m)
        chunks = chunk_fixed(blocks, meta) if strategy == "fixed" else chunk_semantic(blocks, meta, sem)
        stem = Path(m["file"]).stem
        for i, c in enumerate(chunks):
            c["id"] = f"{strategy}:{stem}:{i:04d}"
            c["metadata"].update({"strategy": strategy, "chunk_index": i, "tokens": ntok(c["text"])})
        print(f"  {m['ticker']:5} FY{m['fiscal_year']} {m['fiscal_quarter']}: {len(chunks):4} chunks")
        all_chunks.extend(chunks)
    return all_chunks


def upsert(chunks: list[dict], namespace: str):
    from langchain_pinecone import PineconeVectorStore
    from pinecone import Pinecone

    pc = Pinecone(api_key=config.require("PINECONE_API_KEY"))
    index = pc.Index(config.INDEX_NAME)
    try:  # idempotent re-ingest
        index.delete(delete_all=True, namespace=namespace)
    except Exception:
        pass  # namespace does not exist yet
    store = PineconeVectorStore(index=index, embedding=config.get_embeddings(), namespace=namespace)
    store.add_texts(
        texts=[c["text"] for c in chunks],
        metadatas=[c["metadata"] for c in chunks],
        ids=[c["id"] for c in chunks],
        batch_size=64,
        embedding_chunk_size=256,
    )


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--strategy", choices=["fixed", "semantic", "both"], default="both")
    ap.add_argument("--dry-run", action="store_true", help="chunk and save JSONL, skip Pinecone")
    args = ap.parse_args()
    CHUNKS_DIR.mkdir(parents=True, exist_ok=True)

    for strategy in (["fixed", "semantic"] if args.strategy == "both" else [args.strategy]):
        t0 = time.time()
        print(f"\n=== strategy: {strategy}")
        chunks = build_chunks(strategy)
        out = CHUNKS_DIR / f"{strategy}.jsonl"
        with out.open("w") as f:
            for c in chunks:
                f.write(json.dumps(c) + "\n")
        toks = [c["metadata"]["tokens"] for c in chunks]
        n_tab = sum(c["metadata"]["chunk_type"] == "table" for c in chunks)
        print(f"  total {len(chunks)} chunks ({n_tab} table chunks), tokens avg {sum(toks)//len(toks)}, "
              f"max {max(toks)} -> {out.relative_to(config.PROJECT_ROOT)}")
        if not args.dry_run:
            upsert(chunks, config.NAMESPACES[strategy])
            print(f"  upserted to Pinecone namespace '{config.NAMESPACES[strategy]}'")
        print(f"  done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
