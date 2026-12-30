#include <assert.h>
#include <stdio.h>
#include "../cheat_steps.h"

static unsigned tick(dm_cheat_stepper_t *s, unsigned saved, uint32_t buttons) {
    return dm_cheat_stepper_update(s, saved, 3, 6, buttons, 0x2010, 0x8010);
}

int main(void) {
    dm_cheat_stepper_t a = {0}, b = {0};
    assert(tick(&a, 1, 0x2010) == 1);
    assert(tick(&a, 2, 0x8010) == 2);
    assert(tick(&a, 7, 0x8010) == 7);
    assert(tick(&a, 3, 0x10) == 3);
    assert(tick(&a, 3, 0x2000) == 3);
    assert(tick(&a, 3, 0x2010) == 4);
    assert(tick(&a, 3, 0x2010) == 5);
    assert(tick(&a, 3, 0) == 5);
    assert(tick(&b, 3, 0) == 3);
    assert(tick(&a, 3, 0x2011) == 6);
    assert(tick(&a, 3, 0x2010) == 6);
    assert(tick(&a, 3, 0xa010) == 5); // up saturates before down
    assert(tick(&a, 3, 0xa010) == 5);
    assert(tick(&a, 3, 0x8010) == 4);
    assert(tick(&a, 3, 0x8010) == 3);
    assert(tick(&a, 3, 0x8010) == 3);
    assert(tick(&a, 3, 0xa010) == 3);
    assert(tick(&a, 3, 0x2010) == 4);
    dm_cheat_stepper_reset(&a);
    assert(tick(&a, 3, 0) == 3);
    assert(dm_cheat_stepper_update(&a, 3, 0, 0, 0x2010, 0x2010, 0x8010) == 3);
    assert(dm_cheat_stepper_update(&a, 3, 3, 6, 0, 0, 0) == 3);
    puts("cheat_steps: all tests passed");
}
