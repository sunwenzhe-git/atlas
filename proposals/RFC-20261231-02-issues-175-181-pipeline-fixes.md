# RFC-20261231-02 · 自感知上报七案：`verify` 归档增量指引 / `requirement` 首部去重 / Markdown 强锚与回推隔离 / `post_review_writes` 豁免落地 / 写回暂存防卷入 / `plan` 括号外多字否定剥离（#175–#181，r2）

> 提案编号：`RFC-20261231-02`
> 提案作者：@sunwenzhe（起草：agent）
> 关联状态：**已落刀（`28b3efb`）/ golden 已重录（`0ba9f3e`）· 本地已提交待推送**
> 关联 issue：`sunwenzhe-git/atlas#175`（rule-friction）、`#176`（tool-semantic）、`#177`（bug）、`#178`（design-conflict）、`#179`（design-conflict）、`#180`（bug）、`#181`（bug），均 §15 类别 4（用户显式要求上报）
> 分诊：路径=慢车道方案｜改动面=慢车道（`scripts/atlas_workflow.py`、`_support/workflow_plan.py`、`_support/bug_backflow.py`、`_support/workflow_finish.py`、`_support/workflow_progress.py`、`_support/fact_writeback.py`、`shared/closeout.md`、`shared/gates.md`、`rings/facts/reference.md`）｜依据=issue #175–#181 原文及下 §1 `5a5687b`（`v0.7.0-beta.13`）源码核验
> 演进车道：**慢车道**（七案均触 `scripts/`、`_support/` 或 `shared/`）
> 决议记录：**不适用（非门类）**——对照 `proposals/RFC-20261223-03-gate-admission-and-sunset-discipline.md` §2.1(a)，本提案不新增 `atlas_check` 门、不将 WARN 升为 FAIL、不扩退出码集合（复用既有 `0/1/2` 与既有 cause 码；子案 E 为放宽假阳性，子案 F 为将既有 `_check_stage_inputs` 一致性守卫从 `merge_files/reconcile` 扩到需受控的路径集以修跨会话 hunk 卷入缺陷，均非新增门）。
> 评审留痕：`proposals/REVIEW-20261231-02-a-issues-175-181-pipeline-fixes.md` / `proposals/REVIEW-20261231-02-b-issues-175-181-pipeline-fixes.md`（r1 + r2 完整记录已落盘）
> 基线：`5a5687b`（`v0.7.0-beta.13`，`origin/main` HEAD）

---

## 0. 一句话摘要（r2 收敛）

七个 issue 全部在 `v0.7.0-beta.13`（`5a5687b`）实码核验成立（`#175` 前半已由 `RFC-20261231-01` 子案 F 落地、缺增量入口指引；`#181` 为推翻 `D245` 子案 E「括号限定语内」收窄条件的 DR1 修订案）。r2 已吸收 A/B 两路 r1 全部 Critical/Major/Minor（补齐 `atlas change` 必填 `--report`/`--stage` 与安全路径校验、修复 `_entry_drift` 权限位短路与 `reviewed_worktree_edits` 早退、纳入 `workflow_progress.py` 同口径与 `attempt_written_file_hashes` 跨域冲突 fail-closed、对齐 `_check_stage_inputs` 与 `register_fact_snapshot:673` 并防 symlink/目录 `before`、补齐 `solution.py:4323,4328` 与首部交错/多行键策略、明确 `node_dir != req_res` 与精确 `shared/gates.md:55,69,93,166` 四行对位）。

按根因拆为 **7 个可独立单拍的子案（A–G）**：

- **子案 A（#175）**：`scripts/atlas_workflow.py::_verify_requirement_gate` 命中 `status == "completed"` 归档卡时，保留原有归档路径与 `finish` 重试指引，安全推导 `<base>` 并追加带完整必填参数的 `atlas change --unit CHG-YYYYMMDD-NN --requirement <base>#R-NN --report <path> --stage <prod|integration|test>` 指引；退出码仍为 2（`no_task_card`）。
- **子案 B（#176）**：`_support/workflow_plan.py::render_requirement_doc` 调用纯函数 `strip_leading_requirement_header`——跳过前导围栏起始块，剥离至多 1 个前导 H1，并扫描整个连续前导 `**key**：` 元数据段（仅剔除 `header_keys` 碰撞键，原地保留非碰撞键；多行键 `fact_snapshot` 跳过整段连续映射行或保守停扫并留痕）；`cmd_requirement` 读 `--from-file` 用 `utf-8-sig` 并在 stderr 打印剥离键值 INFO（不污染 `--json`）。
- **子案 C（#177）**：在 `_support/bug_backflow.py` 中：① `_identifiers` 对 Markdown 后缀额外跳过 `ac` 提取；② `analyze_impact` 的 `added` 未命中分支对 `ac`/`error` 若全部命中位置均为 Markdown 后缀则跳过「代码新增行为标识符」冲突（**守住 M431/C_H1/M440 对 `.md` 的 `removed`/`confirmed` `error` 依赖**）；③ `other_increment_doc_excludes` 排除**子节点自身 lineage base 的 `work/**`**（不碰其它顶层 base 的 `work/**`，**守住 M388a/M444**）。
- **子案 D（#178）**：在 `other_increment_doc_excludes` 新增精确匹配，排除非本节点目录（`node_dir != req_res`）的顶层权威元数据文件（`requirement.md` / `items.md` / `record.json`），阻止跨需求暂存改写本节点 `source.sha256` 并重开 `resolved` 冲突；**不排除 `product/facts/**` 与其它顶层 base 的 `work/**`**（守住 M388a/M431/C_H1/M440/M444，保留破坏性选项 D-2 供拍板）。
- **子案 E（#179）**：兑现 `shared/closeout.md:60` 的 `post_review_writes` 契约——新增 hardened `attempt_written_file_hashes`（仅 `status == "applied"`、64 位小写 hex、同路径跨域冲突即剔除），`_scope_matches`（含 `still_missing` 分支）与 `check_task_review_passed`（同时覆盖 `reviewed_worktree_edits` 早退与 `worktree_staleness` 三集合差集）及只读镜像 `_support/workflow_progress.py` 均通过独立 `_matches_post_write` 核验（普通文件非 symlink、`HASH_SHA256`、拒 `commit` 源、显式核对 `git_mode` 防 `_entry_drift` 短路、CRLF 严格回验盘与 index 一致）。
- **子案 F（#180）**：收紧 `_support/fact_writeback.py::_check_stage_inputs`：先拒 symlink 与非普通文件，再对 `(rel in merge_files or reconcile or current_index or _head_blob_sha256(root, rel))` 强制执行 `_index_content_matches(..., before)`——首轮即拦住已跟踪/已暂存/HEAD 删索引目标上的他人未暂存 hunk（消除 #180），同时与 `register_fact_snapshot:673` 同源一致并保住 `test_fact_writeback.py:986-1002, 1165-1208` 未跟踪夹具；列严格版 F-1b 与精确 blob 版 F-2 为备选。
- **子案 G（#181，DR1 修订 `D245` 子案 E）**：撤销 `_support/workflow_plan.py::_strip_ac_non_claims` 的 `_AC_PAREN_RE` 括号包裹，使多字 `_AC_NEGATED_CLAIM_RE` 对整个剥离触发词后的窗口生效；同步更新 `tests/test_atlas_workflow.py:1340` 与 `:1343` M443 注释、补 4 条正反回归、同步 `rings/facts/reference.md:541` 与 `shared/gates.md:166`。

---

## 1. 现象与取证（核验基线 `5a5687b` / `v0.7.0-beta.13`）

### 1.1 子案 A（#175）：`verify` 归档卡提示缺增量入口指引（前半已修、后半缺失）

- `scripts/atlas_workflow.py:1546-1565`：`RFC-20261231-01` 子案 F 已使 `_verify_requirement_gate` 在活跃卡缺失时扫 `tasks_root/archive/*/args.unit/task.json`，并报 `任务卡 <ID> 已归档于 <rel>（status=<st>），verify 仅面向活跃卡；若因事实写回未完成需重试，请直接重跑 atlas workflow finish --unit <ID>（切勿手工 mv 覆盖已存在目录）。`（退出码 2，`no_task_card`）。
- **仍存缺口**：文案仅覆盖「事实写回未完成重试」，对已 `status == "completed"` 收口的卡未提示增量变更入口，易诱导执行者误调 `atlas workflow requirement` 新建同级初始需求。
- **既有契约与 CLI 参数核验**：`rings/facts/reference.md:530-531` 规定变更位于 `<base>/changes/<CHG-id>/`、缺陷位于 `<base>/bugs/<BUG-id>/`；`scripts/atlas_bug.py:345-363` 与 `:645-651` 规定新建增量节点时 `--unit`、`--requirement`、`--report`、`--stage` **四者必填**（`if action != "run" or not args.requirement or not args.report or not args.stage: raise BackflowError(..., cause="bug_backflow_missing")`）；`scripts/atlas_change.py` 转发 `default_kind="需求变更"`。
- **既有测试约束**：`tests/test_atlas_workflow.py:6324` 断言 `assert "已归档于" in vp.stderr and "atlas workflow finish --unit T-ARCH" in vp.stderr`。

### 1.2 子案 B（#176）：`render_requirement_doc` 未剥离前导重复 H1 与元数据行

- `_support/workflow_plan.py:1346-1365`：`render_requirement_doc` 固定写入 `# {title}`、`**类型**：{kind}`、`**状态**：{status}`（及 `extra_fields`，其中 `fact_snapshot` 可为多行块 `:1357-1360`）与 `## 1. 背景与目标` 后直接 `lines.extend(body_text.splitlines())`。
- **全部调用方核验**：
  - `render_requirement_doc`（4 处）：`_support/workflow_plan.py:1479`、`scripts/atlas_workflow.py:1042`（`cmd_migrate_legacy`，`:1042-1056` 按逐字节相等判 `doc_ok`）、`_support/solution.py:4234` 与 `:4270`（结果同时用于 `_classify_requirement_target` 字节比对）；另测试直调 `tests/test_requirement_only_mode.py:632`。
  - `create_requirement_root`（3 处）：`scripts/atlas_workflow.py:296`（`cmd_requirement`）、`_support/solution.py:4323` 与 `:4328`。
- `scripts/atlas_workflow.py:284-320`（`cmd_requirement`）：`:290` 用 `encoding="utf-8"`（未处理 UTF-8 BOM `\ufeff`）读入 `--from-file` 文本；`:305` `--json` stdout 仅序列化固定 5 键；`create_requirement_root:1476-1477` 先提取条目并用 `_heading_title(text)` 取得标题。

### 1.3 子案 C（#177）：Markdown 非权威散文 `ac`/`error` 误报与 `<base>/work/` 未排除

- `_support/bug_backflow.py:51-54`：`HARD_IDENTIFIER_KINDS = frozenset(("testid", "ac", "e2e", "api", "error"))`；`MARKDOWN_DOC_SUFFIXES = frozenset((".md", ".markdown", ".mdx", ".rst"))`。
- `_support/bug_backflow.py:750-753`：`_identifiers` 在 `is_markdown` 时仅跳过 `kind == "api"`，仍提取 `ac` 与 `error`。
- `_support/bug_backflow.py:949-955`：`analyze_impact` 的 `added` 未命中分支（`if not matched:`）对所有 `HARD_IDENTIFIER_KINDS` 无差别产出 `代码新增行为标识符 {token}，文档/AC/E2E 无对应`。另 `:996-1000` 若全 diff 未产生任何 impact 会落入兜底 `改动未命中 spec paths 或文档标识符，无法证明无偏移`。
- `_support/bug_backflow.py:398-427`：`other_increment_doc_excludes` 正则仅匹配 `changes/<OTHER>/`、`bugs/<OTHER>/`，不匹配子节点所属 `<base>/work/*.md`。
- **既有测试约束**：`tests/test_bug_backflow.py:1226-1265`（**M431**）、`:1267-1293`（**C_H1**）、`:1693-1734`（**M440**）依赖 `product/facts/*.md` diff 的 `error` 标识符产生 `removed` 冲突与 `confirmed` 匹配；`tests/test_bug_backflow.py:423-455`（**M388a**）与 `:1764,1775`（**M444**）断言其它顶层 base 的 `product/requirements/bug-login-2/work/notes.md` 保留在快照中；全仓 `tests/test_bug_backflow.py` 零测试依赖 `.md` diff 提取 `ac`（M444 `:1781` 断言 `AC-FAKE-999` 不进 `impacts`）。

### 1.4 子案 D（#178）：其它顶层需求 base 权威文档污染 `source.sha256`

- `_support/bug_backflow.py:375-395`：`lineage_base_doc_excludes` 仅返回本节点所属 `requirement_lineage_base(req_res)` 的 `requirement.md` 与 `items.md`。
- `_support/bug_backflow.py:398-427`：`other_increment_doc_excludes` 未排除其它顶层需求 base 的 `requirement.md`、`items.md`、`record.json`；另一会话暂存无关顶层 base 稿后，本节点 `source.sha256` 漂移，`merge_conflicts`（`:797-821`）将已签 `resolved` 冲突覆盖回 `open`。
- 全链路调用核验：`owned_source_snapshot`（`:472` `mode == "solution"` 提前返回）、`validate_backflow`（`:1456` `solution` 提前返回，`:1497` 传 `structural_excl`）、`validate_review_anchor`（`:1385` 调 `other_increment_doc_excludes`）、`scripts/atlas_bug.py:500`（`_same_source` 已传 `structural_excl`）。
- **对 issue #178 原建议的修正**：原建议 (a) 将 `product/facts/**` 与 `product/requirements/**` 全数排除出 `source.sha256` 会直接打红 **M431/C_H1/M440**（依赖 `product/facts/*.md` diff）及 **M444**（断言 `bug-login-2/work/notes.md` 在 `implementation_files`）。`tests/test_bug_backflow.py` 零测试要求将无关顶层 base 的 `requirement.md`/`items.md`/`record.json` 纳入 `implementation_files`。

### 1.5 子案 E（#179）：`post_review_writes` 仅有契约与返回字段，封口门与进度探针未兑现

- `shared/closeout.md:60` 明文 `post_review_writes`「属锚后受控机器写面，不与 `review_scope.files` 原始 sha256 混比」；全仓 Python 仅 `_support/workflow_finish.py:1318` 写入该字段，无门读取。
- `_support/workflow_finish.py:185-192`：`_entry_drift` 在 `sha256` 不同时直接返回 `"content"`，**短路跳过 `git_mode` 检查**；`_scope_matches`（`:252-389`）在 `changed` 与 `still_missing` 分支均无豁免逻辑，将写回后的域 facts 判为 `scope_stale`（`:564-566`）。
- `_support/workflow_finish.py:548-587`（`check_task_review_passed`）：`:576` 先调 `reviewed_worktree_edits` 并在 `:577-581` 早退为 `review_worktree_stale`，**早于** `:582` 的 `change_set.worktree_staleness` 比对；且 `change_set.py:393-435` 的 `worktree_staleness.files[]` **不含 `git_mode`**，另有 `trees/excluded_prefixes/skipped_unsupported/computed_at`，`_staleness_diagnosis` 未算 `added`。
- **只读镜像分叉点**：`_support/workflow_progress.py:228-235`（`_scope_drift` 明文「与封口门 `_scope_matches` 同判据、同结论」）与 `:482, 487`（复用 `reviewed_worktree_edits`）。
- **既有真实哈希来源**：`_support/fact_writeback.py:2389-2390` 在 `apply-attempts.jsonl` 写盘后记录 `domains.<slug>.written_files_sha256[rel]`（盘上字节 sha256）；`_domain_artifacts_intact`（`:136-152`）已按该字段核验。
- **调用点核验**：`_validate_finish_gates`（`:1484-1510`）、`scripts/atlas_workflow.py:1730` 与 `:1778`（均在 `_change_task` 含 `requirement_root` 作用域内）。

### 1.6 子案 F（#180）：`_check_stage_inputs` 首轮跳过非 `merge_files` 的 `worktree == index` 检查

- `_support/fact_writeback.py:226-252`（`_check_stage_inputs`）：`:236` 在 `rel not in merge_files and rel not in preimages and not index_moved` 时直接 `continue`；`:245-249` 仅在 `rel in merge_files or reconcile` 时校验 `_index_content_matches`。
- 全部 `stage()` / `_stage_with_retry()` 调用点：
  1. `_support/fact_writeback.py:683`（`register_fact_snapshot` 走 `_stage_with_retry`；`:673` 已有显式 `(rows or _head_blob_sha256(root, rel))` 放行首次未跟踪 `requirement.md`）；
  2. `_support/fact_writeback.py:1555`（`sync_closed_changes_into_base --apply` 直调 `writeback.stage(..., merge_files=stage_files)`）；
  3. `_support/fact_writeback.py:2497`（`run_closeout_gate` 走 `_stage_with_retry`，`rels = applied_files + metadata_files + merge_stage_files`，含 `req_dir/requirement.md`）。
- `_support/fact_writeback.py:729-760`（`_stage_with_retry`）：首轮 `previous` 为空、`preimages` 取写前 worktree `before`，`retry_drift` 与 `index_moved` 恒 `False`，域 facts 文件不在 `merge_files` 内，直接跳过一致性检查并执行整文件 `_git_add`（`:299`），把他人未暂存 hunk 卷入共享 git index；同时失败路径（`:740-752`）会向 `apply-attempts.jsonl` 写 `stage_retry` (`pending: True`) 记录脏前像。
- **既有夹具约束**：`tests/test_fact_writeback.py:986-1002`（`test_gate_skips_incomplete_and_manual_global`）与 `:1165-1208`（`test_skipped_domain_blocks_advance_and_warn_exempt_NFA`）均在创建未跟踪 `requirement.md` 与 `demo-facts.md` 后直接调 `run_closeout_gate`；`:484`（`test_initial_snapshot_preserves_independently_staged_requirement`）已预期报错。
- `WriteLock` 只互斥 Atlas 进程，不互斥外部编辑器/`git add`。

### 1.7 子案 G（#181，DR1）：`_strip_ac_non_claims` 括号限制理由与实测相反

- **旧裁决锚（DR1）**：`DESIGN.md:713`（**D245**）/ `proposals/RFC-20261230-02-issues-163-167-pipeline-fixes.md` 子案 E（方案 E-1）、`tests/test_atlas_workflow.py:1340` 与 `:1343` 注释。
- **HEAD `5a5687b` 独立复现输出**（A/B 评审均独立复核一致）：
  ```text
  claimed=True exp=False | 回归基准为既有 AC-1，本次不切换会话、不新增参数。
  claimed=True exp=False | 以 AC-1 为回归基准，本次不调整超时。
  claimed=True exp=False | AC-1 仅作参考，不新增任何处理逻辑。
  claimed=True exp=True | AC-1 不切换会话，而是修改超时。
  claimed=True exp=True | AC-1 不新增参数，改为调整阈值。
  claimed=True exp=True | 本次修改 AC-1 的超时上限。
  ```
- **附带关联复核状态说明（本批零改动）**：`#181` 提及的 `RFC-20261230-134745` 两项（归档账本未自动暂存仅提醒、`atlas report` 默认探测 `git credential fill`）均明确不要求本条落刀，维持 `D241`/`D242` 裁决。

---

## 2. 决策与取舍（含最强反方与证伪条件）

### 2.1 子案 A（#175）：归档 `completed` 卡补充完整 `atlas change` 入口指引

- **修改**：`scripts/atlas_workflow.py:1553-1565` 中当 `st == "completed"` 时：
  - **安全解析 `<base>`**：仅当 `meta.get("requirement_root")` 为非空字符串、不含控制字符/换行/空白/shell 元字符、不以 `-` 开头、非绝对路径、不含 `..` 且 `(root / rel)` 非越界 symlink 并可通过 `relative_to(root).as_posix()` 复核时，尝试调 `requirement_lineage_base`（若原 base 已删除导致 `_valid_increment_dir` 返回 `False` 而原样返回 `changes/CHG-...`/`bugs/BUG-...`，或路径非法/抛错，一律安全回退 `<base>` 占位）。
  - **追加指引文案**（保留前半句「若因事实写回未完成需重试，请直接重跑 `atlas workflow finish --unit <ID>`」与 rc 2、`no_task_card`）：
    「；若本需求已收口且需追加变更，请勿用 `atlas workflow requirement` 新建平级初始需求，改用 `atlas change --unit CHG-YYYYMMDD-NN --requirement <base>#R-NN --report <path> --stage <prod|integration|test>`（将 `#R-NN` 换为实际条目 ID；缺陷改用 `--unit BUG-YYYYMMDD-NN --kind 缺陷` 或 `atlas bug`）在 `<base>/changes/`（或 `bugs/`）下建增量节点后再走 plan/dispatch/verify。」
    （若归档卡 `meta.get("solution")` 非空，可追加括注「跨仓子需求请回父仓走 `atlas solution requirement create`」。）
  - `st != "completed"` 或 `meta` 不可读时仅保留原 `finish` 重试指引。
- **最强反方**：文案变长是否稀释「重跑 `finish`」？——两类场景分别以「若因事实写回未完成需重试」与「若本需求已收口且需追加变更」开头，一眼分流。
- **证伪条件**：`tests/test_atlas_workflow.py:6324` 既有子串失效；指引命令漏任一必填参数；非 `completed` 卡出现 `atlas change`；脏 `requirement_root` 泄漏进命令行指引。

### 2.2 子案 B（#176）：正文首部重复 H1 与碰撞元数据行无损剥离

- **纯函数设计**：`_support/workflow_plan.py` 新增 `strip_leading_requirement_header(body: str, *, header_keys: frozenset[str] | set[str] = frozenset(("类型", "状态"))) -> tuple[str, list[tuple[str, str]]]`（返回剥离后的正文与 `[(标签, 原始行), ...]` 留痕列表）：
  1. 若正文首个非空行是围栏起始（```` ``` ```` / `~~~`），原样返回 `(body, [])`；
  2. 跳过前导空行后，若首行匹配单个 ATX H1（`^#[ \t]+\S`，不含 `##`），剥离该行并记 `("#", line)`（至多剥离 1 个 H1）；
  3. 跳过紧随 H1 的空行后，**扫描整个连续前导 `**key**：` 元数据段**（允许任意非碰撞 `**key**：` 行与碰撞行交错出现，遇第一行非空、非 `^\*\*([^*]+)\*\*[：:]` 的正文行即停，绝不扫正文深处）：
     - 若 `key in header_keys`（即 `{"类型", "状态"} | set(extra_fields or {})`）：
       - 对单行碰撞键（`类型`/`状态`/单行 `extra_fields`）：剔除该行并记 `(key, line)`；
       - 对多行键 **`fact_snapshot`**：仅当其出现在 `header_keys` 中（固定头确实渲染了新 `fact_snapshot`）才连同紧随其后的连续非空、非围栏起始、非标题、非 `**key**：` 且形态含 `sha256:` 或 `：` 的快照映射行一并剔除并留痕（遇空行/围栏/标题/普通正文即停；若不在 `header_keys` 则原地保留整段零丢失！）；
     - 若 `key not in header_keys`：**原地保留**，不丢任何草稿元数据，继续扫描下一行以免漏剥排在后面的 `**状态**`！
  4. 保留正文其余所有行与缩进。
- **调用方与兼容策略**：
  - `render_requirement_doc`（`_support/workflow_plan.py:1346`）：保持纯函数（不写 stderr），内部调用 `strip_leading_requirement_header`；
  - `cmd_requirement`（`scripts/atlas_workflow.py:290`）：读 `--from-file` 改用 `encoding="utf-8-sig"`（兼容 UTF-8 BOM）；`create_requirement_root` 返回值附 `stripped_header`（仅非空时 CLI 在 **stderr** 打 `INFO（首部归一化）: 已剥离正文前导重复行：…`，含被剥离的原始键/值或旧 H1；`--json` stdout 维持固定 5 键零变化）；
  - `_support/solution.py:4234,4270,4323,4328`：预览比对（`_classify_requirement_target`）与实际落盘共用 `render_requirement_doc`，两侧字节恒一致；
  - `scripts/atlas_workflow.py:1042`（`cmd_migrate_legacy`）：说明兼容影响——存量已迁落点若原 `prd.md §1` 以 `# 标题` 或 `**状态**：` 开头，重跑 `migrate-legacy --apply` 的 `doc_ok` 逐字节对比会判「不一致」而保守拒覆写（需人工核对旧迁移稿，不静默放行覆盖）；新建/未迁落点自动去重。
- **最强反方**：为何不顺手把草稿里非碰撞键（如 `**affected_domains**`）提升进固定头？——会改变候选草稿的字段解析语义，本批最小 diff 不越界，列入 §5.2 供单拍决定。
- **证伪条件**：非首部或围栏内的 `#`/`**状态**：` 被删；交错非碰撞键后的 `**状态**：` 漏剥；`fact_snapshot` 留孤立续行；UTF-8 BOM 下 `# 标题` 漏剥；无头纯正文输出字节变化。

### 2.3 子案 C（#177）：Markdown 非权威散文跳过 `ac`/`error` 新增误报 + 子节点 `<base>/work/**` 排除

- **三处联动**：
  1. `_identifiers`（`_support/bug_backflow.py:750-753`）：`is_markdown` 时由 `kind == "api"` 扩为 `kind in ("api", "ac")`（保留 `error`/`testid`/`e2e`/`field`/`field_value`——守住 M431/C_H1/M439/M440）。
  2. `analyze_impact` 的 `added` 未命中分支（`_support/bug_backflow.py:949-955`）：对 `token_kind in ("ac", "error")`，若 `all(Path(src).suffix.lower() in MARKDOWN_DOC_SUFFIXES for src, _ in locations)`，跳过生成 `代码新增行为标识符 {token}，文档/AC/E2E 无对应`（若 `locations` 混含任一代码文件仍阻断；来自 `.md` 的 `removed` 与 `confirmed` 完全不变）。
  3. `other_increment_doc_excludes`（`_support/bug_backflow.py:398-427`）：当 `requirement_lineage_base(req_res) != req_res`（即当前为变更/缺陷子节点；顶层 base 自身已由 `fingerprint_excludes` 整棵排除 `req_rel` 含其 `work/`）且路径落在 `{base_rel}/work/` 下时加入 `excluded`（绝不触碰其它顶层 base 的 `work/`，守住 M388a/M444）。
- **注记**：若某个不含任何代码/文档匹配的非 `<base>/work/` 散文文件（如 `docs/notes.md`）是**唯一**暂存文件，跳过 `added` 冲突后仍会触发 `_support/bug_backflow.py:996-1000` 的 `if not impacts` 兜底提示「改动未命中 spec paths 或文档标识符，无法证明无偏移」——该兜底并非 `ac`/`error` 误报，维持不变。
- **证伪条件**：M388a / M431 / C_H1 / M439 / M440 / M444 任一转红；代码文件新增 `ERR_DEMO_999` 未阻断；子节点暂存 `<base>/work/notes.md` 未被排除。

### 2.4 子案 D（#178）：排除非本节点顶层 base 权威元数据文件（守住 `product/facts/**` 与 M444）

- **D-1（推荐，最小安全）**：在 `_support/bug_backflow.py::other_increment_doc_excludes`（`:398-427`）新增匹配：
  - 正则：`rf"^{re.escape(req_base_rel)}/(?P<slug>[^/]+)/(?:{REQUIREMENT_DOC_FILE}|{REQUIREMENT_ROOT_ITEMS_FILE}|{RECORD_FILE})$"`；
  - `slug == "archive"` 防御性跳过（正则只匹配一层目录）；解析 `node_dir = (root_res / req_base_rel / slug).resolve()`；**统一判据 = `node_dir != req_res`**——其它顶层 base 与 legacy `base/record.json` 均被排除出 `source.sha256`（本节点自身 `requirement.md`/`items.md`/`record.json` 绝不误排，由 `artifact_paths` 管理；本节点 `lineage_base` 的 `requirement.md`/`items.md` 已由 `lineage_base_doc_excludes` 排除；仓外 symlink 解析后亦不等于 `req_res` 被提前排除，与 `owned_source_snapshot` 一致）。
  - **明确不排除**：`product/facts/**`（守 M431/C_H1/M440 与人工改事实文档的过期敏感性）及其它顶层 base 的 `work/**`（守 M388a/M444）。
- **D-2（备选，破坏性较大，不推荐）**：将 `product/requirements/**` 与/或 `product/facts/**` 全数排除出 `source.sha256`（须迁移 M431/C_H1/M440/M444）。
- **证伪条件**：暂存无关顶层 base 的 `requirement.md`/`items.md`/`record.json` 或 legacy `base/record.json` 仍令本节点 `source.sha256` 漂移；顶层 base 自身文件被 `other_increment_doc_excludes` 误排；M388a/M431/C_H1/M440/M444 任一转红。

### 2.5 子案 E（#179）：`_scope_matches` + `check_task_review_passed` + `workflow_progress.py` 独立字节与模式核验

- **E-1（推荐，最小安全，严守字节与权限位安全）**：
  1. **Hardened `attempt_written_file_hashes(root: Path, req_root_rel: str) -> dict[str, str]`**（`_support/fact_writeback.py`）：
     - 复用 `current_attempt(req_dir)`（仅取未 superseded 最新 attempt）；
     - 仅收录 `domain.get("status") == "applied"` 且值严格匹配 `^[0-9a-f]{64}$` 的条目；
     - 若同一 `rel`（如 `product/facts/README.md`）在多域中出现**不一致**哈希，**剔除该 `rel`（fail-closed）**；布局异常返回 `{}`。
  2. **独立 `_matches_post_write(root, rel, entry, recorded_item, scope, allowed_post_writes)`**（`_support/workflow_finish.py`，**绝不**依赖 `_entry_drift` 避免 content 变化短路跳过 `git_mode`；`recorded_item is None` 时保守返回 `False`）：
     - 查 `expected = (allowed_post_writes or {}).get(rel)`，空即 False；
     - 拒绝 `scope.get("hash_source") == "commit"`（仅放行 `"worktree"` / `"index"`）；
     - 若 `trees` 非空，用 `scope_core.split_tree_path(rel, trees)` 解析真实 `tree_abs` 与 `tree_rel`（若 `tree_root != "."`，保守返回 False，与 `TASK_CARD_PREFIX` 口径一致）；
     - 目标路径 `(root / rel)` 须 `is_file() and not is_symlink()`；
     - `entry.get("hash_mode") == scope_core.HASH_SHA256`（拒 `absent`/`size_mtime`/symlink）；
     - **显式核对 `git_mode`**：若 `scope_core.GIT_MODE_KEY in recorded_item`，校验 `entry.get(GIT_MODE_KEY)`（及 `hash_source == "worktree"` 下的索引模式 `_index_mode_drift`）与 `recorded_item[GIT_MODE_KEY]` 完全一致，杜绝「改内容同时改权限位」绕过 `mode_changed`；
     - 内容哈希匹配：`entry.get("sha256") == expected`；若不相等且 `hash_source == "index"`（CRLF clean filter 场景），仅当 `_index_content_matches` 为 True **且**盘上 raw 字节 sha256 严格等于 `expected` 时方判一致。
  3. **`_scope_matches(..., allowed_extra=None, allowed_post_writes=None)`**：
     - 在 `set(recorded) & set(staged)` 与 `still_missing` 两个分支均接入 `_matches_post_write`（`still_missing` 放行前仍须通过显式 `git_mode` 与 `HASH_SHA256` 校验，不得放行取消暂存/删除的文件）；不匹配照旧入 `changed` 判 `scope_stale`。
  4. **`check_task_review_passed(root, unit, *, bug_artifacts=None, allowed_post_writes=None)`**（`_support/workflow_finish.py:548-587`）：
     - 透传 `allowed_post_writes` 至 `_scope_matches`；
     - 在 `:576` 调 `reviewed_worktree_edits(root, stale, trees=trees)` **之后**、早退（`:577-581`）**之前**，剔除能通过 `_matches_post_write`（含模式未漂移）校验的 `edited` 条目；
     - 在 `:582-586` 比较 `stale` vs `current`（`change_set.worktree_staleness`）：仅当 `stale.get("trees") == current.get("trees")`、`excluded_prefixes` 无漂移、`current["skipped_unsupported"]` 无新增条目，且 `changed`（内容不同）、`dropped`（`old - cur`）、`added`（`cur - old`）**全部**路径均在 `allowed_post_writes` 内、`cur_entry["hash_mode"] == "sha256"`、`cur_entry["sha256"] == allowed_post_writes[p]`（或盘上 raw + `_index_content_matches` 严格等于）且索引 `git_mode` 未漂移时，方视作受控锚后写回放行；否则照旧报 `review_worktree_stale`。
  5. **只读镜像 `_support/workflow_progress.py` 对齐**：
     - `_scope_drift`（`:228-231`）与 `:487` `reviewed_worktree_edits` 沿 `declared_review_extras` 先例经 `workflow_finish._attempt_written_hashes(root, task)` 注入同一份只读哈希（不新增白名单外 git 子进程：仅按盘上/blob 纯字节 sha256 对账，CRLF clean filter 差异或索引模式读不到处写入 `notes` 标注「未证实」，由 `finish` 终判），保持与 `_scope_matches` 同口径承诺并同步 `shared/gates.md:55`。
  6. **交互边界说明**：`validate_backflow`（`_support/workflow_finish.py:1475-1495`、`bug_backflow.py:1519`）先于 `check_task_review_passed` 运行；若某 facts 文件既是回推 `record["documents"]` 产物又被 `run_closeout_gate` 写回，本子案不放宽 `validate_backflow`（仍会报 `bug_backflow_stale`，属另一职责面）。`merged_files` 不在 `domains.*.written_files_sha256` 内，本批不扩绑定（§5.4 可注）。
- **E-2（备选，改动大）**：域 facts 写回前移至 `verify` 审前重锚（与 `D246` D-2a 方向相反）。
- **证伪条件**：锚后写回并暂存重跑 `finish`/`verify`/`progress` 仍误报 `scope_stale` 或 `review_worktree_stale`；写回后改 1 字节居然放行；写回同时 `chmod +x`（改 `git_mode`）居然放行；跨域哈希冲突时仍放行。

### 2.6 子案 F（#180）：`_check_stage_inputs` 与 `register_fact_snapshot:673` 同源收紧（fail-closed）

- **F-1a（推荐，最小安全且兼容既有未跟踪夹具与 `:673`）**：修改 `_support/fact_writeback.py:226-252`（`_check_stage_inputs`）：
  1. 对 `rels` 中每一路径先校验非 symlink、非目录/特殊文件：取 `path = root / rel`；若 `path not in self.changes` 且（`path.is_symlink()` 或（`path.exists()` 且 `not path.is_file()`）），直接加入 `dirty` 报错（防止 `is_file()` 跟随 symlink 或对断链/目录退回 `None` 匹配空索引）；
  2. 移除 `:236` 的笼统 `continue`，改为**仅当** `not (rel in merge_files or reconcile or current_index or _head_blob_sha256(root, rel))` 时跳过（实现期顺手确认 `_head_blob_sha256` 使用 `HEAD:./{rel}` 避免 `cwd != repo_toplevel` 子目录误判；即：完全未跟踪、不在 HEAD、非 `merge_files`、非重试对账的全新文件——与 `register_fact_snapshot:673` 逐字同源，保住 `tests/test_fact_writeback.py:986-1002` 与 `:1165-1208` 既有未跟踪夹具！）；
  3. 其余一切情况（含首轮 `run_closeout_gate` 触达的已跟踪/已暂存/`git rm --cached` 域 facts 文件与 `metadata_files`）**全部**校验 `_index_content_matches(root, rel, current_index, before)`（且 `reconcile and not current_index` 继续拦重试丢失索引），不一致即 fail-closed 报错并回滚机器写入。
  4. **`_stage_with_retry` 重试闭环说明**：首轮因他人未暂存 hunk 被拒时，`:740-752` 会写 `stage_retry` (`pending: True`) 记录脏前像；用户随后还原工作区使其与索引一致（或显式暂存该 hunk）后重试，`retry_drift=True` → `reconcile=True` → `_index_content_matches(root, rel, current_index, restored_before)` 为 **`True`**，重试可顺利通过并写 `pending: False`（M455 实测闭环）。
- **F-1b（备选，更严）**：连首次未跟踪非空文件也拒收（须同步收紧 `register_fact_snapshot:673` 并迁移 `test_fact_writeback.py:986-1002, 1165-1208` 夹具）。
- **F-2（备选，复杂度高）**：`git update-index --cacheinfo` 基于 index blob 施加机器增量做精确 hunk 暂存。
- **证伪条件**：已跟踪域 facts 含他人未暂存 hunk 时 `_stage_with_retry` 仍将他人 hunk 写入 `git show :<rel>`；拒收后用户还原工作区重试卡死；symlink/目录绕过检查；机器新建文件被误拦；`:986-1002` / `:1165-1208` / `:484` 既有测试转红。

### 2.7 子案 G（#181，DR1 修订 `D245` 子案 E）：全窗口多字否定动词剥离

- **G-1（推荐）**：
  - `_support/workflow_plan.py:599-612`：删除 `_AC_PAREN_RE` 包裹层，改为 `_AC_NEGATED_CLAIM_RE.sub("", stripped)`；同步更新注释与 `_ac_claim_skips` docstring（注明两项已知边界：① 单字动词如「不调」不在 `_AC_NEGATED_CLAIM_RE` 内，维持保守认领；② 罕见双重否定如「保持现状，但不代表不修改超时」可能跳过，`skipped_acs` 是人工必须过目的复核面）。
  - 更新 `tests/test_atlas_workflow.py:1340`（`[]` → `["AC-ITEM-001"]`）及 `:1343` M443 注释（「括号内否定剥离」→「全窗口多字否定剥离」），**新增 4 条回归**（非括号参照否定 2 条 + 「不 A 而 B」真认领反例 2 条）。
  - 同步 `rings/facts/reference.md:541` 与 `shared/gates.md:166` M443 描述；在 `DESIGN.md` 新增 **`D247`** 记录对 `D245` 子案 E「括号限定语内」条目的 DR1 修订（可选按 §5.6 在 `D245` 行内不增减行补一句 `(子案 E 括号收窄由 D247 修订)`）。
- **证伪条件**：任意「不 A 而 B」真认领反例被误跳过；上述 3 条参照否定句仍返回 `claimed=True`。

---

## 3. 改动面清单

| 子案 | 文件 | 改动内容 | 风险 |
|---|---|---|---|
| A (#175) | `scripts/atlas_workflow.py:1546-1565` | `st == "completed"` 安全解析 `<base>` 并追加带 `--report`/`--stage` 的 `atlas change` 指引（跨仓卡可选括注；保留原 `finish` 重试指引与 rc 2） | 低 |
| B (#176) | `_support/workflow_plan.py:1346-1365,1479`、`scripts/atlas_workflow.py:284-320` | 新增 `strip_leading_requirement_header`（围栏守卫、单 H1、连续前导元数据段交错保留非碰撞键、`fact_snapshot` 多行整段规则）；`--from-file` 用 `utf-8-sig` 并在 stderr 打印剥离键值 INFO | 低 |
| C (#177) | `_support/bug_backflow.py:398-427,750-753,949-955` | `_identifiers` Markdown 跳过 `ac`；`analyze_impact` `added` 未命中分支全 Markdown 来源跳过 `ac`/`error`；`other_increment_doc_excludes` 排除子节点 `<base>/work/**` | 中 |
| D (#178) | `_support/bug_backflow.py:398-427` | `other_increment_doc_excludes` 新增 `node_dir != req_res` 顶层权威文件（`requirement.md`/`items.md`/`record.json`）排除（守 `product/facts/**` 与 M388a/M444） | 中 |
| E (#179) | `_support/fact_writeback.py`、`_support/workflow_finish.py:252-389,392,548-587,1484-1510`、`_support/workflow_progress.py:228-235,482,487`、`scripts/atlas_workflow.py:1730,1778` | hardened `attempt_written_file_hashes`；独立 `_matches_post_write`（含 `git_mode`/CRLF/symlink/多树）；`reviewed_worktree_edits` 与 `worktree_staleness` 三集合差集；`workflow_progress.py` 同口径对齐 | 中 |
| F (#180) | `_support/fact_writeback.py:226-252` | `_check_stage_inputs` 拒 symlink/非普通文件，并对 `merge_files or reconcile or current_index or _head_blob_sha256` 强制校验 `_index_content_matches(..., before)`（覆盖 `:683`/`:1555`/`:2497` 三调用点） | 中 |
| G (#181) | `_support/workflow_plan.py:599-615`、`tests/test_atlas_workflow.py:1340,1343`、`rings/facts/reference.md:541` | 撤销 `_AC_PAREN_RE` 包裹改全窗口多字否定剥离；修正 `:1340` 预期、更新 `:1343` 注释并新增 4 条回归 | 低 |
| 契约/台账/测试 | `shared/closeout.md:60`、`shared/gates.md:55`（子案 E）、`:69`（子案 C/D）、`:93`（子案 F）、`:166`（子案 G）、`DESIGN.md`（预分配 **`D247`**）、`docs/map/*`、根 `CHANGELOG.md`（注：`docs/guide/changelog.md` 为 `release.py` 生成物，不手改）、`tests/test_atlas_workflow.py`、`tests/test_bug_backflow.py`、`tests/test_fact_writeback.py`、installer golden（**独立提交重录**） | 变异钉 **`M450–M456`** + `sync_artifacts.py` 三层联动 | 低 |

**明确不碰**：`shared/global-rules.md`、`DESIGN.md` 既有行（含 `D241`/`D242`/`D246`；`D245` 是否行内补注见 §5.6）、`tests/test_bug_backflow.py` 既有 **M388a / M388b / M431 / C_H1 / M439 / M440 / M444**、`tests/test_fact_writeback.py:484, 986-1002, 1165-1208`、`tests/test_atlas_workflow.py:6324`、`_support/workflow_verify.py`、`scripts/atlas_report.py`、`archive_index_reminder` 与 `docs/guide/changelog.md`。

---

## 4. 验收断言与预分配变异钉（`M450–M456`）

1. **M450（子案 A / #175，`tests/test_atlas_workflow.py`）**：
   - 断言：对 `status="completed"` 归档卡跑 `verify --unit <ID>` rc=2，stderr 含 `"已归档于"`、`"atlas workflow finish --unit"` 与完整 `"atlas change --unit CHG-YYYYMMDD-NN --requirement"`、`"--report"`、`"--stage"`（脏 `requirement_root` 与已删 base 均回退 `<base>`）；对非 `completed` 归档卡断言 `"atlas change" not in vp.stderr`。
   - 变异注入：去掉 `st == "completed"` 增量指引分支 ⇒ 红。
2. **M451（子案 B / #176，`tests/test_atlas_workflow.py`）**：
   - 断言：含 UTF-8 BOM + `# 标题` + `**类型**` + `**affected_domains**：auth` + 交错在后的 `**状态**：已确认` 的草稿经 `--from-file` 传入后，产出仅 1 个 H1、1 行 `**状态**：候选`、1 行 `**类型**：初始需求`，保留 `**affected_domains**：auth`，stderr 含被剥离键值 INFO，`--json` stdout 为合法 5 键 JSON；正文深处与围栏代码块内 `#`/`**状态**：` 保留；多行 `fact_snapshot` 碰撞时不留孤立续行；`solution.py` 预览/落盘一致。
   - 变异注入：摘掉 `strip_leading_requirement_header` 调用 ⇒ 双 H1 / 双状态红。
3. **M452（子案 C / #177，`tests/test_bug_backflow.py`）**：
   - 断言：分开测两处分支——① 子节点暂存 `<base>/work/notes.md` 被排除且零冲突（同时验证顶层 base 自身不因新分支改变）；② 含额外普通代码文件同时暂存 `docs/notes.md`（含 `AC-DEMO-999` 与 `ERR_DEMO_999`）时，`_identifiers` 对 `.md` 不含 `ac` 且 `analyze_impact` 不产生 `AC-DEMO-999` 或 `ERR_DEMO_999` 的「代码新增行为标识符」冲突；代码文件（`.py`）新增 `ERR_DEMO_999` 仍阻断；M388a/M431/C_H1/M439/M440/M444 GREEN。
   - 变异注入：分别摘掉 `ac` 跳过、`error` 全 Markdown 跳过或子节点 `<base>/work/` 排除 ⇒ 红。
4. **M453（子案 D / #178，`tests/test_bug_backflow.py`）**：
   - 断言：节点 A 已签 `resolved` 后暂存无关顶层 base B 的 `requirement.md`/`items.md`/`record.json` 及 legacy `base/record.json`，节点 A 的 `source.sha256` 不变、`merge_conflicts` 保持 `resolved`；顶层 base 自身不误排自身文件；暂存 `product/facts/*.md` 仍改变 `source.sha256`；暂存 `bug-login-2/work/notes.md` 仍留在 `implementation_files`。
   - 变异注入：摘掉 `other_increment_doc_excludes` 的顶层 base 权威文件匹配 ⇒ 红。
5. **M454（子案 E / #179，`tests/test_fact_writeback.py`）**：
   - 断言：域 facts 在 `review_scope.files` 与 `worktree_staleness` 内，经 `run_closeout_gate` 写回并暂存后，`_scope_matches`、`check_task_review_passed` 与 `workflow_progress._scope_drift` 均通过（含 CRLF `hash_source="index"` 场景）；写回后手工改 1 字节并暂存 ⇒ `scope_stale`；写回后同时改文件模式（`chmod +x` 并 `git add`）⇒ 即使内容等于 `written_files_sha256` 仍判 `mode_changed`/`scope_stale`；跨域写回同一文件哈希不一致 ⇒ `attempt_written_file_hashes` 剔除该路径（fail-closed）。
   - 变异注入：摘掉 `_matches_post_write` ⇒ 写回后红；摘掉显式 `git_mode` 检查 ⇒ 权限篡改负断言红。
6. **M455（子案 F / #180，`tests/test_fact_writeback.py`）**：
   - 断言：已跟踪域 facts 工作区含他人未暂存 hunk 时，`_stage_with_retry` fail-closed 报错、`git show :<facts_rel>` 不含他人 hunk、工作区保留他人改动且机器写入回滚；**闭环断言**：用户还原工作区与索引一致后重试成功且 `stage_retry` 置 `pending: False`；覆盖 `:1555` `sync_closed_changes_into_base` 脏文件拒收、symlink/目录拒收、机器新建文件正常暂存，以及 `:986-1002` / `:1165-1208` / `:484` 既有测试 GREEN。
   - 变异注入：恢复 `_check_stage_inputs` 首轮跳过 ⇒ 他人 hunk 卷入 index 红。
7. **M456（子案 G / #181，`tests/test_atlas_workflow.py`）**：
   - 断言：3 条非括号参照否定句（含 `AC-ITEM-001 仅作参考，不新增任何处理逻辑`）全部跳过；2 条「不 A 而 B」真认领反例全部认领；M443 其余用例 GREEN。
   - 变异注入：恢复 `_AC_PAREN_RE` 包裹 ⇒ 括号外参照否定句误认领红。
8. **总验证与收口**：落刀批末运行 `sync_artifacts.py` + 快检三件套（`test_platform_skips.py`、`test_map_anchors.py`、`test_canonical_consistency.py`）+ `ATLAS_TEST_ENV=macos` 全量 + `atlas_check.py --fast` + `test_install_selfcheck.py` + 空目录探针 + 干净 worktree 重录 installer golden（独立提交）+ 根 `CHANGELOG.md` `[Unreleased]`。

---

## 5. 待维护者拍板点

1. **七子案（A–G）是否全部落刀**（推荐：**全落**，可单拍剔除任意子案）。
2. **子案 B（#176）对草稿首部非碰撞元数据键（如 `**affected_domains**`）的处置**：
   - （推荐）仅剥离单个前导 H1 与固定头碰撞键（交错保留非碰撞键不丢数据；`fact_snapshot` 多行整段仅在碰撞时剥离）；
   - 备选：同时将非碰撞元数据键提升进固定头（改变候选稿创建语义，需扩测）。
3. **子案 D（#178）的排除边界**：
   - （推荐）**D-1** 仅排除非本节点（`node_dir != req_res`）的顶层权威文件（`requirement.md`/`items.md`/`record.json`）+ 子案 C 子节点 `<base>/work/**`，守住 `product/facts/**`（M431/C_H1/M440）与 M388a/M444；
   - 备选：**D-2** 将 `product/requirements/**` 与/或 `product/facts/**` 全数排除出 `source.sha256`（破坏性：须迁移 M431/C_H1/M440/M444）。
4. **子案 E（#179）的治本策略**：
   - （推荐）**E-1** 在 `_scope_matches`、`check_task_review_passed` 与 `workflow_progress.py` 中逐字节+模式绑定 `attempt.written_files_sha256`（仅 domain 写回文件，延续 `D246` D-2a）；
   - 备选：**E-2** 将域 facts 写回前移至 `verify` 审前重锚。
5. **子案 F（#180）的暂存策略**：
   - （推荐）**F-1a** 与 `register_fact_snapshot:673` 同源，拒 symlink/非普通文件并对 `merge_files or reconcile or current_index or _head_blob_sha256` 强制校验 `worktree == index`（保住两既有未跟踪夹具）；
   - 备选：**F-1b** 连首次未跟踪非空文件也拒收（同步改 `:673` 与 `:986-1002`/`:1165-1208`）；**F-2** `git update-index --cacheinfo` 精确 hunk 暂存。
6. **子案 G（#181）推翻 `D245` 子案 E「括号限定语内」收窄（DR1）**：
   - （推荐）**G-1** 确认推翻该收窄条，撤销 `_AC_PAREN_RE` 包裹、修正 `tests/test_atlas_workflow.py:1340` 预期，并在 `DESIGN.md` 新增 `D247`（同时在 `D245` 行内不增减行补注 `（子案 E 括号收窄由 D247 修订）`）。
