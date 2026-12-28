#include <stdio.h>
#include <stdint.h>
#include "integral_actuator.h"

int main(void) {
    IntegralActuator act;
    integral_actuator_init(&act, integral_pid_default_config(), integral_wd_default_config(), 1000u);

    /* 1. Healthy nominal drive tick produces positive clamped PWM */
    integral_actuator_feed_cmd(&act, 1010u);
    int32_t pwm = integral_actuator_tick(&act, 1010u, 10u, 500, 0, 12200u, 420, 5);
    if (pwm <= 0) return 1;

    /* 2. Thermal warning derates PWM cleanly to 50% scale */
    integral_actuator_feed_cmd(&act, 1020u);
    int32_t pwm_warm = integral_actuator_tick(&act, 1020u, 10u, 1000, 0, 12200u, 680, 5);
    if (pwm_warm <= 0 || pwm_warm > 500) return 1;

    /* 3. Fault (battery cutoff) forces PWM == 0 AND resets PID integrator */
    integral_actuator_feed_cmd(&act, 1030u);
    int32_t pwm_fault = integral_actuator_tick(&act, 1030u, 10u, 1000, 0, 9900u, 420, 5);
    if (pwm_fault != 0 || act.pid.integral != 0 || act.last_pwm != 0) return 1;

    /* 4. Manual reset resumes cleanly from zero integrator */
    integral_actuator_reset(&act, 2000u);
    integral_actuator_feed_cmd(&act, 2010u);
    int32_t pwm_recover = integral_actuator_tick(&act, 2010u, 10u, 500, 0, 12200u, 420, 4);
    if (pwm_recover <= 0) return 1;

    /* 5. Explicit E-stop latches zero PWM and flushes PID */
    integral_actuator_trip_estop(&act);
    if (integral_actuator_tick(&act, 2020u, 10u, 500, 0, 12200u, 420, 4) != 0) return 1;
    if (act.pid.integral != 0 || act.last_pwm != 0) return 1;

    puts("1");
    return 0;
}
