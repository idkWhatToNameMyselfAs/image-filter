from pathlib import Path
import numpy as np
from testbench.lib import bmp
from testbench.model import model

W, H = bmp.WIDTH, bmp.HEIGHT
FRAME_PIXELS = W * H
LANES = "RGB"

# Failing frames are saved here (absolute, so it doesn't depend on where the sim runs)
MISMATCH_DIR = Path(__file__).resolve().parents[1] / "top" / "mismatch"

class FrameMismatch(AssertionError):
    pass

def trace_pixel(img, regs, x, y):
    #give model pixel
    cfg = model.decode_regs(regs)
    src = np.asarray(img).astype(np.int64)
    raw = model.window(src, x, y)
    col = np.zeros((3, 3, 3), dtype=np.int64)
    for r in range(3):
        for c in range(3):
            col[r][c] = model.color(raw[r][c], cfg["gray"])
    k1 = [model.kernel(col[:, :, lane], cfg["k1"], cfg["k1_shift"]) for lane in range(3)]
    k2 = [model.kernel(col[:, :, lane], cfg["k2"], cfg["k2_shift"]) for lane in range(3)]
    comb = [model.combine(k1[i], k2[i], cfg["mode"]) for i in range(3)]
    out = [model.out_stage(v, cfg["invert"]) for v in comb]
    return {"cfg": cfg, "window": raw, "color": col, "k1": k1, "k2": k2, "combine": comb, "out": out}


def _grid(win, lane):
    return "\n".join("        " + " ".join("{:4d}".format(int(win[r][c][lane])) for c in range(3)) for r in range(3))

def format_trace(t, x, y):
    cfg = t["cfg"]
    lines = ["  model trace for pixel (x={}, y={}): gray={} mode={} invert={} k1_shift={} k2_shift={}".format(
        x, y, cfg["gray"], cfg["mode"], cfg["invert"], cfg["k1_shift"], cfg["k2_shift"])]
    for lane in range(3):
        lines.append("    lane {}: colour-stage window".format(LANES[lane]))
        lines.append(_grid(t["color"], lane))
        lines.append("      K1 = {:6d}   K2 = {:6d}   combine = {:3d}   out = {:3d}".format(
            t["k1"][lane], t["k2"][lane], t["combine"][lane], t["out"][lane]))
    return "\n".join(lines)


def _best_shift(actual, expected, mismatched):
    #+- 2 at max per pixel
    candidates = []
    core = (slice(2, H - 2), slice(2, W - 2))
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            if dx == 0 and dy == 0:
                continue
            moved = np.roll(np.roll(expected, -dy, axis=0), -dx, axis=1)
            bad = int(np.any(actual[core] != moved[core], axis=2).sum())
            if bad < 0.01 * mismatched:
                candidates.append((bad, abs(dx) + abs(dy), dx, dy))
    if not candidates:
        return None
    _, _, dx, dy = min(candidates)
    return dx, dy


def _describe_shift(dx, dy):
    parts = []
    if dx:
        parts.append("{} column{} to the {}".format(abs(dx), "s" if abs(dx) > 1 else "", "right" if dx > 0 else "left"))
    if dy:
        parts.append("{} row{} {}".format(abs(dy), "s" if abs(dy) > 1 else "", "below" if dy > 0 else "above"))
    return ("each output pixel equals the model's pixel {} (output[y][x] == model[y{:+d}][x{:+d}]): "
            "look at window alignment or the pipeline latency").format(" and ".join(parts), dy, dx)


def _dump(label, actual, expected, diff, dump_dir):
    dest = Path(dump_dir)
    safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in label)
    diff_img = np.zeros((H, W, 3), np.uint8)
    diff_img[diff] = 255
    bmp.write_bmp(dest / (safe + "_actual.bmp"), actual)
    bmp.write_bmp(dest / (safe + "_expected.bmp"), expected)
    bmp.write_bmp(dest / (safe + "_diff.bmp"), diff_img)
    return dest


def check_frame(beats, expected, img=None, regs=None, label="frame", dump_dir=None):

    if len(beats) != FRAME_PIXELS:
        raise FrameMismatch("{}: got {} beats, expected {}".format(label, len(beats), FRAME_PIXELS))
        #count if not correct size
    problems = []
    bad_user = [i for i, b in enumerate(beats) if b[1] != int(i == 0)]
    bad_last = [i for i, b in enumerate(beats) if b[2] != int(i % W == W - 1)]
    if bad_user:
        i = bad_user[0]
        problems.append("tuser wrong on {} beats; first at beat {} (x={}, y={}): got {}".format(
            len(bad_user), i, i % W, i // W, beats[i][1]))
    if bad_last:
        i = bad_last[0]
        problems.append("tlast wrong on {} beats; first at beat {} (x={}, y={}): got {}".format(
            len(bad_last), i, i % W, i // W, beats[i][2]))

    actual = bmp.from_stream(b[0] for b in beats)
    expected = np.asarray(expected, dtype=np.uint8)
    diff = np.any(actual != expected, axis=2)
    n_bad = int(diff.sum())
    #count bad pixel, output first bad
    if n_bad:
        ys, xs = np.nonzero(diff)
        y, x = int(ys[0]), int(xs[0])
        problems.append("{} of {} pixels differ; first at (x={}, y={}): expected RGB {} got {}".format(
            n_bad, FRAME_PIXELS, x, y, tuple(int(v) for v in expected[y, x]),
            tuple(int(v) for v in actual[y, x])))
        lanes = [LANES[i] for i in range(3) if np.any(actual[..., i] != expected[..., i])]
        problems.append("lanes with differences: {}".format(", ".join(lanes)))
        shift = _best_shift(actual, expected, n_bad)
        if shift:
            problems.append(_describe_shift(*shift))
        if img is not None and regs is not None:
            problems.append(format_trace(trace_pixel(img, regs, x, y), x, y))

    if problems:
        dump_dir = dump_dir or MISMATCH_DIR
        where = _dump(label, actual, expected, diff, dump_dir)
        problems.append("images saved in {}/ ({}_actual/_expected/_diff.bmp)".format(where, label))
        raise FrameMismatch("{}:\n  ".format(label) + "\n  ".join(problems))
