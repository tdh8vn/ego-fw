# Sync board rev G — SIÊU ĐƠN GIẢN, 1 lớp (2026-12-01)

Rev G = Pico + **1 điện trở** + pad hàn dây. Bỏ transistor MMBT3904, 2 điện trở kéo, 2 tụ và 2 đầu cắm PicoBlade (tiệm
hết linh kiện). Vẫn 1 lớp đồng (mặt dưới), không via, khe ≥ 0,5 mm (nhỏ nhất thực đo 0,64 mm), dây 0,6 mm (3V3 0,8 mm),
dễ ủi mạch. Board, lỗ vít, vị trí Pico **giống rev F**, nên hộp in 3D rev F dùng được luôn.
Rev F (có transistor + đầu cắm): `docs/pcb_rev_f.md`, `hardware/sync_board_revF/`.

File KiCad 10: `hardware/sync_board/` — `gen_board.py` (đặt linh kiện và **đi tay toàn bộ 14 đoạn dây**),
`route.py` (`AUTOROUTE = False`: chỉ đổ đồng GND mặt dưới), `make_schematic.py`.
DRC: 0 lỗi điện, 0 chỗ chưa nối (còn cảnh báo chữ in/vùng chừa lỗ vít, không ảnh hưởng mạch 1 lớp).

## Mạch

| Nối | Ghi chú |
|---|---|
| Pad **STB** → R1 1 kΩ → Pico chân 27 (GP21) | STROBE camera 1,8 V vào thẳng. R1 chỉ để bảo vệ (lỡ cấu hình nhầm GP21 thành output); 470 Ω–2,2 kΩ đều được |
| Pad **GND_CAM** → GND | dây GND của camera |
| 7 pad IMU → chân Pico 36 (3V3), 21, 22, 23 (GND), 24, 25, 26 | mỗi pad nằm ngay trên chân Pico tương ứng |

Thứ tự 7 pad IMU (từ đầu gần lỗ vít, về phía R1): **3V3, SDO, CS, GND, SCLK, SDI, INT1**.
Mạch này giống về điện với mạch phíp lỗ đã hàn tay và đã test (LED 1200/1200, align 100 %).

Firmware: `fw_main` **mặc định** (`STROBE_INVERTED=0`) — chính là bản đang nạp trong Pico.

**Lưu ý STROBE 1,8 V**: datasheet RP2040 cho ngưỡng mức cao tối thiểu ~2,0 V khi IOVDD 3,3 V, nên 1,8 V **thấp hơn
ngưỡng bảo đảm**. Thực tế Pico đọc được ổn định trong mọi lần thử (ngưỡng thật thường ~1,5 V), nhưng không có bảo
đảm khi nhiệt độ thay đổi hoặc với Pico khác. Kiểm tra mỗi buổi ghi: `align.py` phải ghép ~100 % khung với STROBE;
recorder in "strobe 30/s" bằng fps camera. Nếu có lúc lệch, quay lại rev F (thêm transistor).

## Linh kiện

| Ref | Linh kiện | Cách hàn |
|---|---|---|
| U1 | Raspberry Pi Pico bản USB-C + 2 hàng rào chân đực 2,54 mm 1×20 | Pico mặt trên, hàn chân ở mặt đồng, cắt chân thừa còn ~2 mm. **USB-C quay về phía chỗ khoét góc** |
| R1 | Trở cắm 1 kΩ 1/4 W | bẻ chân, nằm sát mặt đồng, hàn chân lên 2 pad vuông cách nhau 10 mm |
| — | Dây 28–30 AWG: 7 sợi IMU (60–80 mm) + 2 sợi STROBE/GND camera | hàn thẳng lên pad, nhỏ keo nến/keo silicon giữ dây cho khỏi giật mối hàn |

Pad GND nối đồng kiểu thermal (có khe quanh pad) để dễ thấy và dễ hàn.

## Xuất file (`hardware/sync_board/fab/`)

- `sync_board_revG_1lop_gerber.zip` (B.Cu, B.Mask, Edge.Cuts, `.drl`) — phay CNC.
- `ui_mach_mat_duoi_IN_THANG_1-1.pdf` — in laser 100 % để ủi (đã kiểm: đúng 80 × 25 mm); `..._LAT_GUONG_1-1.pdf` cho phim.
- `lap_rap_mat_duoi_dong.pdf` (nhìn mặt đồng, có tên từng pad), `lap_rap_mat_tren_Pico.pdf`, `so_do_nguyen_ly.pdf`,
  `bom.csv`, `netlist.csv`, `positions.csv`, `sync_board_revG.step`.

## Rev H (2026-12-03): IMU hàn thẳng lên sync board, chuyển mức STROBE bằng NPN, tụ lọc 3V3

- 1 lớp (đồng mặt dưới, hướng camera). Pico cắm như rev G. Module ICM-45686 V1.3 ở **mặt đồng**, giữa 2 hàng chân Pico,
  mặt in chữ quay vào phíp, kê ~1,5 mm trên 7 chân đực. Không còn dây IMU.
- IMU dùng **SPI0 phần cứng**: INT1→chân 1 (GP0), CS→2 (GP1), SCLK→4 (GP2), MOSI→5 (GP3), MISO→6 (GP4); VCC→36 + C1 10 µF
  + C2 100 nF; GND đổ đồng. Chân 10 (GP7) nối GND làm dấu nhận board.
- STROBE: STB → R1 10k → Q1 NPN (SOT-23) ; R2 10k base-GND ; collector → GP21 + R3 10k lên 3V3. Tín hiệu đảo,
  firmware 0.3.0 tự nhận rev H (GP7 = 0) và bắt sườn xuống làm đầu xung.
- Nguồn: `hardware/sync_board/gen_board.py` (rev G: `hardware/sync_board_revG/`). Gói gửi làm mạch + in hộp:
  `hardware/goi_revH_2026-12-03/`.
