# ego-rig

Rig đeo đầu: camera stereo global-shutter (UVC) + IMU ICM-45686, đồng bộ phần cứng bằng Pico (RP2040).
**Pico là đồng hồ chuẩn duy nhất**: nó gắn timestamp `time_us_64()` cho mỗi mẫu IMU (INT1) và mỗi xung STROBE.

## Kiến trúc

| Thành phần | Vai trò |
|---|---|
| Pico RP2040 | Timestamp IMU + STROBE, gửi gói nhị phân qua USB CDC |
| TV box X96W (Amlogic S905W, ARM64 4×A53 1,2 GHz, 1,7 GB RAM, eMMC 14,6 GB, **chỉ USB 2.0**: 2 cổng chung 1 root hub 480 Mbps, Ethernet 100 Mbps), Armbian 26.11 trixie, kernel 6.18 ophub, `root@192.168.50.40` (SSH key) | Máy ghi trung tâm: camera (V4L2) + serial Pico → đĩa |
| Máy Windows | Dev: build/nạp firmware, phát triển và xử lý dữ liệu host |

## Cấu trúc

```
firmware/build.ps1        build/nạp sketch
firmware/fw_hello/        kiểm tra toolchain + board
firmware/fw_imu_test/     GĐ1 (chờ ICM-45686)
firmware/fw_strobe_probe/ GĐ2: dò mức/cực tính/độ rộng STROBE
firmware/fw_trigger_test/ phát TRG (GP22) + đếm STROBE
firmware/fw_sync_test/    test ghép khung bằng LED GP25 (đã đạt 1200/1200)
firmware/fw_main/         GĐ3: gói nhị phân + CRC16 (docs/protocol.md)
host/pico_proto.py        giải mã gói fw_main;  host/pico_dump.py  kiểm tra gói
host/sync_test.py         test đồng bộ LED;     host/aim_led.py   ngắm LED
host/recorder.py          GĐ4: ghi camera (V4L2 MJPEG thô) + Pico trên TV box (docs/recorder.md)
host/align.py             GĐ5: ghép khung ↔ STROBE, thời gian theo đồng hồ Pico
host/export_kalibr.py     GĐ5: xuất cam0/cam1 + imu0.csv cho Kalibr (docs/align_kalibr.md)
host/gen_aprilgrid.py     sinh bảng AprilGrid in A4/A3 + YAML -> calib/ (calib/README.md: quy trình Kalibr)
hardware/                 PCB sync board (KiCad), hộp in 3D; deliverables/ gói gửi xưởng
docs/                     wiring.md, sync_test.md, protocol.md
armbian/                  script chuẩn bị TV box
```

## Môi trường Windows (đã cài 2026-11-29)

```powershell
winget install --id ArduinoSA.CLI -e
winget install --id Gyan.FFmpeg -e
arduino-cli config init
arduino-cli config add board_manager.additional_urls https://github.com/earlephilhower/arduino-pico/releases/download/global/package_rp2040_index.json
arduino-cli core update-index
arduino-cli core install rp2040:rp2040
python -m pip install -r host/requirements.txt
```

Phiên bản: arduino-cli 1.6.0, core rp2040 6.4.0, ffmpeg 9.1, Python 3.12, pyserial 3.5, opencv 5.1, numpy 2.5.
FQBN: `rp2040:rp2040:rpipico`.

## Build / nạp

```powershell
cd firmware
.\build.ps1 fw_hello            # ra build\fw_hello\fw_hello.ino.uf2
.\build.ps1 fw_hello -Upload    # tự dò cổng COM (VID 2E8A)
```

Nạp lần đầu (hoặc khi cổng COM không hiện): giữ BOOTSEL khi cắm USB, máy hiện ổ `RPI-RP2`, chép file `.uf2` vào.

## TV box Armbian

```bash
bash armbian/check_box.sh > box_info.txt      # chỉ đọc thông tin
sudo bash armbian/setup_armbian.sh <user>     # cài gói, udev /dev/pico, tắt sleep
```

### Wifi trên box (RTL8189FTV, SDIO 024C:F179)

Kernel ophub không có sẵn driver. Đã build out-of-tree `8189fs` (jwrdegoede/rtl8189ES_linux, nhánh rtl8189fs)
với bản vá `armbian/rtl8189fs-ophub-cfg80211.patch` (kernel 6.18.63-ophub backport API cfg80211 của 7.x).
Module nằm ở `/lib/modules/<kver>/updates/8189fs.ko`, tự nạp khi khởi động; tùy chọn trong `/etc/modprobe.d/8189fs.conf`.
**Sau mỗi lần nâng kernel phải build lại:**

```bash
sudo bash armbian/build_wifi_8189fs.sh armbian/rtl8189fs-ophub-cfg80211.patch
nmcli dev wifi connect "<SSID>" password "<mật khẩu>" ifname wlan0
```

### Cấu hình wifi bằng hotspot (`armbian/wifi-setup/`)

Lúc boot, nếu sau 60 s `wlan0` chưa vào được wifi, box phát hotspot **`EgoRig-Setup-XXXX`**
(mật khẩu mặc định `egorig1234`, sửa trong `/etc/ego-wifi-setup.conf`). Nối điện thoại vào,
trang cấu hình tự bật (captive portal) hoặc mở `http://10.42.0.1/` → chọn mạng, nhập mật khẩu → Kết nối.
Thành công thì sau 20 s hotspot tự tắt; NetworkManager lưu mạng và tự kết nối các lần sau.

- Chạy song song: hotspot trên `wlan1` (hostapd + dnsmasq), kết nối trên `wlan0` (NetworkManager).
  Hotspot của NetworkManager không dùng được với driver 8189fs (wpa_supplicant AP timeout).
- Trang web còn có: quét lại, nhập mạng ẩn, quên wifi đã lưu.
- Captive portal: DNS trả mọi tên về IP công cộng giả `203.0.113.1`, iptables DNAT mọi HTTP từ hotspot
  về box, HTTPS bị RST. Không trả IP nội bộ vì Android (đã test Samsung Android 17) khi đó bỏ qua probe.
  Android hiện thông báo "Đăng nhập vào mạng" — bấm vào để mở trang (máy không tự mở).
- Nếu router lên muộn và NetworkManager tự kết nối lại được, hotspot cũng tự tắt.

**Hotspot luôn bật + thẻ QR (2026-12-05):** `sudo bash install.sh --ap EgoRig-01` → box luôn phát `EgoRig-01`
(mật khẩu `AP_PASSWORD`), địa chỉ box trên mạng đó cố định `10.42.0.1` (mọi box dùng chung). Captive portal đưa
điện thoại về trang xem `http://10.42.0.1:8080/` (iPhone tự mở, Android bấm thông báo "Đăng nhập vào mạng");
trang cấu hình wifi vẫn ở `http://10.42.0.1/`. **wlan0 bị ngắt khỏi wifi nhà** khi hotspot luôn bật (box sập khi
chạy AP kênh 6 + STA kênh 7 cùng lúc) → SSH qua dây mạng. Thẻ in: `python host/box_qr.py EgoRig-01 EgoRig-02`
(cần `pip install segno`) → `deliverables/qr/<SSID>_the.png` gồm QR wifi + QR link. Tắt: `AP_ALWAYS=0` rồi reboot.

```bash
cd armbian/wifi-setup && sudo bash install.sh        # cài + enable service
sudo systemctl stop ego-wifi-setup; sudo ego-wifi-setup --force   # bật hotspot ngay
ego-wifi-setup --status                                # trạng thái wifi
journalctl -u ego-wifi-setup -f                         # log
```

## Quy tắc an toàn

- GP21 (STROBE) và GP26 (ADC0) **luôn là input**.
- Chưa giả định STROBE ≤ 3,3 V cho tới khi GĐ2 đo xong.

## Giả định chưa kiểm chứng

- Board clone dùng flash 2 MB, LED ở GP25 (`rpipico`).
- Các script Armbian chưa chạy trên máy thật.
