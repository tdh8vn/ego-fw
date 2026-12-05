# 3. Đồng bộ + hiệu chỉnh camera và IMU (Kalibr) — tiến trình (2026-12-05)

## Đã xong

- Đồng bộ phần cứng bằng STROBE (camera fw `60fps_strobe.bin`), Pico gắn thời gian mọi xung STROBE + mẫu IMU
  (`docs/sync_test.md`: test LED 1200/1200; `docs/protocol.md`: 0 lỗi CRC, chu kỳ σ 0,48 µs).
- `host/align.py`: ghép khung ↔ STROBE theo đồng hồ Pico → `frames_aligned.csv`, `clock.json`, `align_report.txt`.
  Phiên thật trên box (1280×480 @ 30, chưa IMU): 893/893 khung ghép 100 %, phần dư σ 106 µs, trễ serial ~2 ms.
- `host/export_kalibr.py`: xuất `kalibr/{cam0,cam1,imu0.csv}` (đã thử 112 cặp ảnh 640×480).
- Chi tiết: `docs/align_kalibr.md`.
- Bảng AprilGrid in A4/A3 (`calib/aprilgrid_{A4,A3}.pdf` + `.yaml`, sinh bằng `host/gen_aprilgrid.py --check`,
  bố cục giống `kalibr_create_target_pdf`), `calib/imu0_icm45686.yaml` (nhiễu IMU, giá trị khởi đầu) và quy trình
  ghi/lệnh Kalibr: `calib/README.md` (2026-12-04).

## Còn lại

- [x] IMU thật trong dữ liệu (2026-12-05): rev H + fw_main 0.3.0, box ghi 400 Hz, mất 0 (xem `1_mach.md`).
      Chưa chạy `export_kalibr.py` trên phiên có IMU.
- [x] Kalibr trên PC (2026-12-05): WSL2 Ubuntu-22.04 (systemd) + docker.io; image `kalibr` dựng từ ethz-asl/kalibr
      `Dockerfile_ros1_20_04` (commit 1f60227, /root/kalibr trong WSL). Chạy: `wsl -d Ubuntu-22.04 -u root -- docker run --rm
      --entrypoint bash -e MPLBACKEND=Agg -v /mnt/c/projects/ego-hardware/ego-rig/calib:/data kalibr -c "source
      /catkin_ws/devel/setup.bash && rosrun kalibr ..."` (PHẢI có --entrypoint, image có entrypoint cố định).
- [x] `export_kalibr.py` sửa: mốc = khung đầu − 2 s, bỏ IMU < khung đầu − 1 s (bagcreater lỗi với timestamp < 1e9 ns).
- [x] Phơi sáng tay (2026-12-05): `v4l2-ctl -d /dev/video1 -c auto_exposure=1 -c exposure_time_absolute=N -c gain=G`;
      đo STROBE: N=30 → 0,45 ms, 200 → 1,6 ms, 400 → 2,25 ms (KHÔNG tỉ lệ, không phải 100 µs/đv). Đèn phòng: N=400 cần gain 255
      (ảnh TB ~90/255, nhiễu, tương phản thấp). Sau khởi động lại camera về auto.
- [x] `host/calib_rec.py`: ghi kèm trang xem trực tiếp :8080 (phải `systemctl stop ego-recorder` trước).
- Phiên stereo trên box `/root/calib/` (bản sao PC `calib/data/`): `stereo_…104940` (bảng quá xa ~22 px, chỉ ở giữa → bỏ);
  `stereo2_…105638` 200 s, 750 cặp (--every 8), 378 cặp thấy bảng, tag ~38 px, phủ đủ 4×4 (hàng dưới yếu hơn).
  OpenCV (markerBorderBits=2!) chỉ dò ~12/24 tag mỗi ảnh vì tương phản thấp → chờ Kalibr đánh giá; phiên camera–IMU cần THÊM ĐÈN.
- [x] Bảng A3 đã in lại đúng 100 % (thước 100 mm, 2026-12-04) → dùng `calib/aprilgrid_A3.yaml` gốc.
- [ ] Dán bảng lên tấm phẳng, cứng.
- [x] Hiệu chỉnh camera stereo (2026-12-05, phiên stereo2, pinhole-equi): **`calib/camchain_2026-12-05.yaml`**
      (+ report PDF trong `calib/data/stereo2_20261205_105638/`). 98/377 ảnh dùng, bỏ 59 góc ngoại lai.
      Sai số chiếu lại σ: cam0 0,31/0,29 px, cam1 0,29/0,27 px. fx≈fy≈272 px; cx cam0 302, cam1 347.
      Baseline 59,92 mm (±0,1), xoay giữa 2 mắt ~0,22°. Hàng dưới khung hình ít dữ liệu hơn.
- **2026-12-05: BỘ 2 = camera số 2 (nét vừa vặn) + mạch rev H Pico 4250305539333108** — camera KHÁC bộ 1, nên
  `camchain_2026-12-05.yaml` (bộ 1) không dùng cho nó. Mọi dữ liệu/kết quả bộ 2: **`calib/cam2/`** (README có bảng
  các bộ). Camera không có serial USB riêng → nhận bộ theo số dán camera + board_id Pico.
- [x] **Ghi trên PC Windows** (2026-12-05): `host/wincap.py` (OpenCV DirectShow, giao diện như v4l2cap; mã hóa lại
  JPEG q95; ts = lúc read() trả khung, QPC), `recorder.py` nhận `--video 0 --pico COM10 --exposure E --gain G`
  (bản sao cũ `host/_backup/recorder_2026-12-05.py.txt`). Ví dụ:
  `python host/calib_rec.py --video 0 --pico COM10 --exposure -3 --gain 255 --duration 200 --out calib/cam2/data/stereo`
  → trang xem http://localhost:8080. PHẢI đặt kích thước trước MJPG (ngược lại 1280×480 chỉ 10 fps).
  Phơi sáng DirectShow (đo STROBE): -9 0,29 ms, -8 0,45, -7 0,70, -6 1,02, -5 1,62, -4 2,25, -3 3,91 ms.
  Đèn phòng: -4 gain 100 → ảnh TB 15/255; gain 255 → 92/255 (cần thêm đèn).
  Thử 30 s: 30 fps, rớt 0, ghép 784/785 khung, phần dư σ 268 µs (box 106 µs), 0 lỗi CRC, IMU ~400 Hz.
  Kịch bản động tác: `calib/KICH_BAN_GHI.md`. Docker từ Git Bash: PHẢI `MSYS_NO_PATHCONV=1` (không thì `-v ...:/data` hỏng).
- [x] **Bộ 2 — stereo (2026-12-05)**: phiên `calib/cam2/data/stereo/20261205_105826` (200 s, -3/gain 255, 6020 khung,
  rớt 0, ghép 6019) → **`calib/cam2/camchain_cam2_2026-12-05.yaml`**: σ cam0 0,27/0,25 px, cam1 0,26/0,25 px,
  baseline 58,8 mm, xoay 2 mắt ~0,65°. Bảng hơi xa (tag ~24 px), vẫn đạt.
- [x] **Bộ 2 — camera–IMU (2026-12-05) → `calib/cam2/camchain-imucam_cam2_2026-12-05.yaml`: timeshift +1,61 ms**,
  chiếu lại 0,42/0,40 px, gyro 0,0048 rad/s, acc 0,056 m/s²; IMU cách cam0 (27, −1, −30) mm, lật 180° quanh y. Phiên `calib/cam2/data/imu/20261205_110643` (90 s, -4/gain 255, 2704 khung, rớt 0, ghép
  2703, phần dư σ 482 µs do Kalibr chạy song song). Gyro RMS x/y/z 44/38/16 °/s; ĐẦU PHIÊN KHÔNG đứng yên; bảng ~22 px,
  OpenCV thấy bảng 60 % ảnh (mất dài nhất 1,4 s). (8 s đầu: người dùng cầm tay nên run, không phải lắc.)
  Kalibr lần 1 (lưu `kalibr_lag0/`): chiếu lại ~0,40 px, gyro 0,0048 rad/s, acc 0,056 m/s² nhưng
  **timeshift −31,7 ms ≈ −1 khung** → DirectShow giao khung trễ thêm 1 khung (độ trễ thật ~38,8 ms, không phải 5,5).
  Sửa `align.py`: `--frame-lag N`, mặc định 1 nếu `meta.json camera.backend = dshow`, 0 cho box (bản sao
  `host/_backup/align_2026-12-05_truoc_frame_lag.py.txt`). Chạy lại: +1,61 ms (khớp bản sửa phiên box bộ 1 → độ trễ bộ lọc IMU ~1,6 ms).
- [x] Hiệu chỉnh camera–IMU (2026-12-05, phiên `imu_20261205_113959_fix`, 120 s, 3591 khung, phơi 2,25 ms gain 255):
      **`calib/camchain_imucam_2026-12-05.yaml`** (+ `report_imucam_2026-12-05.pdf`, `report_cam_2026-12-05.pdf`).
      Chiếu lại 0,43 / 0,37 px; gyro/accel normalized ~1,3/1,4 (số nhiễu khởi đầu tạm hợp). **timeshift_cam_imu = +1,63 ms**.
      T_cam0_imu: IMU quay ~180° quanh trục y so với cam0 (IMU úp mặt về camera), IMU ở (x 25,0, y −2,3, z −33,2) mm
      trong hệ cam0 (cam1: x −34,8 → khớp baseline 59,8 mm).
- [x] **Lỗi align.py lệch 1 khung** (2026-12-05): d = v4l2_ts − mid mơ hồ ±1 chu kỳ; phiên imu ra d = −14,5 ms → mọi
      khung gắn STROBE của khung SAU → Kalibr đo timeshift −31,7 ms. Sửa: `d %= period` (+ cảnh báo sát ranh giới).
      Phiên imu sửa trên PC bằng cách lùi ảnh đúng 1 chu kỳ (STROBE liên tục) → `_fix`. align.py mới CHƯA chép lên box
      (/tmp/align_fix.py có bản tạm). Phiên stereo2 d = +13,4 ms → đúng; stereo (đầu) sai nhưng đã bỏ.
- [ ] (Tuỳ chọn) Allan variance IMU (đứng yên 2–3 giờ) để thay số trong `imu0_icm45686.yaml`.
- [ ] Kalibr chạy trên PC (Docker ROS), tạo bag bằng `kalibr_bagcreater`.
- [ ] Thử SLAM (VIO) trên dữ liệu sau khi có hiệu chỉnh.
- [ ] Lấy nét: `host/focus_server.py` (trên box phải dừng recorder). Góc đặt camera khi đeo: trang xem trực tiếp (mảng Box).
  **2026-12-05: chạy được trên PC Windows** (camera cắm thẳng PC, OpenCV DirectShow, mã hóa lại JPEG q95):
  `python host/focus_server.py` → http://localhost:8080 (hoặc cấu hình `lay-net-camera` trong `.claude/launch.json`).
  Đã thử 2560×720: ~5 khung/s, ổn định 20 s, chỉ số nét trái ~7,2 / phải ~17,7 (cảnh trần nhà). Chưa vặn ống kính.
  Bản sao trước khi sửa: `host/_backup/focus_server_2026-12-05.py.txt`.
- Ghi chú: firmware camera vá STROBE là bắt buộc (cầu Sunplus); xem memory "camera-strobe-firmware".
