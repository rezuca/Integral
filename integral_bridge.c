/* integral_bridge.c — Integral Intelligence (∫) C11 host bridge
 * Zero dependencies. Emits canonical JSON envelope for Nema.
 * Build: cc -std=c11 -Wall -Wextra -Wshadow -Wundef -Werror -O2 integral_bridge.c -o integral_bridge
 */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>

enum {
    ORG_ZEUX    = 1,
    ORG_CRUOR   = 2,
    ORG_EIKON   = 3,
    ORG_KERYKON = 4,
    ORG_MNEME   = 5
};

enum {
    SCAR_DENY    = 0,
    SCAR_ALLOW   = 1,
    SCAR_CONFIRM = 2
};

typedef struct {
    int need_reason;
    int need_voice;
    int need_image;
    int need_action;
    int need_mem;
    int avail_zeux;
    int avail_cruor;
    int avail_eikon;
    int avail_kerykon;
    int avail_mneme;
    int scar_decision;
    int max_active;
} integral_req_t;

typedef struct {
    int w_zeux;
    int w_cruor;
    int w_eikon;
    int w_kerykon;
    int w_mneme;
    int total;
} integral_plan_t;

static int parse_flag_int(const char *s, int fallback) {
    if (s == NULL || s[0] == '\0') {
        return fallback;
    }
    char *end = NULL;
    long v = strtol(s, &end, 10);
    if (end == s || *end != '\0') {
        return fallback;
    }
    if (v < 0) return 0;
    if (v > 1000) return 1000;
    return (int)v;
}

static int compute_weight(int organ, const integral_req_t *r) {
    switch (organ) {
        case ORG_ZEUX:    return (r->avail_zeux    && r->need_reason) ? 1000 : 0;
        case ORG_CRUOR:   return (r->avail_cruor   && r->need_voice)  ? 1000 : 0;
        case ORG_EIKON:   return (r->avail_eikon   && r->need_image)  ? 1000 : 0;
        case ORG_KERYKON: return (r->avail_kerykon && r->need_action) ? 1000 : 0;
        case ORG_MNEME:   return (r->avail_mneme   && r->need_mem)    ? 1000 : 0;
        default:          return 0;
    }
}

static int apply_budget(int weight, int *active, int max_active) {
    if (weight == 0) {
        return 0;
    }
    if ((max_active - *active) > 0) {
        (*active)++;
        return weight;
    }
    return 0;
}

static int apply_scar(int organ, int weight, int scar_decision) {
    if (organ == ORG_KERYKON) {
        if (scar_decision == SCAR_DENY)    return 0;
        if (scar_decision == SCAR_CONFIRM) return 500;
    }
    return weight;
}

/* Replace compute_weight / apply_scar / apply_budget with Titanium FFI
 * (ti_integral_*) when linking against your compiled integral_router.ti object.
 */
static integral_plan_t integral_plan(const integral_req_t *r) {
    integral_plan_t p = {0};
    int active = 0;

    p.w_mneme = compute_weight(ORG_MNEME, r);

    int raw_k = compute_weight(ORG_KERYKON, r);
    p.w_kerykon = apply_scar(ORG_KERYKON, raw_k, r->scar_decision);

    p.w_zeux  = apply_budget(compute_weight(ORG_ZEUX,  r), &active, r->max_active);
    p.w_cruor = apply_budget(compute_weight(ORG_CRUOR, r), &active, r->max_active);
    p.w_eikon = apply_budget(compute_weight(ORG_EIKON, r), &active, r->max_active);

    p.total = p.w_zeux + p.w_cruor + p.w_eikon + p.w_kerykon + p.w_mneme;
    return p;
}

static const char *scar_label(int scar_decision) {
    if (scar_decision == SCAR_ALLOW)   return "allow";
    if (scar_decision == SCAR_CONFIRM) return "confirm";
    return "deny";
}

static void print_json_escaped(const char *s) {
    for (const char *c = s; *c != '\0'; c++) {
        if (*c == '"' || *c == '\\') {
            putchar('\\');
            putchar(*c);
        } else if ((unsigned char)*c >= 0x20) {
            putchar(*c);
        }
    }
}

static void emit_nema_json(const char *source, const integral_req_t *r, const integral_plan_t *p) {
    printf("{\"source\":\"");
    print_json_escaped(source);
    printf(
        "\","
        "\"weights\":{\"zeux\":%d,\"cruor\":%d,\"eikon\":%d,\"kerykon\":%d,\"mneme\":%d},"
        "\"total\":%d,"
        "\"scar_decision\":\"%s\"}\n",
        p->w_zeux, p->w_cruor, p->w_eikon, p->w_kerykon, p->w_mneme,
        p->total,
        scar_label(r->scar_decision)
    );
}

static int selftest(void) {
    integral_req_t r = {
        .need_reason = 1, .need_voice = 1, .need_image = 1,
        .need_action = 1, .need_mem = 1,
        .avail_zeux = 1, .avail_cruor = 1, .avail_eikon = 1,
        .avail_kerykon = 1, .avail_mneme = 1,
        .scar_decision = SCAR_CONFIRM,
        .max_active = 2
    };
    integral_plan_t p = integral_plan(&r);

    if (p.w_mneme != 1000)   return 0;
    if (p.w_kerykon != 500)  return 0;
    if (p.w_zeux != 1000)    return 0;
    if (p.w_cruor != 1000)   return 0;
    if (p.w_eikon != 0)      return 0;
    if (p.total != 3500)     return 0;

    r.scar_decision = SCAR_DENY;
    p = integral_plan(&r);
    if (p.w_kerykon != 0)    return 0;
    if (p.total != 3000)     return 0;

    r.scar_decision = SCAR_ALLOW;
    r.avail_eikon = 0;
    r.max_active = 3;
    p = integral_plan(&r);
    if (p.w_kerykon != 1000) return 0;
    if (p.w_eikon != 0)      return 0;
    if (p.total != 4000)     return 0;

    return 1;
}

int main(int argc, char **argv) {
    if (argc == 2 && strcmp(argv[1], "--selftest") == 0) {
        int ok = selftest();
        printf("%d\n", ok);
        return ok ? 0 : 1;
    }

    const char *source = "cli";
    integral_req_t r = {
        .need_reason = 1, .need_voice = 0, .need_image = 0,
        .need_action = 0, .need_mem = 1,
        .avail_zeux = 1, .avail_cruor = 1, .avail_eikon = 1,
        .avail_kerykon = 1, .avail_mneme = 1,
        .scar_decision = SCAR_DENY,
        .max_active = 2
    };

    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--source") == 0 && i + 1 < argc) {
            source = argv[++i];
        } else if (strcmp(argv[i], "--need-reason") == 0 && i + 1 < argc) {
            r.need_reason = parse_flag_int(argv[++i], r.need_reason);
        } else if (strcmp(argv[i], "--need-voice") == 0 && i + 1 < argc) {
            r.need_voice = parse_flag_int(argv[++i], r.need_voice);
        } else if (strcmp(argv[i], "--need-image") == 0 && i + 1 < argc) {
            r.need_image = parse_flag_int(argv[++i], r.need_image);
        } else if (strcmp(argv[i], "--need-action") == 0 && i + 1 < argc) {
            r.need_action = parse_flag_int(argv[++i], r.need_action);
        } else if (strcmp(argv[i], "--need-mem") == 0 && i + 1 < argc) {
            r.need_mem = parse_flag_int(argv[++i], r.need_mem);
        } else if (strcmp(argv[i], "--avail-zeux") == 0 && i + 1 < argc) {
            r.avail_zeux = parse_flag_int(argv[++i], r.avail_zeux);
        } else if (strcmp(argv[i], "--avail-cruor") == 0 && i + 1 < argc) {
            r.avail_cruor = parse_flag_int(argv[++i], r.avail_cruor);
        } else if (strcmp(argv[i], "--avail-eikon") == 0 && i + 1 < argc) {
            r.avail_eikon = parse_flag_int(argv[++i], r.avail_eikon);
        } else if (strcmp(argv[i], "--avail-kerykon") == 0 && i + 1 < argc) {
            r.avail_kerykon = parse_flag_int(argv[++i], r.avail_kerykon);
        } else if (strcmp(argv[i], "--avail-mneme") == 0 && i + 1 < argc) {
            r.avail_mneme = parse_flag_int(argv[++i], r.avail_mneme);
        } else if (strcmp(argv[i], "--scar") == 0 && i + 1 < argc) {
            const char *s = argv[++i];
            if (strcmp(s, "allow") == 0 || strcmp(s, "1") == 0) {
                r.scar_decision = SCAR_ALLOW;
            } else if (strcmp(s, "confirm") == 0 || strcmp(s, "2") == 0) {
                r.scar_decision = SCAR_CONFIRM;
            } else {
                r.scar_decision = SCAR_DENY;
            }
        } else if (strcmp(argv[i], "--max-active") == 0 && i + 1 < argc) {
            r.max_active = parse_flag_int(argv[++i], r.max_active);
        }
    }

    integral_plan_t p = integral_plan(&r);
    emit_nema_json(source, &r, &p);
    return 0;
}
