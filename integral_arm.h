/* integral_arm.h — Freestanding C11 pure-integer 2-link arm trajectory & limits.
 *
 * Matches `integral_arm.py` with zero malloc, zero libc headers, zero floats,
 * and zero sqrt. Safe for ESP32, STM32, RP2040, Linux, macOS, and Titan OS.
 */
#ifndef INTEGRAL_ARM_H
#define INTEGRAL_ARM_H

static inline int int_arm_reachable(int x_mm, int y_mm, int link1_mm, int link2_mm) {
    int l1 = (link1_mm > 0) ? link1_mm : 1;
    int l2 = (link2_mm > 0) ? link2_mm : 1;
    long long d2 = (long long)x_mm * (long long)x_mm + (long long)y_mm * (long long)y_mm;
    long long outer = (long long)(l1 + l2);
    long long diff = (long long)(l1 - l2);
    if (diff < 0) diff = -diff;
    return (d2 >= diff * diff && d2 <= outer * outer) ? 1 : 0;
}

static inline int int_arm_clamp_mdeg(int angle_mdeg, int min_mdeg, int max_mdeg) {
    if (angle_mdeg < min_mdeg) return min_mdeg;
    if (angle_mdeg > max_mdeg) return max_mdeg;
    return angle_mdeg;
}

static inline int int_arm_step_toward(int current_mdeg, int target_mdeg, int max_step_mdeg) {
    int step = (max_step_mdeg > 0) ? max_step_mdeg : 1;
    int diff = target_mdeg - current_mdeg;
    if (diff > step) return current_mdeg + step;
    if (diff < -step) return current_mdeg - step;
    return target_mdeg;
}

#endif /* INTEGRAL_ARM_H */
