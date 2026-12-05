"""Thu khung MJPEG thô qua V4L2 (mmap), không giải mã — chỉ Linux (TV box Armbian aarch64).

Mỗi khung trả về: (jpeg_bytes, sequence, ts_us, host_mono_us)
  sequence  — bộ đếm khung của driver (nhảy cóc = rớt khung trong driver)
  ts_us     — timestamp của driver (CLOCK_MONOTONIC, uvcvideo đặt ở đầu khung)
  host_mono — CLOCK_MONOTONIC lúc DQBUF xong
"""
import ctypes as C
import fcntl
import mmap
import os
import select
import time

V4L2_BUF_TYPE_VIDEO_CAPTURE = 1
V4L2_MEMORY_MMAP = 1
V4L2_FIELD_ANY = 0


def fourcc(s):
    return ord(s[0]) | ord(s[1]) << 8 | ord(s[2]) << 16 | ord(s[3]) << 24


class v4l2_pix_format(C.Structure):
    _fields_ = [(n, C.c_uint32) for n in ("width", "height", "pixelformat", "field", "bytesperline", "sizeimage",
                                          "colorspace", "priv", "flags", "ycbcr_enc", "quantization", "xfer_func")]


class _fmt_u(C.Union):
    _fields_ = [("pix", v4l2_pix_format), ("raw", C.c_uint8 * 200), ("_align", C.c_void_p)]


class v4l2_format(C.Structure):
    _fields_ = [("type", C.c_uint32), ("fmt", _fmt_u)]


class v4l2_requestbuffers(C.Structure):
    _fields_ = [("count", C.c_uint32), ("type", C.c_uint32), ("memory", C.c_uint32), ("capabilities", C.c_uint32),
                ("flags", C.c_uint8), ("reserved", C.c_uint8 * 3)]


class timeval(C.Structure):
    _fields_ = [("tv_sec", C.c_long), ("tv_usec", C.c_long)]


class v4l2_timecode(C.Structure):
    _fields_ = [("type", C.c_uint32), ("flags", C.c_uint32), ("frames", C.c_uint8), ("seconds", C.c_uint8),
                ("minutes", C.c_uint8), ("hours", C.c_uint8), ("userbits", C.c_uint8 * 4)]


class _buf_m(C.Union):
    _fields_ = [("offset", C.c_uint32), ("userptr", C.c_ulong), ("planes", C.c_void_p), ("fd", C.c_int32)]


class v4l2_buffer(C.Structure):
    _fields_ = [("index", C.c_uint32), ("type", C.c_uint32), ("bytesused", C.c_uint32), ("flags", C.c_uint32),
                ("field", C.c_uint32), ("timestamp", timeval), ("timecode", v4l2_timecode), ("sequence", C.c_uint32),
                ("memory", C.c_uint32), ("m", _buf_m), ("length", C.c_uint32), ("reserved2", C.c_uint32),
                ("request_fd", C.c_int32)]


class v4l2_fract(C.Structure):
    _fields_ = [("numerator", C.c_uint32), ("denominator", C.c_uint32)]


class v4l2_captureparm(C.Structure):
    _fields_ = [("capability", C.c_uint32), ("capturemode", C.c_uint32), ("timeperframe", v4l2_fract),
                ("extendedmode", C.c_uint32), ("readbuffers", C.c_uint32), ("reserved", C.c_uint32 * 4)]


class _parm_u(C.Union):
    _fields_ = [("capture", v4l2_captureparm), ("raw", C.c_uint8 * 200)]


class v4l2_streamparm(C.Structure):
    _fields_ = [("type", C.c_uint32), ("parm", _parm_u)]


def _IOC(d, nr, size):
    return (d << 30) | (size << 16) | (ord("V") << 8) | nr


VIDIOC_S_FMT = _IOC(3, 5, C.sizeof(v4l2_format))
VIDIOC_REQBUFS = _IOC(3, 8, C.sizeof(v4l2_requestbuffers))
VIDIOC_QUERYBUF = _IOC(3, 9, C.sizeof(v4l2_buffer))
VIDIOC_QBUF = _IOC(3, 15, C.sizeof(v4l2_buffer))
VIDIOC_DQBUF = _IOC(3, 17, C.sizeof(v4l2_buffer))
VIDIOC_STREAMON = _IOC(1, 18, C.sizeof(C.c_int))
VIDIOC_STREAMOFF = _IOC(1, 19, C.sizeof(C.c_int))
VIDIOC_S_PARM = _IOC(3, 22, C.sizeof(v4l2_streamparm))


class Capture:
    def __init__(self, dev="/dev/egocam", width=1280, height=480, fps=30, nbuf=8, pixfmt="MJPG"):
        self.fd = os.open(dev, os.O_RDWR | os.O_NONBLOCK)
        f = v4l2_format()
        f.type = V4L2_BUF_TYPE_VIDEO_CAPTURE
        f.fmt.pix.width, f.fmt.pix.height = width, height
        f.fmt.pix.pixelformat = fourcc(pixfmt)
        f.fmt.pix.field = V4L2_FIELD_ANY
        fcntl.ioctl(self.fd, VIDIOC_S_FMT, f)
        self.width, self.height = f.fmt.pix.width, f.fmt.pix.height
        got = f.fmt.pix.pixelformat
        self.pixfmt = "".join(chr((got >> (8 * i)) & 0xFF) for i in range(4))
        p = v4l2_streamparm()
        p.type = V4L2_BUF_TYPE_VIDEO_CAPTURE
        p.parm.capture.timeperframe.numerator, p.parm.capture.timeperframe.denominator = 1, fps
        fcntl.ioctl(self.fd, VIDIOC_S_PARM, p)
        tpf = p.parm.capture.timeperframe
        self.fps = tpf.denominator / tpf.numerator if tpf.numerator else 0
        rb = v4l2_requestbuffers(count=nbuf, type=V4L2_BUF_TYPE_VIDEO_CAPTURE, memory=V4L2_MEMORY_MMAP)
        fcntl.ioctl(self.fd, VIDIOC_REQBUFS, rb)
        self.maps = []
        for i in range(rb.count):
            b = v4l2_buffer(index=i, type=V4L2_BUF_TYPE_VIDEO_CAPTURE, memory=V4L2_MEMORY_MMAP)
            fcntl.ioctl(self.fd, VIDIOC_QUERYBUF, b)
            self.maps.append(mmap.mmap(self.fd, b.length, mmap.MAP_SHARED, mmap.PROT_READ | mmap.PROT_WRITE,
                                       offset=b.m.offset))
            fcntl.ioctl(self.fd, VIDIOC_QBUF, b)
        fcntl.ioctl(self.fd, VIDIOC_STREAMON, C.c_int(V4L2_BUF_TYPE_VIDEO_CAPTURE))

    def read(self, timeout=1.0):
        r, _, _ = select.select([self.fd], [], [], timeout)
        if not r:
            return None
        b = v4l2_buffer(type=V4L2_BUF_TYPE_VIDEO_CAPTURE, memory=V4L2_MEMORY_MMAP)
        fcntl.ioctl(self.fd, VIDIOC_DQBUF, b)
        host = time.clock_gettime_ns(time.CLOCK_MONOTONIC) // 1000
        data = self.maps[b.index][:b.bytesused]
        ts = b.timestamp.tv_sec * 1_000_000 + b.timestamp.tv_usec
        seq = b.sequence
        fcntl.ioctl(self.fd, VIDIOC_QBUF, b)
        return data, seq, ts, host

    def close(self):
        try:
            fcntl.ioctl(self.fd, VIDIOC_STREAMOFF, C.c_int(V4L2_BUF_TYPE_VIDEO_CAPTURE))
        except OSError:
            pass
        for m in self.maps:
            m.close()
        os.close(self.fd)
