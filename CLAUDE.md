# CLAUDE.md

This file provides context for Claude Code when working on this repository.

## What is ShoutFlow

ShoutFlow is a free, open-source system-wide voice-to-text tool for Windows, modeled after Wispr Flow. It uses OpenAI's Whisper API (cloud, not local) for speech-to-text and GPT-4o-mini for post-processing. Text is injected into any active application via clipboard + Ctrl+V.

## Tech Stack

- **Language:** Python 3.10+ (developed on 3.13)
- **UI:** PyQt6 (settings window, recording overlay), pystray (system tray icon)
- **Audio:** sounddevice (16kHz mono capture), numpy (buffer handling)
- **AI:** OpenAI API — `whisper-1` for transcription, `gpt-4o-mini` for post-processing
- **Input:** pynput (global hotkeys), pyperclip (clipboard), pywin32 + psutil (window detection)
- **Config:** JSON files in `%APPDATA%\ShoutFlow\` — managed by dataclass-based SettingsManager

## Architecture

The entry point is `shoutflow/main.py` which instantiates the `ShoutFlow` class. This class orchestrates the full pipeline:

1. `HotkeyListener` detects keypress → calls `_on_recording_start`
2. `AudioRecorder` captures mic audio into a WAV buffer
3. On key release → `_on_recording_stop` → background thread runs `_process_audio`
4. `Transcriber` sends WAV to Whisper API (with dictionary prompt hints)
5. `PostProcessor` sends raw text to GPT-4o-mini (with tone-specific system prompt from `prompts.py`)
6. `TextInjector` places result on clipboard and simulates Ctrl+V
7. Original clipboard contents are preserved/restored

The Qt event loop runs on the main thread (required for overlay). The system tray runs on a daemon thread. Audio processing runs on daemon threads.

## Key Design Decisions

- **Cloud Whisper, not local** — user explicitly wants OpenAI Whisper API, not local whisper models
- **Clipboard + Ctrl+V injection** — chosen over alternatives (SendKeys, pyautogui) for maximum app compatibility
- **Per-app tone detection** — `window_detect.py` uses `win32gui.GetForegroundWindow()` + `psutil` to get the process name, which maps to a tone (developer/casual/professional/general) via `config.settings.app_tones`
- **Personal dictionary** feeds into both Whisper prompt hints (improves recognition) and GPT system prompts (improves formatting)
- **Snippet library** is processed by GPT — snippets are passed in the system prompt so GPT can expand trigger phrases

## File Layout

```
shoutflow/
├── main.py              # ShoutFlow class — main orchestrator
├── audio/recorder.py    # AudioRecorder — sounddevice mic → WAV bytes
├── ai/transcriber.py    # Transcriber — Whisper API wrapper
├── ai/processor.py      # PostProcessor — GPT-4o-mini wrapper
├── ai/prompts.py        # System prompts per tone (developer/casual/professional/general)
├── input/hotkey.py      # HotkeyListener — pynput global hotkey (hold + toggle modes)
├── input/injector.py    # TextInjector — clipboard + Ctrl+V paste
├── input/window_detect.py # get_active_window(), detect_tone() via Win32
├── ui/tray.py           # SystemTray — pystray icon with context menu
├── ui/overlay.py        # RecordingOverlay — PyQt6 floating indicator
├── ui/settings.py       # SettingsWindow — PyQt6 tabbed dialog
├── config/settings.py   # SettingsManager + Settings dataclass
├── config/dictionary.py # DictionaryManager — word list persistence
├── config/snippets.py   # SnippetManager — trigger→expansion map
└── utils/logger.py      # Logging configuration
```

## Common Tasks

### Running the app
```bash
python -m shoutflow.main
```

### Adding a dependency
Add to `requirements.txt` and run `pip install -r requirements.txt`.

### Changing the default hotkey or settings
Edit the `Settings` dataclass defaults in `shoutflow/config/settings.py`. User overrides are stored in `%APPDATA%\ShoutFlow\config.json`.

### Adding a new tone/context
1. Add the system prompt in `shoutflow/ai/prompts.py`
2. Add it to the `TONE_MAP` dict in the same file
3. Add default app mappings in the `app_tones` field of the `Settings` dataclass

### Modifying post-processing behavior
The GPT system prompts are in `shoutflow/ai/prompts.py`. The `PostProcessor` in `shoutflow/ai/processor.py` sends raw transcription + system prompt to GPT-4o-mini.

## Environment

- **Platform:** Windows only (uses pywin32, winsound)
- **API key:** Set `OPENAI_API_KEY` in `.env` or through the Settings UI
- **Config directory:** `%APPDATA%\ShoutFlow\`
- **No tests yet** — `tests/` directory exists but is empty

## What's Not Done Yet (Phase 4)

- Error handling improvements, retry logic, offline detection
- Audio silence detection (auto-stop after silence)
- Sound effects refinement (currently uses `winsound.Beep`)
- PyInstaller packaging into single `.exe`
- Auto-start with Windows (registry entry)
