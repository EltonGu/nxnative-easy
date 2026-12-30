// Standalone: clang -fobjc-arc -framework Foundation -I.. -I../gen/$GAME t_cheat_manifest.m ../cheat_manifest.m -o /tmp/t_manifest
#import <Foundation/Foundation.h>
#import <CommonCrypto/CommonDigest.h>
#include "dm.h"
#include <assert.h>

static module_t main_module = {.name="main", .build_id="1111111111111111aaaaaaaaaaaaaaaa"};
module_t *g_mod = &main_module;
int g_nmod = 1;
void dm_cheats_clear_program(void) {}
static int failures;
#define CHECK(expr) do { if (!(expr)) { fprintf(stderr, "%d failed: %s\n", __LINE__, #expr); failures++; } } while (0)

static NSString *hashData(NSData *d) {
    unsigned char h[32]; CC_SHA256(d.bytes, (CC_LONG)d.length, h);
    NSMutableString *s = [NSMutableString string];
    for (int i=0; i<32; i++) [s appendFormat:@"%02x", h[i]];
    return s;
}
static void put(NSString *path, NSData *data) {
    assert([[NSFileManager defaultManager] createDirectoryAtPath:path.stringByDeletingLastPathComponent
                                   withIntermediateDirectories:YES attributes:nil error:nil]);
    assert([data writeToFile:path atomically:YES]);
}
static void fixture(NSString *root, bool ios, NSString *tag, int value) {
    NSString *dm = [[root stringByAppendingPathComponent:@"dm"] stringByAppendingPathComponent:tag];
    NSString *base = [root stringByAppendingPathComponent:tag];
    NSString *entry = ios ? base : dm;
    NSString *manifest = [dm stringByAppendingPathComponent:@"cheat_features.json"];
    NSString *resource = @"cheats/1111111111111111.txt";
    NSString *txt = [base stringByAppendingPathComponent:resource];
    NSString *meta = [txt.stringByDeletingPathExtension stringByAppendingPathExtension:@"meta.tsv"];
    NSData *raw = [[NSString stringWithFormat:@"[Gold]\n04000000 00004090 %08X\n", value] dataUsingEncoding:NSUTF8StringEncoding];
    NSString *bid = @(dm_main_build());
    NSString *title = [NSString stringWithFormat:@"%016llX", (unsigned long long)DM_GAME_PROGRAM_ID];
    NSDictionary *binding = @{@"module":@"main", @"build_id":bid};
    NSDictionary *payload = @{@"resource":resource, @"records":@[@"txt:7"], @"sha256":hashData(raw), @"meta_sha256":NSNull.null};
    NSDictionary *feature = @{@"id":@"gold", @"label":@"Gold", @"category":@"", @"backend":@"data_vm", @"ordinal":@7,
                              @"name_ordinal":@0, @"bindings":@[binding], @"payload":payload, @"source_sha256":hashData(raw)};
    NSDictionary *catalog = @{@"platform":ios ? @"ios" : @"mac", @"title_id":title, @"main_build_id":bid, @"embed_tag":tag,
                              @"modules":@[binding], @"version":@1, @"files":@{resource:hashData(raw)}, @"features":@[feature]};
    NSData *original = [NSJSONSerialization dataWithJSONObject:catalog options:0 error:nil];
    put(manifest, original); put(txt, raw); put(meta, [@"unverified" dataUsingEncoding:NSUTF8StringEncoding]);
    @autoreleasepool { CHECK(dm_cheats_bind_program(entry.fileSystemRepresentation, ios)); }
    CHECK(dm_cheats_manifest_refresh());
    const dm_cheat_feature_t *row = dm_cheats_manifest_row(0);
    CHECK(row && !strcmp(row->id, "gold") && !strcmp(row->bindings[0].build_id, dm_main_build()) && row->primary == 0);
    CHECK(dm_cheats_manifest_text(false) && !memcmp(dm_cheats_manifest_text(false), raw.bytes, raw.length));
    CHECK(!dm_cheats_manifest_text(true));
    put(txt, [NSData data]); CHECK(!dm_cheats_manifest_refresh()); CHECK(!dm_cheats_manifest_count()); put(txt, raw);
    CHECK(dm_cheats_bind_program(entry.fileSystemRepresentation, ios));
    put(manifest, [NSData data]); CHECK(!dm_cheats_manifest_refresh());
    put(manifest, original);
    if (value != 1) return;
    for (NSArray *change in @[@[@"platform",@"mac"], @[@"version",@YES], @[@"main_build_id",@"1111111111111111aaaaaaaaaaaaaaab"],
                              @[@"feature.id",@"bad id"], @[@"title_id",@"bad"], @[@"embed_tag",@"p6"], @[@"modules",@[NSNull.null]],
                              @[@"features",@[feature,feature]], @[@"feature.ordinal",@6], @[@"feature.ordinal",@-1], @[@"feature.ordinal",@4294967296],
                              @[@"payload.records",@[@"txt:bogus"]], @[@"payload.records",@[@"txt:99999999999999999999"]],
                              @[@"feature.bindings",@[]], @[@"feature.bindings",@[NSNull.null]], @[@"feature.backend",@42],
                              @[@"payload.resource",@"../cheats/1111111111111111.txt"], @[@"payload.meta_sha256",@1],
                              @[@"payload.records",@[@"txt:7bad"]], @[@"payload.records",@[@"txt:07"]], @[@"payload.records",@[@7]],
                              @[@"payload.records",@[@"txt:7",@"txt:7"]], @[@"payload.records",@[@"txt:-1"]]]) {
        NSMutableDictionary *bad = [NSJSONSerialization JSONObjectWithData:original options:NSJSONReadingMutableContainers error:nil];
        NSArray *keys = [change[0] componentsSeparatedByString:@"."];
        NSMutableDictionary *target = keys.count == 1 ? bad : bad[@"features"][0];
        if ([keys.firstObject isEqual:@"payload"]) target = target[@"payload"];
        target[keys.lastObject] = change[1];
        put(manifest, [NSJSONSerialization dataWithJSONObject:bad options:0 error:nil]);
        @try { CHECK(!dm_cheats_bind_program(entry.fileSystemRepresentation, ios)); CHECK(!dm_cheats_manifest_count()); }
        @catch (NSException *e) { NSLog(@"%@ raised %@", change[0], e); failures++; }
    }    NSMutableDictionary *sw = [feature mutableCopy];
    sw[@"backend"] = @"precompiled_switch";
    [sw removeObjectForKey:@"ordinal"];
    [sw removeObjectForKey:@"name_ordinal"];
    NSString *fixups = tag.length ? [NSString stringWithFormat:@"dm/%@/main.fixups.tsv", tag] : @"dm/main.fixups.tsv";
    // V1 descriptor regression: localized labels must hash their UTF-8 bytes exactly.
    NSString *localizedLabel = @"红线遗传 6 项个体值";
    NSString *localizedLine = [NSString stringWithFormat:@"# CHEAT_SWITCH\t0x8000\t%@\t%@\t%@\thp\t%@\n", title, bid, bid, localizedLabel];
    NSMutableDictionary *localized = [sw mutableCopy];
    localized[@"label"] = localizedLabel;
    NSMutableDictionary *localizedPayload = [@{ @"resource":fixups, @"key":@"hp", @"selector":@32768,
        @"sha256":hashData([localizedLine dataUsingEncoding:NSUTF8StringEncoding]),
        @"records":@[[NSString stringWithFormat:@"switch:%@:hp", bid]] } mutableCopy];
    localized[@"payload"] = localizedPayload;
    NSMutableDictionary *localizedCatalog = [catalog mutableCopy]; localizedCatalog[@"files"] = @{}; localizedCatalog[@"features"] = @[localized];
    put(manifest, [NSJSONSerialization dataWithJSONObject:localizedCatalog options:0 error:nil]);
    CHECK(dm_cheats_bind_program(entry.fileSystemRepresentation, true));
    CHECK(dm_cheats_manifest_count() == 1 && !strcmp(dm_cheats_manifest_row(0)->label, localizedLabel.UTF8String));
    localizedPayload[@"sha256"] = @"0000000000000000000000000000000000000000000000000000000000000000";
    put(manifest, [NSJSONSerialization dataWithJSONObject:localizedCatalog options:0 error:nil]);
    CHECK(!dm_cheats_bind_program(entry.fileSystemRepresentation, true)); CHECK(!dm_cheats_manifest_count());
    NSString *line = [NSString stringWithFormat:@"# CHEAT_SWITCH\t0x8000\t%@\t%@\t%@\thp\tHP\n", title, bid, bid];
    sw[@"label"] = @"HP";
    NSDictionary *sp = @{ @"resource":fixups, @"key":@"hp", @"selector":@32768,
                         @"sha256":hashData([line dataUsingEncoding:NSUTF8StringEncoding]),
                         @"records":@[[NSString stringWithFormat:@"switch:%@:hp", bid]]};
    sw[@"payload"] = sp;
    NSMutableDictionary *sc = [catalog mutableCopy];
    sc[@"files"] = @{};
    sc[@"features"] = @[sw];
    NSData *good = [NSJSONSerialization dataWithJSONObject:sc options:0 error:nil];
    for (NSArray *change in @[@[@"bindings",@[]], @[@"bindings",@[@42]], @[@"selector",@YES],
                              @[@"selector",@-1], @[@"selector",@"32768"], @[@"key",@[]], @[@"records",@[NSNull.null]]]) {
        @autoreleasepool {
            put(manifest, good);
            g_nmod = 0;
            CHECK(dm_cheats_bind_program(entry.fileSystemRepresentation, true));
            g_nmod = 1;
            CHECK(dm_cheats_manifest_refresh());
            NSMutableDictionary *bad = [NSJSONSerialization JSONObjectWithData:good options:NSJSONReadingMutableContainers error:nil];
            NSMutableDictionary *f = bad[@"features"][0];
            NSMutableDictionary *target = [change[0] isEqual:@"bindings"] ? f : f[@"payload"];
            target[change[0]] = change[1];
            put(manifest, [NSJSONSerialization dataWithJSONObject:bad options:0 error:nil]);
            CHECK(!dm_cheats_bind_program(entry.fileSystemRepresentation, true));
            CHECK(!dm_cheats_manifest_row(0) && !dm_cheats_manifest_text(false));
        }
    }
    // V2 golden vector: exact metadata bytes and descriptor line from task-3-codec-report.md.
    NSMutableDictionary *v2 = [sw mutableCopy];
    v2[@"label"] = @"Nature — 性格";
    v2[@"payload"] = [@{@"resource":@"dm/main.fixups.tsv", @"key":@"nature", @"selector":@75333632,
        @"records":@[ [NSString stringWithFormat:@"switch:%@:nature", bid] ],
        @"default_choice":@2, @"choices":@[ @{ @"value":@1, @"id":@"hardy", @"label":@"Hardy" }, @{ @"value":@2, @"id":@"brave", @"label":@"勇敢" } ],
        @"steps":@{ @"lo":@1, @"hi":@2, @"up":@0x2010, @"down":@0x8010 } } mutableCopy];
    NSString *metadata = @"nature\tNature — 性格\t2\n1\thardy\tHardy\n2\tbrave\t勇敢\n";
    NSString *md5 = hashData([metadata dataUsingEncoding:NSUTF8StringEncoding]);
    CHECK([md5 isEqual:@"2d1da4f6821ff54563d742fce83460af046f58a314a23500c74e4d7573a89a9e"]);
    NSString *v2line = [NSString stringWithFormat:@"# CHEAT_SWITCH_V2\t0x47d8000\t%@\t%@\t%@\tnature\t%@\n", title, bid, bid, md5];
    v2[@"payload"][@"sha256"] = hashData([v2line dataUsingEncoding:NSUTF8StringEncoding]);
    NSMutableDictionary *v2cat = [catalog mutableCopy]; v2cat[@"files"] = @{}; v2cat[@"features"] = @[v2];
    NSData *v2good = [NSJSONSerialization dataWithJSONObject:v2cat options:0 error:nil];
    put(manifest, v2good); CHECK(dm_cheats_bind_program(entry.fileSystemRepresentation, true));
    const dm_cheat_feature_t *vr = dm_cheats_manifest_row(0);
    CHECK(vr && vr->v2 && vr->nchoices == 2 && vr->default_choice == 2);
    if (!vr) { put(manifest, original); return; }
    CHECK(!strcmp(vr->metadata_sha256, "2d1da4f6821ff54563d742fce83460af046f58a314a23500c74e4d7573a89a9e"));
    CHECK(vr->choices[0].value == 1 && !strcmp(vr->choices[0].id, "hardy"));
    CHECK(vr->choices[1].value == 2 && !strcmp(vr->choices[1].label, "勇敢"));
    CHECK(vr->step_lo == 1 && vr->step_hi == 2 && vr->step_up == 0x2010 && vr->step_down == 0x8010);
    for (NSDictionary *steps in @[@{@"lo":@0, @"hi":@2, @"up":@0x2010, @"down":@0x8010},
                                  @{@"lo":@1, @"hi":@1, @"up":@0x2010, @"down":@0x8010},
                                  @{@"lo":@1, @"hi":@3, @"up":@0x2010, @"down":@0x8010},
                                  @{@"lo":@1, @"hi":@2, @"up":@0, @"down":@0x8010},
                                  @{@"lo":@1, @"hi":@2, @"up":@0x2010, @"down":@0x2010},
                                  @{@"lo":@1, @"hi":@2, @"up":@0x2010, @"down":@0x100000000},
                                  @{@"lo":@1, @"hi":@2, @"up":@0x2010, @"down":@0x8010, @"extra":@1}]) {
        NSMutableDictionary *bad = [NSJSONSerialization JSONObjectWithData:v2good options:NSJSONReadingMutableContainers error:nil];
        bad[@"features"][0][@"payload"][@"steps"] = steps;
        put(manifest, [NSJSONSerialization dataWithJSONObject:bad options:0 error:nil]);
        CHECK(!dm_cheats_bind_program(entry.fileSystemRepresentation, true)); CHECK(!dm_cheats_manifest_count());
    }
    // Negative: altered choice label changes metadata and must invalidate the catalog.
    NSMutableDictionary *v2bad = [NSJSONSerialization JSONObjectWithData:v2good options:NSJSONReadingMutableContainers error:nil];
    v2bad[@"features"][0][@"payload"][@"choices"][1][@"label"] = @"Brave";
    put(manifest, [NSJSONSerialization dataWithJSONObject:v2bad options:0 error:nil]);
    CHECK(!dm_cheats_bind_program(entry.fileSystemRepresentation, true)); CHECK(!dm_cheats_manifest_count());
    // Negative: uppercase metadata hex is not canonical.
    v2bad = [NSJSONSerialization JSONObjectWithData:v2good options:NSJSONReadingMutableContainers error:nil];
    v2bad[@"features"][0][@"payload"][@"sha256"] = [v2bad[@"features"][0][@"payload"][@"sha256"] uppercaseString];
    put(manifest, [NSJSONSerialization dataWithJSONObject:v2bad options:0 error:nil]);
    CHECK(!dm_cheats_bind_program(entry.fileSystemRepresentation, true)); CHECK(!dm_cheats_manifest_count());
    put(manifest, original);
    CHECK(dm_cheats_bind_program(entry.fileSystemRepresentation, true));

}
int main(void) { @autoreleasepool {
    NSString *tmp = [NSTemporaryDirectory() stringByAppendingPathComponent:NSUUID.UUID.UUIDString];
    NSString *ios = [tmp stringByAppendingPathComponent:@"Game.app"];
    NSString *mac = [tmp stringByAppendingPathComponent:@"Contents/Resources"];
    fixture(ios, true, @"", 1); fixture(ios, true, @"p0", 2); fixture(ios, true, @"p6", 3);
    fixture(mac, false, @"", 4); fixture(mac, false, @"p6", 5);
    CHECK(!dm_cheats_bind_program(NULL, true));
    assert([[NSFileManager defaultManager] removeItemAtPath:tmp error:nil]);
    return failures != 0;
} }
