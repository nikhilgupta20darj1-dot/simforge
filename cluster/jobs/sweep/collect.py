#!/usr/bin/env python3
"""Collect sweep results into results.csv and pick the best material per edge temperature.
Usage: collect.py SWEEP_DIR"""
import csv, json, sys
from pathlib import Path

sweep = Path(sys.argv[1])
cases = list(csv.DictReader(open(sweep / "cases.csv")))
rows, missing = [], []
for c in cases:
    f = sweep / f"case-{c['case']}" / "summary.json"
    if not f.exists():
        missing.append(c["case"]); continue
    s = json.loads(f.read_text())
    rows.append({"case": c["case"], "material": c["material"], "edge_c": int(c["edge_c"]),
                 "mean_temp_c": round(s["mean_temp_c"], 2), "runtime_s": s["runtime_s"]})

with open(sweep / "results.csv", "w", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)

print(f"Collected {len(rows)} of {len(cases)} cases -> {sweep / 'results.csv'}")
if missing:
    print(f"Missing cases: {', '.join(missing)}")
print("\nGoal: spread heat away from the hot edge fastest (highest mean plate temperature after 60 s)\n")
for edge in sorted({r["edge_c"] for r in rows}):
    group = sorted((r for r in rows if r["edge_c"] == edge), key=lambda r: -r["mean_temp_c"])
    ranking = ", ".join(f"{r['material']} {r['mean_temp_c']} C" for r in group)
    print(f"Edge {edge} C -> best: {group[0]['material']:<16} ({ranking})")
