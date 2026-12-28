/* integral_quad_test.c — Strict C11 selftest for integral_quadrature.h. */
#include <stdio.h>
#include "integral_quadrature.h"

int main(void) {
    int_quad_t q;
    int_quad_init(&q, 0u, 0u);

    /* Forward 4x cycle: 00 -> 10 -> 11 -> 01 -> 00 (+4 ticks) */
    int_quad_update(&q, 1u, 0u);
    int_quad_update(&q, 1u, 1u);
    int_quad_update(&q, 0u, 1u);
    int_quad_update(&q, 0u, 0u);
    if (q.ticks != 4 || q.glitches != 0u) { puts("0"); return 1; }

    /* Reverse 4x cycle: 00 -> 01 -> 11 -> 10 -> 00 (back to 0) */
    int_quad_update(&q, 0u, 1u);
    int_quad_update(&q, 1u, 1u);
    int_quad_update(&q, 1u, 0u);
    int_quad_update(&q, 0u, 0u);
    if (q.ticks != 0 || q.glitches != 0u) { puts("0"); return 1; }

    /* Illegal jump 00 -> 11 must count as glitch without corrupting ticks. */
    int_quad_update(&q, 1u, 1u);
    if (q.ticks != 0 || q.glitches != 1u) { puts("0"); return 1; }

    puts("1");
    return 0;
}
