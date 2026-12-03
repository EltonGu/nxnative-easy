# 上游整合评估报告 — releases/v1.38.2

生成于 2026-12-03。上游 `seedds/nxnative` 从当前 pin `e8ac733c` 到最新 `d0f04989`（864 个提交）。本报告只做评估与冲突清单，**未最终合并**。

## 结论速览

| 项 | 值 |
|---|---|
| 上游提交数 | 864 |
| 上游改动文件 | 3098（新增 907 / 删除 1563 / 修改 628） |
| 与本地 Easy 潜在冲突 | 192 个（both-modified 86 / add-add 105 / local-mod-upstream-del 1） |
| 其中非游戏 profile 的代码/脚本冲突 | 83 个 |

## 整合方法与本机约束

- **本机无法直接 `git fetch` 上游**：`github.com` 的 git smart-HTTP（fetch/ls-remote）在本机网络下持续被 reset/超时；`api.github.com` 的 REST API 正常。因此本次评估用 REST API 取上游 `e8ac733c` 与 `d0f04989` 的递归树（blob sha），与本地工作区文件 sha 比对，得出"上游改过 ∩ 本地也改过"的真实潜在冲突集——这与 `git merge` 的冲突集一致（三方比较的共同祖先正是 pin `e8ac733c`）。
- **真正落地合并需要一个能 `git fetch seedds/nxnative` 的环境**（正常网络或已 fetch 好的仓库）。落地的标准流程见 [07-upstream-maintenance.md](agents/07-upstream-maintenance.md)：`sync_upstream.py --merge-main --output <外部目录>` 建候选 → 解冲突 → 保留 Easy 的 frontend/存档/身份/触屏配置等 → 跑 `sync_game_catalog.py --check` 与 host/GPU/shader 校验。

## 建议的冲突处理策略

- **dm/games 的 105 个 add/add（双方都新增的同名 profile）**：多为上游后续对已同步游戏的更新。机械处理：取上游新版 `game.tsv` 与着色器表，**保留 Easy 的 README 说明与需要时 Easy 特有的 profile 键**；逐一核对 build 行与 `patches.py`。
- **both-modified 的 86 个（代码/脚本/docs）**：逐文件三方合并。优先级：保留 Easy 前端/存档/身份/触屏/打包逻辑，吸收上游的渲染、翻译链、host、工具改进。高风险项：
  - `dm/tools/lint_python_baseline.tsv`、`dm/tools/lint_c_baseline.tsv`、`dm/tools/impact_map.tsv`、`docs/env_switches.tsv`：**由工具重新生成**，不要手工合并（合并后跑对应生成器覆盖）。
  - `.github/workflows/tests.yml`、`dm/host/Makefile`、`dm/host/tests/Makefile`：合并后需重新核对测试目标与 CI 列表一致。
  - `dm/gfx/nvn/*`、`dm/gfx/gl/hle_gl.m`、`dm/host/hle_fs.c`、`dm/host/save_sync.*`：核心行为，合并后必须跑 host/GPU/shader 回归。
  - `dm/ios/*`、`dm/mac/*`、`scripts/build_ipa_from_nsp.py`、`scripts/pack_nup.py`、`scripts/regress.py`：Easy 定制最多，需逐项保留定制并吸收上游修复。
- 冲突解决后，`docs/upstream-sync.json` 的 `integrated_head` 更新为合入的上游 SHA，`desktop/engine-history.json` 与 `desktop/release.json` 随发布更新。

## 下一步（需你确认）

1. 在一个能 `git fetch seedds/nxnative` 的环境执行正式 `--merge-main` 合并（本机网络不支持，或你先把上游 fetch 进某仓库供我操作）。
2. 或：若你接受，我可以**用 API 逐文件下载上游这三类改动 + 本地三方合并**，但 3098 个文件里大量是新增游戏 profile，逐 blob 下载 864 提交的完整对象代价很高、且无法做真正的 git 历史合并，不推荐。
3. 范围收敛选项：只同步某个较近的稳定 pin（给一个上游 SHA），把 864 提交缩到更小、冲突更可控。

## 冲突按子系统

| 子系统 | 冲突数 | 性质 |
|---|---|---|
| dm/games | 109 | both-modified=3, local-add-upstream-add=105, local-mod-upstream-del=1 |
| dm/gfx | 27 | both-modified=27 |
| dm/tools | 14 | both-modified=14 |
| dm/host | 12 | both-modified=12 |
| dm/ios | 10 | both-modified=10 |
| scripts | 5 | both-modified=5 |
| dm/mac | 3 | both-modified=3 |
| docs/reference | 3 | both-modified=3 |
| .github | 1 | both-modified=1 |
| .gitignore | 1 | both-modified=1 |
| README.md | 1 | both-modified=1 |
| docs/agents | 1 | both-modified=1 |
| docs/development.md | 1 | both-modified=1 |
| docs/env_switches.tsv | 1 | both-modified=1 |
| docs/frontends.md | 1 | both-modified=1 |
| docs/playing.md | 1 | both-modified=1 |
| docs/settings.md | 1 | both-modified=1 |

## 完整冲突清单（按子系统）

### dm/games（109）

- `dm/games/01006BB00C6F0000/README.md` — both-modified
- `dm/games/0400C3F00006E000/README.md` — both-modified
- `dm/games/README.md` — both-modified
- `dm/games/0100005027A18000/README.md` — local-add-upstream-add
- `dm/games/0100005027A18000/game.tsv` — local-add-upstream-add
- `dm/games/010003F003A34000/README.md` — local-add-upstream-add
- `dm/games/010003F003A34000/game.tsv` — local-add-upstream-add
- `dm/games/010003F003A34000/patches.py` — local-add-upstream-add
- `dm/games/0100052004384000/README.md` — local-add-upstream-add
- `dm/games/0100052004384000/game.tsv` — local-add-upstream-add
- `dm/games/010006E0230AC000/README.md` — local-add-upstream-add
- `dm/games/010006E0230AC000/game.tsv` — local-add-upstream-add
- `dm/games/01000B20117B8000/README.md` — local-add-upstream-add
- `dm/games/01000B20117B8000/game.tsv` — local-add-upstream-add
- `dm/games/010016E004796000/README.md` — local-add-upstream-add
- `dm/games/010016E004796000/game.tsv` — local-add-upstream-add
- `dm/games/0100187003A36000/README.md` — local-add-upstream-add
- `dm/games/0100187003A36000/game.tsv` — local-add-upstream-add
- `dm/games/0100187003A36000/patches.py` — local-add-upstream-add
- `dm/games/010018E011D92000/README.md` — local-add-upstream-add
- `dm/games/010018E011D92000/game.tsv` — local-add-upstream-add
- `dm/games/010023301E41C000/README.md` — local-add-upstream-add
- `dm/games/010023301E41C000/game.tsv` — local-add-upstream-add
- `dm/games/010023301E41C000/gl_capture.tsv` — local-add-upstream-add
- `dm/games/010025801CEA8000/README.md` — local-add-upstream-add
- `dm/games/010025801CEA8000/game.tsv` — local-add-upstream-add
- `dm/games/01002620102C6000/README.md` — local-add-upstream-add
- `dm/games/01002620102C6000/game.tsv` — local-add-upstream-add
- `dm/games/0100354017668000/README.md` — local-add-upstream-add
- `dm/games/0100354017668000/game.tsv` — local-add-upstream-add
- `dm/games/010036F01AE9E000/README.md` — local-add-upstream-add
- `dm/games/010036F01AE9E000/game.tsv` — local-add-upstream-add
- `dm/games/01003BC0000A0000/README.md` — local-add-upstream-add
- `dm/games/01003BC0000A0000/game.tsv` — local-add-upstream-add
- `dm/games/01003F800CF5C000/README.md` — local-add-upstream-add
- `dm/games/01003F800CF5C000/game.tsv` — local-add-upstream-add
- `dm/games/01003F800CF5C000/gl_capture.tsv` — local-add-upstream-add
- `dm/games/01003F800CF5C000/patches.py` — local-add-upstream-add
- `dm/games/010049901D704000/README.md` — local-add-upstream-add
- `dm/games/010049901D704000/game.tsv` — local-add-upstream-add
- `dm/games/010055700CEA8000/README.md` — local-add-upstream-add
- `dm/games/010055700CEA8000/game.tsv` — local-add-upstream-add
- `dm/games/0100563010E0C000/README.md` — local-add-upstream-add
- `dm/games/0100563010E0C000/game.tsv` — local-add-upstream-add
- `dm/games/010065301A2E0000/README.md` — local-add-upstream-add
- `dm/games/010065301A2E0000/game.tsv` — local-add-upstream-add
- `dm/games/010069C00401A000/README.md` — local-add-upstream-add
- `dm/games/010069C00401A000/game.tsv` — local-add-upstream-add
- `dm/games/01006BD001E06000/README.md` — local-add-upstream-add
- `dm/games/01006BD001E06000/game.tsv` — local-add-upstream-add
- `dm/games/010075101EF84000/README.md` — local-add-upstream-add
- `dm/games/010075101EF84000/game.tsv` — local-add-upstream-add
- `dm/games/010075D00E8BA000/README.md` — local-add-upstream-add
- `dm/games/010075D00E8BA000/game.tsv` — local-add-upstream-add
- `dm/games/010078D000F88000/README.md` — local-add-upstream-add
- `dm/games/010078D000F88000/game.tsv` — local-add-upstream-add
- `dm/games/010078D000F88000/patches.py` — local-add-upstream-add
- `dm/games/010081A00EE62000/README.md` — local-add-upstream-add
- `dm/games/010081A00EE62000/game.tsv` — local-add-upstream-add
- `dm/games/0100921006A04000/README.md` — local-add-upstream-add
- `dm/games/0100921006A04000/game.tsv` — local-add-upstream-add
- `dm/games/010095E018944000/README.md` — local-add-upstream-add
- `dm/games/010095E018944000/game.tsv` — local-add-upstream-add
- `dm/games/0100990011866000/README.md` — local-add-upstream-add
- `dm/games/0100990011866000/game.tsv` — local-add-upstream-add
- `dm/games/01009A9012022000/README.md` — local-add-upstream-add
- `dm/games/01009A9012022000/game.tsv` — local-add-upstream-add
- `dm/games/0100A0902789A000/README.md` — local-add-upstream-add
- `dm/games/0100A0902789A000/game.tsv` — local-add-upstream-add
- `dm/games/0100A250097F0000/README.md` — local-add-upstream-add
- `dm/games/0100A250097F0000/game.tsv` — local-add-upstream-add
- `dm/games/0100AD80208A8000/README.md` — local-add-upstream-add
- `dm/games/0100AD80208A8000/game.tsv` — local-add-upstream-add
- `dm/games/0100C07018CA6000/README.md` — local-add-upstream-add
- `dm/games/0100C07018CA6000/game.tsv` — local-add-upstream-add
- `dm/games/0100C07018CA6001/README.md` — local-add-upstream-add
- `dm/games/0100C07018CA6001/game.tsv` — local-add-upstream-add
- `dm/games/0100C07018CA6002/README.md` — local-add-upstream-add
- `dm/games/0100C07018CA6002/game.tsv` — local-add-upstream-add
- `dm/games/0100CCF012E9A000/README.md` — local-add-upstream-add
- `dm/games/0100CCF012E9A000/game.tsv` — local-add-upstream-add
- `dm/games/0100CD4012DCA000/README.md` — local-add-upstream-add
- `dm/games/0100CD4012DCA000/game.tsv` — local-add-upstream-add
- `dm/games/0100CF5010FEC000/README.md` — local-add-upstream-add
- `dm/games/0100CF5010FEC000/game.tsv` — local-add-upstream-add
- `dm/games/0100D2C024D06000/README.md` — local-add-upstream-add
- `dm/games/0100D2C024D06000/game.tsv` — local-add-upstream-add
- `dm/games/0100DAE01E4C8000/README.md` — local-add-upstream-add
- `dm/games/0100DAE01E4C8000/game.tsv` — local-add-upstream-add
- `dm/games/0100DCD01525A000/README.md` — local-add-upstream-add
- `dm/games/0100DCD01525A000/game.tsv` — local-add-upstream-add
- `dm/games/0100E67012924000/README.md` — local-add-upstream-add
- `dm/games/0100E67012924000/game.tsv` — local-add-upstream-add
- `dm/games/0100E67012924000/shader_facts_manual.tsv` — local-add-upstream-add
- `dm/games/0100E870163CA000/README.md` — local-add-upstream-add
- `dm/games/0100E870163CA000/game.tsv` — local-add-upstream-add
- `dm/games/0100E910103B4000/README.md` — local-add-upstream-add
- `dm/games/0100E910103B4000/game.tsv` — local-add-upstream-add
- `dm/games/0100EA300DE6E000/README.md` — local-add-upstream-add
- `dm/games/0100EA300DE6E000/game.tsv` — local-add-upstream-add
- `dm/games/0100F9600E746000/README.md` — local-add-upstream-add
- `dm/games/0100F9600E746000/game.tsv` — local-add-upstream-add
- `dm/games/0400DDB020648000/README.md` — local-add-upstream-add
- `dm/games/0400DDB020648000/game.tsv` — local-add-upstream-add
- `dm/games/0400DDB020648000/patches.py` — local-add-upstream-add
- `dm/games/0400FF500E34A001/README.md` — local-add-upstream-add
- `dm/games/0400FF500E34A001/game.tsv` — local-add-upstream-add
- `dm/games/0400FF500E34A001/smoke.tsv` — local-add-upstream-add
- `dm/games/0400C3F00006E000/pso_manifest.tsv` — local-mod-upstream-del

### dm/gfx（27）

- `dm/gfx/gl/hle_gl.m` — both-modified
- `dm/gfx/nvn/hle_nvn.c` — both-modified
- `dm/gfx/nvn/nvn_geometry.inc` — both-modified
- `dm/gfx/nvn/nvn_mtl.m` — both-modified
- `dm/gfx/nvn/nvn_queue.inc` — both-modified
- `dm/gfx/tests/t_dlss_mfx.m` — both-modified
- `dm/gfx/tests/t_gl_imports.m` — both-modified
- `dm/gfx/tests/t_global_memory.m` — both-modified
- `dm/gfx/tests/t_initial_uncached.m` — both-modified
- `dm/gfx/tests/t_nvn.c` — both-modified
- `dm/gfx/tests/t_pfv.m` — both-modified
- `dm/gfx/tests/t_pool_chunks.m` — both-modified
- `dm/gfx/tests/t_present_crop.m` — both-modified
- `dm/gfx/tests/t_pso_archive.m` — both-modified
- `dm/gfx/tests/t_pso_bundle.m` — both-modified
- `dm/gfx/tests/t_pso_stall.m` — both-modified
- `dm/gfx/tests/t_rt_recycle.m` — both-modified
- `dm/gfx/tests/t_sparse_pool_cache.m` — both-modified
- `dm/gfx/tests/t_upload_src.m` — both-modified
- `dm/gfx/tests/t_upscaler_mfx.m` — both-modified
- `dm/gfx/tests/test_dmsh_pairs.py` — both-modified
- `dm/gfx/tests/test_dmsh_rt_compile.py` — both-modified
- `dm/gfx/tests/test_early_fragment_tests.py` — both-modified
- `dm/gfx/tests/test_sumo.py` — both-modified
- `dm/gfx/tests/test_tbdr_budget.py` — both-modified
- `dm/gfx/tests/test_vbf.py` — both-modified
- `dm/gfx/tools/tbdr_budget.py` — both-modified

### dm/tools（14）

- `dm/tools/engine_patches.py` — both-modified
- `dm/tools/impact_map.tsv` — both-modified
- `dm/tools/lint_c_baseline.tsv` — both-modified
- `dm/tools/lint_python_baseline.tsv` — both-modified
- `dm/tools/nx_extract/Program.cs` — both-modified
- `dm/tools/nx_extract_bin/nx_extract` — both-modified
- `dm/tools/tests/test_global_memory.py` — both-modified
- `dm/tools/tests/test_nso_match.py` — both-modified
- `dm/tools/tests/test_nsp_incremental.py` — both-modified
- `dm/tools/tests/test_nsp_mac.py` — both-modified
- `dm/tools/tests/test_nsp_mac_app.py` — both-modified
- `dm/tools/tests/test_nsp_nup.py` — both-modified
- `dm/tools/tests/test_regress.py` — both-modified
- `dm/tools/tests/test_uepak_iostore.py` — both-modified

### dm/host（12）

- `dm/host/Makefile` — both-modified
- `dm/host/front_mac.m` — both-modified
- `dm/host/hle_fs.c` — both-modified
- `dm/host/hle_misc.c` — both-modified
- `dm/host/save_sync.c` — both-modified
- `dm/host/save_sync.h` — both-modified
- `dm/host/tests/Makefile` — both-modified
- `dm/host/tests/t_audio_device.c` — both-modified
- `dm/host/tests/t_fs.c` — both-modified
- `dm/host/tests/t_fs_directory.c` — both-modified
- `dm/host/tests/t_save_sync.c` — both-modified
- `dm/host/tests/t_save_sync_metadata.c` — both-modified

### dm/ios（10）

- `dm/ios/Sources/DmGamepad.m` — both-modified
- `dm/ios/Sources/Launcher.swift` — both-modified
- `dm/ios/Sources/front_ios.m` — both-modified
- `dm/ios/Sources/main.m` — both-modified
- `dm/ios/project.yml` — both-modified
- `dm/ios/tests/launcher_layout_check.swift` — both-modified
- `dm/ios/tests/launcher_storage_check.swift` — both-modified
- `dm/ios/tests/test_launcher_storage.py` — both-modified
- `dm/ios/tools/build_ipa.sh` — both-modified
- `dm/ios/tools/build_smoke.py` — both-modified

### scripts（5）

- `scripts/bench.py` — both-modified
- `scripts/build_ipa_from_nsp.py` — both-modified
- `scripts/pack_dump.py` — both-modified
- `scripts/pack_nup.py` — both-modified
- `scripts/regress.py` — both-modified

### dm/mac（3）

- `dm/mac/Launcher.swift` — both-modified
- `dm/mac/launcher.c` — both-modified
- `dm/mac/pack_app.py` — both-modified

### docs/reference（3）

- `docs/reference/packing.md` — both-modified
- `docs/reference/services.md` — both-modified
- `docs/reference/shaders.md` — both-modified

### .github（1）

- `.github/workflows/tests.yml` — both-modified

### .gitignore（1）

- `.gitignore` — both-modified

### README.md（1）

- `README.md` — both-modified

### docs/agents（1）

- `docs/agents/symptoms.md` — both-modified

### docs/development.md（1）

- `docs/development.md` — both-modified

### docs/env_switches.tsv（1）

- `docs/env_switches.tsv` — both-modified

### docs/frontends.md（1）

- `docs/frontends.md` — both-modified

### docs/playing.md（1）

- `docs/playing.md` — both-modified

### docs/settings.md（1）

- `docs/settings.md` — both-modified
