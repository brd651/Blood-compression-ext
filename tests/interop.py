"""Optional isolated LZ4 peer check. Requires system liblz4 and Blood CLI."""
import ctypes as C
import ctypes.util
import os
import random
from pathlib import Path
import shutil
import subprocess
import tempfile

root = Path(__file__).resolve().parents[1]
lib = C.CDLL(ctypes.util.find_library("lz4") or "liblz4.so.1")
size = C.c_size_t
ptr = C.c_void_p
lib.LZ4F_compressFrameBound.argtypes = [size, ptr]
lib.LZ4F_compressFrameBound.restype = size
lib.LZ4F_compressFrame.argtypes = [ptr, size, ptr, size, ptr]
lib.LZ4F_compressFrame.restype = size
lib.LZ4F_isError.argtypes = [size]
lib.LZ4F_isError.restype = C.c_uint
lib.LZ4F_createDecompressionContext.argtypes = [C.POINTER(ptr), C.c_uint]
lib.LZ4F_createDecompressionContext.restype = size
lib.LZ4F_decompress.argtypes = [ptr, ptr, C.POINTER(size), ptr, C.POINTER(size), ptr]
lib.LZ4F_decompress.restype = size
lib.LZ4F_freeDecompressionContext.argtypes = [ptr]
lib.LZ4F_freeDecompressionContext.restype = size

def checked(n):
    if lib.LZ4F_isError(n):
        raise ValueError("liblz4 frame operation failed")
    return n

def encode(data):
    cap = checked(lib.LZ4F_compressFrameBound(len(data), None))
    out = C.create_string_buffer(cap)
    n = checked(lib.LZ4F_compressFrame(out, cap, data, len(data), None))
    return out.raw[:n]

def decode(data, capacity):
    ctx = ptr()
    checked(lib.LZ4F_createDecompressionContext(C.byref(ctx), 100))
    try:
        out = C.create_string_buffer(capacity)
        srcsize, dstsize = size(len(data)), size(capacity)
        remaining = checked(lib.LZ4F_decompress(ctx, out, C.byref(dstsize), data, C.byref(srcsize), None))
        if remaining or srcsize.value != len(data):
            raise ValueError("incomplete peer frame")
        return out.raw[:dstsize.value]
    finally:
        lib.LZ4F_freeDecompressionContext(ctx)

class FrameInfo(C.Structure):
    _fields_ = [("blockSizeID", C.c_int), ("blockMode", C.c_int),
                ("contentChecksumFlag", C.c_int), ("frameType", C.c_int),
                ("contentSize", C.c_ulonglong), ("dictID", C.c_uint),
                ("blockChecksumFlag", C.c_int)]

class Preferences(C.Structure):
    _fields_ = [("frameInfo", FrameInfo), ("compressionLevel", C.c_int),
                ("autoFlush", C.c_uint), ("favorDecSpeed", C.c_uint),
                ("reserved", C.c_uint * 3)]

def dictionary_frame(data, block_id, linked):
    lib.LZ4F_createCompressionContext.argtypes = [C.POINTER(ptr), C.c_uint]
    lib.LZ4F_createCompressionContext.restype = size
    lib.LZ4F_freeCompressionContext.argtypes = [ptr]
    lib.LZ4F_createCDict.argtypes = [ptr, size]
    lib.LZ4F_createCDict.restype = ptr
    lib.LZ4F_freeCDict.argtypes = [ptr]
    lib.LZ4F_compressFrame_usingCDict.argtypes = [ptr, ptr, size, ptr, size, ptr, C.POINTER(Preferences)]
    lib.LZ4F_compressFrame_usingCDict.restype = size
    lib.LZ4F_compressFrameBound.argtypes = [size, C.POINTER(Preferences)]
    prefs = Preferences()
    prefs.frameInfo.blockSizeID = block_id
    prefs.frameInfo.blockMode = 0 if linked else 1
    prefs.frameInfo.contentChecksumFlag = 1
    prefs.frameInfo.blockChecksumFlag = 1
    prefs.frameInfo.dictID = 7
    dictionary = C.create_string_buffer(b"abc")
    src = C.create_string_buffer(data)
    ctx = ptr()
    checked(lib.LZ4F_createCompressionContext(C.byref(ctx), 100))
    cdict = lib.LZ4F_createCDict(dictionary, 3)
    if not cdict:
        lib.LZ4F_freeCompressionContext(ctx)
        raise ValueError("dictionary allocation failed")
    try:
        cap = checked(lib.LZ4F_compressFrameBound(len(data), C.byref(prefs)))
        out = C.create_string_buffer(cap)
        n = checked(lib.LZ4F_compressFrame_usingCDict(ctx, out, cap, src, len(data), cdict, C.byref(prefs)))
        return out.raw[:n]
    finally:
        lib.LZ4F_freeCDict(cdict)
        lib.LZ4F_freeCompressionContext(ctx)

def main():
    # Build a disposable consumer with independently generated fixture bytes.
    payload = (b"Blood LZ4 interoperability 0123456789\n" * 80)
    fixture = encode(payload)
    def literal(data):
        return "[" + ",".join(str(x) for x in data) + "]"
    with tempfile.TemporaryDirectory(prefix="blood-lz4-peer-") as tmp:
        tmp = Path(tmp)
        shutil.copytree(root / "packages", tmp / "packages")
        shutil.copyfile(root / "package.lock", tmp / "package.lock")
        (tmp / "workspace.blood").write_text('Workspace { members: ["packages/*", "peer"], toolchain: "0.0.25" }\n')
        peer = tmp / "peer"
        peer.mkdir()
        (peer / "package.blood").write_text('Package { name: "peer", entry: "peer.main", caps: [.Stdio], ffi: Ffi {}, deps: [Dep { name: "blood_compression_ext", source: .Path { path: "../packages/compression_ext" } }] }\n')
        (peer / "main.blood").write_text("""namespace peer
pub fn main() -> u8 {
 let expected: [u8;""" + str(len(payload)) + """] = """ + literal(payload) + """
 let fixture: [u8;""" + str(len(fixture)) + """] = """ + literal(fixture) + """
 let decoded = [0u8;""" + str(len(payload)) + """]
 let n = blood_compression_ext.decode_frame(fixture,mut decoded,""" + str(len(payload)) + """) catch { _ => return 1 }
 if n != """ + str(len(payload)) + """ || !std.bytes.eq(decoded,expected) { return 2 }
 let enc = blood_compression_ext.Encoder.new()
 let wire = [0u8;""" + str(len(payload) + 100) + """]
 let p = enc.step(expected,mut wire,true) catch { _ => return 3 }
 if !(p.status is .Done) { return 4 }
 provide { std.os.Libc } {
  for i in 0..p.produced { std.os.print("${wire[i]} ") catch { _ => return 5 } }
 }
 0
}
""")
        env = dict(os.environ, BLOOD_OFFLINE="1", BLOOD_TOOLCHAIN="0.0.25")
        exe = tmp / "peer-bin"
        subprocess.run([os.environ.get("BLOOD", "blood"), "build", "peer.main", "--release", "-o", str(exe)], cwd=tmp, env=env, check=True)
        result = subprocess.check_output([exe], timeout=60)
        wire = bytes(map(int, result.split()))
        if decode(wire, len(payload)) != payload:
            raise AssertionError("liblz4 decoded different bytes")
    # Sweep real binary pipes across 64 KiB block boundaries in both directions.
    program = root / ".work/compression_pipe"
    def run(mode, data):
        return subprocess.run([program, mode], input=data, stdout=subprocess.PIPE,
                              check=True, timeout=45).stdout
    rng = random.Random(105)
    block = rng.randbytes(36000)
    for plain in (b"", b"A", rng.randbytes(65535), rng.randbytes(65536),
                  rng.randbytes(65537), block * 8, rng.randbytes(2**20 + 1)):
        frame = encode(plain)
        if run("--decode", frame) != plain:
            raise AssertionError("Blood decoded different bytes")
        encoded = run("--encode", plain)
        if decode(encoded, len(plain)) != plain:
            raise AssertionError("liblz4 decoded different bytes")
        if run("--decode", encoded) != plain:
            raise AssertionError("pipe round trip differed")
    truncated = subprocess.run([program, "--decode"], input=encoded[:-1],
                               stdout=subprocess.DEVNULL, timeout=30)
    if truncated.returncode != 4:
        raise AssertionError("expected a decoding error for a truncated frame")
    # Concatenated independent peer frames and skippable records share the
    # decoder's output budget and must reset their block history.
    import struct
    skipped = struct.pack("<II", 0x184D2A50, 4) + b"skip"
    a, b = b"capture record one" * 2000, rng.randbytes(65537)
    combined = encode(a) + skipped + encode(b)
    if run("--decode", combined) != a + b:
        raise AssertionError("concatenated peer frames differed")
    # Blood's encoder emits a content checksum. A damaged final checksum
    # must fail even after the pipe has emitted provisional bytes.
    damaged = bytearray(run("--encode", a))
    damaged[-1] ^= 1
    rejected = subprocess.run([program, "--decode"], input=damaged,
                              stdout=subprocess.DEVNULL, timeout=30)
    if rejected.returncode != 4:
        raise AssertionError("expected a checksum error")
    for block_id in range(4, 8):
        for linked in (False, True):
            plain = b"abcabcabc capture dictionary fixture " * 512
            frame = dictionary_frame(plain, block_id, linked)
            if run("--profile", frame) != plain:
                raise AssertionError("dictionary profile mismatch")
            damaged = bytearray(frame)
            damaged[-1] ^= 1
            rejected = subprocess.run([program, "--profile"], input=damaged,
                                      stdout=subprocess.DEVNULL, timeout=30)
            if rejected.returncode != 4:
                raise AssertionError("expected profile checksum failure")
    print("PASS 7 binary pipe datasets and truncated frame rejection")
    print("PASS independent liblz4 -> Blood and Blood -> liblz4")

if __name__ == "__main__":
    main()
