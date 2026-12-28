/* integral_stepper_test.c — Strict C11 selftest for integral_stepper.h. */
#include <stdio.h>
#include "integral_stepper.h"

int main(void) {
    int_stepper_t s;
    int_stepper_init(&s, -100, 100, 1000u);
    int_stepper_set_target(&s, 3);

    /* Not enough time yet -> no pulse. */
    if (int_stepper_tick(&s, 500u, 0, 0) != 0) { puts("0"); return 1; }
    /* Reaches 1000us -> pulse #1 (pos=1). */
    if (int_stepper_tick(&s, 500u, 0, 0) != 1 || s.pos != 1) { puts("0"); return 1; }
    /* Max limit hit -> must block forward pulse. */
    if (int_stepper_tick(&s, 1000u, 0, 1) != 0 || s.pos != 1) { puts("0"); return 1; }
    /* Limit cleared -> completes steps to 3. */
    if (int_stepper_tick(&s, 1000u, 0, 0) != 1 || s.pos != 2) { puts("0"); return 1; }
    if (int_stepper_tick(&s, 1000u, 0, 0) != 1 || s.pos != 3) { puts("0"); return 1; }
    if (int_stepper_tick(&s, 1000u, 0, 0) != 0 || s.dir != 0) { puts("0"); return 1; }

    /* Soft upper limit clamps target to 100. */
    int_stepper_set_target(&s, 500);
    if (s.target != 100) { puts("0"); return 1; }

    puts("1");
    return 0;
}
