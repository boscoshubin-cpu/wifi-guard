#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WiFi Guard —— 独立窗口版图形界面 (macOS / Windows, tkinter)，支持中英文切换。

用法:
    python3 app.py
"""

import os
import sys

IS_WINDOWS = sys.platform.startswith("win")
IS_MACOS = sys.platform == "darwin"

if IS_MACOS:
    # 抑制 macOS 上 Tk(CoreFoundation) 与后台线程调用外部命令时的 fork 警告
    os.environ.setdefault("OBJC_DISABLE_INITIALIZE_FORK_SAFETY", "YES")

import json
import threading
import time
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor, as_completed
from tkinter import ttk, messagebox

import scan

# 记住用户偏好（语言、联网开关），存到用户目录，下次打开自动恢复
CONFIG_PATH = os.path.expanduser("~/.wifiguard.json")


def load_config():
    try:
        with open(CONFIG_PATH, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f)
    except Exception:
        pass

BG = "#0d1117"
CARD = "#161b22"
LINE = "#30363d"
FG = "#e6edf3"
SUB = "#8b949e"
BLUE = "#1f6feb"
RED = "#f85149"
YELLOW = "#e3b341"
GREEN = "#3fb950"
FONT = "PingFang SC" if IS_MACOS else ("Microsoft YaHei UI" if IS_WINDOWS
                                       else "Noto Sans CJK SC")
# "pointinghand" 是 macOS Aqua 专属光标名，Windows/Linux 上会报错；
# "hand2" 是 Tk 标准跨平台指针光标，三端都能用
HAND_CURSOR = "pointinghand" if IS_MACOS else "hand2"

ROW_BG = {"HIGH": "#3a1d1d", "MED": "#3a331a", "OK": CARD}

# ---------------------------------------------------------------------------
# 中英文文案表。带 {占位} 的用 .format() 填充。
# ---------------------------------------------------------------------------
STRINGS = {
    "zh": {
        "window_title": "WiFi Guard · 防偷拍设备扫描",
        "subtitle": "酒店防偷拍 · 局域网设备扫描",
        "btn_scan": "扫描局域网设备",
        "btn_wifi": "扫描周边热点",
        "mon_off": "实时监控：关",
        "mon_on": "实时监控：开",
        "chk_online": "联网查询厂商（更准）",
        "lang_btn": "EN",
        "stat_idle": "点击上方按钮开始扫描",
        "section_overview": "网络概览",
        "section_devices": "已发现设备",
        "metric_total": "设备总数",
        "metric_high": "高危设备",
        "metric_med": "需要核实",
        "metric_ok": "正常设备",
        "status_ready": "系统就绪",
        "col_ip": "IP 地址", "col_mac": "MAC 地址",
        "col_name": "设备名 / 厂商", "col_risk": "风险",
        "risk_HIGH": "⚠️ 高危", "risk_MED": "⚠️ 注意", "risk_OK": "正常",
        "unknown_device": "(未知设备)", "unknown_vendor": "未知厂商",
        "scanning": "正在探测网段内设备，约 10–20 秒…",
        "scan_fail": "扫描失败",
        "meta": "本机 {ip} ({iface}) · 网段 {net}   ",
        "summary": "共 {n} 台设备 —— 高危 {h} · 注意 {m} · 正常 {o}",
        "verify": "   ⚠️ 请核实可疑设备",
        "clean": "   ✅ 无明显可疑",
        "no_devices": "未发现其他设备（可能开启了客户端隔离），请点「扫描周边热点」",
        "mdns_cam": "⚠️ mDNS 发现摄像头相关服务: {svc}",
        "mon_stopped": "已停止实时监控",
        "mon_hint": ("实时监控中：每 {s} 秒重扫，设备名/厂商查到即刷新，"
                     "新设备接入自动出现，离线设备标灰。"),
        "mon_meta": ("🟢 监控中 · {ip} ({iface}) · 网段 {net} · "
                     "在线 {n} 台 · {t} 刷新"),
        "offline": "  (已离线)",
        "basis": "判定依据: {r}",
        "no_flag": "{ip} · {mac} · {vendor} · 未见可疑特征",
        "wifi_scanning": "正在扫描周边 WiFi 热点…",
        "scan_done": "扫描完成",
        "wifi_msgbox_title": "周边热点",
        "wifi_win_title": "周边 WiFi 热点",
        "wifi_header": "📡 周边 WiFi 热点（共 {n} 个）",
        "wifi_suspect": "⚠️ 疑似摄像头热点: {s}",
        "wifi_clean": "✅ 未发现名称可疑的热点",
        "wifi_all": "全部热点:",
        "tip": ("⚠️ 可疑≠一定偷拍：智能电视/音箱/门锁也可能被标记，需结合房间实物排查。"
                "酒店 WiFi 常开客户端隔离，扫不到别人设备属正常，请改点「扫描周边热点」。"
                "软件查不到插卡不联网的偷拍设备——务必配合关灯用手机镜头扫红外亮点、查针孔小孔。"),
    },
    "en": {
        "window_title": "WiFi Guard · Anti-Spy Scanner",
        "subtitle": "Hotel Anti-Spy · LAN Device Scanner",
        "btn_scan": "Scan LAN Devices",
        "btn_wifi": "Scan Nearby WiFi",
        "mon_off": "Live Monitor: Off",
        "mon_on": "Live Monitor: On",
        "chk_online": "Online vendor lookup",
        "lang_btn": "中",
        "stat_idle": "Click a button above to start scanning",
        "section_overview": "NETWORK OVERVIEW",
        "section_devices": "DISCOVERED DEVICES",
        "metric_total": "TOTAL DEVICES",
        "metric_high": "HIGH RISK",
        "metric_med": "REVIEW",
        "metric_ok": "NORMAL",
        "status_ready": "SYSTEM READY",
        "col_ip": "IP Address", "col_mac": "MAC Address",
        "col_name": "Device / Vendor", "col_risk": "Risk",
        "risk_HIGH": "⚠️ High", "risk_MED": "⚠️ Warn", "risk_OK": "OK",
        "unknown_device": "(Unknown device)", "unknown_vendor": "Unknown vendor",
        "scanning": "Probing devices on the subnet, ~10–20s…",
        "scan_fail": "Scan failed",
        "meta": "This Mac {ip} ({iface}) · Subnet {net}   ",
        "summary": "{n} devices — High {h} · Warn {m} · OK {o}",
        "verify": "   ⚠️ Please verify suspicious devices",
        "clean": "   ✅ Nothing obviously suspicious",
        "no_devices": ("No other devices found (client isolation may be on). "
                       "Try “Scan Nearby WiFi”."),
        "mdns_cam": "⚠️ mDNS found camera-related services: {svc}",
        "mon_stopped": "Live monitor stopped",
        "mon_hint": ("Live monitoring: rescans every {s}s, names/vendors refresh "
                     "as resolved, new devices appear, offline ones greyed out."),
        "mon_meta": ("🟢 Monitoring · {ip} ({iface}) · Subnet {net} · "
                     "{n} online · refreshed {t}"),
        "offline": "  (offline)",
        "basis": "Basis: {r}",
        "no_flag": "{ip} · {mac} · {vendor} · no suspicious traits",
        "wifi_scanning": "Scanning nearby WiFi hotspots…",
        "scan_done": "Scan complete",
        "wifi_msgbox_title": "Nearby WiFi",
        "wifi_win_title": "Nearby WiFi Hotspots",
        "wifi_header": "📡 Nearby WiFi ({n} total)",
        "wifi_suspect": "⚠️ Suspected camera hotspots: {s}",
        "wifi_clean": "✅ No suspicious hotspot names",
        "wifi_all": "All hotspots:",
        "tip": ("⚠️ Suspicious ≠ definitely a spy cam: smart TVs/speakers/locks "
                "may be flagged too — cross-check with the room. Hotel WiFi often "
                "isolates clients, so not seeing others is normal — use “Scan "
                "Nearby WiFi”. Software can't find spy cams that record offline "
                "to a card — also kill the lights and scan for IR dots with your "
                "phone camera, and check for pinholes."),
    },
}


# 苹果设计风格按钮配色（深色模式强调色）：(常态, 悬停, 按下)
APPLE = {
    "primary":   ("#0A84FF", "#3D9BFF", "#0060DF"),   # 系统蓝，主操作
    "secondary": ("#3A3A3C", "#48484A", "#2C2C2E"),   # 中性灰
    "danger":    ("#FF453A", "#FF6961", "#D70015"),   # 系统红
}


class AppleButton(tk.Canvas):
    """Canvas 自绘的苹果风格圆角按钮：真正的圆角 + 强调色填充 + 悬停/按下反馈。"""

    def __init__(self, parent, text, command, kind="primary",
                 width=176, height=40, parentbg=BG):
        super().__init__(parent, width=width, height=height, bg=parentbg,
                         highlightthickness=0, bd=0, cursor=HAND_CURSOR)
        self._kind = kind
        self._cmd = command
        self._enabled = True
        self._hover = False
        self._rect = self._round_rect(1, 1, width - 1, height - 1, 12, fill="")
        self._label = self.create_text(width / 2, height / 2 + 1, text=text,
                                       fill="#ffffff", font=(FONT, 14, "bold"))
        self._paint()
        self.bind("<Button-1>", self._press)
        self.bind("<ButtonRelease-1>", self._release)
        self.bind("<Enter>", self._enter)
        self.bind("<Leave>", self._leave)

    def _round_rect(self, x1, y1, x2, y2, r, **kw):
        pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r,
               x2, y2 - r, x2, y2, x2 - r, y2, x1 + r, y2,
               x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
        return self.create_polygon(*pts, smooth=True, **kw)

    def _paint(self, state="normal"):
        if not self._enabled:
            self.itemconfig(self._rect, fill="#2b2b2e")
            self.itemconfig(self._label, fill="#636366")
            return
        base, hover, down = APPLE[self._kind]
        fill = down if state == "down" else (hover if self._hover else base)
        self.itemconfig(self._rect, fill=fill)
        self.itemconfig(self._label, fill="#ffffff")

    def _press(self, _):
        if self._enabled:
            self._paint("down")

    def _release(self, _):
        if self._enabled:
            self._paint()
            if self._cmd:
                self._cmd()

    def _enter(self, _):
        self._hover = True
        self._paint()

    def _leave(self, _):
        self._hover = False
        self._paint()

    def set_enabled(self, on):
        self._enabled = on
        self.config(cursor=HAND_CURSOR if on else "arrow")
        self._paint()

    def set_text(self, text):
        self.itemconfig(self._label, text=text)

    def set_kind(self, kind):
        self._kind = kind
        self._paint()


class App:
    def __init__(self, root):
        self.root = root
        self._cfg = load_config()
        self.lang = self._cfg.get("lang", "zh")
        self.online = tk.BooleanVar(value=self._cfg.get("online", True))
        self.monitoring = False
        self.interval = 6          # 实时监控刷新间隔(秒)
        self.by_mac = {}           # mac -> {"iid": ...}
        self._build()

    # ---------- i18n ----------
    def t(self, key, **kw):
        s = STRINGS[self.lang].get(key, key)
        return s.format(**kw) if kw else s

    def _risk(self, risk):
        return self.t("risk_" + risk)

    def _device_label(self, x):
        """拼设备显示名：友好名 + 厂商/型号。"""
        name = x.get("name", "")
        detail = x.get("vendor", "") or x.get("model", "")
        if name and detail and detail.lower() not in name.lower():
            return f"{name} / {detail}"
        return name or detail or self.t("unknown_device")

    def toggle_lang(self):
        self.lang = "en" if self.lang == "zh" else "zh"
        self._cfg["lang"] = self.lang
        save_config(self._cfg)
        self._apply_lang()

    def _save_online(self):
        self._cfg["online"] = self.online.get()
        save_config(self._cfg)

    def _apply_lang(self):
        self.root.title(self.t("window_title"))
        self.subtitle_lbl.config(text=self.t("subtitle"))
        self.scan_btn.set_text(self.t("btn_scan"))
        self.wifi_btn.set_text(self.t("btn_wifi"))
        self.mon_btn.set_text(self.t("mon_on") if self.monitoring
                              else self.t("mon_off"))
        self.chk.config(text=self.t("chk_online"))
        self.lang_btn.set_text(self.t("lang_btn"))
        for c in ("ip", "mac", "name", "risk"):
            self.tree.heading(c, text=self.t("col_" + c), anchor="w")
        self.tip_lbl.config(text=self.t("tip"))
        if not self.monitoring:
            self.nav_status.config(text="●  " + self.t("status_ready"))
        self.overview_lbl.config(text=self.t("section_overview"))
        self.devices_lbl.config(text=self.t("section_devices"))
        self.metric_labels["total"].config(text=self.t("metric_total"))
        self.metric_labels["high"].config(text=self.t("metric_high"))
        self.metric_labels["med"].config(text=self.t("metric_med"))
        self.metric_labels["ok"].config(text=self.t("metric_ok"))
        # 刷新已显示的行（风险标签、未知设备名随语言变）
        for iid in self.tree.get_children():
            x = self._rows.get(iid)
            if not x:
                continue
            self.tree.item(iid, values=(x["ip"], x["mac"],
                           self._device_label(x), self._risk(x["risk"])))
        if not self.monitoring:
            self.stat.config(text=self.t("stat_idle"), fg=SUB)
        self.detail.config(text="")

    # ---------- UI ----------
    def _build(self):
        r = self.root
        r.title(self.t("window_title"))
        r.geometry("1080x720")
        r.minsize(900, 620)
        r.configure(bg=BG)

        # Tesla-inspired shell: black navigation, quiet blue accents, generous spacing.
        nav = tk.Frame(r, bg="#111419", height=76,
                       highlightbackground="#242a33", highlightthickness=1)
        nav.pack(fill="x")
        nav.pack_propagate(False)
        brand = tk.Frame(nav, bg="#111419")
        brand.pack(side="left", padx=(28, 18))
        tk.Label(brand, text="W", bg="#111419", fg="#ffffff",
                 font=("Helvetica", 20, "bold")).pack(side="left", padx=(0, 12))
        box = tk.Frame(brand, bg="#111419")
        box.pack(side="left")
        tk.Label(box, text="WiFi Guard", bg="#111419", fg="#ffffff",
                 font=(FONT, 18, "bold")).pack(anchor="w")
        self.subtitle_lbl = tk.Label(box, text=self.t("subtitle"), bg="#111419",
                                     fg="#7d8795", font=(FONT, 10))
        self.subtitle_lbl.pack(anchor="w")
        self.nav_status = tk.Label(nav, text="●  " + self.t("status_ready"),
                                   bg="#111419", fg="#65d9a6", font=(FONT, 10))
        self.nav_status.pack(side="right", padx=(0, 20))

        # Action rail
        bar = tk.Frame(r, bg=BG)
        bar.pack(fill="x", padx=30, pady=(24, 12))
        self.scan_btn = AppleButton(bar, self.t("btn_scan"), self.scan_lan,
                                    "primary", width=190, height=42, parentbg=BG)
        self.scan_btn.pack(side="left")
        self.wifi_btn = AppleButton(bar, self.t("btn_wifi"), self.scan_wifi,
                                    "secondary", width=176, height=42, parentbg=BG)
        self.wifi_btn.pack(side="left", padx=10)
        self.mon_btn = AppleButton(bar, self.t("mon_off"), self.toggle_monitor,
                                   "secondary", width=158, height=42, parentbg=BG)
        self.mon_btn.pack(side="left", padx=(0, 14))
        self.lang_btn = AppleButton(bar, self.t("lang_btn"), self.toggle_lang,
                                    "secondary", width=52, height=42, parentbg=BG)
        self.lang_btn.pack(side="right")
        self.chk = tk.Checkbutton(bar, text=self.t("chk_online"),
                                  variable=self.online, command=self._save_online,
                                  bg=BG, fg=SUB, font=(FONT, 12), selectcolor=CARD,
                                  activebackground=BG, activeforeground=FG,
                                  bd=0, highlightthickness=0)
        self.chk.pack(side="left", padx=4)

        # Overview heading and status line
        self.overview_lbl = tk.Label(r, text=self.t("section_overview"), bg=BG,
                                     fg="#7d8795", font=(FONT, 10, "bold"),
                                     anchor="w")
        self.overview_lbl.pack(fill="x", padx=30, pady=(6, 10))
        self.stat = tk.Label(r, text=self.t("stat_idle"), bg=BG, fg=SUB,
                             font=(FONT, 11), anchor="w")
        self.stat.pack(fill="x", padx=30, pady=(0, 12))

        # Metric cards
        metrics = tk.Frame(r, bg=BG)
        metrics.pack(fill="x", padx=30, pady=(0, 24))
        self.metric_values = {}
        self.metric_labels = {}
        metric_specs = [("total", "#4da3ff"), ("high", "#ff5c64"),
                        ("med", "#f2b84b"), ("ok", "#63d6a0")]
        for key, accent in metric_specs:
            card = tk.Frame(metrics, bg="#15191f", height=84,
                            highlightbackground="#252c35", highlightthickness=1)
            card.pack(side="left", fill="x", expand=True, padx=(0, 10))
            card.pack_propagate(False)
            stripe = tk.Frame(card, bg=accent, width=4)
            stripe.pack(side="left", fill="y")
            inside = tk.Frame(card, bg="#15191f")
            inside.pack(fill="both", expand=True, padx=16, pady=12)
            value = tk.Label(inside, text="—", bg="#15191f", fg="#f4f7fb",
                             font=("Helvetica", 22, "bold"), anchor="w")
            value.pack(anchor="w")
            label = tk.Label(inside, text=self.t("metric_" + key),
                             bg="#15191f", fg="#7d8795", font=(FONT, 9),
                             anchor="w")
            label.pack(anchor="w")
            self.metric_values[key] = value
            self.metric_labels[key] = label

        # Devices panel
        panel_head = tk.Frame(r, bg=BG)
        panel_head.pack(fill="x", padx=30, pady=(0, 10))
        self.devices_lbl = tk.Label(panel_head, text=self.t("section_devices"),
                                    bg=BG, fg="#7d8795", font=(FONT, 10, "bold"),
                                    anchor="w")
        self.devices_lbl.pack(side="left")
        tk.Label(panel_head, text="LIVE NETWORK INVENTORY", bg=BG, fg="#4d5867",
                 font=("Helvetica", 8, "bold")).pack(side="right")

        wrap = tk.Frame(r, bg="#15191f", highlightbackground="#252c35",
                        highlightthickness=1)
        wrap.pack(fill="both", expand=True, padx=30)
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("Treeview", background="#15191f", fieldbackground="#15191f",
                        foreground=FG, rowheight=34, borderwidth=0,
                        font=(FONT, 11), relief="flat")
        style.configure("Treeview.Heading", background="#1b2028",
                        foreground="#8792a2", font=(FONT, 10, "bold"),
                        borderwidth=0, relief="flat", padding=(8, 10))
        style.map("Treeview", background=[("selected", "#214c78")],
                  foreground=[("selected", "#ffffff")])

        cols = ("ip", "mac", "name", "risk")
        self.tree = ttk.Treeview(wrap, columns=cols, show="headings")
        widths = {"ip": 150, "mac": 180, "name": 390, "risk": 110}
        for c in cols:
            self.tree.heading(c, text=self.t("col_" + c), anchor="w")
            self.tree.column(c, width=widths[c], anchor="w")
        for risk, bg in ROW_BG.items():
            fg = {"HIGH": "#ffb3ae", "MED": "#f0d58a", "OK": FG}[risk]
            self.tree.tag_configure(risk, background=bg, foreground=fg)
        self.tree.tag_configure("GONE", background=BG, foreground="#6e7681")
        sb = ttk.Scrollbar(wrap, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        # 判定依据 / 详情
        self.detail = tk.Label(r, text="", bg=BG, fg=YELLOW,
                               font=(FONT, 12), anchor="w", wraplength=820,
                               justify="left")
        self.detail.pack(fill="x", padx=30, pady=(10, 2))

        # 底部提示
        self.tip_lbl = tk.Label(r, text=self.t("tip"), bg=CARD, fg=SUB,
                                font=(FONT, 10), wraplength=1020, justify="left",
                                anchor="w", padx=14, pady=10)
        self.tip_lbl.pack(fill="x", padx=30, pady=(10, 20))

        self._rows = {}  # iid -> device dict

    # ---------- 扫描 ----------
    def _busy(self, on):
        self.scan_btn.set_enabled(not on)
        self.wifi_btn.set_enabled(not on)

    def _set_metrics(self, total=0, high=0, med=0, ok=0):
        """Update the four quiet status cards without changing scan behavior."""
        if not hasattr(self, "metric_values"):
            return
        for key, value in (("total", total), ("high", high),
                           ("med", med), ("ok", ok)):
            self.metric_values[key].config(text=str(value))

    def scan_lan(self):
        self._busy(True)
        self.detail.config(text="")
        self.stat.config(text=self.t("scanning"), fg=BLUE)
        self.nav_status.config(text="●  " + self.t("scanning"), fg=BLUE)
        for i in self.tree.get_children():
            self.tree.delete(i)
        self._rows.clear()
        online = self.online.get()
        threading.Thread(target=self._do_lan, args=(online,),
                         daemon=True).start()

    def _do_lan(self, online):
        try:
            data = scan.collect_devices(online=online)
        except Exception as e:
            data = {"ok": False, "error": str(e)}
        self.root.after(0, self._render_lan, data)

    def _render_lan(self, d):
        self._busy(False)
        if not d.get("ok"):
            self.stat.config(text="✗ " + d.get("error", self.t("scan_fail")),
                             fg=RED)
            return
        devs = d.get("devices", [])
        high = sum(1 for x in devs if x["risk"] == "HIGH")
        med = sum(1 for x in devs if x["risk"] == "MED")
        self._set_metrics(len(devs), high, med, len(devs) - high - med)
        self.nav_status.config(text="●  " + self.t("status_ready"), fg="#65d9a6")
        meta = self.t("meta", ip=d["myip"], iface=d["iface"], net=d["net"])
        summary = self.t("summary", n=len(devs), h=high, m=med,
                         o=len(devs) - high - med)
        if not devs:
            self.stat.config(text=meta + self.t("no_devices"), fg=YELLOW)
            return
        if high or med:
            self.stat.config(text=meta + summary + self.t("verify"),
                             fg=RED if high else YELLOW)
        else:
            self.stat.config(text=meta + summary + self.t("clean"), fg=GREEN)
        for x in devs:
            iid = self.tree.insert(
                "", "end", tags=(x["risk"],),
                values=(x["ip"], x["mac"], self._device_label(x),
                        self._risk(x["risk"])))
            self._rows[iid] = x
        cam = d.get("mdns_cam") or []
        if cam:
            self.detail.config(text=self.t("mdns_cam", svc=", ".join(cam)))

    # ---------- 实时监控 ----------
    def toggle_monitor(self):
        if self.monitoring:
            self.monitoring = False
            self.mon_btn.set_text(self.t("mon_off"))
            self.mon_btn.set_kind("secondary")
            self.scan_btn.set_enabled(True)
            self.wifi_btn.set_enabled(True)
            self.stat.config(text=self.t("mon_stopped"), fg=SUB)
            self.nav_status.config(text="●  " + self.t("status_ready"), fg="#65d9a6")
            return
        for i in self.tree.get_children():
            self.tree.delete(i)
        self.by_mac.clear()
        self._rows.clear()
        self.monitoring = True
        self.mon_btn.set_text(self.t("mon_on"))
        self.mon_btn.set_kind("danger")
        self.scan_btn.set_enabled(False)
        self.wifi_btn.set_enabled(False)
        self.detail.config(text=self.t("mon_hint", s=self.interval), fg=BLUE)
        self.nav_status.config(text="●  " + self.t("mon_on"), fg="#ff6b70")
        threading.Thread(target=self._monitor_loop, daemon=True).start()

    def _monitor_loop(self):
        online = self.online.get()
        while self.monitoring:
            meta, arp = scan.discover()
            if not self.monitoring:
                break
            if not meta.get("ok"):
                self.root.after(0, lambda m=meta: self.stat.config(
                    text="✗ " + m.get("error", ""), fg=RED))
                break
            self.root.after(0, self._mon_meta, meta, len(arp))
            if arp:
                hints, _ = scan.collect_hostnames(timeout=2.0)
                with ThreadPoolExecutor(max_workers=16) as ex:
                    futs = {ex.submit(scan.enrich_device, ip, mac, online,
                                      hints.get(ip)): mac
                            for ip, mac in arp.items()}
                    for fut in as_completed(futs):
                        if not self.monitoring:
                            break
                        try:
                            dev = fut.result()
                        except Exception:
                            continue
                        self.root.after(0, self._mon_upsert, dev)
                self.root.after(0, self._mon_mark_gone, set(arp.values()))
            for _ in range(self.interval * 10):
                if not self.monitoring:
                    break
                time.sleep(0.1)

    def _mon_meta(self, meta, n):
        self.stat.config(text=self.t("mon_meta", ip=meta["myip"],
                         iface=meta["iface"], net=meta["net"], n=n,
                         t=time.strftime("%H:%M:%S")), fg=GREEN)
        high = sum(1 for x in self._rows.values() if x.get("risk") == "HIGH")
        med = sum(1 for x in self._rows.values() if x.get("risk") == "MED")
        self._set_metrics(n, high, med, max(0, n - high - med))

    def _mon_upsert(self, dev):
        mac = dev["mac"]
        vals = (dev["ip"], mac, self._device_label(dev),
                self._risk(dev["risk"]))
        rec = self.by_mac.get(mac)
        if rec and self.tree.exists(rec["iid"]):
            iid = rec["iid"]
            self.tree.item(iid, values=vals, tags=(dev["risk"],))
        else:
            iid = self.tree.insert("", "end", tags=(dev["risk"],), values=vals)
            self.by_mac[mac] = {"iid": iid}
        self._rows[iid] = dev
        online = len(self.by_mac)
        high = sum(1 for x in self._rows.values() if x.get("risk") == "HIGH")
        med = sum(1 for x in self._rows.values() if x.get("risk") == "MED")
        self._set_metrics(online, high, med, max(0, online - high - med))

    def _mon_mark_gone(self, present):
        off_zh, off_en = "  (已离线)", "  (offline)"
        for mac, rec in self.by_mac.items():
            iid = rec["iid"]
            if not self.tree.exists(iid) or mac in present:
                continue
            vals = list(self.tree.item(iid, "values"))
            base = vals[2].replace(off_zh, "").replace(off_en, "")
            vals[2] = base + self.t("offline")
            self.tree.item(iid, values=vals, tags=("GONE",))

    def _on_select(self, _):
        sel = self.tree.selection()
        if not sel:
            return
        x = self._rows.get(sel[0])
        if not x:
            return
        if x["risk"] != "OK" and x.get("reasons"):
            self.detail.config(text=self.t("basis", r=", ".join(x["reasons"])),
                               fg=RED if x["risk"] == "HIGH" else YELLOW)
        else:
            self.detail.config(text=self.t("no_flag", ip=x["ip"], mac=x["mac"],
                               vendor=x["vendor"] or self.t("unknown_vendor")),
                               fg=SUB)

    def scan_wifi(self):
        self._busy(True)
        self.stat.config(text=self.t("wifi_scanning"), fg=BLUE)
        threading.Thread(target=self._do_wifi, daemon=True).start()

    def _do_wifi(self):
        try:
            data = scan.collect_wifi()
        except Exception as e:
            data = {"ok": False, "error": str(e)}
        self.root.after(0, self._render_wifi, data)

    def _render_wifi(self, d):
        self._busy(False)
        self.stat.config(text=self.t("scan_done"), fg=SUB)
        if not d.get("ok"):
            messagebox.showwarning(self.t("wifi_msgbox_title"),
                                   d.get("error", self.t("scan_fail")))
            return
        self._wifi_window(d)

    def _wifi_window(self, d):
        w = tk.Toplevel(self.root)
        w.title(self.t("wifi_win_title"))
        w.geometry("460x520")
        w.configure(bg=BG)
        tk.Label(w, text=self.t("wifi_header", n=d["total"]), bg=BG, fg=FG,
                 font=(FONT, 15, "bold")).pack(pady=(16, 8), padx=16, anchor="w")
        hits = d.get("hits") or []
        if hits:
            tk.Label(w, text=self.t("wifi_suspect", s=", ".join(hits)), bg=BG,
                     fg=RED, font=(FONT, 13, "bold"), wraplength=420,
                     justify="left").pack(padx=16, anchor="w")
        else:
            tk.Label(w, text=self.t("wifi_clean"), bg=BG, fg=GREEN,
                     font=(FONT, 13)).pack(padx=16, anchor="w")
        tk.Label(w, text=self.t("wifi_all"), bg=BG, fg=SUB,
                 font=(FONT, 12)).pack(padx=16, pady=(14, 4), anchor="w")
        txt = tk.Text(w, bg=CARD, fg=FG, font=(FONT, 13), relief="flat",
                      padx=12, pady=10, bd=0, highlightthickness=0)
        txt.pack(fill="both", expand=True, padx=16, pady=(0, 16))
        hset = set(hits)
        for s in d.get("ssids", []):
            mark = "  ⚠️" if s in hset else ""
            txt.insert("end", f"· {s}{mark}\n")
        txt.config(state="disabled")


def main():
    root = tk.Tk()
    app = App(root)

    def on_close():
        app.monitoring = False
        root.destroy()

    root.protocol("WM_DELETE_WINDOW", on_close)
    root.mainloop()


if __name__ == "__main__":
    main()
