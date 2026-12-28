/* integral_quadrature.h — Freestanding C11 4x quadrature encoder decoder.
 *
 * Uses a deterministic 16-entry Gray-code transition table:
 *   - Exact signed int32 tick count (`+1` CW, `-1` CCW, `0` no change)
 *   - Tracks invalid double-bit transitions (`glitches`) for EMI / slip diagnostics
 *   - Zero malloc, zero libc headers, zero floats, O(1) ISR-safe
 */
#ifndef INTEGRAL_QUADRATURE_H
#define INTEGRAL_QUADRATURE_H

#include <stdint.h>

typedef struct {
    uint8_t  prev_state; /* 2-bit (A << 1) | B */
    int32_t  ticks;
    uint32_t glitches;
} int_quad_t;

static inline void int_quad_init(int_quad_t *q, uint8_t a, uint8_t b) {
    q->prev_state = (uint8_t)(((a & 1u) << 1) | (b & 1u));
    q->ticks = 0;
    q->glitches = 0u;
}

/* Returns tick delta (-1, 0, +1). Increments q->glitches on illegal Gray jump. */
static inline int int_quad_update(int_quad_t *q, uint8_t a, uint8_t b) {
    static const int8_t TRANS[16] = {
         0, -1,  1,  0,
         1,  0,  0, -1,
        -1,  0,  0,  1,
         0,  1, -1,  0
    };
    uint8_t cur = (uint8_t)(((a & 1u) << 1) | (b & 1u));
    uint8_t idx = (uint8_t)((q->prev_state << 2) | cur);
    int8_t delta = TRANS[idx];

    /* Illegal 2-bit simultaneous flip (e.g. 00->11, 01->10). */
    if ((q->prev_state ^ cur) == 3u) {
        q->glitches++;
    } else {
        q->ticks += (int32_t)delta;
    }

    q->prev_state = cur;
    return (int)delta;
}

#endif /* INTEGRAL_QUADRATURE_H */
