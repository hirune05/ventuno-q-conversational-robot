// 音声用 ESP32-S3: USB で VENTUNO Q（または Mac）と音声をやり取りする
//
// ・起動すると短く「ピッ」と鳴る（アンプとスピーカーだけの確認）
// ・PC から 'R' が届く → 3 秒録音して、音声データを USB で送り返す
// ・PC から 'P' が届く → USB で届いた音声データをスピーカーで鳴らす
//
// 音声の形式: 16kHz・16bit・モノラル（Whisper と同じ）
// USB は ESP32 の「UART」と書かれた側を使う。通信速度は 921600
//
// 必要なもの: Arduino IDE + esp32 ボード（バージョン 3.x）
// ボード設定: ESP32S3 Dev Module / PSRAM: OPI PSRAM（N8R8 の場合）

#include <ESP_I2S.h>

// INMP441（マイク）
const int MIC_SCK = 4;
const int MIC_WS = 5;
const int MIC_SD = 6;

// MAX98357A（アンプ）
const int AMP_BCLK = 15;
const int AMP_LRC = 16;
const int AMP_DIN = 17;

const uint32_t BAUD = 921600;
const uint32_t RATE = 16000;
const int REC_SEC = 3;
const size_t N = RATE * REC_SEC;  // 録音するサンプル数
const size_t CHUNK = 1024;        // 再生データを受け取る単位（バイト）

I2SClass mic;
I2SClass amp;
int16_t *buf = nullptr;

void playTone(int freq, int ms) {
  const int n = 256;
  int16_t s[n];
  uint32_t total = RATE * ms / 1000;
  uint32_t phase = 0;
  for (uint32_t done = 0; done < total; done += n) {
    for (int i = 0; i < n; i++, phase++) {
      s[i] = (int16_t)(6000 * sinf(2.0f * PI * freq * phase / RATE));
    }
    amp.write((uint8_t *)s, sizeof(s));
  }
}

// 指定バイト数を読み切る。時間切れなら false
bool readExact(uint8_t *p, size_t n) {
  size_t got = 0;
  unsigned long start = millis();
  while (got < n) {
    int r = Serial.read(p + got, n - got);
    if (r > 0) {
      got += r;
      start = millis();
    } else if (millis() - start > 2000) {
      return false;
    }
  }
  return true;
}

// 3 秒録音して、"AUD" + 長さ(4バイト) + 音声データ を送る
void recordAndSend() {
  int32_t raw[256];
  size_t n = 0;
  while (n < N) {
    size_t bytes = mic.readBytes((char *)raw, sizeof(raw));
    size_t pairs = bytes / 8;  // 左・右が交互に届く（片方は 0）
    for (size_t i = 0; i < pairs && n < N; i++) {
      // L/R ピンの向きに関係なく、音の入っている側を使う（片方は 0 なので足すだけ）
      // 24bit のデータを 16bit に（少し増幅）
      int32_t v = (raw[2 * i] >> 14) + (raw[2 * i + 1] >> 14);
      if (v > 32767) v = 32767;
      if (v < -32768) v = -32768;
      buf[n++] = (int16_t)v;
    }
  }
  uint32_t len = N * 2;
  Serial.write((const uint8_t *)"AUD", 3);
  Serial.write((const uint8_t *)&len, 4);
  Serial.write((const uint8_t *)buf, len);
  Serial.flush();
}

// 長さ(4バイト)を受け取り、そのあとの音声データを 1024 バイトずつ鳴らす。
// 1 かたまり鳴らすごとに 'K' を返す（PC 側はこれを待ってから次を送る＝フロー制御）
void receiveAndPlay() {
  uint32_t len = 0;
  if (!readExact((uint8_t *)&len, 4)) return;
  uint8_t chunk[CHUNK];
  uint32_t got = 0;
  while (got < len) {
    size_t want = (len - got < CHUNK) ? (len - got) : CHUNK;
    if (!readExact(chunk, want)) return;
    amp.write(chunk, want);
    got += want;
    Serial.write('K');
  }
}

void setup() {
  Serial.setRxBufferSize(8192);  // 受信バッファを大きくする（begin より前に呼ぶ）
  Serial.begin(BAUD);

  buf = (int16_t *)ps_malloc(N * 2);
  if (!buf) buf = (int16_t *)malloc(N * 2);

  mic.setPins(MIC_SCK, MIC_WS, -1, MIC_SD);
  mic.begin(I2S_MODE_STD, RATE, I2S_DATA_BIT_WIDTH_32BIT, I2S_SLOT_MODE_STEREO);
  amp.setPins(AMP_BCLK, AMP_LRC, AMP_DIN);
  amp.begin(I2S_MODE_STD, RATE, I2S_DATA_BIT_WIDTH_16BIT, I2S_SLOT_MODE_MONO);

  playTone(1000, 300);  // 起動の合図
}

void loop() {
  if (Serial.available()) {
    int c = Serial.read();
    if (c == 'R') {
      recordAndSend();
    } else if (c == 'P') {
      receiveAndPlay();
    }
    // それ以外の文字は無視する
  }
}