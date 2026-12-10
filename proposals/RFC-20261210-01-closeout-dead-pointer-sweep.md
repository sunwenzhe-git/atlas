# RFC-20261210-01 · 契约与指南死指针清扫（19 个文件 51 处）

- **状态**：已拍板（2026-12-10，原话「都按你推荐的来」= 批准落刀 + §5 方案一）· 已落刀（拍板记录见文末）
- **日期**：2026-12-10 · **owner**：维护者 · **车道**：【慢车道：契约面】+【快车道：`docs/`、`skills/`】（`proposals/README.md` §2.1；触及 `skills/` 的 1 处已附 Tier A 回归绿灯与措辞钉安排，见 §6）
- **来源**：QUEUE 案 16 第二问（2026-12-10 维护者拍板「起」，登记 `DEF-20261210-01`）；前一批 = `RFC-20261209-04`（`ATLAS-UPSTREAM.md` 登记面退役，落刀 `3e8ce78`）。
- **改动面**：37 处文本，分布在 `shared/closeout.md`、`shared/global-rules.md`、`shared/gates.md`、`shared/independent-review.md`、`shared/single-source.md`、`rings/e2e/reference.md`、`apply/reference.md`、`templates/stack-profile.yaml`、`patches/project-wiring/README.md`、`adapters/README.md`、`docs/guide/legacy-adoption.md`、`docs/guide/backend-abi-v2.md`、`docs/map/gates.md`、`docs/map/atlas-map.html`、`skills/atlas-apply/SKILL.md`、`docs/gates/iron-gates.md`、`docs/concepts/architecture.md`，加 `tests/test_backfill_contract.py` 的文件头说明与 `tests/test_skill_apply.py` 新增的一条措辞钉。零代码逻辑、零门逻辑改动。
- **需要维护者选的只有一处**：`docs/guide/backend-abi-v2.md` §10 的写法（见 ㉞ 与 §5）。

## §1 这是什么事（大白话）

Atlas 早期有三卷记在仓外笔记本里的台账，编号 3507、3508、3509，分别记决策、会话纪要、未决与缺陷。这套台账连同「知识库」「vault」在 2026-10-14 整体退役了。但契约文本里还留着一批指令，让人「往那本台账记一笔」「去知识库看」，或者去跑一个本仓没有的脚本、一条旧布局的路径。

这些行分两种：

- **操作性死指针**：指令读者去做一件事，而落点不存在或已退役。照着做只能跳过。本批清扫的就是这一种。
- **历史出处锚**：形如「依据 `3509 §94`」，只是说明某条规则当初从哪来，不是让人去做什么。这一种不动。

上一批清掉了指向 `ATLAS-UPSTREAM.md` 的 12 处。本批清点出同族其余 51 处。

## §2 取证（2026-12-10，核对基准 = 当日 HEAD `20303af`）

| 事实 | 出处 |
|---|---|
| 台账 / vault / 知识库子系统 2026-10-14 已退役 | `shared/closeout.md:45`（步骤 6 空号说明） |
| `.no-negative-echo/` 目录在 Atlas 源仓不存在，也无 git 历史 | `ls -d .no-negative-echo`；`git log --all -- '.no-negative-echo'` 无输出 |
| 该检查脚本在早期采纳仓的工作区里存在 | `/Users/sunwenzhe/Desktop/有声书项目/new/Polyvoice/.no-negative-echo/check.sh` |
| 源仓根下没有 `atlas/` 目录；现行采纳仓为单树布局（根下只有 `.atlas/`） | Atlas 源仓实查；两个 playground 工作树、Polyvoice 实查 |
| `check-all.py` 本仓不存在；现行回归入口 = `pytest tests/`（或 `npm test`） | `ls check-all.py`；`README.md:393`、`RUNBOOK.md:91` |
| `validators/validate_ac_alignment.py` 已随 v1 退役，由 `validate_backend_abi_v2.py` 接替 | `git ls-files` 无此文件；`shared/gates.md:49`；`scripts/atlas_check.py:77` |
| 接线测试住 `tests/test_project_wiring.py`；适配器测试命名为 `tests/test_adapter_<category>.py` | `git ls-files tests/` |
| `duty-review/`、`proposals/`、`tests/`、`install.sh`、`DESIGN.md` 不随装配分发 | `install.py:569`（装配目录白名单） |
| 观察室行的必带字段与写通道 | `duty-review/README.md` 四区说明；`shared/closeout.md` §0 |
| `duty-review/bugs.md` 按环分段，巡检器把每个 `## ` 标题当作一个环段 | `duty-review/bugs.md:7,14,46,56,61`；`duty-review/families.py:44` |
| 被否方案的现行正式落点 = `DESIGN.md` §12 决策行及其行内「不采」 | `duty-review/README.md:28` |
| `archive/` 整个目录不入库（本地留档） | `.gitignore:12`；`archive/README.md:3` |
| 回填闭环钩子的单源正文写法 =「设计决策 / 未决登记随批收口」 | `apply/reference.md:228`；`tests/test_backfill_contract.py:48` 的实际断言 |
| 待决议题的现行落点 | `duty-review/QUEUE.md` 待拍板区（`duty-review/README.md` §2）+ `DESIGN.md` §14 未决项 |
| Atlas 自身设计评审的现行落点 | Atlas 源仓 `proposals/` 的 `REVIEW-*.md` |
| `3507` / `3508` / `3509` 出处锚 | 全仓 358 处 / 58 文件；其中随装配分发目录 225 处。另有不带卷号的 `§B数字` 写法同族，未单独计数 |
| 没有测试钉本批要改的字符串 | 两路评审分别在 `tests/` 里按关键词检索；读取契约文件的测试只核了与本批相关的 `tests/test_gate_registry.py`（只要求 6 格且非空） |

**分型口径**：`.atlas/scripts/…` 这类路径在 Atlas 源仓里不存在，但在采纳仓里是正确路径（源仓按 `AGENTS.md` 换成 `scripts/…`），不算死指针。契约引用的 `.atlas/scripts/*.py` 在装配清单里全部存在（评审 A 数到 19 个、评审 B 数到 18 个，均零缺失）。

## §3 逐处现文 → 新文

### `shared/closeout.md`（9 处）

**① 步骤 1 的 FAIL 处置**（`:58`）
现文：`` `FAIL` 必须当场查因或登记台账。``
新文：`` `FAIL` 必须当场查因，或归入 `duty-review/bugs.md` 对应环段（写通道见 §0；住 Atlas 源仓，采纳仓没有该文件时随本轮收口记录留存）。``

**② 步骤 2 自检命令**（`:64`）
现文：`python3 atlas/tests/test_install_selfcheck.py          # 装配面 ⇔ 包面 ⇔ 契约面（源包态）`
新文：`python3 tests/test_install_selfcheck.py               # 装配面 ⇔ 包面 ⇔ 契约面（本步命令在 Atlas 源包根目录执行）`

**③ 步骤 2 探针命令**（`:65`）
现文：`rm -rf /tmp/probe && mkdir -p /tmp/probe && bash atlas/install.sh --target /tmp/probe --force   # 空目录探针：期望 exit 0`
新文：`rm -rf /tmp/probe && mkdir -p /tmp/probe && bash install.sh --target /tmp/probe --force   # 空目录探针：期望 exit 0`

**④ 步骤 2 副本侧重装命令**（`:68`）
现文：`` ATLAS_ALLOW_OVERWRITE=1 bash atlas/install.sh --target <项目根>``
新文：`` ATLAS_ALLOW_OVERWRITE=1 bash install.sh --target <项目根>``

**⑤ 步骤 7 收尾检查**（`:126`）
现文：`提交前跑收尾检查（本工作区 = `bash .no-negative-echo/check.sh`，期望 `PASS`）。`
新文：`提交前跑收尾检查：工作区装有 `.no-negative-echo/check.sh` 时执行（期望 `PASS`）；未装则按 `global-rules.md` §14 自查产物落笔纪律（读者中立、不反刍被否方案）。后一种是纪律面，没有机器检查。`

**⑥ 步骤 11 输入物·会话纪要**（`:168`）
现文：`会话原文或近几轮讨论纪要（`3508` 最新轮次；跨会话时从会话上下文恢复）；`
新文：`会话原文或近几轮讨论纪要（从宿主会话历史恢复）；`

**⑦ 步骤 11 输入物·待决议题**（`:169`）
现文：`与待决议题（`3509` 未决卷）；`
新文：`与待决议题（`duty-review/QUEUE.md` 待拍板区与 `DESIGN.md` §14 未决项；两者住 Atlas 源仓，采纳仓没有这些文件时本项为空）；`

**⑧ 步骤 11 结论去向·未决待观察事项**（`:177`）
现文：`**未决待观察事项** ⇒ 写入 `3509` 未决卷标准条目（带背景与验证判据）；`
新文：`**未决待观察事项** ⇒ 写入 `duty-review/QUEUE.md` 观察室（写通道见 §0；行带 owner / 补验期限 / 升室 / 出室判据与车道）；采纳仓没有这个目录时，属流水线缺陷的项走下一行通道，其余随本轮收口记录留存；`

**⑨ Guidance 结语**（`:208`）
现文：`**任何一步的结论都要落进台账或 vault**`
新文：`**任何一步的结论都要落进仓内可见的记录**（本批提交、产物或对应账本；Atlas 源包开发的账本如 `duty-review/QUEUE.md`、`duty-review/bugs.md`、`.atlas/deferred.json`）`

### 指向已退役台账与知识库（8 处）

**⑩ `shared/global-rules.md:107`**
现文：`- 新增纪元时必须在 `3507` 记一节（背景 / 被否 / 连带）+ 在本节登记映射表。`
新文：`- 新增纪元时必须在 `DESIGN.md` §12 登记决策行（背景 / 被否 / 连带；`DESIGN.md` 住 Atlas 源仓）+ 在本节登记映射表。`

**⑪ `shared/global-rules.md:117`**
现文：`登记为台账条目族「**预算击穿**」（与产品缺陷分写，`3509 §94`）`
新文：`登记到 `duty-review/bugs.md` 的所属环段并标注「**预算击穿**」（按 `duty-review/README.md` §1 的按环归档口径，不另开分节；`3509 §94`）`

**⑫ `shared/global-rules.md:121`**
现文：`——归台账（纪要卷），锚是唯一指路。`
新文：`——归 `DESIGN.md` §12 决策行（含行内「不采」）或 Atlas 源仓 `proposals/` 的提案与评审记录，锚是唯一指路。`

**⑬ `shared/independent-review.md:264`**
现文：`改本契约时同步环契约的接线与 `3507` 决策记录。`
新文：`改本契约时同步环契约的接线与 `DESIGN.md` 决策记录（住 Atlas 源仓）。`

**⑭ `shared/single-source.md:42`**
现文：`历史归 git，历史迁移条目归台账 `3509 §95`）`
新文：`历史归 git）`

**⑮ `apply/reference.md:105`**
现文：`取证：2026-09-23 首轮实跑（见知识库《评审粒度》note）。`
新文：`取证：2026-09-23 首轮实跑。`

**⑯ `templates/stack-profile.yaml:105`**
现文：`# 存量项目可保留（历史）或删除。见 shared/stack-profile.md §2 与知识库 `3508 §92`。`
新文：`# 存量项目可保留（历史）或删除。见 shared/stack-profile.md §2。`

**⑰ `shared/independent-review.md:181`**（§8.4 留痕落点）
现文：`⇒ 知识库 `atlas/` 的讨论纪要；`
新文：`⇒ Atlas 源仓 `proposals/` 的评审记录（`REVIEW-*.md`）；`

### 不存在的脚本与文件（4 处）

**⑱ `rings/e2e/reference.md:434`**
现文：`后端 AC 覆盖由 `validators/validate_ac_alignment.py` 承载`
新文：`后端 AC 覆盖由 `validators/validate_backend_abi_v2.py` 承载`

**⑲ `rings/e2e/reference.md:693`**（2026-09-23 的退役注记）
现文：`登记 `ATLAS-UPSTREAM.md`；依据 `3509 §B17`。`
新文：`依据 `3509 §B17`。`

**⑳ `shared/gates.md:35`**
现文：`validate_testids` / `validate_e2e_index` / `validate_ac_alignment` 的 FAIL detail`
新文：`validate_testids` / `validate_e2e_index` 的 FAIL detail`

**㉑ `shared/gates.md:150`**（门册「包面 ⇔ 回归」行的命令格）
现文：`check-all.py --only atlas`
新文：`npm test`（在 Atlas 源包根目录执行，等价于仓库自带的并行测试运行器；共享契约里不得出现具体测试框架名，见 `shared/global-rules.md` §1）

### 旧布局路径（2 处）

**㉒ `patches/project-wiring/README.md:41`**
现文：`atlas/tests/test_project_wiring.py`
新文：`tests/test_project_wiring.py`（住 Atlas 源仓）`

**㉓ `adapters/README.md:21`**
现文：`放 `<仓库>/atlas/tests/test_<category>_adapter.py`
新文：`放 Atlas 源仓的 `tests/test_adapter_<category>.py`

### 「台账挪卷」措辞对齐单源正文（4 处）

单源正文 `apply/reference.md:228` 写的是「设计决策 / 未决登记随批收口」，测试实际断言的也是「随批收口」；下列各处仍写「台账挪卷」。

**㉔ `apply/reference.md:340`**
现文：`闭环钩子（下游重跑 + 台账挪卷 + 各环门照跑）`
新文：`闭环钩子（下游重跑 + 决策 / 未决登记随批收口 + 各环门照跑）`

**㉕ `shared/gates.md:140`**
现文：`闭环钩子三条（下游重跑 + 台账随批挪卷 + 各环门照跑）`
新文：`闭环钩子三条（下游重跑 + 决策 / 未决登记随批收口 + 各环门照跑）`

**㉖ `shared/gates.md:152`**（同一行三处）
现文：`闭环钩子（下游重跑 + 台账挪卷 + 各环门照跑）`；`归 agent 纪律 + 各环门 + 台账挪卷`；`M12 删「台账随批挪卷」⇒ 各自红`
新文：`闭环钩子（下游重跑 + 决策 / 未决登记随批收口 + 各环门照跑）`；`归 agent 纪律 + 各环门 + 决策 / 未决登记随批收口`；`M12 删「随批收口」⇒ 各自红`

**㉗ `tests/test_backfill_contract.py` 文件头**（第 5、13、15 行的说明文字；断言代码不变）
现文：`+ 台账挪卷`（两处）；`M12 删掉「台账随批挪卷」⇒ 红`
新文：`+ 决策 / 未决登记随批收口`（两处）；`M12 删掉「随批收口」⇒ 红`

### 并入原定另批的同族写法（`docs/` 与 skill 正文，10 处）

**㉘ `docs/guide/legacy-adoption.md:18`**（薄桩产出的路径）
现文：`产出 `.trellis/spec/conventions/testid.md`
新文：`产出 `.atlas/spec/conventions/testid.md`（依据 `scripts/gen_testid_stub.py` 的 `STUB_REL`）

**㉙ `docs/guide/legacy-adoption.md:166`**（同一处路径）
现文：`生成实现期薄桩（`.trellis/spec/conventions/testid.md`）`
新文：`生成实现期薄桩（`.atlas/spec/conventions/testid.md`）`

**㉚ `docs/guide/legacy-adoption.md:32`**（同一行两处）
现文：`AGENTS.md 指针、Trellis 接线。`；`开户产物是 `product/prd/` 与 `.trellis/spec/structure/` 的**内容**`
新文：`AGENTS.md 指针。`；`开户产物是 `product/prd/` 与 `.atlas/spec/structure/` 的**内容**`（结构事实的落点见 `shared/global-rules.md` §10）

**㉛ `docs/guide/legacy-adoption.md:72`**
现文：`开户后日常完全回到 Trellis 任务卡流转；Atlas 在 workflow Phase 1.6 自动调度 `apply <需求ID>`：`
新文：`开户后日常走 Atlas 自带的执行层 `atlas workflow`（plan → dispatch → verify → finish，任务卡住 `.atlas/tasks/`）；任务卡里「1.6 项目级资产更新」一步由 `atlas-apply <需求ID>` 承接：`

**㉜ `docs/guide/legacy-adoption.md:177`**
现文：`| 必需依赖 | Node 18+、Python 3.10+、**Trellis 全局包**（需求级任务状态机是 Atlas 的执行宿主；「先学 Trellis 再用 Atlas」的双重学习成本真实存在） |`
新文：`| 必需依赖 | Node 18+、Python 3.10+（执行层为 Atlas 自带的 `atlas workflow`，不依赖其它宿主插件） |`

**㉝ `docs/guide/backend-abi-v2.md:192`**
现文：`parity 对照骨架：`tests/test_backend_abi_parity.py`（P0 默认 `skip`，阶段 B 启用）。比较口径固定为「是否阻断 + 无主 AC」，白名单外的差异即 parity 失败。`
新文：`parity 对照骨架 `tests/test_backend_abi_parity.py` 未建立（原定 P0 默认 `skip`、阶段 B 启用）。原定比较口径为「是否阻断 + 无主 AC」，白名单外的差异即 parity 失败。`

**㉞ `docs/guide/backend-abi-v2.md` §10**——需维护者选写法，见 §5。

**㉟ `docs/map/gates.md:20`**
现文：`出厂测试套件(`check-all.py --only atlas` 全绿为出厂条件)`
新文：`出厂测试套件(`python3 -m pytest tests/` 全绿为出厂条件)`；同一格的「105 文件」是过时的手写数字，改为计数令牌写法「〔数:出厂测试文件=128〕 个文件」，由 `scripts/ledger_snapshot.py` 刷新

**㊱ `docs/map/atlas-map.html`**（节点提示文案）
现文：`check-all 全绿为出厂条件。`
新文：`python3 -m pytest tests/ 全绿为出厂条件。`

**㊲ `skills/atlas-apply/SKILL.md:32`**
现文：`台账**随批挪卷**`
新文：`决策 / 未决登记**随批收口**`

**同一已退役校验器的其余指令性引用（`validate_ac_alignment`，7 处）**

**㊳ `docs/guide/legacy-adoption.md:104`**（「机制五」）
现文：`**机制五：后端差量棘轮（`validate_ac_alignment.py`）**——与上一次快照比对，挂载 AC 的测试数与覆盖的 AC 数**净增不得为负**；基线快照落 `.atlas/runs/backend-ac-alignment.json`。`
新文：`**机制五：后端差量棘轮（`validators/validate_backend_abi_v2.py`）**——与上一次基线比对，覆盖**净减会被拒绝**；基线落 `.atlas/runs/backend-abi-v2-baseline.json`（由 `scripts/backend_abi_v2_baseline.py --write` 落盘）。`（该行其余文字不动）

**㊴ `rings/e2e/reference.md:182`**
现文：`归 `validate_ac_alignment`，本门不读）`
新文：`归 `validate_backend_abi_v2`，本门不读）`

**㊵ `rings/e2e/reference.md:349`**
现文：`由 `validate_ac_alignment.py` 另查（D153），本门不读、不并集。`
新文：`由 `validators/validate_backend_abi_v2.py` 另查（D153），本门不读、不并集。`

**㊶ `rings/e2e/reference.md:669`**
现文：`归 `validate_ac_alignment`（D153），不并集。`
新文：`归 `validate_backend_abi_v2`（D153），不并集。`

**㊷ `shared/gates.md:78`**
现文：`父仓接线（`check_solution` / `validate_ac_alignment`）`
新文：`父仓接线（`check_solution`）`

**㊸ `shared/gates.md:79`**
现文：`check_solution` / `validate_ac_alignment` 全链路（`
新文：`check_solution` 全链路（`

**㊹ `docs/gates/iron-gates.md:103`**
现文：`归 `validate_ac_alignment`（D153），本门不读、不并集`
新文：`归 `validate_backend_abi_v2`（D153），本门不读、不并集`

**其余 2 处**

**㊺ `docs/guide/legacy-adoption.md:181`**（成熟度行里的版本号停在旧版）
现文：`| 成熟度 | `0.1.0-beta`：遇到边缘 case 大概率需要读源码或提 Issue |`
新文：`| 成熟度 | Beta：遇到边缘 case 大概率需要读源码或提 Issue |`

**㊻ `docs/concepts/architecture.md:78`**（让人执行一条不存在的命令；终端没有独立的 `atlas apply` 命令，见 `README.md:144`）
现文：`强制触发 `atlas apply <需求ID>`；`
新文：`强制触发 `atlas-apply <需求ID>`（由 Agent 在会话中执行的技能）；`

**落刀时补入的 1 处**（验收的残留检查发现；该文件已在改动面内）

**㊼ `docs/concepts/architecture.md:58`**（让人在采纳仓不存在的目录下跑测试）
现文：`受全量出厂测试（`python3 -m pytest .atlas/tests/`）与机器门禁守护`
新文：`受全量出厂测试（`python3 -m pytest tests/`，在 Atlas 源包根目录执行）与机器门禁守护`

**补遗：初稿误列为不动项的 4 处**（落刀验收后补改）

**㊽ `apply/reference.md:270`**（描述派工单里有一条生成器并不输出的指令；生成器 `_support/workflow_dispatch.py` 实际写入的是任务需求、权威验收标准与「执行规范与完成定义」）
现文：`常驻 `atlas apply <需求ID>` 指令与 enforcement 行；`
新文：`常驻任务需求、权威验收标准与「执行规范与完成定义」（含 `atlas review --unit <ID> --staged` 的审查命令，即 enforcement 行）；`

**㊾ `docs/concepts/architecture.md:22`**（架构图里让人执行一条不存在的命令；新旧文字显示宽度相同，图框宽度不变）
现文：`单向编排：atlas apply <ID>`
新文：`单向编排：atlas-apply <ID>`

**㊿ `docs/guide/comparison.md:137`、`:144`**（两段描述的是 v1 校验器的扫描机制；按门册 `shared/gates.md:49` 与 `docs/guide/backend-abi-v2.md` 改为现行校验器的行为）
现文（137）：`后端轨由 `validate_ac_alignment.py` 对测试做 AST 级挂载对账——测试挂载不存在的 AC ID、或被 skip/xfail 却无豁免理由，直接 `FAIL`（退出码 `1`）。`
新文（137）：`后端轨由 `validate_backend_abi_v2.py` 对后端测试的执行结果与 PRD 验收标准做挂载对账——被 skip/xfail 且无豁免理由的结果不计为通过，测试失败或覆盖相对基线净减直接 `FAIL`（退出码 `1`）。`
现文（144）：`（`validate_ac_alignment.py`：无主 AC 与无豁免跳过直接 `FAIL`、覆盖对账、差量防退化；提取器由 `adapters/ac/` 注册`
新文（144）：`（`validate_backend_abi_v2.py`：无豁免理由的跳过不计为通过、`enforce` 模式下无主 AC 直接 `FAIL`、覆盖对账、差量防退化；提取器由 `adapters/ac/` 注册`

设计要点：
- 不新增义务、不新建文件、不新建门。已退役台账的每处「写入」都换成该类事项现行的仓内落点，并写明不另开分节。
- 采纳仓可达性：`duty-review/`、`DESIGN.md`、`proposals/` 不随装配分发，涉及处写明「住 Atlas 源仓」以及采纳仓怎么办（本项为空 / 走下一行通道 / 随收口记录留存）。
- ⑤ 不丢保护：有检查脚本的工作区照跑；没有的工作区如实写明是自查、没有机器检查。
- ㉔–㉗ 是把描述文字对齐到既有的单源正文，不改变闭环钩子的含义；M12 的描述改为它实际断言的片段。
- 用词沿用「Atlas 源仓」。

## §4 不动项

- 358 处 `3507` / `3508` / `3509` 出处锚与同族的 `§B数字` 写法：历史依据引用，不是指令。两路评审两轮各抽查十余处，纯依据引用占绝大多数；夹带操作指令的已逐条并入 §3。
- `scripts/backflow.py:6-7`、`:153` 的 `atlas/scripts/…`、`atlas/install.sh`，以及 `shared/gates.md:66` 对它的描述：该工具只在「项目根同时含 `.atlas/` 与 `atlas/`」的双树布局下可用（`:4`、`:168-172`），该布局下这些路径成立。现行采纳仓都是单树布局，这个工具在它们那里以退出码 2 结束。
- 记录已退役事实的说明，不是指令：`scripts/atlas_check.py:77`（注明该校验器已由 v2 接管并退役）、`_support/backend_abi_v2.py:4`、`_support/stack_profile.py:7`、`shared/closeout.md:45`、`shared/global-rules.md:126` 标题。
- `shared/gates.md:150` 取证格里的 `failed: atlas/tests/test_zzz_fail.py`：历史实测记录，不是命令。
- 本提案不触及装配范围。
- `docs/guide/comparison.md` 里对 Trellis 的提及不在本批：那是与 Trellis 的对比文档，内容本身另有「过时待修订」的在案事项，不是死指针。
- 原登记为另批的两组（`DEF-20261210-02`、`DEF-20261210-03`）已并入本批（㉘–㊲），落刀时随批清偿。
- `validate_ac_alignment` 的历史性提及，不是指令：`DESIGN.md` 的 D153、D163–D168 决策行；`_support/backend_abi_v2.py:4`、`_support/stack_profile.py:7`、`scripts/atlas_check.py:77`、`docs/guide/backend-abi-v2.md:9`、`:205` 的退役说明；`tests/test_cli_commands.py:187` 里一个随手起的文件名。
- `shared/gates.md:49` 里「v1 parity 对照已跑绿后随 `validate_ac_alignment.py` 退役删除」的说法：门册登记行，本批不改它，也不据此下结论；相关事实见 §5。
- `apply/reference.md:270`、`docs/concepts/architecture.md:22`、`docs/guide/comparison.md:137`、`:144`：初稿曾列为不动项，属于误列（它们该改，只是当时没改）。已补入改动面，见 §3 补遗。

## §5 需维护者选的一处：`backend-abi-v2.md` §10 怎么写

**事实**（2026-12-10 实查）：

- 该节标题是「v1 退役判据」，写「v1 只在 parity 对照期保留，满足以下条件后删除其记录契约与旧门路径」，列出三条条件。
- v1 校验器 `validators/validate_ac_alignment.py` 已于 2026-12-07 被删除（提交 `8a2bade`，与 ABI v2.1 同批落地），由 `validators/validate_backend_abi_v2.py` 接替。
- 三条条件在仓内都找不到满足的痕迹：第 1 条所指的 `tests/test_backend_abi_parity.py` 从未建立；第 3 条的 `KNOWN_DIFFERENCES` 只在这份文档里出现过，仓内代码中不存在；第 2 条的 v1/v2 双跑记录仓内没有。
- 门册 `shared/gates.md:49` 把这次退役记为「v1 parity 对照已跑绿后随 `validate_ac_alignment.py` 退役删除」；仓内没有对应的对照测试文件或留档。

**方案一（推荐）：文档对齐事实。** 把 §10 改成退役记录，保留原三条作为历史，写明现状。

现文：
> v1 只在 parity 对照期保留，满足以下条件后删除其记录契约与旧门路径：

新文：
> v1 校验器 `validators/validate_ac_alignment.py` 已于 2026-12-07 随 ABI v2.1 接线退役（提交 `8a2bade`），由 `validators/validate_backend_abi_v2.py` 接替。门册把这次退役记为「v1 parity 对照已跑绿后退役」，仓内没有对应的对照测试文件或留档。原定的三条退役条件留存如下：第 1 条所指的对照骨架未建立，第 2 条在仓内没有双跑记录，第 3 条所指的 `KNOWN_DIFFERENCES` 在仓内代码中不存在：

（三条条件原文不动。节标题「v1 退役判据」改为「v1 退役记录」。）

**方案二：补做原定条件。** 建立 parity 对照测试、补一次真实后端项目的双跑。这是新的工作项，不是文档修订，不在本清扫批内。

## §6 验收（慢车道 + 快车道）

- 全量 `pytest tests/`；`python3 scripts/atlas_check.py --fast`；装配面自检 + 空目录探针（契约与说明文件全部随装配分发，逐个核对副本一致）。
- `python3 scripts/closeout_derive.py --diff-base <ref>` 实跑，确认步骤清单与改前一致。
- `python3 scripts/ledger_snapshot.py` 确认派生数字全对齐（`shared/gates.md:150` 行含计数令牌）。
- `tests/test_backfill_contract.py` 全绿（㉗ 只改文件头说明，断言代码不变）。
- 残留清单：在随装配分发的目录里检索旧字符串（`.no-negative-echo/check.sh` 的无条件写法、`3509` 未决卷、`3508` 最新轮次、`台账或 vault`、`check-all.py`、`validate_ac_alignment`、`bash atlas/`、`python3 atlas/`、`atlas/tests/`、`台账挪卷`、`台账随批挪卷`），期望只剩 §4 列明的不动项。
- 变异钉：不适用（纯文本修订，无可摘的判据逻辑）。D156 留出验证：未触发（本批不改门、校验器、判据）。
- 触及 `skills/` 的 1 处（㊲）落刀时在 `tests/test_skill_apply.py` 补一条措辞钉：正断言钉住该句三项（「下游重跑/重审」「决策 / 未决登记随批收口」「各环门照跑」），并做删句变异确认必红。回归对照只能证明行为没退化，防不住这句话被改回。
- ㊷㊸ 涉及 `tests/test_ac_crosswalk.py`、`tests/test_prd_contract_ac.py` 的门册行：这两个套件照跑。
- 触及 `skills/` 的 1 处（㊲）已附 Tier A 回归绿灯：`atlas eval host` 在自养宿主 atlas-playground 上以「仅含该行改动的候选臂」对照 HEAD，5 条用例全部 pass → pass，门绿数 13 → 13，无新增红（2026-12-10 实跑，输出 `/tmp/eval-host-tierA/ledger.json`）。
- `docs/map/` 的 2 处（㉟㊱）：`tests/test_map_anchors.py` 照跑。
- 落刀时清偿 `DEF-20261210-01`（本案）、`DEF-20261210-02`、`DEF-20261210-03`（已并入本批）。
- 人工复核：`shared/*.md` 属永远人工路径（`closeout.md` 步骤 3），落刀由维护者确认。

## §7 设计变更说明（大白话）

- **以前**：照契约走到这些行，会让人往已经不用的台账记一笔、去一个已经不存在的知识库查出处、跑一个本仓没有的脚本，或者敲一条旧布局的命令路径，只能跳过或自己猜。
- **以后**：每一行都指向现在真正在用的落点——`duty-review/QUEUE.md` 的待拍板区和观察室、`duty-review/bugs.md` 里所属环的段落、`DESIGN.md` 的决策行、源仓 `proposals/` 里的提案和评审记录、Atlas 源仓根目录下的脚本路径、现行的校验器和测试命令。
- **为什么改**：治「契约里有一批行永远做不了」。这是继 `ATLAS-UPSTREAM.md` 那 12 处之后，同一族的其余部分。
- **谁感觉到变化**：主要是改 Atlas 自身的人。采纳仓里这几行要么只对 Atlas 源包开发有意义（已写明），要么写明了采纳仓的做法。有一处例外：E2E 契约里「后端 AC 覆盖由哪个校验器承载」改成了现行的那个，采纳仓下次升级后读到的是正确名字。机器行为零变化。

## §评审记录

**方法**：两路独立只读评审（tech-proposal-reviewer），复述审查法——每轮先只读提案写两段独立复述，再核锚点。意见四分法处置。

**第一轮**（针对 v1「`shared/closeout.md` 8 处」）：评审 A 修后通过（4 条 P1 + 5 条 P2）；评审 B 修后通过（5 条 P1 + 4 条 P2）。

| 处置 | 意见（A / B 合并去重） | 落点 |
|---|---|---|
| 必修 | A / B：v1 称「同族命中全部在这 8 行」不成立，各自补出多处 | 全量重新清点（§3） |
| 必修 | A / B：结语新文把结论落点写成只有三本账的闭集 | ⑨ 改为非闭集表述 |
| 必修 | A / B：观察事项去向没写写通道与必带字段；「采纳仓走下一行通道」语义不对 | ⑧ |
| 必修 | A：待决议题的新落点比原意窄 | ⑦ 加 `DESIGN.md` §14 未决项 |
| 采纳 | B：步骤 2 执行位置与采纳仓可达性 | ② 注释；⑦⑧ 写明采纳仓做法 |
| 采纳 | A / B：不存在的校验器、登记台账类漏项、旧布局路径其余各处、知识库引用 | ①、⑩–⑯、⑱㉒㉓ |
| 采纳 | B：数字口径、`.no-negative-echo` 事实、证据样本、范围陈述、术语解释 | §1 §2 §4 |
| 采纳 | A：分型口径、D156 留出验证状态、`docs/guide/` 三组另批 | §2 §5 §4；`DEF-20261210-02` |
| 否决 | 同批改 `scripts/backflow.py` 的 `atlas/…` | 该工具只在双树布局下可用，该布局下路径成立（第二轮 A、B 均同意） |

**第二轮**（针对 v2「10 个文件 22 处」）：两路均逐字核对 22 处现文与 HEAD 一致、行号无漂移，新文落点全部存在。评审 A 修后通过（3 条 P1 + 4 条 P2）；评审 B 修后通过（2 条 P1 + 4 条 P2）。

| 处置 | 意见（合并去重） | 落点 |
|---|---|---|
| 必修 | A：结语新文把 `archive/` 当成仓内留档处，但该目录不入库；并漏了被否方案的正式落点 | ⑫ 改为 `DESIGN.md` §12 决策行或 `proposals/` |
| 必修 | A：预算击穿的新文没说记在 `bugs.md` 哪一段，照做可能新开分节被当成新环 | ⑪ 写明所属环段、不另开分节 |
| 必修 | A / B：`shared/independent-review.md:181` 指向已退役知识库，漏项 | ⑰ |
| 必修 | B：「台账挪卷」写法与单源正文不一致，门册里 M12 的描述写错断言片段 | ㉔–㉗ |
| 采纳 | A / B：①、⑪、⑬ 的采纳仓说法不齐 | 各处补「住 Atlas 源仓」与采纳仓做法 |
| 采纳 | B：分发文件数应为 10 个；残留检查须把退役记录列为不动项 | §4 §5 |
| 采纳 | A / B：回归入口与 RUNBOOK 的说法统一 | ㉑ 改为 `npm test`；初稿写的命令含具体测试框架名，全量测试的「契约面不得出现框架名」用例报红后改正 |
| 采纳 | A：`docs/map` 两处 `check-all.py` 写法 | 并入 `DEF-20261210-02` 的范围说明 |
| 采纳 | B：`scripts/atlas_check.py:77` 等三处退役记录 | §4 列为不动项 |
| 采纳 | B：补明回灌工具在单树采纳仓以退出码 2 结束 | §4 |
| 否决 | 把 skill 正文里的「台账随批挪卷」并入本批 | 改 skill 正文须附 Tier A 回归绿灯，登记 `DEF-20261210-03` |
| 存疑 | 无 | — |

**第三轮**（针对 v4 新增的 ㉘–㊲ 与 §5）：两路均逐字核对新增 10 处现文与 HEAD 一致，并各自独立核实 §5 的四条事实全部成立。评审 A 修后通过（2 条 P1 + 3 条 P2）；评审 B 修后通过（2 条 P1 + 5 条 P2）。

| 处置 | 意见（合并去重） | 落点 |
|---|---|---|
| 必修 | A：改 skill 判据须补措辞钉，回归对照不能替代 | §6 落刀时补正断言与删句变异 |
| 必修 | A：门册记为「对照已跑绿」，与初稿「骨架未建立」的写法对照读有矛盾 | §5 改为中性表述并补该事实 |
| 必修 | B：采纳指南「机制五」仍教 v1 校验器与旧基线路径 | ㊳ |
| 必修 | B：E2E 契约第 182 行仍点名已退役校验器 | ㊴ |
| 采纳 | A / B 与作者复核：同一校验器名在 E2E 契约、门册、门禁文档还有指令性引用 | ㊵㊶㊷㊸㊹ |
| 采纳 | A：第 3 条应写「代码中不存在」而非「无满足记录」 | §5 |
| 采纳 | A：「1.6 项目级资产更新」仍是现行步骤，不应删掉 | ㉛ 补半句 |
| 采纳 | A：另一份概念文档让人执行不存在的 `atlas apply` 命令 | ㊻ |
| 采纳 | B：地图里的「105 文件」是过时的手写数字；两处命令写法统一 | ㉟ ㊱ |
| 采纳 | B：指南成熟度行的版本号停在旧版 | ㊺ |
| 采纳 | B：章节跳号 | §5–§7 顺编 |
| 采纳 | A / B：`comparison.md` 的 v1 描述不宜只换名字 | §4 不动项 |
| 存疑 | 无 | — |

## §拍板记录

- **拍板**：2026-12-10，维护者原话「都按你推荐的来」⇒ 批准落刀；`docs/guide/backend-abi-v2.md` §10 采用 §5 方案一（文档对齐事实）。
- **落刀批**：§3 的 47 处文本落改；`tests/test_skill_apply.py` 补闭环钩子三项的措辞钉（正断言 + 三条删句变异 + 一条改回旧措辞的变异，摘守卫即红）；`CHANGELOG.md` `[Unreleased]` 一行；`DEF-20261210-01`、`DEF-20261210-02`、`DEF-20261210-03` 随批清偿；QUEUE 案 17 结案。落刀批不含发版。
- **验收**：见提交说明；全量测试在落刀提交的干净工作树上跑。
- **落刀后修正**：㉑ 的新文初稿把具体测试框架名写进了 `shared/gates.md`，违反 `shared/global-rules.md` §1；全量测试 `tests/test_no_framework_names.py` 报红后改为不含框架名的写法，并全批复查本批改动里无其它框架名引入。
- **落刀后补遗**：维护者追问「为什么记在不动项」，复核确认那 4 处属于「该改而未改」、既未现在做也未登记后置，不合后置三态；已同日补改（㊽–㊿），随补遗提交入库。
