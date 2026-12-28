# Blood compression 1.3.0

Handle empty raw blocks with checksums. Distinguish single-frame indexed
reads from concatenated streams. Inspect LZ4 headers and select bounded
scratch for larger blocks and explicit dictionaries. Add BRI2 page
directories, positional reads and publication through a BRM1 manifest.

Keep existing one-frame BRI1 entries. Reindex grouped entries before
strict seeks. Existing streaming budgets still apply. Larger blocks and
dictionaries require explicit opt-in. The Linux recording adapter
borrows a descriptor and requires FFI permission.

[Release changes](CHANGELOG.md) · [Verification and rollback](docs/release.md) · [Reporting issues](SECURITY.md)

Native Blood LZ4 block and frame compression on Linux x86-64. The production
package has no external native dependencies. The release compiler is Blood
0.0.25 with its matching standard library.

## Streaming

Import `blood_compression` from [packages/compression](packages/compression/).
Create an `Encoder` with `Encoder.new()` or a `Decoder` with
`Decoder.new(max_total_output_bytes)`. Call `step(input, mut output, finish)`
repeatedly. Advance the input by `Progress.consumed` and retain the first
`Progress.produced` output bytes. Input status requests more input, Output
requests space, and Done indicates completion. Provide all remaining input
with finish set to true at the end. Keep passing finish while draining.
A zero-sized output can require another call with available space.

The encoder uses independent 64 KiB blocks with a content checksum.
The decoder accepts independent and linked blocks up to 64 KiB, optional
block and content checksums, optional content size, concatenated frames and
skippable frames. For larger blocks and dictionary IDs use `decode_profile_frame`. The output
budget covers every frame in the stream. Discard output from a frame if its
checksum fails. Errors distinguish incomplete input, output space, unsupported
features, checksum failure, malformed data, limits and use after completion.
State owns fixed-size working arrays. Allocate one state per stream and avoid
copying it unnecessarily.

`frame_bound` estimates the maximum encoder output for a complete input.
`stream_scratch` reports encoder scratch capacity. The one-shot
`decode_frame` accepts a stream and a total output limit. The earlier
`lz4_compress`, `lz4_decompress`, `lz4_bound`, `frame_compress` and
`frame_decompress` functions remain available. Their optional results
can leave partial output on failure. CRC-32 and XXH32 detect corruption and
provide no authentication.

## Build and verification

Use Blood 0.0.25, Clang 21, GNU Make and coreutils.

```sh
make verify
make benchmark
make interop
```

`make verify` runs native tests at one and four scheduler threads, including
an optimized underflow-guarded build. `make benchmark` processes a repeated
4 MiB logical input with fixed working buffers and reports elapsed time and
wire size. Results depend on the host and input distribution.
`make interop` builds a disposable consumer and exchanges frames with
system liblz4 through Python ctypes in both directions. It requires Python
and liblz4 for testing only. Set `BLOOD` and `BLOOD_CC` if needed.

For a static demo, set `RUNTIME` to a local blood-runtime checkout and run
`make static` with GNU binutils installed. The target verifies the absence
of dynamic loader and shared-library dependencies.

The streaming profile follows the [LZ4 frame specification](https://github.com/lz4/lz4/blob/dev/doc/lz4_Frame_format.md).
Additional malformed-input and boundary cases are in the native tests.

## Streaming files

Build the blocking file and pipe example with `make pipe`. The decoder
limits the total decoded output to 1 GiB. Keep partial output in a temporary
file and publish it only after a successful exit.

## Bounded decoding and recording restore

`Decoder.with_limits(DecodeLimits { max_output_bytes, max_input_bytes,
max_frames, max_work_units })` adds explicit stream-wide policy bounds.
Each frame and each data block consumes one work unit. Skippable payload
bytes count against input. Existing `Decoder.new(limit)` callers retain their
original output-only policy. Discard the decoder and its provisional output
after any error. `decode_frame` distinguishes caller output capacity from
the configured output limit.

`make indexed` builds and runs the independent-frame seek example. Its
bounded index binds offsets to a caller-supplied recording identity. The
example keeps the index in memory. Persisted indexes need a trusted identity,
version, validation and atomic publication owned by the recording application.
`make staged-restore` builds the Linux restore example. In an exclusively
controlled directory it reads `recording.lz4`, creates `restore.tmp`
exclusively, verifies all frames, syncs and renames to `restored.pcap`,
then syncs the directory. Exit 9 means publication occurred with uncertain
directory durability. Preserve the previous authoritative recording and
verify the outcome before retrying. Use a disposable directory for examples.

Frame checksums detect accidental corruption and do not authenticate data.
Capture timestamps, ordering and packet bytes are preserved by byte-identical
round trips. Rewind owns its capture format, retention and rollback policy.

## Recording index adapter

Import [blood_recording_index](adapters/index/) from a local path when
random access is needed. `Index.new(identity)` and `append` build a bounded
index of up to 16 independent frames. `Index.encode` writes the versioned
sidecar into caller storage. `Index.decode(bytes, identity, recording_length)`
validates length, CRC, count, arithmetic and generation identity.
`seek_segment` decodes a full indexed frame into staging storage. Discard
staging on error. The caller supplies a recording identity that changes
whenever recording content changes. CRC-32 provides corruption detection.

Publish the recording and its generation-bound sidecar using the
application's durable staging protocol. Write the sidecar to a new temporary
file, sync it, rename within the same trusted directory and sync the directory.
Reject mismatched generations and incomplete sidecars on recovery. Keep the
previous generation available until publication is confirmed. The example
tests exercise every truncated sidecar prefix and a corrupted checksum.

`make capture-bench` runs a synthetic PCAP-shaped streaming workload beyond
the codec scratch size. It reports logical and wire bytes, elapsed time,
process peak RSS and explicit heap allocations in the loop. The latter
counts source-level allocations only. Use an allocator profiler for compiler
and runtime allocations and repeat with approved representative recordings
before deployment.

## Strict frames and profiles

`Decoder.single_frame(limits)` stops at the first data-frame boundary and
reports its exact consumed byte count. Skippable frames are rejected in this
mode. The ordinary decoder continues to accept concatenated and skippable
frames. `reset(limits)` clears counters and history and preserves the mode.
Empty raw blocks are valid and still consume a work unit and any block checksum.

`inspect_frame` validates the bounded header and returns the version, block
size class, linkage, checksum flags, optional size and dictionary ID. The
default streaming decoder accepts size code 4 without dictionaries.
`decode_profile_frame` opts into codes 4 through 7 using caller-provided
scratch sized by `profile_scratch`. A dictionary-bearing frame requires
the matching explicit ID and dictionary bytes. Limit and discard output
on any error, including a final checksum mismatch. The legacy convenience
decoder retains its independent, dictionary-free profile.

## Positional reads and publication

The pure [index](adapters/index/) supports BRI1 and BRI2 page directories.
BRI2 holds up to 16 BRI1 pages of up to 16 frames each. Validate the directory
and selected page against the recording generation and lengths before seeking.
Strict seeks require exactly one complete frame per entry. Rebuild older
grouped indexes from the recording before using strict seeks.

The optional [Linux I/O adapter](adapters/recording/) borrows a descriptor
and reads only the selected extent with explicit compressed and decoded
limits. The caller verifies that the descriptor belongs to the expected
generation. Scratch and staging are provisional until the call succeeds.

The staged restore example includes `publish_pair` and a `--pair-check`
exercise. Create a uniquely named immutable recording in a trusted directory.
Serialize publishers and prohibit other writers from changing generation files.
The helper verifies indexed frames, syncs the recording and sidecar, then
switches one synced generation manifest and syncs the directory. The
manifest stores the exact validated basenames and binds the index checksum,
identity and recording length. `Generation.decode` and `open_index`
validate the manifest and sidecar before reading. The example requires
content checksums on every published frame. Retain older
generations until readers release them. Exit 9 signals an uncertain directory
sync after publication. Orphaned files from interrupted publication may
require cleanup after checking the active manifest.

```sh
.work/compression_pipe --encode < recording.pcap > recording.lz4
.work/compression_pipe --decode < recording.lz4 > restored.tmp
cmp recording.pcap restored.tmp
```

## Release checks

Run `make qualify` to build and check the 1.3.0 artifacts. See the
[compatibility and validation notes](docs/validation.md) for migration,
optional test dependencies and known limits. The
[API snapshot](docs/api-1.3.txt) records the package grants and declarations.
