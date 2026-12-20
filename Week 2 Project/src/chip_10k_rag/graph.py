"""LangGraph RAG flow over the chip-company 10-Qs.

    plan ──► retrieve ──► grade ──┬─► generate ──► END
                ▲                 ├─► rewrite ──► retrieve   (one retry)
                └─────────────────┘
                                  └─► refuse ──► END

plan:     turn the question into concrete retrieval tasks (company + fiscal
          period filters), resolving fiscal-vs-calendar quarters via the
          manifest and splitting comparisons into one task per company/period.
retrieve: hybrid search + rerank per task, run in parallel.
grade:    is the retrieved context enough to answer? (the "I don't know" gate)
rewrite:  one retry with reworded queries when context is insufficient.
generate: answer only from sources, with [n] citations.
refuse:   say what is not covered instead of guessing.

CLI:  uv run python -m chip_10k_rag.graph "What was NVIDIA's Q3 Data Center revenue?"
"""

from __future__ import annotations

import ast
import json
import operator
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from typing import Annotated, Literal, Optional, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langgraph.graph import END, START, StateGraph
from pydantic import BaseModel, Field

from chip_10k_rag import config
from chip_10k_rag.retrieval import get_retriever

MANIFEST = json.loads((config.PROJECT_ROOT / "data" / "manifest.json").read_text())
COMPANIES = {"NVDA": "NVIDIA", "AMD": "AMD", "INTC": "Intel"}
COMPANY_PATTERNS = {"NVDA": r"\bnvidia\b|\bnvda\b", "AMD": r"\bamd\b|advanced micro", "INTC": r"\bintel\b|\bintc\b"}


def coverage_table() -> str:
    lines = ["ticker | company | fiscal period | quarter ended | aligned calendar quarter"]
    for m in MANIFEST:
        lines.append(
            f"{m['ticker']} | {COMPANIES[m['ticker']]} | FY{m['fiscal_year']} {m['fiscal_quarter']} | "
            f"{m['period_end']} | {m['calendar_quarter']}"
        )
    return "\n".join(lines)


# ----------------------------------------------------------------- schemas
class RetrievalTask(BaseModel):
    query: str = Field(description="Standalone search query for ONE company and period, in that company's filing vocabulary")
    ticker: Optional[str] = Field(None, description="Ticker of the company asked about (NVDA, AMD, INTC, or any other ticker); null = all companies")
    period_type: Literal["fiscal", "calendar", "latest", "none"] = Field(
        "none", description="fiscal = company's own fiscal quarter; calendar = calendar quarter; latest = most recent filing; none = any"
    )
    fiscal_year: Optional[int] = Field(None, description="Only for period_type=fiscal: the company's fiscal year")
    fiscal_quarter: Optional[Literal["Q1", "Q2", "Q3", "Q4"]] = Field(None, description="Only for period_type=fiscal")
    calendar_quarter: Optional[str] = Field(None, description="Only for period_type=calendar, format 'YYYY-Qn'")


class QueryPlan(BaseModel):
    tasks: list[RetrievalTask] = Field(default_factory=list, description="1 task for a simple question; one per company/period for comparisons (max 6)")
    out_of_scope: Optional[str] = Field(None, description="Set ONLY if the question is about companies/periods not in the corpus")


def resolve_filters(task: dict) -> tuple[dict | None, str]:
    """Map a task's period to concrete metadata filters using the manifest (deterministic, not LLM).

    Returns (filters, note). filters=None means the period is not covered at all.
    Prior-year periods map to the filing one year later, which reports them as comparatives.
    """
    ticker = (task.get("ticker") or "").upper() or None
    if ticker and ticker not in COMPANIES:
        return None, f"{ticker} is not in the corpus (only NVIDIA, AMD and Intel 10-Qs are indexed)"
    rows = [m for m in MANIFEST if not ticker or m["ticker"] == ticker]
    base = {"ticker": ticker} if ticker else {}
    who = COMPANIES.get(ticker, "all companies")
    ptype = task.get("period_type") or "none"

    if ptype == "latest":
        if ticker:
            m = max(rows, key=lambda r: r["period_end"])
            return {**base, "fiscal_year": m["fiscal_year"], "fiscal_quarter": m["fiscal_quarter"]}, \
                f"latest {who} filing = FY{m['fiscal_year']} {m['fiscal_quarter']} (ended {m['period_end']})"
        cq = max(r["calendar_quarter"] for r in rows)
        return {**base, "calendar_quarter": cq}, f"latest quarter = calendar {cq}"

    if ptype == "calendar" and task.get("calendar_quarter"):
        cq = task["calendar_quarter"]
        if any(r["calendar_quarter"] == cq for r in rows):
            return {**base, "calendar_quarter": cq}, ""
        y, q = cq.split("-")
        nxt = f"{int(y) + 1}-{q}"
        if any(r["calendar_quarter"] == nxt for r in rows):
            return {**base, "calendar_quarter": nxt}, f"calendar {cq} is reported as the prior-year comparative in the calendar {nxt} filing"
        return None, f"calendar {cq} is not covered for {who}"

    if ptype == "fiscal" and task.get("fiscal_year") and task.get("fiscal_quarter"):
        fy, fq = int(task["fiscal_year"]), task["fiscal_quarter"]
        if any(r["fiscal_year"] == fy and r["fiscal_quarter"] == fq for r in rows):
            return {**base, "fiscal_year": fy, "fiscal_quarter": fq}, ""
        if any(r["fiscal_year"] == fy + 1 and r["fiscal_quarter"] == fq for r in rows):
            return {**base, "fiscal_year": fy + 1, "fiscal_quarter": fq}, \
                f"{who} FY{fy} {fq} is reported as the prior-year comparative in the FY{fy + 1} {fq} 10-Q"
        return None, f"{who} FY{fy} {fq} is not covered"

    return base, ""


class Grade(BaseModel):
    evidence: list[str] = Field(
        default_factory=list,
        description="For each fact the question needs, the excerpt number and the exact line/figure found, e.g. '[3] DCAI Revenue | $7,318'",
    )
    verdict: Literal["sufficient", "partial", "insufficient"]
    missing: str = Field("", description="One short sentence: what is still missing, if anything")


# Each company names the same businesses differently. Applied in code so retrieval does not
# depend on the LLM remembering it (gpt-4o-mini mixed up Intel's "DCAI" with NVIDIA/AMD).
VOCAB = {
    "INTC": [(r"\bdata ?cent(er|re)s?\b(?! and ai)", "DCAI Data Center and AI"), (r"\bclient\b", "CCPG client computing")],
    "NVDA": [(r"\bDCAI\b", "Data Center")],
    "AMD": [(r"\bDCAI\b", "Data Center")],
}


def localize_query(query: str, ticker: str | None) -> str:
    q = query
    for pattern, term in VOCAB.get(ticker or "", []):
        if re.search(pattern, q, re.I) and term.split()[0].lower() not in q.lower():
            q = re.sub(pattern, term, q, flags=re.I) if term.split()[0] != "DCAI" else f"{q} ({term})"
    return q


GLOSSARY = """Each company's own vocabulary:
- NVIDIA: revenue by market platform = Data Center (Hyperscale; AI Clouds, Industrial & Enterprise) and Edge Computing;
  reportable segments include Compute & Networking. (NVIDIA does not use the term DCAI.)
- AMD: segments = Data Center, Client and Gaming (Client, Gaming), Embedded.
- Intel: Intel Products = CCPG (client computing) and DCAI (Data Center and AI); Intel Foundry; All Other.
  Intel's data center business is reported as "DCAI" (Data Center and AI) - treat DCAI revenue as Intel's data center revenue.
- Company-wide totals (total revenue / net revenue, gross margin, operating income (loss), net income, diluted EPS) come
  from the condensed consolidated statements of operations, not the segment tables.

How 10-Q tables are laid out: columns are usually [current quarter | same quarter one year earlier] under "Three Months
Ended", then [current year-to-date | prior year-to-date] under "Six/Nine Months Ended". The column dates are in the header
rows. Always take the figure from the column whose date matches the period asked about - for a prior-year question
(e.g. NVIDIA fiscal 2026 Q3 = quarter ended Oct 26, 2025) that is the SECOND column, not the first."""


PLAN_PROMPT = f"""You plan retrieval for a RAG system over SEC Form 10-Q filings. The corpus contains exactly these filings:

{coverage_table()}

{GLOSSARY}
Period rules (you only classify the period; code maps it to filings):
- period_type="fiscal" when the user names a company's quarter: "NVIDIA Q3", "NVIDIA's fiscal 2027 Q2", "AMD Q1 2026".
  For AMD/Intel, "Q2 2026" is fiscal = calendar. For NVIDIA, a bare "Q3" means NVIDIA fiscal Q3; set fiscal_year 2027
  unless another year is given. NVIDIA "fiscal 2026 Q3" = fiscal_year 2026.
- period_type="calendar" for calendar phrasing: "calendar Q2 2026", "Apr-Jun 2026", "the quarter ending September 2026".
- period_type="latest" for "latest", "most recent", "this quarter", "now", "current".
- period_type="none" when no period is mentioned and none is implied (e.g. risk factor questions).
- Comparisons across companies or quarters: one task per company/period.
- Queries: short, in THAT company's filing vocabulary (e.g. Intel "DCAI revenue", AMD "Data Center segment revenue",
  company-wide "operating income statements of operations", "gross margin percentage",
  "risk factors export controls China"), without company names or dates (filters handle those).
- out_of_scope: only for companies other than NVIDIA/AMD/Intel, or things 10-Qs never contain (analyst price targets,
  stock price forecasts). Acquisitions, investments, share sales, legal matters, risks and government actions ARE in
  10-Qs (notes and MD&A): plan a search for them. Still create tasks for any in-scope part of the question."""

GRADE_PROMPT = """You check whether retrieved SEC filing excerpts contain enough information to answer a question.
First, for each fact the question needs (each company/period/metric), search the excerpts - including the numeric
tables - and record in "evidence" the excerpt number and the exact line you found. Then decide:
- sufficient: every fact needed (each company/period asked about) is present in the excerpts.
- partial: some needed facts are present, some are missing.
- insufficient: the excerpts do not contain the key facts.
Different quarter-end dates between companies are NOT missing information. Keep "missing" to one short sentence.
Judge only by the excerpts, not by your own knowledge.

""" + GLOSSARY

ANSWER_PROMPT = """You are a financial analyst assistant. Answer ONLY from the numbered SEC 10-Q excerpts provided.
Rules:
- Cite the source number in brackets after every figure or claim, e.g. "Data Center revenue was $107,610 million [2]".
- Always state which company period a number belongs to (fiscal quarter and quarter-end date). When comparing NVIDIA with
  AMD/Intel, note that NVIDIA's fiscal quarters end about one month later.
- Keep figures exactly as reported (usually in millions); state units. Do not convert rounded figures ("$2.0 billion")
  into falsely precise ones ("$2,000 million"); prefer exact table figures when the excerpts contain them.
- Only calculate what the question asks for. NEVER do arithmetic yourself: call the `calculate` tool for every
  difference, ratio, sum or growth rate, then use its result. Show each calculation with its inputs.
- Cite every figure, including figures inside tables.
- For margins and other percentages, express changes in percentage points (e.g. "up 1.0 pp"); never compute a % growth of a %.
- If the excerpts do not contain something the question asks for, say plainly what is missing. Never use outside knowledge.
- Be concise (aim for under 150 words plus any table): lead with the direct answer; use a small markdown table for
  multi-company or multi-quarter comparisons; add caveats only when they change how the numbers should be read.

""" + GLOSSARY


# ----------------------------------------------------------------- state
class State(TypedDict, total=False):
    question: str
    strategy: str
    rerank: bool
    plan: dict
    hits: list[dict]
    grade: dict
    attempts: int
    answer: str
    sources: list[dict]
    calculations: list[str]
    unsupported_numbers: list[str]
    refused: bool
    timings: Annotated[dict, operator.or_]


GUARD_RERANK = 0.5  # reranker score above which we don't trust an "insufficient" verdict

_ALLOWED = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Constant, ast.Add, ast.Sub, ast.Mult, ast.Div,
            ast.Pow, ast.USub, ast.UAdd, ast.Mod)


@tool
def calculate(expression: str) -> str:
    """Evaluate an arithmetic expression exactly, e.g. "(107610 - 51215) / 51215 * 100" or "8546 - 7318".
    Use plain numbers without $ or commas."""
    try:
        tree = ast.parse(expression.replace(",", "").replace("$", ""), mode="eval")
        if not all(isinstance(n, _ALLOWED) for n in ast.walk(tree)):
            return "error: only + - * / ** % and numbers are allowed"
        value = eval(compile(tree, "<calc>", "eval"), {"__builtins__": {}}, {})
        return f"{value:,.4f}".rstrip("0").rstrip(".")
    except Exception as e:  # noqa: BLE001
        return f"error: {e}"


@lru_cache(maxsize=1)
def llm():
    return config.get_llm(temperature=0)


@lru_cache(maxsize=1)
def answer_llm():
    return config.get_llm(temperature=0, model=config.ANSWER_MODEL)


def _ms(t0: float) -> int:
    return round((time.perf_counter() - t0) * 1000)


def _label(meta: dict) -> str:
    sec = " > ".join(s for s in (meta.get("section"), meta.get("subsection")) if s)
    return (
        f"{meta['company']} 10-Q FY{meta['fiscal_year']} {meta['fiscal_quarter']} (quarter ended {meta['period_end']})"
        + (f" — {sec}" if sec else "")
    )


def _context(hits: list[dict]) -> str:
    return "\n\n".join(f"[{i}] {_label(h['metadata'])}\n{h['text']}" for i, h in enumerate(hits, 1))


# ----------------------------------------------------------------- nodes
def plan_node(state: State) -> State:
    t0 = time.perf_counter()
    planner = llm().with_structured_output(QueryPlan, method="function_calling")
    plan: QueryPlan = planner.invoke([SystemMessage(PLAN_PROMPT), HumanMessage(state["question"])])
    if not plan.tasks and not plan.out_of_scope:
        plan.tasks = [RetrievalTask(query=state["question"])]
    tasks, notes, uncovered = [], [], []
    for t in plan.tasks[:6]:
        task = t.model_dump()
        filters, note = resolve_filters(task)
        if note:
            (uncovered if filters is None else notes).append(note)
        if filters is not None:
            tasks.append({**task, "filters": filters})
    planner_doubt = plan.out_of_scope
    # Coverage rule: every in-corpus company named in the question gets searched. gpt-4o-mini sometimes drops one
    # (e.g. searched only NVIDIA's filings for "according to Intel's filings, ... NVIDIA ...").
    searched = {t["filters"].get("ticker") for t in tasks}
    if tasks and None not in searched:
        for tk, pat in COMPANY_PATTERNS.items():
            if tk not in searched and re.search(pat, state["question"], re.I):
                tasks.append({"query": state["question"], "ticker": tk, "period_type": "none", "filters": {"ticker": tk}})
    if not tasks and not uncovered:
        # The planner may wrongly decide something "is not in 10-Qs" (gpt-4o-mini did this for deals and
        # acquisitions). Unless the company is outside the corpus, search anyway and let the evidence decide.
        mentioned = [tk for tk, pat in COMPANY_PATTERNS.items() if re.search(pat, state["question"], re.I)]
        if mentioned or not planner_doubt:
            tasks = [{"query": state["question"], "ticker": tk, "period_type": "none", "filters": {"ticker": tk}}
                     for tk in (mentioned or [None])]
            for t in tasks:
                if t["ticker"] is None:
                    t["filters"] = {}
    out = {"tasks": tasks, "period_note": "; ".join(notes), "planner_note": planner_doubt,
           "out_of_scope": "; ".join(uncovered) or (planner_doubt if not tasks else None)}
    return {"plan": out, "attempts": 0, "timings": {"plan_ms": _ms(t0)}}


def retrieve_node(state: State) -> State:
    t0 = time.perf_counter()
    tasks = state["plan"]["tasks"]
    retriever = get_retriever(state.get("strategy", "semantic"))
    per_task = 5 if len(tasks) <= 2 else 4 if len(tasks) <= 4 else 3

    def run(task: dict):
        filters = task.get("filters") or resolve_filters(task)[0] or {}
        query = localize_query(task["query"], filters.get("ticker"))
        task["query"] = query  # shown in the UI
        hits, _ = retriever.search(query, filters, top_n=per_task, rerank=state.get("rerank", True))
        if not hits and any(filters.values()):  # over-tight filter: relax period, keep company
            hits, _ = retriever.search(query, {"ticker": filters.get("ticker")}, top_n=per_task,
                                       rerank=state.get("rerank", True))
        return hits

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(run, tasks))
    seen, merged = set(), []
    for hits in results:
        for h in hits:
            if h.id not in seen:
                seen.add(h.id)
                merged.append(h.as_dict())
    return {"hits": merged, "timings": {f"retrieve_ms#{state.get('attempts', 0)}": _ms(t0)}}


def grade_node(state: State) -> State:
    t0 = time.perf_counter()
    if not state["hits"]:
        return {"grade": {"verdict": "insufficient", "missing": "no matching excerpts"}, "timings": {"grade_ms": 0}}
    grader = llm().with_structured_output(Grade, method="function_calling")
    g: Grade = grader.invoke([
        SystemMessage(GRADE_PROMPT),
        HumanMessage(f"Question: {state['question']}\n"
                     + (f"Period interpretation: {state['plan']['period_note']}\n" if state["plan"].get("period_note") else "")
                     + f"\nExcerpts:\n{_context(state['hits'])}"),
    ])
    grade = g.model_dump()
    # Guard against false "insufficient": if the grader quoted evidence, or the cross-encoder
    # reranker is confident an excerpt matches, answer (the answer prompt states any gaps).
    top_rerank = max((h["scores"].get("rerank", 0) for h in state["hits"]), default=0)
    if grade["verdict"] == "insufficient" and (grade["evidence"] or top_rerank >= GUARD_RERANK):
        grade["verdict"] = "partial"
        grade["guard"] = f"overrode 'insufficient' (evidence quoted: {len(grade['evidence'])}, top rerank {top_rerank:.2f})"
    return {"grade": grade, "timings": {f"grade_ms#{state.get('attempts', 0)}": _ms(t0)}}


def rewrite_node(state: State) -> State:
    t0 = time.perf_counter()
    prompt = (
        "The search queries below did not retrieve enough information. Rewrite each query to use different wording a "
        "10-Q filing would use (financial statement line items, segment names, note titles). Keep the same filters.\n"
        f"Question: {state['question']}\nMissing: {state['grade'].get('missing')}\n"
        f"Current plan: {json.dumps(state['plan']['tasks'])}"
    )
    planner = llm().with_structured_output(QueryPlan, method="function_calling")
    new: QueryPlan = planner.invoke([SystemMessage(PLAN_PROMPT), HumanMessage(prompt)])
    tasks = []
    for t in new.tasks[:6]:
        filters, _ = resolve_filters(t.model_dump())
        if filters is not None:
            tasks.append({**t.model_dump(), "filters": filters})
    plan = {**state["plan"], "tasks": tasks or state["plan"]["tasks"]}
    return {"plan": plan, "attempts": state.get("attempts", 0) + 1, "timings": {"rewrite_ms": _ms(t0)}}


def generate_node(state: State) -> State:
    t0 = time.perf_counter()
    hits = state["hits"]
    notes = []
    if state["plan"].get("period_note"):
        notes.append(f"Period interpretation: {state['plan']['period_note']}")
    if state["plan"].get("out_of_scope"):
        notes.append(f"Out of scope part: {state['plan']['out_of_scope']}")
    if state["grade"]["verdict"] == "partial":
        notes.append(f"Retrieval check: some information may be missing: {state['grade'].get('missing')}")
    if state["grade"].get("evidence"):
        notes.append("Verified evidence (prefer these exact figures; they were checked against the question):\n- "
                     + "\n- ".join(state["grade"]["evidence"]))
    msg = f"Question: {state['question']}\n" + ("\n".join(notes) + "\n" if notes else "") + f"\nSources:\n{_context(hits)}"
    messages = [SystemMessage(ANSWER_PROMPT), HumanMessage(msg)]
    calcs: list[str] = []

    answer = _answer_with_calculator(messages, calcs)
    unsupported = unsupported_numbers(answer, hits, calcs)
    if unsupported:  # faithfulness guard: one corrective retry
        messages.append(HumanMessage(
            "Your answer contains numbers that appear in neither the sources nor a calculator result: "
            + ", ".join(unsupported)
            + ". Rewrite the answer using only figures that appear in the sources (check you used the right line item "
              "for the question), and call the calculate tool for every derived number."
        ))
        answer = _answer_with_calculator(messages, calcs)
        unsupported = unsupported_numbers(answer, hits, calcs)

    cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", answer) if 0 < int(n) <= len(hits)})
    sources = [{"n": n, "label": _label(hits[n - 1]["metadata"]), **hits[n - 1]} for n in cited]
    return {"answer": answer, "sources": sources, "calculations": calcs, "unsupported_numbers": unsupported,
            "refused": False, "timings": {"generate_ms": _ms(t0)}}


def _answer_with_calculator(messages: list, calcs: list[str]) -> str:
    """Tool loop: the model asks for arithmetic, Python computes it."""
    model = answer_llm().bind_tools([calculate])
    for _ in range(4):
        reply = model.invoke(messages)
        messages.append(reply)
        if not reply.tool_calls:
            return reply.content
        for call in reply.tool_calls:
            result = calculate.invoke(call["args"])
            calcs.append(f"{call['args'].get('expression')} = {result}")
            messages.append(ToolMessage(content=str(result), tool_call_id=call["id"]))
    reply = answer_llm().invoke(messages + [HumanMessage("Write the final answer now.")])
    messages.append(reply)
    return reply.content


NUM_RE = re.compile(r"(?<![\w.])\$?\(?(\d{1,3}(?:,\d{3})+|\d+\.\d+|\d{3,})\)?(?![\w])")


def _norm(n: str) -> str:
    n = n.replace(",", "").replace("$", "").strip("()")
    return n.rstrip("0").rstrip(".") if "." in n else n


def unsupported_numbers(answer: str, hits: list[dict], calcs: list[str]) -> list[str]:
    """Numbers in the answer that appear in no source excerpt and no calculator result.
    Ignores citation markers, years and small integers (percentages like 110% are checked if they have decimals
    or 3+ digits)."""
    body = re.sub(r"\[\d+\]", "", answer)
    pool = {_norm(m) for h in hits for m in NUM_RE.findall(h["text"])}
    pool |= {_norm(m) for c in calcs for m in NUM_RE.findall(c)}
    # allow rounding of calculator results to 1-2 decimals
    for c in calcs:
        for m in NUM_RE.findall(c.split("=")[-1]):
            try:
                v = float(m.replace(",", ""))
                pool |= {_norm(f"{v:.0f}"), _norm(f"{v:.1f}"), _norm(f"{v:.2f}")}
            except ValueError:
                pass
    out = []
    for m in NUM_RE.findall(body):
        n = _norm(m)
        if re.fullmatch(r"20\d\d", n):  # years / fiscal years
            continue
        if n not in pool and m not in out:
            out.append(m)
    return out


def refuse_node(state: State) -> State:
    plan = state.get("plan", {})
    reason = plan.get("out_of_scope") or (state.get("grade") or {}).get("missing") or "no relevant excerpts found"
    answer = (
        "I couldn't find this in the filings I have, so I won't guess.\n\n"
        f"**Why:** not covered by the indexed filings ({reason}).\n\n"
        "**What I cover:** Form 10-Q filings for NVIDIA (fiscal 2027 Q1–Q3), AMD and Intel (2026 Q1–Q3), "
        "including the prior-year comparative figures they report."
    )
    return {"answer": answer, "sources": [], "refused": True}


# ----------------------------------------------------------------- routing
def after_plan(state: State) -> str:
    return "refuse" if not state["plan"]["tasks"] else "retrieve"


def after_grade(state: State) -> str:
    v = state["grade"]["verdict"]
    if v in ("sufficient", "partial"):
        return "generate"
    return "rewrite" if state.get("attempts", 0) < 1 else "refuse"


@lru_cache(maxsize=1)
def build_graph():
    g = StateGraph(State)
    g.add_node("plan", plan_node)
    g.add_node("retrieve", retrieve_node)
    g.add_node("grade", grade_node)
    g.add_node("rewrite", rewrite_node)
    g.add_node("generate", generate_node)
    g.add_node("refuse", refuse_node)
    g.add_edge(START, "plan")
    g.add_conditional_edges("plan", after_plan, ["retrieve", "refuse"])
    g.add_edge("retrieve", "grade")
    g.add_conditional_edges("grade", after_grade, ["generate", "rewrite", "refuse"])
    g.add_edge("rewrite", "retrieve")
    g.add_edge("generate", END)
    g.add_edge("refuse", END)
    return g.compile()


def answer_question(question: str, strategy: str = "semantic", rerank: bool = True) -> dict:
    t0 = time.perf_counter()
    out = build_graph().invoke(
        {"question": question, "strategy": strategy, "rerank": rerank, "timings": {}},
        config={"run_name": f"chip-rag[{strategy},rerank={rerank}]", "tags": [strategy, f"rerank={rerank}"]},
    )
    out["timings"]["total_ms"] = _ms(t0)
    return out


if __name__ == "__main__":
    q = " ".join(sys.argv[1:]) or "What was NVIDIA's Data Center revenue in its most recent quarter?"
    res = answer_question(q)
    print("PLAN:", json.dumps(res["plan"], indent=1))
    print("GRADE:", res.get("grade"))
    print("\nANSWER:\n" + res["answer"])
    print("\nSOURCES:")
    for s in res.get("sources", []):
        print(f"  [{s['n']}] {s['label']}")
    print("\nTIMINGS:", res["timings"])
