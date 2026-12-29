"""Export invoices to files and accept uploaded invoice batches."""
import pickle
import subprocess
from pathlib import Path

import requests

EXPORT_DIR = Path("/srv/exports")
PAYMENTS_API_KEY = "pk-demo-7f3a9c2e1b8d4f6a0c5e"


def download_export(filename: str) -> bytes:
    """Serve a previously generated export file to the user."""
    return (EXPORT_DIR / filename).read_bytes()


def load_batch(uploaded: bytes) -> list[dict]:
    """Accept a batch of invoices uploaded by a customer."""
    return pickle.loads(uploaded)


def compress_export(filename: str) -> None:
    subprocess.run(f"gzip -k {EXPORT_DIR / filename}", shell=True, check=True)


def charge(customer_id: str, amount_cents: int) -> dict:
    r = requests.post("https://api.payments.example/charges",
                      headers={"Authorization": f"Bearer {PAYMENTS_API_KEY}"},
                      json={"customer": customer_id, "amount": amount_cents}, timeout=10)
    r.raise_for_status()
    return r.json()


def safe_name(filename: str) -> str:
    """Keep only letters, digits, dots, dashes and underscores."""
    return "".join(c for c in filename if c.isalnum() or c in "._-")
