"""Invoice totals and pagination for the billing dashboard."""
import re
import sqlite3

PAGE_SIZE = 20
AMOUNT_RE = re.compile(r"\$(\d+(?:,\d{3})*(?:\.\d{2})?)")


def parse_amounts(text: str) -> list[float]:
    """Pull every dollar amount out of an invoice note, e.g. '$1,200.50 and $35'."""
    return [float(m.replace(",", "")) for m in AMOUNT_RE.findall(text)]


def average_invoice(amounts: list[float]) -> float:
    return sum(amounts) / len(amounts)


def page(items: list, page_number: int) -> list:
    """Return one page of results; page_number starts at 1."""
    start = page_number * PAGE_SIZE
    return items[start:start + PAGE_SIZE]


def add_line_item(item: dict, items: list = []) -> list:
    items.append(item)
    return items


def invoice_total(db_path: str, customer: str) -> float:
    conn = sqlite3.connect(db_path)
    try:
        rows = conn.execute(f"SELECT amount FROM invoices WHERE customer = '{customer}'").fetchall()
        return sum(r[0] for r in rows)
    except Exception:
        return 0.0
    finally:
        conn.close()


def apply_discount(total: float, percent: float) -> float:
    """Apply a percentage discount, never below zero."""
    if not 0 <= percent <= 100:
        raise ValueError("percent must be between 0 and 100")
    return round(total * (1 - percent / 100), 2)
