"""Test camera ở firmware trigger (BCD 0245) với Pico chạy fw_trigger_test.

Các pha: TRG tắt -> TRG 30 Hz -> TRG 20 Hz -> TRG tắt. Ở mỗi pha đếm khung camera nhận được
và đọc dòng thống kê mỗi giây từ Pico (trg/s, strobe/s, độ trễ, độ rộng STROBE).
Chạy:  python trigger_test.py [COMx] [cam_index]
"""
import sys
import threading
import time

import cv2
import serial

PORT = sys.argv[1] if len(sys.argv) > 1 else "COM4"
CAM = int(sys.argv[2]) if len(sys.argv) > 2 else 0
W, H = 1280, 480

frames = []          # perf_counter của mỗi khung
last_frame = None
stop = False


def reader(cap):
    global last_frame
    while not stop:
        ok, f = cap.read()
        if ok:
            frames.append(time.perf_counter())
            last_frame = f


def pico_lines(s, sec):
    out, end, buf = [], time.time() + sec, b""
    while time.time() < end:
        buf += s.read(4096)
    for ln in buf.decode("utf-8", "replace").splitlines():
        if ln.strip():
            out.append(ln.strip())
    return out


def phase(s, name, cmd, sec):
    if cmd:
        s.write((cmd + "\n").encode())
    time.sleep(1.0)
    s.reset_input_buffer()
    n0 = len(frames)
    t0 = time.perf_counter()
    lines = pico_lines(s, sec)
    n = len(frames) - n0
    dt = time.perf_counter() - t0
    print(f"\n=== {name}: {n} khung / {dt:.1f} s = {n / dt:.2f} fps ===")
    for ln in lines:
        print("   pico:", ln)


def main():
    global stop
    s = serial.Serial(PORT, 115200, timeout=0.2)
    s.write(b"s\np0\nw1000\nf30\n")
    time.sleep(0.5)
    print(s.read(2000).decode("utf-8", "replace"))
    cap = cv2.VideoCapture(CAM, cv2.CAP_DSHOW)
    if not cap.isOpened():
        sys.exit("Không mở được camera")
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, W)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, H)
    cap.set(cv2.CAP_PROP_FPS, 30)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    fcc = int(cap.get(cv2.CAP_PROP_FOURCC)) & 0xFFFFFFFF
    print("camera:", cap.get(cv2.CAP_PROP_FRAME_WIDTH), cap.get(cv2.CAP_PROP_FRAME_HEIGHT),
          fcc.to_bytes(4, "little").decode(errors="replace"))
    th = threading.Thread(target=reader, args=(cap,), daemon=True)
    th.start()
    try:
        phase(s, "TRG TẮT", None, 5)
        phase(s, "TRG 30 Hz, rộng 1 ms", "g", 8)
        phase(s, "TRG 20 Hz", "f20", 6)
        phase(s, "TRG 30 Hz, rộng 100 us", "f30\nw100", 6)
        phase(s, "TRG TẮT lại", "s", 5)
    finally:
        s.write(b"s\n")
        if last_frame is not None:
            cv2.imwrite("trigger_test_last.jpg", last_frame)
            print("\nĐã lưu khung cuối: trigger_test_last.jpg")
        stop = True
        time.sleep(0.3)
        cap.release()


if __name__ == "__main__":
    main()
