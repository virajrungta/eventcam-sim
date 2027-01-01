"""Turn one Caltech101 photo into the clip the real camera would have seen.

N-Caltech101 was made by moving a real camera in three short movements in front
of a photo on a monitor (Orchard et al., 2015). This module repeats the movement
with sub-pixel steps, so the photo slides smoothly.
"""

import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter, spline_filter

FRAMES = 161
SECONDS = 0.300  # three movements of 100 ms
MAX_W, MAX_H = 240, 180
CROP = 7  # recordings are 7 pixels narrower and shorter than the resized photo
MARGIN = 4  # spare pixels for the smooth shift

# Where the photo sits on the sensor (x, y, in pixels) at 5, 15, ... 295 ms.
# Measured by scripts/measure_motion.py: the median over 600 real training
# recordings. It has the published triangle's three movements, plus the
# speeding up, slowing down and pausing of the real motors.
MEASURED_PATH = np.array([
    (-6.25, -6.54), (-6.25, -6.21), (-6.25, -5.77), (-6.25, -4.91), (-6.20, -3.83),
    (-5.81, -2.71), (-5.14, -1.83), (-4.75, -1.37), (-4.66, -1.37), (-4.57, -1.25),
    (-4.39, -1.25), (-4.19, -1.33), (-3.86, -1.34), (-3.20, -1.75), (-2.71, -2.64),
    (-2.20, -3.84), (-1.88, -5.02), (-1.57, -5.83), (-1.25, -6.04), (-1.11, -6.04),
    (-1.09, -5.94), (-1.14, -5.94), (-1.19, -6.31), (-1.54, -6.46), (-2.20, -6.49),
    (-3.13, -6.49), (-4.08, -6.49), (-4.94, -6.56), (-5.51, -6.64), (-5.77, -6.64)])


def camera_path(frames=FRAMES):
    """Photo position on the sensor for each frame: (frames, 2) as x, y pixels."""
    at = (np.arange(len(MEASURED_PATH)) + 0.5) * 0.010
    t = np.clip(np.linspace(0, SECONDS, frames), at[0], at[-1])
    return PchipInterpolator(at, MEASURED_PATH)(t)


def load_photo(path):
    """Read a photo as brightness 0-255, sized as it was for the recordings."""
    from PIL import Image
    im = Image.open(path).convert("L")
    s = min(MAX_W / im.width, MAX_H / im.height)
    size = max(round(im.width * s), 1), max(round(im.height * s), 1)
    return np.asarray(im.resize(size, Image.Resampling.LANCZOS), dtype=np.float64)


def make_clip(photo, path, blur=0.5):
    """Yield one brightness frame per position, shifting the photo smoothly."""
    h, w = photo.shape[0] - CROP, photo.shape[1] - CROP
    canvas = np.pad(photo, MARGIN, mode="edge")
    coeff = spline_filter(gaussian_filter(canvas, blur), order=3, mode="mirror")
    for dx, dy in path:
        wy, y0 = _weights(MARGIN - dy)
        wx, x0 = _weights(MARGIN - dx)
        rows = sum(k * coeff[y0 + i:y0 + i + h] for i, k in enumerate(wy))
        frame = sum(k * rows[:, x0 + i:x0 + i + w] for i, k in enumerate(wx))
        yield np.clip(frame, 0, 255)


def _weights(position):
    """Cubic B-spline weights and first index for a shift of `position`."""
    base = int(np.floor(position))
    f = position - base
    return ((1 - f) ** 3 / 6, (3 * f ** 3 - 6 * f ** 2 + 4) / 6,
            (-3 * f ** 3 + 3 * f ** 2 + 3 * f + 1) / 6, f ** 3 / 6), base - 1
