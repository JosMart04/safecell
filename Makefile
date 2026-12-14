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
NATIVE_HEADERS := $(HEADERS) src/core/sc_pair.h src/qnx/sc_ipc.h src/qnx/sc_format.h
PROGRAMS := supervisor acq heartbeat ctl recorder statusfs probe
vpath sc_%.c $(wildcard src/qnx/*/) tests/integration

.PHONY: native prepare-h2 test-h2 dashboard web-build web-install
native: $(addprefix $(NATIVE)/sc-,$(PROGRAMS)) $(NATIVE)/sc-fusion

FUSION := src/qnx/fusion/sc_fusion_main.c src/core/sc_fusion.c

$(NATIVE)/sc-fusion: $(FUSION) src/core/sc_fusion.h Makefile
	@mkdir -p $(@D)
	$(QCC) $(NATIVE_FLAGS) $(FUSION) -lm -o $@

build/host/sc-fusion: $(FUSION) src/core/sc_fusion.h Makefile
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

web-build:
	npm --prefix web run build
	python3 tools/build/narration.py

dashboard: native web-build
	.venv/bin/python tools/qnx/native.py serve

.PHONY: test-web verify-dashboard stop-dashboard
test-web: web-build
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
dashboard-h4: native web-build $(SIM) $(NATIVE)/sc-link
	.venv/bin/python tools/qnx/controller.py --serve

test-h4-host: $(SIM) build/host/board-test
	build/host/board-test

test-h4: native test-h4-host $(NATIVE)/sc-link $(NATIVE)/sc-board-test
	python3 -u tools/qnx/controller.py

firmware:
	idf.py -C firmware/esp32 -B "$(CURDIR)/build/esp32" -D SDKCONFIG="$(CURDIR)/build/esp32/sdkconfig" build
