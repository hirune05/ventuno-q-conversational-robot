#!/usr/bin/env python3
"""Read a reply with VOICEVOX:ずんだもん and optionally play it through the ESP32."""

import argparse
import io
import json
import time
import urllib.parse
import urllib.request
import wave
from pathlib import Path


def request(base_url, endpoint, *, method="GET", params=None, payload=None):
    url = base_url.rstrip("/") + endpoint
    if params:
        url += "?" + urllib.parse.urlencode(params)
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        headers["Content-Type"] = "application/json"
    elif method == "POST":
        data = b""
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=120) as response:
        return response.read()


def synthesize(text, base_url="http://127.0.0.1:50021"):
    """Return a validated 16 kHz WAV and metadata, without opening the serial port."""
    text = text.strip()
    if not text:
        raise ValueError("The input reply is empty")

    speakers = json.loads(request(base_url, "/speakers"))
    speaker_id = next(
        (
            style["id"]
            for speaker in speakers
            if speaker["name"] == "ずんだもん"
            for style in speaker["styles"]
            if style["name"] == "ノーマル"
        ),
        None,
    )
    if speaker_id is None:
        raise RuntimeError("VOICEVOX does not list ずんだもん / ノーマル")

    engine_version = json.loads(request(base_url, "/version"))
    started = time.monotonic()
    query = json.loads(
        request(base_url, "/audio_query", method="POST", params={"text": text, "speaker": speaker_id})
    )
    query["outputSamplingRate"] = 16000
    query["outputStereo"] = False
    wav = request(base_url, "/synthesis", method="POST", params={"speaker": speaker_id}, payload=query)
    synthesis_seconds = round(time.monotonic() - started, 2)

    with wave.open(io.BytesIO(wav), "rb") as audio:
        audio_format = (audio.getframerate(), audio.getsampwidth(), audio.getnchannels(), audio.getcomptype())
        if audio_format != (16000, 2, 1, "NONE"):
            raise ValueError(f"VOICEVOX returned an unsupported WAV format: {audio_format}")
        audio_seconds = audio.getnframes() / audio.getframerate()

    return wav, {
        "input": text,
        "credit": "VOICEVOX:ずんだもん",
        "style": "ノーマル",
        "speaker_id": speaker_id,
        "engine_version": engine_version,
        "sample_rate": 16000,
        "audio_seconds": round(audio_seconds, 2),
        "synthesis_seconds": synthesis_seconds,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="UTF-8 text file containing the LLM reply")
    parser.add_argument("--output", type=Path, help="Output WAV (defaults to input path with .wav suffix)")
    parser.add_argument("--port", help="Audio ESP32 serial port or /dev/serial/by-id path")
    parser.add_argument("--base-url", default="http://127.0.0.1:50021")
    parser.add_argument("--synthesize-only", action="store_true", help="Save the WAV without playing it")
    args = parser.parse_args()
    if not args.synthesize_only and not args.port:
        parser.error("--port is required for ESP32 playback")

    text = args.input.read_text(encoding="utf-8").strip()
    wav, result = synthesize(text, args.base_url)
    print(f"VOICE: {result['credit']} / {result['style']} (speaker={result['speaker_id']})", flush=True)
    print("TEXT: " + text, flush=True)

    output = args.output or args.input.with_suffix(".wav")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(wav)
    print(f"SAVED: {output} ({result['audio_seconds']:.2f} seconds, 16 kHz / 16-bit / mono)", flush=True)

    playback_seconds = None
    if not args.synthesize_only:
        from audio_io import AudioIO

        with AudioIO(args.port) as audio:
            print("PLAYING: ずんだもんの声を再生します", flush=True)
            started = time.monotonic()
            audio.play_wav(str(output))
            playback_seconds = round(time.monotonic() - started, 2)

    result.update(playback_seconds=playback_seconds, playback_complete=not args.synthesize_only)
    output.with_suffix(".speech.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("SPEECH_RESULT: " + json.dumps(result, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
