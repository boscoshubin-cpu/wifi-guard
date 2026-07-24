#!/usr/bin/env python3
"""
可选：把 WiFi Guard 打包成独立的 Windows .exe（不用先装 Python 也能跑）。

这一步依赖 PyInstaller（仅打包时用，不是运行时依赖）：
    pip install pyinstaller

用法（Windows 上运行）:
    python build_exe.py

不想打包成 .exe 也完全没问题：直接双击 WiFiGuard.bat，
用系统 Python 跑源码即可，无需任何第三方库。
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        print("未安装 PyInstaller，正在尝试安装…")
        subprocess.run([sys.executable, "-m", "pip", "install",
                        "pyinstaller"], check=True)

    icon = HERE / "WiFiGuard.ico"
    if not icon.exists():
        print("生成图标 WiFiGuard.ico …")
        subprocess.run([sys.executable, "make_icon_ico.py",
                        str(icon)], check=True, cwd=HERE)

    print("打包中（首次较慢）…")
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--onefile", "--windowed",
        f"--icon={icon}",
        "--name=WiFiGuard",
        "--add-data", f"{HERE / 'oui_camera.json'};.",
        str(HERE / "app.py"),
    ]
    subprocess.run(cmd, check=True, cwd=HERE)
    print("\n✅ 完成：dist\\WiFiGuard.exe")


if __name__ == "__main__":
    main()
