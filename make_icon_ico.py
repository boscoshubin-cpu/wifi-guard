#!/usr/bin/env python3
# 生成 Windows .ico 图标（内嵌多尺寸 PNG，Vista+ 支持的标准格式）。
# 纯标准库，不依赖 Pillow。
# 用法: python3 make_icon_ico.py WiFiGuard.ico
import struct
import sys

from make_icon import render_icon_png

SIZES = (16, 32, 48, 256)


def build_ico(sizes=SIZES):
    images = [(s, render_icon_png(s)) for s in sizes]

    header = struct.pack("<HHH", 0, 1, len(images))   # reserved, type=icon, count
    entries = b""
    data = b""
    offset = 6 + 16 * len(images)
    for size, png in images:
        w = size if size < 256 else 0
        h = size if size < 256 else 0
        entries += struct.pack("<BBBBHHII", w, h, 0, 0, 1, 32,
                               len(png), offset)
        data += png
        offset += len(png)
    return header + entries + data


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "WiFiGuard.ico"
    with open(out, "wb") as f:
        f.write(build_ico())
    print("icon:", out)
