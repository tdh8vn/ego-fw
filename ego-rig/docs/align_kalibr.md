# GĐ5 — Ghép thời gian (align) và xuất Kalibr (2026-12-01)

    python3 align.py ~/recordings/<phiên>                       # -> frames_aligned.csv, clock.json, align_report.txt
    python3 export_kalibr.py ~/recordings/<phiên> --every 8 --gray   # -> <phiên>/kalibr/{cam0,cam1,imu0.csv}
    kalibr_bagcreater --folder <phiên>/kalibr --output-bag ego.bag  # trong môi trường ROS/Kalibr (Docker trên PC)

Chạy được cả trên TV box (python3-numpy, python3-opencv đã cài) lẫn Windows.

## align.py

1. **Đồng hồ Pico → host**: mỗi cửa sổ 1 s lấy gói (STROBE/STATUS) có `host_rx − t_pico` nhỏ nhất, hồi quy
   tuyến tính qua các điểm cận dưới. Sau khi ghép, **tinh chỉnh bằng `v4l2_ts` của khung** (chính xác hơn).
2. **Lọc STROBE giả** (nhiễu 50 Hz khi chân STROBE thả nổi, xung trước khi camera stream): độ rộng lệch xa trung vị
   hoặc đến sớm < 60 % chu kỳ.
3. **Ghép khung ↔ STROBE**: trừ độ lệch hằng `v4l2_ts − t_mid` (trung vị), mỗi khung lấy STROBE gần nhất, chỉ nhận
   nếu < 1/3 chu kỳ; bảo đảm 1-1 và tăng dần.

`frames_aligned.csv`: `idx, v4l2_seq, strobe_seq, t_start_us, t_mid_us, t_end_us, exposure_us, residual_us, offset, size`
— thời gian theo **đồng hồ Pico** (cùng đồng hồ với IMU). `strobe_seq = -1` = không ghép được (t_mid ước lượng).

## export_kalibr.py

- Khung side-by-side tách **cam0 = nửa trái, cam1 = nửa phải**, PNG tên `<timestamp_ns>.png`.
- Timestamp = **giữa cửa sổ phơi sáng** (STROBE) theo đồng hồ Pico, trừ mốc (khung đầu − 1 s) cho số dương, gọn.
- `imu0.csv` (khi có IMU, GĐ1): `timestamp[ns], omega_x,y,z [rad/s], alpha_x,y,z [m/s²]`; hệ số mặc định giả định
  ICM-45686 ±16 g (2048 LSB/g), ±2000 dps (16,4 LSB/(°/s)) — sửa `--acc-lsb/--gyro-lsb` theo cấu hình thật.
- `--every N`: hiệu chỉnh camera chỉ cần ~4 Hz (30 fps → `--every 8`); hiệu chỉnh camera–IMU nên dùng đủ khung.

## Kết quả trên phiên thật (TV box, 1280×480 @ 30, chưa có IMU)

| Phiên | Khung ghép | STROBE liên tiếp | Phần dư σ | Độ trễ gói serial | Trôi Pico↔host |
|---|---|---|---|---|---|
| 60 s (recorder cũ, đọc serial theo lô) | 1791/1791 (100 %) | 1790/1790 | 446 µs | ~27 ms | −20 ppm |
| 30 s (recorder mới, đọc ngay khi có byte) | 893/893 (100 %) | 892/892 | **106 µs** | **~2 ms** | −40 / −43 ppm (2 cách khớp nhau) |

- Bỏ 18–21 STROBE giả mỗi phiên (đều ở đầu phiên) — đúng dự kiến.
- Độ trôi đổi giữa các phiên vì CLOCK_MONOTONIC của box bị chrony chỉnh nhịp; **không ảnh hưởng dữ liệu** vì
  camera và IMU cùng dùng đồng hồ Pico. `clock.json` lưu ánh xạ của từng phiên.
- Đã xuất thử 112 cặp ảnh 640×480 (cam0/cam1) cho Kalibr.

## Còn lại

- GĐ1: driver ICM-45686 trong `fw_main` (gói IMU 0x20) → `imu.csv` → `imu0.csv`.
- Hiệu chỉnh: (1) camera stereo với bảng AprilGrid (`kalibr_calibrate_cameras`, model pinhole-equi cho FOV 85°),
  (2) camera–IMU (`kalibr_calibrate_imu_camera`) → ra `timeshift_cam_imu` và T_cam_imu.
