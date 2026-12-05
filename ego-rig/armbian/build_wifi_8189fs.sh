#!/usr/bin/env bash
# Build + cài driver wifi RTL8189FTV (X96W, SDIO 024C:F179) cho kernel ophub hiện tại.
# Chạy trên box, cần git/gcc/make và linux-headers của kernel đang chạy:
#   sudo bash build_wifi_8189fs.sh /path/to/rtl8189fs-ophub-cfg80211.patch
# Bản vá: kernel ophub 6.18.63 backport API cfg80211 của 7.x (ops nhận wireless_dev,
# key_type enum, cookie truyền theo giá trị) -> bật các nhánh 7.x của driver.
set -euo pipefail
PATCH="$(readlink -f "${1:-rtl8189fs-ophub-cfg80211.patch}")"
SRC=/usr/src/wifi/rtl8189fs
KVER="$(uname -r)"
mkdir -p /usr/src/wifi
[ -d "$SRC/.git" ] || git clone --depth 1 -b rtl8189fs https://github.com/jwrdegoede/rtl8189ES_linux.git "$SRC"
cd "$SRC"
git checkout -- . && git apply "$PATCH"
make ARCH=arm64 KSRC="/lib/modules/$KVER/build" -j"$(nproc)"
install -D -m644 8189fs.ko "/lib/modules/$KVER/updates/8189fs.ko"
depmod -a
echo 8189fs > /etc/modules-load.d/8189fs.conf
printf "# ego-rig: RTL8189FTV (X96W)\noptions 8189fs rtw_drv_log_level=1 rtw_power_mgnt=0 rtw_ips_mode=0\n" > /etc/modprobe.d/8189fs.conf
modprobe -r 8189fs 2>/dev/null || true
modprobe 8189fs
ip -br link | grep wl
