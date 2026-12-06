"""Unit tests for reg_block (owner: Member 3; tester: Member 6).

Spec: "Register map" and "Register bus rules".
Reset values and read-only registers come from testbench/lib/regmap.py.
"""

import cocotb

from testbench.lib import regmap
from cocotb.clock import Clock

from testbench.lib.drivers import RegBus, reset

# reg_block only has the register-bus ports, so only drive those while idle
REG_IDLE = {"reg_addr": 0, "reg_wdata": 0, "reg_we": 0, "reg_re": 0}

# Bits that really exist in each read/write register (reserved bits read 0)
ROW_MASK = 0x001F1F1F  # three signed 5-bit coefficients at [4:0] [12:8] [20:16]
WRITE_MASK = {
    "CTRL": 0x00000001,         # ENABLE only; bit 1 is SOFT_RESET, which clears itself
    "IRQ_ENABLE": 0x0000000E,   # bits 3:1
    "COLOR": 0x00000001,        # GRAY
    "COMBINE": 0x00000013,      # MODE [1:0] and INVERT [4]
    "K1_SHIFT": 0x00000007,
    "K1_ROW0": ROW_MASK,
    "K1_ROW1": ROW_MASK,
    "K1_ROW2": ROW_MASK,
    "K2_SHIFT": 0x00000007,
    "K2_ROW0": ROW_MASK,
    "K2_ROW1": ROW_MASK,
    "K2_ROW2": ROW_MASK,
    "SCRATCH": 0xFFFFFFFF,
}
PATTERNS = [0xFFFFFFFF, 0xA5A5A5A5, 0x5A5A5A5A, 0x00000000]

# Addresses with no register: the gap at 0x3C, and everything after SCRATCH (0x50)
UNMAPPED = [0x3C, 0x54, 0x58, 0xFC]


async def setup(dut):
    cocotb.start_soon(Clock(dut.aclk, 10, units="ns").start())
    await reset(dut, idle=REG_IDLE)
    return RegBus(dut)


@cocotb.test(timeout_time=5, timeout_unit="ms")
async def test_id_and_scratch(dut):
    """Gate 2: ID and SCRATCH can be read and written over the register bus."""
    bus = await setup(dut)
    assert await bus.read("ID") == regmap.RESET["ID"]
    err = await bus.write("SCRATCH", 0xDEADBEEF)
    assert err == 0, "reg_err on write of SCRATCH"
    assert await bus.read("SCRATCH") == 0xDEADBEEF


@cocotb.test(timeout_time=5, timeout_unit="ms")
async def test_reset_values(dut):
    """Every register reads its reset value right after reset."""
    bus = await setup(dut)
    for name in regmap.ADDR:
        got = await bus.read(name)
        want = regmap.RESET[name]
        assert got == want, "{} after reset: expected {:#010x} got {:#010x}".format(name, want, got)


@cocotb.test(timeout_time=5, timeout_unit="ms")
async def test_write_read_back(dut):
    """Read/write registers keep what was written; reserved bits read 0."""
    bus = await setup(dut)
    for name, mask in WRITE_MASK.items():
        for pattern in PATTERNS:
            err = await bus.write(name, pattern)
            assert err == 0, "reg_err on write of {} = {:#x}".format(name, pattern)
            got = await bus.read(name)
            want = pattern & mask
            assert got == want, "{}: wrote {:#010x}, expected {:#010x} got {:#010x}".format(
                name, pattern, want, got)


@cocotb.test(timeout_time=5, timeout_unit="ms")
async def test_read_only_registers(dut):
    """Writing a read-only register sets reg_err and changes nothing."""
    bus = await setup(dut)
    for name in sorted(regmap.READ_ONLY):
        before = await bus.read(name)
        err = await bus.write(name, 0xFFFFFFFF)
        assert err == 1, "no reg_err on write to read-only {}".format(name)
        after = await bus.read(name)
        assert after == before, "{} changed from {:#x} to {:#x}".format(name, before, after)


@cocotb.test(timeout_time=5, timeout_unit="ms")
async def test_unmapped_addresses(dut):
    """Unmapped addresses give reg_err on reads and writes, and change nothing."""
    bus = await setup(dut)
    await bus.write("SCRATCH", 0x12345678)
    for addr in UNMAPPED:
        err = await bus.write(addr, 0xFFFFFFFF)
        assert err == 1, "no reg_err on write to unmapped {:#x}".format(addr)
        _, err = await bus.read_with_err(addr)
        assert err == 1, "no reg_err on read of unmapped {:#x}".format(addr)
    assert await bus.read("SCRATCH") == 0x12345678


@cocotb.test(timeout_time=5, timeout_unit="ms")
async def test_status_write_is_legal(dut):
    """STATUS is write-1-to-clear, so a write is allowed (reg_err = 0)."""
    bus = await setup(dut)
    err = await bus.write("STATUS", 0xE)
    assert err == 0, "reg_err on write of STATUS"
    assert await bus.read("STATUS") == 0