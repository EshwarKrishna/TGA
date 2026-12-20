# ChipSight evaluation, v3 rerun (2026-12-20 07:06)
30 questions x 4 configs; models: openai/gpt-4o-mini (plan/grade), openai/gpt-4o-mini (answer), judge: openai/gpt-4o-mini

## Summary

| config                       | evidence recall   | all evidence found   |   MRR | numeric accuracy   | judge: correct   | judge: faithful   | number check pass   | correct refusals   | false refusals   |   latency p50 (s) |   latency p90 (s) |
|:-----------------------------|:------------------|:---------------------|------:|:-------------------|:-----------------|:------------------|:--------------------|:-------------------|:-----------------|------------------:|------------------:|
| fixed-size | rerank off      | 100%              | 100%                 |  0.67 | 93%                | 93%              | 93%               | 100%                | 100%               | 0%               |               5.8 |               7.7 |
| fixed-size | rerank on       | 100%              | 100%                 |  0.76 | 93%                | 93%              | 85%               | 100%                | 100%               | 0%               |               6.1 |               8   |
| structure-aware | rerank off | 95%               | 93%                  |  0.67 | 85%                | 85%              | 89%               | 100%                | 100%               | 0%               |               5.3 |               9.9 |
| structure-aware | rerank on  | 100%              | 100%                 |  0.65 | 93%                | 96%              | 96%               | 100%                | 100%               | 0%               |               6   |               7.5 |

## Correct answers by category (judge; refusal accuracy for 'unanswerable')

| category      | fixed   | fixed+rerank   | structure-aware   | structure-aware+rerank   |
|:--------------|:--------|:---------------|:------------------|:-------------------------|
| calculation   | 100%    | 100%           | 100%              | 100%                     |
| calendar_trap | 50%     | 100%           | 100%              | 100%                     |
| cross_company | 100%    | 100%           | 75%               | 75%                      |
| lookup        | 100%    | 100%           | 88%               | 100%                     |
| narrative     | 100%    | 67%            | 67%               | 100%                     |
| prior_year    | 50%     | 50%            | 50%               | 100%                     |
| trend         | 100%    | 100%           | 100%              | 100%                     |
| unanswerable  | 100%    | 100%           | 100%              | 100%                     |

## Failures (9)

| config | id | category | question | figures | evidence ranks | judge reason |
|---|---|---|---|---|---|---|
| fixed | q21 | calendar_trap | Compare NVIDIA's and AMD's total revenue for calendar Q3 2026. | 1/2 | [4, 1] | NVIDIA's revenue is incorrectly stated as $80,672 million instead of $115,844 million. |
| fixed | q23 | prior_year | What was NVIDIA's total revenue in fiscal 2026 Q3? | 0/1 | [4] | The system answer states a total revenue of $80,672 million for fiscal 2026 Q3, which is incorrect compared to |
| fixed+rr | q23 | prior_year | What was NVIDIA's total revenue in fiscal 2026 Q3? | 0/1 | [1] | The system answer states the total revenue as $115,844 million, which is correct for fiscal 2026 Q3, but it do |
| fixed+rr | q27 | narrative | How much did AMD pay for ZT Systems, and what did the consideration co | 4/4 | [1] | The system answer incorrectly states that the contingent consideration was settled in October 2025, while the  |
| semantic | q07 | lookup | What was Intel's gross margin percentage in Q3 2026? | 0/1 | [None] | The system answer does not provide the gross margin percentage and incorrectly focuses on operating margin ins |
| semantic | q11 | cross_company | Which of NVIDIA, AMD and Intel had the highest gross margin in its lat | 2/3 | [1, 1, None] | The system answer does not provide Intel's gross margin figure, which is necessary for a complete comparison. |
| semantic | q23 | prior_year | What was NVIDIA's total revenue in fiscal 2026 Q3? | 0/1 | [1] | The system answer states an incorrect total revenue for fiscal 2026 Q3. |
| semantic | q26 | narrative | What does NVIDIA's latest 10-Q say about selling H200 products to Chin | 1/2 | [2] | The system answer incorrectly states that NVIDIA took a $4.5 billion charge instead of the correct $0.4 billio |
| semantic+rr | q11 | cross_company | Which of NVIDIA, AMD and Intel had the highest gross margin in its lat | 2/3 | [1, 1, 1] | The system answer does not provide Intel's gross margin, which is necessary for a complete comparison. |