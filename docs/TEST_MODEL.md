tests for the model (testbench/test_model.py). Each test checks one model function against hand worked values, so a wrong model can't silently agree with wrong RTL

libraries required:
- python 3.6 (python3 on asicfab)
- numpy 1.19.5
- pytest 7.0.1
- setup once from the repository root:
    - python3 -m venv venv
    - source venv/bin/activate
    - pip install numpy==1.19.5 pytest==7.0.1

run:
- source venv/bin/activate first, every new terminal
- pytest.ini sets the paths, so every command works from the repository root or any folder inside it
- all tests: pytest
- only the model tests: pytest testbench/test_model.py
- one test: pytest testbench/test_model.py::test_color_rgb
- one case of a parametrized test: pytest "testbench/test_model.py::test_clamp8[-1-0]"
    - pytest --co -q lists every test and case name
- one group by keyword: pytest -k kernel (runs every test with kernel in its name, same for color, window, combine, ...)
- useful options:
    - -v shows each test name and result
    - -x stops at the first failure
- note: tests that call decode_regs (decode_regs, full frame, process vs process_reference) fail until regmap.RESET is implemented

helpers:
- flat(v, size): image with every lane of every pixel set to v
- ramp_x(size): brightness rises left to right, different on each lane, so swapped x and y gets caught
- numbered(height, width): lane 0 = row, lane 1 = column, lane 2 = 0, so every pixel says where it is
- win(rows): one lane 3x3 window typed as rows, for kernel tests
- IDENTITY, GAUSSIAN, SOBEL_X, SOBEL_Y: the kernels used in the presets

clamp:
- test_clamp8: clamp -1, 0, 128, 255, 256, -36720
    - expect 0, 0, 128, 255, 255, 0

register:
- test_decode_coef: decode fields 0x00, 0x01, 0x0F, 0x10, 0x1E, 0x1F
    - expect 0, 1, 15, -16, -2, -1
- test_coef_round_trip: encode then decode every coefficient -16..15
    - expect the same coefficient back
- test_encode_coef_out_of_range: encode -17 and 16
    - expect ValueError
- test_decode_row: decode the preset rows 0x0001001F, 0x0002001E, 0x001F1E1F, 0x00020402, 0x00000100
    - expect [-1, 0, 1], [-2, 0, 2], [-1, -2, -1], [2, 4, 2], [0, 1, 0]
    - expect encode_row on each list to give the original value back
- test_decode_regs_reset: decode an empty dict
    - expect reset settings: RGB, PASS, no invert, both shifts 0, k1 identity, k2 all 0
- test_decode_regs_fields: decode COLOR 1, COMBINE 0x13, K1_SHIFT 9
    - expect gray on, SQRT, invert on, k1_shift 1 (9 masked to 3 bits)
- test_decode_unknown_name: disabled for now. Decode a misspelled name "K1_ROWO"
    - expect KeyError once decode_regs checks names

color:
- test_color_gray: white, black, pure R, pure G, pure B, (100, 100, 100) in gray mode
    - expect 255, 0, 77, 149, 29, 100 on all three lanes
- test_color_gray_inputs: every gray pixel (v, v, v) for v 0..255 in gray mode
    - expect the same pixel back
- test_color_rgb: (12, 200, 7) in RGB mode
    - expect the same output
- test_color_overflow: (200, 100, 50) in gray mode
    - expect y from the formula on all three lanes, no wrap at 255
- test_color_image_matches_color: 16x16 ramp through color_image
    - expect every pixel equal to color on that pixel

window:
- test_window_value: window at x = 2, y = 2 of a numbered image
    - expect rows 1..3 and columns 1..3
- test_window_x_is_column_y_is_row: window at x = 200, y = 10
    - expect centre (row 10, column 200)
    - expect top right (row 9, column 201)
- test_window_border: windows at the 4 corners and 4 edges
    - expect neighbours outside the image replaced by the nearest edge pixel
- test_window_corners: the exact window at (0, 0)
    - expect row 0 and column 0 repeated: [(0,0) (0,0) (0,1)], [(0,0) (0,0) (0,1)], [(1,0) (1,0) (1,1)]

kernel:
- test_kernel_identity: identity kernel on a window 1..9
    - expect 5 (the centre)
- test_kernel_blur_flat: blur with shift 4 on flat windows 0, 1, 100, 255
    - expect the same value back
- test_kernel_blur_ramp: blur with shift 4 on rows 10 20 30
    - expect 20
- test_kernel_sobel_flat: Sobel x and y on flat windows 0, 77, 255
    - expect 0 for both
- test_kernel_sobel_vertical_edge: Sobel on columns 0 0 255
    - expect Gx = 1020, Gy = 0
- test_kernel_round_half_up_shift4: sums 8, 7, -8, -9, 24, -24, 16 with shift 4
    - expect 1, 0, 0, -1, 2, -1, 1 (round half up)
- test_kernel_shift0_no_rounding: shift 0 on a centre of 7
    - expect 7, no rounding added
- test_kernel_worst_case_not_clamped: all 255 window with all 15 and all -16 coefficients
    - expect 34425 and -36720, not clamped

combine:
- test_combine: every mode including clamps, e.g. ABS_SUM (-30, -40), SQRT (3, 4), ABS_SUM and SQRT of (100, 100)
    - expect 70, 5, 200, 141
- test_combine_sqrt: SQRT of (24, 0), (4, 2), (3, 3)
    - expect 24, 4, 4 (floor, not rounded)
- test_combine_rejects_bad_mode: mode 4
    - expect ValueError

out_stage:
- test_out_stage: invert 0 and 255, no invert on 77, invert twice on every value 0..255
    - expect 255, 0, 77
    - expect the same value back after inverting twice

full frame:
- test_output_shape_and_type: every preset on a 256x256 ramp
    - expect shape (256, 256, 3), type uint8
- test_gray_presets_have_equal_lanes: gray, edge, edge_sqrt on a ramp
    - expect R = G = B on every pixel
- test_reset_settings_pass_image_through: process with no registers set
    - expect the same image back
- test_flat_images: flat images 0, 37, 128, 255
    - expect gray and blur unchanged
    - expect edge all 0
    - expect invert 255 - v
- test_rgb_presets_keep_colour: invert on a ramp, then invert twice
    - expect 255 - image, then the original image
- test_edge_on_vertical_step: black left half, white from column 128, under edge and edge_sqrt
    - expect 255 at columns 127 and 128
    - expect 0 left of column 126 and from column 130 on
- test_run_preset_rejects_unknown_name: preset "sharpen"
    - expect KeyError

process vs process_reference:
- _random_regs(rng): random kernels, shifts, combine mode, colour mode and invert
- test_process_matches_reference_on_presets: random 12x17 image under every preset
    - expect process and process_reference to give the same output
- test_process_matches_reference_random: 20 random 9x13 images, each with random registers
    - expect process and process_reference to give the same output
- test_isqrt_array_exact_near_squares: every perfect square up to 51929^2, one above and one below each, plus the largest input 2,696,716,800
    - expect the floor square root s (s*s <= v < (s+1)*(s+1))
