# Blood compression

Native Blood raw LZ4 block compression and decompression with caller-owned
buffers, plus IEEE CRC-32. No external dependencies or FFI are required.

Use `lz4_bound` to size the destination. The encoder returns the number of
bytes written or None when the destination is too small. The decoder requires
the caller to supply a bounded output buffer and returns the decoded length.
Raw blocks do not contain their original size, checksum or framing. Store
those separately when needed and check the decoded length and CRC before use.
Partial destination contents must be discarded after failure.

The encoder uses a greedy 4096-entry hash table. The decoder accepts standard
LZ4 block sequences, including overlapping matches. It rejects truncated
lengths, invalid offsets and output overflow. CRC-32 detects accidental
corruption and is not an authentication mechanism.

## LZ4 frames

`frame_compress` writes standard independent-block LZ4 frames with a content
checksum. Supply a scratch buffer of at least 65809 bytes and a destination
large enough for the frame. Incompressible blocks are stored uncompressed.
`frame_decompress` verifies the header checksum, optional block and content
checksums and optional declared content size. Its output is bounded by the
destination. Linked blocks, dictionaries, skippable and concatenated frames
are rejected. XXH32 is available separately as `xxhash32`.

Import [`blood_compression`](packages/compression/). The [example](examples/compression/) includes the package dependency and a runnable self-check.

## Build on Linux x86-64

Use Blood 0.0.25 with its bundled standard library, Clang 21, GNU Make
and coreutils. Set `BLOOD` and `BLOOD_CC` if they are outside PATH.
`make verify` checks the workspace, runs the native tests at one thread,
repeats them optimized at four threads with underflow guards and runs
the release example. The example exits silently on success.

```sh
make verify
.work/compression_demo
```

For a separate static build, set `RUNTIME` to a local blood-runtime 1.15.0
checkout and run `make static` with GNU binutils installed. The default
path is `../blood-runtime`. The target links the example with the native
Blood Linux host and checks the executable for dynamic dependencies.
