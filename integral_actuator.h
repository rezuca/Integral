#ifndef INTEGRAL_ACTUATOR_H
#define INTEGRAL_ACTUATOR_H

/*
 * integral_actuator.h — Safe closed-loop actuator loop for Integral (∫).
 *
 * Fuses `integral_pid.h` and `integral_watchdog.h` into one zero-malloc,
 * zero-libc, pure-integer control tick for ESP32/STM32/RP2040/Linux:
 *   1. Updates safety watchdog (heartbeat, battery, thermal, stall, E-stop)
 *   2. On ANY latched fault: forces output 0 AND resets PID integrator
 *      (prevents violent windup jump after recovery)
 *   3. On nominal/thermal-derate: runs PID tick and scales output cleanly
 *
 * IMPORTANT: Supplements — never replaces — physical kill switches and BMS fuses.
 */

#include "integral_pid.h"
#include "integral_watchdog.h"

typedef struct {
    IntegralPid      pid;
    IntegralWatchdog wd;
    int32_t          last_pwm;
} IntegralActuator;

static inline void integral_actuator_init(
    IntegralActuator *act,
    IntegralPidConfig pid_cfg,
    IntegralWdConfig  wd_cfg,
    uint32_t          now_ms
) {
    integral_pid_init(&act->pid, pid_cfg);
    integral_wd_init(&act->wd, wd_cfg, now_ms);
    act->last_pwm = 0;
}

static inline void integral_actuator_feed_cmd(IntegralActuator *act, uint32_t now_ms) {
    integral_wd_feed_cmd(&act->wd, now_ms);
}

static inline void integral_actuator_trip_estop(IntegralActuator *act) {
    integral_wd_trip_estop(&act->wd);
    integral_pid_reset(&act->pid);
    act->last_pwm = 0;
}

static inline void integral_actuator_reset(IntegralActuator *act, uint32_t now_ms) {
    integral_wd_reset(&act->wd, now_ms);
    integral_pid_reset(&act->pid);
    act->last_pwm = 0;
}

static inline int32_t integral_actuator_tick(
    IntegralActuator *act,
    uint32_t          now_ms,
    uint32_t          dt_ms,
    int32_t           setpoint,
    int32_t           measurement,
    uint32_t          battery_mv,
    int32_t           temp_c10,
    int32_t           enc_delta_ticks
) {
    uint32_t faults = integral_wd_update(
        &act->wd,
        now_ms,
        battery_mv,
        temp_c10,
        act->last_pwm,
        enc_delta_ticks
    );

    if (faults != INTEGRAL_WD_OK) {
        integral_pid_reset(&act->pid);
        act->last_pwm = 0;
        return 0;
    }

    int32_t raw_cmd = integral_pid_step(&act->pid, setpoint, measurement, dt_ms);
    int32_t safe_pwm = integral_wd_apply(&act->wd, raw_cmd);
    act->last_pwm = safe_pwm;
    return safe_pwm;
}

#endif /* INTEGRAL_ACTUATOR_H */
