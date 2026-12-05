#!/usr/bin/env python3
"""Write the job spec for one sweep case. Usage: make_case.py CASES.csv CASE_ID OUT.yaml"""
import csv, sys, yaml

ALPHA = {"steel": 1.172e-5, "stainless_steel": 4.2e-6, "aluminium": 9.7e-5, "copper": 1.11e-4}
PLATE_MM, NX, SIM_SECONDS = 120, 100, 60.0

cases_file, case_id, out = sys.argv[1], sys.argv[2], sys.argv[3]
row = next(r for r in csv.DictReader(open(cases_file)) if r["case"] == case_id)
dx = PLATE_MM / 1000 / (NX - 1)
dt = 0.2 * dx * dx / ALPHA[row["material"]]
steps = max(1, round(SIM_SECONDS / dt))        # same simulated time for every material
spec = {
    "name": f"sweep-case-{case_id}",
    "solver": "heat2d",
    "params": {
        "plate_size_mm": PLATE_MM, "grid": f"{NX}x{NX}", "material": row["material"],
        "initial_temp_c": 25,
        "edge_temp_c": {"left": float(row["edge_c"]), "right": 25, "top": 25, "bottom": 25},
        "time_steps": steps,
    },
}
yaml.safe_dump(spec, open(out, "w"), sort_keys=False)
print(f"case {case_id}: {row['material']} edge {row['edge_c']} C, {steps} steps = {SIM_SECONDS:.0f} s simulated")
