#pragma once
#include <stdint.h>

// Selector zero is off. Only the transient nonzero override lives here;
// the caller owns the persisted selection and resets on selection/lifetime changes.
typedef struct { unsigned value; } dm_cheat_stepper_t;

static inline void dm_cheat_stepper_reset(dm_cheat_stepper_t *s) { s->value = 0; }

static inline unsigned dm_cheat_stepper_update(dm_cheat_stepper_t *s, unsigned saved,
                                               unsigned lo, unsigned hi, uint32_t buttons,
                                               uint32_t up_mask, uint32_t down_mask) {
    if (!lo || saved < lo || saved > hi) {
        dm_cheat_stepper_reset(s);
        return saved;
    }
    unsigned value = s->value ? s->value : saved;
    // Both conditions run on every held pass, in source order.
    if (up_mask && (buttons & up_mask) == up_mask && value < hi) ++value;
    if (down_mask && (buttons & down_mask) == down_mask && value > lo) --value;
    s->value = value;
    return value;
}
