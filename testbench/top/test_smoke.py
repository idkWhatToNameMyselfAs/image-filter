import cocotb
from testbench.lib import regmap
from testbench.lib.chip import Chip
from testbench.lib.images import standard_images

@cocotb.test(timeout_time=1, timeout_unit="ms")
async def test_id_version(dut):
    #ID = 0x494D4750 ("IMGP") and VERSION = 0x100 after reset
    chip = Chip(dut)
    await chip.start()
    for reg in ("ID", "VERSION"):
        value = await chip.bus.read(reg)
        assert value == regmap.RESET[reg], "{} = {:#x}, expected {:#x}".format(
            reg, value, regmap.RESET[reg])

@cocotb.test(timeout_time=100, timeout_unit="ms")
async def test_reset_settings_pass_frame_through(dut):
    chip = Chip(dut)
    await chip.start()
    img = standard_images()["noise"]
    await chip.check(img, {}, "smoke_passthrough", configure=False)
