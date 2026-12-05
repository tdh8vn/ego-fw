# Sync board rev C — 1 dây USB-C cho camera + Pico (2026-12-01)

Bản rev B (không hub, buffer SN74LV1T34) lưu ở `docs/pcb_rev_b.md`.

File KiCad 10: `hardware/sync_board/`, sinh bằng script (sửa script rồi chạy lại, đừng sửa tay rồi chạy script đè):

    python.exe (KiCad) gen_board.py   # đặt linh kiện + gán net
    python.exe (KiCad) route.py       # Freerouting đi dây + đổ đồng GND hai mặt

Kết quả: `sync_board.kicad_pcb`, `fab/sync_board_gerber.zip` (Gerber + khoan), `fab/bom.csv`, `fab/positions.csv`,
ảnh `render_top.png`, `render_bottom.png`. DRC (kicad-cli): **0 lỗi điện, 0 chưa nối**; còn 2 cảnh báo vùng chừa lỗ vít
chồng vùng chừa Pico (khoảng cách đồng thật ~1 mm, chấp nhận).

## Cơ khí

- 80 × 25 mm, 2 lớp, 1,6 mm. 4 lỗ M2 (Ø2,2) cách nhau **76,2 × 21,2 mm = trùng lỗ camera** → bắt chồng sau camera
  bằng trụ đồng M2 ≥ 6 mm.
- **Mặt trên** (quay ra ngoài): Pico hàn dán castellated (micro-USB của Pico ở mép trái), hub, USB-C ở mép phải.
- **Mặt dưới** (quay vào camera): J1 STROBE, J2 IMU (miệng ra mép trên), J3 USB camera (miệng ra mép dưới, sát đầu cắm
  USB giữa mép dưới camera), Q1 + R1/R2/R4, C1/C2/C8.

## Linh kiện (chọn loại dễ mua ở VN)

| Ref | Linh kiện | Gói | Ghi chú |
|---|---|---|---|
| U1 | Raspberry Pi Pico | castellated | USB D+/D− qua pad TP3/TP2, 5 V vào VBUS (chân 40) |
| U4 | **FE1.1s** hub USB 2.0 4 cổng (STT) | SSOP-28 0,635 mm | cổng 1 → camera, cổng 2 → Pico, cổng 3/4 bỏ trống |
| Y1 | Thạch anh 12 MHz (CL 16–20 pF, ±50 ppm) | SMD 5032 2 chân | tụ tải có sẵn trong FE1.1s |
| R7 | 2,7 kΩ **1 %** | 0603 | REXT |
| R8, R9, R10 | 10 kΩ | 0603 | XRSTJ, OVCJ kéo lên 3,3 V hub; +5 V → VBUSM |
| C4, C5 / C6, C7 | 10 µF + 100 nF / 10 µF + 100 nF | 0805/0603 | VDD5 / VD33F |
| J4 | USB-C 16 pin (HRO TYPE-C-31-M-12) | SMD | R5, R6 = 5,1 kΩ CC → GND |
| U3 | USBLC6-2SC6 | SOT-23-6 | ESD D+/D− đầu vào |
| F1 | PTC 0,75 A | 1206 | VBUS → +5 V |
| Q1 | **MMBT3904** | SOT-23 | chuyển mức STROBE 1,8 → 3,3 V, **đảo pha** |
| R1 / R4 / R2 | 4,7 kΩ / 47 kΩ / 4,7 kΩ | 0603 | bazơ nối tiếp / bazơ → GND / colectơ kéo lên 3V3 |
| J1 | 1,25 mm 2 pin (PicoBlade, bán là "JST 1.25") | SMD ngang | 1 STROBE, 2 GND |
| J2 | 1,25 mm 7 pin | SMD ngang | 1 INT1, 2 SDI, 3 SCLK, 4 CS, 5 SDO, 6 3V3, 7 GND |
| J3 | 1,25 mm **5 pin** | SMD ngang | 1 +5 V, 2 D−, 3 D+, 4 GND, 5 CC (qua R11 56 kΩ lên +5 V) → dây mềm 5–8 cm sang **đầu đực USB-C hàn dây** cắm vào camera |
| C1, C2 / C8 | 10 µF + 100 nF / 10 µF | | 3V3 cho IMU / 5 V cho camera |

## Lưu ý

- **Firmware**: rev C đảo pha STROBE → build `fw_main` với `-DSTROBE_INVERTED=1` (mặc định 0 cho mạch phíp).
- Không cắm micro-USB của Pico cùng lúc với USB-C của board (hai nguồn 5 V chung VBUS).
- FE1.1s là hub STT: đủ cho camera (high-speed, không qua TT) + Pico (full-speed). Tổng dòng ước < 400 mA.
- D+/D− trên board 2 lớp 1,6 mm không đúng 90 Ω; đường ngắn nên chấp nhận được (hoặc đặt board 0,8–1,0 mm / 4 lớp).
- Dây D+/D− cổng Pico chạy lớp trên dưới thân Pico tới TP2/TP3, có phủ mặt nạ hàn.
- Camera dùng cổng **USB-C cái**: không dùng dây C–C (hai board sát nhau, dây khó uốn). Dùng **đầu đực USB-C hàn dây** (breakout nhỏ có chân VBUS, D−, D+, GND, CC) + 5 sợi dây silicon mảnh 5–8 cm, đầu kia bấm đầu cắm 1,25 mm 5 pin vào J3. Đôi D+/D− nên xoắn nhẹ với nhau.
- Board luôn cấp 5 V cho camera (không thương lượng CC); R11 56 kΩ trên CC cho camera nhận là nguồn USB chuẩn.
- Cần kiểm trước khi đặt: chân Strobe/GND trên header camera cho J1.
