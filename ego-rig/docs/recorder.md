# GĐ4 — Recorder trên TV box (2026-12-01)

Code: `host/recorder.py` (+ `host/v4l2cap.py`, `host/pico_proto.py`), cài ở box tại `/opt/ego-rig/host/`.
Box đã chạy `armbian/setup_armbian.sh` (pyserial, ffmpeg, chrony, udev `/dev/pico`, tắt sleep).

    cd /opt/ego-rig/host
    python3 recorder.py --size 1280x480 --fps 30            # Ctrl-C để dừng
    python3 recorder.py --duration 60 --size 3840x1080 --fps 60
    ffmpeg -framerate 30 -i ~/recordings/<phiên>/video.mjpeg -c copy video.mkv   # xem lại

Camera trên box: `/dev/egocam` (udev `armbian/99-ego-rig-cam.rules`, 2026-12-05; trước đây `/dev/video1` — số đổi khi camera rớt USB lúc khởi động; video0 là bộ giải mã meson). Recorder tự tắt USB autosuspend (cần root).

## Phiên ghi (`~/recordings/YYYYmmdd_HHMMSS/`)

| File | Nội dung |
|---|---|
| `video.mjpeg` | khung JPEG thô nối liền (không giải mã/nén lại) |
| `frames.csv` | `idx, v4l2_seq, v4l2_ts_us, host_us, offset, size` — thời gian CLOCK_MONOTONIC (µs); `v4l2_seq` nhảy cóc = rớt khung |
| `pico.bin` | byte thô từ Pico (`docs/protocol.md`) |
| `pico_reads.csv` | `host_us, byte_offset, n` mỗi lần đọc serial → ánh xạ đồng hồ Pico ↔ host |
| `strobe.csv` | `seq, t_rise_us, t_fall_us, t_mid_us, host_rx_us` — **giải mã hoãn** (2026-12-05): box KHÔNG giải mã (`meta.pico_decoded = "deferred"`); `align.py` / `export_kalibr.py` tự giải mã `pico.bin` lần đầu chạy trên PC. Muốn giải mã ngay khi dừng: `EGO_DECODE_AT_STOP=1` |
| `imu.csv`, `status.csv`, `pico_log.txt` | IMU (GĐ1), trạng thái 1 Hz, HELLO/LOG |
| `meta.json` | tham số, định dạng thật của camera, HELLO, số khung, rớt, lỗi |

## Kết quả thử trên X96W (camera `60fps_strobe.bin` + Pico `fw_main`, mạch phíp)

| Chế độ | fps đo | MB/s | Rớt khung | Lỗi CRC | CPU (1 nhân) |
|---|---|---|---|---|---|
| 1280×480 @ 30 (60 s) | 30,0 | 0,7 | 0 | 0 | ~22 % |
| 1280×480 @ 60 | 59,9 | 1,3 | 0 | 0 | ~35 % |
| 2560×720 @ 30 | 30,0 | 1,7 | 0 | 0 | ~21 % |
| 2560×720 @ 60 | 59,9 | 3,5 | 0 | 0 | ~34 % |
| 3840×1080 @ 30 | 30,0 | 5,2 | 0 | 0 | ~26 % |
| 3840×1080 @ 60 | 60,0 | 8,5 | 0 | 0 | ~38 % |

USB 2.0 chung (camera + Pico) đủ cho cả 3840×1080 @ 60. Khung 3840×1080 kiểm tra mở được, ghép 2 mắt 1920×1080.

**Ghép khung ↔ STROBE (phiên 60 s, 1280×480 @ 30):** quy đổi đồng hồ Pico về host bằng hồi quy tuyến tính trên
cận dưới của `host_rx − t_pico` (độ trôi 2,4 ppm); mỗi khung ghép STROBE gần nhất → **1791/1791 khung ghép 1-1 với
STROBE liên tiếp**, `v4l2_ts − t_mid` = −6,7 ms, σ 0,42 ms (≪ chu kỳ 33 ms). Có 27 STROBE đầu + 2 cuối không có khung
(camera bỏ khung đầu / nhiễu 50 Hz khi STROBE thả nổi) → GĐ5 ghép theo thời gian, bỏ STROBE thừa.

## Dung lượng

eMMC còn ~12 GB: 1280×480@30 ≈ 2,5 GB/giờ (~4,5 h); 3840×1080@60 ≈ 30 GB/giờ (~20 phút).
Ghi dài ở độ phân giải cao cần thẻ nhớ/ổ ngoài (lưu ý ổ USB dùng chung băng thông USB 2.0 với camera).

## Tự ghi khi bật box (`host/autorec.py`, service `ego-recorder`)

Cài/cập nhật (chép thư mục `host/` và `armbian/` lên box, chạy bằng root): `bash armbian/install_recorder.sh`. Cài box MỚI từ đầu (driver wifi, mọi service): gói `armbian/deploy/` — xem `armbian/deploy/README.md`.
Cấu hình `/etc/ego-recorder.conf` (mẫu `armbian/ego-recorder.conf`; **chú thích phải ở dòng riêng**), sửa xong
`systemctl restart ego-recorder`.

- Bật nguồn → khoảng 25 s sau bắt đầu ghi (đã thử reboot 2026-12-01). Mỗi lần chạy: `<OUT>/NNNN_<ngày_giờ>/seg000, seg001…`,
  mỗi đoạn `SEGMENT_MIN` phút (mặc định 10) là 1 phiên độc lập (`align.py <seg>`). NNNN tăng dần vì box không có pin
  RTC, ngày giờ có thể sai khi chưa có mạng.
- Giữa 2 đoạn hở ~0,44 s (~13 khung ở 30 fps) do mở lại camera/Pico.
- Chờ camera (bắt buộc) và Pico (tối đa `PICO_WAIT_S`; không có thì ghi camera, `meta.json: autorec.pico_missing`).
  Rút/cắm lại camera hoặc Pico → đoạn kết thúc, ghi tiếp khi thiết bị quay lại.
- **Đoạn nối liền** (2026-12-02): camera và Pico không đóng khi chuyển đoạn → khung cuối đoạn trước và khung đầu đoạn
  sau liền nhau (đã kiểm: v4l2_seq liên tục, cách nhau 33 ms; trước đây hở ~0,44 s). Dữ liệu Pico 2 đoạn liền kề
  **chồng ~1 s** (`OVERLAP_S`) để khung sát ranh giới vẫn ghép STROBE (đã kiểm: mọi đoạn 100 %); khi nối nhiều đoạn
  thành 1 chuỗi, bỏ gói IMU/STROBE trùng theo `seq`.
- **Tự xóa** (`ROTATE`, `KEEP_FREE_GB`): khi đĩa còn trống < `KEEP_FREE_GB` (mặc định 2 GB), xóa từng **đoạn** cũ nhất
  (chỉ thư mục dạng `NNNN_*/segNNN` đã xong; không bao giờ đoạn đang ghi, không đụng thư mục khác):
  `off` không xóa · `offloaded` chỉ xóa đoạn đã chép ra máy (có file `.offloaded`) · `always` (đang đặt trên box, kiểu
  camera hành trình) xóa đoạn đã chép trước, hết thì xóa đoạn cũ nhất dù chưa chép. Sau đó đĩa vẫn < `MIN_FREE_GB`
  thì dừng ghi và chờ.
- **Chép về máy tính**: `python host\offload.py --dest D:\ego_data` (chạy trong PowerShell; Git Bash đổi đường dẫn
  `/root/...` sai). Chép bằng ssh+tar theo luồng, kiểm kích thước từng file, đúng hết mới đánh dấu `.offloaded` trên box.
- Lưu lượng ~0,42 MB/s ≈ 1,5 GB/giờ (1280x480@30 + IMU 400 Hz).
- Rút điện: dữ liệu được fsync mỗi ~10 s; `meta.json` có `status=recording`. Lần khởi động sau tự cứu NHẸ (chỉ đếm khung,
  sửa meta, `status=recovered`, không giải mã — không chặn việc ghi). Thử `kill -9`: mất ~2–3 s cuối, align vẫn ghép 100 %. Cứu tay (có giải mã): `recorder.py --recover <seg>`.
- Dừng gọn: `systemctl stop ego-recorder`; tắt hẳn tự ghi: `ENABLED=0` hoặc `systemctl disable ego-recorder`.
- Log: `journalctl -u ego-recorder -f` (in trạng thái mỗi 10 s).

## Thẻ SD, thay nóng (2026-12-04)

- Cắm thẻ vào khe SD của box (exFAT khuyên dùng, hoặc FAT32/ext4) → udev + `ego-sd@.service` tự gắn vào `/media/sd`
  → recorder chuyển NGAY sang ghi `/media/sd/ego-recordings/<run>/segNNN` (nối liền, không mất khung). Không có thẻ: ghi
  eMMC `/root/recordings` như cũ. Cùng tên lần chạy, các đoạn có thể nằm rải ở cả 2 nơi.
- Tháo an toàn: `ssh root@<box>` rồi `ego-sd eject` → recorder chuyển sang eMMC, đóng đoạn trên thẻ, tháo gắn, báo
  "RÚT THẺ ĐƯỢC". Không rút mà muốn dùng lại: `ego-sd mount`. Xem tình trạng: `ego-sd status`.
- Rút thẻ không eject: recorder phát hiện trong ≤ 2 s, ghi tiếp eMMC; đoạn trên thẻ mất vài giây cuối và meta.json còn
  `status=recording` → lần cắm sau tự cứu (recover). Hệ thống file thẻ có thể bị đánh dấu bẩn (máy không có fsck.exfat).
- `ROTATE / KEEP_FREE_GB / MIN_FREE_GB` áp dụng cho thẻ: thẻ đầy → (ROTATE=always) xóa đoạn cũ trên thẻ, không xóa
  được thì ghi eMMC. Tắt dùng thẻ: `USE_SD=0` trong `/etc/ego-recorder.conf`.
- Thử trên box (thẻ giả loop FAT + camera giả 30 fps): cắm → eject → cắm lại → rút đột ngột: 1023/1023 khung liền
  mạch qua 5 đoạn, 0 hở. CHƯA thử với thẻ SD thật trong khe.

## Trang xem góc camera khi đang ghi (2026-12-04, `host/live_view.py`)

- Mở `http://<IP box>:8080` trên điện thoại (cùng wifi với box). Chạy trong chính tiến trình autorec: KHÔNG phải dừng
  ghi, không mở camera lần 2. Ảnh ~2 khung/s, gửi nguyên JPEG (box không giải mã); không mở trang thì không tốn gì.
- Thanh trạng thái: xanh = đang ghi có Pico, vàng = đang ghi nhưng không có Pico, đỏ = không ghi (kèm lý do: chờ
  camera, đĩa đầy...). Thời gian ghi, nơi lưu (thẻ SD / eMMC), còn trống, khung/s, rớt, strobe/s.
- Đường gióng: đường ngang vàng ở giữa ảnh, chữ thập đỏ ở tâm từng mắt, lưới 1/3. Nút "Chỉ mắt trái" phóng to 1 mắt
  (dễ nhìn trên điện thoại dọc), "Tạm dừng" giữ ảnh.
- Tắt: `PREVIEW_PORT=0` trong `/etc/ego-recorder.conf`. focus_server.py (lấy nét) vẫn phải dừng recorder như cũ.
- Thử trên box với camera giả (ảnh tĩnh 1280x480, 30 khung/s): trang chạy, ghi vẫn 30 khung/s, 0 rớt.
- Hướng dẫn chỉnh góc trên trang (2 ô đánh dấu): (1) đưa 2 tay ra trước ngực như đang làm việc → thấy đủ 2 bàn tay;
  (2) đứng thẳng, nhìn thẳng → thấy đầu ngón chân ở mép dưới ảnh. Đánh dấu cả 2 → "Góc camera đạt".
