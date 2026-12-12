// The Cheats/settings panel's model (front_mac.m builds its views from this): the four categories the panel shows on both
// iOS and Mac — 显示 / 操控 / 贡献 / 金手指 — and the per-platform rule for which rows are interactive.
//
// 方案 B: the panel looks the same on both platforms, but a row is only interactive where the platform can honour it.
// On Mac the rows that are an iPhone-small-screen concern (screen size / position / orientation), that need touch or
// haptics hardware, or that belong to the launcher's own Settings (the prewarm contribution), are shown but disabled with
// a reason pointing at where they are changed. The Cheats category, and the rows the Mac already implements (the pad
// layout, the frame-rate counter overlay), stay interactive. Nothing here changes how a setting is applied: the views
// still call the existing logic (dm_cheat* for the Cheats rows, the launcher's saved choices for the others).
#pragma once
#include <stddef.h>   // NULL

typedef enum { PANEL_PLAT_IOS = 0, PANEL_PLAT_MAC = 1 } PanelPlatform;

typedef enum {
    PANEL_CAT_DISPLAY = 0,    // 显示
    PANEL_CAT_CONTROL = 1,    // 操控
    PANEL_CAT_CONTRIBUTE = 2, // 贡献
    PANEL_CAT_CHEATS = 3,     // 金手指
} PanelCategory;

// Row ids, unique across categories (the value the views key a control by).
typedef enum {
    PANEL_ROW_SCREEN_SIZE = 1,  // 显示: screen size / scale
    PANEL_ROW_POSITION = 2,     // 显示: horizontal / vertical position
    PANEL_ROW_ORIENTATION = 3,  // 显示: screen orientation
    PANEL_ROW_FPS_COUNTER = 4,  // 显示: frame-rate counter overlay
    PANEL_ROW_PAD_LAYOUT = 5,   // 操控: pad layout
    PANEL_ROW_TOUCH_INPUT = 6,  // 操控: touch input
    PANEL_ROW_HAPTICS = 7,      // 操控: touch feedback / rumble
    PANEL_ROW_PREWARM = 8,      // 贡献: automatic prewarm contribution
    PANEL_ROW_RESOLUTION = 9,   // 金手指: a plain cheat row (representative; the views enumerate dm_cheat* rows)
    PANEL_ROW_PICTURE_FILL = 10, // 显示: Fit (keep 16:9 with black bars) or Fill (cover the screen, cropping the edges)
} PanelRow;

static inline int panel_category_count(void) { return 4; }

static inline const char *panel_category_name(int cat) {
    switch (cat) {
        case PANEL_CAT_DISPLAY: return "显示";
        case PANEL_CAT_CONTROL: return "操控";
        case PANEL_CAT_CONTRIBUTE: return "贡献";
        case PANEL_CAT_CHEATS: return "金手指";
        default: return "";
    }
}

// A settings row's player-facing name (the leaf label of its row); "" for an unknown row
static inline const char *panel_row_name(int row) {
    switch (row) {
        case PANEL_ROW_SCREEN_SIZE: return "画面大小";
        case PANEL_ROW_POSITION: return "画面位置";
        case PANEL_ROW_ORIENTATION: return "屏幕方向";
        case PANEL_ROW_FPS_COUNTER: return "帧率计数器";
        case PANEL_ROW_PAD_LAYOUT: return "手柄布局";
        case PANEL_ROW_TOUCH_INPUT: return "触控输入";
        case PANEL_ROW_HAPTICS: return "触控反馈 / 震动";
        case PANEL_ROW_PREWARM: return "预热贡献";
        case PANEL_ROW_RESOLUTION: return "分辨率";
        case PANEL_ROW_PICTURE_FILL: return "画面填充";
        default: return "";
    }
}

// Whether a row can be changed on this platform. Fail safe: an unknown row is never interactive.
static inline int panel_row_interactive(PanelPlatform plat, int cat, int row) {
    if (cat == PANEL_CAT_CHEATS) return 1;   // the Cheats rows are implemented on both platforms
    if (plat == PANEL_PLAT_IOS) return 1;    // iOS can honour every settings row
    // Mac: every settings row is set at launch (DM_* env: DM_METAL_HUD, DM_SCREEN_*, DM_KEYMAP/DM_PAD_MAP, prewarm) from the
    // launcher, and none is re-read while the game runs, so the panel shows them and points back instead of offering a control
    // that could not take effect without new plumbing. Only the Cheats category (a runtime C API) is interactive here.
    return 0;
}

// Why a row is disabled on this platform, or NULL when it is interactive. The text points at where the setting is changed.
static inline const char *panel_row_reason(PanelPlatform plat, int cat, int row) {
    if (panel_row_interactive(plat, cat, row)) return NULL;
    if (plat == PANEL_PLAT_MAC) {
        switch (row) {
            case PANEL_ROW_SCREEN_SIZE:
            case PANEL_ROW_POSITION:
            case PANEL_ROW_ORIENTATION:
                return "Mac 为窗口应用，画面自适应窗口；此项仅在 iPhone 生效";
            case PANEL_ROW_FPS_COUNTER:
                return "帧率计数器在启动器设置中开启（DM_METAL_HUD），请在启动器设置中修改";
            case PANEL_ROW_PAD_LAYOUT:
                return "手柄布局在启动器设置中修改，重启游戏生效";
            case PANEL_ROW_TOUCH_INPUT:
                return "Mac 无触屏，此项仅在 iPhone 生效";
            case PANEL_ROW_HAPTICS:
                return "Mac 无触感硬件，此项仅在 iPhone 生效";
            case PANEL_ROW_PREWARM:
                return "预热贡献在打包与启动器设置中管理，请在启动器设置中修改";
            case PANEL_ROW_PICTURE_FILL:
                return "画面填充（保持比例 / 铺满屏幕）在启动器设置中修改，重启游戏生效";
        }
    }
    return "此项在此平台不可用";
}
