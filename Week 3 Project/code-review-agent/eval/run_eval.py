"""Score the agent against known bugs.

1. planted: 10 planted bugs in samples/planted_bugs (answer key) -> recall and false alarms
2. chipsight: 2 real known bugs in the Week 2 PR (EshwarKrishna/TGA#1) -> found or not

  uv run python eval/run_eval.py --label v2 [--skip-chipsight]
Model per agent comes from MODEL_* settings, e.g. MODEL_CRITIC=openai/gpt-4.1-mini.
"""
import argparse
import json
import time
from pathlib import Path

from pr_review_agent import config
from pr_review_agent.cli import run

ROOT = Path(__file__).resolve().parents[1]
KNOWN_CHIPSIGHT = [
    {"id": "K1", "file": "src/chip_10k_rag/graph.py", "lines": [426, 426],
     "what": "NUM_RE misses '$1,328M' (letter suffix), so unsupported numbers slip through the number check"},
    {"id": "K2", "file": "src/chip_10k_rag/graph.py", "lines": [225, 237],
     "what": "calculate allows ** so '9**9**9**9' hangs the app (resource exhaustion)"},
]


def match(findings: list[dict], key: list[dict]) -> tuple[dict, list[dict]]:
    found, extra = {}, []
    for fd in findings:
        hit = next((k for k in key if fd["path"].endswith(k["file"]) and k["lines"][0] - 1 <= fd["line"] <= k["lines"][1] + 1), None)
        if hit:
            found.setdefault(hit["id"], fd)
        else:
            extra.append(fd)
    return found, extra


def score(label: str, findings: list[dict], key: list[dict], secs: float, errors: list[str]) -> dict:
    found, extra = match(findings, key)
    tests_extra = [f for f in extra if f["roles"] == ["tests"]]
    false_alarms = [f for f in extra if f["roles"] != ["tests"]]
    return {"label": label, "found": f"{len(found)}/{len(key)}", "false_alarms": len(false_alarms),
            "test_suggestions": len(tests_extra), "seconds": round(secs), "errors": len(errors),
            "missed": [k["id"] + " " + k["what"][:60] for k in key if k["id"] not in found],
            "false_alarm_titles": [f"{f['path'].split('/')[-1]}:{f['line']} [{f['severity']}] {f['title']}" for f in false_alarms]}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--label", default="run")
    p.add_argument("--skip-chipsight", action="store_true")
    a = p.parse_args()
    out_dir = ROOT / "eval" / "results"
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = []

    key = json.loads((ROOT / "samples/planted_bugs/answer_key.json").read_text())["bugs"]
    t0 = time.time()
    res = run({"kind": "folder", "path": str(ROOT / "samples/planted_bugs/invoices"), "title": "planted bugs"},
              approve_all=True, quiet=True)
    rows.append(score("planted", res["findings"], key, time.time() - t0, res.get("errors", [])))

    if not a.skip_chipsight:
        t0 = time.time()
        res = run({"kind": "pr", "repo": "EshwarKrishna/TGA", "number": 1}, approve_all=True, quiet=True)
        r = score("chipsight", res["findings"], KNOWN_CHIPSIGHT, time.time() - t0, res.get("errors", []))
        r["total_findings"] = len(res["findings"])
        rows.append(r)

    summary = {"label": a.label, "models": config.MODELS, "results": rows}
    (out_dir / f"{a.label}.json").write_text(json.dumps(summary, indent=2))
    for r in rows:
        print(f"\n== {r['label']}: found {r['found']} | false alarms {r['false_alarms']} | "
              f"test suggestions {r['test_suggestions']} | {r['seconds']}s | errors {r['errors']}")
        for m in r["missed"]:
            print("   missed:", m)
        for t in r["false_alarm_titles"][:30]:
            print("   false alarm:", t)


if __name__ == "__main__":
    main()
