"""Unit tests for color_stage (owner: Member 5; tester: Member 4).

Spec: "Arithmetic specification" -> "Colour stage".
    RGB mode:  out = (R, G, B)
    gray mode: Y = (77R + 150G + 29B + 128) >> 8, out = (Y, Y, Y)
Latency 2 enabled cycles; sof/eol travel with the pixel; holds while en_i = 0.

Expected values come from model.color, so this test and the full-chip model can
never disagree about the formula.
"""

import random

import cocotb
import numpy as np

from testbench.lib.packing import pack_rgb, unpack_rgb
from testbench.lib.pipeline import PipeHarness
from testbench.model import model

LATENCY = 2

SPECIAL = [
    (0, 0, 0), (255, 255, 255),                 # extremes
    (255, 0, 0), (0, 255, 0), (0, 0, 255),      # one lane at a time: 77, 149, 29
    (128, 128, 128), (1, 2, 3), (254, 1, 128),
    (200, 100, 50),                             # products overflow 8 and 16 bits
]


def harness(dut):
    return PipeHarness(dut, LATENCY,
                       data_in=["rgb_i", "sof_i", "eol_i"],
                       data_out=["rgb_o", "sof_o", "eol_o"],
                       garbage={"rgb_i": 24, "sof_i": 1, "eol_i": 1})


def random_pixels(rng, n):
    return [(rng.randrange(256), rng.randrange(256), rng.randrange(256)) for _ in range(n)]


async def check(h, pixels, gray, rng, **run_kw):
    items = [{"rgb_i": pack_rgb(p), "sof_i": rng.getrandbits(1), "eol_i": rng.getrandbits(1)}
             for p in pixels]
    outs = await h.run(items, **run_kw)
    for i, (px, item, out) in enumerate(zip(pixels, items, outs)):
        want = tuple(int(v) for v in model.color(np.array(px, dtype=np.int64), gray))
        got = unpack_rgb(out["rgb_o"])
        assert got == want, "pixel {} {} gray={}: expected {} got {}".format(i, px, gray, want, got)
        assert (out["sof_o"], out["eol_o"]) == (item["sof_i"], item["eol_i"]), \
            "pixel {}: sof/eol not carried with the pixel".format(i)


@cocotb.test(timeout_time=5, timeout_unit="ms")
async def test_rgb_passthrough(dut):
    """RGB mode returns every pixel unchanged, with exact 2-cycle latency."""
    rng = random.Random(1)
    h = harness(dut)
    await h.start({"gray_i": 0})
    await check(h, SPECIAL + random_pixels(rng, 300), False, rng)


@cocotb.test(timeout_time=5, timeout_unit="ms")
async def test_gray_formula(dut):
    """Gray mode: special pixels, every gray level (v, v, v) -> v, and random pixels."""
    rng = random.Random(2)
    h = harness(dut)
    await h.start({"gray_i": 1})
    levels = [(v, v, v) for v in range(256)]
    await check(h, SPECIAL + levels + random_pixels(rng, 300), True, rng)


@cocotb.test(timeout_time=10, timeout_unit="ms")
async def test_stalls_and_bubbles(dut):
    """Random en_i stalls and valid_i gaps: same results, outputs hold while en_i = 0."""
    rng = random.Random(3)
    h = harness(dut)
    for gray in (0, 1):
        await h.start({"gray_i": gray})
        await check(h, random_pixels(rng, 400), bool(gray), rng,
                    en_prob=0.6, valid_prob=0.7, seed=gray)
