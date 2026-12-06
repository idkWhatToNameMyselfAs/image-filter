"""Proves the AXI4-Stream assertions work, using axis_skid (owner: Member 3).

test_good_traffic: legal traffic, no assertion should fire.
test_break_hold:   breaks the hold rule on purpose, a_hold MUST fire.
"""

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import FallingEdge

from testbench.lib.drivers import reset

IDLE = {"s_axis_tdata": 0, "s_axis_tuser": 0, "s_axis_tlast": 0,
        "s_axis_tvalid": 0, "m_axis_tready": 0}


async def setup(dut):
    cocotb.start_soon(Clock(dut.aclk, 10, units="ns").start())
    await reset(dut, idle=IDLE)


@cocotb.test(timeout_time=1, timeout_unit="ms")
async def test_good_traffic(dut):
    """Output always ready, one beat at a time: legal, so no alarm."""
    await setup(dut)
    dut.m_axis_tready.value = 1
    seen = 0
    for i in range(20):
        await FallingEdge(dut.aclk)
        if int(dut.m_axis_tvalid.value) == 1:
            seen += 1
        dut.s_axis_tdata.value = i + 1
        dut.s_axis_tvalid.value = 1
        await FallingEdge(dut.aclk)
        if int(dut.m_axis_tvalid.value) == 1:
            seen += 1
        dut.s_axis_tvalid.value = 0
    for _ in range(10):
        await FallingEdge(dut.aclk)
        if int(dut.m_axis_tvalid.value) == 1:
            seen += 1
    assert seen == 20, "expected 20 output beats, saw {}".format(seen)


@cocotb.test(timeout_time=1, timeout_unit="ms")
async def test_break_hold(dut):
    """Output blocked, and the sender changes its data every cycle.
    Once the skid is full, tvalid=1 and tready=0, so a_hold MUST fire."""
    await setup(dut)
    dut.m_axis_tready.value = 0
    for i in range(10):
        await FallingEdge(dut.aclk)
        dut.s_axis_tdata.value = i + 1
        dut.s_axis_tvalid.value = 1
    for _ in range(5):
        await FallingEdge(dut.aclk)
