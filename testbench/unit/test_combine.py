"""Unit tests for combine (owner: Member 5; tester: Member 4).

Spec: "Arithmetic specification" -> "Combine stage". A = K1 output, B = K2 output, per lane.
    PASS    clamp(A)          ABS   clamp(|A|)
    ABS_SUM clamp(|A| + |B|)  SQRT  clamp(isqrt(A^2 + B^2))   (Hard tier)
All modes have the same latency: 2 enabled cycles in Core, 18 with the SQRT path.

Tier: Core by default. For the Hard tier set LATENCY = 18 and TEST_SQRT = True below.
Expected values come from model.combine.
"""

import random

import cocotb

from testbench.lib.packing import pack_sum3, unpack_rgb
from testbench.lib.pipeline import PipeHarness
from testbench.model import model

LATENCY = 2          # 18 for the Hard-tier combine with the SQRT path
TEST_SQRT = False    # True to also test SQRT mode (Hard tier)
MODES = [model.PASS, model.ABS, model.ABS_SUM] + ([model.SQRT] if TEST_SQRT else [])
MODE_NAMES = {model.PASS: "PASS", model.ABS: "ABS", model.ABS_SUM: "ABS_SUM", model.SQRT: "SQRT"}

SUM_MAX = 36720   # largest |kernel sum| the spec allows

# Values on and around every clamp boundary, plus the extremes and the spec's worked check.
EDGES = [0, 1, -1, 254, 255, 256, -254, -255, -256, 1020, -1020, SUM_MAX, -SUM_MAX]


def harness(dut):
    return PipeHarness(dut, LATENCY,
                       data_in=["a_i", "b_i", "sof_i", "eol_i"],
                       data_out=["rgb_o", "sof_o", "eol_o"],
                       garbage={"a_i": 51, "b_i": 51, "sof_i": 1, "eol_i": 1})


def random_lanes(rng, n):
    """n (a, b) pairs of (R, G, B) sums: half small (near the clamp), half full range."""
    out = []
    for i in range(n):
        lim = 300 if i % 2 else SUM_MAX
        a = tuple(rng.randint(-lim, lim) for _ in range(3))
        b = tuple(rng.randint(-lim, lim) for _ in range(3))
        out.append((a, b))
    return out


def edge_lanes():
    """Every edge value against every edge value, three pairs per item."""
    pairs = [(x, y) for x in EDGES for y in EDGES]
    out = []
    for i in range(0, len(pairs), 3):
        chunk = (pairs[i:i + 3] + pairs[:3])[:3]
        out.append((tuple(p[0] for p in chunk), tuple(p[1] for p in chunk)))
    return out


async def check(h, lanes, mode, rng, **run_kw):
    await h.set({"mode_i": mode})
    items = [{"a_i": pack_sum3(a), "b_i": pack_sum3(b), "sof_i": rng.getrandbits(1),
              "eol_i": rng.getrandbits(1)} for a, b in lanes]
    outs = await h.run(items, **run_kw)
    for i, ((a, b), item, out) in enumerate(zip(lanes, items, outs)):
        want = tuple(model.combine(a[k], b[k], mode) for k in range(3))
        got = unpack_rgb(out["rgb_o"])
        assert got == want, "item {} mode {}: A={} B={} expected {} got {}".format(
            i, MODE_NAMES[mode], a, b, want, got)
        assert (out["sof_o"], out["eol_o"]) == (item["sof_i"], item["eol_i"])


@cocotb.test(timeout_time=20, timeout_unit="ms")
async def test_every_mode_edges(dut):
    """Each mode on every pair of clamp-boundary values."""
    rng = random.Random(1)
    h = harness(dut)
    await h.start()
    for mode in MODES:
        await check(h, edge_lanes(), mode, rng)


@cocotb.test(timeout_time=20, timeout_unit="ms")
async def test_every_mode_random(dut):
    """Each mode on random sums, small and full range."""
    rng = random.Random(2)
    h = harness(dut)
    await h.start()
    for mode in MODES:
        await check(h, random_lanes(rng, 300), mode, rng)


@cocotb.test(timeout_time=5, timeout_unit="ms")
async def test_worked_check(dut):
    """Spec worked check: Gx = 1,020, Gy = 0 gives 255 in ABS_SUM (and SQRT)."""
    rng = random.Random(3)
    h = harness(dut)
    await h.start()
    lanes = [((1020, 1020, 1020), (0, 0, 0)), ((100, 100, 100), (100, 100, 100))]
    for mode in [m for m in (model.ABS_SUM, model.SQRT) if m in MODES]:
        await check(h, lanes, mode, rng)


@cocotb.test(timeout_time=30, timeout_unit="ms")
async def test_stalls_and_bubbles(dut):
    """Random stalls in every mode. The latency check proves every mode has the same latency."""
    rng = random.Random(4)
    h = harness(dut)
    await h.start()
    for mode in MODES:
        await check(h, random_lanes(rng, 200), mode, rng, en_prob=0.6, valid_prob=0.7, seed=mode)
