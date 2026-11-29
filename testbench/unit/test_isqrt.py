"""Unit tests for isqrt (owner: Member 5; tester: Member 4). Hard tier.

Spec: "Arithmetic specification" -> "Combine stage".
    root = floor(sqrt(rad)), 32-bit unsigned in, 16-bit out, one input per clock
Latency 16 enabled cycles (one result bit per stage). No sof/eol on this block.

Coverage:
    every input from 0 to 2**BITS - 1 (default 16 bits = 65,536 inputs; set
    BITS = 20 below for the full 2**20 sweep, about 16x slower);
    every perfect square k*k, and k*k - 1, for k sampled up to the largest root;
    the largest input the datapath can produce (2 * 36,720**2 = 2,696,716,800) and 2**32 - 1;
    random 32-bit inputs.
The reference is an exact integer square root (Python 3.6 has no math.isqrt).
"""

import random

import cocotb

from testbench.lib.pipeline import PipeHarness

LATENCY = 16
BITS = 16                         # 20 for the full 2**20 sweep (about 16x slower)
MAX_RAD = 2 * 36720 ** 2          # 2,696,716,800


def isqrt_exact(n):
    """floor(sqrt(n)) for any non-negative int, by Newton's method in integers."""
    if n < 2:
        return n
    x = 1 << ((n.bit_length() + 1) // 2)    # an over-estimate
    while True:
        y = (x + n // x) // 2
        if y >= x:
            return x
        x = y


def harness(dut):
    return PipeHarness(dut, LATENCY, data_in=["rad_i"], data_out=["root_o"], garbage={"rad_i": 32})


async def check(h, rads, **run_kw):
    outs = await h.run([{"rad_i": r} for r in rads], **run_kw)
    for r, out in zip(rads, outs):
        want = isqrt_exact(r)
        assert out["root_o"] == want, "isqrt({}) expected {} got {}".format(r, want, out["root_o"])


@cocotb.test(timeout_time=2000, timeout_unit="ms")
async def test_exhaustive_low_range(dut):
    """Every input 0 .. 2**BITS - 1, back to back."""
    h = harness(dut)
    await h.start()
    await check(h, list(range(1 << BITS)), drain=64)


@cocotb.test(timeout_time=200, timeout_unit="ms")
async def test_perfect_squares_and_neighbours(dut):
    """k*k and k*k - 1 around every 37th root, plus both ends of the range."""
    h = harness(dut)
    await h.start()
    top = isqrt_exact(MAX_RAD)
    roots = list(range(0, top + 1, 37)) + [top, 65535]
    rads = []
    for k in roots:
        rads += [k * k, max(k * k - 1, 0), k * k + 1]
    rads += [MAX_RAD, MAX_RAD - 1, (1 << 32) - 1]
    await check(h, [r for r in rads if r < (1 << 32)])


@cocotb.test(timeout_time=50, timeout_unit="ms")
async def test_random_and_stalls(dut):
    """Random 32-bit inputs with random en_i stalls and valid_i gaps."""
    rng = random.Random(1)
    h = harness(dut)
    await h.start()
    await check(h, [rng.getrandbits(32) for _ in range(500)], en_prob=0.6, valid_prob=0.7)
