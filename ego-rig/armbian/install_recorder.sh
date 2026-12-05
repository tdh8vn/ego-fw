#!/bin/bash
# Cài tự ghi khi bật box. Chạy trên box (root), từ thư mục gốc repo đã chép lên: bash armbian/install_recorder.sh
set -e
cd "$(dirname "$0")/.."
install -d /opt/ego-rig/host
for f in recorder.py autorec.py live_view.py v4l2cap.py pico_proto.py pico_dump.py align.py export_kalibr.py \
         calib_rec.py focus_server.py; do
  sed 's/\r$//' host/$f > /opt/ego-rig/host/$f
done
# hiệu chỉnh Kalibr theo board_id Pico (chỉ có trong gói make_bundle.sh: calib/<16 hex>/) -> /opt/ego-rig/calib/
for d in calib/*/; do
  b="$(basename "$d")"; [[ "$b" =~ ^[0-9a-f]{16}$ ]] || continue
  install -d "/opt/ego-rig/calib/$b" && cp -f "$d"* "/opt/ego-rig/calib/$b/" && echo "Hiệu chỉnh: /opt/ego-rig/calib/$b"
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
# chống treo (2026-12-05): watchdog daemon (có sẵn trong Armbian, giữ /dev/watchdog) gọi ego-watchdog-test: đang ghi mà
# 120 s không có khung mới -> khởi động lại box. journald đẩy log xuống đĩa 30 s/lần (còn log khi treo/mất điện).
sed 's/\r$//' armbian/ego-watchdog-test > /usr/local/sbin/ego-watchdog-test && chmod 755 /usr/local/sbin/ego-watchdog-test
if [ -f /etc/watchdog.conf ]; then
  sed -i 's/\r$//; /^test-binary/d; /^test-timeout/d' /etc/watchdog.conf
  printf 'test-binary\t\t= /usr/local/sbin/ego-watchdog-test\ntest-timeout\t\t= 60\n' >> /etc/watchdog.conf
  systemctl enable watchdog >/dev/null 2>&1 || true
  systemctl restart watchdog || true
else
  echo "CẢNH BÁO: không có watchdog daemon (apt install watchdog) — box treo sẽ không tự khởi động lại"
fi
# tắt dịch vụ không dùng (2026-12-05): trang xem 8080 (debug), bluetooth, NFS (rpcbind), tự cập nhật, vnstat, LLMNR
sed -i 's/^PREVIEW_PORT=.*/PREVIEW_PORT=0/' /etc/ego-recorder.conf
for s in bluetooth.service hciuart.service rpcbind.service rpcbind.socket nfs-blkmap.service unattended-upgrades.service vnstat.service; do systemctl disable --now "$s" >/dev/null 2>&1 || true; systemctl mask "$s" >/dev/null 2>&1 || true; done
# cron armbian-truncate-logs (15 phút/lần) tắt (2026-12-05): chỉ có ích khi /var/log trên RAM (armbian-ramlog); box này
# /var/log trên eMMC, journald giới hạn 20M. Nó gọi journalctl --relinquish-var + logrotate giữa lúc ghi (lần sập 25 phút trùng lúc chạy).
if [ -f /etc/cron.d/armbian-truncate-logs ] && ! mountpoint -q /var/log; then
  sed -i 's/^\([^#]\)/#\1/' /etc/cron.d/armbian-truncate-logs
fi
# không dò tên LLMNR (cổng 5355)
install -d /etc/systemd/resolved.conf.d && printf "[Resolve]\nLLMNR=no\n" > /etc/systemd/resolved.conf.d/ego-no-llmnr.conf
systemctl restart systemd-resolved || true
install -d /etc/systemd/journald.conf.d
sed 's/\r$//' armbian/systemd/ego-journald.conf > /etc/systemd/journald.conf.d/ego-journald.conf
systemctl restart systemd-journald
systemctl daemon-reload
systemctl enable ego-recorder
systemctl restart ego-recorder
udevadm trigger --action=add --subsystem-match=block
echo "Đã cài. Xem log: journalctl -u ego-recorder -f   Thẻ SD: ego-sd status | ego-sd eject"
