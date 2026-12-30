# Unified Cheat Feature Design

## Intent

Unify ordinary Atmosphère TXT cheats and build-time `CHEAT_SWITCH` entries into one user-facing and release-facing Feature flow. The iOS and Mac panels continue to show one row per usable effect, while the implementation keeps separate execution backends for runtime data VM programs and precompiled signed paths.

## Goals

- Give both cheat sources one identity: feature ID, label, title ID, main build ID, module build ID, category and validation result.
- Generate a platform-aware Feature manifest during packaging.
- Exclude features known to be unusable on the target platform before they reach the user-facing list.
- Keep the existing panel interaction, master switch and saved enabled state.
- Record backend, build identity, inclusion/exclusion and reasons in build and diagnostic logs only.
- Audit external TXT payloads and built-in switch descriptors through one packaging workflow.

## Non-goals

- Automatically convert arbitrary ASM TXT cheats into `CHEAT_SWITCH` entries.
- Allow runtime writes to signed iOS code pages.
- Add backend labels, diagnostic details or new controls to the user-facing panel.
- Treat a runtime waiting state (null pointer, unopened heap, unmet condition or absent scene object) as a build-time exclusion.

## Constraints

- `data_vm` executes validated ordinary TXT cheats. iOS accepts only data writes supported by the host executor; Mac may have its existing writable-alias code-write capability.
- `precompiled_switch` is emitted by `patch_nso.py` before signing. Runtime selection changes a writable selector byte; it does not inject or rewrite code.
- Every feature is exact-build scoped. Built-in switches additionally require exact title ID, main build ID and module build ID.
- iOS signed code pages remain immutable at runtime. `DM_CHEATS_ANY_BUILD=1` is never allowed for release packaging.
- Existing `.enabled` state and the current `dm_cheat*` UI remain compatible unless a migration is explicitly required.

## Approaches

1. **Keep separate TXT and built-in paths everywhere.** This preserves current code but duplicates identity, filtering, UI and release audit logic and can show duplicate effects.
2. **Force both sources through one runtime representation.** This would make code-path effects unsafe or impossible on iOS and cannot express the pre-signing validation needed by `CHEAT_SWITCH`.
3. **Use one Feature model and manifest with separate backends (chosen).** Normalize both sources into one build-time manifest, apply platform validation and deduplication once, keep `data_vm` and `precompiled_switch` execution backends, and expose only included features to the panel. This removes duplicate user experience without weakening platform safety.

## Design

### Build pipeline

```text
TXT / CHEAT_SWITCH definitions
        -> parse and normalize Feature identity
        -> validate exact build and backend payload
        -> evaluate Mac/iOS platform capability
        -> deduplicate and resolve conflicts
        -> emit feature manifest and audit report
        -> package only platform-included payloads
        -> initialize the existing panel from included features
```

The manifest contains only included features. A separate build report records exclusions. Exclusions never reach the user-facing list. The build log and diagnostic report retain the feature ID, backend, build identity and exclusion reason.

### Feature identity and backend

Each normalized feature has:

- `id`, `label`, `category`
- `title_id`, `main_build_id`, and optional `module_build_id`
- `backend`: `data_vm` or `precompiled_switch`
- platform inclusion (`mac`, `ios`)
- validation status and reason
- backend payload reference

`data_vm` retains the TXT program and its ordinary parser/executor checks. `precompiled_switch` retains the validated `CHEAT_SWITCH` descriptor and patched-module relationship. Only explicit effect mappings establish equivalence, never label similarity. Collapse identical bindings; conflicting payloads fail the audit rather than producing two panel rows.

### Platform filtering

Exclude before packaging when the target platform cannot support the feature: runtime code writes or injection on iOS, unsupported opcodes, invalid or cross-build addresses, non-writable data targets, incomplete pointer/structure evidence, invalid switch sites, descriptor mismatch, selector allocation failure or backend conflict. A feature that may temporarily have no effect at runtime remains included when its build-time validation is sound.

### Runtime and UI

The runtime loads only the included manifest entries. The existing panel receives one row per feature, keeps the current label/toggle/master-switch behavior, and does not display backend names, the `Built-in` section, disabled placeholders or diagnostic reasons. Runtime logs may identify `feature_id`, backend, build identities, status and dynamic waiting/no-effect information. The master switch operates only on included features.

### Release inputs and packaging

For iOS releases, load executable cheat definitions only from audited bundle resources bound to the manifest. Preserve existing `Documents/cheats` files without overwriting them. Never list or execute player-added or modified TXT, including a same-name copy on reload. Mutable preferences may select approved features or supply validated parameter values only. Missing or invalid release metadata must not trigger a raw TXT fallback. Keep the game playable without cheats. This restriction does not change Mac user imports.

Emit `dm/cheat_features.json` (schema version 1) in each program's resource directory, even for an empty or switch-only list. Normalize before rewriting; preserve TXT order, master dependencies, pairs and metadata. Reject dependent entries when required inputs are excluded. Resolve switch eligibility before emitting code. Represent module bindings as an explicit list of full module IDs and payload references. Verify the final package against the manifest, fixups and reviewed per-feature evidence; the existing filename and descriptor checks alone are insufficient. Block delivery on a mismatch.

### Saved state: strict build isolation

Keep `.enabled` and `.values` as preference files, preserving legacy name ordinals and switch keys. Scope activation by title ID, full main build ID, applicable module build IDs and stable feature ID. The short filename BID is not sufficient proof. Restore only unambiguous exact matches with retained app data, including host-only updates and same-build reinstalls. Preserve unmatched files without applying them. Do not carry toggles or parameter overrides across builds, even for the same source or feature ID. New features and first use of a different build start off. Keep the global master as a gate, not an instruction to enable new features.

### Acceptance checks

- With retained preferences, a host update restores the same feature; a different main or bound module build does not. Test matching short BID prefixes and duplicate names.
- Adding or editing a Documents TXT on iOS cannot change the release list or behavior at launch or reload. A missing manifest never activates loose files.
- Verify empty, TXT-only, switch-only and mixed packages. No excluded row, backend label or exclusion reason reaches the panel. A waiting feature remains selectable.
