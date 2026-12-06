"""Every picture in testbench/images/bmp (color/ and grayscale/) through the chip,
each output compared byte for byte with the model.

    make images                  PRESET below (edge)
    make images PRESET=blur      one preset
    make images PRESET=all       every Core preset: gray, blur, edge, invert (4x longer)

A wrong picture doesn't stop the run: it is logged (first wrong pixel, traced
through every stage), its pictures go to top/mismatch/, the chip is reset, and
the next picture runs. The test fails at the end if any picture was wrong.
About 14 s per picture on Verilator, so 95 pictures take about 20 min per preset.
"""
from pathlib import Path
import cocotb
from testbench.lib import bmp
from testbench.lib.chip import Chip
from testbench.lib.scoreboard import FrameMismatch
from testbench.model.presets import PRESETS

IMAGES = Path(__file__).resolve().parent.parent / "images" / "bmp"
CORE = ["gray", "blur", "edge", "invert"]

# Default, used when make gives no PRESET=
PRESET = "edge"


@cocotb.test(timeout_time=2000, timeout_unit="ms")
async def test_every_image(dut):
    preset = cocotb.plusargs.get("PRESET", PRESET)
    presets = CORE if preset == "all" else [preset]
    for p in presets:
        if p not in PRESETS:
            raise ValueError("PRESET={!r}; choose from {} or all".format(p, sorted(PRESETS)))
    paths = sorted(IMAGES.glob("*/*.bmp"))
    assert paths, "no pictures in {} (run python3 testbench/lib/bmp.py)".format(IMAGES)

    chip = Chip(dut)
    await chip.start()
    failed = []
    for p in presets:
        for path in paths:
            label = "{}_{}_{}".format(p, path.parent.name, path.stem)
            try:
                await chip.check(bmp.read_bmp(path), PRESETS[p], label)
            except FrameMismatch as err:
                dut._log.error("FAIL %s\n%s", label, err)
                failed.append(label)
                await chip.reset()      # start the next picture from a clean chip
                await chip.enable()

    total = len(presets) * len(paths)
    dut._log.info("%d of %d pictures match the model", total - len(failed), total)
    assert not failed, "{} of {} pictures wrong: {}".format(len(failed), total, ", ".join(failed))
