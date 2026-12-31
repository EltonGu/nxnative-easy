# 自动金手指适配与构建门禁设计

日期：2026-12-31

## 1. 目标

当构建一个 Switch 游戏时，系统自动检查游戏源目录是否存在金手指文件。只要发现源金手指，构建就必须执行完整的金手指处理流程，不依赖用户是否在指令中提到“金手指”。流程必须让新 agent 能从机器生成的任务和状态继续工作，而不是依赖当前 agent 的隐含经验。

目标流程：

```text
扫描源目录
  → 发现源文件并登记
  → 读取最终构建版本和 main/module BID
  → 精确匹配或进入版本迁移
  → 逐条分类和适配
  → 静态审查
  → 行为与关闭恢复验证
  → 生成不可变 manifest/audit report
  → 打包并做最终交付门禁
```

如果源目录没有金手指文件，系统可以生成合法的空 manifest，并在报告中记录 `source_present=false`。如果源目录有金手指文件，系统不得静默跳过：每条源效果都必须有明确的保留、待验证、无法适配或排除记录。若所有效果都已明确判定为无法适配，可以继续完成构建和交付，即使最终 manifest 为空；这种情况必须在构建完成后的 agent 汇报中说明未适配结论和逐类原因，安装手册不需要宣传金手指。未完成分析、缺少逐条处置记录或被静默过滤时，构建仍应失败。

## 2. 现状与问题

当前构建入口能够生成 `dm/cheat_features.json`，也能对已经准备好的 TXT、`CHEAT_SWITCH` 和 audit report 做校验，但默认假设源文件已经被放到 `<work-dir>/cheats/<BID-prefix>.txt`，不会自动递归发现游戏源目录中的金手指，也不会自动为新游戏建立适配任务。

因此会出现：

- 源目录确实有 exact-build 金手指，但构建包内 `features=[]`；
- 源 BID 与最终 build 不匹配，却没有在构建前明确阻断；
- 日志显示执行了 `cheat features` 步骤，但这只代表空资源生成完成；
- 新 agent 需要凭经验记住发现、分析和验证步骤。

## 3. 非目标

- 不承诺自动把所有代码类金手指转换成 iOS 可执行效果。
- 不允许用旧 BID 的地址直接冒充新 BID 的安全适配。
- 不用网络抓取或未经审计的外部来源自动注入金手指。
- 不把“源文件存在”解释为“所有效果可生产交付”。不可适配效果必须逐条列出原因。
- 不改变现有 iOS 签名代码页限制：运行时 TXT 仍不能写入签名代码页；代码类 iOS 效果必须走构建期 `CHEAT_SWITCH` 或被排除。

## 4. 设计原则

### 4.1 源文件事实自动触发

准备阶段扫描本次构建已经选定的游戏输入目录，不递归整个 workspace。按现有目录约定检查：

```text
<workspace>/<game-folder>/<titleID>/cheats/<main-BID-prefix>.txt
```

也兼容构建工作目录中已经准备好的 `<titleID>-work/cheats/` staging 路径。扫描结果不能由用户指令开关控制。构建日志必须显示：扫描根目录、发现文件数、文件路径、文件名解析出的 BID、文件摘要。

为避免把说明文档或无关 TXT 当成金手指，发现器使用明确的文件判定规则：

- 优先识别选定游戏目录下 title ID 子目录的 `cheats/` 中、以 16 位十六进制 BID 命名的 `.txt`；
- 同时检查该游戏的 `<titleID>-work/cheats/` staging 目录；
- 对非标准文件名只登记为候选，不自动执行，报告需要人工确认；
- 不扫描 workspace 中其他游戏目录，不从仓库、用户 home 或任意全局目录隐式读取源金手指；
- 发现源文件后复制到当前构建工作目录的受控 staging 区，并保存 SHA-256；
- 同一选定游戏、同一 BID 出现多个候选时报告冲突并停止自动选取，不跨游戏合并。

### 4.2 exact-build 优先，迁移必须显式

最终 main/module BID 以实际构建提取结果为准。发现文件的 BID 与最终 BID 前 16 位相同，才允许进入 exact-build 分析。

如果 BID 不匹配：

- 不复制为当前版本的 `<BID>.txt`；
- 生成 `version_mismatch` 记录，列出 source BID 和 final BID；
- 尝试调用 `cheat_anchor.py` 只做有证据的锚定迁移；
- 迁移失败或出现弱/歧义/未解析锚点时，保留失败原因并进入 pending；
- 生产包不能包含未经审计的迁移结果。

### 4.3 每条源效果都有生命周期

系统为每个源条目生成稳定的 `source_key`，并记录：

```json
{
  "source_key": "p3.timer",
  "source_file_sha256": "...",
  "source_bid": "D467F5AD367BBEE8",
  "final_main_build_id": "d467f5ad367bbee88c51f8c468143cf2",
  "kind": "code_patch",
  "backend": "cheat_switch",
  "status": "static_reviewed",
  "retained": true,
  "production": false,
  "dependencies": [],
  "reset_proof": "...",
  "reason": "behavior_test_missing"
}
```

建议的状态：

```text
DISCOVERED
→ EXACT_BUILD_MATCHED 或 VERSION_MISMATCH
→ CLASSIFIED
→ ADAPTED / UNSUPPORTED
→ STATIC_REVIEWED
→ BEHAVIOR_TESTED
→ RESTORE_TESTED
→ PRODUCTION_READY
→ PACKAGED
```

状态由程序验证，不允许 agent 只修改字符串把 `pending-test` 改成 `ready`。

### 4.4 按后端分类

- **数据型 TXT**：需要 exact-build 可写目标、完整结构、宽度和执行器证据；Mac/iOS 状态分别判断。
- **代码型效果**：Mac 可保留运行时路径，但仍需要 exact-build 审计；iOS 必须重建为签名前 `CHEAT_SWITCH`，确认原始字、站点、payload、依赖和关闭恢复。
- **code cave / trampoline / 多分支**：不自动猜测；必须经反汇编和 profile 适配，不能仅靠格式转换。
- **按键型效果**：记录输入条件、依赖和恢复行为；不能把按键条件丢掉后当成普通开关。
- **恢复码**：作为独立源条目和覆盖证据处理；不能用“关闭开关”自动推断恢复码等价。

### 4.5 空 manifest 不能掩盖漏处理

当发现器报告 `source_present=true` 时：

- 每个源条目必须有保留、待验证、无法适配或排除原因；
- `features=[]` 只有在所有条目都明确标记为 `unsupported` / `excluded`，并且报告完整时才允许继续构建；
- 存在未分析、无原因、静默过滤或 pending 的条目时，production 构建失败；
- 全部无法适配时允许继续构建，但构建后 agent 汇报必须列出未适配结论和原因，安装手册不添加金手指宣传；
- `source_present=false` 时，空 manifest 是正常无金手指构建。

## 5. 组件

### 5.1 `cheat_prepare.py`

在正常构建中作为固定阶段运行，负责发现、BID 解析、staging、分类输入和生成任务文件：

```text
<work-dir>/cheat_prepare/
├── source_inventory.json
├── coverage.json
├── pending.json
├── migration_report.md
└── decision_required.json
```

准备器不替 agent 做无法自动证明的逆向判断，但必须把下一步变成明确的逐条任务。

### 5.2 Cheat Agent Skill

新增专用 skill，规定 agent 必须读取 `source_inventory.json` 和 `pending.json`，完成每个条目的分析，并通过已有 profile、`cheat_anchor.py`、`patches.py` 和测试工具写回结果。skill 还规定：

- 先处理 exact-build 匹配，再处理迁移；
- 每条效果都要保留 source ordinal、依赖和恢复关系；
- 代码类效果必须记录构建期或运行时后端选择；
- 未完成的效果必须留在 report，不能从 manifest 静默删除；
- 生产前运行 package audit 和 coverage reconciliation。

### 5.3 构建集成

`build_ipa_from_nsp.py` 在获得最终 BID 后自动调用准备器，并在 cheat feature 生成前校验准备结果。构建日志增加摘要：

```text
cheat source: found=1 files=1
cheat effects: discovered=6 matched=6 adapted=4 pending=2 excluded=0
cheat package: retained=4 production_ready=false
```

发生 `version_mismatch`、空适配结果或缺失 coverage 时，日志必须给出可操作的文件路径和下一步任务。

### 5.4 交付门禁

`cheat_package_check.py` 扩展为检查：

- `source_present` 与 manifest 是否一致；
- 每个 source ordinal 是否只出现一次；
- 每条未保留效果是否有分类和原因；
- 生产模式是否存在 pending/unsupported 条目；
- exact title/main/module identity；
- `behavior_tested` 与 `disabled_restore_tested`；
- 版本迁移是否有锚点证据；
- 外部 TXT、内置开关和 audit report 的集合是否一致。

## 6. 构建模式

- **production**：源文件存在时要求所有条目都有完整处置记录；任何 pending、未审计保留项或静默过滤都阻止交付。所有条目明确为 unsupported/excluded 时，即使 `features=[]` 也允许交付，但最终汇报必须说明原因，安装手册不宣传金手指。
- **candidate/development**：允许生成带 pending 的分析包，但必须携带完整 pending 和 awaiting-validation 标记；不能被安装手册写成已验证支持。
- **no-cheats**：只有用户显式要求排除时才允许使用，并仍需保留发现和排除报告。用户没有提到金手指不能自动等价于 no-cheats。

## 7. 典型验收

### Pikmin 3

源目录有 `D467F5AD367BBEE8.txt`，且与最终 BID 匹配。准备器必须发现该文件并生成逐条 coverage。没有 profile 适配时，构建必须显示待处理效果并阻止 production 空包；完成适配后，包内 manifest 只能包含经过审计的效果。

### Pikmin 4

源文件 BID `999AAC4CC07E36BC`，最终构建 BID `060f827bd2b38703e9ea11e3210d89bc`。准备器必须报告版本不匹配，不能把旧文件直接放入新版本，也不能静默生成 `features=[]` 后交付。只有 exact-build 源或经过验证的锚定迁移，才能进入后续适配。

### 无金手指游戏

扫描结果为 `source_present=false`，构建可以生成空 manifest，报告明确记录“未发现源金手指”。

## 8. 验收标准

1. 新 agent 只收到“构建某游戏”时，也会自动扫描和处理源金手指。
2. 源文件存在时，任何空 manifest 都不能通过 production 交付门禁。
3. exact-build 匹配和版本不匹配都有可读报告。
4. 每个源效果都能在 coverage 中追踪到适配、待验证或排除原因。
5. 旧 BID 不会被静默复用。
6. Mac/iOS 后端差异和 iOS 签名代码限制继续生效。
7. agent 中断后可从 `pending.json` 和 profile 继续，而不是重新凭经验判断。
8. Pikmin 3 和 Pikmin 4 回归测试能复现本次问题并在门禁层阻止空成功包。
9. 无金手指游戏仍可正常构建，空 manifest 不被错误阻止。

## 9. 需要实现者决定的细节

- 非标准文件名的候选确认方式；
- source ordinal 和 source_key 的稳定生成规则；
- `no-cheats` 是否允许作为构建参数，以及如何在交付报告中保留用户决定；
- 准备器与现有构建脚本的具体调用位置；
- 迁移报告和 profile review 的字段兼容策略。
