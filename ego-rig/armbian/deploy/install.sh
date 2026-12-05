#!/usr/bin/env bash
# Cài toàn bộ phần mềm EGO-RIG lên 1 TV box X96W mới (Armbian ophub, ARM64). Chạy trên box, quyền root,
# trong thư mục đã giải nén gói ego-box-bundle_*.tar.gz:
#
#   bash install.sh                    cài tất cả (gói apt, driver wifi, Pico, thẻ SD, recorder, wifi-setup)
#   bash install.sh --hostname ego-02  như trên + đổi tên máy (nên đặt khác nhau giữa các box)
#   bash install.sh --hostname ego-02 --ap EgoRig-02   + hotspot LUÔN BẬT EgoRig-02 (quét QR xem camera)
#   bash install.sh --check            CHỈ KIỂM TRA, không thay đổi gì (chạy trước và sau khi cài)
#
# Tùy chọn: --no-apt (không apt-get, box không có mạng; khi đó dùng debs/ nếu có)
#           --no-wifi (bỏ driver 8189fs + wifi-setup)   --no-ssh-keys (không thêm khóa SSH của gói)
#           --no-start (cài nhưng không khởi động ego-recorder ngay)
# Chạy lại nhiều lần được: không ghi đè /etc/ego-recorder.conf, /etc/ego-wifi-setup.conf đã có.
set -uo pipefail
cd "$(dirname "$(readlink -f "$0")")"

CHECK=0 APT=1 WIFI=1 KEYS=1 START=1 NEWHOST="" APNAME=""
while [ $# -gt 0 ]; do
  case "$1" in
    --check) CHECK=1 ;; --no-apt) APT=0 ;; --no-wifi) WIFI=0 ;; --no-ssh-keys) KEYS=0 ;; --no-start) START=0 ;;
    --hostname) NEWHOST="${2:?thiếu tên}"; shift ;;
    --ap) APNAME="${2:?thiếu tên hotspot}"; shift ;;
    -h|--help) sed -n '2,14p' "$0"; exit 0 ;;
    *) echo "Tùy chọn lạ: $1"; exit 2 ;;
  esac; shift
done

KVER="$(uname -r)"
KO="driver/8189fs-$KVER.ko"
PKGS="python3 python3-serial python3-numpy python3-opencv v4l-utils usbutils chrony dosfstools hostapd dnsmasq-base iw"
ok()   { echo "  [OK]   $*"; }
bad()  { echo "  [THIẾU] $*"; NBAD=$((NBAD+1)); }
warn() { echo "  [CHÚ Ý] $*"; }
step() { echo; echo "== $*"; }

check() {
  NBAD=0
  step "Kiểm tra box ($(cat /proc/device-tree/model 2>/dev/null | tr -d '\0'), $(uname -m), kernel $KVER)"
  [ "$(uname -m)" = aarch64 ] && ok "ARM64" || bad "không phải aarch64"
  [ -f "$KO" ] && ok "gói có driver wifi đúng kernel $KVER" \
    || warn "gói KHÔNG có driver cho kernel $KVER (chỉ có: $(ls driver/*.ko 2>/dev/null | xargs -n1 basename | tr '\n' ' ')) -> phải build lại"
  grep -qi 0xf179 /sys/bus/sdio/devices/*/device 2>/dev/null && ok "chip wifi RTL8189FTV (SDIO 024c:f179)" \
    || warn "không thấy chip RTL8189FTV -> box khác đời, driver 8189fs có thể không dùng được"
  local miss=""; for p in $PKGS; do dpkg -s "$p" >/dev/null 2>&1 || miss="$miss $p"; done
  [ -z "$miss" ] && ok "gói apt đủ" || bad "gói apt:$miss"
  if [ "$WIFI" = 1 ]; then
    lsmod | grep -q '^8189fs ' && ok "driver 8189fs đang chạy ($(ip -br link | awk '/^wlan/{print $1}' | tr '\n' ' '))" || bad "driver 8189fs chưa nạp"
    systemctl is-enabled ego-wifi-setup >/dev/null 2>&1 && ok "ego-wifi-setup enabled ($(systemctl is-active ego-wifi-setup))" || bad "ego-wifi-setup"
  fi
  [ -f /etc/udev/rules.d/99-ego-rig-pico.rules ] && ok "udev Pico -> /dev/pico" || bad "udev Pico"
  [ -f /etc/udev/rules.d/99-ego-rig-sd.rules ] && [ -x /usr/local/sbin/ego-sd ] && ok "thẻ SD (udev + ego-sd)" || bad "thẻ SD"
  systemctl is-enabled ego-recorder >/dev/null 2>&1 && ok "ego-recorder enabled ($(systemctl is-active ego-recorder))" || bad "ego-recorder"
  for f in recorder.py autorec.py live_view.py v4l2cap.py pico_proto.py; do
    [ -f /opt/ego-rig/host/$f ] || { bad "/opt/ego-rig/host/$f"; continue; }
    [ -f host/$f ] && ! cmp -s host/$f /opt/ego-rig/host/$f && warn "/opt/ego-rig/host/$f khác bản trong gói"
  done
  python3 -c 'import serial, numpy, cv2' 2>/dev/null && ok "python3: serial numpy cv2" || bad "python3 thiếu module"
  [ "$(systemctl is-enabled sleep.target 2>/dev/null)" = masked ] && ok "đã chặn ngủ" || bad "chưa chặn sleep/suspend"
  [ -e /dev/egocam ] && ok "camera /dev/egocam" || warn "chưa thấy camera /dev/egocam (udev 99-ego-rig-cam.rules)"
  [ -e /dev/pico ] && ok "Pico /dev/pico" || warn "chưa thấy Pico /dev/pico"
  echo "  Tên máy: $(hostname)   IP: $(hostname -I 2>/dev/null)"
  echo "  Đĩa /: $(df -h / | awk 'NR==2{print $4" trống / "$2}')"
  echo; [ "$NBAD" = 0 ] && echo "KẾT QUẢ: đủ." || echo "KẾT QUẢ: thiếu $NBAD mục."
}

if [ "$CHECK" = 1 ]; then check; exit 0; fi
[ "$(id -u)" = 0 ] || { echo "Cần chạy bằng root"; exit 1; }
[ "$(uname -m)" = aarch64 ] || { echo "Gói này cho box ARM64 (aarch64), máy này là $(uname -m)"; exit 1; }
set -e

step "1. Gói hệ thống"
if ls debs/*.deb >/dev/null 2>&1; then
  echo "Cài từ debs/ (offline)"; dpkg -i debs/*.deb || true
fi
miss=""; for p in $PKGS; do dpkg -s "$p" >/dev/null 2>&1 || miss="$miss $p"; done
if [ -n "$miss" ]; then
  if [ "$APT" = 1 ]; then apt-get update && DEBIAN_FRONTEND=noninteractive apt-get install -y $miss
  else warn "thiếu gói:$miss (đã chọn --no-apt)"; fi
else ok "đủ gói"; fi

if [ "$WIFI" = 1 ]; then
  step "2. Driver wifi RTL8189FTV (8189fs)"
  if [ -f "$KO" ] && [ "$(modinfo -F vermagic "$KO" | awk '{print $1}')" = "$KVER" ]; then
    install -D -m644 "$KO" "/lib/modules/$KVER/updates/8189fs.ko"
    depmod -a
  elif [ -d "/lib/modules/$KVER/build" ] && command -v git >/dev/null && command -v make >/dev/null; then
    warn "gói không có driver cho kernel $KVER -> build từ mã nguồn (cần mạng để git clone, ~10 phút)"
    bash armbian/build_wifi_8189fs.sh armbian/rtl8189fs-ophub-cfg80211.patch
  else
    warn "KHÔNG cài được driver wifi: gói chỉ có driver cho $(ls driver/ | tr '\n' ' '), box chạy $KVER và không có linux-headers."
    warn "Cách sửa: dùng đúng ảnh Armbian của box gốc (kernel 6.18.63-ophub) hoặc cài linux-headers rồi chạy lại."
  fi
  if [ -f "/lib/modules/$KVER/updates/8189fs.ko" ]; then
    echo 8189fs > /etc/modules-load.d/8189fs.conf
    printf "# ego-rig: RTL8189FTV (X96W)\noptions 8189fs rtw_drv_log_level=1 rtw_power_mgnt=0 rtw_ips_mode=0\n" > /etc/modprobe.d/8189fs.conf
    lsmod | grep -q '^8189fs ' || modprobe 8189fs || warn "modprobe 8189fs lỗi (xem dmesg)"
    sleep 2; ip -br link | grep wl || true
  fi
fi

step "3. Pico (/dev/pico), chặn ngủ"
install -m644 armbian/99-ego-rig-pico.rules /etc/udev/rules.d/99-ego-rig-pico.rules
systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target >/dev/null
udevadm control --reload-rules && udevadm trigger --subsystem-match=tty || true

if [ "$KEYS" = 1 ] && [ -s ssh/authorized_keys ]; then
  step "4. Khóa SSH (thêm khóa còn thiếu, không xóa khóa có sẵn)"
  install -d -m700 /root/.ssh; touch /root/.ssh/authorized_keys; chmod 600 /root/.ssh/authorized_keys
  while IFS= read -r k; do
    if [ -n "$k" ] && ! grep -qxF "$k" /root/.ssh/authorized_keys; then
      echo "$k" >> /root/.ssh/authorized_keys; echo "  + ${k##* }"
    fi
  done < ssh/authorized_keys
  ok "$(wc -l < /root/.ssh/authorized_keys) khóa"
fi

if [ -n "$NEWHOST" ]; then
  step "5. Tên máy -> $NEWHOST"
  OLD="$(hostname)"; hostnamectl set-hostname "$NEWHOST"
  sed -i "s/^127\.0\.1\.1\s.*/127.0.1.1   $NEWHOST/" /etc/hosts
  sed -i "s/\b$OLD\b/$NEWHOST/g; s/^::1 .*/::1         localhost $NEWHOST ip6-localhost ip6-loopback/" /etc/hosts
fi

step "6. Recorder + thẻ SD + trang xem (install_recorder.sh)"
bash armbian/install_recorder.sh
[ "$START" = 1 ] || { systemctl stop ego-recorder; echo "  (--no-start: đã dừng ego-recorder, lần bật sau tự chạy)"; }

if [ "$WIFI" = 1 ]; then
  step "7. Hotspot cấu hình wifi (ego-wifi-setup)"
  if [ -n "$APNAME" ]; then bash armbian/wifi-setup/install.sh --ap "$APNAME"
  else bash armbian/wifi-setup/install.sh; fi
fi

set +e
check
cat <<EOF

Xong. Box mới chưa có wifi nhà: khởi động lại -> sau ~60 s box phát hotspot EgoRig-Setup-XXXX
(mật khẩu trong /etc/ego-wifi-setup.conf) -> điện thoại nối vào, chọn wifi + gõ mật khẩu.
Log: journalctl -u ego-recorder -f    Thẻ SD: ego-sd status | ego-sd eject    Xem góc: http://<IP>:8080
EOF
