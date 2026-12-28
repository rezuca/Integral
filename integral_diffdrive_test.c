#include <stdio.h>
#include <stdint.h>
#include "integral_diffdrive.h"

int main(void) {
    /* 1. Proportional desaturation preserves ratio when peak exceeds max_sp */
    int32_t ml = 0, mr = 0;
    integral_dd_mix(800, 400, 1000, &ml, &mr);
    /* raw: l=400, r=1200 -> scaled by 1000/1200 => l=333, r=1000 */
    if (mr != 1000 || ml != 333) return 1;

    IntegralDiffDrive dd;
    integral_dd_init(&dd, integral_pid_default_config(), integral_wd_default_config(), 1000, 1000u);

    /* 2. Nominal forward motion drives both wheels symmetrically */
    int32_t pl = 0, pr = 0;
    integral_dd_feed_cmd(&dd, 1010u);
    integral_dd_tick(&dd, 1010u, 10u, 500, 0, 0, 0, 12200u, 400, 400, 5, 5, &pl, &pr);
    if (pl <= 0 || pl != pr) return 1;

    /* 3. Single-wheel thermal fault on RIGHT stops and flushes BOTH wheels */
    integral_dd_feed_cmd(&dd, 1020u);
    integral_dd_tick(&dd, 1020u, 10u, 500, 0, 0, 0, 12200u, 400, 850, 5, 5, &pl, &pr);
    if (pl != 0 || pr != 0) return 1;
    if ((dd.fault_union & INTEGRAL_WD_FAULT_THERMAL) == 0u) return 1;
    if (dd.left.pid.integral != 0 || dd.right.pid.integral != 0) return 1;

    /* 4. Reset restores clean dual-wheel operation */
    integral_dd_reset(&dd, 2000u);
    integral_dd_feed_cmd(&dd, 2010u);
    integral_dd_tick(&dd, 2010u, 10u, 400, 0, 0, 0, 12200u, 400, 400, 4, 4, &pl, &pr);
    if (pl <= 0 || pr <= 0) return 1;

    /* 5. Coupled E-stop halts both wheels */
    integral_dd_trip_estop(&dd);
    integral_dd_tick(&dd, 2020u, 10u, 400, 0, 0, 0, 12200u, 400, 400, 4, 4, &pl, &pr);
    if (pl != 0 || pr != 0) return 1;

    puts("1");
    return 0;
}
