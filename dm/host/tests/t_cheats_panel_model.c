// Check the Cheats/settings panel model (../cheats_panel_model.h): the four categories the panel shows on both iOS and
// Mac, and the "方案 B" rule that on Mac the rows the platform cannot honour, or that belong to the launcher's own
// Settings, are shown but disabled with a reason, while rows the Mac can honour (the pad layout) and the whole Cheats
// category stay interactive. Pure logic, no AppKit: this is the part the panel's views are built from.
#include "../cheats_panel_model.h"
#include <stdio.h>
#include <string.h>

static int checks, fails;
#define CHECK(c, msg) do { checks++; if (!(c)) { fails++; fprintf(stderr, "FAIL: %s (line %d)\n", msg, __LINE__); } } while (0)

int main(void) {
    // --- The four categories, in the order the rail shows them, the same on iOS and Mac ---
    CHECK(panel_category_count() == 4, "four categories");
    CHECK(strcmp(panel_category_name(PANEL_CAT_DISPLAY), "显示") == 0, "category 0 is 显示");
    CHECK(strcmp(panel_category_name(PANEL_CAT_CONTROL), "操控") == 0, "category 1 is 操控");
    CHECK(strcmp(panel_category_name(PANEL_CAT_CONTRIBUTE), "贡献") == 0, "category 2 is 贡献");
    CHECK(strcmp(panel_category_name(PANEL_CAT_CHEATS), "金手指") == 0, "category 3 is 金手指");

    // --- 金手指 is fully interactive on both platforms (it is the one the Mac already implements) ---
    // A plain cheat row on the cheats page: interactive on iOS and Mac alike.
    CHECK(panel_row_interactive(PANEL_PLAT_MAC, PANEL_CAT_CHEATS, PANEL_ROW_RESOLUTION) == 1, "cheat resolution interactive on Mac");
    CHECK(panel_row_interactive(PANEL_PLAT_IOS, PANEL_CAT_CHEATS, PANEL_ROW_RESOLUTION) == 1, "cheat resolution interactive on iOS");

    // --- 显示 rows that are platform-inapplicable on Mac: shown but disabled with a reason ---
    // Screen size / offset / orientation are an iPhone-small-screen concern; the Mac is a windowed app.
    CHECK(panel_row_interactive(PANEL_PLAT_MAC, PANEL_CAT_DISPLAY, PANEL_ROW_SCREEN_SIZE) == 0, "screen size disabled on Mac");
    CHECK(panel_row_reason(PANEL_PLAT_MAC, PANEL_CAT_DISPLAY, PANEL_ROW_SCREEN_SIZE) != NULL, "screen size has a reason on Mac");
    CHECK(panel_row_interactive(PANEL_PLAT_IOS, PANEL_CAT_DISPLAY, PANEL_ROW_SCREEN_SIZE) == 1, "screen size interactive on iOS");
    CHECK(panel_row_reason(PANEL_PLAT_IOS, PANEL_CAT_DISPLAY, PANEL_ROW_SCREEN_SIZE) == NULL, "screen size no reason on iOS");

    // The frame-rate counter overlay is set at launch (DM_METAL_HUD) from the launcher, not re-read at run time: shown on Mac
    // but not interactive, with a pointer to the launcher. Interactive on iOS.
    CHECK(panel_row_interactive(PANEL_PLAT_MAC, PANEL_CAT_DISPLAY, PANEL_ROW_FPS_COUNTER) == 0, "fps counter disabled on Mac");
    CHECK(panel_row_reason(PANEL_PLAT_MAC, PANEL_CAT_DISPLAY, PANEL_ROW_FPS_COUNTER) != NULL, "fps counter reason on Mac");
    CHECK(panel_row_interactive(PANEL_PLAT_IOS, PANEL_CAT_DISPLAY, PANEL_ROW_FPS_COUNTER) == 1, "fps counter interactive on iOS");

    // 画面填充 (Fit/Fill) is a launch-time DM_PICTURE_FIT the launcher sets, not re-read at run time: shown on Mac but not
    // interactive, with a pointer to the launcher. Interactive on iOS (the panel writes it live).
    CHECK(panel_row_interactive(PANEL_PLAT_MAC, PANEL_CAT_DISPLAY, PANEL_ROW_PICTURE_FILL) == 0, "picture fill disabled on Mac");
    CHECK(panel_row_reason(PANEL_PLAT_MAC, PANEL_CAT_DISPLAY, PANEL_ROW_PICTURE_FILL) != NULL, "picture fill reason on Mac");
    CHECK(panel_row_interactive(PANEL_PLAT_IOS, PANEL_CAT_DISPLAY, PANEL_ROW_PICTURE_FILL) == 1, "picture fill interactive on iOS");
    CHECK(panel_row_reason(PANEL_PLAT_IOS, PANEL_CAT_DISPLAY, PANEL_ROW_PICTURE_FILL) == NULL, "picture fill no reason on iOS");

    // --- 操控 rows: the pad layout is set at launch from the launcher, so shown-but-not-live on Mac; touch/haptics are iPhone-only ---
    CHECK(panel_row_interactive(PANEL_PLAT_MAC, PANEL_CAT_CONTROL, PANEL_ROW_PAD_LAYOUT) == 0, "pad layout disabled on Mac");
    CHECK(panel_row_reason(PANEL_PLAT_MAC, PANEL_CAT_CONTROL, PANEL_ROW_PAD_LAYOUT) != NULL, "pad layout reason on Mac");
    CHECK(panel_row_interactive(PANEL_PLAT_IOS, PANEL_CAT_CONTROL, PANEL_ROW_PAD_LAYOUT) == 1, "pad layout interactive on iOS");
    CHECK(panel_row_interactive(PANEL_PLAT_MAC, PANEL_CAT_CONTROL, PANEL_ROW_TOUCH_INPUT) == 0, "touch input disabled on Mac");
    CHECK(panel_row_reason(PANEL_PLAT_MAC, PANEL_CAT_CONTROL, PANEL_ROW_TOUCH_INPUT) != NULL, "touch input reason on Mac");
    CHECK(panel_row_interactive(PANEL_PLAT_MAC, PANEL_CAT_CONTROL, PANEL_ROW_HAPTICS) == 0, "haptics disabled on Mac");
    CHECK(panel_row_reason(PANEL_PLAT_MAC, PANEL_CAT_CONTROL, PANEL_ROW_HAPTICS) != NULL, "haptics reason on Mac");
    CHECK(panel_row_interactive(PANEL_PLAT_IOS, PANEL_CAT_CONTROL, PANEL_ROW_TOUCH_INPUT) == 1, "touch input interactive on iOS");
    CHECK(panel_row_interactive(PANEL_PLAT_IOS, PANEL_CAT_CONTROL, PANEL_ROW_HAPTICS) == 1, "haptics interactive on iOS");

    // --- 贡献 (prewarm upload) belongs to the launcher/packer on Mac, so it is disabled there with a pointer ---
    CHECK(panel_row_interactive(PANEL_PLAT_MAC, PANEL_CAT_CONTRIBUTE, PANEL_ROW_PREWARM) == 0, "prewarm disabled on Mac");
    CHECK(panel_row_reason(PANEL_PLAT_MAC, PANEL_CAT_CONTRIBUTE, PANEL_ROW_PREWARM) != NULL, "prewarm reason on Mac");
    CHECK(panel_row_interactive(PANEL_PLAT_IOS, PANEL_CAT_CONTRIBUTE, PANEL_ROW_PREWARM) == 1, "prewarm interactive on iOS");

    // --- An unknown row is disabled with no reason (fail safe: never silently interactive) ---
    CHECK(panel_row_interactive(PANEL_PLAT_MAC, PANEL_CAT_DISPLAY, 999) == 0, "unknown row disabled on Mac");

    // --- Row names (the settings page's leaf labels), and "" for an unknown row ---
    CHECK(strcmp(panel_row_name(PANEL_ROW_SCREEN_SIZE), "画面大小") == 0, "row name screen size");
    CHECK(strcmp(panel_row_name(PANEL_ROW_PAD_LAYOUT), "手柄布局") == 0, "row name pad layout");
    CHECK(strcmp(panel_row_name(PANEL_ROW_PREWARM), "预热贡献") == 0, "row name prewarm");
    CHECK(strcmp(panel_row_name(PANEL_ROW_PICTURE_FILL), "画面填充") == 0, "row name picture fill");
    CHECK(strcmp(panel_row_name(999), "") == 0, "unknown row name empty");

    printf("cheats panel model: %d checks, %d failed\n", checks, fails);
    return fails != 0;
}
