"""The review agent as a LangGraph state machine.

load -> scan -> plan -> [reviewers in parallel via Send] -> verify -> rank -> human (interrupt) -> publish

- plan (orchestrator) decides which reviewer runs on which file, and records why.
- verify runs the evidence check (quote must exist) and the critic (trigger must be real).
- human pauses the graph; nothing is written anywhere until a person approves.
- publish always saves a Markdown report; it posts to GitHub only for approved findings,
  only on a PR, and only if the repo is in POST_REPOS.
"""
import json
import operator
import re
import subprocess
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from functools import lru_cache
from typing import Annotated, Any, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send, interrupt

from . import config, evidence, reviewers, scanners, sources

RISKY = re.compile(r"\b(eval|exec|compile|subprocess|os\.system|Popen|shell=True|pickle|yaml\.load|marshal|"
                   r"open\(|requests\.|urllib|httpx|sql|execute\(|cursor|unsafe_allow_html|environ|"
                   r"getenv|tempfile|input\(|render_template|markdown\()", re.I)
ORDER = {s: i for i, s in enumerate(config.SEVERITIES)}


class State(TypedDict, total=False):
    source: dict                     # {"kind": "pr", "repo":..., "number":...} or {"kind": "folder", "path":...}
    title: str
    files: list[dict]                # {path, content, changed_lines, is_test}
    skipped: list[str]
    tool_status: dict                # {"ruff": "ok" | "error: ...", "bandit": ...}
    hits: list[dict]
    plan: list[dict]                 # {"role", "path", "why"}
    plan_notes: list[str]
    raw: Annotated[list[dict], operator.add]       # findings from the parallel reviewers
    errors: Annotated[list[str], operator.add]
    rejected_hits: Annotated[list[str], operator.add]
    test_summary: Annotated[list[str], operator.add]
    findings: list[dict]             # after evidence check + critic + ranking
    dropped: list[dict]
    held_back: list[dict]            # real-looking but over the per-file / per-PR limit
    decisions: dict                  # from the human
    report_path: str
    posted: str
    fatal: str
    timings: dict


def _file(d: dict) -> sources.ChangedFile:
    return sources.ChangedFile(d["path"], d["content"], d["changed_lines"])


# ---------- nodes ----------

def load(state: State) -> State:
    src = state["source"]
    try:
        t = (sources.from_pr(src["repo"], int(src["number"])) if src["kind"] == "pr"
             else sources.from_folder(src["path"], src.get("title")))
    except sources.SourceError as e:
        return {"fatal": f"Could not load the code: {e}"}
    if not t.files:
        return {"fatal": "No Python files to review in this change.", "skipped": t.skipped, "title": t.title}
    files = [{"path": f.path, "content": f.content, "changed_lines": f.changed_lines, "is_test": f.is_test}
             for f in t.files]
    return {"title": t.title, "files": files, "skipped": t.skipped, "timings": {"start": time.time()}}


def scan(state: State) -> State:
    files = [_file(f) for f in state["files"]]
    status, hits = {}, []
    for res in (scanners.run_ruff(files), scanners.run_bandit(files), scanners.run_secrets(files)):
        status[res.tool] = "ok" if res.ok else f"error: {res.error}"
        hits += [vars(h) for h in res.hits]
    return {"tool_status": status, "hits": hits}


def plan(state: State) -> State:
    """Orchestrator: choose reviewers per file and say why (shown in the UI and report)."""
    jobs, notes = [], []
    code = [f for f in state["files"] if not f["is_test"]]
    for f in code:
        cf = _file(f)
        if len(f["changed_lines"]) < 3 and f["path"].endswith("__init__.py"):
            notes.append(f"skip {f['path']}: trivial package file")
            continue
        lines = f["content"].splitlines()
        n_sec = 0
        for s, e in cf.units():
            span = f"{s}-{e}"
            jobs.append({"role": "bugs", "path": f["path"], "span": [s, e], "why": f"lines {span}"})
            sec_hits = [h for h in state["hits"] if h["path"] == f["path"] and h["tool"] in ("bandit", "secrets")
                        and s <= h["line"] <= e]
            risky = RISKY.findall("\n".join(lines[s - 1:e]))
            if sec_hits or risky:
                n_sec += 1
                why = (f"{len(sec_hits)} scanner hits; " if sec_hits else "") + \
                      (f"uses {', '.join(sorted({r.lower() for r in risky})[:4])}" if risky else "")
                jobs.append({"role": "security", "path": f["path"], "span": [s, e], "why": f"lines {span}: " + why.strip("; ")})
        if not n_sec:
            notes.append(f"no security review for {f['path']}: no risky calls and no scanner hits")
    if code:
        jobs.append({"role": "tests", "path": "*", "why": f"{len(code)} changed code files"})
    for tool, st in state["tool_status"].items():
        if st != "ok":
            notes.append(f"{tool} failed ({st}); reviewers continue without its hints")
    return {"plan": jobs, "plan_notes": notes}


def fan_out(state: State):
    if state.get("fatal"):
        return END
    return [Send("review", {"job": j, "files": state["files"], "hits": state["hits"]}) for j in state["plan"]] \
        or "verify"


def review(payload: dict) -> State:
    job, role = payload["job"], payload["job"]["role"]
    try:
        if role == "tests":
            code = [f for f in payload["files"] if not f["is_test"]]
            funcs = [s for f in code for s in reviewers.changed_functions(f["path"], f["content"], set(f["changed_lines"]))]
            tests = [f["path"] for f in payload["files"] if f["is_test"]]
            out = reviewers.review_tests(funcs, tests)
            by_path = {}
            for fd in out.findings:   # tests findings carry the file in the quote's def line; locate it
                for f in code:
                    if fd.quote.strip() and fd.quote.strip() in f["content"]:
                        by_path.setdefault(f["path"], []).append(fd)
                        break
            raw = [{"role": role, "path": p, **fd.model_dump()} for p, fds in by_path.items() for fd in fds]
            return {"raw": raw, "test_summary": [out.summary]}
        f = next(x for x in payload["files"] if x["path"] == job["path"])
        s, e = job["span"]
        tools = ("ruff",) if role == "bugs" else ("bandit", "secrets")
        hits = [h for h in payload["hits"] if h["path"] == f["path"] and h["tool"] in tools and s <= h["line"] <= e]
        cf = _file(f)
        listing = cf.numbered(s, e)
        if s > 1:
            listing = f"(module imports and constants, for context)\n{cf.module_context()}\n      ...\n{listing}"
        out = reviewers.review_file(role, f["path"], listing, hits)
        return {"raw": [{"role": role, "path": f["path"], **fd.model_dump()} for fd in out.findings],
                "rejected_hits": [f"{f['path']}: {r}" for r in out.rejected_tool_hits]}
    except Exception as e:   # one reviewer failing must not stop the review
        return {"errors": [f"{role} reviewer on {job['path']} failed: {type(e).__name__}: {str(e)[:200]}"]}


def verify(state: State) -> State:
    files = {f["path"]: f for f in state.get("files", [])}
    kept_by_file, dropped = {}, []
    for fd in state.get("raw", []):
        f = files.get(fd["path"])
        if not f:
            dropped.append({**fd, "dropped_by": "evidence", "why": "file not in this change"})
            continue
        c = evidence.check(_file(f), fd["line"], fd["quote"])
        if not c.ok:
            dropped.append({**fd, "dropped_by": "evidence", "why": c.note})
            continue
        kept_by_file.setdefault(fd["path"], []).append({**fd, "line": c.line, "in_diff": c.in_diff, "check_note": c.note})

    def run_critic(item):
        path, fds = item
        try:
            verdicts = {v.index: v for v in reviewers.critique(path, _file(files[path]).numbered(), fds).verdicts}
        except Exception as e:
            return path, fds, [], f"critic on {path} failed ({type(e).__name__}); findings kept unchecked"
        keep, drop = [], []
        for i, fd in enumerate(fds):
            v = verdicts.get(i)
            if v is None:
                keep.append({**fd, "critic": "no verdict"})
            elif v.keep and v.confidence >= config.MIN_CONFIDENCE and not _vague(fd):
                keep.append({**fd, "severity": v.severity, "critic": v.reason, "confidence": v.confidence})
            elif v.keep:
                why = "vague trigger" if _vague(fd) else f"confidence {v.confidence} < {config.MIN_CONFIDENCE}"
                drop.append({**fd, "dropped_by": "critic", "why": f"{why}: {v.reason}"})
            else:
                drop.append({**fd, "dropped_by": "critic", "why": v.reason})
        return path, keep, drop, None

    kept, errors = [], []
    with ThreadPoolExecutor(6) as pool:
        for _, keep, drop, err in pool.map(run_critic, kept_by_file.items()):
            kept += keep
            dropped += drop
            if err:
                errors.append(err)
    return {"findings": kept + tool_findings(state, files), "dropped": dropped, "errors": errors}


# Scanner rules that become findings on their own (unless a reviewer rejected that exact hit).
TOOL_RULES = {"B006": ("medium", "bugs", "Mutable default argument is shared between calls"),
              "B008": ("medium", "bugs", "Function call in a default argument runs only once"),
              "F821": ("high", "bugs", "Undefined name: this line raises NameError when it runs"),
              "E999": ("high", "bugs", "Syntax error"),
              "SECRET": ("high", "security", "Hard-coded credential in source code")}


def tool_findings(state: State, files: dict) -> list[dict]:
    rejected = set()
    for r in state.get("rejected_hits", []):
        m = re.search(r"\b([A-Z]+\d*)\b\s+line\s+(\d+)", r)
        if m:
            rejected.add((r.split(":")[0], m.group(1), int(m.group(2))))
    out = []
    for h in state.get("hits", []):
        if h["path"] not in files or files[h["path"]]["is_test"] or (h["path"], h["rule"], h["line"]) in rejected:
            continue
        if h["rule"] in TOOL_RULES:
            sev, role, title = TOOL_RULES[h["rule"]]
        elif h["tool"] == "bandit" and h.get("severity") in ("medium", "high"):
            sev, role, title = h["severity"], "security", h["message"]
        else:
            continue
        line_text = files[h["path"]]["content"].splitlines()[h["line"] - 1]
        out.append({"role": role, "path": h["path"], "line": h["line"], "quote": line_text.strip(),
                    "severity": sev, "title": title, "trigger": f"{h['tool']} {h['rule']}: {h['message']}",
                    "suggestion": "See the scanner rule documentation.", "tool_rule": h["rule"],
                    "in_diff": h["line"] in set(files[h["path"]]["changed_lines"]), "critic": "scanner-confirmed",
                    "from_tool": True})
    return out


VAGUE = re.compile(r"\b(may|might|could|potential(ly)?|possibl[ey]|unexpected behaviou?r|issues?)\b", re.I)


def _vague(fd: dict) -> bool:
    """Hedged trigger with nothing concrete in it (no quoted value, number or exception name)."""
    t = fd.get("trigger", "")
    concrete = re.search(r"['\"`].+?['\"`]|\d|[A-Z][a-z]+Error|\bNone\b|\[\]|empty", t)
    return bool(VAGUE.search(t)) and not concrete


def _same_issue(a: dict, b: dict) -> bool:
    if a["path"] != b["path"] or abs(a["line"] - b["line"]) > 1:
        return False
    if a.get("from_tool") or b.get("from_tool") or (a.get("tool_rule") and a.get("tool_rule") == b.get("tool_rule")):
        return True
    wa, wb = (set(re.findall(r"[a-z]{4,}", x["title"].lower())) for x in (a, b))
    return len(wa & wb) / max(1, min(len(wa), len(wb))) >= 0.3


def rank(state: State) -> State:
    """Merge duplicates (same issue on the same line) keeping the most severe; sort; number them.
    Reviewer findings are preferred over scanner-only ones because they explain the trigger."""
    merged: list[dict] = []
    ordered = sorted(state["findings"], key=lambda f: (ORDER[f["severity"]], bool(f.get("from_tool"))))
    for fd in ordered:
        dup = next((m for m in merged if _same_issue(m, fd)), None)
        if dup:
            dup["roles"] = sorted(set(dup["roles"]) | {fd["role"]})
            if fd.get("tool_rule") and not dup.get("tool_rule"):
                dup["tool_rule"] = fd["tool_rule"]
            continue
        merged.append({**fd, "roles": [fd["role"]]})
    merged.sort(key=lambda f: (ORDER[f["severity"]], -f.get("confidence", 4), f["path"], f["line"]))
    shown, held, per_file = [], [], {}
    for fd in merged:   # a reviewer reads ~15 comments, not 100: keep the most important, list the rest
        per_file[fd["path"]] = per_file.get(fd["path"], 0) + 1
        (shown if per_file[fd["path"]] <= config.MAX_PER_FILE and len(shown) < config.MAX_PER_PR else held).append(fd)
    for i, fd in enumerate(shown, 1):
        fd["id"] = f"F{i}"
    return {"findings": shown, "held_back": held}


def human(state: State) -> State:
    """Pause for approval. Resume with {"F1": {"action": "approve"|"reject", "comment": "..."}, ...}."""
    decisions = interrupt({"title": state["title"], "findings": state["findings"]})
    return {"decisions": decisions or {}}


def _comment(fd: dict, text: str | None = None) -> str:
    body = text or f"{fd['title']}\n\n{fd['trigger']}\n\n**Suggestion:** {fd['suggestion']}"
    return f"**[{fd['severity'].upper()}] {', '.join(fd['roles'])}**: {body}"


def publish(state: State) -> State:
    dec = state.get("decisions", {})
    approved = [(fd, dec[fd["id"]].get("comment")) for fd in state["findings"]
                if dec.get(fd["id"], {}).get("action") == "approve"]
    path = write_report(state, approved)
    src, posted = state["source"], "not posted (report only)"
    if approved and src["kind"] == "pr":
        if src["repo"] not in config.POST_REPOS:
            posted = f"not posted: {src['repo']} is not in POST_REPOS"
        else:
            posted = post_review(src["repo"], int(src["number"]), approved)
    return {"report_path": str(path), "posted": posted}


def post_review(repo: str, number: int, approved: list[tuple[dict, str | None]]) -> str:
    """The only write action. One GitHub review: line comments for lines in the diff, the rest in the body."""
    inline = [{"path": fd["path"], "line": fd["line"], "side": "RIGHT", "body": _comment(fd, c)}
              for fd, c in approved if fd.get("in_diff")]
    other = [f"- `{fd['path']}:{fd['line']}` {_comment(fd, c)}" for fd, c in approved if not fd.get("in_diff")]
    body = "Automated review (approved by a human before posting)." + ("\n\n" + "\n".join(other) if other else "")
    payload = json.dumps({"event": "COMMENT", "body": body, "comments": inline})
    r = subprocess.run(["gh", "api", f"repos/{repo}/pulls/{number}/reviews", "--method", "POST", "--input", "-"],
                       input=payload, capture_output=True, text=True)
    if r.returncode != 0:
        return f"posting failed (report still saved): {r.stderr.strip()[:200]}"
    url = json.loads(r.stdout).get("html_url", "")
    return f"posted {len(inline)} line comments + {len(other)} in the summary: {url}"


def write_report(state: State, approved: list[tuple[dict, str | None]]) -> Any:
    config.REPORTS_DIR.mkdir(exist_ok=True)
    slug = re.sub(r"[^a-z0-9]+", "-", state["title"].lower()).strip("-")[:60]
    path = config.REPORTS_DIR / f"{datetime.now():%Y%m%d-%H%M}-{slug}.md"
    secs = time.time() - state.get("timings", {}).get("start", time.time())
    lines = [f"# Code review: {state['title']}", "",
             f"{len(state['findings'])} findings after checks, {len(approved)} approved by the reviewer, "
             f"{len(state.get('dropped', []))} dropped by the evidence check or critic. Took {secs:.0f}s.", "",
             "| Severity | Count |", "|---|---|"]
    for s in config.SEVERITIES:
        n = sum(fd["severity"] == s for fd, _ in approved)
        if n:
            lines.append(f"| {s} | {n} |")
    lines += ["", "## Approved findings", ""]
    for fd, c in approved:
        lines += [f"### {fd['id']} [{fd['severity']}] {fd['title']}",
                  f"`{fd['path']}:{fd['line']}` ({', '.join(fd['roles'])})", "",
                  f"```python\n{fd['quote']}\n```", "",
                  (c or f"**What goes wrong:** {fd['trigger']}\n\n**Fix:** {fd['suggestion']}"), ""]
    if state.get("held_back"):
        lines += ["## Lower-priority findings (over the comment limit, not posted)", ""]
        lines += [f"- [{fd['severity']}] `{fd['path']}:{fd['line']}` {fd['title']}" for fd in state["held_back"]]
        lines += [""]
    if state.get("test_summary"):
        lines += ["## Test coverage", "", *state["test_summary"], ""]
    lines += ["## How the agent worked", "", "**Plan:**"]
    lines += [f"- {j['role']} → `{j['path']}` ({j['why']})" for j in state.get("plan", [])]
    lines += [f"- {n}" for n in state.get("plan_notes", [])]
    lines += ["", "**Tools:** " + ", ".join(f"{k} {v}" for k, v in state.get("tool_status", {}).items())]
    if state.get("rejected_hits"):
        lines += ["", "**Scanner hits judged not real:**", *[f"- {r}" for r in state["rejected_hits"]]]
    if state.get("errors"):
        lines += ["", "**Problems during the run:**", *[f"- {e}" for e in state["errors"]]]
    if state.get("skipped"):
        lines += ["", f"**Not reviewed ({len(state['skipped'])} files):** " + "; ".join(state["skipped"][:15])]
    path.write_text("\n".join(lines) + "\n")
    return path


def after_load(state: State):
    return END if state.get("fatal") else "scan"


@lru_cache(maxsize=1)
def build_graph():
    g = StateGraph(State)
    for name, fn in [("load", load), ("scan", scan), ("plan", plan), ("review", review), ("verify", verify),
                     ("rank", rank), ("human", human), ("publish", publish)]:
        g.add_node(name, fn)
    g.add_edge(START, "load")
    g.add_conditional_edges("load", after_load, ["scan", END])
    g.add_edge("scan", "plan")
    g.add_conditional_edges("plan", fan_out, ["review", "verify", END])
    g.add_edge("review", "verify")
    g.add_edge("verify", "rank")
    g.add_edge("rank", "human")
    g.add_edge("human", "publish")
    g.add_edge("publish", END)
    return g.compile(checkpointer=InMemorySaver())
