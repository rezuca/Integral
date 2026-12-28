/* integral_stepper.h — Freestanding C11 stepper pulse scheduler & limit guard.
 *
 * Designed for A4988 / DRV8825 / TMC2209 drivers on ESP32, STM32, RP2040, etc.
 *   - Pure-integer microsecond step scheduling (zero floats, zero malloc, zero libc)
 *   - Hard limit-switch & soft-position bounds block illegal steps immediately
 *   - ISR-safe O(1) update
 */
#ifndef INTEGRAL_STEPPER_H
#define INTEGRAL_STEPPER_H

#include <stdint.h>

typedef struct {
    int32_t  pos;            /* current step position */
    int32_t  target;         /* desired step position */
    int32_t  min_pos;        /* soft lower bound */
    int32_t  max_pos;        /* soft upper bound */
    uint32_t step_period_us; /* minimum microseconds between pulses */
    uint32_t accum_us;       /* elapsed time since last pulse */
    int      dir;            /* +1 forward, -1 reverse, 0 idle */
} int_stepper_t;

static inline void int_stepper_init(
    int_stepper_t *s,
    int32_t min_pos,
    int32_t max_pos,
    uint32_t step_period_us
) {
    s->pos = 0;
    s->target = 0;
    s->min_pos = min_pos;
    s->max_pos = (max_pos >= min_pos) ? max_pos : min_pos;
    s->step_period_us = (step_period_us > 0u) ? step_period_us : 1000u;
    s->accum_us = 0u;
    s->dir = 0;
}

static inline void int_stepper_set_target(int_stepper_t *s, int32_t target) {
    if (target < s->min_pos) target = s->min_pos;
    if (target > s->max_pos) target = s->max_pos;
    s->target = target;
}

/* Advance scheduler by dt_us. Returns 1 when a STEP pulse should fire, else 0. */
static inline int int_stepper_tick(
    int_stepper_t *s,
    uint32_t dt_us,
    int min_limit_hit,
    int max_limit_hit
) {
    if (s->pos == s->target) {
        s->dir = 0;
        s->accum_us = 0u;
        return 0;
    }

    int next_dir = (s->target > s->pos) ? 1 : -1;
    if ((next_dir < 0 && (min_limit_hit || s->pos <= s->min_pos)) ||
        (next_dir > 0 && (max_limit_hit || s->pos >= s->max_pos))) {
        s->dir = 0;
        s->accum_us = 0u;
        return 0;
    }

    s->dir = next_dir;
    s->accum_us += dt_us;
    if (s->accum_us >= s->step_period_us) {
        s->accum_us -= s->step_period_us;
        s->pos += next_dir;
        return 1;
    }
    return 0;
}

#endif /* INTEGRAL_STEPPER_H */
