"""Evidence check: every finding must point at code that really exists.

A finding passes if its quote appears on the cited line, or within 3 lines of it
(then the line number is corrected). If the quote appears exactly once elsewhere in
the file, the line is moved there. Otherwise the finding is rejected as unverifiable.
"""
from dataclasses import dataclass

from .sources import ChangedFile


def _norm(s: str) -> str:
    return " ".join(s.split())


@dataclass
class Checked:
    ok: bool
    line: int
    note: str
    in_diff: bool


def check(f: ChangedFile, line: int, quote: str, window: int = 3) -> Checked:
    lines = f.content.splitlines()
    q = _norm(quote.strip().lstrip("+").strip())
    if len(q) < 4:
        return Checked(False, line, "quote too short to verify", False)
    changed = set(f.changed_lines)

    def hit(n: int) -> bool:
        return 1 <= n <= len(lines) and q in _norm(lines[n - 1])

    def result(n: int, note: str) -> Checked:
        return Checked(True, n, note, n in changed)

    if hit(line):
        return result(line, "")
    for d in range(1, window + 1):
        for n in (line - d, line + d):
            if hit(n):
                return result(n, f"line corrected from {line}")
    found = [n for n in range(1, len(lines) + 1) if hit(n)]
    if len(found) == 1:
        return result(found[0], f"line corrected from {line}")
    if found:
        return Checked(False, line, f"quote matches {len(found)} lines, none near the cited one", False)
    return Checked(False, line, "quoted code not found in the file", False)
