/* integral_mcu_node.c — Complete zero-malloc C11 robot control-loop node.
 *
 * Unifies:
 *   - integral_can.h     (13-byte CAN-style CRC-8 codec)
 *   - integral_fusion.h  (integer IMU complementary + 1D Kalman + safety envelope)
 *   - integral_robotics.h (watchdog / E-stop primitives)
 *
 * Compiles strictly under -std=c11 -Wall -Wextra -Wshadow -Wundef -Werror.
 */
#include <stdio.h>
#include "integral_can.h"
#include "integral_fusion.h"
#include "integral_robotics.h"

typedef struct {
    int_cf_t       cf;
    int_kalman1d_t range_kf;
    int            estop_latched;
    int            x_mm;
    uint16_t       tx_seq;
} robot_node_t;

static int robot_node_step(
    robot_node_t *node,
    const uint8_t rx[INT_CAN_PACKET_LEN],
    int gyro_mdeg_s,
    int accel_mdeg,
    int raw_range_mm,
    int dt_ms,
    uint8_t tx[INT_CAN_PACKET_LEN]
) {
    int_can_pkt_t pkt;
    if (int_can_decode(rx, &pkt) != INT_CAN_OK) {
        /* Fail closed on corrupt bus frame. */
        return int_can_encode(INT_CAN_ESTOP, node->tx_seq++, 1, 0, tx);
    }

    if (pkt.msg_type == INT_CAN_ESTOP) {
        node->estop_latched = 1;
        return int_can_encode(INT_CAN_ESTOP, node->tx_seq++, 1, 0, tx);
    }

    int_cf_update(&node->cf, gyro_mdeg_s, accel_mdeg, dt_ms);
    int filt_range = int_kalman1d_update(&node->range_kf, raw_range_mm);

    int cmd_lin = (pkt.msg_type == INT_CAN_VEL_CMD && !node->estop_latched) ? pkt.arg_a : 0;
    int cmd_ang = (pkt.msg_type == INT_CAN_VEL_CMD && !node->estop_latched) ? pkt.arg_b : 0;

    int_vel_cmd_t safe = int_clamp_velocity(cmd_lin, cmd_ang, filt_range, 250, 1000, 1200, 90000);
    node->x_mm += (safe.linear_mm_s * dt_ms) / 1000;

    return int_can_encode(INT_CAN_ODOM, node->tx_seq++, node->x_mm, safe.linear_mm_s, tx);
}

int main(void) {
    robot_node_t node = {
        .cf = { 900, 0 },
        .range_kf = { 1200, 500, 50, 200 },
        .estop_latched = 0,
        .x_mm = 0,
        .tx_seq = 1u
    };

    uint8_t rx[INT_CAN_PACKET_LEN];
    uint8_t tx[INT_CAN_PACKET_LEN];
    int_can_pkt_t out;

    /* 1. Valid VEL_CMD with clear obstacle (1500 mm) -> advances x_mm safely. */
    if (int_can_encode(INT_CAN_VEL_CMD, 1u, 1000, 0, rx) != INT_CAN_OK) { puts("0"); return 1; }
    if (robot_node_step(&node, rx, 0, 0, 1500, 100, tx) != INT_CAN_OK) { puts("0"); return 1; }
    if (int_can_decode(tx, &out) != INT_CAN_OK || out.msg_type != INT_CAN_ODOM || out.arg_a <= 0) {
        puts("0");
        return 1;
    }

    /* 2. Corrupt frame -> must fail closed and emit ESTOP packet. */
    rx[4] ^= 0x01u;
    if (robot_node_step(&node, rx, 0, 0, 1500, 100, tx) != INT_CAN_OK) { puts("0"); return 1; }
    if (int_can_decode(tx, &out) != INT_CAN_OK || out.msg_type != INT_CAN_ESTOP) {
        puts("0");
        return 1;
    }

    /* 3. Explicit ESTOP latches stop so subsequent VEL_CMD outputs linear=0. */
    if (int_can_encode(INT_CAN_ESTOP, 2u, 1, 0, rx) != INT_CAN_OK) { puts("0"); return 1; }
    robot_node_step(&node, rx, 0, 0, 1500, 100, tx);
    if (int_can_encode(INT_CAN_VEL_CMD, 3u, 1000, 0, rx) != INT_CAN_OK) { puts("0"); return 1; }
    robot_node_step(&node, rx, 0, 0, 1500, 100, tx);
    if (int_can_decode(tx, &out) != INT_CAN_OK || out.msg_type != INT_CAN_ODOM || out.arg_b != 0) {
        puts("0");
        return 1;
    }

    puts("1");
    return 0;
}
