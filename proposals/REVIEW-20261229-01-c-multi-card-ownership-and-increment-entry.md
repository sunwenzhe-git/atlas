# REVIEW-20261229-01-c · 步骤 3 独立代码审查报告（RFC-20261229-01 落刀批）

- **评审对象**：工作区未提交改动（基线 `HEAD` = `f0dd0e7`，分支 `fix/issues-152-155-multi-card-ownership`）
- **报告原件**：`/tmp/atlas-review-independent/report.md`（`shasum -a 256` = `70e69e3e04525b82aedbe6a074f61a440a6fee02d46afdf9bda6e1b4fe5919c2`）
- **关联 issue**：sunwenzhe-git/atlas#152 #153 #154 #155
- **评审视角**：fresh-context 独立代码审查（未参与实现；只读 diff + 目标模块 pytest + `/tmp` 自建夹具对 HEAD 快照与工作区实跑）+ B / C 留出案构造重放
- **结论**：修后可合入
- **统计**：Critical 0 / Major 1 / Minor 6
- **落盘说明**：评审人（独立上下文 agent）只读、不改仓库，报告由其写到 `/tmp` 后由主会话原样归档进 `proposals/`；正文零改动，唯一例外 = 第 64 行（m5）行尾追加后置登记门的 `defer-exempt` 标记——该行的「后续」是普通行文、不是后置事项。处置见 RFC §7.4。

# 独立代码审查报告（步骤 3 · fresh-context）— RFC-20261229-01 落刀批

审查对象：`/Users/sunwenzhe/Desktop/atlas` 工作区未提交改动（基线 `HEAD` = `f0dd0e7`，分支 `fix/issues-152-155-multi-card-ownership`）
审查方式：只读读 diff / RFC / 既有评审；目标模块 pytest；在 `/tmp/atlas-review-independent/` 自建夹具对 `HEAD` 快照与工作区实跑；不修改仓库、未跑全量 `pytest tests/`。

## 1. 一句话判定

**修后可合入**（核心 A/B/C/E/F 逻辑与门禁实测成立，B/C 留出即变体稳定；但 D-2 动词闭集存在可复现的「常见修改词被误跳 ⇒ `task.json.acs` 缩水」需修，另有若干 Minor 收口项）。

统计：**Critical 0 / Major 1 / Minor 6**。

---

## 2. 发现（按级别）

### Major

**M1. D-2 肯定认领动词闭集漏掉常见修改表达，导致认领句被误判为「不变声明」，`task.json.acs` 静默缩水**

- 锚点：`/Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py:557-562`（`AC_CLAIM_VERBS` 闭集）、`:571-617`（`_ac_claim_skips`：只认闭集动词，先剥离不变短语再查动词）、`:620-627`（`_mentioned_acs` 按 `skip_ids` 剔除）。
- 复现（实际 `plan` CLI，非只调函数）：`/tmp/atlas-review-independent/probe_plan.py`（构造 `product/facts/aaa-bbb-facts.md` 定义 `AC-AAA-001/002`，确认稿正文写 `AC-AAA-001 语义不变，仅把超时上限改为 5s。` 与 `AC-AAA-002 行为不变，只在错误响应里补上 retry_after 字段。`）。命令：`cd /Users/sunwenzhe/Desktop/atlas && uv run --offline --no-project --python 3.12 python3 /tmp/atlas-review-independent/probe_plan.py`。
- 期望：两句都是对本卡范围的实际修改，至少应认领 `AC-AAA-001` / `AC-AAA-002`（或至少不能被词汇表直接判成纯不变声明）。
- 实际：`task acs: []`；`skipped_acs: [{'ac': 'AC-AAA-001', 'line': 8, 'snippet': 'AC-AAA-001 语义不变'}, {'ac': 'AC-AAA-002', 'line': 10, 'snippet': 'AC-AAA-002 行为不变'}]`；两条都仅剩 stderr WARN。原因是 `改为` / `改成` / `补上` / `换成` / `只调` / `移除` / `禁用` / `启用` / `取消` 等常用词不在 `AC_CLAIM_VERBS`，而「语义不变 / 行为不变」命中不变闭集。
- 其他同类反例（`/tmp/atlas-review-independent/probe_d.py`）：`AC-AAA-001 行为不变，只在错误响应里补上 retry_after 字段。`、`AC-AAA-001 语义不变，返回值从对象换成数组。`、`把 AC-AAA-001 的文案从『保持不变』改成『已更新』。`（引号内旧文案命中精确不变短语，同样误跳）。
- 影响：`task.json.acs` 是 `finish` 的 E2E 红门检查范围（`_ac_claim_skips` 的 docstring 自己也写了这一点）。误跳即缩小检查范围；RFC §2.1-D-2 声明的残余仅为「未收进动词表的生僻修改词（打磨/梳理）」，但实测「改为 / 改成 / 补上」并不生僻，残余面比声明大。`skipped_acs` 只是可见信号，不阻断。
- 建议：至少把常见修改/替换/删改表达纳入闭集（或把「`语义/行为/逻辑不变` + 明示改动动作」单独复核）；评价「不变」与「修改」时不要把「从句中无闭集动词」当作否定证据；对引号/代码样式中的「保持不变」不算 AC 声明。若维持启发式，需在 `rings/facts/reference.md` 与 RFC 残余声明中把「常见修改动词也会误跳」写明，并把 `skipped_acs` 计入不可静默放行的复核面。

### Minor

**m1. split 路径 `skipped_acs` 与正文 WARN 可和实际 `task.acs` 自相矛盾**

- 锚点：`_support/workflow_plan.py:519-536`（group 处理后附加正文 `_ac_claim_skips`，只按 `seen` 去重，不与已认领 AC 对账）。
- 复现：`/tmp/atlas-review-independent/probe_d3.py`（split 组标题 `实现 AC-AAA-001`，正文写 `AC-AAA-001 语义不变`）。
- 期望：`AC-AAA-001` 已被组认领并进 `task.acs` 时，不应再出现在 `skipped_acs`，也不该报「未计入本卡 acs」。
- 实际：`task acs: ['AC-AAA-001']`，但 `skipped: [{'ac': 'AC-AAA-001', 'line': 5, 'snippet': 'AC-AAA-001 语义不变'}]`，stderr 报 `AC-AAA-001 的提及被判为不变声明，未计入本卡 acs`（且 `source` 标成 split 拼接源，行号是正文行）。`skipped_acs` / WARN 的复核含义被污染。
- 建议：正文 skip 与 `tasks` 的已认领 AC 求差后再并入 `skipped`；split 组 skip 的行号说明需明确或改相对真实文件行号。

**m2. `resolve_ac_domains` 在 facts 根是符号链接（仍位于项目根内）时反查恒空**

- 锚点：`_support/workflow_plan.py:658-670`（`facts_rel` 用 `.resolve()` 后的相对路径，`source.parent.as_posix()` 取 `scan_known_acs` 未 resolve 的语法路径）。
- 复现：`/tmp/atlas-review-independent/probe_d2.py`（`product/facts -> real-facts`，links 仍指向根内；`product/facts/aaa-bbb-facts.md` 定义 `AC-AAA-001`）。
- 期望：`facts_dir` 直属的 `aaa-bbb-facts.md` 应反查为 `['aaa-bbb']`。
- 实际：`known: {'AC-AAA-001': 'product/facts/aaa-bbb-facts.md'}`，`domains: []`，并 stderr WARN `AC 定义不在 facts 根直属的 <slug>-facts.md`。属保守方向（`[] + WARN`），但诊断与实际布局不符。
- 建议：比较前统一 resolve 两侧，或用 `lay.facts_dir.relative_to(root)`（非 resolve 侧）与 `scan_known_acs` 同口径；symlink facts 根若布局上应禁止则显式 LayoutError。

**m3. D-1 未覆盖 `_support/solution_task.py` 的 AC 中段猜域，solution 成员卡仍写猜测值**

- 锚点：`_support/solution_task.py:506-512`（自有 `_infer_domains`，仍 `ac.split("-")[1].lower()`）、`:654`、`:857` 写 `affected_domains`。
- 期望：RFC/CHANGELOG 口径「不再按 AC 编号中段猜域」在 member task 落卡路径也应一致，或明确标注为未收敛面。
- 实际：`solution task create` 仍按 AC 第二段生成 `affected_domains`（如 `AC-AAA-001 -> aaa`），与 main plan 的 `resolve_ac_domains` 真实 slug 口径不同；本次未跑 solution CLI，仅通读代码确认（此条属静态核出，未做端到端复现）。
- 建议：如 solution 路径在范围内，改为复用 `resolve_ac_domains`；若明确不在本批范围，至少登记为后置或修正文档范围表述。

**m4. RFC §3 承诺的 `sync-changes --apply` 逻辑形态测试缺失**

- 锚点：`scripts/atlas_workflow.py:2020-2050`（`cmd_sync_changes` 使用同一 `resolve_requirement_argument`）；`tests/test_atlas_workflow.py` 新增 F 测试只覆盖解析函数 / `plan`，`tests/test_fact_writeback.py` 现有 `sync-changes` 测试未新增逻辑形态用例；`git diff --stat` 未见 `tests/test_fact_writeback.py` 改动。
- 期望：RFC §3 F「测试覆盖写操作入口 `sync-changes --apply` 的逻辑形态解析」。
- 实际：未发现对应新增测试；代码接线本身看起来正确（四个调用点均经同一解析函数）。
- 建议：补一条 `sync-changes --requirement <base>/bugs/<ID>` / `--dry-run`（或 `--apply` 只读夹具）用例，防回归。

**m5. RFC §2.3「新卡认领原无主文件 ⇒ 判 stale」的残余漂移描述与实现方向相反**

- 锚点：RFC §2.3 兼容性段；实现 `_support/bug_backflow.py:424-448`（`source_equivalent` 对 record 侧也应用 `ownership_excluded`），作者自己的测试 `tests/test_bug_backflow.py:1422-1435` 明确断言「record 含 `server/other.py` + 当前 `ownership_excluded` 含它 ⇒ `True`」。
- 期望（按 RFC 文字）：新活跃卡认领原无主文件后，本节点验证面应判 stale。
- 实际：当前实现会判 `unchanged` / `source_equivalent == True`（record 侧被同一排除集滤掉）；真正会判 stale 的是排除集**收窄**（其它卡归档 / `paths` 改写导致原被排除文件重新进视野）。不是阻塞代码，但契约文字会误导后续维护/评审。
- 建议：修正 RFC §2.3 措辞，区分「排除集扩大 ⇒ 等价、保持幂等」与「排除集收窄 ⇒ stale」。

**m6. 工作区混入无关改动（`.gitignore` 追加 `.trae/mcp.json`）**

- 锚点：`/Users/sunwenzhe/Desktop/atlas/.gitignore` 新增 `# hindsight MCP registration (machine-specific)` / `.trae/mcp.json`（见 `git diff HEAD -- .gitignore`），不属于 RFC 改动面；若整批 `git add -A` 会被带入提交。
- 期望：提交面只包含 RFC §3 清单文件。
- 实际：工作区存在该未提交修改。建议从本批提交中排除或确认是否本批有意。

### 另：核过且按契约判定「不构成问题」的点（不计发现）

- `rings/facts/reference.md` 新版 §12.3 未抄两个闭集词表（实测新增段只出现 `AC_INVARIANT_PHRASES / AC_CLAIM_VERBS` 常量名与规则；偶发「覆盖/变更」为普通行文词，不是词表拷贝）。
- `reference.md` 明写 legacy `prd/` 不算域文件；`resolve_ac_domains` 对 legacy `prd/` 返回 `[] + WARN`（`probe_d2.py` 实测）与文档一致，属已声明的保守限缩。
- `scan_known_acs` 以 `setdefault` 只保留首命中来源；`README.md` 先定义同一 AC 时反查落空（`probe_d4.py` 实测 `known -> README.md`、`domains [] + WARN`）——前序评审 A-M4 已明确接受为保守方向，本次只复核行为，不作为新发现。

---

## 3. 各维度「核过什么」清单

### A 封口门
- 读 `_support/workflow_finish.py:334-389` 与 `_support/workflow_progress.py:326-381`：`extra_card` 用带尾斜杠 `TASK_CARD_PREFIX=".atlas/tasks/"`，`extra_other` 排除它；尾部放行 `if not parts and (extra_bug or extra_card)`；progress 同口径；多树成员路径保持不命中根相对前缀。
- 跑 `tests/test_atlas_workflow.py -k "test_scope_*"` 新增 4 条（含 `.atlas/tasks.json` 反例、另一卡代码未审守恒、progress 同判）→ 37 passed 子集（该子集还含 D/F）中的 4 条通过。
- 跑 `tests/test_bug_backflow.py` 全文件 69 passed；`tests/test_bug_record_schema.py` 9 passed；三件套（`test_platform_skips.py` / `test_map_anchors.py` / `test_canonical_consistency.py`）41 passed；`sync_artifacts.py --check` 全绿；`scripts/atlas_check.py --fast` OK（后置登记 OK）。
- 门册 `shared/gates.md` 第 55/69 行有 M428/M429/M426/M427/M430 登记且各自唯一测试声明（grep 确认；M426–M430 只在对应 docstring 出现）；抽查变异：M426（恢复全量刷 resolved）⇒ 目标用例红；M427（merge 忽略 allow_obsolete）⇒ 目标用例红；M429（尾部退回 `extra_bug`）⇒ `test_scope_allows_staged_task_card_products` 红（自己建 mutant 在 `/tmp/atlas-review-independent/mut_m426`、`mut_c2`、`mut_m428` 实跑）。

### B 回推按卡归属
- 读 `_support/bug_backflow.py:369-448`（`ownership_exclusion` / `owned_source_snapshot` / `source_equivalent`）、`scripts/atlas_bug.py:490-627` 五处 `_emit` 与 `_same_source`、`validate_backflow` 调用点 `:1346-1355`。
- 实跑自建 B 夹具（`/tmp/atlas-review-independent/harness_b.py`）：`wildcard_other`（其它卡 `paths:["**"]`）、`multi_own_cards`（两张关联卡 union）、`archived_node`（需求节点归档 `archive/2026-12/bug-login`，卡 `requirement_root` 仍逻辑态）；post-fix 均正确排除 `server/other.py`、保留无主 `lib/orphan.py`、`record.source.implementation_files` 与 `out_of_scope_staged` 自洽；pre-fix 均无 `out_of_scope_staged` 且冲突含 `/api/other-thing`。详见第 4 节。
- 安全阀：作者现有 8 条 B 用例（无 own paths / 空 paths / 无关联卡 / 归档卡 / 重叠声明 / 幂等复跑 / `source_equivalent` 记录侧过滤 / 其它卡 symlink）全跑绿；`test_backflow_filtered_record_passes_validate_and_rerun_is_idempotent` 与 `test_backflow_ignores_other_card_symlink_in_staging` 通过。
- 早退 applied 分支：阅读 `scripts/atlas_bug.py:501-522` 的 `out_of_scope_staged` 与 `_same_source(..., ownership_excluded)`，该类行为由现有幂等测试覆盖（`unchanged: true` + `["server/other.py"]`）；未另造新早退变体。
- 与 `--decision-file` 交互、多树成员路径：代码层面逐行读核（`owned_source_snapshot` 与 `source_snapshot` 都走 `_raw_entries`，trees 分支路径为 `<tree>/<rel>`，task `paths` 为 root-relative）；未构造多树 repo 端到端夹具（见第 5 节）。

### C 旧 open 清账
- 读 `_support/bug_backflow.py:691-714`（`merge_conflicts`）、`:1073-1080`（`_apply_transaction` 只刷 open）、`_support/bug_record.py:23-24`、`templates/bug/record.schema.json:74,209`、`scripts/atlas_bug.py:553-555`。
- 实跑 `tests/test_bug_backflow.py` 的 C 族用例（`test_stale_open_conflict_becomes_obsolete_on_analysis_rerun`、`test_withdrawing_all_triggers_persists_obsolete_on_empty_staging`、`test_uncovered_conflict_error_points_to_analysis_rerun`、`test_decision_run_with_stale_baseline_writes_nothing_and_keeps_open`、`test_reappearing_conflict_returns_to_open`、`test_merge_conflicts_marks_obsolete_only_on_analysis_run`、`test_resolved_conflict_survives_same_source_rerun`）→ 均通过（69 passed 全文件）。
- 自建 `C_H1`（文档 diff 触发两条 open，撤出文档后留下确认型 diff → post-fix `applied` 且两条 obsolete；pre-fix rc1 needs_decision 且两条 open）与 `C_C`（C(c) 形态；post-fix rc2 拒绝且两 open 不变；`allow_obsolete=True` mutant `mut_c` 会 applied）。详见第 4 节。
- 老版本读含 `obsolete` record：读 `_support/bug_record.py:393` 与 HEAD `CONFLICT_STATUSES` 差异，静态确认无语义误放行（validate_record 报 status 非法；仅静态，未在 HEAD 上跑 CLI）。
- schema `ready/applied` 只允许 `resolved|obsolete`，`_apply_transaction` 不再全刷；均经上述用例与测试验证。

### D AC 认领窗口 + 域反查
- 读 `_support/workflow_plan.py:551-627`（闭集常量 / `_ac_claim_skips` / `_mentioned_acs`）、`:688-701`（`_card_affected_domains`）、`:647-678`（`resolve_ac_domains`）、`_support/recall.py:12,417`、`_support/workflow_plan.py:531-537`。
- 误跳反例（第 2 节 M1）与 split 矛盾（m1）实际跑出；机器行三态由现有 D 族 37 passed 子集覆盖（有值 / 值空 / 键缺）；`resolve_ac_domains` 正常 / README / 子目录 / legacy / symlink 用 `probe_d2.py`、`probe_d4.py` 实测；recall 相关三文件 77 passed（`test_recall_report.py / test_recall_wiring.py / test_recall_campaign.py`）。
- 性能探针（`/tmp/atlas-review-independent/probe_d.py`）：300 个 known AC × 3000 个分句（文本约 127 KB）→ 每 AC 独占一句时 `_mentioned_acs` 耗时 **1.430s**（0 mentions，全 skip）；最坏形态（300 AC 全在首句、其余 2999 句无 AC、全带不变短语长窗口）耗时 **3.143s**（0 mentions）。属线性但常数偏大，仍可用；作为观察项记录，不单独计问题。
- `_warn_unclaimed_acs` 交互：split 组跳过的 AC 不再报「未被任何组认领」（现有测试通过）；正文 skip 与已认领 AC 的矛盾见 m1。

### E/F 入口
- E：读 `scripts/atlas_bug.py:326-406`、`_support/bug_backflow.py:163-173`；`test_bug_backflow.py` 中 E 族 6 条全部通过（含旧顶层 `legacy-chg` 守恒、`--unit <base> --requirement` 引导、无类型 base 显示「初始需求」、kind 前缀双向提示）。
- F：读 `_support/workflow_plan.py:1661-1725`（`_legal_requirement_root` 与 `resolve_requirement_argument` 新分支）、`scripts/atlas_workflow.py:331-370` 与四个调用点 `:333,1996,2030,2086`；`probe_f.py` 实测 `<base>/bugs/<ID>`、3 段/5 段归档逻辑形态 ok，archive 后 `<base>/bugs/<ID>` 为 absent，布局 symlink 逃逸直接调解析器抛 `LayoutError` / 逻辑入口 `die`（main 捕获 `LayoutError` → exit 2），旧改测试 `test_plan_keeps_slash_text_direct_mode` 通过。
- 缺口：m4 的 `sync-changes` 逻辑形态新测试缺失；四个入口共用 `resolve_requirement_argument` 由代码阅读确认，未逐入口跑 CLI 端到端。

---

## 4. 留出验证（RFC §4.5 · B / C 候选闭族）

所有自建夹具与脚本都在 `/tmp/atlas-review-independent/`（`harness_b.py` / `harness_c.py` / `probe_*.py`），**不改仓库**；pre-fix 用 `git archive HEAD | tar -x` 的 `/tmp/atlas-review-independent/head`；mutant 用工作区拷贝到 `/tmp/atlas-review-independent/mut_*` 后单点改坏。

### B 留出案：`archived_node`（主案）+ `wildcard_other` / `multi_own_cards`（补充）

**夹具**（`harness_b.py`）：git 仓库含基线需求 `product/requirements/baseline`、缺陷节点 `product/requirements/bug-login`（缺陷、关联 `baseline#R-01`、`record.json`）；然后在 HEAD 提交后把该节点整体移到 `product/requirements/archive/2026-12/bug-login`（`archive/2026-12` 归档回落形态）并提交；暂存 `src/service.py`（E_LOGIN→changed）、`server/other.py`（`"/api/other-thing"`）、`lib/orphan.py`（`"/api/orphan"`）；活跃卡 `T-SELF` 的 `requirement_root` 仍写逻辑态 `product/requirements/bug-login`、`paths:["src/"]`；其它活跃卡 `T-OTHER` `requirement_root` 指向不存在的 `other-req`、`paths:["server/"]`。运行 `atlas_bug.py --root <repo> --json run --unit bug-login --from staged --root-cause 错误标识符已移除`。

**命令**：
```bash
# post-fix
uv run --offline --no-project --python 3.12 python3 /tmp/atlas-review-independent/harness_b.py \
  --pkg /Users/sunwenzhe/Desktop/atlas --scenario archived_node
# pre-fix
uv run --offline --no-project --python 3.12 python3 /tmp/atlas-review-independent/harness_b.py \
  --pkg /tmp/atlas-review-independent/head --scenario archived_node
# mutation（ownership_exclusion 函数首行 return set()）
uv run --offline --no-project --python 3.12 python3 /tmp/atlas-review-independent/harness_b.py \
  --pkg /tmp/atlas-review-independent/mut_b --scenario archived_node
```

**pre-fix 输出（HEAD）**：`RC 2`，`OUT_OF_SCOPE None`，`CONFLICT_NEWS ['', '/api/orphan', '/api/other-thing']`，`RECORD_SOURCE_IMPL ['lib/orphan.py', 'server/other.py', 'src/service.py']`，`RECORD_CONFLICT_COUNT 3 ['open']`。
**post-fix 输出（工作区）**：`RC 2`，`OUT_OF_SCOPE ['server/other.py']`，`CONFLICT_NEWS ['', '/api/orphan']`，`CONFLICT_PATHS ['product/requirements/archive/2026-12/bug-login/requirement.md']`，`RECORD_SOURCE_IMPL ['lib/orphan.py', 'src/service.py']`，`RECORD_CONFLICT_COUNT 2 ['open']`。
**mutation 输出（mut_b）**：与 pre-fix 相同（`OUT_OF_SCOPE []`，`CONFLICT_NEWS` 含 `/api/other-thing`，`RECORD_SOURCE_IMPL` 含 `server/other.py`）。
**补充两案**：`wildcard_other`（T-OTHER `paths:["**"]`）post `OUT_OF_SCOPE ['lib/orphan.py','server/other.py']` / pre `None`；`multi_own_cards`（T-SELF-1 `src/` + T-SELF-2 `lib/`）post `OUT_OF_SCOPE ['server/other.py']`、`CONFLICT_NEWS ['', '/api/orphan']`、`RECORD_SOURCE_IMPL ['lib/orphan.py','src/service.py']` / pre `OUT_OF_SCOPE None`、三条冲突含 `/api/other-thing`。

**三独立性判定**：
1. **判据输出翻转**：**成立**。post-fix 断言 `payload.get("out_of_scope_staged") == ["server/other.py"]` 且 `"/api/other-thing" not in {c["new"] for c in conflicts}`、record impl 不含 `server/other.py`；pre-fix 三项均不满足（`None` / 冲突含 `/api/other-thing` / impl 含 `server/other.py`），为断言失败（非夹具/导入错误）。
2. **变异增量杀伤**：**成立**。`mut_b` 速出 `ownership_exclusion` ⇒ 同一用例回 pre-fix 输出（`OUT_OF_SCOPE []`、跨卡冲突复现、impl 含 `server/other.py`）。
3. **结构不可达**：**成立（主案）**。作者已写 B 测试（`tests/test_bug_backflow.py:1363-1449`）均为活跃需求节点 + 归档卡/重叠/空 paths/symlink；本主案把**需求节点本身归档**（`<base>/archive/2026-12/bug-login`）并用活跃卡的逻辑 `requirement_root` 命中，走 `resolve_requirement_root_by_slug` 归档回落与 `logical_requirement_root_ref` 归一，属于不同夹具变体与不同分支；补充两案分别是全通配 `**` 其它卡与多关联卡 union（作者用例清单无对应）。

**三态结论（B）**：**闭族成立**（主案与两补充案均满足三条独立性；B 的归属过滤/安全阀/记录侧等核心行为实测无缺陷）。

### C 留出案 1：`C_H1`（文档 diff 触发的旧 open 清账 + 确认型收尾）

**夹具**（`harness_c.py --scenario C_H1`）：git 仓库含 `product/facts/auth-facts.md`（删除行含 `E_DUP1` / `E_DUP2`，正文另保留各一次引用）、缺陷节点 `bug-login`（`requirement.md` 含 `E_CONFIRM`）、`src/notes.md`。首轮暂存 `auth-facts.md`（删两行 `# 删除行 E_DUP1/E_DUP2`）与 `src/notes.md`（新增 `# E_CONFIRM`）；跑分析得到两条 open 冲突（`path=auth-facts.md`、`old=E_DUP1/E_DUP2`）与一条 confirmed impact（requirement.md）。随后 `git restore --staged auth-facts.md` + `git checkout -- auth-facts.md`（撤出文档触发，只留 `notes.md` 的确认型 diff），重跑不带 `--decision-file`。

**命令**：
```bash
uv run --offline --no-project --python 3.12 python3 /tmp/atlas-review-independent/harness_c.py \
  --pkg /Users/sunwenzhe/Desktop/atlas --scenario C_H1   # post-fix
uv run --offline --no-project --python 3.12 python3 /tmp/atlas-review-independent/harness_c.py \
  --pkg /tmp/atlas-review-independent/head --scenario C_H1 # pre-fix
uv run --offline --no-project --python 3.12 python3 /tmp/atlas-review-independent/harness_c.py \
  --pkg /tmp/atlas-review-independent/mut_c3 --scenario C_H1 # mutation: merge_conflicts if False
```

**pre-fix 输出**：RUN1 rc2 `needs_decision`（两条 open）；RUN2 rc1，`backflow_status needs_decision`，`conflicts [('conflict-5b0d...','E_DUP1','open'),('conflict-f4a5...','E_DUP2','open')]`，stdout `{"cause":"bug_backflow_invalid","message":"needs_decision 必须至少有一个 pending impact"}`，`source_impl ['product/facts/auth-facts.md','src/notes.md']`。
**post-fix 输出**：RUN2 rc0，`backflow_status applied`，`conflicts [('conflict-5b0d...','E_DUP1','obsolete'),('conflict-f4a5...','E_DUP2','obsolete')]`，`source_impl ['src/notes.md']`，`changed_documents ['product/requirements/bug-login/requirement.md']`，`status ok`。
**mutation（mut_c3，`merge_conflicts` 的 `if allow_obsolete:` 改为 `if False:`）输出**：同 pre-fix（RUN2 rc1、两条 open、`needs_decision`）。

**三独立性判定**：
1. **翻转**：**成立**。post 断言两条冲突 `obsolete` 且 rc0/applied；pre-fix 实际两条 `open` 且 rc1（断言失败，不是导入/夹具失败）。
2. **变异杀伤**：**成立**。关闭 obsolete 转换（mut_c3）回到 pre-fix 失败。
3. **结构不可达**：**成立**。作者用例是代码令牌撤出（`_stale_conflict_fixture` 撤 `E_TIMEOUT`，或全撤空暂存触发「未命中 spec paths」仍 needs_decision）；本案触发源是 **facts 文档 diff 的两条冲突**，撤出后余 `notes.md` 只产 confirmed impact，终态 **applied 且全冲突 obsolete**，与作者夹具/终态均不同。
**三态结论（C 主案）**：**闭族成立（obsolete 生命周期核心）**。

### C 留出案 2：`C_C`（RFC §4.5 留出案 C(c)，也是 `allow_obsolete=not args.decision_file` 的变异钉）

**夹具**（`harness_c.py --scenario C_C`）：首轮同上暂存 `auth-facts.md`（两条 `E_DUP1/E_DUP2` 冲突 path=D）与 `notes.md`（仅 confirmed）。随后写决策文件：只覆盖 `E_DUP1` 一条，`path='product/facts/auth-facts.md'`、`old_sha256` 为当前文档摘要、`old='E_DUP1'`、`new='已确认移除'`，`source_sha256=record.source.sha256`；**直接带 `--decision-file` 重跑**，并比较全部工作区文件前后字节（`UNCHANGED_FILES`）。

**命令**：
```bash
uv run --offline --no-project --python 3.12 python3 /tmp/atlas-review-independent/harness_c.py \
  --pkg /Users/sunwenzhe/Desktop/atlas --scenario C_C      # post-fix
uv run --offline --no-project --python 3.12 python3 /tmp/atlas-review-independent/harness_c.py \
  --pkg /tmp/atlas-review-independent/head --scenario C_C   # pre-fix
uv run --offline --no-project --python 3.12 python3 /tmp/atlas-review-independent/harness_c.py \
  --pkg /tmp/atlas-review-independent/mut_c --scenario C_C  # mutation: allow_obsolete=not args.decision_file -> True
```

**pre-fix 输出（HEAD）**：RUN2 rc2，`backflow_status needs_decision`，两条冲突仍 `open`，`UNCHANGED_FILES True`；stdout `决策未覆盖全部 conflict：conflict-f4a51d37ab38`（无后半句引导）。
**post-fix 输出（工作区）**：RUN2 rc2，`backflow_status needs_decision`，两条冲突仍 `open`，`UNCHANGED_FILES True`；stdout `决策未覆盖全部 conflict：conflict-f4a51d37ab38；若其中有本轮已不再产生的旧冲突，先不带 --decision-file 重跑一次分析`。
**mutation 输出（mut_c）**：RUN2 rc0，`backflow_status applied`，`changed_documents ['product/facts/auth-facts.md','product/requirements/bug-login/requirement.md']`（两条都 obsolete，且决策替换写入了 D）——即「带决策跑也转 obsolete」缺口复现。

**三独立性判定**：
1. **判据输出翻转（pre 红 / post 绿）**：**不成立（就安全判据而言）**。pre-fix 与 post-fix 行为都是 rc2 拒绝、其余 open 保持 open、文件零改动；唯一差异是 post 多出引导后缀。若把用例写成「要求新引导文案」pre 会红，但那是文案断言，不是「不对 un-covered old open 转 obsolete / 不误 applied」的安全判据；按行为不构成 pre/post 翻转。
2. **变异增量杀伤**：**成立**。`mut_c`（`allow_obsolete=True`，即作者发现的「三条 CLI 用例仍绿」那一处）下本留出案转 `applied`、open 被标 obsolete、D 被写改，期望「拒绝且不改」直接不成立。
3. **结构不可达**：**成立**。作者 CLI 用例无「带决策文件、签字目标文档在暂存 diff、多条 open 仅覆盖一条」形态；现有 `test_merge_conflicts_marks_obsolete_only_on_analysis_run` 只是对 `merge_conflicts` 的纯函数参数测试，不触发 CLI 接线与 `_apply_transaction`。本留出案正是 RFC §4.5 C(c) 的端到端形态，且跨过 `analysis_artifacts |= decision_paths` 快照排除分支。
**三态结论（C 的 decision-file 守卫）**：**部分**。C(c) 是有效**变异钉**（满足 ②、③），但满足不了 ①（pre/post 安全判据同为拒绝——因为 pre-fix 没有 `obsolete` 概念，不存在「预置缺陷」可翻转）；其能杀伤的是落刀后引入的 `allow_obsolete` 接线变异。C 的 obsolete 核心已由 `C_H1` 取得完整闭族；若 RFC §4.5 要求整个 C 子案含 decision 守卫都满足三条独立性，则该守卫层只能记为「仅变异钉、非 pre/post 留出」。

---

## 5. 没核到的面（如实）

- **未跑 `pytest tests/` 全量**（按要求后台已有全量在跑）；只跑了 `tests/test_bug_backflow.py`（69 passed）、`tests/test_bug_record_schema.py`（9 passed）、`tests/test_atlas_workflow.py` 的新增 A/D/F 子集（37 passed；其中 `k` 集合含 `test_scope_*`、D 五条、F 四类）、`test_atlas_workflow.py -k test_plan_keeps_slash_text_direct_mode`（1 passed）、`tests/test_recall_report.py tests/test_recall_wiring.py tests/test_recall_campaign.py`（77 passed）、三件套（41 passed）。全量流水线是否还有其它文件受影响未亲自看最终结果。
- **未跑** 安装器 golden 的 `harness.py --record/--check`、`tests/test_install_selfcheck.py`（本工作区尚未提交，RFC §3 明确 golden 为第二批提交；未验证安装器行为面）。
- **未构造多树（`review_scope.trees`）端到端 B/C 夹具**：只做了代码阅读与 `_raw_entries_trees` / `path` 前缀推演；`<member>/.atlas/...` 路径在根相对前缀下的实际行为未跑。
- **未逐入口跑 CLI**：`fact-snapshot` / `sync-changes --apply` / `preview` 三个 `--requirement` 入口只读代码确认都走 `resolve_requirement_argument`（加上 `plan/run` 的 `_resolve_plan_requirement`），未分别建项目跑完四入口；`sync-changes` 还缺新测试（m4）。
- **未在 HEAD 上实际读一条含 `obsolete` 的 record 跑 CLI / `validate_backflow`**：只静态读 `validate_record` 的状态闭集与 schema 差异确认会 fail-closed（RFC §2.3 方向一致）。
- **未实际端到端复现 `_support/solution_task.py` 的 `_infer_domains` 落卡影响**（m3 为静态读出）。
- **未亲自构造/重放** 作者 M426–M430 的完整四段对拍；只抽查了 M426/M427/M429 三个 mutant 的目标用例（均按声明变红），并跑了作者现有全部 B/C 测试通过。
- 对 D-2 性能只测了 `_mentioned_acs`（300 AC × 3000 分句）；未测 `decompose_requirement` 在多 split 组下重复 `scan_known_acs`（`_card_affected_domains` per group）的整体 plan 耗时。
- 未核对 `docs/map/*` 的每个生成数字本身（由 `sync_artifacts.py --check` 与 `test_map_anchors.py` 绿覆盖，未逐项人工比对）；未核对 `tests/fixtures/platform_collected/common.json` 每个节点名（由 `test_platform_skips.py` 与 `sync_artifacts --check` 绿覆盖）。
