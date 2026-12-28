# LZ4 streaming and recording indexes

Status: normative

Use Blood’s [official LZ4 package](https://github.com/anomalyco/blood/tree/v0.0.25/pkg/lz4) for raw blocks, block bounds, XXH32 and whole-frame jobs. This extension adds bounded incremental processing, exact frame stops, dictionary selection, indexed seeks and recording publication.

## Feature contracts

| Feature | Required behavior | Implementation | Verification |
|---|---|---|---|
| Frame profile | Check the descriptor and header checksum before selecting a scratch budget. | [frame](../packages/compression_ext/frame.blood) | [frame](../packages/compression_ext/frame_tests.blood) |
| Incremental output | Consume bounded slices and drain pending output before accepting the next block. | [encoder](../packages/compression_ext/encoder.blood) | [encoder](../packages/compression_ext/encoder_tests.blood), [frame](../packages/compression_ext/frame_tests.blood) |
| Incremental input | Limit input, output, work and frame counts. Single-frame mode leaves the next frame untouched. | [decoder](../packages/compression_ext/decoder.blood) | [decoder](../packages/compression_ext/decoder_tests.blood), [limits](../packages/compression_ext/limits_tests.blood) |
| Dictionary input | Check the ID and scratch capacity before resolving linked references into the supplied dictionary. | [dictionary](../packages/compression_ext/dictionary.blood) | [dictionary](../packages/compression_ext/dictionary_tests.blood) |
| Recording index | Reject incorrect lengths, checksums, overflow and stale generation links before seeking. | [index/index](../adapters/index/index.blood), [index/pages](../adapters/index/pages.blood), [index/generation](../adapters/index/generation.blood) | `make indexed` |
| Positioned restore | Borrow the descriptor, read exactly the indexed span and validate the generation before publication. | [recording/recording](../adapters/recording/recording.blood) | `make restore-check` |

## Migration from 1.x

Use `blood_compression_ext` from `packages/compression_ext`. The project directory is `blood-compression-ext`. Update every dependency name, source path and qualified reference, including optional adapters. The [example manifest](../examples/compression/package.blood) shows the current grants.

Replace raw block and whole-frame helper calls with `lz4`. Use `Encoder.step` and `Decoder.step` for incremental work. Keep BRI1, BRI2 and BRM1 data. A BRI1 entry describes exactly one frame.

For current declarations use `blood map --sig --in packages` and `blood show`. See [validation](validation.md) for the qualification steps.
