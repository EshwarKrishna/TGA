"""ChipSight visual theme: CSS + small HTML components (chip logo, badges, coverage map)."""

from __future__ import annotations

GREEN = "#19E3A1"
GOLD = "#E0A458"

# Faint circuit-board traces (copper lines + vias), tiled behind the app.
_CIRCUIT = (
    "data:image/svg+xml;utf8,"
    "<svg xmlns='http://www.w3.org/2000/svg' width='220' height='220'>"
    "<g fill='none' stroke='%2319E3A1' stroke-opacity='0.06' stroke-width='1.3'>"
    "<path d='M0 40h60l20 20h50l15 15h75'/><path d='M220 150h-55l-20-20H85l-15 15H0'/>"
    "<path d='M40 0v25l20 20'/><path d='M170 220v-35l-20-20'/><path d='M110 0v45'/><path d='M95 220v-55'/>"
    "</g><g fill='%23E0A458' fill-opacity='0.10'>"
    "<circle cx='60' cy='45' r='3'/><circle cx='130' cy='60' r='3'/><circle cx='145' cy='130' r='3'/>"
    "<circle cx='85' cy='130' r='3'/><circle cx='110' cy='45' r='2.5'/><circle cx='95' cy='165' r='2.5'/>"
    "</g></svg>"
)

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@400;500;700&display=swap');

:root {{ --green:{GREEN}; --gold:{GOLD}; --panel:#0F1720; --line:#1E2A36; --muted:#8B98A5; }}

html, body, [data-testid="stAppViewContainer"], .stMarkdown, button, input, textarea {{
  font-family: 'Inter', system-ui, sans-serif;
}}
code, pre, .mono {{ font-family: 'JetBrains Mono', ui-monospace, monospace !important; }}

/* circuit-board background with a soft glow behind the header */
[data-testid="stAppViewContainer"] {{
  background:
    radial-gradient(900px 420px at 18% -8%, rgba(25,227,161,0.10), transparent 60%),
    radial-gradient(700px 380px at 95% 0%, rgba(224,164,88,0.08), transparent 60%),
    url("{_CIRCUIT}"), #070B10;
}}
[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ padding-top: 2.2rem; max-width: 1100px; }}

/* ---------- hero ---------- */
.cs-hero {{ display:flex; align-items:center; gap:22px; padding: 8px 0 6px; }}
.cs-title {{
  font-size: 3.0rem; font-weight: 800; letter-spacing: -0.02em; line-height: 1;
  background: linear-gradient(90deg, var(--green) 0%, #7FF0CB 45%, var(--gold) 100%);
  -webkit-background-clip: text; background-clip: text; color: transparent;
}}
.cs-tag {{ color: #C9D4DE; font-size: 1.05rem; margin-top: 8px; }}
.cs-tag b {{ color: #fff; font-weight: 600; }}
.cs-pins {{ display:flex; flex-wrap:wrap; gap:8px; margin: 18px 0 8px; }}
.cs-pin {{
  font-family:'JetBrains Mono', monospace; font-size: 0.78rem; color: #CFE9DF;
  border: 1px solid rgba(25,227,161,0.35); background: rgba(25,227,161,0.06);
  padding: 4px 10px; border-radius: 3px; position: relative;
}}
.cs-pin::before {{
  content:""; position:absolute; left:-5px; top:50%; width:5px; height:1px; background: var(--green); opacity:.6;
}}
.cs-pin.gold {{ border-color: rgba(224,164,88,0.45); background: rgba(224,164,88,0.07); color:#F3DDBF; }}

/* ---------- feature cards (empty state) ---------- */
.cs-grid {{ display:grid; grid-template-columns: repeat(4, 1fr); gap: 12px; margin: 18px 0 8px; }}
.cs-card {{
  background: linear-gradient(180deg, rgba(15,23,32,0.92), rgba(10,16,22,0.92));
  border: 1px solid var(--line); border-radius: 10px; padding: 14px 14px 12px; position: relative; overflow:hidden;
}}
.cs-card::after {{ /* little gold contact pad in the corner */
  content:""; position:absolute; right:10px; top:10px; width:8px; height:8px; border-radius:2px;
  background: var(--gold); opacity:.55; box-shadow: -12px 0 0 rgba(224,164,88,.25);
}}
.cs-card h4 {{ margin: 6px 0 4px; font-size: 0.95rem; color:#fff; }}
.cs-card p {{ margin:0; font-size: 0.82rem; color: var(--muted); line-height:1.35; }}
.cs-card .ico {{ font-size: 1.3rem; }}
@media (max-width: 900px) {{ .cs-grid {{ grid-template-columns: repeat(2, 1fr); }} }}

.cs-section {{
  font-family:'JetBrains Mono', monospace; font-size: 0.72rem; letter-spacing: .14em; text-transform: uppercase;
  color: var(--green); opacity: .85; margin: 18px 0 8px;
}}

/* ---------- sidebar as a control panel ---------- */
[data-testid="stSidebar"] {{
  background: linear-gradient(180deg, #0B121A 0%, #070B10 100%);
  border-right: 1px solid var(--line);
}}
[data-testid="stSidebar"] .stButton > button {{
  width: 100%; text-align: left; justify-content: flex-start;
  background: rgba(25,227,161,0.04); border: 1px solid var(--line); color: #D6E2EC;
  border-radius: 8px; font-size: 0.83rem; padding: 8px 10px; transition: all .15s ease;
}}
[data-testid="stSidebar"] .stButton > button:hover {{
  border-color: var(--green); color: #fff; background: rgba(25,227,161,0.10);
  box-shadow: 0 0 0 1px rgba(25,227,161,.25), 0 0 18px rgba(25,227,161,.12);
}}

/* coverage map */
.cs-cov {{ width:100%; border-collapse: separate; border-spacing: 0 6px; }}
.cs-cov td {{ font-size: .78rem; }}
.cs-cov .tk {{ font-family:'JetBrains Mono', monospace; font-weight:700; color:#fff; width:52px; }}
.cs-q {{
  font-family:'JetBrains Mono', monospace; font-size:.68rem; text-align:center; padding: 4px 2px;
  border:1px solid rgba(25,227,161,.35); background: rgba(25,227,161,.07); border-radius:3px; color:#CFE9DF;
}}
.cs-q small {{ display:block; color: var(--muted); font-size:.62rem; }}

/* ---------- chat ---------- */
[data-testid="stChatMessage"] {{
  background: rgba(15,23,32,0.72); border: 1px solid var(--line); border-radius: 12px;
  padding: 14px 16px; backdrop-filter: blur(2px);
}}
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]),
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]) {{
  border-left: 3px solid var(--green);
}}
[data-testid="stChatMessage"] table {{ font-size: .88rem; }}
[data-testid="stChatMessage"] th {{ color: var(--green); font-family:'JetBrains Mono', monospace; font-size:.78rem; }}
[data-testid="stExpander"] {{ border: 1px solid var(--line) !important; border-radius: 10px !important; background: rgba(7,11,16,.55); }}
[data-testid="stExpander"] summary {{ font-family:'JetBrains Mono', monospace; font-size: .8rem; color:#BFD0DC; }}
[data-testid="stChatInput"] textarea {{ font-size: .95rem; }}
[data-testid="stChatInput"] > div {{ border: 1px solid rgba(25,227,161,.35) !important; border-radius: 12px !important; }}

/* answer meta badges */
.cs-meta {{ display:flex; flex-wrap:wrap; gap:6px; margin: 4px 0 10px; }}
.cs-badge {{
  font-family:'JetBrains Mono', monospace; font-size:.7rem; padding: 2px 8px; border-radius: 3px;
  border: 1px solid var(--line); color: #BFD0DC; background: rgba(255,255,255,.02);
}}
.cs-badge.ok {{ border-color: rgba(25,227,161,.45); color: #9EF5D4; }}
.cs-badge.warn {{ border-color: rgba(224,164,88,.55); color: #F3D2A6; }}
.cs-src {{ font-family:'JetBrains Mono', monospace; font-size:.78rem; color: var(--gold); margin-top: 8px; }}

.cs-footer {{ text-align:center; color:#5C6B78; font-size:.72rem; margin-top: 28px; font-family:'JetBrains Mono', monospace; }}
</style>
"""


def chip_logo(size: int = 76) -> str:
    """A small IC package with pins and a lens on the die (ChipSight)."""
    pins = []
    for i in range(5):
        p = 18 + i * 7
        pins += [
            f"<rect x='{p}' y='4' width='3' height='9' rx='1'/>",
            f"<rect x='{p}' y='51' width='3' height='9' rx='1'/>",
            f"<rect x='4' y='{p}' width='9' height='3' rx='1'/>",
            f"<rect x='51' y='{p}' width='9' height='3' rx='1'/>",
        ]
    return f"""
<svg width="{size}" height="{size}" viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg" aria-label="ChipSight logo">
  <defs>
    <linearGradient id="csg" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="{GREEN}"/><stop offset="1" stop-color="{GOLD}"/>
    </linearGradient>
    <filter id="glow"><feGaussianBlur stdDeviation="1.6" result="b"/><feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>
  </defs>
  <g fill="{GOLD}" opacity=".85">{''.join(pins)}</g>
  <rect x="13" y="13" width="38" height="38" rx="6" fill="#0F1720" stroke="url(#csg)" stroke-width="2"/>
  <rect x="20" y="20" width="24" height="24" rx="3" fill="none" stroke="{GREEN}" stroke-opacity=".35"/>
  <circle cx="32" cy="32" r="8" fill="none" stroke="url(#csg)" stroke-width="2.4" filter="url(#glow)"/>
  <circle cx="32" cy="32" r="3" fill="{GREEN}"/>
  <line x1="37.5" y1="37.5" x2="43" y2="43" stroke="{GOLD}" stroke-width="2.6" stroke-linecap="round"/>
</svg>"""


def hero(stats: list[tuple[str, bool]]) -> str:
    pins = "".join(f"<span class='cs-pin{' gold' if gold else ''}'>{s}</span>" for s, gold in stats)
    return f"""
<div class="cs-hero">
  {chip_logo()}
  <div>
    <div class="cs-title">ChipSight</div>
    <div class="cs-tag">Ask <b>NVIDIA</b>, <b>AMD</b> &amp; <b>Intel</b>'s quarterly filings anything, with cited answers.</div>
  </div>
</div>
<div class="cs-pins">{pins}</div>"""


FEATURES = [
    ("⚖️", "Compare companies", "One question, three 10-Qs: periods aligned even when fiscal calendars differ."),
    ("🧮", "Exact math", "Growth, gaps and ratios are computed by a Python calculator, never guessed."),
    ("📌", "Every number cited", "Each figure links to the excerpt it came from, and is checked against it."),
    ("🛑", "Knows its limits", "If the filings don't say it, ChipSight says so instead of guessing."),
]


def feature_cards() -> str:
    cards = "".join(
        f"<div class='cs-card'><div class='ico'>{i}</div><h4>{t}</h4><p>{d}</p></div>" for i, t, d in FEATURES
    )
    return f"<div class='cs-grid'>{cards}</div>"


def coverage_map(manifest: list[dict]) -> str:
    rows = {}
    for m in manifest:
        rows.setdefault(m["ticker"], []).append(m)
    out = ["<table class='cs-cov'>"]
    for tk in ("NVDA", "AMD", "INTC"):
        cells = "".join(
            f"<td><div class='cs-q'>FY{str(m['fiscal_year'])[2:]} {m['fiscal_quarter']}"
            f"<small>{m['period_end'][5:].replace('-', '/')}</small></div></td>"
            for m in sorted(rows.get(tk, []), key=lambda r: r["period_end"])
        )
        out.append(f"<tr><td class='tk'>{tk}</td>{cells}</tr>")
    out.append("</table>")
    return "".join(out)


def meta_badges(res: dict) -> str:
    t = res.get("timings", {}).get("total_ms")
    b = []
    if t:
        b.append(("⏱ " + f"{t/1000:.1f}s", ""))
    b.append(("◧ " + ("structure-aware" if res.get("strategy") == "semantic" else "fixed-size"), ""))
    b.append(("⇅ rerank " + ("on" if res.get("rerank") else "off"), ""))
    if res.get("refused"):
        b.append(("🛑 not in filings", "warn"))
    else:
        n = len(res.get("sources") or [])
        b.append((f"📌 {n} source{'s' if n != 1 else ''}", "ok" if n else "warn"))
        if "unsupported_numbers" in res:
            b.append(("✓ numbers verified", "ok") if not res["unsupported_numbers"] else ("⚠ unverified numbers", "warn"))
        if res.get("calculations"):
            b.append((f"🧮 {len(res['calculations'])} calc", "ok"))
    return "<div class='cs-meta'>" + "".join(f"<span class='cs-badge {c}'>{s}</span>" for s, c in b) + "</div>"
