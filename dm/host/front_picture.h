// DM_PICTURE_FIT is shared by the launcher, touch mapping and presentation.
#pragma once
#include <string.h>
#include <math.h>

typedef enum { DM_PICTURE_FIT, DM_PICTURE_FILL, DM_PICTURE_STRETCH } DmPictureMode;

static inline DmPictureMode dm_picture_mode(const char *value) {
    if (value && !strcmp(value, "fill")) return DM_PICTURE_FILL;
    if (value && !strcmp(value, "stretch")) return DM_PICTURE_STRETCH;
    return DM_PICTURE_FIT;
}

// Map a nonempty AppKit view (bottom left) to the touch screen (top left).
static inline void dm_mac_picture_touch(DmPictureMode mode, double aspect, double width, double height,
                                        double x, double y, float *tx, float *ty) {
    double w = width, h = height;
    if (mode != DM_PICTURE_STRETCH) {
        if ((w / h > aspect) == (mode == DM_PICTURE_FIT)) w = h * aspect; else h = w / aspect;
    }
    double x0 = (width - w) / 2, y0 = (height - h) / 2;
    *tx = (float)fmin(fmax((x - x0) / w, 0), 0.999);
    *ty = (float)fmin(fmax(1 - (y - y0) / h, 0), 0.999);
}
