# Code review: Planted-bug sample (invoices)

8 findings after checks, 7 approved by the reviewer, 1 dropped by the evidence check or critic. Took 265s.

| Severity | Count |
|---|---|
| high | 7 |

## Approved findings

### F2 [high] Mutable default argument used
`billing.py:24` (bugs)

```python
def add_line_item(item: dict, items: list = []) -> list:
```

Edited by a human: please fix this before merging.

### F3 [high] Incorrect total calculation
`billing.py:29` (tests)

```python
def invoice_total(db_path: str, customer: str) -> float:
```

**What goes wrong:** invoice_total('db_path', 'customer') returns wrong total

**Fix:** def test_invoice_total():
    assert invoice_total('test_db.sqlite', 'customer1') == 150.0
    assert invoice_total('test_db.sqlite', 'customer2') == 200.0
    assert invoice_total('test_db.sqlite', 'nonexistent') == 0.0

### F4 [high] SQL injection vulnerability
`billing.py:32` (security)

```python
        rows = conn.execute(f"SELECT amount FROM invoices WHERE customer = '{customer}'").fetchall()
```

**What goes wrong:** Passing a malicious customer name like "' OR '1'='1" allows unauthorized access to invoice amounts.

**Fix:** Use parameterized queries: conn.execute('SELECT amount FROM invoices WHERE customer = ?', (customer,))

### F5 [high] Untrusted input to pickle.loads
`exports.py:19` (bugs)

```python
return pickle.loads(uploaded)
```

**What goes wrong:** Passing untrusted bytes to load_batch function

**Fix:** Use a safer serialization format like json instead of pickle.

### F6 [high] subprocess call with shell=True identified
`exports.py:23` (bugs, security)

```python
subprocess.run(f"gzip -k {EXPORT_DIR / filename}", shell=True, check=True)
```

**What goes wrong:** Passing untrusted filename to compress_export function

**Fix:** Use a list for args and avoid shell=True.

### F7 [high] Hard-coded API key exposure
`exports.py:28` (security)

```python
                       headers={"Authorization": f"Bearer {PAYMENTS_API_KEY}"},
```

**What goes wrong:** If the code is deployed, the API key can be extracted from the source code.

**Fix:** Use environment variables to store sensitive information like API keys.

### F8 [high] HTTP error not handled
`exports.py:30` (bugs, security)

```python
    r.raise_for_status()
```

**What goes wrong:** When the API returns a 4xx or 5xx status code, the function crashes instead of returning an error message.

**Fix:** Wrap the call in a try-except block to handle HTTP errors gracefully.

## Lower-priority findings (over the comment limit, not posted)

- [high] `billing.py:34` Catching broad exceptions can hide errors
- [high] `exports.py:9` Hard-coded credential in source code
- [medium] `billing.py:15` Division by zero possible
- [medium] `billing.py:40` Discount application edge cases
- [medium] `exports.py:19` Unsafe deserialization of untrusted data

## Test coverage

Overall, the test coverage is limited, with critical functions lacking tests.

## How the agent worked

**Plan:**
- bugs → `billing.py` (lines 1-26)
- security → `billing.py` (lines 1-26: uses compile, sql)
- bugs → `billing.py` (lines 29-44)
- security → `billing.py` (lines 29-44: 1 scanner hits; uses exec, sql)
- bugs → `exports.py` (lines 1-23)
- security → `exports.py` (lines 1-23: 5 scanner hits; uses pickle, shell=true, subprocess)
- bugs → `exports.py` (lines 26-36)
- security → `exports.py` (lines 26-36: uses requests.)
- tests → `*` (2 changed code files)

**Tools:** ruff ok, bandit ok, secrets ok

**Scanner hits judged not real:**
- billing.py: BLE001 line 34: catching broad exceptions is a bad practice but not a critical issue.
- billing.py: B608 line 32: confirmed as a real SQL injection vulnerability.
- exports.py: B403 line 2: pickle is imported but not used in a vulnerable way here.
- exports.py: B404 line 3: subprocess is used but the specific call is the issue, not the import.
- exports.py: B301 line 19: confirmed as a real issue with unsafe deserialization.

**Problems during the run:**
- security reviewer on billing.py failed: AttributeError: 'NoneType' object has no attribute 'findings'
