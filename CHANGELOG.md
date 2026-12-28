# Blood-compression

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
