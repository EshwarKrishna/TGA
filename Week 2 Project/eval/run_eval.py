"""Evaluate ChipSight across 4 configurations: {fixed, semantic} chunking x {rerank on, off}.

Per question it records
  retrieval : evidence recall (gold evidence found in the context the graph retrieved),
              all-evidence hit rate, MRR (rank of the evidence among that company's hits)
  answer    : numeric accuracy (every required figure present), LLM-judge correctness vs gold,
              LLM-judge faithfulness (claims supported by cited sources), number-check pass
  refusals  : correct refusals on unanswerable questions, false refusals on answerable ones
  latency   : end-to-end seconds

Usage:
    uv run python eval/run_eval.py                 # all 4 configs, 30 questions
    uv run python eval/run_eval.py --limit 5       # quick smoke run
Outputs go to eval/results/<timestamp>/ : raw.jsonl, summary.md, summary.csv, by_category.csv
"""

from __future__ import annotations

import argparse
import json
import re
import statistics
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path

import pandas as pd
from langchain_core.messages import HumanMessage, SystemMessage
from pydantic import BaseModel, Field

from chip_10k_rag import config
from chip_10k_rag.graph import answer_question

EVAL_DIR = Path(__file__).resolve().parent
CONFIGS = [("fixed", False), ("fixed", True), ("semantic", False), ("semantic", True)]
DECLINE_RE = re.compile(
    r"couldn't find|could not find|not (contain|include|provide|available|covered|in the (filings|excerpts|sources))|"
    r"no information|do(es)? not (have|contain|include|provide|report)|isn't (in|available)|is not (in|available)|"
    r"won't guess|unable to (find|determine|answer)|cannot (determine|answer|be determined)",
    re.I,
)


# ------------------------------------------------------------------ judge
class Judgement(BaseModel):
    correct: bool = Field(description="The answer gives the same key facts/figures as the gold answer (rounding ok)")
    faithful: bool = Field(description="Every factual claim and number in the answer is supported by the sources")
    reason: str = Field(description="One short sentence")


JUDGE_PROMPT = """You grade a RAG system's answer to a question about SEC 10-Q filings.
- correct: does the answer state the same key facts and figures as the GOLD answer? Rounding (e.g. $107.6 billion vs
  $107,610 million) is fine. Extra correct detail is fine. A missing or wrong key figure is incorrect.
- faithful: is every factual claim and number in the answer supported by the SOURCES shown (or a correct arithmetic
  result computed from them)? Ignore style. If the answer makes a claim the sources do not support, it is unfaithful.
Be strict and literal."""


def judge(question: str, gold: str, answer: str, sources: list[dict]) -> dict:
    llm = config.get_llm(temperature=0, model=config.JUDGE_MODEL if hasattr(config, "JUDGE_MODEL") else None)
    src = "\n\n".join(f"[{i}] {s['text']}" for i, s in enumerate(sources, 1)) or "(no sources)"
    j: Judgement = llm.with_structured_output(Judgement, method="function_calling").invoke([
        SystemMessage(JUDGE_PROMPT),
        HumanMessage(f"QUESTION: {question}\n\nGOLD ANSWER: {gold}\n\nSYSTEM ANSWER:\n{answer}\n\nSOURCES:\n{src}"),
    ])
    return j.model_dump()


# ------------------------------------------------------------------ metrics
def _norm(s: str) -> str:
    return s.replace(",", "").replace("$", "")


def has_figure(answer: str, alternatives: list[str]) -> bool:
    a = _norm(answer)
    return any(re.search(rf"(?<![\d.]){re.escape(_norm(alt))}(?!\d)", a) for alt in alternatives)


def evidence_ranks(hits: list[dict], evidence: list[dict]) -> list[int | None]:
    """Rank (1-based) of the first hit holding each evidence item, among hits for the same company."""
    ranks = []
    for e in evidence:
        same_co = [h for h in hits if h["metadata"]["ticker"] == e["ticker"]]
        rank = None
        for i, h in enumerate(same_co, 1):
            m = h["metadata"]
            if m["fiscal_year"] == e["fiscal_year"] and m["fiscal_quarter"] == e["fiscal_quarter"] and e["text"] in h["text"]:
                rank = i
                break
        ranks.append(rank)
    return ranks


def evaluate_one(q: dict, strategy: str, rerank: bool) -> dict:
    t0 = time.perf_counter()
    try:
        res = answer_question(q["question"], strategy=strategy, rerank=rerank)
        error = None
    except Exception as e:  # noqa: BLE001 - record and continue
        res, error = {"answer": "", "hits": [], "timings": {}}, f"{type(e).__name__}: {e}"
    latency = time.perf_counter() - t0
    answer = res.get("answer", "")
    declined = bool(res.get("refused")) or bool(DECLINE_RE.search(answer))
    row = {
        "id": q["id"], "category": q["category"], "question": q["question"], "strategy": strategy, "rerank": rerank,
        "answerable": q["answerable"], "answer": answer, "error": error, "latency_s": round(latency, 2),
        "refused": bool(res.get("refused")), "declined": declined,
        "n_context": len(res.get("hits") or []), "n_cited": len(res.get("sources") or []),
        "calculations": res.get("calculations"), "unsupported_numbers": res.get("unsupported_numbers"),
        "grade": (res.get("grade") or {}).get("verdict"),
    }
    if q["evidence"]:
        ranks = evidence_ranks(res.get("hits") or [], q["evidence"])
        found = [r for r in ranks if r]
        row.update({
            "evidence_ranks": ranks,
            "evidence_recall": len(found) / len(ranks),
            "evidence_all_found": len(found) == len(ranks),
            "mrr": sum(1 / r if r else 0 for r in ranks) / len(ranks),
        })
    if q["must_include"]:
        groups = [has_figure(answer, alts) for alts in q["must_include"]]
        row["figures_found"] = f"{sum(groups)}/{len(groups)}"
        row["numeric_correct"] = all(groups)
    if q["answerable"] and answer and not row["refused"]:
        srcs = res.get("sources") or res.get("hits") or []
        try:
            row.update({f"judge_{k}": v for k, v in judge(q["question"], q["gold_answer"], answer, srcs).items()})
        except Exception as e:  # noqa: BLE001
            row["judge_reason"] = f"judge error: {e}"
    if not q["answerable"]:
        row["refusal_correct"] = declined
    else:
        row["false_refusal"] = row["refused"]
    return row


# ------------------------------------------------------------------ reporting
def pct(s: pd.Series) -> str:
    s = s.dropna()
    return f"{100 * s.astype(float).mean():.0f}%" if len(s) else "–"


def summarize(df: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for (strategy, rerank), g in df.groupby(["strategy", "rerank"], sort=False):
        ans = g[g.answerable]
        un = g[~g.answerable]
        lat = g.latency_s.tolist()
        rows.append({
            "config": f"{'structure-aware' if strategy == 'semantic' else 'fixed-size'} | rerank {'on' if rerank else 'off'}",
            "evidence recall": pct(ans.get("evidence_recall", pd.Series(dtype=float))),
            "all evidence found": pct(ans.get("evidence_all_found", pd.Series(dtype=float))),
            "MRR": f"{ans['mrr'].dropna().mean():.2f}" if "mrr" in ans else "–",
            "numeric accuracy": pct(ans.get("numeric_correct", pd.Series(dtype=float))),
            "judge: correct": pct(ans.get("judge_correct", pd.Series(dtype=float))),
            "judge: faithful": pct(ans.get("judge_faithful", pd.Series(dtype=float))),
            "number check pass": pct(ans.unsupported_numbers.dropna().map(lambda x: len(x) == 0)),
            "correct refusals": pct(un.get("refusal_correct", pd.Series(dtype=float))),
            "false refusals": pct(ans.get("false_refusal", pd.Series(dtype=float))),
            "latency p50 (s)": f"{statistics.median(lat):.1f}",
            "latency p90 (s)": f"{sorted(lat)[int(0.9 * (len(lat) - 1))]:.1f}",
        })
    return pd.DataFrame(rows)


def by_category(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["config"] = df.strategy.map({"semantic": "structure-aware", "fixed": "fixed"}) + df.rerank.map(
        {True: "+rerank", False: ""})
    df["score"] = df.apply(
        lambda r: r.get("refusal_correct") if not r.answerable else r.get("judge_correct"), axis=1)
    return df.pivot_table(index="category", columns="config", values="score", aggfunc=lambda s: f"{100 * s.astype(float).mean():.0f}%")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--configs", default="all", help="all | e.g. semantic:on,fixed:off")
    args = ap.parse_args()

    questions = json.loads((EVAL_DIR / "questions.json").read_text())[: args.limit]
    configs = CONFIGS if args.configs == "all" else [
        (c.split(":")[0], c.split(":")[1] == "on") for c in args.configs.split(",")]
    out_dir = EVAL_DIR / "results" / datetime.now().strftime("%Y%m%d-%H%M%S")
    out_dir.mkdir(parents=True, exist_ok=True)

    jobs = [(q, s, r) for s, r in configs for q in questions]
    print(f"Running {len(questions)} questions x {len(configs)} configs = {len(jobs)} runs ({args.workers} parallel)")
    rows, t0 = [], time.time()
    with ThreadPoolExecutor(max_workers=args.workers) as pool, (out_dir / "raw.jsonl").open("w") as raw:
        futures = [pool.submit(evaluate_one, q, s, r) for q, s, r in jobs]
        for i, f in enumerate(as_completed(futures), 1):
            row = f.result()
            rows.append(row)
            raw.write(json.dumps(row, default=str) + "\n")
            if i % 10 == 0 or i == len(jobs):
                print(f"  {i}/{len(jobs)} done ({time.time() - t0:.0f}s)")

    df = pd.DataFrame(rows)
    order = {c: i for i, c in enumerate(configs)}
    df = df.sort_values(by=["strategy", "rerank"], key=lambda col: col.map(str)).reset_index(drop=True)
    summary = summarize(df.assign(_o=df.apply(lambda r: order[(r.strategy, r.rerank)], axis=1)).sort_values("_o"))
    cats = by_category(df)
    summary.to_csv(out_dir / "summary.csv", index=False)
    cats.to_csv(out_dir / "by_category.csv")

    failures = df[(df.answerable & (df.get("judge_correct") != True)) | (~df.answerable & (df.get("refusal_correct") != True))]
    md = [
        f"# ChipSight evaluation ({datetime.now():%Y-%m-%d %H:%M})",
        f"{len(questions)} questions x {len(configs)} configs; models: {config.CHAT_MODEL} (plan/grade), "
        f"{config.ANSWER_MODEL} (answer), judge: {getattr(config, 'JUDGE_MODEL', config.CHAT_MODEL)}",
        "", "## Summary", "", summary.to_markdown(index=False),
        "", "## Correct answers by category (judge; refusal accuracy for 'unanswerable')", "", cats.to_markdown(),
        "", f"## Failures ({len(failures)})", "",
        "| config | id | category | question | figures | evidence ranks | judge reason |", "|---|---|---|---|---|---|---|",
    ]
    for _, r in failures.iterrows():
        md.append(f"| {r.strategy}{'+rr' if r.rerank else ''} | {r.id} | {r.category} | {r.question[:70]} | "
                  f"{r.get('figures_found', '')} | {r.get('evidence_ranks', '')} | "
                  f"{str(r.get('judge_reason', '') or ('declined' if r.declined else 'answered instead of declining'))[:110]} |")
    (out_dir / "summary.md").write_text("\n".join(md))
    print("\n" + summary.to_string(index=False))
    print(f"\nResults: {out_dir.relative_to(config.PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
