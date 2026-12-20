# REVIEW-20261220-03-B：方案与边界面独立评审（RFC-20261220-03）

> 对象：`proposals/RFC-20261220-03-v1-review-report-format-retirement.md`（草案）
> 方式：只读对抗评审。先读提案，再核 `duty-review/QUEUE.md` 归档原文、`609a6c9`、代码锚与采纳仓实况；只读实验 = 复算 `review_policy.py` 在 v1/v2 两种语义下的差量 + 对 3 份采纳仓报告跑 `validate_review_report --dir`（只读）。未改任何文件。
> 裁决：**需重大调整**（4 Critical / 8 Major / 7 Minor）

---

## 独立复述

**提案要做什么**：把 v1 评审报告格式从「读取兼容」里退役，分三步——(a) 给 `auto_heal_review_report()` 的兜底 payload 补 `schema_version: 2`；(b) 迁移或封存 8 份历史手写 v1 报告；(c) 收窄四处 `data.get("schema_version", 1)` 的回落默认值并删 v1 读入分支。v1「任一 Critical 恒阻断」的防绕过语义单独裁（§2.4 不裁决）。

**我核到的现状与文档的差**：存量数不可复现（我测 24 份 = 兜底 15 + 手写 9，含 1 份重复工作副本与 1 份不在 reviews 目录下的）；`--schema-version 1` 有在役钉子；(b) 的范围漏掉了 `atlas check` 真正会验的那一批；§2.1 对 `gen_e2e_scripts.py:1951` 的改动方向与理由都错。

---

## Critical

### C1 迁移面漏了兜底报告——而它们正是 `atlas check` 会验的那一份

- **位置**：`scripts/atlas_check.py:535-580`（`check_review_report` → `validate_report(latest)`，`res.status == "FAIL"` ⇒ 置红）、`:1753`（`--fast` 与全量两条路径都跑）；`scripts/gen_e2e_scripts.py:1824-1860`（`latest_review_report` 取日期前缀最大、同日真审优先）。
- **实况**：`百炼/v3` 的最新报告 = `product/e2e/reviews/2026-12-03-adopt-baseline/review.json`（无 `schema_version`，`basis=auto-baseline`）；`hc-unify-application` / `devops-track-web` 的最新 = `2026-11-14-bootstrap-review`（无 `schema_version`）。三者当前复算分别为 WARN / PASS / PASS（实跑 `validate_review_report --dir`，只读）。
- **为什么 (a)(b) 救不了**：(a) 改的是 `auto_heal_review_report()` 的**新写** payload（`gen_e2e_scripts.py:1994-2007`，落 `{today}-{scope}` 目录），不会回写已存在的旧日期目录；`review_gate` 只在 missing/invalid/stale/baseline 且走 adopt / `mode: auto-baseline` 显式通道时才 `will_auto_heal=True`（`:2099-2124`），`atlas check` 本身不写盘。RFC §0.1 范围内 ② 写的是「8 份历史手写 v1 报告」，**不含这 15 份兜底**。
- **影响**：(c) 一落，采纳仓升级装配后 `审查报告形态` 直接 FAIL，且没有任何已登记动作能让它变绿（除非有人重跑 `gen_e2e_scripts --apply`）。RFC §4.2 的缓解「(a)→(b)→(c)，(b) 未完成不得进 (c)」对这条**结构性无效**。
- **修法**：把兜底报告纳入 (b) 的逐份清单；或改走 C4 的「回落 2 + WARN」，使 (b) 整步可删。

### C2 §2.1 对 `gen_e2e_scripts.py:1951` 的改动方向是反的，理由建立在一处误读上

- **位置**：`scripts/gen_e2e_scripts.py:1951` `sv = data.get("schema_version", 1)` 属 `review_report_status()`（def 在 `:1928`），读的是**最新报告**（任何来源），只在 `status == "FAIL"` 时用于算 `is_blocking_critical`（`:1953-1955`）。
- **误读**：RFC 写成「`existing.get("schema_version", 1)` … 因为自愈只覆盖自己的产物（`:1988` 已有 `existing.get("basis") != "auto-baseline"` 的拒覆盖守卫）」。`existing` 属 `auto_heal_review_report()`（`:1975`），守卫实际在 `:1989`，与 `sv` 无关——两个函数、两回事。
- **方向**：回落 1→2 会让**无版本号的老报告**改用 v2 豁免语义（`review_policy.py:128-136`：`pre_existing=true` / 带签字 `fixed|false_positive` 不再阻断）⇒ 门从「更严」变「更松」，与 RFC §0「不随格式一起删防绕过语义」、`shared/gates.md:53`「v1 报告任一 Critical 即 FAIL、不接受字段豁免」、以及 2026-12-09 深评「v1 是故意更严的防绕过闸」正相反。
- **修法**：删掉这条改动，或明确写成「保持 1，理由 = 存量无版本号报告按最严档判」。要改就必须先证明老报告的 Critical 豁免面不被放宽。

### C3 §2.4 不裁决 ⇒ 本 RFC 自己的第 (c) 步不可执行

- **位置**：`_support/review_policy.py:115-136`；`scripts/cli_review_convert.py:206,229-234`（`--schema-version` 只校验 `≥ 1`，1 仍可产出）；`scripts/validate_review_report.py:114-135`（显式 1 ⇒ 跳过 `validate_v2_finding` / `validate_v2_report_fields` / 指纹去重）。
- **自阻塞**：§2.4 选项 1 自认「需保留最小 v1 读入能力」，§2.4 末句又写「§2.3 的删读入分支须在这一条定了之后才动」。于是三步走的第三步在拍板前无法落刀，而 `duty-review/QUEUE.md:80` 已把它登记成「已拍待落刀」。
- **语义漏洞**：§2.3 只说收窄**回落默认值**。若不额外拒显式 `schema_version: 1`，(c) 之后显式 1 仍可绕过 v2 形态校验与指纹去重（比缺省更隐蔽）⇒「v1 退役」名不副实；若拒显式 1，则转换器必须同步拒 `--schema-version 1`（否则产出必红报告），且 `tests/test_cli_review_convert.py:149` 那条「降版不得开后门」的钉子要改。RFC 两条都没写。
- **修法**：把 §2.4 提为本 RFC 的**前置裁决**。推荐选项 2（删 v1 分支 + 转换器拒 `--schema-version 1` + 显式 1 判形态错），依据见 M4/M6。

### C4 §2.3 的两个选项与 (b) 的依赖关系没算清：选「回落 2 并 WARN」则 (b) 整步可删

- **实测**（只读；复算 v1→v2 的全部差量 = `validate_v2_finding` / `validate_v2_report_fields` / `calculate_status`）：8 份手写 v1 报告 + 全部兜底报告在 v2 语义下**零状态翻转、零 v2 形状错**（无一份带 `pre_existing` / `disposition` / `delta_only` / `round>=4`）。
- **推论**：§2.2 担心的「补版本号反而变 bad_shape」在实测语料上不成立；反过来，若 §2.3 选「缺失回落 2 + WARN」，(b) 的迁移/封存两难整步消失，(c) 的风险面只剩「老报告被按 v2 读」这一条已实测为零的变化。
- **修法**：§2.3 改成**单选**并写清它对 (b) 的决定作用；若坚持 bad_shape，则必须写明「(b) 未含兜底报告不得进 (c)」（C1）。

---

## Major

- **M1 §0.2「不是翻案」经不起原文核对**：`duty-review/QUEUE.md:116`（2026-12-09 深评内注）原文 = 「『迁移命令 + 封档 + 删兼容』方案判不立项…封档机制零消费面…**本行不再接受「删兼容」提案**…按升室判据走 DR2 **而非重提迁移器**」。RFC §0.2 自称「不建迁移命令、不建封档机制」，§2.2 却把 b-2「封存到 `archive/`、校验器跳过 archive 目录」列为二选一——b-2 就是被否的封档机制本体。技术上也站不住：`latest_review_report` 只遍历一层且 `REVIEW_DIR_RE = ^(\d{4}-\d{2}-\d{2})-(.+)$`（`gen_e2e_scripts.py:1817,1835-1841`），`archive/` 天然被跳过 ⇒ b-2 的实际效果是「改目录名让定位器看不见」，与 `shared/independent-review.md:95`「保留名内出现 `review.json` ⇒ 按报告校验（响亮，不静默跳过，防改名绕过审查）」同形反例。另：DR1 要求「旧行号 + 新证据」，RFC 给了新证据却没引这条否决原文，升室路径合规，但需**显式**交代这层。

- **M2 与门册登记的「不回扫存量历史报告」纪律正面冲突，RFC 全文未提**：`scripts/validate_review_report.py:29-32`（显式盲区）、`shared/gates.md:53`（「**不回扫存量历史报告**（形态契约对新落盘生效——回扫 = 永久红 ⇒ 静音门）」）、`docs/gates/iron-gates.md:98`。RFC 的 (b) 就是一次有组织的存量回写/搬迁；§4.2 把「32 份存量会变 bad_shape」当风险，缓解却是「(b) 未完成不得进 (c)」——用「回扫存量」消解「回扫存量」的风险，逻辑自指。低成本解是既有的「只约束增量」纪律（`shared/global-rules.md:109`）：(a) + 收窄回落，存量一份不动。

- **M3 存量盘点不可复现，且漏了两类文件**：按 RFC §1.1 的仓清单全量 `rglob("review.json")`（含 `.atlas/` 副本与工作副本）= 30 份，其中 v1 24 份 = 兜底 15 + 手写 9；9 份手写里含 1 份重复工作副本（`跨网传输/2026-11-17/atlas-reverify/work/sign-probe/...`）与 1 份不在任何 reviews 目录下的（`百炼/v2前端/.trellis/tasks/10-16-atlas-e2e-genchain-defects/review.json`）。RFC 记「33 = 25 + 8」，两数都对不上；`.trellis` 那份说明「v1 存量」扫 `product/reviews` 扫不干净。§1.1「最新一份 v1 报告日期 = 2026-12-02」也不成立（`百炼/v3/…/2026-12-03-adopt-baseline` 是 12-03 的 v1）。修法：(b) 清单改为逐条文件路径 + 复算脚本，别用汇总数。

- **M4 §1.2 证据 B「`--schema-version 1` 全仓无调用方」是错的**：`tests/test_cli_review_convert.py:149` 用 `["--expected-files","1","--round","5","--schema-version","1"]` 断言 rc==2——这是「降版不得开后门」的**在役钉子**；另有两处活引用 `docs/guide/changelog.md:1297`、`research/2026-12-03-review-cost-decision.md:30`。§2.4 选项 2 因此不是「无消费方清理」，代价要按此重估。

- **M5 §3「生效会写到哪」漏了四类必改/必核载体**：
  1. 门册两处（RFC 只写「若登记了…同步」，实际**已登记**）：`shared/gates.md:53`（明写 v1 语义 + 防 `--schema-version 1` 后门 + 不回扫）、`docs/gates/iron-gates.md:98`。门册行另有 `tests/test_gate_registry.py` 三钉守形态。
  2. 契约示例：`shared/independent-review.md:45-68` 的 `review.json` 示例**根本没有 `schema_version` 键**，而 `skills/atlas-design-review/SKILL.md:32` 把 §3 当形态权威。按示例产出的报告在 (c) 之后必红，示例必须同批加字段。
  3. 地图锚：`docs/map/review.md:14,17`、`docs/map/e2egen.md:16,44` 有行数锚与符号锚，`tests/test_map_anchors.py` 对 ±3 行漂移与 `index.md` 数字快照置红；`609a6c9` 当日就因漏更地图锚补了一笔。
  4. 新增测试的连带（AGENTS.md 2026-12-20 教训）：`tests/platform_skips.json` 分区 + `tests/fixtures/platform_collected/*.json`（用 `--collect-only` 整体重写）+ baselines，且须带 `ATLAS_TEST_ENV` 跑全量。

- **M6 收益侧独立复核：删 v1 读入分支对真实语料的行为差量 = 0**。v1 与 v2 只在「含 Critical 且带 `pre_existing` / 带签字 `disposition`」时才不同（`review_policy.py:126-136`；`validate_review_report.py:127-144` 的 v2 形状与去重只在 `>=2` 时跑）。实测 24 份 v1：兜底 15 份 `checks: []`；手写 9 份无一带这些字段（v2 形状校验全空、状态零翻转）。即：删分支省不下任何真实成本（四个 `get(...,1)` + 两个 `if`），却要付 (b) 迁移/封存、契约与门册改写、地图锚、测试基线、以及 C1 的采纳仓打红面。§4.5 自认「收益主要是概念清爽」是准确的。

- **M7 半清状态不是「接受」就完事：QUEUE 那条行的出室判据仍不可达，且未登记后置**。`QUEUE.md:116` 出室判据 = 「维护者确认无老采纳仓持有老产物 ⇒ 一次性清理批归档」，而 §1.1 自己证明老产物仍在；§0.1 又把撞 M294 的两处等全部划出 ⇒ 这行永远结不掉。按 AGENTS.md 硬规则「现在做 / 登记后置 / 明确不做」三态：§0.1 写「范围外（明确不做）」却没在 `.atlas/deferred.json` 落 `status=dropped` 条目，§2.4「本 RFC 不裁决」也没登记后置（无 owner / trigger / closeout）。（措辞本身没踩门禁正则——用 `_support/deferred.py:33-41` 的 `GATE_RE` 对 RFC 全文实跑 = 0 命中，所以这是纪律缺口、不是门红。）

- **M8 b-1 的执行面没写清：改的是采纳仓文件，会在采纳仓制造脏树**。目标文件在 `/Users/sunwenzhe/Desktop/{百炼,跨网传输}/…`（仓外、多为 git 仓）；本仓刚因「v3 采纳仓脏树悬案」立过案（`QUEUE.md:121-122`）。§2.2 代价栏只写「改动采纳仓文件（本仓外）」，没写：谁执行、是否入库、失败如何回滚、`project/官网` 非 git 仓怎么办、并行会话正在改同一仓怎么办。

---

## Minor

- **m1** `review_policy.py:179,229` 的改动是空操作：两处在 `delta_warnings` / `delta_notes` 内，判据是 `schema_version < 3` 才早退（`:180`、`:230`），回落 1 与 2 行为完全一致。§1.2「四处回落」与 §3 改动面里，真正有行为的只有 `validate_review_report.py:114` 与 `gen_e2e_scripts.py:1951`。
- **m2** 术语：`bad_shape` 不是本校验器的级别（`validate_review_report.py:60-68` 只有 PASS/WARN/FAIL；该词出自 `validate_prd` 一侧）。
- **m3** §2.1 引的守卫行号是 `:1988`（实际 `:1989`），且把 `existing` 与 `data` 混用——见 C2。
- **m4** `tests/test_review_report.py:37-44` 的基线夹具 `GOOD` **不含 `schema_version`**，13 条用例直接依赖缺省回落（含 `test_good_report_passes`）；`tests/test_gen_e2e_scripts.py` 9 条、`tests/test_atlas_check.py` 3 条同类。§2.3/§6 把「grep tests」留成待办，实际规模是「整个文件的基线夹具要改」，应写进 §3。
- **m5** M100 引用不准：`tests/test_review_report.py:489-510` 钉的是 **v2 签字严格性**（三处 `schema_version=2`）；全仓没有任何用例钉 v1 分支。这既说明 §2.4 选项 2 不撞现有钉，也说明「v1 防绕过闸」今天**零测试覆盖**——保留或删除都该补一条钉。
- **m6** `shared/independent-review.md:99` 的「`executed`（缺省值 `true` 兼容存量报告）」与 (c) 之后的「缺 `schema_version` 即红」并排读会自相矛盾，契约里另一处存量兼容措辞要一起改。
- **m7** 状态不一致：RFC 头写「草案（Draft）·待双评审与维护者拍板」，`QUEUE.md:80` 已登记「已拍 2026-12-20｜落刀状态：待落」。拍板内容是「起 RFC 按三步走」，不等于批准落刀；两处应统一，否则按 QUEUE 走就跳过了双评。

---

## 对七个评审重点的直答

1. **是否翻案**：部分成立但未正面交代。深评四条里，②（3→5 列）、①（`LEGACY_STATUSES` 撞 M294）确实划出；⑥（v1 是故意更严的闸）只规避一半（推给 §2.4）；**封档机制那条没规避**——§2.2 的 b-2 就是它。且 `QUEUE.md:116` 明写「不再接受删兼容提案 / 而非重提迁移器」，RFC 未引。
2. **范围是否合理**：切法可接受（撞 M294 的两处确实不能碰）。真问题不是「版本兼容策略不一致」（那本来就不对称），而是 ① (b) 不含兜底报告（C1）；② M7：QUEUE 那行永远结不掉 + 未登记后置。
3. **§2.4 是否逃避**：是——它把 (c) 变成不可执行（C3）。格式退役后**没有**需要 `--schema-version 1` 最严档的场景：它的唯一作用是防绕过，而「拒显式 1」本身就把绕过关死；实测语料零使用（M6）。三选项里选 2，且必须与「转换器拒 `--schema-version 1`」+「显式 1 判形态错」同批。
4. **收益是否匹配**：不匹配慢车道全流程。删分支的行为差量实测为 0（M6）。建议**只做 (a) + 收窄回落（回落 2 + WARN）**，把「删分支」退回后置并给触发器（建议触发 = 出现第一份「显式 `schema_version: 1` 被用于绕过 v2 形态/去重」的真实实例，或采纳仓 v1 存量清零）。
5. **遗漏的消费方**：`_support/workflow_finish.py:161-162`（旧报告兼容分支；缺陷 finish 要求 sv==4）；`_support/bug_backflow.py:892-893`（change finish 要求 sv==4）；`scripts/review_closure.py:323` + `:81-87`（读 review.json 不看版本，v1 findings 无 fingerprint 走 `compute_fingerprint` 兜底）；`scripts/atlas_review.py:477-497`（把 `worktree_staleness` 写进 review.json 顶层，而该字段只在 `schema_version>=4` 时被校验）；`scripts/gen_e2e_scripts.py:1958-1966`（basis 形状锁不看版本 ⇒ 旧 v1 兜底报告永远不会被自愈重写，正是 C1 的成因）。
6. **契约载体**：`shared/independent-review.md:35-85` 确实管报告形态，但示例无 `schema_version`；`shared/gates.md:53` **已登记** v1 语义与「不回扫」，RFC 的「若登记了」应改成确定项，并补 `docs/gates/iron-gates.md:98`。
7. **b-1 是否安全**：实测安全（8/8 份手写在 v2 语义下零形状错、零状态翻转），比 RFC 担心的更安全；但 b-1 解决不了 C1，且有 M8 的执行/回滚缺口。b-2 建议删掉（M1 + 契约 §4 反改名绕过）。

---

## 总裁决

**需重大调整** —— (a) 值得做、方向也对；但 (b)(c) 建立在两处误读（C2、C4）与一处漏算（C1）之上，按现稿落刀会打红采纳仓，且第 (c) 步在 §2.4 未裁决前无法执行。最小可落版本 = **(a) + 收窄回落（缺失按 2 读 + WARN）**，其余退回后置并登记触发器。
