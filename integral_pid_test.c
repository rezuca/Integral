#include <stdio.h>
#include <stdint.h>
#include "integral_pid.h"

int main(void) {
    IntegralPidConfig cfg = integral_pid_default_config();
    IntegralPid pid;
    integral_pid_init(&pid, cfg);

    /* 1. Step from 0 -> 1000 is slew-limited cleanly to 250 on first tick */
    int32_t u1 = integral_pid_step(&pid, 1000, 0, 10u);
    if (u1 != 250) return 1;

    /* 2. dt == 0 holds previous output safely */
    if (integral_pid_step(&pid, 1000, 0, 0u) != 250) return 1;

    /* 3. Closed-loop convergence sanity check (simple first-order plant) */
    integral_pid_reset(&pid);
    pid.cfg.kp_pm = 400;
    pid.cfg.ki_pm = 0;
    pid.cfg.kd_pm = 100;
    int32_t meas = 0;
    for (int i = 0; i < 80; i++) {
        int32_t u = integral_pid_step(&pid, 500, meas, 10u);
        meas += u / 4;
    }
    if (meas < 490 || meas > 510) return 1;

    /* 4. Anti-windup clamps integral strictly inside [int_min, int_max] */
    integral_pid_reset(&pid);
    for (int i = 0; i < 500; i++) {
        (void)integral_pid_step(&pid, 10000, 0, 100u);
    }
    if (pid.integral != cfg.int_max) return 1;

    /* 5. Derivative-on-measurement: sudden setpoint jump with constant measurement adds no D kick */
    integral_pid_reset(&pid);
    pid.cfg.max_slew = 0;
    pid.cfg.ki_pm = 0;
    (void)integral_pid_step(&pid, 0, 100, 10u);
    int32_t jump_out = integral_pid_step(&pid, 600, 100, 10u);
    /* P = (500 * 400)/1000 = 200, D = 0 because measurement stayed 100 */
    if (jump_out != 200) return 1;

    puts("1");
    return 0;
}
