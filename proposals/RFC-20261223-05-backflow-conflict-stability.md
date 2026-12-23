# RFC-20261223-05 · 变更/缺陷回推冲突降噪与稳定锚（issue #118）

- **状态**：定稿 r4（A/B r1 + r2 双评与终复核 Major 均已处置）
- **日期**：2026-12-23 · **owner**：@sunwenzhe
- **依据**：issue #118（流水线自感知上报，`design-conflict`）；`RFC-20261125-03` §3.1/§3.2/§4；`shared/gates.md` 回推行（`:66`）
- **分诊**：路径=慢车道方案｜改动面=慢车道｜依据=issue #118 + `_support/bug_backflow.py:35/:518/:552/:596` + `scripts/atlas_bug.py:103` + `shared/gates.md:66`
- **决议记录**：不适用（非门类：既有回推门判据收窄与指纹口径修正；不新增门、不将 WARN 升 FAIL）
- **基线**：HEAD `ae9f6ed`；工作树另有 RFC-20261223-04 在飞件，不属于本批
- **档位 / 车道**：回推门判据收窄 + 指纹口径修正，**慢车道**（触 `_support/`、`scripts/`、`templates/`、门册）
- **触发**：issue #118 一次变更出现 47 条 open conflicts、冲突 ID 随任务卡漂移、无 frontmatter 的 `requirement.md` 回推后 `validate_backflow` 报「变更记录缺失」
- **双评留痕**：r1 A `proposals/REVIEW-20261223-05-a-backflow-conflict-stability.md`（修后通过）／B `proposals/REVIEW-20261223-05-b-backflow-conflict-stability.md`（修后通过）；r2 A `proposals/REVIEW-20261223-05-a-r2-backflow-conflict-stability.md`（修后通过）／B `proposals/REVIEW-20261223-05-b-r2-backflow-conflict-stability.md`（修后通过）

---

## 1. 现象与取证

### 1.1 现场证据（issue #118 原文）

- 同一次变更产生 **47 条 open conflicts**，示例：`代码新增行为标识符 flex-end`、`#34d399`、`NewSecretValue0000`。
- `可执行 hunk 无语言 adapter 等价证明` 冲突的 `reason` 绑定 `diff` 首个可执行文件；staged 增删 `.atlas/tasks/<unit>/attempts.jsonl` 后，同一任务冲突 ID 从 `32e40c9cca78` 漂到 `81dbd2c1f1fd`。
- `validate_backflow: 回推变更记录缺失（requirement.md 无 frontmatter/version 时 change_ref 未自动入文）`。
- 决策文件要求逐条 `old_sha256` 链、唯一 `old` 文本替换；47 条冲突需要脚本批量造签字文件。
- 限制如实登记：issue 原文只保留 3 个具体 token 样例，未附带完整 47 条清单；本节 47 条回放是同类合成样本，不冒充原文固定表。

### 1.2 代码取证（`ae9f6ed`）

| 位置 | 现有行为 |
|---|---|
| `_support/bug_backflow.py:35` | `IDENTIFIER_RES` 含 `field` / `field_value`，任何 `key: "value"` 都进入标识符面 |
| `_support/bug_backflow.py:40` | `error` 正则 `E[A-Z0-9_]{2,}` / `[A-Z]{2,}_[A-Z0-9_]+` 命中 `MAX_RETRY`、`COLOR_RED`、`ENOENT` 等常量/错误码 |
| `_support/bug_backflow.py:518` | 新增 token 未在文档命中即生成 pending conflict，不区分强锚/弱 token |
| `_support/bug_backflow.py:552` | adapter 冲突 `reason` 拼入 `executable_file`；冲突 ID 由 `path+old+new+reason` 派生 ⇒ 首个可执行文件一变 ID 就变 |
| `_support/bug_backflow.py:305` | `source_snapshot` 只排除 exact artifacts；`.atlas/tasks/**` 与需求落点子树进入 `implementation_files` |
| `_support/bug_backflow.py:596` | `_bump_version_and_change` 在无 frontmatter/version 时直接返回，不写变更记录 |
| `_support/bug_backflow.py:691` | 决策 `old_sha256` 只接受逐条链式状态；`old` 必须非空且唯一 |
| `scripts/atlas_bug.py:116`、`_support/bug_record.py:401`、`templates/bug/record.schema.json` | 决策 `old` 强制非空 |
| `scripts/atlas_bug.py:474-510` | 决策前 `record["source"] = source` 覆盖，且 `decision_paths` 进入 artifacts 会改变源摘要 |

### 1.3 病根归纳

1. **标识符抽取没有强弱分级**：样式值、十六进制色值、CSS 像素、测试字面量、常见英文键名、全大写下划线常量与真正的 `data-testid` / `AC` / `E2E` / 路由 / 错误码同权。
2. **实现指纹混入流程产物**：任务卡/attempt 与需求落点文档被当成实现文件，既污染 diff 分析，又让冲突 ID 随流程写入漂移。
3. **adapter 冲突身份绑在“第一个可执行文件”上**：任意选中的展示细节，不是语义身份。
4. **决策协议把“批量签字”逼成“逐条造链”**：同文档多决策手算中间哈希；无文本冲突（adapter / fallback）被迫找唯一字符串 no-op。
5. **无 frontmatter 文档没有变更记录落点**：`change_ref` 只能手工塞进 `requirement.md` 才能过 `validate_backflow`。
6. **决策路径会改变源指纹**：目标文档加入 `analysis_artifacts` 后被排除；若它已在暂存 diff，重跑时源摘要/冲突 ID 与首次分析不同（自指依赖）。

---

## 2. 决策

### 2.1 标识符分强弱两类（语言中立）

- **强锚（新增/删除都阻断）**：`testid`、`ac`、`e2e`、`api`、`error`。
  - `error` 正则收窄为 `\b(?:E|ERR)_[A-Z0-9_]{2,}\b`：保留 `E_LOGIN` / `ERR_TIMEOUT` 形态。
  - **显式损失登记**：无下划线 `E<WORD>` 形态（`ENOENT`、`ECONNREFUSED`）与 `MAX_RETRY`/`COLOR_RED` 常量不再强锚。接受原因：恢复 `E[A-Z0-9]{2,}` 会连 `EMAIL`/`ENABLE` 等普通英文词一起命中，噪声成本大于收益。47 回放表同时放入 `MAX_RETRY`（旧正则命中）与 `ENOENT`（显式接受损失），钉住新口径。
- **弱 token（只在“删除且权威文档仍引用”时阻断）**：`field`、`field_value`。
- 新增弱 token 未在文档命中 ⇒ **不生成 conflict**，不进入记录。
- 删除弱 token 且文档仍引用 ⇒ 仍生成 conflict（文档变陈旧的主方向）。
- `RFC-20261125-03` §4 第 2 条「改接口字段未改 PRD」按新口径**显式收窄**为「文档已字面描述旧字段/旧值」形态；旧 RFC §3.1 与 §4 同批加收窄指针，`DESIGN.md` §12 追加 D235（契约收窄 + 回推稳定锚）。
- **取舍**：不引入语言 adapter、不引入样式值白名单、不新增 record hints 字段；保持跨项目通用（`shared/global-rules.md` §1 禁框架名）。

### 2.2 实现指纹排除流程产物与需求落点子树；旧记录等价兼容

- `source_snapshot(root, mode, base, artifact_paths, *, exclude_prefixes: tuple[str, ...] = ())`。
  - **RFC-05 拥有 `exclude_prefixes` 语义**：默认 `()`，调用方显式传当前需求节点前缀；`.atlas/tasks/` 作为进程产物前缀由调用方一并传入（不靠隐式内置）。RFC-04 若叠加 `trees`，签名以 RFC-04 实落 + 本批 keyword-only 增量为准，两批互不覆盖对方过滤。
  - 前缀按**路径段边界**匹配：`path == prefix.rstrip("/")` 或 `path.startswith(prefix.rstrip("/") + "/")`；`.../bug-login` 不吞 `.../bug-login-2`。
  - 旧顶层节点（base 即落点）的节点前缀 = 整个 base：**有意**覆盖其下 `changes/`、`bugs/` 子节点与自有 `requirements` 产物（它们同样是需求落点产物），不视为越界。
  - 先按前缀过滤，再做 `unsupported obj_type` 判定；被排除路径中的 symlink/gitlink 不得硬失败。
  - 生产调用点：`scripts/atlas_bug.py` 三处、`_support/bug_backflow.py::validate_backflow`（传 `(PROCESS_ARTIFACT_PREFIXES + (req_prefix,))`）。
  - 效果：`.atlas/tasks/**`（含 `attempts.jsonl`、`task.json`、归档卡）与需求节点子树（`requirement.md`、`items.md`、报告、`record.json`、`work/*`、`split.md`、`solution.md`）不进入 `implementation_files`；`analyze_impact` 不再扫描这些路径的 diff；`ready/applied` 至少一个实现文件语义不变。
- **旧记录兼容（不重签、不重审）**：
  - `source_equivalent(record_source, snapshot, exclude_prefixes)`：`mode/base/head` 相同，且 `record.source.implementation_files` 按同一前缀过滤后与 `snapshot.implementation_files` 按 `(path, old_oid, new_oid, old_mode, new_mode, obj_type)` 排序全等。
  - `same_source := source.sha256 == record.source.sha256 or source_equivalent(...)`。
  - `validate_backflow` 的 stale 判定 = 快照 sha 不等 **且** 不等价；等价 ⇒ 视为未变化，不改写 record，`review_anchor`/`record_sha256` 不变。
  - `validate_review_anchor` 的「实现文件未进实审集」按**过滤后的**实现文件检查。
  - `atlas_bug.run`：`same_source` 下 applied 记录（含仅元数据变更 `--root-cause`/`--stage`/报告字段）不进入 reanalysis/事务，直接写元数据并 rc0 返回；不重开已 resolved 冲突，也不撞「没有可确认的回推文档」。`merged` 合并时同 ID 且 `same_source` 保留既有 `resolved`，对应 pending impact 记 `update`。
- **不设双指纹分支**：新分析一律写新口径；旧记录只在验证面做等价豁免。带 pending/decision 的旧记录重新分析时按新口径落盘（这是它们本就要经过的签字/重审）；已 applied 且等价的旧记录不被降级。

### 2.3 adapter 冲突按需求节点常量 ID，与源摘要解耦

- 冲突 ID：`_stable_id("conflict", "adapter-proof", req_rel)`（需求节点内常量，不依赖 `source.sha256`、不依赖首个可执行文件）。
- 原因：决策文件会把目标文档从 `analysis_artifacts` 排除；若 ID 依赖源摘要则“签字那一跑”ID 必变，形成不可收敛自指。陈旧性由 `decision_payload.source_sha256` 与记录状态校验承担，不靠 ID。
- `reason` 固定为「可执行 hunk 无语言 adapter 等价证明，需要签字确认行为语义」；可执行文件清单移到 `impact.evidence`（展示面，不参与 ID）。
- 语义保持：任何可执行 hunk 仍必须有人签字确认行为语义；实现 diff 变化后重分析仍生成同一 ID 的 open 冲突，旧决策不自动覆盖（source 基线校验 + 重新签字）。
- fallback 冲突「改动未命中 spec paths 或文档标识符，无法证明无偏移」同样双空（old/new 均为空），沿用既有稳定 ID 派生，纳入无文本签字口径。

### 2.4 决策协议：无文本签字 + 基线哈希 + 确定性顺序

- **无文本冲突**（`conflict.old == "" 且 conflict.new == ""`；生产者 = adapter 冲突 + fallback 冲突）：
  - 决策允许 `old=""`、`new=""`，仍必须带 `id`、`conflict_id`、`path`、`old_sha256`、`by`、`at`、`conclusion`。
  - 应用时不改写正文，但仍追加变更记录行。
- **新增强锚冲突**（`conflict.old == ""`、`conflict.new == token`；如新增未文档化 `data-testid`/`AC`）：
  - 走**文本冲突**：决策必须给非空且在目标文档唯一的 `old` 锚，`new` 必须包含 `conflict.new` token；应用后既有 `conflict.new in text` 检查兜底。该类**不是**无文本冲突，禁止空 old/new。
- **其他文本冲突**（`conflict.old != ""`）：`old` 非空且应用时唯一出现；在 `_decision_replacements` 阶段就拒绝空 old（不等事务后检查）；`new` 任意字符串。
- **哈希绑定**：`old_sha256` 可等于「该 path 事务开始时文档哈希」或「当前模拟哈希」。同文档多决策可全部引用事务开始哈希；既有链式哈希继续接受（链式 payload 的 id 字典序必须与链序一致；多条同文档推荐基线哈希）。
- **确定性顺序**：全部决策统一按 `(path, id)` 字典序排序后模拟与追加；`change_ref` = 该 path 排序后的首条 decision id；`record["decisions"]` 全局按同一排序追加。payload 数组重排不改变最终文档、change_ref 或 decisions 序列。
- **source 绑定（decision baseline）**：
  - 决策 `payload.source_sha256` 必须等于 **decision baseline sha**：`source_snapshot(root, mode, base, existing_artifacts ∪ confirmed_documents, exclude_prefixes)`（**不含 decision_paths**）。
  - 该 baseline 等于生成冲突记录那一跑的实现快照：目标文档先在暂存面、后签 adapter 时仍与冲突记录一致；实现代码变化 ⇒ baseline 变化 ⇒ 旧决策文件零写入拒绝。
  - **不接受** 覆盖前后的 `record.source.sha256` 单独放行，也不接受含 `decision_paths` 的当前快照；避免旧 source 决策覆盖新实现或自指 ID 漂移。
  - `record["source"]` 在决策应用成功后写为含 `decision_paths` 排除的最终快照（与 post-apply 校验一致）。
- **不放宽的安全面**：每个哈希必须匹配真实文档状态；`old` 唯一；所有 open conflict 必须覆盖；错哈希、错 source、部分覆盖、残留旧值、文本冲突空 old 均零写入拒绝。
- schema/运行时：`templates/bug/record.schema.json` `decisions.items.old` 去掉 `minLength: 1`；`_support/bug_record.py` 仅在**双空**无文本冲突时允许空 `old`，其余仍要求非空；`tests/test_bug_record_schema.py` 既有用例加守恒断言（schema 接受空 old；runtime 对文本冲突拒绝、对双空冲突放行）。

### 2.5 决策更新必落变更记录（含无 frontmatter 文档）

- `_bump_version_and_change(path, bug_id, change_ref, kind="缺陷")`：
  - 有 frontmatter + 可解析 `version`：patch bump + 更新 `date`，表格行写新版本。
  - 有 frontmatter 但 `version` 非 semver/不可解析：**仅文档表格行**保留原 version 字面量（避免 `validate_facts` WARN）；`record.documents[].version` 仍为 `{"supported": false, "before": null, "after": null}`（满足 `bug_record.py:371-378`）。
  - 无 frontmatter/version：仍追加变更记录，表格版本列写 `—`，record version supported=false / null。
  - 行文案按类型取词：`缺陷回推` / `需求变更回推`（默认 `缺陷` 兼容既有调用）。
  - 定位 `## 变更记录` / `## 修订记录` 标题前按行用 `strip_fences` 结果找标题（围栏行置空、行号不变），不误认代码块示例标题；有节在节末追加，无节创建标准 5 列表头。
- `validate_backflow` 的 `change_ref in document text` 保持不变；由自动追加满足，无需手工把 decision id 塞进 `requirement.md`。

### 2.6 明确不做 / 边界

- **本批明确不做**：修改 finish `_scope_matches` / `review_allowed_extras` 放行暂存 `.atlas/tasks/**`。任务卡进暂存面仍按既有 `extra_other` 指引 unstage；本批只保证回推指纹、冲突 ID 与重签流程不被任务卡漂移影响。
- 落刀时经 `atlas_ledger.py append` 向 `duty-review/QUEUE.md` 追加两条完整观察行（不先写“已登记”）：
  - `【慢车道：契约/门禁面】finish 暂存任务卡：owner @sunwenzhe｜补验期限 2027-01-31｜升室判据：任一真实采纳仓因暂存 .atlas/tasks/** 被 finish 判 scope_stale ≥1 例｜出室判据：升室或连续两轮相关变更未复现｜车道：慢车道`
  - `【慢车道：契约/门禁面】回推门放松信号（纯新增未文档化弱字段 / E<WORD> 错误码漏门）：owner @sunwenzhe｜补验期限 2027-01-31｜升室判据：任一真实采纳仓漏单 ≥1｜出室判据：升室或期限前零漏单并复核维持｜车道：慢车道`
- **本批明确不做**：语言 adapter / 样式白名单 / record advisory 字段 / 决策冲突数组批签。

### 2.7 最强反方与证伪条件

- **最强反方**：本批同时在四处放松门禁——弱 token 新增不再阻断、`error` 不再匹配 `E<WORD>`、流程产物/需求节点文件退出实现指纹、决策可用基线哈希+空 old/new。反对者会认为这是把回推门降成形式。
- **反驳**：删除方向的弱 token、强锚的新增/删除、adapter 行为语义签字、实现 diff 变化后的 source 拒绝全部保留；放松面只去掉“未文档化的新增弱细节”与“流程产物噪声”，新增字段遗漏由独立评审语义面兜底。
- **证伪条件（可观测）**：任一真实采纳仓出现 (a) 纯新增接口字段未入 PRD 且独立评审未接住，或 (b) `ENOENT`/`ECONNREFUSED` 类错误码未同步文档而回推门未报；或 (c) 旧 applied 记录在 `same_source` 下被降级/重开。出现任一 ⇒ 立即停用对应放松面并按 `RFC-20261223-03` 门准入流程复审；观察行于落刀时 append 登记。

---

## 3. 机器契约与改动面

| 文件 | 改动 |
|---|---|
| `_support/bug_backflow.py` | 弱/强标识符分级 + `error` 正则收窄；`source_snapshot(exclude_prefixes=...)` 前缀段边界 + 先过滤后 unsupported；`source_equivalent`/`same_source` 验证面与 merged 保留 resolved；adapter 常量 ID + evidence；`_bump_version_and_change` 无版本/非 semver 表格版本 + `strip_fences` 行定位 + kind 取词；`_apply_transaction` 基线/当前哈希、无文本空 old/new、确定性 id 排序 |
| `scripts/atlas_bug.py` | `_decision_replacements`：双空无文本空 old/new、增锚文本冲突非空 old+含 token、文本冲突前置拒空；`decision_baseline`（不含 decision_paths）source 校验；三处 `source_snapshot` 传排除前缀；`same_source` 元数据早退（applied 不降级、不撞无文档） |
| `_support/bug_record.py` | `validate_record` 仅双空冲突允许空 `old` |
| `templates/bug/record.schema.json` | `decisions.items.old` 移除 `minLength: 1` |
| `tests/test_bug_backflow.py` | 复用既有用例节点扩断言（§4.1），并写入 M387a–M394 字面 |
| `tests/test_bug_workflow_integration.py` | 回归确认：`:133`/`:315` 同口径 sha 直接相等；`:750` 走等价豁免；M392 写该用例 docstring 第二段（首段保留 M256） |
| `tests/test_bug_record_schema.py` | 既有用例内加 schema/runtime 空 old 守恒断言 |
| `proposals/RFC-20261125-03-bug-backflow-and-canonical-landing.md` | §3.1 与 §4 第 2 条各加“2026-12-23 收窄指针 → RFC-20261223-05” |
| `DESIGN.md` | §12 追加 D235 决策行（契约收窄 + 回推稳定锚），不动其他行 |
| `shared/gates.md` | 回推行 `:66` 原位补写（不增行）：查什么/不查什么 + 右列登记 `M387a/M387b/M388a/M388b/M389/M390a/M390b/M391a/M391b/M391c/M392/M393/M394` |
| `docs/map/gates.md` | `:64`、`:89` 变异编号上限锚刷新到实收值；`:18`（`shared/gates.md` 行数）保持或同步（`:66` 原位补写则不变） |
| `docs/map/cli.md` | `:21`/`:22` 行数锚（`bug_backflow.py`、`bug_record.py`）刷新 |
| `CHANGELOG.md` | `[Unreleased]` 一行 |
| `duty-review/QUEUE.md` | 已拍待落刀行（维护者原话「这个问题也修一下」，经 `atlas_ledger.py append`）+ 观察室两行（§2.6），经 `atlas_ledger.py append` |

**宣称 sweep**：触及 `RFC-20261125-03` §4(2) 与「回推门查字段」宣称，落刀前对 `rings/facts/`、`skills/atlas-change/`、`docs/guide/`、`shared/gates.md` grep 旧措辞并改写；评估 `DESIGN.md` D235 被否词是否进 `tests/test_canonical_consistency.py` `VETO_WORDS`（预计不需新增，结论留痕）。

**落地顺序（与在飞 RFC-20261223-04）**：本批先落；`exclude_prefixes` 默认 `()` 且调用方显式传；RFC-04 如后落，在其 `trees` 签名上叠加，不覆盖过滤语义，并互跑 M382 与 M388a。

---

## 4. 验收与变异证明

### 4.1 回归断言（复用既有用例节点，不新增 `def test_`）

| 用例 | 新增断言 |
|---|---|
| `test_same_identifier_executable_change_still_needs_decision` | 子场景一：新增 47 个合成弱 token（含 `flex-end`/`#34d399`/`NewSecretValue0000`、样式键/十六进制色/测试字面量/常见键 + `MAX_RETRY`/`ENOENT`）⇒ 0 条 identifier conflict、恰 1 条 adapter conflict；子场景二：另加 `data-testid="new-anchor"` ⇒ 生成增锚 conflict，且用“非空唯一 old 锚 + new 含 token”的决策可签成功 |
| `test_staged_fingerprint_excludes_exact_artifacts_but_not_src_record` | 暂存 `.atlas/tasks/<unit>/attempts.jsonl`、落点 `work/notes.md`、排除路径下 symlink 与同前缀兄弟节点 `bug-login-2/work/notes.md`：前两者与 symlink 出指纹且不报 unsupported；兄弟节点文件仍在指纹 |
| `test_repeated_needs_decision_is_byte_idempotent` | 首轮 needs_decision 后暂存 `attempts.jsonl` 再跑：`source.sha256` 与 conflict ID 不变，rc0 且零写入 |
| `_decision_fixture` + `test_successful_decision_updates_document_version_change_and_record` | adapter 决策空 `old/new`；同文档多决策全部引用开始哈希；payload 整体重排（含跨 path）后最终文档、`change_ref` 与完整 `record.decisions` 序列相同；决策目标文档已暂存（PRD 先改后签）时基线 source 命中并落盘 |
| `test_executable_change_with_identifier_conflict_has_generic_pending` | 无 frontmatter 的 `requirement.md` + 已暂存 PRD 走完整决策：自动出现 `## 变更记录` 行（含 decision id）；文本冲突空 `old` 前置拒绝；旧决策在代码变化后零写入 |
| `test_paths_only_spec_change_needs_decision` / `test_spec_impact_is_classified_for_structure_validation` | 纯注释 diff 产生 fallback 双空 old/new conflict（覆盖第二生产者） |
| `test_version_bump_is_atomic_not_in_place` | 非 semver frontmatter：表格版本列保留原字面量、record version 仍 null；带围栏 `## 变更记录` 示例时不误插，新增独立真实变更记录节 |
| `test_reanalysis_preserves_resolved_conflicts_and_decisions` | 同源仅改 `--root-cause` 元数据：applied/resolved 保持、不撞无文档；代码变化后仍重开并保留旧 decisions |
| `test_decision_with_wrong_source_writes_nothing` 等零写入族 | 错哈希 / 错 source / 部分覆盖 / 错 path / 残留旧值 / 文本冲突空 old / 代码变化后旧决策全部零写入 |
| `test_legacy_source_fingerprint_and_anchor_cannot_hide_root_change` | 旧记录（`requirement.md` 曾进 implementation_files）命中等价豁免；docstring 第二段写 M392 |
| `test_bug_record_schema.py::test_schema_and_runtime_key_sets_match` | schema 接受空 old；runtime 文本冲突拒空、双空冲突放行 |

**不新增测试函数的原因**：四轨平台夹具与地图行数锚当前与在飞 RFC-20261223-04 共用；新增 collected 节点会迫使夹具同时包含两批测试，任一批单独提交都会触发 `check_live_collect`。本轮复用既有节点扩断言，节点集不变。

### 4.2 变异证明（四段协议：基线 GREEN → 注入 RED → 逐字节还原 → GREEN；一钉一注入）

- **M387a**：恢复“新增弱 token 未命中即 pending” ⇒ 弱 token 回放用例红。
- **M387b**：恢复旧 `error` 正则 ⇒ `MAX_RETRY`/`ENOENT` 回放用例红。
- **M388a**：去掉 `exclude_prefixes`/进程产物排除 ⇒ 任务卡漂移幂等用例红。
- **M388b**：把排除挪到 unsupported 判定之后 ⇒ 排除路径 symlink 用例红。
- **M389**：adapter 冲突 ID 重新耦合 `source.sha256` 或首个可执行文件名 ⇒ 目标文档已暂存的签字/重跑用例红。
- **M390a**：恢复 `_bump_version_and_change` 无版本直接返回 ⇒ 无 frontmatter 决策用例红。
- **M390b**：去掉 `strip_fences` 标题定位 ⇒ 围栏示例标题用例红。
- **M391a**：撤销基线哈希接受（只认当前模拟哈希）⇒ 同文档多决策用例红。
- **M391b**：撤销 `(path, id)` 排序（回到 payload 顺序）⇒ 重排决策文件 case 红。
- **M391c**：撤销双空无文本空 old/new 放行 ⇒ adapter/fallback 空签字用例红。
- **M392**：摘掉旧记录 `source_equivalent` 验证豁免 ⇒ legacy 用例红。
- **M393**：摘掉 `same_source` 元数据早退 / merged 保留 resolved ⇒ 旧 applied 元数据重跑用例红。
- **M394**：把 decision baseline source 校验退回 record/current ⇒ 代码变化后旧决策用例红。

### 4.3 回归命令

- 定向：`python3 -m pytest tests/test_bug_backflow.py tests/test_bug_record_schema.py tests/test_bug_workflow_integration.py -q`
- 全量：`ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q`
- `python3 scripts/atlas_check.py --fast`
- `python3 tests/test_install_selfcheck.py`；空目录探针 `bash install.sh --target /tmp/atlas-probe --force`
- 装配 golden：按 `tests/test_installer_golden.py` 与 `proposals/RFC-20261103-04-installer-golden/` 复核；若载荷摘要变，按既有 harness 重录并核对。

---

## 5. 风险与明确不做

1. **纯新增未文档化弱字段不再阻断** + **`E<WORD>` 错误码不再强锚**：接受并登记观察室；证伪条件见 §2.7。
2. **旧记录**：已 applied 且实现文件等价的记录不改写、不重审；需要新签的 pending/decision 记录按新口径重分析并落新源摘要。
3. **finish 暂存任务卡**：本批明确不改 `_scope_matches` 白名单；观察室登记真实反馈信号。
4. **本批明确不做**：
   - 语言 adapter / 样式值白名单：框架与样式体系无限，违背跨项目通用。
   - record 新增 `advisories/hints` 字段：为非阻断信号扩持久 schema，且不解决 ID 漂移主诉。
   - 决策文件 `conflict_ids` 数组批签：adapter 已合为单条，identifier 冲突各自需要不同文档改写。
   - 修改 finish `_scope_matches` 放行暂存任务卡（见 §2.6）。

---

## 6. 评审记录

- r1 A 路（GLM-5.3）：修后通过（自指 ID、契约收窄、后置三态、顺序/fallback、finish 边界、变异锚等）。
- r1 B 路（GLM-5.3）：修后通过（迁移重签、legacy 手工指纹、M 锚、RFC-04 叠加、47 回放、error 噪声、resolved 覆盖、schema 守恒等）。
- r2 A 路（Step-5）：修后通过（source 绑定、change_ref 确定性、新增强锚签字、非 semver 口径、一钉一注入、M 编号登记；见 `REVIEW-20261223-05-a-r2-...`）。
- r2 B 路（Qwen4-Max）：修后通过（同上 + finish 边界、47 合成限制、chain×id 排序、前缀边界；见 `REVIEW-20261223-05-b-r2-...`）。
- r3 终复核（Step-5）：修后通过（全局 `(path,id)` 排序、观察室完整行两 Major；见 `REVIEW-20261223-05-a-r3-...`）。r4 已按此补齐。
- 变异证明：M387a/M387b/M388a/M388b/M389/M390a/M390b/M391a/M391b/M391c/M392/M393/M394 全部按「基线绿 → 注入红 → 逐字节还原 → 复绿」跑通（2026-12-23 本批）。
