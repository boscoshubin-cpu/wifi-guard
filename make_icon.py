#!/usr/bin/env python3
# 发光渐变版品牌图标：深色径向背景 + 蓝色光晕 + 盾牌霓虹渐变 + WiFi 镂空
# 用法: python3 make_icon.py out.png [size]
import struct, zlib, math, sys


def render_icon_png(size=1024):
    """按给定边长渲染品牌图标，返回 PNG 字节。纯标准库，无第三方依赖。"""
    S = size
    cx = cy = S / 2
    scale = S / 1024.0

    def lerp(a, b, t): return a + (b - a) * t
    def mix(c1, c2, t): return tuple(lerp(c1[i], c2[i], t) for i in range(3))
    def clamp(v, lo=0, hi=255): return max(lo, min(hi, v))

    SQ_HALF, SQ_N = 430.0 * scale, 5.0
    SH_TOP, SH_BOT = 300.0 * scale, 728.0 * scale
    SH_MAXHW, SH_SHOULDER, SH_R = 188.0 * scale, 0.42, 0.12
    WC_X, WC_Y = 512.0 * scale, 602.0 * scale
    ARCS = tuple(a * scale for a in (54.0, 108.0, 162.0))
    ARC_TH, DOT_R = 15.0 * scale, 25.0 * scale
    ANG_LO, ANG_HI = -150.0, -30.0

    # 盾牌渐变三色停靠：青 → 蓝 → 紫
    C_TOP = (34, 211, 238)
    C_MID = (59, 130, 246)
    C_BOT = (139, 92, 246)
    GLOW = (40, 130, 255)          # 盾牌背后的光晕色
    HOLLOW = (10, 16, 34)          # WiFi 波镂空的深色

    def shield_hw(ny):
        if ny < 0 or ny > 1:
            return -1.0
        if ny <= SH_SHOULDER:
            hw = SH_MAXHW
            if ny < SH_R:
                hw = SH_MAXHW * math.sqrt(max(0.0, 1 - ((SH_R - ny) / SH_R) ** 2))
            return hw
        return SH_MAXHW * (1 - (ny - SH_SHOULDER) / (1 - SH_SHOULDER)) ** 0.8

    def is_hollow(x, y):
        dx, dy = x - WC_X, y - WC_Y
        rr = math.hypot(dx, dy)
        if rr < DOT_R:
            return True
        ang = math.degrees(math.atan2(dy, dx))
        if ANG_LO <= ang <= ANG_HI:
            for R in ARCS:
                if abs(rr - R) < ARC_TH:
                    return True
        return False

    def shield_color(ny):
        if ny < 0.5:
            return mix(C_TOP, C_MID, ny / 0.5)
        return mix(C_MID, C_BOT, (ny - 0.5) / 0.5)

    rows = bytearray()
    for y in range(S):
        rows.append(0)
        for x in range(S):
            if (abs(x - cx) / SQ_HALF) ** SQ_N + (abs(y - cy) / SQ_HALF) ** SQ_N > 1:
                rows += b"\x00\x00\x00\x00"
                continue
            dc = math.hypot(x - cx, y - cy) / (SQ_HALF * 1.35)
            bg = list(mix((18, 28, 52), (4, 5, 12), min(dc, 1.0)))
            dg = math.hypot(x - WC_X, y - 500 * scale) / (430.0 * scale)
            gi = max(0.0, 1 - dg) ** 2 * 0.55
            for i in range(3):
                bg[i] = clamp(bg[i] + GLOW[i] * gi)

            ny = (y - SH_TOP) / (SH_BOT - SH_TOP)
            hw = shield_hw(ny)
            if hw >= 0 and abs(x - cx) <= hw:
                px = HOLLOW if is_hollow(x, y) else shield_color(ny)
                rows += bytes((int(clamp(px[0])), int(clamp(px[1])),
                               int(clamp(px[2])), 255))
            else:
                rows += bytes((int(bg[0]), int(bg[1]), int(bg[2]), 255))

    def chunk(tag, data):
        c = tag + data
        return struct.pack(">I", len(data)) + c + struct.pack(">I", zlib.crc32(c))

    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", S, S, 8, 6, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(rows), 9))
    png += chunk(b"IEND", b"")
    return png


if __name__ == "__main__":
    out = sys.argv[1]
    size = int(sys.argv[2]) if len(sys.argv) > 2 else 1024
    with open(out, "wb") as f:
        f.write(render_icon_png(size))
    print("icon:", out)
