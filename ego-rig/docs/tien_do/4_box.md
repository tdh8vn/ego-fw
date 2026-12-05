# 4. TV box (X96W) — recorder, thẻ SD, xem góc camera — tiến trình (2026-12-05)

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
- **Hotspot luôn bật + thẻ QR (2026-12-05)**: `ego_wifi_setup.py` v0.2.0 thêm `AP_ALWAYS=1` + `CAPTIVE_URL`;
  cài bằng `armbian/wifi-setup/install.sh --ap EgoRig-01` (gói deploy: `install.sh --hostname ego-02 --ap EgoRig-02`).
  Box phát `EgoRig-0x` (mật khẩu mặc định `egorig1234`, người dùng chọn dùng chung), IP box cố định `10.42.0.1`
  (2 box dùng chung), captive portal → `http://10.42.0.1:8080/`. Thẻ in `host/box_qr.py` → `deliverables/qr/`
  (QR wifi + QR link, đã giải mã lại bằng OpenCV đúng nội dung). hostapd/dnsmasq chết → tự bật lại sau ≤10 s.
  ⚠ Lần đầu chạy song song (AP kênh 6 + wlan0 nối wifi nhà kênh 7): box **sập ~1 phút sau**, file vừa cài thành 0 byte,
  conf có byte NUL → đã sửa tay. Từ đó chế độ luôn bật **ngắt wlan0 khỏi wifi nhà** (SSH qua dây .40), install.sh `sync`.
  Box 1 (`armbian`) đã cài `EgoRig-01`: captive 302 → 8080, trang 8080 = 200. **Chưa thử bằng điện thoại thật.**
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
      `/dev/egocam`. `/etc/ego-recorder.conf` trên box có CRLF → `install_recorder.sh` giờ tự bỏ `
`.
- ⚠ 2026-12-05 11:54: ROTATE=always đã XÓA 2 đoạn CHƯA chép (`0010_20261203_125422/seg003`, `0011_20261203_160238/seg000`)
      vì đĩa < 2 GB (dữ liệu hiệu chỉnh trong `/root/calib`). Đã dọn ảnh Kalibr (PC có bản sao) → còn 3,2 GB.
      `/root/calib/{stereo,stereo2,imu}` còn video gốc ~0,7 GB: xóa khi không cần.
- [ ] **Box tự khởi động lại / treo (2026-12-05) — nguyên nhân gần như chắc: NGUỒN (sạc dự phòng 5 V 2 A).**
      Bằng chứng: 0039 sống ~4 phút; 0040 ~12 phút rồi tắt hẳn (không ping >20 phút — watchdog daemon có sẵn KHÔNG cứu
      → box mất điện, không phải treo kernel); 0041–0044 sống 100/70/170/10 s; ~25 lần chết ngay lúc bắt đầu ghi
      (0045–0070); sau khi cắm lại: chết ĐÚNG lúc chuyển đoạn đầu (up 603 s → 0 s) với RAM trống 1487 MB, 61 °C →
      không phải RAM/nhiệt; chuyển đoạn = CPU 100 % (giải mã) + ghi đĩa → dòng tăng → sụt áp. Phiên 0016 sáng chuyển
      đoạn OK (pin còn đầy?). → **Cần nguồn 5 V ≥ 3 A, dây ngắn-to, sạc đầy; hoặc hub USB có nguồn cho camera.**
- [x] Chống mất dữ liệu (2026-12-05, đã CÀI lên box qua `install_recorder.sh`):
      - watchdog daemon có sẵn (Armbian, /dev/watchdog 60 s) + `armbian/ego-watchdog-test` (test-binary): đang ghi
        (`/run/ego-recorder/recording`) mà 120 s không có khung mới (`alive` = /proc/uptime, do recorder.py ghi) → reboot.
        Đã thử 4 tình huống bằng bản sao (không ghi / khung 30 s / 200 s / mất file). KHÔNG dùng RuntimeWatchdogSec của
        systemd (tranh /dev/watchdog với daemon). Cảnh báo daemon "cannot set scheduler" vô hại.
      - journald `SyncIntervalSec=30s` (`armbian/systemd/ego-journald.conf`) — trước là 5 phút → mất log khi chết.
      - `recorder.decode_session` tuần tự (RAM 0,5 MB, kết quả giống hệt) + bỏ dòng cuối cắt dở → đã cứu 0040 seg000
        (17746 khung) và 0072. align.py sửa lệch 1 khung đã cài.
      - `/root/memlog.sh` → `/root/memlog.txt` mỗi 5 s (RAM, nhiệt, MHz) — CHẠY TAY, phải bật lại sau mỗi lần khởi động.
- [x] Giảm tải lúc ghi (05/12, ĐÃ CÀI lên box; chưa thử ghi thật vì camera/Pico đang rút): box không giải mã
      pico.bin nữa (`meta.pico_decoded="deferred"`; `EGO_DECODE_AT_STOP=1` để bật lại); cứu phiên lúc khởi động chỉ đếm khung
      (0,00 s thay vì ~2,5 phút chặn ghi); `align.py`/`export_kalibr.py` tự gọi `recorder.ensure_decoded` trên PC.
      Thử trên đoạn stereo2 thật: strobe/imu/status.csv giống hệt bản giải mã cũ. Cài: tar host+armbian →
      `bash armbian/install_recorder.sh`, rồi kiểm `journalctl -u ego-recorder` ghi trong vài giây, `/run/ego-recorder/alive`.
- [x] Tắt dịch vụ không dùng (05/12, đã cài): `PREVIEW_PORT=0` (trang xem 8080 tắt; bật lại = 8080 trong /etc/ego-recorder.conf),
      bluetooth, hciuart, rpcbind(+socket), nfs-blkmap, unattended-upgrades, vnstat: disable + mask; LLMNR tắt
      (resolved.conf.d/ego-no-llmnr.conf). Cổng mở còn: 22 (ssh), 10.42.0.1:80/53/67 (ego-wifi-setup), DNS nội bộ.
- [ ] 05/12 chiều: box khởi động lại liên tục khi cắm camera+Pico (lần trước chết ở giây ~23, log dừng đột ngột = mất
      nguồn, nguồn sạc dự phòng 5V 2A); rút camera+Pico thì sống ổn. Cần nguồn ≥3 A rồi thử lại.
      Thử lại 05/12 ~12:50 với bản mới, vẫn 2 A: ghi bắt đầu ~1 s sau khi recorder chạy (30 fps, strobe 30/s, IMU ok,
      alive tươi, 70 °C) nhưng box mất điện sau ~35–85 s, lặp mãi → phiên 0108…0111 mỗi lần 1 phiên ngắn, tự recovered.
      Log lần trước dừng ở giây ~24 dù chạy ~80 s (journald chưa kịp đẩy xuống đĩa) = mất nguồn, không phải treo.
- [x] 05/12: tắt cron `armbian-truncate-logs` (install_recorder.sh comment /etc/cron.d/armbian-truncate-logs nếu /var/log
      không phải RAM; nó relinquish journal + logrotate 15 phút/lần, lần sập 25 phút trùng lúc chạy). `make_bundle.sh` thiếu
      `ego-watchdog-test` + `systemd/ego-journald.conf` (install_recorder.sh cần) → đã thêm. Gói mới
      `deliverables/ego-box-bundle_20261205.tar.gz` (đóng gói không --box vì box mất điện; driver/khóa lấy từ repo/PC).
      CHƯA cài lên box gốc (box tắt từ ~14:25). Cài: `bash install.sh --no-apt` (không đổi hostname).
- [ ] Tìm nguyên nhân camera/Pico không nhận trên box (cắm lại, xem `dmesg`, `lsusb`, nguồn).
- [ ] **Thay thẻ khi đầy (code xong 04/12, CHƯA cài/thử thật trên box)**: `ROTATE_SD=off` (thẻ không bao giờ tự xóa,
  đầy → ghi tạm eMMC), `StorageAlert` trong `autorec.py` (phút còn lại theo tốc độ ghi; WARN_MIN=20 / ALARM_MIN=5;
  thẻ đầy / không thẻ / đã eject-chưa rút / đã rút) + dải cảnh báo trên trang 8080. Thử logic trên box OK (dữ liệu giả).
  Thử tích hợp (thẻ giả loop 300 MB) bị gián đoạn: box tự reboot ~20:11, có người khác cài bundle cùng lúc.
  Bản sao trước khi sửa: `host/_backup/*_2026-12-04*`. Báo bằng còi/rung/LED Pico, nút remote IR: chưa làm.
- [ ] Thẻ SD thật: còn thử rút đột ngột khi đang ghi + tốc độ ghi ở 3840×1080 (cắm/eject đã OK).
- [ ] Pico không nhận sau lần cắm lại 04/12; .40 mất sau reboot.
- [ ] Thử trang xem 8080 với camera thật, đeo trên đầu.
- [ ] Thẻ QR: quét bằng iPhone + Android thật (vào wifi, trang tự bật / bấm thông báo, xem ảnh khi đang ghi).
  Cài `--ap EgoRig-02` cho box 2 (chưa có box 2). In thẻ `deliverables/qr/EgoRig-0x_the.png` (~6×13 cm ở 300 dpi).
  Theo dõi box 1 chạy hotspot lâu (sập lần đầu có thể do nguồn chứ không phải do 2 kênh).
- [ ] Sửa recover lỗi StopIteration (phiên 0006/seg000) và lỗi "rớt" âm.
- [x] **Box mới `ego-02` (2026-12-05)**: X96W, `192.168.50.164` (eth0, DHCP), Armbian v26.11.0 kernel 6.18.63-ophub.
  Người dùng tự đăng nhập lần đầu + thêm khóa SSH; Claude cài gói `ego-box-bundle_20261205` (`install.sh --hostname ego-02`).
  Kết quả `--check` = đủ, cả SAU reboot: driver 8189fs (wlan0/wlan1), ego-recorder active, ego-wifi-setup active,
  udev Pico/SD/camera, chrony, apt (265 gói, ~1 GB). Đồng hồ box lúc nhận chậm ~11 ngày → đặt tay theo PC trước apt.
  Sửa `make_bundle.sh`: thiếu `99-ego-rig-cam.rules`, `calib_rec.py`, `focus_server.py` (install_recorder.sh cần) →
  bản cũ dừng ở bước 6. Bản sao: `host/_backup/make_bundle_2026-12-05.sh.txt`.
  Chưa: cắm camera + Pico vào ego-02 và ghi thử; wifi nhà (người dùng tự nhập qua hotspot EgoRig-Setup-XXXX).
- [x] **Hiệu chỉnh trên box (2026-12-05)**: `calib/boards.txt` (board_id Pico → camchain) → `make_bundle.sh` đóng
  `calib/<board_id>/{camchain.yaml,camchain-imucam.yaml,INFO.txt}` → `install_recorder.sh` chép vào
  `/opt/ego-rig/calib/` → `recorder.py` (`attach_calib`, env `EGO_CALIB_DIR`) chép vào `<phiên>/calib/` khi đóng mỗi
  phiên/đoạn, ghi `meta.json["calib"]` (ok | missing | no_pico). ego-02 đã có bộ 2 (4250305539333108).
  Bộ 1 (Pico 554837683287263A) CHƯA có trong boards.txt. Bản sao: `host/_backup/*_2026-12-05*`.
  Thử thật trên ego-02: `recorder.py` 300 s → `<phiên>/calib/` đủ 3 file, meta calib=ok; align 9004/9004, frame_lag 0.
- [ ] **ego-02 TỰ RESET khi chạy nặng (2026-12-05)** — đã khởi động 24+ lần. Reset cứng, không log, không panic:
  tự ghi (autorec+8080) reset sau 20–363 s; recorder.py không 8080 chạy đủ 300 s (1 lần); **CPU 4 nhân, KHÔNG camera
  → reset sau ~3,7 phút** (79 °C, đã hạ xung 1,0 GHz). Ngưỡng nhiệt 80 passive / 90 hot / 110 critical → không phải
  nhiệt. Watchdog: đã `disable --now watchdog` (systemd RuntimeWatchdog=0) vẫn reset → không phải watchdog.
  Kết luận tạm: **nguồn (sạc 5V 2A cắm trực tiếp) không đủ khi tải cao, hoặc box lỗi phần cứng**. Box nóng (73 °C lúc nghỉ).
  ego-recorder đang STOP (chưa disable) để box khỏi reset vòng. Log journald mất khi reset (chỉ còn ~22 s đầu mỗi boot).
  Việc tiếp: thử sạc 5V ≥3 A / sạc của box cũ; tạm giới hạn CPU 1,0 GHz; bật lại watchdog sau khi xong.
  **Cập nhật 2026-12-05:** sạc CHUẨN của box → CPU 4 nhân chạy đủ 8 phút (74–79 °C) không reset, sau đó box sống liên
  tục ≥36 phút. Người dùng nghi sạc 5V 2A mua ngoài kém chất lượng → **nguyên nhân gần như chắc: sạc cũ**. Chưa kiểm
  được đúng điều kiện dùng thật (sạc chuẩn + camera + Pico + tự ghi 8080, 10 phút) vì 3 phút đầu mới có camera+Pico.
  Đã bật lại watchdog (`enable --now`). ego-recorder vẫn enabled (tự chạy khi boot). Không dùng sạc 5V 2A kia nữa.
- Ý tưởng người dùng: cắm AV → chế độ xem vị trí, rút → ghi. **Cổng AV (Composite) không phát hiện cắm/rút**
  (`/sys/class/drm/card0-Composite-1/status` = unknown). HDMI phát hiện được (`card0-HDMI-A-1`), box có IR (`meson-ir`).
  Chờ người dùng chọn HDMI / remote IR.
  Đóng gói lại (`make_bundle.sh --box ...`) sau khi ROTATE_SD/StorageAlert đã thử xong.
- [ ] Test chạy 8 giờ liên tục (nhiệt, đĩa, rotate). Nguồn: sạc dự phòng đủ dòng.
- [ ] Ý tưởng chưa làm: đồng bộ lên cloud, hub + SSD USB, tắt/eject bằng nút trên Pico.
