##############################################################################
# Image filter - cocotb unit tests, one RTL block at a time (testbench/unit)
# Follows the Intro to SoCET General Makefile (Makefile in the repo root)
##############################################################################

# For students:
# Review this Makefile carefully before making any changes

##############################################################################
# Variables
##############################################################################

# Shell (we use Bash)
SHELL := /bin/bash

# Directories of source and testbench code (this file is in testbench/unit/)
REPO := $(abspath $(CURDIR)/../..)
SRC  := $(REPO)/source
TB   := $(REPO)/testbench

# EDA Tools: like the template, source simulation uses Verilator
SIM_SRC_TOOL := verilator
SIM ?= $(SIM_SRC_TOOL)
TOPLEVEL_LANG = verilog

# Which block is tested (source/<DUT>.sv with testbench/unit/test_<DUT>.py),
# and which ones `regress` runs. Add a name when its RTL is ready (isqrt is Hard tier).
DUT   ?= color_stage
UNITS ?= color_stage out_stage kernel3x3 combine reg_block

# Sources: packages first (compile order matters), then submodules, then the block itself
PKGS := $(SRC)/img_proc_regs_pkg.sv $(SRC)/img_proc_pkg.sv
DEPS_combine := $(wildcard $(SRC)/isqrt.sv)
DEPS_line_window := $(SRC)/line_delay.sv $(SRC)/window_columns.sv
VERILOG_SOURCES = $(PKGS) $(DEPS_$(DUT)) $(SRC)/$(DUT).sv

# cocotb settings (both the 1.9 and the 2.x names, so either version works)
TOPLEVEL = $(DUT)
MODULE = testbench.unit.test_$(DUT)
COCOTB_TOPLEVEL = $(TOPLEVEL)
COCOTB_TEST_MODULES = $(MODULE)
COCOTB_RESULTS_FILE = results_$(DUT).xml
export PYTHONPATH := $(REPO):$(PYTHONPATH)

# Location of build files, one directory per block.
# A WAVES=1 build gets its own directory: a design built without tracing can't
# dump waves, and cocotb doesn't rebuild just because the flags changed.
BUILD := sim_build
SIM_BUILD = $(BUILD)/$(DUT)$(if $(filter 1,$(WAVES)),_waves)

# Simulator flags
ifeq ($(SIM),verilator)
  EXTRA_ARGS += -Wno-fatal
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
	@echo "|                  Unit Test Makefile Targets                  |"
	@echo "----------------------------------------------------------------"
	@echo "Administrative targets:"
	@echo "  help          - Displays info about the Makefile targets"
	@echo "  check_env     - Check environment - simulator and cocotb must"
	@echo "                  be available"
	@echo "  clean         - Remove all temporary files from simulation"
	@echo "                  and compilation"
	@echo
	@echo "Compilation & Simulation targets:"
	@echo "  sim_%         - Compiles source/%.sv and runs"
	@echo "                  testbench/unit/test_%.py on it"
	@echo "  test          - Same, for the block named by DUT= (default"
	@echo "                  color_stage)"
	@echo "  regress       - Tests every block in UNITS ($(UNITS)),"
	@echo "                  stops at the first failure"
	@echo
	@echo "Miscellaneous targets:"
	@echo "  vlint_%       - Lints design of top level name %"
	@echo "  waves_%       - Opens waveforms dump of block % after a"
	@echo "                  WAVES=1 simulation using GTKWave"
	@echo
	@echo "Variables:"
	@echo "  WAVES=1       - Also dump waveforms, e.g. make sim_kernel3x3 WAVES=1"
	@echo "  SIM=icarus    - Use Icarus instead of Verilator"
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

# Simple Cleaning (removes all temporary files)
# Double colon: cocotb's makefiles add their own clean steps to the same target.
clean::
	@rm -rf $(BUILD)
	@rm -f results_*.xml
	@rm -f *.log
	@rm -f *.vcd *.fst
	@echo -e "\nRemoved temporary files, build files, and log files.\n"

##############################################################################
# Compilation & Simulation Targets
##############################################################################
# Test one block: simulate, keep the waveform as <dut>.vcd, then fail if any test failed
.PHONY: test
test:
	@rm -f $(COCOTB_RESULTS_FILE) dump.vcd
	@$(MAKE) --no-print-directory sim; status=$$?; \
	if [ -e dump.vcd ]; then mv dump.vcd $(DUT).vcd; echo "Waveform: $(DUT).vcd (make waves_$(DUT))"; \
	elif [ -e $(SIM_BUILD)/$(TOPLEVEL).fst ]; then mv $(SIM_BUILD)/$(TOPLEVEL).fst $(DUT).fst; echo "Waveform: $(DUT).fst (make waves_$(DUT))"; fi; \
	[ $$status -eq 0 ] && python3 $(TB)/check_results.py $(COCOTB_RESULTS_FILE)

# make sim_color_stage  ==  make test DUT=color_stage
sim_%:
	@$(MAKE) --no-print-directory DUT=$* test

# Every block in UNITS.
# Named `regress`, not `all`: cocotb's Makefile.sim already defines `all: sim`,
# which would add an extra run of the default test.
.PHONY: regress
regress:
	@set -e; for u in $(UNITS); do $(MAKE) --no-print-directory DUT=$$u test; done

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
		echo "ERROR: Block $* has not been simulated with WAVES=1 yet!" >&2; \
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
