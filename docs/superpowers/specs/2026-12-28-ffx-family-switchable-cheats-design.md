# FFX Family Switchable Cheats

## Intent

Extend the build-time switchable cheat framework from the verified FFX HP and gil pilot to the remaining useful entries in the supplied 1.0.0 cheat archive. The work covers three separate programs: FFX, FFX-2 HD Remaster, and FFX-2 Final Mission HD. The user selected a staged delivery so each title can be built and tested before the next one is added.

## Scope and order

1. **FFX first batch**: infinite MP, full Overdrive, item change to 99, Sphere Level use to 77, 999999999 hit, no random encounters, fast encounters, and all consumables to 98. Existing infinite HP and max gil remain in the first batch.
2. **FFX-2 first batch**: max gil on change, infinite HP, max MP, consumables do not decrease, instant kill, enemies stop fighting, post-battle EXP multiplier, all consumables to 98, all accessories to 98, and countdown does not decrease.
3. **FFX-2 Final Mission first batch**: gil 7777777, HP does not decrease, infinite MP, magic books do not decrease, instant kill, EXP multiplier, player has no abnormal status, enemy sleep status, and max dress synthesis level.
4. After the three first batches, run the shared regression suite and build the unsigned IPA artifact. Complex second-batch combat features remain separate unless the user expands the scope.

## Goals

- Reuse the existing Cheats list, master switch, saved state, and reload behavior.
- Give every emitted feature its own switch and stable namespace containing title ID, main build ID, module build ID, and feature ID.
- Verify every feature against the actual module and original instruction words before emitting it.
- Build both the original and cheat paths ahead of signing; runtime switching changes writable selector data only.
- Omit a feature entirely when its module, build, original words, relocation, or conflict checks are not proven.
- Keep FFX, FFX-2, and Final Mission switches independent even if they share a title ID or loader process.

## Non-goals

- Automatic conversion of arbitrary Atmosphère ASM into safe iOS switches.
- Guessing addresses from the FFX/FFX-2 TXT file.
- Treating the existing `必须码` as a player-facing toggle when it is only a prerequisite for the original TXT format.
- Migrating the second-batch complex combat features in this change.
- iPhone device validation before the Mac behavior is verified.

## Constraints

- Work only in the existing isolated `feature/switchable-cheats-1.38.4` worktree; do not alter the original checkout or shared builds.
- iOS signed code pages must never be written at runtime.
- Match title, full main build, and actual target module build. An ordinal NRO match is invalid.
- A conflicting or rewritten site invalidates that complete feature, while unrelated valid features may still be emitted.
- Disabling a switch restores future game behavior and does not roll back prior HP, gil, item, EXP, or other saved changes.
- Technical code and documentation remain in English; player-facing labels preserve the supplied Chinese meaning where the existing UI supports it.

## Approaches

### A. Staged per-title migration (chosen)

Finish and test FFX first, then FFX-2, then Final Mission, followed by shared regression and IPA packaging. Each title is a reviewable checkpoint and module identity failures stay localized.

### B. Static migration of all three, then gameplay testing

This would reduce context switching but would mix module, build, and behavior failures across three programs and make a safe rollback harder.

### C. Data-only migration

This would be safest for iOS but would discard useful encounter and battle behavior that requires a prebuilt code path. It does not meet the requested coverage.

The staged approach was selected because it gives the smallest verified increment and makes cross-NRO isolation observable before expanding the catalog.

## Design

The existing `CHEAT_SWITCHES` profile table remains the source of truth. Each row is keyed by `(title ID, main build ID, module build ID)` and contains a feature ID, a label, and one or more sites with expected original words and replacement sequences. The rewriter validates all sites together, reserves selector bytes in the module state page, emits the original and enabled paths, and writes `CHEAT_SWITCH` descriptors into the module fixups. The descriptor format must carry title ID as well as main/module build IDs; the host must reject a title mismatch and include all three identities in the persisted state key. Any pre-existing pilot state without the title component is migrated only when its main and module identities match exactly; otherwise it is ignored.

The host loads only descriptors whose title/main/module identities match the currently loaded modules. It exposes emitted descriptors through the existing cheat model even when no `<BID>.txt` exists. The existing `.enabled` state and master flag control selectors atomically. Reload clears selectors belonging to the previous load before rebuilding the list. Tests must cover wrong title, same feature name in another module, restart restoration, and switching between FFX and X-2 in one process.

Feature-specific rules:

- This phase emits only event-triggered compiled paths. A periodic data freeze is not an existing built-in switch primitive, so freeze-style entries are either compiled around their actual update event or deferred; no new generic freeze VM is introduced silently.
- Code behavior is compiled into the selected module and is never patched by the iOS host at runtime.
- Features that share mutually exclusive encounter or battle sites are deferred unless a single validated selector can represent the choices. If represented, the UI label must state the exclusivity and tests must cover each choice, both choices enabled, and reload.
- A feature that changes persistent values is tested for off behavior on subsequent changes; no test will claim that previous gains are reverted.
- Each EXP multiplier must specify an exact multiplier and trigger (for example, post-battle reward only) in the profile and test evidence; “倍率” without a numeric value is not an acceptable emitted feature.

A data descriptor or generic periodic writer would be a separate design and is out of scope for this phase.

## Verification gates

For each title before moving to the next:

1. Static profile tests: correct module accepted, wrong main/module rejected, original words checked, conflicts reject the whole feature, no-profile output unchanged.
2. Native host tests: built rows without TXT, independent toggles, master off, reload clearing, and cross-module isolation.
3. Mac gameplay: fresh or isolated save, feature off baseline, feature on behavior, feature off again, and a log/screenshot or save artifact for each behavior that can be observed.
4. Build artifact: unsigned Mac/iOS build completes, emitted descriptors are present only for validated features, and packaged shaders are present.
5. The next title starts only after the previous title's gate passes or its unresolved items are explicitly recorded.

Final verification runs the cheat and documentation tests, the relevant isolated game regression set, and the unsigned IPA build. The report will distinguish static/native test evidence, Mac gameplay evidence, and pending device evidence.

## Open implementation questions

The exact FFX-2 and Final Mission module identities and safe sites must be obtained from their extracted builds and disassembly. If a supplied entry is a code cave or multi-site patch that cannot be expressed safely with the selected module's original words, it will be reported as deferred rather than guessed or silently omitted from the accounting.
