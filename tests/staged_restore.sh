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
mkdir pair
cd pair
"$root/.work/staged_restore" --pair-check
cp current.manifest expected.manifest
if "$root/.work/staged_restore" --pair-check; then
    echo "generation overwrite accepted" >&2
    exit 1
fi
cmp expected.manifest current.manifest
mkdir interrupted
cd interrupted
printf 'old generation manifest' > current.manifest
cp current.manifest expected.manifest
printf 'occupied' > current.tmp
if "$root/.work/staged_restore" --pair-check; then
    echo "interrupted publication accepted" >&2
    exit 1
fi
cmp expected.manifest current.manifest
echo 'PASS matched generation publication and interrupted manifest switch'
for fault in $(seq 1 15); do
    mkdir "$scratch/fault-$fault"
    (
        cd "$scratch/fault-$fault"
        "$root/.work/staged_restore" --pair-fault "$fault"
        test -f generation-42.lz4
        test -f generation-42.bri
        test -f generation-43.lz4
        test -f current.manifest
        if [ "$fault" -ge 3 ] && [ "$fault" -ne 14 ]; then test -f generation-43.bri; fi
        if [ "$fault" -ge 9 ] && [ "$fault" -le 12 ]; then
            test -f current.tmp
        fi
        if [ "$fault" -eq 13 ]; then test ! -e current.tmp; fi
        if [ "$fault" -eq 14 ]; then
            test "$(wc -c < generation-43.bri)" -eq 20
            test ! -e current.tmp
        fi
        if [ "$fault" -eq 15 ]; then test "$(wc -c < current.tmp)" -eq 78; fi
    )
done
echo 'PASS 15 publication boundaries, matching active and retained generations'
