"""Download N-Caltech101, verify it, and save model-ready arrays.

Output: {train,valid}.npy, {train,valid}_labels.npy, test.npy,
test_labels.npy and prepare.json.
"""

import csv
import hashlib
import json
import sys
import time
import zipfile
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from .voxel import BINS, HEIGHT, WIDTH, events_to_input, read_ncaltech_bin

# The dataset authors' own Google Drive copy, linked from
# https://sites.google.com/site/garrickorchard/datasets/n-caltech101
DRIVE_ID = "1hr28hw9i9xOR_-KqdTB5aSbj2XkOdZVG"
# Published with the same file at https://data.mendeley.com/datasets/cy6cvx3ryv/1
SHA256 = "c70d387facd67f38f04a6f0afc4b1181416f2610cb924afa1f16fed99f7ebb9f"

_zip = None


def download(path):
    import gdown

    start = time.time()
    if not gdown.download(id=DRIVE_ID, output=str(path), quiet=True):
        raise RuntimeError("Google Drive did not provide the file")
    print(f"downloaded {Path(path).stat().st_size / 1e9:.2f} GB in "
          f"{time.time() - start:.0f} s", flush=True)
    with open(path, "rb") as f:
        found = hashlib.file_digest(f, "sha256").hexdigest()
    if found != SHA256:
        raise RuntimeError(f"checksum mismatch: {found}")
    print("checksum OK", flush=True)


def key(name):
    """'.../Faces_easy/image_0001.bin' -> 'faces_easy/image_0001'."""
    parts = name.lower().rsplit(".", 1)[0].split("/")
    return "/".join(parts[-2:])


def _open(path):
    global _zip
    _zip = zipfile.ZipFile(path)


def _convert(member):
    events = read_ncaltech_bin(_zip.read(member))
    grid = events_to_input(events)
    return grid, len(events), float(events[:, 3].mean())


def main(splits_dir, out_dir, zip_path):
    splits_dir, out_dir = Path(splits_dir), Path(out_dir)
    if not Path(zip_path).exists():
        download(zip_path)
    members = {key(n): n for n in zipfile.ZipFile(zip_path).namelist()
               if n.lower().endswith(".bin")}
    print("recordings in archive:", len(members), flush=True)
    info = {"archive_recordings": len(members)}
    with Pool(4, _open, (str(zip_path),)) as pool:
        for split in ("train", "valid", "test"):
            rows = list(csv.DictReader(open(splits_dir / f"{split}.csv")))
            missing = [r["name"] for r in rows if r["name"] not in members]
            if missing:
                raise RuntimeError(f"{len(missing)} missing, e.g. {missing[:5]}")
            out = np.lib.format.open_memmap(
                out_dir / f"{split}.npy", "w+", np.float16,
                (len(rows), BINS, HEIGHT, WIDTH))
            counts, positive, empty = [], [], []
            names = [members[r["name"]] for r in rows]
            for i, (grid, n, p) in enumerate(pool.imap(_convert, names, 8)):
                out[i] = grid
                counts.append(n)
                positive.append(p)
                if not np.isfinite(grid).all() or not grid.any():
                    empty.append(rows[i]["name"])
            out.flush()
            np.save(out_dir / f"{split}_labels.npy",
                    np.array([int(r["label"]) for r in rows]))
            info[split] = {"recordings": len(rows), "bad": empty,
                           "median_events": float(np.median(counts)),
                           "min_events": int(min(counts)),
                           "positive_share": float(np.mean(positive))}
            print(split, info[split], flush=True)
    (out_dir / "prepare.json").write_text(json.dumps(info, indent=2))


if __name__ == "__main__":
    main(*sys.argv[1:4])
