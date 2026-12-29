"""Drive the Streamlit app headlessly: run on the planted sample, reject one finding, save."""
from streamlit.testing.v1 import AppTest

at = AppTest.from_file("../app.py", default_timeout=300)
at.run()
at.sidebar.radio[0].set_value("Planted-bug sample").run()
at.button[0].click().run()          # "Run review" (sidebar "Start over" is in at.sidebar)
print("phase:", at.session_state["phase"], "| exceptions:", [e.value for e in at.exception])
print("metrics:", [(m.label, m.value) for m in at.metric])
radios = [r for r in at.radio if r.key and r.key.startswith("a_")]
print("findings shown:", len(radios), [r.value for r in radios])
if radios:
    radios[0].set_value("reject")
    at.text_area[1].input("Edited by a human: please fix this before merging.") if len(at.text_area) > 1 else None
    at.run()
save = [b for b in at.button if b.label.startswith("Save report")][0]
print("button:", save.label)
save.click().run()
print("phase:", at.session_state["phase"], "| exceptions:", [e.value for e in at.exception])
print([s.value for s in at.success], [i.value for i in at.info])
