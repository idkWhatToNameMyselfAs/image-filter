##############################################################################
# Image filter - full-chip cocotb tests on img_proc_top (testbench/top)
# Follows the Intro to SoCET General Makefile (Makefile in the repo root)
##############################################################################

# For students:
# Review this Makefile carefully before making any changes

##############################################################################
# Variables
##############################################################################

# Shell (we use Bash)
SHELL := /bin/bash

# Directories of source and testbench code (this file is in testbench/top/)
REPO := $(abspath $(CURDIR)/../..)
SRC  := $(REPO)/source
TB   := $(REPO)/testbench

# EDA Tools: like the template, source simulation uses Verilator
SIM_SRC_TOOL := verilator
SIM ?= $(SIM_SRC_TOOL)
TOPLEVEL_LANG = verilog

# Which test runs (testbench/top/test_<TEST>.py), and which ones `regress` runs
TEST  ?= smoke
TESTS ?= smoke presets frames

# Sources: the two packages first (compile order matters), then every other .sv
PKGS := $(SRC)/img_proc_regs_pkg.sv $(SRC)/img_proc_pkg.sv
VERILOG_SOURCES = $(PKGS) $(filter-out $(PKGS),$(wildcard $(SRC)/*.sv))
# SVA checkers (testbench/sva), attached to img_proc_top with bind
SVA := $(wildcard $(TB)/sva/*.sv)
VERILOG_SOURCES += $(SVA)

# cocotb settings (both the 1.9 and the 2.x names, so either version works)
TOPLEVEL = img_proc_top
MODULE = testbench.top.test_$(TEST)
COCOTB_TOPLEVEL = $(TOPLEVEL)
COCOTB_TEST_MODULES = $(MODULE)
COCOTB_RESULTS_FILE = results_$(TEST).xml
export PYTHONPATH := $(REPO):$(PYTHONPATH)

# Test options from the command line, e.g. make demo IMAGE=cat.png PRESET=blur.
# They reach Python as simulator plusargs (+IMAGE=cat.png), read with cocotb.plusargs,
# so no environment variables. Left empty, the constants in the test file are used.
IMAGE  ?=
PRESET ?=
PLUSARGS = $(strip $(if $(IMAGE),+IMAGE=$(IMAGE)) $(if $(PRESET),+PRESET=$(PRESET)))
COCOTB_PLUSARGS = $(PLUSARGS)

# After `make demo`, the PNGs that run wrote in out/ are opened with VIEWER:
# VS Code's `code` (works in its terminal, no X11 needed), else xdg-open.
# make demo VIEWER=eog to pick another viewer, OPEN=0 to not open anything.
OPEN   ?= 1
VIEWER ?= $(if $(shell command -v code),code,xdg-open)

# Location of build files. One build serves every test; only the Python changes.
# A WAVES=1 build gets its own directory: a design built without tracing can't
# dump waves, and cocotb doesn't rebuild just because the flags changed.
BUILD := sim_build
SIM_BUILD = $(BUILD)$(if $(filter 1,$(WAVES)),_waves)

# Simulator flags
ifeq ($(SIM),verilator)
  EXTRA_ARGS += -Wno-fatal
  EXTRA_ARGS += --assert
  # cocotb's Verilator makefile only traces with VERILATOR_TRACE=1 (writes dump.vcd)
  ifeq ($(WAVES),1)
    VERILATOR_TRACE = 1
  endif
endif
ifeq ($(SIM),icarus)
  # With WAVES=1, cocotb makes Icarus write $(SIM_BUILD)/$(TOPLEVEL).fst
  COMPILE_ARGS += -g2012
endif

##############################################################################
# Administrative Targets
##############################################################################
# Display information about Makefile targets
.PHONY: help
help:
	@echo "----------------------------------------------------------------"
	@echo "|                Full-chip Test Makefile Targets               |"
	@echo "----------------------------------------------------------------"
	@echo "Administrative targets:"
	@echo "  help          - Displays info about the Makefile targets"
	@echo "  check_env     - Check environment - simulator and cocotb must"
	@echo "                  be available"
	@echo "  clean         - Remove all temporary files from simulation"
	@echo "                  and compilation"
	@echo
	@echo "Compilation & Simulation targets:"
	@echo "  sim_%         - Compiles and runs testbench/top/test_%.py on"
	@echo "                  img_proc_top (smoke, presets, frames, demo)"
	@echo "  test          - Same, for the test named by TEST= (default smoke)"
	@echo "  regress       - Runs every test in TESTS ($(TESTS)),"
	@echo "                  stops at the first failure"
	@echo "  demo          - One picture through the chip, BMPs + PNG in out/,"
	@echo "                  then opens the PNGs"
	@echo "                  [IMAGE=cat.png] [PRESET=blur|all] [OPEN=0] [VIEWER=eog]"
	@echo "  images        - Every picture in images/bmp vs the model"
	@echo "                  [PRESET=edge|gray|blur|invert|all]"
	@echo
	@echo "Miscellaneous targets:"
	@echo "  vlint_%       - Lints design of top level name %"
	@echo "  waves_%       - Opens waveforms dump of test % after a"
	@echo "                  WAVES=1 simulation using GTKWave"
	@echo
	@echo "Variables:"
	@echo "  WAVES=1       - Also dump waveforms, e.g. make sim_smoke WAVES=1"
	@echo "  SIM=icarus    - Use Icarus instead of Verilator"
	@echo "  IMAGE=, PRESET= - Options for demo and images (see above)"
	@echo "----------------------------------------------------------------"

# Check environment (simulator and cocotb must be available)
.PHONY: check_env
check_env:
	@if ! command -v $(SIM_SRC_TOOL) >/dev/null; then \
		echo -e "\nERROR: $(SIM_SRC_TOOL) not found! Have you run \"module load $(SIM_SRC_TOOL)\"?\n" >&2; exit 1; \
	elif ! command -v cocotb-config >/dev/null; then \
		echo -e "\nERROR: cocotb not found! Have you activated the venv?\n" >&2; exit 1; \
	fi
	@echo "$$($(SIM_SRC_TOOL) --version)"
	@echo "cocotb $$(cocotb-config --version)"
	@for f in $(PKGS); do [ -e $$f ] || echo "WARNING: $$f does not exist yet"; done
	@echo -e "\nEnvironment checked!\n"

# Simple Cleaning (removes all temporary files; demo pictures in out/ are kept)
# Double colon: cocotb's makefiles add their own clean steps to the same target.
clean::
	@rm -rf $(BUILD) $(BUILD)_waves
	@rm -rf mismatch
	@rm -f results_*.xml
	@rm -f *.log
	@rm -f *.vcd *.fst
	@echo -e "\nRemoved temporary files, build files, and log files.\n"

##############################################################################
# Compilation & Simulation Targets
##############################################################################
# Run one test: simulate, keep the waveform as <test>.vcd, then fail if any test failed
.PHONY: test
test:
	@rm -f $(COCOTB_RESULTS_FILE) dump.vcd
	@$(MAKE) --no-print-directory sim; status=$$?; \
	if [ -e dump.vcd ]; then mv dump.vcd $(TEST).vcd; echo "Waveform: $(TEST).vcd (make waves_$(TEST))"; \
	elif [ -e $(SIM_BUILD)/$(TOPLEVEL).fst ]; then mv $(SIM_BUILD)/$(TOPLEVEL).fst $(TEST).fst; echo "Waveform: $(TEST).fst (make waves_$(TEST))"; fi; \
	[ $$status -eq 0 ] && python3 $(TB)/check_results.py $(COCOTB_RESULTS_FILE)

# make sim_smoke  ==  make test TEST=smoke
sim_%:
	@$(MAKE) --no-print-directory TEST=$* test

# Every test in TESTS.
# Named `regress`, not `all`: cocotb's Makefile.sim already defines `all: sim`,
# which would add an extra run of the default test.
.PHONY: regress
regress:
	@set -e; for t in $(TESTS); do $(MAKE) --no-print-directory TEST=$$t test; done

# One picture through the chip, saved as input/rtl/model/diff BMPs and an rtl PNG
# in out/, then the new PNGs are opened (even if the test failed, to see why).
#   make demo                              rgb_bars, PRESET from test_demo.py
#   make demo IMAGE=cat.png PRESET=blur    your picture (top/in/ or images/bmp/)
#   make demo IMAGE=cat.png PRESET=all     every Core preset on your picture
.PHONY: demo
demo:
	@mkdir -p out && touch out/.demo_start
	@$(MAKE) --no-print-directory TEST=demo test; status=$$?; \
	pngs=$$(find out -maxdepth 1 -name '*.png' -newer out/.demo_start | sort); \
	if [ "$(OPEN)" = 1 ] && [ -n "$$pngs" ]; then \
		for p in $$pngs; do echo "Opening $$p"; $(VIEWER) $$p; done; \
	fi; \
	exit $$status

# Every picture in testbench/images/bmp through the chip, compared with the model.
#   make images                 PRESET from test_images.py (edge)
#   make images PRESET=all      every Core preset (4x longer)
.PHONY: images
images:
	@$(MAKE) --no-print-directory TEST=images test

##############################################################################
# Miscellaneous Targets
##############################################################################
# Lint Design Only
vlint_%:
	$(SIM_SRC_TOOL) --lint-only -Wall -y $(SRC) $(wildcard $(PKGS)) $(SRC)/$*.sv --top-module $*
	@echo -e "\nNo linting errors found!\n"

# Open Waveforms in GTKWave for debugging
waves_%:
	@if [ -e $*.vcd ]; then \
		gtkwave $*.vcd; \
	elif [ -e $*.fst ]; then \
		gtkwave $*.fst; \
	else \
		echo "ERROR: Test $* has not been simulated with WAVES=1 yet!" >&2; \
		exit 1; \
	fi

##############################################################################
# cocotb
##############################################################################
# cocotb's makefiles provide the `sim` target used above. They are left out for
# the administrative targets, so those still work when the simulator can't run
# (cocotb stops while reading the Makefile if Verilator is too old) and so
# cocotb's own `make help` doesn't replace ours.
NO_COCOTB := help check_env clean vlint_% waves_%
ifneq ($(filter-out $(NO_COCOTB),$(or $(MAKECMDGOALS),help)),)
include $(shell cocotb-config --makefiles)/Makefile.sim
endif

.DEFAULT_GOAL := help
