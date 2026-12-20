# マイクからずんだもんの返事まで会話する

音声クレジット: **VOICEVOX:ずんだもん**（ノーマル）

## 起動と操作

VENTUNO Qのターミナルで、次のコマンドを実行します。
必要なAIサービスとVOICEVOXの起動も、このコマンドが行います。

```bash
python3 /home/arduino/audio-test/conversation.py
```

1. 「準備できました」と出るまで待ちます。
2. Enterを押します。
3. 短い「ピッ、ピッ」が鳴り終わった直後から、3秒間話します。
4. 聞き取った言葉と返事が画面に表示され、ずんだもんが返事をしゃべります。
5. 次のEnterで、続きを話せます。直前までの会話を踏まえて返答します。

- `r` → Enter: 次の発話から新しい会話を始めます。
- `q` → Enter、またはCtrl+C: 録音・再生プログラムを終了します。

ESP32は現在3秒固定で録音します。長い発言は途中で切れるため、まずは短い文で話してください。
録音の合図は「ピッ、ピッ」の2回です。起動時の単発の「ピッ」とは別です。

## 自動で繰り返す

返事が終わると次の合図が鳴り、そのまま次の録音に進みます。

```bash
python3 /home/arduino/audio-test/conversation.py --auto
```

Ctrl+Cで終了します。ほぼ無音の録音は、LLMに渡さずに次の録音へ進みます。

すでに会話エンジンが起動中なら、再起動を省けます。

```bash
python3 /home/arduino/audio-test/conversation.py --no-setup
```

## 仕組み

```text
Enter → 合図 → ESP32で3秒録音 → Whisperで文字にする
                                      |
                                      v
                              Gemmaで返事を作る
                                      |
                                      v
次のEnter ← ESP32で再生 ← VOICEVOXでずんだもんの音声にする
```

矢印は処理を進める順番です。録音と再生を順番に行い、返事をしゃべっている間は録音しません。
自動モードでは、次のEnterの代わりに次の録音へ進みます。

- 音声の入出力: Linux側の `conversation.py` と既存の `audio_io.py`
- 文字起こし・返事: App Labの `esp32-conversation` App
- 文字起こしモデル: Whisper Small (quantized)、日本語指定
- LLM: Gemma 4 E4B。直近10メッセージ分の会話を保持
- 音声合成: 既存の `voicevox_speak.py` の合成処理を再利用
- 音声形式: 16 kHz・16 bit・モノラルPCM

AIサービスは会話中ずっと起動したまま使います。
発話ごとにIDを付けて録音と返事を対応させ、別の発話の結果を再生しないようにしています。
ESP32のUSB接続は会話開始時に1回開き、録音から再生まで同じ接続を使います。

## Macから配置する

リポジトリのルートで実行します。複数のADB機器がある場合は `adb -s SERIAL` で対象を指定します。

```bash
adb push apps/esp32-conversation /home/arduino/ArduinoApps/
adb push conversation.py voicevox_speak.py audio_io.py compose.voicevox.yaml /home/arduino/audio-test/
```

Whisper、Gemma、VOICEVOXはこのボードに導入済みです。
別のボードでは、前段階の文字起こし・返事・VOICEVOXの手順でモデルを導入してください。

## 接続先とログ

音声用ESP32が1台だけなら、`/dev/serial/by-id/` から接続先を自動で探します。
複数台ある場合は音声用の接続先を指定します。

```bash
python3 /home/arduino/audio-test/conversation.py \
  --port /dev/serial/by-id/usb-1a86_USB_Single_Serial_5C38017042-if00
```

録音・認識結果・返事・再生したWAVは次の場所に発話ごとに保存されます。

```text
/home/arduino/ArduinoApps/esp32-conversation/data/
├── latest.json
├── setup.log
└── turns/<発話ID>/
    ├── recording.wav
    ├── transcript.txt
    ├── reply.txt
    ├── reply.wav
    ├── result.json
    └── turn.json
```

`latest.json` は最後に返事の再生まで完了した発話の情報です。
音声・認識結果・返事の `data/` はGitの対象外です。

AI側のログ:

```bash
arduino-app-cli app logs /home/arduino/ArduinoApps/esp32-conversation --follow
```

診断用の処理時間なども画面に出す場合は `--verbose` を指定します。

## 録音済みWAVで動作確認する

マイクの新しい録音を行わず、既存の録音を文字起こしから再生まで通します。

```bash
python3 /home/arduino/audio-test/conversation.py \
  --input-wav /home/arduino/audio-test/rec.wav \
  --verbose
```

## サービスも停止する

会話プログラムを終了してから、必要に応じて次を実行します。

```bash
arduino-app-cli app stop /home/arduino/ArduinoApps/esp32-conversation
docker compose -f /home/arduino/audio-test/compose.voicevox.yaml down
```

## 実機で確認した会話

2026年12月20日、マイクからの新しい録音で2往復を連続して確認しました。

| マイクから認識した言葉 | ずんだもんの返事 |
| --- | --- |
| りんごを覚えて | りんごですね。丸くて赤い果物です。 |
| 何覚えた | りんごは丸くて赤い果物だと覚えました。他に何か覚えたいものはありますか？ |

各発話の録音・文字起こし・返事生成・VOICEVOX合成・ESP32の再生完了応答まで確認しています。
1往復の時間は約23秒と約29秒でした。現在は3秒固定の録音に加え、文字起こし・返事生成・
音声合成を順番に行うため、返事を待つ時間があります。

## 関連する手順

- [文字起こし単体](../apps/esp32-transcription/README.md)
- [LLMの返事生成単体](../apps/esp32-reply/README.md)
- [VOICEVOXとスピーカー再生](voicevox.md)
