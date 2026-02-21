# ShoutFlow

Free, open-source system-wide voice-to-text for Windows. Hold a hotkey, speak, and your words appear in any application — cleaned up by AI.

Powered by OpenAI Whisper API for transcription and GPT-4o-mini for post-processing. Built for developers who want to talk to their tools faster than they can type.

## Features

- **System-wide dictation** — Works in any app: Cursor, VS Code, Slack, Chrome, Outlook, terminal, etc.
- **Hold-to-record hotkey** — Hold `Ctrl+Shift+Space`, speak, release to paste. Toggle mode also available.
- **Context-aware post-processing** — Automatically detects the active application and adjusts tone:
  - **Developer** (Cursor, VS Code, terminal) — preserves technical terms, formats camelCase/snake_case, recognizes library names
  - **Casual** (Slack, Discord) — keeps it conversational and informal
  - **Professional** (Outlook, Teams) — proper grammar and formal tone
  - **General** (browsers, everything else) — clean neutral output
- **Filler word removal** — Strips "um", "uh", "like", "you know" automatically
- **Backtrack correction** — If you say "meet at 2... actually 3", it outputs "meet at 3"
- **Personal dictionary** — Add custom words, names, and jargon so Whisper and GPT spell them correctly
- **Snippet library** — Define voice shortcuts that expand into longer text (e.g. say "my email" → pastes your full email address)
- **System tray** — Green/red/yellow icon shows status. Right-click for settings and quick controls.
- **Recording overlay** — Floating indicator in the corner so you know when it's listening
- **Settings UI** — PyQt6 dialog with tabs for General, Dictionary, and Snippets configuration

## Requirements

- **Windows 10/11** (uses Win32 APIs for window detection and text injection)
- **Python 3.10+**
- **OpenAI API key** with access to Whisper and GPT-4o-mini
- **Microphone**

## Installation

```bash
git clone https://github.com/MikeG998/shoutflow.git
cd shoutflow
pip install -r requirements.txt
```

## Configuration

1. Copy the example environment file and add your OpenAI API key:

```bash
copy .env.example .env
```

Edit `.env`:

```
OPENAI_API_KEY=sk-your-actual-key-here
```

Alternatively, you can set the key through the Settings UI after launching.

2. Configuration is stored in `%APPDATA%\ShoutFlow\`:
   - `config.json` — app settings (hotkey, models, per-app tones, etc.)
   - `dictionary.json` — personal dictionary words
   - `snippets.json` — voice shortcut definitions

## Usage

```bash
python -m shoutflow.main
```

1. ShoutFlow starts minimized in the system tray
2. **Hold `Ctrl+Shift+Space`** to start recording (you'll hear a beep and see the overlay)
3. **Speak** your text
4. **Release** the hotkey — audio is sent to Whisper, cleaned by GPT, and pasted into the active app
5. Right-click the tray icon for settings, enable/disable, or quit

### Hotkey modes

| Mode   | Behavior                                         |
|--------|--------------------------------------------------|
| `hold` | Hold the hotkey to record, release to transcribe |
| `toggle` | Press once to start, press again to stop       |

### Per-app tone mapping

The default tone mappings can be customized in Settings or by editing `%APPDATA%\ShoutFlow\config.json`:

| Application      | Tone          |
|------------------|---------------|
| Cursor, VS Code, terminal | Developer |
| Slack, Discord   | Casual        |
| Outlook, Teams   | Professional  |
| Chrome, Firefox  | General       |

## Project Structure

```
shoutflow/
├── main.py              # Entry point, orchestrates the full pipeline
├── audio/
│   └── recorder.py      # Mic capture → WAV bytes (sounddevice)
├── ai/
│   ├── transcriber.py   # WAV → Whisper API → raw text
│   ├── processor.py     # Raw text → GPT-4o-mini → cleaned text
│   └── prompts.py       # System prompts per tone
├── input/
│   ├── hotkey.py        # Global hotkey listener (pynput)
│   ├── injector.py      # Clipboard + Ctrl+V text injection
│   └── window_detect.py # Active window detection (Win32 + psutil)
├── ui/
│   ├── tray.py          # System tray icon (pystray)
│   ├── overlay.py       # Recording indicator (PyQt6)
│   └── settings.py      # Settings dialog (PyQt6)
├── config/
│   ├── settings.py      # Settings manager (JSON in %APPDATA%)
│   ├── dictionary.py    # Personal dictionary manager
│   └── snippets.py      # Snippet library manager
└── utils/
    └── logger.py        # Logging setup
```

## How It Works

```
[Hold hotkey] → [Record mic audio] → [Whisper API transcription]
                                              ↓
[Paste into active app] ← [Clipboard + Ctrl+V] ← [GPT-4o-mini post-processing]
```

1. The global hotkey listener detects your keypress via `pynput`
2. Audio is captured from the default microphone at 16kHz mono using `sounddevice`
3. On release, the WAV audio is sent to OpenAI's Whisper API with dictionary prompt hints
4. The raw transcription is sent to GPT-4o-mini with a context-specific system prompt (based on which app is focused)
5. The cleaned text is placed on the clipboard and pasted via a simulated `Ctrl+V` keystroke
6. The original clipboard contents are preserved and restored

## Dependencies

| Package       | Purpose                          |
|---------------|----------------------------------|
| openai        | Whisper + GPT API calls          |
| sounddevice   | Microphone audio capture         |
| numpy         | Audio buffer handling            |
| pynput        | Global hotkey listener           |
| pyperclip     | Clipboard read/write             |
| PyQt6         | Settings UI + recording overlay  |
| pystray       | System tray icon                 |
| Pillow        | Tray icon image generation       |
| pywin32       | Win32 API for window detection   |
| psutil        | Process name detection           |
| python-dotenv | .env file loading                |

## License

MIT

## Contributing

Issues and PRs welcome at [github.com/MikeG998/shoutflow](https://github.com/MikeG998/shoutflow).
