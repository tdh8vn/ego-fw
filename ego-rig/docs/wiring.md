# Nối dây đầy đủ (cập nhật 2026-12-01, đồng bộ bằng STROBE)

Camera chạy firmware `C:\fw\60fps_strobe.bin` (bật R0x3270 = 0x0100): mỗi khung 1 xung STROBE 1,8 V,
cạnh lên = bắt đầu phơi sáng. Đồng bộ dựa vào STROBE → **TRG không cần nữa**.
Mọi chân dùng đều ở hàng phải của Pico (chân 21–40).

| Pico | Chân | Nối tới | Ghi chú |
|---|---|---|---|
| GP21 | 27 | Camera STROBE qua **R1 15 kΩ** | luôn input, **pull none** (pull-down nội làm mất mức 1,8 V) |
| — | — | R4 1 MΩ từ GP21 xuống GND | **tùy chọn**: chống nhiễu 50 Hz khi camera không stream (1,8 V còn ~1,77 V). Không có thì lọc bằng firmware |
| GND | 28 | Camera GND | |
| 3V3 | 36 | ICM-45686 VDD (+VDDIO) | **xác nhận module chạy 3,3 V trước khi cắm** |
| GND | 38 | ICM-45686 GND | |
| GP18 | 24 | ICM-45686 SCLK | SPI0 SCK |
| GP19 | 25 | ICM-45686 SDI | SPI0 TX (MOSI) |
| GP16 | 21 | ICM-45686 SDO | SPI0 RX (MISO) |
| GP17 | 22 | ICM-45686 CS | |
| GP20 | 26 | ICM-45686 INT1 | data-ready, timestamp |
| GP28 | 34 | ICM-45686 CLKIN | tùy chọn GĐ6 |
| GP25 | — | LED onboard | dùng cho `fw_sync_test` |
| — | 30 RUN | **không nối** | chạm GND = reset |

**Không bắt buộc / để trống trên board mới:**
- GP26 (chân 31) nối điểm A: ADC dự phòng, không cần nữa.
- GP22 (chân 29) → R2 15k → TRG, R3 15k TRG → GND: chỉ cho firmware trigger (chưa chạy được). Trên PCB nên để
  footprint R2/R3 không hàn (DNP).
- Camera VCC (5 V), IO: không nối.
