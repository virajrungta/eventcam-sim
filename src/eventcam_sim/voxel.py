"""Turn event recordings into 15-slice model input.

Real and simulated recordings must go through `events_to_input`, so that a
score difference cannot come from different preprocessing.

The steps follow Hu et al. (v2e, 2021), whose MIT-licensed code is at
https://github.com/SensorsINI/v2e_exps_public.
"""

import numpy as np

BINS, HEIGHT, WIDTH = 15, 180, 240


def read_ncaltech_bin(raw):
    """Decode N-Caltech101 bytes into columns t (us), x, y, p (0/1)."""
    b = np.frombuffer(raw, dtype=np.uint8)
    b = b[: len(b) // 5 * 5].reshape(-1, 5).astype(np.int64)
    t = ((b[:, 2] & 127) << 16) | (b[:, 3] << 8) | b[:, 4]
    return np.stack([t, b[:, 0], b[:, 1], b[:, 2] >> 7], axis=1)


def voxelize(events, height, width, bins=BINS, period=None):
    """Sum +1/-1 events, sharing each one between its two nearest slices.

    `period` is (start, end) in us; by default, the first and last event.
    """
    t = events[:, 0].astype(np.float64)
    x, y = events[:, 1].astype(np.int64), events[:, 2].astype(np.int64)
    sign = np.where(events[:, 3] > 0, 1.0, -1.0)
    start, end = period if period else (t[0], t[-1])
    ts = (bins - 1) * (t - start) / (end - start if end > start else 1.0)
    left = np.clip(np.floor(ts).astype(np.int64), 0, bins - 1)
    frac = ts - left
    size = bins * height * width
    base = x + y * width
    grid = np.bincount(base + left * width * height, sign * (1 - frac), size)
    ok = left + 1 < bins
    grid += np.bincount(
        (base + (left + 1) * width * height)[ok], (sign * frac)[ok], size)
    return grid.reshape(bins, height, width).astype(np.float32)


def clip_and_scale(grid):
    """Clip at the 1st/99th percentile, then standardize non-zero values.

    In a very quiet clip, clipping can erase everything or leave one repeated
    value, which standardizing turns into zeros. Clipping is skipped then. This
    happens only in a few simulated clips; no real recording is affected.
    """
    clipped = np.clip(grid, *np.percentile(grid, [1, 99]))
    kept = clipped[clipped != 0]
    grid = clipped if kept.size and kept.std() > 1e-6 * abs(kept).max() else grid
    mask = grid != 0
    if not mask.any():
        return grid
    std = grid[mask].std()
    return np.where(mask, (grid - grid[mask].mean()) / (std or 1.0), 0)


def fit_to_frame(grid, height=HEIGHT, width=WIDTH):
    """Pad to 4:3 without distortion, then resize to 180 x 240."""
    import torch
    import torch.nn.functional as F

    h, w = grid.shape[-2:]
    pad_w = max(int(width * h / height) - w, 0)
    pad_h = max(int(height * w / width) - h, 0)
    grid = np.pad(grid, ((0, 0), (pad_h // 2, pad_h - pad_h // 2),
                         (pad_w // 2, pad_w - pad_w // 2)))
    out = F.interpolate(torch.from_numpy(grid.astype(np.float32))[None],
                        size=(height, width), mode="bilinear",
                        align_corners=False)
    return out[0].numpy()


def events_to_input(events, size=None, period=None):
    """Full pipeline: events -> float16 array of shape (15, 180, 240).

    Real recordings always have events from the first to the last moment and up
    to the edges, so their size and period are read from the events. A
    noise-free simulation may not, so its known size and period are passed in.
    Otherwise adding noise could help just by fixing the clock.
    """
    height, width = size or (int(events[:, 2].max()) + 1, int(events[:, 1].max()) + 1)
    grid = clip_and_scale(voxelize(events, height, width, period=period))
    return fit_to_frame(grid).astype(np.float16)
