# Patch details

**Private, for direct review by GoPro / GoPro Labs.** This document and the accompanying
package are shared so GoPro can independently verify and, if they choose, test this fix
themselves. Please let us know if you'd like anything taken down or handled differently.

**Base firmware:** official GoPro Labs HERO10 Black build `01.62.70` (model code `WFPG9`).

This patch changes exactly one 40-byte function and leaves every other byte of the
~205 MB firmware payload identical to the original release, including all four
cryptographically signed records (bootloader, RTOS, Linux kernel, device tree) and all
1,237 other regular files in the Linux filesystem.

## The target function

`WSDK_EnumLens_IsValid(int)`, inside `/usr/local/gopro/bin/gpBleSdkD` in the firmware's
Linux filesystem.

| | |
|---|---|
| ELF file offset | `0xe3138` |
| ELF virtual address | `0x4e3138` |
| Function size | 40 bytes (unchanged) |
| Original SHA256 of `gpBleSdkD` | `5656d011ed02d46d546dd11e3b72afa754940de051497051a7df39ed42d381f2` |
| Patched SHA256 of `gpBleSdkD` | `f965ba6152cc5cc0e450b4c79488eeb8ae951d4bcc1255c9e567079e5388a68a` |

### Before (ARM64 machine code, 40 bytes)

```
1f080071 e0000054 1f100071 a0000054 80000034
00008052 c0035fd6 1f2003d5 20008052 c0035fd6
```

### After (ARM64 machine code, 40 bytes, same size)

```
1f080071 e0000054 c0000034 000c0051 1f040071
e0879f1a c0035fd6 1f2003d5 20008052 c0035fd6
```

Disassembles to:

```asm
cmp  w0, #2
b.eq valid
cbz  w0, valid
sub  w0, w0, #3
cmp  w0, #1
cset w0, ls
ret
nop
valid:
mov  w0, #1
ret
```

Semantics: `lens == 0 || lens == 2 || (uint32_t)(lens - 3) <= 1` — valid for `0, 2, 3, 4`
instead of just `0, 2, 4`. Only 13 of the 40 bytes actually differ.

## Locating the bytes inside DATA.bin

`gpBleSdkD` occupies a single ext4 extent inside the firmware's (unsigned) Linux root
filesystem record (inode 1069, logical blocks 0-316 -> physical blocks 17329-17645), so
this is a same-size, same-location byte substitution with no filesystem metadata changes.

For the official `01.62.70` Labs build specifically, the validator's 40 bytes begin at
**DATA.bin offset `0x9098f08`**. `apply_patch.py` (next section) verifies the original
bytes at that offset before writing, and refuses to proceed if they don't match exactly
what's expected - so it can't silently corrupt a different build.

## Fixing up the outer checksum

`CAMFWV.bin` stores a little-endian CRC32 of the complete `DATA.bin` at offset `0x24`.
After the 13-byte change above, the whole-file CRC32 changes:

| | Before | After |
|---|---|---|
| DATA.bin CRC32 | `f7d085c9` | `19f7d2b6` |
| CAMFWV.bin bytes at `0x24..0x27` | `c9 85 d0 f7` | `b6 d2 f7 19` |

No other CAMFWV.bin bytes change (model IDs, version placeholder all identical).
`FWUPD.TXT` is unchanged.

## Reproducing this yourself

`tools/apply_patch.py` in this repository takes your own copy of the official GoPro Labs
HERO10 Black `01.62.70` `DATA.bin`, verifies it's byte-identical to the expected input,
applies the exact 13-byte change above, recomputes the CRC32, and writes out a patched
`DATA.bin` + `CAMFWV.bin`. It then verifies its own output against the hashes below.

| File | Input SHA256 | Output SHA256 |
|---|---|---|
| CAMFWV.bin (64 bytes) | `bce814094c8e182e278e17e0ed6102103b9e68d402ab7c46d503a928231cfc34` | `308e36a83616782e5112f8da784a820f39fdd70ed5cf590f3402fa2876e8dcc9` |
| DATA.bin (205,038,608 bytes) | `3d26e76925c2c270e9d7d69631482efb384e0db701e49595f418311d4729111b` | `c3df923b6bb3a6441bcad40e53edb6c5ee9e61e37dcbef8a3967611f75219366` |
| FWUPD.TXT (10 bytes) | `7fadcdd99fda829bdc88fde0d182ff8f737c458cc3455093a31c19f3367d5f8e` | (unchanged) |

A pre-built copy of the patched package is also included in this repository (see the
README) for convenience, verified to match these exact hashes.

## Verification performed before flashing

- All 1,238 regular files in the Linux filesystem compared byte-for-byte against the
  original; confirmed exactly one file differs (`gpBleSdkD`), in exactly the bytes above.
- All four signed records (bootloader, RTOS, Linux kernel, device tree) confirmed
  byte-identical to the original release, with their existing ECDSA P-256/SHA-256
  signatures independently re-verified (both with our own tooling and with OpenSSL).
- Filesystem metadata (inodes, extents, directories, bitmaps, superblock) confirmed
  unchanged - this is a data-only edit inside one existing file's allocated space.
- Flashed onto a real HERO10 Black. The camera accepted the update and booted
  successfully, reporting the new firmware version string afterward, confirming the
  package was accepted by the camera's updater (not just that the bytes were well-formed).
- Final confirmation that the live RTMP picture is genuinely SuperView-framed (rather
  than just that the request is no longer rejected) is still pending further testing on
  our end - we'd welcome GoPro's own verification of this too.
