"""Pass data/transcript.txt to Arduino's local LLM brick and save the reply."""

import json
import time
from pathlib import Path

from arduino.app_bricks.llm import LargeLanguageModel
from arduino.app_utils import App


DATA_DIR = Path(__file__).resolve().parents[1] / "data"
message = (DATA_DIR / "transcript.txt").read_text(encoding="utf-8").strip()
if not message:
    raise ValueError("transcript.txt is empty; transcribe speech before generating a reply")

llm = LargeLanguageModel(
    system_prompt=(
        "あなたは会話ロボットのアシスタントです。ユーザーの発言に、日本語で自然に返答してください。"
        "返答は1〜2文、60文字程度にしてください。思考過程や説明の前置きは出力しないでください。"
        "返事で相手を名前で呼ばないでください。"
    ),
    temperature=0.3,
    max_tokens=128,
    timeout=180,
)


def reply_once():
    """Use the actual transcript as the user message, after the brick starts."""
    print("USER_MESSAGE: " + message, flush=True)
    started = time.monotonic()
    reply = llm.chat(message).strip()
    if not reply:
        raise RuntimeError("The local LLM returned an empty reply")

    result = {
        "input": message,
        "reply": reply,
        "model": llm.get_client().model_name,
        "elapsed_seconds": round(time.monotonic() - started, 2),
    }
    (DATA_DIR / "reply.txt").write_text(reply + "\n", encoding="utf-8")
    (DATA_DIR / "reply.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print("REPLY_RESULT: " + json.dumps(result, ensure_ascii=False), flush=True)
    # App Lab 0.11.0 treats StopIteration from user_loop as a clean shutdown.
    raise StopIteration


App.run(user_loop=reply_once)
