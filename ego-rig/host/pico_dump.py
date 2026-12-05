"""Đọc gói từ fw_main trong N giây (tùy chọn mở camera để có STROBE), in thống kê và lưu CSV.

  python pico_dump.py --port COM4 --sec 30 --cam 0 --fps 30
  python pico_dump.py --port /dev/pico --sec 30            (trên TV box, không mở camera)
Kiểm tra: lỗi CRC, mất gói (seq nhảy), chu kỳ STROBE, độ rộng phơi sáng.
"""
import argparse
import csv
import threading
import time

import numpy as np
import serial

from pico_proto import Hello, Imu, Log, Parser, Status, Strobe


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", default="COM4")
    ap.add_argument("--sec", type=float, default=30)
    ap.add_argument("--cam", type=int, default=None, help="mở camera (Windows DirectShow) để có STROBE")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--csv", default="pico_dump_strobe.csv")
    a = ap.parse_args()

    stop = False
    if a.cam is not None:
        import cv2
        cap = cv2.VideoCapture(a.cam, cv2.CAP_DSHOW)
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
        cap.set(cv2.CAP_PROP_FPS, a.fps)
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
        nfr = [0]

        def rd():
            while not stop:
                if cap.read()[0]:
                    nfr[0] += 1
        threading.Thread(target=rd, daemon=True).start()
        time.sleep(2)

    s = serial.Serial(a.port, 115200, timeout=0.05)
    s.reset_input_buffer()
    s.write(b"z\nh\n")
    p = Parser()
    strobes, statuses, logs, imus, nbytes = [], [], [], 0, 0
    t_end = time.time() + a.sec
    while time.time() < t_end:
        d = s.read(4096)
        nbytes += len(d)
        for k in p.feed(d):
            if isinstance(k, Strobe):
                strobes.append(k)
            elif isinstance(k, Status):
                statuses.append(k)
            elif isinstance(k, Imu):
                imus += 1
            elif isinstance(k, (Log, Hello)):
                logs.append(k)
                print("  pico:", k)
    stop = True

    print(f"\n{nbytes} byte, lỗi CRC {p.crc_errors}, byte rác {p.junk_bytes}, gói lạ {p.unknown}")
    if statuses:
        st = statuses[-1]
        print(f"STATUS cuối: strobe_n {st.strobe_n}, short {st.strobe_short}, queue_drop {st.queue_drop}, "
              f"imu_present {st.imu_present}, imu_n {st.imu_n}")
    if strobes:
        seq = np.array([x.seq for x in strobes])
        gaps = np.diff(seq) - 1
        r = np.array([x.t_rise for x in strobes], dtype=np.int64)
        w = np.array([x.t_fall - x.t_rise for x in strobes])
        per = np.diff(r)
        print(f"STROBE: {len(strobes)} gói, seq {seq[0]}..{seq[-1]}, mất {int(gaps[gaps > 0].sum())}, "
              f"chu kỳ {per.mean():.1f} µs (σ {per.std():.2f}, min {per.min()}, max {per.max()}), "
              f"fps {1e6 / per.mean():.3f}, phơi sáng TB {w.mean():.0f} µs")
        with open(a.csv, "w", newline="") as f:
            wr = csv.writer(f)
            wr.writerow(["seq", "t_rise_us", "t_fall_us", "t_mid_us"])
            for x in strobes:
                wr.writerow([x.seq, x.t_rise, x.t_fall, x.t_mid])
        print(f"Đã lưu {a.csv}")
    if a.cam is not None:
        print(f"Camera nhận {nfr[0]} khung")
        cap.release()


if __name__ == "__main__":
    main()
