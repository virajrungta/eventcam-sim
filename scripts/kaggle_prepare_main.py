"""Runs on Kaggle: download, verify and convert the real recordings."""
import os
import subprocess
import sys
from pathlib import Path

CODE = Path("/kaggle/temp/src")
for name, text in FILES.items():
    path = CODE / ("eventcam_sim" if name.endswith(".py") else "splits") / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "gdown"], check=True)
env = dict(os.environ, PYTHONPATH=str(CODE), OMP_NUM_THREADS="1")
subprocess.run([sys.executable, "-u", "-m", "eventcam_sim.prepare_real",
                str(CODE / "splits"), "/kaggle/working",
                "/kaggle/temp/ncaltech101.zip"], env=env, check=True)
