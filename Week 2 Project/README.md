<div align="center">

# 🔬 ChipSight

**Ask NVIDIA, AMD and Intel's quarterly filings anything, and get answers with a source for every number.**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![LangChain](https://img.shields.io/badge/LangChain-RAG-1C3C3C?logo=langchain&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-agent_flow-1C3C3C)
![Pinecone](https://img.shields.io/badge/Pinecone-vector_DB-000000)
![Streamlit](https://img.shields.io/badge/Streamlit-app-FF4B4B?logo=streamlit&logoColor=white)
![Model](https://img.shields.io/badge/gpt--4o--mini-via_OpenRouter-6566F1)

<!-- 📸 SCREENSHOT 1: save the ChipSight home page as docs/screenshots/home.png -->
<img src="docs/screenshots/home.png" alt="ChipSight home page" width="850">

*The Gen Academy, Week 2 · Use Case 2: Financial Document Intelligence · LangChain + LangGraph track*

</div>

---

## ✨ At a glance

| | |
|---|---|
| 📄 **Corpus** | 9 SEC Form 10-Q filings: NVIDIA, AMD and Intel, calendar 2026 Q1 to Q3 |
| 🧩 **Chunking** | Fixed-size vs structure-aware, compared head to head |
| 🔎 **Retrieval** | Pinecone dense + BM25 keyword search, fused (RRF), then reranked |
| 🧠 **Reasoning** | LangGraph flow with grading, one rewrite retry, a calculator tool and a number check |
| 🚫 **Honesty** | Says "not in the filings" instead of guessing |
| 🏆 **Best result** | **96% correct, 96% faithful, 0 wrong refusals, 5.5 s typical** (structure-aware + rerank, 30 questions) |

## 🎬 See it work

| A cited answer | How it got there | A refusal |
|---|---|---|
| <!-- 📸 SCREENSHOT 2: docs/screenshots/answer.png --><img src="docs/screenshots/answer.png" alt="Cited answer with badges" width="280"> | <!-- 📸 SCREENSHOT 3: docs/screenshots/how-i-got-this.png --><img src="docs/screenshots/how-i-got-this.png" alt="How I got this panel" width="280"> | <!-- 📸 SCREENSHOT 4: docs/screenshots/refusal.png --><img src="docs/screenshots/refusal.png" alt="Refusal for Micron" width="280"> |
| *"Compare Data Center revenue for NVIDIA, AMD and Intel in the latest quarter"* | *"How much did AMD's Data Center revenue exceed Intel's DCAI revenue in Q3 2026?"* | *"What was Micron's HBM revenue last quarter?"* |

## 🧠 How it answers a question

```mermaid
flowchart LR
    Q([Question]) --> P[Plan<br/><sub>companies + periods</sub>]
    P -->|company not covered| X[Refuse<br/><sub>explains coverage</sub>]
    P --> R[Retrieve<br/><sub>dense + BM25 → RRF → rerank</sub>]
    R --> G{Grade<br/><sub>enough evidence?</sub>}
    G -->|not enough, 1st try| W[Rewrite query]
    W --> R
    G -->|still not enough| X
    G -->|enough| A[Generate<br/><sub>citations + calculator</sub>]
    A --> C[Number check<br/><sub>every number in a source?</sub>]
    C --> OUT([Answer with citations])
```

- **Plan:** gpt-4o-mini names the companies and the *type* of period (fiscal, calendar, latest). Code maps that to the exact filing using `data/manifest.json`, including prior-year figures (NVIDIA FY2026 Q3 is read from the FY2027 Q3 10-Q).
- **Retrieve:** one search per company, in parallel, with company and period filters.
- **Grade:** the model must quote the exact lines it found; a confident reranker overrules a false "not enough".
- **Generate:** every figure cited; all math goes through a Python calculator tool.
- **Number check:** any number not found in a source or calculator result triggers one rewrite.

<!-- 📸 SCREENSHOT 5 (optional): save a LangSmith trace of a comparison question as docs/screenshots/langsmith-trace.png -->
<details>
<summary><b>LangSmith trace of one run</b></summary>
<br>
<img src="docs/screenshots/langsmith-trace.png" alt="LangSmith trace" width="850">
</details>

## 📄 The corpus

The 9 filings are in `data/raw/` (from SEC EDGAR) and described in `data/manifest.json`.

| Company | Fiscal quarters | Quarter ends | Calendar quarters |
|---|---|---|---|
| NVIDIA | FY2027 Q1–Q3 | Apr 26, Jul 26, Oct 25, 2026 | 2026 Q1–Q3 |
| AMD | FY2026 Q1–Q3 | Mar 28, Jun 27, Sep 26, 2026 | 2026 Q1–Q3 |
| Intel | FY2026 Q1–Q3 | Mar 28, Jun 27, Sep 26, 2026 | 2026 Q1–Q3 |

> [!NOTE]
> NVIDIA's fiscal year runs about a year ahead and its quarters end about a month later than AMD's and Intel's. Every chunk carries both its fiscal period and an aligned calendar quarter, so "calendar Q3 2026" compares the right reports.

## 🧩 Chunking: fixed-size vs structure-aware

| | Fixed-size | Structure-aware |
|---|---|---|
| **How it splits** | Every 800 tokens, 100 overlap | By the filing's own sections; long ones split by `SemanticChunker` |
| **Tables** | Can be cut mid-table | One whole chunk, with caption and a `Table rows:` label line |
| **Context header** | None | Company, fiscal + calendar period, section |
| **Chunks** | 556 (≈680 tokens) | 1,154 (≈380 tokens, 397 tables) |

Both sets live in the same Pinecone index (`chip-10k-rag`) in separate namespaces, so the app can switch between them live.

## 📊 Evaluation

30 questions with gold answers taken from the filings (lookups, cross-company, trends, calculations, calendar traps, prior-year figures, narrative, and 3 unanswerable), run against all 4 setups.

| Setup | Evidence recall | Numeric accuracy | Correct | Faithful | Wrong refusals | Typical time |
|---|---|---|---|---|---|---|
| **🏆 Structure-aware + rerank** | **100%** | **93%** | **96%** | **96%** | **0%** | **5.5 s** |
| Fixed-size | 100% | 89% | 93% | 89% | 0% | 5.3 s |
| Fixed-size + rerank | 100% | 96% | 89% | 81% | 0% | 5.8 s |
| Structure-aware | 95% | 89% | 85% | 89% | 0% | 4.9 s |

All setups declined 3 of 3 unanswerable questions. The first evaluation run found four bugs; fixing them took the best setup from 88% to 96% correct. Full details, failure analysis and caveats are in [`eval/RESULTS.md`](eval/RESULTS.md).

<!-- 📸 SCREENSHOT 6 (optional): save the terminal output of run_eval.py as docs/screenshots/eval-run.png -->
<details>
<summary><b>Results by setup and question type</b></summary>
<br>
<img src="docs/screenshots/eval-run.png" alt="Evaluation output" width="850">
</details>

## 🚀 Run it

```bash
uv sync
cp .env.example .env            # add OPENROUTER_API_KEY and PINECONE_API_KEY (LangSmith optional)
uv run python smoke_test.py      # checks every external service
uv run python -m chip_10k_rag.ingest --strategy both   # parse, chunk, embed, upload (~1 min)
uv run streamlit run app.py      # open the ChipSight chat app
```

Ask from the command line or run the evaluation:

```bash
uv run python -m chip_10k_rag.graph "Compare Data Center revenue for NVIDIA, AMD and Intel in the latest quarter"
uv run python eval/run_eval.py   # 30 questions x 4 setups, about 2 minutes
```

> [!TIP]
> If LangSmith returns 403, your account may be on a regional deployment. Set `LANGSMITH_ENDPOINT` (for example `https://aws.api.smith.langchain.com`).

## 🗂️ Project layout

```
├── app.py                  # ChipSight Streamlit app
├── ui_theme.py             # chip theme: CSS, logo, cards
├── smoke_test.py           # checks embeddings, Pinecone, reranker, EDGAR, chat
├── src/chip_10k_rag/
│   ├── config.py           # settings and model clients
│   ├── parsing.py          # 10-Q HTML → headings, text, tables
│   ├── ingest.py           # fixed + structure-aware chunking, Pinecone upload
│   ├── retrieval.py        # dense + BM25, RRF, rerank
│   └── graph.py            # LangGraph flow, calculator, number check
├── data/
│   ├── raw/                # the 9 10-Q filings
│   ├── manifest.json       # company, fiscal and calendar period per filing
│   └── chunks/             # fixed.jsonl, semantic.jsonl
├── eval/
│   ├── questions.json      # 30 questions with gold answers
│   ├── run_eval.py         # runs the 4 setups and scores them
│   ├── RESULTS.md          # findings
│   └── results/            # v1-baseline, v2-after-fixes
└── docs/screenshots/       # images used in this README
```

## 🛠️ Built with

LangChain · LangGraph · Pinecone (vector store + `bge-reranker-v2-m3`) · rank-bm25 · OpenRouter (`gpt-4o-mini`, `text-embedding-3-small`) · LangSmith · Streamlit · uv · built with help from Claude Code
