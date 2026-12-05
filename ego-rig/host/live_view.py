"""Trang xem trực tiếp góc camera TRONG LÚC đang ghi (chạy trong tiến trình autorec, cùng luồng camera).

Mở http://<IP box>:8080 trên điện thoại/máy tính cùng mạng với box. Không phải dừng ghi.
  /           trang xem: ảnh 2 mắt ~2-3 ảnh/s + đường ngang, tâm từng mắt, lưới 1/3; trạng thái ghi
  /frame.jpg  khung JPEG mới nhất (gửi nguyên khung camera, box không giải mã)
  /status     JSON trạng thái (alert: mức cảnh báo dung lượng ok|warn|alarm, msg, min_left)
Chỉ gửi khi trình duyệt hỏi -> không mở trang thì không tốn gì; mở trang tốn ~1 % CPU, vài chục KB/ảnh.
Cấu hình: PREVIEW_PORT trong /etc/ego-recorder.conf (0 = tắt).
"""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import recorder

PAGE = r"""<!doctype html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>EGO-RIG xem góc camera</title>
<style>
body{margin:0;background:#111;color:#eee;font:15px system-ui,sans-serif}
#st{padding:10px 12px;font-size:18px;font-weight:600}
.rec{background:#1b5e20}.idle{background:#8a1c1c}.warn{background:#8a6d00}
#wrap{position:relative;width:100%}
#v,#o{width:100%;display:block}
#o{position:absolute;left:0;top:0;height:100%}
#info{padding:8px 12px;color:#bbb;font-size:14px;line-height:1.6;font-variant-numeric:tabular-nums}
.btns{display:flex;gap:8px;padding:0 12px 12px}
button{flex:1;font-size:16px;padding:12px;border:0;border-radius:8px;background:#333;color:#eee}
button.on{background:#1565c0}
#age{color:#f88}
#hd{margin:0 12px 12px;background:#1d1d1d;border-radius:8px;padding:10px 12px;line-height:1.5}
#hd b{color:#ffeb3b}
#hd label{display:flex;gap:10px;align-items:flex-start;padding:8px 0;font-size:16px}
#hd input{width:24px;height:24px;flex:none;margin:0}
#ok{display:none;color:#81c784;font-weight:600;padding-top:4px}
#al{display:none;padding:12px;font-size:20px;font-weight:700;text-align:center;line-height:1.35}
#al.warn{display:block;background:#f9a825;color:#111}
#al.alarm{display:block;background:#d50000;color:#fff;animation:bl 1s steps(2) infinite}
@keyframes bl{50%{background:#5a0000}}
</style></head><body>
<div id="st" class="idle">Đang kết nối…</div>
<div id="al"></div>
<div id="wrap"><img id="v" alt=""><canvas id="o"></canvas></div>
<div id="info"></div>
<div id="hd"><b>Kiểm tra góc camera trước khi làm việc</b> (đeo rig lên đầu, nhờ người khác cầm điện thoại hoặc
xem rồi chỉnh):
<label><input type="checkbox"> <span><b>Hai tay:</b> đưa cả 2 tay ra trước ngực như đang làm việc → thấy
<u>đủ 2 bàn tay</u> trong ảnh, không tay nào bị cắt ở mép trái/phải.</span></label>
<label><input type="checkbox"> <span><b>Đầu ngón chân:</b> đứng thẳng, mắt nhìn thẳng về trước (không cúi đầu) → thấy
<u>đầu ngón chân</u> ở mép dưới ảnh.</span></label>
Thiếu tay → chỉnh lại cho rig nằm giữa trán. Không thấy chân → cúi camera xuống thêm; thấy chân nhưng mất phần trên
→ ngẩng lên một chút. Chỉnh xong kiểm tra lại cả 2 mục.
<div id="ok">✓ Góc camera đạt — bắt đầu làm việc.</div></div>
<div class="btns">
 <button id="bg" class="on">Đường gióng</button>
 <button id="bl">Chỉ mắt trái</button>
 <button id="bp">Tạm dừng</button>
</div>
<script>
const v=document.getElementById('v'),o=document.getElementById('o'),st=document.getElementById('st'),
      info=document.getElementById('info'),al=document.getElementById('al');
let guide=true,left=false,pause=false,url=null;
const tg=(id,f)=>{const b=document.getElementById(id);b.onclick=()=>{b.classList.toggle('on',f());draw()}};
tg('bg',()=>guide=!guide);tg('bl',()=>left=!left);tg('bp',()=>pause=!pause);
function draw(){
  const W=v.naturalWidth,H=v.naturalHeight;if(!W)return;
  const two=W/H>2.2, eyes=two&&!left?2:1, ew=two?W/2:W;
  v.style.objectFit='cover';v.style.objectPosition='left';
  v.style.aspectRatio=left&&two?`${ew}/${H}`:'';
  o.width=left&&two?ew:W;o.height=H;
  const c=o.getContext('2d');c.clearRect(0,0,o.width,o.height);if(!guide)return;
  c.lineWidth=Math.max(1,W/640);
  for(let e=0;e<eyes;e++){const x0=e*ew;
    c.strokeStyle='rgba(255,255,255,.35)';c.beginPath();
    for(const f of[1/3,2/3]){c.moveTo(x0+ew*f,0);c.lineTo(x0+ew*f,H);c.moveTo(x0,H*f);c.lineTo(x0+ew,H*f)}c.stroke();
    c.strokeStyle='#ff5252';const cx=x0+ew/2,cy=H/2,r=H/12;c.beginPath();
    c.moveTo(cx-r,cy);c.lineTo(cx+r,cy);c.moveTo(cx,cy-r);c.lineTo(cx,cy+r);c.stroke();
    c.beginPath();c.arc(cx,cy,r/2,0,7);c.stroke()}
  c.strokeStyle='#ffeb3b';c.setLineDash([12,8]);c.beginPath();c.moveTo(0,H/2);c.lineTo(o.width,H/2);c.stroke();
  c.setLineDash([]);
  if(eyes==2){c.strokeStyle='rgba(0,0,0,.8)';c.beginPath();c.moveTo(ew,0);c.lineTo(ew,H);c.stroke()}
}
v.onload=draw;
async function frames(){
  for(;;){
    if(!pause){try{const r=await fetch('frame.jpg?'+Date.now(),{cache:'no-store'});
      if(r.status==200){const b=await r.blob();if(url)URL.revokeObjectURL(url);url=URL.createObjectURL(b);v.src=url}}catch(e){}}
    await new Promise(r=>setTimeout(r,400));
  }
}
const hms=s=>{s=Math.floor(s);return[Math.floor(s/3600),Math.floor(s/60)%60,s%60].map(x=>String(x).padStart(2,'0')).join(':')};
async function status(){
  for(;;){
    try{const s=await (await fetch('status',{cache:'no-store'})).json(),k=s.stats,a=s.alert||{};
      al.className=a.level||'';al.textContent=(a.level=='alarm'?'⚠ ':'')+(a.level&&a.level!='ok'?a.msg:'');
      if(k){st.className=(k.pico?'rec':'warn');
        st.textContent=`● ĐANG GHI ${hms(k.t_rec_s)} — ${s.storage}`+(k.pico?'':' — KHÔNG có Pico');}
      else{st.className='idle';st.textContent='KHÔNG GHI: '+(s.state||'?')}
      info.innerHTML=(k?`Camera ${k.fps.toFixed(1)} khung/s, rớt ${k.seq_gaps}, ${k.frames} khung`
        +(k.pico?` · strobe ${k.strobe_hz.toFixed(1)}/s · IMU ${k.imu_n}`:'')+'<br>':'')
        +`Nơi lưu ${s.out||'?'} · trống ${s.free_gb!=null?s.free_gb.toFixed(1)+' GB':'?'}`
        +(a.min_left!=null?` · còn ~${a.min_left>=90?(a.min_left/60).toFixed(1)+' giờ':a.min_left.toFixed(0)+' phút'} ghi`:'')
        +(a.rate_mbps?` (${a.rate_mbps.toFixed(1)} MB/s)`:'')
        +(s.frame_age_s!=null&&s.frame_age_s>2?` · <span id="age">ảnh cũ ${s.frame_age_s.toFixed(0)} s</span>`:'');
    }catch(e){st.className='idle';st.textContent='Mất kết nối với box';al.className=''}
    await new Promise(r=>setTimeout(r,1000));
  }
}
const cks=[...document.querySelectorAll('#hd input')];
cks.forEach(k=>k.onchange=()=>{document.getElementById('ok').style.display=cks.every(x=>x.checked)?'block':'none'});
frames();status();
</script></body></html>"""


def start(port, state_fn, log=print):
    """Chạy máy chủ ở luồng nền. state_fn() -> dict trạng thái của autorec (state, storage, out, free_gb)."""

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, ctype, body):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            path = self.path.split("?")[0]
            try:
                if path in ("/", "/index.html"):
                    self._send(200, "text/html; charset=utf-8", PAGE.encode())
                elif path == "/frame.jpg":
                    f = recorder.LIVE["f"]
                    if f is None:
                        self._send(204, "image/jpeg", b"")
                    else:
                        self._send(200, "image/jpeg", bytes(f[0]))
                elif path == "/status":
                    s = dict(state_fn())
                    f = recorder.LIVE["f"]
                    s["stats"] = recorder.LIVE["stats"]
                    s["frame_age_s"] = (recorder.mono_us() - f[2]) / 1e6 if f else None
                    self._send(200, "application/json", json.dumps(s, ensure_ascii=False).encode())
                else:
                    self._send(404, "text/plain", b"404")
            except (BrokenPipeError, ConnectionResetError):
                pass

    for i in range(30):          # cổng có thể còn bận vài giây sau khi khởi động lại service
        try:
            srv = ThreadingHTTPServer(("0.0.0.0", port), H)
            break
        except OSError as e:
            if i == 0:
                log(f"Trang xem: cổng {port} bận ({e!r}), thử lại ...")
            time.sleep(2)
    else:
        log(f"Trang xem: không mở được cổng {port} -> bỏ qua (ghi vẫn chạy)")
        return None
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    log(f"Trang xem góc camera: http://<IP box>:{port}")
    return srv
