#!/usr/bin/env bash
# Đóng gói phần mềm box (driver wifi, service, recorder, cấu hình mẫu) thành 1 file để cài sang box khác.
# Chạy trên PC (Git Bash) từ bất kỳ đâu:
#   bash armbian/deploy/make_bundle.sh                 dùng driver trong armbian/driver/
#   bash armbian/deploy/make_bundle.sh --box 192.168.50.40
#        lấy thêm từ box gốc: driver 8189fs.ko đang chạy (nếu khác) + khóa SSH công khai (authorized_keys)
# Ra: deliverables/ego-box-bundle_<ngày>.tar.gz  (+ .sha256)
# KHÔNG đóng gói: mật khẩu wifi, /etc/ego-wifi-setup.conf của box (dùng file mẫu trong repo), dữ liệu ghi.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
BOX=""
while [ $# -gt 0 ]; do case "$1" in --box) BOX="${2:?}"; shift ;; *) echo "Tùy chọn lạ: $1"; exit 2 ;; esac; shift; done

NAME="ego-box-bundle_$(date +%Y%m%d)"
STAGE="$(mktemp -d)/$NAME"
mkdir -p "$STAGE"/{host,armbian/wifi-setup,armbian/systemd,driver,ssh}
lf() { sed 's/\r$//' "$1" > "$2"; }   # box cần LF

# Mã chạy trên box (danh sách giống install_recorder.sh)
for f in recorder.py autorec.py live_view.py v4l2cap.py pico_proto.py pico_dump.py align.py export_kalibr.py \
         calib_rec.py focus_server.py; do
  lf "$ROOT/host/$f" "$STAGE/host/$f"
done
for f in install_recorder.sh ego-recorder.conf ego-recorder.service ego-sd ego-sd@.service 99-ego-rig-sd.rules 99-ego-rig-cam.rules \
         99-ego-rig-pico.rules build_wifi_8189fs.sh rtl8189fs-ophub-cfg80211.patch check_box.sh ego-watchdog-test \
         systemd/ego-journald.conf; do
  lf "$ROOT/armbian/$f" "$STAGE/armbian/$f"
done
for f in install.sh ego_wifi_setup.py ego-wifi-setup.service ego-wifi-setup.conf; do
  lf "$ROOT/armbian/wifi-setup/$f" "$STAGE/armbian/wifi-setup/$f"
done
lf "$ROOT/armbian/deploy/install.sh" "$STAGE/install.sh"
# Hiệu chỉnh Kalibr theo board_id Pico (calib/boards.txt) -> calib/<board_id>/ trong gói
while read -r bid name cc ic; do
  case "$bid" in ''|\#*) continue ;; esac
  bid="$(echo "$bid" | tr 'A-F' 'a-f')"; mkdir -p "$STAGE/calib/$bid"
  lf "$ROOT/calib/$cc" "$STAGE/calib/$bid/camchain.yaml"
  [ "$ic" != "-" ] && lf "$ROOT/calib/$ic" "$STAGE/calib/$bid/camchain-imucam.yaml"
  printf 'bo: %s\nboard_id: %s\nstereo: calib/%s\nimucam: calib/%s\n' "$name" "$bid" "$cc" "$ic" > "$STAGE/calib/$bid/INFO.txt"
  echo "Hiệu chỉnh: $name ($bid)"
done < <(sed 's/\r$//' "$ROOT/calib/boards.txt")
lf "$ROOT/armbian/deploy/README.md" "$STAGE/README.md"
cp "$ROOT"/armbian/driver/*.ko "$STAGE/driver/"

if [ -n "$BOX" ]; then
  SSH="ssh -o BatchMode=yes -o ConnectTimeout=8 root@$BOX"
  KVER="$($SSH uname -r)"
  scp -q -o BatchMode=yes "root@$BOX:/lib/modules/$KVER/updates/8189fs.ko" "$STAGE/driver/8189fs-$KVER.ko"
  if ! cmp -s "$STAGE/driver/8189fs-$KVER.ko" "$ROOT/armbian/driver/8189fs-$KVER.ko" 2>/dev/null; then
    cp "$STAGE/driver/8189fs-$KVER.ko" "$ROOT/armbian/driver/"; echo "Driver $KVER mới -> đã lưu vào armbian/driver/"
  fi
  $SSH 'grep -E "^(ssh|ecdsa)-" /root/.ssh/authorized_keys' > "$STAGE/ssh/authorized_keys"
  echo "Khóa SSH công khai: $(wc -l < "$STAGE/ssh/authorized_keys")"
fi
[ -s "$STAGE/ssh/authorized_keys" ] || for k in "$HOME"/.ssh/id_ed25519.pub "$HOME"/.ssh/id_rsa.pub; do
  [ -f "$k" ] && lf "$k" "$STAGE/ssh/authorized_keys" && echo "Khóa SSH công khai: $k" && break
done

cat > "$STAGE/VERSION" <<EOF
$NAME
tạo lúc: $(date '+%Y-%m-%d %H:%M')
driver: $(cd "$STAGE/driver" && ls *.ko | tr '\n' ' ')
EOF
(cd "$STAGE" && find . -type f ! -name SHA256SUMS | sort | xargs sha256sum > SHA256SUMS)

OUT="$ROOT/deliverables/$NAME.tar.gz"
tar -C "$(dirname "$STAGE")" -czf "$OUT" "$NAME"
(cd "$ROOT/deliverables" && sha256sum "$NAME.tar.gz" > "$NAME.tar.gz.sha256")
rm -rf "$(dirname "$STAGE")"
echo "Gói: $OUT ($(du -h "$OUT" | cut -f1))"
echo "Cài lên box mới:"
echo "  scp $OUT root@<IP box mới>:/root/"
echo "  ssh root@<IP box mới> 'cd /root && tar xzf $NAME.tar.gz && bash $NAME/install.sh --hostname ego-02'"
