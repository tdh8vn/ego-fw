# Hiệu chỉnh bộ số 2 (camera số 2 + mạch rev H Pico 4250305539333108)

Mỗi bộ camera có ống kính/nét riêng → hiệu chỉnh riêng, KHÔNG dùng chung camchain giữa các bộ.
Camera Sunplus không có số serial USB riêng (`01.00.00` chung) → nhận bộ theo **số dán trên camera** + **board_id Pico**
(gói HELLO, ghi trong `meta.json` → `pico_hello.board_id`).

| Bộ | Camera | Pico board_id | Hiệu chỉnh |
|---|---|---|---|
| 1 | camera số 1 (trên TV box) | 554837683287263A (đang ở box 2026-12-05) | `calib/camchain_2026-12-05.yaml`, dữ liệu `calib/data/` |
| 2 | camera số 2 (nét vặn lại 2026-12-05) | 4250305539333108 | thư mục này |

Giả định: bộ 1 là camera + Pico đang cắm trên TV box ngày 2026-12-05 (phiên stereo2/imu ghi trên box).

## Nơi lưu (bộ 2)

- `data/<phiên>/` — phiên ghi thô (recorder.py / calib_rec.py), rồi `align.py`, `export_kalibr.py`, bag, log Kalibr.
- `camchain_cam2_<ngày>.yaml` — kết quả stereo (nội + ngoại 2 mắt).
- `camchain-imucam_cam2_<ngày>.yaml` — kết quả camera–IMU (T_cam_imu, timeshift_cam_imu).
- Bảng AprilGrid và `imu0_icm45686.yaml` dùng chung ở `calib/`.

## Ghi (PC Windows, camera + Pico cắm thẳng PC)

    python host/calib_rec.py --video 0 --pico COM10 --exposure -3 --gain 255 --duration 200 --out calib/cam2/data/stereo
    python host/calib_rec.py --video 0 --pico COM10 --exposure -4 --gain 255 --duration 90  --out calib/cam2/data/imu

Kịch bản động tác + thời gian: `calib/KICH_BAN_GHI.md`. Trang xem: http://localhost:8080. Phơi sáng: -3 ≈ 3,9 ms, -4 ≈ 2,25 ms (đo bằng STROBE). Quy trình: `calib/README.md`.

## Kết quả

- **Stereo 2026-12-05** → `camchain_cam2_2026-12-05.yaml` (phiên `data/stereo/20261205_105826`, ghi trên PC, 200 s,
  phơi sáng 3,9 ms gain 255, pinhole-equi; report `cam2_stereo-report-cam.pdf`). 91/664 ảnh dùng, bỏ 181 góc ngoại lai.
  Sai số chiếu lại σ: cam0 0,27/0,25 px, cam1 0,26/0,25 px. fx≈272, fy≈274; cx cam0 290, cam1 327.
  Baseline 58,8 mm (±0,2), xoay giữa 2 mắt ~0,65°. Bảng hơi xa (tag ~24 px), tương phản thấp.
- **Camera–IMU 2026-12-05** → `camchain-imucam_cam2_2026-12-05.yaml` (phiên `data/imu/20261205_110643`, 90 s,
  phơi sáng 2,25 ms gain 255, align `--frame-lag 1` (DirectShow); report `cam2_imu-report-imucam.pdf`).
  **timeshift_cam_imu = +1,61 ms** (t_imu = t_cam + shift; ≈ trễ bộ lọc IMU). Chiếu lại TB 0,42 / 0,40 px,
  gyro TB 0,0048 rad/s, acc TB 0,056 m/s². IMU so với cam0 (T_ic): x +27,3 mm, y −0,9 mm, z −30,4 mm;
  IMU lật 180° quanh trục y của camera (+ lệch ~2°). Lần chạy lỗi (lag 0, timeshift −31,7 ms): `kalibr_lag0/`, KHÔNG dùng.

## Trên box

Đăng ký trong `calib/boards.txt` → gói cài box mang theo → `/opt/ego-rig/calib/4250305539333108/` (đã có trên ego-02,
2026-12-05). Recorder tự chép vào `<phiên>/calib/` khi Pico 4250305539333108 cắm. Thêm/sửa hiệu chỉnh: sửa
`boards.txt` → `make_bundle.sh` → chép gói lên box → `bash armbian/install_recorder.sh`.
