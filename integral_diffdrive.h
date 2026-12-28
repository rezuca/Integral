#ifndef INTEGRAL_DIFFDRIVE_H
#define INTEGRAL_DIFFDRIVE_H

/*
 * integral_diffdrive.h — Coupled dual-wheel chassis controller for Integral (∫).
 *
 * Wraps two `IntegralActuator` channels (left + right) with two hard invariants:
 *   1. Proportional desaturation mixer: preserves turn curvature when clamping
 *      `(linear + angular)` / `(linear - angular)` into `[-max_cmd, +max_cmd]`
 *   2. Coupled fault stop: if EITHER wheel faults (stall, thermal, battery,
 *      heartbeat, E-stop), BOTH wheels zero PWM and flush both PID integrators
 *      so a single stalled wheel can never spin the chassis violently.
 *
 * Zero-malloc, zero-libc, pure-integer C11.
 */

#include "integral_actuator.h"

typedef struct {
    IntegralActuator left;
    IntegralActuator right;
    int32_t          max_setpoint;
    uint32_t         fault_union;
} IntegralDiffDrive;

static inline void integral_dd_init(
    IntegralDiffDrive *dd,
    IntegralPidConfig  pid_cfg,
    IntegralWdConfig   wd_cfg,
    int32_t            max_setpoint,
    uint32_t           now_ms
) {
    integral_actuator_init(&dd->left, pid_cfg, wd_cfg, now_ms);
    integral_actuator_init(&dd->right, pid_cfg, wd_cfg, now_ms);
    dd->max_setpoint = (max_setpoint > 0) ? max_setpoint : 1000;
    dd->fault_union  = INTEGRAL_WD_OK;
}

static inline void integral_dd_feed_cmd(IntegralDiffDrive *dd, uint32_t now_ms) {
    integral_actuator_feed_cmd(&dd->left, now_ms);
    integral_actuator_feed_cmd(&dd->right, now_ms);
}

static inline void integral_dd_trip_estop(IntegralDiffDrive *dd) {
    integral_actuator_trip_estop(&dd->left);
    integral_actuator_trip_estop(&dd->right);
    dd->fault_union |= INTEGRAL_WD_FAULT_ESTOP;
}

static inline void integral_dd_reset(IntegralDiffDrive *dd, uint32_t now_ms) {
    integral_actuator_reset(&dd->left, now_ms);
    integral_actuator_reset(&dd->right, now_ms);
    dd->fault_union = INTEGRAL_WD_OK;
}

static inline void integral_dd_mix(
    int32_t  linear_sp,
    int32_t  angular_sp,
    int32_t  max_sp,
    int32_t *out_left,
    int32_t *out_right
) {
    int64_t l = (int64_t)linear_sp - (int64_t)angular_sp;
    int64_t r = (int64_t)linear_sp + (int64_t)angular_sp;
    int64_t abs_l = (l < 0) ? -l : l;
    int64_t abs_r = (r < 0) ? -r : r;
    int64_t peak = (abs_l > abs_r) ? abs_l : abs_r;
    int64_t lim = (max_sp > 0) ? (int64_t)max_sp : 1000;
    if (peak > lim) {
        l = (l * lim) / peak;
        r = (r * lim) / peak;
    }
    *out_left  = (int32_t)l;
    *out_right = (int32_t)r;
}

static inline void integral_dd_tick(
    IntegralDiffDrive *dd,
    uint32_t           now_ms,
    uint32_t           dt_ms,
    int32_t            linear_sp,
    int32_t            angular_sp,
    int32_t            meas_left,
    int32_t            meas_right,
    uint32_t           battery_mv,
    int32_t            temp_left_c10,
    int32_t            temp_right_c10,
    int32_t            enc_left_delta,
    int32_t            enc_right_delta,
    int32_t           *out_left_pwm,
    int32_t           *out_right_pwm
) {
    int32_t sp_l = 0, sp_r = 0;
    integral_dd_mix(linear_sp, angular_sp, dd->max_setpoint, &sp_l, &sp_r);

    int32_t pwm_l = integral_actuator_tick(
        &dd->left, now_ms, dt_ms, sp_l, meas_left, battery_mv, temp_left_c10, enc_left_delta
    );
    int32_t pwm_r = integral_actuator_tick(
        &dd->right, now_ms, dt_ms, sp_r, meas_right, battery_mv, temp_right_c10, enc_right_delta
    );

    dd->fault_union = dd->left.wd.faults | dd->right.wd.faults;
    if (dd->fault_union != INTEGRAL_WD_OK) {
        /* Coupled fault stop: kill & flush BOTH channels immediately */
        integral_pid_reset(&dd->left.pid);
        integral_pid_reset(&dd->right.pid);
        dd->left.last_pwm  = 0;
        dd->right.last_pwm = 0;
        *out_left_pwm  = 0;
        *out_right_pwm = 0;
        return;
    }

    *out_left_pwm  = pwm_l;
    *out_right_pwm = pwm_r;
}

#endif /* INTEGRAL_DIFFDRIVE_H */
