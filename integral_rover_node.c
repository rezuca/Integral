#include <stdio.h>
#include <stdint.h>
#include "integral_diffdrive.h"
#include "integral_quadrature.h"

/*
 * integral_rover_node.c — End-to-end 100 Hz pure-integer rover loop for Integral (∫).
 *
 * Connects:
 *   integral_quadrature.h -> integral_diffdrive.h -> integral_actuator.h
 *                                                  -> integral_pid.h + integral_watchdog.h
 *
 * Simulates:
 *   1. Clean forward cruise (50 ticks @ 10 ms)
 *   2. Right-wheel rotor stall injection -> coupled chassis stop (BOTH wheels 0 PWM)
 *   3. Manual reset & safe recovery
 */

int main(void) {
    IntegralDiffDrive dd;
    int_quad_t q_left, q_right;

    IntegralPidConfig pcfg = integral_pid_default_config();
    IntegralWdConfig  wcfg = integral_wd_default_config();

    integral_dd_init(&dd, pcfg, wcfg, 1000, 0u);
    int_quad_init(&q_left, 0u, 0u);
    int_quad_init(&q_right, 0u, 0u);

    int32_t pl = 0, pr = 0;
    uint32_t now_ms = 0u;
    int32_t vel_l = 0, vel_r = 0;

    /* Phase 1: 50 ticks nominal forward cruise (dt = 10 ms) */
    for (int i = 0; i < 50; i++) {
        now_ms += 10u;
        integral_dd_feed_cmd(&dd, now_ms);
        integral_dd_tick(&dd, now_ms, 10u, 400, 0, vel_l, vel_r, 12100u, 420, 420, 5, 5, &pl, &pr);
        if (dd.fault_union != INTEGRAL_WD_OK) return 1;
        vel_l += pl / 5;
        vel_r += pr / 5;
    }
    if (pl <= 0 || pr <= 0 || vel_l < 250 || vel_r < 250) return 1;

    /* Phase 2: Inject right-wheel jam (vel_r drops to 0, enc_right_delta == 0) */
    vel_r = 0;
    int stalled = 0;
    for (int i = 0; i < 100; i++) {
        now_ms += 10u;
        integral_dd_feed_cmd(&dd, now_ms);
        integral_dd_tick(&dd, now_ms, 10u, 700, 0, vel_l, vel_r, 12100u, 420, 420, 5, 0, &pl, &pr);
        if (dd.fault_union != INTEGRAL_WD_OK) {
            stalled = 1;
            break;
        }
    }
    if (!stalled || pl != 0 || pr != 0) return 1;
    if ((dd.fault_union & INTEGRAL_WD_FAULT_STALL) == 0u) return 1;
    if (dd.left.pid.integral != 0 || dd.right.pid.integral != 0) return 1;

    /* Phase 3: Manual reset & safe recovery */
    now_ms += 100u;
    integral_dd_reset(&dd, now_ms);
    vel_l = 0;
    vel_r = 0;
    now_ms += 10u;
    integral_dd_feed_cmd(&dd, now_ms);
    integral_dd_tick(&dd, now_ms, 10u, 300, 0, vel_l, vel_r, 12100u, 420, 420, 4, 4, &pl, &pr);
    if (dd.fault_union != INTEGRAL_WD_OK || pl <= 0 || pr <= 0) return 1;

    /* Verify quadrature encoder sanity alongside chassis */
    int d = int_quad_update(&q_left, 1u, 0u); /* 00 -> 10 */
    if (d != -1 && d != 1) return 1;
    (void)q_right;

    puts("1");
    return 0;
}
