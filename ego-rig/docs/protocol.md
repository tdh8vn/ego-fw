# Giao thức Pico → host (GĐ3, `fw_main`)

Kiểm tra 2026-12-01 (Windows, camera 60 fps, 20 s, `host/pico_dump.py`): 1204 gói STROBE, 0 lỗi CRC, 0 mất seq,
chu kỳ 16 662,7 µs σ 0,48 µs (60,014 fps), phơi sáng 15 944 µs.

IMU (fw_main 0.2.0, 2026-12-02, trên TV box, board rev G): 6611 gói/16,6 s, chu kỳ 2507,6 µs σ 0,56 µs (~398,8 Hz,
dao động nội của IMU lệch ~0,3 % so với 400 Hz — dùng `t` của từng gói, đừng giả định 400 Hz), 0 mất seq, 0 lỗi CRC;
đứng yên |a| = 0,998 g. Camera + IMU cùng lúc: STROBE vẫn ghép 472/472 khung (100 %).

USB CDC (baud bỏ qua). Mọi số nguyên **little-endian**. Mọi thời gian là `time_us_64()` của Pico (µs từ lúc boot),
đồng hồ chuẩn duy nhất của rig.

## Khung gói

| Byte | Trường | Ghi chú |
|---|---|---|
| 0–1 | `0xA5 0x5A` | đồng bộ |
| 2 | `type` | loại gói |
| 3 | `len` | số byte payload (0–255) |
| 4 … 4+len−1 | payload | |
| cuối 2 byte | CRC16 | CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF, không đảo, không XOR cuối) tính trên `type, len, payload`; LE |

Host đọc lại từ `0xA5 0x5A` kế tiếp nếu CRC sai.

## Loại gói

| type | Tên | Payload | Tần suất |
|---|---|---|---|
| 0x01 | HELLO | `u16 proto_ver, u32 sys_clk_hz, u8[8] board_id, char[] fw_version` | lúc khởi động và khi host gửi `h` |
| 0x02 | STATUS | `u64 t_us, u32 strobe_n, u32 imu_n, u32 queue_drop, u32 strobe_short, u8 imu_present, u8 flags` | 1 Hz |
| 0x10 | STROBE | `u32 seq, u64 t_rise, u64 t_fall` | mỗi xung camera (gửi khi có cạnh xuống) |
| 0x20 | IMU | `u32 seq, u64 t, i16 ax, ay, az, gx, gy, gz, i16 temp` | mỗi data-ready, ~400 Hz |
| 0x7F | LOG | `char[]` văn bản | khi cần |

- `seq` tăng 1 mỗi gói cùng loại, bắt đầu từ 1 sau khởi động hoặc lệnh `z` → host phát hiện mất gói.
- STROBE: chỉ gửi xung có độ rộng ≥ `min_w` (mặc định 50 µs); xung ngắn hơn chỉ đếm vào `strobe_short`.
  Nhiễu 50 Hz khi camera **không stream** vẫn có thể lọt qua (chu kỳ 20 ms) → host lọc theo fps, hoặc hàn R4 1 MΩ.
- IMU: `t` = `time_us_64()` tại cạnh lên INT1 (data-ready). Dữ liệu thô của ICM-45686 cấu hình Low-Noise, ODR 400 Hz:
  gia tốc ±16 g → **2048 LSB/g**; con quay ±2000 dps → **16,4 LSB/(°/s)**; nhiệt độ °C = `temp / 132,48 + 25`.
  Trục theo chữ in trên module IMU (không đổi trục trong firmware). `seq` = số thứ tự data-ready: lỗ hổng = mẫu bị bỏ
  (loop đọc trễ), firmware còn gửi LOG `imu_miss=N` khi số mẫu bỏ thay đổi.
- Timestamp khung nên dùng: `(t_rise + t_fall) / 2` (giữa cửa sổ phơi sáng, đã kiểm chứng bằng LED).

## Lệnh host → Pico (văn bản, kết thúc `\n`)

| Lệnh | Tác dụng |
|---|---|
| `h` | gửi lại HELLO |
| `z` | reset `seq` và bộ đếm |
| `w<us>` | đặt `min_w` (10–5000 µs) |
