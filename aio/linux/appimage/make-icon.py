#!/usr/bin/env python3
"""Writes kartpadnx-builder.png (256x256): a blue tile with a chequered flag. Standard library only."""
import struct, sys, zlib
W = H = 256
def px(x, y):
    # rounded square
    r, m = 40, 8
    cx = min(max(x, m + r), W - m - r - 1); cy = min(max(y, m + r), H - m - r - 1)
    if (x - cx) ** 2 + (y - cy) ** 2 > r * r: return (0, 0, 0, 0)
    t = y / H
    base = (int(47 + 30 * t), int(111 + 40 * t), int(202 + 30 * t), 255)         # blue gradient
    # flag: 6x4 chequers, left 56..200, top 70..158
    fx0, fy0, cell = 56, 70, 24
    if fx0 <= x < fx0 + cell * 6 and fy0 <= y < fy0 + cell * 4:
        return (255, 255, 255, 255) if ((x - fx0) // cell + (y - fy0) // cell) % 2 == 0 else (30, 30, 40, 255)
    if 44 <= x < 54 and 62 <= y < 200:                                            # pole
        return (235, 235, 240, 255)
    return base
raw = b''.join(b'\x00' + b''.join(bytes(px(x, y)) for x in range(W)) for y in range(H))
def chunk(tag, data):
    c = struct.pack('>I', len(data)) + tag + data
    return c + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
png = b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', W, H, 8, 6, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b'')
open(sys.argv[1] if len(sys.argv) > 1 else 'kartpadnx-builder.png', 'wb').write(png)
