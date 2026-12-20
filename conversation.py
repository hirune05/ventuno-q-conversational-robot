#!/usr/bin/env python3
"""Record, transcribe, answer, and speak with the ESP32 and VOICEVOX:ずんだもん."""

import argparse
import array
import fcntl
import json
import math
import shutil
import subprocess
import time
import wave
from pathlib import Path

from audio_io import AudioIO
from voicevox_speak import request, synthesize


def save_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def wait_json(path, timeout, predicate=lambda value: True):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            value = json.loads(path.read_text(encoding="utf-8"))
            if predicate(value):
                return value
        except (FileNotFoundError, json.JSONDecodeError):
            pass
        time.sleep(0.1)
    raise TimeoutError(f"応答を待って時間切れになりました: {path}")


def prepare(app_dir, base_url):
    data_dir = app_dir / "data"
    data_dir.mkdir(exist_ok=True)
    (data_dir / "ready.json").unlink(missing_ok=True)
    log_path = data_dir / "setup.log"
    print("会話の準備中です。初回はモデルの読み込みに時間がかかります。", flush=True)
    commands = [
        ["docker", "compose", "-f", str(Path(__file__).resolve().with_name("compose.voicevox.yaml")), "up", "-d"],
        ["arduino-app-cli", "app", "restart", str(app_dir)],
    ]
    with log_path.open("a", encoding="utf-8") as log:
        for command in commands:
            completed = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, timeout=180)
            if completed.returncode:
                raise RuntimeError(f"会話の準備に失敗しました。ログ: {log_path}")

    wait_json(data_dir / "ready.json", 180)
    deadline = time.monotonic() + 90
    while True:
        try:
            request(base_url, "/version")
            break
        except OSError:
            if time.monotonic() >= deadline:
                raise TimeoutError("VOICEVOXの起動を待って時間切れになりました")
            time.sleep(1)


def find_port():
    candidates = [
        path
        for path in Path("/dev/serial/by-id").glob("*")
        if path.name.startswith(("usb-1a86_USB_Single_Serial_", "usb-Espressif_"))
    ]
    if len(candidates) != 1:
        raise RuntimeError("音声用ESP32を1台だけ接続するか、--port で接続先を指定してください")
    return str(candidates[0])


def cue():
    tone = array.array(
        "h", (int(6000 * math.sin(2 * math.pi * 1000 * index / 16000)) for index in range(1600))
    ).tobytes()
    return tone + bytes(3200) + tone


def audio_level(pcm):
    samples = array.array("h", pcm)
    if not samples:
        return 0.0
    return math.sqrt(sum(sample * sample for sample in samples) / len(samples))


def perform_turn(audio, args, ready, clear_history):
    data_dir = args.app_dir / "data"
    turn_id = str(time.time_ns())
    turn_dir = data_dir / "turns" / turn_id
    turn_dir.mkdir(parents=True)
    started = time.monotonic()
    recording = turn_dir / "recording.wav"

    if args.input_wav:
        shutil.copyfile(args.input_wav, recording)
        with wave.open(str(recording), "rb") as wav:
            if (wav.getframerate(), wav.getsampwidth(), wav.getnchannels()) != (16000, 2, 1):
                raise ValueError("入力WAVは16 kHz・16 bit・モノラルにしてください")
            pcm = wav.readframes(wav.getnframes())
    else:
        print("ピッ、ピッの2回の合図が終わったら、3秒間話してください。", flush=True)
        audio.play(cue())
        pcm = audio.record()
        AudioIO.save_wav(str(recording), pcm)
        print("録音が終わりました。考えています…", flush=True)

    record_seconds = time.monotonic() - started
    rms = audio_level(pcm)
    if rms < args.min_rms:
        print("声が小さいか、ほぼ無音でした。もう一度マイクに近づいて話してください。", flush=True)
        save_json(turn_dir / "turn.json", {"turn_id": turn_id, "status": "quiet", "rms": round(rms, 2)})
        return False

    save_json(
        data_dir / "request.json",
        {"turn_id": turn_id, "session": ready["session"], "clear_history": clear_history},
    )
    result = wait_json(
        turn_dir / "result.json",
        240,
        lambda value: value.get("turn_id") == turn_id and value.get("session") == ready["session"],
    )
    result.update(record_seconds=round(record_seconds, 2), recording_rms=round(rms, 2))
    if result["status"] == "no_speech":
        save_json(turn_dir / "turn.json", result)
        print("言葉を聞き取れませんでした。もう一度話してください。", flush=True)
        return False
    if result["status"] != "ok":
        save_json(turn_dir / "turn.json", result)
        raise RuntimeError(result.get("error", "文字起こし・返事の生成に失敗しました"))

    print("聞き取った言葉: " + result["transcript"], flush=True)
    print("ずんだもん: " + result["reply"], flush=True)
    wav, speech = synthesize(result["reply"], args.base_url)
    reply_wav = turn_dir / "reply.wav"
    reply_wav.write_bytes(wav)
    playback_started = time.monotonic()
    audio.play_wav(str(reply_wav))
    speech.update(
        playback_complete=True,
        playback_seconds=round(time.monotonic() - playback_started, 2),
    )
    result.update(
        speech=speech,
        total_seconds=round(time.monotonic() - started, 2),
    )
    save_json(turn_dir / "turn.json", result)
    save_json(data_dir / "latest.json", result)
    print("返事が終わりました。", flush=True)
    if args.verbose:
        print("TURN_COMPLETE: " + json.dumps(result, ensure_ascii=False), flush=True)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--app-dir", type=Path, default=Path("/home/arduino/ArduinoApps/esp32-conversation"))
    parser.add_argument("--port", help="Audio ESP32 serial path (auto-detected when omitted)")
    parser.add_argument("--base-url", default="http://127.0.0.1:50021")
    parser.add_argument("--auto", action="store_true", help="Start the next recording automatically after each reply")
    parser.add_argument("--turns", type=int, default=0, help="Stop after this many attempts; 0 means unlimited")
    parser.add_argument("--countdown", type=float, default=0, help="Seconds to wait before the first recording")
    parser.add_argument("--min-rms", type=float, default=25, help="Skip near-silent PCM recordings below this RMS")
    parser.add_argument("--no-setup", action="store_true", help="Use already running AI/VOICEVOX services")
    parser.add_argument("--verbose", action="store_true", help="Print per-turn timing and diagnostic JSON")
    parser.add_argument("--input-wav", type=Path, help="Test one turn using an existing WAV instead of recording")
    args = parser.parse_args()
    if args.turns < 0 or args.countdown < 0 or args.min_rms < 0:
        parser.error("--turns, --countdown and --min-rms must be non-negative")
    if args.input_wav:
        args.turns = 1

    data_dir = args.app_dir / "data"
    data_dir.mkdir(exist_ok=True)
    with (data_dir / "conversation.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            parser.error("別の会話プログラムが起動中です。先にそのプログラムを終了してください")

        if not args.no_setup:
            prepare(args.app_dir, args.base_url)
        else:
            running = subprocess.run(
                ["docker", "inspect", "--format", "{{.State.Running}}", f"{args.app_dir.name}-main-1"],
                capture_output=True,
                text=True,
            )
            if running.returncode or running.stdout.strip() != "true":
                raise RuntimeError("会話エンジンが停止しています。--no-setup を外して起動してください")
        ready = wait_json(data_dir / "ready.json", 30)
        clear_history = True
        port = args.port or find_port()
        with AudioIO(port) as audio:
            print("準備できました。声: VOICEVOX:ずんだもん（ノーマル）", flush=True)
            if args.input_wav:
                print("録音済みのWAVから返事を作ります。", flush=True)
            elif args.auto:
                print("自動会話: ピッ、ピッの後に3秒話す / Ctrl+C: 終了", flush=True)
            else:
                print("Enter: 3秒話す / r: 会話をリセット / q または Ctrl+C: 終了", flush=True)
            attempts = 0
            try:
                while args.turns == 0 or attempts < args.turns:
                    if not args.auto and not args.input_wav:
                        command = input("\n話す準備ができたらEnter > ").strip().lower()
                        if command in ("q", "quit", "exit"):
                            break
                        if command == "r":
                            clear_history = True
                            print("次の発話から新しい会話を始めます。", flush=True)
                            continue
                    if attempts == 0 and args.countdown:
                        print(f"{args.countdown:g}秒後に合図を鳴らします。", flush=True)
                        time.sleep(args.countdown)
                    attempts += 1
                    try:
                        if perform_turn(audio, args, ready, clear_history):
                            clear_history = False
                    except Exception as error:
                        print(f"会話を続けられませんでした: {error}", flush=True)
                        if args.input_wav or args.turns:
                            raise
                        if args.auto:
                            time.sleep(2)
                    if args.auto:
                        time.sleep(0.5)
            except (KeyboardInterrupt, EOFError):
                pass
            finally:
                print("\n会話を終了しました。", flush=True)


if __name__ == "__main__":
    main()
