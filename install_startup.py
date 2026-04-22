"""
JARVIS / FRIDAY — Windows Auto-Startup Installer
Usage:
    python install_startup.py          → Add to Windows startup
    python install_startup.py --remove → Remove from startup
"""

import os
import sys
import winreg

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BAT_PATH   = os.path.join(SCRIPT_DIR, "start_friday.bat")
APP_NAME   = "JARVIS_FRIDAY_Assistant"
REG_PATH   = r"Software\Microsoft\Windows\CurrentVersion\Run"


def install_startup():
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH, 0, winreg.KEY_SET_VALUE)
        winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, f'"{BAT_PATH}"')
        winreg.CloseKey(key)
        print(f"[OK] JARVIS/FRIDAY added to Windows startup.")
        print(f"     Path: {BAT_PATH}")
        print(f"     Will auto-start on next login.")
    except Exception as e:
        print(f"[ERROR] {e}")
        sys.exit(1)


def remove_startup():
    try:
        key = winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_PATH, 0, winreg.KEY_SET_VALUE)
        winreg.DeleteValue(key, APP_NAME)
        winreg.CloseKey(key)
        print("[OK] JARVIS/FRIDAY removed from startup.")
    except FileNotFoundError:
        print("[INFO] Not in startup — nothing to remove.")
    except Exception as e:
        print(f"[ERROR] {e}")
        sys.exit(1)


if __name__ == "__main__":
    if "--remove" in sys.argv or "--uninstall" in sys.argv:
        remove_startup()
    else:
        if not os.path.exists(BAT_PATH):
            print(f"[ERROR] start_friday.bat not found at: {BAT_PATH}")
            sys.exit(1)
        install_startup()
