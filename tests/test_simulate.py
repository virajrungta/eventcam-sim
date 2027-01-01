import csv
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pytest

from eventcam_sim import clips, v2e_loader, voxel
from eventcam_sim.simulate import RECIPES, read_thresholds, simulate

ROOT = Path(__file__).parents[1]


@pytest.fixture(scope="module")
def v2e():
    return v2e_loader.fetch(ROOT / "data" / "v2e")


@pytest.fixture(scope="module")
def photo():
    y, x = np.mgrid[:60, :80]
    return 60 + 120.0 * ((x // 10 + y // 10) % 2)


def changed(a, b):
    a, b = asdict(RECIPES[a]), asdict(RECIPES[b])
    return [k for k in a if a[k] != b[k]]


def test_recipes_change_one_setting():
    for i, k in enumerate(["mismatch", "leak_hz", "shot_hz", "cutoff_hz"], 1):
        assert changed("C0", f"A{i}") == [k] == changed("F0", f"D{i}")
    assert len(RECIPES) == 10 and not any(asdict(RECIPES["C0"]).values())


def test_thresholds_cover_training_only():
    t = read_thresholds(ROOT / "splits/thresholds.csv")
    names = {s: {r["name"] for r in csv.DictReader(open(ROOT / f"splits/{s}.csv"))}
             for s in ("train", "valid", "test")}
    assert set(t) == names["train"]
    assert not set(t) & (names["valid"] | names["test"])
    assert all(0.05 <= a <= 0.5 and s > 0 for a, s in t.values())


def test_clip_follows_the_path():
    y, x = np.mgrid[:60, :80]
    photo = 200 * np.exp(-((x - 40) ** 2 + (y - 30) ** 2) / 18)
    path = clips.camera_path()
    assert path.shape == (161, 2)
    frames = list(clips.make_clip(photo, path))
    assert frames[0].shape == (53, 73)
    y, x = np.mgrid[:53, :73]
    for i in (0, 50, 107, 160):
        f = frames[i] / frames[i].sum()
        assert (f * x).sum() == pytest.approx(40 + path[i, 0], abs=0.02)
        assert (f * y).sum() == pytest.approx(30 + path[i, 1], abs=0.02)


def test_frame_rate_suits_the_speed_limit():
    rate = (clips.FRAMES - 1) / clips.SECONDS
    assert rate >= 2 * np.pi * RECIPES["A4"].cutoff_hz / 0.3


def test_repeatable_and_settings_work(v2e, photo):
    run = {k: simulate(photo, r, 0.2, 7, v2e) for k, r in RECIPES.items()}
    again, size = simulate(photo, RECIPES["F0"], 0.2, 7, v2e)
    np.testing.assert_array_equal(again, run["F0"][0])
    assert size == (53, 73)
    e = {k: v[0] for k, v in run.items()}
    assert len(e["A3"]) > len(e["C0"]) > len(e["A4"])
    for v in e.values():
        assert v[:, 0].min() >= 0 and v[:, 0].max() <= 300000
        assert v[:, 1].max() < 73 and v[:, 2].max() < 53


def test_still_grey_photo(v2e):
    flat = np.full((107, 107), 20.0)  # dark, so shot noise is near its full rate
    assert len(simulate(flat, RECIPES["C0"], 0.2, 7, v2e)[0]) == 0
    shot = simulate(flat, RECIPES["A3"], 0.2, 7, v2e)[0]
    # 5 Hz, cut by 11% at this brightness: v2e's (0.25 - 1) * 40 / 275 + 1
    assert len(shot) == pytest.approx(100 * 100 * 0.3 * 5 * 0.89, rel=0.05)
    leak = simulate(flat, RECIPES["A2"], 0.2, 7, v2e)[0]
    assert len(leak) == 0 or leak[:, 3].all()


def test_quiet_clip_is_not_erased():
    e = np.array([[i * 1000, 50 + i % 9, 60, i % 2] for i in range(200)])
    grid = voxel.events_to_input(e, (173, 233), (0, 300000))
    assert (grid > 0).any() and (grid < 0).any()


def test_one_sided_clip_is_not_erased():
    # Clipping removes the rarer direction and leaves one repeated value.
    grid = np.zeros((15, 100, 100))
    grid.flat[:2000], grid.flat[2000:3000] = 0.0125, -1.0
    grid.flat[:100] = 0.5
    out = voxel.clip_and_scale(grid)
    assert (out > 0).any() and (out < 0).any()


def test_known_period_and_size_are_used():
    e = np.array([[100000, 3, 3, 1], [200000, 5, 5, 0], [150000, 4, 4, 1]])
    g = voxel.voxelize(e, 9, 12, bins=4, period=(0, 300000))
    assert g[1, 3, 3] == 1 and g[2, 5, 5] == -1 and not g[0].any()
    assert voxel.events_to_input(e, (9, 12), (0, 300000)).shape == (15, 180, 240)
