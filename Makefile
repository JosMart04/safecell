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
