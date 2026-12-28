# Blood-compression compatibility and validation

## 1.3.0

Run `make interop` with liblz4 for independent and linked frame profiles,
all four block size codes, explicit dictionaries and checksums. Native
tests cover empty blocks, split streams, exact extents, reuse and pages
beyond entry 16. `make restore-check` exercises publication, interruption
and preservation of a previous generation in disposable directories.

See the [1.3 API snapshot](api-1.3.txt), [migration notes](../CHANGELOG.md)
and [release checks](release.md).

## 1.2.0

Use `Decoder.with_limits` to bound input, output, frame count and work.
The index adapter checks generation and length. The staged restore exercise
rejects damaged recordings before publishing. For additional local checks,
run `make pipe staged-restore`, then `python3 tests/saved.py example.pcap recording.brw`.
It round-trips the original input, scales classic PCAP beyond scratch space,
and verifies that checksum failure preserves the previous file.

See [release checks](release.md) and the [1.2 API snapshot](api-1.2.txt).

## Historical 1.0.0 baseline

The original raw block and independent frame helpers remain available.
Migrate to `Encoder` and `Decoder` for a bounded stream. Preserve unconsumed
input, drain output and discard a frame's results on any final checksum
failure. Dictionary identifiers and blocks larger than 64 KiB are outside
this profile. The encoder emits independent blocks. The decoder also handles
linked, concatenated and skippable frames.

The independent check compiles a separate consumer and uses liblz4 in
both directions. The binary pipe check includes seven inputs from zero
through 1,048,577 bytes, including incompressible data around the 64 KiB
boundary and repeated cross-block data. It also rejects a truncated frame.
Native tests cover bytewise fragmentation, every prefix of a short frame,
checksum failure, bounded output and linked history reset.

### Historical sample measurement

On a Ryzen 9 5900X under WSL2, one optimized encode and decode of 4 MiB
of repeated bytes in 64 KiB chunks took 25.49 ms. The frame used 17,359
bytes, about 0.414% of this highly compressible input. Round-trip throughput
was about 157 MiB/s. GNU time recorded 2,484 KiB peak process RSS. Working
arrays have fixed capacities. Allocator calls were not instrumented.
Changing data distribution or host load changes these results.

### Historical release checks

Linux x86-64, Blood 0.0.25 and its bundled standard library, Clang 21,
GNU Make, binutils, coreutils and Python 3 were used. Set `BLOOD` and
`BLOOD_CC` to absolute paths if required. For static linking and optional
runtime integration set `RUNTIME` to Blood-runtime 1.15.0. By default it
is the adjacent `../blood-runtime` directory.

* `make verify` passed all 12 core tests at one scheduler thread
  and all 12 again at four threads with release optimization and underflow
  guards. The ordinary release demo ran successfully.
* `make api` checks the [core package snapshot](api-1.0.txt) with 20
  declarations and the package capability manifest. It excludes optional adapters.
* `make static` ran the demo with the native Blood host. ELF inspection
  found no dynamic interpreter or shared-library dependencies.
* Run `make interop benchmark`. The optional peer requires Python ctypes and system liblz4. The Blood codec has no such dependency.
* `make qualify` runs these checks and builds source and Linux x86-64
  archives with SHA-256 checksums in `.work/dist`. To verify an extracted
  archive, run `sha256sum -c SHA256SUMS` inside its root.

Python is used for test peers and release tooling only. Applications use
the Blood package directly. Use the [example manifest](../examples/compression/package.blood)
as the starting point for a path dependency.
