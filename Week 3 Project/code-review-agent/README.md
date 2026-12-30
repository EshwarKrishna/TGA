<div align="center">

# 🔎 PR Review Agent

**Three AI reviewers read your pull request in parallel, prove every finding against the code, and wait for your approval before anything is written.**

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-multi--agent-1C3C3C)
![LangChain](https://img.shields.io/badge/LangChain-structured_output-1C3C3C?logo=langchain&logoColor=white)
![ruff](https://img.shields.io/badge/ruff-bugs-D7FF64?logo=ruff&logoColor=black)
![bandit](https://img.shields.io/badge/bandit-security-FFC107)
![Streamlit](https://img.shields.io/badge/Streamlit-app-FF4B4B?logo=streamlit&logoColor=white)
![Model](https://img.shields.io/badge/gpt--4o--mini-via_OpenRouter-6566F1)

<!-- 📸 SCREENSHOT 1: save the app home page (Planted-bug sample selected, before Run review) as docs/screenshots/home.png -->
<img src="docs/screenshots/home.png" alt="PR Review Agent home page" width="850">

*The Gen Academy, Week 3 · Use Case 3E: Code Review Agent · LangChain + LangGraph track*

</div>

---

> My agent helps a developer review a Python pull request in a web app, replacing 30–60 minutes of line-by-line reading per PR. It finds bugs, security issues and missing tests on its own, using 5 tools (GitHub fetch, ruff, bandit, a secrets check and an evidence check). It hands off to the developer before anything is posted to GitHub. I'll know it works when it catches at least 8 of 10 planted bugs with no more than 2 false alarms.

## ✨ At a glance

| | |
|---|---|
| 📥 **Input** | A GitHub pull request (`owner/repo#number`) or a local folder of Python files |
| 🧰 **Tools first** | ruff, bandit and a secrets check scan the code before any AI reads it |
| 🧩 **Orchestrator** | Splits files into function-sized chunks and decides which reviewer reads which chunk, and why |
| 🤖 **3 specialist agents** | Bugs, security and tests reviewers run in parallel (LangGraph `Send`) and each fills in a structured form |
| ✅ **Checks** | An evidence check proves each quoted line exists; an AI critic drops vague or unsupported findings |
| ⏸️ **Human in the loop** | `interrupt()` pauses the run; you approve, edit or reject every finding |
| 🔒 **Safe writes** | Always saves a report; posts to GitHub only if approved **and** the repo is on the allow-list |
| 🏆 **Result** | **8/10 planted bugs found, 2 false alarms** on gpt-4o-mini (0 false alarms with a gpt-4.1-mini critic) |

## 🎬 See it work

| Live progress | Approve each finding | How the agent worked |
|---|---|---|
| <!-- 📸 SCREENSHOT 2: docs/screenshots/progress.png --><img src="docs/screenshots/progress.png" alt="Reviewing status with live steps" width="280"> | <!-- 📸 SCREENSHOT 3: docs/screenshots/approve.png --><img src="docs/screenshots/approve.png" alt="Approval screen with findings" width="280"> | <!-- 📸 SCREENSHOT 4: docs/screenshots/how-it-worked.png --><img src="docs/screenshots/how-it-worked.png" alt="Plan with reasons and dropped findings" width="280"> |
| *Each step reports in as it finishes* | *Severity, the exact code, what goes wrong, and approve / reject* | *Which reviewer read which chunk and why, and what the checks dropped* |

<!-- 📸 SCREENSHOT 5: save the screen after clicking Save as docs/screenshots/report.png -->
<details>
<summary><b>The saved report (nothing is posted without approval)</b></summary>
<br>
<img src="docs/screenshots/report.png" alt="Report saved and GitHub not posted message" width="850">
</details>

## 🧠 How it reviews a pull request

```mermaid
flowchart LR
    IN([PR link or folder]) --> L[Load<br/><sub>diff + files, chunks</sub>]
    L -->|can't load| STOP([Stop with a clear message])
    L --> S[Scan<br/><sub>ruff · bandit · secrets</sub>]
    S --> P[Plan<br/><sub>who reads which chunk, and why</sub>]
    P --> B[Bugs agent<br/><sub>every chunk</sub>]
    P --> SE[Security agent<br/><sub>risky chunks only</sub>]
    P --> T[Tests agent<br/><sub>once per PR</sub>]
    B --> V[Verify<br/><sub>evidence check + critic</sub>]
    SE --> V
    T --> V
    V --> R[Rank<br/><sub>merge duplicates, top 15</sub>]
    R --> H{{⏸ You approve,<br/>edit or reject}}
    H --> PUB[Publish<br/><sub>report always · GitHub if allowed</sub>]
```

- **Load:** `gh` fetches the diff and each file at the PR's head commit. Only changed lines can be reported. Files are cut into function-sized chunks of up to 30 lines.
- **Scan:** three static tools read the code without running it. 6 of the 10 planted bugs are caught here alone.
- **Plan:** the bugs reviewer reads every changed chunk, the security reviewer only chunks with a scanner hit or a risky call, and the tests reviewer looks once at the whole PR. Every decision is written down with a reason.
- **Review:** one gpt-4o-mini call per job, all at once. Each reviewer returns a form: line, exact quote, severity, the concrete trigger and a fix. Scanner hits are hints the reviewer confirms or rejects.
- **Verify:** code checks that the quote exists at (or within 3 lines of) the cited line. Then an AI critic re-judges each finding, and code drops anything under confidence 4 or with a vague trigger.
- **Rank:** duplicates from different reviewers merge into one, sorted by severity, at most 6 per file and 15 per PR.
- **Approve → Publish:** the run pauses under its `thread_id` until you decide, then resumes exactly where it stopped.

## 🧭 Agent design (the Week 3 framework)

| Framework field | This agent |
|---|---|
| Agent goal | Review a Python pull request and produce a ranked list of real problems with fixes |
| Where people use it | Streamlit web app (`app.py`) or the command line |
| Steps | load → scan → plan → 3 reviewers in parallel → evidence check + critic → rank → human approval → report / post |
| Tools | **Read:** GitHub PR fetch (`gh`), ruff, bandit, secrets check, evidence check. **Write:** post a GitHub review (needs approval) |
| Memory | LangGraph state with a checkpointer per review (thread id). The run pauses at approval and resumes exactly where it stopped. Nothing is kept between reviews. |
| Never does | Never posts without approval; never posts to a repo outside `POST_REPOS`; never runs the reviewed code (all tools are static) |
| Human in the loop | After ranking, the human approves, edits or rejects every finding. Only approved ones go into the report or to GitHub. |
| When something breaks | GitHub fetch: 3 tries with backoff, then a clear stop. Scanner crash: the review continues and the report says so. Malformed or plain-text model output: one corrective retry, then "not reviewed" is noted. Critic failure: findings are kept but marked unchecked. Posting failure: the report is still saved. |
| How I know it worked | Planted-bug score from the answer key, plus two known bugs in my real Week 2 code |

## 🐞 The planted-bug test

`samples/planted_bugs/invoices` has **10 bugs planted on purpose** (5 security, 5 logic) and 3 clean functions, with an answer key in `answer_key.json`.

| # | Planted bug | Where | Who flags it |
|---|---|---|---|
| P1 | Amount regex misses `$1.5M`, one decimal and negatives | billing.py:6–11 | bugs reviewer |
| P2 | `average_invoice([])` divides by zero | billing.py:14–15 | bugs reviewer |
| P3 | Page 1 skips the first 20 items | billing.py:18–21 | missed by every version |
| P4 | Mutable default list leaks between calls | billing.py:24–26 | ruff B006 + bugs reviewer |
| P5 | SQL built with an f-string | billing.py:32 | bandit B608 |
| P6 | Any database error returns a total of 0.0 | billing.py:34–35 | ruff BLE001 |
| P7 | Hard-coded payments API key | exports.py:9 | secrets check (bandit missed it) |
| P8 | Path traversal: `../../etc/passwd` escapes the folder | exports.py:12–14 | missed by every version |
| P9 | `pickle.loads` on a customer upload | exports.py:17–19 | bandit B301 |
| P10 | Filename passed to a `shell=True` command | exports.py:22–23 | bandit B602 |

## 📊 Evaluation

Two test sets: the planted bugs above, and my real Week 2 ChipSight PR (`EshwarKrishna/TGA#1`) with 2 bugs I already knew about. Each row is one run, so treat ±1 as noise.

| Version | What changed | Models | Planted found | False alarms | ChipSight findings | ChipSight time |
|---|---|---|---|---|---|---|
| v1 | 3 reviewers read whole files | gpt-4o-mini | 3/10 | 0 | 19 | 19 s |
| v2 | One function at a time; scanner hits become findings | gpt-4o-mini | **8/10** | 2 | 194 | 297 s |
| v3 | Critic threshold, vague filter, comment limits | gpt-4o-mini | 6/10 | 1 | 15 | 315 s |
| v3b | Same, stronger critic | critic gpt-4.1-mini | 7/10 | **0** | 13 | 300 s |
| v4 | Same, stronger model everywhere | gpt-4.1-mini | 7/10 | **0** | 15 | **39 s** |
| **🏆 v5** | Retry when the model answers in plain text | gpt-4o-mini | **8/10** | 2 | 14 | 292 s |

**What I learned**

1. **Small inputs beat whole files.** Reviewing one function at a time took recall from 3/10 to 8/10.
2. **Scanners are better evidence than the LLM.** Turning their hits into findings stopped the model from "forgetting" them.
3. **Recall brings noise.** 194 findings on real code came back down to about 15 with the critic, the vague filter and the limits.
4. **Silent failures were the worst bug.** A plain-text reply returned `None`, and a whole file's review vanished with no error. v5's retry fixed it.
5. **A stronger model helped speed and precision, not recall.** gpt-4.1-mini gave 0 false alarms and ran 7× faster, but didn't find more bugs.

Full details are in [`eval/RESULTS.md`](eval/RESULTS.md).

## 🚀 Run it

```bash
uv sync
cp .env.example .env            # add OPENROUTER_API_KEY (LangSmith optional)
gh auth login                   # GitHub access comes from the gh CLI
uv run streamlit run app.py     # web app; opens on the Planted-bug sample
```

From the terminal, or to score it:

```bash
uv run pr-review-agent --pr "EshwarKrishna/TGA#1"                       # approve each finding in the terminal
uv run pr-review-agent --folder samples/planted_bugs/invoices --approve-all
uv run python eval/run_eval.py --label my-run                          # score against the answer key
```

> [!TIP]
> Each agent's model is a setting: `MODEL_BUGS`, `MODEL_SECURITY`, `MODEL_TESTS`, `MODEL_CRITIC` (default `openai/gpt-4o-mini`). For example, `MODEL_CRITIC=openai/gpt-4.1-mini` gave 0 false alarms on the planted set.

> [!IMPORTANT]
> Posting to GitHub is off by default. To allow it, set `POST_REPOS=owner/sandbox-repo`. Even then, only the findings you approve are posted.

## 🗂️ Project layout

```
├── app.py                       # Streamlit app: live progress, approval screen, "How the agent worked"
├── src/pr_review_agent/
│   ├── config.py                # per-agent models, limits, POST_REPOS
│   ├── sources.py               # PR or folder → changed lines + function-sized chunks
│   ├── scanners.py              # ruff, bandit, secrets check (a crash never stops a review)
│   ├── reviewers.py             # prompts, structured forms, critic, one corrective retry
│   ├── evidence.py              # does the quoted code exist at the cited line?
│   ├── graph.py                 # LangGraph: plan, parallel reviewers, verify, rank, interrupt, publish
│   └── cli.py                   # the same flow in a terminal
├── samples/planted_bugs/        # 10 planted bugs + answer_key.json
├── eval/
│   ├── run_eval.py              # scores a run against the answer key and ChipSight
│   ├── RESULTS.md               # iteration history v1–v5
│   └── results/                 # one JSON per version
├── spikes/                      # day-1 checks: interrupt/resume, reviewers, an automated app test
├── docs/
│   ├── sample-reports/          # real reports from the planted sample and the ChipSight PR
│   ├── walkthrough/index.html   # visual, line-by-line code walkthrough (download and open in a browser)
│   └── screenshots/             # images used in this README
└── PROMPTS.md                   # the prompts I used while vibe coding
```

## ⚠️ Known limits

- Python only; at most 12 files per PR.
- On real code, roughly half of the remaining findings are "could crash on malformed input" for internal data. The approval step is where these get rejected.
- No version caught the pagination off-by-one (P3), the path traversal (P8), or ChipSight's `NUM_RE` gap. All three need reasoning about values the code never shows.
- The tests reviewer suggests tests but doesn't run them, so coverage isn't measured.
- The vague-trigger filter is too strict: "can lead to unexpected behavior when the function is called multiple times" has hedging words and no number or quoted value, so the real mutable-default bug (P4) was dropped in one run.
- Reviewers can misuse the reject list: in one run the bugs reviewer listed ruff's B006 hit as "rejected" while describing it as a real problem, so the scanner finding for P4 was dropped too.
- Possible fixes, not applied yet: count phrases like "multiple times" or "called twice" as concrete, and accept a rejection only when its reason says why the hit isn't a problem.
- Nebius Token Factory isn't used. Each agent's model is a setting, but the connection is fixed to OpenRouter in `config.py`, so using Nebius would need a small code change.

## 🛠️ Built with

LangGraph (`Send`, `interrupt`, `InMemorySaver`) · LangChain (structured output) · Pydantic · ruff · bandit · GitHub CLI · OpenRouter (`gpt-4o-mini`, plus `gpt-4.1-mini` in evals) · Streamlit · uv · built with help from Claude Code
