/* integral_mcu_firmware.c — Minimal pure-integer microcontroller control loop.
 * Uses integral_robotics.h directly (zero malloc, zero float).
 * Safe starting template for ESP32, STM32, RP2040, or bare-metal Titan OS.
 */

#include <stdint.h>
#include <stdio.h>
#include "integral_robotics.h"

typedef struct {
    integral_estop_t estop;
    integral_pid_t pid;
    integral_watchdog_t wd;
} mcu_state_t;

static int32_t mcu_tick(
    mcu_state_t *s,
    uint32_t now_ms,
    int32_t target_mm_s,
    int32_t encoder_mm_s,
    int32_t imu_mm_s,
    int heartbeat_ok
) {
    if (heartbeat_ok) {
        integral_wd_kick(&s->wd, now_ms);
    }
    if (integral_wd_expired(&s->wd, now_ms)) {
        integral_estop_trip(&s->estop);
    }
    int32_t fused = integral_fuse_pair(encoder_mm_s, imu_mm_s, 700);
    int32_t raw_pwm = integral_pid_step(&s->pid, target_mm_s, fused);
    return integral_estop_gate(&s->estop, raw_pwm);
}

int main(void) {
    mcu_state_t s;
    integral_estop_init(&s.estop);
    s.pid = (integral_pid_t){500, 50, 100, 1000, -1000, 1000, 5000, 0, 0};
    s.wd = (integral_watchdog_t){200, 0};

    /* 1. Healthy tick drives positively toward target speed. */
    int32_t pwm_ok = mcu_tick(&s, 100, 500, 100, 120, 1);
    if (pwm_ok <= 0 || pwm_ok > 1000) return 1;

    /* 2. Missed heartbeat past 200ms trips E-stop and zeroes motor output. */
    int32_t pwm_wd = mcu_tick(&s, 400, 500, 100, 120, 0);
    if (pwm_wd != 0 || !s.estop.tripped) return 1;

    /* 3. Even if heartbeat returns, latched E-stop stays at 0 until owner reset. */
    int32_t pwm_latched = mcu_tick(&s, 450, 500, 100, 120, 1);
    if (pwm_latched != 0) return 1;

    printf("1\n");
    return 0;
}
