"""Static tools: ruff (bugs / anti-patterns) and bandit (security).

They never execute the reviewed code. Each returns a ScanResult; a crash becomes
ok=False with the error, so the review continues without that tool.
"""
import json
import re
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from .sources import ChangedFile

RUFF_RULES = "F,E9,B,BLE,PLE"   # pyflakes, syntax errors, bugbear, blind except, pylint errors


@dataclass
class ToolHit:
    tool: str
    path: str
    line: int
    rule: str
    message: str
    severity: str = ""


@dataclass
class ScanResult:
    tool: str
    ok: bool
    hits: list[ToolHit] = field(default_factory=list)
    error: str = ""


def _write(files: list[ChangedFile], root: Path):
    for f in files:
        p = root / f.path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f.content)


def _only_changed(hits: list[ToolHit], files: list[ChangedFile]) -> list[ToolHit]:
    changed = {f.path: set(f.changed_lines) for f in files}
    return [h for h in hits if h.line in changed.get(h.path, set())]


def run_ruff(files: list[ChangedFile]) -> ScanResult:
    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(files, root)
            r = subprocess.run([sys.executable, "-m", "ruff", "check", "--no-cache", "--isolated",
                                "--select", RUFF_RULES, "--output-format", "json", "."],
                               cwd=root, capture_output=True, text=True, timeout=60)
            if r.returncode not in (0, 1):
                return ScanResult("ruff", False, error=r.stderr.strip()[:300])
            hits = [ToolHit("ruff", str(Path(d["filename"]).resolve().relative_to(root.resolve())),
                            d["location"]["row"], d["code"] or "", d["message"])
                    for d in json.loads(r.stdout or "[]")]
        return ScanResult("ruff", True, _only_changed(hits, files))
    except Exception as e:  # tool missing, timeout, bad output
        return ScanResult("ruff", False, error=f"{type(e).__name__}: {e}"[:300])


def run_bandit(files: list[ChangedFile]) -> ScanResult:
    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            _write(files, root)
            r = subprocess.run([sys.executable, "-m", "bandit", "-q", "-f", "json", "-r", "."],
                               cwd=root, capture_output=True, text=True, timeout=120)
            data = json.loads(r.stdout or "{}")
            if "results" not in data:
                return ScanResult("bandit", False, error=(r.stderr or r.stdout).strip()[:300])
            hits = [ToolHit("bandit", str(Path(d["filename"]).as_posix()).removeprefix("./"),
                            d["line_number"], d["test_id"], d["issue_text"], d["issue_severity"].lower())
                    for d in data["results"]]
        return ScanResult("bandit", True, _only_changed(hits, files))
    except Exception as e:
        return ScanResult("bandit", False, error=f"{type(e).__name__}: {e}"[:300])


SECRET_NAME = re.compile(r"(api[_-]?key|secret|token|passw(or)?d|private[_-]?key|access[_-]?key)", re.I)
SECRET_VALUE = re.compile(r"""^\s*([A-Za-z_][A-Za-z0-9_]*)\s*(?::\s*\w+\s*)?=\s*["']([^"'\s]{12,})["']""")


def run_secrets(files: list[ChangedFile]) -> ScanResult:
    """Hard-coded credentials: a secret-looking name assigned a long string literal."""
    hits = []
    for f in files:
        for n, line in enumerate(f.content.splitlines(), 1):
            m = SECRET_VALUE.match(line)
            if m and SECRET_NAME.search(m.group(1)) and not m.group(2).startswith(("http", "$", "{")):
                hits.append(ToolHit("secrets", f.path, n, "SECRET", f"possible hard-coded credential in {m.group(1)}", "high"))
    return ScanResult("secrets", True, _only_changed(hits, files))
