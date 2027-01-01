"""Simulate recordings with v2e for one recipe of noise settings.

Each recording keeps the same trigger threshold and random seed in every
recipe, so two recipes differ only in the settings being tested.
"""

import csv
import logging
from dataclasses import dataclass

import numpy as np

from . import clips, v2e_loader

REFRACTORY_S = 0.0005  # written out so it cannot change with the v2e version


@dataclass(frozen=True)
class Recipe:
    mismatch: float = 0.0   # fraction of the threshold, at most MISMATCH_MAX
    leak_hz: float = 0.0
    shot_hz: float = 0.0
    cutoff_hz: float = 0.0  # 0 means no speed limit


MISMATCH_MAX = 0.04
ON = dict(mismatch=0.2, leak_hz=0.3, shot_hz=5.0, cutoff_hz=25.0)
_keys = dict(zip("1234", ON))
RECIPES = {"C0": Recipe(), "F0": Recipe(**ON)}
RECIPES |= {f"A{i}": Recipe(**{k: ON[k]}) for i, k in _keys.items()}
RECIPES |= {f"D{i}": Recipe(**{n: v for n, v in ON.items() if n != k})
            for i, k in _keys.items()}


def read_thresholds(path):
    with open(path) as f:
        return {r["name"]: (float(r["threshold"]), int(r["seed"]))
                for r in csv.DictReader(f)}


def simulate(photo, recipe, threshold, seed, v2e_folder):
    """Return events as int columns t (us), x, y, p (0/1), and the (h, w) size."""
    emulator_class = v2e_loader.load(v2e_folder)
    logging.getLogger("v2ecore").setLevel(logging.ERROR)
    emulator = emulator_class(
        pos_thres=threshold, neg_thres=threshold,
        sigma_thres=min(recipe.mismatch * threshold, MISMATCH_MAX),
        cutoff_hz=recipe.cutoff_hz, leak_rate_hz=recipe.leak_hz,
        shot_noise_rate_hz=recipe.shot_hz, refractory_period_s=REFRACTORY_S,
        seed=seed, device="cpu")
    import atexit
    atexit.unregister(emulator.cleanup)  # otherwise v2e keeps every one alive
    times = np.linspace(0, clips.SECONDS, clips.FRAMES)
    found = []
    for t, frame in zip(times, clips.make_clip(photo, clips.camera_path())):
        events = emulator.generate_events(frame, float(t))
        if events is not None:
            found.append(events)
    size = photo.shape[0] - clips.CROP, photo.shape[1] - clips.CROP
    events = np.concatenate(found) if found else np.zeros((0, 4))
    out = np.empty(events.shape, dtype=np.int64)
    out[:, 0] = np.round(events[:, 0] * 1e6)
    out[:, 1:3] = events[:, 1:3]
    out[:, 3] = events[:, 3] > 0
    return out, size
