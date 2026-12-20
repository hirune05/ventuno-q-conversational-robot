# 文字起こし結果をLLMに渡して日本語の返事を作る

Arduino公式のLLM Brickを使い、ESP32の録音から得た文字起こし結果に対して、
VENTUNO Q上のGemma 4 E4Bで短い日本語の返事を作る最小アプリです。

```text
esp32-transcriptionの認識結果 → transcript.txt → 公式LLM Brick → reply.txt
```

矢印は文字データを渡す順番です。入力文を固定の挨拶に置き換えず、ファイルの内容をLLMに渡します。

## 環境と入出力

- VENTUNO Q、Arduino App CLI 0.12.1、Bricks 0.11.0
- モデル: `llamacpp:gemma-4-E4B_q4_0-it`（開発計画のGemma 4 E4B）
- API: `LargeLanguageModel(...).chat(message)`
- 入力: `data/transcript.txt`（UTF-8、日本語の文字起こし結果）
- 出力: `data/reply.txt`、`data/reply.json`（入力文・返事・モデル名・処理時間）
- 返事は日本語1〜2文を指示し、出力の上限は128トークン

モデルはApp Labに導入し、推論はボード上で実行します。
録音・文字起こし結果・返事を保存する `data/` はGitの対象外です。

## 配置

Macのリポジトリのルートで実行します。複数のADB機器がある場合は `adb -s SERIAL` で対象を指定してください。

```bash
adb push apps/esp32-reply /home/arduino/ArduinoApps/
```

## モデルの初回導入

以下はVENTUNO Q側のシェルで実行します。
App LabのLLM BrickのAI Models画面からGemma 4 E4Bをダウンロードしても同じモデルが導入されます。

App CLI 0.12.1には `model install` がないため、同じ公式デーモンの導入APIを使います。

```bash
curl --no-buffer --request PUT http://localhost:8800/v1/models/llamacpp:gemma-4-E4B_q4_0-it
```

導入状態の確認:

```bash
curl --silent http://localhost:8800/v1/models/llamacpp:gemma-4-E4B_q4_0-it
```

`status` が `installed` なら準備完了です。

返事をずんだもんの声で読み上げる手順は、[VOICEVOXでの合成・再生](../../docs/voicevox.md)を参照してください。

## 文字起こし結果から返事を作る

以下はVENTUNO Q側のシェルで実行します。

```bash
mkdir -p /home/arduino/ArduinoApps/esp32-reply/data
cp /home/arduino/ArduinoApps/esp32-transcription/data/transcript.txt /home/arduino/ArduinoApps/esp32-reply/data/transcript.txt
arduino-app-cli app start /home/arduino/ArduinoApps/esp32-reply
arduino-app-cli app logs /home/arduino/ArduinoApps/esp32-reply --follow
```

Appの起動は、その時点で動いている別のAppを停止します。
ログの `USER_MESSAGE:` に入力文、`REPLY_RESULT:` に返事が出ます。
返事を保存した後、Python処理は正常終了します。ログ表示はCtrl+Cで閉じられます。

結果を見る:

```bash
cat /home/arduino/ArduinoApps/esp32-reply/data/reply.txt
```

モデルの実行サービスも停止する:

```bash
arduino-app-cli app stop /home/arduino/ArduinoApps/esp32-reply
```

再実行する場合は、新しい認識結果で入力ファイルを更新してからAppを起動します。
失敗した場合は前回の出力が残ることがあるため、今回のログも確認してください。

## 実機での確認結果

2026年12月20日、ESP32の録音から認識した `こんにちはテストです` を入力し、
次の返事を生成できました。

> こんにちは。何かお手伝いできることはありますか？

Gemma 4 E4Bを読み込み済みの状態で、生成処理は2.05秒でした。
この時間には、初回のモデル取得やアプリの起動処理は含みません。
返事のファイルへの保存と、Pythonプロセスの終了コード0も確認しました。

最初の返答では「テスト」を名前として扱ったため、システム指示に
「返事で相手を名前で呼ばない」を追加しています。

## 参考にした公式資料

- [Local AI Voice Assistant with the VENTUNO Q](https://docs.arduino.cc/tutorials/ventuno-q/local-ai-assistant)
- ボード同梱の `examples/platform_ventunoq/edge-ai-assistant`
- ボード同梱のLLM APIリファレンス（Bricks 0.11.0）
- [Arduino App CLI 0.12.1の公式API実装](https://github.com/arduino/arduino-app-cli/blob/v0.12.1/internal/api/api.go)
