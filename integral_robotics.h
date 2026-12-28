/* integral_robotics.h — Header-only pure-integer robotics primitives (zero malloc, zero float).
 * Safe for Linux, Termux, bare-metal Titan OS, STM32, ESP32, and RP2040.
 * NOTE: Software E-stop supplements — never replaces — a physical hardware kill switch.
 */
#ifndef INTEGRAL_ROBOTICS_H
#define INTEGRAL_ROBOTICS_H

#include <stdint.h>

typedef struct {
    int tripped;
} integral_estop_t;

static inline void integral_estop_init(integral_estop_t *e) {
    e->tripped = 0;
}

static inline void integral_estop_trip(integral_estop_t *e) {
    e->tripped = 1;
}

static inline int integral_estop_reset(integral_estop_t *e, int confirm_owner) {
    if (!confirm_owner) {
        return 0;
    }
    e->tripped = 0;
    return 1;
}

static inline int32_t integral_estop_gate(const integral_estop_t *e, int32_t cmd_val) {
    return e->tripped ? 0 : cmd_val;
}

typedef struct {
    int32_t kp;
    int32_t ki;
    int32_t kd;
    int32_t scale;
    int32_t out_min;
    int32_t out_max;
    int32_t i_max;
    int32_t integral;
    int32_t prev_err;
} integral_pid_t;

static inline int32_t integral_clamp32(int32_t v, int32_t lo, int32_t hi) {
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}

static inline int32_t integral_pid_step(integral_pid_t *p, int32_t target, int32_t measured) {
    int32_t err = target - measured;
    p->integral = integral_clamp32(p->integral + err, -p->i_max, p->i_max);
    int32_t deriv = err - p->prev_err;
    p->prev_err = err;
    int64_t num = (int64_t)p->kp * err + (int64_t)p->ki * p->integral + (int64_t)p->kd * deriv;
    int32_t out = (p->scale > 0) ? (int32_t)(num / p->scale) : 0;
    return integral_clamp32(out, p->out_min, p->out_max);
}

typedef struct {
    uint32_t timeout_ms;
    uint32_t last_ms;
} integral_watchdog_t;

static inline void integral_wd_kick(integral_watchdog_t *w, uint32_t now_ms) {
    w->last_ms = now_ms;
}

static inline int integral_wd_expired(const integral_watchdog_t *w, uint32_t now_ms) {
    return (uint32_t)(now_ms - w->last_ms) > w->timeout_ms;
}

static inline int32_t integral_fuse_pair(int32_t a, int32_t b, int32_t weight_a) {
    int32_t wa = integral_clamp32(weight_a, 0, 1000);
    int32_t wb = 1000 - wa;
    int64_t num = (int64_t)a * wa + (int64_t)b * wb;
    return (int32_t)(num / 1000);
}

#endif /* INTEGRAL_ROBOTICS_H */
