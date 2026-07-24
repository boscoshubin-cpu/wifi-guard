#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
WiFi Guard —— 酒店防偷拍网络设备扫描工具 (macOS / Windows)

功能：
  1. 扫描当前 WiFi 局域网内所有联网设备
  2. 通过 MAC 地址识别设备厂商（内置常见摄像头/IoT 厂商库）
  3. 尝试获取设备名称（反向 DNS / mDNS Bonjour / SSDP / NetBIOS）
  4. 对可疑设备（摄像头、隐蔽 IoT 厂商）标红提示
  5. 可选：扫描周边 WiFi 热点，标记疑似摄像头自建热点

用法：
  python3 scan.py              # 扫描局域网设备（默认）
  python3 scan.py --online     # 额外联网查询未知 MAC 的厂商（更全但慢）
  python3 scan.py --wifi       # 额外扫描周边 WiFi 热点
  python3 scan.py --all        # 全部功能都开
"""

import concurrent.futures
import ipaddress
import json
import re
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request

IS_WINDOWS = sys.platform.startswith("win")
IS_MACOS = sys.platform == "darwin"

# Windows 上跑子进程默认会弹一个黑色控制台窗口，加这个 flag 抑制
_SUBPROC_FLAGS = {"creationflags": subprocess.CREATE_NO_WINDOW} if IS_WINDOWS else {}

# ---------------------------------------------------------------------------
# 常见「隐藏摄像头 / 偷拍 / 可疑 IoT」厂商 OUI 前缀库
# key = MAC 前 3 段(大写, 无分隔)，value = (厂商名, 风险等级)
# 风险: HIGH=常见摄像头厂商  MED=通用IoT/模组(摄像头常用)
# ---------------------------------------------------------------------------
SUSPECT_OUI = {
    # —— 摄像头 / 监控整机厂商 (HIGH) ——
    "BCAD01": ("Hikvision 海康威视", "HIGH"),
    "4CBD8F": ("Hikvision 海康威视", "HIGH"),
    "C0568D": ("Hikvision 海康威视", "HIGH"),
    "44A642": ("Hikvision 海康威视", "HIGH"),
    "18680B": ("Hikvision 海康威视", "HIGH"),
    "3CEF8C": ("Dahua 大华", "HIGH"),
    "90020A": ("Dahua 大华", "HIGH"),
    "E0509D": ("Dahua 大华", "HIGH"),
    "1C204C": ("Dahua 大华", "HIGH"),
    "001252": ("Foscam 摄像头", "HIGH"),
    "1CFD08": ("Wyze 摄像头", "HIGH"),
    "2CAA8E": ("Wyze 摄像头", "HIGH"),
    "50EC50": ("Reolink 摄像头", "HIGH"),
    "EC71DB": ("Reolink 摄像头", "HIGH"),
    "3C2C99": ("Reolink 摄像头", "HIGH"),
    "B0C554": ("D-Link 摄像头", "HIGH"),
    "747548": ("Arlo 摄像头", "HIGH"),
    "00408C": ("Axis 网络摄像头", "HIGH"),
    "ACCC8E": ("Axis 网络摄像头", "HIGH"),
    "00186E": ("Ubiquiti/监控", "MED"),
    "A4DA22": ("Google Nest 摄像头", "HIGH"),
    "6480D2": ("Xiaomi 小米/米家 摄像头", "HIGH"),
    "78D2AC": ("EZVIZ 萤石摄像头", "HIGH"),
    "D4F057": ("EZVIZ 萤石摄像头", "HIGH"),
    "F0B4D2": ("D-Link 摄像头", "HIGH"),
    "000E8F": ("Sercomm 摄像头模组", "HIGH"),
    "0C8268": ("TP-Link Tapo 摄像头", "HIGH"),

    # —— 摄像头常用 WiFi 模组厂商 (MED) —— 偷拍设备最爱用这些便宜模组
    "A020A6": ("Espressif ESP(WiFi模组)", "MED"),
    "246F28": ("Espressif ESP(WiFi模组)", "MED"),
    "3C71BF": ("Espressif ESP(WiFi模组)", "MED"),
    "807D3A": ("Espressif ESP(WiFi模组)", "MED"),
    "8CAAB5": ("Espressif ESP(WiFi模组)", "MED"),
    "24A160": ("Espressif ESP(WiFi模组)", "MED"),
    "5CCF7F": ("Espressif ESP(WiFi模组)", "MED"),
    "18FE34": ("Espressif ESP(WiFi模组)", "MED"),
    "600194": ("Espressif ESP(WiFi模组)", "MED"),
    "A4CF12": ("Espressif ESP(WiFi模组)", "MED"),
    "DC4F22": ("Espressif ESP(WiFi模组)", "MED"),
    "ACD074": ("Hangzhou(IoT模组)", "MED"),
    "AC83F3": ("Shenzhen(IoT模组)", "MED"),
    "10D561": ("Shenzhen(IoT模组)", "MED"),
    "34EA34": ("Hangzhou(IoT/摄像头)", "MED"),
    "68C63A": ("Espressif ESP(WiFi模组)", "MED"),
}

def _load_extra_oui():
    """加载同目录 oui_camera.json（由 update_oui.py 从真实 IEEE 库生成）。
    内置库优先（中文名更友好），大库只补充未收录的前缀。"""
    import os
    # PyInstaller --onefile 打包后，数据文件被解到 sys._MEIPASS 临时目录
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    path = os.path.join(base, "oui_camera.json")
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        return 0
    n = 0
    for k, v in data.items():
        key = k.upper()
        if key not in SUSPECT_OUI:
            SUSPECT_OUI[key] = (v[0], v[1])
            n += 1
    return n


EXTRA_OUI_LOADED = _load_extra_oui()


# 设备名 / 型号里出现这些关键词，判为可疑
SUSPECT_NAME_KW = [
    # 通用摄像头/监控术语
    "cam", "ipc", "ipcam", "camera", "webcam", "netcam", "wificam",
    "minicam", "dvr", "nvr", "surveillance", "spy", "recorder",
    "onvif", "doorbell", "babymonitor", "monitor",
    # 品牌 / 固件名
    "hik", "dahua", "foscam", "wyze", "reolink", "ezviz", "imou",
    "tapo", "vstarcam", "sricam", "wansview", "jooan", "escam",
    "hiseeu", "annke", "amcrest", "yoosee", "danale",
    # 酒店偷拍常见的廉价摄像头 App / 固件名（强信号）
    "v380", "xmeye", "icsee", "ycc365", "camhi", "iegeek", "a9cam",
    # WiFi 模组 / 摄像头 SoC（偷拍设备常用）
    "esp", "esp32", "esp8266", "goke", "anyka", "ingenic", "tuya",
]
# mDNS 服务类型里，摄像头/监控相关
SUSPECT_MDNS_SVC = ["_rtsp", "_axis-video", "_camera", "_dahua",
                    "_hikvision", "_onvif", "_dvr", "_nvr"]


def sh(cmd, timeout=8):
    """运行 shell 命令，返回 stdout 文本；出错返回空串。"""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True,
                           timeout=timeout, **_SUBPROC_FLAGS)
        return r.stdout
    except Exception:
        return ""


def _local_ip_via_udp():
    """不依赖任何外部命令，靠 UDP connect 的路由决策拿到本机出网 IP。"""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.settimeout(0.5)
        s.connect(("8.8.8.8", 80))     # 不会真的发包，只是决定走哪个网卡
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return None


def get_wifi_interface_and_subnet():
    """自动找到活动网卡与所在 /24 网段。返回 (iface, ip, [ip列表])。"""
    iface, ip = None, None
    if IS_MACOS:
        for name in ("en0", "en1", "en2"):
            out = sh(["ipconfig", "getifaddr", name]).strip()
            if out:
                iface, ip = name, out
                break
    elif IS_WINDOWS:
        ip = _local_ip_via_udp()
        if ip:
            # 从 `ipconfig` 输出里找出这个 IP 所在的适配器名字（仅用于展示）
            out = sh(["ipconfig"])
            iface = "Wi-Fi"
            block = ""
            for chunk in re.split(r"\r?\n\r?\n", out):
                if ip in chunk:
                    block = chunk
                    break
            m = re.search(r"^(.+?adapter (.+?)):\s*$", block, re.M)
            if m:
                iface = m.group(2).strip()
    else:
        ip = _local_ip_via_udp()
        iface = "eth0"
    if not ip:
        return None, None, []
    net = ipaddress.ip_network(ip + "/24", strict=False)
    hosts = [str(h) for h in net.hosts()]
    return iface, ip, hosts


def ping(host):
    """单次快速 ping，成功返回 host，失败返回 None（用于填充 ARP 表）。"""
    if IS_WINDOWS:
        cmd = ["ping", "-n", "1", "-w", "300", host]
    else:
        cmd = ["ping", "-c", "1", "-W", "300", host]
    r = subprocess.run(cmd, capture_output=True, **_SUBPROC_FLAGS)
    return host if r.returncode == 0 else None


def ping_sweep(hosts):
    """并发 ping 整个网段，唤起 ARP 缓存。"""
    alive = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=128) as ex:
        for res in ex.map(ping, hosts):
            if res:
                alive.append(res)
    return alive


def read_arp():
    """读取系统 ARP 表，返回 {ip: mac}。"""
    table = {}
    if IS_WINDOWS:
        out = sh(["arp", "-a"])
        # Windows 格式: "  192.168.1.1          aa-bb-cc-dd-ee-ff     dynamic"
        pairs = re.findall(
            r"(\d{1,3}(?:\.\d{1,3}){3})\s+([0-9a-fA-F]{2}(?:-[0-9a-fA-F]{2}){5})",
            out)
        raw = [(ip, mac.replace("-", ":")) for ip, mac in pairs]
    else:
        out = sh(["arp", "-a", "-n"])
        raw = [(m.group(1), m.group(2)) for m in
               re.finditer(r"\(([\d.]+)\) at ([0-9a-fA-F:]+)", out)]

    for ip, mac in raw:
        if mac.lower() in ("ff:ff:ff:ff:ff:ff", "(incomplete)"):
            continue
        # 过滤组播/广播地址（非真实设备）
        try:
            ipobj = ipaddress.ip_address(ip)
            if ipobj.is_multicast or ip.endswith(".255"):
                continue
        except ValueError:
            continue
        if mac.lower().startswith(("01:00:5e", "33:33", "ff:ff")):
            continue
        # 规范化 MAC，补零
        parts = mac.split(":")
        if len(parts) != 6:
            continue
        mac = ":".join(p.zfill(2) for p in parts).lower()
        table[ip] = mac
    return table


def oui_key(mac):
    return mac.replace(":", "").upper()[:6]


_vendor_cache = {}
_vendor_sem = threading.Semaphore(2)   # 遵守 macvendors 免费接口限速


def lookup_vendor_online(mac):
    """联网查询 MAC 厂商（macvendors.com 免费接口，带缓存 + 限速）。

    只缓存成功结果或「确认无记录(404)」；限流/网络错误不缓存，
    以便实时监控的下一轮把厂商补全。
    """
    key = oui_key(mac)
    if key in _vendor_cache:
        return _vendor_cache[key]
    with _vendor_sem:
        if key in _vendor_cache:       # 等锁期间可能已被别的线程填充
            return _vendor_cache[key]
        try:
            req = urllib.request.Request(
                "https://api.macvendors.com/" + mac,
                headers={"User-Agent": "wifi-guard"})
            with urllib.request.urlopen(req, timeout=5) as r:
                v = r.read().decode("utf-8", "ignore").strip()
                _vendor_cache[key] = v
                return v
        except urllib.error.HTTPError as e:
            if e.code == 404:          # 确认此 MAC 无厂商记录 → 缓存空
                _vendor_cache[key] = ""
            return ""                  # 429 限流等 → 不缓存，下轮重试
        except Exception:
            return ""                  # 网络错误 → 不缓存，下轮重试
        finally:
            time.sleep(0.4)


def resolve_reverse_dns(ip):
    try:
        return socket.gethostbyaddr(ip)[0]
    except Exception:
        return ""


def resolve_netbios(ip):
    """拿目标设备的 NetBIOS 名（Windows/部分 IoT 设备常见）。"""
    if IS_WINDOWS:
        out = sh(["nbtstat", "-A", ip], timeout=4)
        m = re.search(r"^\s*(\S+)\s+<00>\s+UNIQUE", out, re.M)
        return m.group(1) if m else ""
    if IS_MACOS:
        out = sh(["smbutil", "status", ip], timeout=4)
        m = re.search(r"Server:\s*(\S+)", out)
        return m.group(1) if m else ""
    return ""


def classify(mac, name, extra=""):
    """综合判定风险，返回 (vendor, risk, reasons[])。extra: 型号等附加文本。"""
    reasons = []
    risk = "OK"
    vendor = ""

    key = oui_key(mac)
    if key in SUSPECT_OUI:
        vendor, risk = SUSPECT_OUI[key]
        reasons.append(f"MAC厂商={vendor}")

    low = ((name or "") + " " + (extra or "")).lower()
    for kw in SUSPECT_NAME_KW:
        if kw in low:
            reasons.append(f"名称/型号含'{kw}'")
            if risk == "OK":
                risk = "MED"
            break

    return vendor, risk, reasons


RESET = "\033[0m"
RED = "\033[91m"
YELLOW = "\033[93m"
GREEN = "\033[92m"
BOLD = "\033[1m"
DIM = "\033[2m"


def color(risk):
    return {"HIGH": RED, "MED": YELLOW, "OK": GREEN}.get(risk, "")


def scan_lan(online=False):
    print(f"{BOLD}🔍 WiFi Guard —— 局域网设备扫描{RESET}\n")
    print("正在探测网段内的设备（约 10-20 秒）...\n")

    d = collect_devices(online=online)
    if not d["ok"]:
        print(f"{RED}{d['error']}{RESET}")
        return

    print(f"本机: {d['myip']} ({d['iface']})   网段: {d['net']}")
    devs = d["devices"]
    if not devs:
        print(f"{YELLOW}未发现其他设备。{RESET}")
        print(f"{DIM}（酒店 WiFi 常开启「客户端隔离」，看不到别人设备属正常，"
              f"此时请改用 --wifi 扫描周边热点。）{RESET}")
        return

    print(f"发现 {len(devs)} 台设备。\n")
    print(f"{BOLD}{'IP地址':<16}{'MAC地址':<19}{'设备名/厂商':<28}风险{RESET}")
    print("-" * 72)
    suspects = 0
    for x in devs:
        c = color(x["risk"])
        label = x["name"] or x["vendor"] or x.get("model") or "(未知设备)"
        if x["name"] and (x["vendor"] or x.get("model")):
            label = f"{x['name']} / {x['vendor'] or x.get('model')}"
        tag = {"HIGH": "⚠️高危", "MED": "⚠️注意", "OK": "正常"}[x["risk"]]
        print(f"{c}{x['ip']:<16}{x['mac']:<19}{label[:26]:<28}{tag}{RESET}")
        if x["reasons"] and x["risk"] != "OK":
            print(f"{DIM}   └ 判定依据: {', '.join(x['reasons'])}{RESET}")
        if x["risk"] in ("HIGH", "MED"):
            suspects += 1

    print("-" * 72)
    if suspects:
        print(f"\n{RED}{BOLD}⚠️  发现 {suspects} 台可疑设备，"
              f"建议逐一核实！{RESET}")
        print(f"{DIM}提示: 可疑不等于一定是偷拍设备——智能电视、音箱、"
              f"智能门锁也可能命中。请结合房间实际排查。{RESET}")
    else:
        print(f"\n{GREEN}✅ 未发现明显可疑的摄像头类设备。{RESET}")

    if d.get("mdns_cam"):
        print(f"\n{YELLOW}⚠️ mDNS 中发现摄像头相关服务: "
              f"{', '.join(d['mdns_cam'])}{RESET}")


def scan_wifi():
    """扫描周边 WiFi 热点，标记疑似摄像头自建热点。"""
    print(f"\n{BOLD}📡 扫描周边 WiFi 热点（排查自建热点型偷拍设备）{RESET}\n")
    d = collect_wifi()
    if not d["ok"]:
        print(f"{YELLOW}{d['error']}{RESET}")
        return
    print(f"共发现 {d['total']} 个 WiFi 热点。")
    if d["hits"]:
        print(f"{RED}⚠️ 疑似摄像头热点: {', '.join(d['hits'])}{RESET}")
    else:
        print(f"{GREEN}✅ 未发现名称可疑的热点。{RESET}")


# 联网厂商名里命中这些关键词 → 视为摄像头/可疑
CAM_VENDOR_KW = [
    "hikvision", "dahua", "camera", "webcam", "surveillance", "espressif",
    "reolink", "foscam", "axis", "ezviz", "imou", "uniview", "uniarch",
    "vivotek", "hanwha", "wisenet", "tiandy", "raysharp", "zmodo",
    "amcrest", "lorex", "swann", "annke", "wansview", "sricam", "vstarcam",
    "sannce", "hiseeu", "jooan", "escam", "milesight", "mobotix", "geovision",
    "dericam", "wyze", "arlo", "eufy", "wansview", "sercomm", "gwell",
    "tuya", "broadlink", "ingenic", "goke", "anyka", "fullhan",
    "tp-link", "hangzhou", "shenzhen",
]


# ---------------------------------------------------------------------------
# 设备名发现：SSDP/UPnP + mDNS/Bonjour（纯标准库，多播查询）
# ---------------------------------------------------------------------------

def probe_ssdp(timeout=2.0):
    """SSDP/UPnP 发现，返回 {ip: {name, model, vendor}}。
    覆盖智能电视、网络摄像头、NAS、路由器、游戏机等 UPnP 设备。"""
    msg = ("M-SEARCH * HTTP/1.1\r\n"
           "HOST: 239.255.255.250:1900\r\n"
           'MAN: "ssdp:discover"\r\n'
           "MX: 1\r\nST: ssdp:all\r\n\r\n").encode()
    locations = {}
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        s.settimeout(0.5)
        s.sendto(msg, ("239.255.255.250", 1900))
        s.sendto(msg, ("239.255.255.250", 1900))
        end = time.time() + timeout
        while time.time() < end:
            try:
                data, addr = s.recvfrom(2048)
            except socket.timeout:
                continue
            except OSError:
                break
            m = re.search(r"(?im)^LOCATION:\s*(\S+)", data.decode("utf-8", "ignore"))
            if m:
                locations.setdefault(addr[0], m.group(1).strip())
        s.close()
    except OSError:
        return {}

    result = {}

    def fetch(item):
        ip, url = item
        try:
            with urllib.request.urlopen(url, timeout=2) as r:
                xml = r.read().decode("utf-8", "ignore")
        except Exception:
            return ip, {}
        def tag(t):
            m = re.search(rf"<{t}>(.*?)</{t}>", xml, re.S | re.I)
            return re.sub(r"\s+", " ", m.group(1)).strip() if m else ""
        return ip, {"name": tag("friendlyName"), "model": tag("modelName"),
                    "vendor": tag("manufacturer")}

    if locations:
        with concurrent.futures.ThreadPoolExecutor(max_workers=16) as ex:
            for ip, info in ex.map(fetch, locations.items()):
                if info and any(info.values()):
                    result[ip] = info
    return result


def _read_name(data, off):
    """解析 DNS 报文中的域名（处理压缩指针），返回 (name, next_offset)。"""
    labels, jumped, start, guard = [], False, off, 0
    while off < len(data):
        length = data[off]
        if length == 0:
            off += 1
            break
        if length & 0xC0 == 0xC0:                     # 压缩指针
            if off + 1 >= len(data):
                break
            ptr = ((length & 0x3F) << 8) | data[off + 1]
            if not jumped:
                start = off + 2
            off, jumped = ptr, True
            guard += 1
            if guard > 64:
                break
            continue
        off += 1
        labels.append(data[off:off + length].decode("utf-8", "ignore"))
        off += length
    if not jumped:
        start = off
    return ".".join(labels), start


def _parse_mdns(data, ptrs, srv, a_recs):
    """解析一个 mDNS 响应包，填充 ptrs / srv / a_recs。"""
    try:
        _, _, qd, an, ns, ar = struct.unpack(">HHHHHH", data[:12])
    except struct.error:
        return
    off = 12
    for _ in range(qd):
        _, off = _read_name(data, off)
        off += 4
    for _ in range(an + ns + ar):
        name, off = _read_name(data, off)
        if off + 10 > len(data):
            return
        rtype, _rclass, _ttl, rdlen = struct.unpack(">HHIH", data[off:off + 10])
        off += 10
        rdata_off = off
        rd = data[off:off + rdlen]
        off += rdlen
        if rtype == 1 and rdlen == 4:                 # A 记录
            a_recs[name.rstrip(".")] = ".".join(str(b) for b in rd)
        elif rtype == 12:                             # PTR
            target, _ = _read_name(data, rdata_off)
            ptrs.append(target)
        elif rtype == 33 and rdlen >= 6:              # SRV
            target, _ = _read_name(data, rdata_off + 6)
            srv[name] = target.rstrip(".")


def probe_mdns(timeout=2.0):
    """mDNS/Bonjour 发现，纯标准库多播查询（macOS/Windows/Linux 通用）。
    返回 (host_info, service_types)：
      host_info: {ip: {name}}，覆盖 Apple 设备、Chromecast、打印机、音箱等
      service_types: 网络上出现过的服务/实例名字符串集合，用于摄像头相关
                     服务判定（如 "_rtsp._tcp.local"），替代旧版对 macOS
                     专属 dns-sd 命令行工具的依赖。"""
    services = [
        "_services._dns-sd._udp.local", "_device-info._tcp.local",
        "_airplay._tcp.local", "_raop._tcp.local", "_googlecast._tcp.local",
        "_spotify-connect._tcp.local", "_sonos._tcp.local",
        "_printer._tcp.local", "_ipp._tcp.local", "_http._tcp.local",
        "_rtsp._tcp.local", "_homekit._tcp.local", "_hap._tcp.local",
        "_amzn-wplay._tcp.local", "_miio._udp.local", "_dahua._tcp.local",
        "_smb._tcp.local", "_workstation._tcp.local",
    ]

    def enc(n):
        return b"".join(bytes([len(p)]) + p.encode() for p in n.split(".")) + b"\x00"

    header = struct.pack(">HHHHHH", 0, 0, len(services), 0, 0, 0)
    # PTR(12), QU + IN(0x8001) → 请求设备单播回复到本端口
    body = b"".join(enc(s) + struct.pack(">HH", 12, 0x8001) for s in services)
    pkt = header + body

    ptrs, srv, a_recs = [], {}, {}
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
        s.settimeout(0.5)
        s.sendto(pkt, ("224.0.0.251", 5353))
        s.sendto(pkt, ("224.0.0.251", 5353))
        end = time.time() + timeout
        while time.time() < end:
            try:
                data, _ = s.recvfrom(4096)
            except socket.timeout:
                continue
            except OSError:
                break
            _parse_mdns(data, ptrs, srv, a_recs)
        s.close()
    except OSError:
        return {}, set()

    result = {}
    # A 记录的主机名作为兜底名（去掉 .local 后缀）
    for host, ip in a_recs.items():
        nm = host[:-6] if host.lower().endswith(".local") else host
        if nm:
            result.setdefault(ip, {})["name"] = nm
    # PTR → SRV → A 链条得到的「实例友好名」优先覆盖
    for inst in ptrs:
        host = srv.get(inst)
        if not host:
            continue
        ip = a_recs.get(host)
        if not ip:
            continue
        friendly = inst.split("._")[0].strip()
        # AirPlay/RAOP 实例名常是 "MAC@真实名"，去掉 MAC 前缀
        if re.match(r"^[0-9A-Fa-f]{12}@", friendly):
            friendly = friendly.split("@", 1)[1]
        if friendly:
            result.setdefault(ip, {})["name"] = friendly
    return result, set(ptrs)


def collect_hostnames(timeout=2.0):
    """并行跑 SSDP + mDNS，返回 (hints, mdns_service_types)。
    hints: {ip: {name, model, vendor}}
    mdns_service_types: 网络上出现的 mDNS 服务/实例名集合"""
    merged = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=2) as ex:
        f_mdns = ex.submit(probe_mdns, timeout)
        f_ssdp = ex.submit(probe_ssdp, timeout)
        mdns, service_types = f_mdns.result()
        ssdp = f_ssdp.result()
    for ip, d in mdns.items():
        merged.setdefault(ip, {}).update({k: v for k, v in d.items() if v})
    for ip, d in ssdp.items():          # SSDP friendlyName 更友好，优先
        r = merged.setdefault(ip, {})
        for k in ("model", "vendor"):
            if d.get(k) and not r.get(k):
                r[k] = d[k]
        if d.get("name"):
            r["name"] = d["name"]
    return merged, service_types


def find_camera_mdns_services(service_types):
    """从 mDNS 服务类型集合里挑出摄像头/监控相关的。"""
    return sorted(s for s in service_types
                  if any(k in s for k in SUSPECT_MDNS_SVC))


def discover():
    """快速发现网段内设备，返回 (meta, {ip: mac})；不含名称/厂商解析。"""
    iface, myip, hosts = get_wifi_interface_and_subnet()
    if not myip:
        return ({"ok": False,
                 "error": "未检测到活动的 WiFi 连接，请先连上酒店 WiFi。"}, {})
    net = ipaddress.ip_network(myip + "/24", strict=False)
    ping_sweep(hosts)
    arp = read_arp()
    arp.pop(myip, None)
    return ({"ok": True, "myip": myip, "iface": iface, "net": str(net)}, arp)


def enrich_device(ip, mac, online=False, hint=None):
    """解析单台设备的名称、厂商与风险，返回设备 dict。可被反复调用。

    hint: 来自 collect_hostnames() 的 {name, model, vendor}（mDNS/SSDP 结果）。
    名称优先级：mDNS/SSDP 友好名 > 反向DNS > NetBIOS。
    """
    hint = hint or {}
    hname = hint.get("name", "")
    model = hint.get("model", "")
    name = hname or resolve_reverse_dns(ip) or resolve_netbios(ip)

    vendor, risk, reasons = classify(mac, name, model)
    if not vendor and hint.get("vendor"):
        vendor = hint["vendor"]
    if online:
        v = lookup_vendor_online(mac)
        if v:
            if not vendor:
                vendor = v
            if any(k in v.lower() for k in CAM_VENDOR_KW):
                if risk == "OK":
                    risk = "MED"
                reasons.append(f"厂商={v}")
    return {"ip": ip, "mac": mac, "name": name, "vendor": vendor,
            "model": model, "risk": risk, "reasons": reasons}


def collect_devices(online=False):
    """一次性完整扫描（发现 + 逐台解析），供网页版/命令行共用。"""
    meta, arp = discover()
    if not meta["ok"]:
        return meta

    hints, mdns_types = collect_hostnames(timeout=2.5)
    cam_svc = find_camera_mdns_services(mdns_types)

    devices = []
    if arp:
        with concurrent.futures.ThreadPoolExecutor(max_workers=32) as ex:
            futs = [ex.submit(enrich_device, ip, mac, online, hints.get(ip))
                    for ip, mac in arp.items()]
            devices = [f.result() for f in futs]
    order = {"HIGH": 0, "MED": 1, "OK": 2}
    devices.sort(key=lambda d: (order.get(d["risk"], 3), d["ip"]))

    return {"ok": True, "myip": meta["myip"], "iface": meta["iface"],
            "net": meta["net"], "devices": devices, "mdns_cam": cam_svc}


SUSPECT_SSID_KW = ["cam", "ipc", "esp", "spy", "dvr", "hidden", "ai-",
                   "recorder"]


def _wifi_ssids_macos():
    # 新版 macOS 移除了 airport，改用 wdutil / system_profiler
    out = sh(["system_profiler", "SPAirPortDataType"], timeout=20)
    if "Other Local Wi-Fi Networks" not in out and \
       "Current Network" not in out:
        return None, ("无法读取周边 WiFi 列表（新版 macOS 限制，"
                      "可能需要定位权限）。请改用手机 WiFi 列表手动查看。")
    raw = re.findall(r"^\s{12,}([^\n:]+):\s*$", out, re.M)
    ssids, seen = [], set()
    for s in raw:
        s = s.strip()
        if not s or s in seen or s in ("PHY Mode", "Channel", "Security"):
            continue
        seen.add(s)
        ssids.append(s)
    return ssids, None


def _wifi_ssids_windows():
    out = sh(["netsh", "wlan", "show", "networks"], timeout=20)
    if "SSID" not in out:
        return None, ("无法读取周边 WiFi 列表（可能未开启 WLAN 服务，"
                      "或该电脑没有 WiFi 网卡）。请改用手机 WiFi 列表手动查看。")
    raw = re.findall(r"^SSID\s+\d+\s*:\s*(.*)$", out, re.M)
    ssids, seen = [], set()
    for s in raw:
        s = s.strip()
        if not s or s in seen:
            continue
        seen.add(s)
        ssids.append(s)
    return ssids, None


def collect_wifi():
    """返回结构化的周边 WiFi 热点扫描结果。"""
    if IS_WINDOWS:
        ssids, err = _wifi_ssids_windows()
    elif IS_MACOS:
        ssids, err = _wifi_ssids_macos()
    else:
        ssids, err = None, "当前系统暂不支持周边 WiFi 扫描。"
    if ssids is None:
        return {"ok": False, "error": err}
    hits = [s for s in ssids
            if any(k in s.lower() for k in SUSPECT_SSID_KW)]
    return {"ok": True, "total": len(ssids), "ssids": ssids, "hits": hits}


def main():
    args = set(sys.argv[1:])
    online = "--online" in args or "--all" in args
    do_wifi = "--wifi" in args or "--all" in args

    if "--help" in args or "-h" in args:
        print(__doc__)
        return

    scan_lan(online=online)
    if do_wifi:
        scan_wifi()


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n已中断。")
