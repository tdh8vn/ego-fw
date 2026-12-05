// fw_sync_test — kiểm tra ghép khung camera <-> xung STROBE bằng LED onboard (GP25).
//
// Nối dây: Camera STROBE --R1 15k-- GP21 (chân 27, LUÔN INPUT, pull none), GND chung.
// Camera dùng firmware 60fps_strobe.bin: mỗi khung 1 xung STROBE, cạnh lên = bắt đầu phơi sáng,
// cạnh xuống = kết thúc phơi sáng.
//
// Nguyên lý: sau cạnh lên STROBE thứ k, bật LED một xung rộng W µs trễ d_k µs, d_k quét
// 0, step, 2*step ... max rồi quay lại. Host quay LED, đo độ sáng từng khung và kiểm tra:
// khung chứa LED <=> xung LED chồng lên cửa sổ [rise, fall] của STROBE tương ứng.
//
// Dòng gửi lên (text, 115200, USB CDC):
//   S,<k>,<t_rise_us>,<t_fall_us>          mỗi xung STROBE (gửi khi có cạnh xuống)
//   L,<k>,<d_us>,<t_on_us>,<t_off_us>      mỗi xung LED (k = STROBE đã kích nó)
//   #...                                   chú thích
// Lệnh (kết thúc Enter): w<us> rộng LED, p<us> bước quét, m<us> trễ tối đa, g chạy, x dừng LED, r reset k.

#include <Arduino.h>
#include "hardware/gpio.h"
#include "pico/time.h"

static const char *FW_VERSION = "0.1.0";
static const uint PIN_STROBE = 21;   // INPUT
static const uint PIN_ADC = 26;      // INPUT (khóa output)
static const uint LED_GPIO = 25;      // LED onboard

static volatile uint32_t led_w = 300, step_us = 250, max_us = 40000;
static volatile bool led_on_enabled = false;

// ---- hàng đợi sự kiện ISR -> loop ----
struct Ev { uint8_t type; uint32_t k; uint32_t a; uint64_t t1, t2; };
#define NQ 256
static volatile Ev q[NQ];
static volatile uint32_t qh = 0, qt = 0, qdrop = 0;
static void push(uint8_t type, uint32_t k, uint32_t a, uint64_t t1, uint64_t t2) {
  uint32_t h = qh, n = (h + 1) % NQ;
  if (n == qt) { qdrop++; return; }
  q[h].type = type; q[h].k = k; q[h].a = a; q[h].t1 = t1; q[h].t2 = t2;
  qh = n;
}

// ---- STROBE ----
static volatile uint32_t k_cnt = 0;
static volatile uint64_t t_rise = 0;
static volatile bool have_rise = false;

// ---- LED ----
static volatile uint32_t sweep_i = 0;
static volatile bool led_busy = false;
static volatile uint32_t led_k = 0, led_d = 0;
static volatile uint64_t led_t_on = 0;

static int64_t led_off_cb(alarm_id_t, void *) {
  gpio_put(LED_GPIO, 0);
  uint64_t t = time_us_64();
  push('L', led_k, led_d, led_t_on, t);
  led_busy = false;
  return 0;
}

static int64_t led_on_cb(alarm_id_t, void *) {
  gpio_put(LED_GPIO, 1);
  led_t_on = time_us_64();
  add_alarm_at(from_us_since_boot(led_t_on + led_w), led_off_cb, nullptr, true);
  return 0;
}

static void on_strobe(uint gpio, uint32_t ev) {
  uint64_t t = time_us_64();
  if (gpio != PIN_STROBE) return;
  if (ev & GPIO_IRQ_EDGE_RISE) {
    t_rise = t;
    have_rise = true;
    uint32_t k = ++k_cnt;
    if (led_on_enabled && !led_busy) {
      uint32_t nsteps = max_us / step_us + 1;
      uint32_t d = (sweep_i % nsteps) * step_us;
      sweep_i++;
      led_busy = true;
      led_k = k;
      led_d = d;
      if (d < 5) led_on_cb(0, nullptr);
      else add_alarm_at(from_us_since_boot(t + d), led_on_cb, nullptr, true);
    }
  }
  if ((ev & GPIO_IRQ_EDGE_FALL) && have_rise) {
    push('S', k_cnt, 0, t_rise, t);
    have_rise = false;
  }
}

static void help() {
  Serial.printf("# fw_sync_test v%s  LED w=%lu us, buoc=%lu us, max=%lu us, %s\n", FW_VERSION,
                (unsigned long)led_w, (unsigned long)step_us, (unsigned long)max_us, led_on_enabled ? "CHAY" : "DUNG");
  Serial.println("# lenh: w<us> p<us> m<us> g x r");
}

static void handle_cmd(const String &c) {
  if (!c.length()) return;
  char k = c[0];
  long v = c.substring(1).toInt();
  if (k == 'w' && v >= 20 && v <= 5000) led_w = v;
  else if (k == 'p' && v >= 20 && v <= 10000) step_us = v;
  else if (k == 'm' && v >= 0 && v <= 200000) max_us = v;
  else if (k == 'g') { sweep_i = 0; led_on_enabled = true; }
  else if (k == 'x') led_on_enabled = false;
  else if (k == 'r') { noInterrupts(); k_cnt = 0; sweep_i = 0; interrupts(); }
  help();
}

void setup() {
  Serial.begin(115200);
  uint32_t t0 = millis();
  while (!Serial && millis() - t0 < 3000) delay(10);
  const uint ins[] = {PIN_STROBE, PIN_ADC};
  for (uint p : ins) {
    gpio_init(p);
    gpio_set_dir(p, false);
    gpio_disable_pulls(p);                     // pull-down + 15k làm mất mức 1,8 V
    gpio_set_oeover(p, GPIO_OVERRIDE_LOW);     // không bao giờ lái output
  }
  gpio_init(LED_GPIO);
  gpio_set_dir(LED_GPIO, true);
  gpio_put(LED_GPIO, 0);
  gpio_set_irq_enabled_with_callback(PIN_STROBE, GPIO_IRQ_EDGE_RISE | GPIO_IRQ_EDGE_FALL, true, &on_strobe);
  help();
}

void loop() {
  static String line;
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\n' || ch == '\r') { handle_cmd(line); line = ""; }
    else line += ch;
  }
  while (qt != qh) {
    Ev e;
    e.type = q[qt].type; e.k = q[qt].k; e.a = q[qt].a; e.t1 = q[qt].t1; e.t2 = q[qt].t2;
    qt = (qt + 1) % NQ;
    if (e.type == 'S')
      Serial.printf("S,%lu,%llu,%llu\n", (unsigned long)e.k, (unsigned long long)e.t1, (unsigned long long)e.t2);
    else
      Serial.printf("L,%lu,%lu,%llu,%llu\n", (unsigned long)e.k, (unsigned long)e.a, (unsigned long long)e.t1,
                    (unsigned long long)e.t2);
  }
  static uint32_t last_drop = 0;
  if (qdrop != last_drop) { last_drop = qdrop; Serial.printf("# mat %lu su kien\n", (unsigned long)qdrop); }
}
