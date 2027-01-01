"""Runs on Kaggle (CPU only): simulate all training photos with one recipe."""
import os
import subprocess
import sys
from pathlib import Path

CODE = Path("/kaggle/temp/src")
for name, text in FILES.items():
    path = CODE / ("eventcam_sim" if name.endswith(".py") else "splits") / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
env = dict(os.environ, PYTHONPATH=str(CODE), OMP_NUM_THREADS="1")
subprocess.run([sys.executable, "-u", "-m", "eventcam_sim.prepare_sim",
                CONFIG["recipe"], str(CODE / "splits"), "/kaggle/working",
                "/kaggle/temp"], env=env, check=True)
