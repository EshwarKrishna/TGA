# Prompts I used while vibe-coding (Claude Code)

These are the prompts I typed while building this project, in order, with what each one led to. They're for the "prompts used during vibe coding" part of the write-up.

| # | Prompt (as typed) | What happened |
|---|---|---|
| 1 | "I have added a new file in Week 3 Project folder. Read it and lets brainstorm the approach for Week 3 Project" | Read the handout and compared the 6 use cases against what I could reuse from Week 2 |
| 2 | "What are all the docs required for Deal reviewer by agents" | Listed the inputs for use case 3B: deal documents, rulebooks, test documents |
| 3 | "Can we brainstorm on how to use this document or also even if we can use it" + a link to the Capital One–Discover merger agreement on SEC EDGAR | Analysed the agreement: usable, but long, and its disclosure schedules are omitted |
| 4 | "What are omitted disclosure schedules?" | Explained schedules and how an agent should escalate items that depend on them |
| 5 | "why can this project fail?" | Ten failure modes and their fixes; this led me to switch use case |
| 6 | "Then lets take a usecase which is advanced and will work for us" | Switched to 3E Code Review: real data (my own PRs), easy answer key, a real write action |
| 7 | "Yes" | Day-1 checks: fetch a PR with `gh`, pause and resume with `interrupt()`, check for a Nebius key |
| 8 | "why nebius key?" / "Lets go option 1 route" | Kept gpt-4o-mini via OpenRouter, with the model as a per-agent setting |
| 9 | "what are the next steps I need to take here?" | Listed my own to-dos: test repo, key file, samples, prompts log |
| 10 | "I want to wrap it up today." | Built the full graph, the Streamlit approval UI, the planted-bug eval, and iterations v1–v5 |

## The fixes that mattered (from the eval)

- v1 → v2: "review one function at a time" and "turn scanner hits into findings" took planted bugs from 3/10 to 8/10.
- v2 → v3: the critic confidence threshold, the vague-wording filter and the comment limits took ChipSight findings from 194 to about 15.
- v5: retry when the model answers in plain text instead of structured output. This was silently dropping whole file reviews.
