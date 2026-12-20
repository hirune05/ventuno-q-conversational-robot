"""Keep the official ASR/LLM services ready and handle one recorded turn at a time."""

import json
import time
import traceback
import wave
from pathlib import Path

from arduino.app_bricks.asr import WAVAutomaticSpeechRecognition
from arduino.app_bricks.llm import LargeLanguageModel
from arduino.app_utils import App


DATA_DIR = Path(__file__).resolve().parents[1] / "data"
DATA_DIR.mkdir(exist_ok=True)
READY = DATA_DIR / "ready.json"
READY.unlink(missing_ok=True)
SESSION = str(time.time_ns())
last_turn = None
announced = False

llm = LargeLanguageModel(
    system_prompt=(
        "あなたは日本語で会話するロボットのアシスタントです。直前までの会話を踏まえて自然に返答してください。"
        "返事は1〜2文、60文字程度にしてください。思考過程や説明の前置きは出力しないでください。"
        "返事で相手を名前で呼ばないでください。"
    ),
    temperature=0.3,
    max_tokens=128,
    timeout=180,
).with_memory(max_messages=10)


def save_json(path, value):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)


def process_turn():
    global last_turn, announced
    if not announced:
        save_json(READY, {"session": SESSION, "model": llm.get_client().model_name})
        print("CONVERSATION_BACKEND_READY", flush=True)
        announced = True

    try:
        request = json.loads((DATA_DIR / "request.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        time.sleep(0.1)
        return

    turn_id = str(request.get("turn_id", ""))
    if request.get("session") != SESSION or turn_id == last_turn or not turn_id.isdecimal():
        time.sleep(0.1)
        return
    last_turn = turn_id
    turn_dir = DATA_DIR / "turns" / turn_id
    result = {"turn_id": turn_id, "session": SESSION}
    started = time.monotonic()
    try:
        wav_path = turn_dir / "recording.wav"
        with wave.open(str(wav_path), "rb") as recording:
            audio_format = (recording.getframerate(), recording.getsampwidth(), recording.getnchannels())
            if audio_format != (16000, 2, 1):
                raise ValueError("Recording must be 16 kHz, 16-bit, mono PCM")

        asr_started = time.monotonic()
        asr = WAVAutomaticSpeechRecognition(wav_path.read_bytes(), language="ja")
        try:
            App.start_brick(asr)
            transcript = asr.transcribe().strip()
        finally:
            App.stop_brick(asr)
        result["asr_seconds"] = round(time.monotonic() - asr_started, 2)
        result["transcript"] = transcript
        (turn_dir / "transcript.txt").write_text(transcript + "\n", encoding="utf-8")

        if not transcript:
            result["status"] = "no_speech"
        else:
            if request.get("clear_history"):
                llm.clear_memory()
            llm_started = time.monotonic()
            reply = llm.chat(transcript).strip()
            if not reply:
                raise RuntimeError("The LLM returned an empty reply")
            result.update(
                status="ok",
                reply=reply,
                llm_seconds=round(time.monotonic() - llm_started, 2),
                model=llm.get_client().model_name,
            )
            (turn_dir / "reply.txt").write_text(reply + "\n", encoding="utf-8")
    except Exception as error:
        result.update(status="error", error=str(error))
        traceback.print_exc()

    result["backend_seconds"] = round(time.monotonic() - started, 2)
    save_json(turn_dir / "result.json", result)
    print("CONVERSATION_RESULT: " + json.dumps(result, ensure_ascii=False), flush=True)


App.run(user_loop=process_turn)
