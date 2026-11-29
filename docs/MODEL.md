model how the image pipeline works. In later phase cocotb tests run the same input through RTL and this model to compare the outputs pixel by pixel

libraries required:
    python 3.6 (python3 on asicfab)
    numpy 1.19.5
    Pillow 8.4.0 (reading and writing BMP images, testbench/lib/bmp.py)
    pytest 7.0.1 (only for running the model tests)
    cocotb 1.9.2 (only for the RTL tests in testbench/top and testbench/unit)
        cocotb 2.x needs Verilator 5.036 or newer, newer than any Verilator on asicfab, so stay on 1.9
    verilator 5.026 (only for the RTL tests): module load verilator/5.026
        the default /usr/bin/verilator is 4.028, too old (cocotb 1.9 needs 4.106 or newer)
    setup once from the repository root:
        python3 -m venv venv
        source venv/bin/activate
        pip install numpy==1.19.5 Pillow==8.4.0 pytest==7.0.1 cocotb==1.9.2
    a venv made before this has cocotb 2.0.1: run the same pip install to switch it to 1.9.2

run:
    source venv/bin/activate first, every new terminal
    for the RTL tests also: module load verilator/5.026
    use in python from the repository root:
        from testbench.model import model
        out = model.run_preset(img, "edge")
    all model tests: pytest (from the repository root; pytest.ini points it at testbench/)
    only the model tests: pytest testbench/model/test_model.py
    one test, one group of tests, and what each test checks: see docs/TESTING.md
    RTL tests (cocotb): cd testbench/top (whole chip) or testbench/unit (one block), then make help

input image: 
    numpy array shape (H, W, 3), type int. The chip is 256x256, but any size works so tests can use small images
    img[y][x][lane]: y = row (0 = top), x = column (0 = left), lane 0/1/2 = R/G/B

input types:
    all inputs default to numpy arrays of dtype int (not uint8), including the single pixel passed to color.
    color returns a numpy int array: the pixel unchanged in RGB mode, [y, y, y] in gray mode.
    using int keeps the arithmetic from wrapping at 255 (77 * a uint8 array stays uint8 and overflows).
    process and process_reference convert the image to int64 first, so a uint8 image is also accepted

output image:
    numpy array same shape as input, type uint8 (8 bits per lane, same as the output bus)

flow: color -> window -> kernel k1 and k2 -> combine -> out_stage
    color: in RGB mode, stay the same. In gray mode, all three lanes are set to gray value y = (77R + 150G + 29B + 128) >> 8
    window: slice 3x3 neighbor around a pixel. Edge pixels are repeated (coordinates clamped to the image's own height and width)
    kernel: weighted sum of the 3x3 window for each lane with rounded shift, (S + (1 << (shift - 1))) >> shift when shift > 0. Not clamped
    combine: merge k1 and k2 then clamp the result
        PASS (0): a
        ABS (1): |a|
        ABS_SUM (2): |a| + |b|
        SQRT (3): floor(sqrt(a^2 + b^2))
        any other mode raises ValueError
    out_stage: invert the value if invert is on (255 - v)

register:
    decode_coef/row/regs turn register values into the settings in flow, unused settings given reset values otherwise
    decode_coef: 5 bit two's complement field to -16..15 (0x1F -> -1)
    encode_coef: reverse of decode_coef, raises ValueError outside -16..15
    decode_row: one row register to a list of 3 coefficients from bits [4:0], [12:8], [20:16]
    encode_row: reverse of decode_row
    decode_regs: register dict to settings dict with gray, mode, invert, k1, k1_shift, k2, k2_shift
        missing registers take regmap.RESET values
        fields are masked to their width like the RTL (a shift of 9 becomes 1)

process: two separate versions, the tests check they always give the same output
    process_reference: block by block, runs the flow functions above on every pixel in raster order. Close to how the RTL works, slow, use on small images only
    process: pure numpy on the whole frame at once, does not use the flow functions. Pads the edges (np.pad mode edge), 
        sums 9 shifted copies of the image per kernel (_kernel_image), then combine and clip. Fast, a 256x256 frame takes milliseconds
    run_preset: process(img, PRESETS[name]), raises KeyError for an unknown name

presets (presets.py):
    DATAPATH_REGS: the 10 registers that change pixels: COLOR, COMBINE, K1_SHIFT, K1_ROW0-2, K2_SHIFT, K2_ROW0-2
    PRESETS: preset name -> register values. gray, blur, edge, invert, edge_sqrt
    edge_sqrt is a copy of edge with COMBINE = 0x03 (SQRT instead of ABS_SUM)

helper:
    clamp:
        clamp result to between 0 and hi (default 255). Also used with hi = height - 1 or width - 1 for window coordinates
    slice_bit:
        index individual bits
    _isqrt_array:
        floor square root, works on a single number or a whole array. Uses float64 sqrt, which is exact for every input below 2^52
        largest input here is 2 * 36720^2 = 2,696,716,800
