from itertools import chain
import cocotb
from cocotb.triggers import FallingEdge, ReadOnly, RisingEdge
from testbench.lib import bmp, scoreboard
from testbench.lib.chip import Chip
from testbench.lib.drivers import sig_int
from testbench.lib.images import standard_images
from testbench.model import model
from testbench.model.presets import PRESETS

MID_FRAME = 30000

async def wait_sent(chip, n):
    while chip.source.sent < n:
        await RisingEdge(chip.dut.aclk)

def expect(beats, img, name, label):
    regs = PRESETS[name]
    scoreboard.check_frame(beats, model.process(img, regs), img, regs, label)

@cocotb.test(timeout_time=200, timeout_unit="ms")
async def test_settings_change_only_on_tuser(dut):
    chip = Chip(dut, ready_prob=0.8)
    await chip.start()
    imgs = standard_images()
    await chip.configure(PRESETS["blur"])
    sending = cocotb.start_soon(chip.source.send_image(imgs["noise"]))
    await wait_sent(chip, MID_FRAME)
    await chip.bus.write_regs(PRESETS["edge"])
    await sending
    expect(await chip.sink.wait_frame(), imgs["noise"], "blur", "frame1_still_blur")

    await chip.check(imgs["ramp_v"], PRESETS["edge"], "frame2_now_edge", configure=False)

@cocotb.test(timeout_time=200, timeout_unit="ms")
async def test_back_to_back_frames(dut):
    chip = Chip(dut, ready_prob=0.7)
    await chip.start()
    imgs = standard_images()
    a, b = imgs["rgb_bars"], imgs["checker"]
    await chip.configure(PRESETS["gray"])
    stream = chain(bmp.to_stream(a), bmp.to_stream(b))
    sending = cocotb.start_soon(chip.source.send(stream))
    await wait_sent(chip, MID_FRAME)
    await chip.bus.write_regs(PRESETS["invert"])
    await sending
    expect(await chip.sink.wait_frame(), a, "gray", "back_to_back_first_gray")
    expect(await chip.sink.wait_frame(), b, "invert", "back_to_back_second_invert")

@cocotb.test(timeout_time=5, timeout_unit="ms")
async def test_disabled_chip(dut):

    chip = Chip(dut)
    await chip.start(enable=False)
    await FallingEdge(dut.aclk)
    dut.s_axis_tvalid.value = 1
    dut.s_axis_tuser.value = 1
    for cycle in range(64):
        await ReadOnly()
        assert not sig_int(dut.s_axis_tready), "tready = 1 while disabled (cycle {})".format(cycle)
        await FallingEdge(dut.aclk)
    dut.s_axis_tvalid.value = 0
    dut.s_axis_tuser.value = 0

@cocotb.test(timeout_time=200, timeout_unit="ms")
async def test_reset_mid_frame(dut):
    chip = Chip(dut, ready_prob=0.9)
    await chip.start()
    imgs = standard_images()
    await chip.configure(PRESETS["invert"])

    sending = cocotb.start_soon(chip.source.send_image(imgs["noise"]))
    await wait_sent(chip, MID_FRAME)
    await chip.reset()
    await sending
    assert await chip.bus.read("CTRL") & 1 == 0, "CTRL.enable still set after reset"
    await chip.enable()
    await chip.check(imgs["ramp_h"], PRESETS["gray"], "after_reset_gray")
