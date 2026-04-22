"""
J.A.R.V.I.S / F.R.I.D.A.Y — Elite AI Desktop Assistant v4.1
FIXED: App opening with exact Windows paths, robust error handling,
better volume/brightness control, improved command responses.
"""

import os
import re
import glob
import subprocess
import webbrowser
import ctypes
import datetime
import platform
import shutil
import zipfile
import threading
from pathlib import Path

from flask import Flask, render_template, jsonify, request
import psutil
import mss
import mss.tools

app = Flask(__name__)

# ──────────────────────────────────────────────
# CONSTANTS
# ──────────────────────────────────────────────
USER_HOME      = Path.home()
DESKTOP        = USER_HOME / "Desktop"
DOWNLOADS      = USER_HOME / "Downloads"
DOCUMENTS      = USER_HOME / "Documents"
PICTURES       = USER_HOME / "Pictures"
VIDEOS         = USER_HOME / "Videos"
SCREENSHOT_DIR = DESKTOP / "JARVIS_Screenshots"
NOTES_DIR      = DESKTOP / "JARVIS_Notes"
LOCALAPPDATA   = os.environ.get("LOCALAPPDATA", "")
APPDATA        = os.environ.get("APPDATA", "")
PROGRAMFILES   = os.environ.get("ProgramFiles", r"C:\Program Files")
PROGRAMFILES86 = os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")

# ──────────────────────────────────────────────
# SESSION MEMORY
# ──────────────────────────────────────────────
SESSION = {
    "last_app":        None,
    "last_command":    None,
    "last_file":       None,
    "last_folder":     None,
    "command_history": [],
    "pending_confirm": None,
    "mode":            "jarvis",
}


# ──────────────────────────────────────────────
# MODE HELPERS
# ──────────────────────────────────────────────
def addr():
    return "Sir" if SESSION["mode"] == "jarvis" else "Boss"

def ai_name():
    return "JARVIS" if SESSION["mode"] == "jarvis" else "FRIDAY"


# ──────────────────────────────────────────────
# BACKGROUND CPU POLLING
# ──────────────────────────────────────────────
_cpu_percent = 0.0

def _poll_cpu():
    global _cpu_percent
    while True:
        _cpu_percent = psutil.cpu_percent(interval=2)

threading.Thread(target=_poll_cpu, daemon=True).start()


# ══════════════════════════════════════════════
# APP PATH FINDER — finds exact Windows paths
# ══════════════════════════════════════════════
def find_app_path(candidates: list) -> str | None:
    """Search a list of candidate paths and return first one that exists."""
    for path in candidates:
        if '*' in path:
            matches = glob.glob(path)
            if matches:
                return sorted(matches)[-1]  # latest version
        elif os.path.exists(path):
            return path
    return None


# Build the app registry dynamically using real Windows paths
def build_app_registry() -> dict:
    """
    Returns dict: app_key → {"path": str|None, "process": str, "type": str}
    type: "exe" | "uri" | "shell"
    """
    la = LOCALAPPDATA
    ap = APPDATA
    pf = PROGRAMFILES
    pf86 = PROGRAMFILES86

    registry = {
        # ── Browsers ──
        "chrome": {
            "path": find_app_path([
                rf"{pf}\Google\Chrome\Application\chrome.exe",
                rf"{pf86}\Google\Chrome\Application\chrome.exe",
                rf"{la}\Google\Chrome\Application\chrome.exe",
            ]),
            "process": "chrome.exe",
            "type": "exe",
        },
        "google chrome": "chrome",  # alias

        "edge": {
            "path": find_app_path([
                rf"{pf86}\Microsoft\Edge\Application\msedge.exe",
                rf"{pf}\Microsoft\Edge\Application\msedge.exe",
            ]),
            "process": "msedge.exe",
            "type": "exe",
        },
        "microsoft edge": "edge",

        "firefox": {
            "path": find_app_path([
                rf"{pf}\Mozilla Firefox\firefox.exe",
                rf"{pf86}\Mozilla Firefox\firefox.exe",
            ]),
            "process": "firefox.exe",
            "type": "exe",
        },

        # ── File Explorer ──
        "file manager": {
            "path": r"C:\Windows\explorer.exe",
            "process": "explorer.exe",
            "type": "exe",
        },
        "explorer": "file manager",
        "file explorer": "file manager",

        # ── System ──
        "settings": {
            "path": "ms-settings:",
            "process": "SystemSettings.exe",
            "type": "uri",
        },
        "control panel": {
            "path": r"C:\Windows\System32\control.exe",
            "process": "control.exe",
            "type": "exe",
        },
        "calculator": {
            "path": find_app_path([
                r"C:\Windows\System32\calc.exe",
                r"C:\Windows\calc.exe",
            ]),
            "process": "Calculator.exe",
            "type": "exe",
        },
        "calc": "calculator",
        "notepad": {
            "path": find_app_path([
                r"C:\Windows\System32\notepad.exe",
                r"C:\Windows\notepad.exe",
            ]),
            "process": "notepad.exe",
            "type": "exe",
        },
        "paint": {
            "path": find_app_path([
                r"C:\Windows\System32\mspaint.exe",
                r"C:\Windows\mspaint.exe",
            ]),
            "process": "mspaint.exe",
            "type": "exe",
        },
        "cmd": {
            "path": r"C:\Windows\System32\cmd.exe",
            "process": "cmd.exe",
            "type": "exe",
        },
        "command prompt": "cmd",
        "terminal": "cmd",
        "powershell": {
            "path": find_app_path([
                r"C:\Windows\System32\WindowsPowerShell\v1.0\powershell.exe",
                r"C:\Windows\powershell.exe",
            ]),
            "process": "powershell.exe",
            "type": "exe",
        },
        "task manager": {
            "path": r"C:\Windows\System32\Taskmgr.exe",
            "process": "Taskmgr.exe",
            "type": "exe",
        },

        # ── UWP Apps (URI scheme) ──
        "camera": {
            "path": "microsoft.windows.camera:",
            "process": "WindowsCamera.exe",
            "type": "uri",
        },
        "photos": {
            "path": "ms-photos:",
            "process": "Photos.exe",
            "type": "uri",
        },
        "store": {
            "path": "ms-windows-store:",
            "process": None,
            "type": "uri",
        },

        # ── Office ──
        "word": {
            "path": find_app_path([
                rf"{pf}\Microsoft Office\root\Office16\WINWORD.EXE",
                rf"{pf86}\Microsoft Office\root\Office16\WINWORD.EXE",
                rf"{pf}\Microsoft Office\Office16\WINWORD.EXE",
                rf"{pf86}\Microsoft Office\Office16\WINWORD.EXE",
            ]),
            "process": "WINWORD.EXE",
            "type": "exe",
        },
        "microsoft word": "word",
        "excel": {
            "path": find_app_path([
                rf"{pf}\Microsoft Office\root\Office16\EXCEL.EXE",
                rf"{pf86}\Microsoft Office\root\Office16\EXCEL.EXE",
                rf"{pf}\Microsoft Office\Office16\EXCEL.EXE",
                rf"{pf86}\Microsoft Office\Office16\EXCEL.EXE",
            ]),
            "process": "EXCEL.EXE",
            "type": "exe",
        },
        "microsoft excel": "excel",
        "powerpoint": {
            "path": find_app_path([
                rf"{pf}\Microsoft Office\root\Office16\POWERPNT.EXE",
                rf"{pf86}\Microsoft Office\root\Office16\POWERPNT.EXE",
                rf"{pf}\Microsoft Office\Office16\POWERPNT.EXE",
                rf"{pf86}\Microsoft Office\Office16\POWERPNT.EXE",
            ]),
            "process": "POWERPNT.EXE",
            "type": "exe",
        },

        # ── Dev Tools ──
        "vscode": {
            "path": find_app_path([
                rf"{la}\Programs\Microsoft VS Code\Code.exe",
                rf"{pf}\Microsoft VS Code\Code.exe",
            ]),
            "process": "Code.exe",
            "type": "exe",
        },
        "vs code": "vscode",
        "visual studio code": "vscode",

        "android studio": {
            "path": find_app_path([
                rf"{pf}\Android\Android Studio\bin\studio64.exe",
                rf"{pf86}\Android\Android Studio\bin\studio64.exe",
                rf"C:\Android\Android Studio\bin\studio64.exe",
            ]),
            "process": "studio64.exe",
            "type": "exe",
        },

        # ── 3D / Game Dev ──
        "unity": {
            "path": find_app_path([
                rf"{pf}\Unity\Hub\Editor\*\Editor\Unity.exe",
                rf"C:\Program Files\Unity\Hub\Editor\*\Editor\Unity.exe",
            ]),
            "process": "Unity.exe",
            "type": "exe",
        },
        "unity hub": {
            "path": find_app_path([
                rf"{pf}\Unity Hub\Unity Hub.exe",
                rf"{la}\Programs\Unity Hub\Unity Hub.exe",
            ]),
            "process": "Unity Hub.exe",
            "type": "exe",
        },
        "blender": {
            "path": find_app_path([
                rf"{pf}\Blender Foundation\Blender 4.2\blender.exe",
                rf"{pf}\Blender Foundation\Blender 4.1\blender.exe",
                rf"{pf}\Blender Foundation\Blender 4.0\blender.exe",
                rf"{pf}\Blender Foundation\Blender 3.6\blender.exe",
                rf"{pf}\Blender Foundation\Blender\blender.exe",
            ]),
            "process": "blender.exe",
            "type": "exe",
        },

        # ── Media & Comms ──
        "spotify": {
            "path": find_app_path([
                rf"{ap}\Spotify\Spotify.exe",
                rf"{la}\Microsoft\WindowsApps\Spotify.exe",
            ]),
            "process": "Spotify.exe",
            "type": "exe",
        },
        "vlc": {
            "path": find_app_path([
                rf"{pf}\VideoLAN\VLC\vlc.exe",
                rf"{pf86}\VideoLAN\VLC\vlc.exe",
            ]),
            "process": "vlc.exe",
            "type": "exe",
        },
        "discord": {
            "path": find_app_path([
                rf"{la}\Discord\app-*\Discord.exe",
                rf"{la}\Discord\Discord.exe",
            ]),
            "process": "Discord.exe",
            "type": "exe",
        },
        "telegram": {
            "path": find_app_path([
                rf"{ap}\Telegram Desktop\Telegram.exe",
                rf"{la}\Telegram Desktop\Telegram.exe",
            ]),
            "process": "Telegram.exe",
            "type": "exe",
        },
        "whatsapp": {
            "path": "whatsapp:",
            "process": "WhatsApp.exe",
            "type": "uri",
        },

        # ── Gaming ──
        "steam": {
            "path": find_app_path([
                rf"{pf86}\Steam\steam.exe",
                rf"{pf}\Steam\steam.exe",
                r"C:\Steam\steam.exe",
            ]),
            "process": "steam.exe",
            "type": "exe",
        },

        # ── Recording ──
        "obs": {
            "path": find_app_path([
                rf"{pf}\obs-studio\bin\64bit\obs64.exe",
                rf"{pf86}\obs-studio\bin\64bit\obs64.exe",
            ]),
            "process": "obs64.exe",
            "type": "exe",
        },
        "obs studio": "obs",
    }

    return registry

# Build once at startup
APP_REGISTRY = build_app_registry()


# ──────────────────────────────────────────────
# FOLDER REGISTRY
# ──────────────────────────────────────────────
FOLDER_REGISTRY = {
    "downloads":  str(DOWNLOADS),
    "download":   str(DOWNLOADS),
    "documents":  str(DOCUMENTS),
    "document":   str(DOCUMENTS),
    "desktop":    str(DESKTOP),
    "pictures":   str(PICTURES),
    "picture":    str(PICTURES),
    "photos":     str(PICTURES),
    "videos":     str(VIDEOS),
    "video":      str(VIDEOS),
    "music":      str(USER_HOME / "Music"),
}

# ──────────────────────────────────────────────
# WEBSITE REGISTRY
# ──────────────────────────────────────────────
WEBSITE_REGISTRY = {
    "google":        "https://www.google.com",
    "youtube":       "https://www.youtube.com",
    "gmail":         "https://mail.google.com",
    "github":        "https://github.com",
    "chatgpt":       "https://chat.openai.com",
    "whatsapp web":  "https://web.whatsapp.com",
    "twitter":       "https://twitter.com",
    "x":             "https://x.com",
    "reddit":        "https://www.reddit.com",
    "linkedin":      "https://www.linkedin.com",
    "instagram":     "https://www.instagram.com",
    "facebook":      "https://www.facebook.com",
    "amazon":        "https://www.amazon.com",
    "netflix":       "https://www.netflix.com",
    "stackoverflow": "https://stackoverflow.com",
    "claude":        "https://claude.ai",
}

# ──────────────────────────────────────────────
# TAMIL / TANGLISH PARTICLES
# ──────────────────────────────────────────────
TAMIL_PARTICLES = [
    "open pannu", "close pannu", "play pannu", "search pannu",
    "pannu", "podu", "edu", "pannuda", "poduda",
    "sollu", "solluda", "pannunga", "podunga",
    "panna", "panniko", "kattu", "yaa", "ya",
    "le", "la", "nga", "ma", "thoda", "kar",
    "karo", "do", "de", "da", "bro", "di",
]


# ──────────────────────────────────────────────
# GREETINGS
# ──────────────────────────────────────────────
def get_greetings():
    a = addr()
    name = ai_name()
    full_j = "Just A Rather Very Intelligent System"
    full_f = "Female Replacement Intelligent Digital Assistant Youth"
    full_name = full_j if SESSION["mode"] == "jarvis" else full_f
    return {
        "hello":          f"Hello, {a}. How may I assist you?",
        "hi":             f"Hello, {a}. At your service.",
        "hey":            f"Hey, {a}. What can I do for you?",
        "good morning":   f"Good morning, {a}. Systems are online and ready.",
        "good afternoon": f"Good afternoon, {a}. How may I help?",
        "good evening":   f"Good evening, {a}. All systems operational.",
        "good night":     f"Good night, {a}. Shall I enable Do Not Disturb?",
        "thank you":      f"You're welcome, {a}. Always at your service.",
        "thanks":         f"My pleasure, {a}.",
        "bye":            f"Goodbye, {a}. I'll be here if you need me.",
        "who are you":    f"I am {name} — {full_name}. Your personal AI desktop assistant, {a}.",
        "what can you do":f"I can control your apps, files, browser, media, and system settings, {a}.",
        "how are you":    f"All systems nominal, {a}. Ready for your commands.",
        "test":           f"All systems fully operational, {a}. Voice and commands are working correctly.",
    }


# ══════════════════════════════════════════════
# NLP PARSER
# ══════════════════════════════════════════════
def clean_command(raw: str) -> str:
    text = raw.lower().strip()
    # Strip wake words
    text = re.sub(r'^(hey\s+)?jarvis[\s,!.]*', '', text).strip()
    text = re.sub(r'^(hey\s+)?friday[\s,!.]*', '', text).strip()
    # Strip Tamil particles
    for particle in sorted(TAMIL_PARTICLES, key=len, reverse=True):
        text = re.sub(r'\s+' + re.escape(particle) + r'\s*$', '', text)
        text = re.sub(r'\s+' + re.escape(particle) + r'\s+', ' ', text)
    return text.strip()


def parse_intent(raw: str):
    text = clean_command(raw)

    if not text:
        return ("empty", {})

    # Confirmation
    if text in ("yes", "confirm", "do it", "proceed", "go ahead", "yes sir", "ha", "haan"):
        return ("confirm_action", {})
    if text in ("no", "cancel", "stop", "abort", "never mind", "nvm", "nahi"):
        return ("cancel_action", {})

    # Test command
    if text in ("test", "hello test", "test command"):
        return ("greeting", {"response": get_greetings()["test"]})

    # Mode switch
    if re.search(r'switch\s+to\s+jarvis|activate\s+jarvis|jarvis\s+mode', text):
        return ("switch_mode", {"mode": "jarvis"})
    if re.search(r'switch\s+to\s+friday|activate\s+friday|friday\s+mode', text):
        return ("switch_mode", {"mode": "friday"})

    # Greetings
    for key, response in get_greetings().items():
        if key in text:
            return ("greeting", {"response": response})

    # Close all
    if re.search(r'close\s+all(\s+apps?)?', text):
        return ("close_all", {})

    # Force close / close
    m = re.match(r'(?:force\s+)?close\s+(.+)', text)
    if m:
        return ("close_app", {"app": m.group(1).strip()})

    # Open folder
    m = re.match(r'open\s+(downloads?|documents?|desktop|pictures?|photos?|videos?|music)', text)
    if m:
        return ("open_folder", {"folder": m.group(1).strip()})

    # File operations
    m = re.match(r'create\s+(?:a\s+)?folder\s+(.+)', text)
    if m:
        return ("create_folder", {"name": m.group(1).strip()})

    m = re.match(r'delete\s+(?:the\s+)?file\s+(.+)', text)
    if m:
        return ("delete_file", {"name": m.group(1).strip()})

    m = re.match(r'rename\s+(?:the\s+)?(?:file\s+)?(.+?)\s+to\s+(.+)', text)
    if m:
        return ("rename_file", {"old_name": m.group(1).strip(), "new_name": m.group(2).strip()})

    m = re.match(r'move\s+(?:the\s+)?(?:file\s+)?(.+?)\s+to\s+(.+)', text)
    if m:
        return ("move_file", {"file": m.group(1).strip(), "destination": m.group(2).strip()})

    m = re.match(r'zip\s+(?:the\s+)?(?:file\s+|folder\s+)?(.+)', text)
    if m:
        return ("zip_file", {"name": m.group(1).strip()})

    m = re.match(r'unzip\s+(?:the\s+)?(?:file\s+)?(.+)', text)
    if m:
        return ("unzip_file", {"name": m.group(1).strip()})

    m = re.match(r'(?:search|find)\s+(?:for\s+)?(?:the\s+)?file\s+(.+)', text)
    if m:
        return ("search_file", {"name": m.group(1).strip()})

    if re.search(r'empty\s+(?:the\s+)?recycle\s*bin|clear\s+(?:the\s+)?recycle\s*bin', text):
        return ("empty_recycle_bin", {})

    # Websites — check before open_app
    for site, url in WEBSITE_REGISTRY.items():
        if re.search(r'open\s+' + re.escape(site), text):
            return ("open_website", {"name": site, "url": url})

    # Browser tab
    if re.search(r'(?:open\s+)?new\s+tab', text):
        return ("new_tab", {})
    if re.search(r'close\s+tab', text):
        return ("close_tab", {})

    # Open app
    m = re.match(r'open\s+(.+)', text)
    if m:
        return ("open_app", {"app": m.group(1).strip()})

    # Play
    m = re.match(r'play\s+(.+?)(?:\s+song|\s+video|\s+music)?$', text)
    if m:
        q = m.group(1).strip()
        if q in ("music", "song", "songs"):
            return ("media_play", {})
        return ("play_media", {"query": q})

    # YouTube search
    m = re.match(r'search\s+youtube\s+(?:for\s+)?(.+)', text)
    if m:
        return ("search_youtube", {"query": m.group(1).strip()})

    # Google search
    m = re.match(r'(?:search|google)\s+(?:for\s+)?(.+)', text)
    if m:
        return ("search_google", {"query": m.group(1).strip()})

    # Media keys
    if re.search(r'(pause|stop)\s*(music|song|video|media)?', text):
        return ("media_pause", {})
    if re.search(r'(resume|continue)\s*(music|song|video|media)?', text):
        return ("media_play", {})
    if re.search(r'next\s*(song|track|video)?', text):
        return ("media_next", {})
    if re.search(r'prev(?:ious)?\s*(song|track|video)?', text):
        return ("media_prev", {})

    # Volume
    m = re.search(r'(?:set\s+)?volume\s+(?:to\s+)?(\d+)\s*%?', text)
    if m:
        return ("set_volume", {"level": int(m.group(1))})
    if re.search(r'volume\s+up|increase\s+volume|louder', text):
        return ("volume_up", {})
    if re.search(r'volume\s+down|decrease\s+volume|reduce\s+volume|quieter|lower\s+volume', text):
        return ("volume_down", {})
    if re.search(r'^mute$|mute\s+(sound|volume|audio|pc|it)', text):
        return ("mute", {})
    if re.search(r'unmute', text):
        return ("unmute", {})

    # Brightness
    m = re.search(r'(?:set\s+)?bright(?:ness)?\s+(?:to\s+)?(\d+)\s*%?', text)
    if m:
        return ("set_brightness", {"level": int(m.group(1))})
    if re.search(r'bright(?:ness)?\s+up|increase\s+bright|more\s+bright', text):
        return ("brightness_up", {})
    if re.search(r'bright(?:ness)?\s+down|decrease\s+bright|reduce\s+bright|dim|less\s+bright', text):
        return ("brightness_down", {})

    # Screenshot
    if re.search(r'(?:take\s+)?screenshot|screen\s*capture|screen\s*grab', text):
        return ("screenshot", {})

    # System power
    if re.search(r'cancel\s+shut\s*down|abort\s+shut\s*down|stop\s+shut\s*down', text):
        return ("cancel_shutdown", {})
    if re.search(r'lock\s*(?:pc|screen|computer|the\s+pc)?', text):
        return ("lock_pc", {})
    if re.search(r'sleep\s*(?:pc|computer|mode)?', text):
        return ("sleep_pc", {})
    if re.search(r'restart\s*(?:pc|computer|the\s+pc)?', text):
        return ("restart_pc", {})
    if re.search(r'shut\s*down\s*(?:pc|computer|the\s+pc)?|shutdown', text):
        return ("shutdown_pc", {})

    # Hardware stats
    if re.search(r'battery\s*(?:status|level|percentage|percent)?|how\s+much\s+battery', text):
        return ("battery_status", {})
    if re.search(r'(?:show\s+)?(?:cpu)\s*(?:usage|load|status|percent)?', text):
        return ("cpu_usage", {})
    if re.search(r'(?:show\s+)?(?:ram|memory)\s*(?:usage|status|percent)?', text):
        return ("ram_usage", {})
    if re.search(r'(?:show\s+)?(?:storage|disk)\s*(?:usage|status|space)?', text):
        return ("storage_info", {})
    if re.search(r'wifi\s+on|enable\s+wifi|turn\s+on\s+wifi', text):
        return ("wifi_on", {})
    if re.search(r'wifi\s+off|disable\s+wifi|turn\s+off\s+wifi', text):
        return ("wifi_off", {})
    if re.search(r'(?:open\s+)?bluetooth', text):
        return ("bluetooth", {})
    if re.search(r'internet\s+speed|speed\s+test', text):
        return ("speed_test", {})
    if re.search(r'(?:check\s+)?(?:cpu\s+)?temp(?:erature)?', text):
        return ("check_temp", {})

    # Time / Date
    if re.search(r'(?:tell|what(?:\'s)?|show|what\s+is)\s*(?:the\s+)?time|current\s+time', text):
        return ("tell_time", {})
    if re.search(r'(?:tell|what(?:\'s)?|show|what\s+is)\s*(?:the\s+)?date|today(?:\'s)?\s+date', text):
        return ("tell_date", {})
    if re.search(r'(?:open\s+)?calendar', text):
        return ("open_calendar", {})

    # Timer
    m = re.match(r'(?:set\s+)?(?:a\s+)?timer\s+(?:for\s+)?(\d+)\s*(min(?:ute)?s?|sec(?:ond)?s?|hour(?:s)?)', text)
    if m:
        amt = int(m.group(1)); unit = m.group(2)
        secs = amt * 3600 if "hour" in unit else (amt * 60 if "min" in unit else amt)
        return ("set_timer", {"seconds": secs, "label": f"{amt} {unit}"})
    if re.search(r'(?:start\s+)?stopwatch', text):
        return ("start_stopwatch", {})

    # Notes
    m = re.match(r'(?:create\s+(?:a\s+)?note|note\s+down|write\s+(?:a\s+)?note)\s+(.+)', text)
    if m:
        return ("create_note", {"content": m.group(1).strip()})
    if re.search(r'read\s+(?:the\s+)?(?:latest|last|recent)\s+note', text):
        return ("read_note", {})

    # Dev tools
    if re.search(r'git\s+status', text):
        return ("git_status", {})
    if re.search(r'git\s+pull', text):
        return ("git_pull", {})
    if re.search(r'git\s+push', text):
        return ("git_push", {})
    if re.search(r'(?:check\s+)?python\s+version', text):
        return ("check_version", {"tool": "python"})
    if re.search(r'(?:check\s+)?node\s+version', text):
        return ("check_version", {"tool": "node"})
    if re.search(r'build\s+apk', text):
        return ("build_apk", {})

    # Tamil reverse: "chrome open" / "notepad close"
    m = re.match(r'(.+?)\s+(open|close|start|stop|run|play)', text)
    if m:
        target = m.group(1).strip()
        if target not in ("jarvis", "friday"):
            action = m.group(2).strip()
            if action in ("open", "start", "run"):
                if target in APP_REGISTRY:
                    return ("open_app", {"app": target})
                if target in WEBSITE_REGISTRY:
                    return ("open_website", {"name": target, "url": WEBSITE_REGISTRY[target]})
            elif action in ("close", "stop"):
                return ("close_app", {"app": target})
            elif action == "play":
                return ("play_media", {"query": target})

    # Direct app name
    if text in APP_REGISTRY:
        return ("open_app", {"app": text})

    return ("ai_chat", {"query": text})


# ══════════════════════════════════════════════
# COMMAND CHAINING
# ══════════════════════════════════════════════
def split_chained_commands(raw: str) -> list:
    action_words = {
        "open","close","play","search","take","set","show","lock","sleep",
        "restart","shutdown","mute","unmute","volume","brightness","create",
        "delete","git","check","empty","zip","unzip","switch","activate","test",
    }
    parts = re.split(r'\s+(?:and|then)\s+', raw.strip())
    if len(parts) <= 1:
        return [raw]
    for part in parts:
        first = part.strip().split()[0].lower() if part.strip() else ""
        if first not in action_words:
            return [raw]
    return [p.strip() for p in parts if p.strip()]


# ══════════════════════════════════════════════
# DESTRUCTIVE COMMANDS
# ══════════════════════════════════════════════
DESTRUCTIVE_INTENTS = {"shutdown_pc", "restart_pc", "delete_file", "empty_recycle_bin"}


# ══════════════════════════════════════════════
# MAIN EXECUTOR
# ══════════════════════════════════════════════
def execute_command(raw_text: str, confirmed: bool = False) -> dict:
    intent, params = parse_intent(raw_text)

    if intent == "confirm_action":
        if SESSION["pending_confirm"]:
            pending = SESSION["pending_confirm"]
            SESSION["pending_confirm"] = None
            return _execute_intent(pending["intent"], pending["params"])
        return success(f"Nothing pending to confirm, {addr()}.")

    if intent == "cancel_action":
        SESSION["pending_confirm"] = None
        return success(f"Action cancelled, {addr()}.")

    commands = split_chained_commands(raw_text)
    if len(commands) > 1:
        results = []
        for cmd in commands:
            r = _process_single(cmd, confirmed)
            results.append(r.get("message", ""))
        return success(" ".join(results))

    return _process_single(raw_text, confirmed)


def _process_single(raw_text: str, confirmed: bool = False) -> dict:
    intent, params = parse_intent(raw_text)
    SESSION["last_command"] = raw_text
    SESSION["command_history"].append(raw_text)
    if len(SESSION["command_history"]) > 50:
        SESSION["command_history"] = SESSION["command_history"][-50:]

    if intent in DESTRUCTIVE_INTENTS and not confirmed:
        SESSION["pending_confirm"] = {"intent": intent, "params": params}
        labels = {
            "shutdown_pc":       "shutdown",
            "restart_pc":        "restart",
            "delete_file":       f"delete '{params.get('name','file')}'",
            "empty_recycle_bin": "empty the Recycle Bin",
        }
        return {
            "success": True,
            "message": f"Confirm {labels.get(intent, intent)}, {addr()}?",
            "confirm_required": True,
        }

    return _execute_intent(intent, params)


def _execute_intent(intent: str, params: dict) -> dict:
    try:
        dispatch = {
            "empty":           lambda: success(f"I'm listening, {addr()}."),
            "switch_mode":     lambda: cmd_switch_mode(params["mode"]),
            "greeting":        lambda: success(params["response"]),
            "open_app":        lambda: cmd_open_app(params["app"]),
            "close_app":       lambda: cmd_close_app(params["app"]),
            "close_all":       lambda: cmd_close_all(),
            "open_folder":     lambda: cmd_open_folder(params["folder"]),
            "create_folder":   lambda: cmd_create_folder(params["name"]),
            "delete_file":     lambda: cmd_delete_file(params["name"]),
            "rename_file":     lambda: cmd_rename_file(params["old_name"], params["new_name"]),
            "move_file":       lambda: cmd_move_file(params["file"], params["destination"]),
            "zip_file":        lambda: cmd_zip_file(params["name"]),
            "unzip_file":      lambda: cmd_unzip_file(params["name"]),
            "search_file":     lambda: cmd_search_file(params["name"]),
            "empty_recycle_bin": lambda: cmd_empty_recycle_bin(),
            "open_website":    lambda: cmd_open_website(params["name"], params["url"]),
            "new_tab":         lambda: cmd_new_tab(),
            "close_tab":       lambda: cmd_close_tab(),
            "play_media":      lambda: cmd_play_media(params["query"]),
            "search_google":   lambda: cmd_search_google(params["query"]),
            "search_youtube":  lambda: cmd_search_youtube(params["query"]),
            "media_play":      lambda: cmd_media_key("play"),
            "media_pause":     lambda: cmd_media_key("pause"),
            "media_next":      lambda: cmd_media_key("next"),
            "media_prev":      lambda: cmd_media_key("prev"),
            "set_volume":      lambda: cmd_set_volume(params["level"]),
            "volume_up":       lambda: cmd_volume("up"),
            "volume_down":     lambda: cmd_volume("down"),
            "mute":            lambda: cmd_volume("mute"),
            "unmute":          lambda: cmd_volume("unmute"),
            "set_brightness":  lambda: cmd_set_brightness(params["level"]),
            "brightness_up":   lambda: cmd_brightness("up"),
            "brightness_down": lambda: cmd_brightness("down"),
            "screenshot":      lambda: cmd_screenshot(),
            "cancel_shutdown": lambda: cmd_cancel_shutdown(),
            "lock_pc":         lambda: cmd_lock_pc(),
            "sleep_pc":        lambda: cmd_sleep_pc(),
            "restart_pc":      lambda: cmd_restart_pc(),
            "shutdown_pc":     lambda: cmd_shutdown_pc(),
            "battery_status":  lambda: cmd_battery(),
            "cpu_usage":       lambda: cmd_cpu(),
            "wifi_on":         lambda: cmd_wifi("on"),
            "wifi_off":        lambda: cmd_wifi("off"),
            "bluetooth":       lambda: cmd_bluetooth(),
            "ram_usage":       lambda: cmd_ram(),
            "storage_info":    lambda: cmd_storage(),
            "speed_test":      lambda: cmd_speed_test(),
            "check_temp":      lambda: cmd_check_temp(),
            "tell_time":       lambda: cmd_tell_time(),
            "tell_date":       lambda: cmd_tell_date(),
            "open_calendar":   lambda: cmd_open_calendar(),
            "set_timer":       lambda: success(f"Timer set for {params['label']}, {addr()}.", data={"timer": params["seconds"]}),
            "start_stopwatch": lambda: success(f"Stopwatch started, {addr()}.", data={"stopwatch": True}),
            "create_note":     lambda: cmd_create_note(params["content"]),
            "read_note":       lambda: cmd_read_note(),
            "git_status":      lambda: cmd_git_status(),
            "git_pull":        lambda: cmd_git_pull(),
            "git_push":        lambda: cmd_git_push(),
            "check_version":   lambda: cmd_check_version(params["tool"]),
            "build_apk":       lambda: success(f"Starting APK build process, {addr()}."),
            "ai_chat":         lambda: cmd_ai_chat(params["query"]),
        }
        fn = dispatch.get(intent)
        if fn:
            return fn()
        return error(f"Didn't catch that, {addr()}. Please repeat.")
    except Exception as e:
        return error(f"Command failed: {str(e)}, {addr()}.")


# ══════════════════════════════════════════════
# HELPERS
# ══════════════════════════════════════════════
def success(msg: str, data: dict = None) -> dict:
    r = {"success": True, "message": msg}
    if data: r["data"] = data
    return r

def error(msg: str) -> dict:
    return {"success": False, "message": msg}

def resolve_app(key: str):
    """Resolve alias chains and return the real app entry."""
    entry = APP_REGISTRY.get(key.lower().strip())
    if isinstance(entry, str):
        entry = APP_REGISTRY.get(entry)
    return entry


# ══════════════════════════════════════════════
# APP COMMANDS — FIXED
# ══════════════════════════════════════════════
def cmd_open_app(app_name: str) -> dict:
    """
    Open an app using exact Windows path.
    Falls back to 'start' command if path not found.
    """
    key = app_name.lower().strip()
    entry = resolve_app(key)

    if entry:
        path    = entry.get("path")
        apptype = entry.get("type", "exe")

        # Not installed
        if path is None:
            return error(f"{app_name.title()} doesn't appear to be installed, {addr()}. Install it and try again.")

        try:
            if apptype == "uri":
                os.startfile(path)
            else:
                # Use exact path — most reliable
                subprocess.Popen(f'"{path}"', shell=True)

            SESSION["last_app"] = key
            return success(f"Opening {app_name.title()}, {addr()}.")
        except Exception as e:
            return error(f"Failed to open {app_name.title()}: {str(e)}, {addr()}.")

    # Not in registry — try Windows 'start' command as fallback
    try:
        subprocess.Popen(f'start "" "{app_name}"', shell=True)
        SESSION["last_app"] = key
        return success(f"Attempting to open {app_name}, {addr()}.")
    except Exception:
        return error(f"'{app_name}' not found. Check if it's installed, {addr()}.")


def cmd_close_app(app_name: str) -> dict:
    """Close an app by killing its process."""
    key = app_name.lower().strip()
    entry = resolve_app(key)

    if entry:
        proc = entry.get("process")
        if proc:
            try:
                result = subprocess.run(
                    f'taskkill /IM "{proc}" /F',
                    shell=True, capture_output=True, text=True, timeout=5
                )
                if result.returncode == 0:
                    return success(f"{app_name.title()} closed, {addr()}.")
                else:
                    return success(f"{app_name.title()} was not running, {addr()}.")
            except Exception as e:
                return error(f"Failed to close {app_name}: {str(e)}, {addr()}.")

    # Generic fallback
    try:
        subprocess.run(f'taskkill /IM "{app_name}.exe" /F', shell=True, capture_output=True, timeout=5)
        return success(f"{app_name.title()} closed, {addr()}.")
    except Exception:
        return error(f"Couldn't close {app_name}. It may not be running, {addr()}.")


def cmd_close_all() -> dict:
    closed = []
    processes = [
        "chrome.exe","firefox.exe","msedge.exe","notepad.exe","mspaint.exe",
        "WINWORD.EXE","EXCEL.EXE","POWERPNT.EXE","Code.exe",
        "Discord.exe","vlc.exe","Spotify.exe","steam.exe",
    ]
    for proc in processes:
        r = subprocess.run(f'taskkill /IM "{proc}" /F', shell=True, capture_output=True, timeout=3)
        if r.returncode == 0:
            closed.append(proc.replace(".exe","").replace(".EXE",""))

    if closed:
        return success(f"Closed: {', '.join(closed)}, {addr()}.")
    return success(f"No matching apps were running, {addr()}.")


# ══════════════════════════════════════════════
# FILE / FOLDER COMMANDS
# ══════════════════════════════════════════════
def cmd_open_folder(folder: str) -> dict:
    key = folder.lower().strip()
    if key in FOLDER_REGISTRY:
        path = FOLDER_REGISTRY[key]
        subprocess.Popen(f'explorer "{path}"', shell=True)
        SESSION["last_folder"] = path
        return success(f"Opening {folder.title()} folder, {addr()}.")
    return error(f"Folder '{folder}' not found, {addr()}.")


def cmd_create_folder(name: str) -> dict:
    path = DESKTOP / name
    path.mkdir(parents=True, exist_ok=True)
    return success(f"Folder '{name}' created on Desktop, {addr()}.")


def cmd_delete_file(name: str) -> dict:
    path = DESKTOP / name
    if path.exists():
        if path.is_file():
            path.unlink()
        else:
            shutil.rmtree(path)
        return success(f"'{name}' deleted, {addr()}.")
    return error(f"'{name}' not found on Desktop, {addr()}.")


def cmd_rename_file(old_name: str, new_name: str) -> dict:
    old_path = DESKTOP / old_name
    new_path = DESKTOP / new_name
    if old_path.exists():
        old_path.rename(new_path)
        return success(f"Renamed '{old_name}' → '{new_name}', {addr()}.")
    return error(f"'{old_name}' not found on Desktop, {addr()}.")


def cmd_move_file(file_name: str, destination: str) -> dict:
    src = DESKTOP / file_name
    dest_key = destination.lower().strip()
    if dest_key in FOLDER_REGISTRY:
        dest_path = Path(FOLDER_REGISTRY[dest_key]) / file_name
    else:
        dest_path = DESKTOP / destination / file_name
    if src.exists():
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(src), str(dest_path))
        return success(f"Moved '{file_name}' to {destination.title()}, {addr()}.")
    return error(f"'{file_name}' not found on Desktop, {addr()}.")


def cmd_zip_file(name: str) -> dict:
    path = DESKTOP / name
    if path.exists():
        zip_path = DESKTOP / f"{name}.zip"
        if path.is_file():
            with zipfile.ZipFile(str(zip_path), 'w', zipfile.ZIP_DEFLATED) as zf:
                zf.write(str(path), name)
        else:
            shutil.make_archive(str(DESKTOP / name), 'zip', str(path.parent), name)
        return success(f"'{name}' zipped successfully, {addr()}.")
    return error(f"'{name}' not found on Desktop, {addr()}.")


def cmd_unzip_file(name: str) -> dict:
    if not name.endswith('.zip'):
        name += '.zip'
    path = DESKTOP / name
    if path.exists():
        extract_name = name.replace('.zip', '')
        with zipfile.ZipFile(str(path), 'r') as zf:
            zf.extractall(str(DESKTOP / extract_name))
        return success(f"'{name}' extracted to '{extract_name}', {addr()}.")
    return error(f"'{name}' not found on Desktop, {addr()}.")


def cmd_search_file(name: str) -> dict:
    found = []
    for search_dir in [DESKTOP, DOWNLOADS, DOCUMENTS]:
        if search_dir.exists():
            for item in search_dir.rglob(f"*{name}*"):
                found.append(str(item))
                if len(found) >= 5:
                    break
    if found:
        files_str = ", ".join([Path(f).name for f in found[:5]])
        return success(f"Found: {files_str}", data={"files": found[:5]})
    return error(f"No files matching '{name}' found, {addr()}.")


def cmd_empty_recycle_bin() -> dict:
    try:
        subprocess.run(
            ['powershell', '-Command', 'Clear-RecycleBin -Force -ErrorAction SilentlyContinue'],
            capture_output=True, timeout=10
        )
        return success(f"Recycle Bin emptied, {addr()}.")
    except Exception:
        return error(f"Failed to empty Recycle Bin, {addr()}.")


# ══════════════════════════════════════════════
# BROWSER COMMANDS
# ══════════════════════════════════════════════
def cmd_open_website(name: str, url: str) -> dict:
    webbrowser.open(url)
    return success(f"Opening {name.title()}, {addr()}.")


def cmd_new_tab() -> dict:
    KEYEVENTF_KEYUP = 0x0002
    ctypes.windll.user32.keybd_event(0x11, 0, 0, 0)          # Ctrl down
    ctypes.windll.user32.keybd_event(0x54, 0, 0, 0)          # T down
    ctypes.windll.user32.keybd_event(0x54, 0, KEYEVENTF_KEYUP, 0)  # T up
    ctypes.windll.user32.keybd_event(0x11, 0, KEYEVENTF_KEYUP, 0)  # Ctrl up
    return success(f"New tab opened, {addr()}.")


def cmd_close_tab() -> dict:
    KEYEVENTF_KEYUP = 0x0002
    ctypes.windll.user32.keybd_event(0x11, 0, 0, 0)
    ctypes.windll.user32.keybd_event(0x57, 0, 0, 0)
    ctypes.windll.user32.keybd_event(0x57, 0, KEYEVENTF_KEYUP, 0)
    ctypes.windll.user32.keybd_event(0x11, 0, KEYEVENTF_KEYUP, 0)
    return success(f"Tab closed, {addr()}.")


def cmd_play_media(query: str) -> dict:
    url = f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}"
    webbrowser.open(url)
    return success(f"Searching YouTube for '{query}', {addr()}.")


def cmd_search_google(query: str) -> dict:
    webbrowser.open(f"https://www.google.com/search?q={query.replace(' ', '+')}")
    return success(f"Searching Google for '{query}', {addr()}.")


def cmd_search_youtube(query: str) -> dict:
    webbrowser.open(f"https://www.youtube.com/results?search_query={query.replace(' ', '+')}")
    return success(f"Searching YouTube for '{query}', {addr()}.")


# ══════════════════════════════════════════════
# MEDIA KEYS
# ══════════════════════════════════════════════
def cmd_media_key(action: str) -> dict:
    KEY_MAP = {"play": 0xB3, "pause": 0xB3, "next": 0xB0, "prev": 0xB1}
    EXT = 0x0001; UP = 0x0002
    vk = KEY_MAP.get(action)
    if vk:
        ctypes.windll.user32.keybd_event(vk, 0, EXT, 0)
        ctypes.windll.user32.keybd_event(vk, 0, EXT | UP, 0)
    names = {"play":"Resuming","pause":"Pausing","next":"Skipping to next","prev":"Going to previous"}
    return success(f"{names.get(action,'')}, {addr()}.")


# ══════════════════════════════════════════════
# VOLUME CONTROL
# ══════════════════════════════════════════════
def cmd_set_volume(level: int) -> dict:
    level = max(0, min(100, level))
    try:
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        from comtypes import CLSCTX_ALL
        devices = AudioUtilities.GetSpeakers()
        interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        vol = interface.QueryInterface(IAudioEndpointVolume)
        vol.SetMasterVolumeLevelScalar(level / 100.0, None)
        return success(f"Volume set to {level}%, {addr()}.")
    except ImportError:
        return error(f"pycaw not installed. Run: pip install pycaw comtypes, {addr()}.")
    except Exception as e:
        return error(f"Volume control failed: {str(e)}, {addr()}.")


def cmd_volume(action: str) -> dict:
    # Try pycaw first (precise), fall back to key presses
    try:
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
        from comtypes import CLSCTX_ALL
        devices = AudioUtilities.GetSpeakers()
        interface = devices.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
        vol = interface.QueryInterface(IAudioEndpointVolume)
        cur = vol.GetMasterVolumeLevelScalar()
        if action == "up":
            new = min(1.0, cur + 0.1)
            vol.SetMasterVolumeLevelScalar(new, None)
            return success(f"Volume at {int(new*100)}%, {addr()}.")
        elif action == "down":
            new = max(0.0, cur - 0.1)
            vol.SetMasterVolumeLevelScalar(new, None)
            return success(f"Volume at {int(new*100)}%, {addr()}.")
        elif action == "mute":
            vol.SetMute(1, None)
            return success(f"Muted, {addr()}.")
        elif action == "unmute":
            vol.SetMute(0, None)
            return success(f"Unmuted, {addr()}.")
    except Exception:
        # Fallback: media keys
        EXT = 0x0001; UP = 0x0002
        VU = 0xAF; VD = 0xAE; VM = 0xAD
        if action == "up":
            for _ in range(3):
                ctypes.windll.user32.keybd_event(VU, 0, EXT, 0)
                ctypes.windll.user32.keybd_event(VU, 0, EXT|UP, 0)
            return success(f"Volume increased, {addr()}.")
        elif action == "down":
            for _ in range(3):
                ctypes.windll.user32.keybd_event(VD, 0, EXT, 0)
                ctypes.windll.user32.keybd_event(VD, 0, EXT|UP, 0)
            return success(f"Volume decreased, {addr()}.")
        elif action in ("mute","unmute"):
            ctypes.windll.user32.keybd_event(VM, 0, EXT, 0)
            ctypes.windll.user32.keybd_event(VM, 0, EXT|UP, 0)
            return success(f"Volume {'muted' if action=='mute' else 'unmuted'}, {addr()}.")
    return error(f"Volume control failed, {addr()}.")


# ══════════════════════════════════════════════
# BRIGHTNESS CONTROL
# ══════════════════════════════════════════════
def _run_brightness_ps(script: str) -> bool:
    try:
        result = subprocess.run(
            ["powershell", "-Command", script],
            capture_output=True, text=True, timeout=5
        )
        return result.returncode == 0
    except Exception:
        return False


def cmd_set_brightness(level: int) -> dict:
    level = max(0, min(100, level))
    script = f'(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,{level})'
    if _run_brightness_ps(script):
        return success(f"Brightness set to {level}%, {addr()}.")
    return error(f"Brightness control not available on this monitor, {addr()}.")


def cmd_brightness(action: str) -> dict:
    if action == "up":
        script = '(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,[Math]::Min(100,(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightness).CurrentBrightness+20))'
    else:
        script = '(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1,[Math]::Max(0,(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightness).CurrentBrightness-20))'
    if _run_brightness_ps(script):
        return success(f"Brightness {'increased' if action=='up' else 'decreased'}, {addr()}.")
    return error(f"Brightness control unavailable on external monitors, {addr()}.")


# ══════════════════════════════════════════════
# SYSTEM COMMANDS
# ══════════════════════════════════════════════
def cmd_screenshot() -> dict:
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    fp = str(SCREENSHOT_DIR / f"screenshot_{ts}.png")
    with mss.mss() as sct:
        img = sct.grab(sct.monitors[0])
        mss.tools.to_png(img.rgb, img.size, output=fp)
    return success(f"Screenshot saved: Desktop/JARVIS_Screenshots/screenshot_{ts}.png, {addr()}.", data={"path": fp})


def cmd_cancel_shutdown() -> dict:
    subprocess.run('shutdown /a', shell=True, capture_output=True)
    return success(f"Shutdown cancelled, {addr()}.")


def cmd_lock_pc() -> dict:
    ctypes.windll.user32.LockWorkStation()
    return success(f"Locking PC, {addr()}.")


def cmd_sleep_pc() -> dict:
    subprocess.run('rundll32.exe powrprof.dll,SetSuspendState 0,1,0', shell=True)
    return success(f"PC going to sleep, {addr()}.")


def cmd_restart_pc() -> dict:
    subprocess.Popen('shutdown /r /t 10', shell=True)
    return success(f"Restarting in 10 seconds, {addr()}. Say 'cancel shutdown' to abort.")


def cmd_shutdown_pc() -> dict:
    subprocess.Popen('shutdown /s /t 10', shell=True)
    return success(f"Shutting down in 10 seconds, {addr()}. Say 'cancel shutdown' to abort.")


def cmd_battery() -> dict:
    battery = psutil.sensors_battery()
    if battery:
        pct = battery.percent
        status = "charging" if battery.power_plugged else "on battery"
        sl = battery.secsleft
        if sl == psutil.POWER_TIME_UNLIMITED:
            time_str = "fully charged"
        elif sl == psutil.POWER_TIME_UNKNOWN or sl < 0:
            time_str = "calculating time remaining"
        else:
            h = sl // 3600; m = (sl % 3600) // 60
            time_str = f"{h}h {m}m remaining"
        return success(f"Battery at {pct}%, {status}. {time_str}, {addr()}.",
                       data={"percent": pct, "plugged": battery.power_plugged})
    return error(f"No battery detected — this may be a desktop PC, {addr()}.")


def cmd_cpu() -> dict:
    return success(f"CPU at {_cpu_percent}%, {addr()}.", data={"percent": _cpu_percent})


def cmd_wifi(action: str) -> dict:
    if action == "on":
        subprocess.run('netsh interface set interface "Wi-Fi" enable', shell=True, capture_output=True)
        return success(f"WiFi enabled, {addr()}.")
    else:
        subprocess.run('netsh interface set interface "Wi-Fi" disable', shell=True, capture_output=True)
        return success(f"WiFi disabled, {addr()}.")


def cmd_bluetooth() -> dict:
    os.startfile("ms-settings:bluetooth")
    return success(f"Opening Bluetooth settings, {addr()}.")


def cmd_ram() -> dict:
    mem = psutil.virtual_memory()
    used = round(mem.used / (1024**3), 1)
    total = round(mem.total / (1024**3), 1)
    return success(f"RAM: {used}GB used / {total}GB total ({mem.percent}%), {addr()}.",
                   data={"percent": mem.percent, "used": used, "total": total})


def cmd_storage() -> dict:
    lines = []
    data = []
    for p in psutil.disk_partitions():
        try:
            usage = psutil.disk_usage(p.mountpoint)
            free = round(usage.free / (1024**3), 1)
            total = round(usage.total / (1024**3), 1)
            lines.append(f"{p.device} {free}GB free of {total}GB")
            data.append({"drive": p.device, "free": free, "total": total, "percent": usage.percent})
        except Exception:
            pass
    return success(f"Storage: {'; '.join(lines)}, {addr()}.", data={"drives": data})


def cmd_speed_test() -> dict:
    webbrowser.open("https://fast.com")
    return success(f"Speed test opened in browser, {addr()}.")


def cmd_check_temp() -> dict:
    try:
        result = subprocess.run(
            ['powershell', '-Command',
             'Get-WmiObject MSAcpi_ThermalZoneTemperature -Namespace "root/wmi" | Select-Object -ExpandProperty CurrentTemperature'],
            capture_output=True, text=True, timeout=5
        )
        if result.stdout.strip():
            temp_c = round(int(result.stdout.strip().split('\n')[0]) / 10.0 - 273.15, 1)
            return success(f"CPU temperature: {temp_c}°C, {addr()}.", data={"temp_c": temp_c})
        return error(f"Temperature sensor not accessible on this device, {addr()}.")
    except Exception:
        return error(f"Temperature monitoring unavailable, {addr()}.")


# ══════════════════════════════════════════════
# PRODUCTIVITY
# ══════════════════════════════════════════════
def cmd_tell_time() -> dict:
    return success(f"It's {datetime.datetime.now().strftime('%I:%M %p')}, {addr()}.")

def cmd_tell_date() -> dict:
    return success(f"Today is {datetime.datetime.now().strftime('%A, %B %d, %Y')}, {addr()}.")

def cmd_open_calendar() -> dict:
    try:
        os.startfile("outlookcal:")
    except Exception:
        subprocess.Popen('start shell:AppsFolder\\microsoft.windowscommunicationsapps_8wekyb3d8bbwe!microsoft.windowslive.calendar', shell=True)
    return success(f"Opening Calendar, {addr()}.")

def cmd_create_note(content: str) -> dict:
    NOTES_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    note = NOTES_DIR / f"note_{ts}.txt"
    note.write_text(content, encoding='utf-8')
    return success(f"Note saved: '{content[:40]}...', {addr()}." if len(content) > 40 else f"Note saved, {addr()}.")

def cmd_read_note() -> dict:
    NOTES_DIR.mkdir(parents=True, exist_ok=True)
    notes = sorted(NOTES_DIR.glob("note_*.txt"), reverse=True)
    if notes:
        content = notes[0].read_text(encoding='utf-8')
        return success(f"Latest note: \"{content}\", {addr()}.")
    return error(f"No notes found, {addr()}.")


# ══════════════════════════════════════════════
# DEV TOOLS
# ══════════════════════════════════════════════
def cmd_git_status() -> dict:
    try:
        r = subprocess.run('git status --short', shell=True, capture_output=True, text=True, timeout=5)
        if r.stdout.strip():
            return success(f"Git status:\n{r.stdout.strip()}", data={"output": r.stdout.strip()})
        return success(f"Working directory is clean, {addr()}.")
    except Exception:
        return error(f"Not a git repo or git not installed, {addr()}.")

def cmd_git_pull() -> dict:
    try:
        r = subprocess.run('git pull', shell=True, capture_output=True, text=True, timeout=30)
        out = r.stdout.strip() or r.stderr.strip()
        return success(f"Git pull: {out}, {addr()}.")
    except Exception:
        return error(f"Git pull failed, {addr()}.")

def cmd_git_push() -> dict:
    try:
        r = subprocess.run('git push', shell=True, capture_output=True, text=True, timeout=30)
        out = r.stdout.strip() or r.stderr.strip()
        return success(f"Git push: {out}, {addr()}.")
    except Exception:
        return error(f"Git push failed, {addr()}.")

def cmd_check_version(tool: str) -> dict:
    cmds = {"python":"python --version","node":"node --version","npm":"npm --version","git":"git --version"}
    try:
        r = subprocess.run(cmds.get(tool, f"{tool} --version"), shell=True, capture_output=True, text=True, timeout=5)
        ver = r.stdout.strip() or r.stderr.strip()
        if ver:
            return success(f"{ver}, {addr()}.")
        return error(f"{tool.title()} not found, {addr()}.")
    except Exception:
        return error(f"{tool.title()} is not installed, {addr()}.")


# ══════════════════════════════════════════════
# AI CHAT FALLBACK
# ══════════════════════════════════════════════
def cmd_ai_chat(query: str) -> dict:
    q = query.lower()
    if any(w in q for w in ["code","coding","program","script","debug"]):
        return success(f"Opening VS Code for you, {addr()}. What are you working on?")
    if "unity" in q:
        return success(f"I can open Unity Hub for you, {addr()}. Say 'open unity hub'.")
    if "blender" in q:
        return success(f"Say 'open blender' and I'll launch it, {addr()}.")
    if any(w in q for w in ["game idea","game concept"]):
        import random
        ideas = [
            "A procedural dungeon crawler with rogue-like elements",
            "An AI-driven city builder with dynamic weather",
            "A multiplayer arena shooter with destructible environments",
            "A survival horror game set in a space station",
        ]
        return success(f"Idea, {addr()}: {random.choice(ideas)}")
    return success(f"I understand '{query}'. I'm optimized for system control, {addr()}. Try: open [app], battery status, take screenshot.")


# ══════════════════════════════════════════════
# MODE SWITCH
# ══════════════════════════════════════════════
def cmd_switch_mode(new_mode: str) -> dict:
    new_mode = new_mode.lower().strip()
    if new_mode not in ("jarvis","friday"):
        return error(f"Unknown mode, {addr()}.")
    if new_mode == SESSION["mode"]:
        return success(f"{ai_name()} is already active, {addr()}.")
    SESSION["mode"] = new_mode
    a = addr(); n = ai_name()
    msg = (f"All systems online, {a}. {n} is ready." if new_mode == "jarvis"
           else f"All systems online, {a}. {n} is online and ready.")
    return {"success":True,"message":msg,"mode_switch":new_mode,"data":{"mode":new_mode}}


# ══════════════════════════════════════════════
# ROUTES
# ══════════════════════════════════════════════
@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/command', methods=['POST'])
def handle_command():
    data = request.get_json()
    raw_text  = data.get('command', '').strip()
    confirmed = data.get('confirmed', False)
    if not raw_text:
        return jsonify({"success":False,"message":f"No command received, {addr()}."})
    result = execute_command(raw_text, confirmed=confirmed)
    result["current_mode"] = SESSION["mode"]
    return jsonify(result)


@app.route('/api/mode', methods=['GET','POST'])
def handle_mode():
    if request.method == 'POST':
        data = request.get_json()
        m = data.get('mode','').lower().strip()
        if m in ('jarvis','friday'):
            SESSION['mode'] = m
            return jsonify({"success":True,"mode":m})
        return jsonify({"success":False,"message":"Invalid mode."})
    return jsonify({"success":True,"mode":SESSION["mode"]})


@app.route('/api/status')
def system_status():
    battery = psutil.sensors_battery()
    mem = psutil.virtual_memory()
    now = datetime.datetime.now()
    return jsonify({
        "battery": {"percent": battery.percent if battery else None, "plugged": battery.power_plugged if battery else None},
        "ram":     {"percent": mem.percent, "used_gb": round(mem.used/(1024**3),1), "total_gb": round(mem.total/(1024**3),1)},
        "cpu":     _cpu_percent,
        "time":    now.strftime("%I:%M %p"),
        "date":    now.strftime("%a, %b %d"),
        "mode":    SESSION["mode"],
    })


# ══════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════
if __name__ == '__main__':
    print("\n" + "="*55)
    print("  J.A.R.V.I.S / F.R.I.D.A.Y v4.1 — FIXED")
    print("  Server running at http://localhost:5000")
    print("="*55 + "\n")
    app.run(host='0.0.0.0', port=5000, debug=False)
