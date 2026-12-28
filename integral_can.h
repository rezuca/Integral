/* integral_can.h — Freestanding C11 13-byte CAN-style bus codec with CRC-8/SMBUS.
 *
 * Matches `integral_can.py` byte-for-byte (little-endian):
 *   [0]     magic    = 0xA5
 *   [1]     msg_type = 0x01 HEARTBEAT | 0x02 VEL_CMD | 0x03 ODOM | 0x04 BATT | 0xFF ESTOP
 *   [2..3]  seq      = uint16 LE
 *   [4..7]  arg_a    = int32 LE
 *   [8..11] arg_b    = int32 LE
 *   [12]    crc8     = CRC-8/SMBUS (poly 0x07) over bytes [0..11]
 *
 * Zero malloc, zero libc headers, zero floating-point math.
 */
#ifndef INTEGRAL_CAN_H
#define INTEGRAL_CAN_H

#include <stdint.h>

#define INT_CAN_MAGIC         0xA5u
#define INT_CAN_PACKET_LEN    13u

#define INT_CAN_HEARTBEAT     0x01u
#define INT_CAN_VEL_CMD       0x02u
#define INT_CAN_ODOM          0x03u
#define INT_CAN_BATT          0x04u
#define INT_CAN_ESTOP         0xFFu

#define INT_CAN_OK             0
#define INT_CAN_ERR_CRC       -1
#define INT_CAN_ERR_MAGIC     -2
#define INT_CAN_ERR_TYPE      -3

typedef struct {
    uint8_t  msg_type;
    uint16_t seq;
    int32_t  arg_a;
    int32_t  arg_b;
    uint8_t  crc;
} int_can_pkt_t;

static inline int int_can_valid_type(uint8_t mt) {
    return (mt == INT_CAN_HEARTBEAT || mt == INT_CAN_VEL_CMD ||
            mt == INT_CAN_ODOM || mt == INT_CAN_BATT || mt == INT_CAN_ESTOP);
}

static inline uint8_t int_can_crc8(const uint8_t *data, unsigned len) {
    uint8_t crc = 0u;
    for (unsigned i = 0; i < len; ++i) {
        crc ^= data[i];
        for (unsigned b = 0; b < 8; ++b) {
            if (crc & 0x80u) {
                crc = (uint8_t)(((crc << 1) ^ 0x07u) & 0xFFu);
            } else {
                crc = (uint8_t)((crc << 1) & 0xFFu);
            }
        }
    }
    return crc;
}

static inline void int_can_put_u16(uint8_t *out, uint16_t v) {
    out[0] = (uint8_t)(v & 0xFFu);
    out[1] = (uint8_t)((v >> 8) & 0xFFu);
}

static inline void int_can_put_i32(uint8_t *out, int32_t v) {
    uint32_t u = (uint32_t)v;
    out[0] = (uint8_t)(u & 0xFFu);
    out[1] = (uint8_t)((u >> 8) & 0xFFu);
    out[2] = (uint8_t)((u >> 16) & 0xFFu);
    out[3] = (uint8_t)((u >> 24) & 0xFFu);
}

static inline uint16_t int_can_get_u16(const uint8_t *in) {
    return (uint16_t)((uint16_t)in[0] | ((uint16_t)in[1] << 8));
}

static inline int32_t int_can_get_i32(const uint8_t *in) {
    uint32_t u = (uint32_t)in[0] |
                 ((uint32_t)in[1] << 8) |
                 ((uint32_t)in[2] << 16) |
                 ((uint32_t)in[3] << 24);
    return (int32_t)u;
}

static inline int int_can_encode(uint8_t msg_type, uint16_t seq, int32_t arg_a, int32_t arg_b, uint8_t out[INT_CAN_PACKET_LEN]) {
    if (!int_can_valid_type(msg_type)) {
        return INT_CAN_ERR_TYPE;
    }
    out[0] = INT_CAN_MAGIC;
    out[1] = msg_type;
    int_can_put_u16(&out[2], seq);
    int_can_put_i32(&out[4], arg_a);
    int_can_put_i32(&out[8], arg_b);
    out[12] = int_can_crc8(out, 12u);
    return INT_CAN_OK;
}

static inline int int_can_decode(const uint8_t in[INT_CAN_PACKET_LEN], int_can_pkt_t *out) {
    if (int_can_crc8(in, 12u) != in[12]) {
        return INT_CAN_ERR_CRC;
    }
    if (in[0] != INT_CAN_MAGIC) {
        return INT_CAN_ERR_MAGIC;
    }
    if (!int_can_valid_type(in[1])) {
        return INT_CAN_ERR_TYPE;
    }
    out->msg_type = in[1];
    out->seq = int_can_get_u16(&in[2]);
    out->arg_a = int_can_get_i32(&in[4]);
    out->arg_b = int_can_get_i32(&in[8]);
    out->crc = in[12];
    return INT_CAN_OK;
}

#endif /* INTEGRAL_CAN_H */
