# Automatic Cheat Adaptation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development (recommended) or executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make every normal game build automatically discover cheats in the selected game directory, create a per-effect adaptation record, reuse reviewed profile/audit backends, and prevent silent omission while allowing a fully documented all-unsupported build to continue.

**Architecture:** Add a pure, deterministic source discovery/inventory module and integrate it into the existing `build_ipa_from_nsp.py` → `cheat_orchestration.py` pipeline after final program identity is known and on every capture-NRO re-entry. The inventory becomes a generic gate beside existing profile coverage: every discovered source effect must be retained, pending, unsupported, or excluded with a reason; only pending/unaccounted rows block. Extend external audit/reporting so final build summaries can explain unsupported effects without putting them in the immutable feature manifest or installation manual.

**Tech Stack:** Python 3 standard library, existing `cheat_features`, `cheat_orchestration`, `cheat_source_gate`, `cheat_package_check`, unittest fixtures.

**Spec:** `docs/superpowers/specs/2026-12-31-automatic-cheat-adaptation-design.md`

## Global Constraints

- Scan only the selected game input directory's `<titleID>/cheats/` and its `<titleID>-work/cheats/` staging directory; never scan other workspace games, repository, home, or global directories.
- Exact source filenames use the first 16 hex characters of the final main NSO BID; old BID files are never silently reused.
- Source files are staged with SHA-256 and realpath containment; symlinks and path escapes are rejected.
- iOS runtime code writes remain excluded; iOS code effects use exact-build pre-signed `CHEAT_SWITCH` only after existing evidence gates.
- Every discovered substantive source effect receives one stable ordinal/source key and one terminal disposition: retained, pending, unsupported, or excluded with a reason.
- `features=[]` is allowed with `source_present=true` only when every source row is explicitly unsupported/excluded; pending, unanalysed, or silently filtered rows fail the production gate.
- If all effects are unsupported/excluded, the build may continue; the final agent report must explain the effects and reasons, and installation manuals must not advertise cheats.
- Keep reports outside immutable package resources and preserve existing v1 audit compatibility.

## Review Focus

- Duplicate same-BID files in the selected game directory: test deterministic conflict failure rather than arbitrary selection (Task 1).
- A symlink escaping the selected game directory: test rejection before staging (Task 1).
- Invalid UTF-8 and malformed cheat text: test one explicit unsupported/error record, never silent disappearance (Task 2).
- A source file with all rows unsupported versus one unanalysed row: test the former succeeds with report-only output and the latter fails (Task 3).
- Capture-NRO changes final program identity: test inventory invalidation/rebuild and no stale BID reuse (Task 4).

---

### Task 1: Add deterministic cheat source discovery and staging

**Files:**
- Create: `dm/tools/cheat_discovery.py`
- Create: `dm/tools/tests/test_cheat_discovery.py`
- Modify: `scripts/build_ipa_from_nsp.py` (feature preparation call site)

**Interfaces:**
- Produces `discover_sources(root: Path, title_id: str, work_dir: Path) -> SourceDiscovery`.
- `SourceDiscovery` exposes `source_present: bool`, `candidates: list[dict]`, `selected: list[dict]`, `conflicts: list[dict]`, and `staged_dir: Path`.
- Each selected record contains `path`, `relative_path`, `source_bid`, `sha256`, `size`, `mtime_ns`, and `program_title_id`.

- [ ] **Step 1: Write failing tests** for the exact `<game>/<titleID>/cheats/` layout, work staging layout, no-source result, duplicate same-BID conflict, non-standard filename candidate, symlink escape, and deterministic ordering.
- [ ] **Step 2: Run `PYTHONPATH=dm/tools:dm/tools/tests python3 -m unittest dm.tools.tests.test_cheat_discovery -v` and observe failures because the module does not exist.
- [ ] **Step 3: Implement discovery** with realpath containment, no symlink traversal, 16-hex BID filename parsing, conflict detection, SHA-256 staging, and explicit non-standard candidates. Do not parse or choose files outside the selected game/title-ID roots.
- [ ] **Step 4: Integrate discovery** at the existing feature-input stage after `feature_program` is known. Exact final main BID is authoritative; copy only matching source into the controlled work staging directory and leave mismatches as inventory records for migration analysis.
- [ ] **Step 5: Run the discovery tests and existing cheat package tests; expect all pass.**
- [ ] **Step 6: Commit `feat: discover game cheat sources automatically`.**

### Task 2: Create generic source inventory and per-effect dispositions

**Files:**
- Create: `dm/tools/cheat_inventory.py`
- Create: `dm/tools/tests/test_cheat_inventory.py`
- Modify: `dm/tools/cheat_orchestration.py`

**Interfaces:**
- Produces `build_source_inventory(discovery: SourceDiscovery, final_program: dict, txt_path: Path | None) -> dict`.
- Returns versioned JSON-compatible data with `source_present`, source files, final identity, and `effects` using 1-based `ordinal`, stable `source_key`, `source_sha256`, `kind`, `status`, `retained`, and `reason`.
- Produces `write_inventory_bundle(root: Path, inventory: dict) -> dict[str, Path]` for `source_inventory.json`, `coverage.json`, `pending.json`, and `migration_report.md`.

- [ ] **Step 1: Write failing tests** for exact-BID inventory, version mismatch, stable ordinals/source keys, restore/global rows, malformed UTF-8, and preservation of every parsed source row.
- [ ] **Step 2: Run the inventory tests and observe failures.**
- [ ] **Step 3: Implement inventory generation** by reusing `cheat_features.read_txt` row boundaries and existing source digest conventions; classify rows without inventing executability. Version mismatches become explicit `version_mismatch`/pending records.
- [ ] **Step 4: Integrate inventory output** with `prepare_release_features`; merge retained/rejected IR records back into the inventory by source key and preserve reasons from existing policy filtering.
- [ ] **Step 5: Run inventory, IR, source-gate, and package tests; expect all pass.**
- [ ] **Step 6: Commit `feat: record every discovered cheat effect`.**

### Task 3: Add the generic no-silent-omission build gate and report summary

**Files:**
- Modify: `dm/tools/cheat_source_gate.py`
- Modify: `dm/tools/cheat_package_check.py`
- Create: `dm/tools/tests/test_cheat_inventory_gate.py`
- Modify: `dm/tools/cheat_orchestration.py`

**Interfaces:**
- Add `check_inventory_coverage(inventory: dict, manifest: dict, package_mode: str) -> dict`.
- Add `cheat_build_summary(inventory: dict, audit: dict) -> str` returning the final human-readable summary used by build logs/agent handoff.

- [ ] **Step 1: Write failing tests** proving: all unsupported/excluded rows with empty features pass; a pending row fails; an unaccounted source ordinal fails; retained rows must correspond to inventory; and the summary lists unsupported reasons.
- [ ] **Step 2: Run the new gate tests and observe failures.**
- [ ] **Step 3: Implement the generic gate** independently of optional profile `coverage.py`; preserve existing profile coverage checks and combine their unresolved ordinals with generic inventory results.
- [ ] **Step 4: Extend package audit output** with `source_present`, inventory digest, disposition counts, and unsupported reasons, while keeping immutable `cheat_features.json` limited to executable features. Ensure installation-manual text is not generated for all-unsupported output.
- [ ] **Step 5: Run all `test_cheat*.py` tests and documentation checks; expect pass.**
- [ ] **Step 6: Commit `feat: block silent cheat omissions`.**

### Task 4: Wire final-BID re-entry and regression fixtures

**Files:**
- Modify: `scripts/build_ipa_from_nsp.py`
- Create: `dm/tools/tests/test_cheat_build_integration.py`
- Modify: `docs/reference/cheats.md`
- Modify: `docs/superpowers/specs/2026-12-31-automatic-cheat-adaptation-design.md` only if implementation details require clarification

**Interfaces:**
- Build integration calls discovery/inventory after initial identity resolution and again from `resolve_and_rewrite()` after captured NRO/module identity changes.
- Stale inventory is invalidated when final title/main/module identity or staged source digest changes.

- [ ] **Step 1: Write failing integration tests** for Pikmin 3 matching source BID, Pikmin 4 mismatching source BID, and a no-cheat fixture. Assert inventory/report output and the correct build disposition.
- [ ] **Step 2: Run the integration tests and observe failures against the current empty-manifest behavior.**
- [ ] **Step 3: Integrate re-entry invalidation** using the existing rewrite key/fingerprint pattern; never reuse an inventory from a different final BID or source digest.
- [ ] **Step 4: Add the documented final build summary contract** and explicitly state that all-unsupported builds continue but must be reported after build, while pending/unaccounted rows fail.
- [ ] **Step 5: Run focused integration tests, all cheat tests, `python3 dm/tools/tests/test_docs.py`, and `git diff --check`; expect pass.**
- [ ] **Step 6: Commit `feat: integrate automatic cheat adaptation into builds`.**

### Task 5: End-to-end verification and delivery behavior

**Files:**
- Modify: `dm/tools/tests/test_cheat_build_integration.py` if fixtures need final assertions
- Modify: `docs/agents/game-patches.md` and `docs/reference/cheats.md` for operator workflow

- [ ] **Step 1: Run Pikmin 3 preparation against the real selected input directory** and verify the exact BID source is discovered, staged, and listed per effect.
- [ ] **Step 2: Run Pikmin 4 preparation against the real selected input directory** and verify the old BID is reported as mismatch, never copied as final BID, with explicit migration/pending reason.
- [ ] **Step 3: Run a no-cheat game fixture** and verify `source_present=false` with legal empty manifest.
- [ ] **Step 4: Run the full cheat suite:** `PYTHONPATH=dm/tools:dm/tools/tests python3 -m unittest discover -s dm/tools/tests -p 'test_cheat*.py'`.
- [ ] **Step 5: Run documentation checks:** `python3 dm/tools/tests/test_docs.py` and `git diff --check`.
- [ ] **Step 6: Record final build summaries for the three cases, review the final diff, and commit `test: verify automatic cheat adaptation workflow`.**
