"""ChipSight: Streamlit chat UI for the chip-company 10-Q RAG app.

Run:  uv run streamlit run app.py
"""

import json
import time

import streamlit as st

import ui_theme as ui
from chip_10k_rag import config
from chip_10k_rag.graph import MANIFEST, _ms, build_graph

st.set_page_config(page_title="ChipSight", page_icon="🔬", layout="wide")
st.markdown(ui.CSS, unsafe_allow_html=True)

STEP_LABELS = {
    "plan": "Planning: resolving companies and fiscal periods",
    "retrieve": "Searching filings (hybrid search + rerank)",
    "grade": "Checking the excerpts answer the question",
    "rewrite": "Rewording the search and retrying",
    "generate": "Writing a cited answer",
    "refuse": "Not covered by the filings",
}
EXAMPLES = [
    ("⚖️", "Compare Data Center revenue for NVIDIA, AMD and Intel in the latest quarter"),
    ("🧮", "How much did AMD's Data Center revenue exceed Intel's DCAI revenue in Q3 2026?"),
    ("📈", "How did AMD's gross margin change from Q1 to Q3 2026?"),
    ("🏭", "What was Intel Foundry's operating loss in Q2 2026?"),
    ("🌏", "What does NVIDIA say about export controls to China?"),
    ("⏪", "What was NVIDIA's total revenue in fiscal 2026 Q3?"),
    ("🛑", "What was Micron's HBM revenue last quarter?"),
]


@st.cache_data
def chunk_counts() -> dict:
    out = {}
    for s in ("fixed", "semantic"):
        p = config.PROJECT_ROOT / "data" / "chunks" / f"{s}.jsonl"
        out[s] = sum(1 for _ in p.open()) if p.exists() else 0
    return out


# ------------------------------------------------------------------ sidebar
with st.sidebar:
    st.markdown("<div class='cs-section'>// control panel</div>", unsafe_allow_html=True)
    strategy = st.radio(
        "Chunking strategy",
        ["semantic", "fixed"],
        format_func=lambda s: {"semantic": "Structure-aware · tables kept whole", "fixed": "Fixed-size · 800 tokens"}[s],
    )
    rerank = st.toggle("Rerank with bge-reranker-v2-m3", value=True)
    st.caption(f"LLM: `{config.ANSWER_MODEL}` · embeddings: `{config.EMBEDDING_MODEL}`")

    st.markdown("<div class='cs-section'>// indexed 10-Qs</div>", unsafe_allow_html=True)
    st.markdown(ui.coverage_map(MANIFEST), unsafe_allow_html=True)
    st.caption("Quarter-end dates shown. NVIDIA's quarters end ~1 month after AMD's and Intel's. "
               "Each 10-Q also reports the prior-year quarter.")

    st.markdown("<div class='cs-section'>// try a question</div>", unsafe_allow_html=True)
    for icon, q in EXAMPLES:
        if st.button(f"{icon}  {q}", key=f"ex-{q}"):
            st.session_state.pending = q
    st.write("")
    if st.button("↺  Clear chat", key="clear"):
        st.session_state.messages = []
        st.rerun()


# ------------------------------------------------------------------ helpers
def run_graph(question: str, status) -> dict:
    """Stream the LangGraph run so each step shows up live."""
    t0 = time.perf_counter()
    state: dict = {"timings": {}, "strategy": strategy, "rerank": rerank}
    for update in build_graph().stream(
        {"question": question, "strategy": strategy, "rerank": rerank, "timings": {}},
        stream_mode="updates",
        config={"run_name": f"chipsight-ui[{strategy},rerank={rerank}]"},
    ):
        for node, values in update.items():
            status.update(label=STEP_LABELS.get(node, node))
            status.write(f"✓ {STEP_LABELS.get(node, node)}")
            for k, v in (values or {}).items():
                if k == "timings":
                    state["timings"].update(v)
                else:
                    state[k] = v
    state["timings"]["total_ms"] = _ms(t0)
    return state


def render_details(res: dict):
    st.markdown(ui.meta_badges(res), unsafe_allow_html=True)
    sources = res.get("sources") or []
    if sources:
        with st.expander(f"📌 Sources ({len(sources)})"):
            for s in sources:
                sc = s.get("scores", {})
                st.markdown(f"<div class='cs-src'>[{s['n']}] {s['label']}</div>", unsafe_allow_html=True)
                st.caption(" · ".join(f"{k}: {v}" for k, v in sc.items()))
                st.code(s["text"], language=None, wrap_lines=True)
    with st.expander("🔬 How I got this"):
        plan = res.get("plan") or {}
        for t in plan.get("tasks", []):
            st.markdown(f"- search **“{t['query']}”** with filters `{json.dumps(t.get('filters', {}))}`")
        if plan.get("period_note"):
            st.markdown(f"**Periods:** {plan['period_note']}")
        if plan.get("out_of_scope"):
            st.markdown(f"**Out of scope:** {plan['out_of_scope']}")
        if res.get("grade"):
            if res["grade"].get("evidence"):
                st.markdown("**Evidence found:** " + "; ".join(f"`{e}`" for e in res["grade"]["evidence"]))
            st.markdown(f"**Retrieval check:** {res['grade']['verdict']}"
                        + (f" — {res['grade']['missing']}" if res["grade"].get("missing") else ""))
        if res.get("calculations"):
            st.markdown("**Calculator (Python):** " + "; ".join(f"`{c}`" for c in res["calculations"]))
        if "unsupported_numbers" in res:
            st.markdown("**Number check:** " + ("every figure found in a source or calculator result ✓"
                        if not res["unsupported_numbers"] else f"unverified: {', '.join(res['unsupported_numbers'])}"))
        t = res.get("timings", {})
        st.markdown("**Latency:** " + " · ".join(f"{k.replace('_ms', '')} {v/1000:.1f}s" for k, v in t.items()))


# ------------------------------------------------------------------ header
counts = chunk_counts()
st.markdown(ui.hero([
    ("3 companies", False),
    (f"{len(MANIFEST)} SEC 10-Qs", False),
    (f"{counts['semantic'] + counts['fixed']:,} chunks", False),
    ("hybrid search + rerank", True),
    ("LangGraph", True),
    ("cited answers", True),
]), unsafe_allow_html=True)

st.session_state.setdefault("messages", [])
if not st.session_state.messages:
    st.markdown(ui.feature_cards(), unsafe_allow_html=True)
    st.markdown("<div class='cs-section'>// pick a question in the sidebar, or type your own below</div>",
                unsafe_allow_html=True)

AVATARS = {"user": "🧑‍💻", "assistant": "🔬"}
for m in st.session_state.messages:
    with st.chat_message(m["role"], avatar=AVATARS[m["role"]]):
        st.markdown(m["content"])
        if m["role"] == "assistant":
            render_details(m["result"])

question = st.chat_input("Ask about revenue, margins, segments, risks… e.g. Which company had the highest gross margin last quarter?")
question = question or st.session_state.pop("pending", None)

if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user", avatar=AVATARS["user"]):
        st.markdown(question)
    with st.chat_message("assistant", avatar=AVATARS["assistant"]):
        with st.status("Powering up the die…", expanded=False) as status:
            try:
                res = run_graph(question, status)
                status.update(label=f"Done in {res['timings']['total_ms']/1000:.1f}s", state="complete")
            except Exception as e:  # surface failures instead of a blank screen
                status.update(label="Something went wrong", state="error")
                st.error(f"{type(e).__name__}: {e}")
                st.stop()
        st.markdown(res["answer"])
        render_details(res)
    st.session_state.messages.append({"role": "assistant", "content": res["answer"], "result": res})

st.markdown(
    "<div class='cs-footer'>ChipSight · answers only from SEC Form 10-Q filings · not investment advice</div>",
    unsafe_allow_html=True,
)
