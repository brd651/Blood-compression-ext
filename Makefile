BLOOD ?= blood
BLOOD_CC ?= clang
BLOOD_OFFLINE ?= 1
BLOOD_JOBS ?= 2
BLOOD_TOOLCHAIN := 0.0.25
RUNTIME ?= ../blood-runtime
export BLOOD BLOOD_CC BLOOD_OFFLINE BLOOD_JOBS BLOOD_TOOLCHAIN
DEMO := compression_ext_demo

.PHONY: check test demo verify static
check:
	test "$$(uname -sm)" = "Linux x86_64"
	test "$$($(BLOOD) --version | awk 'NR == 1 {print $$2}')" = "$(BLOOD_TOOLCHAIN)"
	$(BLOOD) check
	$(BLOOD) lint

test: check
	BLOOD_THREADS=1 $(BLOOD) test --engine native
	BLOOD_THREADS=4 $(BLOOD) test --engine native --release --guard=underflow

demo: check
	mkdir -p .work
	$(BLOOD) build --release $(DEMO).main -o .work/$(DEMO)
	cd .work && timeout 90 ./$(DEMO)

verify: test demo

# Optional static build with the native Blood host.
static: check
	mkdir -p .work/static
	bash "$(RUNTIME)/host/host.sh" "$(CURDIR)/.work/static/bfhost.o"
	BRT_WORK="$(CURDIR)/.work/static" bash "$(RUNTIME)/host/build-hosted.sh" "$(CURDIR)/.work/static/$(DEMO)" $(DEMO).main
	readelf -lWd .work/static/$(DEMO) > .work/static/elf.txt
	! grep -E 'INTERP|NEEDED' .work/static/elf.txt
	cd .work/static && timeout 90 ./$(DEMO)

.PHONY: interop benchmark
interop: pipe
	BLOOD="$(BLOOD)" python3 tests/interop.py

benchmark: check
	mkdir -p .work
	$(BLOOD) build compression_bench.main --release -o .work/compression_bench
	timeout 120 .work/compression_bench

.PHONY: api package
api: check
	python3 tools/release.py

package:
	$(MAKE) api
	$(MAKE) verify
	$(MAKE) static
	python3 tools/release.py --bundle "$(RUNTIME)"

.PHONY: pipe
pipe: check
	mkdir -p .work
	$(BLOOD) build compression_pipe.main --release -o .work/compression_pipe

.PHONY: qualify
qualify:
	$(MAKE) package
	$(MAKE) interop benchmark indexed capture-bench restore-check

.PHONY: indexed staged-restore
indexed: check
	mkdir -p .work
	$(BLOOD) build indexed_recording.main --release -o .work/indexed_recording
	timeout 90 .work/indexed_recording

staged-restore: check
	mkdir -p .work
	$(BLOOD) build staged_restore.main --release -o .work/staged_restore

.PHONY: capture-bench
capture-bench: check
	mkdir -p .work
	$(BLOOD) build capture_bench.main --release -o .work/capture_bench
	timeout 180 .work/capture_bench

.PHONY: restore-check
restore-check: pipe staged-restore
	bash tests/staged_restore.sh
