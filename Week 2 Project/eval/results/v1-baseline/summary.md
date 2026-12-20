# ChipSight evaluation (2026-12-19 20:19)
30 questions x 4 configs; models: openai/gpt-4o-mini (plan/grade), openai/gpt-4o-mini (answer), judge: openai/gpt-4o-mini

## Summary

| config                       | evidence recall   | all evidence found   |   MRR | numeric accuracy   | judge: correct   | judge: faithful   | number check pass   | correct refusals   | false refusals   |   latency p50 (s) |   latency p90 (s) |
|:-----------------------------|:------------------|:---------------------|------:|:-------------------|:-----------------|:------------------|:--------------------|:-------------------|:-----------------|------------------:|------------------:|
| fixed-size | rerank off      | 91%               | 89%                  |  0.63 | 81%                | 92%              | 84%               | 100%                | 100%               | 7%               |               5.5 |               8.8 |
| fixed-size | rerank on       | 90%               | 85%                  |  0.68 | 78%                | 84%              | 60%               | 100%                | 100%               | 7%               |               5.4 |               9.7 |
| structure-aware | rerank off | 88%               | 85%                  |  0.6  | 78%                | 84%              | 88%               | 100%                | 100%               | 7%               |               4.3 |               7.1 |
| structure-aware | rerank on  | 93%               | 93%                  |  0.59 | 85%                | 88%              | 96%               | 100%                | 100%               | 7%               |               5.3 |              10.5 |

## Correct answers by category (judge; refusal accuracy for 'unanswerable')

| category      | fixed   | fixed+rerank   | structure-aware   | structure-aware+rerank   |
|:--------------|:--------|:---------------|:------------------|:-------------------------|
| calculation   | 100%    | 100%           | 100%              | 100%                     |
| calendar_trap | 100%    | 100%           | 100%              | 100%                     |
| cross_company | 100%    | 75%            | 75%               | 50%                      |
| lookup        | 100%    | 100%           | 88%               | 100%                     |
| narrative     | 100%    | 100%           | 0%                | 100%                     |
| prior_year    | 50%     | 0%             | 50%               | 50%                      |
| trend         | 75%     | 75%            | 100%              | 100%                     |
| unanswerable  | 100%    | 100%           | 100%              | 100%                     |

## Failures (21)

| config | id | category | question | figures | evidence ranks | judge reason |
|---|---|---|---|---|---|---|
| fixed | q15 | trend | How did Intel Foundry's operating loss change from Q1 to Q3 2026? | 1/2 | [None, 9] | The system answer incorrectly states the Q1 2026 operating loss as $(3,136) million instead of $(2,437) millio |
| fixed | q25 | narrative | According to Intel's filings, how many shares did NVIDIA agree to buy  | 0/3 | [None] | nan |
| fixed | q23 | prior_year | What was NVIDIA's total revenue in fiscal 2026 Q3? | 0/1 | [4] | The system answer states $115,844 million, which is incorrect compared to the gold answer of $57,006 million. |
| fixed | q27 | narrative | How much did AMD pay for ZT Systems, and what did the consideration co | 0/4 | [None] | nan |
| fixed+rr | q11 | cross_company | Which of NVIDIA, AMD and Intel had the highest gross margin in its lat | 2/3 | [1, 1, None] | The system answer incorrectly states Intel's gross margin as 35%, while the correct figure is 43%. |
| fixed+rr | q15 | trend | How did Intel Foundry's operating loss change from Q1 to Q3 2026? | 1/2 | [None, 10] | The system answer incorrectly states the Q1 operating loss as $(3,136) million instead of $(2,437) million. |
| fixed+rr | q25 | narrative | According to Intel's filings, how many shares did NVIDIA agree to buy  | 0/3 | [None] | nan |
| fixed+rr | q27 | narrative | How much did AMD pay for ZT Systems, and what did the consideration co | 0/4 | [None] | nan |
| fixed+rr | q23 | prior_year | What was NVIDIA's total revenue in fiscal 2026 Q3? | 0/1 | [1] | The system answer states an incorrect total revenue figure for fiscal 2026 Q3 and misrepresents the quarter en |
| fixed+rr | q24 | prior_year | What was AMD's Data Center revenue in Q3 2025? | 1/1 | [1] | The system answer incorrectly states that the Data Center revenue for Q3 2025 is not provided, while it is act |
| semantic | q07 | lookup | What was Intel's gross margin percentage in Q3 2026? | 0/1 | [None] | The system answer does not provide the gross margin percentage and incorrectly focuses on operating margin ins |
| semantic | q11 | cross_company | Which of NVIDIA, AMD and Intel had the highest gross margin in its lat | 2/3 | [1, 1, None] | The system answer does not provide Intel's gross margin percentage, which is a key figure missing from the ans |
| semantic | q23 | prior_year | What was NVIDIA's total revenue in fiscal 2026 Q3? | 0/1 | [1] | The system answer states an incorrect total revenue for fiscal 2026 Q3. |
| semantic | q25 | narrative | According to Intel's filings, how many shares did NVIDIA agree to buy  | 0/3 | [None] | nan |
| semantic | q27 | narrative | How much did AMD pay for ZT Systems, and what did the consideration co | 0/4 | [None] | nan |
| semantic | q26 | narrative | What does NVIDIA's latest 10-Q say about selling H200 products to Chin | 1/2 | [2] | The system answer contains inaccuracies regarding the timing of the $0.4B charge and does not mention it occur |
| semantic+rr | q09 | cross_company | Compare Data Center revenue for NVIDIA, AMD and Intel in the latest qu | 2/3 | [2, 3, 4] | The Intel DCAI revenue figure is missing, and the answer does not provide a specific figure for Intel's DCAI r |
| semantic+rr | q12 | cross_company | In Q3 2026, did AMD or Intel report higher net income attributable to  | 2/2 | [1, 5] | The system answer incorrectly states that AMD's net income attributable to the company is not provided, while  |
| semantic+rr | q25 | narrative | According to Intel's filings, how many shares did NVIDIA agree to buy  | 0/3 | [None] | nan |
| semantic+rr | q27 | narrative | How much did AMD pay for ZT Systems, and what did the consideration co | 0/4 | [None] | nan |
| semantic+rr | q23 | prior_year | What was NVIDIA's total revenue in fiscal 2026 Q3? | 0/1 | [1] | The system answer states $115,844 million for fiscal 2026 Q3, which is incorrect; the gold answer states $57,0 |