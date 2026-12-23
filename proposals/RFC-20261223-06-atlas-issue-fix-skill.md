# RFC-20261223-06 · Atlas 源仓 issue 修复标准流程 skill（atlas-issue-fix）（r2）

- **状态**：定稿（r2 经 A/B 双评通过，2026-12-23）
- **日期**：2026-12-23 · **owner**：@sunwenzhe
- **依据**：`AGENTS.md`、`shared/closeout.md`、`duty-review/README.md`、`shared/global-rules.md`、`shared/gates.md`；本会话 #118 抢跑事故（未分诊、未走 RFC/双评即修改 `_support/bug_backflow.py`，被维护者叫停并回退）
- **基线**：HEAD `ae9f6ed`；工作树另有 RFC-20261223-04 与 RFC-20261223-05 在飞件，不属于本批
- **档位 / 车道**：主改 `skills/` 提示面（快车道）；伴随装配白名单文案、地图计数与 golden 重录，不修改任何门判据
- **决议记录**：不适用（非门类）
- **双评留痕**：r1 A 路 `proposals/REVIEW-20261223-06-a-atlas-issue-fix-skill.md`（修后通过，0C+6M）；B 路 `-b-`（修后通过，2C+3M+7m）

---

## 1. 现象与取证

### 1.1 缺口

Atlas 源仓修 GitHub issue 的规则分散在四处，但没有一个 agent 入口把它们串成可执行流程：

| 载体 | 覆盖 |
|---|---|
| `AGENTS.md` | 后置三态、自仓 TDD 顺序、测试三层联动、门命令 |
| `shared/closeout.md` | 触发表、步骤 0/1/2/3/4/5/7/13、A 档 7 检查点、D156 留出验证 |
| `duty-review/README.md` | 新 bug 入 `bugs.md`、DR1–DR5、账本写通道、出库判据 |
| `skills/atlas-change/SKILL.md` | 采纳仓的变更/缺陷回推与 finish 封印（不是源仓 issue 修复） |
| `proposals/` + `REVIEW-*` | 慢车道 RFC + A/B 双评的实际做法 |

结果：修 Atlas issue 时模型容易直接改代码，跳过「先判类型/车道 → 慢车道先 RFC + 双评」。

### 1.2 现场反例（2026-12-23，#118）

- issue #118 是流水线设计冲突（回推冲突噪声/ID 漂移），不是单点代码缺陷。
- 本会话第一反应是直接修改 `_support/bug_backflow.py`（已回退），未走分诊、未写 RFC、未派双评。
- 维护者叫停后回到正确顺序：先写方案 → A/B 评审 → 通过后落刀。
- 这正是 skill 应拦住的分支：**凡触慢车道改动面，方案评审与维护者拍板通过前不得编辑实现文件**。

---

## 2. 决策

### 2.1 形态：薄路由 + 硬闸，不复制正文

- 新增 `skills/atlas-issue-fix/SKILL.md`，只写：
  1. 适用边界（仅 Atlas 源仓维护者；采纳仓走 `atlas-change`）；
  2. 开工前分诊（是否已修/已有裁决 → 改动面车道 → 问题类型 → 路由）与「未分诊不编辑」硬闸；
  3. 慢车道：RFC 写作要点 + A/B 双评 + 维护者拍板，通过前禁止落实现代码；
  4. 快车道：复现 → Red First → 最小 diff → 回归范围；
  5. 测试门/收口命令入口与红线；细节一律指回单一真相源（`AGENTS.md`/`shared/closeout.md`/`duty-review/README.md`/`shared/global-rules.md`）。
- 写入 `SKILL.md` 的正文（r2 草案，评审对象）：

```markdown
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
   - 改动面清单、验收断言、兼容性影响；
   - 门类 RFC（新增门/WARN 升 FAIL）按 `RFC-20261223-03` 附 `research/decisions/` 决议记录；
     非门类写「不适用（非门类）」。
2. 派 **A/B 两路 fresh-context 独立评审**（只读不改）：
   - A 路：正确性 / 不变式 / 边界 / 安全性；
   - B 路：最小性 / 契约一致性 / 可落地 / 测试与门覆盖。
   - 留痕 `proposals/REVIEW-YYYYMMDD-NN-a-<slug>.md`、`-b-...`。
3. 处理 findings：Critical/Major 必须修复或驳回并给证据；Minor 逐条回应。修订后复评，
   直至两路结论为「通过」或「修后通过」。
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

## 3. 快车道 / 小修：Red First + 最小 diff

1. **复现**：给出稳定复现的命令/输入/环境；复现不了就回 issue 补证据，不猜。
2. **先红测试**：写一条必红断言（`shared/closeout.md` 步骤 4 A 档）。红必须是断言失败，
   不是导入/收集/夹具错误。
3. **纵向切片**：一条行为 → 一条红断言 → 最小实现到绿 → 下一条；切片内只跑目标测试子集。
4. **最小 diff**：不顺手重构无关代码；空值/边界/特殊字符兜底。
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
  installer golden 按「先落本批提交 → 在该提交的临时 worktree 里
  `harness.py --record` → golden 作第二批提交」录制；预期动 `fresh.json`/`update.json`/
  `dry-run-fresh.json` 与 `guard-dirty`/`guard-untracked` 的包文件哈希（新增 skill 与
  `shared/gates.md` 文案变会改载荷）；出现这些之外的差异即烤入并行 WIP，作废重录。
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
5. 步骤 7 提交：只 `git add` 本批文件；提交信息写交付面（做了什么/判据/取证），不写会话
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
```

### 2.2 装配与门面同步

| 文件 | 改动 |
|---|---|
| `skills/atlas-issue-fix/SKILL.md` | 新建（上节正文） |
| `tests/test_install_selfcheck.py` | `NON_RING_SKILLS` 增 `issue-fix`（否则环退役对称判据把非环 skill 当幽灵环） |
| `shared/gates.md`（`:112` 行，行内改不增删行） | 非环 skill 白名单文案补 `issue-fix` |
| `docs/map/index.md`（`:114`） | `〔数:skills=9〕` → `〔数:skills=10〕`（`test_map_anchors.py` 机器门） |
| `docs/map/atlas-map.html`（`:600`） | `skills/` 文件条目计数 `8 个` → `10 个`（手工文案，顺带对齐实况） |
| `proposals/RFC-20261103-04-installer-golden/*.json` | 按 §4 的提交后临时 worktree 时序重录；预期动 `fresh.json`/`update.json`/`dry-run-fresh.json` 与 `guard-dirty`/`guard-untracked` 的包哈希（skill 与 gates 文案变） |
| `CHANGELOG.md` `[Unreleased]` | 一行：新增 `atlas-issue-fix` skill + 白名单/地图/golden 同步 |

**不改**：`install.py`（已按 `skills/*` 全量装配）、`atlas-change`、`shared/closeout.md`、
`AGENTS.md`（§7 需维护者确认；本批不合入指针行，见 §4 风险）、`patches/project-wiring/`。

**明确不做**：
- 清理 `NON_RING_SKILLS` / gates 白名单里的存量幽灵项 `release`、`bug`（非本批引入，不在本批范围）。
- 修 `docs/ecosystem/skills.md`、`docs/guide/quick-start.md` 的存量技能清单漂移（非本批引入、
  无机器门；本批只保证 `docs/map` 数字锚与实况一致）。

---

## 3. 验收与验证

1. `skills/atlas-issue-fix/SKILL.md` 存在，字符数 < 20000（`tests/test_canonical_consistency.py`
   判据⑧）；frontmatter `name` 与目录名一致（`install.py` 装配自检校验，人工复核）。
2. `python3 tests/test_install_selfcheck.py` 绿（含环退役对称：非环白名单已含 `issue-fix`）。
3. 空目录探针 `rm -rf /tmp/probe && mkdir -p /tmp/probe && bash install.sh --target /tmp/probe --force`
   exit 0，且 `.agents/skills/atlas-issue-fix/SKILL.md` 落到装配面。
4. `python3 scripts/atlas_check.py --fast` 绿；`tests/test_canonical_consistency.py`、
   `tests/test_map_anchors.py`、`tests/test_platform_skips.py` 绿。
5. 全量 `ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q` 绿。
6. 流程反例核对：#118 这类「慢车道设计冲突」被 skill §1 第 4 步（路由硬规则：改动面触慢车道
   一律走 §2）与 §2 第 5 条（通过前禁落实现文件）明确挡住。
7. **`atlas eval host` 对照：明确不做**。理由：本批为纯新增路由 skill 文件，既有 9 个 skill
   与全部门行为零变化，对照无 treatment 臂可测；如后续要测发现率，另立观察项（不阻断本批）。

---

## 4. 风险与未采纳方案

1. **skill 随包装配到采纳仓**：采纳仓会看到 `atlas-issue-fix`。接受并在 description 开头与 §0
   明示「仅 Atlas 源仓；采纳仓走 atlas-change」；不改安装器过滤（会改装配行为与 golden）。
2. **与 `shared/closeout.md` 重复导致漂移**：skill 只写路由与命令入口，详细判据用路径引用；
   三层联动/`ATLAS_TEST_ENV` 逐字指回 `AGENTS.md`（r1 的复述已删）。若 closeout 步骤变化，
   skill 的指针由 closeout 触发表与测试门覆盖（本批不改判据，无新增机器门）。
3. **skill 生效依赖宿主按 description 匹配的残余风险**：#118 现场暴露了源仓 `AGENTS.md`
   常驻面无 issue 修复路由。本批不直接改 `AGENTS.md`（`shared/global-rules.md` §7 要求
   维护者明确确认）；**升格触发**：再出现一次「未分诊/未双评即改慢车道实现」的抢跑实证
   ⇒ 提请维护者确认后在源仓 `AGENTS.md` 加一行指针，或上机器绊线。
4. **未采纳**：新建 `AGENTS.md` 指针段/改 `patches/project-wiring/`——后者是采纳仓接线，
   不是源仓维护者流程；放进包装配反而误导目标项目 agent。前者待升格触发或维护者拍板。

---

## 5. 评审记录

- r1 A 路：修后通过（0 Critical + 6 Major）。Major：map skills 计数锚漏改、步骤 3 人工审批
  漏位、缺 closeout §0 病案注入与 bugs.md 生命周期、§4 复述 AGENTS.md、golden 时序矛盾、
  AGENTS 指针残余风险未声明。r2 已逐条采纳。
- r1 B 路：修后通过（2 Critical + 3 Major + 7 Minor）。Critical：map skills 计数锚、问题类型
  与车道判定自相矛盾（r2 改为「改动面优先」硬规则）。Major：缺维护者拍板、§4 复述、
  eval host 豁免未声明（r2 明确不做+理由）。Minor 已采纳：探针前置命令、CHANGELOG 口径、
  `G1` 行话改白话、description 负边界前置+触发词、gh issue 带 comments、验收引用、golden
  仅 fresh/update、文档清单漂移明确不做。
- r2 复核：A 路「通过」（6 Major 中 5 项闭合、B 路 Critical 闭合；2 条机械项已修正：
  golden 预期集补 `dry-run-fresh.json`、A/B 留痕文件已落盘）；B 路「通过」（无阻塞项）。
- 留痕：`proposals/REVIEW-20261223-06-a-atlas-issue-fix-skill.md`、
  `proposals/REVIEW-20261223-06-b-atlas-issue-fix-skill.md`。
