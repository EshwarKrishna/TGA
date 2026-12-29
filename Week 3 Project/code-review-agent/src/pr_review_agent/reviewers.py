"""The specialist reviewers and the critic.

- bugs:     one call per function-sized chunk: logic errors, crashes, silent failures (ruff hits as hints)
- security: one call per risky chunk: vulnerabilities (bandit and secrets hits as hints, confirm or reject)
- tests:    ONE call per PR: the riskiest changed functions that no test covers, with a test to add
- critic:   one call per file: re-checks every finding and drops the ones without a real trigger
"""
import ast
from typing import Literal

from pydantic import BaseModel, Field, ValidationError

from . import config

Severity = Literal["critical", "high", "medium", "low"]


class Finding(BaseModel):
    line: int = Field(description="Line number where the problem is, taken from the numbered listing.")
    quote: str = Field(description="The code on that line, copied exactly (without the line number or '+').")
    severity: Severity
    title: str = Field(description="Short name of the problem, under 12 words.")
    trigger: str = Field(description="A concrete input or situation that makes it go wrong, and what happens.")
    suggestion: str = Field(description="How to fix it. For missing tests: the pytest function to add.")
    tool_rule: str = Field("", description="The scanner rule id this confirms (e.g. B307), or empty.")


class FileReview(BaseModel):
    findings: list[Finding] = Field(default_factory=list)
    rejected_tool_hits: list[str] = Field(
        default_factory=list,
        description="Scanner hits you checked and judged NOT real problems, each as '<rule id> line <N>: reason', e.g. 'B307 line 237: input is whitelisted by an AST check'.")


class TestReview(BaseModel):
    summary: str = Field(description="One or two sentences on the test coverage of this change.")
    findings: list[Finding] = Field(default_factory=list, description="At most 3: the riskiest untested functions.")


class Verdict(BaseModel):
    index: int
    keep: bool
    severity: Severity
    confidence: int = Field(description="1-5: how sure you are this is a real problem that a maintainer would fix. "
                                        "5 = you traced a concrete input to a wrong result or crash.")
    reason: str = Field(description="Why it is real (with the trigger) or why it is not.")


class CriticReview(BaseModel):
    verdicts: list[Verdict]


SEVERITY_RULES = """Severity rules (be strict; most real findings are medium or low):
- critical: exploitable by an outside user or attacker, or loses/corrupts data. Example: SQL built from user input.
- high: wrong results or a crash in NORMAL use. Example: a regex that silently misses a common number format.
- medium: fails only in edge cases (empty input, unusual format, rare error).
- low: minor robustness or clarity issue with little real impact.
NOT problems (never report): code that deliberately raises a clear error for missing config/keys; reading
secrets from environment variables; broad 'except' that returns or shows an error message on purpose
(at most low); style, naming, comments, type hints; theoretical issues with no realistic trigger."""

COMMON = f"""You are reviewing a Python file from a pull request. Lines marked '+' were added or changed;
only report problems on or caused by those lines. Every finding needs a concrete trigger: a specific
input or situation and what goes wrong. If you cannot name one, do not report it. At most 5 findings,
most severe first. An empty list is a good outcome for clean code. 'quote' must be copied exactly
from the single listing line you cite.

{SEVERITY_RULES}"""

ROLES = {
    "bugs": """Focus: logic bugs and wrong results: regexes or parsers that miss real formats, off-by-one,
wrong conditions, None/empty handling that crashes, errors swallowed so the user gets a wrong answer,
state that leaks between steps. Do NOT report security issues or missing tests.""",
    "security": """Focus: vulnerabilities: injection (SQL, shell, eval/exec), unsafe deserialisation (pickle,
yaml.load), hard-coded secrets, path traversal, SSRF, resource exhaustion (e.g. unbounded exponents,
input size or recursion), unsafe subprocess(shell=True), leaking secrets into logs or the UI.
Scanner hits are hints, not facts: confirm one only if it is exploitable here; otherwise put it in
rejected_tool_hits with the reason. A guarded pattern can still hide a different real issue; check.
Do NOT report ordinary bugs or missing tests.""",
}

TESTS_PROMPT = f"""You review test coverage for a pull request. Below are the functions this change adds or
modifies (non-test code) and the test files that exist. Pick at most 3 of the RISKIEST untested functions:
ones that compute numbers, parse input, decide control flow or guard security. Skip UI layout, simple
glue and getters. One finding per function, on its 'def' line, 'quote' = that def line exactly,
severity by risk (usually medium), and in 'suggestion' write a short pytest function with 2-3 concrete
asserts. Also write a one-sentence summary of overall coverage.

{SEVERITY_RULES}"""

CRITIC_PROMPT = f"""You are a senior reviewer checking another reviewer's findings on this file. For each
finding decide keep or drop, and set the right severity. Drop it only if it is clearly wrong: the
trigger is vague ('may cause unexpected behavior') or impossible, the code already handles it, the
behaviour is intended (see the NOT-problems list), or it is style. Well-known Python pitfalls ARE real
bugs: mutable default arguments, division by an empty length, off-by-one slicing, swallowed exceptions
that return a fake value. When the trigger is real but the impact is small, keep it and lower the severity.
Also drop: generic 'could raise an exception if the input is malformed' findings for internal data the
program itself produced; 'XSS/HTML injection' where the HTML is built from the program's own constants
or trusted data; complaints that a function can raise when raising is the intended way to report the error. Findings from the 'tests' role are
missing-test findings: keep them if the function has real logic worth testing (severity medium or low).
Return one verdict per finding index.

{SEVERITY_RULES}"""


def _invoke(role: str, schema, prompt: str):
    """Structured call with one retry. Small models sometimes return malformed fields, or answer in
    plain text instead of calling the output function (result None); both get one corrective retry."""
    llm = config.get_llm(role).with_structured_output(schema, method="function_calling")
    try:
        out = llm.invoke(prompt)
        problem = None if out is not None else "You answered in plain text instead of calling the output function."
    except ValidationError as e:
        out, problem = None, f"Your previous answer was invalid: {str(e)[:400]}"
    if out is not None:
        return out
    out = llm.invoke(prompt + f"\n\n{problem}\nCall the output function and return every required field "
                              "for every item (an empty list is fine).")
    if out is None:
        raise RuntimeError(f"{role}: no structured answer after a retry")
    return out


def _tool_hint(hits: list[dict]) -> str:
    if not hits:
        return "Scanner hits on changed lines: none."
    return "Scanner hits on changed lines:\n" + "\n".join(
        f"- {h['tool']} {h['rule']} line {h['line']}{' [' + h['severity'] + ']' if h.get('severity') else ''}: "
        f"{h['message']}" for h in hits)


def review_file(role: str, path: str, listing: str, hits: list[dict]) -> FileReview:
    prompt = f"{COMMON}\n\n{ROLES[role]}\n\n{_tool_hint(hits)}\n\nFile: {path}\n```\n{listing}\n```"
    return _invoke(role, FileReview, prompt)


def changed_functions(path: str, content: str, changed: set[int]) -> list[str]:
    """'path:line  def name(args)  [N lines]' for each function that touches a changed line."""
    try:
        tree = ast.parse(content)
    except SyntaxError:
        return []
    out = []
    lines = content.splitlines()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end = getattr(node, "end_lineno", node.lineno)
            if changed & set(range(node.lineno, end + 1)):
                out.append(f"{path}:{node.lineno}  {lines[node.lineno - 1].strip()}  [{end - node.lineno + 1} lines]")
    return out


def review_tests(functions: list[str], test_files: list[str]) -> TestReview:
    prompt = (f"{TESTS_PROMPT}\n\nTest files: {', '.join(test_files) or 'none'}\n\n"
              "Changed functions (path:line  signature  [length]):\n" + "\n".join(functions[:120]))
    return _invoke("tests", TestReview, prompt)


def critique(path: str, listing: str, findings: list[dict]) -> CriticReview:
    items = "\n".join(
        f"[{i}] line {f['line']} ({f['severity']}, {f['role']}): {f['title']}\n    trigger: {f['trigger']}"
        for i, f in enumerate(findings))
    prompt = f"{CRITIC_PROMPT}\n\nFile: {path}\n```\n{listing}\n```\n\nFindings:\n{items}"
    return _invoke("critic", CriticReview, prompt)
