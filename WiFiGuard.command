#!/bin/bash
# 双击此文件即可启动 WiFi Guard 独立窗口
cd "$(dirname "$0")"
export OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES
PY="/opt/homebrew/bin/python3"
[ -x "$PY" ] || PY="$(command -v python3)"
exec "$PY" app.py
