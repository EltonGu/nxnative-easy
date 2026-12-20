"""Exercise the production layout and Metal geometry on a Mac without a device."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

DM = Path(__file__).resolve().parents[2]


class PictureModes(unittest.TestCase):
    def test_saved_choices(self):
        rows = (DM / 'games/settings.tsv').read_text().splitlines()
        picture = next(r.split('\t') for r in rows if r.startswith('DM_PICTURE_FIT\t'))
        self.assertEqual(picture[3], 'fit')
        self.assertEqual(picture[2].split(','), ['fit=保持比例', 'stretch=拉伸全屏', 'fill=裁剪全屏'])

    @unittest.skipUnless(sys.platform == 'darwin', 'requires CoreGraphics')
    def test_layout_and_present(self):
        metal = (DM / 'gfx/nvn/nvn_mtl.m').read_text()
        geometry = metal[metal.index('static MTLViewport present_viewport('):metal.index('// The valid source rectangle of a present')]
        fx = metal[metal.index('static int fx_wanted('):metal.index('// A texture of the scaler\'s own')]
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'UIKit').mkdir()
            (root / 'UIKit/UIKit.h').write_text(UIKIT)
            for ios in (0, 1):
                with self.subTest(ios=ios):
                    source = PRELUDE + f'\n#define TARGET_OS_IPHONE {ios}\n' + geometry + fx + MAIN
                    build = subprocess.run(['clang', '-x', 'objective-c', '-I', tmp, '-I', DM / 'ios/Sources',
                                            '-I', DM / 'host', '-', '-framework', 'CoreGraphics', '-framework',
                                            'Foundation', '-o', root / 'check'], input=source, text=True, capture_output=True)
                    self.assertEqual(build.returncode, 0, build.stderr)
                    run = subprocess.run([root / 'check'], capture_output=True, text=True)
                    self.assertEqual(run.returncode, 0, run.stderr)


UIKIT = '''
#import <Foundation/Foundation.h>
#import <CoreGraphics/CoreGraphics.h>
@class UIView;
typedef NSUInteger UIInterfaceOrientationMask;
enum { UIInterfaceOrientationMaskLandscape=1, UIInterfaceOrientationMaskPortrait=2, UIInterfaceOrientationMaskPortraitUpsideDown=4 };
typedef struct { CGFloat top, left, bottom, right; } UIEdgeInsets;
#define UIEdgeInsetsMake(t,l,b,r) ((UIEdgeInsets){t,l,b,r})
#define UIEdgeInsetsInsetRect(b,i) (b) // fixtures have zero insets
'''
PRELUDE = '''
#import "DmLayout.h"
#include <stdatomic.h>
#define MLOG(...)
#undef TARGET_OS_IPHONE
typedef struct { double originX, originY, width, height, znear, zfar; } MTLViewport;
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "%s failed\\n", #x); return 1; } } while (0)
'''
MAIN = '''
int main(void) {
    NSUInteger r[] = {24, 12, 1200, 960}; // anamorphic region inside a larger backing texture
    const double sizes[][2] = {{1950,900}, {1200,900}, {1600,900}, {2400,1800}};
    setenv("DM_PICTURE_FIT", "stretch", 1);
    front_picture_fill_invalidate();
    for (int i = 0; i < 4; i++) {
        double w = sizes[i][0], h = sizes[i][1];
        CGRect b = CGRectMake(7,9,w,h);
        DmLayout base = dm_layout(b, (UIEdgeInsets){0}, NO, CGRectNull, DM_PICTURE_16_9);
        DmLayout l = dm_layout_picture(base,b,dm_picture_mode("stretch"),DM_PICTURE_16_9,YES,.8,1,-1);
        CHECK(CGRectEqualToRect(l.game,b) && CGRectEqualToRect(l.controls,b) && !l.customPicture);
        for (int x=0; x<=1; x++) for (int y=0; y<=1; y++) {
            CGPoint p = dm_game_touch_point(l.game, CGPointMake(7+x*w,9+y*h));
            CHECK(p.x == x*.999 && p.y == y*.999);
        }
#if TARGET_OS_IPHONE
        front_picture_stretch(l.stretched);
#endif
        MTLViewport v = present_fit(1920,1080,r,w,h);
        CHECK(!v.originX && !v.originY && v.width==w && v.height==h);
        CHECK(r[0]==24 && r[1]==12 && r[2]==1200 && r[3]==960);
        CHECK(fx_wanted(v,r[2],r[3]) == (i==3));
        float tx, ty;
        dm_mac_picture_touch(DM_PICTURE_STRETCH,DM_PICTURE_16_9,w,h,w/4,h/4,&tx,&ty);
        CHECK(tx==.25f && ty==.75f);
        dm_mac_picture_touch(DM_PICTURE_STRETCH,DM_PICTURE_16_9,w,h,w,0,&tx,&ty);
        CHECK(tx==.999f && ty==.999f);
    }
    CGRect square = CGRectMake(0,0,900,900);
    DmLayout initial = dm_layout(square,(UIEdgeInsets){0},NO,CGRectNull,DM_PICTURE_16_9);
    DmLayout cover = dm_layout_picture(initial,square,DM_PICTURE_FILL,DM_PICTURE_16_9,YES,.8,1,-1);
    CHECK(CGRectEqualToRect(cover.game,CGRectMake(-350,0,1600,900)) && !cover.stretched && !cover.customPicture);
    for (int i=0; i<2; i++) {
        DmLayout kept = dm_layout_picture(initial,square,i ? DM_PICTURE_STRETCH : DM_PICTURE_FIT,DM_PICTURE_16_9,YES,.8,1,-1);
        CHECK(CGRectEqualToRect(kept.game,initial.game) && !kept.stretched && !kept.customPicture);
    }
    CGRect b = CGRectMake(0,0,1950,900);
    DmLayout base = dm_layout(b,(UIEdgeInsets){0},NO,CGRectNull,DM_PICTURE_16_9);
    CHECK(dm_picture_mode(NULL)==DM_PICTURE_FIT && dm_picture_mode("unknown")==DM_PICTURE_FIT);
    DmLayout fill = dm_layout_picture(base,b,dm_picture_mode("fill"),DM_PICTURE_16_9,YES,.8,1,-1);
    CHECK(fill.game.origin.y < 0 && !fill.customPicture && !fill.stretched);
    DmLayout fit = dm_layout_picture(base,b,dm_picture_mode("fit"),DM_PICTURE_16_9,YES,.8,1,-1);
    CHECK(fit.customPicture && CGRectEqualToRect(fit.game,CGRectMake(670,0,1280,720)));
    for (int i=0; i<3; i++) {
        CGRect bounds = i==0 ? CGRectMake(0,0,900,1950) : b;
        DmLayout split = i==2 ? dm_layout_pad_only(b) : dm_layout(bounds,(UIEdgeInsets){0},YES,CGRectMake(0,400,1950,10),DM_PICTURE_16_9);
        DmLayout l = dm_layout_picture(split,bounds,dm_picture_mode("stretch"),DM_PICTURE_16_9,YES,.8,1,-1);
        CHECK(!l.stretched && CGRectEqualToRect(l.game,split.game) && CGRectEqualToRect(l.controls,split.controls));
    }
#if TARGET_OS_IPHONE
    front_picture_stretch(NO);
#else
    setenv("DM_PICTURE_FIT", "fit", 1); front_picture_fill_invalidate();
#endif
    MTLViewport v = present_fit(1920,1080,r,1950,900);
    CHECK(v.originX==175 && v.width==1600 && v.height==900);
    setenv("DM_PICTURE_FIT", "fill", 1); front_picture_fill_invalidate();
    v = present_fit(1920,1080,r,1200,900);
#if TARGET_OS_IPHONE
    CHECK(v.height==675 && r[2]==1200); // UIKit crops instead
#else
    CHECK(v.height==900 && r[0]==174 && r[2]==900);
#endif
    return 0;
}
'''
