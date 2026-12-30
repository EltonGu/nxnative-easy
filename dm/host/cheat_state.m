// Called only on the serial files queue. The JSON ledger owns identity; the two
// text files are an editable projection of its active, unambiguous keys.
#import <Foundation/Foundation.h>
#include <CommonCrypto/CommonDigest.h>
#include <sys/file.h>
#include <unistd.h>
#include "cheat_state.h"

static NSString *base;
static NSArray *identities;
static NSData *committed;
static struct stat stamps[2];
static NSArray *suffixes(void) { return @[@"enabled", @"values", @"identities.json"]; }
static NSString *path(NSString *suffix) { return [base stringByAppendingPathExtension:suffix]; }
static NSString *digest(NSData *data) {
    unsigned char bytes[32]; char hex[65];
    CC_SHA256(data.bytes, (CC_LONG)data.length, bytes);
    for (int i=0; i<32; i++) snprintf(hex+2*i, 3, "%02x", bytes[i]);
    return @(hex);
}
static NSData *encode(id obj) { return [NSJSONSerialization dataWithJSONObject:obj options:NSJSONWritingSortedKeys error:NULL]; }
static NSMutableDictionary *decode(NSData *data) {
    id obj = data.length ? [NSJSONSerialization JSONObjectWithData:data options:NSJSONReadingMutableContainers error:NULL] : nil;
    return [obj isKindOfClass:NSDictionary.class] ? obj : nil;
}
static bool valid(NSString *s, NSString *pattern) {
    return s.length && [s rangeOfString:pattern options:NSRegularExpressionSearch].length == s.length;
}
static bool canonical(NSString *key) {
    NSArray *parts = [key componentsSeparatedByString:@":"];
    if (parts.count != 4 || !valid(parts[0], @"[A-F0-9]{16}") || !valid(parts[1], @"[a-f0-9]{32}") ||
        !valid(parts[2], @"[a-zA-Z0-9_.-]+")) return false;
    NSString *prev = nil;
    for (NSString *item in [parts[3] componentsSeparatedByString:@","]) {
        NSArray *pair = [item componentsSeparatedByString:@"="];
        if (pair.count != 2 || !valid(pair[0], @"[a-zA-Z0-9_.-]+") || !valid(pair[1], @"[a-f0-9]{32}") ||
            ([pair[0] isEqual:@"main"] && ![pair[1] isEqual:parts[1]]) || (prev && [prev compare:pair[0]] != NSOrderedAscending)) return false;
        prev = pair[0];
    }
    return prev != nil;
}
bool dm_cheat_state_matches(const char *saved, const char *feature) {
    @autoreleasepool { return saved && feature && !strcmp(saved,feature) && canonical(@(saved)); }
}
static NSString *identity(NSString *active, dm_state_row *row, NSString *bid) {
    const dm_cheat_feature_t *f = row->feature;
    NSMutableDictionary *bindings = [NSMutableDictionary dictionary];
    if (f) {
        for (int j=0; j<f->nbindings; j++) {
            NSString *name = @(f->bindings[j].module);
            if (bindings[name]) return nil;
            bindings[name] = @(f->bindings[j].build_id);
        }
    } else bindings[@"main"] = bid;
    NSMutableArray *pairs = [NSMutableArray array];
    for (NSString *name in [bindings.allKeys sortedArrayUsingSelector:@selector(compare:)])
        [pairs addObject:[NSString stringWithFormat:@"%@=%@", name, bindings[name]]];
    NSString *fid = f ? @(f->id) : [@"import-" stringByAppendingString:@(row->imported)];
    NSString *key = [NSString stringWithFormat:@"%@:%@:%@", active, fid, [pairs componentsJoinedByString:@","]];
    return canonical(key) ? key : nil;
}

// Missing and empty have different stamps. Errors never look like an empty edit.
static NSData *readFile(NSString *suffix, struct stat *stamp) {
    int fd = open(path(suffix).fileSystemRepresentation, O_RDONLY|O_NOFOLLOW|O_NONBLOCK);
    if (fd < 0) { memset(stamp,0,sizeof *stamp); return errno == ENOENT ? NSData.data : nil; }
    NSData *data = nil;
    if (!fstat(fd,stamp) && S_ISREG(stamp->st_mode) && stamp->st_size <= (16<<20)) {
        NSFileHandle *file = [[NSFileHandle alloc] initWithFileDescriptor:fd closeOnDealloc:NO];
        data = [file readDataToEndOfFileAndReturnError:NULL];
        if (data.length != stamp->st_size) data = nil;
    }
    close(fd); return data;
}
static bool publish(NSString *suffix, NSData *data, struct stat *st) {
    if (!data || data.length > (16<<20)) return false;
    NSString *dst = path(suffix);
    char tmp[1500]; snprintf(tmp,sizeof tmp,"%s.XXXXXX",dst.fileSystemRepresentation);
    int fd = mkstemp(tmp); if (fd < 0) return false;
    FILE *file = fdopen(fd,"wb");
    bool ok = file && fwrite(data.bytes,1,data.length,file)==data.length && !fflush(file) && !fsync(fd) && !fstat(fd,st);
    if ((file ? fclose(file) : close(fd)) || !ok || rename(tmp,dst.fileSystemRepresentation)) { unlink(tmp); return false; }
    return true;
}
static bool locked(bool (^action)(void)) {
    if (!base) return false;
    int fd = open(path(@"identities.lock").fileSystemRepresentation,O_CREAT|O_RDWR|O_NOFOLLOW,0600);
    if (fd < 0) return false;
    bool ok = !flock(fd,LOCK_EX) && action();
    close(fd); return ok;
}
static NSArray *disk(struct stat *st) {
    NSMutableArray *result = [NSMutableArray array];
    for (NSString *suffix in suffixes()) {
        NSData *data = readFile(suffix,&st[result.count]); if (!data) return nil;
        [result addObject:data];
    }
    return result;
}
// Redo only a recognized interrupted write. Unknown versions or foreign edits
// leave the journal in quarantine, never interpreted as a GUI preference.
static bool finish(NSArray *before, NSArray *after, struct stat *st) {
    for (int i=0; i<3; i++) if (![before[i] isEqual:after[i]] && !publish(suffixes()[i],after[i],&st[i])) return false;
    return !unlink(path(@"identities.pending").fileSystemRepresentation);
}
static bool sane(NSDictionary *d);
static bool recover(void) {
    struct stat st[3]; NSData *pending = readFile(@"identities.pending",st);
    if (!pending || !st[0].st_ino) return pending != nil;
    NSDictionary *journal = decode(pending); NSArray *before = disk(st);
    if (!before || journal.count != 3) return false;
    NSMutableArray *after = [NSMutableArray array];
    for (NSString *suffix in suffixes()) {
        id entry = journal[suffix];
        if (![entry isKindOfClass:NSDictionary.class] || ![entry[@"data"] isKindOfClass:NSString.class]) return false;
        NSData *new = [[NSData alloc] initWithBase64EncodedString:entry[@"data"] options:0];
        NSData *old = before[after.count];
        if (!new || ![digest(new) isEqual:entry[@"new"]] || (![old isEqual:new] && ![digest(old) isEqual:entry[@"old"]])) return false;
        [after addObject:new];
    }
    NSDictionary *next = decode(after[2]);
    if (!sane(next) || ![digest(after[0]) isEqual:next[@"enabled"]] || ![digest(after[1]) isEqual:next[@"values"]]) return false;
    if (![before[2] isEqual:after[2]]) {
        NSDictionary *previous = decode(before[2]);
        if ((st[2].st_ino && !sane(previous)) || [next[@"generation"] longLongValue] != [previous[@"generation"] longLongValue]+1) return false;
    }
    return finish(before,after,st);
}
static bool commit(NSMutableDictionary *ledger, NSArray *before, struct stat *st, struct stat *seen) {
    NSMutableArray *out = [NSMutableArray arrayWithObjects:[NSMutableString string],[NSMutableString string],nil];
    for (NSString *key in [[ledger[@"mappings"] allKeys] sortedArrayUsingSelector:@selector(compare:)]) {
        NSString *ident = ledger[@"mappings"][key];
        if ([ledger[@"on"][ident] isEqual:@YES]) [out[0] appendFormat:@"%@\n",key];
        NSString *v = ledger[@"parameters"][ident];
        if ([v isKindOfClass:NSString.class]) [out[1] appendFormat:@"%@\t%@\n",key,v];
    }
    NSData *enabled = [out[0] dataUsingEncoding:NSUTF8StringEncoding], *values = [out[1] dataUsingEncoding:NSUTF8StringEncoding];
    ledger[@"enabled"] = digest(enabled); ledger[@"values"] = digest(values);
    ledger[@"generation"] = @([ledger[@"generation"] longLongValue]+1);
    NSData *json = encode(ledger); if (!json) return false;
    NSArray *after = @[enabled,values,json];
    NSMutableDictionary *journal = [NSMutableDictionary dictionary];
    for (int i=0; i<3; i++) journal[suffixes()[i]] = @{@"old":digest(before[i]),@"new":digest(after[i]),@"data":[after[i] base64EncodedStringWithOptions:0]};
    struct stat tmp;
    if (!publish(@"identities.pending",encode(journal),&tmp) || !finish(before,after,st)) return false;
    committed = json; memcpy(stamps,st,sizeof stamps); *seen = st[0]; return true;
}
static bool sane(NSDictionary *d) {
    if (![d[@"version"] isEqual:@1] || ![d[@"generation"] isKindOfClass:NSNumber.class] || [d[@"generation"] longLongValue] < 1 ||
        [d[@"generation"] longLongValue] == LLONG_MAX || ![d[@"active"] isKindOfClass:NSString.class]) return false;
    for (NSString *field in @[@"mappings",@"on",@"parameters",@"archive"]) if (![d[field] isKindOfClass:NSDictionary.class]) return false;
    if (!valid(d[@"active"],@"[A-F0-9]{16}:[a-f0-9]{32}")) return false;
    for (NSString *key in @[@"enabled",@"values"]) if (![d[key] isKindOfClass:NSString.class] || !valid(d[key],@"[a-f0-9]{64}")) return false;
    for (NSString *key in d[@"on"]) if (!canonical(key) || CFGetTypeID((__bridge CFTypeRef)d[@"on"][key]) != CFBooleanGetTypeID()) return false;
    for (NSString *key in d[@"parameters"]) {
        NSString *v = d[@"parameters"][key];
        if (!canonical(key) || ![v isKindOfClass:NSString.class] || [v rangeOfCharacterFromSet:NSCharacterSet.controlCharacterSet].location != NSNotFound) return false;
    }
    NSMutableSet *used = [NSMutableSet set];
    for (NSString *key in d[@"mappings"]) {
        NSString *ident = d[@"mappings"][key];
        if (![ident isKindOfClass:NSString.class] || !canonical(ident) || ![ident hasPrefix:[d[@"active"] stringByAppendingString:@":"]] || [used containsObject:ident]) return false;
        [used addObject:ident];
    }
    return true;
}
// Import edits through the *previous* active projection before switching owner.
static void absorb(NSMutableDictionary *d, NSArray *files) {
    NSDictionary *map = d[@"mappings"];
    for (int i=0; i<2; i++) {
        NSData *bytes = files[i]; NSString *hash = digest(bytes);
        if ([hash isEqual:d[suffixes()[i]]]) continue;
        NSMutableDictionary *field = d[i ? @"parameters" : @"on"];
        for (NSString *ident in map.allValues) [field removeObjectForKey:ident];
        NSString *text = [[NSString alloc] initWithData:bytes encoding:NSUTF8StringEncoding];
        bool unknown = !text;
        for (NSString *line in [text componentsSeparatedByCharactersInSet:NSCharacterSet.newlineCharacterSet]) {
            if (!line.length) continue;
            NSArray *parts = [line componentsSeparatedByString:@"\t"];
            NSString *ident = map[parts.firstObject];
            if (!ident || parts.count != i+1 || [line rangeOfString:@"\0"].location != NSNotFound) { unknown = true; continue; }
            field[ident] = i ? parts[1] : @YES;
        }
        if (unknown) d[@"archive"][[suffixes()[i] stringByAppendingString:hash]] = [bytes base64EncodedStringWithOptions:0];
    }
}
static void restore(NSDictionary *d, dm_state_rows *rows) {
    for (int i=0; i<rows->count; i++) {
        NSString *ident = identities[i]; dm_state_row *row = &rows->rows[i];
        row->on = [d[@"on"][ident] isEqual:@YES];
        NSString *v = d[@"parameters"][ident];
        if ([v isKindOfClass:NSString.class] && v.length && strlen(v.UTF8String)<sizeof row->value) strlcpy(row->value,v.UTF8String,sizeof row->value);
    }
}
bool dm_state_open(const char *prefix, const char *title, const char *main_id, dm_state_rows *rows, struct stat *seen) {
    @autoreleasepool {
        committed = nil; base = @(prefix);
        NSString *active = [NSString stringWithFormat:@"%s:%s",title,main_id];
        NSMutableArray *ids = [NSMutableArray array]; NSMutableDictionary *map = [NSMutableDictionary dictionary];
        NSMutableSet *ambiguous = [NSMutableSet set];
        for (int i=0; i<rows->count; i++) {
            dm_state_row *r = &rows->rows[i]; NSString *key = @(r->key), *ident = identity(active,r,@(main_id));
            if (!ident || [ids containsObject:ident] || !key.length || [key rangeOfCharacterFromSet:[NSCharacterSet characterSetWithCharactersInString:@"\t\r\n"]].location != NSNotFound) return false;
            if (map[key]) [ambiguous addObject:key];
            map[key] = ident; [ids addObject:ident];
        }
        for (NSString *key in ambiguous) [map removeObjectForKey:key];
        identities = ids;
        return locked(^bool{
            if (!recover()) return false;
            struct stat st[3]; NSArray *files = disk(st); if (!files) return false;
            NSMutableDictionary *d = decode(files[2]);
            if (st[2].st_ino && !sane(d)) return false;
            if (!d) d = [@{@"version":@1,@"on":[NSMutableDictionary dictionary],@"parameters":[NSMutableDictionary dictionary],@"archive":[NSMutableDictionary dictionary],@"mappings":@{}} mutableCopy];
            absorb(d,files); d[@"active"] = active; d[@"mappings"] = map;
            if (!commit(d,files,st,seen)) return false;
            restore(d,rows); return true;
        });
    }
}
static bool update(dm_state_rows *read, const dm_state_rows *write, bool values, struct stat *seen) {
    @autoreleasepool {
        return committed && locked(^bool{
            if (!recover()) return false;
            struct stat st[3]; NSArray *files = disk(st);
            if (!files || ![committed isEqual:files[2]]) return false;
            NSMutableDictionary *d = decode(committed);
            if (write) {
                for (int i=0; i<2; i++) if (stamps[i].st_ino != st[i].st_ino || ![digest(files[i]) isEqual:d[suffixes()[i]]]) return false;
                for (int i=0; i<write->count; i++) {
                    const dm_state_row *r = &write->rows[i]; NSString *ident = identities[i];
                    if (!values) d[@"on"][ident] = @(r->on);
                    else if (*r->value) d[@"parameters"][ident] = @(r->value);
                }
            } else absorb(d,files);
            if (!commit(d,files,st,seen)) return false;
            if (read) restore(d,read);
            return true;
        });
    }
}
struct stat dm_state_values_stamp(void) { return stamps[1]; }
bool dm_state_follow(dm_state_rows *rows, struct stat *seen) { return update(rows,NULL,false,seen); }
bool dm_state_save(const dm_state_rows *rows, bool values, struct stat *seen) { return update(NULL,rows,values,seen); }
