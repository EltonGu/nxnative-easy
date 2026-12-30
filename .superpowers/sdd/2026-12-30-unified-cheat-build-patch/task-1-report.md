# Task 1 report: auditable cheat intermediate representation

## Changed files

- `dm/tools/cheat_ir.py`: new normalized IR classifier and audit summary.
- `dm/tools/cheat_features.py`: `prepare` now computes private IR records and rejected rows after legacy resolution; existing manifest fields remain unchanged.
- `dm/tools/cheat_orchestration.py`: release result now includes an additive `audit` summary; generated manifest shape is unchanged.
- `dm/tools/tests/test_cheat_ir.py`: focused tests for iOS runtime-ready data, Mac code classification, fail-closed malformed rows, unknown operations, and complete source accounting.

## API behavior

`classify_rows(program, rows, reviews, *, platform)` returns `(records, rejected)`. Each IR item has stable `id`, source `ordinal`, label, backend, platform, explicit status/reason, exact title/main identity and bindings, source digest, normalized operations, dependencies, conflicts, and source key. Existing resolver admission and exact identity checks remain authoritative. Accepted iOS data is `ios-runtime-ready`; accepted Mac data is `mac-data-ready`; reviewed Mac code targets are `mac-code-ready`. Rows not admitted or with unknown operations are represented exactly once as `unsupported-static` with a refusal reason.

Operations normalize data VM operations to `data_write` and reviewed code operations to `instruction_replace`; unknown operations fail closed. `audit_summary` reports total rows and counts by status and platform. No `pending-test` status is executable or selected by this layer.

## Tests

- `PYTHONPATH=dm/tools:dm/tools/tests python3 -m unittest dm.tools.tests.test_cheat_ir dm.tools.tests.test_cheat_features dm.tools.tests.test_cheat_package_check -v`: 35 tests passed.
- `PYTHONPATH=dm/tools:dm/tools/tests python3 -m unittest dm.tools.tests.test_cheat_switch dm.tools.tests.test_cheat_ir dm.tools.tests.test_cheat_features dm.tools.tests.test_cheat_package_check -q`: 50 tests passed.

## Concerns

The orchestration audit is returned in the Python release result and is not inserted into `cheat_features.json`, preserving the existing data VM manifest contract. The broader orchestration test requires `build_ipa_from_nsp` import setup when run directly without the repository's usual test path configuration; this is an invocation environment issue, not a failure in the focused cheat suite.

## Fix round 1

Applied reviewer findings: duplicate source keys and stable IDs now fail closed with one rejected IR item per source row; load and compare operations remain explicitly named instead of being converted to `data_write`; mixed code/data targets are rejected, and code classification is derived from the reviewed target kind per row; orchestration returns both `audit` and complete `audit_records`; `audit_summary` now includes `by_platform_status` joint counts; tests cover duplicate rows, duplicate IDs, identity mismatch, mixed targets, and operation preservation.

Verification command: `PYTHONPATH=dm/tools:dm/tools/tests python3 -m unittest dm.tools.tests.test_cheat_ir dm.tools.tests.test_cheat_features dm.tools.tests.test_cheat_package_check -q` → 39 tests passed.
