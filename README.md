# WoW Voice-to-Chat

Speak into your microphone and have your words appear in World of Warcraft
party chat — so you can call out dungeon mechanics while playing, and your
group just reads along. Only you need this running; everyone else needs
nothing installed.

## How it works

WoW addons are sandboxed: they can't access a microphone, run speech
recognition, or read files while the game is running. So this project is a
**companion app** that runs alongside the game:

1. Hold the push-to-talk key (default `F9`) and speak.
2. Release the key. Your speech is transcribed **locally** by
   [faster-whisper](https://github.com/SYSTRAN/faster-whisper) — no internet
   needed after the first model download, nothing leaves your PC.
3. The text is placed into WoW chat with three keystrokes:
   `Enter` → `Ctrl+V` (paste) → `Enter`.

Transcription runs in a separate process from the game, so there's no
performance impact. The only interaction with WoW is those three key events.

## Setup

Requires Windows and Python 3.10+.

```
pip install -r companion/requirements.txt
python companion/wow_voice_chat.py
```

The first run downloads the speech model (~150 MB). The app prints your
available microphones at startup — if the wrong one is used, set
`"input_device"` in `companion/config.json` to the right number.

## Usage

1. Start the app, wait for `Model ready.`
2. Play WoW. Hold `F9`, speak an instruction, release.
3. A second or two later the message appears in party chat, prefixed with
   `[Voice]` so your group knows it's dictated.

As a safety measure, nothing is sent unless World of Warcraft is the focused
window.

## Configuration (`companion/config.json`)

| Setting | Default | Meaning |
|---|---|---|
| `ptt_key` | `f9` | Push-to-talk key (held while speaking) |
| `chat_prefix` | `/p` | Chat command: `/p` party, `/i` instance, `/ra` raid, `""` = whatever channel is active |
| `model_size` | `base.en` | Whisper model: `tiny.en` (fastest), `base.en`, `small.en` (most accurate) |
| `message_prefix` | `[Voice]` | Tag prepended to each message; `""` to disable |
| `require_wow_focus` | `true` | Only send when WoW is the focused window |
| `input_device` | `null` | Microphone device number (`null` = system default) |
| `key_delay_seconds` | `0.05` | Pause between the injected keystrokes |

Messages longer than WoW's 255-character chat limit are split on word
boundaries and sent as multiple lines.

## Notes

- **Blizzard policy:** this tool does not automate gameplay — it only types
  chat messages for you, like a dictation/accessibility tool. That said,
  simulated input is not officially sanctioned by Blizzard; use at your own
  discretion.
- While the chat box is open (a fraction of a second), keypresses go to chat
  instead of abilities. Time your call-outs like you would time typing.
