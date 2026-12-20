#!/usr/bin/env python3
"""音声用 ESP32 と USB で音声をやり取りするテスト（VENTUNO Q でも Mac でも動く）。

使い方:
    python3 usb_audio_test.py <ポート> tone   … スピーカー: 1kHz の音を 1 秒鳴らす
    python3 usb_audio_test.py <ポート> rec    … マイク: 3 秒録音して rec.wav に保存する
    python3 usb_audio_test.py <ポート> loop   … 両方: 3 秒録音して、そのまま鳴らし返す

ポートの例:
    VENTUNO Q: /dev/ttyUSB0 または /dev/ttyACM0（linux_check.sh で確認）
    Mac:       /dev/cu.usbserial-xxxx または /dev/cu.wchusbserial-xxxx

pyserial が無ければ: pip3 install pyserial
"""

import array
import math
import struct
import sys
import time
import wave

import serial

BAUD = 921600
RATE = 16000
CHUNK = 1024


def open_port(port):
    # write_timeout: 相手が受け取らないときに、待ち続けずにエラーで止める
    s = serial.Serial(port, BAUD, timeout=3, write_timeout=3)
    time.sleep(2.0)  # ポートを開くと ESP32 が再起動することがあるので待つ
    s.reset_input_buffer()
    return s


def read_exact(s, n):
    data = bytearray()
    while len(data) < n:
        part = s.read(n - len(data))
        if not part:
            raise TimeoutError(f"{n} バイト中 {len(data)} バイトで止まりました")
        data += part
    return bytes(data)


def wait_header(s, timeout=10.0):
    """"AUD" が来るまで読み捨てる（起動メッセージなどが混ざっていても大丈夫）。"""
    window = b""
    end = time.time() + timeout
    while time.time() < end:
        b = s.read(1)
        if not b:
            continue
        window = (window + b)[-3:]
        if window == b"AUD":
            return
    raise TimeoutError("録音データの始まり（AUD）が届きませんでした")


def record(s):
    s.write(b"R")
    print("録音中（3秒）... マイクに話しかけてください")
    wait_header(s)
    (length,) = struct.unpack("<I", read_exact(s, 4))
    pcm = read_exact(s, length)
    samples = array.array("h", pcm)
    peak = max(abs(x) for x in samples) if samples else 0
    print(f"受信: {length} バイト（{len(samples) / RATE:.1f} 秒）  最大音量: {peak}")
    if peak < 50:
        print("→ ほぼ無音です。マイクの配線と L/R ピンを確認してください")
    return pcm


def play(s, pcm):
    if len(pcm) % 2:
        pcm = pcm[:-1]
    s.reset_input_buffer()
    s.write(b"P" + struct.pack("<I", len(pcm)))
    start = time.time()
    for i in range(0, len(pcm), CHUNK):
        s.write(pcm[i:i + CHUNK])
        ack = s.read(1)
        if ack != b"K":
            raise TimeoutError(f"{i} バイト目で ESP32 から返事（K）が来ませんでした")
    print(f"再生: {len(pcm)} バイトを {time.time() - start:.1f} 秒で送りました")


def tone_pcm(freq=1000, sec=1.0):
    n = int(RATE * sec)
    samples = array.array("h", (int(6000 * math.sin(2 * math.pi * freq * i / RATE)) for i in range(n)))
    return samples.tobytes()


def save_wav(path, pcm):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(pcm)
    print("保存:", path)


def main():
    if len(sys.argv) < 3 or sys.argv[2] not in ("tone", "rec", "loop"):
        print(__doc__)
        sys.exit(1)
    port, mode = sys.argv[1], sys.argv[2]
    print(f"{port} を開いています...")
    try:
        run(port, mode)
    except serial.SerialTimeoutException:
        print("ESP32 にデータを書き込めませんでした。")
        print("→ ESP32 の『USB』側に挿している場合は、『UART』側に挿し替えるか、")
        print("  Arduino IDE で『USB CDC On Boot』を Enabled にして書き込み直してください。")
        sys.exit(1)
    except TimeoutError as e:
        print("時間切れ:", e)
        print("→ 書き込んだスケッチが esp32_usb_audio.ino か、ポート名が正しいか確かめてください。")
        sys.exit(1)


def run(port, mode):
    with open_port(port) as s:
        print("接続しました")
        if mode == "tone":
            play(s, tone_pcm())
        elif mode == "rec":
            save_wav("rec.wav", record(s))
        else:
            pcm = record(s)
            save_wav("rec.wav", pcm)
            play(s, pcm)


if __name__ == "__main__":
    main()
