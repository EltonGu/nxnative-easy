# Unified Cheat Feature Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development (recommended) or executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship one usable effect per row without changing the Mac or iOS panel controls.

**Architecture:** Resolve reviewed inputs before rewriting. Reconcile emitted switches and filtered TXT with a per-program manifest; the host admits rows through this manifest without replacing either executor.

**Tech Stack:** Python 3, JSON, C, Apple Foundation, Swift, shell, unittest, Make.

**Spec:** [Approved design](../specs/2026-12-29-unified-cheat-feature-design.md)

## Global Constraints

- Start from `releases/v1.38.4` in isolation. Preserve the original working tree, including the Undertale edit. Record baseline documentation failures separately. Commit only on explicit request; each checkpoint below is a separate review unit.
- `dm/cheat_features.json` schema version 1 per program, including zero features. Backends: `data_vm`, `precompiled_switch`. No arbitrary ASM conversion or iOS executable writes.
- No `DM_CHEATS_ANY_BUILD=1` in releases. No signing or installing on user devices. Keep game material outside the repository per AGENTS.md.
- No new UI, backend labels, excluded rows or diagnostics in the panel. Preserve Mac imports, `.enabled`, `.values` and existing `dm_cheat*` interactions.

## Review Focus

1. Same filename but edited Documents payload: never execute on iOS, even on reload (T4).
2. Identical short BID, different full identity: no state leakage (T5).
3. Removing a master or paired restore must not leave a dependent runnable (T1).
4. Switch-only or empty program must not inherit another program's resources (T3).
5. A late-loaded module or uninitialized heap must not invalidate a supported feature (T4).

---

### Task 1: Resolve a reviewed platform catalog

**Files:** Create `dm/tools/cheat_features.py`, `dm/tools/tests/test_cheat_features.py`. Use `docs/reference/cheats.md#ios-cheat-platform-gate` for evidence requirements.

**Interfaces:** `resolve(program: dict, candidates: list[dict], reviews: dict) -> tuple[dict, list[dict]]` returns manifest draft and separate rejection records. `program` contains `title_id`, full `main_build_id`, `platform` (`mac` or `ios`). Add `version: 1` and ordered `features`; each has `id`, `label`, `category`, `backend`, `bindings` (module name and full build ID), `payload` (relative resource, record keys and SHA-256). Only admitted entries appear. Diagnostic records include identity, backend and reason.

- [ ] Write `test_admission` using synthetic candidates for an approved data write, code write, unreviewed pointer, missing master and missing restore. Assert `([f['id'] for f in draft['features']], len(rejected)) == (['gold'], 4)` on iOS. Test equal labels with distinct IDs, explicit aliases, and `with self.assertRaises(ValueError)` for conflicting eligible definitions.
- [ ] Run `python3 -m unittest discover -s dm/tools/tests -p test_cheat_features.py`; expect missing resolver.
- [ ] Implement `read_txt(path: Path) -> list[dict]` preserving source ordinals, metadata, condition blocks, shared register dependencies, masters and pairs. Bind trusted profile reviews (`CHEAT_REVIEWS` in `patches.py`) to full identity, source digest, record key and reviewed targets. Require operation/width/region, pointer path, alignment, lifetime and failure evidence for iOS; reject unknowns. Preserve Mac code eligibility only under existing changed-word checks. Reject incomplete dependency groups; retain source order. Never infer equivalence from labels. Collapse identical bindings, require explicit backend selection for alternatives, fail unresolved conflicts.
- [ ] Rerun the same suite; expect PASS. Checkpoint: catalog and fixtures only.

### Task 2: Bind switches before rewrite and audit actual outputs

**Files:** Modify `dm/tools/patch_nso.py` (switch selection and fixup writer), `dm/tools/tool_inputs.py`, `dm/tools/cheat_switch.py`, `dm/tools/cheat_package_check.py`, `dm/tools/tests/test_cheat_switch.py`, `dm/tools/tests/test_cheat_package_check.py`.

**Interfaces:** Consume T1 draft. Add `finalize(draft: dict, modules: Path, resources: Path) -> dict` in `dm/tools/cheat_features.py` and `audit_program(root: Path, expected: dict) -> dict` in the checker. `expected` is the finalized manifest from build inputs, not the copy under test.

- [ ] Add `test_excluded_switch_not_emitted` asserting `self.assertNotIn('CHEAT_SWITCH', fixups)` for a rejected-only fixture. Add `test_corrupt_binding` asserting `ValueError` for wrong title, same-prefix wrong full BID, wrong module, extra/missing descriptor, selector outside state page, changed TXT, modified module and forbidden release override.
- [ ] Run `PYTHONPATH=dm/tools:dm/tools/tests python3 -m unittest dm.tools.tests.test_cheat_switch dm.tools.tests.test_cheat_package_check`; expect new assertions to fail.
- [ ] Pass admitted switch keys into the rewriter before allocation. Include selection, platform and review digest in rewrite cache inputs. Keep original-word checks and verify all module bindings, emitted selectors and reviewed on/off behavior. Fail on unexpected output rather than hiding compiled code. Hash finalized filtered TXT and metadata, verify patched bytes before embedding and compare embedded sections with build inputs on iOS. Check manifest equality and resource containment, including symlinks. Retain the existing `--build-id` CLI for inventory, add `--expected-manifest` for strict release audit; inventory alone cannot certify behavior.
- [ ] Rerun T2 command; expect PASS including existing FFX/X-2 fixtures. Checkpoint: rewrite and audit.

### Task 3: Stage Mac and iOS resources independently

**Files:** Modify `scripts/build_ipa_from_nsp.py`, `dm/mac/pack_app.py`, `dm/ios/tools/build_ipa.sh`, `dm/ios/tools/gen_resources.py`, `dm/ios/tools/stage_resources.sh`; extend `dm/tools/tests/test_nsp_multi_program.py`, `dm/tools/tests/test_nsp_mac_app.py`, `dm/tools/tests/test_ipa_tables.py`.

**Interfaces:** `stage_features(program: dict, draft: dict, modules: Path, destination: Path) -> Path` in `dm/tools/cheat_features.py` calls T2 finalize and returns the staged manifest path.

- [ ] Add `test_program_feature_resources` for empty, switch-only, TXT-only and mixed packages. Assert `manifest.is_file()` for each program, `len(empty['features']) == 0`, and `not (switch_root / 'cheats').exists()` without TXT. Change only a review and assert the affected package is rebuilt.
- [ ] Run `PYTHONPATH=dm/tools:dm/tools/tests python3 -m unittest dm.tools.tests.test_nsp_multi_program dm.tools.tests.test_nsp_mac_app dm.tools.tests.test_ipa_tables`; expect missing resource failures.
- [ ] Resolve before rewrite per platform/program. Stage only filtered payloads and manifest under the program resource root, independently of TXT globs. Keep rejection reports outside the app. Use distinct cache outputs where platform selection differs. Audit the unpacked final package against separately retained expected manifests before delivery; fail on missing, stale or extra resources.
- [ ] Rerun T3 command; expect PASS. Checkpoint: packers and incremental keys.

### Task 4: Admit only trusted rows at startup and reload

**Files:** Modify `dm/ios/Sources/main.m` (`cheats_boot`), `dm/host/dm.h`, `dm/host/loader.c`, `dm/host/hle_cheats.c` (including built-in rows around 1803–1821), `dm/host/tests/t_cheats.c`, `dm/ios/tests/test_cheats_boot.py`. Add `dm/host/cheat_manifest.m` and link it in `dm/host/Makefile`, `dm/host/tests/Makefile` and the iOS host source list in `dm/ios/project.yml` as needed.

**Interfaces:** `bool dm_cheats_bind_program(const char *resource_root, bool bundled_only)` parses T3 JSON with Foundation, stores an immutable per-program catalog and clears stale selectors before changing program. iOS always passes true, independent of environment overrides.

- [ ] Add `test_ios_bundle_only` with an edited same-name TXT and an extra Documents file. Assert the original bundled value wins after reload, user bytes remain identical, and absent/corrupt manifest gives zero features without stopping boot. In `t_cheats.c` assert null heap and delayed NRO registration preserve the row and selection, but wrong module never activates. Assert one row for multiple bindings, no `Built-in` header, no refused placeholders, no diagnostic suffixes and no empty section headers.
- [ ] Run `python3 -m unittest dm.ios.tests.test_cheats_boot && make -C dm/host/tests GAME=0100BC300CB48000 cheats`; expect failure before binding exists.
- [ ] Separate immutable source and writable preferences. Bind before initial load and reuse on reload. Validate payload digests and IDs before enabling any entry. No iOS fallback to loose TXT or mutable metadata. Keep Mac import through the existing parser, applying capability filtering and explicit deduplication before publishing rows. Keep master and paired operations internal where required. Log backend, identity, refusal and waiting transitions only in diagnostics. Preserve existing panel APIs and controls.
- [ ] Rerun T4 command; expect both suites PASS. Checkpoint: runtime admission.

### Task 5: Isolate state and verify the complete flow

**Files:** Modify `dm/host/hle_cheats.c` (carryover around 1217–1245 and preference readers/writers), `dm/host/tests/t_cheats.c`, `docs/reference/cheats.md`, `docs/development.md`, `docs/frontends.md`, `AGENTS.md`.

**Interfaces:** `bool dm_cheat_state_matches(const char *saved_key, const char *feature_key)` compares canonical title/full main/sorted module identities/stable ID. Keep existing preference file formats; store identity mappings beside them in `<BID>.identities.json`.

- [ ] Add host checks `assert(!dm_cheat_state_matches(old_key, changed_module_key))` and `assert(dm_cheat_state_matches(old_key, old_key))`. Cover same-prefix different main, renamed label, ordinal collisions, unknown legacy identity, host-only update, new features, parameter bounds and master off/on.
- [ ] Run `make -C dm/host/tests GAME=0100BC300CB48000 cheats`; expect missing matcher or incorrect carryover.
- [ ] Remove cross-build fallback. Restore legacy keys only with unambiguous identity evidence. Preserve unmatched records separately before rewriting, reject stale mappings and invalid parameter values, and atomically replace state files with generation checks. The master gates existing selections only. Document the release/import distinction and replace obsolete disabled-row guidance.
- [ ] Rerun T1–T4 commands and `python3 -B dm/tools/tests/test_docs.py && git diff --check`. Require green results or explicitly isolate pre-existing failures. Run `python3 scripts/regress.py impact`, select five available affected games, then `python3 scripts/regress.py check --games` with their IDs per `docs/agents/06-dev-loop.md`. Record selection, results and blockers; never claim device tests from Mac results.
- [ ] Inspect Mac and unsigned iOS package inventories and logs for the four T3 modes. Verify the actual Mac panel, master toggle and restart with a retained test profile. Record untested iOS behavior separately. Review final diff and exclude unrelated changes. Checkpoint: state, documentation and integration evidence.
