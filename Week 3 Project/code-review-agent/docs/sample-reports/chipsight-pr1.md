# Code review: EshwarKrishna/TGA#1: Week2 chipsight

15 findings after checks, 15 approved by the reviewer, 135 dropped by the evidence check or critic. Took 289s.

| Severity | Count |
|---|---|
| high | 15 |

## Approved findings

### F1 [high] Potential None value for model
`Week 2 Project/eval/run_eval.py:61` (bugs)

```python
     llm = config.get_llm(temperature=0, model=config.JUDGE_MODEL if hasattr(config, "JUDGE_MODEL") else None)
```

**What goes wrong:** If config.JUDGE_MODEL is not defined, llm could be None, leading to an AttributeError when invoking methods on llm.

**Fix:** Ensure that config.JUDGE_MODEL is always defined or handle the None case appropriately.

### F2 [high] Invocation on None object
`Week 2 Project/eval/run_eval.py:63` (bugs)

```python
     j: Judgement = llm.with_structured_output(Judgement, method="function_calling").invoke([
```

**What goes wrong:** If llm is None, this line will raise an AttributeError when trying to call with_structured_output.

**Fix:** Add a check to ensure llm is not None before invoking methods on it.

### F3 [high] Potential KeyError on missing keys
`Week 2 Project/eval/run_eval.py:88` (bugs)

```python
if m["fiscal_year"] == e["fiscal_year"] and m["fiscal_quarter"] == e["fiscal_quarter"] and e["text"] in h["text"]:
```

**What goes wrong:** Calling evidence_ranks with hits or evidence missing 'fiscal_year', 'fiscal_quarter', or 'text' keys.

**Fix:** Add checks to ensure keys exist in 'm' and 'e' before accessing them.

### F4 [high] Potential injection vulnerability
`Week 2 Project/eval/run_eval.py:98` (security)

```python
        res = answer_question(q["question"], strategy=strategy, rerank=rerank)
```

**What goes wrong:** If `q['question']` contains malicious input, it could lead to code execution or data leakage.

**Fix:** Sanitize or validate `q['question']` before passing it to `answer_question`.

### F5 [high] Potential crash on missing questions.json
`Week 2 Project/eval/run_eval.py:184` (bugs, security)

```python
    questions = json.loads((EVAL_DIR / "questions.json").read_text())[: args.limit]
```

**What goes wrong:** Running the script without questions.json file present

**Fix:** Add a check to ensure questions.json exists before loading.

### F6 [high] Missing environment variable handling
`Week 2 Project/src/chip_10k_rag/config.py:34` (bugs, security)

```python
if not value:
```

**What goes wrong:** If the environment variable is not set, a RuntimeError is raised when calling require()

**Fix:** Consider providing a default value or handling the error more gracefully.

### F7 [high] Potential crash due to missing API key
`Week 2 Project/src/chip_10k_rag/config.py:44` (bugs)

```python
api_key=require("OPENROUTER_API_KEY"),
```

**What goes wrong:** If 'OPENROUTER_API_KEY' is not set, it raises a RuntimeError when get_embeddings() is called.

**Fix:** Ensure that the API key is set before calling get_embeddings() or handle the error gracefully.

### F8 [high] Potential crash due to missing API key
`Week 2 Project/src/chip_10k_rag/config.py:47` (bugs, security)

```python
api_key=require("OPENAI_API_KEY")
```

**What goes wrong:** If 'OPENAI_API_KEY' is not set, it raises a RuntimeError when get_embeddings() is called.

**Fix:** Ensure that the API key is set before calling get_embeddings() or handle the error gracefully.

### F9 [high] Potential crash due to missing API key
`Week 2 Project/src/chip_10k_rag/config.py:55` (bugs)

```python
api_key=require("OPENROUTER_API_KEY"),
```

**What goes wrong:** If 'OPENROUTER_API_KEY' is not set, it raises a RuntimeError when get_llm() is called.

**Fix:** Ensure that the API key is set before calling get_llm() or handle the error gracefully.

### F10 [high] Unclear error message for unknown ticker
`Week 2 Project/src/chip_10k_rag/graph.py:80` (bugs)

```python
        return None, f"{ticker} is not in the corpus (only NVIDIA, AMD and Intel 10-Qs are indexed)"
```

**What goes wrong:** Calling resolve_filters with an unknown ticker like 'XYZ'

**Fix:** Provide a clearer error message indicating valid tickers.

### F11 [high] Potential for incorrect responses
`Week 2 Project/src/chip_10k_rag/graph.py:188` (bugs)

```python
ANSWER_PROMPT = """You are a financial analyst assistant. Answer ONLY from the numbered SEC 10-Q excerpts provided.
```

**What goes wrong:** If the SEC 10-Q excerpts do not contain the required figures or information, the assistant may provide incomplete or misleading answers.

**Fix:** Add checks to ensure all required data is present before responding.

### F12 [high] Use of eval() can execute arbitrary code
`Week 2 Project/src/chip_10k_rag/graph.py:237` (security)

```python
        value = eval(compile(tree, "<calc>", "eval"), {"__builtins__": {}}, {})
```

**What goes wrong:** Passing a malicious expression like '__import__("os").system("ls")' to calculate()

**Fix:** Use ast.literal_eval() instead of eval() to safely evaluate expressions.

### F13 [high] Regex may miss valid company tickers
`Week 2 Project/src/chip_10k_rag/graph.py:290` (bugs)

```python
if tk not in searched and re.search(pat, state["question"], re.I):
```

**What goes wrong:** Input question does not contain a company ticker but matches a pattern.

**Fix:** Ensure that the regex patterns account for all valid ticker formats.

### F14 [high] Potential crash on invalid input
`Week 2 Project/src/chip_10k_rag/graph.py:364` (bugs)

```python
    new: QueryPlan = planner.invoke([SystemMessage(PLAN_PROMPT), HumanMessage(prompt)])
```

**What goes wrong:** If 'state['question']' or 'state['grade'].get('missing')' is None, it may cause a crash when invoking planner.

**Fix:** Add checks to ensure 'state['question']' and 'state['grade'].get('missing')' are not None before invoking planner.

### F15 [high] Potential IndexError from out-of-bounds access
`Week 2 Project/src/chip_10k_rag/graph.py:403` (bugs)

```python
    cited = sorted({int(n) for n in re.findall(r"\[(\d+)\]", answer) if 0 < int(n) <= len(hits)})
```

**What goes wrong:** If 'answer' contains a number greater than the length of 'hits', it will cause an IndexError when accessing 'hits[n - 1]'.

**Fix:** Ensure 'n' is within the bounds of 'hits' before accessing it.

## Lower-priority findings (over the comment limit, not posted)

- [high] `Week 2 Project/src/chip_10k_rag/graph.py:409` Potential infinite loop if tool calls are always present
- [high] `Week 2 Project/src/chip_10k_rag/graph.py:513` Default question may lead to incorrect answers
- [high] `Week 2 Project/src/chip_10k_rag/graph.py:514` Potential failure if answer_question fails
- [high] `Week 2 Project/src/chip_10k_rag/retrieval.py:64` JSON decoding may fail
- [high] `Week 2 Project/src/chip_10k_rag/retrieval.py:68` Missing API key handling
- [high] `Week 2 Project/src/chip_10k_rag/retrieval.py:100` IndexError on out-of-bounds access
- [high] `Week 2 Project/ui_theme.py:201` Potential KeyError on missing keys
- [high] `Week 2 Project/app.py:16` Potential XSS vulnerability
- [high] `Week 2 Project/app.py:48` Potential XSS vulnerability
- [high] `Week 2 Project/app.py:57` Potential XSS vulnerability
- [high] `Week 2 Project/app.py:62` Potential XSS vulnerability
- [high] `Week 2 Project/app.py:95` Potential XSS vulnerability
- [high] `Week 2 Project/app.py:101` Potential XSS vulnerability
- [high] `Week 2 Project/app.py:107` Potential XSS vulnerability
- [high] `Week 2 Project/app.py:128` Potential XSS vulnerability with user input
- [high] `Week 2 Project/app.py:162` Catching broad exceptions can hide errors
- [high] `Week 2 Project/src/chip_10k_rag/ingest.py:131` Potentially incorrect table size handling
- [high] `Week 2 Project/src/chip_10k_rag/ingest.py:218` Catching broad exceptions can hide errors
- [high] `Week 2 Project/src/chip_10k_rag/ingest.py:240` build_chunks may return None
- [high] `Week 2 Project/src/chip_10k_rag/ingest.py:245` KeyError if 'metadata' or 'tokens' is missing
- [high] `Week 2 Project/src/chip_10k_rag/parsing.py:37` Invalid character handling
- [medium] `Week 2 Project/eval/run_eval.py:62` Empty sources list handling
- [medium] `Week 2 Project/eval/run_eval.py:80` Edge case handling for empty hits or evidence
- [medium] `Week 2 Project/eval/run_eval.py:100` Broad exception handling
- [medium] `Week 2 Project/eval/run_eval.py:129` Potential exception from `judge` function
- [medium] `Week 2 Project/eval/run_eval.py:185` IndexError on malformed configs input
- [medium] `Week 2 Project/eval/run_eval.py:194` evaluate_one may raise exceptions
- [medium] `Week 2 Project/eval/run_eval.py:210` Potential KeyError if columns are missing
- [medium] `Week 2 Project/src/chip_10k_rag/config.py:26` Default value may lead to incorrect provider
- [medium] `Week 2 Project/src/chip_10k_rag/config.py:27` Default model may not meet user expectations
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:17` Hardcoded CLI example may mislead users
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:41` Hardcoded company names may become outdated
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:42` Regex patterns may miss variations
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:57` Potential for invalid query format
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:102` Ambiguous error message for uncovered calendar
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:116` Missing validation for evidence list
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:121` No validation for verdict values
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:138` Potential regex replacement issue
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:195` Risk of incorrect calculations
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:208` Missing validation for question key
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:210` Missing validation for rerank key
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:258` Potential KeyError on missing keys
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:260` Potential KeyError on missing keys
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:291` Appending tasks without validation
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:292` Logic may skip necessary task creation
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:318` Potentially missing results due to over-tight filters
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:336` Potential NoneType access
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:338` Possible failure if llm() returns None
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:349` Logic error in verdict evaluation
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:367` Possible None handling issue
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:388` Potentially missing context in messages
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:392` Possible incorrect handling of unsupported numbers
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:438` Regex may incorrectly remove valid data
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:440` Potentially missing numbers from calculations
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:461` Potential NoneType access
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:473` KeyError on missing 'plan' or 'tasks'
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:477` KeyError on missing 'grade' or 'verdict'
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:484` Potential failure if State is not defined
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:502` Missing validation for question input
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:505` Potential KeyError if out structure is unexpected
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:516` Missing handling for missing grade
- [medium] `Week 2 Project/src/chip_10k_rag/graph.py:519` Assumes sources is always a list
- [medium] `Week 2 Project/src/chip_10k_rag/ingest.py:51` Potential failure on empty manifest
- [medium] `Week 2 Project/src/chip_10k_rag/ingest.py:57` KeyError on missing 'ticker' key
- [medium] `Week 2 Project/src/chip_10k_rag/ingest.py:59` KeyError on missing 'form_type' key
- [medium] `Week 2 Project/src/chip_10k_rag/ingest.py:61` KeyError on missing 'fiscal_quarter' key
- [medium] `Week 2 Project/src/chip_10k_rag/ingest.py:84` Potential KeyError on missing meta keys
- [medium] `Week 2 Project/src/chip_10k_rag/ingest.py:85` Empty blocks may cause unexpected behavior
- [medium] `Week 2 Project/src/chip_10k_rag/ingest.py:115` Potential IndexError on empty merged list
- [medium] `Week 2 Project/src/chip_10k_rag/ingest.py:136` Off-by-one error in table splitting
- [medium] `Week 2 Project/src/chip_10k_rag/ingest.py:151` Insufficient token check for content
- [medium] `Week 2 Project/src/chip_10k_rag/ingest.py:180` Low token threshold for pending text
- [medium] `Week 2 Project/src/chip_10k_rag/ingest.py:195` Potential NoneType dereference
- [medium] `Week 2 Project/src/chip_10k_rag/ingest.py:200` Unclear handling of chunking strategy
- [medium] `Week 2 Project/src/chip_10k_rag/ingest.py:204` Possible KeyError on missing 'text' key
- [medium] `Week 2 Project/src/chip_10k_rag/ingest.py:248` max(toks) may raise ValueError on empty list
- [medium] `Week 2 Project/src/chip_10k_rag/ingest.py:250` upsert may fail if chunks is empty
- [medium] `Week 2 Project/src/chip_10k_rag/parsing.py:107` IndexError on empty size_chars
- [medium] `Week 2 Project/src/chip_10k_rag/retrieval.py:23` Regex misses certain valid tokens
- [medium] `Week 2 Project/src/chip_10k_rag/retrieval.py:26` Potential regex denial of service
- [medium] `Week 2 Project/src/chip_10k_rag/retrieval.py:72` Potential KeyError in namespaces
- [medium] `Week 2 Project/src/chip_10k_rag/retrieval.py:76` Possible None return from similarity search
- [medium] `Week 2 Project/src/chip_10k_rag/retrieval.py:86` IndexError if ranked is shorter than k
- [medium] `Week 2 Project/ui_theme.py:46` Gradient may not display correctly
- [medium] `Week 2 Project/ui_theme.py:167` Potential IndexError with empty stats
- [medium] `Week 2 Project/ui_theme.py:203` Possible NoneType error
- [medium] `Week 2 Project/ui_theme.py:211` Potential KeyError on missing 'timings'
- [medium] `Week 2 Project/ui_theme.py:223` KeyError if 'unsupported_numbers' is missing
- [medium] `Week 2 Project/ui_theme.py:225` KeyError if 'calculations' is missing
- [low] `Week 2 Project/src/chip_10k_rag/ingest.py:36` Hardcoded directory structure

## Test coverage

Overall, the test coverage for this change is minimal, with only one test file present and several critical functions untested.

## How the agent worked

**Plan:**
- bugs → `Week 2 Project/app.py` (lines 1-25)
- security → `Week 2 Project/app.py` (lines 1-25: uses markdown(, unsafe_allow_html)
- bugs → `Week 2 Project/app.py` (lines 26-43)
- security → `Week 2 Project/app.py` (lines 26-43: uses open()
- bugs → `Week 2 Project/app.py` (lines 47-69)
- security → `Week 2 Project/app.py` (lines 47-69: uses markdown(, unsafe_allow_html)
- bugs → `Week 2 Project/app.py` (lines 73-91)
- bugs → `Week 2 Project/app.py` (lines 94-123)
- security → `Week 2 Project/app.py` (lines 94-123: uses markdown(, unsafe_allow_html)
- bugs → `Week 2 Project/app.py` (lines 127-151)
- security → `Week 2 Project/app.py` (lines 127-151: uses markdown(, unsafe_allow_html)
- bugs → `Week 2 Project/app.py` (lines 153-173)
- security → `Week 2 Project/app.py` (lines 153-173: uses markdown(, unsafe_allow_html)
- bugs → `Week 2 Project/eval/run_eval.py` (lines 1-30)
- security → `Week 2 Project/eval/run_eval.py` (lines 1-30: uses eval)
- bugs → `Week 2 Project/eval/run_eval.py` (lines 32-57)
- security → `Week 2 Project/eval/run_eval.py` (lines 32-57: uses compile, eval)
- bugs → `Week 2 Project/eval/run_eval.py` (lines 60-77)
- bugs → `Week 2 Project/eval/run_eval.py` (lines 80-92)
- bugs → `Week 2 Project/eval/run_eval.py` (lines 95-136)
- security → `Week 2 Project/eval/run_eval.py` (lines 95-136: uses eval)
- bugs → `Week 2 Project/eval/run_eval.py` (lines 140-165)
- bugs → `Week 2 Project/eval/run_eval.py` (lines 168-174)
- bugs → `Week 2 Project/eval/run_eval.py` (lines 177-226)
- security → `Week 2 Project/eval/run_eval.py` (lines 177-226: uses eval, open()
- bugs → `Week 2 Project/eval/run_eval.py` (lines 229-230)
- bugs → `Week 2 Project/src/chip_10k_rag/config.py` (lines 1-29)
- security → `Week 2 Project/src/chip_10k_rag/config.py` (lines 1-29: uses getenv)
- bugs → `Week 2 Project/src/chip_10k_rag/config.py` (lines 32-57)
- security → `Week 2 Project/src/chip_10k_rag/config.py` (lines 32-57: uses getenv)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 1-30)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 32-52)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 56-69)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 72-113)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 116-139)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 142-154)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 157-186)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 188-203)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 207-226)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 229-254)
- security → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 229-254: 1 scanner hits; uses compile, eval)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 257-266)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 270-304)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 307-331)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 334-352)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 355-371)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 374-406)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 409-431)
- security → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 409-431: uses compile)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 434-456)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 459-480)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 483-509)
- security → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 483-509: uses compile)
- bugs → `Week 2 Project/src/chip_10k_rag/graph.py` (lines 512-521)
- bugs → `Week 2 Project/src/chip_10k_rag/ingest.py` (lines 1-30)
- bugs → `Week 2 Project/src/chip_10k_rag/ingest.py` (lines 32-52)
- bugs → `Week 2 Project/src/chip_10k_rag/ingest.py` (lines 55-75)
- bugs → `Week 2 Project/src/chip_10k_rag/ingest.py` (lines 79-102)
- bugs → `Week 2 Project/src/chip_10k_rag/ingest.py` (lines 105-126)
- bugs → `Week 2 Project/src/chip_10k_rag/ingest.py` (lines 129-141)
- bugs → `Week 2 Project/src/chip_10k_rag/ingest.py` (lines 144-190)
- bugs → `Week 2 Project/src/chip_10k_rag/ingest.py` (lines 194-207)
- bugs → `Week 2 Project/src/chip_10k_rag/ingest.py` (lines 210-227)
- security → `Week 2 Project/src/chip_10k_rag/ingest.py` (lines 210-227: 1 scanner hits)
- bugs → `Week 2 Project/src/chip_10k_rag/ingest.py` (lines 230-256)
- security → `Week 2 Project/src/chip_10k_rag/ingest.py` (lines 230-256: uses open()
- bugs → `Week 2 Project/src/chip_10k_rag/parsing.py` (lines 1-23)
- security → `Week 2 Project/src/chip_10k_rag/parsing.py` (lines 1-23: uses compile)
- bugs → `Week 2 Project/src/chip_10k_rag/parsing.py` (lines 26-48)
- bugs → `Week 2 Project/src/chip_10k_rag/parsing.py` (lines 51-79)
- bugs → `Week 2 Project/src/chip_10k_rag/parsing.py` (lines 82-152)
- bugs → `Week 2 Project/src/chip_10k_rag/parsing.py` (lines 155-157)
- bugs → `Week 2 Project/src/chip_10k_rag/retrieval.py` (lines 1-27)
- security → `Week 2 Project/src/chip_10k_rag/retrieval.py` (lines 1-27: uses compile)
- bugs → `Week 2 Project/src/chip_10k_rag/retrieval.py` (lines 30-57)
- bugs → `Week 2 Project/src/chip_10k_rag/retrieval.py` (lines 58-86)
- security → `Week 2 Project/src/chip_10k_rag/retrieval.py` (lines 58-86: uses open()
- bugs → `Week 2 Project/src/chip_10k_rag/retrieval.py` (lines 88-103)
- bugs → `Week 2 Project/src/chip_10k_rag/retrieval.py` (lines 105-141)
- bugs → `Week 2 Project/src/chip_10k_rag/retrieval.py` (lines 144-146)
- bugs → `Week 2 Project/ui_theme.py` (lines 1-19)
- bugs → `Week 2 Project/ui_theme.py` (lines 21-135)
- bugs → `Week 2 Project/ui_theme.py` (lines 138-163)
- bugs → `Week 2 Project/ui_theme.py` (lines 166-191)
- bugs → `Week 2 Project/ui_theme.py` (lines 194-207)
- bugs → `Week 2 Project/ui_theme.py` (lines 210-226)
- tests → `*` (9 changed code files)
- skip Week 2 Project/src/chip_10k_rag/__init__.py: trivial package file
- no security review for Week 2 Project/ui_theme.py: no risky calls and no scanner hits

**Tools:** ruff ok, bandit ok, secrets ok

**Scanner hits judged not real:**
- Week 2 Project/app.py: B307 line 127: input is whitelisted by an AST check
- Week 2 Project/app.py: B307 line 143: input is whitelisted by an AST check
- Week 2 Project/app.py: BLE001 line 162: Do not catch blind exception: `Exception`
- Week 2 Project/eval/run_eval.py: No scanner hits on changed lines.
- Week 2 Project/src/chip_10k_rag/graph.py: B307 line 237: eval() is used but can be replaced with ast.literal_eval for safety.
- Week 2 Project/src/chip_10k_rag/ingest.py: BLE001 line 218: catching broad exceptions can lead to silent failures
- Week 2 Project/src/chip_10k_rag/ingest.py: B110 line 218: broad 'except' that returns or shows an error message on purpose
- Week 2 Project/src/chip_10k_rag/parsing.py: PLE2515 line 37: Invalid unescaped character zero-width-space, use "\u200B" instead

**Problems during the run:**
- bugs reviewer on Week 2 Project/app.py failed: RuntimeError: bugs: no structured answer after a retry
- bugs reviewer on Week 2 Project/eval/run_eval.py failed: ValidationError: 13 validation errors for FileReview
findings.0.severity
  Field required [type=missing, input_value={'line': 101, 'quote': '        res, error = {'}, input_type=dict]
    For further information visit

**Not reviewed (31 files):** .gitignore (not Python); Week 2 Project/.env.example (not Python); Week 2 Project/.gitignore (not Python); Week 2 Project/.python-version (not Python); Week 2 Project/.streamlit/config.toml (not Python); Week 2 Project/README.md (not Python); Week 2 Project/data/chunks/fixed.jsonl (not Python); Week 2 Project/data/chunks/semantic.jsonl (not Python); Week 2 Project/data/manifest.json (not Python); Week 2 Project/data/raw/amd-20260328.html (not Python); Week 2 Project/data/raw/amd-20260627.html (not Python); Week 2 Project/data/raw/amd-20260926.html (not Python); Week 2 Project/data/raw/intc-20260328.html (not Python); Week 2 Project/data/raw/intc-20260627.html (not Python); Week 2 Project/data/raw/intc-20260926.html (not Python)
