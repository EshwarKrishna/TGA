"""Where the code comes from: a GitHub pull request (via the gh CLI) or a local folder.

Both return the same thing: a list of ChangedFile, each with its full text and
the line numbers that the change added or modified.
"""
import ast
import json
import re
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import config


@dataclass
class ChangedFile:
    path: str
    content: str
    changed_lines: list[int] = field(default_factory=list)

    @property
    def is_test(self) -> bool:
        name = Path(self.path).name
        return name.startswith("test_") or name.endswith("_test.py") or "/tests/" in f"/{self.path}"

    def numbered(self, start: int = 1, end: int | None = None) -> str:
        """File text (or lines start..end) with line numbers; changed lines are marked with '+'."""
        changed = set(self.changed_lines)
        lines = self.content.splitlines()
        keep = range(start, min(end or len(lines), len(lines)) + 1)
        if len(keep) > config.MAX_FILE_LINES and changed:
            near = {n for c in changed for n in range(c - 15, c + 16)}
            keep = [n for n in keep if n in near]
        out, prev = [], 0
        for n in keep:
            if prev and n != prev + 1:
                out.append("      ...")
            out.append(f"{n:5}{'+' if n in changed else ' '} {lines[n - 1]}")
            prev = n
        return "\n".join(out)

    def module_context(self, limit: int = 40) -> str:
        """Imports and module-level assignments (constants), so a single function can be understood."""
        try:
            tree = ast.parse(self.content)
        except SyntaxError:
            return ""
        lines = self.content.splitlines()
        keep = [n for node in tree.body if isinstance(node, (ast.Import, ast.ImportFrom, ast.Assign, ast.AnnAssign))
                for n in range(node.lineno, node.end_lineno + 1)]
        return "\n".join(f"{n:5}  {lines[n - 1]}" for n in keep[:limit])

    def units(self, max_lines: int = 30) -> list[tuple[int, int]]:
        """Line ranges to review one at a time: top-level functions/classes (big classes split into
        methods) plus the remaining module-level code. Small neighbours are merged up to max_lines.
        Only ranges that contain a changed line are returned."""
        try:
            tree = ast.parse(self.content)
        except SyntaxError:
            n = len(self.content.splitlines())
            return [(s, min(s + max_lines - 1, n)) for s in range(1, n + 1, max_lines)]
        spans = []
        for node in tree.body:
            start = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
            if isinstance(node, ast.ClassDef) and node.end_lineno - start + 1 > max_lines:
                spans.append((start, node.body[0].lineno - 1 if node.body else node.end_lineno))
                for sub in node.body:
                    s = min([sub.lineno] + [d.lineno for d in getattr(sub, "decorator_list", [])])
                    spans.append((s, sub.end_lineno))
            else:
                spans.append((start, node.end_lineno))
        merged: list[list[int]] = []
        for s, e in spans:
            if merged and e - merged[-1][0] + 1 <= max_lines and not (e - s + 1 > max_lines):
                merged[-1][1] = e
            else:
                merged.append([s, e])
        changed = set(self.changed_lines)
        return [(s, e) for s, e in merged if changed & set(range(s, e + 1))]


@dataclass
class ReviewTarget:
    title: str
    files: list[ChangedFile]
    skipped: list[str] = field(default_factory=list)   # paths not reviewed, with reason
    source: str = ""


class SourceError(RuntimeError):
    pass


def _gh(args: list[str], attempts: int = 3) -> str:
    """Run the gh CLI with retry and backoff (GitHub rate limits and network blips)."""
    last = ""
    for i in range(attempts):
        r = subprocess.run(["gh", *args], capture_output=True, text=True)
        if r.returncode == 0:
            return r.stdout
        last = r.stderr.strip()
        if "not found" in last.lower() or "could not resolve" in last.lower():
            break  # retrying will not help
        time.sleep(2 ** i)
    raise SourceError(f"gh {' '.join(args[:3])} failed: {last[:300]}")


def parse_diff(diff: str) -> dict[str, list[int]]:
    """Unified diff -> {path: [new-side line numbers that were added]}."""
    changed: dict[str, list[int]] = {}
    path, new_line = None, 0
    for line in diff.splitlines():
        if line.startswith("+++ "):
            target = line[4:].strip()
            path = None if target == "/dev/null" else target.removeprefix("b/")
            if path:
                changed.setdefault(path, [])
        elif line.startswith("@@"):
            m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", line)
            new_line = int(m.group(1)) if m else 0
        elif path is None or line.startswith(("diff --git", "index ", "--- ")):
            continue
        elif line.startswith("+"):
            changed[path].append(new_line)
            new_line += 1
        elif line.startswith("-") or line.startswith("\\"):
            continue
        else:
            new_line += 1
    return changed


def _select(paths: list[str]) -> tuple[list[str], list[str]]:
    code = [p for p in paths if Path(p).suffix in config.CODE_SUFFIXES]
    skipped = [f"{p} (not Python)" for p in paths if p not in code]
    if len(code) > config.MAX_FILES:
        skipped += [f"{p} (over the {config.MAX_FILES}-file limit)" for p in code[config.MAX_FILES:]]
        code = code[: config.MAX_FILES]
    return code, skipped


def from_pr(repo: str, number: int) -> ReviewTarget:
    meta = json.loads(_gh(["pr", "view", str(number), "-R", repo, "--json", "title,headRefOid"]))
    changed = parse_diff(_gh(["pr", "diff", str(number), "-R", repo]))
    paths, skipped = _select(list(changed))
    files = []
    for p in paths:
        try:
            text = _gh(["api", "-H", "Accept: application/vnd.github.raw",
                        f"repos/{repo}/contents/{p}?ref={meta['headRefOid']}"])
        except SourceError as e:
            skipped.append(f"{p} (could not download: {e})")
            continue
        files.append(ChangedFile(p, text, changed[p]))
    return ReviewTarget(f"{repo}#{number}: {meta['title']}", files, skipped, source=f"pr:{repo}#{number}")


def from_folder(folder: str | Path, title: str | None = None) -> ReviewTarget:
    """Review a local folder as if every line were new (used for planted-bug test cases)."""
    root = Path(folder)
    all_paths = sorted(str(p.relative_to(root)) for p in root.rglob("*")
                       if p.is_file() and "__pycache__" not in p.parts
                       and not any(part.startswith(".") for part in p.relative_to(root).parts))
    paths, skipped = _select(all_paths)
    files = []
    for p in paths:
        text = (root / p).read_text(errors="replace")
        files.append(ChangedFile(p, text, list(range(1, len(text.splitlines()) + 1))))
    return ReviewTarget(title or f"folder {root.name}", files, skipped, source=f"folder:{root}")
