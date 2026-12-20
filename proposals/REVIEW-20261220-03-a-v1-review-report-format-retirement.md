# REVIEW-20261220-03-A：技术正确性路独立评审（RFC-20261220-03）

> 对象：`proposals/RFC-20261220-03-v1-review-report-format-retirement.md`（草案）
> 口径：`shared/independent-review.md` §8 实例 ④ 设计决策 · 回退环 = 无资产回退（对象是决策本身）
> 方式：只读对抗评审；零写入、零 `--apply`
> 基线：`ATLAS_TEST_ENV=macos pytest tests/test_review_report.py tests/test_cli_review_convert.py -q -p no:cacheprovider` ⇒ **111 passed**（52 + 59）
> 裁决：**需重大调整**（4 Critical / 5 Major / 5 Minor）

---

## 1. 逐条实核结果（8 组 RFC 事实断言）

| # | RFC 断言 | 判定 | 证据 |
|---|---|---|---|
| 1 | §1.2 证据 A：payload 无 `schema_version` | **证实** | `gen_e2e_scripts.py:1994-2007` 14 键无该键；触发 `:2776` |
| 2 | §1.2 四处 `data.get("schema_version", 1)` | **字面证实，推论证伪** | 四处字面全对且枚举完整（全仓无第 5 处），但「四处回落生效」不成立（见 M-1） |
| 3 | §1.2 证据 B：`--schema-version 1` 无调用方 | **表达式证实；「无调用方」证伪** | `cli_review_convert.py:226-227` 逐字匹配；但 `tests/test_cli_review_convert.py:149` 就是调用方（见 M-2） |
| 4 | §2.1：`:1951` 是自愈读入侧，应 1→2 | **证伪（两处）** | `:1951` 属 `review_report_status()`（`:1928`），变量是 `data` 不是 `existing`；`existing.get("schema_version", …)` **全仓不存在**（见 C-1） |
| 5 | §2.3：else 分支承载什么 | **框架错误** | 「无版本号」与「显式 v1」同分支（`:114` 缺省→1），但存在**第三态 0**（`:115-117`）；else 分支**不含任何 v1 专属处理**（见 C-2 / C-3） |
| 6 | §2.4：M100 钉什么 | **部分对，漏两点** | `tests/test_review_report.py:489-510` **只钉 `schema_version=2`**；全仓**无任何测试钉 v1 严格性**（见 M-4） |
| 7 | §1.1：33 份 = 25 兜底 + 8 手写 | **8 证实；25 证伪；普查有遗漏** | 实测 23 份 v1 = **15** 兜底 + 8 非兜底；另有 **9 份 v1 在被漏掉的采纳仓**（见 C-4 / M-1） |
| 8 | §4.5：收益与风险是否匹配 | **应只做 (a)，且 (a) 须重写** | 见 §6 |

---

## 2. Critical

### C-1 · §2.1 指向的改动落点不存在，且真按它改会放宽门禁

- `gen_e2e_scripts.py:1951` 的实际内容是 `sv = data.get("schema_version", 1)`，位于 **`review_report_status()`（`:1928`）** 内，**不是** RFC 引用的 `existing.get("schema_version", 1)`。`auto_heal_review_report()`（`:1975`）**从不读 `schema_version`**——`existing` 只在 `:1989` 用于 `existing.get("basis") != "auto-baseline"` 拒覆盖守卫。RFC 写的 `existing.get("schema_version", 1)` **在全仓 grep 不到**。
- **RFC 的理由本身也是错的**：`review_report_status` 读的是 `latest_review_report(reports_dir)`（`:1938`）——**任何来源**的最新报告，by design。「自愈只覆盖自己的产物」不适用于该函数。
- **影响（假绿通道）**：若实现者「按意图修正」为把 `:1951` 的缺省从 1 改 2，则 `is_blocking_critical(c, schema_version=sv)`（`:1954`）对存量 FAIL 报告从「任一 Critical 即阻断」翻成 v2 豁免语义——正是 `review_policy.py:118-119` 明令禁止的放宽。
- **实测该改动其实是空操作**：`:1950-1955` 的 `return "critical", f"… 含 {len(crit)} 条阻断性 Critical"` **无条件**返回 `"critical"`；`review_gate`（`:2088`）只消费 `level`，从不解析计数。⇒ 改 `:1951` 只改一句人读消息里的数字，**既不修 RFC 声称的「误判别人的老报告」，也不产生任何门禁行为变化**。
- **修法**：**整段删除** §2.1 第二自然段。步骤 (a) 只保留 payload 增 `schema_version: 2`。`:1988` 行号应为 `:1989`。

### C-2 · §2.3 的「收窄」与 §2.4 的「语义」共用同一个变量，不可分割；RFC 声称二者无关是错的

- RFC §2.4 断言「这条与格式无关，是判据语义」。但 `validate_review_report.py:114` 的**同一个** `schema_version` 变量同时喂四个消费面：
  1. 形态校验：`:127` / `:130` / `:132` / `:134`
  2. delta 标签：`:178`
  3. **状态映射复算：`:157-158` `calculate_status(..., schema_version=schema_version)`** → `review_policy.py:149` → **`:128 if schema_version < 2: return True`**
  4. v4 封口：`:206`
- **影响**：把 `:114` 的缺省从 1 改 2，会让**存量无版本号报告**从「任一 Critical ⇒ `expect=FAIL`」翻成「`pre_existing=true` / 已签字 `false_positive` ⇒ 不阻断 ⇒ `expect=WARN`」。RFC §2.3 的载体描述只写「形态校验与 delta 对账」，**完全没提 `:157-158` 这条判据语义链**。这是一次静默的门禁放宽，且会被「§2.4 单独决策」这句话掩护过去。
- **修法**：§2.3 必须把 `:114` 拆成**两个独立决策**：(i) 形态校验缺省（可收窄）；(ii) 状态复算缺省（**必须与 §2.4 同批裁决，不得先动**）。落刀前先钉一条负断言：无版本号 + `pre_existing: true` Critical + `status: "WARN"` 在收窄后必须**仍** `status ≠ expect` 判红。

### C-3 · §2.3 把「无校验」误当成「v1 专属分支」；且「缺失即 bad_shape」在两处**不可实现**

- **「无版本号老报告」与「显式 v1」确实走同一分支**（`:114` 缺省→1），**没有第三种消费方区分二者**——RFC 这一问的答案是「无」。
- **但存在第三态 0**：`:115-117` 非 int 或 `< 1` ⇒ 追加 `bad_lv` 并把 `schema_version = 0`，**0 同样落 else 分支**。任何「删 v1」必须显式保留 0 的处理。
- **else 分支不含任何 v1 专属处理路径**——它是**校验的缺席**。RFC §2.3 要求「逐处确认哪些分支是 v1 专属」，**答案：没有一处是 v1 专属，全部是 v2 起的下限**（`validate_v2_finding` `:128`、`validate_v2_report_fields` `:131`、v3 `:133`、v4 `:135`、指纹去重 `:137-144`）。所以「删 v1 读入分支」的真实含义是「**把 v2 判据变成无条件**」，与 RFC 措辞相反。按字面执行会误删 v2/v3/v4 的下限。
- **「缺失即 bad_shape」在 `review_policy.py:179,229` 不可实现**：二者是返回 `list[str]` 的纯函数，消费点 `validate_review_report.py:153-156` 折进 `warn_floor`、`:176-180` 落成 **WARN-only 行**，**无路径触达 `res.add(..., "FAIL")`**。而且两处只比较 `< 3`（`:180`、`:230`），**缺省 1 改 2 是字面空操作**。
- **修法**：§2.3 重写为「(i) 形态判据无条件化；(ii) 显式声明 `schema_version` 缺失/非法/0 的处置；(iii) `review_policy.py:179,229` **从本 RFC 范围删除**（空操作 + 不可实现）」。

### C-4 · 采纳仓普查漏掉一个真实采纳仓，步骤 (b) 的迁移清单因此不完整

- RFC §1.1 的普查命令 `find /Users/sunwenzhe -maxdepth 4 -type d -name .atlas` **漏掉** `/Users/sunwenzhe/Desktop/有声书项目/new/Polyvoice`（深度 5；实测有 `.git` + 完整 `.atlas/`）。
- **本会话复核（2026-12-20）**：该仓持有 **9 份 v1 报告**（2026-09-24 ~ 2026-10-06，`basis` 全部为空 = 非 auto-baseline），比评审人 A 报的 8 份多 1 份（含 `2026-09-30-e2e-shard-realrun-fixes`）。
- **影响**：§2.2 的「8 份历史手写」清单不完整；按 (a)→(b)→(c) 推进时这 9 份不会被迁移，而 (c) 收窄缺省 ⇒ 该仓下次校验直接变红。RFC §4 风险 2 的缓解只覆盖被数到的那批。
- **实测数字**（`find <dir> -path '*reviews*' -name 'review.json'` + 按 `schema_version` 缺省=1 与 `basis` 分类）：

  | 范围 | review.json | v1 合计 | v1 兜底 | v1 非兜底 |
  |---|---|---|---|---|
  | RFC 的 6 个 git 仓 | 29 | **23** | **15** | 8 |
  | + Polyvoice | 38 | **32** | 15 | **17** |

  另：`跨网传输/app-management-svc`（82 check 事件）**实测零份 `review.json`**。
- **修法**：§1.1 普查命令去掉 `-maxdepth`；§2.2 清单按 32 份（15 兜底 + 17 手写）重列；把 Polyvoice 写进采纳仓表。

---

## 3. Major

- **M-1 · 「25 兜底」不可复现（实测 15）；且「四处回落生效」对兜底报告只成立 1 处**
  - 6 仓内 baseline **目录** 15 个、全部含 `review.json` ⇒ 兜底报告 = **15**，不是 25。
  - 回落可达性实测（32 份 v1 全量）：`delta_only is True` = **0 份** ⇒ `review_policy.py:179/229` **对所有真实 v1 报告不可达**；`status == "FAIL"` = 4 份 ⇒ `gen_e2e_scripts.py:1951` **对 15 份兜底报告全部不可达**（兜底恒 `WARN`）。
  - **结论**：对 auto-baseline 报告，**唯一 live 的 v1 回落是 `validate_review_report.py:114`**。§1.2「四处回落生效 ⇒ 每次补兜底报告都在生产一份按 v1 解读的报告」**夸大了 4 倍**。

- **M-2 · `--schema-version 1` 有真实调用方**
  - `tests/test_cli_review_convert.py:149`（`test_round_4_refuses_without_escalation`）以 `--schema-version 1` + `--round 5` 断言 exit 2「4 轮收敛上限」——**这是一条防绕过钉**。另有非代码提及 3 处：`shared/gates.md:53`、`research/2026-12-03-review-cost-decision.md:30`、`_support/review_policy.py:119`。
  - **修法**：§1.2 证据 B 改为「**生产侧**无 v1 调用方；测试侧有 1 处防绕过钉」。

- **M-3 · 步骤 (c) 的测试爆炸半径远大于 §3 登记的「新增 M 钉」**
  - `tests/test_review_report.py:37-43` 的基线夹具 `GOOD` **没有 `schema_version` 键** ⇒ 52 个用例中 **18 个**从不提及 `schema_version`，当前全部跑在 v1 回落路径上。
  - 「缺失即 FAIL」方案会让 `test_good_report_passes`（`:61-65`）、`test_fewer_reviewed_than_expected_warns`（`:150-157`）等变红；`test_status_mapping_mismatch_fails`（`:120-128`）是 `gates.md:53` 登记的 **M35** 变异钉，收窄后**降级为不可分辨**。
  - 「回落 2」近乎无感（实测 `GOOD` 按 v2 校验 0 错误，`calculate_status` 仍 `PASS`）；「缺失即 FAIL」至少打红 2 条 + 降级 2 条变异钉。**RFC 却并列呈现两种方案**。

- **M-4 · 无任何测试钉 v1 严格性；载体表漏了第 5 个消费方与 3 处非代码登记**
  - `tests/test_review_report.py:489-510`（M100）四条断言**全部是 `schema_version=2`**。全仓 review 测试中**没有任何 `schema_version=1` 的报告夹具**。
  - **影响**：§2.4 的「删 v1 分支」是一次**测试静默**的改动——删掉 `review_policy.py:128-129` 不会有任何用例变红，而它守的是一条防绕过后门。
  - 漏登记的载体：`_support/workflow_finish.py:162-163`（`data.get("schema_version") != 4` 无缺省严格比较，是「收窄」现成先例）；`shared/gates.md:53`（登记的是**机器门判据**「v1 任一 Critical 即 FAIL、不接受字段豁免」，不是版本支持说明）；`research/2026-12-03-review-cost-decision.md:30`。
  - **实测（对 §2.4 有利）**：32 份真实 v1 报告中 `pre_existing` = **0**、`disposition ∈ {fixed,false_positive}` = **0** ⇒ v1 与 v2 的 `is_blocking_critical` 对**每一份真实报告结果完全相同**。该严格档**当前在真实数据上不承重**，是面向未来的防绕过闸。
  - **修法**：§2.4 无论选哪项，都必须**先补一条 v1 负断言钉**（`is_blocking_critical(c, schema_version=1) is True` 且 `calculate_status([c], schema_version=1) == "FAIL"`），否则任何删改都无回归网。

- **M-5 · 与 `duty-review/QUEUE.md:116` 的常设规则冲突；§5 的口供归因不成立**
  - `QUEUE.md:116` 明写：「本行**不再接受「删兼容」提案**——到期只做口供确认…若未来出现外部仓老产物实证，按升室判据走 DR2 **而非重提迁移器**」。RFC 本身就是一份「删兼容」提案，§0.2 只 rebut 了 2026-12-09 深评的四条理由，**没有回应这条常设规则**。
  - 另一处冲突：升室判据写「⇒ 按 DR2 起清理 RFC（**先迁移通道后删**）」，而 §0.1 明确「不建迁移命令」。
  - **§5 归因不成立**：升室判据是「任一采纳仓仍产出老格式产物（用户口供 / `atlas upgrade` 回执…）」。口供「v1 兼容可以清理的」**不是**「仍产出老格式产物」。真正满足判据的是**证据 A**（Atlas 自己的 `auto_heal_review_report` 今天仍在产 v1），那是**仓内代码实证**，不是口供。
  - **修法**：§0.2 增一段显式和解（引用 QUEUE:116 的「不再接受」与「而非重提迁移器」）；§5 改为「升室判据由**证据 A** 满足，口供只作拍板授权」。

---

## 4. Minor

- **m-1**：`:1988` 的拒覆盖守卫实际在 `gen_e2e_scripts.py:1989`。
- **m-2**：`bad_shape` 不是 `validate_review_report.py` 的概念（该词来自 `validate_prd` 一侧）。本器机制是 `res.add("分级闭集 + 回退环", "FAIL", …)`（`:146-147`）⇒ exit 1。
- **m-3**：§2.3 的「全量 grep」需限定范围——全仓 `schema_version: 1` 有大量**无关 schema**（`gen_e2e_scripts.py:2798` external runner manifest、`impact_reconcile.py:421`、`atlas_metrics.py:31,34`、`atlas_topology.py:38`、`recall_report.py:530`、`review_closure.py:309,547`、`workflow_finish.py:1027,1034`）。
- **m-4**：§2.2 对 b-1 的担忧已被实证推翻——8 份手写在内存中按 v2 校验 **0 形态错误**，`calculate_status` 在 v1/v2 下复算结果完全一致。§2.2 的「补版本号后可能变 bad_shape」**不成立**；另两份 `bootstrap-review` 有 18/14 条 checks、status=FAIL，不是「内容简单」。
- **m-5**：§3 的「新增 M 钉」= 新增测试函数 ⇒ `collected` 节点数变化 ⇒ 必须同批三处更新 `tests/platform_skips.json`（`baselines.collected`）、`tests/fixtures/platform_collected/<四轨>.json`、以及分区归属。当前 `macos.json` 记 `test_review_report.py` 52 条。RFC §3 未提。

---

## 5. §9 系统性修复路径交叉检查

```
$ python3 scripts/closeout_derive.py --diff-base HEAD
[自动] 步骤 1 / 步骤 2 · [人工] 步骤 3 / 5 / 7 / 13
```

- 本轮 diff **不含**本 RFC 的任何目标载体（`validate_review_report.py`、`review_policy.py`、`gen_e2e_scripts.py`、`cli_review_convert.py`、`tests/test_review_report.py`）⇒ 零命中，与「草案、未落刀」一致。
- **留出验证三态**：因零命中，当前不触发；但本 RFC 改校验器判据，属 §9 触发类，**落刀批**必须声明三态并补两项必填（`真实样本@commit` / `应判不中的反例`）。可用真实样本（已独立复跑）：`/Users/sunwenzhe/Desktop/跨网传输/devops-track-web/product/e2e/reviews/2026-11-14-bootstrap-review/review.json`（18 checks / FAIL / 无 `schema_version`）与其余 31 份。

---

## 6. 对 §4.5 的独立判断：应该只做 (a)

**收益侧被高估**：live 的 v1 面只有 `validate_review_report.py:114` 一处，而该校验器 (i) 只在报告**落盘当轮**跑（`shared/closeout.md:24,155`），(ii) 自身 docstring 明写「**不回扫存量历史报告**（回扫 = 永久红 ⇒ 静音门）」（`validate_review_report.py:29-30`，`shared/gates.md:53` 同）。⇒ **§4 风险 2「采纳仓下次跑 check 会红」被高估**：没有任何东西回扫历史报告。真正的读路径暴露面是 `gen_e2e_scripts.review_report_status`（每次 generate 读最新报告）+ `workflow_finish`（读最新 impl-review），而这两处**都不调 `validate_review_report`**。

**风险侧被低估**：(c) 的真实代价不是「四个 `get(..., 1)` + 几个分支」，而是 M-3 的夹具级改写（18/52 用例）+ M-4 的**无钉改动** + C-2 的门禁放宽耦合。

**建议**：只做 (a)，且 (a) 按 C-1 重写（删掉 `:1951` 段）。理由：(a) 消除**唯一的 live v1 生产者**，且实测安全——auto-baseline payload 按 v2 校验 **0 形态错误**，`calculate_status([], warn_floor=True, schema_version=2)` = `WARN` 与声明一致。**(b)+(c) 退回 QUEUE**，按 M-5 走 DR2 升室流程而非在同批落刀。

### 建设性替代方案

| 方案 | 改动 | 代价 |
|---|---|---|
| **A-（推荐）** 只做 (a) 最小版 | `gen_e2e_scripts.py:1994-2007` payload 增 `"schema_version": 2`；新增 1 条钉「兜底报告必带 `schema_version: 2`」 | 1 文件 + 1 用例；**零契约改动、零门禁判据改动、零存量影响**；需按 m-5 更新平台夹具三处 |
| **A+（可选）** (a) + 无害化 | 另把 `review_policy.py:179,229` 缺省 1 改 2（**实测纯注释级**：两处只比较 `< 3`，且 32 份真实 v1 报告 `delta_only` 全为 0） | 0 行为变化；纯一致性；**但会让 §1.2「四处回落」字面上变成「已收窄」，掩盖 M-1 的可达性事实** ⇒ 不建议 |
| **(b) 降级** | 不做迁移，改为在 QUEUE 观察室登记「32 份 v1 存量（15 兜底 + 17 手写）」+ 出室判据 | 0 改动；代价 = v1 概念继续存在 |

---

## 7. 待 RFC 作者回应的必答项

1. **C-1**：确认删除 §2.1 关于 `:1951` 的整段论述（该行不属自愈路径，改动为行为空操作）。
2. **C-2**：`:114` 的形态缺省与状态复算缺省（`:157-158`）如何分拆？收窄后「无版本号 + `pre_existing` Critical」必须仍判红的负断言在哪？
3. **C-3**：确认「v1 专属分支」不存在（else = 校验缺席）；确认 `review_policy.py:179,229` 移出范围；确认 `schema_version = 0`（`:115-117`）的处置。
4. **C-4**：普查命令去掉 `-maxdepth`，重列 32 份（15 + 17），把 Polyvoice 写进采纳仓表。
5. **M-3**：「缺失即 FAIL」与「回落 2 + WARN」择一并标价；`GOOD` 夹具与 18 个用例的补齐方案。
6. **M-4**：先补 v1 负断言钉，再谈 §2.4 三选项；§3 载体表补 `workflow_finish.py:162` 与 `gates.md:53`。
7. **M-5**：与 `QUEUE.md:116`「不再接受删兼容提案」的显式和解；§5 改引证据 A 为升室判据。
