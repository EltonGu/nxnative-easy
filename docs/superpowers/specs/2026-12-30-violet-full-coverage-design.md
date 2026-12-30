# Violet Full Cheat Coverage Design

## Framework objective and normal build contract

The primary deliverable is a reusable cheat adaptation framework integrated into the established game build, cheat and delivery rules. A user request to build a game invokes the normal `scripts/build_ipa_from_nsp.py` entry point. The agent locates exact-build cheat sources, applies existing reviewed recipes, analyzes uncovered operations, extends generic mechanisms where necessary, validates emitted code and state, and produces the prescribed Mac/iOS deliverables with matching manuals. Adaptation results persist in exact-build game profiles for subsequent builds.

Generic decoding, relocation, variant dispatch, dependency resolution, audit and packaging belong in shared tooling. Exact addresses, expected instructions, semantic hook reviews and parameter layouts belong in game/build recipes. Unknown operations create actionable adaptation work with source provenance and precise evidence requirements. A parser refusal alone does not finish a requested full build. Source defects require correction against the actual binary and preserved evidence.

Candidate mode must be available through the normal CLI, carried through every program and rebuild stage, with visible candidate notes and production evidence gates preserved. Temporary external wrappers cannot be the operational entry point. The agent execution rules must describe discovery, automatic reuse, uncovered-type analysis, validation, provenance and final package coverage. Framework acceptance requires both normal-entry integration and a complete first-game case.

## First-game acceptance

Deliver all 64 gameplay features represented by the exact Violet 4.0.0 source, together with a safe reset action, in Mac and unsigned iOS candidate packages. Every source ordinal must map to a reachable feature, mutually exclusive option, or reset action. An unresolved ordinal keeps full delivery incomplete. Source section markers are structural. Candidate behavior remains explicitly unverified until tested.

The user reaffirmed full coverage after the earlier single-switch pilot failed their delivery expectation. The existing pilot design limited implementation to one instruction and is insufficient for this objective.

## Existing approach and extension

Continue the chosen pre-signing build backend and existing UI, immutable manifests, exact identities and preference store. Compile each guest code site once, with all reviewed variants and an original fallback. Host writes only RW/NX state. Existing boolean descriptors remain compatible for other games.

Raw runtime code writes cannot express the iOS path. Independent boolean patch emitters cannot own the same code site. A per-site variant dispatcher plus feature-level state resolution permits candy, nature and ability options while retaining source provenance.

## Scope

- Exact title `01008F6008C5E000`, main/module identity `709bfd66115298640155fcc4979dba15`.
- 65 substantive source records comprise 64 gameplay rows and one global restore.
- Candy multipliers and natures become mutually exclusive options with a separate original state. Original nature is distinct from Hardy.
- Multi-site features use one selector. All disabled paths execute actual extracted originals.
- Conditional branches, calls and caves require relocation with explicit guest targets and preserved SP/LR/NZCV semantics.
- Battle and item cave paths use rewriter-owned signed executable space. Cave chaining into other hooks remains intentional.
- Encounter species/form/item/level literals move to typed RW/NX state. The raw default-form write at `0343FC20` corrupts a PLT entry and must be replaced by the intended form operation. The source hook `00DEF3A0` overwrites seed setup. `00DEF3B0` is a rebase candidate that requires stack/entry-path verification.
- Speed uses reviewed data execution at `03C2FBB0` with one ownership policy for FPS EMU and game-speed changes. Source button transitions and baseline restoration require explicit tests.
- Global restore resets verified feature state. Four raw restore words differ from this build, so replaying the source restore is invalid.

## State and code architecture

First extend the pure code emitter with `variant_trampoline(off, entry, selector, original, variants)` where selector zero and unknown values execute original and positive values select ordered replacements. The dispatcher saves scratch registers, tests bits without altering NZCV and restores SP before any guest instruction. Every variant shares the same original guest continuation. Initial supported instructions are validated position-independent straight-line words. Dedicated later lowering handles branches, calls and cave exits.

Then extend authoring, plan selection, descriptors and host publication as one coordinated change. Stable feature IDs map to group choices and dependencies. Resolve mutually exclusive selections before publishing selector values. Validate identity, descriptor/code hashes, state allocation and every selected site's emission. No selected feature may be silently omitted.

Multi-site changes require defined state consistency at gameplay event boundaries. Atomic byte stores alone do not establish an operation snapshot. Candidate tests must exercise transitions as well as steady state.

## Work sequence

1. Implement/test pure variant dispatch and shared-site ownership, preserving boolean behavior.
2. Integrate descriptor/manifest/state representation and expand capacity beyond the current 32 switches where needed.
3. Implement reviewed multi-site straight-line families and map candy, all natures, IVs, Destiny Knot and camera.
4. Add branch/call lowering, then shiny, ability, evolution, egg and capture families.
5. Relocate battle/item caves and correct encounter hook and typed parameters.
6. Integrate speed/FPS, reset, coverage manifest and localized names.
7. Build fresh Mac/iOS candidate artifacts, strict-check their actual contents and deliver with full per-feature test checklist.

## Verification

Pure emitted AArch64 paths must be tested for each selector, invalid fallback, exact SP, register and NZCV behavior. Branch/call cases require taken/untaken paths, LR and return-PC checks. Native host tests cover mutual exclusion, persistence, master/safe/reset and unload/reload. Package tests check exact title/build, image/fixups/manifest agreement and complete coverage. Actual gameplay evidence is recorded separately from static and synthetic tests. Full delivery remains open while any source functionality lacks implementation or a usable candidate package.
