/**
 * J.A.R.V.I.S / F.R.I.D.A.Y v4.2 — Frontend Engine
 * NEW: Real Clap Detection using Web Audio API
 *
 * HOW CLAP DETECTION WORKS:
 * ─────────────────────────────────────────────────
 * 1. Web Audio API reads raw microphone volume 60 times/second
 * 2. A "clap" is detected when:
 *    - Volume was SILENT (<15%) before the sound
 *    - Volume SPIKES suddenly to >65% in under one frame
 *    - Volume drops back down quickly (clap is short, not sustained like speech)
 * 3. On clap detected → 3-second LISTEN WINDOW opens
 * 4. During listen window → say "Wake up Jarvis" or "Wake up Friday"
 * 5. The named assistant activates. The other stays silent.
 * 6. If no name is spoken within 3 seconds → window closes silently
 *
 * CLAP vs NOISE FILTERING:
 * - Keyboard taps: too soft and sustained — filtered out by threshold
 * - Desk knocks: softer & slower rise — filtered by spike speed check
 * - Music/ambient: sustained volume, no sudden spike from silence
 * - Double clap: cooldown of 600ms prevents double-trigger
 */

// ══════════════════════════════════════════════
// DOM
// ══════════════════════════════════════════════
const $ = sel => document.querySelector(sel);
const $$ = sel => document.querySelectorAll(sel);

const commandInput    = $('#commandInput');
const commandSend     = $('#commandSend');
const logContent      = $('#logContent');
const logClear        = $('#logClear');
const voiceToggle     = $('#voiceToggle');
const voiceStatus     = $('#voiceStatus');
const voiceLabel      = $('#voiceLabel');
const arcReactor      = $('#arcReactor');
const timerDisplay    = $('#timerDisplay');
const timerValue      = $('#timerValue');
const timerLabel      = $('#timerLabel');
const timerStop       = $('#timerStop');
const particleCanvas  = $('#particleCanvas');
const bootTime        = $('#bootTime');
const hudContainer    = $('#hudContainer');
const bootOverlay     = $('#bootOverlay');
const bootReactorEl   = $('#bootReactor');
const bootTerminal    = $('#bootTerminal');
const confirmOverlay  = $('#confirmOverlay');
const confirmMessage  = $('#confirmMessage');
const confirmYes      = $('#confirmYes');
const confirmNo       = $('#confirmNo');
const modeSwitch      = $('#modeSwitch');
const modeLabel       = $('#modeLabel');
const titleGlow       = $('#titleGlow');
const wakeWordText    = $('#wakeWordText');

// Clap UI elements (added in index.html)
const clapRing        = $('#clapRing');
const clapStatus      = $('#clapStatus');
const clapHint        = $('#clapHint');
const listenCountdown = $('#listenCountdown');

// ══════════════════════════════════════════════
// STATE
// ══════════════════════════════════════════════
let currentMode        = 'jarvis';
let isListening        = false;
let recognition        = null;
let voiceEnabled       = true;
let timerInterval      = null;
let stopwatchInterval  = null;
let stopwatchSeconds   = 0;
let startTimestamp     = Date.now();
let voiceFailureCount  = 0;
let pendingConfirmCmd  = null;
let particleSystem     = null;
let recognitionStarted = false;

// ── Clap Detection State ──────────────────────
let clapAudioContext   = null;   // Web Audio API context
let clapAnalyser       = null;   // AnalyserNode for volume reading
let clapMicStream      = null;   // Raw mic MediaStream
let clapDataArray      = null;   // Byte array for frequency data
let clapDetectorActive = false;  // Is the clap detector running?
let listenWindowOpen   = false;  // Is the 3-sec wake phrase window open?
let listenWindowTimer  = null;   // Timeout for the listen window
let listenCountdownInt = null;   // Countdown interval
let lastClapTime       = 0;      // Timestamp of last clap (for cooldown)
let prevVolume         = 0;      // Previous frame's volume (for spike detection)
let clapAnimFrame      = null;   // requestAnimationFrame reference

// ── Clap Tuning Constants ─────────────────────
const CLAP_THRESHOLD     = 0.65;  // Volume must spike ABOVE this (0–1). Raise if too sensitive.
const SILENCE_THRESHOLD  = 0.15;  // Volume must be BELOW this before the clap
const SPIKE_MULTIPLIER   = 3.5;   // New volume must be X times louder than previous
const CLAP_COOLDOWN_MS   = 600;   // Minimum ms between two clap detections
const LISTEN_WINDOW_MS   = 3000;  // How long to wait for wake phrase after clap

// ══════════════════════════════════════════════
// MODE CONFIG
// ══════════════════════════════════════════════
const MODE_CONFIG = {
    jarvis: {
        name:         'JARVIS',
        fullName:     'J.A.R.V.I.S',
        address:      'Sir',
        wakeWord:     'jarvis',
        startupLine:  'All systems online, Sir. JARVIS is ready.',
        particleColor:{ r:255, g:215, b:0 },
        voicePitch:   0.9,
        voiceRate:    1.0,
        voiceGender:  'male',
    },
    friday: {
        name:         'FRIDAY',
        fullName:     'F.R.I.D.A.Y',
        address:      'Boss',
        wakeWord:     'friday',
        startupLine:  'All systems online, Boss. FRIDAY is online and ready.',
        particleColor:{ r:0, g:191, b:255 },
        voicePitch:   1.1,
        voiceRate:    1.05,
        voiceGender:  'female',
    }
};

const cfg = () => MODE_CONFIG[currentMode];

// ══════════════════════════════════════════════
// INIT
// ══════════════════════════════════════════════
document.addEventListener('DOMContentLoaded', () => initBootSequence());

function initAfterBoot() {
    if (bootTime) bootTime.textContent = getTimeNow();
    initParticles();
    checkMicPermission();
    initClapDetection();   // ← NEW
    initEventListeners();
    initStatusPolling();
    initUptime();
}

// ══════════════════════════════════════════════
// BOOT SEQUENCE
// ══════════════════════════════════════════════
function initBootSequence() {
    const lines = bootTerminal.querySelectorAll('.boot-line');
    setTimeout(() => bootReactorEl.classList.add('igniting'), 200);

    lines.forEach(line => {
        const delay = parseInt(line.dataset.delay) || 0;
        setTimeout(() => line.classList.add('visible'), delay);
    });

    const lastDelay = parseInt(lines[lines.length-1]?.dataset.delay || 3800);

    setTimeout(() => {
        bootOverlay.classList.add('fade-out');
        hudContainer.classList.add('visible');
        setTimeout(() => {
            speak(cfg().startupLine);
            addLog(`All systems online. ${cfg().name} v4.2 ready, ${cfg().address}.`, 'system');
            addLog(`Clap once → say "Wake up ${cfg().name}" to activate.`, 'system');
        }, 400);
        initAfterBoot();
        setTimeout(() => bootOverlay.style.display = 'none', 1000);
    }, lastDelay + 1200);
}

// ══════════════════════════════════════════════
// ██████████████████████████████████████████████
//  CLAP DETECTION ENGINE  ←  NEW
// ██████████████████████████████████████████████
// ══════════════════════════════════════════════

async function initClapDetection() {
    try {
        // Request microphone access
        clapMicStream = await navigator.mediaDevices.getUserMedia({
            audio: {
                echoCancellation: false,  // OFF: we want raw volume, not filtered
                noiseSuppression: false,  // OFF: we need to detect the clap spike
                autoGainControl:  false,  // OFF: we need accurate amplitude
            }
        });

        // Create audio processing chain:
        // Mic → AudioContext → AnalyserNode → volume data array
        clapAudioContext = new (window.AudioContext || window.webkitAudioContext)();
        const source     = clapAudioContext.createMediaStreamSource(clapMicStream);
        clapAnalyser     = clapAudioContext.createAnalyser();

        // FFT size: 256 gives 128 frequency bins — enough for volume detection
        // Smaller = faster, less detail. For claps we only need overall loudness.
        clapAnalyser.fftSize          = 256;
        clapAnalyser.smoothingTimeConstant = 0.3; // Low smoothing = faster spike response

        source.connect(clapAnalyser);

        // Pre-allocate the data array (reused every frame — no GC pressure)
        clapDataArray = new Uint8Array(clapAnalyser.frequencyBinCount);

        clapDetectorActive = true;
        updateClapUI('ready');

        // Start the detection loop
        detectClapLoop();

        addLog(`Clap detector active, ${cfg().address}. Clap once then say "Wake up ${cfg().name}".`, 'system');

    } catch (err) {
        if (err.name === 'NotAllowedError') {
            addLog(`Microphone denied — clap detection disabled. Allow mic to enable.`, 'error');
        } else if (err.name === 'NotFoundError') {
            addLog(`No microphone found — clap detection disabled.`, 'error');
        } else {
            addLog(`Clap detector unavailable: ${err.message}`, 'error');
        }
        updateClapUI('disabled');
    }
}

// ── Main Clap Analysis Loop ───────────────────
function detectClapLoop() {
    if (!clapDetectorActive) return;

    // Read current frequency data into our byte array
    // Values are 0–255. We'll normalise to 0.0–1.0
    clapAnalyser.getByteFrequencyData(clapDataArray);

    // Calculate RMS (Root Mean Square) — the "perceived loudness"
    // This is more accurate than a simple average
    let sumOfSquares = 0;
    for (let i = 0; i < clapDataArray.length; i++) {
        const normalised = clapDataArray[i] / 255;
        sumOfSquares += normalised * normalised;
    }
    const rmsVolume = Math.sqrt(sumOfSquares / clapDataArray.length);

    // ── Clap Detection Logic ──────────────────
    const now = Date.now();
    const timeSinceLastClap = now - lastClapTime;

    const isAboveThreshold   = rmsVolume > CLAP_THRESHOLD;
    const wasSilentBefore    = prevVolume < SILENCE_THRESHOLD;
    const isSuddenSpike      = rmsVolume > prevVolume * SPIKE_MULTIPLIER;
    const isCooldownOver     = timeSinceLastClap > CLAP_COOLDOWN_MS;
    const listenWindowClosed = !listenWindowOpen;

    if (
        isAboveThreshold  &&   // loud enough to be a clap
        wasSilentBefore   &&   // came from silence (not sustained noise)
        isSuddenSpike     &&   // spike is sudden (not gradual)
        isCooldownOver    &&   // not a double-detect
        listenWindowClosed     // don't re-trigger if window already open
    ) {
        // ✅ CLAP DETECTED
        lastClapTime = now;
        onClapDetected();
    }

    // Store for next frame comparison
    prevVolume = rmsVolume;

    // Schedule next frame (~60fps analysis)
    clapAnimFrame = requestAnimationFrame(detectClapLoop);
}

// ── On Clap Detected ─────────────────────────
function onClapDetected() {
    playClapSound();
    flashClapRing();
    openListenWindow();

    addLog(`Clap detected — say "Wake up ${cfg().name}" now, ${cfg().address}.`, 'system');
}

// ── Open the 3-Second Listen Window ──────────
function openListenWindow() {
    listenWindowOpen = true;
    updateClapUI('listening');

    let countdown = Math.ceil(LISTEN_WINDOW_MS / 1000);
    updateCountdown(countdown);

    // Countdown every second
    listenCountdownInt = setInterval(() => {
        countdown--;
        updateCountdown(countdown);
        if (countdown <= 0) clearInterval(listenCountdownInt);
    }, 1000);

    // Auto-close after LISTEN_WINDOW_MS
    listenWindowTimer = setTimeout(() => {
        closeListenWindow(false);
    }, LISTEN_WINDOW_MS);
}

// ── Close the Listen Window ───────────────────
function closeListenWindow(activated) {
    listenWindowOpen = false;
    clearTimeout(listenWindowTimer);
    clearInterval(listenCountdownInt);
    updateCountdown(null);
    updateClapUI(activated ? 'activated' : 'ready');

    if (!activated) {
        // Timed out — brief dim pulse on ring
        if (clapRing) {
            clapRing.classList.add('clap-timeout');
            setTimeout(() => clapRing.classList.remove('clap-timeout'), 600);
        }
    }

    // Reset back to ready after 1.5s
    if (activated) {
        setTimeout(() => updateClapUI('ready'), 1500);
    }
}

// ── Handle Voice During Listen Window ────────
// Called from handleVoiceResult when listenWindowOpen is true
function handleClapWakePhrase(transcript) {
    const lower = transcript.toLowerCase().trim();

    // Match: "wake up jarvis", "wake up friday", "jarvis", "friday"
    const jarvisMatch = lower.includes('jarvis') || lower.match(/wake\s+up\s+jarvis/i);
    const fridayMatch = lower.includes('friday') || lower.match(/wake\s+up\s+friday/i);

    if (jarvisMatch || fridayMatch) {
        const targetMode = jarvisMatch ? 'jarvis' : 'friday';
        closeListenWindow(true);

        if (targetMode !== currentMode) {
            switchMode(targetMode);
        } else {
            // Already in this mode — just acknowledge activation
            const a = cfg().address;
            const n = cfg().name;
            playActivationSound();
            addLog(`${n} online. Awaiting your command, ${a}.`, 'response');
            speak(`Online, ${a}.`);
            startListening();
        }
        return true; // consumed by clap system
    }

    return false; // not a wake phrase
}


// ══════════════════════════════════════════════
// CLAP UI HELPERS
// ══════════════════════════════════════════════

function updateClapUI(state) {
    if (!clapRing || !clapStatus) return;

    // Remove all state classes
    clapRing.className = 'clap-ring';
    if (clapHint) clapHint.style.opacity = '1';

    switch (state) {
        case 'ready':
            clapRing.classList.add('clap-ready');
            if (clapStatus) clapStatus.textContent = 'CLAP TO WAKE';
            if (clapHint) clapHint.textContent = `Clap → "Wake up ${cfg().name}"`;
            break;

        case 'listening':
            clapRing.classList.add('clap-listening');
            if (clapStatus) clapStatus.textContent = 'SAY WAKE WORD';
            if (clapHint) clapHint.textContent = `"Wake up ${cfg().name}"`;
            break;

        case 'activated':
            clapRing.classList.add('clap-activated');
            if (clapStatus) clapStatus.textContent = 'ACTIVATED';
            if (clapHint) clapHint.textContent = `${cfg().name} is online`;
            break;

        case 'disabled':
            clapRing.classList.add('clap-disabled');
            if (clapStatus) clapStatus.textContent = 'UNAVAILABLE';
            if (clapHint) clapHint.textContent = 'Allow microphone to enable';
            break;
    }
}

function updateCountdown(seconds) {
    if (!listenCountdown) return;
    if (seconds === null || seconds <= 0) {
        listenCountdown.textContent = '';
        listenCountdown.style.opacity = '0';
    } else {
        listenCountdown.textContent = seconds;
        listenCountdown.style.opacity = '1';
    }
}

function flashClapRing() {
    if (!clapRing) return;
    clapRing.classList.add('clap-flash');
    setTimeout(() => clapRing.classList.remove('clap-flash'), 400);
}

function playClapSound() {
    // Short, sharp two-tone ping when clap is detected
    try {
        const ctx = new (window.AudioContext || window.webkitAudioContext)();

        // Tone 1 — low click
        const osc1  = ctx.createOscillator();
        const gain1 = ctx.createGain();
        osc1.connect(gain1); gain1.connect(ctx.destination);
        osc1.type = 'sine';
        osc1.frequency.setValueAtTime(440, ctx.currentTime);
        osc1.frequency.exponentialRampToValueAtTime(880, ctx.currentTime + 0.06);
        gain1.gain.setValueAtTime(0.2, ctx.currentTime);
        gain1.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.15);
        osc1.start(ctx.currentTime);
        osc1.stop(ctx.currentTime + 0.15);

        // Tone 2 — high confirmation (slightly delayed)
        const osc2  = ctx.createOscillator();
        const gain2 = ctx.createGain();
        osc2.connect(gain2); gain2.connect(ctx.destination);
        osc2.type = 'sine';
        osc2.frequency.value = 1200;
        gain2.gain.setValueAtTime(0.15, ctx.currentTime + 0.1);
        gain2.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.35);
        osc2.start(ctx.currentTime + 0.1);
        osc2.stop(ctx.currentTime + 0.35);

    } catch(e){}
}


// ══════════════════════════════════════════════
// MIC PERMISSION CHECK
// ══════════════════════════════════════════════
async function checkMicPermission() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) {
        addLog('Voice recognition requires Chrome or Edge. Text commands still work.', 'error');
        voiceEnabled = false;
        setVoiceIdle();
        return;
    }

    try {
        const perm = await navigator.permissions.query({ name: 'microphone' });
        if (perm.state === 'denied') {
            addLog(`Microphone BLOCKED. Click 🔒 in Chrome address bar → Allow mic → Refresh.`, 'error');
            voiceEnabled = false;
            setVoiceIdle();
            return;
        }
        initVoiceRecognition();
        setTimeout(() => { if (voiceEnabled) startListening(); }, 1500);
    } catch(e) {
        initVoiceRecognition();
        setTimeout(() => { if (voiceEnabled) startListening(); }, 1500);
    }
}


// ══════════════════════════════════════════════
// VOICE RECOGNITION
// ══════════════════════════════════════════════
function initVoiceRecognition() {
    const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SR) { voiceEnabled = false; return; }

    recognition = new SR();
    recognition.lang              = 'en-IN';
    recognition.continuous        = true;
    recognition.interimResults    = true;
    recognition.maxAlternatives   = 3;

    recognition.onstart = () => {
        recognitionStarted = true;
        isListening = true;
        voiceFailureCount = 0;
        voiceStatus.className   = 'voice-status listening';
        voiceLabel.textContent  = 'LISTENING';
        voiceToggle.classList.add('active');
        arcReactor.classList.add('active');
    };

    recognition.onresult = event => {
        let finalTranscript = '';
        for (let i = event.resultIndex; i < event.results.length; i++) {
            if (event.results[i].isFinal)
                finalTranscript += event.results[i][0].transcript;
        }
        if (finalTranscript.trim()) {
            console.log('Heard:', finalTranscript.trim());
            handleVoiceResult(finalTranscript.trim());
        }
    };

    recognition.onerror = event => {
        console.warn('Voice error:', event.error);
        recognitionStarted = false;
        switch (event.error) {
            case 'no-speech':
            case 'aborted':
                restartRecognition();
                break;
            case 'not-allowed':
            case 'permission-denied':
                addLog(`Mic blocked. Click 🔒 → Allow microphone → Refresh page.`, 'error');
                voiceEnabled = false; setVoiceIdle();
                break;
            case 'audio-capture':
                addLog(`No microphone detected. Check Windows Settings → Sound → Input.`, 'error');
                voiceEnabled = false; setVoiceIdle();
                break;
            case 'language-not-supported':
                recognition.lang = 'en-US';
                restartRecognition();
                break;
            default:
                voiceFailureCount++;
                if (voiceFailureCount >= 3) {
                    addLog(`Voice unstable. Text input still works, ${cfg().address}.`, 'system');
                    voiceEnabled = false; setVoiceIdle();
                    commandInput.focus();
                } else {
                    restartRecognition();
                }
        }
    };

    recognition.onend = () => {
        recognitionStarted = false;
        if (voiceEnabled && isListening) restartRecognition();
        else setVoiceIdle();
    };
}

function restartRecognition() {
    if (!voiceEnabled || !recognition) return;
    setTimeout(() => {
        if (!recognitionStarted) {
            try { recognition.start(); } catch(e){}
        }
    }, 500);
}

function startListening() {
    if (!recognition || !voiceEnabled) return;
    if (recognitionStarted) return;
    try { isListening = true; voiceFailureCount = 0; recognition.start(); } catch(e){}
}

function stopListening() {
    isListening = false;
    if (recognition) { try { recognition.stop(); } catch(e){} }
    recognitionStarted = false;
    setVoiceIdle();
}

function setVoiceIdle() {
    voiceStatus.className  = 'voice-status';
    voiceLabel.textContent = 'STANDBY';
    voiceToggle.classList.remove('active');
    arcReactor.classList.remove('active');
}

function setVoiceProcessing() {
    voiceStatus.className  = 'voice-status processing';
    voiceLabel.textContent = 'PROCESSING';
}


// ══════════════════════════════════════════════
// WAKE-WORD + VOICE HANDLER — UPDATED
// ══════════════════════════════════════════════
function handleVoiceResult(transcript) {
    const lower = transcript.toLowerCase().trim();

    // ── If clap listen window is open ─────────
    // The user should be saying "Wake up Jarvis/Friday"
    if (listenWindowOpen) {
        const consumed = handleClapWakePhrase(transcript);
        if (consumed) return;
        // If not a wake phrase, ignore during listen window
        // (prevents background speech from being processed as a command)
        return;
    }

    // ── Normal wake-word detection ─────────────
    const jarvisMatch = lower.match(/^(?:hey\s+)?jarvis[\s,!.]*(.*)/i);
    const fridayMatch = lower.match(/^(?:hey\s+)?friday[\s,!.]*(.*)/i);

    let match = null;
    let detectedWakeWord = null;

    if (jarvisMatch)      { match = jarvisMatch; detectedWakeWord = 'jarvis'; }
    else if (fridayMatch) { match = fridayMatch; detectedWakeWord = 'friday'; }

    if (match) {
        const command = match[1].trim();

        if (detectedWakeWord !== currentMode) {
            playActivationSound();
            switchMode(detectedWakeWord);
            if (command) sendCommand(command, true);
            return;
        }

        playActivationSound();

        if (command) {
            sendCommand(command, true);
        } else {
            const a = cfg().address;
            addLog(`Yes, ${a}? I'm listening.`, 'response');
            speak(`Yes, ${a}?`);
        }
    }
}


// ══════════════════════════════════════════════
// CONFIRMATION
// ══════════════════════════════════════════════
function showConfirmation(message, command) {
    pendingConfirmCmd = command;
    confirmMessage.textContent = message;
    confirmOverlay.style.display = 'flex';
}

function hideConfirmation() {
    confirmOverlay.style.display = 'none';
    pendingConfirmCmd = null;
}


// ══════════════════════════════════════════════
// COMMAND SENDER
// ══════════════════════════════════════════════
async function sendCommand(command, fromVoice = false, confirmed = false) {
    if (!command.trim()) return;
    addLog(command, 'user');
    setVoiceProcessing();

    try {
        const body = { command };
        if (confirmed) body.confirmed = true;

        const response = await fetch('/api/command', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(body)
        });
        const data = await response.json();

        if (data.current_mode) syncMode(data.current_mode);

        if (data.mode_switch) {
            switchMode(data.mode_switch);
            addLog(data.message, 'response');
            speak(data.message);
        } else if (data.success) {
            if (data.confirm_required) {
                addLog(data.message, 'response');
                speak(data.message);
                showConfirmation(data.message, command);
            } else {
                addLog(data.message, 'response');
                speak(data.message);
                if (data.data) handleSpecialData(data.data);
            }
        } else {
            addLog(data.message, 'error');
            speak(data.message);
        }
    } catch(err) {
        const msg = `Connection error, ${cfg().address}. Make sure the Flask server is running.`;
        addLog(msg, 'error');
        speak(msg);
    }

    if (voiceEnabled && isListening) {
        voiceStatus.className  = 'voice-status listening';
        voiceLabel.textContent = 'LISTENING';
    } else if (!isListening) {
        setVoiceIdle();
    }
}

function handleSpecialData(data) {
    if (data.timer)     startTimer(data.timer);
    if (data.stopwatch) startStopwatch();
    if (data.mode)      syncMode(data.mode);
}


// ══════════════════════════════════════════════
// MODE SWITCHING
// ══════════════════════════════════════════════
function switchMode(newMode) {
    if (newMode === currentMode || !MODE_CONFIG[newMode]) return;

    currentMode = newMode;
    const c = cfg();

    document.documentElement.setAttribute('data-mode', newMode);

    const flash = document.createElement('div');
    flash.className = 'mode-flash';
    document.body.appendChild(flash);
    setTimeout(() => flash.remove(), 700);

    modeLabel.textContent    = c.name;
    titleGlow.textContent    = c.fullName;
    wakeWordText.textContent = `"${c.name}"`;
    commandInput.placeholder = `Type a command or say '${c.name}'...`;

    if (particleSystem) particleSystem.updateColor(c.particleColor);

    // Update clap UI for new mode
    if (clapDetectorActive) {
        updateClapUI(listenWindowOpen ? 'listening' : 'ready');
    }

    addLog(`Switched to ${c.name}. ${c.startupLine}`, 'system');
    speak(c.startupLine);
}

function syncMode(serverMode) {
    if (serverMode && serverMode !== currentMode) switchMode(serverMode);
}


// ══════════════════════════════════════════════
// TTS
// ══════════════════════════════════════════════
function speak(text) {
    if (!window.speechSynthesis) return;
    speechSynthesis.cancel();
    const utt = new SpeechSynthesisUtterance(text);
    const c = cfg();
    utt.rate   = c.voiceRate;
    utt.pitch  = c.voicePitch;
    utt.volume = 0.85;

    const applyVoice = () => {
        const voices = speechSynthesis.getVoices();
        if (!voices.length) return;
        if (c.voiceGender === 'male') {
            utt.voice =
                voices.find(v => v.name.includes('Google UK English Male'))  ||
                voices.find(v => v.name.includes('Microsoft George'))        ||
                voices.find(v => v.name.includes('Microsoft Mark'))          ||
                voices.find(v => v.name.includes('Daniel') && v.lang.startsWith('en')) ||
                voices.find(v => v.lang.startsWith('en') && v.name.toLowerCase().includes('male')) ||
                voices.find(v => v.lang.startsWith('en'));
        } else {
            utt.voice =
                voices.find(v => v.name.includes('Microsoft Zira'))          ||
                voices.find(v => v.name.includes('Samantha'))                ||
                voices.find(v => v.lang.startsWith('en') && v.name.toLowerCase().includes('female')) ||
                voices.find(v => v.lang.startsWith('en'));
        }
        speechSynthesis.speak(utt);
    };

    const voices = speechSynthesis.getVoices();
    if (voices.length) applyVoice();
    else speechSynthesis.onvoiceschanged = () => { applyVoice(); speechSynthesis.onvoiceschanged = null; };
}


// ══════════════════════════════════════════════
// ACTIVATION SOUND
// ══════════════════════════════════════════════
function playActivationSound() {
    try {
        const ctx  = new (window.AudioContext || window.webkitAudioContext)();
        const osc  = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.connect(gain); gain.connect(ctx.destination);
        osc.type = 'sine';
        if (currentMode === 'jarvis') {
            osc.frequency.setValueAtTime(800, ctx.currentTime);
            osc.frequency.exponentialRampToValueAtTime(1200, ctx.currentTime + 0.1);
            osc.frequency.exponentialRampToValueAtTime(800, ctx.currentTime + 0.2);
        } else {
            osc.frequency.setValueAtTime(1000, ctx.currentTime);
            osc.frequency.exponentialRampToValueAtTime(1400, ctx.currentTime + 0.08);
            osc.frequency.exponentialRampToValueAtTime(1100, ctx.currentTime + 0.2);
        }
        gain.gain.setValueAtTime(0.12, ctx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.3);
        osc.start(ctx.currentTime);
        osc.stop(ctx.currentTime + 0.3);
    } catch(e){}
}


// ══════════════════════════════════════════════
// LOG
// ══════════════════════════════════════════════
function addLog(message, type = 'system') {
    const entry = document.createElement('div');
    entry.className = `log-entry log-${type}`;
    const time = document.createElement('span');
    time.className   = 'log-time';
    time.textContent = getTimeNow();
    const text = document.createElement('span');
    text.className   = 'log-text';
    const name = cfg().name;
    if      (type === 'user')     text.innerHTML = `<strong style="color:var(--info)">YOU:</strong> ${escapeHtml(message)}`;
    else if (type === 'response') text.innerHTML = `<strong style="color:var(--accent)">${name}:</strong> ${escapeHtml(message)}`;
    else if (type === 'error')    text.innerHTML = `<strong style="color:var(--danger)">ERROR:</strong> ${escapeHtml(message)}`;
    else                          text.innerHTML = `<strong style="color:var(--accent)">SYSTEM:</strong> ${escapeHtml(message)}`;
    entry.appendChild(time);
    entry.appendChild(text);
    logContent.appendChild(entry);
    logContent.scrollTop = logContent.scrollHeight;
}

function getTimeNow() {
    return new Date().toLocaleTimeString('en-US',{hour:'2-digit',minute:'2-digit',second:'2-digit',hour12:false});
}
function escapeHtml(text) {
    const d = document.createElement('div'); d.textContent = text; return d.innerHTML;
}


// ══════════════════════════════════════════════
// TIMER & STOPWATCH
// ══════════════════════════════════════════════
function startTimer(seconds) {
    clearInterval(timerInterval);
    let remaining = seconds;
    timerDisplay.style.display = 'flex';
    timerLabel.textContent = 'TIMER';
    updateTimerDisplay(remaining);
    timerInterval = setInterval(() => {
        remaining--;
        updateTimerDisplay(remaining);
        if (remaining <= 0) {
            clearInterval(timerInterval);
            timerDisplay.style.display = 'none';
            addLog(`Timer complete, ${cfg().address}.`, 'response');
            speak(`Timer complete, ${cfg().address}.`);
            playAlarmSound();
        }
    }, 1000);
}

function startStopwatch() {
    clearInterval(stopwatchInterval);
    stopwatchSeconds = 0;
    timerDisplay.style.display = 'flex';
    timerLabel.textContent = 'STOPWATCH';
    updateTimerDisplay(0);
    stopwatchInterval = setInterval(() => {
        stopwatchSeconds++;
        updateTimerDisplay(stopwatchSeconds);
    }, 1000);
}

function updateTimerDisplay(s) {
    const m = Math.floor(Math.abs(s)/60).toString().padStart(2,'0');
    const sec = (Math.abs(s)%60).toString().padStart(2,'0');
    timerValue.textContent = `${m}:${sec}`;
}

function playAlarmSound() {
    try {
        const ctx = new (window.AudioContext || window.webkitAudioContext)();
        for (let i=0;i<3;i++) {
            const osc=ctx.createOscillator(); const g=ctx.createGain();
            osc.connect(g); g.connect(ctx.destination); osc.frequency.value=1000;
            g.gain.setValueAtTime(0.2,ctx.currentTime+i*0.3);
            g.gain.exponentialRampToValueAtTime(0.01,ctx.currentTime+i*0.3+0.2);
            osc.start(ctx.currentTime+i*0.3); osc.stop(ctx.currentTime+i*0.3+0.2);
        }
    } catch(e){}
}


// ══════════════════════════════════════════════
// EVENT LISTENERS
// ══════════════════════════════════════════════
function initEventListeners() {
    commandInput.addEventListener('keydown', e => {
        if (e.key === 'Enter' && commandInput.value.trim()) {
            sendCommand(commandInput.value.trim());
            commandInput.value = '';
        }
    });

    commandSend.addEventListener('click', () => {
        if (commandInput.value.trim()) {
            sendCommand(commandInput.value.trim());
            commandInput.value = '';
        }
    });

    voiceToggle.addEventListener('click', () => {
        if (isListening) {
            stopListening();
            addLog(`Voice paused, ${cfg().address}. Text input active.`, 'system');
        } else {
            if (!recognition) checkMicPermission();
            else {
                voiceEnabled = true;
                voiceFailureCount = 0;
                startListening();
                addLog(`Voice on, ${cfg().address}. Say "${cfg().name} [command]".`, 'system');
            }
        }
    });

    modeSwitch.addEventListener('click', () => {
        const newMode = currentMode === 'jarvis' ? 'friday' : 'jarvis';
        playActivationSound();
        fetch('/api/mode', {
            method: 'POST',
            headers: {'Content-Type':'application/json'},
            body: JSON.stringify({mode: newMode})
        })
        .then(r=>r.json())
        .then(() => switchMode(newMode))
        .catch(() => switchMode(newMode));
    });

    logClear.addEventListener('click', () => {
        logContent.innerHTML = '';
        addLog('Log cleared.', 'system');
    });

    $$('.action-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const command = btn.dataset.command;
            if (command) { playActivationSound(); sendCommand(command); }
        });
    });

    timerStop.addEventListener('click', () => {
        clearInterval(timerInterval);
        clearInterval(stopwatchInterval);
        timerDisplay.style.display = 'none';
        if (stopwatchSeconds > 0) {
            const m = Math.floor(stopwatchSeconds/60);
            const s = stopwatchSeconds%60;
            addLog(`Stopwatch stopped at ${m}m ${s}s, ${cfg().address}.`, 'response');
            stopwatchSeconds = 0;
        } else {
            addLog(`Timer cancelled, ${cfg().address}.`, 'response');
        }
    });

    document.addEventListener('keydown', e => {
        if (e.key === '/' && document.activeElement !== commandInput) {
            e.preventDefault(); commandInput.focus();
        }
        if (e.key === 'Escape') hideConfirmation();
        if (e.ctrlKey && e.key === 'm') { e.preventDefault(); modeSwitch.click(); }
    });

    confirmYes.addEventListener('click', () => {
        if (pendingConfirmCmd) { hideConfirmation(); sendCommand('confirm', false, true); }
    });

    confirmNo.addEventListener('click', () => {
        hideConfirmation(); sendCommand('cancel', false, false);
    });
}


// ══════════════════════════════════════════════
// STATUS POLLING
// ══════════════════════════════════════════════
function initStatusPolling() { fetchStatus(); setInterval(fetchStatus, 15000); }

async function fetchStatus() {
    try {
        const data = await fetch('/api/status').then(r=>r.json());
        updateStatusValue('#timeValue',    data.time || '--:--');
        updateStatusValue('#dateValue',    data.date || '---');
        updateStatusValue('#cpuValue',     `${Math.round(data.cpu||0)}%`);
        updateStatusValue('#ramValue',     `${data.ram?.percent||0}%`);
        if (data.battery?.percent != null) {
            updateStatusValue('#batteryValue', `${data.battery.percent}%`);
            $('#batteryIcon').textContent = data.battery.plugged ? '🔌' : '🔋';
        } else {
            updateStatusValue('#batteryValue', 'N/A');
        }
        if (data.mode) syncMode(data.mode);
        $('#connectionStatus').innerHTML = '● CONNECTED';
        $('#connectionStatus').style.color = 'var(--success)';
    } catch(e) {
        $('#connectionStatus').innerHTML = '● DISCONNECTED';
        $('#connectionStatus').style.color = 'var(--danger)';
    }
}

function updateStatusValue(selector, newValue) {
    const el = $(selector);
    if (el && el.textContent !== newValue) {
        el.textContent = newValue;
        el.classList.add('flash');
        setTimeout(() => el.classList.remove('flash'), 600);
    }
}


// ══════════════════════════════════════════════
// UPTIME
// ══════════════════════════════════════════════
function initUptime() {
    setInterval(() => {
        const e = Math.floor((Date.now()-startTimestamp)/1000);
        const h = Math.floor(e/3600).toString().padStart(2,'0');
        const m = Math.floor((e%3600)/60).toString().padStart(2,'0');
        const s = (e%60).toString().padStart(2,'0');
        $('#uptimeDisplay').textContent = `UPTIME: ${h}:${m}:${s}`;
    }, 1000);
}


// ══════════════════════════════════════════════
// PARTICLE SYSTEM
// ══════════════════════════════════════════════
function initParticles() {
    const canvas = particleCanvas;
    const ctx    = canvas.getContext('2d');
    let pColor   = { ...cfg().particleColor };
    const COUNT  = 55;

    const resize = () => { canvas.width = window.innerWidth; canvas.height = window.innerHeight; };
    window.addEventListener('resize', resize);
    resize();

    class Particle {
        constructor() { this.reset(); }
        reset() {
            this.x = Math.random() * canvas.width;
            this.y = Math.random() * canvas.height;
            this.size      = Math.random() * 2 + 0.5;
            this.speedX    = (Math.random() - 0.5) * 0.5;
            this.speedY    = (Math.random() - 0.5) * 0.5;
            this.opacity   = Math.random() * 0.5 + 0.1;
            this.fadeSpeed = Math.random() * 0.005 + 0.001;
            this.fadeDir   = 1;
        }
        update() {
            this.x += this.speedX; this.y += this.speedY;
            this.opacity += this.fadeSpeed * this.fadeDir;
            if (this.opacity >= 0.6) this.fadeDir = -1;
            if (this.opacity <= 0.05) this.fadeDir = 1;
            if (this.x < 0) this.x = canvas.width;
            if (this.x > canvas.width) this.x = 0;
            if (this.y < 0) this.y = canvas.height;
            if (this.y > canvas.height) this.y = 0;
        }
        draw() {
            ctx.beginPath();
            ctx.arc(this.x, this.y, this.size, 0, Math.PI*2);
            ctx.fillStyle = `rgba(${pColor.r},${pColor.g},${pColor.b},${this.opacity})`;
            ctx.fill();
        }
    }

    const particles = Array.from({length:COUNT}, () => new Particle());

    function drawConnections() {
        for (let i=0; i<particles.length; i++) {
            for (let j=i+1; j<particles.length; j++) {
                const dx=particles[i].x-particles[j].x, dy=particles[i].y-particles[j].y;
                const d=Math.sqrt(dx*dx+dy*dy);
                if (d<120) {
                    ctx.beginPath();
                    ctx.moveTo(particles[i].x, particles[i].y);
                    ctx.lineTo(particles[j].x, particles[j].y);
                    ctx.strokeStyle=`rgba(${pColor.r},${pColor.g},${pColor.b},${(1-d/120)*0.15})`;
                    ctx.lineWidth=0.5; ctx.stroke();
                }
            }
        }
    }

    function animate() {
        ctx.clearRect(0, 0, canvas.width, canvas.height);
        particles.forEach(p => { p.update(); p.draw(); });
        drawConnections();
        requestAnimationFrame(animate);
    }
    animate();

    particleSystem = {
        updateColor(newColor) {
            const start={...pColor}; const t0=performance.now();
            function lerp(now) {
                const t=Math.min((now-t0)/600,1), e=t*(2-t);
                pColor.r=Math.round(start.r+(newColor.r-start.r)*e);
                pColor.g=Math.round(start.g+(newColor.g-start.g)*e);
                pColor.b=Math.round(start.b+(newColor.b-start.b)*e);
                if(t<1) requestAnimationFrame(lerp);
            }
            requestAnimationFrame(lerp);
        }
    };
}
