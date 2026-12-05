// fw_trigger_test — Pico phát xung TRG cho camera (firmware trigger 0245) và timestamp STROBE.
//
// Nối dây (xem docs/wiring.md):
//   GP22 (chân 29) --R2 15k--+-- Camera TRG        (3,3 V -> ~1,65 V, TRG 1,8 V kích cạnh lên)
//                            +--R3 15k-- GND (chân 33)
//   Camera STROBE --R1 15k-- GP21 (chân 27) + GP26 (chân 31)   LUÔN INPUT
//   Camera GND -- GND (chân 28)
//
// TRG tạo bằng PWM slice 3 kênh A, tick 1 µs: cạnh lên tại mỗi lần counter quay về 0,
// ngắt WRAP ghi time_us_64() của cạnh lên đó.
// Lệnh serial (115200, kết thúc bằng Enter):
//   f<n>  đặt fps (16..60), ví dụ f30      w<n>  độ rộng xung TRG µs (10..10000), ví dụ w1000
//   s     dừng TRG (giữ GP22 thấp)          g     chạy lại TRG
//   p0/p1/p2  pull GP21: none/down/up (mặc định none, vì 1,8 V qua 15k + pull-down chỉ còn ~1,4 V)
// Mỗi giây in: số xung TRG, số cạnh lên STROBE, độ trễ cạnh STROBE so với TRG gần nhất, độ rộng STROBE.

#include <Arduino.h>
#include "hardware/gpio.h"
#include "hardware/irq.h"
#include "hardware/pwm.h"

static const char *FW_VERSION = "0.1.0";
static const uint PIN_TRG = 22;      // PWM slice 3 A, OUTPUT (qua cầu phân áp)
static const uint PIN_STROBE = 21;   // INPUT
static const uint PIN_ADC = 26;      // INPUT (không dùng ở đây, chỉ khóa output)

static uint slice;
static volatile uint32_t fps = 30, width_us = 1000;
static volatile bool running = false;

static volatile uint64_t last_trg_us = 0;
static volatile uint32_t trg_n = 0;

static volatile uint64_t last_rise_us = 0;
static volatile uint32_t rise_n = 0, fall_n = 0;
static volatile uint64_t delay_sum = 0, width_sum = 0;
static volatile uint32_t delay_min = 0xFFFFFFFF, delay_max = 0;

static void on_pwm_wrap() {
  pwm_clear_irq(slice);
  last_trg_us = time_us_64();
  trg_n++;
}

static void on_strobe(uint gpio, uint32_t ev) {
  uint64_t t = time_us_64();
  if (gpio != PIN_STROBE) return;
  if (ev & GPIO_IRQ_EDGE_RISE) {
    last_rise_us = t;
    rise_n++;
    uint64_t lt = last_trg_us;
    if (lt) {
      uint32_t d = (uint32_t)(t - lt);
      delay_sum += d;
      if (d < delay_min) delay_min = d;
      if (d > delay_max) delay_max = d;
    }
  }
  if ((ev & GPIO_IRQ_EDGE_FALL) && last_rise_us) {
    width_sum += (uint32_t)(t - last_rise_us);
    fall_n++;
  }
}

static void lock_inputs() {
  const uint pins[] = {PIN_STROBE, PIN_ADC};
  for (uint p : pins) {
    gpio_init(p);
    gpio_set_dir(p, false);
    gpio_disable_pulls(p);
    gpio_set_oeover(p, GPIO_OVERRIDE_LOW);   // không bao giờ lái output
  }
  gpio_set_input_enabled(PIN_STROBE, true);
}

static void trg_stop() {
  running = false;
  pwm_set_enabled(slice, false);
  gpio_init(PIN_TRG);
  gpio_put(PIN_TRG, 0);
  gpio_set_dir(PIN_TRG, true);   // giữ thấp: TRG nghỉ ở mức thấp
}

static void trg_start() {
  uint32_t period = 1000000u / fps;
  uint32_t w = width_us < period / 2 ? width_us : period / 2;
  float div = (float)clock_get_hz(clk_sys) / 1e6f;   // 1 tick = 1 µs
  pwm_config c = pwm_get_default_config();
  pwm_config_set_clkdiv(&c, div);
  pwm_config_set_wrap(&c, period - 1);
  pwm_init(slice, &c, false);
  pwm_set_chan_level(slice, PWM_CHAN_A, w);
  pwm_set_counter(slice, 0);
  gpio_set_function(PIN_TRG, GPIO_FUNC_PWM);
  pwm_clear_irq(slice);
  pwm_set_irq_enabled(slice, true);
  pwm_set_enabled(slice, true);
  running = true;
  Serial.printf("# TRG chay: %lu fps, chu ky %lu us, rong %lu us\n",
                (unsigned long)fps, (unsigned long)period, (unsigned long)w);
}

static void help() {
  Serial.printf("\n=== fw_trigger_test v%s ===\n", FW_VERSION);
  Serial.println("# lenh: f<fps> w<us> s g h l p0/p1/p2");
  Serial.println("# cot: t_s trg/s strobe_len/s strobe_xuong/s tre_tb_us tre_min tre_max rong_tb_us");
}

static void handle_cmd(const String &c) {
  if (!c.length()) return;
  char k = c[0];
  long v = c.substring(1).toInt();
  if (k == 'f' && v >= 16 && v <= 60) { fps = v; if (running) trg_start(); }
  else if (k == 'w' && v >= 10 && v <= 10000) { width_us = v; if (running) trg_start(); }
  else if (k == 's') { trg_stop(); Serial.println("# TRG dung"); }
  else if (k == 'g') trg_start();
  else if (k == 'h' || k == 'l') {   // giữ TRG mức cao/thấp tĩnh để đo bằng đồng hồ
    trg_stop();
    gpio_put(PIN_TRG, k == 'h');
    Serial.printf("# TRG giu muc %s (GP22 %s, TRG ~%s)\n", k == 'h' ? "CAO" : "THAP",
                  k == 'h' ? "3,3 V" : "0 V", k == 'h' ? "1,65 V" : "0 V");
  }
  else if (k == 'p' && v >= 0 && v <= 2) {
    if (v == 1) gpio_pull_down(PIN_STROBE); else if (v == 2) gpio_pull_up(PIN_STROBE); else gpio_disable_pulls(PIN_STROBE);
    Serial.printf("# pull GP21 = %ld\n", v);
  } else help();
}

void setup() {
  Serial.begin(115200);
  uint32_t t0 = millis();
  while (!Serial && millis() - t0 < 3000) delay(10);
  lock_inputs();
  slice = pwm_gpio_to_slice_num(PIN_TRG);
  irq_set_exclusive_handler(PWM_IRQ_WRAP, on_pwm_wrap);
  irq_set_enabled(PWM_IRQ_WRAP, true);
  gpio_set_irq_enabled_with_callback(PIN_STROBE, GPIO_IRQ_EDGE_RISE | GPIO_IRQ_EDGE_FALL, true, &on_strobe);
  trg_stop();   // mặc định KHÔNG phát, chờ lệnh 'g'
  help();
}

void loop() {
  static String line;
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') { handle_cmd(line); line = ""; }
    else line += ch;
  }
  static uint32_t next = millis() + 1000;
  if ((int32_t)(millis() - next) >= 0) {
    next += 1000;
    noInterrupts();
    uint32_t tn = trg_n, rn = rise_n, fn = fall_n, dmin = delay_min, dmax = delay_max;
    uint64_t ds = delay_sum, ws = width_sum;
    trg_n = rise_n = fall_n = 0; delay_sum = width_sum = 0; delay_min = 0xFFFFFFFF; delay_max = 0;
    interrupts();
    uint32_t hi = 0;
    for (int i = 0; i < 200; i++) { hi += gpio_get(PIN_STROBE); delayMicroseconds(50); }
    Serial.printf("%.1f muc_cao=%lu%% %lu %lu %lu %.1f %ld %ld %.1f\n", time_us_64() / 1e6, (unsigned long)(hi / 2),
                  (unsigned long)tn, (unsigned long)rn, (unsigned long)fn,
                  rn ? (double)ds / rn : -1.0, rn ? (long)dmin : -1L, rn ? (long)dmax : -1L,
                  fn ? (double)ws / fn : -1.0);
  }
}
