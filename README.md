<div align="center">

<img src="brand.png" width="120" alt="WiFi Guard"/>

# WiFi Guard

**酒店防偷拍网络扫描工具 · Hotel Anti-Spy Camera Scanner**

扫描同一 WiFi 下的联网设备，识别厂商与设备名，标记疑似隐藏摄像头/偷拍设备。

![platform](https://img.shields.io/badge/platform-macOS%20%7C%20Windows-black)
![python](https://img.shields.io/badge/python-3.9%2B-blue)
![license](https://img.shields.io/badge/license-MIT-green)
![deps](https://img.shields.io/badge/dependencies-none-brightgreen)

</div>

## ✨ 特性

- 🔍 **多协议设备发现** —— mDNS/Bonjour + SSDP/UPnP + 反向DNS + NetBIOS，尽量还原设备真实名字
- 📇 **600+ 摄像头厂商库** —— 基于 IEEE 官方数据自动生成，可一键更新（`update_oui.py`）
- 🔴 **实时监控** —— 每 6 秒自动重扫，新设备接入/离线实时反映，名称厂商逐轮补全
- 📡 **周边热点扫描** —— 揪出自建 WiFi 热点型偷拍设备
- 🌐 **中英双语** —— 一键切换并记住选择
- 🎨 原生 `.app` + 苹果风格界面，纯 Python 标准库，**零第三方依赖**

## 环境要求

**macOS**
- 用到系统自带的 `arp` / `ping` / `system_profiler` / `smbutil`
- Python 3.9+（macOS 自带，或 `brew install python`）
- 图形界面需要 Tk：`brew install python-tk`（命令行版 `scan.py` 不需要）

**Windows**
- 用到系统自带的 `arp` / `ping` / `netsh` / `nbtstat`
- Python 3.9+，去 [python.org](https://www.python.org/downloads/) 下载安装，
  **安装时务必勾选 "tcl/tk and IDLE"**（官方安装包默认已勾选，图形界面需要它）
- > Windows 版没有第三方 CI 环境验证，主要基于 Windows 系统命令的标准行为实现；
  > 如遇到问题欢迎提 [Issue](https://github.com/boscoshubin-cpu/wifi-guard/issues)。

## 快速开始

先连上要排查的 WiFi。

### macOS · 方式一：构建并双击 App（最推荐）

```bash
git clone https://github.com/boscoshubin-cpu/wifi-guard.git
cd wifi-guard
./build_app.sh          # 一键生成 WiFiGuard.app（仅用系统自带工具）
open WiFiGuard.app
```

之后可把 `WiFiGuard.app` 拖进「应用程序」文件夹。
首次打开若提示「无法验证开发者」：右键点 App → 选「打开」→ 再点「打开」即可
（本地自制、未经 Apple 公证，属正常）。

### macOS · 方式二：直接跑窗口版

```bash
python3 app.py          # 或双击 WiFiGuard.command
```

### Windows

```bat
git clone https://github.com/boscoshubin-cpu/wifi-guard.git
cd wifi-guard
WiFiGuard.bat
```

或直接双击 `WiFiGuard.bat`。首次弹出 Windows 防火墙提示时点**允许访问**
（局域网扫描需要收发广播/多播包，这是正常现象）。

想打包成不用装 Python 就能跑的独立 `WiFiGuard.exe`（可选，需要
[PyInstaller](https://pyinstaller.org/) 作为打包工具，不是运行时依赖）：

```bat
pip install pyinstaller
python build_exe.py
```

生成的 `dist\WiFiGuard.exe` 可以直接拷给别人用。

### 网页版界面（备选，会开浏览器；macOS / Windows 通用）

```bash
python3 gui.py    # 自动打开浏览器，结束按 Ctrl+C
```

### 命令行（macOS / Windows 通用）

```bash
python3 scan.py            # 基础：扫描局域网设备
python3 scan.py --online   # 联网查询未知 MAC 的厂商（更准，需联网，稍慢）
python3 scan.py --wifi     # 额外扫描周边 WiFi 热点（查自建热点型摄像头）
python3 scan.py --all      # 以上全开（推荐）
```

## 实时监控（独立窗口版）

点窗口里的 **🔴 实时监控** 按钮即可开启，效果：

- 每 6 秒自动重扫一次网段，无需手动点；
- 每台设备的**设备名 / 厂商查到就即时刷新那一行**（联网厂商会逐轮补全，越扫越全）；
- **新设备接入自动出现**在列表里；
- **离线设备标灰并注明「(已离线)」**，方便发现"时有时无"的可疑设备；
- 状态栏实时显示在线数量与刷新时间。

再点一次按钮即停止。适合放在房间里持续盯着看有没有陌生设备上线。

## 输出说明

| 风险标记 | 含义 |
|---------|------|
| ⚠️高危(红) | MAC 属于已知摄像头厂商（海康、大华、萤石、Wyze 等） |
| ⚠️注意(黄) | 用了摄像头常见的 WiFi 模组（ESP32 等），或设备名可疑 |
| 正常(绿) | 未命中可疑特征 |

## 重要提示（务必阅读）

1. **可疑 ≠ 一定是偷拍**：智能电视、音箱、扫地机、智能门锁也会被标黄/红。
   要结合房间里能看到的设备排除。
2. **酒店 WiFi 常开「客户端隔离」**：此时扫不到别人的设备属正常现象。
   偷拍设备若也连了这个 WiFi 同样会被隔离——这时请：
   - 改用 `--wifi` 排查「自建热点」型摄像头；
   - 或用手机热点，把可疑设备诱导连你的热点再扫。
3. **软件只是辅助**，网络扫描查不到「本地存储卡、不联网」的偷拍设备。

## 配合物理排查（软件之外）

- **关灯用手机摄像头**扫视烟感、路由器、插座、闹钟、装饰品——红外补光灯在
  手机镜头里会显示为紫/白亮点。
- 留意对着床、卫生间方向的**小孔**（针孔镜头）。
- 检查有异常发热、有细小指示灯的日用品。

## 原理

1. 自动识别本机网段 → 并发 ping 整个 /24 唤起 ARP 缓存
2. 读取 ARP 表得到所有设备的 IP+MAC
3. MAC 前 3 段（OUI）比对内置摄像头厂商库；`--online` 时联网补全
4. **多协议融合取设备名**（大幅提升覆盖率）：
   - **mDNS/Bonjour** —— Apple 设备、Chromecast、打印机、音箱、智能家居的友好名
   - **SSDP/UPnP** —— 智能电视、网络摄像头、NAS、路由器、游戏机的 friendlyName + 型号 + 厂商
   - **反向 DNS** —— 路由器登记了 DHCP 名的设备
   - **NetBIOS** —— Windows/SMB 设备计算机名
   - 优先级：友好名 > 反向DNS > NetBIOS；仍查不到才回退厂商/型号
5. 综合厂商 + 设备名 + 型号 + mDNS 服务类型做风险判定

## 摄像头厂商库（可更新，基于真实 IEEE 数据）

判定可疑靠 MAC 厂商比对。内置约 40 条常见摄像头厂商（带中文名），
另外打包了一份从 **Wireshark/IEEE 官方 OUI 数据库**自动筛选的大库
`oui_camera.json`（约 600 条摄像头/监控厂商），scan.py 启动时自动合并。

想更新到最新（新增厂商、去掉过时的）：

```bash
python3 update_oui.py     # 联网重新下载并生成 oui_camera.json
```

脚本用「摄像头术语 + 品牌名词边界匹配」筛选，避免把无关厂商误标。
生成后若要让 App 生效，把新的 `oui_camera.json` 复制进
`WiFiGuard.app/Contents/Resources/src/` 再重新打开即可。

## 关于本地网络权限（重要）

此工具靠扫描本地网络工作，App 完全在**你自己电脑本地**运行、用**你自己的网络**发现设备，不上传任何数据（仅可选的 MAC 厂商查询会访问 macvendors.com）。

macOS 15+ 首次运行会弹窗「WiFi Guard 想访问本地网络设备」——**必须点「允许」**，否则 mDNS/SSDP 发现不到任何设备。若之前误点了拒绝，去「系统设置 → 隐私与安全性 → 本地网络」里把它打开。

Windows 首次运行会弹出「Windows Defender 防火墙已限制此应用的部分功能」——同样**点「允许访问」**（专用网络、公用网络都建议勾选），否则收不到 mDNS/SSDP 的广播回复。

## ⚠️ 免责声明

本工具仅用于**保护个人隐私、排查自己所处环境中的偷拍设备**等合法用途。
请勿用于未经授权的网络扫描或任何非法目的，使用者需自行承担相应责任。

工具只是**辅助筛查**，存在误报与漏报：智能电视/音箱/门锁可能被误标；
而**插存储卡、不联网的偷拍设备任何网络扫描都发现不了**。
务必配合物理排查：关灯用手机镜头扫红外亮点、检查对床/卫生间的针孔小孔。

## 许可

[MIT](LICENSE) © 2026 boscoshubin-cpu
