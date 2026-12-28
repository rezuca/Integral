#ifndef INTEGRAL_PID_H
#define INTEGRAL_PID_H

/*
 * integral_pid.h — Pure-integer, zero-malloc, zero-libc PID controller for Integral (∫).
 *
 * Designed for 100-1000 Hz motor, gimbal, and joint loops on ESP32/STM32/RP2040/Linux:
 *   - Fixed-point permille gains (kp, ki, kd scaled by 1000)
 *   - Integral anti-windup clamping (int_min..int_max)
 *   - Derivative-on-measurement (prevents setpoint derivative kick)
 *   - Symmetric deadband and output saturation + slew-rate limiter
 */

#include <stdint.h>
#include <stdbool.h>

typedef struct {
    int32_t kp_pm;       /* proportional gain * 1000 */
    int32_t ki_pm;       /* integral gain * 1000 */
    int32_t kd_pm;       /* derivative gain * 1000 */
    int32_t out_min;
    int32_t out_max;
    int32_t int_min;
    int32_t int_max;
    int32_t deadband;
    int32_t max_slew;    /* max |delta_out| per step; 0 disables */
} IntegralPidConfig;

typedef struct {
    IntegralPidConfig cfg;
    int64_t integral;
    int32_t prev_meas;
    int32_t prev_out;
    bool    initialized;
} IntegralPid;

static inline int32_t integral_pid_clamp32(int64_t v, int32_t lo, int32_t hi) {
    if (v < (int64_t)lo) return lo;
    if (v > (int64_t)hi) return hi;
    return (int32_t)v;
}

static inline int64_t integral_pid_clamp64(int64_t v, int64_t lo, int64_t hi) {
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}

static inline IntegralPidConfig integral_pid_default_config(void) {
    IntegralPidConfig c;
    c.kp_pm    = 400;
    c.ki_pm    = 40;
    c.kd_pm    = 100;
    c.out_min  = -1000;
    c.out_max  =  1000;
    c.int_min  = -5000;
    c.int_max  =  5000;
    c.deadband = 2;
    c.max_slew = 250;
    return c;
}

static inline void integral_pid_init(IntegralPid *pid, IntegralPidConfig cfg) {
    pid->cfg         = cfg;
    pid->integral    = 0;
    pid->prev_meas   = 0;
    pid->prev_out    = 0;
    pid->initialized = false;
}

static inline void integral_pid_reset(IntegralPid *pid) {
    pid->integral    = 0;
    pid->prev_meas   = 0;
    pid->prev_out    = 0;
    pid->initialized = false;
}

static inline int32_t integral_pid_step(
    IntegralPid *pid,
    int32_t setpoint,
    int32_t measurement,
    uint32_t dt_ms
) {
    if (dt_ms == 0u) {
        return pid->prev_out;
    }

    int64_t err = (int64_t)setpoint - (int64_t)measurement;
    if (pid->cfg.deadband > 0 && err > -pid->cfg.deadband && err < pid->cfg.deadband) {
        err = 0;
    }

    if (!pid->initialized) {
        pid->prev_meas   = measurement;
        pid->initialized = true;
    }

    /* Proportional term (permille) */
    int64_t p_term = (err * (int64_t)pid->cfg.kp_pm) / 1000;

    /* Integral term with anti-windup clamp (ms-scaled) */
    pid->integral = integral_pid_clamp64(
        pid->integral + (err * (int64_t)dt_ms) / 100,
        (int64_t)pid->cfg.int_min,
        (int64_t)pid->cfg.int_max
    );
    int64_t i_term = (pid->integral * (int64_t)pid->cfg.ki_pm) / 1000;

    /* Derivative-on-measurement avoids setpoint step kick */
    int64_t d_meas = (int64_t)measurement - (int64_t)pid->prev_meas;
    int64_t d_term = -((d_meas * (int64_t)pid->cfg.kd_pm) / ((int64_t)dt_ms * 10));
    pid->prev_meas = measurement;

    int32_t out = integral_pid_clamp32(p_term + i_term + d_term, pid->cfg.out_min, pid->cfg.out_max);

    /* Output slew-rate limiter */
    if (pid->cfg.max_slew > 0) {
        int64_t delta = (int64_t)out - (int64_t)pid->prev_out;
        if (delta > (int64_t)pid->cfg.max_slew) {
            out = pid->prev_out + pid->cfg.max_slew;
        } else if (delta < -(int64_t)pid->cfg.max_slew) {
            out = pid->prev_out - pid->cfg.max_slew;
        }
    }

    pid->prev_out = out;
    return out;
}

#endif /* INTEGRAL_PID_H */
