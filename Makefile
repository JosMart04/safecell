SHELL := /bin/bash
.DEFAULT_GOAL := test-host
.DELETE_ON_ERROR:

HOST_CC ?= gcc
QCC ?= qcc
WARN := -std=c99 -Wall -Wextra -Werror -O2 -Isrc/core
CORE := src/core/sc_core.c
REPLAY := src/replay/sc_replay.c $(CORE)
HEADERS := src/core/sc_core.h
ORACLE := tests/fixtures/acceptance.csv
CHECK := python3 tests/compare.py $(ORACLE)
HOST := build/host/sc-replay
QNX := build/qnx/sc-replay
INPUTS := build/inputs.csv

.PHONY: check-env build-host build-qnx test-host demo-host demo-qnx verify-replay prepare
check-env:
	@for tool in $(HOST_CC) $(QCC) python3 qemu-system-x86_64 ssh ssh-keygen scp sha256sum cmp awk; do \
		command -v "$$tool" >/dev/null || { echo "Missing $$tool. See README.md" >&2; exit 1; }; \
	done
	@python3 tools/qnx/guest.py --check

build-host: $(HOST)
build-qnx: $(QNX)

$(HOST): $(REPLAY) $(HEADERS) Makefile
	@mkdir -p $(@D)
	$(HOST_CC) $(WARN) $(REPLAY) -o $@

$(QNX): $(REPLAY) $(HEADERS) Makefile
	@mkdir -p $(@D)
	$(QCC) -Vgcc_ntox86_64 $(WARN) $(REPLAY) -o $@

build/host/core-test: tests/core_test.c $(CORE) $(HEADERS) Makefile
	@mkdir -p $(@D)
	$(HOST_CC) $(WARN) tests/core_test.c $(CORE) -o $@

prepare:
	@mkdir -p build
	@$(CHECK) --inputs-only > $(INPUTS).tmp && mv $(INPUTS).tmp $(INPUTS)

demo-host: prepare $(HOST)
	@$(HOST) $(INPUTS) > build/host.csv.tmp
	@$(CHECK) build/host.csv.tmp
	@mv build/host.csv.tmp build/host.csv

test-host: demo-host build/host/core-test
	@build/host/core-test
	@python3 tests/test_replay.py

demo-qnx: check-env test-host build-qnx
	@bash tools/qnx/run-replay.sh
	@bash tools/verification/verify-replay.sh

verify-replay:
	@bash tools/verification/verify-replay.sh

NATIVE := build/h2/bin
NATIVE_FLAGS := -Vgcc_ntox86_64 -std=gnu11 -Wall -Wextra -Werror -O2 -Isrc/core -Isrc/qnx
NATIVE_HEADERS := $(HEADERS) src/core/sc_pair.h src/core/sc_fusion.h src/qnx/sc_ipc.h src/qnx/sc_format.h
PROGRAMS := supervisor acq heartbeat ctl recorder statusfs probe
vpath sc_%.c $(wildcard src/qnx/*/) tests/integration

.PHONY: native prepare-h2 test-h2 dashboard web-build web-install
native: $(addprefix $(NATIVE)/sc-,$(PROGRAMS)) $(NATIVE)/sc-fusion

FUSION := src/qnx/fusion/sc_fusion_main.c src/core/sc_fusion.c src/core/sc_prediction.c src/core/sc_context.c src/core/sc_motion.c $(CORE)

$(NATIVE)/sc-fusion: $(FUSION) src/core/sc_motion.h src/core/sc_prediction.h src/core/sc_context.h $(NATIVE_HEADERS) Makefile
	@mkdir -p $(@D)
	$(QCC) $(NATIVE_FLAGS) $(FUSION) -lm -o $@

build/host/sc-fusion: $(FUSION) src/core/sc_pair.h $(HEADERS) src/core/sc_motion.h src/core/sc_prediction.h src/core/sc_context.h src/core/sc_fusion.h Makefile
	@mkdir -p $(@D)
	$(HOST_CC) $(WARN) $(FUSION) -lm -o $@

.PHONY: vision-install test-h3-host test-h3 verify-workcell
vision-install: web-install
	.venv/bin/python host/vision/assets.py
	python3 tools/build/narration.py --install

test-h3-host: build/host/sc-fusion
	.venv/bin/python -m tests.vision.run

test-h3: native build/host/sc-fusion
	.venv/bin/python tools/qnx/native.py fusion

verify-workcell:
	.venv/bin/python -m tests.vision.dashboard

$(NATIVE)/sc-%: sc_%.c $(CORE) $(NATIVE_HEADERS) Makefile
	@mkdir -p $(@D)
	$(QCC) $(NATIVE_FLAGS) $< $(CORE) $(if $(filter supervisor,$*),-lsecpol) -o $@

build/host/replicate: tests/integration/replicate.c $(CORE) $(HEADERS) src/core/sc_pair.h Makefile
	@mkdir -p $(@D)
	$(HOST_CC) $(WARN) $< $(CORE) -o $@

prepare-h2: native build/host/replicate
	python3 tools/qnx/native.py prepare

test-h2: native build/host/replicate
	python3 tools/qnx/native.py test

web-install:
	python3 -m venv .venv
	.venv/bin/pip install -r host/api/requirements.txt
	npm --prefix web ci --ignore-scripts

web-build: build/host/sc-fusion
	npm --prefix web run build
	python3 -m host.vision.rehearsal > web/dist/lesson-host.json
	python3 tools/build/narration.py
	python3 tools/build/voiceover.py

dashboard: native web-build
	.venv/bin/python tools/qnx/native.py serve

.PHONY: test-web verify-dashboard stop-dashboard
test-web: web-build build/host/sc-fusion
	.venv/bin/python -m unittest discover -s tests/integration -p 'test_*.py'
	web/node_modules/.bin/tsc web/src/assistance.ts --target es2022 --module commonjs --resolveJsonModule --esModuleInterop --skipLibCheck --outDir build/h3/search
	node --test web/tests/guide.cjs

verify-dashboard:
	.venv/bin/python tests/integration/dashboard.py

stop-dashboard:
	python3 tools/qnx/native.py stop

BOARD := firmware/common/board.c firmware/common/wire.c
BOARD_H := firmware/common/board.h
SIM := build/h4/sc-simulator

.PHONY: prepare-h4 test-h4-host test-h4 firmware
$(NATIVE)/sc-link: src/qnx/link/sc_link.c firmware/common/wire.c $(BOARD_H) $(NATIVE_HEADERS) Makefile
	@mkdir -p $(@D)
	$(QCC) $(NATIVE_FLAGS) -Ifirmware/common $< firmware/common/wire.c -o $@

$(SIM): firmware/simulator/simulator.c $(BOARD) $(BOARD_H) Makefile
	@mkdir -p $(@D)
	$(HOST_CC) $(WARN) -D_POSIX_C_SOURCE=200809L -Ifirmware/common $< $(BOARD) -o $@

build/host/board-test: tests/controller/board_test.c $(BOARD) $(BOARD_H) Makefile
	@mkdir -p $(@D)
	$(HOST_CC) $(WARN) -Ifirmware/common $< $(BOARD) -o $@

$(NATIVE)/sc-board-test: tests/controller/board_test.c $(BOARD) $(BOARD_H) Makefile
	@mkdir -p $(@D)
	$(QCC) $(NATIVE_FLAGS) -Ifirmware/common $< $(BOARD) -o $@

prepare-h4:
	python3 tools/qnx/controller.py --prepare

.PHONY: dashboard-h4
.PHONY: dashboard-supervised verify-supervised verify-dual
ifneq ($(wildcard local/phone-device.sha256),)
dashboard-supervised: export SC_DASHBOARD_PORT ?= 8098
endif
dashboard-supervised: native web-build $(SIM) $(NATIVE)/sc-link
	.venv/bin/python tools/qnx/controller.py --serve --supervised

verify-supervised:
	.venv/bin/python -m tests.controller.supervised

verify-dual:
	.venv/bin/python -m tests.controller.dual

dashboard-h4: native web-build $(SIM) $(NATIVE)/sc-link
	.venv/bin/python tools/qnx/controller.py --serve

test-h4-host: $(SIM) build/host/board-test test-serial
	build/host/board-test

test-h4: native test-h4-host $(NATIVE)/sc-link $(NATIVE)/sc-board-test
	python3 -u tools/qnx/controller.py

firmware:
	idf.py -C firmware/esp32 -B "$(CURDIR)/build/esp32" -D SDKCONFIG="$(CURDIR)/build/esp32/sdkconfig" build

# Physical ESP32 bench. Serial checks run without hardware against a pseudo-terminal.
.PHONY: test-serial dashboard-esp32 esp32-preflight firmware-led
build/host/libscwire.so: firmware/common/wire.c $(BOARD_H) Makefile
	@mkdir -p $(@D)
	$(HOST_CC) $(WARN) -fPIC -shared -Ifirmware/common $< -o $@

test-serial: $(SIM) build/host/libscwire.so
	python3 -m unittest -v tests.controller.test_serial

esp32-preflight:
	python3 tools/esp32/preflight.py --port "$(or $(SC_BOARD),/dev/ttyUSB0)" --save build/esp32/preflight.json

dashboard-esp32: native web-build $(SIM) $(NATIVE)/sc-link
	@test -n "$(SC_BOARD)" || { echo "Set SC_BOARD, for example SC_BOARD=/dev/ttyUSB0" >&2; exit 2; }
	.venv/bin/python tools/qnx/controller.py --serve --board "$(SC_BOARD)" $(if $(SC_MANUAL),--manual)

# LED-only profile. Both timings must come from the bench procedure in docs/esp32-bench.md.
firmware-led:
	@test "$(SC_REPLY_MS)" -gt 0 2>/dev/null && test "$(SC_LEASE_MS)" -gt "$(SC_REPLY_MS)" && \
		test "$(SC_LEASE_MS)" -le 1000 || { echo "Set 0 < SC_REPLY_MS < SC_LEASE_MS <= 1000" >&2; exit 2; }
	@mkdir -p build/esp32-led
	@rm -f build/esp32-led/sdkconfig
	printf 'CONFIG_SC_LED_BENCH=y\nCONFIG_SC_MAX_REPLY_MS=%s\nCONFIG_SC_LEASE_MS=%s\n' \
		"$(SC_REPLY_MS)" "$(SC_LEASE_MS)" > build/esp32-led/led.defaults
	@test "$(SC_ALARM)" != 1 || printf 'CONFIG_SC_ALARM_BENCH=y\n' >> build/esp32-led/led.defaults
	idf.py $(LED_IDF) build

LED_IDF = -C firmware/esp32 -B "$(CURDIR)/build/esp32-led" -D SDKCONFIG="$(CURDIR)/build/esp32-led/sdkconfig" \
	-D SDKCONFIG_DEFAULTS="$(CURDIR)/firmware/esp32/sdkconfig.defaults;$(CURDIR)/build/esp32-led/led.defaults"
STD_IDF = -C firmware/esp32 -B "$(CURDIR)/build/esp32" -D SDKCONFIG="$(CURDIR)/build/esp32/sdkconfig"

# Writes the board's flash. A deliberate human step with the board on the bench, never in tests.
.PHONY: flash-esp32
flash-esp32:
	@test -n "$(SC_BOARD)" || { echo "Set SC_BOARD, for example SC_BOARD=/dev/ttyUSB0" >&2; exit 2; }
	@case "$(SC_PROFILE)" in led) test -s build/esp32-led/sdkconfig;; standard) test -s build/esp32/sdkconfig;; \
		*) echo "Set SC_PROFILE=standard or SC_PROFILE=led after building it" >&2; exit 2;; esac
	idf.py $(if $(filter led,$(SC_PROFILE)),$(LED_IDF),$(STD_IDF)) -p "$(SC_BOARD)" flash

# Dry run of docs/esp32-bench.md through QNX with a pseudo-terminal board. Needs the H4 image, no hardware.
.PHONY: rehearse-esp32
rehearse-esp32: native web-build $(SIM) $(NATIVE)/sc-link
	.venv/bin/python -m tests.controller.rehearsal

.PHONY: test-media-browser
test-media-browser:
	mkdir -p build/media-check
	web/node_modules/.bin/esbuild web/tests/incident.tsx --resolve-extensions=.ts,.tsx,.js,.json --bundle --jsx=automatic --outfile=build/media-check/test.js
	cp web/tests/incident.html build/media-check/index.html
	web/node_modules/.bin/esbuild web/tests/overlay.tsx --resolve-extensions=.ts,.tsx,.js,.json --bundle --jsx=automatic --outfile=build/media-check/overlay.js
	cp web/tests/overlay.html build/media-check/overlay.html
	python3 -m http.server 8196 --bind 127.0.0.1 --directory build/media-check
