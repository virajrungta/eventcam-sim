"""Simulate every training photo with one recipe and save model-ready arrays.

Output: train.npy, train_labels.npy, prepare.json, and the raw events of the
first 50 recordings. Only training recordings are simulated: validation and
test data are always real.
"""

import csv
import hashlib
import io
import json
import sys
import tarfile
import time
import urllib.request
import zipfile
from dataclasses import asdict
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from . import clips, v2e_loader
from .prepare_real import key
from .simulate import RECIPES, read_thresholds, simulate
from .voxel import BINS, HEIGHT, WIDTH, events_to_input

# The original photos, CC BY 4.0: https://data.caltech.edu/records/mzrjq-6wc02
URL = "https://data.caltech.edu/records/mzrjq-6wc02/files/caltech-101.zip"
SHA256 = "331234750fc7f77520e50d9565e8b6907b03565e30320da1401130db08c61f91"
PERIOD = (0, int(clips.SECONDS * 1e6))

_job = {}


def get_photos(folder):
    """Download, verify and unpack the photos; return {name: path}."""
    folder = Path(folder)
    if not folder.exists():
        request = urllib.request.Request(URL, headers={"User-Agent": "python"})
        raw = urllib.request.urlopen(request, timeout=300).read()
        found = hashlib.sha256(raw).hexdigest()
        if found != SHA256:
            raise RuntimeError(f"photo checksum mismatch: {found}")
        inner = zipfile.ZipFile(io.BytesIO(raw)).read(
            "caltech-101/101_ObjectCategories.tar.gz")
        archive = tarfile.open(fileobj=io.BytesIO(inner))
        for m in archive:
            parts = m.name.split("/")
            if (m.isfile() and m.name.endswith(".jpg") and ".." not in parts
                    and not parts[-1].startswith("._")):
                path = folder / parts[-2] / parts[-1]
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(archive.extractfile(m).read())
    return {key(str(p)): p for p in folder.glob("*/*.jpg")}


def _start(recipe, thresholds, v2e_folder):
    import torch
    torch.set_num_threads(1)
    _job.update(recipe=recipe, thresholds=thresholds, v2e=v2e_folder)


def _convert(item):
    name, path = item
    events, size = simulate(clips.load_photo(path), _job["recipe"],
                            *_job["thresholds"][name], _job["v2e"])
    if len(events) == 0:
        return np.zeros((BINS, HEIGHT, WIDTH), np.float16), events
    return events_to_input(events, size, PERIOD), events


def main(recipe_id, splits_dir, out_dir, work_dir, limit=None, workers=4):
    splits_dir, out_dir, work_dir = Path(splits_dir), Path(out_dir), Path(work_dir)
    photos = get_photos(work_dir / "photos")
    v2e_folder = v2e_loader.fetch(work_dir / "v2e")
    rows = list(csv.DictReader(open(splits_dir / "train.csv")))
    rows = rows[:int(limit)] if limit else rows
    thresholds = read_thresholds(splits_dir / "thresholds.csv")
    missing = [r["name"] for r in rows
               if r["name"] not in photos or r["name"] not in thresholds]
    if missing:
        raise RuntimeError(f"{len(missing)} missing, e.g. {missing[:5]}")
    recipe, start = RECIPES[recipe_id], time.time()
    print(recipe_id, recipe, len(rows), "recordings", flush=True)
    out = np.lib.format.open_memmap(out_dir / "train.npy", "w+", np.float16,
                                    (len(rows), BINS, HEIGHT, WIDTH))
    counts, positive, bad, kept = [], [], [], {}
    items = [(r["name"], photos[r["name"]]) for r in rows]
    with Pool(int(workers), _start, (recipe, thresholds, v2e_folder)) as pool:
        for i, (grid, events) in enumerate(pool.imap(_convert, items, 4)):
            out[i] = grid
            counts.append(len(events))
            positive.append(float(events[:, 3].mean()) if len(events) else 0.0)
            if not np.isfinite(grid).all() or not grid.any():
                bad.append(rows[i]["name"])
            if i < 50:
                kept[rows[i]["name"]] = events.astype(np.int32)
            if (i + 1) % 250 == 0:
                print(f"{i + 1}/{len(rows)} {time.time() - start:.0f}s", flush=True)
    out.flush()
    np.savez_compressed(out_dir / "sample_events.npz", **kept)
    np.save(out_dir / "train_labels.npy", np.array([int(r["label"]) for r in rows]))
    info = {"recipe": recipe_id, "settings": asdict(recipe), "v2e": v2e_loader.COMMIT,
            "recordings": len(rows), "bad": bad, "events": counts,
            "median_events": float(np.median(counts)),
            "positive_share": float(np.mean(positive)),
            "seconds": round(time.time() - start)}
    # Written last: this file existing means the dataset is complete.
    (out_dir / "prepare.json").write_text(json.dumps(info))
    print({k: v for k, v in info.items() if k != "events"}, flush=True)
    if bad:  # fail the job, so that nothing trains on this dataset
        raise RuntimeError(f"{len(bad)} blank or invalid recordings: {bad[:5]}")


if __name__ == "__main__":
    main(*sys.argv[1:])
