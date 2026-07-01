#!/bin/bash
# 一键构建 WiFiGuard.app（macOS）。无需第三方依赖，仅用系统自带工具。
# 用法: ./build_app.sh
set -e
cd "$(dirname "$0")"

APP="WiFiGuard.app"
echo "▶ 构建 $APP …"

# 1) 清理旧 bundle，创建目录结构
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources/src"

# 2) 拷贝源码与数据（自包含）
cp app.py scan.py "$APP/Contents/Resources/src/"
[ -f oui_camera.json ] && cp oui_camera.json "$APP/Contents/Resources/src/"

# 3) 生成图标（make_icon.py → iconset → icns）
echo "▶ 生成图标 …"
TMPPNG="$(mktemp -t wgicon).png"
python3 make_icon.py "$TMPPNG"
ICONSET="$(mktemp -d)/AppIcon.iconset"
mkdir -p "$ICONSET"
for s in 16 32 128 256 512; do
  sips -z $s $s "$TMPPNG" --out "$ICONSET/icon_${s}x${s}.png" >/dev/null 2>&1
  d=$((s*2))
  sips -z $d $d "$TMPPNG" --out "$ICONSET/icon_${s}x${s}@2x.png" >/dev/null 2>&1
done
iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/AppIcon.icns"

# 4) Info.plist（含本地网络权限声明，macOS 15+ 扫描必需）
cat > "$APP/Contents/Info.plist" <<'PLIST'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN"
 "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key>              <string>WiFi Guard</string>
  <key>CFBundleDisplayName</key>       <string>WiFi Guard</string>
  <key>CFBundleIdentifier</key>        <string>com.wifiguard.app</string>
  <key>CFBundleVersion</key>           <string>1.0</string>
  <key>CFBundleShortVersionString</key><string>1.0</string>
  <key>CFBundlePackageType</key>       <string>APPL</string>
  <key>CFBundleExecutable</key>        <string>WiFiGuard</string>
  <key>CFBundleIconFile</key>          <string>AppIcon</string>
  <key>LSMinimumSystemVersion</key>    <string>11.0</string>
  <key>NSHighResolutionCapable</key>   <true/>
  <key>LSApplicationCategoryType</key> <string>public.app-category.utilities</string>
  <key>NSLocalNetworkUsageDescription</key>
  <string>需要访问本地网络以扫描并识别连接同一 WiFi 的设备，用于排查隐藏摄像头等偷拍设备。</string>
  <key>NSBonjourServices</key>
  <array>
    <string>_services._dns-sd._udp</string>
    <string>_device-info._tcp</string>
    <string>_airplay._tcp</string>
    <string>_raop._tcp</string>
    <string>_googlecast._tcp</string>
    <string>_spotify-connect._tcp</string>
    <string>_sonos._tcp</string>
    <string>_printer._tcp</string>
    <string>_ipp._tcp</string>
    <string>_http._tcp</string>
    <string>_rtsp._tcp</string>
    <string>_homekit._tcp</string>
    <string>_hap._tcp</string>
    <string>_amzn-wplay._tcp</string>
    <string>_miio._udp</string>
    <string>_dahua._tcp</string>
    <string>_smb._tcp</string>
    <string>_workstation._tcp</string>
  </array>
</dict>
</plist>
PLIST

# 5) 启动器脚本
cat > "$APP/Contents/MacOS/WiFiGuard" <<'LAUNCH'
#!/bin/bash
DIR="$(cd "$(dirname "$0")/../Resources/src" && pwd)"
cd "$DIR"
export OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES
PY="/opt/homebrew/bin/python3"
[ -x "$PY" ] || PY="$(command -v python3)"
exec "$PY" app.py
LAUNCH
chmod +x "$APP/Contents/MacOS/WiFiGuard"

# 6) ad-hoc 签名，避免「已损坏」提示
codesign --force --deep --sign - "$APP" >/dev/null 2>&1 || true

echo "✅ 完成：$APP"
echo "   双击打开；首次运行请点「允许访问本地网络」。"
