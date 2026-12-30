# Screenshots for the main README

Save each screenshot here as a PNG, using exactly these file names. Start the app with `uv run streamlit run app.py`; it opens on the Planted-bug sample.

| File name | What to capture |
|---|---|
| `home.png` | The home page before a run: title, sidebar with "Planted-bug sample" selected, models and "May post to: no repo (report only)", and the Run review button |
| `progress.png` | The "Reviewing…" box while it runs, showing the steps ticking through (load, scan, plan, reviewers, verify, rank) |
| `approve.png` | The "Approve findings" tab: the 4 numbers at the top and the first 2–3 finding cards (severity, code, "What goes wrong", approve / reject) |
| `how-it-worked.png` | The "How the agent worked" tab: the plan table with the "why" column and the "Dropped by the evidence check or critic" table |
| `report.png` | After clicking Save: "Report saved: …" and "GitHub: not posted (report only)", with the top of the report |
| `eval-run.png` | Optional: the terminal after `uv run python eval/run_eval.py --label my-run` |

Tip: reject one finding before you click Save, so the button says "Save report with N approved findings" and shows the human-in-the-loop step.
