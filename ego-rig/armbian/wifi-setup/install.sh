#!/usr/bin/env bash
# Cài ego-wifi-setup lên box. Chạy trong thư mục wifi-setup:  sudo bash install.sh
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"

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

# Interface AP không để NetworkManager quản lý (tránh NM/wpa_supplicant giành lại)
AP_IFACE="$(sed -n 's/^AP_IFACE=//p' /etc/ego-wifi-setup.conf | tr -d '"'"'"' ')"
STA_IFACE="$(sed -n 's/^STA_IFACE=//p' /etc/ego-wifi-setup.conf | tr -d '"'"'"' ')"
if [ -n "$AP_IFACE" ] && [ "$AP_IFACE" != "$STA_IFACE" ]; then
  printf '[keyfile]\nunmanaged-devices=interface-name:%s\n' "$AP_IFACE" \
    > /etc/NetworkManager/conf.d/90-ego-wifi-setup.conf
  nmcli general reload conf 2>/dev/null || systemctl reload NetworkManager || true
fi

systemctl daemon-reload
systemctl enable ego-wifi-setup.service
echo "Đã cài. Lần khởi động sau sẽ tự chạy."
echo "  Bật hotspot ngay:   sudo systemctl stop ego-wifi-setup; sudo ego-wifi-setup --force"
echo "  Xem log:            journalctl -u ego-wifi-setup -f"
