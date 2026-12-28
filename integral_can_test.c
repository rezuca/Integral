/* integral_can_test.c — Strict C11 selftest & hex emitter for integral_can.h. */
#include <stdio.h>
#include <string.h>
#include "integral_can.h"

int main(int argc, char **argv) {
    uint8_t buf[INT_CAN_PACKET_LEN];
    if (int_can_encode(INT_CAN_VEL_CMD, 42u, 850, -15000, buf) != INT_CAN_OK) {
        puts("0");
        return 1;
    }

    if (argc == 2 && strcmp(argv[1], "--hex") == 0) {
        for (unsigned i = 0; i < INT_CAN_PACKET_LEN; ++i) {
            printf("%02x", buf[i]);
        }
        putchar('\n');
        return 0;
    }

    int_can_pkt_t pkt;
    if (int_can_decode(buf, &pkt) != INT_CAN_OK) {
        puts("0");
        return 1;
    }
    if (pkt.msg_type != INT_CAN_VEL_CMD || pkt.seq != 42u || pkt.arg_a != 850 || pkt.arg_b != -15000) {
        puts("0");
        return 1;
    }

    /* Single-bit flip must fail CRC. */
    buf[5] ^= 0x01u;
    if (int_can_decode(buf, &pkt) != INT_CAN_ERR_CRC) {
        puts("0");
        return 1;
    }

    puts("1");
    return 0;
}
