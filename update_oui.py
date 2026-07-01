#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
从 Wireshark 官方 OUI 数据库（真实 IEEE 数据）生成摄像头/监控厂商离线库。

用法:
    python3 update_oui.py

会下载 manuf 文件，筛出所有摄像头/监控相关厂商，生成 oui_camera.json，
scan.py 启动时自动加载合并。联网一次即可，之后离线也能识别更多摄像头。
"""

import json
import os
import re
import urllib.request

URL = "https://www.wireshark.org/download/automated/data/manuf"

# 长术语：子串匹配即可（能匹配 cameras 等变体，出现在厂商名里基本就是摄像头）
SUBSTR_TERMS = [
    "camera", "surveillance", "webcam", "network video", "video surveillance",
]
# 短缩写：必须词边界匹配（避免 dvr/nvr 等误伤无关厂商名）
WORD_TERMS = ["cctv", "nvr", "dvr", "ipcam", "ip cam"]
# 品牌名：必须词边界匹配（避免 "arlo" 命中 "carlo gavazzi" 这类子串误伤）
BRANDS_HIGH = [
    "hikvision", "dahua", "ezviz", "uniview", "vivotek", "mobotix",
    "geovision", "hanwha", "wisenet", "tiandy", "raysharp", "zmodo",
    "amcrest", "lorex", "swann", "annke", "reolink", "foscam", "wansview",
    "sricam", "vstarcam", "sannce", "hiseeu", "jooan", "escam", "milesight",
    "dericam", "wyze", "arlo", "eufy", "imou", "wanscam", "sunell", "meari",
    "pelco", "vicon", "axis communications", "sercomm",
]
# 摄像头 SoC / WiFi 模组厂商 → 注意（偷拍设备常用），词边界匹配
MODULES_MED = [
    "espressif", "ingenic", "tuya", "broadlink", "goke", "anyka",
    "fullhan", "grain media", "novatek", "sunplus", "gwell",
]


def _word_re(words):
    return re.compile(r"\b(" + "|".join(re.escape(w) for w in words) + r")\b")


_SUBSTR_RE = re.compile("|".join(re.escape(t) for t in SUBSTR_TERMS))
_HIGH_RE = _word_re(WORD_TERMS + BRANDS_HIGH)
_MED_RE = _word_re(MODULES_MED)


def classify_vendor(name):
    low = name.lower()
    if _SUBSTR_RE.search(low) or _HIGH_RE.search(low):
        return "HIGH"
    if _MED_RE.search(low):
        return "MED"
    return None


def main():
    print("下载 IEEE/Wireshark OUI 数据库…")
    req = urllib.request.Request(URL, headers={"User-Agent": "wifi-guard"})
    with urllib.request.urlopen(req, timeout=30) as r:
        text = r.read().decode("utf-8", "ignore")

    out = {}
    for line in text.splitlines():
        if not line or line.startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        prefix = parts[0].strip()
        if "/" in prefix:                 # 只要标准 24 位 OUI
            continue
        segs = prefix.split(":")
        if len(segs) < 3:
            continue
        key = "".join(segs[:3]).upper()
        if len(key) != 6 or not re.fullmatch(r"[0-9A-F]{6}", key):
            continue
        vendor = " ".join(p.strip() for p in parts[1:] if p.strip())
        level = classify_vendor(vendor)
        if not level:
            continue
        # 截断过长厂商名
        vendor = re.sub(r"\s+", " ", vendor)[:40]
        out[key] = [vendor, level]

    path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                        "oui_camera.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=0, sort_keys=True)

    high = sum(1 for v in out.values() if v[1] == "HIGH")
    med = sum(1 for v in out.values() if v[1] == "MED")
    print(f"✅ 生成 {path}")
    print(f"   共 {len(out)} 条摄像头/监控厂商 OUI（高危 {high} · 注意 {med}）")
    print("   scan.py 下次启动会自动加载。")


if __name__ == "__main__":
    main()
