import numpy as np
import pytest
from testbench.model import model
from testbench.model.model import PASS, ABS, ABS_SUM, SQRT
from testbench.model.presets import PRESETS


IDENTITY = [[0, 0, 0], [0, 1, 0], [0, 0, 0]]
GAUSSIAN = [[1, 2, 1], [2, 4, 2], [1, 2, 1]]
SOBEL_X = [[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]]
SOBEL_Y = [[-1, -2, -1], [0, 0, 0], [1, 2, 1]]

def flat(v, size=256):
    return np.full((size, size, 3), v)

def ramp_x(size=256):
    #increase brightness from left to right
    x = np.arange(size, dtype=int)
    img = np.zeros((size, size, 3), dtype=int)
    img[..., 0] = (x * 255 // (size - 1))[None, :]
    img[..., 1] = ((x * 3) % 256)[None, :]
    img[..., 2] = (255 - x * 255 // (size - 1))[None, :]
    return img

def numbered(height, width):
    #lane 0 = row, lane 1 = height lane 2 empty
    img = np.zeros((height, width, 3), dtype=int)
    img[..., 0] = np.arange(height)[:, None]
    img[..., 1] = np.arange(width)[None, :]
    return img

def win(rows):
    """A one-lane 3x3 window from a list of rows."""
    return np.array(rows, dtype=int)

#test clamp
@pytest.mark.parametrize("v, expected", [(-1, 0), (0, 0), (128, 128), (255, 255), (256, 255), (-36720, 0)])
def test_clamp8(v, expected):
    assert model.clamp(v) == expected
    
#test reg
#decode coef
@pytest.mark.parametrize("field, coef", [(0x00, 0), (0x01, 1), (0x0F, 15), (0x10, -16), (0x1E, -2), (0x1F, -1)])
def test_decode_coef(field, coef):
    assert model.decode_coef(field) == coef
    
def test_coef_round_trip():
    for k in range(-16, 16):
        assert model.decode_coef(model.encode_coef(k)) == k
        
@pytest.mark.parametrize("k", [-17, 16])
def test_encode_coef_out_of_range(k):
    with pytest.raises(ValueError):
        model.encode_coef(k)
        
#decode row
@pytest.mark.parametrize("value, row", [
    (0x0001001F, [-1, 0, 1]),
    (0x0002001E, [-2, 0, 2]),
    (0x001F1E1F, [-1, -2, -1]),
    (0x00020402, [2, 4, 2]),
    (0x00000100, [0, 1, 0]),
])
def test_decode_row(value, row):
    assert model.decode_row(value) == row
    assert model.encode_row(row) == value #encode row not yet implemented


def test_decode_regs_reset():
    cfg = model.decode_regs({})
    assert cfg == {
        "gray": False, "mode": PASS, "invert": False, "k1_shift": 0, "k2_shift": 0, "k1": IDENTITY, "k2": [[0, 0, 0]] * 3 #regmap.py not yet implemented
    }

def test_decode_regs_fields():
    cfg = model.decode_regs({"COLOR": 1, "COMBINE": 0x13, "K1_SHIFT": 9})
    assert cfg["gray"] is True
    assert cfg["mode"] == SQRT
    assert cfg["invert"] is True
    assert cfg["k1_shift"] == 1
'''
def test_decode_unknown_name():
    with pytest.raises(KeyError):
        model.decode_regs({"K1_ROWO": 0})'''

#color
@pytest.mark.parametrize("px, y", [
    ((255, 255, 255), 255),
    ((0, 0, 0), 0),
    ((255, 0, 0), 77),
    ((0, 255, 0), 149),
    ((0, 0, 255), 29),
    ((100, 100, 100), 100),
])
def test_color_gray(px, y):
    assert np.array_equal(model.color(px, gray=True),(y, y, y))

def test_color_gray_inputs():
    for v in range(256):
        assert np.array_equal(model.color((v, v, v), gray=True), (v, v, v))

def test_color_rgb():
    assert np.array_equal(model.color((12, 200, 7), gray=False), (12, 200, 7))

def test_color_overflow():
    px = np.array([200, 100, 50], dtype=int)
    y = (77 * 200 + 150 * 100 + 29 * 50 + 128) >> 8
    assert np.array_equal(model.color(px, gray=True), (y, y, y))

def test_color_image_matches_color():
    img = ramp_x(16)
    out = model.color_image(img, gray=True)
    for yy in range(16):
        for xx in range(16):
            assert np.array_equal(out[yy, xx], model.color(img[yy, xx], gray=True))

#window
def test_window_value():
    img = numbered(256, 256)
    w = model.window(img, x=2, y=2)
    for r in range(3):
        for c in range(3):
            assert w[r][c][0] == 2 + r - 1
            assert w[r][c][1] == 2 + c - 1

def test_window_x_is_column_y_is_row():
    img = numbered(256, 256)
    w = model.window(img, x=200, y=10)
    assert (w[1][1][0], w[1][1][1]) == (10, 200)
    assert (w[0][2][0], w[0][2][1]) == (9, 201)

@pytest.mark.parametrize("x, y", [(0, 0), (255, 0), (0, 255), (255, 255), (0, 100), (255, 100), (100, 0), (100, 255)])
def test_window_border(x, y):
    img = numbered(256, 256)
    w = model.window(img, x, y)
    for r in range(3):
        for c in range(3):
            assert w[r][c][0] == model.clamp(y + r - 1)
            assert w[r][c][1] == model.clamp(x + c - 1)

def test_window_corners():
    img = numbered(256, 256)
    w = model.window(img, 0, 0)
    assert [[(int(w[r][c][0]), int(w[r][c][1])) for c in range(3)] for r in range(3)] == [
        [(0, 0), (0, 0), (0, 1)],
        [(0, 0), (0, 0), (0, 1)],
        [(1, 0), (1, 0), (1, 1)],
    ]

#kernel
def test_kernel_identity():
    assert model.kernel(win([[1, 2, 3], [4, 5, 6], [7, 8, 9]]), IDENTITY, 0) == 5

@pytest.mark.parametrize("v", [0, 1, 100, 255])
def test_kernel_blur_flat(v):
    assert model.kernel(win([[v] * 3] * 3), GAUSSIAN, 4) == v

def test_kernel_blur_ramp():
    assert model.kernel(win([[10, 20, 30]] * 3), GAUSSIAN, 4) == 20

@pytest.mark.parametrize("v", [0, 77, 255])
def test_kernel_sobel_flat(v):
    w = win([[v] * 3] * 3)
    assert model.kernel(w, SOBEL_X, 0) == 0
    assert model.kernel(w, SOBEL_Y, 0) == 0

def test_kernel_sobel_vertical_edge():
    w = win([[0, 0, 255]] * 3)
    assert model.kernel(w, SOBEL_X, 0) == 1020
    assert model.kernel(w, SOBEL_Y, 0) == 0

@pytest.mark.parametrize("s, expected", [(8, 1), (7, 0), (-8, 0), (-9, -1), (24, 2), (-24, -1), (16, 1)])
def test_kernel_round_half_up_shift4(s, expected):
    k = [[0, 0, 0], [0, 1, 0], [0, 0, 0]] if s >= 0 else [[0, 0, 0], [0, -1, 0], [0, 0, 0]]
    w = win([[0, 0, 0], [0, abs(s), 0], [0, 0, 0]])
    assert model.kernel(w, k, 4) == expected

def test_kernel_shift0_no_rounding():
    assert model.kernel(win([[0, 0, 0], [0, 7, 0], [0, 0, 0]]), IDENTITY, 0) == 7


def test_kernel_worst_case_not_clamped():
    w = win([[255] * 3] * 3)
    assert model.kernel(w, [[15] * 3] * 3, 0) == 9 * 255 * 15
    assert model.kernel(w, [[-16] * 3] * 3, 0) == -36720

#combine
@pytest.mark.parametrize("a, b, mode, expected", [
    (100, 999, PASS, 100),
    (-1, 0, PASS, 0),
    (256, 0, PASS, 255),
    (-50, 0, ABS, 50),
    (-300, 0, ABS, 255),
    (-30, -40, ABS_SUM, 70),
    (200, -200, ABS_SUM, 255),
    (3, 4, SQRT, 5),
    (-3, -4, SQRT, 5),
    (1020, 0, ABS_SUM, 255),
    (1020, 0, SQRT, 255),
    (100, 100, ABS_SUM, 200),
    (100, 100, SQRT, 141),
])
def test_combine(a, b, mode, expected):
    assert model.combine(a, b, mode) == expected

def test_combine_sqrt():
    assert model.combine(24, 0, SQRT) == 24
    assert model.combine(4, 2, SQRT) == 4
    assert model.combine(3, 3, SQRT) == 4

def test_combine_rejects_bad_mode():
    with pytest.raises(ValueError):
        model.combine(0, 0, 4)

#out_stage
def test_out_stage():
    assert model.out_stage(0, True) == 255
    assert model.out_stage(255, True) == 0
    assert model.out_stage(77, False) == 77
    for v in range(256):
        assert model.out_stage(model.out_stage(v, True), True) == v

#full
@pytest.mark.parametrize("name", sorted(PRESETS))
def test_output_shape_and_type(name):
    out = model.run_preset(ramp_x(), name)
    assert out.shape == (256, 256, 3)
    assert out.dtype == np.uint8

@pytest.mark.parametrize("name", ["gray", "edge", "edge_sqrt"])
def test_gray_presets_have_equal_lanes(name):
    out = model.run_preset(ramp_x(), name)
    assert np.array_equal(out[..., 0], out[..., 1])
    assert np.array_equal(out[..., 1], out[..., 2])

def test_reset_settings_pass_image_through():
    img = ramp_x()
    assert np.array_equal(model.process(img, {}), img)

@pytest.mark.parametrize("v", [0, 37, 128, 255])
def test_flat_images(v):
    img = flat(v)
    assert np.array_equal(model.run_preset(img, "gray"), img)
    assert np.array_equal(model.run_preset(img, "blur"), img)
    assert np.array_equal(model.run_preset(img, "edge"), flat(0))
    assert np.array_equal(model.run_preset(img, "invert"), flat(255 - v))

def test_rgb_presets_keep_colour():
    img = ramp_x()
    assert np.array_equal(model.run_preset(img, "invert"), 255 - img)
    assert np.array_equal(model.run_preset(model.run_preset(img, "invert"), "invert"), img)

@pytest.mark.parametrize("name", ["edge", "edge_sqrt"])
def test_edge_on_vertical_step(name):
    img = flat(0)
    img[:, 128:] = 255
    out = model.run_preset(img, name)[..., 0]
    assert (out[:, 127] == 255).all() and (out[:, 128] == 255).all()
    assert (out[:, :126] == 0).all() and (out[:, 130:] == 0).all()

def test_run_preset_rejects_unknown_name():
    with pytest.raises(KeyError):
        model.run_preset(flat(0), "sharpen")

def _random_regs(rng):
    rows = {f"K{k}_ROW{i}": model.encode_row(rng.integers(-16, 16, size=3).tolist())
            for k in (1, 2) for i in range(3)}
    return {
        "COLOR": int(rng.integers(0, 2)),
        "COMBINE": int(rng.integers(0, 4)) | (int(rng.integers(0, 2)) << 4),
        "K1_SHIFT": int(rng.integers(0, 8)),
        "K2_SHIFT": int(rng.integers(0, 8)),
        **rows,
    }

@pytest.mark.parametrize("name", sorted(PRESETS))
def test_process_matches_reference_on_presets(name):
    img = np.random.default_rng(1).integers(0, 256, size=(12, 17, 3), dtype=np.uint8)
    regs = PRESETS[name]
    assert np.array_equal(model.process(img, regs), model.process_reference(img, regs))

@pytest.mark.parametrize("seed", range(20))
def test_process_matches_reference_random(seed):
    rng = np.random.default_rng(seed)
    img = rng.integers(0, 256, size=(9, 13, 3), dtype=np.uint8)
    regs = _random_regs(rng)
    assert np.array_equal(model.process(img, regs), model.process_reference(img, regs)), regs

def test_isqrt_array_exact_near_squares():
    n = np.arange(0, 51930, dtype=np.int64)
    v = np.concatenate([n * n - 1, n * n, n * n + 1, [2_696_716_800]])
    v = v[v >= 0]
    s = model._isqrt_array(v)
    assert ((s * s <= v) & ((s + 1) * (s + 1) > v)).all()
