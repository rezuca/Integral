/*
 * integral_rover_esp32.ino — Ready-to-flash 100 Hz ESP32 + TB6612FNG/L298N
 * differential-drive template powered by Integral (∫) freestanding C11 headers.
 *
 * Place these headers in the same sketch folder:
 *   integral_diffdrive.h, integral_actuator.h, integral_pid.h,
 *   integral_watchdog.h, integral_quadrature.h
 *
 * IMPORTANT: Always wire a PHYSICAL hardware kill switch inline with motor
 * battery power and a proper fuse/BMS. Software watchdogs never replace them.
 *
 * Serial protocol (115200 baud, newline-terminated):
 *   D <linear_pm> <angular_pm>   Drive command (-1000..1000), feeds watchdog
 *   STOP                         Immediate latched E-stop (both wheels 0 PWM)
 *   RESET                        Clear latched fault after physical inspection
 */

#include <Arduino.h>
#include "integral_diffdrive.h"
#include "integral_quadrature.h"

/* --- Adjust pins to match your exact ESP32 + motor driver wiring --- */
#define PIN_L_PWM   25
#define PIN_L_IN1   26
#define PIN_L_IN2   27
#define PIN_R_PWM   32
#define PIN_R_IN1   33
#define PIN_R_IN2   14

#define PIN_ENC_LA  18
#define PIN_ENC_LB  19
#define PIN_ENC_RA  21
#define PIN_ENC_RB  22

#define PIN_BAT_ADC 34   /* Voltage divider to battery pack */
#define PIN_TMP_ADC 35   /* Optional NTC/thermistor; tie low if unused */

#define LEDC_CH_L   0
#define LEDC_CH_R   1
#define LEDC_FREQ   20000
#define LEDC_RES    10   /* 0..1023 PWM */

#define LOOP_PERIOD_MS 10u /* 100 Hz */

static IntegralDiffDrive g_dd;
static int_quad_t g_ql, g_qr;
static volatile int32_t g_ticks_l = 0;
static volatile int32_t g_ticks_r = 0;
static int32_t g_cmd_lin = 0;
static int32_t g_cmd_ang = 0;
static uint32_t g_last_loop_ms = 0u;
static char g_line_buf[64];
static uint8_t g_line_len = 0u;

static void IRAM_ATTR isr_enc_l(void) {
    g_ticks_l += int_quad_update(&g_ql, (uint8_t)digitalRead(PIN_ENC_LA), (uint8_t)digitalRead(PIN_ENC_LB));
}

static void IRAM_ATTR isr_enc_r(void) {
    g_ticks_r += int_quad_update(&g_qr, (uint8_t)digitalRead(PIN_ENC_RA), (uint8_t)digitalRead(PIN_ENC_RB));
}

static void drive_motor(int pin_in1, int pin_in2, int ledc_ch, int32_t pwm_pm) {
    if (pwm_pm == 0) {
        digitalWrite(pin_in1, LOW);
        digitalWrite(pin_in2, LOW);
        ledcWrite(ledc_ch, 0);
        return;
    }
    if (pwm_pm > 0) {
        digitalWrite(pin_in1, HIGH);
        digitalWrite(pin_in2, LOW);
    } else {
        digitalWrite(pin_in1, LOW);
        digitalWrite(pin_in2, HIGH);
        pwm_pm = -pwm_pm;
    }
    if (pwm_pm > 1000) pwm_pm = 1000;
    uint32_t duty = ((uint32_t)pwm_pm * 1023u) / 1000u;
    ledcWrite(ledc_ch, duty);
}

static uint32_t read_battery_mv(void) {
    /* Replace scale factor with your actual voltage divider ratio */
    uint32_t raw = (uint32_t)analogRead(PIN_BAT_ADC);
    return (raw * 15000u) / 4095u;
}

static int32_t read_temp_c10(void) {
    /* Default nominal 30.0 C when no thermistor is attached */
    (void)PIN_TMP_ADC;
    return 300;
}

static void handle_serial(uint32_t now_ms) {
    while (Serial.available() > 0) {
        char c = (char)Serial.read();
        if (c == '\r') continue;
        if (c == '\n') {
            g_line_buf[g_line_len] = '\0';
            if (strncmp(g_line_buf, "STOP", 4) == 0) {
                integral_dd_trip_estop(&g_dd);
                g_cmd_lin = 0;
                g_cmd_ang = 0;
                Serial.println("{\"ok\":true,\"event\":\"estop\"}");
            } else if (strncmp(g_line_buf, "RESET", 5) == 0) {
                integral_dd_reset(&g_dd, now_ms);
                g_cmd_lin = 0;
                g_cmd_ang = 0;
                Serial.println("{\"ok\":true,\"event\":\"reset\"}");
            } else if (g_line_buf[0] == 'D' && g_line_buf[1] == ' ') {
                int lin = 0, ang = 0;
                if (sscanf(g_line_buf + 2, "%d %d", &lin, &ang) == 2) {
                    if (lin > 1000) lin = 1000;
                    if (lin < -1000) lin = -1000;
                    if (ang > 1000) ang = 1000;
                    if (ang < -1000) ang = -1000;
                    g_cmd_lin = lin;
                    g_cmd_ang = ang;
                    integral_dd_feed_cmd(&g_dd, now_ms);
                }
            }
            g_line_len = 0u;
        } else if (g_line_len < sizeof(g_line_buf) - 1u) {
            g_line_buf[g_line_len++] = c;
        }
    }
}

void setup(void) {
    Serial.begin(115200);

    pinMode(PIN_L_IN1, OUTPUT);
    pinMode(PIN_L_IN2, OUTPUT);
    pinMode(PIN_R_IN1, OUTPUT);
    pinMode(PIN_R_IN2, OUTPUT);

    pinMode(PIN_ENC_LA, INPUT_PULLUP);
    pinMode(PIN_ENC_LB, INPUT_PULLUP);
    pinMode(PIN_ENC_RA, INPUT_PULLUP);
    pinMode(PIN_ENC_RB, INPUT_PULLUP);

    ledcSetup(LEDC_CH_L, LEDC_FREQ, LEDC_RES);
    ledcAttachPin(PIN_L_PWM, LEDC_CH_L);
    ledcSetup(LEDC_CH_R, LEDC_FREQ, LEDC_RES);
    ledcAttachPin(PIN_R_PWM, LEDC_CH_R);

    int_quad_init(&g_ql, (uint8_t)digitalRead(PIN_ENC_LA), (uint8_t)digitalRead(PIN_ENC_LB));
    int_quad_init(&g_qr, (uint8_t)digitalRead(PIN_ENC_RA), (uint8_t)digitalRead(PIN_ENC_RB));
    attachInterrupt(digitalPinToInterrupt(PIN_ENC_LA), isr_enc_l, CHANGE);
    attachInterrupt(digitalPinToInterrupt(PIN_ENC_LB), isr_enc_l, CHANGE);
    attachInterrupt(digitalPinToInterrupt(PIN_ENC_RA), isr_enc_r, CHANGE);
    attachInterrupt(digitalPinToInterrupt(PIN_ENC_RB), isr_enc_r, CHANGE);

    uint32_t now_ms = millis();
    integral_dd_init(&g_dd, integral_pid_default_config(), integral_wd_default_config(), 1000, now_ms);
    g_last_loop_ms = now_ms;
}

void loop(void) {
    uint32_t now_ms = millis();
    handle_serial(now_ms);

    if ((uint32_t)(now_ms - g_last_loop_ms) < LOOP_PERIOD_MS) {
        return;
    }
    uint32_t dt_ms = (uint32_t)(now_ms - g_last_loop_ms);
    g_last_loop_ms = now_ms;

    noInterrupts();
    int32_t dl = g_ticks_l; g_ticks_l = 0;
    int32_t dr = g_ticks_r; g_ticks_r = 0;
    interrupts();

    int32_t pwm_l = 0, pwm_r = 0;
    int32_t temp_c10 = read_temp_c10();
    uint32_t bat_mv = read_battery_mv();

    integral_dd_tick(
        &g_dd, now_ms, dt_ms,
        g_cmd_lin, g_cmd_ang,
        dl * 50, dr * 50,       /* Scale encoder ticks/10ms to match setpoint units */
        bat_mv, temp_c10, temp_c10,
        dl, dr,
        &pwm_l, &pwm_r
    );

    drive_motor(PIN_L_IN1, PIN_L_IN2, LEDC_CH_L, pwm_l);
    drive_motor(PIN_R_IN1, PIN_R_IN2, LEDC_CH_R, pwm_r);

    static uint32_t last_tel_ms = 0u;
    if ((uint32_t)(now_ms - last_tel_ms) >= 200u) {
        last_tel_ms = now_ms;
        Serial.printf(
            "{\"pl\":%ld,\"pr\":%ld,\"faults\":%lu,\"bat_mv\":%lu}\n",
            (long)pwm_l, (long)pwm_r, (unsigned long)g_dd.fault_union, (unsigned long)bat_mv
        );
    }
}
