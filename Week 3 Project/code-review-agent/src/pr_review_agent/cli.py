"""Command line: review a PR or a folder, approve findings in the terminal, save the report.

  uv run pr-review-agent --pr EshwarKrishna/TGA#1
  uv run pr-review-agent --folder samples/planted_bugs --approve-all
"""
import argparse
import uuid

from langgraph.types import Command

from .graph import build_graph


def run(source: dict, approve_all: bool = False, quiet: bool = False) -> dict:
    app = build_graph()
    cfg = {"configurable": {"thread_id": str(uuid.uuid4())}}
    out = app.invoke({"source": source}, cfg)
    if out.get("fatal"):
        print("Stopped:", out["fatal"])
        return out
    findings = out["__interrupt__"][0].value["findings"] if "__interrupt__" in out else []
    decisions = {}
    for fd in findings:
        if not quiet:
            print(f"\n{fd['id']} [{fd['severity']}] {fd['path']}:{fd['line']} ({', '.join(fd['roles'])})")
            print(f"   {fd['title']}\n   trigger: {fd['trigger'][:300]}")
        if approve_all:
            decisions[fd["id"]] = {"action": "approve"}
        else:
            a = input("   approve / reject / edit? [a/r/e] ").strip().lower()
            if a.startswith("e"):
                decisions[fd["id"]] = {"action": "approve", "comment": input("   comment text: ")}
            else:
                decisions[fd["id"]] = {"action": "approve" if a.startswith("a") else "reject"}
    out = app.invoke(Command(resume=decisions), cfg)
    if not quiet:
        print("\nReport:", out.get("report_path"), "|", out.get("posted"))
    return out


def main() -> None:
    p = argparse.ArgumentParser(description="Multi-agent PR reviewer")
    p.add_argument("--pr", help="owner/repo#number")
    p.add_argument("--folder", help="review every Python file in a local folder")
    p.add_argument("--approve-all", action="store_true", help="approve every finding (testing only)")
    a = p.parse_args()
    if a.pr:
        repo, num = a.pr.split("#")
        run({"kind": "pr", "repo": repo, "number": int(num)}, a.approve_all)
    elif a.folder:
        run({"kind": "folder", "path": a.folder}, a.approve_all)
    else:
        p.error("give --pr or --folder")


if __name__ == "__main__":
    main()
