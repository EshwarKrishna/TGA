# Code review: planted bugs

12 findings after checks, 12 approved by the reviewer, 2 dropped by the evidence check or critic. Took 254s.

| Severity | Count |
|---|---|
| high | 10 |
| medium | 2 |

## Approved findings

### F1 [high] Incorrect parsing of amounts
`billing.py:9` (tests)

```python
def parse_amounts(text: str) -> list[float]:
```

**What goes wrong:** parse_amounts('100, 200.50, -300') returns incorrect list

**Fix:** def test_parse_amounts():
    assert parse_amounts('100, 200.50, -300') == [100.0, 200.5, -300.0]
    assert parse_amounts('') == []
    assert parse_amounts('invalid') == []

### F2 [high] Mutable default argument used
`billing.py:24` (bugs)

```python
def add_line_item(item: dict, items: list = []) -> list:
```

**What goes wrong:** Calling add_line_item multiple times without specifying items leads to shared state between calls.

**Fix:** Change the default value of items to None and initialize it inside the function.

### F3 [high] Incorrect total calculation
`billing.py:29` (tests)

```python
def invoice_total(db_path: str, customer: str) -> float:
```

**What goes wrong:** invoice_total('db_path', 'customer') returns wrong total

**Fix:** def test_invoice_total():
    assert invoice_total('test_db_path', 'test_customer') == expected_total
    assert invoice_total('empty_db_path', 'test_customer') == 0.0
    assert invoice_total('db_path', 'nonexistent_customer') == 0.0

### F4 [high] SQL injection vulnerability
`billing.py:32` (security)

```python
        rows = conn.execute(f"SELECT amount FROM invoices WHERE customer = '{customer}'").fetchall()
```

**What goes wrong:** Passing a user-controlled 'customer' string that contains SQL injection payload.

**Fix:** Use parameterized queries: conn.execute('SELECT amount FROM invoices WHERE customer = ?', (customer,))

### F5 [high] Catching broad exceptions can hide errors
`billing.py:34` (bugs)

```python
    except Exception:
```

**What goes wrong:** If there's a database error (e.g., connection issue), it returns 0.0 instead of raising an error.

**Fix:** Catch specific exceptions like sqlite3.Error instead of Exception.

### F6 [high] Untrusted input to pickle.loads
`exports.py:19` (bugs)

```python
return pickle.loads(uploaded)
```

**What goes wrong:** Passing untrusted bytes to load_batch, leading to arbitrary code execution.

**Fix:** Use a safer serialization format like JSON instead of pickle.

### F7 [high] subprocess call with shell=True identified
`exports.py:23` (security)

```python
subprocess.run(f"gzip -k {EXPORT_DIR / filename}", shell=True, check=True)
```

**What goes wrong:** Passing untrusted filename to compress_export function

**Fix:** Use a list for the command and avoid shell=True.

### F8 [high] Hard-coded API key exposure
`exports.py:28` (security)

```python
                       headers={"Authorization": f"Bearer {PAYMENTS_API_KEY}"},
```

**What goes wrong:** An attacker gains access to the source code and retrieves the API key.

**Fix:** Use environment variables to store sensitive information like API keys.

### F9 [high] HTTP error not handled
`exports.py:30` (bugs, security)

```python
    r.raise_for_status()
```

**What goes wrong:** Calling charge() with an invalid customer_id or amount_cents that causes the API to return a 4xx or 5xx error.

**Fix:** Wrap the request in a try-except block to handle HTTP errors gracefully.

### F10 [high] Hard-coded credential in source code
`exports.py:9` (security)

```python
PAYMENTS_API_KEY = "pk-demo-7f3a9c2e1b8d4f6a0c5e"
```

**What goes wrong:** secrets SECRET: possible hard-coded credential in PAYMENTS_API_KEY

**Fix:** See the scanner rule documentation.

### F11 [medium] Division by zero possible
`billing.py:15` (bugs)

```python
     return sum(amounts) / len(amounts)
```

**What goes wrong:** Calling average_invoice with an empty list results in ZeroDivisionError.

**Fix:** Add a check for empty amounts list before division.

### F12 [medium] Unsafe deserialization of untrusted data
`exports.py:19` (security)

```python
return pickle.loads(uploaded)
```

**What goes wrong:** Passing untrusted bytes to load_batch function

**Fix:** Validate or sanitize input before deserialization.

## Lower-priority findings (over the comment limit, not posted)

- [medium] `billing.py:40` Discount application edge cases

## Test coverage

The test coverage for this change is minimal, with only one test file present that does not cover critical functions.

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
- billing.py: BLE001 line 34: catching broad exceptions is discouraged but not a critical issue.
- billing.py: B608 line 32: confirmed as a real SQL injection vulnerability.
- exports.py: B403 line 2: pickle is imported but not used in a vulnerable way here.
- exports.py: B404 line 3: subprocess is used but the specific call is the issue, not the import.
- exports.py: B301 line 19: confirmed as a real issue with unsafe deserialization.
