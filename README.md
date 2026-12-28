# Blood compression 1.0.0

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
skippable frames. Larger blocks and dictionary IDs are unsupported. The output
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

```sh
.work/compression_pipe --encode < recording.pcap > recording.lz4
.work/compression_pipe --decode < recording.lz4 > restored.tmp
cmp recording.pcap restored.tmp
```

## Release checks

Run `make qualify` to build and check the 1.0.0 artifacts. See the
[compatibility and validation notes](docs/validation.md) for migration,
optional test dependencies and known limits. The
[core API snapshot](docs/api-1.0.txt) records the package grants and declarations.
