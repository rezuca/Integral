#ifndef INTEGRAL_WATCHDOG_H
#define INTEGRAL_WATCHDOG_H

/*
 * integral_watchdog.h — Pure-integer, zero-malloc, zero-libc robotics safety
 * supervisor for Integral (∫).
 *
 * Monitors four real-world failure modes on ESP32/STM32/RP2040/Linux robots:
 *   1. Command heartbeat loss (UART/Wi-Fi/BLE dropout)
 *   2. Battery brownout with hysteresis (warn -> cutoff -> recover)
 *   3. Thermal derating and cutoff (in tenths of degrees Celsius)
 *   4. Motor stall detection (commanded motion with zero encoder progress)
 *
 * IMPORTANT: Software safety supervisors supplement — never replace — a
 * physical hardware kill switch and fuse/BMS protection.
 */

#include <stdint.h>
#include <stdbool.h>

#define INTEGRAL_WD_OK            0u
#define INTEGRAL_WD_FAULT_HEARTBEAT (1u << 0)
#define INTEGRAL_WD_FAULT_BATTERY   (1u << 1)
#define INTEGRAL_WD_FAULT_THERMAL   (1u << 2)
#define INTEGRAL_WD_FAULT_STALL     (1u << 3)
#define INTEGRAL_WD_FAULT_ESTOP     (1u << 4)

#define INTEGRAL_WD_WARN_NONE     0u
#define INTEGRAL_WD_WARN_BATTERY  (1u << 0)
#define INTEGRAL_WD_WARN_THERMAL  (1u << 1)

typedef struct {
    uint32_t cmd_timeout_ms;
    uint32_t stall_timeout_ms;
    int32_t  stall_cmd_min;
    uint32_t bat_warn_mv;
    uint32_t bat_cutoff_mv;
    uint32_t bat_recover_mv;
    int32_t  temp_derate_c10;   /* e.g. 650 = 65.0 C */
    int32_t  temp_cutoff_c10;   /* e.g. 800 = 80.0 C */
    int32_t  derate_scale_permille; /* 0..1000 */
} IntegralWdConfig;

typedef struct {
    IntegralWdConfig cfg;
    uint32_t last_cmd_ms;
    uint32_t stall_start_ms;
    bool     stall_armed;
    bool     initialized;
    uint32_t faults;
    uint32_t warnings;
    int32_t  scale_permille;    /* 1000 = full, derated < 1000, 0 = faulted */
} IntegralWatchdog;

static inline IntegralWdConfig integral_wd_default_config(void) {
    IntegralWdConfig c;
    c.cmd_timeout_ms        = 500u;
    c.stall_timeout_ms      = 800u;
    c.stall_cmd_min         = 200;
    c.bat_warn_mv           = 11100u;
    c.bat_cutoff_mv         = 10200u;
    c.bat_recover_mv        = 11400u;
    c.temp_derate_c10       = 650;
    c.temp_cutoff_c10       = 800;
    c.derate_scale_permille = 500;
    return c;
}

static inline void integral_wd_init(IntegralWatchdog *wd, IntegralWdConfig cfg, uint32_t now_ms) {
    wd->cfg            = cfg;
    wd->last_cmd_ms    = now_ms;
    wd->stall_start_ms = now_ms;
    wd->stall_armed    = false;
    wd->initialized    = true;
    wd->faults         = INTEGRAL_WD_OK;
    wd->warnings       = INTEGRAL_WD_WARN_NONE;
    wd->scale_permille = 1000;
}

static inline void integral_wd_feed_cmd(IntegralWatchdog *wd, uint32_t now_ms) {
    wd->last_cmd_ms = now_ms;
}

static inline void integral_wd_trip_estop(IntegralWatchdog *wd) {
    wd->faults |= INTEGRAL_WD_FAULT_ESTOP;
    wd->scale_permille = 0;
}

static inline void integral_wd_reset(IntegralWatchdog *wd, uint32_t now_ms) {
    wd->faults         = INTEGRAL_WD_OK;
    wd->warnings       = INTEGRAL_WD_WARN_NONE;
    wd->last_cmd_ms    = now_ms;
    wd->stall_start_ms = now_ms;
    wd->stall_armed    = false;
    wd->scale_permille = 1000;
}

static inline int32_t integral_wd_abs32(int32_t v) {
    if (v == INT32_MIN) {
        return INT32_MAX;
    }
    return (v < 0) ? -v : v;
}

static inline uint32_t integral_wd_update(
    IntegralWatchdog *wd,
    uint32_t now_ms,
    uint32_t battery_mv,
    int32_t  temp_c10,
    int32_t  cmd_permille,
    int32_t  enc_delta_ticks
) {
    if (!wd->initialized) {
        wd->faults |= INTEGRAL_WD_FAULT_ESTOP;
        wd->scale_permille = 0;
        return wd->faults;
    }

    /* 1. Command heartbeat loss (wrap-safe unsigned subtraction) */
    if ((uint32_t)(now_ms - wd->last_cmd_ms) > wd->cfg.cmd_timeout_ms) {
        wd->faults |= INTEGRAL_WD_FAULT_HEARTBEAT;
    }

    /* 2. Battery brownout with hysteresis */
    if (battery_mv <= wd->cfg.bat_cutoff_mv) {
        wd->faults   |= INTEGRAL_WD_FAULT_BATTERY;
        wd->warnings |= INTEGRAL_WD_WARN_BATTERY;
    } else if (battery_mv <= wd->cfg.bat_warn_mv) {
        wd->warnings |= INTEGRAL_WD_WARN_BATTERY;
    } else if (battery_mv >= wd->cfg.bat_recover_mv) {
        wd->warnings &= ~INTEGRAL_WD_WARN_BATTERY;
    }

    /* 3. Thermal derate and cutoff */
    if (temp_c10 >= wd->cfg.temp_cutoff_c10) {
        wd->faults   |= INTEGRAL_WD_FAULT_THERMAL;
        wd->warnings |= INTEGRAL_WD_WARN_THERMAL;
    } else if (temp_c10 >= wd->cfg.temp_derate_c10) {
        wd->warnings |= INTEGRAL_WD_WARN_THERMAL;
    } else {
        wd->warnings &= ~INTEGRAL_WD_WARN_THERMAL;
    }

    /* 4. Motor stall detection */
    if (integral_wd_abs32(cmd_permille) >= wd->cfg.stall_cmd_min && enc_delta_ticks == 0) {
        if (!wd->stall_armed) {
            wd->stall_armed    = true;
            wd->stall_start_ms = now_ms;
        } else if ((uint32_t)(now_ms - wd->stall_start_ms) >= wd->cfg.stall_timeout_ms) {
            wd->faults |= INTEGRAL_WD_FAULT_STALL;
        }
    } else {
        wd->stall_armed = false;
    }

    /* Compute safe output scale (0 on any latched fault) */
    if (wd->faults != INTEGRAL_WD_OK) {
        wd->scale_permille = 0;
    } else if ((wd->warnings & INTEGRAL_WD_WARN_THERMAL) != 0u) {
        int32_t s = wd->cfg.derate_scale_permille;
        if (s < 0) s = 0;
        if (s > 1000) s = 1000;
        wd->scale_permille = s;
    } else {
        wd->scale_permille = 1000;
    }

    return wd->faults;
}

static inline int32_t integral_wd_apply(const IntegralWatchdog *wd, int32_t cmd_permille) {
    if (!wd->initialized || wd->faults != INTEGRAL_WD_OK) {
        return 0;
    }
    return (int32_t)(((int64_t)cmd_permille * (int64_t)wd->scale_permille) / 1000);
}

#endif /* INTEGRAL_WATCHDOG_H */
