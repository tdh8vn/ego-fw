# Gói cài box EGO-RIG (deploy sang box X96W khác)

Gói `ego-box-bundle_<ngày>.tar.gz` chứa mọi thứ chạy trên box gốc:

| Thành phần | Cài vào | Ghi chú |
|---|---|---|
| Driver wifi RTL8189FTV `driver/8189fs-<kernel>.ko` | `/lib/modules/<kernel>/updates/`, `/etc/modules-load.d/8189fs.conf`, `/etc/modprobe.d/8189fs.conf` | build sẵn cho **6.18.63-ophub**; kernel khác → tự build từ mã nguồn (cần linux-headers + mạng) |
| Recorder `host/*.py` | `/opt/ego-rig/host/` | service `ego-recorder`, cấu hình `/etc/ego-recorder.conf` (không ghi đè nếu đã có) |
| Thẻ SD thay nóng | `/etc/udev/rules.d/99-ego-rig-sd.rules`, `ego-sd@.service`, `/usr/local/sbin/ego-sd` | |
| Pico | `/etc/udev/rules.d/99-ego-rig-pico.rules` → `/dev/pico` | |
| Trang xem góc camera | trong recorder, cổng 8080 | |
| Hotspot cấu hình wifi | `/opt/ego-wifi-setup/`, service `ego-wifi-setup`, `/etc/ego-wifi-setup.conf` (file mẫu) | cần `hostapd dnsmasq-base iw` |
| Gói apt | python3-serial/numpy/opencv, v4l-utils, usbutils, chrony, dosfstools, hostapd, dnsmasq-base, iw | cần mạng (ethernet) lần đầu |
| Khóa SSH **công khai** `ssh/authorized_keys` | thêm vào `/root/.ssh/authorized_keys` | để PC vào box mới bằng khóa |
| Chặn ngủ | `systemctl mask sleep/suspend/...` | |

Không có trong gói: mật khẩu wifi nhà, file `/etc/ego-wifi-setup.conf` của box gốc, dữ liệu ghi.

## Tạo gói (trên PC, Git Bash)

```bash
cd ego-rig
bash armbian/deploy/make_bundle.sh --box 192.168.50.40   # lấy driver + khóa SSH từ box gốc
# hoặc không cần box gốc: bash armbian/deploy/make_bundle.sh  (dùng armbian/driver/, khóa ~/.ssh/id_ed25519.pub)
```
Ra `deliverables/ego-box-bundle_<ngày>.tar.gz` (+ `.sha256`).

## Cài lên box mới

1. Ghi **cùng ảnh Armbian ophub** như box gốc (kernel `6.18.63-ophub`, dtb `meson-gxl-s905w-x96w.dtb`) — khác
   kernel thì driver wifi build sẵn không dùng được. Cắm ethernet (box mới chưa có driver wifi).
2. Lần đầu người dùng tự đăng nhập (đặt mật khẩu root theo Armbian), rồi chép gói lên (scp hoặc USB):
   ```bash
   scp deliverables/ego-box-bundle_<ngày>.tar.gz root@<IP>:/root/
   ssh root@<IP>
   cd /root && tar xzf ego-box-bundle_<ngày>.tar.gz && cd ego-box-bundle_<ngày>
   sha256sum -c SHA256SUMS --quiet && bash install.sh --check     # xem thiếu gì, không đổi gì
   bash install.sh --hostname ego-02                               # cài
   ```
3. Khởi động lại. Không có wifi đã lưu → sau ~60 s box phát `EgoRig-Setup-XXXX` → điện thoại nối vào, chọn wifi.
4. Kiểm tra lại: `bash install.sh --check` → "KẾT QUẢ: đủ."

Tùy chọn `install.sh`: `--no-apt` (không mạng; bỏ file `.deb` vào `debs/` để cài offline), `--no-wifi`,
`--no-ssh-keys`, `--no-start`. Chạy lại nhiều lần được.

## Khi cập nhật code

Sửa trong repo → chạy lại `make_bundle.sh` → trên box: giải nén bản mới, `bash install.sh` (giữ cấu hình cũ).
Chỉ cập nhật recorder trên 1 box: chép `host/` + `armbian/` rồi `bash armbian/install_recorder.sh` như trước.
