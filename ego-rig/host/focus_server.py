"""Trang web lấy nét camera stereo: xem trực tiếp 2 mắt + chỉ số độ nét từng mắt (tính trong trình duyệt).

Trên TV box (Linux, v4l2):
  systemctl stop ego-recorder          # camera chỉ mở được bởi 1 chương trình
  python3 focus_server.py              # mặc định 2560x720 @10 fps, cổng 8080
  -> mở http://<IP box>:8080 trên điện thoại/máy tính cùng mạng
  Ctrl-C để thoát, rồi: systemctl start ego-recorder
Trên PC Windows (camera cắm thẳng vào PC, OpenCV DirectShow):
  python focus_server.py               # --video 0 = camera số 0; mở http://localhost:8080

Độ nét = phương sai Laplacian trên vùng giữa mỗi mắt (càng cao càng nét). Box chỉ chuyển tiếp JPEG, không giải mã.
"""
import argparse
import os
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


class CvCapture:
    """Đọc camera bằng OpenCV (Windows DirectShow / máy không có v4l2). Trả JPEG như v4l2cap.Capture.read()."""

    def __init__(self, index, width, height, fps):
        import cv2
        self.cv2 = cv2
        api = cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY
        self.cap = cv2.VideoCapture(index, api)
        if not self.cap.isOpened():
            raise SystemExit(f"Không mở được camera {index} (đang bị chương trình khác dùng?)")
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
        self.cap.set(cv2.CAP_PROP_FPS, fps)
        self.cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))   # SAU kích thước (xem wincap.py)
        ok, f = self.cap.read()
        if not ok:
            raise SystemExit(f"Camera {index} không trả khung")
        self.height, self.width = f.shape[:2]
        self.period = 1.0 / max(fps, 1)
        self.t_last = 0.0

    def read(self, timeout=1.0):
        ok, f = self.cap.read()   # camera chạy nhanh hơn --fps: bỏ bớt khung, chỉ mã hóa JPEG theo --fps
        if not ok:
            time.sleep(0.05)
            return None
        now = time.monotonic()
        if now - self.t_last < self.period:
            return None
        self.t_last = now
        ok, jpg = self.cv2.imencode(".jpg", f, [self.cv2.IMWRITE_JPEG_QUALITY, 95])
        return (jpg.tobytes(),) if ok else None

    def close(self):
        self.cap.release()


def open_camera(video, width, height, fps):
    if video.isdigit() or os.name == "nt":
        return CvCapture(int(video) if video.isdigit() else 0, width, height, fps)
    from v4l2cap import Capture
    return Capture(video, width, height, fps)

PAGE = r"""<!doctype html><html lang="vi"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>Lấy nét camera</title>
<style>
body{margin:0;background:#111;color:#eee;font:15px system-ui,sans-serif}
#v{width:100%;display:block}
.row{display:flex;gap:12px;padding:10px}
.eye{flex:1;background:#1d1d1d;border-radius:8px;padding:10px}
.val{font-size:30px;font-variant-numeric:tabular-nums}
.bar{height:14px;background:#333;border-radius:7px;overflow:hidden;margin:6px 0}
.bar i{display:block;height:100%;background:#4caf50}
.peak{color:#aaa;font-size:13px}
canvas.h{width:100%;height:50px;background:#181818}
p{padding:0 10px;color:#bbb;font-size:13px}
button{margin:0 10px 10px;padding:8px 14px;font-size:14px}
</style></head><body>
<img id="v" src="/stream" crossorigin="anonymous">
<div class="row">
 <div class="eye"><b>Mắt TRÁI</b> — so với đỉnh của chính nó<div class="val" id="ql">-</div><div class="bar"><i id="bl"></i></div>
  <div class="peak">chỉ số: <span id="vl">-</span> · đỉnh: <span id="pl">0</span></div><canvas class="h" id="hl" width="300" height="50"></canvas>
  <canvas class="z" id="zl"></canvas></div>
 <div class="eye"><b>Mắt PHẢI</b> — so với đỉnh của chính nó<div class="val" id="qr">-</div><div class="bar"><i id="br"></i></div>
  <div class="peak">chỉ số: <span id="vr">-</span> · đỉnh: <span id="pr">0</span></div><canvas class="h" id="hr" width="300" height="50"></canvas>
  <canvas class="z" id="zr"></canvas></div>
</div>
<button onclick="pk=[0,0];hist=[[],[]]">Xóa đỉnh</button>
<p><b>Không so số giữa 2 mắt</b> — mỗi mắt nhìn hơi khác cảnh, khác độ sáng nên số tuyệt đối luôn lệch.
Chỉnh từng mắt cho tới khi % của mắt đó đạt ~100 % (đỉnh của chính nó). Ô vuông dưới là ảnh phóng 1:1 giữa khung để nhìn bằng mắt.
Chỉ số đã chia cho độ tương phản và làm mượt 5 khung, ít nhảy hơn.</p>
<canvas id="c" style="display:none"></canvas>
<style>canvas.z{width:100%;image-rendering:pixelated;margin-top:6px;background:#000}</style>
<script>
const img=document.getElementById('v'),c=document.getElementById('c'),x=c.getContext('2d',{willReadFrequently:true});
let pk=[0,0],hist=[[],[]],buf=[[],[]];
function sharp(d,w,h){let s=0,s2=0,n=0,a=0,a2=0;const G=new Float32Array(w*h);
 for(let k=0;k<w*h;k++){const v=d[4*k]*.299+d[4*k+1]*.587+d[4*k+2]*.114;G[k]=v;a+=v;a2+=v*v}
 for(let y=1;y<h-1;y++)for(let i=1;i<w-1;i++){const k=y*w+i,L=4*G[k]-G[k-1]-G[k+1]-G[k-w]-G[k+w];s+=L;s2+=L*L;n++}
 const m=s/n,am=a/(w*h),iv=a2/(w*h)-am*am;return 1000*(s2/n-m*m)/Math.max(iv,1)}
function tick(){
 if(img.naturalWidth){const W=img.naturalWidth,H=img.naturalHeight,ew=W/2,rw=Math.round(ew*.4),rh=Math.round(H*.4);
  c.width=rw;c.height=rh;
  for(let e=0;e<2;e++){const s='lr'[e],sx=e*ew+(ew-rw)/2,sy=(H-rh)/2;
   x.drawImage(img,sx,sy,rw,rh,0,0,rw,rh);buf[e].push(sharp(x.getImageData(0,0,rw,rh).data,rw,rh));if(buf[e].length>5)buf[e].shift();
   const r=[...buf[e]].sort((p,q)=>p-q)[buf[e].length>>1];pk[e]=Math.max(pk[e],r);const q=pk[e]?100*r/pk[e]:0;
   document.getElementById('v'+s).textContent=r.toFixed(1);document.getElementById('p'+s).textContent=pk[e].toFixed(1);
   const qe=document.getElementById('q'+s);qe.textContent=q.toFixed(0)+' %';qe.style.color=q>95?'#4caf50':q>80?'#fc3':'#f66';
   document.getElementById('b'+s).style.width=q+'%';
   hist[e].push(r);if(hist[e].length>300)hist[e].shift();
   const hc=document.getElementById('h'+s),g=hc.getContext('2d'),mx=pk[e]*1.1||1;g.clearRect(0,0,300,50);g.strokeStyle='#4caf50';g.beginPath();
   hist[e].forEach((v,i)=>{const yy=50-48*v/mx;i?g.lineTo(i,yy):g.moveTo(i,yy)});g.stroke();
   const zc=document.getElementById('z'+s),zw=Math.min(240,rw),zh=Math.min(160,rh);zc.width=zw;zc.height=zh;
   zc.getContext('2d').drawImage(img,e*ew+(ew-zw)/2,(H-zh)/2,zw,zh,0,0,zw,zh)}}
 setTimeout(tick,200)}
tick();
</script></body></html>"""


class Hub:
    def __init__(self):
        self.frame, self.n, self.cv = None, 0, threading.Condition()

    def put(self, data):
        with self.cv:
            self.frame, self.n = data, self.n + 1
            self.cv.notify_all()

    def get(self, last):
        with self.cv:
            self.cv.wait_for(lambda: self.n != last, timeout=2)
            return self.frame, self.n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video", default="0" if os.name == "nt" else "/dev/egocam",
                    help="/dev/videoN (box) hoặc số camera (PC)")
    ap.add_argument("--size", default="2560x720")
    ap.add_argument("--fps", type=int, default=10)
    ap.add_argument("--port", type=int, default=8080)
    a = ap.parse_args()
    w, h = (int(v) for v in a.size.split("x"))
    cap = open_camera(a.video, w, h, a.fps)
    hub = Hub()

    def grab():
        while True:
            r = cap.read(1.0)
            if r:
                hub.put(r[0])

    threading.Thread(target=grab, daemon=True).start()

    class H(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass

        def do_GET(self):
            if self.path == "/":
                b = PAGE.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(b)))
                self.end_headers()
                self.wfile.write(b)
            elif self.path == "/stream":
                self.send_response(200)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=f")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                n = -1
                try:
                    while True:
                        f, n = hub.get(n)
                        if f is None:
                            continue
                        self.wfile.write(b"--f\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(f))
                        self.wfile.write(f + b"\r\n")
                except (BrokenPipeError, ConnectionResetError):
                    pass
            else:
                self.send_error(404)

    print(f"Camera {cap.width}x{cap.height} @ {a.fps} fps -> http://0.0.0.0:{a.port}  (Ctrl-C để thoát)", flush=True)
    try:
        ThreadingHTTPServer(("0.0.0.0", a.port), H).serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        cap.close()


if __name__ == "__main__":
    main()
