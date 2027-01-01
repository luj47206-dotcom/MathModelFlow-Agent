"""Restore the two chart inputs containing official measurements after --all."""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
timeline = pd.read_csv(ROOT / "support/replay/data/shared/T0_1_timeline.csv")
tasks = json.loads((ROOT / "solve/plot_tasks_outcome.json").read_text(encoding="utf-8-sig"))
for q, source in [(1, "fixed"), (2, "actual")]:
    data = f"solve/q{q}/outcome/T{q}_1_slots.csv"
    result = pd.read_csv(ROOT / data)
    measured = timeline.loc[timeline.source == source, ["slot", "start", "load_kw", "pv_kw"]]
    if q == 1:
        result = result.merge(measured, on="slot", how="left", validate="one_to_one")
    else:
        result = result.merge(measured.drop(columns="slot"), on="start", how="left", validate="one_to_one")
    if result.isna().any().any() or len(result) != (144 if q == 1 else 334 * 144):
        raise ValueError(f"Time series mismatch for Q{q}")
    local = f"support/replay/T{q}_1_slots.csv"
    result.to_csv(ROOT / local, index=False)
    for task in tasks["tasks"]:
        if task["data_file"] == data:
            task["data_file"] = local
(ROOT / "support/replay/plot_tasks_outcome.json").write_text(
    json.dumps(tasks, ensure_ascii=False, indent=2), encoding="utf-8"
)
print("Restored plot inputs in support/replay")
