import pytest
from testbench.lib import regmap
from testbench.model import model
from testbench.model.presets import DATAPATH_REGS, PRESETS

IDENTITY = [[0, 0, 0], [0, 1, 0], [0, 0, 0]]
ZERO = [[0, 0, 0], [0, 0, 0], [0, 0, 0]]
GAUSSIAN = [[1, 2, 1], [2, 4, 2], [1, 2, 1]]
SOBEL_X = [[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]]
SOBEL_Y = [[-1, -2, -1], [0, 0, 0], [1, 2, 1]]

def test_expected_presets_exist():
    assert set(PRESETS) == {"gray", "blur", "edge", "invert", "edge_sqrt"}

def test_datapath_regs_is_ordered_tuple():
    assert isinstance(DATAPATH_REGS, tuple)
    assert len(DATAPATH_REGS) == len(set(DATAPATH_REGS)) == 10

@pytest.mark.parametrize("name", sorted(PRESETS))
def test_every_preset_sets_all_datapath_regs(name):
    assert set(PRESETS[name]) == set(DATAPATH_REGS)

@pytest.mark.parametrize("name", sorted(PRESETS))
def test_names_are_writable_registers(name):
    for reg in PRESETS[name]:
        assert reg in regmap.ADDR, reg
        assert reg not in regmap.READ_ONLY, reg

@pytest.mark.parametrize("name", sorted(PRESETS))
def test_values_fit_their_fields(name):
    p = PRESETS[name]
    assert p["COLOR"] & ~0x1 == 0
    assert p["COMBINE"] & ~0x13 == 0
    assert 0 <= p["K1_SHIFT"] <= 7 and 0 <= p["K2_SHIFT"] <= 7
    for i in range(3):
        for k in (1, 2):
            assert p["K{}_ROW{}".format(k, i)] & ~0x001F1F1F == 0

@pytest.mark.parametrize("name, expected", [
    ("gray",      dict(gray=True,  mode=model.PASS,    invert=False, k1=IDENTITY, k1_shift=0, k2=ZERO)),
    ("blur",      dict(gray=False, mode=model.PASS,    invert=False, k1=GAUSSIAN, k1_shift=4, k2=ZERO)),
    ("edge",      dict(gray=True,  mode=model.ABS_SUM, invert=False, k1=SOBEL_X,  k1_shift=0, k2=SOBEL_Y)),
    ("invert",    dict(gray=False, mode=model.PASS,    invert=True,  k1=IDENTITY, k1_shift=0, k2=ZERO)),
    ("edge_sqrt", dict(gray=True,  mode=model.SQRT,    invert=False, k1=SOBEL_X,  k1_shift=0, k2=SOBEL_Y)),
])
def test_preset_decodes_to_spec(name, expected):
    cfg = model.decode_regs(PRESETS[name])
    for key, value in expected.items():
        assert cfg[key] == value, key
    assert cfg["k2_shift"] == 0

def test_edge_sqrt_differs_only_in_combine():
    diff = {r for r in DATAPATH_REGS if PRESETS["edge"][r] != PRESETS["edge_sqrt"][r]}
    assert diff == {"COMBINE"}
