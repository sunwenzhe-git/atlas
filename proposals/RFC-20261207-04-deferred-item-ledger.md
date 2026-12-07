# 提案标题：通用后置项协议（Deferral Protocol）

> 提案编号：RFC-20261207-04  
> 提案作者：@sunwenzhe（Agent 协作起案）  
> 关联状态：已实施（2026-12-07）· 第三稿（通用化重写）  
> 影响范围：通用能力（`scripts/atlas_defer.py`、`validators/validate_deferred.py`、`shared/schemas/deferred.json`）| 项目态（`.atlas/deferred.json`）| 收口（`shared/closeout.md`）| 规则（`shared/global-rules.md`）| 出厂测试（`tests/`）  
> 演进车道：慢车道（触及 `scripts/`、`validators/`、`shared/`、`tests/`）
>
> 评审留痕：首轮 / 二轮双评 FAIL；第三稿按 findings 通用化重写并通过子 agent 评审（4 Major + 4 Minor 全部修复）；2026-12-07 落地

---

## 1. 现象与取证 (The Problem & Evidence)

### 1.1 触发形态（抽象）

- **规则 / 环节**：任何“现在不做、以后再做”的事项——能力建设、契约迁移、适配器退役、门禁接线、兼容层删除、观察项转正。
- **触发时机**：方案评审、代码实现、文档收口时，作者用“后续”“暂时”“阶段 2”“等条件成熟”“以后再补”等措辞把事项推后。
- **具体行为**：后置项**没有统一宿主**——既不在当前改动里，也没有进入带触发器、到期日、负责人和清偿判据的账本。时间一长，作者忘了、后续维护者不知道，事项永久悬空；旧实现与旧契约长期并存，逐步变成“没人敢删”的冗余。

这不是某一个版本的特例，而是所有版本共有的结构：**退役有流程，后置没有流程**。

### 1.2 客观证据与既有零件

仓库已有局部机制，但都不覆盖“通用后置”：

| 既有零件 | 覆盖范围 | 缺口 |
|---|---|---|
| `.atlas/tasks/<id>/deferred.md`（`shared/single-source.md`） | 单任务的工作流缺陷；状态 `开放｜已修·待复验｜已出库` | 只服务 workflow 缺陷，不覆盖跨版本的架构/迁移/退役后置 |
| `shared/global-rules.md` §11 退役三件套 | 退役**发生时**的声明、七类面清单、传播义务 | 不负责“什么时候开始退役” |
| `templates/prd/domain.md` 的 `prd_schema: 1` 缓冲 | 单个字段的日期门：之前 WARN、之后 FAIL | 一次性硬编码，不是通用账本 |
| `proposals/BACKLOG-execution-layer.md` | 能力级长期待办 | 明确“只登记能力，不授权实现”，无触发器、无到期门 |
| `duty-review/QUEUE.md` 观察室 | 观察项的 owner / 补验期限 / 升室判据 | 散文行，无机器到期门；只覆盖巡检观察 |

结论：缺的不是“再写一条纪律”，而是**一个通用、可机器判定的后置项载体**。

---

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)

提供一套通用后置项协议，任何 Atlas 管理的项目（含 Atlas 源包自身）都可以用：

1. **三态原则（硬）**：任何事项只有三种合法处置——**现在做 / 登记后置 / 明确不做**。没有第四态“以后再说”。登记后置必须同时给出“为什么现在不做”和“何时必须还”。
2. **账本**：项目根 `.atlas/deferred.json`（项目态，不随安装覆盖），schema 为 `shared/schemas/deferred.json`。
   ```json
   {
     "schema_version": 1,
     "items": [
       {
         "id": "DEF-20261207-01",
         "title": "一句话说明被后置的事",
         "why_not_now": "为什么现在不能做",
         "created_at": "2026-12-07",
         "trigger": {"type": "date"},
         "expires": "2027-01-31",
         "owner": "@someone",
         "surfaces": ["门", "校验器"],
         "closeout": {
           "kind": "delete",
           "delete_paths": ["validators/old_gate.py"],
           "forbid_contains": [
             {"file": "scripts/atlas_check.py", "contains": "old_gate", "scope": "code"}
           ],
           "ref": ""
         },
         "status": "open",
         "reason": ""
       }
     ]
   }
   ```
   字段约束：
   - `id`：`DEF-YYYYMMDD-NN`，全账本唯一；
   - `trigger.type`：阶段 1 只接受 `date` 与 `event`；`version` / `task_count` 出现即 exit 2；
   - `date`：`expires` 必填且为 `YYYY-MM-DD`；
   - `event`：`{file, contains}` 或 `{file, exists}` 或 `{file, absent}`，三者互斥其一；
   - `surfaces`：七类面（状态标签 / 输入链 / 门 / 校验器 / 模板 / 装配项 / 规则）的非空子集；
   - `closeout.kind`：`delete | rehome | accept`；
   - `delete_paths`：项目根相对 POSIX 路径，禁止绝对路径与 `..`；**新增时路径必须存在**（防空指针债务）；
   - `forbid_contains.scope`：`code`（默认，仅 `.py`，先用 `tokenize` 剥注释/字符串再查）或 `text`（原文，非 `.py` 只能 `text`）；
   - `status`：`open | done | dropped`；`dropped` 必须写 `reason`，且条目保留在账本中。
3. **CLI**：`scripts/atlas_defer.py`（源包态）与装配态 `atlas defer`：
   ```text
   atlas defer add --title ... --why ... --trigger date --expires YYYY-MM-DD \
                   --owner @x --surface 门 --closeout delete --delete-path ... [--forbid-contains FILE:SYMBOL]
   atlas defer list [--open|--due|--json]
   atlas defer close <id> --ref <sha|REVIEW-...|path>
   atlas defer drop <id> --reason ...
   atlas defer report [--unregistered]
   atlas defer scan [--diff-base HEAD]
   ```
   - `add` 原子写（临时文件 + `os.replace`）；
   - `add` 校验 `delete_paths` 当前存在、`id` 不重复、字段齐全；
   - `close` 校验 `ref` 可解析（见下）；
   - `report` 输出 open / 到期 / dropped / 未登记后置措辞。
4. **到期门**：`validators/validate_deferred.py`，由 `atlas_check` 调用：
   - 账本不存在 ⇒ `N/A`（exit 0）；项目未使用该能力时不阻断；
   - 非法 JSON / schema 违规 / 重复 `id` / 未知 `status` 或 `trigger.type` ⇒ exit **2**；
   - `status=open` 且触发器已满足 ⇒ exit **1**；
   - `status=done` 且 `delete_paths` 仍存在，或 `forbid_contains` 仍命中代码 ⇒ exit **1**；
   - `status=done` 且 `ref` 不可解析或命中占位词（`待补|TBD|TODO|^-+$`）⇒ exit **1**；
   - `status=dropped` 且无 `reason` ⇒ exit **2**；
   - 临近 `expires`（30 天内）⇒ WARN，exit 0。
   触发器语义只有一条：**门在“当前状态已满足”时变红**。登记时如果已经满足，就立即红——这是诚实结果，不另设“登记即命中”的特殊分支（二轮评审指出的自相矛盾由此消除）。
5. **源包自身的门**：源包没有 `.atlas/validators/` 目录，`atlas_check` 的外部校验器循环会 SKIP。因此增加 `tests/test_deferred_ledger.py`：
   - 断言源包根存在 `.atlas/deferred.json`（防删账本绕过）；
   - 对真实账本跑 `validate_deferred`，要求 exit 0；
   - 覆盖 §4 的坏输入矩阵。
   `pytest tests/` 是发版必跑，源包的门由此真正执行。
6. **收口清账**：`shared/closeout.md` 增加步骤 **13「清账」**（现有步骤为 1–5、7–12；步骤 6 空号不复用），触发行登记为「任一工作单元收尾 | 1 → 13」；`scripts/closeout_derive.py` 的触发表同步。收口清单必须报告 open / 到期 / 未登记后置数；存在已到期 open 项时不允许宣称收口完成。
7. **未登记后置：报告 WARN + 文本门阻断（2026-12-07 修订）**：
   - `atlas defer report --unregistered` 继续做全仓措辞报告（WARN，只提醒）；
   - 新增 `atlas_check` 的「后置登记」门：只扫**本次新增**的 `proposals/`、`docs/` 行（`git diff HEAD` 新增行 + 未跟踪 `.md`），命中后置措辞且同一行无 `DEF-\d{8}-\d{2}` 引用 ⇒ **FAIL**。引号 / 行内代码里的引用片段与 `defer-exempt` 标记不算承诺；非 git 仓库无法界定改动 ⇒ SKIP，不假装通过。
   - 这样「说了后置但不登记」在收口时直接变红，不依赖作者是否读过规则；登记义务同时写入 `shared/global-rules.md` §11 与源包 `AGENTS.md`。
8. **范围**：通用能力——任何项目都可以创建 `.atlas/deferred.json` 使用；不强制所有项目启用，不改变现有 `backend_test` / `stack-profile` 契约。

**为何这是正解**：它把“后置”从叙述状态变成机器可判定的债务；到期由 `atlas_check`（项目）与 `pytest tests/`（源包）变红，不依赖任何人记得；同时保留“明确不做”的合法出口（`dropped` + `reason`）。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)

- **最强反方论证**：再加一个账本、CLI 和门，本身就会变成新的“没人看的地方”；作者为了过门随手登记一条永远不触发的 `open`，或把触发器写成遥远日期，机制退化为形式主义。它否决的备选是“只写进 `global-rules.md` 作为纪律”和“复用 `BACKLOG` 文档”——两者都无到期门，正是本 RFC 要修的病。
- **证伪条件**：出现以下任一观测即判本方案失败——
  1. 连续两个发布版本后，账本中存在 `status=open` 且触发器客观已满足、但 `atlas_check` / `pytest tests/test_deferred_ledger.py` 仍为绿；
  2. 账本条目全部是 `expires` 在一年以后的“僵尸登记”，没有任何一条在到期后被门处理；
  3. `atlas defer report --unregistered` 长期列出大量未登记项，但维护者习惯性忽略。
  取证命令：`python3 scripts/atlas_defer.py report --json` + `python3 -m pytest tests/test_deferred_ledger.py -q`；失败形态 = 门绿但触发已满足。
- **其他备选**：只复用 `duty-review/QUEUE.md` 观察室，加一个到期 pytest——否定理由：QUEUE 是巡检观察的散文行，不适合承载任意项目的后置债务，也没有 CLI 与清偿判据；但本 RFC 的“到期 pytest”思路与它一致，后续可让 `report --unregistered` 读取 QUEUE（DEF-20261207-02，已登记后置，2027-03-31 到期）。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)

- **兼容性**：`.atlas/deferred.json` 是项目态，不随安装覆盖；账本缺失 ⇒ N/A，旧项目零影响。
- **执行耗时**：一次 JSON 读取 + 文件存在性/子串检查，毫秒级；`--unregistered` 扫描仅在收口/手动报告时跑。
- **维护成本**：新增一个 schema、一个 CLI、一个校验器、一组测试；机制自身设退出条件（§5）。
- **装配面**：`install.py` 的 `pkg_dirs` 含 `scripts` / `shared` / `validators`，新文件会随包装配；这是有意为之（通用能力需要随包可用），不是矛盾。新增项需同步 `install.py` 的显式清单与 `atlas_check` 的 `VALIDATORS`。
- **长期归属**：账本由项目维护者维护；`owner` 必须是具体的人。

### 2.4 立项闸（`RFC-20261204-04` §3.5，G0–G4）

- **G0 消费者**：项目侧 `atlas_check`、CLI 使用者、`closeout` 清账报告、源包 `pytest tests/test_deferred_ledger.py`。
- **G1 双证据（n≥3）**：
  1. `proposals/BACKLOG-execution-layer.md`：能力级待办无触发器；
  2. `duty-review/QUEUE.md` 观察室：有 owner/期限但无机器到期门；
  3. `templates/prd/domain.md` 的 `prd_schema: 1`：一次性硬编码日期门，无法复用；
  4. `shared/global-rules.md` §11：退役有流程、后置无流程。
  `sample_n = 4`，满足 `decision_record_check.py` 的 `sample_n >= 3`。
- **G2 证伪预登记**：见 §2.2 三条观测。
- **G3 四护栏**：保险型豁免（`dropped` + `reason`）、双证据立案（G1）、最小持续两代（§5 退出条件）、三元目标（质量×速度×token；本机制只增加毫秒级检查，防止长期冗余）。
- **G4 成本上界**：一个 schema、一个 CLI、一个校验器、一个测试文件；零第三方依赖；单次检查 < 100ms。
- **结论**：立项（待本轮评审拍板）。决策记录落 `research/decisions/2026-12-07-deferred-item-ledger.md`，字段 `sample_n: 4`、`min_generations: 2`、`budget_cap` 明确写入。

---

## 3. 改动面清单 (Affected Surface)

- [x] **契约/规则**：`shared/global-rules.md` §11 增“后置三态 + 账本”条；`shared/closeout.md` 增步骤 13「清账」。
- [x] **schema**：`shared/schemas/deferred.json`（账本根容器 `{schema_version, items[]}`）。
- [x] **CLI**：`scripts/atlas_defer.py`（add / list / close / drop / report / scan）。
- [x] **校验器**：`validators/validate_deferred.py`；`scripts/atlas_check.py` 的 `VALIDATORS` 与 `_gate_preconditions`（前置 `.atlas/deferred.json`，缺失 ⇒ SKIP「未登记任何后置项」）。
- [x] **源包门**：`tests/test_deferred_ledger.py`（真实账本存在性 + gate 绿 + 坏输入矩阵 + 未登记措辞扫描）。
- [x] **agent 入口**：源包根 `AGENTS.md`（三态 + 账本 + 收口步骤 13）；`docs/governance/repo-surface.json` 登记该顶层文件。
- [x] **收口派生**：`scripts/closeout_derive.py` 触发表登记步骤 13。
- [x] **装配**：`install.py` 显式清单加 `atlas_defer.py` / `validate_deferred.py` / `deferred.json` schema；`pkg_dirs` 已覆盖目录复制。
- [x] **留出验证**：本 RFC 属“新增机制”，不触发 DR4 段级锚路径族；按模板写“不适用 + 触发面核对”。

---

## 4. 验证与测试结果 (Verification)

已实施（2026-12-07）。测试矩阵与实测结果：

| 用例 | 期望 |
|---|---|
| 无 `.atlas/deferred.json` | `N/A`，exit 0；`atlas_check` SKIP「未登记任何后置项」 |
| 源包根缺账本 | `tests/test_deferred_ledger.py` FAIL（防删账本绕过） |
| 非法 JSON / schema 违规 | exit 2 |
| 缺 `trigger` / `owner` / `why_not_now` / `created_at` | exit 2 |
| 未知 `status` / `trigger.type` | exit 2 |
| 重复 `id` | exit 2 |
| `date` 已过期且 `open` | exit 1 |
| `event` 命中且 `open` | exit 1 |
| `done` + `delete_paths` 仍存在 | exit 1 |
| `done` + `forbid_contains` 命中代码 | exit 1 |
| `done` + `forbid_contains` 只命中注释（`scope=code`） | PASS |
| `done` + `ref="待补"` / 不可解析 sha / 不存在文件 | exit 1 |
| `done` + 可解析 commit / REVIEW（含 `id`）/ 路径 | PASS |
| `dropped` 无 `reason` | exit 2 |
| 临近 `expires`（30 天内） | WARN，exit 0 |
| 新增文本有后置措辞且同行无 `DEF-` 引用 | 「后置登记」门 FAIL（exit 1） |
| 后置措辞只出现在引号 / 行内代码 / `defer-exempt` 行 | PASS |
| 非 git 仓库，无法界定本次改动 | 「后置登记」门 SKIP（exit 0） |
| `delete_paths` 绝对路径 / `..` / 新增时不存在 | exit 2 |
| `event` 缺 `file` 或 `contains/exists/absent` 冲突 | exit 2 |
| `--unregistered` 有后置措辞且无 `DEF-` 引用 | WARN，exit 0 |

负断言消融：摘除“到期判断”后，过期用例必须变红；摘除“路径存在检查”后，`done` 未删用例必须变红；摘除“占位词拒绝”后，`ref="待补"` 用例必须变红；摘除“注释剥离”后，注释用例必须变红。

实测（2026-12-07）：

```bash
python3 -m pytest tests/test_deferred_ledger.py tests/test_closeout_derive.py \
  tests/test_decision_record_check.py tests/test_atlas_check.py tests/test_cli_commands.py -q
# 154 passed
python3 scripts/decision_record_check.py --root . \
  --path research/decisions/2026-12-07-deferred-item-ledger.md
# [PASS] 1 份记录，0 份有违规
python3 scripts/atlas_check.py --fast   # 仓库面治理 / 后置登记 均 ok
```

CI 干净树：`.github/workflows/tests.yml` 用 `git merge-base` 求合并基点并导出 `ATLAS_DEFER_DIFF_BASE`，同时直接跑 `atlas_defer.py scan --diff-base`，避免干净树 diff 为空导致的假绿。

---

## 5. 分阶段落地与机制退出条件

1. **阶段 1（本 RFC 实施）**：schema + `.atlas/deferred.json` + `atlas defer` CLI + `validate_deferred` + `atlas_check` 接入 + 源包 `tests/test_deferred_ledger.py` + closeout 步骤 13 + `--unregistered` 报告。
2. **阶段 2（可选）**：启用 `version` / `task_count` 触发器。（DEF-20261207-01，已登记后置，2027-03-31 到期）
3. **阶段 3（可选）**：与 `duty-review/QUEUE.md` 观察室互通，单一 `report` 同时列出两类后置。（DEF-20261207-02，已登记后置，2027-03-31 到期）
4. **机制退出条件**：
   - 任何 `open` 条目存在时，不得删除机制；
   - 连续两个模型代际、源包账本 0 条且无项目启用 ⇒ 标记 deprecated，并在下一个发布版本评估是否移除；
   - 被内置调度器 / 外部 issue tracker 取代 ⇒ 删除 CLI 与校验器，仅保留数据迁移说明。

---

## 6. 与现有机制的关系

- **不替代** `.atlas/tasks/<id>/deferred.md`：后者继续管单任务工作流缺陷；本账本管跨任务、跨版本的通用后置项。
- **不替代** `duty-review/QUEUE.md`：QUEUE 是巡检观察面；账本是项目级可判定债务。阶段 3 可互通（DEF-20261207-02）。
- **复用** 退役三件套：账本负责“何时还”，退役三件套负责“怎么还”。
- **复用** `prd_schema` 日期门经验：到期前 WARN、到期后 FAIL，而不是永久 skip。

---

## 附录 A：二轮评审修订对照

| 二轮 finding | 修订 |
|---|---|
| 删账本即绿 | 源包 `tests/test_deferred_ledger.py` 断言账本存在；项目侧缺失仍 N/A（未启用能力不阻断） |
| “登记即命中”与“open 已满足”自相矛盾 | 删除特殊分支，统一为“当前状态满足即 exit 1” |
| G0–G4 不成立（n=1） | 改用 4 条独立证据（BACKLOG / QUEUE / prd_schema / global-rules），`sample_n=4` |
| `forbid_contains` 误伤注释 | 增加 `scope=code`：`.py` 先 `tokenize` 剥注释/字符串再查；非 `.py` 只允许 `text` |
| `install.py` 全量复制 `scripts`，装配面矛盾 | 明确“随包装配是有意为之”，并补 `install.py` 显式清单与 `atlas_check` 接入 |
| `done` ref 可假绿 | `ref` 必须可解析：commit 存在 / REVIEW 文件存在且含 `id` / 相对路径存在；拒绝占位词 |
| 退出条件可被 `dropped` 或删账本绕过 | `dropped` 保留条目 + `reason`；源包账本存在性测试；任何 open 存在时不得删机制 |
| 新 validator 在源包恒 SKIP | 源包用 `tests/test_deferred_ledger.py` 执行真实账本，不依赖 `atlas_check` 的外部校验器循环 |
| diff 扫描无基准、误报高 | 降级为 `report --unregistered` 的 WARN 报告，不进阻断门 |
| closeout 步骤无落点 | 明确步骤 13 与 `closeout_derive.py` 触发行 |
