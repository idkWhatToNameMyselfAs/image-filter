import cocotb
from testbench.lib.chip import Chip
from testbench.lib.images import standard_images
from testbench.model.presets import PRESETS

FULL = False 
HARD = False 
READY_FULL = (1.0, 0.7, 0.3)

TARGET = {
    "gray": "rgb_bars",
    "blur": "checker",
    "edge": "ramp_v", 
    "invert": "corners", 
    "edge_sqrt": "checker"
}

def matrix(name):
    images = standard_images()
    if FULL:
        return [(img, ready, 0.0) for img in images for ready in READY_FULL]
    return [("noise", 0.7, 0.1), (TARGET[name], 1.0, 0.0)]

async def run_preset(dut, name):
    chip = Chip(dut, seed=sum(map(ord, name)))
    await chip.start()
    images = standard_images()
    for img_name, ready, idle in matrix(name):
        label = "{}_{}_ready{}_idle{}".format(name, img_name, ready, idle)
        await chip.check(images[img_name], PRESETS[name], label, ready_prob=ready, idle_prob=idle)

@cocotb.test(timeout_time=5000, timeout_unit="ms")
async def test_gray(dut):
    await run_preset(dut, "gray")

@cocotb.test(timeout_time=5000, timeout_unit="ms")
async def test_blur(dut):
    await run_preset(dut, "blur")

@cocotb.test(timeout_time=5000, timeout_unit="ms")
async def test_edge(dut):
    await run_preset(dut, "edge")

@cocotb.test(timeout_time=5000, timeout_unit="ms")
async def test_invert(dut):
    await run_preset(dut, "invert")

@cocotb.test(timeout_time=5000, timeout_unit="ms", skip=not HARD)
async def test_edge_sqrt(dut):
    await run_preset(dut, "edge_sqrt")
