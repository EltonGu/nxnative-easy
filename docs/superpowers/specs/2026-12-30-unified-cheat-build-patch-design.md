# Unified Cheat IR and iOS Build-Time Patch Design

## Intent

Increase useful cheat coverage without weakening iOS code-signing safety. The current release flow already parses ordinary Atmosphère TXT programs and packages validated `data_vm` features, while trusted game profiles can emit pre-signed `CHEAT_SWITCH` descriptors. The missing step is a small intermediate representation (IR) and converter that can classify every source row, preserve Mac coverage, and turn only statically provable instruction replacements into iOS build-time features.

The immediate pilot is Pokémon Violet title `01008F6008C5E000`, version 4.0.0, main build `709bfd66115298640155fcc4979dba15`. The pilot must audit all 65 source rows; it must report retained, convertible-but-unverified, platform-only, and unsupported rows rather than silently dropping them.

## Goals

- Normalize each source TXT row into an auditable Cheat IR record with stable identity, exact title/build/module identity, source digest, operations, conditions and evidence.
- Keep Mac and iOS backend decisions independent: Mac may retain supported runtime code writes; iOS may retain data-runtime rows and exact-build pre-signed switches.
- Add a minimal iOS build-time converter for **static AArch64 instruction replacement** only:
  - verify exact module/build and expected original words;
  - preserve the original path when disabled;
  - emit an enabled replacement path selected by a writable feature state byte;
  - never write executable pages at runtime.
- Produce explicit per-row statuses and reasons, including rows that are structurally valid but awaiting device behavior validation.
- Generate an audit report and coverage counts for all 65 Violet rows, and feed retained features into the existing manifest/package audit.
- Preserve the existing data-cheat parser, UI toggle behavior, preferences, exact-build gates and release package checks.

## Non-goals and anti-goals

- No arbitrary ASM-to-patch compiler in the first slice.
- No automatic code-cave/trampoline allocation, dynamic code injection, runtime `__TEXT` writes, or patching unknown modules.
- No label-based equivalence between TXT and built-in switches.
- No silent exclusion, optimistic “ready” status without evidence, or treating device testing as a substitute for static identity checks.
- No broad rewrite of the existing host VM or iOS UI.

## Constraints and safety contract

- iOS runtime cannot modify signed code pages. Code effects are allowed only when emitted before signing by `patch_nso.py`; runtime state changes only a writable selector byte/state slot.
- A source row is eligible only for its exact title ID, full main build ID and applicable full module build IDs. Release packaging never enables `DM_CHEATS_ANY_BUILD=1`.
- A patch site must have an exact module, offset, expected original instruction word(s), instruction boundaries, replacement words, alignment and a known writable selector allocation. The converter must fail closed if any expected word differs.
- Disabled execution must be the original instruction/path, not a runtime restoration write. Registers, stack pointer, NZCV flags, return address, calling convention and PC-relative assumptions must be preserved or the row is rejected in this slice.
- Existing rewriter relocation/changed-word data and other cheat sites must be checked for overlap. Conflicts are explicit and block the affected combination.
- Ordinary data rows still require the existing executor, writable-region, width/alignment, pointer/structure and exact-build evidence checks.

## Approaches considered

1. **Extend `cheat_features.py` directly.** Smallest patch, but parser, evidence, patch generation and platform policy remain coupled and future support becomes harder to reason about.
2. **Lightweight Cheat IR with separate backends (chosen).** Keep current TXT/data path, normalize all rows into a small auditable model, and add a narrow build-patch backend. This gives immediate coverage accounting and a stable seam for future features without attempting a risky full rewrite.
3. **Full dual-backend rewrite now.** It could model arbitrary conditions, caves and conflicts, but is too broad before the Violet audit establishes which forms are common and safely convertible.

## IR

The first IR is a JSON-serializable Python structure, not a new external dependency:

```text
FeatureIR {
  id, label, category, ordinal,
  title_id, main_build_id, modules[],
  source: {resource, source_sha256, raw},
  operations: [
    {kind: data_write|instruction_replace|branch|cave,
     module, offset, width, expected_words?, replacement_words?,
     region, conditions?, key_trigger?}
  ],
  evidence: {segment, disassembly, structure, lifetime, failure, checked_by},
  backends: {mac, ios_runtime, ios_build_patch},
  status, reason, requires[], conflicts[]
}
```

Only `data_write` and `instruction_replace` are implemented in this slice. Other operation kinds may be recorded by the audit parser but resolve to `unsupported-static` with a precise reason.

## Status model and platform routing

Each row receives one primary status per platform and a reason:

- `ios-runtime-ready`: data VM row passes exact-build and writable-data evidence.
- `ios-build-patch-ready`: static patch generated and all static gates pass.
- `ios-build-patch-pending-test`: static patch generated, but matching-build behavior has not yet been device-tested.
- `mac-runtime-ready`: Mac executor and changed-word checks pass.
- `mac-only`: Mac is supported, while no iOS backend is proven.
- `unsupported-static`: source/target/control-flow/evidence cannot be proven.
- `unsupported-platform`: requires runtime signed-code modification, dynamic injection, host memory, or another forbidden mechanism.
- `conflict`: overlaps or has an unresolvable selector/feature conflict.

`pending-test` is allowed in a development/candidate package only, and must be visibly marked as awaiting matching-build device validation in the build report and candidate notes. A production/release package must exclude every `ios-build-patch-pending-test` row until matching-version behavior and disabled-state restoration have been verified. `unsupported-*` and `conflict` are excluded from that platform's executable payload and remain in the audit report. Mac is not subject to this iOS pending-test release gate, but still requires its own static backend checks.

## Build-patch generation

For each eligible `instruction_replace` row:

1. Load the exact original NSO/module and verify title/build/module identity.
2. Verify every site is aligned, inside executable text, unchanged from `expected_words`, and not in a rewriter-changed/moved range or another selected patch.
3. Allocate a stable writable selector/state slot through the existing rewriter state-page mechanism; never place state in code.
4. Emit both paths at build time: disabled executes the saved original instruction sequence; enabled executes the replacement sequence. Preserve any overwritten instructions and required branch/return semantics.
5. Emit a descriptor consumed by the existing `CHEAT_SWITCH` manifest path, including feature ID, exact identities, sites, selector slot and payload digest.
6. Run static checks for instruction count, branch range/alignment, register/stack/NZCV/ABI preservation, overlap and descriptor identity. Any failed check yields an explicit refusal.

The first implementation should reuse existing `patch_nso.py` patch primitives and `CHEAT_SWITCHES` descriptors rather than inventing a second binary rewriter. If the existing primitives cannot express a site without a cave/trampoline, classify it as pending future capability, not as a guessed patch.

## Audit and packaging outputs

Add a pilot audit command/report (reusing existing orchestration where possible) that records for every Violet row:

- source ordinal, stable feature ID and label;
- operation classification and exact identity;
- Mac status and iOS status;
- backend, evidence references and refusal/conflict reason;
- whether it is retained in the manifest or only reported;
- totals by status and platform.

The manifest continues to contain only executable retained features. The report is build/diagnostic output and is not shown as backend labels or reasons in the normal panel. `cheat_package_check.py` must validate retained descriptors, exact IDs, payloads, fixups and no extra resources. Existing `dm/cheat_features.json`, `.enabled` and `.values` behavior remains compatible.

## Violet 4.0.0 acceptance criteria

- All 65 source rows appear exactly once in the audit report; no row disappears silently.
- Every retained iOS row has either ordinary data evidence or a generated exact-build switch descriptor.
- Every generated build patch passes static identity, expected-word, overlap and selector checks; no runtime code write is emitted.
- Mac classification is independent of iOS and does not apply the iOS signed-code gate.
- Reported counts are measured, not target estimates; rows awaiting device testing are distinguished from unsupported rows.
- Existing cheat feature, package-check, patch/rewrite and release tests remain green, plus focused tests for IR classification, static replacement gates, conflicts, status serialization and the 65-row audit.

## Open builder decisions

The builder may choose concrete JSON field names, module integration points and test fixtures, provided the safety contract, statuses and acceptance criteria above remain unchanged. The first slice may use synthetic NSOs for unit tests and the actual Violet main for the pilot; it must not require user-device signing or installation.
