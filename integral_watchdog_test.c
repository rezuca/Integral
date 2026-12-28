#include <stdio.h>
#include <stdint.h>
#include "integral_watchdog.h"

int main(void) {
    IntegralWdConfig cfg = integral_wd_default_config();
    IntegralWatchdog wd;
    integral_wd_init(&wd, cfg, 1000u);

    /* 1. Healthy nominal operation */
    integral_wd_feed_cmd(&wd, 1100u);
    if (integral_wd_update(&wd, 1100u, 12200u, 420, 600, 12) != INTEGRAL_WD_OK) return 1;
    if (integral_wd_apply(&wd, 600) != 600) return 1;

    /* 2. Thermal derate (68.0 C -> 50% scale, no fault) */
    integral_wd_feed_cmd(&wd, 1200u);
    if (integral_wd_update(&wd, 1200u, 12000u, 680, 600, 10) != INTEGRAL_WD_OK) return 1;
    if ((wd.warnings & INTEGRAL_WD_WARN_THERMAL) == 0u) return 1;
    if (integral_wd_apply(&wd, 600) != 300) return 1;

    /* 3. Battery brownout warning then cutoff */
    integral_wd_feed_cmd(&wd, 1300u);
    if (integral_wd_update(&wd, 1300u, 10800u, 420, 400, 8) != INTEGRAL_WD_OK) return 1;
    if ((wd.warnings & INTEGRAL_WD_WARN_BATTERY) == 0u) return 1;
    integral_wd_feed_cmd(&wd, 1400u);
    if ((integral_wd_update(&wd, 1400u, 10000u, 420, 400, 8) & INTEGRAL_WD_FAULT_BATTERY) == 0u) return 1;
    if (integral_wd_apply(&wd, 800) != 0) return 1;

    /* 4. Manual reset clears latched fault */
    integral_wd_reset(&wd, 2000u);
    if (integral_wd_apply(&wd, 500) != 500) return 1;

    /* 5. Heartbeat timeout trips fault */
    if ((integral_wd_update(&wd, 2600u, 12200u, 400, 500, 5) & INTEGRAL_WD_FAULT_HEARTBEAT) == 0u) return 1;
    if (integral_wd_apply(&wd, 500) != 0) return 1;

    /* 6. Stall detection (commanded 500, zero encoder delta for >= 800ms) */
    integral_wd_reset(&wd, 3000u);
    integral_wd_feed_cmd(&wd, 3000u);
    if (integral_wd_update(&wd, 3000u, 12200u, 400, 500, 0) != INTEGRAL_WD_OK) return 1;
    integral_wd_feed_cmd(&wd, 3850u);
    if ((integral_wd_update(&wd, 3850u, 12200u, 400, 500, 0) & INTEGRAL_WD_FAULT_STALL) == 0u) return 1;

    /* 7. Explicit E-stop latches until reset */
    integral_wd_reset(&wd, 4000u);
    integral_wd_trip_estop(&wd);
    if ((wd.faults & INTEGRAL_WD_FAULT_ESTOP) == 0u || integral_wd_apply(&wd, 1000) != 0) return 1;

    puts("1");
    return 0;
}
