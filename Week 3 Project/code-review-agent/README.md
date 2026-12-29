# PR Review Agent

The Gen Academy · Week 3 · Use case 3E (Code Review Agent) · LangChain + LangGraph track

> My agent helps a developer review a Python pull request in a web app, replacing 30–60 minutes of line-by-line reading per PR. It finds bugs, security issues and missing tests on its own, using 5 tools (GitHub fetch, ruff, bandit, a secrets check and an evidence check). It hands off to the developer before anything is posted to GitHub. I'll know it works when it catches at least 8 of 10 planted bugs with no more than 2 false alarms. Current result: 8/10 with 2 false alarms on gpt-4o-mini; see [eval/RESULTS.md](eval/RESULTS.md).

## How it works

```
PR link or folder
   │
 load ──► scan (ruff · bandit · secrets) ──► plan (orchestrator)
                                               │  one job per function-sized chunk:
                                               │  bugs on every chunk, security only on risky chunks,
                                               │  tests once per PR
                         ┌─────────────────────┼─────────────────────┐
                      bugs agent          security agent         tests agent      (in parallel, LangGraph Send)
                         └─────────────────────┼─────────────────────┘
                                             verify
                     evidence check: the quoted code must exist on (or within 3 lines of) the cited line
                     critic: a second model re-checks each finding; drops it if the trigger is vague,
                             intended or already handled; scanner hits become findings unless rejected
                                               │
                                             rank: merge duplicates, sort by severity, max 6 per file / 15 per PR
                                               │
                                         ⏸ human (interrupt): approve / edit / reject each finding
                                               │
                                           publish: always save a Markdown report;
                                                    post to GitHub only if approved AND the repo is allow-listed
```

| Framework field | This agent |
|---|---|
| Agent goal | Review a Python pull request and produce a ranked list of real problems with fixes |
| Where people use it | Streamlit web app (`app.py`) or the command line |
| Steps | load → scan → plan → 3 reviewers in parallel → evidence check + critic → rank → human approval → report / post |
| Tools | **Read:** GitHub PR fetch (`gh`), ruff, bandit, secrets check, evidence check. **Write:** post a GitHub review (needs approval) |
| Memory | LangGraph state with a checkpointer per review (thread id). The run pauses at approval and resumes exactly where it stopped. Nothing is kept between reviews. |
| Never does | Never posts without approval; never posts to a repo outside `POST_REPOS`; never runs the reviewed code (all tools are static) |
| Human in the loop | After ranking, the human approves, edits or rejects every finding. Only approved ones go into the report or to GitHub. |
| When something breaks | GitHub fetch: retry with backoff, then stop with a clear message. A scanner crash: the review continues without it, and the report says so. Malformed or plain-text model output: one corrective retry, then "not reviewed" is noted. Critic failure: findings are kept but marked unchecked. Posting failure: the report is still saved. |
| How I know it worked | Planted-bug score from the answer key (8/10 found, 2 false alarms), plus the known ChipSight bugs |

## Run it

```bash
uv sync
cp .env.example .env          # add OPENROUTER_API_KEY (falls back to the Week 2 key file if missing)
uv run streamlit run app.py   # web app
uv run pr-review-agent --pr "EshwarKrishna/TGA#1"                    # terminal, approve each finding
uv run pr-review-agent --folder samples/planted_bugs/invoices --approve-all
uv run python eval/run_eval.py --label my-run                       # score against the answer key
```

GitHub access uses your `gh` login. To allow posting, set `POST_REPOS=owner/sandbox-repo` in `.env`.

Models are set per agent: `MODEL_BUGS`, `MODEL_SECURITY`, `MODEL_TESTS`, `MODEL_CRITIC`. The default for all of them is `openai/gpt-4o-mini` via OpenRouter.

## Files

| File | What it does |
|---|---|
| `src/pr_review_agent/sources.py` | Fetches a PR (diff + files at the PR's head commit) or a folder; splits files into function-sized chunks |
| `src/pr_review_agent/scanners.py` | ruff, bandit and the secrets check; a crash becomes `ok=False` instead of an exception |
| `src/pr_review_agent/reviewers.py` | Prompts and output schemas for the bugs, security and tests reviewers and the critic, plus retry |
| `src/pr_review_agent/evidence.py` | Checks that the quoted code really exists at the cited line, and corrects the line number if it's nearby |
| `src/pr_review_agent/graph.py` | The LangGraph state machine: plan, parallel reviewers, verify, rank, interrupt, publish |
| `app.py` | Streamlit UI with the approval screen and a "How the agent worked" tab |
| `eval/run_eval.py`, `eval/RESULTS.md` | Scoring against the answer key, and the iteration history |
| `samples/planted_bugs/` | 10 planted bugs and the answer key |
| `docs/sample-reports/` | Example reports from the ChipSight PR and the planted-bug sample |

## Known limits

- Python only; at most 12 files per PR.
- On real code, roughly half of the remaining findings are "could crash on malformed input" for internal data. The human approval step is where these get rejected.
- No version caught the pagination off-by-one, the `Path / filename` path traversal, or ChipSight's `NUM_RE` gap.
- The test reviewer suggests tests, but doesn't run them, so coverage isn't measured.
- The vague-trigger filter is too strict. A real bug described as "can lead to unexpected behavior when the function is called multiple times" has hedging words and no number or quoted value, so it's dropped. That's how the mutable default (P4) was lost in one run.
- Reviewers can misuse the reject list. In one run the bugs reviewer put ruff's B006 hit (line 24) on its "rejected scanner hits" list while describing it as a real problem, and the agent trusted the rejection, so the scanner finding for P4 was dropped too.
- Possible fixes, not applied yet: count phrases like "multiple times" or "called twice" as concrete, and accept a rejection only when its reason says why the hit isn't a problem.
- Nebius Token Factory isn't used. The handout allows it for at least one model call; every agent uses gpt-4o-mini through OpenRouter. Each agent's model is already a setting, but the connection is fixed to OpenRouter in `config.py`, so using Nebius would need a small code change.
