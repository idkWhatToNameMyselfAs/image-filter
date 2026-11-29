import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, FallingEdge, ReadOnly, ClockCycles
from testbench.lib import regmap, bmp
import random

FRAME_PIXELS = bmp.WIDTH * bmp.HEIGHT

def sig_int(sig):
    try:
        return int(sig.value)
    except ValueError:
        raise AssertionError(f"{sig} is X or Z ({sig.value})")

def start_clock(dut, clk="aclk", period_ns=10):
    #100 MHz clock target
    start = Clock(getattr(dut, clk), period_ns, "ns").start()
    #use cocotb 2.

async def reset(dut, clk="aclk", rst="aresetn", cycles=5, active_low=True, idle=None):
    clock = getattr(dut, clk)
    await FallingEdge(clock)
    for name, value in (idle or {}).items():
        getattr(dut, name).value = value
    getattr(dut, rst).value = 0 if active_low else 1
    await ClockCycles(clock, cycles, rising=False)
    getattr(dut, rst).value = 1 if active_low else 0
    await FallingEdge(clock)
    
IDLE_VAL = {
    "s_axis_tdata": 0, "s_axis_tuser": 0, "s_axis_tlast": 0,"s_axis_tvalid": 0, "m_axis_tready": 0, "reg_addr": 0, "reg_wdata": 0, "reg_we": 0, "reg_re": 0,
}

#AXI4 STREAM SAXIS
class AxisSource:
    def __init__(self, dut, prefix="s_axis", clk="aclk", idle_prob=0.0, seed=1):
        self.clk = getattr(dut, clk)
        self.tdata = getattr(dut, prefix + "_tdata")
        self.tuser = getattr(dut, prefix + "_tuser")
        self.tlast = getattr(dut, prefix + "_tlast")
        self.tvalid = getattr(dut, prefix + "_tvalid")
        self.tready = getattr(dut, prefix + "_tready")
        self.idle_prob = idle_prob
        self.rng = random.Random(seed)
        self.sent = 0
        self._abort = False

    def abort(self):
        self._abort = True
        
    async def send(self, beats, idle_prob=None):
        p_idle = self.idle_prob if idle_prob is None else idle_prob
        self._abort = False
        for tdata, tuser, tlast in beats:
            while p_idle and self.rng.random() < p_idle:
                await FallingEdge(self.clk)
                self.tvalid.value = 0
            #probabilistically stream data
            if self._abort:
                break
            await FallingEdge(self.clk)
            self.tdata.value = tdata
            self.tuser.value = tuser
            self.tlast.value = tlast
            self.tvalid.value = 1
            await ReadOnly()
            while not sig_int(self.tready):
                await FallingEdge(self.clk)
                if self._abort:
                    break
                await ReadOnly()
            if self._abort:
                break
            self.sent += 1 #assert before the next rising edge
        await FallingEdge(self.clk)
        self.tvalid.value = 0
        self.tuser.value = 0
        self.tlast.value = 0

    async def send_image(self, img, idle_prob=None):
        #bmp stream and call send
        await self.send(bmp.to_stream(img), idle_prob)
        
class AxisSink:
    def __init__(self, dut, prefix="m_axis", clk="aclk", ready_prob=1.0, seed=2):
        self.clk = getattr(dut, clk)
        self.tdata = getattr(dut, prefix + "_tdata")
        self.tuser = getattr(dut, prefix + "_tuser")
        self.tlast = getattr(dut, prefix + "_tlast")
        self.tvalid = getattr(dut, prefix + "_tvalid")
        self.tready = getattr(dut, prefix + "_tready")
        self.ready_prob = ready_prob
        self.rng = random.Random(seed)
        self.beats = [] #record each data sent beat
        self.cycles = 0
        self.stall_cycles = 0 #count stall cycles
        self._task = None

    def start(self):
        if self._task is None:
            self._task = cocotb.start_soon(self._run())

    def clear(self):
        self.beats = []

    async def _run(self):
        while True:
            await FallingEdge(self.clk)
            ready = self.ready_prob >= 1.0 or self.rng.random() < self.ready_prob
            #ready on a chance
            self.tready.value = int(ready)
            await ReadOnly()
            self.cycles += 1
            if sig_int(self.tvalid):
                #if tvalid asserted by slave and ready by master, record beat sent to slave
                if ready:
                    self.beats.append((sig_int(self.tdata), sig_int(self.tuser), sig_int(self.tlast)))
                else:
                    self.stall_cycles += 1

    async def wait_beats(self, n):
        while len(self.beats) < n:
            await RisingEdge(self.clk)

    async def wait_frame(self):
        #wait for one full frame, return the full frame
        await self.wait_beats(FRAME_PIXELS)
        frame, self.beats = self.beats[:FRAME_PIXELS], self.beats[FRAME_PIXELS:]
        return frame

class RegBus:
    def __init__(self, dut, prefix="reg", clk="aclk"):
        self.clk = getattr(dut, clk)
        self.addr = getattr(dut, prefix + "_addr")
        self.wdata = getattr(dut, prefix + "_wdata")
        self.we = getattr(dut, prefix + "_we")
        self.re = getattr(dut, prefix + "_re")
        self.rdata = getattr(dut, prefix + "_rdata")
        self.err = getattr(dut, prefix + "_err")

    @staticmethod
    def address(reg):
        if isinstance(reg, str):
            if reg not in regmap.ADDR:
                raise KeyError("unknown register {!r}".format(reg))
            return regmap.ADDR[reg]
        return int(reg)

    async def write(self, reg, value):
        await FallingEdge(self.clk)
        self.addr.value = self.address(reg)
        self.wdata.value = value & 0xFFFFFFFF #mask >32 bits
        self.we.value = 1
        await FallingEdge(self.clk)
        self.we.value = 0
        await ReadOnly()
        return sig_int(self.err)

    async def read_with_err(self, reg):
        await FallingEdge(self.clk)
        self.addr.value = self.address(reg)
        self.re.value = 1
        await FallingEdge(self.clk)
        self.re.value = 0
        await ReadOnly()
        return sig_int(self.rdata), sig_int(self.err)

    async def read(self, reg):
        data, err = await self.read_with_err(reg)
        if err:
            raise AssertionError("reg_err on read of {}".format(reg))
        return data

    async def write_regs(self, regs):
        for name, value in regs.items():
            err = await self.write(name, value)
            if err:
                raise AssertionError("reg_err on write of {} = {:#x}".format(name, value))
