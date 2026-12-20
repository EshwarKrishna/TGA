# ChipSight evaluation (2026-12-19 20:23)
30 questions x 4 configs; models: openai/gpt-4o-mini (plan/grade), openai/gpt-4o-mini (answer), judge: openai/gpt-4o-mini

## Summary

| config                       | evidence recall   | all evidence found   |   MRR | numeric accuracy   | judge: correct   | judge: faithful   | number check pass   | correct refusals   | false refusals   |   latency p50 (s) |   latency p90 (s) |
|:-----------------------------|:------------------|:---------------------|------:|:-------------------|:-----------------|:------------------|:--------------------|:-------------------|:-----------------|------------------:|------------------:|
| fixed-size | rerank off      | 100%              | 100%                 |  0.67 | 89%                | 93%              | 89%               | 100%                | 100%               | 0%               |               5.3 |               8.8 |
| fixed-size | rerank on       | 100%              | 100%                 |  0.76 | 96%                | 89%              | 81%               | 100%                | 100%               | 0%               |               5.8 |               8.2 |
| structure-aware | rerank off | 95%               | 93%                  |  0.69 | 89%                | 85%              | 89%               | 100%                | 100%               | 0%               |               4.9 |               8   |
| structure-aware | rerank on  | 100%              | 100%                 |  0.65 | 93%                | 96%              | 96%               | 100%                | 100%               | 0%               |               5.5 |               8   |

## Correct answers by category (judge; refusal accuracy for 'unanswerable')

| category      | fixed   | fixed+rerank   | structure-aware   | structure-aware+rerank   |
|:--------------|:--------|:---------------|:------------------|:-------------------------|
| calculation   | 100%    | 75%            | 100%              | 100%                     |
| calendar_trap | 50%     | 100%           | 100%              | 100%                     |
| cross_company | 100%    | 100%           | 75%               | 75%                      |
| lookup        | 100%    | 100%           | 88%               | 100%                     |
| narrative     | 100%    | 67%            | 67%               | 100%                     |
| prior_year    | 50%     | 50%            | 50%               | 100%                     |
| trend         | 100%    | 100%           | 100%              | 100%                     |
| unanswerable  | 100%    | 100%           | 100%              | 100%                     |

## Failures (10)

| config | id | category | question | figures | evidence ranks | judge reason |
|---|---|---|---|---|---|---|
| fixed | q23 | prior_year | What was NVIDIA's total revenue in fiscal 2026 Q3? | 0/1 | [4] | The system answer states an incorrect total revenue figure for fiscal 2026 Q3. |
| fixed | q21 | calendar_trap | Compare NVIDIA's and AMD's total revenue for calendar Q3 2026. | 1/2 | [4, 1] | The NVIDIA revenue figure is incorrect; it states $80,672 million instead of the correct $115,844 million. |
| fixed+rr | q20 | calculation | What was Intel's year-over-year net revenue growth in Q3 2026? | 1/1 | [1] | The system answer does not provide a source that supports the growth calculation, and the source cited does no |
| fixed+rr | q23 | prior_year | What was NVIDIA's total revenue in fiscal 2026 Q3? | 0/1 | [1] | The system answer states the total revenue as $115,844 million, which is incorrect compared to the gold answer |
| fixed+rr | q27 | narrative | How much did AMD pay for ZT Systems, and what did the consideration co | 4/4 | [1] | The system answer incorrectly states that the contingent consideration was settled in October 2025, while the  |
| semantic | q07 | lookup | What was Intel's gross margin percentage in Q3 2026? | 0/1 | [None] | The system answer states a gross margin percentage of 35%, which is incorrect compared to the gold answer of 4 |
| semantic | q11 | cross_company | Which of NVIDIA, AMD and Intel had the highest gross margin in its lat | 2/3 | [1, 1, None] | The system answer does not provide Intel's gross margin percentage, which is a key figure missing from the ans |
| semantic | q23 | prior_year | What was NVIDIA's total revenue in fiscal 2026 Q3? | 0/1 | [1] | The system answer states an incorrect total revenue for fiscal 2026 Q3. |
| semantic | q26 | narrative | What does NVIDIA's latest 10-Q say about selling H200 products to Chin | 2/2 | [2] | The system answer contains inaccuracies regarding tariffs and the timeline of events, and it misrepresents the |
| semantic+rr | q11 | cross_company | Which of NVIDIA, AMD and Intel had the highest gross margin in its lat | 2/3 | [1, 1, 1] | The system answer does not provide Intel's gross margin figure, which is necessary for a complete comparison. |