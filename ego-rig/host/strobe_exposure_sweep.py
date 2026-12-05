"""Quét thời gian phơi sáng của camera để suy ra mức điện áp đỉnh của STROBE bằng đồng hồ vạn năng.

Đồng hồ đo DC chỉ ra áp TRUNG BÌNH. Nếu độ rộng xung STROBE = thời gian phơi sáng thì
    V_trung_bình ≈ V_đỉnh × (exposure / chu_kỳ_khung)
nên đo ở nhiều mức exposure là ước lượng được V_đỉnh và kiểm tra quan hệ tuyến tính.

Chạy (Windows, camera cắm USB, không app nào khác đang mở camera):
    python strobe_exposure_sweep.py
Đặt que đen ở GND, que đỏ ở STROBE; ở mỗi bước gõ số đồng hồ hiện (V) rồi Enter.
"""
import csv
import sys
import threading
import time

import cv2

CAM_INDEX = 0
WIDTH, HEIGHT, FPS = 1280, 480, 30
EXPOSURES = [-13, -11, -9, -8, -7, -6, -5, -4, -3]   # DirectShow: 2^e giây


class Streamer(threading.Thread):
    def __init__(self, cap):
        super().__init__(daemon=True)
        self.cap, self.stop, self.times = cap, False, []

    def run(self):
        while not self.stop:
            ok, _ = self.cap.read()
            if ok:
                self.times.append(time.perf_counter())
                if len(self.times) > 300:
                    self.times = self.times[-300:]

    def fps(self, window=2.0):
        t = [x for x in self.times if x > time.perf_counter() - window]
        return (len(t) - 1) / (t[-1] - t[0]) if len(t) > 2 else 0.0


def main():
    cap = cv2.VideoCapture(CAM_INDEX, cv2.CAP_DSHOW)
    if not cap.isOpened():
        sys.exit("Không mở được camera (đóng app camera/ffmpeg khác trước).")
    # Thứ tự quan trọng với DirectShow: size -> fps -> fourcc, nếu không sẽ rơi về YUY2 10 fps
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, HEIGHT)
    cap.set(cv2.CAP_PROP_FPS, FPS)
    cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)   # DirectShow: 0.25 = manual
    st = Streamer(cap)
    st.start()
    rows = []
    print("Que đen: GND, que đỏ: STROBE, đồng hồ ở V DC.\n")
    try:
        for e in EXPOSURES:
            cap.set(cv2.CAP_PROP_EXPOSURE, e)
            time.sleep(2.5)
            fps = st.fps()
            exp_ms = 1000.0 * 2.0 ** e
            period_ms = 1000.0 / fps if fps else float("nan")
            print(f"Exposure={e:>3} (≈{exp_ms:8.2f} ms) | đọc lại={cap.get(cv2.CAP_PROP_EXPOSURE):>5} | "
                  f"fps thực={fps:5.1f} (chu kỳ {period_ms:6.1f} ms)")
            s = input("   Số đồng hồ (V), Enter để bỏ qua: ").strip().replace(",", ".")
            v = float(s) if s else None
            duty = min(exp_ms / period_ms, 1.0) if fps else None
            vpk = v / duty if (v is not None and duty) else None
            if vpk is not None:
                print(f"   -> duty ≈ {duty*100:5.1f} %  =>  V_đỉnh ước lượng ≈ {vpk:4.2f} V")
            rows.append([e, round(exp_ms, 3), round(fps, 2), v, None if vpk is None else round(vpk, 3)])
    finally:
        st.stop = True
        time.sleep(0.2)
        cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.75)   # trả lại auto exposure
        cap.release()
    with open("strobe_exposure_sweep.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["exposure_log2", "exposure_ms", "fps", "v_avg", "v_peak_est"])
        w.writerows(rows)
    print("\nĐã lưu strobe_exposure_sweep.csv")


if __name__ == "__main__":
    main()
