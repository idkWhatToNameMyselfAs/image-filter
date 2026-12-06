"""Register addresses and reset values, read from the register package.

The only place addresses are written is source/img_proc_regs_pkg.sv.
Access types are not in the package, so READ_ONLY is listed here.
"""
import re
from pathlib import Path

PKG = Path(__file__).resolve().parents[2] / "source" / "img_proc_regs_pkg.sv"

_PARAM = re.compile(
    r"localparam\s+logic\s*\[[^\]]+\]\s*(\w+)\s*=\s*\d+'h([0-9A-Fa-f_]+);"
)

if not PKG.exists():
    raise FileNotFoundError("register package not found: {}".format(PKG))

_PKG_VALUES = {name: int(value.replace("_", ""), 16)
               for name, value in _PARAM.findall(PKG.read_text())}

# register name used by the tests -> name used in the package
_STEM = {
    "ID": "Id", "VERSION": "Version", "CTRL": "Ctrl", "STATUS": "Status",
    "IRQ_ENABLE": "IrqEnable", "COLOR": "Color", "COMBINE": "Combine",
    "K1_SHIFT": "K1Shift", "K1_ROW0": "K1Row0", "K1_ROW1": "K1Row1",
    "K1_ROW2": "K1Row2", "K2_SHIFT": "K2Shift", "K2_ROW0": "K2Row0",
    "K2_ROW1": "K2Row1", "K2_ROW2": "K2Row2", "FRAME_COUNT": "FrameCount",
    "LATENCY": "Latency", "FRAME_CYCLES": "FrameCycles",
    "STALL_CYCLES": "StallCycles", "SCRATCH": "Scratch",
}

# starting address of each register, each 32-bit
ADDR = {name: _PKG_VALUES[stem + "Addr"] for name, stem in _STEM.items()}

# reset value (0 unless the package lists one)
RESET = {name: _PKG_VALUES.get(stem + "Reset", 0) for name, stem in _STEM.items()}

# address -> register name
NAME_BY_ADDR = {addr: name for name, addr in ADDR.items()}

# register writes that cannot change the value
READ_ONLY = {"ID", "VERSION", "FRAME_COUNT", "LATENCY", "FRAME_CYCLES", "STALL_CYCLES"}
