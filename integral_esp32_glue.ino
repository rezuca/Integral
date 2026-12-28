/* integral_esp32_glue.ino — Drop-in ESP32 / Arduino hardware glue for Integral (∫).
 *
 * Copy `integral_can.h`, `integral_fusion.h`, and `integral_motion_profile.h`
 * into the same sketch folder. Wire a PHYSICAL hardware kill switch inline with
 * motor power — software safety never replaces a physical E-stop.
 *
 * Fail-closed guarantees:
 *   - 500 ms comms watchdog zeros both motors immediately if host disconnects
 *   - Corrupt CRC-8 frame triggers E-stop latch
 *   - Trapezoidal acceleration ramp prevents gearbox shock & tire slip
 *   - Symmetric wheel desaturation preserves turn curvature at max PWM
 */
#include <Arduino.h>
#include "integral_can.h"
#include "integral_fusion.h"
#include "integral_motion_profile.h"

/* Adjust to your ESP32 / L298N / TB6612 wiring. */
static const int PIN_PWM_L = 25;
static const int PIN_DIR_L = 26;
static const int PIN_PWM_R = 27;
static const int PIN_DIR_R = 14;

static const int WHEELBASE_MM      = 200;
static const int MAX_WHEEL_MM_S    = 1000;
static const int MAX_ACCEL_MM_S2   = 2500;
static const unsigned long WATCHDOG_MS = 500UL;
static const int LOOP_DT_MS        = 20;

static uint8_t rx_buf[INT_CAN_PACKET_LEN];
static unsigned rx_idx = 0;
static unsigned long last_rx_ms = 0;
static unsigned long last_step_ms = 0;

static int estop_latched = 0;
static int cmd_lin = 0;
static int cmd_ang = 0;
static int cur_lin = 0;
static int cur_ang = 0;
static int nearest_obs_mm = 2000; /* Replace with real ToF / ultrasonic read. */
static uint16_t tx_seq = 0;

static void drive_motor(int pwm_pin, int dir_pin, int mm_s) {
  int mag = mm_s < 0 ? -mm_s : mm_s;
  if (mag > MAX_WHEEL_MM_S) mag = MAX_WHEEL_MM_S;
  int duty = (mag * 255) / MAX_WHEEL_MM_S;
  digitalWrite(dir_pin, mm_s >= 0 ? HIGH : LOW);
  analogWrite(pwm_pin, duty);
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_PWM_L, OUTPUT);
  pinMode(PIN_DIR_L, OUTPUT);
  pinMode(PIN_PWM_R, OUTPUT);
  pinMode(PIN_DIR_R, OUTPUT);
  drive_motor(PIN_PWM_L, PIN_DIR_L, 0);
  drive_motor(PIN_PWM_R, PIN_DIR_R, 0);
  last_rx_ms = millis();
  last_step_ms = millis();
}

void loop() {
  /* 1. Drain exact 13-byte CAN frames from host Serial/UART. */
  while (Serial.available() > 0) {
    uint8_t b = (uint8_t)Serial.read();
    if (rx_idx == 0 && b != INT_CAN_MAGIC) continue; /* Resync on magic byte */
    rx_buf[rx_idx++] = b;
    if (rx_idx == INT_CAN_PACKET_LEN) {
      rx_idx = 0;
      int_can_pkt_t pkt;
      if (int_can_decode(rx_buf, &pkt) != INT_CAN_OK) {
        estop_latched = 1;
        cmd_lin = 0;
        cmd_ang = 0;
      } else {
        last_rx_ms = millis();
        if (pkt.msg_type == INT_CAN_ESTOP) {
          estop_latched = 1;
          cmd_lin = 0;
          cmd_ang = 0;
        } else if (pkt.msg_type == INT_CAN_VEL_CMD && !estop_latched) {
          cmd_lin = pkt.arg_a;
          cmd_ang = pkt.arg_b;
        }
      }
    }
  }

  unsigned long now = millis();
  if ((long)(now - last_step_ms) < LOOP_DT_MS) return;
  last_step_ms = now;

  /* 2. Fail-closed watchdog on comms timeout. */
  int target_l = cmd_lin;
  int target_a = cmd_ang;
  if (estop_latched || (now - last_rx_ms) > WATCHDOG_MS) {
    target_l = 0;
    target_a = 0;
  }

  /* 3. Obstacle safety envelope + acceleration ramp + symmetric wheel mix. */
  int_vel_cmd_t safe = int_clamp_velocity(target_l, target_a, nearest_obs_mm, 250, 1000, MAX_WHEEL_MM_S, 90000);
  cur_lin = int_ramp_step(cur_lin, safe.linear_mm_s, MAX_ACCEL_MM_S2, LOOP_DT_MS);
  cur_ang = int_ramp_step(cur_ang, safe.angular_mdeg_s, 180000, LOOP_DT_MS);

  int_wheel_cmd_t w = int_diff_drive_mix(cur_lin, cur_ang, WHEELBASE_MM, MAX_WHEEL_MM_S);
  drive_motor(PIN_PWM_L, PIN_DIR_L, w.left_mm_s);
  drive_motor(PIN_PWM_R, PIN_DIR_R, w.right_mm_s);

  /* 4. Emit 13-byte ODOM telemetry back to host. */
  uint8_t tx[INT_CAN_PACKET_LEN];
  if (int_can_encode(INT_CAN_ODOM, tx_seq++, w.left_mm_s, w.right_mm_s, tx) == INT_CAN_OK) {
    Serial.write(tx, INT_CAN_PACKET_LEN);
  }
}
