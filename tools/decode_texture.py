#!/usr/bin/env python3
"""Decode a raw texture file from a DXMT/Metal .gputrace bundle to a PNG.

Texture files are named MTLTexture-<id>-0-mipmap0-slice0. They hold the
texture contents at capture start: width*height*bytes_per_pixel bytes,
followed by 4096 trailing bytes that this script ignores.

Usage:
    python3 decode_texture.py FILE WIDTH HEIGHT FORMAT OUT.png

FORMAT is one of:
    rgba8   4 x uint8
    rg16f   2 x float16, shown as two-channel (R=x, G=y, B=0), auto-scaled
    r16f    1 x float16, shown as grey, auto-scaled
    r32f    1 x float32 (e.g. depth), shown as grey, auto-scaled

Useful for checking whether a texture could be a velocity buffer: a real
velocity buffer is smooth and its x and y channels differ.
"""
import sys

import numpy as np
from PIL import Image

BPP = {"rgba8": 4, "rg16f": 4, "r16f": 2, "r32f": 4}


def scale(a):
    a = np.nan_to_num(a.astype(np.float32), nan=0.0, posinf=0.0, neginf=0.0)
    lo, hi = np.percentile(a, 0.5), np.percentile(a, 99.5)
    if hi <= lo:
        hi = lo + 1e-6
    return (np.clip((a - lo) / (hi - lo), 0, 1) * 255).astype(np.uint8)


def decode(raw, w, h, fmt):
    n = w * h * BPP[fmt]
    if len(raw) < n:
        sys.exit(f"file has {len(raw)} bytes, need at least {n}")
    raw = raw[:n]
    if fmt == "rgba8":
        return np.frombuffer(raw, dtype=np.uint8).reshape(h, w, 4)
    if fmt == "rg16f":
        a = np.frombuffer(raw, dtype=np.float16).reshape(h, w, 2)
        print("x/y channels identical:", bool(np.array_equal(a[..., 0], a[..., 1])))
        out = np.zeros((h, w, 3), dtype=np.uint8)
        out[..., 0], out[..., 1] = scale(a[..., 0]), scale(a[..., 1])
        return out
    dt = np.float16 if fmt == "r16f" else np.float32
    return scale(np.frombuffer(raw, dtype=dt).reshape(h, w))


def main():
    if len(sys.argv) != 6 or sys.argv[4] not in BPP:
        sys.exit(__doc__)
    path, w, h, fmt, out = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5]
    with open(path, "rb") as f:
        img = decode(f.read(), w, h, fmt)
    Image.fromarray(img).save(out)
    print("wrote", out)


if __name__ == "__main__":
    main()
