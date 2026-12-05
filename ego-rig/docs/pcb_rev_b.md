# Board chính (sync board) — mạch cho PCB (cập nhật 2026-12-01, rev B)

Đồng bộ bằng STROBE (camera chạy `60fps_strobe.bin`). Đã bỏ: TRG, R2/R3, ADC GP26, CLKIN.
Rev B thêm **U2 buffer chuyển mức 1,8 V → 3,3 V** vì RP2040 ở 3,3 V chỉ cam kết V_IH ≥ 2,0 V
(mạch phíp rev A chạy được nhờ ngưỡng thực tế ~1,5 V, không có biên an toàn).

## Linh kiện (BOM)

| Ký hiệu | Linh kiện | Gói | Ghi chú |
|---|---|---|---|
| U1 | Raspberry Pi Pico (RP2040) | module | cắm trên 2 hàng rào cái 2,54 mm × 20, hoặc hàn castellated |
| U2 | **SN74LV1T34DBVR** (buffer 1 cổng, vào tương thích 1,8 V) | SOT-23-5 | V_CC 3,3 V, V_IH min 1,35 V. Thay thế: SN74LV1T125DBVR (nối /OE xuống GND). **Không** dùng 74LVC1G17/74HC14 (V_IH ~2,3 V) |
| J1 | JST-GH 1,25 mm 2 pin, có khóa | SMD/THT | 1 STROBE, 2 GND → header camera chân 4 (Strobe), 5 (GND) |
| J2 | JST-GH 1,25 mm 7 pin, có khóa | SMD/THT | tới board IMU, cáp ≤ 15 cm. Thứ tự: 1 INT1, 2 SDI, 3 SCLK, 4 CS, 5 SDO, 6 3V3, 7 GND (để 5 đường SPI/INT1 lớp trên không bắt chéo) |
| R1 | 1 kΩ | 0603 | nối tiếp STROBE, hạn dòng/ESD vào U2 |
| R4 | 100 kΩ | 0603 | kéo ngõ vào U2 xuống GND (chống nhiễu 50 Hz khi camera không stream) |
| C1 | 10 µF 10 V | 0805 | 3V3–GND sát J2 |
| C2 | 100 nF | 0603 | 3V3–GND sát J2 |
| C3 | 100 nF | 0603 | sát chân 5 (VCC) U2 |

## Sơ đồ chân U2 (SOT-23-5, DBV)

| Chân | Tên | Nối |
|---|---|---|
| 1 | NC | để trống |
| 2 | A | R1 / R4 (net STROBE_IN) |
| 3 | GND | GND |
| 4 | Y | U1 chân 27 (GP21) |
| 5 | VCC | 3V3 + C3 |

*(Kiểm lại với datasheet TI trước khi đặt hàng.)*

## Netlist

| Net | Nối |
|---|---|
| STROBE_CAM | J1-1 — R1 |
| STROBE_IN | R1 — U2-2 (A) — R4 |
| STROBE_3V3 | U2-4 (Y) — U1 chân 27 (GP21) |
| GND | U1 chân 28, 38 — J1-2 — J2-7 — U2-3 — R4 — C1 — C2 — C3 |
| 3V3 | U1 chân 36 (3V3 OUT) — U2-5 — J2-6 — C1 — C2 — C3 |
| IMU_SCLK | U1 chân 24 (GP18) — J2-3 |
| IMU_SDI (MOSI) | U1 chân 25 (GP19) — J2-2 |
| IMU_SDO (MISO) | U1 chân 21 (GP16) — J2-5 |
| IMU_CS | U1 chân 22 (GP17) — J2-4 |
| IMU_INT1 | U1 chân 26 (GP20) — J2-1 |

Các chân Pico còn lại để trống. **Không** nối chân 30 (RUN), VBUS/VSYS, camera VCC.
Firmware không đổi (GP21 input, pull none; rev B GP21 nhận 3,3 V push-pull).

## Bố trí / layout (2 lớp, Pico hàn dán castellated — bản phác 2026-12-01)

Pico là bản Raspberry Pi Pico chuẩn (mạch "2.22"), mép castellated, có 3 lỗ SWD ở đầu đối diện USB và TP1–TP6 ở mặt dưới.

- Kích thước ~ **70 × 30 mm**. Pico 51 × 21 mm hàn dán ở nửa dưới bên trái, USB thò ra mép trái.
- **Gầm Pico (mặt trên PCB) không đặt linh kiện, không có đồng hở**: phủ mặt nạ hàn, via dưới Pico phải tented
  (TP1–TP6 của Pico nằm sát mặt PCB).
- Chừa trống vùng 3 lỗ SWD (SWDIO/GND/SWCLK) của Pico.
- Lớp trên: 5 đường INT1/SDI/SCLK/CS/SDO từ chân 26, 25, 24, 22, 21 đi lên dải 4 mm **phía trên Pico** rồi lồng nhau
  xuống J2 ở mép phải (không bắt chéo).
- U2, R1, R4, C3 ở mặt trên, trong khe giữa mép Pico và các đường SPI, cạnh chân 21–27.
- Lớp dưới: STROBE (J1-1 → via → R1 → U2-A; U2-Y → via → chân 27) và 3V3 (chân 36 → U2-VCC, C1, C2, J2-6).
- J1 ở góc trên phải, J2 ở mép phải; C1, C2 sát J2. Đổ đồng GND hai mặt, via GND cạnh chân 28, 38, J1-2, J2-7.
- 3 lỗ M2 ở các góc còn trống (góc trên phải dành cho J1).
- Board IMU (riêng): ICM-45686 3,3 V, tụ lọc sát IC theo datasheet, bắt vít cứng vào camera giữa hai mắt.
Muốn dùng lại trigger sau này: J1 3 pin + chân TRG qua cầu 15k/15k từ GP22 (chân 29) — xem `docs/wiring.md`.
