// fw_strobe_probe — dò chân STROBE của camera (GĐ2).
//
// Nối dây:  Camera STROBE ──[15 kΩ]──┬── GP21 (chân 27)   ngõ vào số
//                                    └── GP26 (chân 31)   ADC0
//           Camera GND ───────────────── GND  (chân 28)
// Điện trở nối tiếp giới hạn dòng vào diode bảo vệ nếu STROBE > 3,3 V.
// GP21 và GP26 KHÔNG BAO GIỜ được cấu hình output (có cả override phần cứng OE=0).
//
// Mỗi vòng đo 3 chế độ pull trên GP21 (none / down / up), mỗi chế độ in:
//   - số cạnh lên / giây  (bộ đếm PWM slice 2 kênh B, bắt được xung từ ~10 ns)
//   - tỉ lệ thời gian ở mức cao + độ rộng xung trung bình (đếm chu kỳ clock khi mức cao)
//   - khoảng cách / độ rộng xung từ timestamp ISR (time_us_32, để thấy cực tính và chu kỳ)
//   - ADC 500 kS/s trong 131 ms: Vmin, Vmax, số xung thấy được, độ rộng trung bình
// Mở Serial Monitor 115200 (USB CDC). Gõ 'p' + Enter để in lại hướng dẫn.

#include <Arduino.h>
#include "hardware/adc.h"
#include "hardware/dma.h"
#include "hardware/gpio.h"
#include "hardware/pwm.h"

static const char *FW_VERSION = "0.1.0";
static const uint PIN_STROBE = 21;   // PWM slice 2, kênh B
static const uint PIN_ADC = 26;      // ADC0
static const float ADC_VREF = 3.3f;
static const uint32_t WINDOW_MS = 1000;

// ---------------- log cạnh bằng ngắt GPIO ----------------
#define NEDGE 512
static volatile uint32_t edge_t[NEDGE];
static volatile uint8_t edge_rise[NEDGE];
static volatile uint32_t edge_n = 0;
static volatile bool edge_log_on = false;

static void strobe_irq(uint gpio, uint32_t events) {
  uint32_t t = time_us_32();
  if (gpio != PIN_STROBE || !edge_log_on) return;
  uint32_t i = edge_n;
  if (i < NEDGE) {
    edge_t[i] = t;
    edge_rise[i] = (events & GPIO_IRQ_EDGE_RISE) ? 1 : 0;
    // nếu cả hai cạnh dồn vào một lần ngắt (xung ngắn hơn độ trễ ngắt) đánh dấu 2
    if ((events & GPIO_IRQ_EDGE_RISE) && (events & GPIO_IRQ_EDGE_FALL)) edge_rise[i] = 2;
  }
  edge_n = i + 1;
}

static void strobe_pin_setup() {
  gpio_init(PIN_STROBE);                       // SIO, input
  gpio_set_dir(PIN_STROBE, false);
  gpio_set_input_enabled(PIN_STROBE, true);
  gpio_set_function(PIN_STROBE, GPIO_FUNC_PWM); // kênh B làm ngõ vào bộ đếm
  gpio_set_oeover(PIN_STROBE, GPIO_OVERRIDE_LOW); // ép tắt output driver dù chức năng nào
  gpio_set_irq_enabled_with_callback(PIN_STROBE, GPIO_IRQ_EDGE_RISE | GPIO_IRQ_EDGE_FALL, true, &strobe_irq);
}

static void set_pull(int mode) {   // 0 none, 1 down, 2 up
  if (mode == 1) gpio_pull_down(PIN_STROBE);
  else if (mode == 2) gpio_pull_up(PIN_STROBE);
  else gpio_disable_pulls(PIN_STROBE);
}

// Đếm bằng PWM slice: RISING -> số cạnh lên; HIGH -> số chu kỳ clock/div khi mức cao.
// Bộ đếm 16 bit nên đọc liên tục và cộng dồn phần chênh lệch.
static uint64_t pwm_count(enum pwm_clkdiv_mode mode, float div, uint32_t ms) {
  uint slice = pwm_gpio_to_slice_num(PIN_STROBE);
  pwm_config c = pwm_get_default_config();
  pwm_config_set_clkdiv_mode(&c, mode);
  pwm_config_set_clkdiv(&c, div);
  pwm_config_set_wrap(&c, 0xFFFF);
  pwm_init(slice, &c, false);
  pwm_set_counter(slice, 0);
  uint16_t last = 0;
  uint64_t total = 0;
  pwm_set_enabled(slice, true);
  uint64_t end = time_us_64() + (uint64_t)ms * 1000;
  while (time_us_64() < end) {
    uint16_t now = pwm_get_counter(slice);
    total += (uint16_t)(now - last);
    last = now;
  }
  pwm_set_enabled(slice, false);
  uint16_t now = pwm_get_counter(slice);
  total += (uint16_t)(now - last);
  return total;
}

// ---------------- ADC 500 kS/s, 8 bit, DMA ----------------
#define NS 65536
static uint8_t abuf[NS];

static void adc_capture() {
  adc_init();
  adc_gpio_init(PIN_ADC);          // tắt ngõ vào số + pull trên GP26 (vẫn là input)
  adc_select_input(0);
  adc_fifo_setup(true, true, 1, false, true);   // FIFO, DREQ, 8 bit
  adc_set_clkdiv(95);                           // 48 MHz / 96 = 500 kS/s
  int ch = dma_claim_unused_channel(true);
  dma_channel_config cfg = dma_channel_get_default_config(ch);
  channel_config_set_transfer_data_size(&cfg, DMA_SIZE_8);
  channel_config_set_read_increment(&cfg, false);
  channel_config_set_write_increment(&cfg, true);
  channel_config_set_dreq(&cfg, DREQ_ADC);
  adc_fifo_drain();
  dma_channel_configure(ch, &cfg, abuf, &adc_hw->fifo, NS, true);
  adc_run(true);
  dma_channel_wait_for_finish_blocking(ch);
  adc_run(false);
  adc_fifo_drain();
  dma_channel_unclaim(ch);
}

static void adc_report() {
  adc_capture();
  uint8_t mn = 255, mx = 0;
  for (uint32_t i = 0; i < NS; i++) { if (abuf[i] < mn) mn = abuf[i]; if (abuf[i] > mx) mx = abuf[i]; }
  uint8_t th = (uint8_t)((mn + mx) / 2);
  uint32_t runs = 0, high_samples = 0;
  bool prev = abuf[0] > th;
  for (uint32_t i = 0; i < NS; i++) {
    bool h = abuf[i] > th && (mx - mn) > 8;   // bỏ qua nhiễu < ~0,1 V
    if (h) high_samples++;
    if (h && !prev) runs++;
    prev = h;
  }
  float vmin = mn * ADC_VREF / 255.f, vmax = mx * ADC_VREF / 255.f;
  Serial.printf("   ADC(131 ms): Vmin=%.2f V  Vmax=%.2f V  xung_cao=%lu  cao=%.2f%%  rong_tb=%.1f us%s\n",
                vmin, vmax, (unsigned long)runs, 100.f * high_samples / NS,
                runs ? 2.f * high_samples / runs : 0.f,
                vmax > 3.2f ? "  <-- CHẠM TRẦN ADC: mức thật có thể > 3,3 V" : "");
}

static void edge_report() {
  edge_n = 0;
  edge_log_on = true;
  delay(WINDOW_MS);
  edge_log_on = false;
  uint32_t n = edge_n < NEDGE ? edge_n : NEDGE;
  uint32_t rises = 0, both = 0;
  uint64_t hi_sum = 0, per_sum = 0;
  uint32_t hi_n = 0, per_n = 0, last_rise = 0;
  bool have_rise = false;
  for (uint32_t i = 0; i < n; i++) {
    if (edge_rise[i] == 2) { both++; continue; }
    if (edge_rise[i] == 1) {
      if (have_rise) { per_sum += edge_t[i] - last_rise; per_n++; }
      last_rise = edge_t[i]; have_rise = true; rises++;
      if (i + 1 < n && edge_rise[i + 1] == 0) { hi_sum += edge_t[i + 1] - edge_t[i]; hi_n++; }
    }
  }
  Serial.printf("   ISR: canh=%lu (len=%lu, ca2-trong-1-ngat=%lu)  chu_ky_tb=%.1f us  cao_tb=%.1f us\n",
                (unsigned long)edge_n, (unsigned long)rises, (unsigned long)both,
                per_n ? (float)per_sum / per_n : 0.f, hi_n ? (float)hi_sum / hi_n : 0.f);
}

static void help() {
  Serial.printf("\n=== fw_strobe_probe v%s ===\n", FW_VERSION);
  Serial.println("STROBE --15k-- GP21 + GP26, GND chung. Mở app camera để stream, đổi fps/exposure và xem số thay đổi.");
  Serial.println("Mỗi vòng: pull none / down / up trên GP21.\n");
}

void setup() {
  Serial.begin(115200);
  uint32_t t0 = millis();
  while (!Serial && millis() - t0 < 4000) delay(10);
  strobe_pin_setup();
  help();
}

void loop() {
  static uint32_t round_no = 0;
  static const char *names[] = {"none", "down", "up"};
  if (Serial.available()) { while (Serial.available()) Serial.read(); help(); }
  Serial.printf("--- vòng %lu ---\n", (unsigned long)++round_no);
  for (int m = 0; m < 3; m++) {
    set_pull(m);
    delay(50);
    uint32_t hi = 0;
    for (int i = 0; i < 2000; i++) { hi += gpio_get(PIN_STROBE); delayMicroseconds(250); }
    uint64_t rises = pwm_count(PWM_DIV_B_RISING, 1.f, WINDOW_MS);
    uint64_t high_cycles = pwm_count(PWM_DIV_B_HIGH, 1.f, WINDOW_MS);
    double high_s = (double)high_cycles / (double)clock_get_hz(clk_sys);
    Serial.printf("[pull=%-4s] muc_cao=%.1f%%  canh_len=%llu /s  thoi_gian_cao=%.3f%%  rong_xung_tb=%.2f us\n",
                  names[m], 100.f * hi / 2000.f, (unsigned long long)rises, 100.0 * high_s,
                  rises ? 1e6 * high_s / (double)rises : 0.0);
    edge_report();
    adc_report();
  }
  set_pull(1);
  Serial.println();
}
