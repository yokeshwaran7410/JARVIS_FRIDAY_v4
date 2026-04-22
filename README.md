# J.A.R.V.I.S / F.R.I.D.A.Y v4.0
## Elite AI Desktop Assistant — Full Setup Guide

---

## STEP 1 — REQUIRED SOFTWARE

Install these before anything else:

### Python 3.10+
- Download: https://www.python.org/downloads/
- During install: CHECK "Add Python to PATH"
- Verify: open CMD → type `python --version`

### Google Chrome or Microsoft Edge
- Voice recognition requires Chrome or Edge
- Firefox does NOT support the Web Speech API

### (Optional) Git
- Download: https://git-scm.com/downloads
- Needed only if you use git commands through JARVIS

---

## STEP 2 — FOLDER STRUCTURE

Place all files exactly like this:

```
JARVIS_FRIDAY/
├── app.py                  ← Flask backend (brain)
├── requirements.txt        ← Python packages list
├── start_friday.bat        ← Double-click to launch
├── install_startup.py      ← Optional: auto-start on Windows login
├── templates/
│   └── index.html          ← HUD frontend (Flask reads from here)
└── static/
    ├── css/
    │   └── style.css       ← All styling
    └── js/
        └── script.js       ← Voice, boot, particles, mode switch
```

IMPORTANT: Flask requires templates/ and static/ in exact those folder names.

---

## STEP 3 — INSTALL PYTHON PACKAGES

Open CMD in the JARVIS_FRIDAY folder, then run:

```
pip install flask mss pycaw comtypes psutil
```

OR just run:
```
pip install -r requirements.txt
```

---

## STEP 4 — RUN THE PROJECT

### Option A — Double-click (Easiest)
Double-click `start_friday.bat`
→ It installs dependencies, starts server, opens browser automatically.

### Option B — Manual (CMD)
```
cd path\to\JARVIS_FRIDAY
python app.py
```
Then open: http://localhost:5000

---

## STEP 5 — AUTO-START ON WINDOWS LOGIN (Optional)

```
python install_startup.py
```

To remove:
```
python install_startup.py --remove
```

---

## STEP 6 — VOICE SETUP

1. Open in Chrome or Edge (required for voice)
2. When prompted, ALLOW microphone access
3. The arc reactor will pulse — voice is now active
4. Say "Jarvis [command]" or "Friday [command]"

Voice commands work in English, Tamil, and Tanglish automatically.

---

## STEP 7 — KEYBOARD SHORTCUTS

| Key       | Action                    |
|-----------|---------------------------|
| /         | Focus command input       |
| Enter     | Send typed command        |
| Ctrl+M    | Switch JARVIS ↔ FRIDAY    |
| Escape    | Cancel confirmation modal |

---

## API KEYS

NO API KEYS REQUIRED.

This project runs 100% locally. No OpenAI, no cloud, no external APIs.
All system control is done via Python (subprocess, psutil, ctypes).
Voice is handled by the browser's built-in Web Speech API (free).

---

## COMMAND EXAMPLES

```
open chrome
take screenshot
battery status
volume up
brightness down
set timer for 10 minutes
create folder Projects
open downloads
shutdown pc              → asks confirm first
play believer            → opens YouTube search
search google AI news
what time is it
who are you
switch to friday
```

Tamil / Tanglish also works:
```
Jarvis chrome open pannu
Friday brightness thoda kam kar
Jarvis shutdown panna sollu
```

---

## TROUBLESHOOTING

| Problem | Fix |
|---|---|
| Voice not working | Use Chrome or Edge, allow mic |
| pycaw error | `pip install pycaw comtypes` |
| Port 5000 in use | Change port in app.py last line |
| App not opening | Check APP_REGISTRY in app.py |
| Brightness control fails | Normal on some desktops/external monitors |

---

## FEATURES

- Dual-mode: JARVIS (gold) and FRIDAY (cyan)
- Voice recognition: English, Tamil, Tanglish
- App control: Chrome, VS Code, Spotify, Discord, 30+ apps
- File control: create, delete, rename, move, zip, search
- System: battery, CPU, RAM, storage, wifi, brightness, volume
- Browser: open sites, new tab, close tab, YouTube search
- Media: play/pause/next/prev, set volume
- Productivity: timer, stopwatch, notes, time, date
- Developer: git status/pull/push, check versions
- Boot animation, arc reactor HUD, particle system
- Confirmation system for destructive commands
- Instant mode switching mid-session
- Session memory across commands
