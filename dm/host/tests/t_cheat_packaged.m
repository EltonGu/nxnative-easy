#import <Foundation/Foundation.h>
#include "dm.h"
#include <stdio.h>

module_t mods[2];
module_t *g_mod = mods;
int g_nmod = 2;
void dm_cheats_clear_program(void) {}

int main(int argc, char **argv) {
    @autoreleasepool {
        if (argc != 2) { fprintf(stderr, "usage: %s APP_ROOT\n", argv[0]); return 2; }
        memset(mods, 0, sizeof mods);
        mods[0] = (module_t){.name = "main", .build_id = "709bfd66115298640155fcc4979dba15"};
        mods[1] = (module_t){.name = "sdk", .build_id = "bb560bdfa85b4a97786ae2c3b7995df6"};
        if (!dm_cheats_bind_program(argv[1], true)) {
            fprintf(stderr, "manifest rejected\n");
            return 1;
        }
        int n = dm_cheats_manifest_count();
        printf("parsed feature count: %d\n", n);
        for (int i = 0; i < n; ++i) {
            const dm_cheat_feature_t *f = dm_cheats_manifest_row(i);
            if (!f) { fprintf(stderr, "row %d unavailable\n", i); return 1; }
            printf("%s: %s (%d choices)\n", f->id, f->label, f->nchoices);
        }
        return n == 16 ? 0 : 1;
    }
}
