# Blood-compression

## 2.0.0

Breaking: use `blood_compression_ext` from `packages/compression_ext` and the renamed optional adapters. The project directory is `blood-compression-ext`.

Replace raw block and whole-frame helper calls with `lz4`. Use `Encoder.step` and `Decoder.step` for incremental work. Keep BRI1, BRI2 and BRM1 data. A BRI1 entry describes exactly one frame.

See [feature contracts and migration](docs/features.md) for the new boundaries.

## 1.3.0

Handle empty raw blocks with checksums. Distinguish single-frame indexed
reads from concatenated streams. Inspect LZ4 headers and select bounded
scratch for larger blocks and explicit dictionaries. Add BRI2 page
directories, positional reads and publication through a BRM1 manifest.

Keep existing one-frame BRI1 entries. Reindex grouped entries before
strict seeks. Existing streaming budgets still apply. Larger blocks and
dictionaries require explicit opt-in. The Linux recording adapter
borrows a descriptor and requires FFI permission.

## 1.2.0

Separates destination exhaustion from configured limits and adds stream work budgets, a seekable independent-frame index, staged file restoration and a recording workload. Verify the entire stream before publishing it.

The source kit includes the 1.0 API baseline and the current core and adapter snapshot. Rebuild consumers with the selected compiler. Existing source entry points remain available.
