"""Streamlit UI: run a review, approve / edit / reject each finding, then save (and optionally post)."""
import uuid
from pathlib import Path

import streamlit as st
from langgraph.types import Command

from pr_review_agent import config
from pr_review_agent.graph import build_graph

ROOT = Path(__file__).parent
SAMPLE = ROOT / "samples" / "planted_bugs" / "invoices"
SEV_COLOR = {"critical": "red", "high": "orange", "medium": "blue", "low": "gray"}
STEP_LABEL = {"load": "Loaded the code", "scan": "Ran ruff, bandit and the secrets check",
              "plan": "Planned which reviewer looks at what", "review": "A reviewer finished",
              "verify": "Checked evidence and ran the critic", "rank": "Merged duplicates and ranked",
              "publish": "Saved the report"}

st.set_page_config(page_title="PR Review Agent", page_icon="🔎", layout="wide")
ss = st.session_state
ss.setdefault("phase", "start")
app = build_graph()

st.title("🔎 PR Review Agent")
st.caption("Three reviewers (bugs, security, tests) plus scanners and a critic. "
           "Nothing is posted until you approve it.")

with st.sidebar:
    st.subheader("What to review")
    kind = st.radio("Source", ["GitHub pull request", "Planted-bug sample"], index=1, label_visibility="collapsed")
    pr = st.text_input("Pull request (owner/repo#number)", "EshwarKrishna/TGA#1",
                       disabled=kind != "GitHub pull request")
    st.divider()
    st.caption("Models: " + ", ".join(f"{k} = {v.split('/')[-1]}" for k, v in config.MODELS.items()))
    st.caption("May post to: " + (", ".join(sorted(config.POST_REPOS)) or "no repo (report only)"))
    if st.button("Start over"):
        for k in list(ss.keys()):
            del ss[k]
        st.rerun()


def source() -> dict:
    if kind == "Planted-bug sample":
        return {"kind": "folder", "path": str(SAMPLE), "title": "Planted-bug sample (invoices)"}
    repo, _, num = pr.partition("#")
    return {"kind": "pr", "repo": repo.strip(), "number": int(num or 0)}


if ss.phase == "start" and st.button("Run review", type="primary"):
    ss.thread = str(uuid.uuid4())
    cfg = {"configurable": {"thread_id": ss.thread}}
    done = 0
    with st.status("Reviewing…", expanded=True) as status:
        try:
            for update in app.stream({"source": source()}, cfg, stream_mode="updates"):
                for node, val in update.items():
                    if node == "__interrupt__":
                        continue
                    if node == "review":
                        done += 1
                        if done % 5 and done != 1:
                            continue
                        st.write(f"{STEP_LABEL[node]} ({done} so far)")
                    elif node == "plan" and val:
                        st.write(f"{STEP_LABEL[node]}: {len(val.get('plan', []))} reviewer jobs")
                    else:
                        st.write(STEP_LABEL.get(node, node))
        except Exception as e:  # network or provider failure: show it, keep the app alive
            status.update(label="The review stopped", state="error")
            st.error(f"{type(e).__name__}: {e}")
            st.stop()
        state = app.get_state(cfg)
        if state.values.get("fatal"):
            status.update(label="Stopped", state="error")
            st.error(state.values["fatal"])
            st.stop()
        status.update(label=f"Review ready: {len(state.values.get('findings', []))} findings to check", state="complete")
    ss.phase = "approve"
    st.rerun()

if ss.phase in ("approve", "done"):
    cfg = {"configurable": {"thread_id": ss.thread}}
    values = app.get_state(cfg).values
    findings = values.get("findings", [])
    st.subheader(values.get("title", ""))
    c = st.columns(4)
    c[0].metric("Findings to approve", len(findings))
    c[1].metric("Dropped by checks", len(values.get("dropped", [])))
    c[2].metric("Held back (over limit)", len(values.get("held_back", [])))
    c[3].metric("Problems during run", len(values.get("errors", [])))

    tab_review, tab_how = st.tabs(["Approve findings", "How the agent worked"])
    with tab_review:
        if ss.phase == "approve":
            if not findings:
                st.success("No findings survived the checks.")
            decisions = {}
            for fd in findings:
                sev = fd["severity"]
                with st.container(border=True):
                    st.markdown(f":{SEV_COLOR[sev]}[**{sev.upper()}**] **{fd['id']} · {fd['title']}**  \n"
                                f"`{fd['path']}:{fd['line']}` · {', '.join(fd['roles'])}"
                                + (f" · confirms `{fd['tool_rule']}`" if fd.get("tool_rule") else ""))
                    st.code(fd["quote"], language="python")
                    st.markdown(f"**What goes wrong:** {fd['trigger']}")
                    with st.expander("Suggested fix and critic's note"):
                        st.markdown(fd["suggestion"])
                        st.caption(f"Critic: {fd.get('critic', '')}")
                    left, right = st.columns([1, 3])
                    action = left.radio("Decision", ["approve", "reject"], key=f"a_{fd['id']}",
                                        index=0 if sev in ("critical", "high") else 1, horizontal=True)
                    text = right.text_area("Comment (edit before posting, optional)", key=f"t_{fd['id']}",
                                           placeholder="Leave empty to use the agent's text", height=68)
                    decisions[fd["id"]] = {"action": action, **({"comment": text} if text.strip() else {})}
            n = sum(d["action"] == "approve" for d in decisions.values())
            if st.button(f"Save report with {n} approved findings" + (" and post to GitHub" if
                         values.get("source", {}).get("repo") in config.POST_REPOS else ""), type="primary"):
                with st.spinner("Saving…"):
                    ss.result = app.invoke(Command(resume=decisions), cfg)
                ss.phase = "done"
                st.rerun()
        else:
            r = ss.get("result", {})
            st.success(f"Report saved: {r.get('report_path')}")
            st.info(f"GitHub: {r.get('posted')}")
            if r.get("report_path"):
                st.markdown(Path(r["report_path"]).read_text())

    with tab_how:
        st.markdown("**Plan (the orchestrator's decisions)**")
        st.dataframe([{"reviewer": j["role"], "file": j["path"], "why": j["why"]} for j in values.get("plan", [])],
                     width="stretch", hide_index=True)
        for n in values.get("plan_notes", []):
            st.caption(n)
        st.markdown("**Tools:** " + ", ".join(f"{k}: {v}" for k, v in values.get("tool_status", {}).items()))
        if values.get("dropped"):
            st.markdown("**Dropped by the evidence check or critic**")
            st.dataframe([{"by": d["dropped_by"], "where": f"{d['path'].split('/')[-1]}:{d['line']}",
                           "finding": d["title"], "why": d["why"][:160]} for d in values["dropped"]],
                         width="stretch", hide_index=True)
        if values.get("rejected_hits"):
            st.markdown("**Scanner hits the reviewers judged not real**")
            for r in values["rejected_hits"]:
                st.caption(r)
        if values.get("errors"):
            st.markdown("**Problems during the run (the review continued)**")
            for e in values["errors"]:
                st.warning(e)
