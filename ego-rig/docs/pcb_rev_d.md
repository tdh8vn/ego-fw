# Sync board rev D — không hub, camera dùng dây USB riêng (2026-12-01)

Hai dây USB cùng ra **thành phải** hộp: dây USB-C chữ L cắm thẳng vào camera, và cổng USB-C J4 của sync board (chỉ
cho Pico). Bản rev C (hub FE1.1s, 1 dây) lưu ở `docs/pcb_rev_c.md` và `hardware/sync_board_revC/`; rev B ở `docs/pcb_rev_b.md`.

File KiCad 10: `hardware/sync_board/` (sửa script rồi chạy lại):

    python.exe (KiCad) gen_board.py   # đặt linh kiện + gán net
    python.exe (KiCad) route.py       # Freerouting đi dây + đổ đồng GND hai mặt

Kết quả: `sync_board.kicad_pcb`, `fab/sync_board_gerber.zip`, `fab/bom.csv`, `fab/positions.csv`, `render_*.png`.
DRC: **0 lỗi điện, 0 chưa nối**; 2 cảnh báo vùng chừa lỗ vít chồng vùng chừa Pico (khoảng đồng thật ~1 mm).

## Cơ khí

- 80 × 25 mm, 2 lớp, 1,6 mm; 4 lỗ M2 cách 76,2 × 21,2 mm = trùng lỗ camera.
- Mặt trên (quay ra sau): Pico hàn dán, J4 USB-C ở mép phải, F1, C3, U3, R5/R6.
- Mặt dưới (quay vào camera): J1, J2 **miệng quay vào trong** → phích cắm nằm trong khe 6 mm giữa camera và board,
  dây mảnh vòng qua mép trên. Vùng phích (J1 x 26–35, J2 x 40–55, y 7–16 mm) để trống. Q1, R1, R2, R4 ở x 16–25.

## Linh kiện (12 dòng BOM, đều dễ mua ở VN)

| Ref | Linh kiện | Gói | Ghi chú |
|---|---|---|---|
| U1 | Raspberry Pi Pico | castellated | USB D+/D− qua pad TP3/TP2, 5 V vào VBUS (chân 40) |
| J4 | USB-C 16 pin (HRO TYPE-C-31-M-12) | SMD | R5, R6 = 5,1 kΩ CC → GND |
| U3 | USBLC6-2SC6 | SOT-23-6 | ESD D+/D− |
| F1 | PTC 0,5 A | 1206 | VBUS → +5 V |
| C3 | 10 µF | 0805 | +5 V |
| Q1 | MMBT3904 | SOT-23 | chuyển mức STROBE 1,8 → 3,3 V, **đảo pha** |
| R1 / R4 / R2 | 4,7 kΩ / 47 kΩ / 4,7 kΩ | 0603 | bazơ nối tiếp / bazơ → GND / colectơ kéo lên 3V3 |
| J1 | 1,25 mm 2 pin (PicoBlade / "JST 1.25") | SMD ngang | 1 STROBE, 2 GND |
| J2 | 1,25 mm 7 pin | SMD ngang | 1 INT1, 2 SDI, 3 SCLK, 4 CS, 5 SDO, 6 3V3, 7 GND |
| C1, C2 | 10 µF + 100 nF | 0805/0603 | 3V3 cho IMU |

## Lưu ý

- Firmware: build `fw_main` với `-DSTROBE_INVERTED=1` (Q1 đảo pha).
- Không cắm micro-USB của Pico cùng lúc với J4.
- TV box cần **2 cổng USB** (camera + Pico) — X96W có đúng 2 cổng, chung một root hub USB 2.0.
- Camera: dây **USB-C chữ L** (đầu bẻ 90°), đầu kia USB-A hoặc C tùy TV box; xoay đầu L sao cho dây chạy về phía phải.
