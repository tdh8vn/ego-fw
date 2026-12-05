# Yêu cầu lắp IMU (module ICM-45686 — khách mang đến) — board rev G

## 1. Điện — 7 dây hàn thẳng lên 7 pad ở mặt đồng (mặt dưới) sync board

Dây 28–30 AWG, dài **60–80 mm**, xếp dẹt (phải lọt khe 2 mm phía trên camera). Không cần đầu cắm.

Thứ tự pad (xem `1_mach_in_revG/lap_rap_mat_duoi_dong.pdf`, có tên từng pad), bắt đầu từ đầu **gần lỗ vít**:

| Pad trên board | Tín hiệu | Nối vào chân module (tên hay gặp) | Ghi chú |
|---|---|---|---|
| 3V3 | 3,3 V | VCC / VDD / 3V3 (+ **VDDIO** nếu module tách riêng) | từ Pico, ≤ 50 mA |
| SDO | SDO (MISO) | SDO / AD0 / SA0 / MISO | SPI |
| CS | CS | CS / NCS | SPI, mức thấp tích cực |
| GND | GND | GND | pad có khe thermal |
| SCLK | SCLK | SCL / SCLK / SCK | SPI |
| SDI | SDI (MOSI) | SDA / SDI / MOSI | SPI |
| INT1 | INT1 | INT / INT1 | ngắt data-ready |

Yêu cầu:
- Module chạy được ở **3,3 V** (nếu có ổn áp 5 V→3,3 V trên module thì cấp vào chân 3,3 V/bỏ qua ổn áp).
- Dùng **SPI 4 dây** (không dùng I²C). Điện trở kéo lên I²C có sẵn trên module không ảnh hưởng.
- Bọc co nhiệt mối hàn phía module; phía board nhỏ keo nến/silicon giữ bó dây sau khi hàn để không giật bong pad.

## 2. Cơ khí — gắn lên mặt trong của mặt trước hộp

Module thật: bản "V1.3", khoảng **15 × 18 mm**, 2 lỗ M2 nằm cùng 1 cạnh, tâm cách nhau khoảng 13,95 mm (đo từ ảnh).

- Vị trí: **giữa 2 mắt camera**. Module **xoay ngang**: cạnh có 2 lỗ vít ở **dưới**, hàng chân VCC…INT1 ở **trên**
  (dây đi lên khe phía trên camera).
- Hộp có 2 trụ cao 3 mm: **trụ trái lỗ tròn Ø1,7**, **trụ phải lỗ dạng rãnh** (nhận khoảng cách lỗ 13,2–14,7 mm).
  Bắt vít M2 × 4 tự taro: trụ trái trước, rồi trụ phải (vít ăn vào 2 thành rãnh). Xem
  `2_hop_in_3D/ban_ve_hop_kich_thuoc.pdf`, hình nhìn từ trước — khung nét đứt.
- Sau khi bắt vít, **nhỏ 1 giọt keo CA** giữa module và đầu trụ để module không xoay/rung.
- Gắn **cứng, không đệm cao su**. Cạnh module song song cạnh hộp.
- Chụp ảnh chiều trục X/Y/Z in trên module so với hộp gửi lại.

## 3. Kiểm tra sau khi lắp

Cắm Pico vào máy tính, chạy firmware `fw_main`: gói STATUS báo `imu_present = 1`.
