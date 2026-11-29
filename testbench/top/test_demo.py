from pathlib import Path
import cocotb
import numpy as np
from testbench.lib import bmp, scoreboard
from testbench.lib.chip import Chip
from testbench.lib.images import standard_images
from testbench.model import model
from testbench.model.presets import PRESETS

HERE = Path(__file__).resolve().parent
IMAGES = HERE.parent / "images" / "bmp"
PRESET = "edge"
IMAGE = None
OUT_DIR = HERE / "out"

@cocotb.test(timeout_time=100, timeout_unit="ms")
async def test_demo(dut):
    if PRESET not in PRESETS:
        raise ValueError("PRESET={!r}; choose from {}".format(PRESET, sorted(PRESETS)))
    if IMAGE:
        path = IMAGES / IMAGE
        img, name = bmp.read_bmp(path), path.stem
    else:
        img, name = standard_images()["rgb_bars"], "rgb_bars"

    chip = Chip(dut)
    await chip.start()
    await chip.configure(PRESETS[PRESET])
    beats = await chip.frame(img)

    rtl = bmp.from_stream(b[0] for b in beats)
    expected = model.process(img, PRESETS[PRESET])
    diff = np.zeros_like(img)
    diff[np.any(rtl != expected, axis=2)] = 255
    stem = "{}_{}".format(name, PRESET)
    for suffix, picture in (("input", img), ("rtl", rtl), ("model", expected), ("diff", diff)):
        bmp.write_bmp(OUT_DIR / "{}_{}.bmp".format(stem, suffix), picture)
    dut._log.info("wrote %s/%s_{input,rtl,model,diff}.bmp", OUT_DIR, stem)

    scoreboard.check_frame(beats, expected, img, PRESETS[PRESET], "demo_" + stem)
