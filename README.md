# HERO10 Black: SuperView for RTMP livestreaming

**Private repository, shared directly with GoPro / GoPro Labs for review and testing.**
Not intended for public distribution. If GoPro would like anything here removed, changed,
or handled differently, just let us know and it'll be done immediately.

## What this is

A documented, reverse-engineered firmware bug: the HERO10 Black's own Open GoPro API
already supports a SuperView lens setting for RTMP livestreaming, but stock firmware
silently ignores it and streams Wide instead. We found the exact cause, built a minimal
fix (13 bytes changed, nothing cryptographically signed touched), and flashed it onto a
real camera.

Read [`docs/FINDING.md`](docs/FINDING.md) for the full writeup, and
[`docs/PATCH.md`](docs/PATCH.md) for the exact technical details and reproduction steps.

## Contents

- `docs/FINDING.md` - what's wrong and why, in full detail.
- `docs/PATCH.md` - the exact patch (bytes, offsets, checksum fix) and how to verify it.
- `tools/apply_patch.py` - a script that reproduces the patch from your own copy of the
  official GoPro Labs HERO10 Black 01.62.70 firmware, with hash verification at every step.
- A pre-built, verified copy of the patched firmware package is attached to this repo
  (see the latest Release) for convenience, so GoPro can test it directly without needing
  to run the script themselves.

## Status

Built and flashed onto a real HERO10 Black; extensively verified offline (every other
file in the firmware checked byte-for-byte unchanged, all signed components confirmed
untouched with valid signatures, checksum recomputed correctly, camera booted successfully
with the new firmware version). Final confirmation that the live stream picture is
genuinely SuperView-framed is still pending further testing.
