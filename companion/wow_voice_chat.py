"""WoW Voice-to-Chat companion app.

Hold the push-to-talk key, speak, release. Your words are transcribed
locally (no internet needed after the first model download) and pasted
into WoW chat as: Enter -> Ctrl+V -> Enter.

Only you need this running. Your party members just read chat.
"""

import ctypes
import json
import queue
import sys
import threading
import time
from pathlib import Path

import keyboard
import numpy as np
import pyperclip
import sounddevice as sd

CONFIG_PATH = Path(__file__).parent / "config.json"


def load_config():
    with open(CONFIG_PATH, encoding="utf-8") as f:
        return json.load(f)


def foreground_window_title():
    hwnd = ctypes.windll.user32.GetForegroundWindow()
    length = ctypes.windll.user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    ctypes.windll.user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def sanitize(text):
    """Collapse whitespace/newlines so a stray newline can't send early,
    and strip characters WoW chat rejects."""
    text = " ".join(text.split())
    return text.strip()


def split_message(text, limit):
    """Split into chunks <= limit chars, breaking on word boundaries."""
    if len(text) <= limit:
        return [text]
    chunks = []
    words = text.split(" ")
    current = ""
    for word in words:
        candidate = f"{current} {word}".strip()
        if len(candidate) <= limit:
            current = candidate
        else:
            if current:
                chunks.append(current)
            current = word[:limit]
    if current:
        chunks.append(current)
    return chunks


class VoiceChat:
    def __init__(self, config):
        self.config = config
        self.recording = False
        self.frames = []
        self.jobs = queue.Queue()
        self.model = None

    def load_model(self):
        from faster_whisper import WhisperModel

        size = self.config["model_size"]
        print(f"Loading Whisper model '{size}' (first run downloads it)...")
        self.model = WhisperModel(size, device="cpu", compute_type="int8")
        print("Model ready.")

    # ---- recording -------------------------------------------------

    def audio_callback(self, indata, frames_count, time_info, status):
        if self.recording:
            self.frames.append(indata.copy())

    def start_recording(self):
        if self.recording:
            return
        self.frames = []
        self.recording = True
        print("* Recording... (release key to send)")

    def stop_recording(self):
        if not self.recording:
            return
        self.recording = False
        if not self.frames:
            print("  (no audio captured)")
            return
        audio = np.concatenate(self.frames, axis=0).flatten()
        self.frames = []
        if len(audio) < self.config["sample_rate"] * 0.3:
            print("  (too short, ignored)")
            return
        self.jobs.put(audio)

    # ---- transcription + injection --------------------------------

    def worker(self):
        while True:
            audio = self.jobs.get()
            try:
                self.process(audio)
            except Exception as e:  # keep the worker alive on any error
                print(f"  ! error: {e}")

    def process(self, audio):
        started = time.time()
        segments, _info = self.model.transcribe(
            audio,
            language=self.config.get("language") or None,
            beam_size=1,
            vad_filter=True,
        )
        text = sanitize(" ".join(seg.text for seg in segments))
        elapsed = time.time() - started
        if not text:
            print(f"  (nothing recognized, {elapsed:.1f}s)")
            return
        print(f'  -> "{text}" ({elapsed:.1f}s)')
        self.send_to_wow(text)

    def send_to_wow(self, text):
        cfg = self.config
        if cfg["require_wow_focus"]:
            title = foreground_window_title()
            if cfg["wow_window_title"].lower() not in title.lower():
                print(f'  ! WoW is not the focused window ("{title}"), not sending.')
                return

        prefix = cfg.get("message_prefix", "").strip()
        body = f"{prefix} {text}".strip() if prefix else text
        chat_cmd = cfg.get("chat_prefix", "").strip()

        # Room for "/p " plus the message body.
        limit = cfg["max_chat_length"] - (len(chat_cmd) + 1 if chat_cmd else 0)
        delay = cfg["key_delay_seconds"]

        old_clipboard = None
        try:
            old_clipboard = pyperclip.paste()
        except Exception:
            pass

        try:
            for chunk in split_message(body, limit):
                line = f"{chat_cmd} {chunk}" if chat_cmd else chunk
                pyperclip.copy(line)
                keyboard.send("enter")
                time.sleep(delay)
                keyboard.send("ctrl+v")
                time.sleep(delay)
                keyboard.send("enter")
                time.sleep(delay)
        finally:
            if old_clipboard is not None:
                try:
                    pyperclip.copy(old_clipboard)
                except Exception:
                    pass

    # ---- main loop -------------------------------------------------

    def run(self):
        self.load_model()
        threading.Thread(target=self.worker, daemon=True).start()

        device = self.config.get("input_device")
        print("\nAvailable input devices (set \"input_device\" in config.json to a number):")
        for i, d in enumerate(sd.query_devices()):
            if d["max_input_channels"] > 0:
                marker = " <== in use" if i == (device if device is not None else sd.default.device[0]) else ""
                print(f"  [{i}] {d['name']}{marker}")

        key = self.config["ptt_key"]
        keyboard.on_press_key(key, lambda _: self.start_recording(), suppress=False)
        keyboard.on_release_key(key, lambda _: self.stop_recording(), suppress=False)

        print()
        print(f"Push-to-talk key : {key}")
        print(f"Chat channel     : {self.config['chat_prefix'] or '(current channel)'}")
        print("Hold the key, speak, release. Ctrl+C here to quit.")
        print()

        with sd.InputStream(
            samplerate=self.config["sample_rate"],
            channels=1,
            dtype="float32",
            device=self.config.get("input_device"),
            callback=self.audio_callback,
        ):
            try:
                keyboard.wait()
            except KeyboardInterrupt:
                print("\nBye.")


def main():
    if sys.platform != "win32":
        print("This tool currently supports Windows only.")
        sys.exit(1)
    VoiceChat(load_config()).run()


if __name__ == "__main__":
    main()
