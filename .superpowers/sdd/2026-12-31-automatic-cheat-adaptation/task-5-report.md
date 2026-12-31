# Task 5 — automatic cheat adaptation verification

Both selected input directories were present under `/Volumes/zt512/switch_workspace`. Neither had an extracted work tree. I ran `discover_sources`, `stage_matching_source` and iOS production `prepare_release_features` with real TXT inputs in temporary work directories, using minimal NSO header fixtures populated from the matching highest-version split IPA manifest module IDs. The probe stopped at or before rewrite. This verifies preparation and policy, not fresh extraction, packaging or gameplay.

- `14908_皮克敏3：豪华版 [版本1.1.3]`, update 1.2.0, title `0100F4C009322000`: `source_present=true files=1 discovered=12 excluded=12 retained=0`. Exact `D467F5AD367BBEE8` staged byte-for-byte. The audit records 10 effects missing review or stable ID and 2 unknown operations. Production reached rewrite with no retained effects; full adaptation remains open.
- `13766_皮克敏4 [版本1.1.0]`, update 1.1.1, title `0100B7C00933A000`: `source_present=true files=1 discovered=1 version_mismatch=1 retained=0`. Source `999AAC4CC07E36BC` does not match final `060F827BD2B38703`. No TXT staged. Production blocked on pending ordinal 1 before rewrite; migration and exact-build review required.
- No-cheat integration fixture: `source_present=false discovered=0 source_count=0`; production coverage accepted `features=[]`. Added explicit inventory flag and empty-effects assertions.

Checks: integration 4/4 passed; `PYTHONPATH=dm/tools:dm/tools/tests python3 -m unittest discover -s dm/tools/tests -p 'test_cheat*.py'` ran 223 (222 passed, 1 skipped); `python3 dm/tools/tests/test_docs.py` passed 10/10; `git diff --check` passed. Existing unrelated worktree changes excluded.
