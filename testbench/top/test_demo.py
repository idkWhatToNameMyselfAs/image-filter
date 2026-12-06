"""One picture through the chip: saves input, rtl, model and diff BMPs, plus the
chip's output as a PNG, in out/. `make demo` then opens the PNGs.

    make demo                              rgb_bars with PRESET below
    make demo IMAGE=cat.png PRESET=blur    your picture with one preset
    make demo IMAGE=cat.png PRESET=all     your picture with every Core preset

IMAGE is a .png or .bmp, looked up in top/in/ first, then images/bmp/
(e.g. IMAGE=color/1.bmp). A .png is converted to a .bmp next to it the first time.
With PRESET=all a wrong picture doesn't stop the others: every preset still
writes its pictures, and the test fails at the end.
"""
from pathlib import Path
import cocotb
import numpy as np
from testbench.lib import bmp, scoreboard
from testbench.lib.chip import Chip
from testbench.lib.images import standard_images
from testbench.lib.scoreboard import FrameMismatch
from testbench.model import model
from testbench.model.presets import PRESETS

HERE = Path(__file__).resolve().parent
IMAGES = HERE.parent / "images" / "bmp"
IN_DIR = HERE / "in"
OUT_DIR = HERE / "out"
CORE = ["gray", "blur", "edge", "invert"]

# Defaults, used when make gives no IMAGE= / PRESET=
PRESET = "edge"
IMAGE = None      # None = the built-in rgb_bars picture


def option(name, default):
    # make demo NAME=value arrives as the plusarg +NAME=value
    return cocotb.plusargs.get(name, default)


def find_image(name):
    for folder in (IN_DIR, IMAGES):
        path = folder / name
        if path.exists():
            return path
    raise FileNotFoundError("IMAGE={!r} not found in {} or {}".format(name, IN_DIR, IMAGES))


async def run_one(dut, chip, img, name, preset):
    await chip.configure(PRESETS[preset])
    beats = await chip.frame(img)

    rtl = bmp.from_stream(b[0] for b in beats)
    expected = model.process(img, PRESETS[preset])
    diff = np.zeros_like(img)
    diff[np.any(rtl != expected, axis=2)] = 255
    stem = "{}_{}".format(name, preset)
    for suffix, picture in (("input", img), ("rtl", rtl), ("model", expected), ("diff", diff)):
        bmp.write_bmp(OUT_DIR / "{}_{}.bmp".format(stem, suffix), picture)
    bmp.write_png(OUT_DIR / "{}_rtl.png".format(stem), rtl)
    dut._log.info("wrote %s/%s_{input,rtl,model,diff}.bmp and %s_rtl.png", OUT_DIR, stem, stem)

    scoreboard.check_frame(beats, expected, img, PRESETS[preset], "demo_" + stem)


@cocotb.test(timeout_time=100, timeout_unit="ms")
async def test_demo(dut):
    preset = option("PRESET", PRESET)
    presets = CORE if preset == "all" else [preset]
    for p in presets:
        if p not in PRESETS:
            raise ValueError("PRESET={!r}; choose from {} or all".format(p, sorted(PRESETS)))
    image = option("IMAGE", IMAGE)
    if image:
        path = find_image(image)
        img, name = bmp.load_image(path), path.stem
    else:
        img, name = standard_images()["rgb_bars"], "rgb_bars"

    chip = Chip(dut)
    await chip.start()
    failed = []
    for p in presets:
        try:
            await run_one(dut, chip, img, name, p)
        except FrameMismatch as err:
            dut._log.error("FAIL %s_%s\n%s", name, p, err)
            failed.append(p)
            await chip.reset()      # start the next preset from a clean chip
            await chip.enable()
    assert not failed, "{} of {} presets wrong on {}: {}".format(
        len(failed), len(presets), name, ", ".join(failed))
