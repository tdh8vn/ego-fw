#!/usr/bin/env python3
"""ego-wifi-setup — tự phát hotspot + trang web cấu hình wifi khi box không vào được wifi.

Luồng chạy (systemd gọi lúc khởi động):
  1. Chờ tối đa BOOT_WAIT giây để NetworkManager tự kết nối wifi trên STA_IFACE.
  2. Nếu vẫn chưa có wifi: phát AP (hostapd) trên AP_IFACE, DHCP + DNS bắt-tất-cả (dnsmasq),
     web cấu hình ở http://AP_IP/ (điện thoại sẽ tự bật trang captive portal).
  3. Người dùng chọn mạng + nhập mật khẩu -> nmcli kết nối trên STA_IFACE.
     Thành công: giữ trang kết quả DONE_GRACE giây rồi tắt hotspot và thoát.
     Nếu NetworkManager tự kết nối lại được (ví dụ router bật lên muộn) thì cũng tắt hotspot.

Hai chế độ:
  - song song (AP_IFACE != STA_IFACE, ví dụ driver 8189fs tạo sẵn wlan1): AP luôn bật trong lúc thử kết nối.
  - một interface (AP_IFACE == STA_IFACE hoặc AP_IFACE không tồn tại): quét trước rồi mới phát AP;
    khi kết nối phải tắt AP, nếu thất bại thì bật lại.

Chế độ hotspot LUÔN BẬT (AP_ALWAYS=1, ví dụ SSID EgoRig-01): hotspot bật ngay lúc khởi động và không bao giờ
tắt (cần AP_IFACE riêng). STA_IFACE bị NGẮT khỏi wifi nhà trong lúc đó: 05/12 box sập ~1 phút sau khi chạy
AP kênh 6 song song STA kênh 7 trên cùng chip RTL8189. SSH qua dây mạng; muốn dùng wifi nhà: AP_ALWAYS=0. Điện thoại quét QR wifi (host/box_qr.py)
-> captive portal đưa về CAPTIVE_URL (trang xem camera http://10.42.0.1:8080/). Trang cấu hình wifi vẫn ở
http://AP_IP/.

Chỉ dùng thư viện chuẩn Python. Cần: NetworkManager (nmcli), hostapd, dnsmasq-base, iproute2.
"""
import argparse
import html
import json
import os
import re
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

VERSION = "0.2.0"
CONF_PATH = "/etc/ego-wifi-setup.conf"
RUN_DIR = "/run/ego-wifi-setup"
DEFAULTS = {
    "STA_IFACE": "wlan0",
    "AP_IFACE": "wlan1",
    "AP_SSID": "",            # rỗng -> EgoRig-Setup-XXXX (4 ký tự cuối MAC)
    "AP_PASSWORD": "egorig1234",  # rỗng -> mạng mở (không khuyến nghị); WPA2 cần >= 8 ký tự
    "AP_CHANNEL": "6",
    "AP_IP": "10.42.0.1",
    "BOOT_WAIT": "60",
    "DONE_GRACE": "20",
    "RETRY_MIN": "5",         # chế độ 1 interface: thử lại wifi đã lưu mỗi N phút khi không ai dùng AP
    "PORT": "80",
    "CAPTIVE_DNS_IP": "203.0.113.1",  # IP công cộng giả (TEST-NET-3) trả cho mọi truy vấn DNS
    "DEBUG": "0",            # 1 -> log truy vấn DNS/DHCP và từng request HTTP vào journal
    "AP_ALWAYS": "0",        # 1 -> hotspot luôn bật (cần AP_IFACE riêng), không tắt khi đã vào wifi nhà
    "CAPTIVE_URL": "",       # rỗng -> captive portal mở trang cấu hình; vd http://10.42.0.1:8080/ -> trang xem
}


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


def load_conf(path):
    conf = dict(DEFAULTS)
    try:
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                conf[k.strip()] = v.strip().strip('"').strip("'")
    except FileNotFoundError:
        pass
    return conf


def run(cmd, timeout=60):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(cmd, 124, "", "timeout")


def split_terse(line):
    """Tách một dòng `nmcli -t` (dấu ':' trong giá trị được escape thành '\\:')."""
    return [p.replace("\\:", ":").replace("\\\\", "\\") for p in re.split(r"(?<!\\):", line)]


def iface_exists(name):
    return os.path.exists(f"/sys/class/net/{name}")


def iface_mac(name):
    try:
        with open(f"/sys/class/net/{name}/address") as f:
            return f.read().strip()
    except OSError:
        return "00:00:00:00:00:00"


def sta_status(iface):
    """-> (connected: bool, connection_name, ipv4)"""
    r = run(["nmcli", "-t", "-f", "GENERAL.STATE,GENERAL.CONNECTION,IP4.ADDRESS", "dev", "show", iface], 10)
    info = {}
    for line in r.stdout.splitlines():
        parts = split_terse(line)
        if len(parts) >= 2:
            info.setdefault(parts[0].split("[")[0], parts[1])
    state = info.get("GENERAL.STATE", "")
    connected = state.startswith("100")
    return connected, info.get("GENERAL.CONNECTION", ""), info.get("IP4.ADDRESS", "").split("/")[0]


def scan(iface, rescan=True):
    r = run(["nmcli", "-t", "-f", "SSID,SIGNAL,SECURITY,CHAN", "dev", "wifi", "list",
             "ifname", iface, "--rescan", "yes" if rescan else "auto"], 40)
    best = {}
    for line in r.stdout.splitlines():
        p = split_terse(line)
        if len(p) < 4 or not p[0]:
            continue
        ssid, sig, sec, chan = p[0], int(p[1] or 0), p[2], p[3]
        if ssid not in best or sig > best[ssid]["signal"]:
            best[ssid] = {"ssid": ssid, "signal": sig, "security": sec, "chan": chan}
    return sorted(best.values(), key=lambda n: -n["signal"])


def saved_wifi():
    r = run(["nmcli", "-t", "-f", "NAME,UUID,TYPE", "con", "show"], 10)
    out = []
    for line in r.stdout.splitlines():
        p = split_terse(line)
        if len(p) >= 3 and p[2] == "802-11-wireless":
            out.append({"name": p[0], "uuid": p[1]})
    return out


class Hotspot:
    def __init__(self, conf, ap_iface, single):
        self.c = conf
        self.ap = ap_iface
        self.single = single
        self.procs = []
        self.up = False

    def start(self):
        if self.up:
            return True
        c, ap = self.c, self.ap
        os.makedirs(RUN_DIR, exist_ok=True)
        run(["nmcli", "dev", "set", ap, "managed", "no"], 10)
        time.sleep(1)
        run(["ip", "link", "set", ap, "up"])
        run(["ip", "addr", "flush", "dev", ap])
        run(["ip", "addr", "add", f"{c['AP_IP']}/24", "dev", ap])

        conf_lines = [
            f"interface={ap}", "driver=nl80211", f"ssid={c['AP_SSID']}", "hw_mode=g",
            f"channel={c['AP_CHANNEL']}", "ieee80211n=1", "wmm_enabled=1", "auth_algs=1",
            "ctrl_interface=" + RUN_DIR + "/hostapd",
        ]
        if c["AP_PASSWORD"]:
            conf_lines += ["wpa=2", "wpa_key_mgmt=WPA-PSK", "rsn_pairwise=CCMP",
                           f"wpa_passphrase={c['AP_PASSWORD']}"]
        hconf = os.path.join(RUN_DIR, "hostapd.conf")
        with open(hconf, "w") as f:
            f.write("\n".join(conf_lines) + "\n")
        os.chmod(hconf, 0o600)

        hp = subprocess.Popen(["hostapd", hconf], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        self.procs.append(hp)
        enabled = threading.Event()

        def pump():
            for line in hp.stdout:
                line = line.rstrip()
                if "AP-ENABLED" in line:
                    enabled.set()
                log("[hostapd]", line)
        threading.Thread(target=pump, daemon=True).start()
        if not enabled.wait(20):
            log("hostapd không bật được AP")
            self.stop()
            return False

        net = c["AP_IP"].rsplit(".", 1)[0]
        debug = c["DEBUG"] == "1"
        dp = subprocess.Popen(([
            "dnsmasq", "--log-queries", "--log-dhcp"] if debug else ["dnsmasq"]) + [
            "dnsmasq", "--no-daemon", "--conf-file=/dev/null", f"--interface={ap}", "--bind-interfaces",
            f"--listen-address={c['AP_IP']}", "--except-interface=lo", "--no-resolv", "--no-hosts",
            f"--dhcp-range={net}.10,{net}.100,255.255.255.0,10m",
            f"--dhcp-option=3,{c['AP_IP']}", f"--dhcp-option=6,{c['AP_IP']}",
            # Mọi tên miền -> 1 IP công cộng giả; iptables DNAT đưa HTTP tới IP đó về box.
            # Không trả IP nội bộ: Android coi "connectivitycheck -> IP private" là DNS bị chiếm,
            # đánh dấu không có Internet và bỏ qua HTTP probe -> không hiện trang đăng nhập.
            f"--address=/#/{c['CAPTIVE_DNS_IP']}",
            f"--dhcp-leasefile={RUN_DIR}/leases", "--log-facility=-",
        ][1:], stdout=subprocess.PIPE if debug else subprocess.DEVNULL, stderr=subprocess.STDOUT, text=True)
        self.procs.append(dp)
        self.firewall(True)
        if debug:
            def pump_dns():
                for line in dp.stdout:
                    log("[dnsmasq]", line.rstrip())
            threading.Thread(target=pump_dns, daemon=True).start()
        self.up = True
        log(f"Hotspot BẬT: SSID={c['AP_SSID']} trên {ap}, web http://{c['AP_IP']}/")
        return True

    def firewall(self, enable):
        """Captive portal ở tầng IP: điện thoại hay dùng IP đã cache / DNS cứng (8.8.8.8) nên chỉ
        DNS bắt-tất-cả là chưa đủ. Mọi DNS/HTTP từ hotspot -> box; HTTPS ra ngoài -> RST ngay
        (để điện thoại không chờ timeout); không cho forward từ hotspot ra mạng khác."""
        ap, ip = self.ap, self.c["AP_IP"]
        nat, fil = "EGO_CAPTIVE", "EGO_CAPTIVE_FWD"
        for table, chain, hook in (("nat", nat, "PREROUTING"), ("filter", fil, "FORWARD")):
            run(["iptables", "-t", table, "-D", hook, "-i", ap, "-j", chain])
            run(["iptables", "-t", table, "-F", chain])
            run(["iptables", "-t", table, "-X", chain])
        if not enable:
            return
        rules = [
            ("nat", ["-p", "udp", "--dport", "53", "-j", "DNAT", "--to-destination", f"{ip}:53"]),
            ("nat", ["-p", "tcp", "--dport", "53", "-j", "DNAT", "--to-destination", f"{ip}:53"]),
            ("nat", ["-p", "tcp", "--dport", "80", "-j", "DNAT", "--to-destination", f"{ip}:{self.c['PORT']}"]),
            ("nat", ["!", "-d", ip, "-p", "tcp", "--dport", "443", "-j", "DNAT", "--to-destination", f"{ip}:443"]),
            ("filter", ["-p", "tcp", "-j", "REJECT", "--reject-with", "tcp-reset"]),
            ("filter", ["-j", "REJECT"]),
        ]
        for table, chain, hook in (("nat", nat, "PREROUTING"), ("filter", fil, "FORWARD")):
            run(["iptables", "-t", table, "-N", chain])
            for t, r in rules:
                if t == table:
                    res = run(["iptables", "-t", table, "-A", chain] + r)
                    if res.returncode:
                        log(f"iptables lỗi: {res.stderr.strip()}")
            run(["iptables", "-t", table, "-I", hook, "1", "-i", ap, "-j", chain])

    def stop(self):
        self.firewall(False)
        for p in self.procs:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(5)
                except subprocess.TimeoutExpired:
                    p.kill()
        self.procs = []
        run(["ip", "addr", "flush", "dev", self.ap])
        run(["ip", "link", "set", self.ap, "down"])
        if self.single:
            run(["nmcli", "dev", "set", self.ap, "managed", "yes"], 10)
        if self.up:
            log("Hotspot TẮT")
        self.up = False

    def alive(self):
        return self.up and all(p.poll() is None for p in self.procs)

    def has_clients(self):
        r = run(["iw", "dev", self.ap, "station", "dump"], 5)
        return "Station" in r.stdout


class Manager:
    def __init__(self, conf):
        self.c = conf
        self.sta = conf["STA_IFACE"]
        ap = conf["AP_IFACE"]
        self.single = (ap == self.sta) or not iface_exists(ap)
        if self.single:
            ap = self.sta
        self.always = conf["AP_ALWAYS"] == "1" and not self.single
        if not conf["AP_SSID"]:
            conf["AP_SSID"] = "EgoRig-Setup-" + iface_mac(self.sta).replace(":", "")[-4:].upper()
        self.hotspot = Hotspot(conf, ap, self.single)
        self.lock = threading.Lock()
        self.state = {"state": "idle", "message": "", "ip": ""}
        self.networks = []
        self.done = threading.Event()

    def set_state(self, **kw):
        with self.lock:
            self.state.update(kw)

    def get_state(self):
        with self.lock:
            return dict(self.state)

    def refresh_scan(self):
        if self.always or (self.single and self.hotspot.up):
            return self.networks   # không quét được khi interface duy nhất đang làm AP
        nets = scan(self.sta, rescan=True)
        if nets:
            self.networks = nets
        return self.networks

    def finish_later(self):
        if self.always:
            return            # hotspot luôn bật: không bao giờ tự tắt
        def _f():
            time.sleep(int(self.c["DONE_GRACE"]))
            self.done.set()
        threading.Thread(target=_f, daemon=True).start()

    def sta_off(self):
        """Chế độ luôn bật: ngắt STA khỏi wifi nhà để chip chỉ chạy 1 AP (tránh sập driver 8189fs)."""
        run(["nmcli", "dev", "disconnect", self.sta], 15)
        run(["nmcli", "dev", "set", self.sta, "managed", "no"], 10)
        run(["ip", "link", "set", self.sta, "down"])
        log(f"Đã ngắt {self.sta} khỏi wifi nhà (hotspot luôn bật)")

    def sta_on(self):
        run(["ip", "link", "set", self.sta, "up"])
        run(["nmcli", "dev", "set", self.sta, "managed", "yes"], 10)

    def connect(self, ssid, password, hidden):
        if self.always:
            self.set_state(state="failed", message="Box đang ở chế độ hotspot luôn bật: wifi nhà bị tắt. "
                           "Muốn dùng wifi nhà: đặt AP_ALWAYS=0 trong /etc/ego-wifi-setup.conf rồi khởi động lại box.")
            return
        self.set_state(state="connecting", message=f"Đang kết nối tới “{ssid}”…", ip="")
        log(f"Thử kết nối SSID={ssid!r} hidden={hidden}")
        if self.single:
            self.hotspot.stop()
            time.sleep(2)
        before = {s["uuid"] for s in saved_wifi()}
        cmd = ["nmcli", "--wait", "45", "dev", "wifi", "connect", ssid, "ifname", self.sta]
        if password:
            cmd += ["password", password]
        if hidden:
            cmd += ["hidden", "yes"]
        r = run(cmd, 60)
        ok, name, ip = sta_status(self.sta)
        if r.returncode == 0 and ok:
            msg = f"Đã kết nối “{ssid}”. IP của box: {ip}. " + (
                "Hotspot vẫn bật." if self.always else f"Hotspot sẽ tắt sau {self.c['DONE_GRACE']} giây.")
            self.set_state(state="connected", message=msg, ip=ip)
            log(f"Kết nối thành công: {name} ip={ip}")
            self.finish_later()
            return
        # thất bại: xoá profile mới tạo dở để không tự kết nối sai mật khẩu mãi
        for s in saved_wifi():
            if s["uuid"] not in before:
                run(["nmcli", "con", "delete", "uuid", s["uuid"]], 10)
        err = (r.stderr or r.stdout).strip().splitlines()
        err = err[-1] if err else "không rõ lỗi"
        err = re.sub(r"^Error:\s*", "", err)
        if "Secrets were required" in err or "802-1x" in err.lower() or "psk" in err.lower():
            err = "Sai mật khẩu (hoặc mạng yêu cầu kiểu bảo mật khác)."
        elif "No network with SSID" in err:
            err = "Không tìm thấy mạng này. Nếu là mạng ẩn, hãy tick “Mạng ẩn”."
        self.set_state(state="failed", message=f"Kết nối thất bại: {err}")
        log(f"Kết nối thất bại: {err}")
        if self.single:
            self.hotspot.start()

    def forget(self, uuid):
        run(["nmcli", "con", "delete", "uuid", uuid], 10)

    def watch(self):
        """Tắt hotspot nếu NetworkManager tự kết nối lại được; chế độ 1 interface thì định kỳ thử lại."""
        last_retry = time.time()
        was_ok = sta_status(self.sta)[0]   # --force khi đang có wifi: không tự tắt
        while not self.done.is_set():
            time.sleep(10)
            if self.always and not self.hotspot.alive():
                log("Hotspot bị tắt (hostapd/dnsmasq dừng) -> bật lại")
                self.hotspot.stop()
                time.sleep(2)
                self.hotspot.start()
                continue
            st = self.get_state()["state"]
            if self.always or st in ("connecting", "connected"):
                continue
            if not self.single:
                ok, name, ip = sta_status(self.sta)
                if ok and was_ok:
                    continue
                was_ok = ok
                if ok:
                    log(f"NetworkManager đã tự kết nối {name} ({ip})")
                    self.set_state(state="connected", message=f"Box đã tự kết nối “{name}” (IP {ip}).", ip=ip)
                    self.finish_later()
            elif saved_wifi() and time.time() - last_retry > 60 * int(self.c["RETRY_MIN"]) \
                    and not self.hotspot.has_clients():
                last_retry = time.time()
                log("Thử lại các wifi đã lưu…")
                self.hotspot.stop()
                if wait_connected(self.sta, 40):
                    self.set_state(state="connected", message="Đã kết nối lại wifi đã lưu.")
                    self.done.set()
                else:
                    self.networks = scan(self.sta) or self.networks
                    self.hotspot.start()


def wait_connected(iface, seconds):
    end = time.time() + seconds
    while time.time() < end:
        if sta_status(iface)[0]:
            return True
        time.sleep(2)
    return False


# ---------------------------------------------------------------- web

PAGE = """<!doctype html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Cấu hình wifi</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--fg:#1d2330;--mut:#6b7280;--line:#e3e6eb;--acc:#2563eb;--ok:#15803d;--bad:#b91c1c}
@media (prefers-color-scheme:dark){:root{--bg:#111418;--card:#1a1f26;--fg:#e8eaed;--mut:#9aa3af;--line:#2b323c;--acc:#60a5fa;--ok:#4ade80;--bad:#f87171}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:16px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif}
main{max-width:520px;margin:0 auto;padding:16px}
h1{font-size:20px;margin:8px 0 4px}p.sub{color:var(--mut);margin:0 0 16px;font-size:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px;margin-bottom:14px}
.card h2{font-size:15px;margin:0 0 10px;display:flex;justify-content:space-between;align-items:center}
label.net{display:flex;align-items:center;gap:10px;padding:10px 4px;border-top:1px solid var(--line);cursor:pointer}
label.net:first-of-type{border-top:0}label.net span.n{flex:1;word-break:break-all}
.sig{font-size:12px;color:var(--mut);white-space:nowrap}
input[type=text],input[type=password]{width:100%;padding:11px;border:1px solid var(--line);border-radius:8px;background:var(--bg);color:var(--fg);font-size:16px}
.row{margin-top:10px}.small{font-size:14px;color:var(--mut)}
button,.btn{appearance:none;border:0;border-radius:8px;padding:11px 16px;font-size:16px;background:var(--acc);color:#fff;cursor:pointer;text-decoration:none;display:inline-block}
.btn.sec{background:transparent;color:var(--acc);border:1px solid var(--line);padding:6px 10px;font-size:13px}
button.del{background:transparent;color:var(--bad);border:1px solid var(--line);padding:4px 10px;font-size:13px}
#st{display:none}#st.connecting{display:block;border-color:var(--acc)}#st.connected{display:block;border-color:var(--ok);color:var(--ok)}#st.failed{display:block;border-color:var(--bad);color:var(--bad)}
.saved{display:flex;justify-content:space-between;align-items:center;padding:6px 0}
</style></head><body><main>
<h1>Cấu hình wifi cho box</h1>
<p class="sub">__HOST__ · __MODE__</p>
<div id="st" class="card __STCLASS__">__STMSG__</div>
<form class="card" method="post" action="/connect">
<h2>Chọn mạng <a class="btn sec" href="/?rescan=1">Quét lại</a></h2>
__NETS__
<label class="net"><input type="radio" name="ssid" value="__manual__" __MANUALCHK__><span class="n">Nhập tên mạng khác…</span></label>
<div class="row"><input type="text" name="ssid_manual" placeholder="Tên mạng (SSID)" autocomplete="off"></div>
<div class="row"><input type="password" id="pw" name="password" placeholder="Mật khẩu (bỏ trống nếu mạng mở)"></div>
<div class="row small"><label><input type="checkbox" onclick="pw.type=this.checked?'text':'password'"> Hiện mật khẩu</label>
&nbsp; <label><input type="checkbox" name="hidden" value="1"> Mạng ẩn</label></div>
<div class="row"><button type="submit">Kết nối</button></div>
</form>
__SAVED__
<p class="small">ego-wifi-setup v__VER__</p>
</main><script>
const st=document.getElementById('st');
async function poll(){try{const r=await fetch('/status',{cache:'no-store'});const s=await r.json();
st.className='card '+s.state;st.textContent=s.message;if(s.state==='connecting')setTimeout(poll,1500);}catch(e){setTimeout(poll,3000);}}
if(st.classList.contains('connecting'))poll();
</script></body></html>"""


def bars(sig):
    return "▂▄▆█"[: max(1, min(4, (sig + 24) // 25))]


def render(mgr, rescan=False):
    nets = mgr.refresh_scan() if (rescan or not mgr.networks) else mgr.networks
    rows = []
    for i, n in enumerate(nets):
        lock = "🔒 " if n["security"] and n["security"] != "--" else ""
        rows.append(
            f'<label class="net"><input type="radio" name="ssid" value="{html.escape(n["ssid"], True)}"'
            f'{" checked" if i == 0 else ""}><span class="n">{html.escape(n["ssid"])}</span>'
            f'<span class="sig">{lock}{bars(n["signal"])} {n["signal"]}% · ch{html.escape(n["chan"])}</span></label>')
    if not rows:
        rows.append('<p class="small">Không thấy mạng nào. Bấm “Quét lại” hoặc nhập tên mạng bên dưới.</p>')
    saved = saved_wifi()
    saved_html = ""
    if saved:
        items = "".join(
            f'<div class="saved"><span>{html.escape(s["name"])}</span>'
            f'<form method="post" action="/forget" style="margin:0"><input type="hidden" name="uuid" '
            f'value="{html.escape(s["uuid"], True)}"><button class="del">Quên</button></form></div>'
            for s in saved)
        saved_html = f'<div class="card"><h2>Wifi đã lưu</h2>{items}</div>'
    st = mgr.get_state()
    mode = ("song song: hotspot vẫn bật khi thử kết nối" if not mgr.single
            else "1 interface: hotspot tạm tắt khi thử kết nối, nếu lỗi sẽ bật lại")
    return (PAGE.replace("__HOST__", html.escape(socket.gethostname()))
            .replace("__MODE__", mode)
            .replace("__STCLASS__", st["state"] if st["state"] != "idle" else "")
            .replace("__STMSG__", html.escape(st["message"]))
            .replace("__NETS__", "\n".join(rows))
            .replace("__MANUALCHK__", "" if nets else "checked")
            .replace("__SAVED__", saved_html)
            .replace("__VER__", VERSION))


def make_handler(mgr):
    ap_ip = mgr.c["AP_IP"]
    port = mgr.c["PORT"]
    own_hosts = {ap_ip, f"{ap_ip}:{port}"}
    captive_url = mgr.c["CAPTIVE_URL"].strip()

    class H(BaseHTTPRequestHandler):
        server_version = "ego-wifi-setup"

        def log_message(self, fmt, *args):
            if mgr.c["DEBUG"] == "1":
                log(f"[http] {self.client_address[0]} Host={self.headers.get('Host') if hasattr(self, 'headers') else '-'} "
                    + (fmt % args))

        def send(self, code, body, ctype="text/html; charset=utf-8", extra=None):
            data = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(data)

        def redirect(self, to="/"):
            self.send(302, "", extra={"Location": f"http://{ap_ip}{to}"})

        def captive(self):
            # điện thoại hỏi connectivitycheck.gstatic.com, captive.apple.com... -> đẩy về trang cấu hình
            host = (self.headers.get("Host") or "").lower()
            if host not in own_hosts:
                if captive_url:
                    self.send(302, "", extra={"Location": captive_url})
                else:
                    self.redirect("/")
                return True
            return False

        def form(self):
            n = min(int(self.headers.get("Content-Length") or 0), 8192)
            return urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8", "replace"))

        def do_GET(self):
            if self.captive():
                return
            u = urllib.parse.urlparse(self.path)
            if u.path == "/status":
                self.send(200, json.dumps(mgr.get_state(), ensure_ascii=False), "application/json")
            elif u.path == "/":
                q = urllib.parse.parse_qs(u.query)
                self.send(200, render(mgr, rescan="rescan" in q))
            else:
                self.redirect("/")

        def do_POST(self):
            if self.captive():
                return
            f = self.form()
            g = lambda k: (f.get(k) or [""])[0]
            if self.path == "/connect":
                ssid = g("ssid")
                if ssid == "__manual__" or not ssid:
                    ssid = g("ssid_manual").strip()
                if not ssid or len(ssid.encode()) > 32:
                    mgr.set_state(state="failed", message="Tên mạng không hợp lệ.")
                elif mgr.get_state()["state"] != "connecting":
                    threading.Thread(target=mgr.connect, args=(ssid, g("password"), g("hidden") == "1"),
                                     daemon=True).start()
                    mgr.set_state(state="connecting", message=f"Đang kết nối tới “{ssid}”…")
                self.redirect("/")
            elif self.path == "/forget":
                mgr.forget(g("uuid"))
                self.redirect("/")
            else:
                self.redirect("/")
    return H


class FreeBindServer(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True

    def handle_error(self, request, client_address):
        e = sys.exc_info()[1]
        if isinstance(e, (ConnectionResetError, BrokenPipeError, TimeoutError)):
            log(f"[http] {client_address[0]} ngắt kết nối giữa chừng ({type(e).__name__})")
        else:
            super().handle_error(request, client_address)

    def server_bind(self):
        # bind được cả khi IP của AP chưa có / tạm mất (chế độ 1 interface)
        self.socket.setsockopt(socket.IPPROTO_IP, getattr(socket, "IP_FREEBIND", 15), 1)
        super().server_bind()


# ---------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description="Hotspot + web cấu hình wifi khi box không vào được wifi")
    ap.add_argument("--force", action="store_true", help="bật hotspot ngay, không chờ wifi")
    ap.add_argument("--status", action="store_true", help="in trạng thái wifi rồi thoát")
    ap.add_argument("--config", default=CONF_PATH)
    args = ap.parse_args()

    conf = load_conf(args.config)
    sta = conf["STA_IFACE"]
    if args.status:
        ok, name, ip = sta_status(sta)
        print(json.dumps({"iface": sta, "connected": ok, "connection": name, "ip": ip}, ensure_ascii=False))
        return 0
    if os.geteuid() != 0:
        print("Cần chạy bằng root.", file=sys.stderr)
        return 1

    for _ in range(30):   # driver wifi có thể lên muộn lúc boot
        if iface_exists(sta):
            break
        time.sleep(1)
    if not iface_exists(sta):
        log(f"Không thấy {sta}; bỏ qua.")
        return 0

    always = conf["AP_ALWAYS"] == "1" and conf["AP_IFACE"] != sta
    if always:
        for _ in range(30):
            if iface_exists(conf["AP_IFACE"]):
                break
            time.sleep(1)
        always = iface_exists(conf["AP_IFACE"])
    if not args.force and not always:
        log(f"Chờ tối đa {conf['BOOT_WAIT']}s để {sta} tự kết nối wifi…")
        if wait_connected(sta, int(conf["BOOT_WAIT"])):
            ok, name, ip = sta_status(sta)
            log(f"Wifi OK: {name} ({ip}). Không cần hotspot.")
            return 0

    mgr = Manager(conf)
    log(f"Chế độ: {'1 interface' if mgr.single else 'song song'}{', LUÔN BẬT' if mgr.always else ''} "
        f"(STA={sta}, AP={mgr.hotspot.ap})")
    if conf["AP_ALWAYS"] == "1" and not mgr.always:
        log(f"AP_ALWAYS=1 cần AP_IFACE riêng ({conf['AP_IFACE']} không có) -> chạy như chế độ cấu hình thường")
    if mgr.always:
        mgr.sta_off()
    else:
        mgr.networks = scan(sta)
        log(f"Quét thấy {len(mgr.networks)} mạng")

    def on_signal(*_):
        mgr.done.set()
    signal.signal(signal.SIGTERM, on_signal)
    signal.signal(signal.SIGINT, on_signal)

    if not mgr.hotspot.start():
        if mgr.always:
            mgr.sta_on()
        return 2   # systemd Restart=on-failure thử lại sau 10 s
    srv = FreeBindServer((conf["AP_IP"], int(conf["PORT"])), make_handler(mgr))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    threading.Thread(target=mgr.watch, daemon=True).start()

    mgr.done.wait()
    srv.shutdown()
    mgr.hotspot.stop()
    if mgr.always:
        mgr.sta_on()   # dừng service -> trả wlan0 cho NetworkManager
    log("Kết thúc.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
