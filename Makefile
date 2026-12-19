# DRMS - percussion kit engine for Polyend Tracker CE (.psyn)
#
#   ./dependencies.sh    fetch the pinned SDK sources and toolchain (once)
#   make                 build build/DRMS.psyn and print its section sizes
#   make sdk-reference   build the SDK's own OXIDE/CHIP engines (known-good baseline)
#   make test            native tests and the dependency-script tests
#   make check           verify DRMS.psyn against the firmware's loader and run the
#                        voice-routing spike
#   make clean

ROOT        := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
VERSION     := $(strip $(shell cat $(ROOT)/VERSION))

TRACKER_CE  := $(ROOT)/third_party/tracker-ce
SDK_DIR     := $(TRACKER_CE)/synth-plugin-sdk
MI          := $(ROOT)/third_party/mi
BUILD       := $(ROOT)/build

# The SDK is written for GNU Arm Embedded 10.3-2021.10 (the toolchain the
# firmware's CI uses). Newer GCCs (13+) reject the SDK headers under
# -ffreestanding, so the pinned 10.3 from ./dependencies.sh is the default.
PINNED_TC   := $(ROOT)/third_party/toolchain/gcc-arm-none-eabi-10.3-2021.10/bin/arm-none-eabi-
TOOLCHAIN   ?= $(PINNED_TC)
CXX_ARM     := $(TOOLCHAIN)g++
SIZE_ARM    := $(TOOLCHAIN)size

PYTHON      ?= python3
HOST_CXX    ?= clang++
VENV        := $(ROOT)/.venv
VENV_PY     := $(VENV)/bin/python

ifeq ($(wildcard $(SDK_DIR)/Makefile),)
  $(error $(SDK_DIR) is missing. Run ./dependencies.sh first)
endif

# Exactly the SDK's flags (see tools/sdk_flags.mk), so nothing drifts.
SDK_FLAGS_MAKE := $(MAKE) -s --no-print-directory -f $(ROOT)/tools/sdk_flags.mk \
                  SDK=$(SDK_DIR) TOOLCHAIN=$(TOOLCHAIN)
SDK_CXXFLAGS := $(shell $(SDK_FLAGS_MAKE) print-CXXFLAGS)
SDK_LDFLAGS  := $(shell $(SDK_FLAGS_MAKE) print-LDFLAGS)

# Plaits renders at exactly 44.1 kHz (see third_party/mi/PATCHES.md).
PLAITS_DEFS := -DPLAITS_SAMPLE_RATE=44100.0f -DPLAITS_SAMPLE_RATE_IS_EXACT

# gnu++20, not c++20: newlib only defines M_PI (used throughout Plaits) outside
# strict ANSI. The later -std wins over the SDK's.
# Dependency files: -MD for the engine, because -MMD drops headers found via
# -isystem, which is every Plaits header the engine inlines. Missing those
# once shipped a stale binary.
ENGINE_FLAGS := $(SDK_CXXFLAGS) -std=gnu++20 $(PLAITS_DEFS) -MD -MP -isystem $(MI) -I$(ROOT)/src -I$(BUILD)
MI_FLAGS     := $(SDK_CXXFLAGS) -std=gnu++20 $(PLAITS_DEFS) -MMD -MP -I$(MI) -w

ENGINE_SRCS  := $(ROOT)/src/drms.cpp
ENGINE_OBJS  := $(patsubst $(ROOT)/src/%.cpp,$(BUILD)/arm/%.o,$(ENGINE_SRCS))
MI_SRCS      := $(shell find $(MI) -name '*.cc' | sort)
MI_OBJS      := $(patsubst $(MI)/%.cc,$(BUILD)/arm/mi/%.o,$(MI_SRCS))
SDK_DEPS     := $(SDK_DIR)/include/psyn/psyn_plugin.h \
                $(SDK_DIR)/include/psyn/psyn_cpp_bridge.h \
                $(SDK_DIR)/tools/psyn.ld $(SDK_DIR)/tools/psyn_builder.py

# .psyn header fields. A fixed type id keeps saved patches and projects
# pointing at DRMS: with 0 the loader numbers plugins 100, 101, ... in
# filename order, so adding or removing a .psyn that sorts earlier would
# renumber it. 700 is the macro synth's. Never change it once patches exist.
CODE_NAME      := DRMS
DISPLAY_NAME   := DRMS
PATCH_FOLDER   := DRMS
TYPE_ID        := 701
DEFAULT_VOICES := 1
MAX_VOICES     := 1

.PHONY: all size sdk-reference test check clean

all: $(BUILD)/DRMS.psyn size

# ---------------------------------------------------------------------------
# Plugin
# ---------------------------------------------------------------------------
# Every object also depends on the headers it includes (.d files) and on this Makefile.
-include $(MI_OBJS:.o=.d) $(ENGINE_OBJS:.o=.d)

$(BUILD)/arm/mi/%.o: $(MI)/%.cc $(ROOT)/Makefile
	@mkdir -p $(dir $@)
	@test -x $(CXX_ARM) || command -v $(CXX_ARM) >/dev/null || \
	  { echo "error: $(CXX_ARM) not found. Run ./dependencies.sh or pass TOOLCHAIN=<prefix>"; exit 1; }
	$(CXX_ARM) $(MI_FLAGS) -c $< -o $@

$(BUILD)/grooves.h: tools/make_previews.py patches/kits.py patches/themes.py patches/character.py
	@mkdir -p $(BUILD)
	$(PYTHON) $< > $@.tmp && mv $@.tmp $@

$(BUILD)/arm/drms.o: $(BUILD)/grooves.h

$(BUILD)/arm/%.o: $(ROOT)/src/%.cpp $(SDK_DEPS) $(ROOT)/Makefile
	@mkdir -p $(dir $@)
	$(CXX_ARM) $(ENGINE_FLAGS) -c $< -o $@

# The engine object goes first so .text.psyn_plugin_entry sits at the image start.
# Plaits objects are compiled so the build is known good, and dropped by
# --gc-sections until something calls them.
$(BUILD)/DRMS.elf: $(ENGINE_OBJS) $(MI_OBJS) $(SDK_DIR)/tools/psyn.ld
	$(CXX_ARM) $(SDK_CXXFLAGS) $(ENGINE_OBJS) $(MI_OBJS) $(SDK_LDFLAGS) \
	  -Wl,-Map=$(BUILD)/DRMS.map -o $@

# The header fields come from variables in this file, so the Makefile and
# VERSION are prerequisites: change one and DRMS.psyn is packed again.
$(BUILD)/DRMS.psyn: $(BUILD)/DRMS.elf $(SDK_DEPS) $(ROOT)/Makefile $(ROOT)/VERSION
	$(PYTHON) $(SDK_DIR)/tools/psyn_builder.py \
		--elf $(BUILD)/DRMS.elf \
		--out $@ \
		--code-name "$(CODE_NAME)" \
		--display-name "$(DISPLAY_NAME)" \
		--patch-folder "$(PATCH_FOLDER)" \
		--type-id-wave $(TYPE_ID) \
		--type-id-play-tracker $(TYPE_ID) \
		--default-voices $(DEFAULT_VOICES) \
		--max-voices $(MAX_VOICES) \
		--output-channels 2 \
		--renders-aux 0 \
		--has-sample-slots 0 \
		--supports-idle-sleep 1 \
		--has-voice-tick-idle 0 \
		--has-randomize-patch 1

size: $(BUILD)/DRMS.elf
	$(SIZE_ARM) -A $< | grep -E "section|\.text|\.rodata|\.init_array|\.data|\.bss|Total"
	$(SIZE_ARM) $<

# The SDK's own reference engines, built with the same toolchain. Used as the
# known-good baseline by `make check`.
sdk-reference: $(BUILD)/sdk/OXIDE.psyn

$(BUILD)/sdk/OXIDE.psyn: $(SDK_DIR)/engines/oxide.cpp $(SDK_DIR)/engines/chip.cpp $(SDK_DEPS)
	$(MAKE) -C $(SDK_DIR) BUILD_DIR=$(BUILD)/sdk TOOLCHAIN=$(TOOLCHAIN)

$(BUILD)/sdk/CHIP.psyn: $(BUILD)/sdk/OXIDE.psyn

# ---------------------------------------------------------------------------
# Native tests (later units add the engine tests here)
# ---------------------------------------------------------------------------
HOST_FLAGS := -std=c++20 -O1 -g -fsanitize=address,undefined -fno-sanitize-recover=undefined \
              $(PLAITS_DEFS) -DTEST -Wall -Wextra -I$(ROOT)/src -isystem $(MI) -I$(ROOT)/host \
              -I$(BUILD) -isystem $(SDK_DIR)/include

HOST_MI_OBJS := $(patsubst $(MI)/%.cc,$(BUILD)/host/mi/%.o,$(MI_SRCS))

$(BUILD)/host/mi/%.o: $(MI)/%.cc $(ROOT)/Makefile
	@mkdir -p $(dir $@)
	$(HOST_CXX) $(HOST_FLAGS) -MD -MP -w -c $< -o $@

-include $(HOST_MI_OBJS:.o=.d)

CORE_HDRS := $(wildcard $(ROOT)/src/drms_*.h) $(ROOT)/host/test_util.h

$(BUILD)/host/%: $(ROOT)/host/%.cpp $(CORE_HDRS) $(HOST_MI_OBJS) $(ROOT)/Makefile
	@mkdir -p $(dir $@)
	$(HOST_CXX) $(HOST_FLAGS) $< $(HOST_MI_OBJS) -o $@

$(BUILD)/host/test_random: $(BUILD)/grooves.h $(SDK_DIR)/include/psyn/psyn_random.h

test: $(VENV)/.ready $(BUILD)/host/test_random $(BUILD)/host/render_sound $(BUILD)/host/test_sources $(BUILD)/host/test_original $(BUILD)/host/test_kit $(BUILD)/host/test_fx
	sh $(ROOT)/tools/test_dependencies.sh
	$(BUILD)/host/test_sources
	$(BUILD)/host/test_original
	$(BUILD)/host/test_kit
	$(BUILD)/host/test_random
	$(BUILD)/host/test_fx
	$(VENV_PY) $(ROOT)/tools/catalogue.py

# ---------------------------------------------------------------------------
# Verification against the firmware's loader
# ---------------------------------------------------------------------------
$(VENV)/.ready:
	$(PYTHON) -m venv $(VENV)
	$(VENV)/bin/pip install --quiet --disable-pip-version-check unicorn==2.1.4 numpy==2.4.2 pillow==12.1.1
	@touch $@

BASELINES := $(sort $(wildcard $(TRACKER_CE)/synth/prebuilt/*.psyn)) \
             $(BUILD)/sdk/CHIP.psyn $(BUILD)/sdk/OXIDE.psyn
FACTORY_PATCHES := $(TRACKER_CE)/sd-card/System/Synths/Patches

# Static loader checks and execution of the actual ARM binary.
$(BUILD)/emu.json: $(BUILD)/DRMS.psyn $(BUILD)/sdk/OXIDE.psyn $(VENV)/.ready \
                   $(wildcard $(ROOT)/tools/psyn_*.py $(ROOT)/tools/drms_*.py)
	$(PYTHON) $(ROOT)/tools/psyn_check.py --psyn $(BUILD)/DRMS.psyn \
	  --elf $(BUILD)/DRMS.elf --map $(BUILD)/DRMS.map --tracker-ce $(TRACKER_CE) \
	  --toolchain $(TOOLCHAIN) --reference-elf $(BUILD)/sdk/OXIDE.elf \
	  --reference-psyn $(BUILD)/sdk/OXIDE.psyn --factory-patches $(FACTORY_PATCHES) \
	  --expect-param-count 148
	$(VENV_PY) $(ROOT)/tools/psyn_emu.py $(BUILD)/DRMS.psyn --map $(BUILD)/DRMS.map \
	  $(addprefix --baseline ,$(BASELINES)) --json $(BUILD)/emu.json.tmp
	@mv $(BUILD)/emu.json.tmp $@

.PHONY: icons patches
icons: $(VENV)/.ready $(BUILD)/host/render_sound
	$(VENV_PY) $(ROOT)/tools/make_icons.py

NANOPB := $(TRACKER_CE)/util/3rdparty/nanopb
$(BUILD)/host/patch_decode: $(ROOT)/host/patch_decode.c
	@mkdir -p $(BUILD)/host
	$(CC) -std=c11 -fsanitize=address,undefined -DPB_ENABLE_MALLOC=1 \
	  -I$(NANOPB) -I$(TRACKER_CE)/synth -o $@ $< \
	  $(TRACKER_CE)/synth/source/patch/Patch.pb.c \
	  $(TRACKER_CE)/synth/source/sequencer/Sequence.pb.c \
	  $(NANOPB)/pb_decode.c $(NANOPB)/pb_common.c

patches: $(BUILD)/emu.json $(BUILD)/host/patch_decode $(BUILD)/host/render_sound
	$(VENV_PY) $(ROOT)/tools/test_kits.py
	$(VENV_PY) $(ROOT)/tools/make_patches.py

.PHONY: audition
audition: icons patches
	$(VENV_PY) $(ROOT)/tools/audition.py

check: patches
	CE=$(TRACKER_CE) sh $(ROOT)/spike/voice_routing/run.sh

.PHONY: release verify mutants
release: check
	$(VENV_PY) $(ROOT)/tools/make_release.py

verify: all test audition release

mutants: $(VENV)/.ready $(BUILD)/DRMS.psyn $(HOST_MI_OBJS)
	HOST_CXX="$(HOST_CXX)" $(VENV_PY) $(ROOT)/tools/mutants.py

clean:
	rm -rf $(BUILD)
