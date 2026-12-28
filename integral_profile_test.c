/* integral_profile_test.c — Strict C11 selftest for integral_motion_profile.h. */
#include <stdio.h>
#include "integral_motion_profile.h"

int main(void) {
    /* 1. Ramp step obeys max acceleration (2000 mm/s^2 * 50ms = 100 mm/s max delta). */
    int v1 = int_ramp_step(0, 1000, 2000, 50);
    if (v1 != 100) { puts("0"); return 1; }
    int v2 = int_ramp_step(950, 1000, 2000, 50);
    if (v2 != 1000) { puts("0"); return 1; }
    int v3 = int_ramp_step(500, 0, 2000, 50);
    if (v3 != 400) { puts("0"); return 1; }

    /* 2. Straight drive gives equal wheel speeds. */
    int_wheel_cmd_t s = int_diff_drive_mix(600, 0, 200, 1000);
    if (s.left_mm_s != 600 || s.right_mm_s != 600) { puts("0"); return 1; }

    /* 3. Pure positive turn spins right faster than left (opposite signs at 0 linear). */
    int_wheel_cmd_t t = int_diff_drive_mix(0, 57296, 200, 1000);
    if (!(t.left_mm_s < 0 && t.right_mm_s > 0 && -t.left_mm_s == t.right_mm_s)) { puts("0"); return 1; }

    /* 4. Symmetric saturation clamps peak to 1000 without inverting turn direction. */
    int_wheel_cmd_t sat = int_diff_drive_mix(900, 114592, 200, 1000);
    if (sat.right_mm_s != 1000 || sat.left_mm_s >= sat.right_mm_s) { puts("0"); return 1; }

    puts("1");
    return 0;
}
