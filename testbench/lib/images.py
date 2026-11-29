from collections import OrderedDict
from pathlib import Path
import numpy as np

N = 256

def standard_images():
    x = np.arange(N, dtype=np.uint8)
    yy, xx = np.indices((N, N))
    out = OrderedDict()

    out["black"] = np.zeros((N, N, 3), np.uint8)
    out["white"] = np.full((N, N, 3), 255, np.uint8)
    #rounding + column order
    out["ramp_h"] = np.repeat(np.tile(x, (N, 1))[..., None], 3, axis=-1)
    #rounding + row order
    out["ramp_v"] = np.ascontiguousarray(out["ramp_h"].transpose(1, 0, 2))
    #off-by-one window
    out["checker"] = np.repeat((((xx + yy) % 2) * 255).astype(np.uint8)[..., None], 3, axis=-1)
    #corner case
    corners = np.zeros((N, N, 3), np.uint8)
    for y0, x0 in ((0, 0), (0, N - 1), (N - 1, 0), (N - 1, N - 1)):
        corners[y0, x0] = 255
    out["corners"] = corners
    #swap R/B
    bars = np.zeros((N, N, 3), np.uint8)
    bars[:, :85, 0] = 255
    bars[:, 85:170, 1] = 255
    bars[:, 170:, 2] = 255
    out["rgb_bars"] = bars
    #randomized test
    out["noise"] = np.random.RandomState(2026).randint(0, 256, (N, N, 3)).astype(np.uint8)
    return out


def write_all(dest):
    from testbench.lib.bmp import write_bmp
    dest = Path(dest)
    for name, img in standard_images().items():
        write_bmp(dest / "{}.bmp".format(name), img)
