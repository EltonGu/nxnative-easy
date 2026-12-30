#pragma once
#include "dm.h"
#include <sys/stat.h>

// Load borrows feature pointers synchronously. Queued saves carry only copied values
// and indexes into the immutable session installed by the last load.
typedef struct {
    const dm_cheat_feature_t *feature;
    char key[144], value[64], imported[65];
    bool on;
} dm_state_row;
typedef struct {
    int count;
    dm_state_row rows[256];
} dm_state_rows;
bool dm_state_open(const char *prefix, const char *title, const char *main_id, dm_state_rows *rows, struct stat *seen);
// On the files queue, after a successful open, follow or save.
struct stat dm_state_values_stamp(void);
bool dm_state_follow(dm_state_rows *rows, struct stat *seen);
bool dm_state_save(const dm_state_rows *rows, bool values, struct stat *seen);
bool dm_cheat_state_matches(const char *saved_key, const char *feature_key);
