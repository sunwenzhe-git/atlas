# 编排器常驻演练：在最小采纳仓上跑非 fast 全链

> 提案编号：`RFC-20261204-02`
> 提案作者：@sunwenzhe
> 关联状态：草案 (Draft) —— 已过一轮并行双评审，按评审结论收窄
> 影响范围：测试 (tests)
> 评审留痕：待补

---

## 0. 一句话

复用现有 `verify_playground` 资产，新增一个**不依赖浏览器、可在 CI 跑**的非 fast 编排演练，
并让「跳过」显式可见；不引入版本距离，不新建 fixture，不改任何判据。

## 1. 现象与取证 (The Problem & Evidence)

### 1.1 触发形态（抽象）

* **规则 / 环节**：`scripts/atlas_check.py` 的非 fast 全链；`tests/test_atlas_verify_playground.py` 的跳过条件。
* **触发时机**：维护 Atlas 本体（改 `shared/` / `rings/` / `validators/` / `templates/` / `install.py`）之后。
* **具体行为**：编排器的全链演练只在一个依赖 Playwright 与浏览器的测试里发生；
  条件不满足即整体 `pytest.skip`，跳过后没有任何可见信号。

### 1.2 客观证据与日志

**证据一：本机自检事件流里没有全量记录。**

取证时刻（2026-12-04）`.atlas/runs/check-events.jsonl` 共 121 条，`fast=true` 121 条，
`fast=false` 0 条。该文件被 gitignore（`.gitignore:9`），只能证明本机，不能证明 CI。

**证据二：历史审计 F7 已登记该缺口。**

[design-defect-audit.md F7](file:///Users/sunwenzhe/Desktop/atlas/archive/2026-11-17/design-defect-audit/outputs/design-defect-audit.md#L222)：
编排器的 9 行门在源包仓恒为 SKIP，因为源包没有 `product/` 资产；结论是「意图上面向采纳仓」，
但「编排器自身没在真实仓上被持续演练」是缺陷。

**证据三：现有演练存在，但会整体跳过。**

[test_atlas_verify_playground.py:160-172](file:///Users/sunwenzhe/Desktop/atlas/tests/test_atlas_verify_playground.py#L160-L172)
已经会对最小采纳仓跑非 fast 的 `atlas_check`（经 `atlas_verify.py`），但有两道全局 `skipif`：
无 `install.sh`（装配副本态）或 Playwright 模块/浏览器不就位，即整文件 skip。
CI 的 [tests.yml](file:///Users/sunwenzhe/Desktop/atlas/.github/workflows/tests.yml#L1-L45) 只装 pytest 与 node，
不装 Playwright 浏览器；该测试在 CI 的实际跳过率未取证。

### 1.3 缺口定义

> **编排器的非 fast 全链，缺少一个不依赖浏览器、在 CI 里必然真实执行的演练；
> 且「跳过」与「通过」在信号面上不可区分。**

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案

新增 `tests/test_orchestrator_rehearsal.py`，全程在 tmp 副本内：

```text
1. cp -R tests/fixtures/verify_playground/* $tmp/fx
2. bash install.sh --target $tmp/fx --force        # tmp 无 .atlas，--force 合法
3. python3 $tmp/fx/.atlas/scripts/atlas_check.py --root $tmp/fx   # 非 fast
4. 断言四件事
```

断言：

1. 退出码为 0；
2. **具名校验器白名单必须非 SKIP**（P0 实测钉死：`validate_prd`、`validate_bug_ledger`、
   `validate_stack_profile`、`validate_e2e_index`、`validate_testids`；其中 `validate_prd`
   必须是 `ok`，其余允许 `ok` / `WARN`）；
3. `E2E 真跑` 行必须出现，状态只能是 `ok` 或带已知原因的 `SKIP`（如 `not_declared` / `env_not_ready`）；**整行缺失即 FAIL**；
4. 输出保留 SKIP 计数，作为报告字段，不设总行数上限（防止平凡门凑数）。

不需要浏览器：fixture 未声明可用的 `e2e.app_base_url`，E2E 门按既有语义
（[atlas_check.py:999-1020](file:///Users/sunwenzhe/Desktop/atlas/scripts/atlas_check.py#L999-L1020)）SKIP 并带原因，
这是合法「未就绪」，不是通过。出厂测试行因 `.atlas/tests` 不装配而 SKIP
（[install.py:14-17](file:///Users/sunwenzhe/Desktop/atlas/install.py#L14-L17)），也不进入耗时。

### 2.2 为什么不带版本距离（N-1 臂）

`--force` 不能覆盖已存在的 `.atlas`，升级只能用 `--update`；而 `--update` 会整包覆盖
`.atlas/`，上一版校验器随之消失，所谓「旧判据审新产物」不成立。若要真正测升级兼容，
必须保存上一版**生成出来的资产**（structure/prd/e2e 的产物），成本远高于本方案收益，
故本方案不做；留待真实发生一次升级回归后再按证据立题。

### 2.3 最强反方与证伪条件

**最强反方论证**：
「这不过是给已有测试补一个无浏览器的孪生体，价值有限；具名白名单会随门册演进漂移，
最终变成新的维护负担，不如不建。」
它否决了两个备选：① 新建独立 fixture；② 引入 N-1 版本矩阵。

**回应**：价值不在新增覆盖，而在**把「跳过」变成「可见且会失败」**——现状是演练可以永远 skip
而没人知道；白名单只钉少数稳定门，不追全量，漂移面可控。

**证伪条件**（任一出现即判本方案错）：

1. P0 实测具名非 SKIP 门少于 3 个 ⇒ 靶子太薄，放弃；
2. 无浏览器环境下该测试仍必须 skip ⇒ 方案不成立；
3. 故意破坏 `product/prd` 中一个必填字段后，具名门仍全绿 ⇒ 演练面接不住已知坏产物。

`discriminating_check`：
`command` = 删除 fixture `product/prd/` 下某必填字段后重跑第 3 步；
`expected_if_false` = `validate_prd` 行仍为 `ok`。

### 2.4 必须警惕的刺痛代价

* **白名单漂移**：门重命名或合并时测试会误红；须把名单收敛到 3–5 个稳定门，并在改动时同步。
* **fixture 漂移**：`verify_playground` 若长期不随真实采纳仓演进，演练会变成仪式。
* **"绿"的含义有限**：它只证明「最小采纳仓在这个版本下全链可跑」，不证明覆盖完整；
  报告必须同时展示 SKIP 数，禁止只报绿。
* **长期维护成本**：一条秒级测试 + 一条变异钉；当安装器自带迁移、升级不再需要人工守护时，
  按 `atlas-ablate` 退役。

## 3. 改动面清单 (Affected Surface)

- [ ] **契约/文档**：`proposals/TEMPLATE.md` §2.3（兼容性必答）、`proposals/README.md` 慢车道、`duty-review/QUEUE.md` 观察行（见 §6）
- [ ] **代码逻辑**：无判据变更；`scripts/preflight.py` 仅加一行非阻断 T3 提示（不入门）
- [ ] **测试防线**：新增 `tests/test_orchestrator_rehearsal.py`；复用 `tests/fixtures/verify_playground/`，不改其资产
- [ ] **变异钉**：新增一条 M 系列，证明「删必填字段 ⇒ 具名门必红」
- [ ] **留出验证（§4.5）**：不适用（不改判据）；P1 补触发面核对
- [ ] **版本装配**：无

## 4. 分期

* **P0（已完成，2026-12-04）**：在 tmp 副本跑非 fast 全链，实测见 §5。
* **P1（已完成，2026-12-04）**：新增 `tests/test_orchestrator_rehearsal.py`（正控 + 负控
  `M290`）；`scripts/preflight.py` 的账本 / 装配窄集已纳入该测试，路径触发实测命中。
* **P2（证据触发，暂不做）**：上一版资产快照的升级兼容臂；触发与登记见 §6，
  是否升常驻门由 T2 / T4 单独评估。

## 5. 验证与测试结果

**P0 实测（2026-12-04，tmp 副本，`install.sh --target --force --no-skill --no-wiring`）：**

* 耗时 **1 秒**，退出码 **0**，无需浏览器；
* `E2E 真跑` 行为 `SKIP`，原因 = `app_base_url` 不可达（`ENV_ISSUE`），符合「未就绪 ≠ 失败」；
* 非 SKIP 的具名门（实测）：`validate_stack_profile`(WARN)、`validate_e2e_index`(WARN)、
  `validate_testids`(WARN)、`validate_e2e_mocks`(ok)、`validate_prd`(ok)、
  `validate_walkthrough`(ok)、`validate_task_card`(WARN)、`validate_apply_record`(ok)、
  `validate_adopt_facts`(ok)、`validate_bug_ledger`(ok)、`validate_increment_lineage`(ok)；
* 其余门按前置 SKIP，原因均带路径。

**证伪条件 3 实测**：删除 `home-prd.md` 的「五、验收标准」整节后复跑 ⇒
退出码 **1**，`validate_prd` **FAIL**（缺必填章节 / 缺 AC 编号 / 缺三列 AC 表），
且 `validate_e2e_index` 同步 FAIL（关联 AC 不可达）。演练面接得住已知坏产物。

**已知噪声（P1 需处理）**：干净 fixture 上仍有 3 条 WARN
（`stack_profile` origin 未声明、`e2e_index` 反向覆盖、`testids` 落点未登记）与
1 条「生成物最新」WARN（7 个产物待重跑）。P1 的测试应照既有 playground 的做法先跑
`gen_e2e_scripts --apply`，消除生成物 WARN；其余 3 条按「非 SKIP 即可」处理，不追全绿。

**P1 落地实测（2026-12-04）：**

* 新增 `tests/test_orchestrator_rehearsal.py`：正控断言白名单 / E2E 行 / rc=0；
  负控 `M290` 删必填节 ⇒ `validate_prd` FAIL；
* `gen_e2e_scripts --apply` 后「生成物最新」转 ok，剩余 3 条 WARN 按非 SKIP 处理；
* 相关测试 **66 passed**（演练 / preflight / 账本 / 装配面 / 地图锚）；
* `preflight.py --files shared/gates.md install.py validators/validate_prd.py --list`
  三路均命中 `test_orchestrator_rehearsal.py`；
* 派生计数随测试文件数 116→117、变异编号上限 M289→M290，由
  `scripts/ledger_snapshot.py --write` 统一刷新，地图 HTML 三处同步。

---

## 6. P2 的触发与登记（单一登记源，T3 自动化非阻断）

P2「上一版资产快照的升级兼容臂」按证据触发暂不做。问题不是「做不做」，而是
**「什么时候算证据到了」必须可判定、可巡检**，否则就是会话里的口头约定。

### 6.1 三层登记（不新增独立脚本、不新增判据）

1. **事实层（唯一登记源）**：在 `duty-review/QUEUE.md` 观察室登记一行，
   带 §6.2 的触发判据、owner、期限与出室条件，并按规范标车道。
2. **纪律层（兼容性必答）**：在 `proposals/TEMPLATE.md` §2.3「兼容性影响」加一条必答项，
   并由 `proposals/README.md` 慢车道（契约 / 门禁面）指回——任何在 `validators/` 或
   `_gate_preconditions` 新增必填字段 / 必填前置的 RFC，必须回答
   「上一发布版的模板与生成物是否满足」。不写 §2.2（那里是最强反方与证伪，槽位不同）。
3. **证据层（T3 自动化，非阻断）**：`scripts/preflight.py` 已持整批改动集，
   命中 `validators/*` 或 `scripts/atlas_check.py` 时额外打印一行 WARN：
   「本批改判据面，请核对上一发布版资产兼容（T3）」。不新增脚本、不入判据、不阻断。
   T1 仍不自动化——没有外部采纳仓遥测，自动探测只能覆盖自建 fixture，抓不到版本距离。

### 6.2 触发判据（任一命中 ⇒ 评估是否立 P2，不是自动立）

| 编号 | 触发 | 取证要求 | 动作 |
|---|---|---|---|
| **T1 真实回归** | 采纳仓 `--update` 后 `atlas_check` FAIL，根因 = 新判据要求旧资产没有的字段 / 前置 | **同资产 A/B**：tmp 取上一 tag，旧 check 跑同一份资产应绿、当前 check 应红；两版同红 ⇒ 排除为项目资产问题。版本对 = 上一 tag sha + `.atlas/VERSION` | 单次即可评估 |
| **T2 复发** | 同一必填前置族，在两个 beta 发版周期内：≥2 个采纳仓，或同一仓 ≥2 次 | 每次 T1 的 A/B 取证；同族去重，不按次数重复计 | **评估**是否升常驻门（不是自动升） |
| **T3 静态预警** | `validators/` 或 `_gate_preconditions` 新增必填前置，且上一 tag 的模板 / 生成器无该特征 | `git diff` 新增前置 + 上一 tag 树 grep 缺特征 | 评审阶段即评估 |
| **T4 发版闸** | semver 次版本变更（如 0.4→0.5） | tag + changelog 为证 | 发布前强制评估一次 |

T2 与 DR4（30 天同路径 fix ≥3）量纲不同、各自独立，不互相抵扣。

### 6.2a T4 首次执行记录（2026-12-20，0.4→0.5 次版本）

**触发**：`v0.5.0-beta.1` 于 2026-12-07 发出（`f25bb06`）⇒ 次版本变更成立，T4「发布前强制评估一次」到期。此前未做，本次补做。

**评估方法（同资产 A/B，按 §6.2 T1 取证要求）**：造 0.4.0 时代形态仓（`.atlas/VERSION` 指向 0.4.0-beta.28、资产落 `product/prd/prd.md`）→ 装当前版 `validate_facts` / `validate_deferred` 跑。

**实测结果**：

| 观察面 | 0.4.0 旧资产在 0.5.0 校验器下 | 判定 |
|---|---|---|
| `validate_deferred` | 账本不存在 ⇒ `N/A`（`validators/validate_deferred.py:47-49`），且 `_gate_preconditions` 有 `.atlas/deferred.json` 前置（`scripts/atlas_check.py:132-134`） | **无断裂**，fail-open |
| `validate_facts` 路径面 | 旧 `product/prd/prd.md` ⇒ FAIL（找不到 `facts.md`） | **有断裂**（见下） |
| `validate_facts` 文档头 | 缺 `doc/product/version/date/status` ⇒ FAIL | **非新增**：`v0.4.0-beta.28:validators/validate_prd.py:462-471` 同样要求这 5 字段 |
| `validate_facts` 范围形态 | 缺 `范围形态：首建` ⇒ FAIL | **非新增**：`v0.4.0-beta.28` 的 `validate_prd.py` 已含该判据（8 处命中），首发 `b1aefd6` 即有 |
| `validate_facts` adopt 空态 | `origin: adopt` 且无资产 ⇒ `NA`（`validate_facts.py:432-438`） | **无断裂**，fail-open |

**唯一真断裂 = 路径改名**：`#103`（`fe39294`，2026-12-17，0.5.0 线内）把资产落点 `prd/` 改为 `facts/`。旧仓直接升到 0.5.0 会在 `validate_facts` 报「缺 `facts.md`」。

**缓解已随同批交付**：`#103` 自带显式迁移器 `scripts/atlas_facts_migrate.py`（281 行，默认只读预览、`--apply` 才写盘；`tests/test_facts_migration.py` 296 行）。A/B 实证：旧资产 FAIL → 跑 `--apply`（输出「改名 product/prd/prd.md -> product/facts/facts.md」）→ 路径面 PASS。

**T4 结论**：**不立 P2 兼容臂**。理由 = ① 唯一断裂面有同批交付的显式迁移通道，非「旧资产无法前进」；② 其余 FAIL 面经 git 考证均非 0.5.0 新增，属夹具问题不是版本回归；③ P2 的定义是「上一版资产快照的升级兼容臂」（自动双读），而此处已有显式迁移器覆盖同一需求，再立 P2 = 双实现。**T2 观察保留**：若采纳仓实际出现「未跑迁移器直接升级导致 FAIL」复发 ≥2，再议是否把迁移器接进 `install.sh --update` 的提示面。

### 6.3 明示盲区

1. T3 只查仓内模板 / 生成器，**不覆盖采纳仓里已生成的旧资产**；
2. 纪律层无机器强制，单个评审人可以静默跳过；
3. T1 依赖外部采纳仓主动报告，单人维护时可能**永不触发**。

可见信号 = preflight 的 T3 WARN + QUEUE 观察行；不假装覆盖已闭合。

### 6.4 拟入观察室的登记原文（单行）

`- **2026-12-04 · P2 升级兼容臂待评估**（RFC-20261204-02）：升室 = T1（同资产 A/B：旧 tag 绿、新版红）或 T3（新增必填前置且旧 tag 模板缺）任一命中；T2 / T4 只决定是否评估升常驻门；出室 = P2 落地，或连续两个 beta 发版无 T1 / T3；owner = 维护者；期限 = 下一个 0.x 次版本前。【慢车道：契约/门禁面】`

### 6.5 不做什么

* 不新增独立脚本、不改 `atlas_check` 判据；`preflight` 只加一行非阻断提示；
* 本方案不新增常驻门；是否升门由 T2 / T4 单独评估；
* `DESIGN.md` §13 不加行：P2 的唯一登记源 = QUEUE 观察行，避免双源（§13 的「确知仍开」
  由该观察行承接，这是刻意的单源选择，不是遗漏）。

### 6.6 落地（2026-12-04）

* `duty-review/QUEUE.md` 观察室已登记（单行 + 车道）；
* `proposals/TEMPLATE.md` §2.3 与 `proposals/README.md` §2.1 已加兼容必答；
* `scripts/preflight.py` 已加非阻断 T3 提示，`tests/test_preflight.py` 正 / 负两断言。


