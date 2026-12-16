"""Reproduce the SuperView-RTMP patch for GoPro HERO10 Black, Labs build 01.62.70.

Takes your own copy of the official GoPro Labs HERO10 Black 01.62.70 UPDATE package
(CAMFWV.bin + DATA.bin), verifies it matches the expected original hash, applies the
exact 13-byte change documented in docs/PATCH.md, recomputes the CRC32, and writes out
a patched UPDATE/ directory. Verifies its own output against known-good hashes before
finishing.

Usage:
    python apply_patch.py <path-to-stock-UPDATE-dir> <output-dir>

Example:
    python apply_patch.py ./LABS_HERO10_01_62_70/UPDATE ./PATCHED_HERO10_SUPERVIEW/UPDATE
"""
import hashlib
import shutil
import struct
import sys
import zlib
from pathlib import Path

EXPECTED_INPUT_DATA_SHA256 = "3d26e76925c2c270e9d7d69631482efb384e0db701e49595f418311d4729111b"
EXPECTED_INPUT_CAMFWV_SHA256 = "bce814094c8e182e278e17e0ed6102103b9e68d402ab7c46d503a928231cfc34"
EXPECTED_OUTPUT_DATA_SHA256 = "c3df923b6bb3a6441bcad40e53edb6c5ee9e61e37dcbef8a3967611f75219366"
EXPECTED_OUTPUT_CAMFWV_SHA256 = "308e36a83616782e5112f8da784a820f39fdd70ed5cf590f3402fa2876e8dcc9"

PATCH_OFFSET = 0x9098F08
ORIGINAL_BYTES = bytes.fromhex(
    "1f080071e0000054" "1f100071a0000054" "80000034"
    "00008052" "c0035fd6" "1f2003d5" "20008052" "c0035fd6"
)
PATCHED_BYTES = bytes.fromhex(
    "1f080071e0000054" "c0000034000c0051" "1f040071"
    "e0879f1a" "c0035fd6" "1f2003d5" "20008052" "c0035fd6"
)
assert len(ORIGINAL_BYTES) == len(PATCHED_BYTES) == 40

CAMFWV_CRC_OFFSET = 0x24


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    src_dir, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
    src_data, src_camfwv, src_fwupd = src_dir / "DATA.bin", src_dir / "CAMFWV.bin", src_dir / "FWUPD.TXT"
    for p in (src_data, src_camfwv, src_fwupd):
        if not p.is_file():
            sys.exit(f"missing input file: {p}")

    print("Verifying input hashes against the expected stock Labs 01.62.70 release...")
    got = sha256_of(src_data)
    if got != EXPECTED_INPUT_DATA_SHA256:
        sys.exit(f"DATA.bin does not match the expected stock build.\n  expected {EXPECTED_INPUT_DATA_SHA256}\n  got      {got}\nRefusing to patch a different/unknown file.")
    got = sha256_of(src_camfwv)
    if got != EXPECTED_INPUT_CAMFWV_SHA256:
        sys.exit(f"CAMFWV.bin does not match the expected stock build.\n  expected {EXPECTED_INPUT_CAMFWV_SHA256}\n  got      {got}")
    print("  OK: input matches official GoPro Labs HERO10 Black 01.62.70")

    data = bytearray(src_data.read_bytes())
    region = bytes(data[PATCH_OFFSET:PATCH_OFFSET + 40])
    if region != ORIGINAL_BYTES:
        sys.exit(
            f"Unexpected bytes at offset 0x{PATCH_OFFSET:x}; refusing to patch.\n"
            f"  expected {ORIGINAL_BYTES.hex()}\n  found    {region.hex()}"
        )
    data[PATCH_OFFSET:PATCH_OFFSET + 40] = PATCHED_BYTES
    print(f"Patched 13 changed bytes at DATA.bin offset 0x{PATCH_OFFSET:x} (WSDK_EnumLens_IsValid).")

    new_crc = zlib.crc32(bytes(data)) & 0xFFFFFFFF
    print(f"Recomputed whole-file CRC32: {new_crc:08x}")

    camfwv = bytearray(src_camfwv.read_bytes())
    camfwv[CAMFWV_CRC_OFFSET:CAMFWV_CRC_OFFSET + 4] = struct.pack("<I", new_crc)

    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "DATA.bin").write_bytes(data)
    (out_dir / "CAMFWV.bin").write_bytes(camfwv)
    shutil.copyfile(src_fwupd, out_dir / "FWUPD.TXT")

    print("Verifying output hashes...")
    ok = True
    got = sha256_of(out_dir / "DATA.bin")
    if got != EXPECTED_OUTPUT_DATA_SHA256:
        print(f"  MISMATCH DATA.bin: expected {EXPECTED_OUTPUT_DATA_SHA256}, got {got}")
        ok = False
    got = sha256_of(out_dir / "CAMFWV.bin")
    if got != EXPECTED_OUTPUT_CAMFWV_SHA256:
        print(f"  MISMATCH CAMFWV.bin: expected {EXPECTED_OUTPUT_CAMFWV_SHA256}, got {got}")
        ok = False

    if ok:
        print(f"Done. Patched package written to {out_dir}, output hashes verified correct.")
    else:
        sys.exit("Output did not match expected hashes - do not use; please report this.")


if __name__ == "__main__":
    main()
