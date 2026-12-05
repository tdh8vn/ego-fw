"""Tự ghi khi box bật nguồn (chạy bằng systemd: armbian/ego-recorder.service).

Vòng lặp:
  1. Cứu các phiên dở dang do mất điện lần trước (meta.json status=recording) -> giải mã pico.bin.
  2. Chờ camera (bắt buộc) và Pico (chờ thêm PICO_WAIT_S giây; không có thì vẫn ghi camera và ghi chú trong meta).
  3. Ghi từng đoạn SEGMENT_MIN phút vào <OUT>/<run>/seg000, seg001, ... NỐI LIỀN (camera không đóng giữa các đoạn,
     không hở khung). Mỗi đoạn là 1 phiên độc lập cho align.py.
  4. Dọn đĩa (ROTATE) khi còn trống < KEEP_FREE_GB, xóa từng ĐOẠN cũ nhất (không bao giờ xóa đoạn đang ghi):
       off        không tự xóa; đĩa < MIN_FREE_GB thì dừng ghi và chờ.
       offloaded  chỉ xóa đoạn ĐÃ CHÉP ra máy tính (có file .offloaded do host/offload.py tạo).
       always     như camera hành trình: xóa đoạn đã chép trước, hết thì xóa đoạn cũ nhất dù chưa chép.
  5. Rút camera/Pico: kết thúc đoạn, quay lại bước 2.
  6. Thẻ SD (USE_SD=1): thẻ gắn ở SD_MOUNT (armbian/ego-sd, tự gắn khi cắm) -> ghi vào SD_MOUNT/SD_DIR, không có thẻ
     thì ghi eMMC (OUT). Cắm thẻ / `ego-sd eject` / rút thẻ: chuyển nơi lưu NGAY giữa chừng, nối liền như chia đoạn
     (đoạn mới bắt đầu ở nơi lưu mới, camera không đóng). Rút thẻ không eject: mất vài giây cuối trên thẻ.
     Thẻ dùng ROTATE_SD (mặc định off = không bao giờ xóa trên thẻ, kiểu THAY THẺ khi đầy); thẻ còn < MIN_FREE_GB
     -> chuyển sang ghi tạm eMMC.
  7. Cảnh báo dung lượng (StorageAlert, ~2 s/lần): số phút ghi còn lại theo tốc độ ghi thực tế; <= WARN_MIN -> warn,
     <= ALARM_MIN / thẻ đầy / không có thẻ -> alarm. Hiện trên trang xem 8080 và ghi log khi đổi mức.
Dừng: `systemctl stop ego-recorder` (kết thúc đoạn đang ghi gọn gàng) hoặc rút điện (mất ~10 s cuối).

Cấu hình: /etc/ego-recorder.conf (biến môi trường, xem armbian/ego-recorder.conf).
"""
import glob
import json
import os
import shutil
import signal
import sys
import threading
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import live_view  # noqa: E402
import recorder  # noqa: E402
from recorder import disable_autosuspend, free_gb, record, recover  # noqa: E402


def env(name, default, cast=str):
    v = os.environ.get(name, "").split("#")[0].strip()
    return cast(v) if v else default


def log(*a):
    print(*a, flush=True)          # journald gắn thời gian


def run_name(out):
    """Tên lần chạy. Box không có pin RTC: đồng hồ có thể sai khi chưa có mạng -> thêm số thứ tự tăng dần."""
    nums = [int(os.path.basename(p)[:4]) for p in glob.glob(os.path.join(out, "[0-9][0-9][0-9][0-9]_*"))
            if os.path.basename(p)[:4].isdigit()]
    return f"{max(nums, default=-1) + 1:04d}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"


def recover_all(out):
    for mp in glob.glob(os.path.join(out, "**", "meta.json"), recursive=True):
        try:
            st = json.load(open(mp)).get("status")
        except (OSError, ValueError):
            st = "recording"
        if st == "recording":
            sdir = os.path.dirname(mp)
            try:
                m = recover(sdir)
                log(f"Cứu phiên dở dang {sdir}: {m.get('frames')} khung, Pico {m.get('pico_decoded')}")
            except Exception as e:  # noqa: BLE001
                log(f"Không cứu được {sdir}: {e!r}")


def segments(out):
    """Mọi đoạn đã xong (meta.json status done/recovered), cũ nhất trước: (đường dẫn, đã_chép)."""
    res = []
    for mp in sorted(glob.glob(os.path.join(out, "[0-9][0-9][0-9][0-9]_*", "seg[0-9][0-9][0-9]", "meta.json"))):
        try:
            st = json.load(open(mp)).get("status")
        except (OSError, ValueError):
            continue
        if st in ("done", "recovered"):
            d = os.path.dirname(mp)
            res.append((d, os.path.exists(os.path.join(d, ".offloaded"))))
    return res


_rot_warned = False


def rotate_disk(out, keep_free, mode):
    """Xóa đoạn cũ tới khi đĩa trống >= keep_free GB. Trả về số đoạn đã xóa."""
    if mode not in ("offloaded", "always") or free_gb(out) >= keep_free:
        return 0
    segs = segments(out)
    order = [(d, True) for d, off in segs if off] + ([(d, False) for d, off in segs if not off] if mode == "always" else [])
    n = 0
    for d, off in order:
        if free_gb(out) >= keep_free:
            break
        try:
            shutil.rmtree(d)
            n += 1
            run = os.path.dirname(d)
            log(f"ROTATE={mode}: xóa {d} ({'đã chép' if off else 'CHƯA chép'}), đĩa còn {free_gb(out):.2f} GB")
            if not glob.glob(os.path.join(run, "seg[0-9][0-9][0-9]")):
                shutil.rmtree(run, ignore_errors=True)
        except OSError as e:
            log(f"Không xóa được {d}: {e!r}")
    global _rot_warned
    if free_gb(out) < keep_free:
        if n or not _rot_warned:             # chỉ báo 1 lần cho tới khi có thay đổi
            log(f"ROTATE={mode}: hết đoạn được phép xóa, đĩa còn {free_gb(out):.2f} GB < {keep_free} GB")
        _rot_warned = True
    else:
        _rot_warned = False
    return n


SD_EJECT_FLAG = "/run/ego-sd/eject"     # do `ego-sd eject` tạo: thôi dùng thẻ để tháo an toàn
SD_BYPATH = "/dev/disk/by-path/platform-d0072000.mmc"   # khe SD của box (như armbian/99-ego-rig-sd.rules)


def card_in_slot():
    """Thẻ đang nằm trong khe (có thiết bị khối), dù đã gắn hay chưa."""
    return bool(glob.glob(SD_BYPATH + "*"))


def mount_of(path):
    """(mount_id, nguồn) của điểm gắn đúng bằng path trong /proc/self/mountinfo, không có thì None."""
    try:
        with open("/proc/self/mountinfo") as f:
            for ln in f:
                a = ln.split()
                if a[4] == path:
                    return a[0], a[a.index("-") + 2]
    except OSError:
        pass
    return None


class Storage:
    """Chọn nơi ghi: thẻ SD nếu đang gắn, ghi được, không có yêu cầu tháo và còn đủ chỗ; ngược lại eMMC."""

    def __init__(self, emmc, sd_mount, sd_dir, use_sd, keep_free, min_free, rotate, rotate_sd="off"):
        self.emmc, self.mnt = emmc, sd_mount
        self.sd = os.path.join(sd_mount, sd_dir)
        self.use_sd, self.keep_free, self.min_free = use_sd, keep_free, min_free
        self.rotate, self.rotate_sd = rotate, rotate_sd
        self.seen = None          # mount_id của thẻ đã cứu phiên dở / đã báo
        self.bad = None           # mount_id của thẻ không ghi được
        self.last = None

    def sd_ready(self):
        if not self.use_sd or os.path.exists(SD_EJECT_FLAG):
            return False
        m = mount_of(self.mnt)
        if not m or not os.path.exists(m[1]):
            self.seen = None
            return False
        if self.seen != m[0]:
            try:
                os.makedirs(self.sd, exist_ok=True)
                t = os.path.join(self.sd, ".ghi_thu")
                with open(t, "w") as f:
                    f.write("ok")
                os.remove(t)
            except OSError as e:
                log(f"Thẻ SD {m[1]} ở {self.mnt} không ghi được: {e!r} -> dùng eMMC")
                self.seen = m[0]
                self.bad = m[0]
                return False
            self.seen, self.bad = m[0], None
            log(f"Thấy thẻ SD {m[1]} -> {self.sd}, còn trống {free_gb(self.sd):.2f} GB")
            recover_all(self.sd)
        if self.bad == m[0]:
            return False
        try:
            rotate_disk(self.sd, self.keep_free, self.rotate_sd)
            return free_gb(self.sd) >= self.min_free
        except OSError:
            return False

    def pick(self):
        out = self.sd if self.sd_ready() else self.emmc
        if out != self.last:
            log(f"Nơi lưu: {'THẺ SD' if out == self.sd else 'eMMC'} {out}")
            self.last = out
        return out

    def on_sd(self, path):
        return path.startswith(self.sd + os.sep)

    def rotate_mode(self, out):
        return self.rotate_sd if out == self.sd else self.rotate

    def sd_mounted(self):
        """Thẻ đang gắn (kể cả đã đầy / đang yêu cầu tháo)?"""
        m = mount_of(self.mnt)
        return bool(m and os.path.exists(m[1]))

    def tick(self):
        for r in (self.emmc, self.sd if self.sd_ready() else None):
            if r:
                try:
                    rotate_disk(r, self.keep_free, self.rotate_mode(r))
                except OSError as e:
                    log(f"Dọn {r} lỗi: {e!r}")


class StorageAlert:
    """Mức cảnh báo dung lượng: ok | warn | alarm, kèm số phút ghi còn lại (ước từ tốc độ ghi thực tế, làm mượt).

    update() gọi ~2 s/lần ở luồng nền; ghi log khi đổi mức. Sau này còi/rung (Pico) cũng đọc self.cur."""

    PICO_MBPS = 0.02          # gói Pico (IMU 400 Hz + STROBE + STATUS) ~15-20 KB/s

    def __init__(self, st, state, warn_min, alarm_min):
        self.st, self.state = st, state
        self.warn_min, self.alarm_min = warn_min, alarm_min
        self.rate = None      # MB/s (EMA)
        self.cur = {"level": "ok", "msg": "", "min_left": None}

    def _minutes(self, path):
        """Phút ghi còn lại trước khi nơi lưu chạm MIN_FREE_GB (None = chưa biết tốc độ)."""
        if not self.rate or not path:
            return None
        try:
            usable = max(0.0, free_gb(path) - self.st.min_free)
        except OSError:
            return None
        return usable * 1e3 / self.rate / 60

    def update(self):
        k = recorder.LIVE["stats"]
        if k and k.get("mbps"):
            r = k["mbps"] + (self.PICO_MBPS if k.get("pico") else 0)
            self.rate = r if self.rate is None else 0.9 * self.rate + 0.1 * r
        st, recording = self.st, bool(k)
        out = st.last
        on_sd = out == st.sd
        mins = self._minutes(out)
        ms = f"~{mins:.0f} phút" if mins is not None else "? phút"
        level, msg = "ok", ""
        if st.use_sd and not on_sd:
            emmc = f"đang ghi tạm eMMC, còn {ms}" if recording else "eMMC"
            if os.path.exists(SD_EJECT_FLAG) and card_in_slot():
                level = "warn"
                msg = f"Đã tháo thẻ an toàn: RÚT THẺ RA rồi cắm thẻ mới ({emmc})"
            elif os.path.exists(SD_EJECT_FLAG):
                level = "alarm"
                msg = f"Đã rút thẻ — CẮM THẺ MỚI ({emmc})"
            elif st.sd_mounted():
                level = "alarm"
                try:
                    sf = f"{free_gb(st.sd):.1f} GB"
                except OSError:
                    sf = "?"
                msg = f"THẺ ĐẦY (còn {sf}) — THAY THẺ NGAY ({emmc})"
            elif card_in_slot():
                level = "alarm"
                msg = f"Thẻ trong khe nhưng chưa gắn được (định dạng? lỗi?) — THAY THẺ ({emmc})"
            else:
                level = "alarm"
                msg = f"KHÔNG CÓ THẺ — CẮM THẺ ({emmc})"
        elif mins is not None:
            where = "Thẻ" if on_sd else "Bộ nhớ"
            if mins <= self.alarm_min:
                level, msg = "alarm", f"{where} sắp đầy: còn {ms} — THAY THẺ NGAY"
            elif mins <= self.warn_min:
                level, msg = "warn", f"{where} còn {ms} ghi — chuẩn bị thay thẻ"
            else:
                msg = f"{where} còn {ms} ghi"
        if level != self.cur["level"]:
            log(f"Cảnh báo dung lượng: {level.upper()} — {msg or 'ổn'}")
        self.cur = {"level": level, "msg": msg, "min_left": mins, "rate_mbps": self.rate}
        return self.cur


def main():
    video = env("VIDEO", "/dev/egocam")
    pico = env("PICO", "/dev/pico")
    size = env("SIZE", "1280x480")
    fps = env("FPS", 30, int)
    out = env("OUT", "/root/recordings")
    seg_s = env("SEGMENT_MIN", 10.0, float) * 60
    min_free = env("MIN_FREE_GB", 1.0, float)
    keep_free = env("KEEP_FREE_GB", 2.0, float)
    rotate = env("ROTATE", "offloaded")
    pico_wait = env("PICO_WAIT_S", 15.0, float)
    use_sd = env("USE_SD", "1") == "1"
    sd_mount = env("SD_MOUNT", "/media/sd")
    sd_dir = env("SD_DIR", "ego-recordings")
    preview_port = env("PREVIEW_PORT", 8080, int)
    if env("ENABLED", "1") != "1":
        log("ENABLED=0 trong /etc/ego-recorder.conf -> không ghi")
        signal.pause()
    rotate_sd = env("ROTATE_SD", "off")
    warn_min = env("WARN_MIN", 20.0, float)
    alarm_min = env("ALARM_MIN", 5.0, float)
    if rotate not in ("off", "offloaded", "always"):
        log(f"ROTATE={rotate} không hợp lệ -> dùng offloaded")
        rotate = "offloaded"
    if rotate_sd not in ("off", "offloaded", "always"):
        log(f"ROTATE_SD={rotate_sd} không hợp lệ -> dùng off")
        rotate_sd = "off"

    stopping = threading.Event()
    signal.signal(signal.SIGTERM, lambda *_: stopping.set())
    signal.signal(signal.SIGINT, lambda *_: stopping.set())
    os.makedirs(out, exist_ok=True)
    disable_autosuspend()
    recover_all(out)
    st = Storage(out, sd_mount, sd_dir, use_sd, keep_free, min_free, rotate, rotate_sd)
    state = {"state": "khởi động"}
    alert = StorageAlert(st, state, warn_min, alarm_min)

    def alert_loop():
        while not stopping.is_set():
            try:
                alert.update()
            except Exception as e:  # noqa: BLE001
                log(f"StorageAlert lỗi: {e!r}")
            stopping.wait(2)

    threading.Thread(target=alert_loop, daemon=True).start()

    def view_state():
        o = st.last
        try:
            fg = free_gb(o) if o else None
        except OSError:
            fg = None
        return {"state": state["state"], "out": o, "storage": "THẺ SD" if o == st.sd else "eMMC", "free_gb": fg,
                "alert": alert.cur}

    if preview_port:
        threading.Thread(target=live_view.start, args=(preview_port, view_state, log), daemon=True).start()
    log(f"autorec: {video} {size}@{fps}, Pico {pico}, đoạn {seg_s / 60:g} phút nối liền, eMMC ROTATE={rotate} "
        f"(giữ trống {keep_free} GB), dừng khi đĩa < {min_free} GB, ra eMMC {out}"
        + (f", ưu tiên thẻ SD {st.sd} (ROTATE_SD={rotate_sd}), cảnh báo còn {warn_min:g}/{alarm_min:g} phút"
           if use_sd else ", không dùng thẻ SD"))

    run, seg = None, 0
    waiting_msg = None
    while not stopping.is_set():
        out = st.pick()
        rotate_disk(out, keep_free, st.rotate_mode(out))
        fg = free_gb(out)
        if fg < min_free:
            if waiting_msg != "disk":
                log(f"Đĩa còn {fg:.2f} GB < {min_free} GB -> KHÔNG ghi. Chép dữ liệu ra (host/offload.py) hoặc đặt "
                    f"ROTATE=always.")
                waiting_msg = "disk"
            state["state"] = f"đĩa đầy (còn {fg:.2f} GB)"
            stopping.wait(30)
            continue
        if not os.path.exists(video):
            if waiting_msg != "cam":
                log(f"Chờ camera {video} ...")
                waiting_msg = "cam"
            state["state"] = "chờ camera (chưa cắm / chưa nhận)"
            run = None              # cắm lại camera -> lần chạy mới
            stopping.wait(1)
            continue
        if not os.path.exists(pico):
            log(f"Chưa thấy Pico {pico}, chờ tối đa {pico_wait:g} s ...")
            t = time.monotonic()
            while not os.path.exists(pico) and time.monotonic() - t < pico_wait and not stopping.is_set():
                stopping.wait(0.5)
        if stopping.is_set():
            break
        has_pico = os.path.exists(pico)
        state["state"] = "đang ghi"
        waiting_msg = None
        if run is None:
            run, seg = run_name(out), 0
        base_seg, rn = seg, run
        used = [seg]

        def seg_dir(i, rn=rn, base_seg=base_seg, used=used):
            used[0] = base_seg + i
            root = out if i == 0 else st.pick()     # đoạn sau ghi vào nơi lưu đang chọn (cùng tên lần chạy)
            return os.path.join(root, rn, f"seg{base_seg + i:03d}")

        def extra(i, rn=rn, base_seg=base_seg, has_pico=has_pico):
            return {"autorec": {"run": rn, "segment": base_seg + i, "pico_missing": not has_pico,
                                "rotate": rotate}}

        def switch(cur):
            return st.pick() != (st.sd if st.on_sd(cur) else st.emmc)

        sdir = seg_dir(0)
        try:
            reason = record(sdir, video, size, fps, pico if has_pico else None, 0, stopping, min_free,
                            extra_meta=extra, log=log, segment_s=seg_s, next_sdir=seg_dir,
                            on_tick=st.tick, switch=switch)
        except Exception as e:  # noqa: BLE001
            recorder._heartbeat("recording", clear=True)   # record() lỗi giữa chừng: không để watchdog tưởng đang ghi
            log(f"Không mở được thiết bị: {e!r} -> thử lại sau 3 s")
            state["state"] = f"không mở được camera/Pico: {e!r}"
            if os.path.isdir(sdir) and set(os.listdir(sdir)) <= {"meta.json"}:
                shutil.rmtree(sdir, ignore_errors=True)
            stopping.wait(3)
            continue
        seg = used[0] + 1
        state["state"] = f"vừa dừng ({reason})"
        if reason in ("camera_error", "pico_error"):
            stopping.wait(2)        # thiết bị vừa bị rút / treo: chờ udev
    log("autorec dừng")


if __name__ == "__main__":
    main()
