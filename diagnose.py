"""
JARVIS / FRIDAY — Diagnostic Tool v1.0
Run this FIRST to find exactly what's broken.
Usage: python diagnose.py
"""

import sys
import os
import subprocess
import platform
from pathlib import Path

SEP = "=" * 60
OK  = "[  OK  ]"
ERR = "[ FAIL ]"
WARN= "[ WARN ]"

print(SEP)
print("  JARVIS / FRIDAY — DIAGNOSTIC TOOL")
print(SEP)

# ── 1. Python Version ──────────────────────────
print("\n[1] PYTHON VERSION")
v = sys.version_info
if v.major == 3 and v.minor >= 9:
    print(f"  {OK}  Python {v.major}.{v.minor}.{v.micro}")
else:
    print(f"  {ERR}  Python {v.major}.{v.minor} — need 3.9+. Install from python.org")

# ── 2. Required Packages ───────────────────────
print("\n[2] PYTHON PACKAGES")
packages = {
    "flask":    "Flask web server",
    "psutil":   "CPU / RAM / Battery stats",
    "mss":      "Screenshot capture",
    "pycaw":    "Volume control (Windows)",
    "comtypes": "Required by pycaw",
}
missing = []
for pkg, desc in packages.items():
    try:
        __import__(pkg)
        print(f"  {OK}  {pkg:<12}  {desc}")
    except ImportError:
        print(f"  {ERR}  {pkg:<12}  MISSING — run: pip install {pkg}")
        missing.append(pkg)

if missing:
    print(f"\n  >>> Fix: pip install {' '.join(missing)}")

# ── 3. Windows Check ───────────────────────────
print("\n[3] OPERATING SYSTEM")
if platform.system() == "Windows":
    print(f"  {OK}  Windows detected — {platform.version()}")
else:
    print(f"  {ERR}  This is {platform.system()} — JARVIS is Windows-only.")

# ── 4. App Paths ───────────────────────────────
print("\n[4] APP PATHS (checking if apps are installed)")

APP_SEARCH_PATHS = {
    "Chrome": [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        os.path.expandvars(r"%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"),
    ],
    "Edge": [
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    ],
    "Firefox": [
        r"C:\Program Files\Mozilla Firefox\firefox.exe",
        r"C:\Program Files (x86)\Mozilla Firefox\firefox.exe",
    ],
    "VS Code": [
        os.path.expandvars(r"%LOCALAPPDATA%\Programs\Microsoft VS Code\Code.exe"),
        r"C:\Program Files\Microsoft VS Code\Code.exe",
    ],
    "Notepad": [
        r"C:\Windows\System32\notepad.exe",
        r"C:\Windows\notepad.exe",
    ],
    "Calculator": [
        r"C:\Windows\System32\calc.exe",
        r"C:\Windows\calc.exe",
    ],
    "Spotify": [
        os.path.expandvars(r"%APPDATA%\Spotify\Spotify.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\Microsoft\WindowsApps\Spotify.exe"),
    ],
    "Discord": [
        os.path.expandvars(r"%LOCALAPPDATA%\Discord\app-*\Discord.exe"),
        os.path.expandvars(r"%LOCALAPPDATA%\Discord\Discord.exe"),
    ],
    "Steam": [
        r"C:\Program Files (x86)\Steam\steam.exe",
        r"C:\Program Files\Steam\steam.exe",
    ],
    "VLC": [
        r"C:\Program Files\VideoLAN\VLC\vlc.exe",
        r"C:\Program Files (x86)\VideoLAN\VLC\vlc.exe",
    ],
    "Blender": [
        r"C:\Program Files\Blender Foundation\Blender 4.0\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender\blender.exe",
        r"C:\Program Files\Blender Foundation\Blender 3.6\blender.exe",
    ],
}

found_paths = {}
for app_name, paths in APP_SEARCH_PATHS.items():
    found = None
    for p in paths:
        # Handle wildcard paths (Discord)
        if '*' in p:
            import glob
            matches = glob.glob(p)
            if matches:
                found = matches[0]
                break
        elif os.path.exists(p):
            found = p
            break
    if found:
        print(f"  {OK}  {app_name:<14}  {found}")
        found_paths[app_name] = found
    else:
        print(f"  {WARN}  {app_name:<14}  Not found (install or use different name)")

# ── 5. Microphone ──────────────────────────────
print("\n[5] MICROPHONE CHECK")
try:
    import subprocess
    result = subprocess.run(
        ['powershell', '-Command',
         'Get-PnpDevice -Class "AudioEndpoint" | Where-Object {$_.Status -eq "OK"} | Select-Object Name | Format-List'],
        capture_output=True, text=True, timeout=5
    )
    if result.stdout.strip():
        lines = [l.strip() for l in result.stdout.strip().split('\n') if 'Name' in l]
        if lines:
            for line in lines[:3]:
                print(f"  {OK}  {line}")
        else:
            print(f"  {WARN}  Mic found but name not readable")
    else:
        print(f"  {ERR}  No audio devices found. Check Device Manager.")
except Exception as e:
    print(f"  {WARN}  Could not auto-detect mic: {e}")
    print(f"         Check manually: Settings → Sound → Input devices")

# ── 6. Port Check ──────────────────────────────
print("\n[6] PORT 5000 AVAILABILITY")
import socket
try:
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(1)
    result = s.connect_ex(('localhost', 5000))
    s.close()
    if result == 0:
        print(f"  {WARN}  Port 5000 is already in use — JARVIS may already be running")
        print(f"         OR another app is using it. Stop that app first.")
    else:
        print(f"  {OK}  Port 5000 is free — server will start fine")
except Exception:
    print(f"  {OK}  Port 5000 appears free")

# ── 7. Admin Rights ────────────────────────────
print("\n[7] ADMIN RIGHTS")
try:
    import ctypes
    if ctypes.windll.shell32.IsUserAnAdmin():
        print(f"  {OK}  Running as Administrator")
    else:
        print(f"  {WARN}  Not running as Admin")
        print(f"         Some commands (WiFi, temp) need Admin.")
        print(f"         Right-click CMD → 'Run as administrator'")
except Exception:
    print(f"  {WARN}  Could not check admin status")

# ── 8. Voice Browser Check ─────────────────────
print("\n[8] VOICE RECOGNITION BROWSER")
print(f"  {'INFO':6}  Voice uses browser's Web Speech API.")
print(f"         Supported : Chrome, Microsoft Edge")
print(f"         NOT supported : Firefox, Safari (desktop)")
print(f"         Open http://localhost:5000 in CHROME or EDGE only.")

# ── 9. Summary ─────────────────────────────────
print("\n" + SEP)
print("  SUMMARY")
print(SEP)
if missing:
    print(f"\n  ACTION NEEDED:")
    print(f"  Run this command: pip install {' '.join(missing)}")
else:
    print(f"\n  All Python packages are installed.")

print(f"""
  VOICE RECOGNITION QUICK FIX CHECKLIST:
  ─────────────────────────────────────────
  1. Open http://localhost:5000 in CHROME (not Firefox)
  2. When Chrome asks for microphone → click ALLOW
  3. Check Windows mic: Settings → System → Sound → Input
     → Make sure your microphone is selected and not muted
  4. Check Chrome mic: chrome://settings/content/microphone
     → Allow localhost
  5. Speak clearly: "Jarvis open chrome" or "Jarvis battery status"
  6. If still failing → click the mic button in the HUD to toggle

  APP OPENING FIX:
  ─────────────────────────────────────────
  Replace app.py with the fixed version (fixed_app.py)
  It uses exact Windows paths instead of guessing.
  Run: python diagnose.py > diagnose_output.txt
  Then check which apps were found above.
""")
print(SEP)

# ── Save results ───────────────────────────────
try:
    with open("diagnose_output.txt", "w", encoding="utf-8") as f:
        f.write("JARVIS DIAGNOSTIC OUTPUT\n")
        f.write(f"Python: {sys.version}\n")
        f.write(f"OS: {platform.system()} {platform.version()}\n")
        f.write(f"Missing packages: {missing}\n")
        f.write("Found apps:\n")
        for k, v in found_paths.items():
            f.write(f"  {k}: {v}\n")
    print(f"  Output saved to diagnose_output.txt")
except Exception:
    pass
