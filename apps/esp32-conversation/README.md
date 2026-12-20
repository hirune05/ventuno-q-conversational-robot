# ESP32 Japanese Conversation

WhisperとGemmaを起動したまま使う、日本語の会話処理用Appです。
マイク・スピーカーとVOICEVOXを含む操作は、VENTUNO Q上の次のコマンドで行います。

```bash
python3 /home/arduino/audio-test/conversation.py
```

Enterを押し、2回の短い合図が鳴り終わったら3秒話してください。
ずんだもんが返事をしゃべり、次のEnterで続きを話せます。qまたはCtrl+Cで終了します。

リポジトリの詳しい手順は [会話の起動と操作](../../docs/conversation.md) を参照してください。
ボードには `/home/arduino/audio-test/CONVERSATION.md` に同じ手順を保存しています。

音声クレジット: VOICEVOX:ずんだもん
