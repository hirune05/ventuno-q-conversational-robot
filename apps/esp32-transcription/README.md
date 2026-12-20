# ESP32で録音した声を日本語に文字起こしする

Arduino公式のASR Brickを使い、ESP32で録音したWAVをVENTUNO Q上で文字にする最小アプリです。
録音にはお友達の `audio_io.py` / `usb_audio_test-2.py` を使います。

```text
ESP32で録音 → rec.wav → 公式ASR（Whisper Small、言語ja）→ transcript.txt
```

矢印は音声データを渡し、最後に文字として保存する順番です。

## 環境

- VENTUNO Q、Arduino App CLI 0.12.1、Bricks 0.11.0
- ASRモデル: `whisper-small-quantized`
- 使用API: `WAVAutomaticSpeechRecognition(wav_bytes, language="ja")`
- 入力: `data/rec.wav`（16 kHz、16 bit、モノラル）
- 出力: `data/transcript.txt` と `data/transcript.json`

この版では公式READMEの古い `transcribe_wav()` の例と、実際のAPIが異なります。
ボード上の `assets/0.11.0/api-docs/arduino/app_bricks/asr/API.md` にあるWAV用クラスに合わせています。
音声や文字起こし結果はGitの対象外です。

## ボードに配置する

Macのリポジトリのルートで実行します。複数のADB機器がある場合は `adb -s SERIAL` で対象を指定してください。

```bash
adb push apps/esp32-transcription /home/arduino/ArduinoApps/
```

## モデルの初回導入

以下はVENTUNO Q側のシェルで実行します。App LabのASR BrickのAI Models画面から
Whisper Small (quantized) をダウンロードしても同じモデルが導入されます。

App CLI 0.12.1には `model install` がないため、同じ公式デーモンの導入APIを使います。

```bash
curl --no-buffer --request PUT http://localhost:8800/v1/models/whisper-small-quantized
```

導入状態の確認:

```bash
curl --silent http://localhost:8800/v1/models/whisper-small-quantized
```

`status` が `installed` なら準備完了です。音声認識サービスの起動後にモデルを導入した場合は、
アプリをいったん停止してから起動し直すとモデルが読み込まれます。

## 録音済みの音声を文字にする

以下はVENTUNO Q側のシェルで実行します。

```bash
mkdir -p /home/arduino/ArduinoApps/esp32-transcription/data
cp /home/arduino/audio-test/rec.wav /home/arduino/ArduinoApps/esp32-transcription/data/rec.wav
arduino-app-cli app start /home/arduino/ArduinoApps/esp32-transcription
arduino-app-cli app logs /home/arduino/ArduinoApps/esp32-transcription --follow
```

Appの起動は、その時点で動いている別のAppを停止します。
ログに `TRANSCRIPTION_RESULT:` が出たら文字起こし完了です。Python処理はその後正常終了します。
ログ表示はCtrl+Cで閉じられます。

結果を見る:

```bash
cat /home/arduino/ArduinoApps/esp32-transcription/data/transcript.txt
```

音声認識サービスも停止する:

```bash
arduino-app-cli app stop /home/arduino/ArduinoApps/esp32-transcription
```

再度試す場合は、新しい録音で入力WAVを更新してからAppを起動します。
音声認識に失敗した場合は、前回の出力が残ることがあるため、今回のログも確認してください。

## 実機での確認結果

2026年12月20日、ESP32で録音・再生を確認した3秒のWAVを入力し、
`こんにちはテストです` と認識できました。文字起こし処理は約5秒で完了し、
Pythonプロセスが終了コード0で正常終了することも確認しました。
この時間には、アプリ起動やモデルの初期読み込みは含みません。

## 参考にした公式資料

- [Local AI Voice Assistant with the VENTUNO Q](https://docs.arduino.cc/tutorials/ventuno-q/local-ai-assistant)
- ボード同梱の `examples/platform_ventunoq/edge-dictation-assistant`
- ボード同梱のASR APIリファレンス（Bricks 0.11.0）
- [Arduino App CLI 0.12.1の公式API実装](https://github.com/arduino/arduino-app-cli/blob/v0.12.1/internal/api/api.go)
