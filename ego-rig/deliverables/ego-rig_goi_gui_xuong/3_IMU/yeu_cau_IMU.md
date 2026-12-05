# Yêu cầu lắp IMU (module ICM-45686 — khách mang đến)

Module IMU chưa có bản vẽ. Nhờ xưởng **gia công/chỉnh theo module thật** theo các yêu cầu dưới.

## 1. Điện — nối vào đầu cắm J2 trên sync board

Dây: cáp **1,25 mm 7 chân (Molex PicoBlade, hay bán là "JST 1.25")**, bấm sẵn 1 đầu cắm vào J2, đầu kia hàn vào module.
Chiều dài **60–80 mm**, 7 sợi 28–30 AWG, xếp dẹt (phải lọt khe 2 mm phía trên camera).

**Thứ tự chân J2 của board rev F (mạch 1 lớp)** — xếp theo thứ tự chân Pico để đi dây 1 lớp:

| J2 chân | Tín hiệu | Nối vào chân module (tên hay gặp) | Ghi chú |
|---|---|---|---|
| 1 | SDO (MISO) | SDO / AD0 / SA0 / MISO | SPI |
| 2 | CS | CS / NCS | SPI, mức thấp tích cực |
| 3 | GND | GND | |
| 4 | SCLK | SCL / SCLK / SCK | SPI |
| 5 | SDI (MOSI) | SDA / SDI / MOSI | SPI |
| 6 | 3V3 | VCC / VDD / 3V3 (+ **VDDIO** nếu module tách riêng) | 3,3 V từ Pico, ≤ 50 mA |
| 7 | INT1 | INT / INT1 | ngắt data-ready |

(Nếu dùng board 2 lớp rev E dự phòng: thứ tự J2 khác — 1 INT1, 2 SDI, 3 SCLK, 4 CS, 5 SDO, 6 3V3, 7 GND.)

Yêu cầu:
- Module phải chạy được ở **3,3 V** (nếu có ổn áp 5 V→3,3 V trên module thì cấp vào chân 3,3 V/bỏ qua ổn áp).
- Dùng giao tiếp **SPI 4 dây** (không dùng I²C). Nếu module có điện trở kéo lên I²C trên SDA/SCL thì vẫn chạy SPI được.
- Nếu module có chân chọn giao thức / CS bị kéo cố định thì cần để CS nối ra J2-2 (rev F).
- Bọc co nhiệt từng mối hàn; dán cố định đoạn dây gần module để không giật mối hàn.

## 2. Cơ khí — gắn lên mặt trong của mặt trước hộp

- Vị trí: **giữa 2 mắt camera**, tâm module trùng tâm ngang của hộp, ngang tâm 2 mắt.
- Hộp đã có sẵn **2 trụ Ø4,4 cao 3 mm, lỗ Ø1,7 (vít M2 tự taro), cách nhau 15 mm** theo phương ngang
  (xem `2_hop_in_3D/ban_ve_hop_kich_thuoc.pdf`, hình nhìn từ trước — khung nét đứt).
- Vùng trống cho module: tối đa ~**40 × 20 mm**, dày tối đa ~**10 mm** tính từ mặt trong mặt trước
  (phía sau là mặt trước camera).
- Nếu lỗ module khác 15 mm: sửa tham số `IMU_HOLE_DX` (nửa khoảng cách lỗ), `IMU_W`, `IMU_H`, `IMU_SO`
  trong `2_hop_in_3D/gen_enclosure.py` rồi chạy `python gen_enclosure.py` để xuất lại STL; hoặc chỉnh trực tiếp
  trên file STL.
- Gắn **cứng, không đệm cao su** (IMU phải dính chặt với camera qua thân hộp). Mặt chip song song mặt trước hộp,
  cạnh module song song cạnh hộp.
- Ghi lại chiều trục X/Y/Z in trên module so với hộp (chụp ảnh gửi lại).

## 3. Kiểm tra sau khi lắp

Cắm Pico vào máy tính, chạy firmware `fw_main`: gói STATUS báo `imu_present = 1` (đọc được WHO_AM_I).
