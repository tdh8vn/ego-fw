# 4. TV box (X96W) — recorder, thẻ SD, xem góc camera — tiến trình (2026-12-04)

Box: X96W Amlogic S905W **ARM64** (không phải x86), Armbian trixie kernel 6.18 ophub, eMMC 14,6 GB (còn ~2 GB trống),
**chỉ USB 2.0**. SSH khóa `root@192.168.50.40` (eth0) / `192.168.50.226` (wlan0). Không có RTC, không NTP khi offline
(fake-hwclock): thời lượng trong 1 lần bật đúng, giờ tuyệt đối có thể sai.

## Đang chạy trên box

- Service `ego-recorder` → `/opt/ego-rig/host/autorec.py`, cấu hình `/etc/ego-recorder.conf`.
  Tự ghi khi thấy camera (`/dev/video1`) + Pico (`/dev/pico`), đoạn 10 phút nối liền, ROTATE=always (dashcam),
  1280×480 @ 30. Cài/cập nhật: chép `host/` + `armbian/` lên box rồi `bash armbian/install_recorder.sh`.
- **Thẻ SD thay nóng (2026-12-04)**: udev `99-ego-rig-sd.rules` + `ego-sd@.service` + `/usr/local/sbin/ego-sd`.
  Cắm thẻ (exFAT/FAT32/ext4) → gắn `/media/sd` → recorder chuyển NGAY sang `/media/sd/ego-recordings` (nối liền).
  `ego-sd eject` = tháo an toàn (chuyển sang eMMC, báo "RÚT THẺ ĐƯỢC"); `ego-sd status`; `ego-sd mount`.
  Rút đột ngột: phát hiện ≤ 2 s, ghi tiếp eMMC. Thử với thẻ giả + camera giả: 1023/1023 khung, 0 hở.
  **Thẻ thật 32 GB FAT32 (2026-12-04)**: lúc cắm thẻ nảy (gắn → mất trong 1 s, lần đầu báo fs ''), ~2 s sau tự gắn lại OK.
  Camera thật 1280×480@30 ghi lên thẻ 2096 khung/70,5 s, 0 rớt; `ego-sd eject` chuyển sang eMMC nối liền, 0 rớt.
  Chưa thử: rút đột ngột thẻ thật, tốc độ ghi ở 3840×1080. Không có fsck.exfat (cần tải exfatprogs — hỏi người dùng).
- **Trang xem góc camera khi đang ghi (2026-12-04)**: `host/live_view.py`, `http://<IP box>:8080` (PREVIEW_PORT).
  Ảnh 2 mắt ~2/s từ chính luồng ghi (không dừng ghi), đường gióng, nút "Chỉ mắt trái", trạng thái ghi; checklist
  chỉnh góc: thấy đủ 2 bàn tay + thấy đầu ngón chân. Không có mật khẩu (ai cùng wifi cũng xem được).
  Thử với camera giả: 30 khung/s, 0 rớt. **Chưa thử với camera thật đeo trên đầu.**
- **Gói deploy sang box khác (2026-12-04)**: `armbian/deploy/` — `make_bundle.sh` (PC, Git Bash) đóng gói
  → `deliverables/ego-box-bundle_<ngày>.tar.gz`; trên box mới `bash install.sh [--hostname ego-02]`, `--check` chỉ kiểm tra.
  Gồm: driver wifi 8189fs build sẵn (`armbian/driver/8189fs-6.18.63-ophub.ko`, kernel khác → tự build từ patch),
  gói apt, udev Pico + thẻ SD, ego-recorder, ego-wifi-setup (conf mẫu, KHÔNG chép mật khẩu), khóa SSH công khai,
  chặn ngủ. Xem `armbian/deploy/README.md`. Đã thử: checksum + `install.sh --check` trên box gốc = đủ.
  **Chưa thử cài thật lên box mới.** Gói lấy code từ repo (bản 20261204 có ROTATE_SD/StorageAlert chưa thử thật).
- Tài liệu: `docs/recorder.md` (có mục Thẻ SD và Trang xem). Lấy dữ liệu ra PC: `host/offload.py` (ssh/tar, eMMC).

## Sự cố / quan sát

- Đêm 03→04/12 chạy sạc dự phòng: box sống ~4 h 45 m (tới ~5 h) nhưng camera và Pico KHÔNG nhận (không ghi được gì).
  Nguyên nhân chưa rõ: dây chưa cắm / sạc dự phòng không đủ dòng / hub. Sáng 04/12 vẫn chưa thấy camera, Pico.
- Mỗi lần khởi động log báo "Không cứu được /root/recordings/0006_20261202_000319/seg000: StopIteration()" (lỗi cũ).
- 04/12 17:47: cắm lại camera → box khởi động lại (có lẽ sụt nguồn); camera nhận (MJPG + YUYV, KHÔNG có H.264),
  Pico KHÔNG nhận. Sau reboot eth0 UP nhưng .40 không trả lời; vào được qua wifi .226 (cùng host key,
  `ssh -o HostKeyAlias=192.168.50.40 root@192.168.50.226`). Đã `systemctl stop ego-recorder` (chưa disable).
- Box không có bộ mã hóa H.264 phần cứng (chỉ meson-vdec giải mã); libx264 ultrafast 4 nhân: 3840×1080 chỉ 11 fps,
  1280×480 58 fps → H.264 phải chuyển trên PC hoặc đổi box (RK3588…).
- Nén lại MJPEG không mất (`jpegtran -optimize`, gói libjpeg-turbo-progs đã cài 04/12): khung thật 3840×1080
  ~243 KB (≈7,3 MB/s, lớn hơn 5,2 MB/s đo trước — tùy cảnh), giảm 12,7 %, ảnh giải mã giống hệt. Nhưng chậm:
  219 ms/khung/nhân (1,2 GHz) → 3 nhân chỉ 11 khung/s < 30 → KHÔNG dùng được trên box. Driver mã hóa HW GXL
  (s905-hwenc) chỉ thử 6.12, ≤1920 rộng, 1 luồng, input NV12, thử nghiệm → không cài. Hướng: thẻ 256 GB V30.
- Lỗi tóm tắt "rớt -17578" (số âm) trong log/summary — chưa sửa.

## Còn lại

- [x] **(2026-12-05) Camera đổi tên** (lần khởi động thứ 2 camera rớt USB -71 → `/dev/video2`, autorec chờ `/dev/video1`
      mãi): đã CÀI lên box `99-ego-rig-cam.rules` → `/dev/egocam`; conf/autorec/recorder/v4l2cap/focus_server mặc định
      `/dev/egocam`. `/etc/ego-recorder.conf` trên box có CRLF → `install_recorder.sh` giờ tự bỏ ``.
- ⚠ 2026-12-05 11:54: ROTATE=always đã XÓA 2 đoạn CHƯA chép (`0010_20261203_125422/seg003`, `0011_20261203_160238/seg000`)
      vì đĩa < 2 GB (dữ liệu hiệu chỉnh trong `/root/calib`). Đã dọn ảnh Kalibr (PC có bản sao) → còn 3,2 GB.
      `/root/calib/{stereo,stereo2,imu}` còn video gốc ~0,7 GB: xóa khi không cần.
- [ ] Kiểm nguồn box (tự khởi động lại khi cấp cho camera + Pico qua USB).
- [ ] Tìm nguyên nhân camera/Pico không nhận trên box (cắm lại, xem `dmesg`, `lsusb`, nguồn).
- [ ] **Thay thẻ khi đầy (code xong 04/12, CHƯA cài/thử thật trên box)**: `ROTATE_SD=off` (thẻ không bao giờ tự xóa,
  đầy → ghi tạm eMMC), `StorageAlert` trong `autorec.py` (phút còn lại theo tốc độ ghi; WARN_MIN=20 / ALARM_MIN=5;
  thẻ đầy / không thẻ / đã eject-chưa rút / đã rút) + dải cảnh báo trên trang 8080. Thử logic trên box OK (dữ liệu giả).
  Thử tích hợp (thẻ giả loop 300 MB) bị gián đoạn: box tự reboot ~20:11, có người khác cài bundle cùng lúc.
  Bản sao trước khi sửa: `host/_backup/*_2026-12-04*`. Báo bằng còi/rung/LED Pico, nút remote IR: chưa làm.
- [ ] Thẻ SD thật: còn thử rút đột ngột khi đang ghi + tốc độ ghi ở 3840×1080 (cắm/eject đã OK).
- [ ] Pico không nhận sau lần cắm lại 04/12; .40 mất sau reboot.
- [ ] Thử trang xem 8080 với camera thật, đeo trên đầu.
- [ ] Sửa recover lỗi StopIteration (phiên 0006/seg000) và lỗi "rớt" âm.
- [ ] Cài thử gói `ego-box-bundle` lên 1 box X96W mới (ảnh Armbian giống box gốc), chạy `install.sh --check` sau reboot.
  Đóng gói lại (`make_bundle.sh --box ...`) sau khi ROTATE_SD/StorageAlert đã thử xong.
- [ ] Test chạy 8 giờ liên tục (nhiệt, đĩa, rotate). Nguồn: sạc dự phòng đủ dòng.
- [ ] Ý tưởng chưa làm: đồng bộ lên cloud, hub + SSD USB, tắt/eject bằng nút trên Pico.
