import random
from cocotb.triggers import FallingEdge, ReadOnly
from testbench.lib.drivers import reset, sig_int, start_clock

class PipeHarness:
    def __init__(self, dut, latency, data_in, data_out, garbage=None, clk="clk_i", rst="rst_ni", en="en_i", valid_in="valid_i", valid_out="valid_o"):
        self.dut = dut
        self.latency = latency
        self.clk_name, self.rst_name = clk, rst
        self.en_name, self.valid_in_name = en, valid_in
        self.clk = getattr(dut, clk)
        self.en = getattr(dut, en)
        self.valid_in = getattr(dut, valid_in)
        self.valid_out = getattr(dut, valid_out)
        self.data_in = [getattr(dut, n) for n in data_in]
        self.in_names = list(data_in)
        self.data_out = [getattr(dut, n) for n in data_out]
        self.out_names = list(data_out)
        self.garbage = dict(garbage or {})
        self._clock_started = False

    async def start(self, settings=None):
        if not self._clock_started:
            start_clock(self.dut, self.clk_name)
            self._clock_started = True
        idle = {self.en_name: 0, self.valid_in_name: 0}
        for name in self.in_names:
            idle[name] = 0
        idle.update(settings or {})
        await reset(self.dut, self.clk_name, self.rst_name, idle=idle)

    async def set(self, settings):
        #change settingsduring run
        await FallingEdge(self.clk)
        for name, value in settings.items():
            getattr(self.dut, name).value = value

    async def run(self, items, en_prob=1.0, valid_prob=1.0, seed=0, drain=None):
        rng = random.Random(seed)
        drain = drain if drain is not None else 4 * self.latency + 64
        outputs = []
        in_enabled = []
        enabled = 0
        prev = None
        idx = 0
        idle_after_last = 0
        while True:
            pending = idx < len(items)
            if not pending:
                if len(outputs) >= len(items):
                    break
                idle_after_last += 1
                if idle_after_last > drain:
                    raise AssertionError(
                        "only {} of {} outputs after draining {} cycles".format(
                            len(outputs), len(items), drain))

            await FallingEdge(self.clk)
            en = rng.random() < en_prob
            give = pending and rng.random() < valid_prob
            self.en.value = int(en)
            self.valid_in.value = int(give)
            if give:
                for sig, name in zip(self.data_in, self.in_names):
                    sig.value = items[idx][name]
            else:
                for sig, name in zip(self.data_in, self.in_names):
                    if name in self.garbage:
                        sig.value = rng.getrandbits(self.garbage[name])
            await ReadOnly()

            sampled = (sig_int(self.valid_out),) + tuple(sig_int(s) for s in self.data_out)
            # 2. Hold on stall: if the last rising edge had en_i = 0, nothing may change.
            if prev is not None and not prev[0] and sampled != prev[1]:
                raise AssertionError(
                    "outputs changed on a rising edge with en_i = 0: {} -> {}".format(
                        dict(zip(["valid_o"] + self.out_names, prev[1])),
                        dict(zip(["valid_o"] + self.out_names, sampled))))
            prev = (en, sampled)

            if en:
                enabled += 1
                if sampled[0]: #output transferred on edge
                    n = len(outputs)
                    if n >= len(in_enabled):
                        raise AssertionError("output {} appeared before its input".format(n))
                    #count latency in enabled cycles
                    got = enabled - in_enabled[n]
                    if got != self.latency:
                        raise AssertionError("output {}: latency {} enabled cycles, expected {}".format(
                            n, got, self.latency))
                    outputs.append(dict(zip(self.out_names, sampled[1:])))
                if give: #transfer output on this edge
                    in_enabled.append(enabled)
                    idx += 1

        #1 output for input
        for _ in range(2 * self.latency + 4):
            await FallingEdge(self.clk)
            self.en.value = 1
            self.valid_in.value = 0
            await ReadOnly()
            if sig_int(self.valid_out):
                raise AssertionError("extra output after all {} inputs".format(len(items)))
        return outputs
