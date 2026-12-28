/* integral_fusion.h — Header-only freestanding C11 integer sensor fusion & safety.
 *
 * Zero malloc, zero libc headers, zero floating-point math.
 * Safe for bare-metal MCUs (ESP32, STM32, RP2040) and Titan OS kernels.
 */
#ifndef INTEGRAL_FUSION_H
#define INTEGRAL_FUSION_H

typedef struct {
    int alpha;      /* [0, 1000] gyro trust factor */
    int angle_mdeg; /* current attitude estimate in millidegrees */
} int_cf_t;

typedef struct {
    int x; /* state estimate (scaled units) */
    int p; /* estimate covariance (> 0) */
    int q; /* process noise (>= 0) */
    int r; /* measurement noise (> 0) */
} int_kalman1d_t;

typedef struct {
    int linear_mm_s;
    int angular_mdeg_s;
} int_vel_cmd_t;

static inline int int_clamp_i(int v, int lo, int hi) {
    if (v < lo) return lo;
    if (v > hi) return hi;
    return v;
}

static inline int int_cf_update(int_cf_t *cf, int gyro_mdeg_s, int accel_mdeg, int dt_ms) {
    int dt = (dt_ms > 0) ? dt_ms : 1;
    int a = int_clamp_i(cf->alpha, 0, 1000);
    long long gyro_delta = ((long long)gyro_mdeg_s * (long long)dt) / 1000LL;
    long long predicted = (long long)cf->angle_mdeg + gyro_delta;
    long long fused = ((long long)a * predicted + (long long)(1000 - a) * (long long)accel_mdeg) / 1000LL;
    cf->angle_mdeg = (int)fused;
    return cf->angle_mdeg;
}

static inline int int_kalman1d_update(int_kalman1d_t *kf, int measurement) {
    int r = (kf->r > 0) ? kf->r : 1;
    int q = (kf->q >= 0) ? kf->q : 0;
    int p_pred = kf->p + q;
    if (p_pred <= 0) p_pred = 1;
    long long k_scaled = ((long long)p_pred * 1000LL) / (long long)(p_pred + r);
    long long dx = (long long)measurement - (long long)kf->x;
    kf->x = kf->x + (int)((k_scaled * dx) / 1000LL);
    long long next_p = ((1000LL - k_scaled) * (long long)p_pred) / 1000LL;
    kf->p = (next_p > 0) ? (int)next_p : 1;
    return kf->x;
}

static inline int_vel_cmd_t int_clamp_velocity(
    int cmd_linear_mm_s,
    int cmd_angular_mdeg_s,
    int nearest_obstacle_mm,
    int stop_mm,
    int slow_mm,
    int max_linear_mm_s,
    int max_angular_mdeg_s
) {
    int_vel_cmd_t out;
    int lin = int_clamp_i(cmd_linear_mm_s, -max_linear_mm_s, max_linear_mm_s);
    int ang = int_clamp_i(cmd_angular_mdeg_s, -max_angular_mdeg_s, max_angular_mdeg_s);
    int dist = (nearest_obstacle_mm > 0) ? nearest_obstacle_mm : 0;

    if (lin > 0) {
        if (dist <= stop_mm) {
            lin = 0;
        } else if (dist < slow_mm) {
            int span = slow_mm - stop_mm;
            if (span <= 0) span = 1;
            long long scale = ((long long)(dist - stop_mm) * 1000LL) / (long long)span;
            lin = (int)(((long long)lin * scale) / 1000LL);
        }
    }

    out.linear_mm_s = lin;
    out.angular_mdeg_s = ang;
    return out;
}

#endif /* INTEGRAL_FUSION_H */
