# Test đồng bộ camera ↔ Pico (chưa cần ICM-45686)

Mục tiêu: chứng minh **khung hình thứ k ↔ xung STROBE thứ k** và đo được vị trí cửa sổ phơi sáng
so với cạnh STROBE, chỉ bằng đồng hồ của Pico. Không cần linh kiện ngoài.

## Nối dây

| Camera (header 1,25 mm) | Pico | Ghi chú |
|---|---|---|
| STROBE | GP21 (chân 27) | ngõ vào số, timestamp trong ISR |
| STROBE (cùng dây, rẽ nhánh) | GP26/ADC0 (chân 31) | đo điện áp/độ rộng xung bằng ADC |
| GND | GND (chân 28) | nối **trước** mọi dây tín hiệu |
| TRG | GP22 (chân 29) | **chưa nối**, chỉ dùng nếu STROBE không có xung |
| VCC | — | chỉ đo bằng đồng hồ, không nối vào Pico |
| IO | — | bỏ trống |

Pico và camera cắm USB vào cùng một máy (TV box hoặc Windows).
Camera chĩa thẳng vào **LED onboard GP25** của Pico, cách 10–30 cm, LED nằm giữa khung hình.
LED onboard đã có điện trở hạn dòng trên board nên không cần linh kiện thêm.

## An toàn trước khi cắm STROBE vào Pico

1. Đo **VCC** của header so với GND khi camera đang cắm USB:
   3,3 V hoặc 1,8 V thì gần như chắc STROBE cùng mức đó; 5 V thì **không** nối STROBE vào Pico.
2. Nếu có đồng hồ: đo **STROBE ↔ GND** khi camera đang stream.
   Giá trị trung bình phải < 3,3 V (đồng hồ chỉ ra áp trung bình theo duty).
3. GP21/GP26 luôn là input trong mọi firmware của dự án.
4. Nếu STROBE chỉ 1,8 V: ADC vẫn đo được; ngõ vào số GP21 có thể không nhận mức cao ổn định
   (ngưỡng V_IH của RP2040 ở IOVDD 3,3 V ≈ 2 V) → cần level shifter cho GĐ3.

## Nguyên lý test

1. Pico đếm và timestamp mọi cạnh STROBE (`time_us_64()` trong ISR).
2. Sau mỗi STROBE, Pico bật LED một xung ngắn (ví dụ 200 µs) với độ trễ `d` so với cạnh STROBE,
   và tăng dần `d` (ví dụ +100 µs mỗi khung) để quét qua cả chu kỳ khung.
   Mỗi lần bật LED, Pico gửi gói `(strobe_count, t_strobe, t_led_on, t_led_off)`.
3. Host ghi khung hình, đo độ sáng vùng LED trên mỗi khung.
4. Ghép khung k ↔ STROBE k rồi vẽ độ sáng theo `d`:
   - LED sáng trên khung khi xung LED rơi vào cửa sổ phơi sáng → ra được **thời điểm bắt đầu phơi sáng
     so với cạnh STROBE** và **thời gian phơi sáng** (độ chính xác ~ độ rộng xung LED).
   - Nếu độ sáng lại khớp với khung k±1 thì ghép bị lệch một khung → sửa offset trước khi làm tiếp.
5. Kiểm tra thêm: số STROBE = số khung (trừ khung rớt, phát hiện qua host_ts), tần số STROBE = fps camera.

## Kết quả đo bằng đồng hồ (2026-11-30)

Camera: "USB2.0 Camera RGB" (VID 1BCF, PID 2D4F), MJPEG tới 3840×1080@60.
OpenCV/DirectShow phải đặt theo thứ tự size → fps → fourcc, nếu không sẽ rơi về YUY2 10 fps.

| Đo | Kết quả | Ý nghĩa |
|---|---|---|
| VCC ↔ GND | 5,0 V | header đưa thẳng nguồn USB ra, không nói lên mức logic |
| VCC ↔ STROBE, camera nghỉ | 2,7 V | STROBE **thả nổi (high-Z)** khi không stream |
| STROBE ↔ GND, đang stream, exposure 0,12 → 125 ms (`host/strobe_exposure_sweep.py`) | 0,000 V ở mọi mức | STROBE bị **kéo xuống 0 V** khi stream, không thấy xung |

Exposure có tác dụng thật (độ sáng ảnh tăng theo exposure), nên STROBE không đi theo phơi sáng.
Nhiều khả năng **STROBE chưa được bật** (cảm biến cần bật bằng thanh ghi/lệnh riêng của hãng),
hoặc xung cố định quá ngắn (vài µs) để đồng hồ thấy được.
Các số 1–9 mV, 0,2 V và 0,28 V đo trước đó là do que chưa chạm chắc, bỏ qua.

## Thông tin từ hãng Hampo (2026-11-30)

- STROBE: **1,8 V**, cực dương (xung lên), sóng vuông.
- TRG: ngõ vào sóng vuông, **1 xung = 1 khung hình** (chế độ trigger ngoài).

Hệ quả:
- 1,8 V an toàn cho Pico, nhưng **thấp hơn V_IH tối thiểu 2,0 V** của RP2040 (IOVDD 3,3 V).
  Thực tế ngưỡng chuyển thường ~1,5 V nên GP21 *có thể* đọc được khi `pull=none`, nhưng không được đảm bảo.
  Với pull-down nội (~50 kΩ) + 15 kΩ nối tiếp, GP21 chỉ thấy 1,8 × 50/65 ≈ 1,4 V → coi như không đọc được.
  → Trong `fw_strobe_probe` tin chế độ `pull=none` và số liệu ADC.
- Nếu GP21 không đếm ổn định (số cạnh/giây ≠ fps): dịch mức bằng 1 NPN (2N3904/S8050...):
  STROBE –15 kΩ– bazơ, emitơ → GND, colectơ → GP21 bật pull-up nội. Tín hiệu bị đảo
  (STROBE lên = GP21 xuống), timestamp theo cạnh xuống. Hoặc dùng IC 74LVC1T45 (hai nguồn 1,8 V / 3,3 V).
- Trong lần đo đồng hồ, STROBE = 0 V suốt khi stream tự do → có thể STROBE chỉ phát ở chế độ trigger,
  hoặc xung quá ngắn để đồng hồ thấy. `fw_strobe_probe` sẽ phân biệt.
- TRG mở ra phương án đồng bộ tốt hơn: **Pico phát xung TRG** (GP22) → Pico biết chính xác lúc mỗi khung
  được kích, STROBE chỉ còn để xác nhận. **Chưa nối GP22 → TRG** cho tới khi hãng xác nhận mức áp TRG
  (nếu chỉ chịu 1,8 V thì 3,3 V của Pico có thể làm hỏng cảm biến; cần cầu phân áp).

### Datasheet TYVCAM-F2439GS-2 V11 + trả lời lần 2 của hãng

- Cảm biến **onsemi AR0234** (1/2,6", global shutter, điểm ảnh 3 µm, IO 1,8 V), 2 cảm biến ghép side-by-side,
  MJPEG tới 3840×1200@50 / 3840×1080@60 / 2560×720@60; USB 2.0, 5 V, tối đa 1,2 W. FOV 73°×50° (chéo 85°), EFL 4,1 mm.
  Đầu nối trong datasheet chỉ có USB (VCC 5V, D−, D+, GND, GND); header STROBE/TRG không được vẽ.
- **TRG: 1,8 V, kích cạnh lên**, tối đa ~50 Hz. Độ rộng xung tối thiểu: tra datasheet AR0234.
- **Chế độ trigger cần nạp firmware camera riêng**; khi đó không dùng được luồng video chạy tự do
  (chỉ ra khung khi có xung TRG).
- **Hai cảm biến được kích cùng lúc, bắt đầu phơi sáng đồng bộ.**
- Chưa trả lời: STROBE có phát khi chạy tự do không; độ rộng STROBE có bằng thời gian phơi sáng không.
  Chân FLASH của AR0234 mặc định **tắt** (bật bằng thanh ghi), nên STROBE = 0 V khi chạy tự do là hợp lý.

Hướng đồng bộ chọn: **Pico phát TRG** (GP22, output) → Pico timestamp chính xác lúc kích mỗi khung.
GP22 là 3,3 V nên phải qua cầu phân áp 15 kΩ / 15 kΩ → 1,65 V (≤ 1,8 V, trở kháng 7,5 kΩ, sườn ~0,1 µs).
Trước khi nối: đo áp chân TRG lúc nghỉ, và phải có cách nạp lại firmware gốc.

Câu hỏi còn phải hỏi hãng:
1. TRG chịu mức bao nhiêu (1,8 V hay chịu được 3,3 V)? Kích cạnh lên hay xuống? Độ rộng xung tối thiểu, tần số tối đa?
2. Bật/tắt chế độ trigger thế nào (lệnh UVC extension unit, tool, hay firmware riêng)? Không cấp TRG thì có tự chạy như hiện nay không?
3. Ở chế độ chạy tự do (không TRG) STROBE có phát xung không?
4. Độ rộng xung STROBE = thời gian phơi sáng? Cạnh lên trùng lúc bắt đầu phơi sáng?
5. Hai cảm biến trái/phải có được kích cùng lúc không? Tên cảm biến?

## Kết quả `fw_strobe_probe` (2026-11-30, phíp úp dưới Pico, firmware camera gốc)

| Trạng thái camera | GP21 pull=none | pull=down | pull=up | Kết luận |
|---|---|---|---|---|
| Cắm USB, không stream | 50 cạnh/s, chu kỳ 19,93 ms, cao 39 % | 0 | luôn cao | STROBE **thả nổi**, GP21 bắt nhiễu điện lưới 50 Hz (mất khi có pull) |
| Stream 1280×480 MJPG 30 fps (đo 29,99 fps) | 0 cạnh, luôn thấp | 0 | **luôn thấp** | STROBE bị **kéo xuống chủ động** (thắng pull-up ~50 kΩ qua 15 kΩ), không có xung ≥ ~15 ns |

- Đường GP21 ↔ STROBE hoạt động (thấy rõ thả nổi ↔ bị kéo thấp).
- Firmware camera gốc **không phát STROBE** khi chạy tự do — khớp với FLASH của AR0234 mặc định tắt.
- ADC GP26 đọc 0,5–1,3 V lơ lửng, kể cả khi GP21 pull-up đưa nút A lên 3,3 V → **dây GP26 ↔ A chưa thông**, cần kiểm tra.
- Bộ đếm PWM chỉ bắt được xung nếu 1,8 V vượt ngưỡng vào của GP21; ngưỡng này chưa kiểm được vì chưa có xung nào.

## Firmware camera (2026-12-01)

| File | BCD | Ghi chú |
|---|---|---|
| (bản đang có trên camera lúc mua) | 0238 | **chưa có file**, Save Bin của USB CAM SF TOOL chỉ lưu lại file đang mở, không đọc được flash |
| `触发.bin` (trigger) | 0245 | đã nạp 2026-12-01 (Retain Data: LSC) |
| `60帧.bin` (60 khung) | 0242 | khác bản trigger ~88 KB; nhiều khả năng bản chạy tự do 60 fps; chưa biết có STROBE |

Test đầu với trigger 0245 + `fw_trigger_test` + `host/trigger_test.py`:
camera ra **1 khung/giây, ảnh đen** bất kể TRG tắt hay 20/30 Hz (độ rộng 100 µs và 1 ms);
STROBE 0 cạnh. → Camera **không nhận** xung TRG (đang kiểm tra mức áp tại chân TRG).

Test `60帧.bin` (0242, đã nạp 2026-12-01): stream bình thường 1280×480 @ 30 và 60 fps (đo 29,9–30,2 / 59,9–60,2).
STROBE y hệt firmware gốc: nghỉ = thả nổi (pull-up → cao), stream = bị kéo thấp, **0 cạnh** ở pull none/down/up,
exposure 1,95 ms và 15,6 ms. → Bản 0242 **cũng không bật STROBE** (ít nhất không có xung ≥ ngưỡng GP21;
dây ADC GP26 còn hở nên chưa loại trừ hoàn toàn xung 1,8 V dưới ngưỡng).

### Extension unit (XU) của camera — dò trên TV box (2026-12-01)

Chip cầu USB là **Sunplus** (VID 1bcf), không phải Sonix → giao thức XU Sonix (unit 3, ASIC_RW, I2C qua 0x10d0–0x10d9) không áp dụng.
Trên box camera là **/dev/video1** (/dev/video0 là meson-video-decoder).

| Unit | GUID | Số control |
|---|---|---|
| 3 | 0fb885c3-68c2-4547-90f7-8f47579d95fc | 5 (đọc được sel 1, 2; 8 byte) |
| 4 | 63610682-5070-49ab-b8cc-b3855e8d221d | 25 |

Unit 4 sel 22 (64 byte) trả về đúng 64 byte đầu của `60fps.bin` (tiêu đề firmware), nhưng đặt sel 23 (3 byte) không đổi
được vùng đọc → chưa phải bộ đọc flash tổng quát. Selector đọc/ghi thanh ghi cảm biến **chưa xác định**; không ghi thử
selector lạ vì không có tài liệu. Script chỉ đọc: `/tmp/xu_probe.py` trên box (GET_LEN/INFO/CUR/MIN/MAX/DEF).

Unit 4 sel 26 (4 byte, địa chỉ LE) + sel 27 (4 byte) = cửa sổ **đọc RAM nội bộ** chip cầu (theo byte); không có đường thẳng
tới cảm biến.

### Bảng khởi tạo AR0234 trong firmware (tìm 2026-12-01)

Mục 5 byte: `[reg_hi reg_lo val_hi val_lo cờ]`, `00 00 xx xx` = trễ. 4 bảng chế độ trong `60fps.bin` bắt đầu ~0x2a18, 0x2d5b, 0x309e, 0x33e1.
- **`trigger.bin` có thêm mục `32 70 01 00 00` = R0x3270 (LED_FLASH_CONTROL) = 0x0100 → bật FLASH/STROBE**, chèn trước
  `301A = 0x2958`. `60fps.bin` không có → giải thích STROBE = 0.
- Mỗi bảng của `60fps.bin` ghi `0x30B0 = 0x0028` hai lần. Bản vá `C:\fw\60fps_strobe.bin` thay lần thứ hai
  (0x2aef, 0x2e32, 0x3175, 0x34b8) bằng `0x3270 = 0x0100`, 16 byte khác, kích thước giữ nguyên.
  Không thấy checksum đơn giản (sum16).

### ✅ Kết quả bản vá `60fps_strobe.bin` (nạp 2026-12-01, BCD vẫn 0242, Retain LSC)

Camera stream bình thường (ảnh tốt, auto exposure chạy), 1280×480 MJPG. Đo bằng `fw_trigger_test` (TRG tắt):

| Chế độ | fps camera | Cạnh lên STROBE/s | Độ rộng xung TB |
|---|---|---|---|
| 30 fps, auto exposure | 29,9–30,2 | **30** | 15 957 µs |
| 60 fps, auto exposure | 59,8–60,3 | **60** | 15 944 µs |
| 30 fps, DirectShow exposure −9 | 29,9 | 30 | 287 µs |
| 30 fps, DirectShow exposure −6 | 29,9 | 30 | 1 022 µs |
| 60 fps, exposure −9 / −6 | 60 | 60 | 273 / 1 008 µs |

- **1 xung / khung**, độ rộng đi theo thời gian phơi sáng (giá trị exposure của DirectShow không khớp 2^e s với camera này;
  độ rộng STROBE mới là thời gian tích phân thật).
- GP21 đọc được mức 1,8 V trực tiếp với **pull none hoặc pull-up**; pull-down nội làm mất tín hiệu (cầu phân áp 15k/50k ≈ 1,4 V)
  → firmware chính dùng **pull none**.
- Khi camera không stream STROBE thả nổi → bắt nhiễu 50 Hz; firmware chính cần lọc (chỉ tin khi host đang stream,
  hoặc kiểm tra chu kỳ ≈ 1/fps).

### ✅ Test đồng bộ bằng LED (2026-12-01, `fw_sync_test` + `host/sync_test.py`)

1280×480 MJPG 30 fps, auto exposure, Pico và camera cố định, LED cách ~15 cm, 40 s:

- 1201 khung, 1211 xung STROBE (chu kỳ 33 325,3 ± 0,5 µs, phơi sáng 15 957 µs), 0 rớt khung.
- **Ghép khung ↔ STROBE: 1200/1200 đúng ở cả hai mắt** (tương quan 0,999; 589 khung dự đoán sáng đều sáng,
  611 khung dự đoán tối đều tối, 0 sai). Độ lệch chỉ số −1 chỉ do thời điểm bắt đầu đếm.
- Độ sáng LED theo (t_LED − t_rise): tối khi < −0,3 ms, sáng đều 0 → 15,5 ms, tối từ 16 ms
  → **cửa sổ phơi sáng thật = [cạnh lên, cạnh xuống] STROBE**, sai số < bước quét 0,25 ms + độ rộng LED 0,3 ms.
  Hai mắt phơi sáng cùng lúc (cùng kết quả).
- Độ trễ từ cuối phơi sáng tới khi host (Windows, DirectShow) nhận khung ≈ 12,2 ms, σ 0,7 ms.
- Khi Pico/camera bị lắc: xuất hiện xung STROBE lỗi (13–700 µs) → kiểm tra mối hàn STROBE/GND;
  script tự lọc xung rộng < 50 % trung vị hoặc chu kỳ < 60 %.
- Timestamp khung chuẩn để dùng: **giữa cửa sổ phơi sáng = (t_rise + t_fall)/2** theo đồng hồ Pico.

### Hướng dẫn trigger của hãng (TPT_U20-AR0234 V1.2, nhận 2026-12-01)

File: `外部触发TPT_U20_AR0234_使用说明V1211_1_9_translate_2026_261201_104249.pdf` (bản dịch Anh). Áp dụng cho **firmware trigger**:
- Chọn chế độ bằng UVC PU **Backlight Compensation**: 0 = stream tự do, 1 = trigger mềm (tần số đặt bằng **Hue**, 1–120 Hz),
  **2 = trigger phần cứng** (chân Trigger), 3 = chụp 1 khung khi ghi Hue = 120, 4 = nút bấm. Lưu khi tắt nguồn.
- Trigger phần cứng: cạnh lên, 1,8 V, **xung rộng tối thiểu 3 ms**; trễ trigger → phơi sáng/flash 1,456 ms;
  flash (STROBE) dài bằng thời gian phơi sáng. **Phải tắt auto exposure**, đặt exposure thủ công
  (UVC Exposure: bảng 14 mức, Windows −13 … 0 = 1 µs*… 10 000; hoặc ghi thẳng µs qua **Sharpness**).
- Header (theo tài liệu): 1, 2 dự phòng 3,3 V; 3 Trigger (vào, 1,8 V); 4 Strobe/Flash (ra, 1,8 V); 5 GND.
- → Lần test trigger trước sai 2 điều: không đặt Backlight = 2, và xung TRG chỉ 0,1–1 ms (< 3 ms).
- Hãng nói STROBE chỉ có ở chế độ trigger, nhưng bản vá `60fps_strobe.bin` đã cho STROBE ở chế độ stream tự do
  **có auto exposure** — phù hợp camera đeo đầu hơn (ánh sáng thay đổi). Trigger để dành khi cần Pico quyết định thời điểm chụp.

## Việc cần làm

- [ ] Đo VCC/STROBE bằng đồng hồ (người dùng)
- [x] `fw_strobe_probe` / `fw_trigger_test`: STROBE 1 xung/khung, cực dương, độ rộng = phơi sáng (GĐ2, với `60fps_strobe.bin`)
- [x] `fw_sync_test`: ISR STROBE + quét xung LED GP25 (gói text; gói nhị phân để GĐ3)
- [x] `host/sync_test.py`: ghi khung + dòng Pico, tìm vùng LED, ghép khung, độ sáng theo độ trễ
