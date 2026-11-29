# Testing the image filter

Three levels of tests, from fastest to slowest. Each level assumes the one before it passes.

| Level | What it tests | Tool | Where | Needs RTL? |
|---|---|---|---|---|
| Model | the Python golden model against the spec | pytest | `testbench/model/` | no |
| Unit | one RTL block against the model's matching function | cocotb + Verilator | `testbench/unit/` | that one block |
| Full chip | `img_proc_top` end to end: whole frames compared pixel for pixel with the model | cocotb + Verilator | `testbench/top/` | everything |

The RTL is always compared with the model, never with numbers typed into a test, so a test and the model can't disagree about the arithmetic. That's also why the model tests have to pass first.

---

## Setup

Once, from the repository root (versions and reasons: see [MODEL.md](MODEL.md)):

```bash
python3 -m venv venv
source venv/bin/activate
pip install numpy==1.19.5 Pillow==8.4.0 pytest==7.0.1 cocotb==1.9.2
```

Every new terminal:

```bash
source venv/bin/activate
module load verilator/5.026        # only for unit and full-chip tests
```

Check the setup: `cd testbench/top && make check_env`. It prints the Verilator and cocotb versions and warns about missing RTL packages.

- Use cocotb **1.9**. cocotb 2.x needs Verilator 5.036 or newer, and asicfab has nothing that new.
- The default `/usr/bin/verilator` is 4.028, which is too old. Without the `module load`, every cocotb run stops with "cocotb requires Verilator ... or later".

---

## Layout

```
testbench/
  model/            model.py, presets.py          the golden model
                    test_model.py, test_presets.py   pytest tests for the model
  lib/              shared testbench code (no tests in here)
    bmp.py            read/write BMPs, image <-> pixel stream
    regmap.py         register names, addresses, reset values
    images.py         the 8 standard test images
    drivers.py        AxisSource, AxisSink, RegBus, clock and reset
    chip.py           Chip: everything a full-chip test needs, in one object
    scoreboard.py     compares a frame with the model, explains the first mismatch
    pipeline.py       PipeHarness: drives and checks one pipelined block
    packing.py        packs SystemVerilog packed types into Python ints
  unit/             Makefile + test_<block>.py, one per RTL block
  top/              Makefile + test_<name>.py, full-chip tests
  check_results.py  turns a cocotb results file into a pass/fail exit code
  conftest.py       tells pytest to skip unit/ and top/ (cocotb tests, run through make)
  images/bmp/       color/ (36) and grayscale/ (59) photos, 256x256
```

---

## Model tests (pytest)

Run from the repository root (`pytest.ini` points pytest at `testbench/`):

| Command | Runs |
|---|---|
| `pytest` | every model test (144) |
| `pytest testbench/model/test_model.py` | the model's functions |
| `pytest testbench/model/test_presets.py` | the presets |
| `pytest testbench/model/test_model.py::test_color_rgb` | one test |
| `pytest "testbench/model/test_model.py::test_clamp8[-1-0]"` | one case of a parametrized test |
| `pytest -k kernel` | every test with `kernel` in its name (same for `color`, `window`, `combine`, ...) |
| `pytest --co -q` | lists every test and case name without running them |

Useful options: `-v` shows each test and its result, `-x` stops at the first failure.

`pytest` never looks in `unit/` or `top/`: `testbench/conftest.py` sets `collect_ignore_glob = ["unit/*", "top/*"]`. Those are cocotb tests that need a simulator and only run through `make`. Skipping them also means a broken cocotb file can't stop the model tests, and pytest doesn't load cocotb at all.

**test_model.py**, by group:

| Group | Tests check |
|---|---|
| helpers | `clamp`, coefficient decode/encode (5-bit two's complement), row decode |
| registers | `decode_regs` with reset values, every field, unknown register names |
| color | gray formula (incl. no overflow), RGB pass-through, whole-image version equals per-pixel version |
| window | values, x = column / y = row, border replication on every edge and corner |
| kernel | identity, blur and Sobel on flat and ramp images, round half up at shift 4 (positive and negative), no clamping |
| combine / out | every mode, SQRT, bad mode rejected, invert |
| full frame | shape and type, gray presets give R = G = B, reset settings pass the image through, edge on a step |
| fast vs reference | `process` (numpy) equals `process_reference` (pixel by pixel) on every preset and 20 random images |

**test_presets.py**: every preset exists, sets all 10 datapath registers, only uses writable registers, fits its bit fields, and decodes to the spec's settings. `edge_sqrt` differs from `edge` only in COMBINE.

---

## Unit tests (cocotb): `testbench/unit/`

```bash
cd testbench/unit
make help                      # every target
make sim_color_stage           # one block: source/color_stage.sv with test_color_stage.py
make sim_kernel3x3 WAVES=1     # same, plus a waveform (kernel3x3.vcd)
make regress                   # every block in UNITS, stops at the first failure
```

`make test DUT=color_stage` does the same as `make sim_color_stage`.

Each run compiles the two packages (`source/img_proc_regs_pkg.sv`, `source/img_proc_pkg.sv`), then the block. `combine` also gets `isqrt.sv` if it exists. When a new block's RTL is ready, add its name to `UNITS` in the Makefile.

| Block | Test file | Latency (enabled cycles) | What's tested beyond random inputs |
|---|---|---|---|
| `color_stage` | `test_color_stage.py` | 2 | every gray level maps to itself, single-lane pixels, products that overflow 8/16 bits |
| `out_stage` | `test_out_stage.py` | 1 | invert off and on, 0 ↔ 255 |
| `kernel3x3` | `test_kernel3x3.py` | 6 | identity/Gaussian/Sobel kernels, random kernels at every shift 0–7, worst case ±36,720 fits 17 bits, round half up on negative sums |
| `combine` | `test_combine.py` | 2 (18 Hard tier) | every pair of clamp-boundary values in every mode, spec worked check |
| `isqrt` (Hard) | `test_isqrt.py` | 16 | every input below 2¹⁶, perfect squares and neighbours, largest radicand, 2³²−1 |

**Every unit test also checks, on every run** (this is `PipeHarness` in `lib/pipeline.py`):
1. **Exact latency**, counted in enabled cycles only.
2. **Hold on stall**: when `en_i = 0`, no output changes.
3. **One output per input**: nothing lost, duplicated or extra.
4. **Garbage ignored**: inputs are random while `valid_i = 0`.
5. **sof/eol follow their pixel**: they're random bits, so a block that drops or delays them fails.

Each file also has a `test_stalls_and_bubbles` test that randomly drops `en_i` and `valid_i`.

### Port names the RTL must use

The tests find signals by name, so the RTL must use exactly these:

| All blocks | `clk_i`, `rst_ni` (active low), `en_i`, `valid_i`, `valid_o`, `sof_i`/`eol_i` → `sof_o`/`eol_o` (not isqrt) |
|---|---|
| `color_stage` | `rgb_i`, `gray_i` → `rgb_o` |
| `out_stage` | `rgb_i`, `invert_i` → `rgb_o` |
| `kernel3x3` | `window_i` (216 b), `kernel_i` (45 b), `shift_i` → `sum_o` (51 b) |
| `combine` | `a_i`, `b_i` (51 b each), `mode_i` → `rgb_o` |
| `isqrt` | `rad_i` (32 b) → `root_o` (16 b) |

Bit layouts of the packed types (`rgb_t`, `window_t`, `kernel_t`, `sum3_t`) are documented at the top of `lib/packing.py`.

---

## Full-chip tests (cocotb): `testbench/top/`

```bash
cd testbench/top
make help
make sim_smoke                 # run this first: if it fails, nothing else is worth running
make sim_presets
make sim_frames
make sim_demo
make regress                   # smoke, presets, frames; stops at the first failure
make sim_smoke WAVES=1         # plus a waveform (smoke.vcd)
```

`make test TEST=smoke` does the same as `make sim_smoke`. To run one test function out of a file: `make sim_presets TESTCASE=test_blur`.

All `.sv` files in `source/` are compiled (packages first), top level `img_proc_top`.

| File | Tests | What it proves |
|---|---|---|
| `test_smoke.py` | `test_id_version` | clock, reset and the register bus work: ID = `0x494D4750`, VERSION = `0x100` |
| | `test_reset_settings_pass_frame_through` | with reset settings (identity kernel, PASS) a noise frame comes out unchanged, with correct `tuser`/`tlast` |
| `test_presets.py` | `test_gray`, `test_blur`, `test_edge`, `test_invert`, `test_edge_sqrt` | each preset matches the model pixel for pixel. Quick run: noise with back-pressure and input gaps, plus the image that targets that preset's likeliest bug |
| `test_frames.py` | `test_settings_change_only_on_tuser` | a register write mid-frame doesn't change that frame, only the next (shadow registers) |
| | `test_back_to_back_frames` | two frames with no gap between them, settings switched mid-stream |
| | `test_disabled_chip` | after reset (`CTRL.enable = 0`) the chip accepts no input |
| | `test_reset_mid_frame` | reset at beat 30,000, then a clean frame is still correct |
| `test_demo.py` | `test_demo` | one image, one preset: saves input/RTL/model/diff pictures to `top/out/`, then checks them |

The standard test images (`lib/images.py`) each target one kind of bug:

| Image | Catches |
|---|---|
| `black`, `white` | saturation at both ends |
| `ramp_h` / `ramp_v` | rounding, column order / row order (swapped x and y) |
| `checker` | an off-by-one window |
| `corners` | border replication |
| `rgb_bars` | R and B swapped |
| `noise` | everything else (fixed seed) |

---

## Settings

Options are constants at the top of each test file, not command-line flags. Change the value, save, and run `make` again.

| File | Constant | Default | Change to |
|---|---|---|---|
| `top/test_presets.py` | `FULL` | `False` | `True`: all 8 images × ready 1.0/0.7/0.3 (24 frames per preset; slow, before a release) |
| | `HARD` | `False` | `True`: also run `test_edge_sqrt` (Hard tier) |
| `top/test_demo.py` | `PRESET` | `"edge"` | any preset: `gray`, `blur`, `edge`, `invert`, `edge_sqrt` |
| | `IMAGE` | `None` (uses `rgb_bars`) | a photo under `testbench/images/bmp/`, e.g. `"color/5.bmp"` |
| `unit/test_combine.py` | `LATENCY`, `TEST_SQRT` | `2`, `False` | `18`, `True` for the Hard-tier combine |
| `unit/test_isqrt.py` | `BITS` | `16` | `20` for the full 2²⁰ sweep (about 16× slower) |

Every test is deterministic (fixed seeds), so a failure reproduces on every run.

---

## Results and debugging a failure

**Pass or fail.** Each run writes `results_<name>.xml`. `check_results.py` then prints `N passed, M failed` with a `FAIL` line per failing test, and `make` exits non-zero if anything failed. A missing results file (e.g. the RTL didn't compile) counts as a failure.

**A full-chip mismatch report** names, in this order:
- framing errors (`tuser`/`tlast` on the wrong beat)
- how many pixels differ, the first one in raster order, expected vs actual RGB
- which lanes differ (only R and B wrong usually means a channel swap)
- whether the output is the model shifted by up to 2 pixels (a window or latency bug)
- that pixel traced through every model stage: window, colour stage, K1, K2, combine, out

Compare the trace with the waveform: the first stage where the RTL disagrees is the guilty block.

**Pictures of a failing frame** go to `testbench/top/mismatch/` as `<label>_actual.bmp`, `<label>_expected.bmp` and `<label>_diff.bmp`. In the diff, white pixels are wrong ones. A stripe usually means a row bug, an outline a border bug, solid white a shift.

**Waveforms:**

```bash
make sim_smoke WAVES=1         # writes smoke.vcd   (unit: make sim_kernel3x3 WAVES=1 -> kernel3x3.vcd)
make waves_smoke               # opens it in GTKWave
```

- GTKWave isn't installed on asicfab. Open the `.vcd` with a VS Code waveform extension instead.
- One frame is over 130,000 cycles, so a full-chip VCD gets large. Turn on waves for one test only, e.g. `make sim_presets TESTCASE=test_blur WAVES=1`.
- `WAVES=1` builds in its own directory (`sim_build_waves`), so switching waves on and off never needs a `make clean`.

**Other targets:** `make vlint_<module>` lints one RTL module with Verilator (e.g. `make vlint_reg_block`). `make clean` removes builds, results, logs, waveforms and mismatch pictures. Demo pictures in `top/out/` are kept.

---

## Adding a test

- **New full-chip check:** add an `async def test_...(dut)` with `@cocotb.test(...)` to a file in `top/`. Use `Chip` (`await chip.start()`, `await chip.check(img, regs, label)`). A new file `top/test_x.py` runs with `make sim_x`. Add it to `TESTS` in the Makefile if `regress` should run it.
- **New block:** write `unit/test_<block>.py` using `PipeHarness` (copy `test_out_stage.py`, the simplest), compare with the model's function for that block, and add the name to `UNITS`.
- Get expected values from the model (`model.process`, `model.color`, ...), not from numbers worked out by hand.
