/* integral_bench.c — Deterministic O(1) routing speed benchmark (1,000,000 plans). */
#define _POSIX_C_SOURCE 199309L

#include <stdio.h>
#include <time.h>

typedef struct {
    int need_reason, need_voice, need_image, need_action, need_mem;
    int avail_zeux, avail_cruor, avail_eikon, avail_kerykon, avail_mneme;
    int scar_decision;
    int max_active;
} req_t;

static int route_once(const req_t *r) {
    int active = 0;
    int w_m = (r->avail_mneme && r->need_mem) ? 1000 : 0;
    int w_k = (r->avail_kerykon && r->need_action) ? 1000 : 0;
    if (w_k) {
        if (r->scar_decision == 0) w_k = 0;
        else if (r->scar_decision == 2) w_k = 500;
    }
    int w_z = (r->avail_zeux && r->need_reason && (r->max_active - active) > 0) ? (active++, 1000) : 0;
    int w_c = (r->avail_cruor && r->need_voice && (r->max_active - active) > 0) ? (active++, 1000) : 0;
    int w_e = (r->avail_eikon && r->need_image && (r->max_active - active) > 0) ? (active++, 1000) : 0;
    return w_m + w_k + w_z + w_c + w_e;
}

int main(void) {
    const long iters = 1000000L;
    req_t r = {1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 2, 2};
    volatile long checksum = 0;

    struct timespec t0, t1;
    clock_gettime(CLOCK_MONOTONIC, &t0);
    for (long i = 0; i < iters; i++) {
        r.scar_decision = (int)(i & 3);
        checksum += route_once(&r);
    }
    clock_gettime(CLOCK_MONOTONIC, &t1);

    double elapsed_ms = (double)(t1.tv_sec - t0.tv_sec) * 1000.0 +
                        (double)(t1.tv_nsec - t0.tv_nsec) / 1e6;
    double ns_per_op = (elapsed_ms * 1e6) / (double)iters;
    printf("{\"iters\":%ld,\"elapsed_ms\":%.2f,\"ns_per_plan\":%.2f,\"checksum\":%ld}\n",
           iters, elapsed_ms, ns_per_op, (long)checksum);
    return 0;
}
