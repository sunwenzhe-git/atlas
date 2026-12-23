# RFC-20261223-03 · 门准入与退役纪律：给每道门一张「出生证 + 出院证」（r2）

- **状态**：**已落刀（2026-12-23，提交 `c26aa43`）**（r2 经 A/B 双评修后通过）
- **日期**：2026-12-23 · **owner**：@sunwenzhe
- **依据**：`research/2026-12-22-ablation-full-report.md` §9/§10（含 2026-12-23 口径更正）；`skills/atlas-ablate/SKILL.md` §3.5 五道闸；`research/decisions/TEMPLATE.md`；`RFC-20261223-01`
- **双评留痕**：r1 A 路 `proposals/REVIEW-20261223-03-a-gate-admission-and-sunset-discipline.md`（修后通过，1C+5M+7m）／B 路 `proposals/REVIEW-20261223-03-b-gate-admission-and-sunset-discipline.md`（修后通过，1C+6M+6m）
- **基线**：HEAD `a6854d3`（RFC-20261223-02 七域退役 `eadb794` 已入史）
- **档位 / 车道**：文本纪律，**慢车道**（触 `shared/gates.md` + `skills/`；`research/` 不在三车道闭集内，随同批）；不新增机器门、不新增任务收口前置
- **触发**：维护者 2026-12-23「反思当时为什么会加这些东西，以后能不能避免」

---

## 1. 现象与取证

### 1.1 本轮翻出来的事实

1. **一波「防未来」的门集中在 11-22 ~ 11-24**（全部早于 §3.5 立项判定协议 2026-12-04 落地）：
   - `RFC-20261122-04` 机制文档机器面（WARN）→ `RFC-20261123-01` 升格 FAIL 判门（`mech-declares.md`）；
   - `RFC-20261122-07` 尝试预算 / 退出码 / 负断言（`attempts.jsonl`、`budget_exceeded`）；
   - `RFC-20261122-08` 行级锚定测量面（`anchoring-stats.json`）；
   - `RFC-20261124-01` 需求覆盖对账（WARN）。
2. **当时的文本自认不是数据驱动**：
   - `RFC-20261123-01` §1：「兑现方式如实登记：**设计变更兑现，非数据兑现**」（逐字，`:13`）；
   - `RFC-20261122-07` §1.1：「宿主 agent 可无限撞门烧 token」（未引具体病案；该 RFC 自称设计级取证）；
   - `RFC-20261122-08` §1.3：「**仓内零行号漂移病案**」。
3. **写了退役判据也没人兑（旗舰病案）**：
   - `RFC-20261122-08` §5 摘除判据 =「连续 ≥3 个真实判据窗 mismatch=0 且 unresolved=0 且 unanchored(no_field)=0 ⇒ 另批议摘除」；
   - `shared/gates.md:57` 写死了**聚合探针建时点**（`= 第 3 个判据窗落盘时，或任一窗 mismatch/unresolved > 0 时，先到为准`）；
   - 实测本机 7 份 `anchoring-stats.json`：mismatch 全 0；`12-02(revert)` 窗 unresolved=1、`12-01` 窗 unresolved=4（**真实信号窗已出现**）——**聚合探针未建、无人回看**。
   - 注：`12-02(kb)/12-03(feedback)/12-04(HOME-CLEAR)` 最后 3 窗虽全零，但三窗 **total 均为 0**（零 comment 空窗，判据空洞满足）——**不得当「够格摘除」的证据**；真正的病案是「探针到期未兑」。
4. **本代实测（报告 §9/§10，含 2026-12-23 口径更正）**：剔除源仓 626 次（无 `.atlas/validators/`，21 校验器恒 SKIP）后采纳仓 279 次；
   7 域门每门 49 SKIP（**随后已由 `RFC-20261223-02` 落刀 `eadb794` 整链退役**）；`validate_deferred` 域在源仓在用、`validate_backend_abi_v2` 为 N/A（14）；
   7 任务 / 30 条 `attempts.jsonl` 全是流程文书红，`budget_exceeded` **0 条**。
5. **更大的漏网病案**：`2026-11-26` 治理能力吸收 7 域（≈12,081 行）上线至退役 **0 启用**（`RFC-20261223-02` §1.2、`eadb794`）。
6. 维护者 2026-12-23：「不用证据也能删，有时候就是没有证据的，没办法」——**可以删，不等于可以一直加**。

### 1.2 制度缺口（病因）

1. **准入只看「想得到」，不看「发生过」**：凭设计想象就立 FAIL 门 / 扣预算。
2. **只算误报，不算长期税**：不量读规则 / 填表 / 反复 verify 的 token 与注意力。
3. **只有加门的人，没有「到期该摘」的人**：写下的退役判据没人执行（探针建时点都写死了也没人建）。
4. **自证型判据被当成门**：输入是模型自写的申报表，测的是配合度不是世界。

---

## 2. 决策与权衡

### 2.1 核心定案：接入既有 §3.5 决策记录；不另立第二套准入

**不造新表、不另立三问**——挂到在案的 `skills/atlas-ablate/SKILL.md` §3.5 五道闸 + `research/decisions/TEMPLATE.md`
（已有字段：`evidence_problem`/`sample_n`、`falsification`/`deadline`/`stop_loss`、`insurance_exemption`、
`owner`；`scripts/decision_record_check.py` 机器判齐套）。

#### (a) 新增门 / WARN→FAIL 升格：必附 `research/decisions/` 决议记录

- RFC 必须附一份 `research/decisions/<日期>-<主题>.md` 并在正文引用其 id；
  字段对位：**出生证** = `evidence_problem` + `sample_n`（G1 病案证据）；**出院证** = `falsification` + `deadline` + `stop_loss`（G2）。
- **无病案**（`sample_n` 不足且非灾难面）⇒ 只能走**保险型**：`insurance_exemption: 是` + 写清保费（每次多少秒 / 多少 token），不得默认 FAIL。
  保险型原义见 `research/2026-10-23-ablation-differential.md:303-306`。
- **灾难面例外**（权限 / 数据丢失 / 契约破坏 / 鉴权 / CI 不变式）：`insurance_exemption: 是` + 维护者显式拍板 +
  保费登记 + 复核期限 ⇒ **允许带 FAIL 出生**（对齐 `ablation-differential.md:303-306` 与 SKILL §3 人工例外形态）。
- **自证型不算门**：结论只依赖模型自陈（无机械事实可核）→ 不算门；「机械判据 + 豁免申报阀」型
  （如 `mech-declares`：判据 = 暂存集∩globs 机械事实）不在此列，按案议。
- `proposals/TEMPLATE.md` / `README.md`：加一句指针（门类 RFC 附决议记录）+ **非门类 RFC 写「不适用」** 分支（不强迫每份 RFC 填表）。

#### (b) 默认 WARN / 测量，升格要数据

不得用「设计变更兑现」升 FAIL；先影子 / 测量，出现真实漏单再升级（灾难面例外见 (a)）。

#### (c) 每代固定「到期门复核」，出院证必须有 canonical 落点

- **出院证判据值落 `shared/gates.md` 门行**（先例：`:56`、`:57` 的行内判据）；无门行可挂的（流程纪律类）落其登记行。
- 每代消融报告固定列「**到期待复核**」一节，**分三筐**（不混）：
  1. **判据已满足**（数据来自 gates.md 行内判据指名的产物面）⇒ 可给「该退」建议；
  2. **零到达 / 零触发**（数据来自现行 §9 到达率三态）⇒ 只许「继续观察 / 域启用确认」，
     并附 SKILL §2 限制性读法（「到达率只作读法与假设、不作判据」）；
  3. **流程门**（无 check-events 数据）⇒ 显式记缺口（报告 §10.4）。
- 复核节须挂「**本代新增 / 升格门出生证答案索引**」（逐门：`decision_id` / 病案有无 / 出院证有无）——
  让纪律每代自证。
- 第一代清单来源：`RFC-20261223-02` 执行记录（`eadb794`） + 各 RFC §5 判据 + `gates.md:56-57` 判据行。

#### 不做什么

- 不设「门数量上限」、不自动删门（维护者拍板）；
- 不新增机器门、不新增任务收口前置（只改文本纪律）。

### 2.2 最强反方与证伪条件

- **最强反方**：这套纪律自己就是又一本文书；好门（保险型）往往也是先有恐惧后有数据；按「无病案不立项」会把它们拦在门外。
- **回应**：① 不追改存量门，只约束未来新增 / 升格；② 保险型 / 灾难面有出生-FAIL 通道（写保费 + 复核期限）；
  ③ 接入既有 §3.5，不是新表；零机器门、零任务收口前置。
- **证伪条件（可判）**：每代报告「纪律体检」一行：本代新增门 RFC 数 / 准入指针引用率 / 到期待复核兑付率。
  若连续两代出现：① 新增 / 升格门 RFC 无决议记录 ≥1 例；或 ② 到期判据满足的门未出现在复核节 / 未处置 ≥1 例
  ⇒ 本纪律失败，改机器门或废止。
- **被否备选**：门数量上限（硬配额会逼人删好门）；自动删门（越权）；不做（只增不减）。

### 2.3 代价与兼容

- 慢车道文本改动（`shared/gates.md` + `skills/atlas-ablate/SKILL.md` + `proposals/` 模板 + `research/` 报告节）：
  零代码、零任务收口前置；存量门不追溯。
- 触 `skills/` 须同批维护契约测试（`tests/test_skill_atlas_ablate.py` 措辞钉）、`atlas eval host` Tier A；
  触 SKILL.md 在安装树内须重录 installer golden（`proposals/RFC-20261103-04-installer-golden/fresh.json` 等）。

---

## 3. 改动面清单（若拍板落）

- [ ] `proposals/TEMPLATE.md` + `proposals/README.md`：门类 RFC 附 `research/decisions/` 决议记录指针 + 非门类「不适用」分支
- [ ] `shared/gates.md`：登记表说明增「新增门须有出生证 / 出院证（判据值落门行）」一句（存量行不改）；触行数锚同批
- [ ] `skills/atlas-ablate/SKILL.md` §2 + runbook §8.1：每代报告「到期待复核」三筐 + 出生证答案索引 + 纪律体检一行
- [ ] 测试：`tests/test_skill_atlas_ablate.py`（措辞钉）+ installer golden 重录 + `ledger_snapshot --write` / `test_map_anchors.py --fix`
- [ ] 不新增门、不改判据、不新增任务收口前置

## 4. 验证与测试

- 全量 `ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q`
- `python3 scripts/atlas_check.py --fast`
- 触 `skills/`：`atlas eval host`（atlas-playground）Tier A 回放；`tests/test_skill_atlas_ablate.py` 正断言 + 删关键句必红变异
- `gates.md` 行数锚 / 地图锚：`ledger_snapshot --write` / `tests/test_map_anchors.py --fix`；安装器 golden 重录
- 4.5 留出验证：不适用（无门 / 无校验器判据改动）

## 5. 评审记录（r1 → r2 处置）

- 双评均「修后通过」（A：1C+5M+7m；B：1C+6M+6m）。已修：
  - (a) 接入 `research/decisions/`（§3.5）单源，不另立三问；`proposals/TEMPLATE.md` 只加指针 + 非门类「不适用」；增灾难面出生-FAIL 例外；自证型定义收窄（不误杀申报豁免阀正型）；
  - (c) 分三筐 + canonical 落点（`shared/gates.md` 门行）；第一代清单一改为 RFC-02 执行记录 + 行内判据；
  - anchoring 证据改写为「聚合探针到期未兑」（弃用 total=0 空窗的「连续 3 窗全零」误读）；
  - §1.1.4 证据更新（RFC-02 退役 7 域后 9 门读数已过时；deferred/abi 按 §9.1 更正）；
  - 保险型出处改为 `ablation-differential.md:303-306`；车道改慢车道；§4 补全量 pytest / `atlas_check --fast` / Tier A / golden / 措辞钉；
  - 证伪条件命令化（每代「纪律体检」一行）；错字「兑現」修正；「零新必填前置」改「零任务收口前置」。


## 6. 执行记录（2026-12-23）

- **落刀提交**：`c26aa43`（21 文件，+155/−45）。
- **改动面**：`proposals/TEMPLATE.md`（门类 RFC 附加义务指针 + 非门类「不适用」）· `proposals/README.md` §2 · `shared/gates.md` 元规则第 4 条（出生证 + 出院证；判据值落门行；存量不追溯；行数 217→218，docs/map 两处行数锚同批）· `skills/atlas-ablate/SKILL.md` §2「到期待复核」段（三筐 + 出生证答案索引 + 纪律体检）· runbook §8.1 附属节 ⑥ · `tests/test_skill_atlas_ablate.py` +9 措辞钉 · 四轨 `platform_collected` 3201→3210 + `platform_skips.json` baselines · installer golden 重录 8/8（含并行 `5385644` 的 `atlas_check.py` 载荷漂移）。
- **验收**：全量 `tests/run_parallel.py` **3200 passed / 10 skipped / 14 subtests / 0 failed（128.17s）**；`atlas_check --fast` OK；`ledger_snapshot` 全对齐；golden `--check` 8/8。
- **atlas eval host**（atlas-playground，`--host-ref HEAD`）：`pass2pass=3 / pass2fail=0 / new_red=0 / gate_green 12→12`（无回归）；`gate` 既有漂移两条——`PG-WORKFLOW-PLAN` fail→fail（0.7.0 退役 `--requirement` 文本通道）、`PG-METRICS-CLI` anchor_missing（`atlas_metrics.py` 已删）——与本批无关，登记 playground `eval-cases.json` 待修。
- **回滚**：`git revert c26aa43`。
