# releases/v1.38.2 上游整合进度快照

生成时间：2026-12-03（合并进行中，**未完成**，merge 状态保留在 `.git`，未 abort）

## 合并对象
- 分支：`releases/v1.38.2`（基于 main `917af142`）
- 上游：`seedds/nxnative` 从 pin `e8ac733c` → `upstream/main`（865 提交）
- 方式：`git merge --no-ff --no-commit upstream/main`，**冲突未全部解决，merge 未提交**

## 冲突总览
- 真实 `git merge` 冲突：**541 个**
- 已解决：**256 个**（541-285）
- 剩余未解决：**285 个**

## 已解决（按子系统）
- **dm/games 216**：UD 生成表（142）删除（上游改为构建时生成）；AA（48）取上游；UU（26）中含 Easy 定制的 `settings.tsv`（保留 DM_PICTURE_FIT/DM_NVN_ENC_THREAD + 上游新设置）、`patches.py`（取上游含 v0 支持）、其余 README/settings.py/profile_guess.py/README.md 取上游。
- **docs/scripts/README/CI 27**：docs/reference 等取上游；`build_ipa_from_nsp.py` 恢复 Easy 的 `PRUNE_STALE_CHAINS` 保护（3 处）；`settings.tsv`/`settings.md`/`env_switches.tsv`/`frontends.md` 保留 Easy 定制（DM_PICTURE_FIT、Picture、Easy iCloud）+ 吸收上游新增（HDR/LAN/Frame gen/Variable frame）；README.md 保留 Easy 版；tests.yml 合并（保留 Easy 的 cloud_saves 测试 + 上游新 job）。
- **dm/third_party 10**（Ryujinx 翻译器）：取上游。
- **dm/ios DU 3**：`CloudSaves.h/.m`、`SaveSyncReport.swift`——Easy 用自研 `CloudSavePanel.swift` 取代，按 Easy 删除处置。
- 其余大量无冲突文件已自动合并（暂存区共 2531 个变更）。

## 剩余未解决（285）
| 子系统 | 数量 | 说明 |
|---|---|---|
| dm/gfx | 139 | 渲染核心（NVN/GL/VK/Metal、翻译链），**需 Mac 验证** |
| dm/host | 68 | 主机层（存档/输入/audio/fs），含 Easy 的 save_sync 定制 |
| dm/tools | 58 | 工具（重写器、prewarm、打包） |
| dm/ios | 17 | iOS Launcher 深度定制（Launcher.swift Easy 121 行 vs 上游 330 行等），DmGamepad/front_ios/main 需三方合并 |
| dm/mac | 3 | Launcher.swift / launcher.c / pack_app.py（Easy Mac 启动器定制） |

## 继续时的注意
- 现场完整保留在 `.git`：`git status` 可见 MERGING 与剩余冲突；**不要 `git merge --abort`**（会丢弃已解决的 256 个）。
- Easy 深度定制文件（iOS/Mac Launcher）优先保留 Easy 版再吸收上游功能。
- dm/gfx 与 dm/host 的合并后必须在 Mac 上跑 host/GPU/shader 回归验证，再发布。
- 解决完剩余冲突后：`git add -A && git commit`（生成 merge commit），再跑 `sync_game_catalog.py --write` 重生成游戏表、补 docs/releases/v1.38.2.md，最后推送。
