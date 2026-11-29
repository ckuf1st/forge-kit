import json
from pathlib import Path

plan = json.loads((Path(__file__).with_name("link_fix_plan.json")).read_text(encoding="utf-8"))
for e in plan:
    cands = ", ".join(e["all_candidates"])
    print(f"{e['confidence']:.2f} | {e['note']} | {e['broken']} -> {cands}")
