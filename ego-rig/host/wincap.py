"""Đọc camera trên PC Windows (OpenCV DirectShow) với cùng giao diện như v4l2cap.Capture.

  cap = Capture(0, 1280, 480, 30, exposure=-9, gain=None)
  data, seq, ts_us, host_us = cap.read()     # data = JPEG (mã hóa lại q95), seq = đếm khung, ts = host = mono_us()

Khác v4l2 (box):
- DirectShow không trả khung MJPEG thô -> giải mã rồi mã hóa lại JPEG chất lượng 95 (lossy nhẹ).
- Không có timestamp/sequence của driver: ts = lúc read() trả khung (đo trên PC: nhịp 33,32 ms, σ 0,12 ms);
  seq = số đếm, KHÔNG phát hiện được khung bị rớt trong driver (align.py ghép theo thời gian nên vẫn đúng).
- PHẢI đặt kích thước TRƯỚC rồi mới đặt MJPG: đặt MJPG trước thì 1280×480 chỉ ra 10 fps (đo 2026-12-05).
- exposure: đơn vị DirectShow log2(giây) (-6 ≈ 1/64 s ≈ 16 ms, -9 ≈ 2 ms); None = để auto. Kiểm bằng độ rộng STROBE.
"""
import os
import time

import cv2


def mono_us():
    return time.perf_counter_ns() // 1000


class Capture:
    def __init__(self, index=0, width=1280, height=480, fps=30, nbuf=None, pixfmt="MJPG", exposure=None, gain=None,
                 quality=95):
        api = cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY
        self.cap = cv2.VideoCapture(int(index), api)
        if not self.cap.isOpened():
            raise RuntimeError(f"Không mở được camera {index} (đang bị chương trình khác dùng?)")
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self.cap.set(cv2.CAP_PROP_FPS, fps)
        self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*pixfmt))
        if exposure is not None:
            self.cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)   # DSHOW: 0.25 = tay
            self.cap.set(cv2.CAP_PROP_EXPOSURE, float(exposure))
        if gain is not None:
            self.cap.set(cv2.CAP_PROP_GAIN, float(gain))
        ok, f = self.cap.read()
        if not ok:
            raise RuntimeError(f"Camera {index} không trả khung")
        self.height, self.width = f.shape[:2]
        self.pixfmt = int(self.cap.get(cv2.CAP_PROP_FOURCC)).to_bytes(4, "little").decode(errors="replace") + ">JPEG"
        self.fps = self.cap.get(cv2.CAP_PROP_FPS)
        self.exposure = self.cap.get(cv2.CAP_PROP_EXPOSURE)
        self.gain = self.cap.get(cv2.CAP_PROP_GAIN)
        self.q = [cv2.IMWRITE_JPEG_QUALITY, quality]
        self.seq = 0

    def read(self, timeout=1.0):
        ok, f = self.cap.read()
        host = mono_us()
        if not ok:
            time.sleep(0.01)
            return None
        ok, jpg = cv2.imencode(".jpg", f, self.q)
        if not ok:
            return None
        self.seq += 1
        return jpg.tobytes(), self.seq, host, host

    def close(self):
        self.cap.release()
