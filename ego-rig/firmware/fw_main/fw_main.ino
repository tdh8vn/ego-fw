// fw_main — firmware chính (GĐ3): timestamp STROBE camera (+ khung IMU cho GĐ1), gửi gói nhị phân + CRC16.
// Giao thức: docs/protocol.md. Nối dây: docs/wiring.md.
//
//   GP21 (chân 27) <- Camera STROBE qua 15 kΩ   LUÔN INPUT, pull none (1,8 V)
//   GP26 (chân 31)                                LUÔN INPUT (khóa output)
//   Board tự nhận khi khởi động: GP7 (chân 10) nối GND trên board = rev H.
//     rev G (dây hàn): SPI0 GP16 MISO, GP17 CS, GP18 SCK, GP19 MOSI ; GP20 <- INT1 ; STROBE vào thẳng (không đảo)
//     rev H (IMU trên board): SPI0 GP4 MISO, GP1 CS, GP2 SCK, GP3 MOSI ; GP0 <- INT1 ;
//                             STROBE qua NPN đảo -> GP21 THẤP khi STROBE cao (firmware tự đảo sườn)
//
// IMU ICM-45686 (GĐ1): WHO_AM_I 0x72 = 0xE9. Cấu hình: LN, 400 Hz, ±16 g (2048 LSB/g), ±2000 dps (16,4 LSB/°/s),
// INT1 data-ready (xung, đẩy-kéo, mức cao) -> GP20. Mốc thời gian = time_us_64() tại cạnh lên INT1 (ngắt GPIO),
// dữ liệu đọc burst ở loop. Bản đồ thanh ghi theo driver TDK (hal_tdk icm456xx: inv_imu_regmap_le.h, inv_imu_defs.h).
// Lệnh chẩn đoán (kết thúc bằng \n): 'i' (WHO_AM_I + 128 thanh ghi), 'p' (kiểm dây), 'c' (quét I2C bit-bang).

#include <Arduino.h>
#include "hardware/gpio.h"
#include "hardware/spi.h"
#include "pico/unique_id.h"

static const char *FW_VERSION = "fw_main 0.3.0";
static const uint16_t PROTO_VER = 1;

static const uint PIN_STROBE = 21, PIN_ADC = 26;
static uint PIN_MISO = 16, PIN_CS = 17, PIN_SCK = 18, PIN_MOSI = 19, PIN_INT1 = 20;   // rev G (đổi khi dò ra rev H)
static const uint PIN_REV_STRAP = 7;   // GP7: rev H nối GND, rev G để hở (kéo lên -> 1)
static char board_rev = 'G';

enum : uint8_t { T_HELLO = 0x01, T_STATUS = 0x02, T_STROBE = 0x10, T_IMU = 0x20, T_LOG = 0x7F };

// ---------------- CRC + gửi gói ----------------
static uint16_t crc16(const uint8_t *p, size_t n, uint16_t c = 0xFFFF) {
  while (n--) {
    c ^= (uint16_t)(*p++) << 8;
    for (int i = 0; i < 8; i++) c = (c & 0x8000) ? (c << 1) ^ 0x1021 : (c << 1);
  }
  return c;
}

static void send_pkt(uint8_t type, const void *payload, uint8_t len) {
  uint8_t buf[4 + 255 + 2];
  buf[0] = 0xA5; buf[1] = 0x5A; buf[2] = type; buf[3] = len;
  memcpy(buf + 4, payload, len);
  uint16_t c = crc16(buf + 2, 2 + len);
  buf[4 + len] = c & 0xFF;
  buf[5 + len] = c >> 8;
  Serial.write(buf, 6 + len);
}

static void send_log(const char *s) { send_pkt(T_LOG, s, (uint8_t)min(strlen(s), (size_t)255)); }

// ---------------- STROBE ----------------
struct __attribute__((packed)) StrobePkt { uint32_t seq; uint64_t t_rise, t_fall; };
#define NQ 128
static volatile StrobePkt sq[NQ];
static volatile uint32_t sq_h = 0, sq_t = 0;
static volatile uint32_t strobe_seq = 0, strobe_short = 0, queue_drop = 0;
static volatile uint32_t min_w = 50;
static volatile uint64_t t_rise = 0;
static volatile bool have_rise = false;

// Board rev C dùng transistor MMBT3904 chuyển mức -> STROBE bị ĐẢO ở GP21 (cạnh xuống = bắt đầu phơi sáng).
// Mạch phíp / rev B (nối thẳng hoặc buffer không đảo): 0.  Sync board rev C: 1.
#ifndef STROBE_INVERTED
#define STROBE_INVERTED 0
#endif
// Đầu xung STROBE: rev G cạnh lên; rev H (NPN đảo) cạnh xuống. STROBE_INVERTED=1 đảo thêm lần nữa (thử nghiệm).
static uint32_t EV_START = STROBE_INVERTED ? GPIO_IRQ_EDGE_FALL : GPIO_IRQ_EDGE_RISE;
static uint32_t EV_END = STROBE_INVERTED ? GPIO_IRQ_EDGE_RISE : GPIO_IRQ_EDGE_FALL;

// IMU data-ready: chỉ ghi mốc thời gian ở đây (ngắn, không làm trễ ngắt STROBE dùng chung callback).
static volatile uint64_t imu_t_drdy = 0;
static volatile uint32_t imu_drdy_cnt = 0;

static void on_gpio(uint gpio, uint32_t ev) {
  uint64_t t = time_us_64();
  if (gpio == PIN_INT1) {
    if (ev & GPIO_IRQ_EDGE_RISE) { imu_t_drdy = t; imu_drdy_cnt++; }
    return;
  }
  if (gpio != PIN_STROBE) return;
  if (ev & EV_START) { t_rise = t; have_rise = true; }
  if ((ev & EV_END) && have_rise) {
    have_rise = false;
    if (t - t_rise < min_w) { strobe_short++; return; }
    uint32_t h = sq_h, n = (h + 1) % NQ;
    if (n == sq_t) { queue_drop++; return; }
    sq[h].seq = ++strobe_seq;
    sq[h].t_rise = t_rise;
    sq[h].t_fall = t;
    sq_h = n;
  }
}

// ---------------- IMU (khung cho GĐ1) ----------------
static bool imu_present = false;
static uint32_t imu_n = 0;
static const uint8_t IMU_REG_WHO_AM_I = 0x72;   // đã kiểm trên module thật
static const uint8_t IMU_WHO_AM_I_VAL = 0xE9;   // đã kiểm trên module thật

static void spi_xfer(const uint8_t *tx, uint8_t *rx, size_t n) {
  if (tx && rx) spi_write_read_blocking(spi0, tx, rx, n);
  else if (tx) spi_write_blocking(spi0, tx, n);
  else spi_read_blocking(spi0, 0, rx, n);
}
static void spi_mode(int mode) {
  spi_set_format(spi0, 8, mode ? SPI_CPOL_1 : SPI_CPOL_0, mode ? SPI_CPHA_1 : SPI_CPHA_0, SPI_MSB_FIRST);
}

static uint8_t imu_read(uint8_t reg) {
  uint8_t tx[2] = {(uint8_t)(reg | 0x80), 0}, rx[2] = {0, 0};
  gpio_put(PIN_CS, 0);
  spi_xfer(tx, rx, 2);
  gpio_put(PIN_CS, 1);
  return rx[1];
}

// Thanh ghi ICM-45686 (bank 0, truy cập trực tiếp) — theo hal_tdk icm456xx inv_imu_regmap_le.h / inv_imu_defs.h
enum : uint8_t {
  R_ACCEL_DATA_X1 = 0x00,   // 0x00..0x0D: ax ay az gx gy gz temp (mỗi trục 2 byte)
  R_PWR_MGMT0 = 0x10,       // [1:0] accel mode, [3:2] gyro mode; 3 = Low-Noise
  R_INT1_CONFIG0 = 0x16,    // bit2 = data-ready
  R_INT1_CONFIG1 = 0x17,
  R_INT1_CONFIG2 = 0x18,    // bit0 polarity (1 = mức cao), bit1 mode (0 = xung), bit2 drive (0 = đẩy-kéo)
  R_INT1_STATUS0 = 0x19,    // bit7 reset_done, bit2 drdy
  R_ACCEL_CONFIG0 = 0x1B,   // [3:0] ODR, [6:4] FS
  R_GYRO_CONFIG0 = 0x1C,    // [3:0] ODR, [7:4] FS
  R_REG_MISC2 = 0x7F,       // bit1 soft reset
};
static const uint8_t ODR_400HZ = 0x7, ACC_FS_16G = 0x1, GYR_FS_2000DPS = 0x1;
// Thứ tự byte dữ liệu: mặc định little-endian (byte thấp ở địa chỉ thấp). Nếu thử thực tế thấy sai: -DIMU_DATA_BIG_ENDIAN=1
#ifndef IMU_DATA_BIG_ENDIAN
#define IMU_DATA_BIG_ENDIAN 0
#endif
static const uint IMU_SPI_HZ = 4000000;      // dây 60–80 mm: 4 MHz là dư (chip chịu 24 MHz)

static bool imu_running = false;
static uint32_t imu_miss = 0;                 // mẫu bị bỏ (loop đọc chậm hơn 1 chu kỳ data-ready)
static uint32_t imu_handled = 0;

static void imu_write(uint8_t reg, uint8_t v) {
  uint8_t tx[2] = {(uint8_t)(reg & 0x7F), v};
  gpio_put(PIN_CS, 0);
  spi_xfer(tx, nullptr, 2);
  gpio_put(PIN_CS, 1);
}

static void imu_burst(uint8_t reg, uint8_t *dst, size_t n) {
  uint8_t a = reg | 0x80;
  gpio_put(PIN_CS, 0);
  spi_xfer(&a, nullptr, 1);
  spi_xfer(nullptr, dst, n);
  gpio_put(PIN_CS, 1);
}

static int16_t imu_i16(const uint8_t *p) {
  return IMU_DATA_BIG_ENDIAN ? (int16_t)((p[0] << 8) | p[1]) : (int16_t)((p[1] << 8) | p[0]);
}

struct __attribute__((packed)) ImuPkt { uint32_t seq; uint64_t t; int16_t ax, ay, az, gx, gy, gz, temp; };

static void send_logf(const char *fmt, ...);

// Khởi động IMU sau imu_probe(): reset mềm, cấu hình, bật INT1 data-ready.
static void imu_start() {
  imu_running = false;
  gpio_set_irq_enabled(PIN_INT1, GPIO_IRQ_EDGE_RISE, false);
  if (!imu_present) return;
  imu_write(R_REG_MISC2, 0x02);                 // soft reset
  delay(2);                                     // TDK: chờ 1 ms
  imu_read(0x72);                               // giao dịch đầu sau reset: chốt lại chế độ SPI
  uint8_t st = imu_read(R_INT1_STATUS0);
  uint8_t w = imu_read(0x72);
  if (w != 0xE9) { send_logf("IMU: sau reset WHO_AM_I=0x%02X -> bo", w); imu_present = false; return; }
  imu_write(R_ACCEL_CONFIG0, (ACC_FS_16G << 4) | ODR_400HZ);
  imu_write(R_GYRO_CONFIG0, (GYR_FS_2000DPS << 4) | ODR_400HZ);
  imu_write(R_INT1_CONFIG2, 0x01);              // mức cao, xung, đẩy-kéo
  imu_write(R_INT1_CONFIG1, 0x00);
  imu_write(R_INT1_CONFIG0, 0x04);              // chỉ data-ready
  imu_write(R_PWR_MGMT0, 0x0F);                 // accel LN + gyro LN
  delay(60);                                    // gyro khởi động
  uint8_t c[3] = {imu_read(R_ACCEL_CONFIG0), imu_read(R_GYRO_CONFIG0), imu_read(R_PWR_MGMT0)};
  spi_set_baudrate(spi0, IMU_SPI_HZ);
  imu_read(R_INT1_STATUS0);                     // xóa cờ cũ
  noInterrupts();
  imu_handled = imu_drdy_cnt;
  interrupts();
  gpio_set_irq_enabled(PIN_INT1, GPIO_IRQ_EDGE_RISE, true);
  imu_running = true;
  send_logf("IMU start: reset_done=%d ACCEL_CONFIG0=%02X GYRO_CONFIG0=%02X PWR_MGMT0=%02X (400 Hz, 16 g, 2000 dps)",
            (st >> 7) & 1, c[0], c[1], c[2]);
}

// Gọi trong loop: có data-ready mới -> đọc burst 0x00..0x0D, gửi gói IMU với mốc thời gian của cạnh INT1.
static void imu_service() {
  if (!imu_running) return;
  noInterrupts();
  uint32_t cnt = imu_drdy_cnt;
  uint64_t t = imu_t_drdy;
  interrupts();
  if (cnt == imu_handled) return;
  uint8_t b[14];
  imu_burst(R_ACCEL_DATA_X1, b, sizeof b);
  uint32_t now = imu_drdy_cnt;
  if (now != cnt) {                             // mẫu mới chen giữa lúc đọc: không chắc dữ liệu thuộc mốc nào -> bỏ
    imu_miss += now - imu_handled;
    imu_n += now - imu_handled;                 // seq vẫn tăng -> host thấy lỗ hổng
    imu_handled = now;
    return;
  }
  imu_miss += cnt - imu_handled - 1;
  imu_n += cnt - imu_handled;                   // seq = số thứ tự data-ready (lỗ hổng = mẫu bị bỏ)
  imu_handled = cnt;
  ImuPkt p;
  p.seq = imu_n;
  p.t = t;
  p.ax = imu_i16(b + 0); p.ay = imu_i16(b + 2); p.az = imu_i16(b + 4);
  p.gx = imu_i16(b + 6); p.gy = imu_i16(b + 8); p.gz = imu_i16(b + 10);
  p.temp = imu_i16(b + 12);
  send_pkt(T_IMU, &p, sizeof p);
}

static void send_logf(const char *fmt, ...) {
  char s[200];
  va_list ap;
  va_start(ap, fmt);
  vsnprintf(s, sizeof s, fmt, ap);
  va_end(ap);
  send_log(s);
}

static void imu_probe();

// Lệnh 'c': thử IMU qua I2C bit-bang trên 2 dây SDA=GP19, SCL=GP18 (open-drain, dùng điện trở kéo lên của module).
// CS (GP17) giữ mức cao. Nếu IMU trả lời -> chip sống, đang ở chế độ I2C (thường do dây CS hở).
#define I2C_SDA PIN_MOSI
#define I2C_SCL PIN_SCK
static void od(uint p, int v) {            // v=0: kéo xuống; v=1: thả (input, module kéo lên)
  if (v) gpio_set_dir(p, false);
  else { gpio_put(p, 0); gpio_set_dir(p, true); }
  delayMicroseconds(10);
}
static void i2c_start() { od(I2C_SDA, 1); od(I2C_SCL, 1); od(I2C_SDA, 0); od(I2C_SCL, 0); }
static void i2c_stop() { od(I2C_SDA, 0); od(I2C_SCL, 1); od(I2C_SDA, 1); }
static bool i2c_wbyte(uint8_t b) {
  for (int i = 7; i >= 0; i--) { od(I2C_SDA, (b >> i) & 1); od(I2C_SCL, 1); od(I2C_SCL, 0); }
  od(I2C_SDA, 1); od(I2C_SCL, 1);
  bool ack = !gpio_get(I2C_SDA);
  od(I2C_SCL, 0);
  return ack;
}
static uint8_t i2c_rbyte(bool ack) {
  uint8_t b = 0;
  od(I2C_SDA, 1);
  for (int i = 0; i < 8; i++) { od(I2C_SCL, 1); b = (b << 1) | gpio_get(I2C_SDA); od(I2C_SCL, 0); }
  od(I2C_SDA, ack ? 0 : 1); od(I2C_SCL, 1); od(I2C_SCL, 0); od(I2C_SDA, 1);
  return b;
}
static int i2c_read_reg(uint8_t addr, uint8_t reg) {
  i2c_start();
  if (!i2c_wbyte(addr << 1)) { i2c_stop(); return -1; }
  if (!i2c_wbyte(reg)) { i2c_stop(); return -2; }
  i2c_start();
  if (!i2c_wbyte((addr << 1) | 1)) { i2c_stop(); return -3; }
  uint8_t v = i2c_rbyte(false);
  i2c_stop();
  return v;
}
static void imu_i2c_test() {
  const uint bus[] = {I2C_SDA, I2C_SCL};
  for (uint p : bus) { gpio_init(p); gpio_disable_pulls(p); gpio_set_dir(p, false); }
  gpio_init(PIN_CS); gpio_set_dir(PIN_CS, true); gpio_put(PIN_CS, 1);
  gpio_init(PIN_MISO); gpio_disable_pulls(PIN_MISO); gpio_set_dir(PIN_MISO, false);   // AD0 để module tự quyết
  send_logf("i2c: SDA=%d SCL=%d (thả, phải =1)", gpio_get(I2C_SDA), gpio_get(I2C_SCL));
  int found = 0;
  for (uint8_t a = 0x08; a < 0x78; a++) {
    i2c_start();
    bool ack = i2c_wbyte(a << 1);
    i2c_stop();
    if (ack) {
      found++;
      send_logf("i2c: thiet bi o dia chi 0x%02X, reg 0x72=%d, reg 0x75=%d, reg 0x00=%d", a, i2c_read_reg(a, 0x72),
                i2c_read_reg(a, 0x75), i2c_read_reg(a, 0x00));
    }
  }
  send_logf("i2c: quet xong, %d thiet bi", found);
  imu_probe();   // trả chân về SPI
  imu_start();
}

// Lệnh 'i': chẩn đoán IMU — WHO_AM_I ở SPI mode 3 và mode 0, mức chân, và 128 thanh ghi đầu (bank 0).
static void imu_diag() {
  for (int mode = 3; mode >= 0; mode -= 3) {
    spi_mode(mode);
    uint8_t a = imu_read(IMU_REG_WHO_AM_I), b = imu_read(IMU_REG_WHO_AM_I), c = imu_read(IMU_REG_WHO_AM_I);
    send_logf("diag mode%d WHO_AM_I(0x%02X) = %02X %02X %02X", mode, IMU_REG_WHO_AM_I, a, b, c);
  }
  spi_mode(3);
  send_logf("diag board rev %c", board_rev);
  send_logf("diag pins: INT1=%d MISO(CS cao)=%d", gpio_get(PIN_INT1), gpio_get(PIN_MISO));
  for (int base = 0; base < 0x80; base += 16) {
    char s[80];
    int n = snprintf(s, sizeof s, "reg %02X:", base);
    for (int r = 0; r < 16; r++) n += snprintf(s + n, sizeof s - n, " %02X", imu_read(base + r));
    send_log(s);
  }
  uint8_t w = imu_read(IMU_REG_WHO_AM_I);
  imu_present = (w == IMU_WHO_AM_I_VAL);
}

// Lệnh 'p': kiểm dây IMU — từng chân thành input kéo xuống (~50 kΩ). Module có điện trở kéo lên (~10 kΩ) trên
// dây nào thì chân đó đọc 1 (dây thông + module có điện); đọc 0 = dây hở, module không có điện, hoặc chân không có kéo lên.
static void imu_pins() {
  const uint pins[] = {PIN_MISO, PIN_CS, PIN_SCK, PIN_MOSI, PIN_INT1};
  const char *names[] = {"MISO/AD0", "CS", "SCLK", "MOSI/SDA", "INT1"};
  for (int i = 0; i < 5; i++) {
    uint p = pins[i];
    send_logf("pin %s = GP%u", names[i], p);
    gpio_init(p);
    gpio_set_dir(p, false);
    gpio_pull_down(p);
    delay(5);
    int lo = gpio_get(p);
    gpio_pull_up(p);
    delay(5);
    int hi = gpio_get(p);
    send_logf("pin %s: keo xuong->%d, keo len->%d", names[i], lo, hi);
  }
  imu_probe();   // trả các chân về SPI + dò lại
  imu_start();
}

// Nhận board theo chân GP7 (rev H nối GND) và cấu hình SPI0 + INT1 + cực tính STROBE tương ứng.
static char detect_board() {
  gpio_init(PIN_REV_STRAP);
  gpio_set_dir(PIN_REV_STRAP, false);
  gpio_pull_up(PIN_REV_STRAP);
  delay(2);
  char rev = gpio_get(PIN_REV_STRAP) ? 'G' : 'H';
  gpio_disable_pulls(PIN_REV_STRAP);
  if (rev == 'G') gpio_pull_up(PIN_REV_STRAP);   // rev G: giữ kéo lên cho chân không dùng khỏi trôi
  return rev;
}

static void imu_pins_setup(char rev) {
  board_rev = rev;
  if (rev == 'H') { PIN_INT1 = 0; PIN_CS = 1; PIN_SCK = 2; PIN_MOSI = 3; PIN_MISO = 4; }
  else { PIN_MISO = 16; PIN_CS = 17; PIN_SCK = 18; PIN_MOSI = 19; PIN_INT1 = 20; }
  bool inv = (rev == 'H') != (STROBE_INVERTED != 0);
  EV_START = inv ? GPIO_IRQ_EDGE_FALL : GPIO_IRQ_EDGE_RISE;
  EV_END = inv ? GPIO_IRQ_EDGE_RISE : GPIO_IRQ_EDGE_FALL;
  spi_init(spi0, 1000000);
  spi_set_format(spi0, 8, SPI_CPOL_1, SPI_CPHA_1, SPI_MSB_FIRST);   // SPI mode 3
  gpio_set_function(PIN_MISO, GPIO_FUNC_SPI);
  gpio_set_function(PIN_SCK, GPIO_FUNC_SPI);
  gpio_set_function(PIN_MOSI, GPIO_FUNC_SPI);
  gpio_pull_down(PIN_MISO);            // không có IMU -> đọc 0x00 thay vì trôi
  gpio_init(PIN_CS);
  gpio_set_dir(PIN_CS, true);
  gpio_put(PIN_CS, 1);
  gpio_init(PIN_INT1);
  gpio_set_dir(PIN_INT1, false);
}

static void imu_probe() {
  gpio_set_irq_enabled(PIN_INT1, GPIO_IRQ_EDGE_RISE, false);
  imu_pins_setup(detect_board());
  delay(20);                           // IMU cần vài ms sau khi cấp nguồn
  imu_read(IMU_REG_WHO_AM_I);          // giao dịch đầu: chốt chế độ SPI (tắt I2C) của IMU
  delay(1);
  uint8_t w = imu_read(IMU_REG_WHO_AM_I);
  imu_present = (w == IMU_WHO_AM_I_VAL);
  char s[96];
  snprintf(s, sizeof s, "IMU WHO_AM_I(0x%02X)=0x%02X -> %s, board rev %c (%s)", IMU_REG_WHO_AM_I, w,
           imu_present ? "co IMU" : "khong co IMU", board_rev, board_rev == 'H' ? "SPI0 GP0-4, STROBE dao" : "SPI0 GP16-20");
  send_log(s);
}

// ---------------- HELLO / STATUS ----------------
static void send_hello() {
  uint8_t p[2 + 4 + 8 + 32];
  uint16_t v = PROTO_VER;
  uint32_t clk = clock_get_hz(clk_sys);
  pico_unique_board_id_t id;
  pico_get_unique_board_id(&id);
  memcpy(p, &v, 2);
  memcpy(p + 2, &clk, 4);
  memcpy(p + 6, id.id, 8);
  size_t n = strlen(FW_VERSION);
  memcpy(p + 14, FW_VERSION, n);
  send_pkt(T_HELLO, p, 14 + n);
}

struct __attribute__((packed)) StatusPkt {
  uint64_t t_us; uint32_t strobe_n, imu_n, queue_drop, strobe_short; uint8_t imu_present, flags;
};

static void send_status() {
  StatusPkt s;
  s.t_us = time_us_64();
  s.strobe_n = strobe_seq;
  s.imu_n = imu_n;
  s.queue_drop = queue_drop;
  s.strobe_short = strobe_short;
  s.imu_present = imu_present;
  s.flags = 0;
  send_pkt(T_STATUS, &s, sizeof s);
}

static void handle_cmd(const String &c) {
  if (!c.length()) return;
  if (c[0] == 'h') send_hello();
  else if (c[0] == 'z') {
    noInterrupts();
    strobe_seq = strobe_short = queue_drop = 0;
    imu_n = imu_miss = 0;
    imu_handled = imu_drdy_cnt;
    sq_t = sq_h;
    interrupts();
    send_log("reset bo dem");
  } else if (c[0] == 'c') {
    imu_i2c_test();
  } else if (c[0] == 'p') {
    imu_pins();
  } else if (c[0] == 'i') {
    imu_diag();
  } else if (c[0] == 'w') {
    long v = c.substring(1).toInt();
    if (v >= 10 && v <= 5000) min_w = v;
    char s[40];
    snprintf(s, sizeof s, "min_w=%lu us", (unsigned long)min_w);
    send_log(s);
  }
}

void setup() {
  Serial.begin(115200);
  uint32_t t0 = millis();
  while (!Serial && millis() - t0 < 2000) delay(10);
  const uint ins[] = {PIN_STROBE, PIN_ADC};
  for (uint p : ins) {
    gpio_init(p);
    gpio_set_dir(p, false);
    gpio_disable_pulls(p);
    gpio_set_oeover(p, GPIO_OVERRIDE_LOW);   // không bao giờ lái output
  }
  send_hello();
  imu_probe();                         // nhận board (G/H) trước khi bật ngắt: quyết định cực tính STROBE và chân IMU
  gpio_set_irq_enabled_with_callback(PIN_STROBE, GPIO_IRQ_EDGE_RISE | GPIO_IRQ_EDGE_FALL, true, &on_gpio);
  send_logf("board rev %c, STROBE dau xung = %s", board_rev, EV_START == GPIO_IRQ_EDGE_FALL ? "canh xuong" : "canh len");
  imu_start();
}

void loop() {
  static String line;
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') { handle_cmd(line); line = ""; }
    else if (line.length() < 32) line += ch;
  }
  while (sq_t != sq_h) {
    StrobePkt p;
    p.seq = sq[sq_t].seq; p.t_rise = sq[sq_t].t_rise; p.t_fall = sq[sq_t].t_fall;
    sq_t = (sq_t + 1) % NQ;
    send_pkt(T_STROBE, &p, sizeof p);
  }
  imu_service();
  static uint32_t next = 1000, miss_reported = 0;
  if ((int32_t)(millis() - next) >= 0) {
    next += 1000;
    send_status();
    if (imu_miss != miss_reported) { miss_reported = imu_miss; send_logf("imu_miss=%lu", (unsigned long)imu_miss); }
  }
}
