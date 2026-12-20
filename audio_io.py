"""音声用 ESP32 と USB でやり取りする部品（VENTUNO Q の Linux 側で使う）。

使い方:
    from audio_io import AudioIO

    with AudioIO("/dev/ttyACM1") as audio:
        pcm = audio.record()        # 3 秒録音（16kHz・16bit・モノラルの bytes）
        audio.save_wav("rec.wav", pcm)
        audio.play(pcm)             # 同じ形の bytes を鳴らす
        audio.play_wav("voice.wav") # 16kHz・16bit・モノラルの WAV を鳴らす

pyserial は VENTUNO Q に最初から入っている（pip は使わない）。
"""

import struct
import time
import wave

import serial

RATE = 16000
CHUNK = 1024


class AudioIO:
    def __init__(self, port, baud=921600):
        # write_timeout: ESP32 が受け取らないときに固まらず、エラーで止める
        self.s = serial.Serial(port, baud, timeout=3, write_timeout=3)
        time.sleep(2.0)  # 開いた直後に ESP32 が再起動することがあるので待つ
        self.s.reset_input_buffer()

    def close(self):
        self.s.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.close()

    def _read_exact(self, n):
        data = bytearray()
        while len(data) < n:
            part = self.s.read(n - len(data))
            if not part:
                raise TimeoutError(f"{n} バイト中 {len(data)} バイトで止まりました")
            data += part
        return bytes(data)

    def record(self, timeout=10.0):
        """3 秒録音して、16kHz・16bit・モノラルの bytes を返す。"""
        self.s.reset_input_buffer()
        self.s.write(b"R")
        window, end = b"", time.time() + timeout
        while window != b"AUD":
            if time.time() > end:
                raise TimeoutError("録音データの始まり（AUD）が届きませんでした")
            b = self.s.read(1)
            if b:
                window = (window + b)[-3:]
        (length,) = struct.unpack("<I", self._read_exact(4))
        return self._read_exact(length)

    def play(self, pcm):
        """16kHz・16bit・モノラルの bytes を鳴らす。鳴り終わるまで戻らない。"""
        if len(pcm) % 2:
            pcm = pcm[:-1]
        self.s.reset_input_buffer()
        self.s.write(b"P" + struct.pack("<I", len(pcm)))
        for i in range(0, len(pcm), CHUNK):
            self.s.write(pcm[i:i + CHUNK])
            if self.s.read(1) != b"K":
                raise TimeoutError(f"{i} バイト目で ESP32 から返事（K）が来ませんでした")

    def play_wav(self, path):
        """16kHz・16bit・モノラルの WAV ファイルを鳴らす。"""
        with wave.open(path) as w:
            if (w.getframerate(), w.getsampwidth(), w.getnchannels()) != (RATE, 2, 1):
                raise ValueError(
                    f"{path} は {w.getframerate()}Hz・{w.getsampwidth() * 8}bit・{w.getnchannels()}ch です。"
                    "16kHz・16bit・モノラルにしてから渡してください"
                )
            self.play(w.readframes(w.getnframes()))

    @staticmethod
    def save_wav(path, pcm):
        with wave.open(path, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(pcm)
