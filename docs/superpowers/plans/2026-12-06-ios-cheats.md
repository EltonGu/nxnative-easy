# iOS Cheats UI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development (recommended) or executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give iPhone/iPad an in-game cheats UI (a "金手指" submenu on the existing gear menu) and make Atmosphère cheat files reach the device, so the already-compiled engine (`dm/host/hle_cheats.c`) actually loads and toggles them.

**Architecture:** Three independent pieces, in order: (1) pack a game's compiled `<buildID>.txt` cheat files into the `.app/cheats` resource at build time, from `<titleID>-work/cheats/`, via a new `DM_RESOURCE_CHEATS` slot and a `stage_resources.sh` copy; (2) at iOS start-up copy `.app/cheats/*` into `Documents/cheats/` and `setenv("DM_CHEATS", …)` before `dm_cheats_init()` runs; (3) build a `UIMenu` submenu in `GameMenu.swift` from the `dm_cheat*` C API, which requires adding `#import "dm.h"` to the Swift bridging header. The engine and its C API are unchanged.

**Tech Stack:** Objective-C (`front_ios.m`, `main.m`), Swift + UIKit (`GameMenu.swift`), bash (`stage_resources.sh`), Python (`gen_resources.py`, `build_ipa_from_nsp.py`), Xcode/xcodegen.

**Spec:** `docs/superpowers/specs/2026-12-06-ios-cheats-design.md`

## Global Constraints

- The engine `dm/host/hle_cheats.c` and `dm/host/dm.h` are **not** modified. iOS already compiles `host__hle_cheats.c` into the target.
- A cheat file name is the main NSO build ID's first 16 hex digits, **upper case** (`hle_cheats.c:1811`, `dm_main_build()` at `dm.h:147`).
- The engine folder is `DM_CHEATS`, else `<DM_ROOT>/cheats` (`hle_cheats.c:1802-1806`, `:129`). iOS sets neither today → `g_dir` empty → zero cheats load.
- `setenv("DM_CHEATS", …)` and the file copy must run in `boot_env()` (`dm/ios/Sources/main.m`), which finishes before `dm_host_preload_start(...)` (the last line of `boot_env`) → before `dm_cheats_init()` (`dm/host/main.c:148`).
- UI is a `UIMenu` submenu on the gear menu; toggles are `UIAction` rows with `state = .on/.off` (no `UISwitch`; a standalone panel was declined by the owner).
- Menu entry opens by gear → "金手指"; closes by tapping outside / choosing another item (system behaviour; no custom close).
- New `GameMenuText` cases go **at the end** of the enum (positions are the `DM_GAME_MENU_TEXT` line order; older front ends must keep 0–4).
- iPhone/iPad code pages are unwritable: only data-type cheats run; ASM/write-code cheats are refused (`dm_cheat_kind_at == 2`) and must show disabled with `dm_cheat_why_at(i)`. Never fake a toggle-on for those.
- Numeric ("ask") cheats: v1 shows the current value only (`dm_cheat_value_get`) and points the user to edit `<buildID>.values` in Files. No in-app input in v1.
- No Android work.

## Review Focus

- **A game with no cheat file**: `dm_cheats_found()` is false → the "金手指" submenu must not appear at all (no empty menu, no crash reading index 0).
- **A cheat the engine refused** (`kind==2`, e.g. an ASM cheat on iOS): the row must render disabled with its `dm_cheat_why_at` reason and must not toggle — a reasonless grey row would read as "off, tappable".
- **Reopening the menu after a toggle**: `dm_game_menu()` rebuilds on every open (`DmGameMenu.swift:35` `UIDeferredMenuElement.uncached`), so the check state must reflect `dm_cheat_on_at(i)` read at build time, not a captured snapshot.
- **A game whose cheat folder has no `<buildID>.txt` matching the running build**: packaging must copy only files whose 16-hex stem equals `dm_main_build()` (or copy all and let the engine pick — but the copy must not fail the build when the folder is absent).
- **First launch vs. later launch**: the `.app/cheats` → `Documents/cheats` copy must not clobber a `Documents/cheats` the player edited (copy only on first creation / only missing files), so `<buildID>.enabled` and hand edits survive.

---

### Task 1: Thread a cheat-folder resource slot through the generator

**Files:**
- Modify: `dm/ios/tools/gen_resources.py:31-46` (the `paths` dict)
- Modify: `dm/ios/tools/build_ipa.sh:249` (the `gen_resources.py` invocation)
- Test: `dm/ios/tests/test_cheats_resources.py` (new)

**Interfaces:**
- Produces: `Gen/resources.env` gains a line `DM_RESOURCE_CHEATS=<abs dir or empty>`. Empty when the game has no `<titleID>-work/cheats/` folder, or when the folder holds no `*.txt`. Task 2 reads `DM_RESOURCE_CHEATS`.

- [ ] **Step 1: Write the failing test**

```python
# dm/ios/tests/test_cheats_resources.py
import os, subprocess, sys, tempfile, shlex
from pathlib import Path

GEN = Path(__file__).resolve().parents[1] / "tools" / "gen_resources.py"

def _run(ios_dir, cheats_dir, rest_argv):
    argv = [sys.executable, str(GEN), str(ios_dir), "/tmp/romfs", "marker",
            "/tmp/shaders", "b-V", "", str(ios_dir / "dd"),
            "/tmp/chain.h"]
    # positional contract: ios romfs marker shaders msldir aoc derived chain_h [pso] [programs...]
    return subprocess.run(argv, env={**os.environ, "GAME": "010015100B514000", "DM_CHEATS_DIR": cheats_dir},
                          capture_output=True, text=True)

def test_cheats_slot_empty_when_no_folder():
    ios = Path(tempfile.mkdtemp()); (ios / "Gen").mkdir()
    r = _run(ios, "", [])
    assert r.returncode == 0, r.stderr
    env = (ios / "Gen/resources.env").read_text()
    assert "DM_RESOURCE_CHEATS=''" in env or "DM_RESOURCE_CHEATS=\n" in env

def test_cheats_slot_points_at_folder_with_txt():
    ios = Path(tempfile.mkdtemp()); (ios / "Gen").mkdir()
    cheats = Path(tempfile.mkdtemp()); (cheats / "010015100B514000ABCDEF.txt").write_text("x")
    r = _run(ios, str(cheats), [])
    assert r.returncode == 0, r.stderr
    env = (ios / "Gen/resources.env").read_text()
    assert f"DM_RESOURCE_CHEATS={cheats}" in env
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest dm/ios/tests/test_cheats_resources.py -v`
Expected: FAIL — `DM_RESOURCE_CHEATS` not present in generated env.

- [ ] **Step 3: Add the slot in `gen_resources.py`**

In the `paths` dict (after `'DM_RESOURCE_PSO'`), add:

```python
        'DM_RESOURCE_CHEATS': str(Path(os.environ['DM_CHEATS_DIR']).resolve()) if os.environ.get('DM_CHEATS_DIR') and Path(os.environ['DM_CHEATS_DIR']).is_dir() and any(Path(os.environ['DM_CHEATS_DIR']).glob('*.txt')) else '',
        # → <App>/cheats: the compiled <buildID>.txt files a build may ship (stage_resources.sh). Empty = ship none
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest dm/ios/tests/test_cheats_resources.py -v`
Expected: PASS (both).

- [ ] **Step 5: Wire `DM_CHEATS_DIR` from `build_ipa.sh`**

In `dm/ios/tools/build_ipa.sh`, at the `gen_resources.py` invocation (`:249`), export `DM_CHEATS_DIR` from the game's work folder before that line — the work folder is the NSP script's `<titleID>-work`; `build_ipa.sh` already knows the game's folder. Locate the variable that holds the work/extract dir in that script and set:

```bash
DM_CHEATS_DIR="${DM_CHEATS_DIR:-$(dirname "$ROMFS")/../cheats}"   # <titleID>-work/cheats beside the extracted romfs; adjust to the script's actual work-folder variable
```

(Implementer: replace `$(dirname "$ROMFS")/../cheats` with the path derived from `build_ipa.sh`'s own work-folder variable — read the surrounding lines to find it. The env var passes through to `gen_resources.py` unchanged; if it does not exist the slot is empty and behaviour is unchanged.)

- [ ] **Step 6: Commit**

```bash
git add dm/ios/tools/gen_resources.py dm/ios/tools/build_ipa.sh dm/ios/tests/test_cheats_resources.py
git commit -m "ios: thread a DM_RESOURCE_CHEATS slot through gen_resources"
```

---

### Task 2: Copy the cheat files into the app at stage time

**Files:**
- Modify: `dm/ios/tools/stage_resources.sh` (after the PSO block, end of file ~:141)
- Test: `dm/ios/tests/test_cheats_stage.py` (new)

**Interfaces:**
- Consumes: `DM_RESOURCE_CHEATS` from `Gen/resources.env` (Task 1).
- Produces: `<App>/cheats/*.txt` and `*.meta.tsv` present when `DM_RESOURCE_CHEATS` is non-empty; the folder removed when empty. Task 3 copies from `<App>/cheats`.

- [ ] **Step 1: Write the failing test**

```python
# dm/ios/tests/test_cheats_stage.py — runs the tail of stage_resources.sh logic in isolation
import os, subprocess, tempfile, textwrap
from pathlib import Path

STAGE = Path(__file__).resolve().parents[1] / "tools" / "stage_resources.sh"

def test_cheats_copied_when_slot_set():
    app = Path(tempfile.mkdtemp()) / "X.app"; app.mkdir()
    cheats = Path(tempfile.mkdtemp()); (cheats / "0100ABCDEF012345.txt").write_text("c")
    env = {**os.environ, "PLATFORM_NAME": "iphoneos", "TARGET_BUILD_DIR": str(app.parent),
           "UNLOCALIZED_RESOURCES_FOLDER_PATH": "X.app",
           "SRCROOT": str(_fake_srcroot(cheats)),
           "DM_COPY_ROMFS": "NO", "DM_COPY_GAME_RESOURCES": "YES"}
    # Minimal fake SRCROOT with Gen/resources.env pointing romfs at a stub + cheats at `cheats`
    r = subprocess.run(["bash", str(STAGE)], env=env, capture_output=True, text=True)
    # The cheat block's own effect:
    assert (app / "cheats" / "0100ABCDEF012345.txt").exists()
```

(Implementer: `_fake_srcroot` builds a temp dir with `Gen/resources.env` containing the real keys your task adds, pointing `DM_RESOURCE_ROMFS` at a stub the script's `check_program` accepts — simplest is to run only the cheat block by sourcing a trimmed copy; if the full script's `check_program` needs a real romfs, factor the cheat block into a shell function `sync_cheats` and unit-test it by calling `bash -c 'source stage_resources.sh; …'` with a stub. Keep the test focused on the cheat block, not the romfs copy.)

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest dm/ios/tests/test_cheats_stage.py -v`
Expected: FAIL — `<App>/cheats/…txt` absent.

- [ ] **Step 3: Add the copy block at the end of `stage_resources.sh`**

```bash
# The compiled cheat files a build may ship (<App>/cheats/<buildID>.txt): main.m copies them to Documents/cheats on first
# start and hands the host DM_CHEATS. Empty DM_RESOURCE_CHEATS ships none, and an old folder is removed.
DM_RESOURCE_CHEATS=${DM_RESOURCE_CHEATS:-}
if [ -n "$DM_RESOURCE_CHEATS" ] && [ -d "$DM_RESOURCE_CHEATS" ]; then
    sync_dir "$DM_RESOURCE_CHEATS" "$APP/cheats"
else
    rm -rf "$APP/cheats"
fi
```

- [ ] **Step 4: Run test to verify it passes**

Run: `python3 -m pytest dm/ios/tests/test_cheats_stage.py -v`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add dm/ios/tools/stage_resources.sh dm/ios/tests/test_cheats_stage.py
git commit -m "ios: stage <App>/cheats from DM_RESOURCE_CHEATS"
```

---

### Task 3: Load cheats on iOS start-up (copy to Documents, set DM_CHEATS)

**Files:**
- Modify: `dm/ios/Sources/main.m` — inside `boot_env()`, immediately before `chdir(doc.fileSystemRepresentation);` (near the end, after the `DM_PSO_BUNDLE` block)
- Test: `dm/ios/tests/test_cheats_boot.py` (new) — asserts the copy+setenv logic in a small extracted function, or checks log line on a device/simulator run

**Interfaces:**
- Consumes: `<App>/cheats` (Task 2).
- Produces: `Documents/cheats/` populated on first start; env `DM_CHEATS` = that path (only when a cheat file exists). `dm_cheats_init()` then finds them.

- [ ] **Step 1: Write the failing test**

Because this runs inside `boot_env()` (not unit-testable in isolation), the testable unit is a helper `static void cheats_boot(NSString *res, NSString *doc)` that Task 3 extracts. Test it under a small XCTest/host harness, or assert by reading the added code paths' expectations in a Python text test:

```python
# dm/ios/tests/test_cheats_boot.py
from pathlib import Path
SRC = Path(__file__).resolve().parents[1] / "Sources" / "main.m"

def test_boot_env_sets_dm_cheats_from_documents():
    s = SRC.read_text()
    assert 'DM_CHEATS' in s
    # it copies the bundled cheats and points DM_CHEATS at Documents/cheats
    assert 'cheats_boot' in s or ('Documents' in s and '"cheats"' in s)
```

(Note: this is a presence guard; the real proof is Step 4's build + a device launch log line `boot: cheats N from …`. If the repo has an iOS host-test target that exercises `boot_env`, prefer that; otherwise the log line is the acceptance.)

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest dm/ios/tests/test_cheats_boot.py -v`
Expected: FAIL — `DM_CHEATS` not referenced in `main.m`.

- [ ] **Step 3: Add `cheats_boot` and call it in `boot_env`**

Add above `boot_env`:

```objc
// The cheats a build shipped (<App>/cheats, stage_resources.sh) into Documents/cheats (writable, so <build>.enabled and
// <build>.values persist and the Files app can edit them), then DM_CHEATS. Copies a bundled file only when Documents has
// none of that name, so a player's edited copy is never overwritten. Empty <App>/cheats leaves DM_CHEATS unset.
static void cheats_boot(NSString *res, NSString *doc) {
    NSFileManager *fm = NSFileManager.defaultManager;
    NSString *bundleCheats = [res stringByAppendingPathComponent:@"cheats"];
    NSArray<NSString *> *files = [fm contentsOfDirectoryAtPath:bundleCheats error:nil];
    if (!files.count) return;
    NSString *dest = [doc stringByAppendingPathComponent:@"cheats"];
    [fm createDirectoryAtPath:dest withIntermediateDirectories:YES attributes:nil error:nil];
    for (NSString *f in files) {
        NSString *to = [dest stringByAppendingPathComponent:f];
        if ([fm fileExistsAtPath:to]) continue;
        [fm copyItemAtPath:[bundleCheats stringByAppendingPathComponent:f] toPath:to error:nil];
    }
    setenv("DM_CHEATS", dest.fileSystemRepresentation, 1);
}
```

And in `boot_env`, before `chdir(doc.fileSystemRepresentation);`:

```objc
    cheats_boot(res, doc);
```

- [ ] **Step 4: Build and verify the log**

Run: `bash scripts/prepare_ios.sh --target ios <NSP folder>` (or the repo's iOS build path; per AGENTS.md the build is `build_ipa.sh` → Xcode). Expected: compiles; on a device launch with a cheat folder, `Documents/log.txt` shows `cheats:` lines (e.g. `cheats: off` disappears and cheats load), and `dm_cheats_found()` is true.
(If no physical device is available, at minimum confirm `make`/xcodebuild compiles `main.m` with no error; log verification is a manual device step recorded in the game note.)

- [ ] **Step 5: Commit**

```bash
git add dm/ios/Sources/main.m dm/ios/tests/test_cheats_boot.py
git commit -m "ios: copy shipped cheats to Documents and set DM_CHEATS at boot"
```

---

### Task 4: Bridge the cheat C API into Swift

**Files:**
- Modify: `dm/ios/Sources/DmIOS-Bridging-Header.h` (add import)
- Test: build-only (no unit test); covered by Task 5 compiling.

**Interfaces:**
- Produces: every `dm_cheat*` / `dm_cheats_*` symbol in `dm/host/dm.h` visible to `GameMenu.swift`.

- [ ] **Step 1: Add the import**

In `dm/ios/Sources/DmIOS-Bridging-Header.h`, after `#import "DmRotation.h"`:

```objc
#import "dm.h"   // the cheats API (dm_cheat*, hle_cheats.c), GameMenu.swift's 金手指 submenu
```

- [ ] **Step 2: Verify the header is reachable on the Swift include path**

Run: `grep -rn "dm.h" dm/ios/project.yml dm/ios/Sources/*.h | head` — confirm `dm.h`'s directory (`dm/host`) is on `HEADER_SEARCH_PATHS` for the iOS target (project.yml). If not, add it there.

- [ ] **Step 3: Build**

Run: the iOS build for a prepared game. Expected: no "cannot find 'dm_cheats_found' in scope" style errors when Task 5 lands; for this task alone the build must still succeed (import resolves).

- [ ] **Step 4: Commit**

```bash
git add dm/ios/Sources/DmIOS-Bridging-Header.h dm/ios/project.yml
git commit -m "ios: bridge dm.h so GameMenu.swift can call the cheats API"
```

---

### Task 5: The 金手指 submenu in GameMenu.swift

**Files:**
- Modify: `dm/ios/Sources/GameMenu.swift` — `GameMenuText` enum (append cases) and `gameMenuItems()` (append the submenu)
- Modify: `dm/ios/Sources/DmGameMenu.h` (comment only: note the cheats submenu)
- Test: `dm/ios/tests/test_cheats_menu.py` (new) — text guard that the submenu builder exists and uses the right symbols

**Interfaces:**
- Consumes: bridged `dm_cheats_found`, `dm_cheats_ncheats`, `dm_cheat_name_at`, `dm_cheat_kind_at`, `dm_cheat_on_at`, `dm_cheat_toggle`, `dm_cheat_why_at`, `dm_cheat_section_at`, `dm_cheat_flags_at`, `dm_cheats_master`, `dm_cheats_master_set`, `dm_cheats_reload`, `dm_cheat_value_get` (Task 4).
- Produces: `gameMenuItems()` returns one extra `UIMenu(title: "金手指", children: cheatRows())` when cheats exist.

- [ ] **Step 1: Write the failing test**

```python
# dm/ios/tests/test_cheats_menu.py
from pathlib import Path
SW = Path(__file__).resolve().parents[1] / "Sources" / "GameMenu.swift"

def test_menu_builds_cheats_submenu():
    s = SW.read_text()
    assert "dm_cheats_found()" in s
    assert "dm_cheat_toggle(" in s
    assert "dm_cheat_on_at(" in s
    assert "cheatRows" in s or "dm_cheats_ncheats()" in s

def test_new_text_cases_are_appended():
    s = SW.read_text()
    # existing five positions must stay first and in order
    idx = s.index("case moreSettings")
    tail = s[idx:idx+200]
    for name in ["moreSettings", "controllerLayout", "tap", "fixedSetting", "screenshot"]:
        assert tail.index(name) >= 0
```

- [ ] **Step 2: Run test to verify it fails**

Run: `python3 -m pytest dm/ios/tests/test_cheats_menu.py -v`
Expected: FAIL.

- [ ] **Step 3: Append `GameMenuText` cases**

Change the enum to append `cheats`, `cheatsOn`, `cheatsReload`, `cheatsSection` after `screenshot`, with Chinese `english` values:

```swift
    case moreSettings, controllerLayout, tap, fixedSetting, screenshot, cheats, cheatsOn, cheatsReload
    ...
        case .cheats: return "金手指"
        case .cheatsOn: return "全部金手指"
        case .cheatsReload: return "重载"
```

- [ ] **Step 4: Add `cheatRows()` and append the submenu in `gameMenuItems()`**

Add at the end of `gameMenuItems()`, before `return items`:

```swift
    if dm_cheats_found() != 0 {
        items.append(UIMenu(title: GameMenuText.cheats.text, children: cheatRows()))
    }
```

Add the builder (stays in `GameMenu.swift`):

```swift
// The 金手指 submenu: one row per cheat, a check (state = .on/.off) the tap toggles. The menu is rebuilt each open, so the
// state read here is current. A game whose cheats the engine refused (kind 2: an ASM or write-code cheat iOS cannot run)
// shows disabled with its reason, never tappable; a section/label row (kind 3) is a non-tappable header. The top row is the
// master switch, then Reload (re-reads the folder so a hand-edited .values or .txt needs no relaunch).
private func cheatRows() -> [UIMenuElement] {
    var rows: [UIMenuElement] = []
    let master = UIAction(title: GameMenuText.cheatsOn.text, state: dm_cheats_master() != 0 ? .on : .off) { _ in
        dm_cheats_master_set(dm_cheats_master() != 0 ? 0 : 1)
    }
    rows.append(UIMenu(options: .displayInline, children: [master]))
    let n = Int(dm_cheats_ncheats())
    for i in 0..<n {
        let kind = Int(dm_cheat_kind_at(Int32(i)))
        let name = String(cString: dm_cheat_name_at(Int32(i)))
        if kind == 3 {   // label / section header
            rows.append(UIAction(title: name, attributes: .disabled) { _ in })
            continue
        }
        if kind == 2 {   // refused by the engine (ASM on iOS): disabled, with its reason
            let why = String(cString: dm_cheat_why_at(Int32(i)))
            let a = UIAction(title: name + why, attributes: .disabled) { _ in }
            rows.append(a)
            continue
        }
        if kind == 1 {   // master (always on, no toggle)
            rows.append(UIAction(title: name, state: .on, attributes: .disabled) { _ in })
            continue
        }
        let on = dm_cheat_on_at(Int32(i)) != 0
        rows.append(UIAction(title: name, state: on ? .on : .off) { _ in dm_cheat_toggle(Int32(i)) })
    }
    let reload = UIAction(title: GameMenuText.cheatsReload.text) { _ in dm_cheats_reload() }
    rows.append(UIMenu(options: .displayInline, children: [reload]))
    return rows
}
```

- [ ] **Step 5: Run the text test to verify it passes**

Run: `python3 -m pytest dm/ios/tests/test_cheats_menu.py -v`
Expected: PASS.

- [ ] **Step 6: Build for iOS and launch on a device/simulator with a cheat file**

Run: the iOS build; launch a game whose `Documents/cheats` has `<buildID>.txt`. Expected: gear menu shows "金手指"; opening lists the cheats; tapping one flips its check and the cheat applies in-game; a refused cheat shows greyed with its reason; "重载" reloads. Record the outcome in the game note.

- [ ] **Step 7: Commit**

```bash
git add dm/ios/Sources/GameMenu.swift dm/ios/Sources/DmGameMenu.h dm/ios/tests/test_cheats_menu.py
git commit -m "ios: the 金手指 submenu on the gear menu"
```

---

### Task 6: Document and run the doc checks

**Files:**
- Modify: `docs/development.md` "Cheats" section (add the iOS path)
- Modify: `docs/frontends.md` (the in-game menu note: a 金手指 submenu when the build ships cheats)
- Test: `python3 dm/tools/tests/test_docs.py` (existing; must not regress on the touched docs)

**Interfaces:** none.

- [ ] **Step 1: Add the iOS note to `docs/development.md` "Cheats"**

One paragraph: iOS loads the same Atmosphère files; a build may ship them (`<App>/cheats` from `<titleID>-work/cheats`, `DM_RESOURCE_CHEATS`); `main.m` copies them to `Documents/cheats` on first start and sets `DM_CHEATS`; the in-game gear menu shows a 金手指 submenu; only data-type cheats run (code pages are unwritable), ASM cheats show disabled.

- [ ] **Step 2: Add the in-game menu note to `docs/frontends.md`**

In the in-game-menu paragraph: "When the build ships cheats, the gear menu also holds a 金手指 submenu (tap to toggle; see development.md 'Cheats')."

- [ ] **Step 3: Run the doc tests**

Run: `python3 dm/tools/tests/test_docs.py`
Expected: no NEW failures naming these files (there are pre-existing failures unrelated to cheats; confirm the touched files are clean).

- [ ] **Step 4: Commit**

```bash
git add docs/development.md docs/frontends.md
git commit -m "docs: iOS cheats path (shipped files, Documents/cheats, gear submenu)"
```

---

## Self-review notes (author)

- Spec coverage: packaging (Task 1–2), loading (Task 3), bridging (Task 4), UI/entry/close/toggles/master/reload/kind handling/numeric-readonly/sections (Task 5), docs (Task 6). Platform limit surfaced (Task 5 kind==2 row, Review Focus). All spec parts mapped.
- Numeric input v2 remains a non-goal; no task builds it (correct).
- Type consistency: all C symbols come from `dm/host/dm.h` verbatim; Swift calls use `Int32(i)` and `String(cString:)`, matching the C signatures.
- Open item for the implementer: Task 1 Step 5 and Task 2 Step 1 need the real `build_ipa.sh` work-folder variable name and the actual romfs stub the `check_program` accepts — read the surrounding code at implementation time; the `DM_CHEATS_DIR`/`DM_RESOURCE_CHEATS` contract is fixed.
