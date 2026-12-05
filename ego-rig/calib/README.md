# Bảng hiệu chỉnh Kalibr (AprilGrid) và file cấu hình

Sinh lại: `PYTHONIOENCODING=utf-8 python host/gen_aprilgrid.py --check` (không sửa tay PDF/YAML bảng).
`--check` render PDF và dò lại bằng OpenCV: đủ 24 tag, đúng vị trí/chiều theo quy ước Kalibr.

| File | Khổ | Lưới | Cạnh tag | Dùng cho |
|---|---|---|---|---|
| `aprilgrid_A4.pdf` + `.yaml` | A4 ngang | 6×4 tag36h11 | 32 mm, spacing 0,3 | camera, cự ly gần 0,25–0,6 m |
| `aprilgrid_A3.pdf` + `.yaml` | A3 ngang | 6×4 tag36h11 | 46 mm, spacing 0,3 | camera + **camera–IMU** (khuyên dùng), 0,35–0,9 m |
| `imu0_icm45686.yaml` | — | — | — | thông số nhiễu IMU (giá trị khởi đầu, xem chú thích trong file) |

Bố cục giống hệt `kalibr_create_target_pdf --type apriltag` (tag ID 0 ở góc dưới-trái, viền đen 2 bit, ô vuông góc).
Camera 640×480/mắt, FOV ~85° → f ≈ 350 px: tag 46 mm ở 0,9 m ≈ 18 px (~1,8 px/bit) là giới hạn xa; nên ở gần hơn.

## Nhiều bộ camera

Mỗi bộ (camera + mạch) hiệu chỉnh riêng. Bộ 1: `camchain_2026-12-05.yaml` + `data/` ở thư mục này.
Bộ 2 (camera số 2, Pico 4250305539333108): `cam2/` — xem `cam2/README.md` (bảng các bộ, cách nhận bộ).

## In

1. In **100 % / Actual size**, tắt "Fit to page"; giấy mờ (không bóng), máy in laser nếu có.
2. Đo thước 100 mm ở lề dưới và cạnh một tag (mép ngoài ô đen). Lệch thì sửa `tagSize` (mét) trong YAML
   — `tagSpacing` là tỉ lệ nên không đổi.
3. Dán thật phẳng lên tấm cứng (foam board, mica, kính). Bảng cong = sai hiệu chỉnh.

## Quy trình (Kalibr trên PC, Docker ROS)

Tạo bag từ phiên đã ghi (xem `docs/align_kalibr.md`): `export_kalibr.py` → `kalibr_bagcreater` (topic `/cam0/image_raw`,
`/cam1/image_raw`, `/imu0`).

**1. Camera stereo (nội + ngoại giữa 2 mắt)** — `export_kalibr.py --every 8 --gray` (~4 Hz là đủ)

    kalibr_calibrate_cameras --bag ego.bag --topics /cam0/image_raw /cam1/image_raw \
        --models pinhole-equi pinhole-equi --target aprilgrid_A3.yaml
    # -> camchain-ego.yaml (+ báo cáo PDF: phần dư reprojection nên < ~0,3 px)

Ghi 1–2 phút, đủ sáng, phơi sáng ngắn: bảng phủ hết khung hình (cả góc/mép — quan trọng với ống góc rộng),
nghiêng nhiều hướng ±45°, xa gần khác nhau, cả 2 mắt cùng thấy bảng.

**2. Camera–IMU (T_cam_imu + timeshift_cam_imu)** — `export_kalibr.py` **không** dùng `--every` (đủ 30 fps)

    kalibr_calibrate_imu_camera --bag ego.bag --cam camchain-ego.yaml \
        --imu imu0_icm45686.yaml --target aprilgrid_A3.yaml
    # -> camchain-imucam-ego.yaml: T_cam_imu, timeshift_cam_imu (kỳ vọng nhỏ vì đồng bộ phần cứng)

Bảng **cố định** trên tường, đủ sáng; cầm rig chuyển động 60–90 s kích thích **đủ 3 trục quay + 3 trục tịnh tiến**
(lắc, gật, nghiêng, đẩy trái-phải/lên-xuống/tới-lui), nhanh vừa phải nhưng **không nhòe** (phơi sáng ≤ ~3 ms).
Bắt đầu và kết thúc vài giây đứng yên. Bảng luôn trong khung hình.

**3. (Tuỳ chọn) Nhiễu IMU bằng Allan variance**: rig đứng yên 2–3 giờ, chỉ ghi IMU → cập nhật `imu0_icm45686.yaml`.
