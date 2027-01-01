"""Runs on Kaggle: work through JOBS, one worker per GPU."""
import json
import os
import subprocess
import sys
import threading
import time
from pathlib import Path

START = time.time()
OUT = Path("/kaggle/working")
CODE = Path("/kaggle/temp/src")


def find(slug):
    name = slug.split("/")[1]
    hits = [p.parent for p in Path("/kaggle/input").rglob("prepare.json")
            if name in p.parts]
    if len(hits) != 1:
        raise RuntimeError(f"expected one input for {slug}, found {hits}")
    return str(hits[0])


def worker(gpu, jobs, lock, failures, durations):
    while True:
        with lock:
            expected = max(durations) if durations else CONFIG["expected_seconds"]
            left = CONFIG["budget_seconds"] - (time.time() - START)
            if not jobs or left < expected * 1.15:
                return
            job = jobs.pop(0)
        began = time.time()
        command = [sys.executable, "-u", "-m", "eventcam_sim.train",
                   "--train-data", find(job["train_data"]),
                   "--real-data", find(CONFIG["real_data"]),
                   "--out", str(OUT), "--setup", job["setup"],
                   "--seed", str(job["seed"]), "--epochs", str(CONFIG["epochs"])]
        env = dict(os.environ, CUDA_VISIBLE_DEVICES=str(gpu), PYTHONPATH=str(CODE))
        code = subprocess.run(command, env=env).returncode
        with lock:
            if code:
                failures.append(f"{job['setup']}-s{job['seed']}")
            else:
                durations.append(time.time() - began)


for name, text in FILES.items():
    path = CODE / "eventcam_sim" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
subprocess.run(["nvidia-smi", "-L"], check=True)
# Fetch the pretrained weights once, so the two workers do not race for them.
subprocess.run([sys.executable, "-c",
                "from eventcam_sim.train import build_model; build_model()"],
               env=dict(os.environ, PYTHONPATH=str(CODE)), check=True)
jobs, lock, failures, durations = list(CONFIG["jobs"]), threading.Lock(), [], []
threads = [threading.Thread(target=worker, args=(g, jobs, lock, failures, durations))
           for g in range(2)]
[t.start() for t in threads]
[t.join() for t in threads]
summary = {"failed": failures, "not_started": jobs,
           "seconds": round(time.time() - START)}
(OUT / "summary.json").write_text(json.dumps(summary))
print("SUMMARY", summary)
