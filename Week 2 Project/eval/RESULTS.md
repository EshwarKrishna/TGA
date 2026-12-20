# ChipSight evaluation results

**Setup:** 30 questions (`eval/questions.json`) × 4 configurations = 120 runs per evaluation.
Gold answers and evidence were taken from the 10-Q tables and text. All LLM steps (plan, grade, answer, judge) use
`openai/gpt-4o-mini` via OpenRouter. Retrieval: Pinecone dense + BM25 (RRF, top 20) → optional `bge-reranker-v2-m3`.

| Category | # | Example |
|---|---|---|
| lookup | 8 | What was Intel's data center revenue in Q3 2026? (Intel calls it DCAI) |
| cross_company | 4 | Which of NVIDIA, AMD and Intel had the highest gross margin in its latest quarter? |
| trend | 4 | How did NVIDIA's total revenue change across fiscal 2027 Q1, Q2 and Q3? |
| calculation | 4 | By how much did AMD's Data Center revenue exceed Intel's DCAI revenue in Q3 2026? |
| calendar_trap | 2 | Compare NVIDIA's and AMD's total revenue for calendar Q3 2026 (quarters end a month apart) |
| prior_year | 2 | What was NVIDIA's total revenue in fiscal 2026 Q3? (only as a comparative column in the FY27 Q3 10-Q) |
| narrative | 3 | How much did AMD pay for ZT Systems, and what did the consideration consist of? |
| unanswerable | 3 | What is the consensus analyst price target for NVIDIA stock? |

**Metrics**
- *Evidence recall*: share of gold evidence (company + quarter + a distinctive string such as `7,318`) present in the
  context the graph retrieved. *MRR*: reciprocal rank of that evidence among the company's retrieved chunks.
- *Numeric accuracy*: every required figure appears in the answer.
- *Judge: correct / faithful*: LLM judge vs the gold answer / vs the cited sources.
- *Number check*: ChipSight's own guard: every number in the answer appears in a source or a calculator result.
- *Correct refusals* on the 3 unanswerable questions; *false refusals* on the 27 answerable ones.

## Final results (v2, `results/v2-after-fixes/`)

| config | evidence recall | numeric accuracy | judge: correct | judge: faithful | correct refusals | false refusals | latency p50 / p90 |
|---|---|---|---|---|---|---|---|
| fixed-size, rerank off | 100% | 89% | 93% | 89% | 100% | 0% | 5.3s / 8.8s |
| fixed-size, rerank on | 100% | 96% | 89% | 81% | 100% | 0% | 5.8s / 8.2s |
| structure-aware, rerank off | 95% | 89% | 85% | 89% | 100% | 0% | 4.9s / 8.0s |
| **structure-aware, rerank on** | **100%** | **93%** | **96%** | **96%** | **100%** | **0%** | 5.5s / 8.0s |

**Structure-aware chunking + reranking is the best configuration:** the highest correctness and faithfulness, and the
only configuration that answered every prior-year, calendar-trap, narrative, trend and calculation question correctly.

## Before vs after the evaluation-driven fixes (v1 → v2)

| config | evidence recall | judge: correct | judge: faithful | false refusals |
|---|---|---|---|---|
| fixed, rerank off | 91% → 100% | 92% → 93% | 84% → 89% | 7% → 0% |
| fixed, rerank on | 90% → 100% | 84% → 89% | 60% → 81% | 7% → 0% |
| structure-aware, rerank off | 88% → 95% | 84% → 85% | 88% → 89% | 7% → 0% |
| structure-aware, rerank on | 93% → 100% | 88% → 96% | 96% → 96% | 7% → 0% |

What v1 exposed, and the fixes:
1. **Refusing without searching.** The planner declared deal questions (NVIDIA's $5B Intel share purchase, AMD's ZT
   Systems acquisition) "not in 10-Qs" and searched nothing. Fix: refusals must be evidence-based; ChipSight always
   searches unless the company is outside the corpus (a code check), then the grader decides.
2. **Wrong table column for prior-year questions.** The answer took the current-quarter column ($115,844M) instead of
   the prior-year one ($57,006M). Fix: the prompts explain the 10-Q column layout and the period mapping is passed to
   the grader.
3. **A named company was not searched.** For "according to Intel's filings…", the planner sometimes searched only
   NVIDIA. Fix: a coverage rule in code: every named company gets a search.
4. **Evaluation bug (not a ChipSight bug).** The judge saw sources cut at 2,500 characters, which cut off long
   fixed-size chunks and produced false "unfaithful" verdicts. Fixed in v2. This is why fixed+rerank faithfulness
   jumped from 60% to 81%.

## Findings

- **Reranking rescues natural-language queries.** For the share-sale question, hybrid search alone did not place the
  answer in the top 5 for the raw question; the reranker moved it to #1 (score 0.92).
- **The reranker under-ranks tables.** Before tables got a "Table rows: …" label line, Intel's DCAI table came 4th
  behind narrative text. The label line fixed this.
- **Fixed-size chunks do surprisingly well on this corpus** for lookups: 10-Q tables are short enough that an
  800-token window usually contains a whole table. Their weak spots are prior-year and calendar questions, where
  column headers end up in a different chunk from the numbers (e.g. it reported $80,672M instead of $115,844M).
- **Remaining failures (v2, structure-aware + rerank):** Intel's gross margin in the 3-company comparison, which Intel
  reports as "gross profit … % of net revenue", not "gross margin".

## Caveats

- 27 answerable questions: one question = 3.7 points, so differences of under about 7 points are within run-to-run noise.
  Each configuration was run once at temperature 0, but LLM output is still not fully deterministic.
- The judge is the same small model (`gpt-4o-mini`) as the system; it made at least one wrong call (marked a correct
  detail from the source, "contingent consideration settled in October 2025", as an error).
