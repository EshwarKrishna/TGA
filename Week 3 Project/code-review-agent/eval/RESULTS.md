# Evaluation results

Two test sets, run with `uv run python eval/run_eval.py --label <name>`:

- **Planted bugs**: `samples/planted_bugs/invoices` has 10 bugs planted on purpose (5 security, 5 logic) plus 3 clean functions. The answer key is `samples/planted_bugs/answer_key.json`. A finding counts as a match if it is in the right file within the bug's line range (±1). Any other non-test finding counts as a false alarm.
- **ChipSight (real code)**: PR EshwarKrishna/TGA#1, the Week 2 project. It has 2 real bugs I already knew about: `NUM_RE` misses "$1,328M" (graph.py:426), and the calculator allows `**`, so `9**9**9**9` hangs the app (graph.py:225–237). Its "false alarms" are an upper bound, because some may be real issues I didn't know about.

Each row is a **single run**. LLM output varies between runs, so treat a difference of ±1 as noise.

| Version | What changed | Models | Planted found | Planted false alarms | ChipSight known bugs | ChipSight other findings | ChipSight time |
|---|---|---|---|---|---|---|---|
| v1 | 3 reviewers read whole files, then evidence check and critic | all gpt-4o-mini | 3/10 | 0 | 1/2 | 19 | 19s |
| v2 | Review one function at a time; scanner hits become findings; secrets check; fixed duplicate merge; softer critic | all gpt-4o-mini | **8/10** | 2 | 1/2 | **194** | 297s |
| v3 | Critic confidence ≥4, vague-trigger filter, max 6 per file and 15 per PR | all gpt-4o-mini | 6/10 | 1 | 0/2 | 15 (limit) | 315s |
| v3b | Same, with a stronger critic | critic gpt-4.1-mini | 7/10 | **0** | 1/2 | 13 | 300s |
| v4 | Same, stronger model everywhere | all gpt-4.1-mini | 7/10 | **0** | 0/2 | 15 (limit) | **39s** |
| v5 | Retry when the model answers in plain text instead of structured output (this was silently losing whole reviews) | all gpt-4o-mini | **8/10** | 2 | 1/2 | 14 | 292s |

## What I learned

1. **Small inputs beat whole files.** With whole files, gpt-4o-mini missed obvious bugs (3/10). Reviewing one function at a time, plus the module's imports and constants, raised that to 8/10.
2. **Scanners are better evidence than the LLM.** bandit catches pickle, shell=True and SQL strings every time. Turning their hits into findings, unless a reviewer explicitly rejects them with a reason, stopped the LLM from "forgetting" them.
3. **Better recall brought more noise.** Per-function review on real code produced 194 findings. The critic, a confidence threshold, a vague-wording filter and the comment limits brought it back to about 15. Most of what's left is "could crash if the input is malformed" on internal data.
4. **Silent failures were the worst bug.** Sometimes gpt-4o-mini replied in plain text instead of calling the output function. That returned `None`, so a whole file's review disappeared without an error. The retry in v5 fixed this.
5. **The model mattered for speed and precision, less for recall.** gpt-4.1-mini gave 0 false alarms on the planted set and ran ChipSight in 39s instead of about 5 minutes. It didn't find more bugs. Switching is one setting (`MODEL_BUGS=...` etc.), so the default stays gpt-4o-mini.
6. **Hardest to catch:** the pagination off-by-one (P3), path traversal through `Path / filename` (P8), and ChipSight's `NUM_RE` gap. All three need reasoning about values the code never shows, e.g. "what does page 1 mean?" or "what does `$1,328M` look like?". No version caught P3 or P8.
