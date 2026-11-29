from cocotb.triggers import with_timeout

from testbench.lib import scoreboard
from testbench.lib.drivers import IDLE_VAL, AxisSink, AxisSource, RegBus, reset, start_clock
from testbench.model import model

CTRL_ENABLE = 0x1
FRAME_TIMEOUT_MS = 20


class Chip:
    def __init__(self, dut, ready_prob=1.0, idle_prob=0.0, seed=0):
        self.dut = dut
        self.source = AxisSource(dut, idle_prob=idle_prob, seed=seed + 1)
        self.sink = AxisSink(dut, ready_prob=ready_prob, seed=seed + 2)
        self.bus = RegBus(dut)

    async def start(self, enable=True):
        start_clock(self.dut, "aclk")
        await reset(self.dut, "aclk", "aresetn", idle=IDLE_VAL)
        self.sink.start()
        if enable:
            await self.enable()

    async def reset(self):
        self.source.abort()
        await reset(self.dut, "aclk", "aresetn", idle=IDLE_VAL)
        self.sink.clear()

    async def enable(self): #must enable before doing anything
        if await self.bus.write("CTRL", CTRL_ENABLE):
            raise AssertionError("reg_err writing CTRL")

    async def configure(self, regs):
        await self.bus.write_regs(regs)

    async def frame(self, img, ready_prob=None, idle_prob=None, timeout_ms=FRAME_TIMEOUT_MS):
        #send one frame, return all beats
        if ready_prob is not None:
            self.sink.ready_prob = ready_prob
        return await with_timeout(self._frame(img, idle_prob), timeout_ms, "ms")

    async def _frame(self, img, idle_prob):
        await self.source.send_image(img, idle_prob)
        return await self.sink.wait_frame()

    async def check(self, img, regs, label, ready_prob=None, idle_prob=None, configure=True):
        #configure and compare with model
        if configure:
            await self.configure(regs)
        beats = await self.frame(img, ready_prob, idle_prob)
        scoreboard.check_frame(beats, model.process(img, regs), img, regs, label)
        self.dut._log.info("PASS %s", label)
