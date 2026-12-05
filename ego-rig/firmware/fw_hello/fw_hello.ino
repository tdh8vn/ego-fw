// fw_hello — kiểm tra toolchain + board clone (không đụng tới chân IMU/STROBE).
// Nháy LED onboard (GP25) và in nhịp tim 1 Hz qua USB CDC.
// GP21/GP26 KHÔNG được cấu hình ở đây (mặc định sau reset là input, high-Z).

#include <Arduino.h>
#include <pico/unique_id.h>

static const char *FW_NAME = "fw_hello";
static const char *FW_VERSION = "0.1.0";

void setup() {
  pinMode(LED_BUILTIN, OUTPUT);
  Serial.begin(115200);  // baud bị bỏ qua với USB CDC
}

void loop() {
  static uint32_t n = 0;
  static uint64_t next = 0;
  uint64_t now = time_us_64();
  if (now >= next) {
    next = now + 1000000;
    digitalWrite(LED_BUILTIN, n & 1);
    char id[2 * PICO_UNIQUE_BOARD_ID_SIZE_BYTES + 1];
    pico_get_unique_board_id_string(id, sizeof(id));
    Serial.printf("%s v%s | board_id=%s | sys_clk=%lu Hz | t_us=%llu | n=%lu\n",
                  FW_NAME, FW_VERSION, id, (unsigned long)rp2040.f_cpu(),
                  (unsigned long long)now, (unsigned long)n);
    n++;
  }
}
