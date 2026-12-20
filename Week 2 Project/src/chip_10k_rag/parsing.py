"""Turn an SEC inline-XBRL 10-Q (HTML) into an ordered list of blocks.

Each block is a heading, a paragraph, or a table, tagged with the section path
(level-1 heading > level-2 heading) it sits under. Works across filers without
per-company rules by inferring heading styles relative to the body text style.
"""

from __future__ import annotations

import collections
import re
import warnings
from dataclasses import dataclass, field
from pathlib import Path

from bs4 import BeautifulSoup, Tag, XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

ITEM_RE = re.compile(r"^(part\s+i{1,2}\b|item\s+\d+[a-z]?\.)", re.I)
NOTE_RE = re.compile(r"^note\s+\d+\b", re.I)
NOISE_RE = re.compile(r"^(table of contents|page|\d{1,3}|\(unaudited\))$", re.I)
BULLET_RE = re.compile(r"^[▪•●◦\-–]\s")


@dataclass
class Block:
    kind: str  # "heading" | "text" | "table"
    text: str
    section: str = ""
    subsection: str = ""
    level: int = 0  # headings only: 1 or 2
    rows: list[list[str]] = field(default_factory=list)  # tables only


def _clean(s: str) -> str:
    s = s.replace("\xa0", " ").replace("​", "")
    return re.sub(r"\s+", " ", s).strip()


def _style(el: Tag) -> tuple[float, bool, str]:
    span = el.find("span") or el
    st = span.get("style", "") if isinstance(span, Tag) else ""
    fs = re.search(r"font-size:\s*([\d.]+)pt", st)
    fw = re.search(r"font-weight:\s*(\w+)", st)
    col = re.search(r"color:\s*(#\w+)", st)
    bold = bool(fw and fw.group(1) in ("700", "bold", "800", "900"))
    return (float(fs.group(1)) if fs else 0.0, bold, col.group(1).lower() if col else "")


def _table_rows(table: Tag) -> list[list[str]]:
    rows = []
    for tr in table.find_all("tr"):
        raw = [_clean(td.get_text(" ", strip=True)) for td in tr.find_all(["td", "th"])]
        cells: list[str] = []
        carry = ""
        for c in raw:
            if not c:
                continue
            if c in ("$", "€", "£", "(", "$ ("):
                carry += c.replace(" ", "")
                continue
            if cells and c in (")", "%", ")%", "%)", "pts", "bps", "ppt", "ppts"):
                cells[-1] += c
                continue
            cells.append(carry + c)
            carry = ""
        cells = [re.sub(r"\s+\)", ")", re.sub(r"\(\s+", "(", c)) for c in cells]
        if cells:
            rows.append(cells)
    return rows


def _is_data_table(rows: list[list[str]]) -> bool:
    return len(rows) >= 2 and max(len(r) for r in rows) >= 2


def render_table(rows: list[list[str]]) -> str:
    return "\n".join(" | ".join(r) for r in rows)


def parse_filing(path: str | Path) -> list[Block]:
    soup = BeautifulSoup(Path(path).read_text(errors="ignore"), "lxml")
    for hidden in soup.find_all(["ix:header", "script", "style"]):
        hidden.decompose()
    body = soup.body

    # 1) Linearize into raw elements: data tables + leaf text containers, in document order.
    raw: list[tuple[str, Tag]] = []
    for el in body.find_all(["table", "div", "p"]):
        if el.find_parent("table") is not None:
            continue
        if el.name == "table":
            raw.append(("table", el))
        elif not el.find(["div", "p", "table"]):
            raw.append(("text", el))

    # 2) Infer the body text style: font size/color carrying the most characters.
    size_chars: collections.Counter = collections.Counter()
    color_chars: collections.Counter = collections.Counter()
    for kind, el in raw:
        if kind == "text":
            t = _clean(el.get_text(" ", strip=True))
            fs, _, col = _style(el)
            size_chars[fs] += len(t)
            color_chars[col] += len(t)
    body_fs = size_chars.most_common(1)[0][0] if size_chars else 10.0
    body_col = color_chars.most_common(1)[0][0] if color_chars else ""

    # Short lines repeated on many pages are running headers/footers.
    counts = collections.Counter(
        _clean(el.get_text(" ", strip=True)) for k, el in raw if k == "text"
    )

    blocks: list[Block] = []
    section, subsection = "", ""
    for kind, el in raw:
        if kind == "table":
            rows = _table_rows(el)
            if not rows:
                continue
            if _is_data_table(rows):
                blocks.append(Block("table", render_table(rows), section, subsection, rows=rows))
                continue
            # One-row layout table: banner heading ("ITEM 2. | MANAGEMENT'S ...") or a bullet/footnote.
            t = _clean(" ".join(" ".join(r) for r in rows))
        else:
            t = _clean(el.get_text(" ", strip=True))
        if not t or NOISE_RE.match(t):
            continue
        if len(t) < 60 and counts[t] > 8 and not ITEM_RE.match(t):
            continue

        fs, bold, col = _style(el)
        looks_heading = (
            len(t) <= 100
            and re.search(r"[A-Za-z]", t)
            and not BULLET_RE.match(t)
            and not t.endswith((".", ",", ";", ":"))
            and (fs > body_fs or bold or (col and col != body_col) or ITEM_RE.match(t) or NOTE_RE.match(t))
        ) or (ITEM_RE.match(t) and len(t) <= 140)

        if looks_heading:
            level = 1 if (ITEM_RE.match(t) or fs > body_fs + 3) else 2
            if level == 1:
                section, subsection = t, ""
            else:
                subsection = t
            blocks.append(Block("heading", t, section, subsection, level=level))
        else:
            blocks.append(Block("text", t, section, subsection))
    return blocks


def linearize(blocks: list[Block]) -> str:
    """Whole document as plain text (used by the fixed-size strategy)."""
    return "\n\n".join(b.text for b in blocks)
