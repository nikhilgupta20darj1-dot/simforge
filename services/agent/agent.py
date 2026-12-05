#!/usr/bin/env python3
"""SimForge agent: a tiny 'Lucy' that connects the API to Slurm.

Every few seconds it
  1. picks up API jobs in status 'submitted', writes their input + job script to shared
     storage, submits them over SSH with sbatch, and marks them 'queued';
  2. asks Slurm (sacct over SSH) about jobs that are queued/running and reports
     their new status back to the API (running / done / failed / cancelled).
"""
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader, StrictUndefined

API = os.getenv("SIMFORGE_API", "http://localhost:8000/api/v1")
SUBMIT_HOST = os.getenv("SUBMIT_HOST", "slurm-ctl")
JOBS_ROOT = Path(os.getenv("JOBS_ROOT", "/shared/jobs/api"))
PARTITION = os.getenv("PARTITION", "compute")
TIME_LIMIT = os.getenv("TIME_LIMIT", "00:20:00")
POLL_SECONDS = int(os.getenv("POLL_SECONDS", "10"))

TEMPLATES = Environment(loader=FileSystemLoader(Path(__file__).parent),
                        undefined=StrictUndefined, keep_trailing_newline=True)

# Slurm state -> API status
STATE_MAP = {"PENDING": "queued", "CONFIGURING": "queued", "RUNNING": "running",
             "COMPLETING": "running", "COMPLETED": "done", "FAILED": "failed",
             "TIMEOUT": "failed", "OUT_OF_MEMORY": "failed", "NODE_FAIL": "failed",
             "BOOT_FAIL": "failed", "DEADLINE": "failed", "PREEMPTED": "failed",
             "CANCELLED": "cancelled"}


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)


def api(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(API + path, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as r:
        return json.loads(r.read())


def ssh(command):
    """Run a command on the submit host. BatchMode = never prompt for a password."""
    return subprocess.run(["ssh", "-o", "BatchMode=yes", SUBMIT_HOST, command],
                          capture_output=True, text=True, timeout=30)


def submit(job):
    workdir = JOBS_ROOT / f"job-{job['id']}"
    workdir.mkdir(parents=True, exist_ok=True)
    spec = job["spec"]
    (workdir / "spec.yaml").write_text(yaml.safe_dump(
        {"name": spec["name"], "solver": spec["solver"], "params": spec["params"]}, sort_keys=False))
    script = TEMPLATES.get_template("job.sbatch.j2").render(
        job=job, workdir=workdir, partition=PARTITION, time_limit=TIME_LIMIT)
    (workdir / "job.sbatch").write_text(script)

    r = ssh(f"sbatch --parsable {workdir}/job.sbatch")
    if r.returncode != 0:
        msg = (r.stderr or r.stdout).strip()[:500]
        api("PATCH", f"/jobs/{job['id']}", {"status": "failed", "message": f"sbatch failed: {msg}"})
        log(f"job {job['id']}: sbatch FAILED -> {msg}")
        return
    slurm_id = r.stdout.strip().split(";")[0]
    api("PATCH", f"/jobs/{job['id']}", {"status": "queued", "slurm_job_id": slurm_id})
    log(f"job {job['id']}: submitted as Slurm job {slurm_id}")


def slurm_state(slurm_id):
    r = ssh(f"sacct -j {slurm_id} -X -n -P -o State")
    lines = [l for l in r.stdout.split() if l]
    return lines[0].split()[0] if lines else None   # e.g. "CANCELLED by 1000" -> "CANCELLED"


def sync(job):
    state = slurm_state(job["slurm_job_id"])
    if state is None:
        return
    new = STATE_MAP.get(state, job["status"])
    if new == job["status"]:
        return
    if job["status"] == "queued" and new in ("done", "failed"):
        api("PATCH", f"/jobs/{job['id']}", {"status": "running"})   # keep the state machine legal
    update = {"status": new}
    summary = JOBS_ROOT / f"job-{job['id']}" / "results" / "summary.json"
    if new == "done" and summary.exists():
        s = json.loads(summary.read_text())
        update.update(runtime_s=s["runtime_s"], message=f"max temp {s['max_temp_c']:.2f} C, ranks {s['ranks']}")
    elif new in ("failed", "cancelled"):
        update["message"] = f"Slurm state {state}"
    api("PATCH", f"/jobs/{job['id']}", update)
    log(f"job {job['id']}: {job['status']} -> {new} (Slurm {state})")


def main():
    log(f"agent started: API={API} submit host={SUBMIT_HOST} jobs={JOBS_ROOT}")
    while True:
        try:
            for job in api("GET", "/jobs?status=submitted"):
                submit(job)
            for status in ("queued", "running"):
                for job in api("GET", f"/jobs?status={status}"):
                    if job.get("slurm_job_id"):
                        sync(job)
        except Exception as exc:      # keep running; report and retry next cycle
            log(f"error: {exc}")
        if "--once" in sys.argv:
            break
        time.sleep(POLL_SECONDS)


if __name__ == "__main__":
    main()
