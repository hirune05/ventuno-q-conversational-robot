# LLMの返事をずんだもんの声で再生する

公式VOICEVOX ENGINEのARM64・CPU版をVENTUNO Qで動かし、LLMが作った返事を
ESP32経由でスピーカーから再生します。

音声クレジット: **VOICEVOX:ずんだもん**（ノーマル）

```text
LLMのreply.txt → VOICEVOX → reply.wav → audio_io.py → USB → ESP32 → スピーカー
```

矢印は返事の文字や音声データを渡す順番です。
VOICEVOXには16 kHz・モノラルで合成するよう指定し、返ってきたWAVが
16 bit PCMであることも検証してから再生します。

## 構成

- `compose.voicevox.yaml`: 公式 `voicevox/voicevox_engine:cpu-arm64-0.26.2` を起動
- `voicevox_speak.py`: 返事を読み、ずんだもんの音声を合成して再生
- `audio_io.py`: お友達が用意したESP32との録音・再生用の部品を再利用
- VOICEVOX API: VENTUNO Q内の `http://127.0.0.1:50021`
- 声: `/speakers` から「ずんだもん / ノーマル」のIDを取得して使用

## 配置

Macのリポジトリのルートで実行します。複数のADB機器がある場合は `adb -s SERIAL` で対象を指定します。

```bash
adb push compose.voicevox.yaml voicevox_speak.py audio_io.py /home/arduino/audio-test/
```

## VOICEVOXを起動する

以下のコマンドはVENTUNO Q側のシェルで実行します。

```bash
docker compose -f /home/arduino/audio-test/compose.voicevox.yaml up -d
curl --silent http://127.0.0.1:50021/version
```

初回はイメージの取得が必要です。`version` の応答が返るとAPIを使えます。

## 返事を合成して再生する

以下は、実機で認識した音声用ESP32の固定名です。
別のESP32を使う場合は、`ls -l /dev/serial/by-id/` で対象を確認して `--port` を変更します。

```bash
python3 /home/arduino/audio-test/voicevox_speak.py \
  /home/arduino/ArduinoApps/esp32-reply/data/reply.txt \
  --port /dev/serial/by-id/usb-1a86_USB_Single_Serial_5C38017042-if00 \
  --output /home/arduino/ArduinoApps/esp32-reply/data/reply.wav
```

`PLAYING:` が出ると再生が始まり、ESP32から全データの完了応答を受け取った後、
`SPEECH_RESULT:` が表示されます。WAVと同じ場所に `reply.speech.json` も保存されます。
JSONには本文、声、エンジンのバージョン、合成時間、再生完了の有無が入ります。

WAVの作成だけをする場合は、`--port` の代わりに `--synthesize-only` を指定します。
スクリプトの依存はPython標準ライブラリと、既存の `audio_io.py` が使うpyserialです。

VOICEVOXを停止する:

```bash
docker compose -f /home/arduino/audio-test/compose.voicevox.yaml down
```

## 実機での確認結果

2026年12月20日、Gemma 4 E4Bが作った次の返事を読み上げました。

> こんにちは。何かお手伝いできることはありますか？

- 音声: VOICEVOX:ずんだもん / ノーマル（スタイルID 3）
- エンジン: 0.26.2、ARM64 CPU版
- 合成時間: 4.58秒
- WAV: 約4.13秒、16 kHz・16 bit・モノラルPCM
- ESP32への再生データ送信: 約4.07秒、全チャンクの完了応答を確認

この確認は、保存済みのLLMの返事を合成・再生したものです。

## 公式資料

- [VOICEVOX ENGINEのDocker起動・APIの使用例](https://github.com/VOICEVOX/voicevox_engine)
- [公式Dockerイメージのタグ](https://hub.docker.com/r/voicevox/voicevox_engine/tags)
- [公式APIリファレンス](https://voicevox.github.io/voicevox_engine/api/)
