/* integral_motion_profile.h — Freestanding C11 integer motor ramp & diff-drive mixer.
 *
 * Zero malloc, zero libc headers, zero floating-point math.
 * Prevents gear shock, tire slip, and battery brownouts by ramping velocity
 * smoothly with strict acceleration limits and symmetric wheel saturation.
 */
#ifndef INTEGRAL_MOTION_PROFILE_H
#define INTEGRAL_MOTION_PROFILE_H

typedef struct {
    int left_mm_s;
    int right_mm_s;
} int_wheel_cmd_t;

static inline int int_prof_clamp(int v, int lo, int hi) {
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}

/* Move current_v toward target_v without exceeding max_accel_mm_s2. */
static inline int int_ramp_step(int current_v, int target_v, int max_accel_mm_s2, int dt_ms) {
    int dt = (dt_ms > 0) ? dt_ms : 1;
    int accel = (max_accel_mm_s2 > 0) ? max_accel_mm_s2 : 1;
    int max_delta = (int)(((long long)accel * (long long)dt) / 1000LL);
    if (max_delta < 1) max_delta = 1;

    int diff = target_v - current_v;
    if (diff > max_delta) return current_v + max_delta;
    if (diff < -max_delta) return current_v - max_delta;
    return target_v;
}

/* Mix (linear_mm_s, angular_mdeg_s) into left/right wheel speeds preserving turn ratio. */
static inline int_wheel_cmd_t int_diff_drive_mix(
    int linear_mm_s,
    int angular_mdeg_s,
    int wheelbase_mm,
    int max_wheel_mm_s
) {
    int_wheel_cmd_t out;
    int wb = (wheelbase_mm > 0) ? wheelbase_mm : 200;
    int cap = (max_wheel_mm_s > 0) ? max_wheel_mm_s : 1000;

    /* omega_rad * wb / 2 = (angular_mdeg_s * wb) / (2 * 57296) */
    long long half_turn = ((long long)angular_mdeg_s * (long long)wb) / 114592LL;
    long long l = (long long)linear_mm_s - half_turn;
    long long r = (long long)linear_mm_s + half_turn;

    /* Symmetric desaturation preserves curvature when one wheel clips. */
    long long peak = (l < 0 ? -l : l);
    long long rabs = (r < 0 ? -r : r);
    if (rabs > peak) peak = rabs;
    if (peak > (long long)cap) {
        l = (l * (long long)cap) / peak;
        r = (r * (long long)cap) / peak;
    }

    out.left_mm_s = int_prof_clamp((int)l, -cap, cap);
    out.right_mm_s = int_prof_clamp((int)r, -cap, cap);
    return out;
}

#endif /* INTEGRAL_MOTION_PROFILE_H */
