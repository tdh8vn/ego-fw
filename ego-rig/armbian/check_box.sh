#!/usr/bin/env bash
# Thu thập thông tin TV box để chọn cấu hình ghi. Chỉ đọc, không thay đổi gì.
# Chạy: bash check_box.sh > box_info.txt
echo "== OS ==";      cat /etc/os-release 2>/dev/null | head -4; uname -a
echo "== CPU ==";     lscpu | grep -E 'Model name|^CPU\(s\)|MHz' || true
echo "== RAM ==";     free -h
echo "== Disk ==";    lsblk -o NAME,SIZE,TYPE,TRAN,MOUNTPOINT,MODEL
echo "== USB tree =="; lsusb -t 2>/dev/null || echo "(cài usbutils)"
echo "== USB devs =="; lsusb 2>/dev/null
echo "== Video ==";   for d in /dev/video*; do [ -e "$d" ] && { echo "--- $d"; v4l2-ctl -d "$d" --info 2>/dev/null | head -5; }; done
echo "== Serial ==";  ls -l /dev/serial/by-id/ 2>/dev/null || echo "(không có)"
echo "== Time ==";    timedatectl 2>/dev/null | head -6
