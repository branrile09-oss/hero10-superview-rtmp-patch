# Finding: HERO10 Black silently drops SuperView for RTMP livestreaming

## Summary

The GoPro HERO10 Black supports SuperView for normal recording, and its own Open GoPro
API already includes a `lens` field for configuring RTMP livestream mode
(`RequestSetLiveStreamMode.lens`, enum `EnumLens`: `LENS_WIDE = 0`, `LENS_SUPERVIEW = 3`,
`LENS_LINEAR = 4` — see GoPro's own public schema at
[github.com/gopro/OpenGoPro](https://github.com/gopro/OpenGoPro/blob/main/protobuf/live_streaming.proto)).

On stock HERO10 firmware (tested on GoPro Labs build 01.62.70), requesting `lens = 3`
(SuperView) for a livestream is **accepted** by the camera (it replies with `SUCCESS`),
but the stream is **silently sent as Wide anyway**. Requesting `lens = 4` (Linear)
**does** work and visibly changes the stream's framing. This was confirmed experimentally
by comparing captured video frames (SSIM analysis) between Wide, Linear and "SuperView"
streaming requests — not just by reading the API's status response.

This repository documents the root cause and a minimal firmware patch that fixes it.

## Root cause

HERO10 runs a Linux + RTOS split architecture on a Socionext Milbeaut SoC. The livestream
request is parsed in Linux userland, in a binary called `gpBleSdkD`. A function in that
binary, `WSDK_EnumLens_IsValid(int)`, validates the requested lens value before it is
forwarded to the camera's video pipeline. In the stock firmware, this function accepts
`0` (Wide), `2` (Narrow) and `4` (Linear), but explicitly rejects `3` (SuperView). A
rejected value is **not** stored as the requested setting — it's silently dropped,
which is why the camera reports success while the stream still uses Wide.

Separately, we confirmed (via static analysis of the camera's internal video pipeline,
not just the rejecting function) that the capture/broadcast configuration needed to
actually stream in SuperView **already exists and is reachable** at every supported
livestream resolution (480p/720p/1080p). In other words, the camera is fully capable of
streaming in SuperView — the only thing stopping it is this one validation function
incorrectly excluding the value `3`.

## Why this is fixable without touching anything cryptographically signed

GoPro's firmware update packages are protected in two ways:

1. A simple CRC32 checksum over the whole firmware payload (trivial to recompute).
2. Real ECDSA P-256 / SHA-256 digital signatures over the RTOS, Linux kernel, device
   tree and bootloader images.

The function we needed to change, `WSDK_EnumLens_IsValid`, lives in the Linux root
filesystem, which (in the inspected build) is stored as a raw, **unsigned** record —
the firmware updater does not run its signature verifier against it at all. This means
the fix requires no private signing key, no bypass of any cryptographic check, and no
modification to any signed component. Everything that *is* signed (bootloader, RTOS,
kernel, device tree) is left completely untouched, byte-for-byte identical to GoPro's
original release.

## The fix

See [`PATCH.md`](PATCH.md) for the exact bytes, offsets, and a reproducible script that
applies this change to your own copy of GoPro's official Labs 01.62.70 firmware.

The change is 10 ARM64 instructions (13 bytes that actually differ) inside one 40-byte
function, at the same file offset, same function entry point, same size. It makes the
validator accept `0`, `2`, `3` and `4` instead of just `0`, `2` and `4`. Nothing else in
the firmware changes.

## What's *not* established by this research

This was built and statically/offline-verified very thoroughly (every other file in the
filesystem checked byte-for-byte against the original, all four signed records confirmed
unchanged with valid signatures, checksum recomputed and confirmed correct). It has been
flashed onto a real HERO10 Black, which booted successfully afterward with the expected
new firmware version string. **Final confirmation that the live RTMP picture is
genuinely SuperView-framed (not just that the request is no longer rejected) is still
being verified.** This document will be updated once that's confirmed either way.

## Scope

This affects the HERO10 Black specifically. The same investigation was run against
HERO7, HERO8 and HERO9 Black firmware: none of those builds have a lens field in their
livestream request at all (it's an older protocol, predating this feature), so this
particular fix does not apply to them — there's no equivalent restriction to patch.

## Why this is public

This finding is submitted to GoPro / GoPro Labs with the hope they adopt the fix
officially in a future firmware release, which is the proper way for this to reach every
HERO10 owner rather than just the people who manually apply a community patch. See the
repository [README](../README.md) for the takedown/removal policy.
