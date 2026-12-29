"""Day-1 test: run the 3 reviewers + evidence check on a PR, print what survives."""
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pr_review_agent import evidence, reviewers, scanners, sources

repo, number = sys.argv[1], int(sys.argv[2])
t0 = time.time()
target = sources.from_pr(repo, number)
ruff, bandit = scanners.run_ruff(target.files), scanners.run_bandit(target.files)
tests = [f.path for f in target.files if f.is_test]
print(target.title, "|", len(target.files), "files | ruff ok:", ruff.ok, "| bandit ok:", bandit.ok)

jobs = []
for f in target.files:
    if f.is_test:
        continue
    hits = {"bugs": [h for h in ruff.hits if h.path == f.path],
            "security": [h for h in bandit.hits if h.path == f.path], "tests": []}
    for role in ("bugs", "security", "tests"):
        jobs.append((role, f, hits[role]))

def run(job):
    role, f, hits = job
    try:
        return role, f, reviewers.review_file(role, f, hits, tests), None
    except Exception as e:
        return role, f, None, f"{type(e).__name__}: {e}"

kept, dropped, rejected, errors = [], [], [], []
with ThreadPoolExecutor(6) as pool:
    for role, f, rev, err in pool.map(run, jobs):
        if err:
            errors.append((role, f.path, err)); continue
        rejected += [(role, f.path, r) for r in rev.rejected_tool_hits]
        for fd in rev.findings:
            c = evidence.check(f, fd.line, fd.quote)
            row = {"role": role, "file": f.path.split("/")[-1], **fd.model_dump(), "line": c.line, "check": c.note}
            (kept if c.ok else dropped).append(row)

order = {"critical": 0, "high": 1, "medium": 2, "low": 3}
kept.sort(key=lambda r: (order[r["severity"]], r["role"]))
print(f"\n{len(jobs)} reviewer calls in {time.time() - t0:.0f}s | kept {len(kept)} | dropped by evidence check {len(dropped)} | errors {len(errors)}")
for r in kept:
    print(f"[{r['severity']:8}] {r['role']:8} {r['file']}:{r['line']}  {r['title']}  {('(' + r['check'] + ')') if r['check'] else ''}")
print("\nDROPPED:")
for r in dropped:
    print(f"  {r['role']} {r['file']}:{r['line']} {r['title']} -> {r['check']} | quote={r['quote'][:60]!r}")
print("\nREJECTED TOOL HITS:")
for r in rejected:
    print(" ", r)
print("\nERRORS:", errors)
Path("spikes/out").mkdir(exist_ok=True)
Path(f"spikes/out/pr{number}.json").write_text(json.dumps({"kept": kept, "dropped": dropped, "rejected": rejected}, indent=2))
