# 🔬 ChipSight

**Ask NVIDIA, AMD & Intel's quarterly filings anything, with cited answers.**

A LangChain + LangGraph RAG app that answers quarter-over-quarter and cross-company questions from the
SEC Form 10-Q filings of NVIDIA, AMD and Intel (calendar 2026 Q1–Q3), with citations and an explicit
"not in the filings" path. Built for The Gen Academy Week 2, Use Case 2 (Financial Document Intelligence).

## Corpus

9 filings in `data/raw/` (downloaded from SEC EDGAR), described in `data/manifest.json`:

| Company | Fiscal quarters | Quarter ends | Calendar quarters |
|---|---|---|---|
| NVIDIA | FY2027 Q1–Q3 | Apr 26, Jul 26, Oct 25 2026 | 2026 Q1–Q3 |
| AMD | FY2026 Q1–Q3 | Mar 28, Jun 27, Sep 26 2026 | 2026 Q1–Q3 |
| Intel | FY2026 Q1–Q3 | Mar 28, Jun 27, Sep 26 2026 | 2026 Q1–Q3 |

NVIDIA's fiscal year runs about a year ahead and its quarters end about a month later, so every chunk
carries both its fiscal period and an aligned calendar quarter.

## Pipeline

```
10-Q HTML ─► parsing.py ─► ingest.py ─► Pinecone (2 namespaces) ─► retrieval.py ─► graph.py ─► app.py
             headings,     fixed | semantic   fixed / semantic     dense + BM25,     LangGraph     Streamlit
             tables        chunking                                 RRF, rerank       flow          chat UI
```

- **Parsing** (`src/chip_10k_rag/parsing.py`): one generic parser for all three filers. It infers heading
  styles relative to the body text and keeps tables as rows/columns.
- **Chunking** (`src/chip_10k_rag/ingest.py`), the comparison at the heart of Use Case 2:
  - `fixed`: the whole filing as text, 800-token chunks with 100 overlap (tables cut arbitrarily), 556 chunks.
  - `semantic`: structure-aware. Text is grouped by the filing's own sections and long sections are split
    with `SemanticChunker`. Every table is one chunk, with its caption and a row-label line. Every chunk has
    a context header (company, fiscal and calendar period, section). 1,154 chunks, 397 of them tables.
- **Embeddings**: `text-embedding-3-small` (1536-d) via OpenRouter. **Store**: Pinecone serverless index `chip-10k-rag`.
- **Retrieval** (`src/chip_10k_rag/retrieval.py`): Pinecone dense search plus BM25, fused with reciprocal
  rank fusion (top 20), then reranked by Pinecone-hosted `bge-reranker-v2-m3` (top 5). Metadata filters
  apply company and period.
- **Graph** (`src/chip_10k_rag/graph.py`): `plan → retrieve → grade → generate`, with a `rewrite` retry and a
  `refuse` path. The LLM only classifies the period (fiscal / calendar / latest); code maps it to filings
  via the manifest, including prior-year comparatives (e.g. NVIDIA FY2026 Q3 is read from the FY2027 Q3 10-Q).
- **Models** (OpenRouter): `openai/gpt-4o-mini` for planning, grading and answering. Its weak spots are handled
  in code: per-company query vocabulary, an evidence-quoting grader with a reranker-confidence guard, and a calculator
  tool so arithmetic is done by Python, not the model.

## Run it

```bash
uv sync
cp .env.example .env          # add OPENROUTER_API_KEY and PINECONE_API_KEY (LangSmith optional)
uv run python smoke_test.py    # checks every external service
uv run python -m chip_10k_rag.ingest --strategy both    # parse, chunk, embed, upload (~1 min)
uv run streamlit run app.py    # chat UI
uv run python -m chip_10k_rag.graph "Compare Data Center revenue for NVIDIA, AMD and Intel in the latest quarter"
```
