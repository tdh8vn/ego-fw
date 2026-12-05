"""Bộ giải mã gói nhị phân của fw_main (docs/protocol.md). Dùng chung cho recorder và các công cụ test."""
import struct
from dataclasses import dataclass

SYNC = b"\xA5\x5A"
T_HELLO, T_STATUS, T_STROBE, T_IMU, T_LOG = 0x01, 0x02, 0x10, 0x20, 0x7F


def crc16(data: bytes, crc: int = 0xFFFF) -> int:
    for b in data:
        crc ^= b << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) if crc & 0x8000 else (crc << 1)
            crc &= 0xFFFF
    return crc


@dataclass
class Hello:
    proto_ver: int
    sys_clk_hz: int
    board_id: str
    fw_version: str


@dataclass
class Status:
    t_us: int
    strobe_n: int
    imu_n: int
    queue_drop: int
    strobe_short: int
    imu_present: bool
    flags: int


@dataclass
class Strobe:
    seq: int
    t_rise: int
    t_fall: int

    @property
    def t_mid(self) -> int:
        return (self.t_rise + self.t_fall) // 2


@dataclass
class Imu:
    seq: int
    t: int
    acc: tuple
    gyr: tuple
    temp: int


@dataclass
class Log:
    text: str


def decode(ptype: int, p: bytes):
    if ptype == T_STROBE and len(p) == 20:
        return Strobe(*struct.unpack("<IQQ", p))
    if ptype == T_IMU and len(p) == 26:
        v = struct.unpack("<IQ7h", p)
        return Imu(v[0], v[1], v[2:5], v[5:8], v[8])
    if ptype == T_STATUS and len(p) == 26:
        v = struct.unpack("<QIIIIBB", p)
        return Status(v[0], v[1], v[2], v[3], v[4], bool(v[5]), v[6])
    if ptype == T_HELLO and len(p) >= 14:
        ver, clk = struct.unpack("<HI", p[:6])
        return Hello(ver, clk, p[6:14].hex(), p[14:].decode(errors="replace"))
    if ptype == T_LOG:
        return Log(p.decode(errors="replace"))
    return None


class Parser:
    """Nạp byte thô, trả về danh sách gói đã kiểm CRC. Đếm lỗi CRC và byte rác."""

    def __init__(self):
        self.buf = bytearray()
        self.crc_errors = 0
        self.junk_bytes = 0
        self.unknown = 0

    def feed(self, data: bytes):
        self.buf += data
        out = []
        while True:
            i = self.buf.find(SYNC)
            if i < 0:
                keep = 1 if self.buf.endswith(SYNC[:1]) else 0
                self.junk_bytes += len(self.buf) - keep
                del self.buf[:len(self.buf) - keep]
                break
            if i:
                self.junk_bytes += i
                del self.buf[:i]
            if len(self.buf) < 4:
                break
            n = self.buf[3]
            if len(self.buf) < 6 + n:
                break
            frame = bytes(self.buf[2:4 + n])
            c = self.buf[4 + n] | (self.buf[5 + n] << 8)
            if crc16(frame) != c:
                self.crc_errors += 1
                del self.buf[:1]          # trượt 1 byte, tìm SYNC tiếp theo
                continue
            del self.buf[:6 + n]
            pkt = decode(frame[0], frame[2:])
            if pkt is None:
                self.unknown += 1
            else:
                out.append(pkt)
        return out
