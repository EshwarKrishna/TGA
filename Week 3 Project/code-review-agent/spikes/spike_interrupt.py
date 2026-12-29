"""Spike: pause the graph for human approval, then resume the SAME run from a fresh process-like call."""
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import interrupt, Command

class S(TypedDict):
    findings: list[str]
    approved: list[str]
    posted: bool

def review(s: S):
    return {"findings": ["app.py:12 bare except", "graph.py:40 NUM_RE misses $1,328M"]}

def human_gate(s: S):
    decision = interrupt({"question": "Approve which findings?", "findings": s["findings"]})
    return {"approved": decision["approved"]}

def post(s: S):
    print("  would post:", s["approved"])
    return {"posted": True}

g = StateGraph(S)
g.add_node("review", review); g.add_node("human_gate", human_gate); g.add_node("post", post)
g.add_edge(START, "review"); g.add_edge("review", "human_gate"); g.add_edge("human_gate", "post"); g.add_edge("post", END)
app = g.compile(checkpointer=InMemorySaver())

cfg = {"configurable": {"thread_id": "pr-1"}}
out = app.invoke({"findings": [], "approved": [], "posted": False}, cfg)
print("1) paused:", "__interrupt__" in out, "| next node:", app.get_state(cfg).next)
out = app.invoke(Command(resume={"approved": ["graph.py:40 NUM_RE misses $1,328M"]}), cfg)
print("2) resumed, posted =", out["posted"], "| approved =", out["approved"])
