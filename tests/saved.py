"""Offline saved-input round trips. Only classic PCAP inputs are scaled."""
import argparse
import json
from pathlib import Path
import resource
import shutil
import struct
import subprocess
import tempfile
import time


def records(data):
    endian = {bytes.fromhex("d4c3b2a1"): "<", bytes.fromhex("a1b2c3d4"): ">",
              bytes.fromhex("4d3cb2a1"): "<", bytes.fromhex("a1b23c4d"): ">"}.get(data[:4])
    if endian is None or len(data) < 24:
        raise ValueError("expected classic PCAP")
    pos = 24
    while pos < len(data):
        if len(data) - pos < 16:
            raise ValueError("truncated record header")
        captured, original = struct.unpack_from(endian + "II", data, pos + 8)
        if captured > original or captured > len(data) - pos - 16:
            raise ValueError("invalid record length")
        end = pos + 16 + captured
        yield data[pos:end]
        pos = end


def scale(source, target, minimum):
    data = source.read_bytes()
    packets = list(records(data))
    if not packets:
        raise ValueError("empty capture")
    with target.open("wb") as out:
        out.write(data[:24])
        out.write(data[24:])
        while out.tell() < minimum:
            for packet in packets:
                out.write(packet)
                if out.tell() >= minimum:
                    break


def equal(a, b):
    if a.stat().st_size != b.stat().st_size:
        return False
    with a.open("rb") as left, b.open("rb") as right:
        while True:
            x, y = left.read(1 << 20), right.read(1 << 20)
            if x != y:
                return False
            if not x:
                return True


def run(command, cwd, stdin=None, stdout=None, success=True):
    start = time.monotonic_ns()
    result = subprocess.run(command, cwd=cwd, stdin=stdin, stdout=stdout or subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, timeout=180, check=False)
    if (result.returncode == 0) != success:
        raise ValueError("unexpected process outcome")
    return time.monotonic_ns() - start


def exercise(source, directory, binaries):
    encoded = directory / "recording.lz4"
    restored = directory / "restored.pcap"
    decoded = directory / "decoded.pcap"
    pipe = str(binaries / "compression_pipe")
    restore = str(binaries / "staged_restore")
    with source.open("rb") as src, encoded.open("wb") as dst:
        encode_ns = run([pipe, "--encode"], directory, src, dst)
    with encoded.open("rb") as src, decoded.open("wb") as dst:
        decode_ns = run([pipe, "--decode"], directory, src, dst)
    if not equal(source, decoded):
        raise ValueError("pipe mismatch")
    restore_ns = run([restore], directory)
    if not equal(source, restored):
        raise ValueError("restore mismatch")
    size = encoded.stat().st_size
    with encoded.open("r+b") as damaged:
        damaged.seek(-1, 2)
        last = damaged.read(1)
        damaged.seek(-1, 2)
        damaged.write(bytes([last[0] ^ 1]))
    run([restore], directory, success=False)
    if not equal(source, restored) or (directory / "restore.tmp").exists():
        raise ValueError("failed restore changed published output")
    return source.stat().st_size, size, encode_ns, decode_ns, restore_ns


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bin-dir", type=Path, default=Path(".work"))
    parser.add_argument("--minimum-bytes", type=int, default=8 << 20)
    parser.add_argument("captures", nargs="+", type=Path)
    args = parser.parse_args()
    if args.minimum_bytes < 65810:
        parser.error("minimum must exceed codec scratch")
    binaries = args.bin_dir.resolve()
    totals = {mode: [0] * 6 for mode in ("original", "scaled_pcap")}
    with tempfile.TemporaryDirectory(prefix="blood-saved-") as tmp:
        root = Path(tmp)
        for i, source in enumerate(args.captures):
            with source.open("rb") as f:
                pcap = f.read(4) in (bytes.fromhex("d4c3b2a1"), bytes.fromhex("a1b2c3d4"),
                                      bytes.fromhex("4d3cb2a1"), bytes.fromhex("a1b23c4d"))
            for mode in (("original", "scaled_pcap") if pcap else ("original",)):
                directory = root / (str(i) + "-" + mode)
                directory.mkdir()
                local = directory / "input"
                if mode == "original":
                    shutil.copyfile(source, local)
                else:
                    scale(source, local, args.minimum_bytes)
                values = exercise(local, directory, binaries)
                totals[mode][0] += 1
                for k, value in enumerate(values, 1):
                    totals[mode][k] += value
    names = ("inputs", "logical_bytes", "wire_bytes", "encode_ns", "decode_ns", "restore_ns")
    print(json.dumps({"results": {k: dict(zip(names, v)) for k, v in totals.items()},
                      "child_peak_rss_kib": resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
                      "byte_comparisons_and_corruption_checks": "passed"}, sort_keys=True))


if __name__ == "__main__":
    main()
