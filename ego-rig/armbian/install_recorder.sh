#!/bin/bash
# Cài tự ghi khi bật box. Chạy trên box (root), từ thư mục gốc repo đã chép lên: bash armbian/install_recorder.sh
set -e
cd "$(dirname "$0")/.."
install -d /opt/ego-rig/host
for f in recorder.py autorec.py live_view.py v4l2cap.py pico_proto.py pico_dump.py align.py export_kalibr.py \
         calib_rec.py focus_server.py; do
  sed 's/\r$//' host/$f > /opt/ego-rig/host/$f
done
[ -f /etc/ego-recorder.conf ] || sed 's/\r$//' armbian/ego-recorder.conf > /etc/ego-recorder.conf
sed 's/\r$//' armbian/ego-recorder.service > /etc/systemd/system/ego-recorder.service
# thẻ SD: tự gắn khi cắm (udev -> ego-sd@.service), lệnh ego-sd eject để tháo an toàn
sed 's/\r$//' armbian/ego-sd > /usr/local/sbin/ego-sd && chmod 755 /usr/local/sbin/ego-sd
sed 's/\r$//' armbian/ego-sd@.service > /etc/systemd/system/ego-sd@.service
sed 's/\r$//' armbian/99-ego-rig-sd.rules > /etc/udev/rules.d/99-ego-rig-sd.rules
mkdir -p /media/sd
grep -q '^USE_SD=' /etc/ego-recorder.conf || sed -n '/^# Thẻ SD:/,/^SD_DIR=/p' armbian/ego-recorder.conf | sed 's/\r$//' >> /etc/ego-recorder.conf
grep -q '^ROTATE_SD=' /etc/ego-recorder.conf || sed -n '/^# Thẻ SD (thay thẻ/,/^ALARM_MIN=/p' armbian/ego-recorder.conf | sed 's/\r$//' >> /etc/ego-recorder.conf
grep -q '^PREVIEW_PORT=' /etc/ego-recorder.conf || sed -n '/^# Trang xem/,/^PREVIEW_PORT=/p' armbian/ego-recorder.conf | sed 's/\r$//' >> /etc/ego-recorder.conf
# camera -> /dev/egocam (tên cố định; /dev/videoN đổi khi camera rớt USB lúc khởi động). Cấu hình cũ dùng video1 thì đổi.
sed 's/\r$//' armbian/99-ego-rig-cam.rules > /etc/udev/rules.d/99-ego-rig-cam.rules
sed -i 's/\r$//; s#^VIDEO=/dev/video1$#VIDEO=/dev/egocam#' /etc/ego-recorder.conf
udevadm control --reload
udevadm trigger --action=add --subsystem-match=video4linux
systemctl daemon-reload
systemctl enable ego-recorder
systemctl restart ego-recorder
udevadm trigger --action=add --subsystem-match=block
echo "Đã cài. Xem log: journalctl -u ego-recorder -f   Thẻ SD: ego-sd status | ego-sd eject"
