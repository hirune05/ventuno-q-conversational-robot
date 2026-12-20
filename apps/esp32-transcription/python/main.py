"""Transcribe data/rec.wav with the ASR brick bundled with App Lab 0.11.0."""

import json
import time
import wave
from pathlib import Path

from arduino.app_bricks.asr import WAVAutomaticSpeechRecognition
from arduino.app_utils import App


DATA_DIR = Path(__file__).resolve().parents[1] / "data"
RECORDING = DATA_DIR / "rec.wav"

with wave.open(str(RECORDING), "rb") as recording:
    audio_format = (recording.getframerate(), recording.getsampwidth(), recording.getnchannels())
    if audio_format != (16000, 2, 1):
        raise ValueError("rec.wav must be 16 kHz, 16-bit, mono PCM audio")
    duration = recording.getnframes() / recording.getframerate()

asr = WAVAutomaticSpeechRecognition(RECORDING.read_bytes(), language="ja")


def transcribe_once():
    """Run after App has started its registered bricks; keep the result on disk."""
    print(f"Transcribing {duration:.1f} seconds of recorded audio in Japanese...", flush=True)
    started = time.monotonic()
    text = asr.transcribe()
    result = {
        "text": text,
        "language": "ja",
        "audio_seconds": duration,
        "elapsed_seconds": round(time.monotonic() - started, 2),
    }
    (DATA_DIR / "transcript.txt").write_text(text + "\n", encoding="utf-8")
    (DATA_DIR / "transcript.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("TRANSCRIPTION_RESULT: " + json.dumps(result, ensure_ascii=False), flush=True)
    # App Lab 0.11.0 treats StopIteration from user_loop as a clean shutdown.
    raise StopIteration


App.run(user_loop=transcribe_once)
