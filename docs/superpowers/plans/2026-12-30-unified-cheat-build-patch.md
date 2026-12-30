# Unified Cheat Build Patch Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use subagent-driven-development (recommended) or executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the Scheme B pilot that audits all 65 Pokémon Violet 4.0.0 cheat rows, routes Mac/iOS independently, and emits only statically proven iOS build-time switches.

**Architecture:** Preserve the existing `cheat_features.py` data VM and `CHEAT_SWITCHES` packaging paths, while introducing a small JSON-serializable IR/classification layer and a narrow static AArch64 instruction-replacement backend. The backend reuses `patch_nso.py` and existing switch descriptors; it never performs runtime code writes. A report contains every source row and its status, while manifests contain only platform-retained executable features.

**Tech Stack:** Python 3, existing `patch_nso.py`/`cheat_switch.py`/`cheat_features.py`, AArch64 NSO tooling, JSON manifests, pytest/unittest repository tests, existing package audit scripts.

**Spec:** `docs/superpowers/specs/2026-12-30-unified-cheat-build-patch-design.md`

## Global Constraints

- iOS runtime cannot modify signed code pages; code effects must be emitted before signing and runtime may change only a writable selector/state byte.
- Exact title ID, full main build ID and applicable full module build IDs are mandatory; never use `DM_CHEATS_ANY_BUILD=1` for release packaging.
- Static instruction replacement must verify expected words, alignment, executable text, original disabled path, register/stack/NZCV/ABI/PC-relative safety, selector allocation and patch overlap.
- First slice supports `data_write` and `instruction_replace` only; no arbitrary ASM compiler, code caves, trampolines, dynamic injection or unknown modules.
- `ios-build-patch-pending-test` is allowed only in development/candidate packages and must be visibly marked; production packages exclude it until matching-build behavior and disabled-state restoration are verified.
- Mac is independently classified and is not subject to the iOS pending-test release gate. Unverified writable-alias/runtime behavior must be reported as `mac-runtime-pending-test`, not `unsupported-static`; it remains non-retained until tested.
- All 65 Violet source rows must appear exactly once in the audit report; no silent dropping.

## Review Focus

- Malformed or truncated TXT/unknown opcode: report `unsupported-static`, retain no executable payload; test in Task 1.
- Exact-BID mismatch and module mismatch: refuse before patch generation; test in Tasks 1 and 2.
- Expected instruction word changed or site overlaps rewriter/another patch: report `unsupported-static`/`conflict`; test in Task 2.
- Disabled path or register/flags/stack preservation cannot be proven: refuse rather than generate a switch; test in Task 2.
- Pending-test in candidate versus production package: candidate may retain with marker, production must filter; test in Task 3.

---

### Task 1: Add Cheat IR and complete platform classification

**Files:**
- Create: `dm/tools/cheat_ir.py`
- Modify: `dm/tools/cheat_features.py:152-343` to expose normalized records/statuses without changing existing data VM manifest shape
- Create: `dm/tools/tests/test_cheat_ir.py`
- Modify: `dm/tools/tests/test_cheat_features.py` for compatibility assertions

**Interfaces:**
- Produces `classify_rows(program: dict, rows: list[dict], reviews: dict, *, platform: str) -> tuple[list[dict], list[dict]]` returning `(records, rejected)` where each record contains `id`, `label`, `ordinal`, `backend`, `status`, `reason`, exact identity, source digest, operations, dependencies and conflicts.
- Produces `audit_summary(records: list[dict]) -> dict` with measured counts by platform/status.
- Consumes existing `cheat_features.read_txt`, `cheat_features.prepare/resolve` records and `cheat_switch.catalog` rows; preserve their stable IDs and source order.

- [ ] **Step 1: Write failing tests** for data rows classified as `ios-runtime-ready`, Mac code rows classified independently, malformed rows as `unsupported-static`, and every source row represented once in the report.
- [ ] **Step 2: Run focused tests and verify failure** with `python3 -m unittest dm.tools.tests.test_cheat_ir -v` (or repository’s established test invocation); expected missing IR module/API failures.
- [ ] **Step 3: Implement `cheat_ir.py`** with explicit status constants, exact identity checks, operation normalization (`data_write`/`instruction_replace`/unknown), and refusal reasons. Do not make `pending-test` executable by default; leave package policy to Task 3.
- [ ] **Step 4: Integrate classification** at the orchestration boundary without changing current manifest output for existing data-only and switch-only packages.
- [ ] **Step 5: Run focused and existing cheat feature tests**; expected all pass and reports contain no duplicate/missing source ordinal.
- [ ] **Step 6: Commit** `feat: add auditable cheat intermediate representation`.

### Task 2: Implement the static instruction-replacement build backend

**Files:**
- Create: `dm/tools/cheat_build_patch.py`
- Modify: `dm/tools/cheat_switch.py:103-120` to accept generated descriptors through the existing descriptor format
- Modify: `dm/tools/patch_nso.py` only at the existing CHEAT_SWITCH integration point needed to install generated sites/state selectors
- Create: `dm/tools/tests/test_cheat_build_patch.py`
- Extend: `dm/tools/tests/test_cheat_switch.py`

**Interfaces:**
- Produces `build_instruction_switch(ir_record: dict, module_path: Path, output_dir: Path, *, selected_sites: set[tuple[str, int]] | None = None) -> dict` returning a descriptor with `feature_id`, exact identities, selector, sites, expected words, replacement words and payload digest, or raising a typed refusal converted to an audit reason.
- Produces `validate_instruction_sites(ir_record: dict, module: object, occupied: set[tuple[str, int]]) -> tuple[bool, str]`.
- Consumes Task 1 `instruction_replace` IR and existing rewriter changed/moved metadata; emits only pre-signing descriptors.

- [ ] **Step 1: Write failing synthetic-NSO tests** for exact expected-word success, BID mismatch, text/data-region refusal, changed-word refusal, overlap conflict, and unsupported multi-instruction/control-flow preservation.
- [ ] **Step 2: Run focused tests and verify failure** with `python3 -m unittest dm.tools.tests.test_cheat_build_patch -v`.
- [ ] **Step 3: Implement site validation** using existing NSO/rewriter helpers: alignment, executable text, exact original words, selected patch overlap, branch range and descriptor identity; fail closed with stable reasons.
- [ ] **Step 4: Implement the minimal switch emitter** by reusing existing `CHEAT_SWITCHES`/selector allocation primitives. Generate disabled original and enabled replacement paths at build time; do not emit a runtime code write or invent trampoline allocation.
- [ ] **Step 5: Add descriptor/package audit assertions** so generated descriptors require exact title/main/module IDs and payload digest.
- [ ] **Step 6: Run focused switch, rewriter, package-check and NSO tests**; expected existing descriptors remain byte-compatible and new safety tests pass.
- [ ] **Step 7: Commit** `feat: add static instruction replacement cheat backend`.

### Task 3: Add audit reports and candidate/production packaging policy

**Files:**
- Modify: `dm/tools/cheat_orchestration.py:22-64` to write a complete audit report and apply package mode
- Modify: `dm/tools/cheat_features.py:269-343` only where status/reason data must flow into retained/rejected results
- Modify: `dm/tools/cheat_package_check.py` to reject pending iOS build patches in production mode and validate candidate markers
- Create: `dm/tools/tests/test_cheat_audit_packaging.py`
- Modify: `docs/reference/cheats.md:246-263` to document the measured status model and release gate

**Interfaces:**
- Produces `write_cheat_audit(path: Path, program: dict, records: list[dict], summary: dict) -> Path` with one row per source record and JSON schema version.
- Produces `filter_package_records(records: list[dict], *, platform: str, package_mode: str) -> tuple[list[dict], list[dict]]`; `package_mode` is `development`, `candidate`, or `production`.
- Consumes Task 1/2 statuses and keeps manifest rows limited to executable retained features.

- [ ] **Step 1: Write failing tests** for complete report coverage, candidate retention/marker of `ios-build-patch-pending-test`, production exclusion, and preservation of unsupported reasons outside the manifest.
- [ ] **Step 2: Run focused tests and verify failure** with `python3 -m unittest dm.tools.tests.test_cheat_audit_packaging -v`.
- [ ] **Step 3: Implement report serialization and package filtering**; production rejects pending-test, unsupported and conflict payloads, while candidate may retain pending-test only with an explicit report/notes marker.
- [ ] **Step 4: Run package checks** on empty, TXT-only, switch-only, mixed and pending-test fixtures; ensure no backend labels/reasons enter the normal feature manifest/UI payload.
- [ ] **Step 5: Update the cheat reference** with the status definitions, candidate/production rule and exact evidence requirements.
- [ ] **Step 6: Run all cheat/package tests** and commit `feat: add cheat coverage audit and release gate`.

### Task 4: Run the Pokémon Violet 4.0.0 65-row pilot

**Files:**
- Create: `dm/tools/tests/test_violet_cheat_audit.py`
- Create: `docs/reports/cheats/01008F6008C5E000-709bfd6611529864-v4.0.0.md`
- Modify: `dm/games/01008F6008C5E000/patches.py` only for reviewed, exact-build generated switch definitions
- Modify: `dm/games/01008F6008C5E000/README.md` to link the measured audit and validation status

**Interfaces:**
- Consumes title `01008F6008C5E000`, main BID `709bfd66115298640155fcc4979dba15`, the exact 4.0.0 TXT and extracted modules from the existing Violet work directory.
- Produces a report with 65 unique source ordinals, measured Mac/iOS status counts, retained feature IDs, generated descriptors, refusal reasons and pending-test markers.

- [x] **Step 1: Add a fixture/assertion test** that the pilot report has exactly 65 rows, unique ordinals/IDs, and totals equal row count.
- [x] **Step 2: Run the audit against the actual extracted Violet 4.0.0 main/modules** without packaging or device installation; record static evidence and generated descriptor hashes.
- [x] **Step 3: Review every generated instruction replacement** against disassembly, expected words, changed/moved ranges and disabled path; mark behavior-unverified rows pending-test rather than ready.
- [x] **Step 4: Update Violet profile only for individually reviewed exact-build switches**; do not add guessed descriptors or labels. (No profile switch was promoted.)
- [x] **Step 5: Run candidate package build/audit and verify `cheat_package_check.py`; do not call it a production release until device behavior and disabled restoration are verified.** Built an unsigned iOS candidate IPA externally and verified the extracted app in strict candidate mode (`txt=0 switches=1`, exact BID). The package audit contains 4 runtime inputs, not all 65 static TOML audit rows; the 65-row source coverage is separately asserted by `test_violet_cheat_audit.py`. This proves package-policy integration for the single pending switch, not runtime behavior or full 65-row package inclusion.
- [ ] **Step 6: Run the required regression slice and commit `feat: audit Violet 4.0.0 cheat coverage`.** `scripts/regress.py impact HEAD --all` completed with exit 0. It reports 0 mapped affected games and 4 unmapped changes (`dm/tools/cheat_build_patch.py`, `dm/tools/cheat_switch.py` among them). A gameplay regression slice was not possible because the configured NSP root lacks the required direct `<game>/*_build/tools/dmhost` inputs, and the worktree snapshot also has unrelated untracked `trees/` directories that trigger `IsADirectoryError` at `scripts/regress.py:250`. This is impact evidence, not gameplay execution.

### Task 5: Full verification and handoff

**Files:**
- Modify: `docs/superpowers/plans/2026-12-30-unified-cheat-build-patch.md` checkboxes only
- Modify: `docs/reference/cheats.md` or Violet note only if verification reveals a documented correction

- [x] **Step 1: Run focused tests for IR, build patch, packaging and Violet audit.** Fresh run on 2026-12-30: all 114 tests passed (anchor, package checker, feature catalog, switch emitter, IR, audit/package, build patch, Violet report).
- [x] **Step 2: Run feature, package and relevant rewriter checks.** The full focused suite above includes `test_cheat_features.py`, `test_cheat_package_check.py`, `test_cheat_anchor.py` and `test_cheat_switch.py`. A generated candidate IPA was extracted and strict candidate package check passed (`build=709BFD6611529864 mode=strict txt=0 switches=1`); this is policy/inventory evidence, not device behavior. Candidate runtime report had 4 inputs, while the separately tested static source audit has 65 rows; do not conflate these.
- [ ] **Step 3: Run `scripts/regress.py check --games` for the five games most likely reached by rewriter/host changes; record the report and any narrow failures.** A valid five-game gameplay slice could not be executed. An isolated scratch run with `core.excludesFile` successfully avoided the unrelated `trees/` snapshot collision and discovered only Pokémon Violet `01008F6008C5E000` and Final Fantasy X/X-2 `0100FE500D0CA000`, both `route: no`. The requested other three IDs had no Mac build under the available roots, so `regress.py check --quick --games 01008F6008C5E000,0100FE500D0CA000,010015100B514000,01007EF00011E000,0100F2C0115B6000` exited 2 before shader comparison or game runs. `regress.py impact HEAD --all` completed successfully with 0 mapped affected games, 4 unmapped changes and 773 unknown games. This limitation is recorded and does not count as gameplay regression evidence.
- [x] **Step 4: Review final diff for exact-build gates, no runtime iOS text writes, no silent rows, no user-data TXT fallback, and no accidental production inclusion of pending-test.**
- [x] **Step 5: Present the design, plan, measured Violet coverage report and candidate-package verification; leave production release explicitly blocked until the required device evidence exists.**
