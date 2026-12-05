#!/usr/bin/env bash
# Cài ego-wifi-setup lên box. Chạy trong thư mục wifi-setup:  sudo bash install.sh
#   sudo bash install.sh --ap EgoRig-01   + bật hotspot LUÔN BẬT tên EgoRig-01, captive -> trang xem :8080
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
AP_NAME=""
[ "${1:-}" = "--ap" ] && AP_NAME="${2:?thiếu tên hotspot, vd EgoRig-01}"

if ! command -v hostapd >/dev/null || ! command -v dnsmasq >/dev/null; then
  apt-get update
  DEBIAN_FRONTEND=noninteractive apt-get install -y hostapd dnsmasq-base iw
fi
# hostapd chỉ được gọi bởi tool, không chạy như service riêng
systemctl disable --now hostapd 2>/dev/null || true

install -D -m755 ego_wifi_setup.py /opt/ego-wifi-setup/ego_wifi_setup.py
[ -f /etc/ego-wifi-setup.conf ] || install -m600 ego-wifi-setup.conf /etc/ego-wifi-setup.conf
install -m644 ego-wifi-setup.service /etc/systemd/system/ego-wifi-setup.service
ln -sf /opt/ego-wifi-setup/ego_wifi_setup.py /usr/local/sbin/ego-wifi-setup
sed -i 's/\r$//' /etc/ego-wifi-setup.conf

setconf() {   # setconf KEY VALUE: sửa dòng KEY= có sẵn, chưa có thì thêm cuối file
  if grep -q "^$1=" /etc/ego-wifi-setup.conf; then sed -i "s|^$1=.*|$1=$2|" /etc/ego-wifi-setup.conf
  else echo "$1=$2" >> /etc/ego-wifi-setup.conf; fi
}
if [ -n "$AP_NAME" ]; then
  AP_IP="$(sed -n 's/^AP_IP=//p' /etc/ego-wifi-setup.conf | tr -d '"'"'"' ')"
  setconf AP_SSID "$AP_NAME"
  setconf AP_ALWAYS 1
  setconf CAPTIVE_URL "http://${AP_IP:-10.42.0.1}:8080/"
  echo "Hotspot luôn bật: SSID=$AP_NAME, captive -> http://${AP_IP:-10.42.0.1}:8080/"
fi

# Interface AP không để NetworkManager quản lý (tránh NM/wpa_supplicant giành lại)
AP_IFACE="$(sed -n 's/^AP_IFACE=//p' /etc/ego-wifi-setup.conf | tr -d '"'"'"' ')"
STA_IFACE="$(sed -n 's/^STA_IFACE=//p' /etc/ego-wifi-setup.conf | tr -d '"'"'"' ')"
if [ -n "$AP_IFACE" ] && [ "$AP_IFACE" != "$STA_IFACE" ]; then
  printf '[keyfile]\nunmanaged-devices=interface-name:%s\n' "$AP_IFACE" \
    > /etc/NetworkManager/conf.d/90-ego-wifi-setup.conf
  nmcli general reload conf 2>/dev/null || systemctl reload NetworkManager || true
fi

sync   # box từng sập ngay sau khi cài -> file mới cài thành 0 byte
systemctl daemon-reload
systemctl enable ego-wifi-setup.service
[ -n "$AP_NAME" ] && systemctl restart ego-wifi-setup.service
echo "Đã cài. Lần khởi động sau sẽ tự chạy."
echo "  Bật hotspot ngay:   sudo systemctl stop ego-wifi-setup; sudo ego-wifi-setup --force"
echo "  Xem log:            journalctl -u ego-wifi-setup -f"
