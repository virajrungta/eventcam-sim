import csv
from pathlib import Path

import numpy as np
import pytest
import torch

from eventcam_sim import train as T
from eventcam_sim import voxel as V

SPLITS = Path(__file__).parents[1] / "splits"


def test_decode():
    # x=3, y=7, positive, t = (1<<16) + (2<<8) + 5
    e = V.read_ncaltech_bin(bytes([3, 7, 128 | 1, 2, 5]))
    assert e.tolist() == [[65536 + 512 + 5, 3, 7, 1]]


def test_time_slices():
    e = np.array([[0, 0, 0, 1], [25, 1, 0, 0], [100, 2, 1, 1]])
    g = V.voxelize(e, 2, 3, bins=3)  # t=25 of 100 -> slice position 0.5
    want = np.zeros((3, 2, 3))
    want[0, 0, 0], want[2, 1, 2] = 1, 1
    want[0, 0, 1] = want[1, 0, 1] = -0.5
    np.testing.assert_allclose(g, want)


@pytest.mark.parametrize("h,w", [(180, 240), (90, 200), (170, 60), (180, 120)])
def test_shape_and_scale(h, w):
    r = np.random.default_rng(0)
    n = 60000
    e = np.stack([np.sort(r.integers(0, 300000, n)), r.integers(0, w, n),
                  r.integers(0, h, n), r.integers(0, 2, n)], 1)
    g = V.events_to_input(e)
    assert g.shape == (15, 180, 240) and np.isfinite(g).all() and g.any()


def test_splits():
    sets = {s: list(csv.DictReader(open(SPLITS / f"{s}.csv")))
            for s in ("train", "valid", "test")}
    assert {k: len(v) for k, v in sets.items()} == {
        "train": 3871, "valid": 2569, "test": 2267}
    names = [r["name"] for v in sets.values() for r in v]
    assert len(names) == len(set(names))
    assert all({int(r["label"]) for r in v} == set(range(101)) for v in sets.values())


def test_augment_keeps_content():
    x = torch.zeros(64, 1, 180, 240)
    x[:, :, 80:100, 110:130] = 1
    y = T.augment(x, torch.Generator().manual_seed(0))
    area = y.sum((1, 2, 3))
    assert ((area > 340) & (area < 460)).all()  # 400 pixels, not stretched


def test_can_memorize_and_repeat(tmp_path):
    r = np.random.default_rng(0)
    x = r.normal(size=(20, 15, 180, 240)).astype(np.float16)
    y = np.arange(20)
    for s in ("train", "valid"):
        np.save(tmp_path / f"{s}.npy", x)
        np.save(tmp_path / f"{s}_labels.npy", y)
    kw = dict(train_data=tmp_path, real_data=tmp_path, out=tmp_path / "o",
              setup="T", seed=0, device="cpu", pretrained=False)
    a = T.train(epochs=1, **kw)
    b = T.train(epochs=1, **kw)
    assert a["final_loss"] == pytest.approx(b["final_loss"], rel=1e-3)
    c = T.train(epochs=12, lr=1e-3, **kw)
    assert c["final_loss"] < a["final_loss"] * 0.7
