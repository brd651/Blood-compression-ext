#!/bin/bash
set -eu
scratch="$(mktemp -d)"
root="$(pwd)"
trap 'rm -rf -- "$scratch"' EXIT
printf 'packet capture fixture bytes' > "$scratch/original"
"$root/.work/compression_pipe" --encode < "$scratch/original" > "$scratch/recording.lz4"
cd "$scratch"
"$root/.work/staged_restore"
cmp original restored.pcap
cp restored.pcap expected
printf '\001' >> recording.lz4
if "$root/.work/staged_restore"; then
    echo "corrupt recording accepted" >&2
    exit 1
fi
cmp expected restored.pcap
test ! -e restore.tmp
echo 'PASS staged restore, corruption rejection, previous output preserved'
