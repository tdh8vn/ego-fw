"""GĐ5 — xuất phiên ghi sang thư mục dataset cho Kalibr (dùng kalibr_bagcreater để tạo .bag).

  python export_kalibr.py <thư_mục_phiên> [--out kalibr] [--every 1] [--gray] [--max-frames 0]

Cần chạy align.py trước. Kết quả:
  <out>/cam0/<t_ns>.png   nửa TRÁI của khung side-by-side
  <out>/cam1/<t_ns>.png   nửa PHẢI
  <out>/imu0.csv          timestamp [ns], omega_x,y,z [rad/s], alpha_x,y,z [m/s²]   (nếu phiên có IMU)
Timestamp = GIỮA cửa sổ phơi sáng (STROBE) theo đồng hồ Pico — cùng đồng hồ với IMU, nên Kalibr chỉ còn ước lượng
độ trễ cố định của bộ lọc IMU (timeshift_cam_imu).
Tạo bag (trong môi trường ROS/Kalibr):
  kalibr_bagcreater --folder <out> --output-bag ego.bag
Hệ số IMU mặc định (--acc-lsb 2048, --gyro-lsb 16.4) khớp cấu hình fw_main 0.2.0: ICM-45686 ±16 g / ±2000 dps (đã kiểm |a|≈1 g).
"""
import argparse
import csv
import math
import os

import cv2
import numpy as np

G0 = 9.80665


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("session")
    ap.add_argument("--out", default=None)
    ap.add_argument("--every", type=int, default=1, help="lấy 1 khung mỗi N khung (Kalibr camera: ~4 Hz là đủ)")
    ap.add_argument("--gray", action="store_true", help="lưu ảnh xám (Kalibr dùng ảnh xám)")
    ap.add_argument("--max-frames", type=int, default=0)
    ap.add_argument("--acc-lsb", type=float, default=2048.0, help="LSB/g (±16 g)")
    ap.add_argument("--gyro-lsb", type=float, default=16.4, help="LSB/(°/s) (±2000 dps)")
    ap.add_argument("--t0", choices=["zero", "raw"], default="zero",
                    help="zero: trừ thời điểm khung đầu (timestamp dương, gọn); raw: µs Pico gốc ×1000")
    a = ap.parse_args()
    sdir = a.session
    out = a.out or os.path.join(sdir, "kalibr")
    for c in ("cam0", "cam1"):
        os.makedirs(os.path.join(out, c), exist_ok=True)

    rows = list(csv.DictReader(open(os.path.join(sdir, "frames_aligned.csv"))))
    rows = [r for r in rows if r["strobe_seq"] != "-1"]
    if not rows:
        raise SystemExit("Không có khung nào ghép được STROBE — chạy align.py trước")
    # lùi 2 s: khung đầu ở t = 2 s. IMU chỉ giữ từ 1 s trước khung đầu (t ≥ 1 s): kalibr_bagcreater tách giây/ns
    # bằng cắt chuỗi 9 chữ số cuối -> timestamp < 1e9 ns (≤ 9 chữ số) làm nó lỗi. (2026-12-05)
    t_base = int(rows[0]["t_mid_us"]) - 2_000_000 if a.t0 == "zero" else 0
    t_imu_min_us = int(rows[0]["t_mid_us"]) - 1_000_000
    vf = open(os.path.join(sdir, "video.mjpeg"), "rb")
    n = 0
    for k, r in enumerate(rows):
        if k % a.every:
            continue
        vf.seek(int(r["offset"]))
        buf = np.frombuffer(vf.read(int(r["size"])), np.uint8)
        img = cv2.imdecode(buf, cv2.IMREAD_GRAYSCALE if a.gray else cv2.IMREAD_COLOR)
        if img is None:
            continue
        half = img.shape[1] // 2
        t_ns = (int(r["t_mid_us"]) - t_base) * 1000
        cv2.imwrite(os.path.join(out, "cam0", f"{t_ns}.png"), img[:, :half])
        cv2.imwrite(os.path.join(out, "cam1", f"{t_ns}.png"), img[:, half:])
        n += 1
        if a.max_frames and n >= a.max_frames:
            break
    print(f"Ảnh: {n} cặp → {out}/cam0, cam1 ({half}×{img.shape[0]} mỗi mắt)")

    if not os.path.exists(os.path.join(sdir, "imu.csv")) and os.path.exists(os.path.join(sdir, "pico.bin")):
        import sys
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import recorder  # noqa: E402  (giải mã hoãn, 2026-12-05)
        recorder.ensure_decoded(sdir)
    ip = os.path.join(sdir, "imu.csv")
    nimu = 0
    if os.path.exists(ip):
        imu = list(csv.DictReader(open(ip)))
        if imu:
            with open(os.path.join(out, "imu0.csv"), "w", newline="") as f:
                w = csv.writer(f)
                w.writerow(["timestamp", "omega_x", "omega_y", "omega_z", "alpha_x", "alpha_y", "alpha_z"])
                for r in imu:
                    if int(r["t_us"]) < t_imu_min_us:
                        continue
                    t_ns = (int(r["t_us"]) - t_base) * 1000
                    gx, gy, gz = (int(r[k]) / a.gyro_lsb * math.pi / 180 for k in ("gx", "gy", "gz"))
                    ax_, ay, az = (int(r[k]) / a.acc_lsb * G0 for k in ("ax", "ay", "az"))
                    w.writerow([t_ns, f"{gx:.6f}", f"{gy:.6f}", f"{gz:.6f}", f"{ax_:.5f}", f"{ay:.5f}", f"{az:.5f}"])
                    nimu += 1
    print(f"IMU: {nimu} mẫu" + ("" if nimu else " (phiên chưa có IMU — GĐ1)"))
    with open(os.path.join(out, "README.txt"), "w", encoding="utf-8") as f:
        f.write(f"Nguồn: {os.path.abspath(sdir)}\nTimestamp ns = (t_mid Pico µs − {t_base}) × 1000\n"
                f"cam0 = nửa trái, cam1 = nửa phải; mỗi {a.every} khung lấy 1.\n"
                "kalibr_bagcreater --folder . --output-bag ego.bag\n")


if __name__ == "__main__":
    main()
