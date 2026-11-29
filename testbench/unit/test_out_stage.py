"""Unit tests for out_stage (owner: Member 5; tester: Member 4).

Spec: "Arithmetic specification" -> "Output stage".
    out = invert ? 255 - v : v, per lane
Latency 1 enabled cycle; sof/eol travel with the pixel; holds while en_i = 0.
"""

import random

import cocotb

from testbench.lib.packing import pack_rgb, unpack_rgb
from testbench.lib.pipeline import PipeHarness
from testbench.model import model

LATENCY = 1


def harness(dut):
    return PipeHarness(dut, LATENCY,
                       data_in=["rgb_i", "sof_i", "eol_i"],
                       data_out=["rgb_o", "sof_o", "eol_o"],
                       garbage={"rgb_i": 24, "sof_i": 1, "eol_i": 1})


def pixels(rng, n):
    edge = [(0, 0, 0), (255, 255, 255), (0, 128, 255), (1, 254, 127)]
    return edge + [(rng.randrange(256), rng.randrange(256), rng.randrange(256)) for _ in range(n)]


async def check(h, pxs, invert, rng, **run_kw):
    items = [{"rgb_i": pack_rgb(p), "sof_i": rng.getrandbits(1), "eol_i": rng.getrandbits(1)}
             for p in pxs]
    outs = await h.run(items, **run_kw)
    for i, (px, item, out) in enumerate(zip(pxs, items, outs)):
        want = tuple(model.out_stage(int(v), invert) for v in px)
        got = unpack_rgb(out["rgb_o"])
        assert got == want, "pixel {} {} invert={}: expected {} got {}".format(i, px, invert, want, got)
        assert (out["sof_o"], out["eol_o"]) == (item["sof_i"], item["eol_i"])


@cocotb.test(timeout_time=5, timeout_unit="ms")
async def test_invert_off(dut):
    """Invert off: every pixel passes unchanged."""
    rng = random.Random(1)
    h = harness(dut)
    await h.start({"invert_i": 0})
    await check(h, pixels(rng, 300), False, rng)


@cocotb.test(timeout_time=5, timeout_unit="ms")
async def test_invert_on(dut):
    """Invert on: every lane becomes 255 - v (0 <-> 255)."""
    rng = random.Random(2)
    h = harness(dut)
    await h.start({"invert_i": 1})
    await check(h, pixels(rng, 300), True, rng)


@cocotb.test(timeout_time=10, timeout_unit="ms")
async def test_stalls_and_bubbles(dut):
    """Random en_i stalls and valid_i gaps in both modes."""
    rng = random.Random(3)
    h = harness(dut)
    for invert in (0, 1):
        await h.start({"invert_i": invert})
        await check(h, pixels(rng, 400), bool(invert), rng, en_prob=0.6, valid_prob=0.7, seed=invert)
