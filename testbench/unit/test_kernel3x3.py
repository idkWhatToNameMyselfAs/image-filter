"""Unit tests for kernel3x3 (owner: Member 1; tester: Member 4).

Spec: "Arithmetic specification" -> "Kernel unit".
    S = sum K[r][c] * w[r][c] per lane (R, G, B), K signed -16..15, w unsigned 0..255
    out = S                                   if SHIFT = 0
    out = (S + (1 << (SHIFT-1))) >>> SHIFT    if SHIFT > 0   (round half up, arithmetic shift)
Output signed 17-bit per lane, not clamped. Latency 6 enabled cycles.

The kernel and shift are settings: constant while a run is in flight, changed
between runs. Expected sums come from model.kernel.
"""

import random

import cocotb
import numpy as np

from testbench.lib.packing import pack_kernel, pack_window, unpack_sum3
from testbench.lib.pipeline import PipeHarness
from testbench.model import model

LATENCY = 6

IDENTITY = [[0, 0, 0], [0, 1, 0], [0, 0, 0]]
GAUSSIAN = [[1, 2, 1], [2, 4, 2], [1, 2, 1]]
SOBEL_X = [[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]]
SOBEL_Y = [[-1, -2, -1], [0, 0, 0], [1, 2, 1]]


def harness(dut):
    return PipeHarness(dut, LATENCY,
                       data_in=["window_i", "sof_i", "eol_i"],
                       data_out=["sum_o", "sof_o", "eol_o"],
                       garbage={"window_i": 216, "sof_i": 1, "eol_i": 1})


def random_window(rng):
    return [[(rng.randrange(256), rng.randrange(256), rng.randrange(256)) for _ in range(3)]
            for _ in range(3)]


def flat_window(v):
    return [[(v, v, v)] * 3 for _ in range(3)]


def centre_window(v):
    """All zero except the centre pixel, which is (v, v, v)."""
    w = flat_window(0)
    w[1] = [(0, 0, 0), (v, v, v), (0, 0, 0)]
    return w


def random_kernel(rng):
    return [[rng.randint(-16, 15) for _ in range(3)] for _ in range(3)]


def expected_sums(win, K, shift):
    w = np.array(win, dtype=np.int64)          # (3, 3, 3): [r][c][lane]
    return tuple(model.kernel(w[:, :, lane], K, shift) for lane in range(3))


async def check(h, windows, K, shift, rng, **run_kw):
    await h.set({"kernel_i": pack_kernel(K), "shift_i": shift})
    items = [{"window_i": pack_window(w), "sof_i": rng.getrandbits(1), "eol_i": rng.getrandbits(1)}
             for w in windows]
    outs = await h.run(items, **run_kw)
    for i, (win, item, out) in enumerate(zip(windows, items, outs)):
        want = expected_sums(win, K, shift)
        got = unpack_sum3(out["sum_o"])
        assert got == want, "window {} K={} shift={}: expected (R, G, B) sums {} got {}\nwindow={}".format(
            i, K, shift, want, got, win)
        assert (out["sof_o"], out["eol_o"]) == (item["sof_i"], item["eol_i"])


@cocotb.test(timeout_time=10, timeout_unit="ms")
async def test_preset_kernels(dut):
    """Identity, Gaussian (shift 4) and both Sobel kernels on random and flat windows."""
    rng = random.Random(1)
    h = harness(dut)
    await h.start()
    windows = [random_window(rng) for _ in range(100)] + [flat_window(v) for v in (0, 1, 128, 255)]
    for K, shift in ((IDENTITY, 0), (GAUSSIAN, 4), (SOBEL_X, 0), (SOBEL_Y, 0)):
        await check(h, windows, K, shift, rng)


@cocotb.test(timeout_time=20, timeout_unit="ms")
async def test_random_kernels_every_shift(dut):
    """Random kernels with every shift 0..7: exercises rounding of positive and negative sums."""
    rng = random.Random(2)
    h = harness(dut)
    await h.start()
    for shift in range(8):
        for _ in range(2):
            await check(h, [random_window(rng) for _ in range(80)], random_kernel(rng), shift, rng)


@cocotb.test(timeout_time=5, timeout_unit="ms")
async def test_worst_case_no_overflow(dut):
    """All +15 or all -16 on an all-255 window: |S| up to 36,720 must fit signed 17 bits."""
    rng = random.Random(3)
    h = harness(dut)
    await h.start()
    for K in ([[15] * 3] * 3, [[-16] * 3] * 3):
        for shift in (0, 7):
            await check(h, [flat_window(255), flat_window(0), random_window(rng)], K, shift, rng)


@cocotb.test(timeout_time=5, timeout_unit="ms")
async def test_rounding_half_up(dut):
    """Shift 4 on centre-only windows: S = 8 -> 1, 7 -> 0, -8 -> 0, -9 -> -1, 24 -> 2, -24 -> -1."""
    rng = random.Random(4)
    h = harness(dut)
    await h.start()
    windows = [centre_window(v) for v in (7, 8, 9, 23, 24, 25)]
    await check(h, windows, IDENTITY, 4, rng)                       # positive sums
    await check(h, windows, [[0, 0, 0], [0, -1, 0], [0, 0, 0]], 4, rng)  # negative sums


@cocotb.test(timeout_time=20, timeout_unit="ms")
async def test_stalls_and_bubbles(dut):
    """Random en_i stalls and valid_i gaps: same sums, exact latency, outputs hold."""
    rng = random.Random(5)
    h = harness(dut)
    await h.start()
    for seed in range(3):
        await check(h, [random_window(rng) for _ in range(150)], random_kernel(rng), rng.randrange(8),
                    rng, en_prob=0.6, valid_prob=0.7, seed=seed)
