---
name: atlas-issue-fix
description: >
  仅用于 Atlas 源仓维护者修复 GitHub issue；不适用于采纳仓——采纳仓的缺陷/变更回推走 atlas-change。
  流程：先取证与分诊；凡触及契约/门/共享内核等慢车道改动面，先写 RFC、过 A/B 双评与维护者拍板，
  通过前不改实现代码；不触慢车道面的小修走 Red First + 最小 diff；收口按 closeout 触发表。
  Use when 用户要求修 Atlas issue / 处理 github issue / 修维护者反馈 / 复现并修复 issue /
  把这个 issue 修一下；不要用于采纳仓业务缺陷回推（用 atlas-change）。
---

# atlas-issue-fix — 修 Atlas 自己 GitHub issue 的标准流程

## 0. 适用边界

- 只在 **Atlas 源仓**（有 `proposals/`、`shared/closeout.md`、`scripts/atlas_check.py`，
  无 `.atlas/VERSION`）使用。
- **不适用于采纳仓**的缺陷/需求变更回推 → 用 `atlas-change`。
- 不适用于外部文章/方案收编 → 走 `atlas-ablate` 或 proposal 评估流程。

## 1. 开工前必做（未分诊不得编辑任何文件）

先把 issue 全文连同评论读出来：
`gh issue view <N> --json title,body,labels,state,comments`。
然后在回复开头写一行：
`分诊：路径=<快车道小修|慢车道方案|结案>｜改动面=<快车道|慢车道|不适用>｜依据=<file:line / 命令输出 / issue #>`

按顺序判五件事：

1. **是不是已修 / 已有裁决**
   - `git log --oneline -20 -- <相关路径>`；查 `proposals/`、`duty-review/QUEUE.md`、`duty-review/bugs.md`。
   - 续报先核对原 issue、修复提交和原 RFC 理由：用修复版重放反例，区分同案重投、修法偏离原意和新边界。不能仅凭「复验」字样判重复。
   - 源仓新缺陷按 `duty-review/README.md` §4 入库。流水线上报先查重、脱敏并核实投递授权；新报走 `atlas report`，已有离线记录只用 `atlas report --sync-offline <文件>`，不把队列文件当正文重投。
   - 已修且出库：回 issue 给提交/发版锚，不重做。
   - 想推翻已落裁决：先给旧行号 + 新证据（DR1），否则进废案区。
2. **改动面车道（先定这个，优先于问题类型）**
   - 快车道：仅 `skills/`、提示面、指路文案。
   - 慢车道：`shared/`、`rings/`、`validators/`、`scripts/`、`_support/`、`templates/`、
     `patches/`、`install.py`、门判据、装配行为。
   - 拿不准 ⇒ 按慢车道。
3. **问题类型**
   - 产品/实现缺陷：有稳定复现、错误输出或失败用例。
   - 流水线设计冲突：规则/门/校验器/共享内核本身造成摩擦，或 issue 是 `design-conflict` 上报。
   - 环境红 / 非缺陷 / 不修：给证据结案；环境红登记 `duty-review/env-reds.md`；不建任务卡凑流程。
4. **路由（硬规则）**
   - **凡改动面触慢车道，无论问题类型，一律走 §2（RFC + A/B 双评 + 维护者拍板）**；
     即使它是「可稳定复现的小修」也一样。例外只有维护者在 issue/会话中明确授权直接修，
     且该授权原话已记入回复或 QUEUE。
   - §3 只适用于**不触慢车道面**的小修。
   - 可稳定复现的缺陷在慢车道面上 = 慢车道方案（§2）；不能因「复现明确」降级到 §3。
5. **开工注入与并行会话状态**
   - 按改动面所属环 `grep -n "同根归纳" duty-review/bugs.md` 读命中环段（条款单源 =
     `shared/closeout.md` §0 步骤 0）；写 `bugs.md`/`QUEUE.md` 一律走
     `python3 scripts/atlas_ledger.py append`。
   - `git status --short`；并行会话未提交的在飞文件不读作最终态、不修改、不 `git add`。
   - 只 `git add` 本批文件，永不 `git add -A`。

## 2. 慢车道：方案 + 双评 + 维护者拍板，通过前禁止落实现代码

1. 在 `proposals/` 写 `RFC-YYYYMMDD-NN-<slug>.md`（编号取现有最大号顺延）。至少包含：
   - 现象与取证（file:line / 命令输出 / issue 引文，不写产品业务上下文）；
   - 决策与取舍（含最强反方 + 证伪条件）；
   - 改动面清单、验收断言、兼容性影响；从触发形态查写入者、读取者、独立计算者，沿调用链找同一行为的其他实现。原表逐项写「入口/输入 → 应同或应异 → 同修或不适用的理由 → 验证」，未命中写检索范围。新增名单须说明为何不能复用既有判据。
   - 门类 RFC（新增门/WARN 升 FAIL）按 `RFC-20261223-03` 附 `research/decisions/` 决议记录；
     非门类写「不适用（非门类）」。
2. 派 **A/B 两路 fresh-context 独立评审**（只读不改）：
   - A 路：正确性 / 不变式 / 边界 / 安全性；
   - B 路：最小性 / 契约一致性 / 可落地 / 测试与门覆盖。
   - 留痕 `proposals/REVIEW-YYYYMMDD-NN-a-<slug>.md`、`-b-...`。
   - r2+ 复核派工单写明 §2.3 的五项复核范围（不做全仓复读探索；范围外只报不查）。
3. 处理 findings：Critical/Major 必须修复或驳回并给证据；Minor 逐条回应。修订后复评，
   直至两路结论为「通过」或「修后通过」。
   **复核（r2+）范围 = 五项**（`RFC-20261224-02`）：① r1 findings 清单 ② RFC §6 处置表
   （逐条核对：已处置 / 未处置 / 部分）③ 自批基线的全部 diff（`git diff <批基线>..<复核时 HEAD>`；
   批基线 = r1 留痕 / 派工单记录的 `git rev-parse HEAD`，**不用 tag**；r1 审的 RFC 文本
   未提交时 RFC 侧对照 = §6 处置表 + r1 REVIEW 留痕）④ 新增 / 改动用例 ⑤ 落刀记录
   （变异证明 / 验证数）。复核须**跑本批相关测试 + 对新增纯函数做最小 `/tmp` 探针**；
   与处置或 r1 finding 均无对应关系的新增 hunk 单列复核；**以五项为界、范围外只报不查**
   （需要时按 finding 定向取证，不扩为全仓复读）。
4. **维护者拍板（`shared/global-rules.md` §7 用户确认门）**：
   - 跨项目通用模板/校验脚本/契约变更、改 `AGENTS.md` 指针段或装配接线、覆盖/删除已有产物、
     改 `stack-profile.yaml` 必须取得维护者明确确认；agent 的独立评审通过不替代人工拍板。
   - 维护者在 issue/会话里直接要求修本 issue（如「这个问题也修一下」）视为该范围的授权；
     若要落成 RFC 批次，把维护者原话经 `atlas_ledger.py append` 记入 `duty-review/QUEUE.md`
     的已拍待落刀区。
   - §7 四条签名之外的设计变更，若维护者未在会话中明确拍板，先问再落。
5. **双评通过 + 拍板完成前只可改 RFC/评审留痕，不得编辑实现文件**（含 `_support/`、
   `scripts/`、`validators/`、`shared/`、`templates/`、`tests/`）。
6. 修改者不得靠既有「判不立项/维持现状」旧裁决挡维护者本次明确诉求；但设计冲突仍须
   先走 §2 的方案评审。

7. **提交前独立复验**（重报修复或慢车道缺陷修复，纯文案除外）：复用实现审查中的 fresh-context 只读审查者；无现有审查时由非作者独立复核。重放原触发形态和另一个入口或失败点，判据类附真实样本@commit 和应判不中的反例。
   - 原报告每个根因一行：输入、预期、实际、差异解释与残留。残留未清或无法验证不得收口，修正后只重跑受影响项，逐轮追加结果。本案残留不另建单，独立新案来源按 `shared/global-rules.md` §15。

## 3. 快车道 / 小修：Red First + 最小 diff

1. **复现**：给出稳定复现的命令/输入/环境；复现不了就回 issue 补证据，不猜。
2. **先红测试**：写一条必红断言（`shared/closeout.md` 步骤 4 A 档）。红必须是断言失败，
   不是导入/收集/夹具错误。
3. **纵向切片**：一条行为 → 一条红断言 → 最小实现到绿 → 下一条；切片内只跑目标测试子集。
4. **最小 diff**：同一行为的兄弟实例不算无关重构，逐项核对并守住授权范围；空值/边界/特殊字符兜底。
5. **回归范围与 bug 台账**：
   - 查调用方与相邻门；逃逸缺陷必须补可复现回归或 M 系列变异钉。
   - 新流水线缺陷按环登记进 `duty-review/bugs.md`（经 `atlas_ledger.py append`，带日期/状态/
     族/证尾缀，见 `duty-review/README.md` §2）；完全确认修复后按出库规则删除该行。
   - 已修未出库的存量条目：修完且验证通过后出库。

## 4. 测试与门（入口命令；判据单源）

- 测试三层联动、血缘与夹具重录口径、`ATLAS_TEST_ENV` 全量命令：逐字以源仓 `AGENTS.md`
  为单源，本 skill 不复制。改测试前先回读该节。
- 快检入口：`pytest tests/test_platform_skips.py tests/test_map_anchors.py tests/test_canonical_consistency.py -q`
- 改包内件/脚本/校验器：`python3 scripts/atlas_check.py --fast`；
  `python3 tests/test_install_selfcheck.py`；空目录探针：
  `rm -rf /tmp/probe && mkdir -p /tmp/probe && bash install.sh --target /tmp/probe --force`。
- 新增 skill：`tests/test_install_selfcheck.py::NON_RING_SKILLS` 加名；`shared/gates.md`
  白名单文案同行改；`docs/map/index.md` 的 skills 计数锚同步；`SKILL.md` 字符数 < 20000；
  改装配载荷时按「本批提交 → 该提交的干净 worktree 隔离录制候选 → 人工核准后单独提交快照」对账。
  用 `proposals/RFC-20261103-04-installer-golden/harness.py --check` 核对八场景；行为变化不得靠重录掩盖。
- 门判据改动：按 `shared/global-rules.md` §6 做四段变异证明（基线 GREEN → 注入 RED →
  逐字节还原 → GREEN），并在 `shared/gates.md` 登记 M 编号。

## 5. 收口（唯一真相源：`shared/closeout.md`）

1. `python3 scripts/closeout_derive.py --diff-base <ref>` 派生本批必跑步骤，按输出逐条跑；
   契约/CI/依赖改动会派生步骤 3（人工审批，agent 不得代签）；缺陷修复语义行 4（A 档七检查点）
   不进派生输出，由 §3 承载、收口人读表自查。
2. 步骤 1 门自检逐行读：`SKIP` 是结论不是通过；`FAIL` 当场查因或入 `bugs.md`。
3. 步骤 2 装配面核对：selfcheck + 空目录探针；改了副本面再对账。
4. 步骤 5 回灌：触装配面的 `feat`/`fix` 批在 `CHANGELOG.md` `[Unreleased]` 至少一行；纯
   `docs`/`test`/`chore` 批豁免（`shared/closeout.md` 批次 changelog 规则；guard 目前 shadow）。
5. 步骤 7 提交：重报修复与慢车道缺陷修复（纯文案除外）先核对 §2 的复验结论；只 `git add` 本批文件；提交信息写交付面（做了什么/判据/取证），不写会话
   被否方案；RFC 状态回填只放在后续提交（避免 amend 自指）。
6. 步骤 13 清账：`python3 scripts/atlas_defer.py report`；存在到期 open 项不得宣称收口完成。
7. 回 issue：给证据、提交/发版锚；引用真实编号（`#N` / `M*` / `D*`），不造编号；可关闭时按
   issue 状态更新或评论说明。

## 6. 红线

- 未分诊不编辑；慢车道未过双评 + 拍板不写实现代码。
- 不 `git add -A`；不碰并行会话在飞文件；不把工作树未提交文件当最终态。
- 不把「已按本流程执行」当证据；证据 = 命令输出 / 文件路径 / 提交。
- `proposals/` 或 `docs/` 写「后续 / 暂时 / 阶段 2 / 等条件成熟」等后置措辞时，同一行
  必须带真实 `DEF-YYYYMMDD-NN`；否则要么现在做，要么走 `atlas_defer.py add` 登记，要么
  写明确不做。
