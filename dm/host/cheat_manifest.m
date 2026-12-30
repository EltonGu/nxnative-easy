#import <Foundation/Foundation.h>
#import <CommonCrypto/CommonDigest.h>
#include "dm.h"
#include <sys/stat.h>

// The host borrows these rows until clear_program detaches them on the next bind.
static bool valid, bundled;
static dm_cheat_feature_t *rows;
static int count;
static NSMutableArray<NSData *> *storage;
static NSMutableDictionary<NSString *, NSData *> *snapshots;
static NSString *root;
static const char *title, *build, *txt, *meta;

static void reset(void) {
    valid = false;
    for (int i = 0; i < count; i++) {
        free((void *)rows[i].bindings);
        free((void *)rows[i].records);
        free((void *)rows[i].choices);
    }
    free(rows);
    rows = NULL;
    count = 0;
    title = build = txt = meta = NULL;
    storage = nil;
    snapshots = nil;
    root = nil;
}

// UTF8String may be autoreleased independently of its NSString. Own every
// NUL-terminated byte buffer, including the exact verified TXT and metadata.
static const char *keep(NSData *data) {
    if (!data || memchr(data.bytes, 0, data.length)) return NULL;
    NSMutableData *buffer = [data mutableCopy];
    if (!buffer) return NULL;
    [buffer appendBytes:"" length:1];
    [storage addObject:buffer];
    return buffer.bytes;
}

static const char *string(NSString *s) { return keep([s dataUsingEncoding:NSUTF8StringEncoding]); }
static bool text(id s) {
    return [s isKindOfClass:NSString.class] && [s length] &&
           [s rangeOfCharacterFromSet:NSCharacterSet.controlCharacterSet].location == NSNotFound;
}
static bool labelText(id s) {
    return text(s) && [[s dataUsingEncoding:NSUTF8StringEncoding] length] <= 96;
}
static bool matches(id s, NSString *pattern) {
    return text(s) && [s rangeOfString:pattern options:NSRegularExpressionSearch].location != NSNotFound;
}
static bool hashString(id s) { return matches(s, @"^[0-9a-f]{64}$"); }
static bool number(id n, uint64_t max) {
    return [n isKindOfClass:NSNumber.class] && CFGetTypeID((__bridge CFTypeRef)n) != CFBooleanGetTypeID() &&
           !CFNumberIsFloatType((__bridge CFNumberRef)n) && [n longLongValue] >= 0 && [n unsignedLongLongValue] <= max;
}
static bool list(id a) { return [a isKindOfClass:NSArray.class] && [a count] && [a count] <= 256; }
static bool dict(id d) { return [d isKindOfClass:NSDictionary.class]; }
static bool verified(NSData *data, NSString *digest) {
    if (!data || data.length > UINT32_MAX || !hashString(digest)) return false;
    unsigned char h[CC_SHA256_DIGEST_LENGTH];
    CC_SHA256(data.bytes, (CC_LONG)data.length, h);
    char hex[65];
    for (int i = 0; i < 32; i++) snprintf(hex + 2*i, 3, "%02x", h[i]);
    return [digest isEqualToString:@(hex)];
}

// All relative names are generated locally or checked against the exact BID.
static NSData *readResource(NSString *relative) {
    if (!text(relative) || [relative isAbsolutePath]) return nil;
    NSString *path = root;
    struct stat st;
    NSArray *parts = relative.pathComponents;
    if (!parts.count) return nil;
    for (NSString *part in parts) {
        if ([part isEqual:@"."] || [part isEqual:@".."] || [part containsString:@"/"] || [part containsString:@"\\"]) return nil;
        path = [path stringByAppendingPathComponent:part];
        if (lstat(path.fileSystemRepresentation, &st) || S_ISLNK(st.st_mode)) return nil;
    }
    if (!S_ISREG(st.st_mode)) return nil;
    return [NSData dataWithContentsOfFile:path];
}

static const char *snapshot(NSString *relative, NSString *digest) {
    NSData *data = readResource(relative);
    if (!verified(data, digest)) return NULL;
    snapshots[relative] = data;
    return keep(data);
}

static bool binding(id b) {
    return dict(b) && matches(b[@"module"], @"^[a-zA-Z0-9_-]+$") && matches(b[@"build_id"], @"^[a-fA-F0-9]{32}$");
}

static bool parseBindings(dm_cheat_feature_t *row, NSArray *bindings, NSDictionary *modules) {
    if (!list(bindings)) return false;
    dm_cheat_binding_t *out = calloc(bindings.count, sizeof(*out));
    if (!out) return false;
    row->bindings = out;
    row->nbindings = (int)bindings.count;
    NSMutableSet *seen = [NSMutableSet set];
    for (id b in bindings) {
        if (!binding(b) || ![modules[b[@"module"]] isEqual:b[@"build_id"]] || [seen containsObject:b[@"module"]]) return false;
        [seen addObject:b[@"module"]];
        out->module = string(b[@"module"]);
        out->build_id = string(b[@"build_id"]);
        out->key = "";
        if (!out->module || !out->build_id) return false;
        out++;
    }
    return true;
}

static bool parseSwitch(dm_cheat_feature_t *row, NSDictionary *p, NSString *dm) {
    id key = p[@"key"], selector = p[@"selector"], records = p[@"records"];
    NSArray *choices = p[@"choices"];
    bool v2 = [choices isKindOfClass:NSArray.class] || p[@"default_choice"] != nil;
    if (row->nbindings != 1 || !text(key) || !number(selector, INT64_MAX) ||
        ![records isKindOfClass:NSArray.class] || [(NSArray *)records count] != 1 ||
        !text([(NSArray *)records objectAtIndex:0])) return false;
    if (v2) {
        row->v2 = 1;
        if (![choices isKindOfClass:NSArray.class] || choices.count < 1 || choices.count > 255 ||
            !number(p[@"default_choice"], 255)) return false;
        dm_cheat_choice_t *out = calloc(choices.count, sizeof(*out)); if (!out) return false;
        NSMutableSet *choiceIDs = [NSMutableSet set];
        row->choices = out; row->nchoices = (int)choices.count; row->default_choice = [p[@"default_choice"] intValue];
        NSString *meta = [NSString stringWithFormat:@"%@\t%@\t%d\n", key, [NSString stringWithUTF8String:row->label], row->default_choice];
        for (NSUInteger i = 0; i < choices.count; i++) {
            NSDictionary *c = choices[i]; if (![c isKindOfClass:NSDictionary.class] || !number(c[@"value"],255) || [c[@"value"] intValue] != (int)i+1 || !matches(c[@"id"], @"^[a-z0-9_-]{1,32}$") || [choiceIDs containsObject:c[@"id"]] || !labelText(c[@"label"])) return false; [choiceIDs addObject:c[@"id"]];
            out[i].value = [c[@"value"] intValue]; out[i].id = string(c[@"id"]); out[i].label = string(c[@"label"]); if (!out[i].id || !out[i].label) return false;
            meta = [meta stringByAppendingFormat:@"%d\t%@\t%@\n", out[i].value, c[@"id"], c[@"label"]];
        }
        if (row->default_choice < 1 || row->default_choice > row->nchoices) return false;
        id steps = p[@"steps"];
        if (steps) {
            if (![steps isKindOfClass:NSDictionary.class] || [(NSDictionary *)steps count] != 4 ||
                !steps[@"lo"] || !steps[@"hi"] || !steps[@"up"] || !steps[@"down"] ||
                !number(steps[@"lo"], UINT_MAX) || !number(steps[@"hi"], UINT_MAX) ||
                !number(steps[@"up"], UINT32_MAX) || !number(steps[@"down"], UINT32_MAX) ||
                [steps[@"up"] unsignedIntValue] == 0 || [steps[@"down"] unsignedIntValue] == 0 ||
                [steps[@"up"] unsignedIntValue] == [steps[@"down"] unsignedIntValue] ||
                [steps[@"lo"] unsignedIntValue] < 1 || [steps[@"lo"] unsignedIntValue] >= [steps[@"hi"] unsignedIntValue] ||
                [steps[@"hi"] unsignedIntValue] > row->nchoices) return false;
            for (NSString *key in steps) if (![key isEqual:@"lo"] && ![key isEqual:@"hi"] && ![key isEqual:@"up"] && ![key isEqual:@"down"]) return false;
            row->step_lo = [steps[@"lo"] unsignedIntValue]; row->step_hi = [steps[@"hi"] unsignedIntValue];
            row->step_up = [steps[@"up"] unsignedIntValue]; row->step_down = [steps[@"down"] unsignedIntValue];
        }
        unsigned char h[32]; CC_SHA256([meta dataUsingEncoding:NSUTF8StringEncoding].bytes, (CC_LONG)[meta dataUsingEncoding:NSUTF8StringEncoding].length, h); char hex[65]; for (int i=0;i<32;i++) snprintf(hex+2*i,3,"%02x",h[i]); row->metadata_sha256 = string(@(hex));
    }
    dm_cheat_binding_t *b = (dm_cheat_binding_t *)row->bindings;
    NSString *record = [NSString stringWithFormat:@"switch:%s:%@", b->build_id, p[@"key"]];
    // Manifest resources are rooted at the app bundle (for example `dm/main.fixups.tsv`);
    // `dm` is the selected program directory used only when reading that resource.
    NSString *file = [NSString stringWithFormat:@"%@/%s.fixups.tsv", dm, b->module];
    if (![record isEqual:p[@"records"][0]] || ![file isEqual:p[@"resource"]]) return false;
    b->key = string(p[@"key"]);
    b->selector = [p[@"selector"] unsignedLongLongValue];
    if (!b->key) return false;
    // The loader checks the actual descriptor when the module becomes available.
    NSString *line = v2 ? [NSString stringWithFormat:@"# CHEAT_SWITCH_V2\t0x%llx\t%@\t%@\t%@\t%@\t%@\n",
                      (unsigned long long)b->selector, [NSString stringWithUTF8String:title], [NSString stringWithUTF8String:build], [NSString stringWithUTF8String:b->build_id], [NSString stringWithUTF8String:b->key], [NSString stringWithUTF8String:row->metadata_sha256]] :
        [NSString stringWithFormat:@"# CHEAT_SWITCH\t0x%llx\t%s\t%s\t%s\t%s\t%@\n",
                      (unsigned long long)b->selector, title, build, b->build_id, b->key, [NSString stringWithUTF8String:row->label]];
    return verified([line dataUsingEncoding:NSUTF8StringEncoding], p[@"sha256"]);
}

static bool parseRecords(dm_cheat_feature_t *row, NSDictionary *f, NSMutableIndexSet *ordinals) {
    NSDictionary *p = f[@"payload"];
    NSArray *records = p[@"records"];
    if (strcmp(row->bindings[0].module, "main") || !number(f[@"ordinal"], INT_MAX) ||
        !number(f[@"name_ordinal"], INT_MAX) || p[@"selector"] || p[@"key"]) return false;
    row->primary = [f[@"ordinal"] intValue];
    int *out = calloc(records.count, sizeof(*out));
    if (!out) return false;
    row->records = out;
    bool found = false;
    for (id record in records) {
        if (!matches(record, @"^txt:(0|[1-9][0-9]{0,9})$")) return false;
        long long n = [[record substringFromIndex:4] longLongValue];
        if (n > INT_MAX || (row->nrecords && n <= out[row->nrecords-1])) return false;
        out[row->nrecords++] = (int)n;
        if (n == row->primary) found = true;
        [ordinals addIndex:(NSUInteger)n];
    }
    return found && ordinals.count <= 256;
}

static bool parseCatalog(NSDictionary *obj, NSString *tag, NSString *dm) {
    if (!dict(obj) || !number(obj[@"version"], 1) || ![obj[@"version"] isEqual:@1] ||
        ![(bundled ? @"ios" : @"mac") isEqual:obj[@"platform"]] || ![tag isEqual:obj[@"embed_tag"] ?: @""] ||
        !matches(obj[@"title_id"], @"^[a-fA-F0-9]{16}$") || !matches(obj[@"main_build_id"], @"^[a-fA-F0-9]{32}$") ||
        !list(obj[@"modules"]) || !dict(obj[@"files"]) || ![obj[@"features"] isKindOfClass:NSArray.class]) return false;
    title = string(obj[@"title_id"]);
    build = string(obj[@"main_build_id"]);
    if (!title || !build) return false;
    NSMutableDictionary *modules = [NSMutableDictionary dictionary];
    for (id b in obj[@"modules"]) {
        if (!binding(b) || modules[b[@"module"]]) return false;
        modules[b[@"module"]] = b[@"build_id"];
    }
    if (![modules[@"main"] isEqual:obj[@"main_build_id"]]) return false;
    NSArray *features = obj[@"features"];
    if (features.count > 256) return false;
    if (features.count && !(rows = calloc(features.count, sizeof(*rows)))) return false;
    NSMutableSet *ids = [NSMutableSet set], *primaries = [NSMutableSet set];
    NSMutableIndexSet *ordinals = [NSMutableIndexSet indexSet];
    NSDictionary *dataPayload = nil;
    for (id f in features) {
        if (!dict(f) || !matches(f[@"id"], @"^[a-zA-Z0-9_.-]+$") || [ids containsObject:f[@"id"]] || !text(f[@"label"]) ||
            ![f[@"category"] isKindOfClass:NSString.class] || !hashString(f[@"source_sha256"]) ||
            !dict(f[@"payload"]) || !text(f[@"backend"])) return false;
        [ids addObject:f[@"id"]];
        NSDictionary *p = f[@"payload"];
        if (!text(p[@"resource"]) || !hashString(p[@"sha256"]) || !list(p[@"records"])) return false;
        dm_cheat_feature_t *row = &rows[count++];
        row->id = string(f[@"id"]);
        row->label = string(f[@"label"]);
        row->category = string(f[@"category"]);
        row->sha256 = string(p[@"sha256"]);
        if (!row->id || !row->label || !row->category || !row->sha256 || !parseBindings(row, f[@"bindings"], modules)) return false;
        if ([f[@"backend"] isEqual:@"precompiled_switch"]) {
            if (!parseSwitch(row, p, dm)) return false;
        } else if ([f[@"backend"] isEqual:@"data_vm"]) {
            if (!parseRecords(row, f, ordinals) || [primaries containsObject:f[@"ordinal"]]) return false;
            [primaries addObject:f[@"ordinal"]];
            if (dataPayload) {
                for (NSString *key in @[@"resource", @"sha256", @"meta_sha256"])
                    if (![dataPayload[key] isEqual:p[key]]) return false;
            }
            dataPayload = p;
        } else return false;
    }
    // Filtered records keep source order but may have gaps or shared setup.
    for (int i = 0; i < count; i++) {
        dm_cheat_feature_t *row = &rows[i];
        if (!row->nrecords) continue;
        row->primary = (int)[ordinals countOfIndexesInRange:NSMakeRange(0, row->primary)];
        int *records = (int *)row->records;
        for (int j = 0; j < row->nrecords; j++)
            records[j] = (int)[ordinals countOfIndexesInRange:NSMakeRange(0, records[j])];
    }
    NSDictionary *files = obj[@"files"];
    if (!dataPayload) return !files.count;
    NSString *r = dataPayload[@"resource"], *mh = dataPayload[@"meta_sha256"];
    NSString *expected = [NSString stringWithFormat:@"cheats/%.16s.txt", build];
    if ([r caseInsensitiveCompare:expected] != NSOrderedSame || ![files[r] isEqual:dataPayload[@"sha256"]]) return false;
    txt = snapshot([tag stringByAppendingPathComponent:r], files[r]);
    if (!txt) return false;
    if ((id)mh == NSNull.null) return files.count == 1;
    NSString *mr = [r.stringByDeletingPathExtension stringByAppendingPathExtension:@"meta.tsv"];
    if (files.count != 2 || !hashString(mh) || ![files[mr] isEqual:mh]) return false;
    meta = snapshot([tag stringByAppendingPathComponent:mr], mh);
    return meta != NULL;
}

bool dm_cheats_bind_program(const char *resource_root, bool bundled_only) {
    dm_cheats_clear_program();
    reset();
    bundled = bundled_only;
    if (!resource_root || !*resource_root) return false;
    @autoreleasepool {
        NSString *dir = [NSString stringWithUTF8String:resource_root];
        if (!dir || [dir.pathComponents containsObject:@".."]) return false;
        NSString *tag = matches(dir.lastPathComponent, @"^p[0-9]+$") ? dir.lastPathComponent : @"";
        if (tag.length) dir = dir.stringByDeletingLastPathComponent;
        // Mac passes its module directory; iOS passes its program resource directory.
        if (!bundled && [dir.lastPathComponent isEqual:@"dm"]) dir = dir.stringByDeletingLastPathComponent;
        root = dir.stringByStandardizingPath;
        NSString *dm = [@"dm" stringByAppendingPathComponent:tag];
        NSString *path = [dm stringByAppendingPathComponent:@"cheat_features.json"];
        NSData *data = readResource(path);
        if (!data) return false;
        storage = [NSMutableArray array];
        snapshots = [NSMutableDictionary dictionary];
        snapshots[path] = data;
        id obj = [NSJSONSerialization JSONObjectWithData:data options:0 error:nil];
        if (!parseCatalog(obj, tag, dm)) { reset(); return false; }
        valid = true;
        // iOS bootstrap can precede module loading. Require the full identity
        // on refresh before the host publishes any rows.
        return !*dm_main_build() || dm_cheats_manifest_refresh();
    }
}

bool dm_cheats_manifest_refresh(void) {
    if (!valid) return false;
    @autoreleasepool {
        char tid[17];
        snprintf(tid, sizeof tid, "%016llX", (unsigned long long)DM_GAME_PROGRAM_ID);
        if (strcasecmp(title, tid) || strcasecmp(build, dm_main_build())) valid = false;
        for (NSString *path in snapshots)
            if (![snapshots[path] isEqualToData:readResource(path)]) valid = false;
        return valid;
    }
}

bool dm_cheats_manifest_bound(void) { return valid; }
bool dm_cheats_bundled_only(void) { return bundled; }
int dm_cheats_manifest_count(void) { return valid ? count : 0; }
const dm_cheat_feature_t *dm_cheats_manifest_row(int i) { return valid && i >= 0 && i < count ? &rows[i] : NULL; }
const char *dm_cheats_manifest_text(bool metadata) { return valid ? (metadata ? meta : txt) : NULL; }
const char *dm_cheats_manifest_title(void) { return valid ? title : ""; }
const char *dm_cheats_manifest_main_build(void) { return valid ? build : ""; }
