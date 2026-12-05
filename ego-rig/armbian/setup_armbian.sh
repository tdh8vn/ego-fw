#!/usr/bin/env bash
# CŨ (viết cho box x86, không dùng nữa) — box X96W dùng armbian/deploy/install.sh.
# CHƯA chạy thử trên máy thật. Chạy với: sudo bash setup_armbian.sh <user>
set -euo pipefail
USER_NAME="${1:-${SUDO_USER:-$USER}}"

apt-get update
apt-get install -y python3 python3-venv python3-pip python3-serial python3-numpy python3-opencv \
                   v4l-utils ffmpeg usbutils chrony

# Quyền truy cập serial + camera
usermod -aG dialout,video "$USER_NAME"

# Pico (VID 2e8a) -> /dev/pico, và không cho ModemManager chiếm cổng
cat >/etc/udev/rules.d/99-ego-rig-pico.rules <<'EOF'
SUBSYSTEM=="tty", ATTRS{idVendor}=="2e8a", SYMLINK+="pico", MODE="0660", GROUP="dialout", ENV{ID_MM_DEVICE_IGNORE}="1"
EOF
udevadm control --reload-rules && udevadm trigger

# Không cho máy ngủ khi đang ghi
systemctl mask sleep.target suspend.target hibernate.target hybrid-sleep.target

echo "Xong. Đăng xuất/đăng nhập lại để nhận nhóm dialout/video."
echo "Gợi ý: tắt USB autosuspend bằng cách thêm 'usbcore.autosuspend=-1' vào dòng lệnh kernel."
