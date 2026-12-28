/* integral_fusion_test.c — Strict C11 selftest for integral_fusion.h. */
#include <stdio.h>
#include "integral_fusion.h"

int main(void) {
    int_cf_t cf = { 900, 0 };
    int a1 = int_cf_update(&cf, 10000, 1000, 100);
    if (a1 != 1000) {
        puts("0");
        return 1;
    }

    int_kalman1d_t kf = { 1000, 500, 50, 200 };
    int v1 = int_kalman1d_update(&kf, 1200);
    if (!(v1 > 1000 && v1 < 1200)) {
        puts("0");
        return 1;
    }

    int_vel_cmd_t stop = int_clamp_velocity(1000, 5000, 200, 250, 1000, 1200, 90000);
    if (stop.linear_mm_s != 0) {
        puts("0");
        return 1;
    }
    int_vel_cmd_t slow = int_clamp_velocity(1000, 5000, 625, 250, 1000, 1200, 90000);
    if (!(slow.linear_mm_s >= 490 && slow.linear_mm_s <= 510)) {
        puts("0");
        return 1;
    }
    int_vel_cmd_t full = int_clamp_velocity(1000, 5000, 2000, 250, 1000, 1200, 90000);
    if (full.linear_mm_s != 1000) {
        puts("0");
        return 1;
    }

    puts("1");
    return 0;
}
