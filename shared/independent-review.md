# atlas 共享契约 — 独立审查

> 「独立审查」这一机制的**骨架正文**：四类实例（产品事实/ E2E 用例 / 实现代码 / 设计决策）共同遵守。
> 正文只此一份；各实例按路径引用 `.atlas/shared/independent-review.md`，**不得复制骨架条款**。
> 各实例**只声明自己的**四项：**审查维度** / **回退环取值** / **权威输入** / **fan-out 单位与阈值**。
>
> 决策依据：`3507` **P14–P22**；讨论与取证：`3508 §46–§49`（历史卷）与 `3509 §C12`。

## 1. 四类实例与各自的接线

| # | 实例 | 维度与阈值在哪 | fan-out 单位与阈值 | 回退环取值 | 权威输入（缺则**不得**给「通过」） | 门禁挂点 |
|---|---|---|---|---|---|---|
| ① |产品事实（`atlas review`） | `rings/facts/reference.md` §8 | **不扇出**（单审查者：本实例的维度本身就是跨域一致性判据） | 生成阶段（诊断 / 定位对齐 / 范围冻结 / 逐域落地） | `.atlas/spec/structure/` 事实 + 范围冻结结论 | 交付用户 review 前的自检 |
| ② | E2E 用例 | `rings/e2e/reference.md` §12 | 页面分片（复用 testid 双向校验的同一分区键）+ 超阈值（**20 条或 500 行**）按用例 ID 区间再切 + **一个全局审查者** | `facts` \| `e2e` | 域级产品事实的 AC + 该页用例分片 testid 清单 | 阻断脚本生成 |
| ④ | 设计决策 | 本文件 §8 | 按 **frontier 轮次**（一轮问答一次） | 无资产回退（对象是决策本身） | 设计树 + 前沿问题 + 该轮推荐 | 低风险一致 ⇒ 自动通过；**`global-rules.md §7` 四条一律人工** |
| ⑤ | 实现代码（CLI / 会话子代理独立审查；2026-09-29 接入并首跑；2026-11-20 issue #68 补 `session` 执行器） | 本文件 §10 | **不扇出**（单审查者：diff 即范围） | `implement` \| `facts` \| `e2e` | 需求卡 + 受影响域级产品事实的 AC + 受影响用例分片（经 background 类机制注入，不喂整仓） | 收口完成门：有 `Critical` ⇒ 域不收口（与「E2E 全 green」并列，挂 `closeout.md` 步骤 10） |

- **报告落点**：`product/<环>/reviews/<日期>-<范围>/`（各环产物目录下的 `reviews/`，与 `C11①` 的人工缺口清单目录 `product/reviews/` **不同角色**，不得混用）。
- **四处骨架同构**是本契约存在的理由：各写一遍 = 四份正文，必漂（`shared/single-source.md` §1）。
- **新增实例**时：**只加一行**接线，骨架不重写；维度与阈值仍归该实例自己的契约（⑤ 即先例：语义条款落 §10）。

## 2. 骨架条款（硬，四类实例共同遵守）

1. **只审不改**。审查者**不落笔改动被审对象**；发现的问题映射回生成阶段，改完**必须重跑全部维度**（改动即作废旧结论）。
2. **独立结论 —— 先独立得出，再比对**。审查者在**不看**生成者自评 / 推荐答案的前提下给出结论，之后才与推荐比对。禁止「你同意吗」式提问：同源推荐 + 同框评审会让「一致」失去证据力。
3. **分级**（只此三档，取值写死）：
   - **`Critical`** —— 会让**下游产出建立在错误事实上**的缺陷，或**断言通过而行为不存在**的假绿通道。有 `Critical` ⇒ 门禁阻断。
   - **`Major`** —— 不影响下游可执行性，但让产出与依据脱节：覆盖缺口、维度冲突、术语漂移、回退环指错。
   - **`Minor`** —— 一致性、措辞、可读性。
4. **每条 finding 必带 `回退环`**，取值从该实例的闭集里选（见 §1 表）。同一 finding 可跨环：**`首改环` = 必须最先动的那一环**，其余环按全链路列出。
5. **留痕双份**：人读 `README.md` + 机读 `review.json`（形态见 §3）。**被审对象的正文不得写入审查意见**——审查报告是**记录类**，被审对象是**交付面**，只写被接受的最终状态。
6. **硬口径**：缺**权威输入**（§1 表第 5 列，或该实例自己声明的等价物）时，**明确说明无法判定完整性，不得给出「通过」**；**不得以「文档内部自洽」代替完整性结论**。
7. **维度封闭 + 兜底出口**：审查者只按该实例的固定维度填结论表；另有**可选**字段 `other`，契约要求它**默认留空**，且 `other` 报出的问题**不计入门禁**（只作人工参考）。理由：完全封闭会把荒谬但真实的问题挡在「不在维度内」；全开放则退化为无界探索。

## 3. 输出契约（双份）

**人读** `<报告目录>/README.md`，三段式：

1. **审查总结**：`通过` / `需修改` / `需重大调整`
2. **问题清单**：按 `Critical` / `Major` / `Minor` 分级，每条含 `问题描述` / `涉及文件与位置` / `修改建议` / **`回退环`**
3. **优化建议**（含参考小节：`other` 字段的产出）

**机读** `<报告目录>/review.json`，**对齐校验器既有输出契约** `{ok, status, checks[]}`：

```json
{
  "ok": true,
  "status": "PASS",
  "root": "<项目根>",
  "scope": "<本次范围>",
  "unit": "<扇出单元键，如 页 slug / 用例 ID 区间>",
  "round": 1,
  "expected": 4,
  "reviewed": 4,
  "budget_exceeded": false,
  "cli_status": "complete",
  "failed_files": [],
  "waived_files": [],
  "reused_files": [],
  "cli_warnings": [],
  "checks": [
    { "id": "D1", "level": "Critical|Major|Minor",
      "check": "<维度名>", "target": "<用例 ID / 页 slug / ...>",
      "detail": "<问题描述>", "rollback": "<回退环>" }
  ],
  "other": []
}
```

- **`unit` / `round`**（2026-09-27 补）：单元产物的扇出单元键与**第几轮**。每复审一次 `round` +1；两者都落进文件，供「未改动单元复用上轮结论」（§6 第 5 条）与 §4「复审落点」使用。
- **`expected` / `reviewed` / `budget_exceeded`**（2026-10-06 补，`3509 §B112` 残留清偿）：**应审 N / 实审 M 对账的机器落点**（§6 第 8 条）——**必填**（单审查者实例记 `1 / 1`）；`reviewed != expected`（少审 `M<N` 或多报 `M>N`——多报只在无 coverage 时出现，说明 M 只剩自评）或 `budget_exceeded: true` ⇒ 报告级 `status` 至少 `WARN`（下限单源 `review_policy.count_floor`）（状态映射复算含此下限，`cli_review_convert` 同规则）。实例 ⑤ 由 `cli_review_convert` 写入；①②④ 由聚合器写入。**报告落盘当轮必跑** `scripts/validate_review_report.py --dir <报告目录>`（形态 + 对账门，登记 `shared/gates.md` 2.1）。
- **coverage 权威（Batch A，2026-10-31，`RFC-20261031-01`）**：CLI 提供 `manifest.coverage` 时，`reviewed` = `completed[]` 去重文件数（`reviewed_files` 同集）；`summary.files_reviewed` 只作自报，不一致以 coverage 为准并进 `cli_warnings`。`cli_status`（`complete|completed|success|partial|failed|skipped|unknown`；`success` = `ocr scan` 整文件通道的完成态）/ `failed_files` / `waived_files` / `reused_files` / `cli_warnings` 为可选审计字段；`cli_status=partial|failed` 或 `failed_files` 非空 ⇒ 状态下限 `WARN`（**不得降级阻断性 Critical**）；`skipped|unknown` 只记录。无 coverage 的旧 CLI（及不产 coverage 的 `ocr scan` 通道）回退 `summary.files_reviewed`，并在 `cli_warnings` 点名「实审数取自评、可被高估」。
- **delta v3（Batch B，2026-10-31，`RFC-20261031-01`）**：`delta_only=true` 的新报告使用 `schema_version=3`；必须提供非空 `head_sha`（`--head-sha`，**不得用 `--to` 兼取**）与 `reviewed_files`（coverage completed 或显式 `--reviewed-files`）；`selected_files` 记录 coverage selected。v3 delta 对 `len(reviewed_files) != reviewed`、finding target 不在 `reviewed_files`、`reviewed_files ∩ failed_files`、`selected_files` 数量/分区 ⇒ `WARN`；v2 delta 缺 `head_sha` 只 WARN（兼容）。无 coverage 且无显式列表 ⇒ 拒绝产出。`reused` 不计入 `reviewed`（语义未确认），因此 2 completed + 1 reused 的 3 文件轮会如实 `M<N` WARN，而不是假 PASS。
- **v4 内容封口（2026-11-03，`RFC-20261103-01`）**：`schema_version=4` 的报告必须带 `review_scope: {manifest, sha256, files[]}`——`files[]` 覆盖 CLI 实审集（delta = `reviewed_files`；非 delta = `coverage.completed` 或显式 `--reviewed-files`），每项 `{path, sha256, status?, size?, hash_mode?}`，根 `sha256` = 排序后 `path + sha256 + hash_mode` 的摘要。**不覆盖全工作区**（并行 WIP 的无关改动会恒假红）。**round ≥ 2 的增量复审继承（2026-12-22，issue #112，`DESIGN.md` D231）**：`files[]` = 本轮实审集 ∪ 继承条目——前轮已审、当前仍暂存且当前内容摘要 == 前轮记录摘要（同路径取最新轮）的路径并入，条目带 `review_round` 来源轮（缺省 / == 本报告 round = 本轮实审；`1 ≤ 来源轮 < round` = 继承）；继承来源必须在对应轮 `findings/<unit>.r<轮>.json` 的 `review_scope.files` 有**同内容记录**（转换器核验，未审路径不得借继承混进封口）；本轮计数对账只数本轮条目（`reviewed` / `reviewed_files` 不含继承）。否则全暂存区封口（`workflow_finish` 的 finish / verify 判据）会把首轮已审未变化的暂存文件当新增范围判 `scope_stale`。v4 只由 `cli_review_convert --scope-manifest` 的新落盘报告产生；`validate_review_report --scope-manifest` 只对**本轮刚转换产出**的报告复算（旧轮/存量不带该参数 ⇒ `WARN`，不追溯判红）。内容漂移的受控降级 = `--accept-scope-drift <sha256> --accept-by <name> --accept-reason <text> --user-confirmed`，写入 `review_scope_drift` 并标记 `reviewed=false`，不伪装成已复审；缺 `--user-confirmed` / 签字 / 理由 ⇒ exit 2。`finish` / `verify` 读 v4 报告先按本节判完整性：缺 `review_scope` 或其必填键（`manifest` / `sha256` / `files`）、摘要自检不过 ⇒ `review_artifact_incomplete`（不扣次，exit 2），不走旧报告兼容分支；范围齐全但与当前暂存内容不符，仍由全暂存区封口判 `scope_stale`。
- **scope 契约 v2（2026-12-23，`RFC-20261223-04`，issue #117）**：新报告一律使用 `review_scope.schema_version=2`（单树也写）：`trees[]` 逐树钉 40 位 `base`/`head` OID（index 的 `head="INDEX"`），`files[]` 每项带 `tree`；删除条必须带 `base_sha256`（基线 commit 的 blob 内容锚）；摘要统一为 `manifest_digest(trees, files)`（`review_round` 入摘要，`status/size` 不签名）。树集合只认显式 `--tree` 或 `atlas.solution.yaml` 的 `members[].path`（+ `.`），不做 `.gitmodules` 自动发现；`atlas review`/`verify`/`finish`/`progress`/`closure` 共用 `resolve_review_trees` 与逐树枚举。v1 旧报告只读兼容、不回写；`load_manifest` v2 自检 `manifest_digest == scope_sha256`，`verify_manifest` 重算内容字段并携带 `review_round` 复现摘要；index 报告允许「审后已提交删除」按 `base_sha256` 复算；`worktree/commit` 删除条不做跨时间漂移。
- **`schema_version: 2` 与收敛与处置扩展（2026-10-21，`DESIGN.md` D129）**：
  - **`checks[].fingerprint`**（可选，v2 推荐）：基于目标文件路径（排除行号）+ 检查类别 + 核心摘要计算的去重指纹。v2 报告中未关闭（`disposition != "fixed"`）的 finding 出现重复 fingerprint ⇒ 校验器直接 FAIL，防止反复报同类问题刷分。
  - **`checks[].pre_existing`**（bool，缺省 `false`）：标记该缺陷是否为改动前即已存在的存量代码问题。`pre_existing=true` 的 Critical **不阻断本次收口**，但状态下限维持 `WARN`（记录于存量台账，不静默放行）。
  - **`checks[].disposition`**（闭集：`open` / `fixed` / `false_positive` / `intentional` / `ignored`）：每条 finding 必须有显式处置（签字与取证字段**必须是非空字符串** —— `disposition_by: 123` / `disposition_evidence: ["x"]` 不算，`RFC-20261101-03`；判据单源 `review_policy.signed_str`）状态。若标记为 `fixed` 或 `false_positive`，必须附带非空 `disposition_by`（人/架构签字）与 `disposition_evidence`（取证说明），否则仍按阻断性 Critical 计算。
  - **`checks[].verification`**（可选对象）：外部或二次审查者验证结论 `{status: "confirmed"|"rejected"|"inconclusive", by, evidence, at}`。`by` 与 `evidence` 同样**必须是非空字符串**（与处置签字同口径，数组 / 数字不算取证）。Critical 保持先阻断，verification 仅用于取证核验。
  - **轮次上限与升级复议**：v2 报告若 `round >= 4`，必须显式登记 `escalation: {to, reason, approved_by}`（`approved_by` 同属签字类字段 ⇒ 非空字符串，数字不算拍板） 升级到人工或架构复议（转换器参数 `--escalate-to` / `--escalate-reason` / `--escalate-approved-by`，三项齐备才记录 escalation；`atlas review` / `atlas workflow verify` 同名透传），否则转换器与校验器拒绝放行，杜绝无休止的 Agent 自审死循环。
  - **首轮后差量审查（`delta_only: true`）**：`round >= 2` 时支持仅针对改动 diff 进行差量复审，记录 `base_sha`、`head_sha` 与 `reviewed_files[]`。

- **`status` 与分级的映射（写死，D129 统一策略内核）**：存在任一**阻断性 Critical**（`level == "Critical"` 且 `pre_existing != true` 且 `disposition` 未关闭）⇒ `status = "FAIL"`；否则若存在任一 Critical（含存量）或 `Major` 或 `warn_floor` 为真 ⇒ `"WARN"`；否则 `"PASS"`。
- **`ok = status != "FAIL"`**；**退出码 1 ⟺ `status == "FAIL"`**——与 `validators/*.py`、`scripts/*.py` 完全同源，门禁因此**不需在门口信任模型结论**（读文件即可判）。
- **`checks[]` 带用例级 / 页级内容哈希**（实例可选，见 §6 第 5 条）时，键名固定 `target_hash`。

## 4. 门禁语义（两层载体，均**不在门口信任模型结论**）

| 层 | 载体 | 触发条件 |
|---|---|---|
| **严重性** | 审查器自身退出码（`review.json` 的 `status`） | 有 `Critical` ⇒ 非零退出 |
| **存在性** | 下游**写盘动作**的前置检查 | 报告缺失 ⇒ 下游动作**拒绝执行**；dry-run 只报状态、不改退出码 |

- **既不阻断人工评审，也不阻断用户确认门**：审查意见是给设计者 / 用户的**输入**，不是它的替代。
- **报告定位（写死）**：取报告目录下**目录名日期前缀最大**的那一份 `review.json`（落点形态固定为 `<YYYY-MM-DD>-<范围>` ⇒ 可机器排序；范围后缀不参与排序）。不引入指针文件，避免第二处状态。**留痕目录不是报告**：`<日期>-acceptance-<域>`（`rings/e2e` §5.4 验收走查）、`<日期>-first-run`（首跑分类）、`<日期>-verify`（执行器留档）与审查报告共用 `reviews/` 父目录，定位时**跳过不含 `review.json` 的保留名目录**；保留名内出现 `review.json` ⇒ 按报告校验（响亮，不静默跳过，防改名绕过审查）；非保留名目录缺 `review.json` ⇒ 缺报告 = 未审，**不得回退**到更旧报告。
- **输入指纹（2026-10-30，issue #48）**：报告目录的 `inputs/MANIFEST.json` 记录审查时的输入文件与 `sha256`；E2E 环生成门按本次待生成分片逐一核对，输入在审查后变化 ⇒ 报告记 `stale`（不得放行；`origin: adopt` / `e2e.review.mode: auto-baseline` 显式通道除外）。指纹只证明「审查输入=当前分片」，**不证明每个用例都被审过**；逐用例覆盖由报告 `scope` / `expected` 与实例维度承担。`basis: auto-baseline` 的报告不是真审，只在该显式通道放行（WARN）。
- **复审落点（写死，2026-09-27 补）**：同一报告目录内的**单元产物**落 `findings/<unit>.r<round>.json`（`round == 1` 时允许写作 `findings/<unit>.json`）。**同一 `(unit, round)` 已存在即不得覆盖，`round` 必须递增** —— 「第几轮」必须体现在**文件名**里，否则新一审会**静默覆盖上一审的原始结论**（而该目录通常尚未入库，无版本控制可回滚）。报告级结论取「该 unit 存在的**最大** `round`」；未改动单元（§6 第 5 条内容哈希未变）**不重审、不新增文件**。
- **报告不存在** = **未审**，不是「通过」；**v0.1.0-beta.14 自愈与免阻断**：在 `origin: adopt` 存量接管形态或 `e2e.review.mode: auto-baseline` 模式下，生成器在全部合法性校验通过后自动自愈生成最小基线审查报告（`*-adopt-baseline` 或 `*-auto-baseline`），免除 exit 2 阻断写盘。
- **真实执行标记（`executed: boolean`，issue #30 补）**：`review.json` 包含 `executed`（缺省值 `true` 兼容存量报告）：真实执行了审查且完成对账为 `true`；机器自愈基线报告为 `false`（状态下限为 `WARN`，防伪装全绿真审）。在子代理缺乏直接读文件工具的受限宿主下，允许在 prompt 中直接内联待审内容（须附其 sha256 供对账，fresh context 硬性要求不变）。

## 5. 执行器（框架与模型无关）

- 契约**只写「独立审查」这道动作 + 维度 + 输出格式 + 回退环 + 门禁语义**；**执行器归 `product/stack-profile.yaml`**（各实例在自己的段下声明，`null` = 会话环境默认子代理机制）。契约**不写任何具体工具名、模型名**（`global-rules.md` §1）。
- **两条硬要求**（与具体执行器无关）：
  1. 审查者必须 **fresh context** —— 不得继承生成时的上下文。子代理的价值在于**独立视角**，不在于「多一个模型」；自己批改作业会把生成期的自我辩护带进审查。
  2. 审查者**档位不得低于生成者**（允许更高）。
- **fan-out 形态与并发数**：契约只写**形态**（扇出单位 + 超阈值再切 + 全局审查者）与**阈值**（阈值是审查**语义**的一部分，故进契约）；**并发实现细节归执行器**。
- **上下文最小化**：审查者的输入按 §9 的**指针清单**取，只拿该扇出单元所需的文件，不喂整仓。

## 6. 效率与成本约束（九条，`3507 P17` + `3509 §100`）

| # | 机制 | 做法 | 代价 / 风险 |
|---|---|---|---|
| 1 | **增量审查**（最大节约） | 审查范围 = **本轮变更**的对象；未变更者按**内容哈希**跳过并复用上轮结论；**首次基线审查必须全量** | 抓不到「跨轮漂移」⇒ 由**全局审查者跑全量元数据**补 |
| 2 | **分轮按对象级条件化** | 第一轮（致命维度）全跑；第二轮（质量维度）**只跑第一轮判为「有效」的对象** | 无（这些对象改完复审时自然走第二轮）。注意是**对象级**，不是片级——片级表述会误伤整片 |
| 3 | **档位分级** | 第一轮（致命维度）用**强档**；第二轮与全局审查者用**中档** | 要求执行器支持**多档**而非单值 |
| 4 | **上下文最小化** | 扇出单元审查者只拿三样：该单元文件 + 该单元的元素清单（**非整页源码**）+ 该单元相关的上位依据（**非整份上位文档**） | 依赖「按页抽依据」的能力 |
| 5 | **一致性复用** | 对象未改动（哈希未变）⇒ 复用上轮结论，不重审 | 要求 `review.json` 带对象级哈希（§3） |
| 6 | **熔断** | 每轮审查设预算上限（轮次 / 时长 / 花费）；超限即停并报「已审 N/M」 | **第 6 条不能省**：无熔断的自动重试是有真实代价记录的下场（`3505` 引用的 E2E 工具调研 A12：数百次重试 / 有花费 / 零产出） |
| 7 | **fan-out 并发上限 = 4**（2026-09-28 补，`3509 §100` 定形） | 上限入契约（**机制仍归执行器**）；实测：一次性并发 13 ⇒ provider 返回 **429×8**；并发 ≤4 时全部跑完 | 上限不是「省一点」，而是**结果集完整性**：429 会让部分单元静默未审（见第 8 条） |
| 8 | **429 退避重试 + 「应审 N / 实审 M」对账**（2026-09-28 补） | 遇 429 必须**退避重试**（不得当成「审完了」）；报告**必须**写「**应审 N / 实审 M**」，**M < N 即 WARN** | 实测事故（`3509 §B100`）：第一次按契约宽度跑就撞限流 ⇒ 结果集不完整，而门只看「报告存在 + 无 Critical」⇒ **静默少审**（与 `§B92`/`§B95`/`§B96` 同族） |
| 9 | **审查者产物必须可解析**（2026-09-28 补） | 每个 fan-out 单元的产物必须过 `json.loads`；解析失败 ⇒ **重发**，不得静默当「已审」 | 实测：1 个单元因 `fix` 字段内层引号未转义 ⇒ 聚合器静默判「未审」（已完成的审查被丢掉） |

- 六条是**独立审查这一机制的公共约束**，四类实例共用 ⇒ 正文只此一份。
- **另一类节约（与第 1 条并列）**：审查者反复报**同一形态项**时，应把它**升格为确定性机器门**，然后停掉这份 LLM 工作（实例见 `3507 P14` 的落地过程）。

## 7. 校准：收敛的控制环，不是固定比例（`3507 P20`）

「低风险 + 一致 ⇒ 自动通过」这一侧的**证据力**必须用人类判定去校准，否则永远不知道审查者是不是橡皮图章（对齐机器规则「**护栏只通过不算数**」）。

| 项 | 取值 |
|---|---|
| 学习期 | 前 **3 轮**决策 **100% 人工复核**（起点值，实跑后按证据调） |
| 学习期后 | 一致侧**抽样 20%** 人工复核（起点值）；降抽样前提 = 未触发行 ② 的验证轮，或已触发且该轮漏报 = 0（`3507 BM`） |
| 三条指标 | ① **一致率**（审查者独立结论与推荐一致的比例）；② **漏报率**（抽样人工复核发现审查者漏掉的问题 ÷ 抽样数）；③ **分歧率**（进入人工的比例） |
| 回退到全人工（三条触发） | ① **漏报率 > 阈值**；② **分歧率连续 3 轮为 0** = 监控信号，**不单独回退**（`3507 BM` 消歧，原 `§B117`）：触发**加强抽样验证轮**复核漏报率——该轮漏报 > 0 ⇒ 橡皮图章坐实、回退全人工；漏报 = 0 ⇒ 判真收敛、按「学习期后」行降抽样；③ 决策升格为 `global-rules.md §7` 高风险（该情形本就全人工） |
| 恢复 | 回退后**恢复抽样需用户显式确认**，不自动恢复（避免「漏报 → 回退 → 恢复 → 再漏报」的振荡） |
| 留痕 | `<项目根>/product/reviews/calibration.jsonl`（**append-only**，跨实例共用的单一账本）+ 三条指标 |

> **已裁决（2026-10-09，`3507 BM`，原 `3509 §B117`）**：「分歧率连续 3 轮为 0」曾有相反两解（橡皮图章 ⇒ 回退全人工 vs 收敛 ⇒ 降 20% 抽样）。定案 = **联判消歧**：0 分歧为**监控信号**，连续 3 轮即触发**加强抽样验证轮**（提高抽样比例复核一轮漏报率）——该轮漏报 > 0 ⇒ 橡皮图章坐实、回退全人工；漏报 = 0 ⇒ 判真收敛、按上表「学习期后」行降抽样。判据锚 = 本节关键判据（**漏报率说明能力；一致 / 分歧率只说明同源，只作监控**）。

- **关键判据（不要搞反）**：**漏报率**才说明审查者有没有能力；**一致率高只说明两个模型同源**。故一致率是**监控用**，漏报率是**门禁用**。
- **漏报率阈值**：学习期内**任何一次抽样漏报即回退**（保守默认）；学习期满后的阈值在**首次回退时依证据**定，未定前仍按「漏报率 > 0 即回退」。**不预填未取证的数字**。
- **适用范围**：校准环只对**低风险侧**生效。决策本身属 `global-rules.md §7` 高风险时**一律人工**，正常走完即结束，**不记 `calibration.jsonl`**（否则一致 / 分歧率恒 0，会假日触发第 ② 条的加强抽样验证轮——白付一轮复核成本）。

## 8. 实例 ④：设计决策（`3507 P18 / P21 / P22`）

> **为何语义条款就地**：实例 ①② 各自有环契约承载维度；④ 的对象是**设计决策本身**（跨四环与 `apply`，也含 atlas 自身的设计），⑤ 的对象是**实现代码本身**——两者都没有环是它的家。若日后出现归属，本节整体迁出，接线表按 §1 末条处理。

### 8.1 分级线（写死）

| 决策类型 | 处理 |
|---|---|
| **低风险**：可逆、只影响单个项目的 `product/` 产物、不动通用契约 | 审查者独立复核**一致** ⇒ **自动通过** |
| **高风险**：`global-rules.md §7` 四条（覆盖已有产物 / `stack-profile.yaml` / `AGENTS.md` 指针或装配接线 / 通用模板·校验脚本·契约变更） | **一律人工**；审查者只**压缩阅读量**（把结论压成一行「已独立复核，同意 / 不同意，理由 X」），**不替代确认** |

> **关键区分**：审查者可以替人「**读**」，不能替人「**签**」。§7 的四条是**签名级**动作。

### 8.2 与 `global-rules.md §6`「设计歧义先 grill」的关系：串行两道

```
atlas-grill（提炼刺痛代价与致命冲突） → 用户拍板关键抉择
  → 审查者复核「该轮拍板主张」 → 一致：通过 / 不一致：人工
```

| 项 | 定案 |
|---|---|
| 能力分工 | atlas-grill 产**冲突与代价摊牌**（刺透隐式假设 = 探索）；审查者判**主张**（判断一个主张站不站得住 = 验证）。两种能力不可互替 |
| 审查者**不生成问题** | 硬约束（让它生成问题 = 又变成无界探索，与 §6 第 6 条同源） |
| 介入粒度 | **按 frontier 轮次**（一轮问答收口后审一次）。按单题 = N 次调用且树上反复返工；按整棵树 = 拓扑一改就得全部重审 |
| 与 §6 第 2 条的关系 | §6 第 2 条是**同一批对象、两类判断**；本节是**不同批次的对象**。两者不冲突，可叠加 |

### 8.3 替代方案

审查者**可以**给替代方案，但（a）**不得自行采纳**——不一致**一律人工**，替代方案只是人工决策的**输入**，与「同意 / 不同意」同为意见、不构成行动；（b）**必须带代价说明**（新增调用 / 新增人工 / 新增产物）；**无代价说明的替代方案不计入报告**。理由：否则会给出「看起来更优但更贵」的方案。

### 8.4 留痕落点

- **项目级设计决策** ⇒ `<项目根>/<资产根>/reviews/<日期>-design-review-<主题>/`（默认 `product/reviews/...`；§3 双份）。
- **长效架构决策落盘（2026-10-13 登记）**：若设计决策具有跨需求、长效的技术架构约束力（如协议通信模式、核心依赖锁定、存储后端、系统高压线），在审查收口获用户确认后，**由 Agent 自动读取 `templates/adr/template.md` 递增编号并落盘生成 `<资产根>/adr/NNNN-<slug>.md`**（默认 `product/adr/NNNN-<slug>.md`；ADR 根按 `atlas.config.yaml` 的 `layout.adr` 解析），生效为长效工程契约。人类只负责审批确认，不手动编写模板文件。
- **atlas 自身的设计**（项目根 = 工作区，无 `product/`）⇒ Atlas 源仓 `proposals/` 的评审记录（`REVIEW-*.md`）；**不记 `calibration.jsonl`**（见 §7 适用范围）。

## 9. 审查输入清单（指针化，不复制）

- 审查输入用 `scripts/make_review_inputs.py` 产**内容指纹清单**（`MANIFEST.json`：`{path, sha256, bytes, lines, 取样时刻}`），落 `<报告目录>/inputs/`。
- **不产副本**：审查者按清单读**当前**文件；要冻结某次审查的基线用 `sha256`，不拷文件（拷贝会与现状脱节 —— 实测踩到快照 24 条 vs 当前 35 条）。
- 这也是 §6 第 4 条的落点：清单即「该拿哪些文件」的显式声明。
- **系统性修复的路径交叉检查（触发 (b)，2026-10-26，`RFC-20261026-03` Phase 1 / `DESIGN.md` D156）**：被审 RFC 改动门 / 校验器 / 契约判据时，审查者**必须**用 `git diff --name-only` + `scripts/closeout_derive.py` 输出手工对照 DR4 段级锚路径族（`bugs.md` 同根归纳段），记录「锚 → 路径族」映射与误报；**必须自行重跑这两条命令并粘贴原始输出（命令 + 输出），不得只引作者 §4.5 或只写「无命中」结论；不得以「§1 没写族锚」为由跳过**。命中即要求该 RFC §4.5 走留出验证三态（`闭族` / `未闭族` / `单案修复（无留出集）`）；留出独立性按三条判据当场重放（判据输出翻转 / 变异增量杀伤 / 结构不可达），不由作者自证。流程门正文 = `shared/gates.md` §2.5。

## 10. 实例 ⑤：实现代码（2026-09-29 补）

> **对象**：一条需求在实现阶段产生的 diff（执行层 Execute 之后、收口之前）。**为何语义条款就地**：与 ④ 同理——对象跨四环与 `apply`，没有哪个环是它的家。`apply/reference.md` §6 原口径「实现阶段 atlas 不设门」由本实例修订为「**收口侧设门，实现期设纪律但不做业务代码规范审查**」。
>
> **动机**：执行层 2.2 的 check 子代理只对本任务需求卡负责（视野不含域内 AC 全集）、且边审边改（修复者，非独立审查者）⇒「实现代码 ⇔ 应然资产」平面此前无承载者；E2E 真跑未发生时，本实例是该平面**唯一不依赖真栈**的语义检查。

### 10.1 执行器与输出

- 执行器 = `product/stack-profile.yaml` 的 `impl_review.executor` 声明（issue #68）：
  - **`cli`** = **CLI 式独立审查进程**（读 git diff 出结构化 findings）：fresh context 由**进程边界**保证；**无落盘修复能力** ⇒ 骨架第 1 条「只审不改」天然成立。**回执按轮新鲜**：每轮执行都要求 CLI 产出本轮新 `cli.json`——进程 exit 0 且新回执落盘才采纳；启动失败 / 异常退出 / 未产出回执 ⇒ `review_executor_error`（不扣次），上轮回执不作本轮结论。
  - **`session`** = 当前会话派 **fresh-context 子代理**：`atlas review` 产 `review-request.md` 派工包（指针清单 + 产物骨架）并以「待审」退出；子代理只读派工包里的指针、**只写 `cli.json`**，不改业务代码 / 暂存区 ⇒ 骨架第 1 条同样成立；fresh context 由「不继承生成上下文」保证。
  - **派工绑定（`session` 专属，issue #105 / #166 / #170）**：派工时把 (需求 ID, round, 候选内容) 登记到 `<报告目录>/review-dispatch.json`——候选 = `--staged` 的暂存区改动（逐路径 mode 与 blob，与 `--staged 应审口径` 共用 `declared_review_extras` 精确豁免集；`workflow_verify.check_candidate` 维持全暂存口径）或 `--from..--to` 解析后的提交对加范围内各文件的工作树内容摘要（提交解析不了 ⇒ 不派工）；`--staged` 模式另记应审快照 `required_files` 与 `required_kind`（`staged_all` / `incremental_must`，兼容旧登记缺字段）。复跑时三者**全对齐才消费 `cli.json`**；任一不符或没有派工登记 ⇒ 不消费：旧产物归档 `<报告目录>/cli.stale/`，按当前候选重新派工，仍以「待审」退出。同一候选同一轮可断点续跑；本轮已转换过（`findings/<unit>.r<round>.json` 已存在）⇒ 须递增 round。审查产物目录（报告目录 / E2E 验收留档）内的暂存变化不计入候选。
  - **增量复审覆盖（`session` 专属，round ≥ 2，issue #112 / #166）**：派工包另带「增量复审覆盖」节——上轮 findings 涉及文件（复审焦点；探索预算禁读历史轮产物，由派工单点名，子代理不自行翻 findings）、**本轮必审**（暂存面较上轮新增或已变化，须全部列入 `coverage.selected[]`）、**自动继承**（前轮已审且当前内容未变化，转换时自动并入本轮 v4 内容封口，无需重审，不占本轮实审）。`--staged` 消费 `cli.json` 前校验 `required_files ⊆ completed[]`，缺失即退回（exit 2、`review_artifact_incomplete`，不写 `review.json`、不耗 round）；旧派工登记缺快照时仍由 finish / verify 的全暂存区封口 `scope_stale` fail-closed 点名。
  - **--staged 应审口径**（2026-12-30，issue #157 / #165 / #166）：`--staged` 审查的应审集 = 暂存面的全部候选文件（非豁免口径：剔除审查产物目录、`.atlas/tasks/` 卡面与回推登记豁免产物（`declared_review_extras`），含其他卡 `paths` 内的暂存文件）：round 1 将候选全部列入 `manifest.coverage.selected[]` 与 `completed[]`；round ≥ 2 按派工「本轮必审」清单列入 `selected[]` 与 `completed[]`，自动继承条目交由审查编排并入封口、不重复写入本轮 `selected[]`/`completed[]`。任务卡 `paths` 外的暂存文件提示只用于审查焦点三问与 `checks[]` 核对归属/越界，不是免审清单；`session` 执行器在消费 `cli.json` 前校验派工登记的 `required_files ⊆ completed[]`，缺失即退回（exit 2），旧派工缺快照时仍由 verify/finish 的 `scope_stale` fail-closed 兜底。派工单（session）按上述分轮口径给出候选/清单指引，自动背景（cli）附本口径原文并在「范围边界」节列出 `paths` 外暂存候选（CLI 实审面仍以其 `--staged` diff 全集为准）。
  - **约定对照（件 2，`RFC-20261227-01`，2026-12-27）**：派工单（session）与自动生成的 background（cli）按范围文件路径列出命中的 `.atlas/spec/conventions/*.md` **指针**（至多 3 份；排除派生件 `testid.md`；排序沿用 `select_specs` 的具体度键；候选拿不到写「候选不可得」，无命中写「未命中」；显式 `--background` 原样收编、不注入本仓约定节）。审查义务两条（运行时由 `atlas_review._load_convention_rules_text` 自本节抽取）：
    1. 实现代码偏离某条约定 ⇒ 可写 finding（`category: maintainability`，证据链指到 `conventions/<topic>.md:<行>`）；**约定只是证据源、不是判级器**——级别仍按 §10.4 三问与既有 Critical / Major / Minor 口径定，仅因偏离约定、无实质影响的应定为 Minor（定为 Minor 时不阻断收口）。
    2. 本次改动让某条约定过时 ⇒ 在 `cli.json.warnings` 追加 `{"file": "<约定文件>", "type": "convention_stale", "message": "<一句话>"}`（转换器只收 dict）；**不改约定文件**（改已有约定走 `.atlas/shared/layout.md` §4.1 的确认门）。
  - **未声明 executor**：`cli` + `llm` 齐备才走 CLI，否则回落 `session`（不再用 `SKIP` 空洞把「未配置」伪装成已走完）。
  具体工具与模型归 `product/stack-profile.yaml` 的 `impl_review` 声明（CLI 执行器与审查模型解耦，null = 使用默认值；契约不写死特定模型）。
- 业务上下文（「这次该干什么」）由**调用方组装后注入**（CLI 的 background 类参数）：内容 = 需求卡摘要 + 受影响域的 AC + 相关用例断言——这是 §6 第 4 条上下文最小化的落点，**不喂整仓**。
- 输出经 `scripts/cli_review_convert.py` 转**本契约 §3 的 `review.json`**（CLI 原始 JSON 作为输入侧证据留报告目录）：CLI 的 JSON 是给通用 CI 用的形态，门禁读它 = 在门口信任模型结论。严重度四档→三档**写死**（critical→`Critical`；high / medium→`Major`；low→`Minor`；**未知档位 ⇒ 转换器显式失败**，不猜）；category 闭集（bug / security / performance / maintainability / test / style / documentation）外的归 `other`（骨架 §2.7，不计门禁）。comments[] **宜带 `existing_code`**（finding 指向代码的逐字摘录，1-5 行）。

### 10.2 应审 N / 实审 M（硬；§6 第 8 条在此实例的落地）

- N = **CLI `--preview` 的 Will review 数**（`.md` 等不支持扩展名会被 CLI 排除——契约与文档面本就不属实例 ⑤ 的对象，**不得**用 git diff 全量计数，会假 `WARN`）；`session` 执行器无 preview ⇒ 必须提供 `cli.json` 的 `manifest.coverage.selected[]`（缺失时须显式 `--expected-files`，否则**拒绝产出**）；`--staged` 下若派工登记含 `required_files` 快照，消费前先校 `required_files ⊆ completed[]`（缺失即 exit 2 `review_artifact_incomplete`，不写 `review.json`、不耗 round），且 N 取 `max(len(selected), len(required_files))`（旧登记缺快照时退回 `len(selected)`）。M = **CLI `manifest.coverage.completed[]` 的去重文件数**（coverage 存在时；无 coverage 才回退 `summary.files_reviewed`）。`reused`/`waived`/`failed` 均**不计入 M**——OCR v1.13.3 自身口径为 `selected = completed + reused + failed + waived` 四态互斥分区，`reused` = resume 会话沿用上一轮的审查结果、`waived` = 带非空理由的显式豁免（CLI 自己强制 `waived item requires a non-empty reason`），两者本轮**都没有再审**。**M < N、预算击穿、`cli_status=partial|failed` 或 `failed_files` 非空 ⇒ `WARN` 起步**；coverage 缺 `completed[]` / CLI 不报实审数 ⇒ 转换器**拒绝产出**（缺权威输入不得给「通过」，骨架 §2.6）。
- **delta v3**：`head_sha` 必备；`reviewed_files` = coverage completed 或 `--reviewed-files`；`selected_files` 记录 coverage；数量/成员/selected 对账只 WARN。v2 delta 缺 `head_sha` 只 WARN（兼容）。
- 动机：实测取证——CLI 会对超大 diff **静默跳过文件**，属「静默少审」族（`3509 §B100`）。对账不是附加项，是**接入前提**。

### 10.3 门禁与回流

- 有 `Critical` ⇒ **域不收口**（完成门侧，与「E2E 全 green」并列）。已接入（2026-09-29）：完成门与 `closeout.md` 步骤 10 已挂；**无可执行 CLI**（`impl_review` 未配置 / `llm` 为 null / 显式 `executor: session`）⇒ **会话执行器**：`atlas review` 产 `review-request.md` 派工包并以「待审」退出（**不是通过**），当前会话派 fresh-context 子代理产出 `cli.json` 后复跑（复跑先过 §10.1 的派工绑定校验），继续 scope manifest → 转换 → 校验 → 闭环；`finish` 仍只认 `review.json` PASS（issue #68）。
- 修复**回流 执行层 Execute**，改完重跑（round +1）；**不走 CLI 自身的修复通道**（若有）。
- finding 的回退环**默认 `implement`**；triage 判明「AC / 断言本身错」⇒ 改判 `facts` / `e2e` 并登记 backfill 队列（`apply/reference.md` §5.2「发现」入口之一）。
- **报告落点**：`<资产根>/reviews/<日期>-impl-review-<范围>/`（默认 `product/reviews/`，自定义资产根见 `shared/layout.md` §1.1；与 ④ 的 §8.4 同惯例；CLI 原始 JSON 留档为输入侧证据，过期的会话派工产物在 `cli.stale/`）。**收口前不提交实现**：`workflow finish` 的封口核对暂存面（HEAD..INDEX）与任务 `paths` 工作树摘要；受审实现已提交 ⇒ `scope_stale`（全部提交：暂存区为空、诊断指明已提交到 HEAD；部分提交：诊断列出已不在暂存面的文件），审查后工作树内容又变 ⇒ `review_worktree_stale`。支持的操作顺序 = `verify → finish → commit`；已提交后恢复暂存（如 `git reset --soft HEAD~1`）再 finish；index 报告的审后已提交删除按 `base_sha256` 复算属唯一例外（§3）。

### 10.4 审查焦点三问（2026-10-09 补，`3507 BP`，ATLAS-UPSTREAM #190）

细节归机器门（lint / 类型 / 测试在目标项目侧），实例 ⑤ 的审查者只聚焦**架构判断**——判断类维度机器判不了（与 apply 三问门「门是语义判断」同源口径）。三问正文以本节为唯一真相源，运行期由 `atlas review` 动态抽取内联进 `background.md` 与 `review-request.md`（不另造静态副本；`closeout.md` 步骤 10 引用本节）：

- **机器越界信号与极简三问锚（2026-12-25，`RFC-20261225-01` / issue #121）**：`atlas review` 复用 `_support/workflow_progress.py::_classify_staged` 在派工单与背景置顶列出超出任务卡 `paths` 的文件清单（多卡暂存时只作高信号提示，不做盲目自动 FAIL），并解析真实 `requirement_root` 并排注入原始口径（`items.md`/`work/` 或节点报告）与确认稿（`requirement.md`）。`session` 执行器审查须在 `cli.json` 输出极简 3 键 `focus_questions`（`impact_radius` / `responsibility` / `special_cases_legacy` ∈ `{"none", "finding"}`）：缺字段或形态非法 exit 2 拒产，任一题标 `finding` 时 `checks[]` 须有条目（不得静默放行）；发现越界或确认稿夹带私货直接写入 `checks[]`（至少 `Major`），不设可自填豁免字段（确需受控保留走既有带签字 `disposition`/`resolves`）。`validate_review_report.py` 独立于 `schema_version` 校验该字段（历史 v4 与外部 CLI 未带该字段时零追溯红）。**确认来源同一口径（2026-12-26，issue #122 轻版）**：确认稿带 `## 确认来源与实现方假设` 节时，背景内联原文摘录（`确认来源与实现方假设` 与原始口径并排）；「实现方补充假设」为「待确认」却已进入实现且无需求方确认证据 ⇒ 同属「确认稿夹带私货」，写入 `checks[]`（至少 `Major`）；状态约束见 `rings/facts/reference.md` §12（`状态：已确认` 只以需求方确认为前提）。

> **`atlas workflow verify` 不跑项目测试（2026-12-20，`RFC-20261220-02`）**：`verify` 的职责是「审暂存区 diff」，**不是**「跑测试」。项目测试命令由 `.adapter-out/tests/<app>.json`（`adapters/tests.py` 产物）声明，verify 只在结论面**提示**这些命令、不替用户执行——执行面的连带（e2e 需浏览器与起服务、快照/覆盖率写盘会打红 finish 的新鲜度门、子进程孤儿、采纳仓 `.gitignore` 不受 Atlas 控制）经两轮对抗评审均判爆炸半径超收益。要跑测试：按提示行传 `--check-cmd "<命令>"`，或交给项目自己的 CI。本边界与 §10.4 首句「测试在目标项目侧」同源，不是新裁决。传入 `--check-cmd` 即进入**显式检查**，结果按候选内容与 Git 文件模式绑定，落 `.atlas/tasks/<unit>/verify-check.json`（只存命令摘要，不存命令原文）：命令失败或中断 ⇒ `verify` 以 `verify_command_failed` 暂停（exit 1；独立审查照跑，`review.json` 可为 PASS 但不构成整体通过），`finish` 对同一候选拒绝收口；重跑须用**同一条检查命令**重新执行并通过——换一条命令通过不清除失败记录（M405），省略 `--check-cmd` 也不清除；旧记录无原命令时按摘要标识核对原调用记录，确有错误可按 `--rebind-check <摘要前12位> <typo|tool-change|lost>` 显式重绑并再执行；审后未暂存修改使候选变化后按新候选重判。`atlas review --from..--to` 范围审查带 `--check-cmd` 同此判据，失败记录与其产出的报告绑定。

1. **影响辐射面**：本次 diff 是否改变了本需求范围之外的模块所依赖的行为（接口契约、共享数据、公共语义）？
2. **职责归属**：复杂逻辑是否堆积在不该承载它的层？本应在公共定义 / 数据源头一次解决的，是否被复制散落到了多个消费点？判例形态（2026-10-10 补，`3507 BQ`）：**单调用者的抽象层、无人设置的配置项**——为尚未到来的需求预留的层与旋钮，同样是堆积。（**展示层的防御性兜底不在此列**——保可用性的韧性设计不是堆积；用户 2026-10-09 纠正）
3. **特例与退役模式**：是否存在只为通过验收用例而写的特例路径？是否把已标记退役（legacy）的旧实现模式复制进了新代码？

- **`Critical` 判级硬口径（2026-10-10 补，`3507 BQ`）**：`Critical` 的 finding 必须在 `detail` 内附**证据链**——diff 中的具体位置 + 从权威输入到缺陷结论的推理路径；给不出证据链的至多判 `Major`（无证据不配阻断收口门，与骨架 §2.6「缺权威输入不得给通过」同源）。
- **`Major` 可达性义务（2026-11-04 补，`RFC-20261104-01` S4）**：`Major` 的 finding 必须在 `detail` 内写**触发条件**（什么输入 / 状态 / 调用路径能让它发生）与**已检查的上游守卫**（哪一层本该拦住、你确认它没有拦）；**给不出可触发路径的候选直接丢弃**，在报告末尾一行记「候选 + 不可达原因」，**不降级为 `Minor`**（降级会把「证据不足」伪装成「影响小」）。设计 / 性能类 `Major` 允许用 `probe`（命令 + 预期差异）；`probe` **必须可复跑**、同一输入重复给出同一差异，不接受「我觉得」「建议关注」。`Critical` 的证据链口径不变（上一条）。
- **判据类改动的两项必填（2026-11-21 补，复盘 R3/P3）**：被审 diff 含**判据 / 门 / 校验器**类改动（`validators/`、判据函数、门册登记）时，报告必须附两个字段，缺一 ⇒ **不得给 `PASS`**（至多 `WARN` 收口并登记缺口）：
  1. **`真实样本@commit`**：判据在**真实仓数据**上跑过的样本路径 + commit（形如 `tests/test_x.py@<hash>` 或既有归档样本路径）。样本必须来自真实仓 / 既有归档，**不得由实现者现造**——实现者只能按见过的数据写判据（A2 三改 / A3 四轮返工的采样偏差根源），且复核者必须能按 hash 复跑；「实现者自己挑一个正好能过的样本」立刻退化为形式，所以 reviewer 要独立复跑一次。
  2. **`应判不中的反例`**：对该判据构造一个**必须放过（不报）**的输入并给出预期结果。只给「应判红」的样本区分不了「判据对」与「判据永远红」（实证：`afacccb` 的补丁第一次赋值是空操作，打不中也不红）；反例是「判据有区分度」的最小证明。
  机器下限 = 门册 ⑧ 的「用坏数据试门」双向登记（登记 ⊖ 实现、声明 ⊖ 登记两个方向都红）；本条管的是**评审报告面**的取证义务，机器不替代。
- **边界（同轮定案）**：实现期的代码规范（「在正确的层解决」类准则）**不进本契约**——atlas 不介入业务代码规范的判定（§10 引言既定边界），代码规范由目标项目自己的 lint / typecheck / test 机器门承担；本节只是**收口侧的审查焦点**。测试反模式在 B 档只作**证据观察、不判分**。
- 措辞纪律：不写任何框架名与语言特性（`global-rules.md` §1）。

- **探索预算纪律（2026-11-21 补，方向性）**：fresh-context 审查派工带探索预算（只读指针与实审集、工具调用上界 N+8+k（k = 本单列入的本仓约定份数，至多 3）、round≥2 收窄到 findings 涉及面、异常扩面须在 warnings 登记）。实证为方向性：预算约束下同型轮次方差 0.01%、无约束同型任务 187k-683k 摆动（自进化 campaign 台账 R1-R5）；约束过紧致漏报的实证目前为零。
### 10.5 按域审查指引（REVIEW 模板，2026-10-21 补，`DESIGN.md` D131）

判断类焦点归 §10.4 三问，但**每个域「失败长什么样」只有该域的作者知道**。为让审查者在读 diff 前对齐焦点，提供轻量指引：

- **模板**：`.atlas/templates/reviews/README.md`（≤10 行：本域失败形态 / 重点检查 / 跳过路径 / 证据要求 `file:line` + `Major` 触发条件与上游守卫（不可达即丢弃、不降级；设计/性能类给可复跑 `probe`）/ 总结以数字开头、无事可修直说）；
- **落点（可选）**：`product/reviews/REVIEW-<域>.md`，随 §10.1 的 background **按指针注入**（给路径，不复制正文）；**注入规则（2026-12-27，`RFC-20261227-01` 落刀同批接线）**：资产根 `reviews/` 下全部 `REVIEW-*.md` 按文件名排序列出（`<域>` 只作命名约定，不做路径匹配；只进自动生成的 background，显式 `--background` 原样收编不注入）；无文件显式写「无（缺文件 = 合法降级）」；
- **不造第二真相源**：只写「这个域什么算坏」，**不得**复述 AC、状态词表或门清单——那些各有唯一真相源（`single-source.md` §1）；与 AC / 契约冲突时**以契约为准**，冲突本身按 finding 报出；
- **缺文件 = 合法降级**：没有该域指引 ⇒ 按 §10.4 三问审即可，不因此报红（新增内容面不设永久红门，同 `DESIGN.md` D130 口径）。

## 11. 跨轮闭环台账（resolves，2026-10-31，`RFC-20261031-02`）

- **触发**：报告目录有 ≥2 轮 `findings/<unit>.r*.json`；`python3 .atlas/scripts/review_closure.py --dir <报告目录>`。
- **规则**：上一轮未关闭的 `Critical|Major`（`pre_existing` 除外）必须在最新轮同指纹重报（`carried`）或在最新 `review.json.resolves` 声明关闭；否则 `unaccounted` WARN。
- **级别从严**：是否算关闭按**该问题所有出现里最严的一档**判（`worst_level`：义务最严档 ⇄ 本条级别取严者）——`Critical` 在新一轮被降级成 `Major` 再挂 `intentional`/`ignored`（无签字取证）**不算关闭**，仍按 `carried` 跟踪；**反向同理**：`Major` 在中间轮升级为 `Critical` 后也不能靠无签字的 `intentional`/`ignored` 关掉（含把升级那一轮标成 `pre_existing` 想绕过加宽的写法——加宽读**全部出现**，不只读仍算义务的那些）。且「Critical 变低级」单独记 WARN（`level_downgraded`），防逐轮洗级别。
- **孤儿文件**：`findings/` 里出现不属于本 `unit` 的单元文件 ⇒ WARN（跨轮改 `--unit` 名、或一个目录塞多个 unit，都会让闭环义务凭空清零）。
- **`resolves`**：`[{fingerprint, status, by?, evidence?, round?}]`；`status ∈ {fixed,false_positive,intentional,ignored}`；`fixed`/`false_positive` 必须带 `by`+`evidence`，且两者**必须是非空字符串**（`by: 123` / `evidence: ["x"]` 经 `str()` 也「非空」，但那就不是可追责的签名）；**一条写歪只作废它自己**（不同 fingerprint），同轮其余合法声明照常承重（整批没收会把「响亮但不阻断」变成假失忆）；**同一 fingerprint 出现多条（含坏条目）⇒ 该指纹整组不作关闭证据**（冲突声明不能按书写顺序挑一条承重）；`round` 只作人读标注（判定按文件所在轮，与义务轮不一致时出声）；`fingerprint` 必须已规范化（带首尾空白 = 形状错）；Critical 只接受 fixed/false_positive；Major 可 intentional/ignored；unknown fingerprint ⇒ WARN；**最新轮**重复/坏形状 ⇒ exit 2（中间轮见下条）。
- **跨轮持久**（`RFC-20261101-02`）：闭合按**该指纹最后一次证据**判——任一中间轮（`k < r < latest`）正式关闭过即算 `resolved`（`via` 记 `resolves@rN` / `re-reported-closed@rN`），**不要求每轮重贴历史声明**；更晚一轮又以 open 出现 ⇒ 早先关闭作废、回到 `unaccounted`；声明轮次必须晚于最后一次 open 的轮次（历史不能倒着关）。中间轮的判据与最新轮同源（`fixed`/`false_positive` 要 `by`+`evidence`（非空字符串，`RFC-20261101-03`）；Critical 不接受 `intentional`/`ignored`；**坏形状 ⇒ 该条不作关闭证据；同一 fingerprint 多条 ⇒ 该指纹整组不作关闭证据**，均记 `warnings` + 抬 WARN，不再 exit 2 —— `(unit, round)` 文件按契约不得覆盖，钉死历史等于闭环永久跑不动；只有**最新轮**的坏形状/重复指纹才 exit 2）。
- **入口**：转换器 `--resolves <file>`（`[...]` 或 `{by, resolves}`，条目缺 `by` 继承顶层缺省；**顶层缺省本身也必须是非空字符串** —— `{"by": 123}` 会被 `str()` 洗成 `"123"` 并继承进每一条声明，故直接拒绝产出且不留半截产物）；`review_closure.py --emit-skeleton <file>` 把 `unaccounted` 义务打成待填骨架（预填指纹/义务所在轮/定位，`status`/`by`/`evidence` 留空，不含 `level`）。骨架属纯输出，未填直接喂回是形状错，不静默当空声明。**声明只在「本轮落盘」这一刻生效**（`(unit, round)` 不得覆盖 ⇒ 事后补账要么手改 `review.json`，要么随下一轮一起给；台账能算出还欠几条并出骨架，但没有「事后追加声明」的通道，这是刻意的：避免声明与报告脱钩后无人负责）。
- **scan 通道**（整文件补审）：`ocr scan` 的 `status="success"` 是完成态（`CLI_STATUSES` 已含），但 scan **不产 `manifest.coverage`** ⇒ M 只剩 CLI 自评，转换器会落一条 `cli_warnings` 点名「M 可被高估」（只点名，不改状态）。
- **健壮性**：轮次文件名只认纯 ASCII 数字后缀（`U.r².json` 这类会被当孤儿文件响亮出声，不会 `int()` 裸崩，也不会让全角 `U.r２.json` 静默冒充 round 2 充当关闭证据）；`closure.json` 写不出去 ⇒ `exit 2` 带错误，不抛裸 traceback（本器退出码只有 0 与 2）。`carried` 是「仍可见」，不是关闭；不强制同指纹重报（与 §4「同一问题跨轮不得重复贴」不冲突）。`escalation`（round ≥ 4）与跨轮声明条数一并渲染进 README，不只留在 `review.json`。

- **跨轮内容封口（2026-11-03，`RFC-20261103-01`）**：`review_closure.py` 读各轮 `review_scope.files`，若 prior 轮审过的文件当前内容已变且该路径不在最新轮实审集 ⇒ `scope_drift` WARN（非门）；最新轮实审集覆盖当前内容 ⇒ 不告警；`review_scope_drift` 签字齐全且 `previous_sha256/current_sha256` 对上 ⇒ 记 `scope_drift_accepted`，不告警。`--emit-skeleton` 的产物同时带 `scope_drift` 列表（路径/新旧摘要），供人工重审或显式确认，不伪造 `resolves` 指纹。 v2 报告按各轮自身 `trees` 逐树比内容；v1 删除条无 `base_sha256` 锚，跨轮继承必须重审。

- **连续 carried 的前提复核（2026-11-04，`RFC-20261104-01`）**：上一轮未关闭的 `Critical|Major` 在**最新轮的上一轮**（轮差 = 1，按各轮 `findings` 里真实出现过的最大轮号判，**不按跨轮去重后的首现轮**）也仍 open ⇒ 最新轮必须写 `premise`（一句话说清「两轮都成立的那个共同前提」）与 `discriminating_check{command, expected_if_false}`（如果前提是错的，哪条命令会给出什么结果）。缺字段只进 `premise_required` + `warnings`、抬 WARN，**不阻断、不 exit 2、不进 `atlas_check`**——「连续两轮同前提失败」是复核承重件缺失的信号，不是自动否决。同轮同指纹重复只在本轮内去重（等级取最严档，`Major`+`Critical` 仍是 `Critical`）；上一轮已 `resolves` 关闭、最新又 open 属重新开启，不算连续；`{1,3}` 这类缺轮不构成连续。可选字段的形状（非空字符串 / 对象 / 子键齐）由 `validate_review_report` 判（`RFC-20261104-01` §3.2 S2-3）。

## Guidance

动手做任何一处独立审查前，先读本文件（骨架 + §6 成本约束 + §7 校准环），再读该实例自己的契约拿**维度**与**回退环取值**。**不得**把骨架条款复制进环契约（`single-source.md` §1）；**不得**在报告里写被审对象的正文；**不得**让审查者替代 `global-rules.md §7` 的确认门。改本契约时同步环契约的接线与 `DESIGN.md` 决策记录（住 Atlas 源仓）。
