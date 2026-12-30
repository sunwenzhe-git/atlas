# REVIEW-20261229-01-a · A 路独立评审报告（RFC-20261229-01 r1）

- **评审对象**：proposals/RFC-20261229-01-multi-card-ownership-and-increment-entry.md（r1）
- **冻结哈希**：`dd8bf3da1c52b272`（`shasum -a 256` 实测完整值 `dd8bf3da1c52b2725925eeaae7ea42aa52241a0dec536478236c189b71831054`）
- **关联 issue**：sunwenzhe-git/atlas#152 #153 #154 #155
- **评审视角**：A 路（正确性 / 不变式 / 边界 / 安全性，fresh-context 只读）
- **结论**：需重大调整
- **统计**：Critical 3 / Major 7 / Minor 4
- **落盘说明**：评审人只读、不写文件，本文件由主会话按评审回复原文代为落盘，正文零改动。

## 独立复述

### 这份方案提议做什么

本 RFC 针对 issue #152–#155 复现确认的六个缺陷提出六个修补子案（自称不推翻既有裁决）：A 在 finish 封口门 `_scope_matches`（及 progress 同步分类）中把 `.atlas/tasks/**`（含归档卡面）作为流程产物排除出 `extra_other` 放行，指针段补「其它卡产品代码也要一并暂存」说明，明确不做按卡隔离门禁；B 新增 `owned_source_snapshot` helper，在回推快照中只排除被其它关联任务卡 `paths` 明确认领的路径（无主路径保留、本卡无 `paths` 或无关联卡不过滤），排除项打 stderr WARN 与 CLI `out_of_scope_staged`，六个调用点统一替换；C 将本轮 `analyze_impact` 未再产出的旧 `open` 冲突标记为新状态 `obsolete`（条目与 reason 保留），并同步 schema/枚举允许 ready/applied 态为 `resolved` 或 `obsolete`；D 域归属优先取机器行 `affected_domains`，缺省时按 AC 定义所在域文件反推真实 slug 并 WARN（删 `_infer_domains`），`_mentioned_acs` 逐行跳过命中否定词表的行（WARN），并新增可选机器行 `**认领 AC**：` 无条件认领（限 `known_acs` 内）；E 对齐 `--unit` 文案、在 `--unit` 解析为既有 base 且带 `--requirement` 时报错引导（防呆），并为 kind 前缀不匹配补提示；F 让 plan `--requirement` 支持 `<base>/<container>/<ID>` 与 `archive/<YYYY-MM>/<ID>` 等相对 requirements 根的逻辑形态，并在布局校验失败时回落逻辑形态解析、调整报错后缀。验收以四组证伪条件（Red First 单测 + 四段变异 M 钉 + 留出验证）与全量门检查为准，明确不做按卡隔离门禁与单卡 AC 来源整体收敛到 `items.md`。

### 按这份文档，现有系统如何工作

按文档描述的现状：finish 封口门 `_scope_matches` 要求暂存面减去实审集后的 `extra` 不得含非审查产物前缀且不在 `allowed_extra` 的路径（`extra_other`），`.atlas/tasks/**` 不在审查产物前缀内，因此卡面一旦进暂存面（含 finish 归档 `_reindex_archived_card` 迁移后的归档路径）即报 `scope_stale`，而新鲜度门拦截未暂存的另一卡代码、放行 `.atlas/` 豁免路径。回推侧 `atlas_bug.py` 快照只传 `exclude_prefixes`（排除 `.atlas/tasks/` 与本节点前缀），不按任务卡归属过滤 `implementation_files`，会把暂存区里其它卡文件的新增标识符写成本节点 `requirement.md` 的 `open` 冲突；重跑时 `impact` 整体替换而 `conflicts` 以旧列表起底只覆盖不删除，导致撤出的假冲突仍保持 `open` 并触发「决策未覆盖全部 conflict」，且 `CONFLICT_STATUSES` 与 schema 只允许 `open`/`resolved`。plan 侧 `_mentioned_acs` 纯按 token 匹配正文中的 AC 编号（含「语义不变」行）认领 AC，`_infer_domains` 直接取 AC 编号第二段小写当 `affected_domains` 落 task.json，忽略机器行 `read_requirement_fields` 的 `affected_domains`（后者只用于缺字段 WARN 与 JSON 摘要）。`atlas bug/change` 的 `--unit` 传已有 base slug 且带 `--requirement` 时会解析到父 base 走既有落点分支并静默忽略 `--requirement/--report/--stage`（对 `atlas change` 报类型错），裸 slug 必须符合 `BUG-/CHG-YYYYMMDD-NN` 或 `<base>/<container>/<ID>`；plan `--requirement` 只认实体路径、裸 slug、裸节点 ID 与项目根相对路径，不认 `demo-req/bugs/BUG-…` 这种相对 requirements 根的两段形态，且 path_like 与布局校验失败直接 die、含 `/` 解析失败统一挂「需求直填文本已退役」误导后缀。

## 审查范围

- scope_mode: proposal
- 实施就绪度：不在本次范围
- 协议执行：第一阶段仅读目标 RFC 并先完成上述两段复述，之后才读取四个 issue 原文、`RFC-20261223-05`、`RFC-20261221-01` §2、`duty-review/QUEUE.md`、复现脚本与相关源码/测试。
- 复核方式：只读源码比对、运行既有只读复现脚本，以及在 `/tmp` 临时宿主中通过 `python -B`（`PYTHONDONTWRITEBYTECODE=1`）执行内联复现探针；未修改、创建或删除任何仓内文件。复核末期 `git status` 中出现的 `duty-review/QUEUE.md` 修改与 `REVIEW-20261229-01-b-*.md` 新文件均为并行会话产物，本评审未读取、未触碰。
- 分级口径：严格采用 `shared/independent-review.md:27-29` 三档定义。

## Findings 汇总

| 编号 | 级别 | 核心问题 | 证据（file:line / 命令输出） | 建议处置 |
|---|---|---|---|---|
| A-C1 | Critical | **子案 C 漏改状态落盘转换点 `_apply_transaction`：带 `obsolete` 的 record 一进入签字/确认事务必被回滚，且 RFC 计划的 C 测试全部只测合并态/schema、测不到事务，构成「计划断言绿而 #153-2 解封行为不存在」。** `_apply_transaction` 末尾无差别把所有冲突改写为 `resolved`，不区分 `obsolete`；随后 `validate_record` 对没有 decision 的 `resolved` 条目报错，事务整体回滚。触发条件 = 任意旧 `open` 被 C 标为 `obsolete` 后，用户用 `--decision-file` 签剩余 open（或对剩余 confirmed 文档确认）推进回推。已检查上游守卫：`_decision_replacements` 的 `open_ids - covered` 能通过，但它拦不住后面的落盘改写；RFC §3 C 列的三个测试与 schema 守恒断言在事务前即完成断言。 | 代码：`_support/bug_backflow.py:974-985`（`:985` `record["conflicts"] = [{**item, "status": "resolved"} for item in record["conflicts"]]`）、`:992` 与 `:1012-1015`（两次 `write_record`）、`_support/bug_record.py:543-546`（`resolved` 不在 `resolved_by_decisions` 即报 `缺 decision`）、`:691-699`（`write_record` 校验失败抛 `BugRecordError`）。RFC 侧 `proposals/RFC-20261229-01-...md:137`、`:191`、`:199` 均未列 `_apply_transaction`。临时宿主实测（在内存把 `CONFLICT_STATUSES` 扩为含 `obsolete`，忠实复刻 `atlas_bug.py:511-591` 加 C 合并规则，调用真实 `_decision_replacements` 与 `_apply_transaction`）：S1 首跑 3 open → 撤出 `server/other.py` 重跑后 `{'open': 2, 'obsolete': 1}` → 签剩余 2 条决策时输出 `S1 decision-apply RAISED: BugRecordError resolved conflict 'conflict-657544145c84' 缺 decision`，`S1 persisted status after attempt: needs_decision`。 | 子案 C 落盘前必须把 `_support/bug_backflow.py:985` 纳入同一状态机定义：仅将 `status == "open"`（或显式非 `obsolete`）的条目推进为 `resolved`，保留 `obsolete`（同时核对 `:974-982` 与 `:986` 对该条目的处理）。验收测试必须补一条走完整 `--decision-file` 落盘到 `applied` 且 `validate_backflow` 通过的端到端用例，并在证伪条件 #3 中增加「obsolete 之后完成签字事务」分支（回退层：子案 C 状态机与事务段）。 |
| A-C2 | Critical | **子案 C 的 `obsolete` 判据基准错误：`obsolete` 依据的是 `analyze_impact` 对 `analysis_source` 的产出，而 `analysis_source` 排除了 `decision_paths`（签字文档路径）。在 `--decision-file` 那一跑，只要某暂存资产/spec 文档路径出现在任一 decision 项里，该文档 diff 就从分析快照消失，由它引发但本轮未给决策的其它真 open 冲突不再产出，被 C 误标 `obsolete` 后豁免签字，直接落 `applied` 且回推验证零 findings——真冲突未消解的假绿通道，推翻「所有 open 必须覆盖零削弱」。** 触发条件具体可复现：暂存文档 D（如 `product/facts/auth-facts.md`）与代码同时暂存，D 的 diff 引发多条 open 冲突；决策文件给其中一部分冲突的 decision 项 `path` 指向 D。上游守卫核对：`decision_paths` 在 `_decision_replacements`/`is_allowed_document_path` 校验之前收集（`atlas_bug.py:507-510`），而即使全部 decision 项合法，`is_allowed_document_path` 也放行 `assets_root`（`product/facts/` 等）与 `.atlas/spec`；`RFC-20261223-05` 用 `analysis_source` 排除 `decision_paths` 本是为决策基线服务，原先用 `open_ids` 硬校验所以安全，C 把「不在本轮产出集」当成「已失效」就打开了豁免缺口。证伪条件 #3（撤出文件、无决策重跑）在结构上测不到这一支。 | 代码：`scripts/atlas_bug.py:507-514`（`analysis_artifacts = existing_artifacts \| decision_paths`，`analysis_source = source_snapshot(..., analysis_artifacts, ...)`）、`:521-529` 合并、`:170-174`（`open_ids` 只数 `open`）、`:543-547`（`decision_baseline` 反而不含 `decision_paths`）；`_support/bug_backflow.py:480-481`（`entry["path"] in artifact_paths` 即不进 `implementation_files`）、`:670-671`（`_diff_text` 只按 `implementation_files` 路径取 diff）；`_support/bug_record.py:238-241`。临时宿主实测：D=`product/facts/auth-facts.md` 暂存删掉 `AC-AUTH-002 规则乙`（另一行仍留 `AC-AUTH-002`），`requirement.md` 仍引用 `AC-AUTH-002`。首跑 5 条 open（含 `path=requirement.md` 与 `path=D` 的两条 `AC-AUTH-002` 冲突）；只给 `AC-AUTH-001` 与 adapter 三条决策时（其中一条 `path=D`），第二轮 `analyze_impact` 对 `AC-AUTH-002` 产出 `[]`。在内存模拟补修 A-C1 的 `:985` 保留 `obsolete` 后实跑真实事务：输出 `final backflow_status: applied`、`validate_backflow findings: []`（`validate_record` 在 `write_record` 内亦通过），而 `requirement.md` 仍引用 `AC-AUTH-002`、`git diff --cached` 仍含 `-AC-AUTH-002 规则乙。`。 | `obsolete` 的检测基准必须改为**不随决策文件而排除目标文档 diff 的纯实现快照**（例如与首跑一致的 `existing_artifacts`/`fingerprint_excludes` 过滤口径，而非含 `decision_paths` 的 `analysis_source`），或规定只有无 `--decision-file` 的纯分析重跑才允许把旧 open 转为 `obsolete`。补「决策文件只覆盖部分真冲突 ⇒ 其余不得 `obsolete`、事务拒绝」的必红测试与证伪条件（回退层：子案 C 判据基准）。 |
| A-C3 | Critical | **D-2 否定词表把 `既有 / 沿用 / 保持 / 维持` 当否定词做整行子串匹配，会大量误吞真正的修改/扩展认领句；而 `少认领` 直接缩小 `task.json.acs`，使 finish 的 E2E 红门从 `FAIL` 变成 `PASS`，并非 RFC 所称的无害「少认领 + 可见」。** 触发条件：确认稿出现「修改既有 AC-X 的入参校验规则」「保持 AC-X 兼容但修改超时上限」「在沿用 AC-X 接口的同时新增重试参数」等常见句式（行内含词表词即跳过该 AC）。上游守卫核对：① `check_e2e_precondition` 只按 `task["acs"]` 圈定 `scoped` 用例，`task["acs"]` 漏掉的 AC 对应的 `red` 用例完全不被检查；② finish 只在 `e2e["status"] == "FAIL"` 时抛 `e2e_red`（`SKIP`/`PASS` 均继续）；③ WARN 仅打在 `plan` 的一次性 stderr，`task.json`/`record` 不记录被跳过项，finish 侧无独立的认领全集对账阻断（`reference.md:539` 条目↔卡覆盖为 WARN 纪律面，`validate_task_card` 只核对 `atlas-acceptance` 一致性）。证伪条件 #4 与 §3 D 测试只验证「否定行被排除」，无任何「含否定词素的修改句仍认领」守恒。 | 词表原文：RFC `:142`（含 `保持 / 维持 / 沿用 / 既有`）。代码：`_support/workflow_plan.py:456-465`（单卡 `acs` 落 `task`）、`:560-569`（写 `atlas-acceptance`）、`:2179-2180`、`:2214-2215`（写 `task.json`）；`_support/workflow_finish.py:832-840`（按 `task.get("acs")` 算 `scoped`）、`:861-868`（`red` 才 `FAIL`）、`:1464-1466`（仅 `FAIL` 阻断）。临时宿主实测对照（E2E 索引含 `AC-AAA-001` 的 `red` 行与 `AC-BBB-001` 的 `green` 行）：<br>`acs=['AC-AAA-001','AC-BBB-001']` → `status: FAIL, reason: "E2E 关联用例存在 red：['E2E-001']"`；<br>`acs=['AC-BBB-001']`（模拟 D-2 误跳过 `AC-AAA-001` 后）→ `status: PASS, reason: "E2E 关联用例无 red（{'green': 1}）"`。 | 退回重定 D-2 判据：① 剔除 `既有 / 沿用 / 保持 / 维持` 等非否定词，限定为显式否定短语，并避免整行无差别子串命中（如限定否定词相对 AC token 的紧邻窗口，处理「修改…但…」「保持…但…」复合句优先级）；② 把「可见」从一次性 stderr 升级为持久/复核可见信号（如 plan JSON 列出 skipped AC + `verify` 对机器行外提及差异提示）；③ 补误吞方向守恒用例与端到端反例（修改句含 `既有/保持` ⇒ AC 仍认领；若 AC 漏认领，finish E2E red 不得静默转 PASS）及对应证伪条件（回退层：子案 D-2 认领判据）。 |
| A-M1 | Major | **子案 A 字面定案「移出 `extra_other`、剩余无其它问题即放行」在 `_scope_matches` 现有尾部控制流下不成立，且会与 progress 镜像判出相反结论。** 当暂存面比实审集仅多出卡面文件、`allowed_extra`（`extra_bug`）为空且无 `absorbed` 文件时，移出 `extra_other` 后 `parts` 虽为空，但 `:375`、`:377` 两个 True 分支均不命中，落入 `:380` catch-all 返回 `False`（报「整体摘要不一致（罕见）」）。与此同时 `_scope_drift`（`workflow_progress.py:378`）在 `parts` 空且 `staged_set != recorded` 时返回 `False`（未漂移），结果 progress 显示未漂移、finish/verify 仍 `scope_stale`，违背 A 自己写的「两侧同口径」不变式。 | 代码：`_support/workflow_finish.py:317-336`、`:356-357`（`absorbed`）、`:375-382`（`if not parts and extra_bug: return True` / `if not parts and absorbed: return True` / `if not parts: parts.append("暂存面与实审集内容均一致但整体摘要不一致（罕见）…")` / `return False`）；`_support/workflow_progress.py:369-379`。实测模拟输出：仅剔除 `.atlas/tasks/` 出 `extra_other` 时 `variant1 -> (False, '暂存面与实审集内容均一致但整体摘要不一致（罕见）；请重跑 verify')`；改用 `allowed_extra` 传入卡面路径集合则 `_scope_matches -> (True, '')`。 | 在 RFC A 定案里写清最终放行的布尔条件：将卡面产物集合（如 `extra_card`）并入尾部放行的白名单条件（`if not parts and (extra_bug or extra_card): return True, ""`，或把卡面前缀纳入 `allowed_extra`/`extra_bug` 口径但保留诊断名），并同步 `_scope_drift` 相同分支，补「仅卡面多出差额、无回推 `allowed_extra`」这一精确形态的用例（回退层：子案 A 封口判据）。 |
| A-M2 | Major | **子案 B 安全阀的「其它卡认领集合」边界不自洽，在归档卡与 `paths` 重叠下会违背「无主路径一律留在视野」。** (1) RFC 指定的卡来源把归档卡算进「卡」：`task_paths` 内部固定 `include_archived=True`，引用的 `atlas_bug.py:329-336` 也是 `include_archived=True`。已归档卡的历史 `paths` 是死声明，会把当前没有任何活跃卡认领、仅因历史重叠而被归档卡声明过的文件踢出回推视野；叠加 C 还会把该文件触发的旧 `open` 冲突标为 `obsolete`，且没有任何在途卡回推承接。(2) `paths` 重叠规则前后矛盾：§2.1 字面「只排除属于另一张卡 `paths` 的路径」会把本卡也声明的路径排除掉；§2.2 却说「两卡 `paths` 重叠时两边都不排除」。两处对集合差 `other - self` 的约定不一致。 | 代码：`_support/change_set.py:262-273`（`task_paths` 在 `:266` 调 `load_tasks(..., include_archived=True)`）、`_support/workflow_plan.py:2260-2289`（`include_archived=True` 含 `_archived: True` 卡）；`scripts/atlas_bug.py:333`。RFC `proposals/RFC-20261229-01-...md:132`（§2.1）与 `:158`（§2.2）。实测归档卡（`.atlas/tasks/archive/2026-12/T-OLD/task.json`）探针输出：`task_paths(root, 'T-OLD'): ['server/other.py']`，`load_tasks(include_archived=True): [('T-OLD', True)]`，而 `load_tasks(include_archived=False): []`。 | 明确「其它卡」只统计**活跃未归档**任务卡（排除 `_archived` 或 `include_archived=False`），本卡关联卡也限定活跃卡；把排除集合在 §2.1 正文写死为集合差 `other_active_claimed - self_claimed`（目录前缀重叠亦按此语义定义），删除 §2.1/§2.2 的二义表述，并补「仅被归档卡声明的文件仍留视野」测试（回退层：子案 B 归属规则）。 |
| A-M3 | Major | **B 过滤后的快照与 `source_equivalent`/`validate_backflow` 等价豁免不兼容，且六个替换点拿不到一致的关联卡上下文，会让存量 `applied` 记录升级后误报 stale、或写读两侧过滤集不一致。** (1) `source_equivalent` 对 `record_source.implementation_files` 只按 `exclude_prefixes` 前缀过滤，并不按任务卡归属过滤，因此 §2.3 所称「两侧同用过滤后快照比较、不降级」在现有函数下是假的；`solution` 模式 `:367-368` 与 `validate_backflow` `:1228` 更只比裸 `sha256`。(2) 若按 RFC「`source_snapshot` 之后过滤」做事后剔除，非 blob 拒绝检查在过滤前已执行（其它卡暂存的 symlink/gitlink 仍会炸本节点回推），且 helper 必须自行重算 `sha256` 才谈得上 sha 变化。(3) 关联卡解析依赖 `--unit`/`task_paths` 与 `task` 入参形态：写入侧有 `args.unit`，而 `validate_backflow(root, task, ...)` 无 `args.unit`，`atlas_bug.py:472` 传的 `task` 只有 `requirement_root`（无 `id`/`paths`），finish 与 `seal_bug_anchor` 传的却是完整卡（有 `id`/`paths`）——若关联卡并集随调用点不同而不同，写时快照与验证时快照必不等。此外 §2.1 把 `atlas_bug.py:329-336` 引作「`requirement_root` 反查」，该段实为仅在 `req_root is None` 时按任务卡 id 正向取 `inherited_task["requirement_root"]`。 | 代码：`_support/bug_backflow.py:363-384`（`source_equivalent` 在 `:381-383` 仅按 `_excluded_implementation(..., exclude_prefixes)` 过滤；`:367-368` solution 直比 sha）、`:439-495`（`source_snapshot` 在 `:472-477` 做非 blob 拒绝、`:495` 内部算 sha）、`:1228`、`:1165-1172`（`validate_backflow` 签名与 `req_ref` 来源）、`:1253-1262`（`snapshot` 与 `source_equivalent` 调用）；`scripts/atlas_bug.py:465-472`（`:472` 传 `{"requirement_root": ...}`）、`:329-336`；`_support/atlas_review.py` 对应 `atlas_review.py:1076`（传完整 `task`）。实测模拟旧记录含 `server/other.py`、新快照按卡过滤剔除该文件：`source_equivalent(old_record_source, filtered_snapshot, excludes): False`。 | 统一 `owned_source_snapshot` 的**唯一输入身份为解析后的 `req_root`（或 `req_rel`）**，所有 6 个调用点都用同一函数从 `req_root` 推导关联卡集合，不混用 `args.unit` 与 `task.id`；把过滤路径并入 `exclude_prefixes`（或等效 `artifact_paths` 参数）传给底层 `source_snapshot` 以在 diff/非 blob/sha 计算前生效；同步让 `source_equivalent`（及 solution 分支的豁免口径）使用同一归属过滤集，并用「存量 applied 记录含跨卡暂存」实测兼容（回退层：子案 B 快照与等价契约）。 |
| A-M4 | Major | **D-1「删除 `_infer_domains`」与现存跨模块依赖及域推断消费冲突，按字面执行会让 `atlas workflow` 起不来，绕过崩溃又会让 AC 中段推断继续静默流入派工产物。** `_support/recall.py` 在模块顶层从 `workflow_plan` import `_infer_domains`，并在 `:416` 用同一 AC 中段算法算 `ac_domains` 写进 `dispatch-manifest.json` 的 `domains.ac` 和 `domains.union`。若只删函数不改 `recall.py`，模块 import 直接 `ImportError`（经 `workflow_dispatch` 顶层传递到 `scripts/atlas_workflow.py`）；若在 `recall.py` 本地复制一份旧函数绕过崩溃，则 AC 中段推断仍在 `domains.union` 中静默当域 slug 使用，与 D-1 要消除的病灶同源。这是设计决策本身的依赖两难，不只是漏列文件名。 | 代码：`_support/workflow_plan.py:548`；`_support/recall.py:12`（`from _support.workflow_plan import PlanError, _infer_domains, atomic_write_json`）、`:415-416`、`:483-488`（`"ac": sorted(ac_domains)`、`"union": sorted(declared \| ac_domains \| path_domains \| fras_domains)`）；`_support/workflow_dispatch.py:22`（顶层 `from _support.recall import ...`）；`scripts/atlas_workflow.py:79`（顶层 `from _support.workflow_dispatch import ...`）。RFC 车道与 §3 `:192` 均未含 `recall.py` 或其 `domains.ac/union` 处置。 | 二选一并写进 D-1 定案：要么把 `recall.py` 纳入同批设计（明确 `domains.ac` 改为按 `scan_known_acs` 域文件反查建议值、或移除该机械推断只留 `declared`/`path`/`fras` 维度并注明兼容影响）；要么保留 `_infer_domains` 函数符号仅供 `recall.py` 兼容并显式收敛其消费语义，同时说明它与「AC 名推断仅作建议」的关系（回退层：子案 D-1 域归属边界）。 |
| A-M5 | Major | **D-3 的 `**认领 AC**：` 在 split 拆卡路径下作用域未定义，D-2 误漏认领的补救口对组卡要么失效、要么全组串扰。** split 分支调用 `_mentioned_acs` 的输入是组标题加引用条目原文，并不包含 `requirement.md` 的机器行；若 D-3 只在单卡分支把 `认领 AC` 字段并进去，split 卡无法使用显式认领口补救 D-2 误跳过的 AC；若为了「先于正文扫描取并集」把字段读取放进公共出口，同一节点的 N 张组卡会共同认领全部 `认领 AC`（跨卡多认领，且组卡又受 `AC_DOMAIN_CARD_RE` 过滤约束）。 | 代码：`_support/workflow_plan.py:455-468`（单卡分支）、`:502-514`（split 分支 `source_text = g["title"] + "\n" + item_text`，`item_acs` 还额外过滤 `AC_DOMAIN_CARD_RE` 与 `flagged`）；`reference.md:541`（§12.3 第 5 条现行契约只认组标题+`items.md` 原文列，且写「`affected_domains` 由 AC 反推」）。RFC `:142-143`、`:192`、`:187` 未说明 split 下 `认领 AC` 的归属粒度。 | 在 D-3 明确 split 语义：节点级机器行 `**认领 AC**：` 是「追加到本节点哪张卡」还是「单卡专用」？若单卡专用须明文写出并给 split 对应的补救来源（如组标题豁免或 split 声明列）；同时更新 `reference.md:541` 的 `_mentioned_acs` 新过滤语义与 split 下 `affected_domains` 口径（回退层：子案 D 拆分认领契约）。 |
| A-M6 | Major | **E 防呆用「父目录名 ∉ `{bugs, changes}`」代理「目标是 base」不成立，会误伤合法回推；且防呆依据「`--requirement` 在既有分支静默忽略」对参数行为描述失实，指引会砍掉 `--stage` 的实际更新。** 反例：契约支持的旧顶层变更/缺陷节点（`product/requirements/<slug>/`，`record.json` 住 `<base>/record.json`）父目录名是 `requirements`（∉ `{bugs, changes}`），但 `类型` 是 `需求变更`/`缺陷`，能正常进入既有落点回推分支。此时用户传 `--unit <legacy slug> --requirement <关联需求> --stage integration` 完全合法，却会被 E 防呆拦死，并被指引「去掉 `--requirement/--report/--stage`」——去掉 `--stage` 会静默丢失阶段更新。事实上既有分支里只有 `--report` 未被读取：`--requirement` 有相等性硬校验，`--stage` 会真实写进 `record["stage"]`。 | 代码：`_support/workflow_plan.py:1671-1672`（`requirements/<slug>` 合法落点）；`reference.md:519`（`<base>/record.json` 允许旧顶层变更/缺陷）、`:552`；`scripts/atlas_bug.py:374-381`（`:379-381` `args.requirement` 不等即抛 `--requirement 与 requirement.md 关联需求不一致`）、`:402-410`（`args.stage` 写新 record）、`:427-431`（`args.stage` 更新 `record["stage"]`）、`:383`（`resolve_report_path` 不读 `args.report`）。临时宿主实测：`product/requirements/legacy-chg/`（`类型=需求变更`、`关联需求=demo-req#R-01`）`resolve_defect_root('legacy-chg')` 命中，`parent.name = requirements`，真实 `atlas_bug.run`（dry-run）返回 rc 2 回推冲突预览、`would_update` 包含该 legacy 节点文档，未被判只读拒绝（`args.legacy` 在 `run` 内未被消费）。 | 防呆条件改为按目标**节点类型**而非父目录名判定：仅当解析到的落点 `strict_requirement_fields` 的 `类型` 不属于 `需求变更/缺陷`（或 `requirement_type` 属 `初始需求/跨仓子需求`）且带 `--requirement` 时才报新建引导，使 legacy 顶层变更/缺陷不受影响；删除「回推该 base 请去掉 `--stage`」的错误指引，更正 RFC 对 `--requirement`/`--stage` 在既有分支行为的描述（回退层：子案 E 防呆判据）。 |
| A-M7 | Major | **§4.5 给 A 选的候选留出案 G3 不具备留出独立性，「未参与 §1 探针设计」与 §1.1 正文自相矛盾；拿同构探针做留出会污染「闭族」三态结论。** (1) §1.1 已把 finish 归档卡面导致的 `_scope_matches` 函数级复现写进取证（即 G3 的输出形态），§4.5 又自注「G3 函数级已证 pre-fix 红」，却同时声称「未参与 §1 探针设计」。(2) 结构上 G3 与 G1 都是「暂存 = 产品代码 + `.atlas/tasks/`（含 `archive/`）路径，实审集只含产品代码，调 `_scope_matches`」，A 落地后两者走完全相同的 `startswith(".atlas/tasks/")` 放行分支——属于同分支同构样本，不能提供变异增量杀伤或独立分支判据证据。 | RFC `:44`（§1.1 引用归档路径 `extra_other` 函数级复现与「7 个索引项」取证）、`:224-225`（§4.5 称 G3「未参与 §1 探针设计」并作为 A 触 DR4 后的候选留出案）。实跑 `/tmp/atlas-repro-152-155/gates/g3.py` 与 `g1.py`：两者均为 v4 `_scope_matches` 在 `extra` 含 `.atlas/tasks/...` 时判 False；G3 中归档后索引出现 7 个 `A .atlas/tasks/archive/2026-12/T-A/...` 条目。契约独立性要求见 `shared/independent-review.md:189`（三条判据重放，不由作者自证）及 `bugs.md` 既往「探针与既有夹具同构 ⇒ 无合格留出集（单案修复）」惯例。 | A 的留出三态预先按「单案修复（无留出集）」口径准备，不要把 G3 当独立留出集填「闭族」；如要保留留出验证，另选判据分支不同构的真实样本并说明其与 G1 的变异杀伤差异，同时删去「未参与 §1 探针设计」这一不实表述（回退层：验收与留出验证口径）。 |

| 编号 | 级别 | 核心问题 | 证据（file:line / 命令输出） | 建议处置 |
|---|---|---|---|---|
| A-m1 | Minor | **A 的辅助引用与边界措辞三处需对齐（不影响 A 主方向）：** (1) 「M327 的两侧不分叉原则」引用错位：M327 实际钉的是「verify 不传回推产物白名单」，并非 progress 与 finish 分类同步。(2) 放行前缀须写死带尾斜杠 `startswith(".atlas/tasks/")`；多树 scope 下成员树路径形如 `<member>/.atlas/tasks/...` 不命中根相对前缀（会保守保持红），需说明单树/根树与成员树口径差异。(3) §5 把「每张卡审整个暂存区」标为 `RFC-20261221-01` §2.3 原文，实际更直接出处是 `agent-pointer.md:20` 与 `reference.md:541`（`RFC-20261221-01` §2.1 范围提醒说的是 `--paths` 不影响暂存面全集）。 | 测试锚：`tests/test_bug_workflow_integration.py:621`（docstring `M327：verify 不传回推产物白名单 ⇒ 本用例红`）；代码 `_support/workflow_finish.py:333-336`、`_support/layout.py:533-539`；文档 `patches/project-wiring/agent-pointer.md:20`、`rings/facts/reference.md:541`、`proposals/RFC-20261221-01-workflow-card-split-parallel-guidance.md:141,156-160`；RFC `:124`、`:234`。 | 更正 M327 指代（改为 `_scope_drift` docstring 的同判据声明）；显式写尾斜杠匹配与多树前缀行为；§5 出处补 `reference.md:541` / `agent-pointer.md:20`（回退层：子案 A 文案/门册登记）。 |
| A-m2 | Minor | **B 的 CLI 输出锚点与 `paths` 匹配口径两处缺口：** (1) 承诺 `out_of_scope_staged` 进「CLI 输出顶层键」（证伪 #1 靠它判 dry-run JSON），但 §3 B 只列了四个快照调用行号，未列产出 JSON 的四处 `_emit` payload。(2) B 指定匹配复用 `change_set`（目录须以 `/` 结尾才前缀、否则仅文件精确、不支持 glob），而 `plan --paths` 在指针段标为 `<glob...>`，progress `_classify_staged` 也按 glob 匹配——卡 `paths` 写目录不带尾 `/` 或写 glob 时，B 归属匹配与卡面/派工展示的 `inside/outside` 口径不一致。 | 代码：`scripts/atlas_bug.py:487-488`（applied 早退 JSON）、`:551-553`（dry-run JSON）、`:570-572`（conflict JSON）、`:592-596`（成功 JSON）；`_support/change_set.py:276-301`（`:295-300` 仅 `rel.endswith("/")` 走前缀）；`_support/workflow_progress.py:56-60`（`hit_path` glob）；`patches/project-wiring/agent-pointer.md:16`。RFC `:130`、`:133`、`:164`、`:190`。 | §3 B 补四个 JSON payload 输出点（及 `--dry-run` 断言）；明确 B 的 `paths` 匹配是否沿用 `change_set` 严格文件/`/` 目录语义，若沿用则在文档说明与 glob 提示的差异并补无尾斜杠目录样本测试（回退层：子案 B 输出与匹配契约）。 |
| A-m3 | Minor | **D 的机器行解析/计数联动与 C 的 schema 行号小失配：** (1) `read_requirement_fields` 返回字符串而非列表，D-1 落 `task.json`（`list`）前须明确复用既有顿号/逗号切分，否则 `render_prd_markdown` 的 `', '.join` 会把字符串拆成单字符列表。(2) D-1 域名「取文件名去尾」需限定 `<slug>-facts.md` 后缀，避免非域文件（如 `README.md`）被截出伪 slug。(3) `REQUIREMENT_FIELD_KEYS` 当前已是 12 键（docstring 还写 11），加 `认领 AC` 后 `test_atlas_workflow.py:3820` 的 `== 12` 硬断言必红，§3 D 测试项未提；C 引用的 `needs_decision` schema 区间 `:217-234` 实为 `:230-238`。 | 代码：`_support/workflow_plan.py:704-724`（返回 `dict[str, str]`）、`:734-739`（12 个元素）、`:845-855`（`re.split(r"[、,，]", raw_domains)`）、`:566`（`', '.join(task['affected_domains'])`）；`tests/test_atlas_workflow.py:3820`（`assert len(REQUIREMENT_FIELD_KEYS) == 12`）；`templates/bug/record.schema.json:230-238`（`:231` `needs_decision`）。 | 在 D-1 写明复用 `:854` 的切分函数与 `-facts.md` 文件名校验；§3 D 测试补充更新 `test_atlas_workflow.py:3820` 计数与 `read_requirement_fields` docstring；C 的 schema 行锚改为 `:74,209,230-238`（回退层：子案 C/D 契约文字一致性）。 |
| A-m4 | Minor | **F 的分支插入点、回落边界约束与非 plan 影响面需写严（当前未构成既成 fail-open，但措辞留了歧义）：** (1) `resolve_requirement_argument` 在 `:1537` 对含 `/` 文本提前 `return None, "absent", []`，F 说新分支放「裸 slug 分支前」，若落在该行之后，`<base>/<container>/<ID>` 永远走不到。(2) 回落约束建议写明：只对 `:364` 布局校验返回 None 回落，不吞 `:367-368` 的 `LayoutError`（`atlas.config.yaml` 布局损坏或 `requirements` symlink 逃逸时 `_requirements_base` 会抛 `LayoutError`），且回落终选仍须重过 `resolve_requirement_root` 复核——守住这三点，F 就不会把 fail-closed 变 fail-open。(3) 报错「含路径分隔符」应含 `\`；`resolve_requirement_argument` 的新形态同时被 `fact-snapshot` 与写操作 `sync-changes --apply` 消费，§3 只列 `_resolve_plan_requirement` 区间与 plan 测试，覆盖面偏窄。 | 代码：`_support/workflow_plan.py:1531-1544`（`:1537` 含 `/` 或 `\` 早退）、`:1312-1318`（`_requirements_base` 抛 `LayoutError`）；`scripts/atlas_workflow.py:363-368`（`resolve_requirement_root` None 与 `except (LayoutError, OSError)` 两类分支）、`:1986-1991`（`cmd_fact_snapshot` 写前校验）、`:2020-2028`（`cmd_sync_changes` 写前校验）、`:2076-2081`（`cmd_preview`）。 | 在 F 明确插入位置为 `:1536` 之后、`:1537` 之前；把上述三条回落安全约束写进正文（含不捕获 `LayoutError` 继续回落）；分隔符判定写 `"/" 或 "\"`，并为 `fact-snapshot`/`sync-changes --apply` 补一条逻辑形态解析测试（回退层：子案 F 解析与回落契约）。 |

## 核验通过项

1. **复现取证与「#152 双向互斥不成立」的判断属实（已独立重跑既有只读脚本验证）**
   - 运行 `/tmp/atlas-repro-152-155/gates/g1.py`：`staged` 含 3 个 `.atlas/tasks/T-A/*` 与 `server/a.py` 时，`_scope_matches` 返回 `ok=False`，`extra_other` 恰为 3 个卡面文件；与 RFC §1.1 一致。
   - 运行 `/tmp/atlas-repro-152-155/gates/g2.py`：A、B 代码都暂存且审查覆盖 A+B 时门不互斥（G2(a) 指针段路径成立）；只暂存 A 时 `check_structure_freshness` 返回 `{'status': 'FAIL', ... 'server/b.py' ...}`；G2(c)（都暂存但审查只覆盖 A）`_scope_matches -> ok=False`，`extra_other = ['server/b.py']`。故 issue #152 的「双向互斥」主张确被复现否定，真病灶是卡面进 `extra_other`。
   - 运行 `backflow/r1.py`、`r2.py`：暂存含 `server/other.py` 时回推快照混入该文件并产出路由冲突（`conflict-657544145c84`），撤出重跑后旧 open 仍在、`impact` 已替换、部分决策抛 `决策未覆盖全部 conflict`——#153 两缺陷取证成立。
   - 运行 `backflow/r3.py`：`task.json.acs = ["AC-AAA-001"]`、`task.json affected_domains = ["aaa"]` 而机器行摘要为 `["aaa-bbb"]`——#154 取证成立。
   - 运行 `backflow/r4.py`：项目根下存在同名目录 `demo-req/bugs/BUG-20261229-01` 时报「需求落点路径非法」而非「退役」——RFC §1.6 对 issue #155 表述的纠偏属实。
   - 全仓 grep `source_snapshot(` 生产调用点：恰好是 `scripts/atlas_bug.py:465,512,518,543` 与 `_support/bug_backflow.py:1222,1253` 六处，B 声称统一替换的调用点集合无遗漏。

2. **A 放行卡面后「产品代码覆盖零削弱」在判据结构上成立（前提：按尾斜杠前缀实现并处理 A-M1）**
   - `_scope_matches` 中产品代码与文档的内容/模式逐文件校验（`workflow_finish.py:321-334`、`:365-372`）、`missing`（`:340-355`、`:365-366`）、审查产物误入拦截 `extra_review`（`layout.py:533-539`、`workflow_finish.py:358-361`）均独立于 `extra_other`；只要排除条件限定为 `q.startswith(".atlas/tasks/")`，位于 `.atlas/` 之外的另一卡产品代码（如 `server/b.py`）不可能借卡面前缀逃避 `extra_other`。
   - 新鲜度门豁免 `.atlas/` 是既有事实（`scripts/refresh_structure.py:62-71` `clean_exempt_prefixes` 含 `".atlas/"`），A 不改变非豁免目录的未暂存拦截。
   - A 对既有裁决「按卡隔离明确不做」的取舍与 `RFC-20261221-01` §2.1 硬边界 1（`RFC-20261221-01:133`）及 `agent-pointer.md:20-21` 一致；升室承接对应 `RFC-20261223-05` §2.6（`RFC-20261223-05:118`）与 `duty-review/QUEUE.md:104` 观察行升室判据，关系表述属实。证伪条件 #2（漏审另一卡代码时 verify 不得 PASS）方向可判别。

3. **B「反向排除（只排其它卡认领、默认留无主）」的总方向优于按本卡白名单过滤**
   - 相比 issue #153 方案 a「按本卡 `paths` 过滤」，B 让未匹配到其它卡认领的文件默认留在视野内，确实避免了「本卡漏声明 `paths` ⇒ 本卡实现静默逃出回推」的 fail-open；证伪条件 #1 同时检查「无主文件不进 `out_of_scope_staged`」与「另一卡标识符不进 `conflicts`」，正反双向可区分（其成立前提是先修复 A-M2 的排除集合边界与 A-M3 的等价一致性）。

4. **C 的状态回环局部逻辑与 schema/runtime 挂点核对属实**
   - 重出现回 `open`：`atlas_bug.py:523-528` 只对 `prior.status == "resolved"` 走保留分支，`obsolete` 不会触发保留，新一轮同名 `conflicts` 会经 `merged[item["id"]] = dict(item)` 覆盖回 `open`（`:528`）。
   - schema/runtime 位置：`templates/bug/record.schema.json:74`（`status` enum）、`:209`（ready/applied 的 `const: resolved`）、`:231-235`（needs_decision 须含 open/pending）；`_support/bug_record.py:23`、`:392`（`CONFLICT_STATUSES` 校验）、`:541-559`（open/needs_decision 判定）与 RFC 描述一致。`obsolete` 不计入 `_decision_replacements:170` 的 `open_ids` 本身符合状态定义（风险来自误标来源与落盘改写，见 A-C1/A-C2）。旧版本读含 `obsolete` 记录会被 enum 拒的兼容性提醒（§2.3）如实。

5. **E 文案与 kind 前缀提示、F 新逻辑形态解析的基础安全性核验通过**
   - E：`_increment_destination`（`bug_backflow.py:152-167`）裸 slug 按 `container` 对应的 `NODE_ID_PATTERNS` 强校验；`atlas_change.py:17` 确为 `bug_main(default_kind="需求变更")`，故 `BUG-` 传给 `atlas change` 必报编号格式错；E 的「前缀提示只补文案、零行为变化」属实。文案锚点 `skills/atlas-change/SKILL.md:12,35,40` 与 `agent-pointer.md:22` 核对一致（`agent-pointer.md:22` 确写 `--unit <落点slug>`）。
   - F：`resolve_requirement_root`（`workflow_plan.py:1673-1698`）原生支持 `<base>/<container>/<ID>`、`archive/<YYYY-MM>/<ID>` 以及归档增量五段形态，并做 `_valid_increment_dir`/`resolve_requirement_root_by_slug` 布局校验；临时宿主实测 `_requirements_base(root) / "archive/2026-12/2026-old"` 经 `resolve_requirement_root` 解析成功。grep 确认 `resolve_requirement_argument` 的生产外部调用点恰为 `scripts/atlas_workflow.py:333,1986,2020,2076` 四处，且四处目前都各自调用 `resolve_requirement_root` 复核（`:364`、`:1990`、`:2026-2028`、`:2080`）——只要守住 A-m4 的终检与 `LayoutError` 约束，F 的核心扩展本身不会把布局校验 fail-closed 变 fail-open。

6. **与既有裁决关系的其余条目核对**
   - `RFC-20261223-05` §2.2 的 `resolved` 保留/`same_source` 语义（`RFC-20261223-05:63-78`）与 B 声称叠加而非覆盖 `trees` 过滤的方向，在 `source_snapshot`/`_raw_entries_trees`（`bug_backflow.py:387-447` 先按 `trees` 嵌套排除再按 `exclude_prefixes` 排除）结构上可正交叠加（等价判定兼容性另见 A-M3）。
   - D-1 以机器行为准的方向与 `rings/facts/reference.md:568`「只能由显式 `affected_domains` 推导，AC 名推断仅作建议、不得静默成权威」契约一致。

## 结论

本 RFC 对四个 issue 的复现取证扎实，准确否定了 #152 的「双向互斥」原主张并定位到卡面进 `extra_other` 的真病灶，六个子案「补缺口、不推翻既有裁决」的总体方向与 A/B 的大方向选择合理；对 F 的解析扩展在守住终检时也不会引入布局 fail-open。

但当前版本存在三处 Critical 级安全阀失效：C 漏改 `_apply_transaction` 落盘状态转换导致带 `obsolete` 的回推事务必回滚、且计划内测试测不到（A-C1）；C 用含 `decision_paths` 排除的 `analysis_source` 产出集当 `obsolete` 判据，签字跑可把真实未消解冲突标为 `obsolete` 并一路绿灯落到 `applied`（A-C2，已实测 `validate_backflow findings: []`）；D-2 否定词表混入非否定词做整行匹配，误漏认领 AC 后会直接缩小 finish E2E 红门的检查范围，把 `red` 用例从阻断 `FAIL` 变成放行 `PASS`（A-C3，已实测对照）。

此外，A 的字面分类改动过不了 `_scope_matches` 尾部 catch-all 并与 progress 分叉（A-M1）、B 安全阀在归档卡/`paths` 重叠与 `source_equivalent`/多调用点上下文上不成立（A-M2/A-M3）、D 删除 `_infer_domains` 与 `recall.py` 模块级依赖冲突且 split 下 `认领 AC` 粒度未定（A-M4/A-M5）、E 防呆误伤 legacy 顶层回推并砍 `--stage`（A-M6）、A 留出案 G3 同构且非独立（A-M7），均触及核心判据与安全阀本身，而非措辞润色。

因此结论为 **需重大调整**：建议先重定 C 的 `obsolete` 判据快照基准与事务落盘规则、D-2 的否定判据与误漏守恒保护、B 的活跃卡差集规则与统一 `req_root` 等价口径，修正 A 的尾部放行条件与 E 的类型判防呆，并按修正后的判据补齐「带决策文件落盘」「E2E red 不被缩水绕过」「legacy 回推不误伤」等 Red First 反例后再复审。
---

<!-- 以下为 r2 复评报告，由主会话按评审回复原文代为落盘，正文零改动。 -->

# REVIEW-20261229-01-a · A 路复评报告（RFC-20261229-01 r2）

- **评审对象**：`proposals/RFC-20261229-01-multi-card-ownership-and-increment-entry.md`（r2）
- **冻结哈希**：`81cf510af1f19332`（`shasum -a 256` 实测完整值 `81cf510af1f193328181a30fb169e2b3620c1d3ec442a6f8451bd1dfd05eb4fd`，与给定冻结值一致）
- **评审视角**：A 路（同 r1）
- **结论**：修后通过
- **统计**：r1 条目闭合 13/14；新增 Critical 0 / Major 1 / Minor 3

> 只读与证据声明：全程未修改、创建、删除仓内任何文件，未做任何 git 写操作，未改 `.gitignore`；HEAD 仍为 `f0dd0e7`（源码行号与 r1 基线一致）。复核证据来自 r2 冻结正文、r1 A/B 报告（B 报告仅用于对照双命中项）、仓内源码，以及在 `/tmp` 临时宿主中运行 `python -B`（`PYTHONDONTWRITEBYTECODE=1`）的内联探针。§6 合流单仅作索引，以下闭合判断全部以 r2 正文与源码复核为准。

## r1 条目逐条核验

| 编号 | 级别 | 闭合判断 | r2 落点与理由 |
|---|---|---|---|
| A-C1 | Critical | 已闭合 | 落点：§2.1-C 事务层（r2 `:149`）将 `:985` 改为 `[{**item, "status": "resolved"} if item.get("status") == "open" else item ...]`，§3 C（r2 `:227`）列入 `_support/bug_backflow.py:985`，测试（r2 `:236`）补端到端落 `applied` 用例与恢复 `:985` 的 M 钉，证伪 3(b)（r2 `:197`）覆盖。<br>闭合理由：只把 `open` 刷成 `resolved`、`obsolete` 与 `resolved` 原样保留后，我 r1 实测的 `BugRecordError: resolved conflict ... 缺 decision` 回滚链不再发生（实测过程与 `:974-976`、`:986-987` 核对见下文「A-C1 专项」，已在临时宿主实跑到 `applied` 且 `validate_backflow findings: []`）。 |
| A-C2 | Critical | 已闭合 | 落点：§2.1-C 合并层（r2 `:146-148`）限定 `not args.decision_file` 才转 `obsolete`，带决策跑沿用原合并并给 `_decision_replacements` 报错补引导；§3 C（r2 `:227`、`:236`）与证伪 3(c)（r2 `:197`）同步。<br>闭合理由：`atlas_bug.py:498` 把 `decision_paths` 初始化为空集、仅在 `if args.decision_file:`（`:499`）内填充，故无决策分析跑的 `analysis_artifacts = existing_artifacts` 确实不含 `decision_paths`；带决策跑保留全部旧 `open`，未覆盖时 `open_ids - covered`（`:170-174`）在写盘前拒绝。带决策跑不产生任何 `obsolete`（实测与 `unchanged` 交互、时序验证见「A-C2 专项」）。原 A-C2 误标路径被堵死。 |
| A-C3 | Critical | **未闭合** | r2 落点：§2.1-D-2（r2 `:162-169`）改双闭集 + 按 `。；;，,|` 与换行切分句 + `skipped_acs`，撤销 D-3（r2 `:170`）；证伪 4(a)(b)（r2 `:198`）与 §3 D 测试（r2 `:237`）。<br>部分改善：r1 的 `修改既有 AC-X…`（S6）、`保持 AC-X 兼容但修改…`（S7）、同行一不变一认领（S8）已能正确认领/跳过；`既有/沿用/保持` 单词确已移出词表。<br>未闭合理由：切分符引入 `，` 和 `|` 后，把「AC 所在的不变分句」与「含肯定动词的修改分句」拆成两个分句，动词在第二个分句、AC 在第一个分句，守卫仍判「无肯定动词」而跳过该 AC——例如 `"AC-AAA-001 语义不变，仅新增超时保护参数。"` 中 `新增` 就在作者自己的动词闭集内，仍实测 `claimed=[]`。该漏认领仍直接缩小 `task.json.acs`，使 finish 的 E2E `red` 门从 `FAIL` 变 `PASS`（`workflow_finish.py:832-868,1464-1466` 未变，D-2 又明确不做 finish 对账）。另 `不做修改` 闭集与 `(?<!不)修改` 规则自撞，导致 `"AC-AAA-001 不做修改"` 反被认领。完整句子实测与最小修法见「A-C3 专项」。 |
| A-M1 | Major | 已闭合 | 落点：§2.1-A（r2 `:127-129`）明确 `extra_card` 单列不进 `extra_other`、尾部改为 `if not parts and (extra_bug or extra_card)`；§3 A 测试（r2 `:234`）与证伪 2 第二支（r2 `:196`）钉「仅多出卡面、无 `allowed_extra` ⇒ 放行」及对应 M 钉。<br>理由：精确封住了 r1 指出的 `:380-382` catch-all 误杀分支；progress 侧 `:328` 同步剔卡面后由 `:378-380` 在 `parts` 为空时返回未漂移（`:378` 元组首元素语义为 `已漂移`，r2 `:128` 表述正确），并补同判断言。 |
| A-M2 | Major | 已闭合 | 落点：§2.1-B（r2 `:136-138`、`:143`）其它卡只取 `load_tasks(include_archived=False)` 中活跃未归档卡，排除集写死 `other_claimed − self_claimed`，无关联卡或关联卡 `paths` 为空时排除集为空；证伪 1（r2 `:195`）与 §3 B 测试（r2 `:235`）含归档卡声明留视野、两卡重叠留两侧、无主留视野。<br>理由：归档卡死声明不再抢占路径；集合差方向消除了 §2.1/§2.2 矛盾。实现提醒（不改变闭合判断）：`other − self` 须对暂存文件逐一按「命中任一其它卡 pattern 且不命中本卡任一 pattern」求差（`:139` 输出精确文件路径与 `:213` entries 预取与此吻合），勿做成 pattern 字符串直接相减。 |
| A-M3 | Major | 已闭合 | 落点：§2.1-B（r2 `:135`、`:139-140`、`:206`）helper 唯一输入身份为 `req_root`，排除集以精确文件路径并入底层 `artifact_paths` 在 diff/非 blob/sha 前生效，`source_equivalent` 增 `ownership_excluded` 对 `record_source` 剔同一集合，solution `:1222` 不介入（r2 `:139`、`:226`），残余漂移在 §2.3 如实登记。<br>理由：核对 `source_snapshot`（`bug_backflow.py:472-481`）确认 `artifact_paths` 在 unsupported 判定 `:473` 与 `files` 收集 `:480` 两处都生效，其它卡 symlink 不再触发非 blob 报错且 sha 自洽；`req_root` 唯一身份消除了写入/验证关联卡上下文差异。实现提醒：除改 `:1253` 快照调用外，两处 `source_equivalent` 调用（`atlas_bug.py:470` `_same_source` 内、`bug_backflow.py:1260` `validate_backflow` 内）也须同步传 `ownership_excluded`；卡 `requirement_root` 比较建议经 `logical_requirement_root_ref` 归一而非裸字符串比对归档实体路径。 |
| A-M4 | Major | 已闭合 | 落点：§2.1-D（r2 `:161`）新增 `resolve_ac_domains(root, acs)` 供 plan `:465/:510` 与 `_support/recall.py:416` 同源调用并删 `_infer_domains`；§3 D（r2 `:228`）列入 `_support/recall.py:12,416`；§3 D 测试（r2 `:237`）含「`recall.py` 的 `domains.ac` 与 plan 同源」。<br>理由：消除了 `recall.py:12` 模块级 import 断裂与本地复制旧算法导致 AC 中段继续进 `domains.union` 的两难。小提示（不阻塞）：`scan_known_acs` 用 `setdefault` 只保留首命中文件，若某 AC 首命中子目录 md 再被「`facts_dir` 直属」过滤排除，会反查落空为 `[]`（方向保守且带 WARN，可接受；更稳是收集全部直属 `<slug>-facts.md` 命中来源）。 |
| A-M5 | Major | 已闭合 | 落点：§2.1-D 明确不做 (1)（r2 `:170`）与 §2.3（r2 `:212`）撤销 D-3 `认领 AC` 机器行，`REQUIREMENT_FIELD_KEYS` 保持不变。<br>理由：split 下机器行并集粒度未定义的问题随该字段撤销而整体消解，属撤销消解的闭合；`tests/test_atlas_workflow.py:3820` 等 12 键硬钉不再受影响。 |
| A-M6 | Major | 已闭合 | 落点：§1.5（r2 `:98-102`）更正「静默忽略」为仅 `--report` 未读、`--requirement`/`--stage` 均消费并补 legacy 复现；§2.1-E（r2 `:174-175`）防呆移到 `:376-378` 类型门报错点、按 `declared ∉ REPORT_PATH_CHOICES` 且带 `--requirement` 判，删掉「去掉 `--stage`」指引；证伪 5（r2 `:199`）与 §3 E 测试（r2 `:238`）含旧顶层守恒。<br>理由：旧顶层变更/缺陷 `类型` 在 `REPORT_PATH_CHOICES` 内不进新分支，合法 `--requirement`/`--stage` 回推路径不再被误伤；对 base 也不再给绕圈指引。实现细节小提醒：分支条件保留 `not field_findings`（`类型` 重复等字段错误仍报原始 `field_findings`）；`declared` 为 `None`（base 省略 `类型` 字段，`reference.md:529` 允许）时文案占位显示「初始需求」而非 `None`。 |
| A-M7 | Major | 已闭合 | 落点：§1.1（r2 `:45`）与 §4.5（r2 `:262`）撤回「未参与探针设计」、明写 G1/G3 同构不作留出，A 按 `单案修复（无留出集）` 口径不宣称闭族；§4.5（r2 `:261`）以触发 (b) 为主且落刀批贴原始 `git diff` / `closeout_derive.py` 输出；§3（r2 `:232`）补 `QUEUE.md`/`bugs.md` 并区分观察行出室与工单核销写法。<br>复评回应「确无可行留出集」确认：**认可**——A 的判据对所有 `.atlas/tasks/**` 路径都是同一个 `startswith(".atlas/tasks/")` 前缀分支，同判据内没有能证明分支外泛化的异构留出样本，按单案修复收口诚实合规。落刀批仍须把 r2 `:262` 承诺的具体 QUEUE 观察行 owner / 补验期限与残留风险写进 §4.5 正文后方可收口。 |
| A-m1 | Minor | 已闭合 | 落点：§2.1-A（r2 `:127-129`）写尾斜杠、多树 `<member>/.atlas/tasks/...` 保持红、M327 更正为「verify↔finish 回推产物白名单」；`:42`、`:132`、`:272` 出处改引 `reference.md:541` 末段与 `agent-pointer.md:20/21`；§1.4（r2 `:88`）与 §5（r2 `:276`）同步更正 `:568`/`:569` 主语错位。全部与源码核对一致。 |
| A-m2 | Minor | 已闭合 | 落点：§2.1-B（r2 `:141-142`）四处 `_emit` 行号（`:487-488,551-553,570-572,592-596`）全部写明并统一用 `hit_path` 匹配；F 的 archive 三段改 `<base-slug>`、五段为增量归档形态（r2 `:116`、`:179`，与 `workflow_plan.py:1673-1698` 一致）；报错保留建落点指引与 `:2480` help（r2 `:181-183`，核对 `:2480` 确为 `--requirement` help 行）。`hit_path` 迁移到新位置后的挂接小尾巴单列新 Minor A-m5，原口径不一问题已由同源匹配解决。 |
| A-m3 | Minor | 已闭合 | 落点：D-1 机器行有值用 `_parse_domain_list`（r2 `:156`，核实位于 `workflow_plan.py:895-900`）、反查限 `facts_dir` 直属 `<slug>-facts.md`（r2 `:159`）；D-3 撤销使 12 键计数钉不动（r2 `:212`）；schema `needs_decision` 行号改 `:230-238`、ready/applied 锚 `:209`（r2 `:74`、`:151`）；C 版本回退措辞改为「`read_record` 只读不校验，拒绝在 `validate_record` 阶段」（r2 `:207`，核实 `bug_record.py:631-639` 仅 `json.loads`、`:392` 与 `write_record` `:687-699` 拒绝），准确。 |
| A-m4 | Minor | 已闭合 | 落点：§2.1-F（r2 `:179-183`）插入点写明 `:1536` 之后、`:1537` 之前；回落三约束齐全（只 `:364` None 回落、不吞 `:367-368` `LayoutError`/`OSError`、终选仍过 `resolve_requirement_root`）；分隔符含 `/` 或 `\` 且保留建落点指引；`sync-changes --apply` 测试列入（r2 `:183`、`:239`），help 入改动面（r2 `:182`、`:230`）。四点文字约束均已落位；其中「根下同名目录回落」在控制流上仍因 `:1526` 的 `direct` 早退走不到 `:1536`，属新展开回落逻辑暴露的新缺陷，单列新增 A-M8。 |

## 三处 Critical 修法专项

### A-C2（r1「`analysis_source` 排除 `decision_paths` 致真冲突误标 `obsolete`」）→ 已闭合

1. **分析跑 `analysis_source` 不含 `decision_paths` 属实**
   - 代码：`scripts/atlas_bug.py:498` `decision_paths: set[str] = set()`；`:499-510` 只在 `if args.decision_file:` 分支收集 `decision_paths`；`:511-513` `analysis_artifacts = existing_artifacts | decision_paths`。
   - 因此 `not args.decision_file` 时 `analysis_artifacts == existing_artifacts`，`analysis_source` 由 `existing_artifacts` + `fingerprint_excludes`（叠加 B 的 `ownership_excluded`）构成，不含任何决策文件路径。连续两次 `needs_decision` 分析跑之间未发生成功事务，`existing_artifacts`（源自 `record["documents"]` 等）不会变，故「本轮没产出」相对上一轮产出集是真实失效判据。
   - 小措辞提醒（不阻塞闭合）：r2 `:152` 括号写「含全部实现 diff」略满，精确含义是「未因决策文件排除签字目标文档的实现 diff」（仍按既有规则排除 `existing_artifacts` 与 B 的它卡认领路径）。

2. **带 `--decision-file` 跑确实不会产生任何 `obsolete`（实测）**
   - 在临时宿主以 `inspect.getsource(atlas_bug.run)` 内存注入且仅注入 r2 的 `if not args.decision_file:` 合并守卫（不改仓内任何文件），首跑得 3 个 `open`，`git restore --staged server/other.py` 后先直接带只覆盖 1 条旧冲突的决策文件重跑，实测输出：
     ```text
     C-B decision-first partial: None 决策未覆盖全部 conflict：conflict-657544145c84、conflict-849c14bba7cc；若其中有本轮已不再产生的旧冲突，先不带 --decision-file 重跑一次分析
     C-B persisted after rejected decision-first: needs_decision {'open': 3, 'obsolete': 0, 'resolved': 0}
     C-B subsequent analysis run: 2 None {'open': 2, 'obsolete': 1, 'resolved': 0}
     ```
   - 可见：带决策跑把旧的 3 条 `open` 原样留在 `open_ids` 里，漏覆盖立即报错且零写入（盘上仍 3 `open`、0 `obsolete`），随后分析跑才把 1 条已失效 `open` 转为 `obsolete`。r1 的误标假绿路径不再存在。

3. **`unchanged` 短路（`:557-565`）交互核验：不吞首次标记、不放行回推**
   - 首次把 `open` 改为 `obsolete` 的那一轮，`record["conflicts"]` 状态值改变 ⇒ `previous_conflicts == record["conflicts"]` 为 `False` ⇒ `unchanged` 为 `False`，必走 `:566-569` 写盘并返回 rc 2。
   - 实测无变化的第二次重复分析跑命中 `unchanged` 返回 rc 0：
     ```text
     C-A run2 analysis: 2 None {'open': 2, 'obsolete': 1, 'resolved': 0} status= needs_decision
     C-A run2b repeat analysis (unchanged): 0 None status= needs_decision open_ids= ['conflict-2d0ed35bb937', 'conflict-849c14bba7cc']
     C-A validate_backflow while needs_decision: ['缺陷回推待完成或待签字'] bug_backflow_pending
     ```
   - 盘上 `backflow_status` 仍是 `needs_decision`（剩余 2 条 open 仍在），`validate_backflow` 仍报 `bug_backflow_pending` 阻断 finish。rc 0 + `unchanged: true` 是 `RFC-20261223-05` 已确立的字节幂等语义，不是新增假绿。

4. **「先带决策跑、后分析跑」时序与报错引导**
   - 上述实测已覆盖完整时序：`带部分决策跑被拒（旧 open 未覆盖）→ 引导用户不带 --decision-file 跑分析 → 分析跑转 obsolete → 再带决策签剩余 open`。报错在 `:173` 抛出，早于 `:569` 或 `_apply_transaction` 内任何写盘（零写入拒绝），引导文案给出的下一步命令可直接执行收敛，引导充分。

### A-C3（r1「否定词误跳认领 AC 导致 finish E2E 红门由 FAIL 变 PASS」）→ 未闭合（局部谓词修订后可闭）

1. **按 r2 明写规则实跑的判定结果（逐句原文与中间量）**
   探针严格实现 r2 `:163-166`：按 `[。；;，,|\n]` 切分；命中 19 个精确不变短语之一；肯定动词闭集 15 个词中 `修改` 用 `(?<!不)修改`、其余子串匹配；「分句含 AC 且（命中短语 且 无动词）⇒ 跳过」。实测输出原文：

   ```text
   S1 复合否定内部含「修改」
     句: AC-AAA-001 不做修改，本卡保持现状。
     -> claimed=['AC-AAA-001']
        clause='AC-AAA-001 不做修改' acs=['AC-AAA-001'] neg=['不做修改'] pos=['修改((?<!不)修改)'] => 认领
   S2 含不变短语但修改动词不在词表（微调）
     句: AC-AAA-001 逻辑不变，仅微调重试次数。
     -> claimed=[]
        clause='AC-AAA-001 逻辑不变' acs=['AC-AAA-001'] neg=['逻辑不变'] pos=[] => 跳过
   S3 逗号把 AC 所在不变分句与修改动词分句切开
     句: AC-AAA-001 行为不变，仅调整超时上限。
     -> claimed=[]
        clause='AC-AAA-001 行为不变' acs=['AC-AAA-001'] neg=['行为不变'] pos=[] => 跳过
   S4 表格按竖线切分 AC 与描述单元格
     句: | AC-AAA-001 | 语义不变，非本卡范围 |
     -> claimed=['AC-AAA-001']
        clause='AC-AAA-001' acs=['AC-AAA-001'] neg=[] pos=[] => 认领
   S5 括号内逗号切断修饰关系
     句: AC-AAA-001 语义不变（仅收紧超时，参数调小）。
     -> claimed=[]
        clause='AC-AAA-001 语义不变（仅收紧超时' acs=['AC-AAA-001'] neg=['语义不变'] pos=[] => 跳过
   S6 原 r1 病案对照
     句: 修改既有 AC-AAA-001 的入参校验规则。
     -> claimed=['AC-AAA-001']
        clause='修改既有 AC-AAA-001 的入参校验规则' acs=['AC-AAA-001'] neg=[] pos=['修改((?<!不)修改)'] => 认领
   S8 同行一不变一认领
     句: AC-AAA-001 语义不变，本卡实现 AC-BBB-002 的重试。
     -> claimed=['AC-BBB-002']
   ```
   另单独测含作者自有动词闭集内动词的一句：
   `D2-probe: 'AC-AAA-001 语义不变，仅新增超时保护参数。' -> claimed=[]`

2. **两类漏洞的性质与仍存的 Critical 通道**
   - **漏认领（Critical 路径仍通）——主因是 `，`（逗号）切分**：S3 与「`AC-AAA-001 语义不变，仅新增超时保护参数`」里的 `调整`、`新增` **都在作者自己的肯定动词闭集内**，但因为逗号把它们切到了没有 AC token 的第二个分句，第一个分句（含 AC token）被判「无肯定动词」而跳过。这不是生僻词问题，而是极自然的中文句型（「AC-X 语义不变，本卡仅新增/调整某参数」），且直接命中 r1 实测过的链路：`task["acs"]` 少该 AC → `check_e2e_precondition`（`workflow_finish.py:832-868`）不再圈定它的 `red` 行 → `finish`（`:1464-1466` 仅拦 `FAIL`）由阻断变放行。
   - **括号内逗号与表格外宽**：S5 括号内逗号把「收紧」前的修饰结构切断（且 `收紧` 不在动词表）；S2 的「微调」是修改描述但不在 15 个动词闭集。因此 r2 `:167` 的断言「不含肯定动词的修改描述……实际只能是不变声明」**被 S2/S5 实测证伪**。
   - **不变声明反被认领（多认领方向，即 #154 同类残留）**：S1 与 S4 显示 `不做修改` 内的 `修改` 前一个字是 `做` 不是 `不`，`(?!不)` 的负向后行挡不住它，于是闭集自带的 `不做修改` 被自己打败；表格行按 `|` 切开后，AC ID 单元格（`neg=[]`）与写「语义不变」的描述单元格分离，永远不认领不到否定语义。这两个方向是多认领（退回现状、不新造 E2E 漏检），说明谓词与分句切分需要一次对齐，但不是新增假绿。

3. **`_warn_unclaimed_acs` 把 skipped 并入 `excluded` 是否掩盖问题**
   - **不算静默掩盖**：`_warn_unclaimed_acs`（`workflow_plan.py:531-545`）只在 split 分支调用（`:516`，单卡 `:468` 已提前返回），它检查的是确认稿全文提及但组卡未认领的 AC。把 skipped AC 并入 `excluded` 只是去掉「这 AC 是不变声明被跳过」与「这 AC 未被任何组认领」两条口径矛盾的 WARN，前提是被跳过的 AC 仍有自己的 skipped WARN（§3 D 测试 r2 `:237` 明确断言了 `WARN + skipped_acs`）。
   - **两个实现/表述小坑**（记入新增 A-m6）：① `skipped_acs` 元素是 dict `{ac, line, snippet}`，而 `_warn_unclaimed_acs` 的 `excluded` 是字符串集合（`ac not in skip`），直接并入 dict 列表会恒不匹配；② `skipped_acs` 只进 plan JSON（stdout），并不写入 `task.json` 落盘，称「持久信号」言过其实。

4. **finish 不对认领全集对账（列为明确不做）的残余是否可接受**
   - **方向上可接受，但必须以修掉「结构性误跳」为前提**：D-2 本质是文本启发式，做到零误跳成本过高，为它新增一道 finish 门会扩大慢车道门类变更面，本 RFC 克制不扩门是对的；stderr WARN + `skipped_acs` + `reference.md` §12.3 契约同步足以覆盖**罕见残余误跳**（如句子里确实只有「逻辑不变」加未收进词表的生僻修改动词）。
   - 但不能把「逗号一隔就必然误跳」这种高频结构性误跳也当作可接受残余——所以它归在 A-C3 未闭合的必修项里，修掉切分/关联缺陷后，残余风险登记即可接受（同时把 §2.2 `:167` 的「实际只能是不变声明」改为如实描述残余句型）。

5. **最小收敛修法（我已用探针验证有效性，可直接吸收）**
   - **不要把 `|` 当切分符**，避免表格 AC 单元格与描述单元格分家；
   - **按 `。；;，,` 与换行切分后按「AC 归属窗口」合并判定**：含 AC token 的分句，其正/负向判据范围 = 该分句 **加上其后连续的不含任何候选 AC token 的分句**（遇到下一个含 AC token 的分句即停，天然保护 S8 同行多 AC 互不串扰）；
   - **先剥离分句组内命中的精确不变短语，再在剩余文本里查肯定认领动词**（或在 `修改` 正则同时排除 `不` 和 `做`），这样 `不做修改` 不会残留 `修改` 动词；
   - 动词表补充常见参数/行为修改词（如 `微调`、`收紧`、`放宽`、`缩短`、`延长`、`减少`），或在 §2.2 如实登记该残余。
   - 我用上述规则实测 r2 全部 10 个探针句：S1 `不做修改` 正确跳过、S3 `行为不变，仅调整超时上限` 与表格行 `| AC-AAA-001 | 语义不变，非本卡范围 |` 正确跳过、S8 同行一不变一认领只认领 `AC-BBB-002`、S6/S7/S9 修改句均正常认领；仅剩「微调/收紧」两个纯词表覆盖问题，补词或如实登记残余即可。同时补 A-C3 反例测试（含「`AC-X 语义不变，仅调整/新增参数` ⇒ 仍认领」与「`AC-X 不做修改` ⇒ 不认领」）。

### A-C1（r1「事务层 `:985` 把 `obsolete` 强刷 `resolved` 导致事务必回滚」）→ 已闭合

- **`:985` 改写式正确**：r2 `:149` 只把 `status == "open"` 的条目置 `resolved`，`obsolete` 与既有 `resolved` 原样保留。上游 `:882-887` 与 `_decision_replacements` 保证到达 `:985` 时所有仍为 `open` 的条目都有合法 decision 覆盖，所以不会有漏签 `open` 被刷成无 decision 的 `resolved`。
- **`:974-976` 不动是对的**：这三行是 `for conflict ...: if conflict.get("status") != "open": continue`（`bug_backflow.py:974-976` 实测行号精确）——只对 `open` 检查「旧值仍残留/新值未落入文档」。`obsolete` 条目本来就允许文档里还留着 `old` 原文（留痕未改），跳过它正是需要的语义；若误改成检查所有非 `resolved` 条目反而会卡住事务。r2 明确不动，正确。
- **`:986-987` 与 `:1012-1015` 核验**：
  - `:986-987` 改的是 `record["impact"]` 的 `action`（`update`/`confirmed`），而 `record["impact"]` 在进入事务前已被 `atlas_bug.py:515` 整体替换为**本轮** `impacts`（不含已转 `obsolete` 冲突的 pending impact，故 ready/applied 下 schema `impact.action enum ["update","confirmed"]`（`record.schema.json:207`）与 runtime `bug_record.py:539-540,547-554` 都通过）。
  - `:988-992` 与 `:1012-1015` 两次 `write_record` 都会跑 `validate_record`：`ready/applied` 分支只拒绝 `status == "open"`（`bug_record.py:541-542`）和缺 decision 的 `resolved`（`:545-546`），不拒绝 `obsolete`；schema 侧 `:209` 由 `const: resolved` 改 `enum: [resolved, obsolete]` 与之一致（`tests/test_bug_record_schema.py:125` 的 `const` 断言同步列入 §3 改动，r2 `:151`、`:227`）。
  - 全仓 grep `"resolved"` / `CONFLICT_STATUSES`：冲突状态消费者只有 `bug_backflow.py:985`、`bug_record.py:23/392/545`、`atlas_bug.py:525,534`（`atlas_bug.py:534` 的 `same` 下 pending→update 分支：对 `obsolete` 条目本轮无对应 pending impact，因为 `record["impact"]` 已换成本轮产出，不会误触），无其它隐含的「非 open 即 resolved」假设。
- **真实事务端到端实测（内存仅扩展 `CONFLICT_STATUSES` 加 `obsolete` 并替换 `:985` 为 r2 表达式）**：
  ```text
  run1 rc: 2
  run2 analysis rc: 2
  run3 decision apply rc: 0 backflow_status: applied
  persisted conflicts statuses: [('/api/login-retry', 'resolved'), ('/api/other-thing', 'obsolete'), ('', 'resolved')]
  validate_backflow findings: []
  ```
  落盘与重读后 `obsolete` 仍为 `obsolete`，`applied` 与 `validate_backflow` 均零 findings，r1 路径彻底堵死。

## 新增 Findings（如有）

| 编号 | 级别 | 核心问题 | 证据 | 建议处置 |
|---|---|---|---|---|
| A-M8 | Major | **F 承诺的「根下同名目录回落逻辑形态」按 r2 指定的插入点与回落方式在控制流上不可达，同名目录场景测试必红（或无上限重试打转）。** 原因：`resolve_requirement_argument` 在 `:1526-1528` 先跑 `detect_requirement_root(root / text)`，只要项目根下存在同名目录且里面有 `requirement.md`，就直接返回该非法实体目录（`direct`），**根本走不到 `:1536` 的新逻辑形态分支**。随后 `_resolve_plan_requirement` 在 `:364` 布局校验返回 None 按 r2「回落重试逻辑形态」，若重试还是调用 `resolve_requirement_argument(root, raw_req)`（它没有跳过 `direct` 的参数），必返回同一个非法 `direct`，终选再过 `resolve_requirement_root` 仍为 None → 报错而非解析成功；若实现成循环重试则无上限打转。r2 §3 F 测试却明确列了「根下同名目录回落逻辑形态」，承诺与给定机制脱节。 | 代码：`_support/workflow_plan.py:1523-1538`（`:1526-1528` `direct is not None` 即 `return direct, "ok"`；r2 新分支插入点 `:1536`–`:1537` 在早退之后）、`scripts/atlas_workflow.py:331-369`（`:333` 调 `resolve_requirement_argument` 无跳过参数，`:364` 布局校验）。临时宿主实测（在 `product/requirements/demo-req/bugs/BUG-20261229-01` 之外另建根下 `demo-req/bugs/BUG-20261229-01/requirement.md` 同名干扰目录）：<br>`resolve_requirement_argument result: ('.../demo-req/bugs/BUG-20261229-01', 'ok')`<br>`resolve_requirement_root(root, req_root) is None: True`<br>`Retry returns identical invalid direct: True is valid logical target: False` | 最小修法（二选一写进 §2.1-F）：(a) 给 `resolve_requirement_argument` 加 keyword-only 参数 `allow_direct: bool = True`，`:1526` 判断改为 `if allow_direct:`，`_resolve_plan_requirement` 回落时调 `resolve_requirement_argument(root, raw_req, allow_direct=False)` 并统一走 `:364` 终检（默认参数保持另外三个调用点现状不变）；(b) 在 `resolve_requirement_argument` 内部对 `direct` 增加 `resolve_requirement_root` 合法性判断、非法时不早退而继续走后续逻辑分支（注意这会让四个调用点都对同名干扰目录直接解析到逻辑落点，需同步说明口径）。修后用 r2 已有的「根下同名目录回落逻辑形态」测试验证。另注：F 新分支内 `_requirements_base(root)` 调用建议包 `try/except (LayoutError, OSError)` 返回 None（对齐 `:1531-1534`），避免布局损坏时从 `:1533` 捕获后又在新分支裸抛（虽 `main()` 在 `atlas_workflow.py:2646-2647` 会捕获 `LayoutError` 转 `die`，非 fail-open，但统一干净）。 |
| A-m5 | Minor | **`hit_path` 迁往 `change_set.py` 落位单源时，原模块 `workflow_context.py` 的内部引用与外部导入重定向未列入改动面，直接搬移会 `ImportError` 或留下双实现。** `hit_path` 当前定义在 `workflow_context.py:252`，依赖同文件私有辅助 `_norm_glob`（`:171`）、`_is_wildcard`（`:181`）、`_glob_regex`（`:186`）；现有消费方 `workflow_progress.py:34`（`from _support.workflow_context import hit_path`）、`scripts/atlas_review.py:275`（函数内从 `workflow_context` import `hit_path`）以及 `workflow_context.py` 自身 `:274,318` 都在用。r2 §3 B 只列了 `_support/change_set.py`，没列 `workflow_context.py` 的保留 re-export 或内部引用改写。 | 代码位置见上（grep `hit_path` 结果：`workflow_context.py:252,274,318`、`workflow_progress.py:34,60`、`atlas_review.py:275,280`）；§3 B（r2 `:226`）代码逻辑清单只列 `change_set.py`（`hit_path` 落位单源）。已核对 `change_set.py` 与 `workflow_context.py` 当前互不 import，搬迁无循环依赖。 | 在 §3 B 补一句落位方式：把 `hit_path` 及其三个私有匹配辅助一并单源迁到 `change_set.py`（或在 `change_set` 内自包含实现），并在 `workflow_context.py` 保留 `from _support.change_set import hit_path` 的 re-export（内部 `:274,318` 与 `atlas_review.py:275` 无需改也持续可用），补一条 `from _support.workflow_context import hit_path` 兼容 import 断言（回退层：子案 B `hit_path` 单源落位）。 |
| A-m6 | Minor | **D-2 `skipped_acs` 的两处实现/表述小坑：** (1) 类型不匹配风险——`skipped_acs` 是 dict 列表 `{ac, line, snippet}`，而 `_warn_unclaimed_acs` 的 `excluded` 形参按字符串集合做 `ac not in skip`；若直接把 dict 列表并入 `excluded` 会恒判不在集合中，口径矛盾的「未被任何组认领」WARN 依旧发出。(2) 「持久信号」措辞不实——`skipped_acs` 只加在 plan JSON（stdout）中，未写入 `task.json` 等盘上文件；不用 `--json` 或调用方不落盘保存时，收口后盘上没有任何「曾跳过 AC」的记录。 | RFC r2 `:168`（`skipped_acs: [{ac, line, snippet}]`、`_warn_unclaimed_acs` 并入 `excluded`、称「持久信号」）；`workflow_plan.py:168-170`（skipped 元素结构由 r2 自定义）与 `workflow_plan.py:536-539`（`skip = excluded or set()`、`ac not in skip` 按字符串元素比较）。 | §2.1-D 写明传给 `_warn_unclaimed_acs` 的是 `{s["ac"] for s in skipped_acs}` 字符串集合；「持久信号」改为准确措辞（如「plan JSON 结构化信号 + stderr WARN」），或把 `skipped_acs` 作为可选只读字段同步写入 `task.json` 使其真正持久可审（回退层：子案 D-2 可见性契约）。 |
| A-m7 | Minor | **§3 D 列 `requirement_change_package_summary`「同口径」有歧义，若理解为摘要也按 D-1 反查会撞「键缺 ⇒ null」硬钉测试。** `requirement_change_package_summary`（`workflow_plan.py:842-871`）现行契约是 `affected_domains` 键缺返回 `None`、键在值空返回 `[]`（docstring `:846` 明写），并有测试 `test_atlas_workflow.py:3975`（`assert ...["affected_domains"] is None`）与 `:4196`（closeout `change_package` 同断言）钉死。若 §3 D 的「同口径」指摘要也走「键缺 ⇒ 反查建议值」，`None` 会变成列表而打红这两条未列入 §3 测试清单的用例，且违背「摘要读机器行」的原定位（r1 §1.4 病案正是摘要读机器行）。 | RFC r2 `:228`（D 代码逻辑末尾列 `requirement_change_package_summary` 同口径）、`:155-160`（三态规则未提 summary）；代码 `workflow_plan.py:845-855`；测试 `tests/test_atlas_workflow.py:3967`（docstring「键在值空 ⇒ []（已声明空）；键缺 ⇒ null」）、`:3975` 与 `:4196`（`is None` 断言）。 | 一句话澄清口径：若 summary 继续只反映机器行原值（键缺仍为 `None`，与 `task.json` 的建议默认值各司其职），就在 §3 D 去掉 `requirement_change_package_summary` 或注明「仅切分复用 `_parse_domain_list`、键缺仍 `None`」；若确实要让 summary 同步反查，则须同步声明修改「键缺 ⇒ null」契约并把 `:3975`、`:4196` 列入 §3 测试更新（回退层：子案 D-1 JSON 摘要契约）。 |

## 核验通过项

1. **C 的两处核心修补（A-C1、A-C2）经真实代码端到端复跑通过**
   - 已在 `/tmp` 临时宿主中仅对内存中的函数源码施加 r2 指定的两处修改（`:985` 只刷 `open`、合并层 `if not args.decision_file` 转 `obsolete`）并扩 `CONFLICT_STATUSES`，调用真实 `atlas_bug.run`（除该 merge 块外逐行一致）、真实 `_decision_replacements`、真实 `_apply_transaction` 与真实 `validate_backflow`：分析跑 1 obsolete + 2 open → 带决策全签剩余 open → rc 0、`backflow_status = applied`、盘上 `obsolete` 仍为 `obsolete`、`validate_backflow findings: []`。
   - 「先带部分决策跑 → 被拒且盘上零变化 → 无决策分析跑转 obsolete」时序实测成立；`unchanged` 幂等返回不降级盘上 `needs_decision`，也不让 `validate_backflow` 放行。

2. **A 子案与 progress 的判据一致性、B 的前置过滤与非 blob 豁免位置核对通过**
   - `_scope_matches`（`workflow_finish.py:375-382`）改 `extra_bug or extra_card` 后，`extra_card` 非空且 `parts` 空时直接走 True 分支，不再进 `:380` 兜底；`workflow_progress.py:378` 在 `parts` 空且 `staged_set != recorded` 时返回 `(False, "")`（未漂移）。证伪 #2 第二支与 §3 A 测试精确覆盖。
   - B 将排除集按精确文件路径并入 `source_snapshot` 的 `artifact_paths`：核对 `bug_backflow.py:472-481`，`:473` unsupported 检查条件为 `e["path"] not in artifact_paths and e["obj_type"] != "blob"`，`:480` 收集 `implementation_files` 前同样跳过 `artifact_paths`，故其它卡 symlink/gitlink 不会炸本节点、diff 与 `sha256` 在过滤后计算；solution 分支 `:1222` 不介入正确（其 `implementation_files` 恒空且 sha 哈希键是 `solution_files`）。

3. **D-1 三态规则与 `reference.md` / 契约 / 下游消费的一致性较 r1 明显改善**
   - 「键在有值用 `_parse_domain_list`、键在值空尊重 `[]`、键缺才反查」消除了 r1 与「键在值空 = 已声明空」契约的冲突；`:568`（`primary_domain`）与 `:569`（`affected_domains`）引用主语已纠正；`lay.facts_dir` 属性在 `layout.py:190` 真实存在；§2.3 如实登记 `affected_domains` 变化对 `select_specs(domains=...)` 注入与 `prd.md`「通用」渲染的影响，不再打包票「一定变对」。
   - D-3 撤销后不再扩 `REQUIREMENT_FIELD_KEYS`，避免了 `test_atlas_workflow.py:3820` 等四处 12 键硬钉联动。

4. **E 类型门防呆与 F 回落安全约束的方向核验通过**
   - E 移到 `:376-378` 类型门后，旧顶层变更/缺陷（`类型` ∈ `REPORT_PATH_CHOICES`）不进入新分支，`--requirement` 一致性校验（`:379-381`）与 `--stage` 更新（`:427-431`）保持原行为；证伪 5 与守恒测试方向正确。
   - F 回落三约束中「不吞 `LayoutError`/`OSError`」核验安全：`LayoutError` 即使从新分支抛出，`atlas_workflow.py:2646-2647` 外层 `except (PlanError, LayoutError)` 也会转 `die`（非 fail-open），§4.5 证伪 6 的判据（`expected_if_false = 未 die 而是回落解析成功`）能成立地区分 fail-open。

5. **r1 Major/Minor 其余闭合项复核**
   - A-M1（`extra_card` 进尾部 True 条件）、A-M2（活跃卡 `include_archived=False` 与集合差原则）、A-M4（`recall.py:416` 同源改 `resolve_ac_domains` 且列入改动面）、A-M5（D-3 撤销消解）、A-M7（G3 同构撤出留出、A 按单案修复口径、账本专业写法区分）均已落入 §2/§3 正文与测试/证伪条件，非仅 §6 自述。A-m1/A-m2/A-m3/A-m4 所指行号、尾斜杠、archive 占位符、切分函数、schema 区间均已核对准确。

## 结论

r2 对 r1 的 14 条 findings 已实质闭合 **13/14**：两处 C 相关的 Critical（A-C1 事务落盘、A-C2 判据基准）修法正确，我在临时宿主用真实事务与验证函数复跑确认闭环；Major/Minor 的绝大多数也准确落进了 §2.1 定案、§2.2 证伪、§2.3 兼容与 §3 测试面。整体架构方向与范围不需要推翻重来。

但按 r2 现文直接落刀仍有 **一处 Critical 未闭合 + 一处 Major 新增控制流缺陷** 会直接导致门假绿或测试失败：

1. **A-C3（未闭合，Critical）**：D-2 按 `。；;，,|` 切分句把 AC 与同行后段的肯定动词切开，实测 `"AC-AAA-001 语义不变，仅新增超时保护参数"`（`新增` 在作者自己的动词表内）仍判跳过，缩小 `task.json.acs` 并使 finish 的 E2E `red` 门可被绕过；另有 `不做修改` 与 `(?<!不)修改` 自撞、表格按 `|` 切开 AC 与描述。需按上文「A-C3 专项」给出的最小修法（不拆 `|`、AC 分句向后合并到下一个含 AC 分句之前、先剥离不变短语再查动词、补参数修改动词或如实登记残余）修订谓词，并补对应反例测试与证伪条件。
2. **A-M8（新增，Major）**：F 的「根下同名目录回落逻辑形态」因 `:1526-1528` 的 `direct` 早退在所述插入点/重试方式下走不到，给 `resolve_requirement_argument` 加 `allow_direct` 参数（或在函数内对布局非法 `direct` 继续下行）修复后其已列测试才能通过。
3. **顺手收敛 3 条新增 Minor（A-m5 `hit_path` 迁移 re-export、A-m6 `skipped_acs` 集合类型与持久措辞、A-m7 `requirement_change_package_summary` 键缺 `None` 口径）**，以及 A-M3/A-M6 理由里注明的 `source_equivalent` 两处调用同步传参、`field_findings` 优先两个小实现提醒。

完成上述局部修补并落入正文与测试清单后，可转为**通过**并落刀（落刀批仍需按 r2 §4.5 把 A 单案修复对应的 QUEUE 观察行具体 owner、补验期限与残留风险填齐）。
---

<!-- 以下为 r3 确认报告，由主会话按评审回复原文代为落盘，正文零改动。 -->

# REVIEW-20261229-01-a · A 路 r3 确认（RFC-20261229-01 r3）

- **冻结哈希**：`c1fb931bcddb459e`（`shasum -a 256` 实测完整值 `c1fb931bcddb459e19f2c4d141a78f8fd69c1129da4c7f453d653b70b3e18cdb`，与给定冻结值一致）
- **结论**：通过
- **统计**：确认项 3/3 闭合；新增 Critical 0 / Major 0 / Minor 0

> 只读声明：全程未修改、创建或删除仓内任何文件，未做任何 git 写操作；探针均以 `python -B`（`PYTHONDONTWRITEBYTECODE=1`）在 `/tmp` 临时宿主中运行，内存内补丁不改源仓文件。确认项之外未重做全量复评，但顺带核对了 r3 §3 中与前次小提醒对应的两行（`hit_path` 不搬直接 import、五处 `_emit` 含 `:563-564`、`source_equivalent` 两处传参与 `requirement_root` 归一、summary 不动、D-2 可见性改「结构化信号 + WARN」）均已落字，无新风险。

## 1. A-C3 余项（含逐句探针输出原文）

**判读依据（r3 §2.1-D-2，r3 `:163-171`）**——严格按 r3 文字实现探针，未沿用任何自带修正：
- 切分：按 `。；;，,` 与换行切分，`|` 不切。
- AC 归属窗口：含某 AC token 的分句 + 其后连续不含任何候选 AC token 的分句（遇下一个含候选 AC token 的分句即停）。
- 判定：窗口命中精确不变短语闭集 且 剥离全部命中不变短语后的剩余文本不命中肯定认领动词闭集 ⇒ 不认领；否则认领。
- 两个闭集：逐字取 r3 `:167-168` 的 19 个不变短语（其中 `不变` 按「后接分隔符 / 结尾 / 右括号，排除不变量/不变式」实现为 `不变(?=$|[\s，。；、：|）)])` 正则项，与其余 18 个字面短语组成长度降序单一正则，命中与剥离共用同一正则保证严格一致）与 24 个肯定动词（`修改` 正则按「负向后行同时排除 `不` 与 `做`」写为 `(?<!不)(?<!做)修改`）。
- 输出顺序：与原 `_mentioned_acs` 一样按 `candidates` 顺序输出最终认领集；若某 AC 在一个窗口被跳过、在另一个窗口被认领，只进最终 `claimed`、不重复进 `skipped`（见末尾一行实现注记）。

**逐句实跑输出原文**（`claimed` 为认领结果，`skipped` 为被跳过明细；候选集 `["AC-AAA-001", "AC-BBB-002"]`）：

```text
S1 'AC-AAA-001 不做修改，本卡保持现状。' -> claimed=[] skipped=["AC-AAA-001(窗口='AC-AAA-001 不做修改，本卡保持现状',剥离后='AC-AAA-001  ，本卡保持现状')"]
S2 'AC-AAA-001 逻辑不变，仅微调重试次数。' -> claimed=['AC-AAA-001'] skipped=[]
S3 'AC-AAA-001 行为不变，仅调整超时上限。' -> claimed=['AC-AAA-001'] skipped=[]
S4 '| AC-AAA-001 | 语义不变，非本卡范围 |' -> claimed=[] skipped=["AC-AAA-001(窗口='| AC-AAA-001 | 语义不变，非本卡范围 |',剥离后='| AC-AAA-001 |  ，  |')"]
S5 'AC-AAA-001 语义不变（仅收紧超时，参数调小）。' -> claimed=['AC-AAA-001'] skipped=[]
S6 '修改既有 AC-AAA-001 的入参校验规则。' -> claimed=['AC-AAA-001'] skipped=[]
S7 '保持 AC-AAA-001 兼容但修改超时上限。' -> claimed=['AC-AAA-001'] skipped=[]
S8 'AC-AAA-001 语义不变，本卡实现 AC-BBB-002 的重试。' -> claimed=['AC-BBB-002'] skipped=["AC-AAA-001(窗口='AC-AAA-001 语义不变',剥离后='AC-AAA-001')"]
S9 '本卡实现 AC-AAA-001 新逻辑并沿用既有表结构。' -> claimed=['AC-AAA-001'] skipped=[]
S10(补) 'AC-AAA-001 语义不变，仅新增超时保护参数。' -> claimed=['AC-AAA-001'] skipped=[]
(i) '既有 AC-AAA-001 语义不变。' -> claimed=[] skipped=["AC-AAA-001(窗口='既有 AC-AAA-001 语义不变',剥离后='既有 AC-AAA-001')"]
(ii) 'AC-AAA-001 与 AC-BBB-002 语义不变。' -> claimed=[] skipped=["AC-AAA-001(窗口='AC-AAA-001 与 AC-BBB-002 语义不变',剥离后='AC-AAA-001 与 AC-BBB-002')", "AC-BBB-002(窗口='AC-AAA-001 与 AC-BBB-002 语义不变',剥离后='AC-AAA-001 与 AC-BBB-002')"]
(iii) 'AC-AAA-001 的不变量校验本卡实现。' -> claimed=['AC-AAA-001'] skipped=[]
(iv) 'AC-AAA-001 不涉及，本卡只做样式。' -> claimed=[] skipped=["AC-AAA-001(窗口='AC-AAA-001 不涉及，本卡只做样式',剥离后='AC-AAA-001  ，本卡只做样式')"]
```

**方向核对结论：14/14 全部符合预期与 r3 自身规则，无任何一句方向错，A-C3 余项闭合。**
- 我 r2 指出的三类关键路径全部堵死：逗号切开后动词救不回（S3、补句 S10）、`不做修改` 内部残留 `修改` 自撞（S1）、表格 `|` 拆开 AC 与不变声明（S4）均已按预期判定。
- 四句专项核对：(i) `既有` 不再触发否定、但同窗口的 `语义不变` 生效 ⇒ 不认领 ✓；(ii) 两 AC 共窗口同跳过 ⇒ 两个都不认领 ✓；(iii) `不变` 后接 `量` 不命中裸 `不变` ⇒ 认领 ✓；(iv) 归属窗口虽把「本卡只做样式」并入窗口，但 `做/只做` 不在动词闭集，剥离 `不涉及` 后无动词 ⇒ 不认领 ✓。
- 与 r2 验证修法的差异：r3 仍按 `，` 切分，但靠「窗口向后延伸到下一个含 AC 分句之前」把无 AC 的后续分句并回同一 AC 的窗口（与我 r2 自测的 `judge_v2` 同构），且动词闭集补入 `微调/收紧/放宽` 等词，因此 S2/S5 这类含动词句按 r3 明写的「含动词的不变声明认领 = 现状」方向认领，符合规则且不误漏。
- 一行非阻塞实现注记（不另立 finding）：实现 `_mentioned_acs` 返回 `(claimed, skipped_acs)` 时，最后应以最终 `claimed` 集合过滤一遍 `skipped_acs`（同一 AC 多处提及且一处跳过、一处认领时，避免它同时出现在 `acs` 与 `skipped_acs` 中造成 JSON 自相矛盾）。

## 2. A-M8（含两个场景实跑输出原文 + 三调用点副作用核对）

**内存补丁方式**：用 `inspect.getsource(wp.resolve_requirement_argument)` 在内存中把 `:1526-1528` 替换为「`direct is not None` 且 `try: resolve_requirement_root(root, direct) is not None`（`except (LayoutError, OSError)` 置 False）才 `return direct, "ok", [direct]`」，并在 `:1536` 与 `:1537` 之间插入「`try: _logical = resolve_requirement_root(root, _requirements_base(root) / text)`；`except (LayoutError, OSError): return None, "absent", []`；`_logical is not None` 则返回 `(_logical, "ok", [_logical])`，否则继续下行」。随后把该补丁函数同时挂到 `_support.workflow_plan` 与 `scripts.atlas_workflow` 的 `resolve_requirement_argument` 引用上实跑（只改内存）。

**场景一：项目根下同名干扰目录 + 资产根内真落点（实跑输出原文）**

```text
Scene1 unpatched _resolve_plan_requirement: None 需求落点路径非法：/private/var/folders/2g/d06n3cgn2q90fwhv4_x0zl5c0000gn/T/r3f-s1-8fnrf3k0/demo-req/bugs/BUG-20261229-01（须位于配置资产根的 requirements/<slug>/）
Scene1 patched _resolve_plan_requirement: /private/var/folders/2g/d06n3cgn2q90fwhv4_x0zl5c0000gn/T/r3f-s1-8fnrf3k0/product/requirements/demo-req/bugs/BUG-20261229-01 None
Scene1 resolved == real asset node: True not decoy: True
```
- 未打补丁时确如 r2 所判返回「需求落点路径非法」；打上 r3 方案 (b) 后，根下同名干扰目录未通过 `resolve_requirement_root` 闸、不早退，继续下行到新逻辑分支，解析到 `product/requirements/demo-req/bugs/BUG-20261229-01` 资产根内真落点（与 `make_bug_node` 建的真落点 `resolve()` 相等、与干扰目录不相等），`_resolve_plan_requirement` 返回 `(真落点, None)`。

**场景二：`LayoutError` 场景仍 die 不回落（实跑输出原文）**
- 分别测了两种 `LayoutError` 来源：真实布局破坏（把宿主 `product/requirements` 替换为指向项目外目录的 symlink，触发 `_requirements_base` 的「不得经 symlink 逃逸」`LayoutError`）与直接注入 `_requirements_base` 抛 `LayoutError`。两组都跑了 `_resolve_plan_requirement` 与真实 `_plan` 调用链：

```text
Scene2a real symlink LayoutError _resolve_plan_requirement: (None, '需求落点引用无法解析：demo-req（需求直填文本/普通文件通道已退役）；先运行 `atlas workflow requirement --slug <slug> --text <文本>` 建需求落点，置 **状态**：已确认 后再运行 plan --requirement <落点>') is None req_root: True
Scene2b LayoutError _resolve_plan_requirement: (None, '需求落点引用无法解析：demo-req/bugs/BUG-20261229-01（需求直填文本/普通文件通道已退役）；先运行 `atlas workflow requirement --slug <slug> --text <文本>` 建需求落点，置 **状态**：已确认 后再运行 plan --requirement <落点>') req_root None: True
Scene2b _plan return code: 2
```
（注：上面返回串里的「退役」后缀是因为探针只内存替换了 `resolve_requirement_argument`，未同步替换 `atlas_workflow.py:359-362` 的旧报错后缀；落刀按 r3 `:185` 对含分隔符报错去掉该后缀即可，不影响安全性判定。另脚本首行 stderr 的 `ERROR: 需求落点引用无法解析…` 即 `Scene2b _plan` 内 `die(req_err)` 打出的错误文本，`die` 返回退出码 `2`。）

结论：`_requirements_base` 抛 `LayoutError` 时，`direct` 闸、`:1532` 原 `resolve_requirement_root` 闸与新逻辑分支的 `try/except (LayoutError, OSError)` 全部接住并返回 `req_root=None`，`_resolve_plan_requirement` 返回错误串，`_plan` 经 `die` 返回退出码 `2`——**仍 die，不回落解析成功**，满足 r3 证伪条件 #6（`expected_if_false = 未 die 而是回落解析成功`）。A-M8 闭合。

**方案 (b) 对另外三个调用点（`fact-snapshot:1986` / `sync-changes:2020` / `preview:2076`）的副作用核对**
- 这三个调用点都直接调用共享的 `resolve_requirement_argument`，随后各自做 `resolve_requirement_root(root, req_root)` 复核（`scripts/atlas_workflow.py:1990`、`:2024-2028`、`:2080`），因此它们**也会**享受到 `:1526` `direct` 合法性闸与 `:1536` 新逻辑分支。实测对比（共用它们的后置布局校验条件）原文：

```text
3-callers shared check arg='demo-req/bugs/BUG-20261229-01': old_ok=False new_ok=True old_state=ok new_state=ok same_path=False
3-callers shared check arg='demo-req': old_ok=True new_ok=True old_state=ok new_state=ok same_path=True
3-callers shared check arg='BUG-20261229-01': old_ok=True new_ok=True old_state=ok new_state=ok same_path=True
Valid direct path unchanged: True
```
（注：第一行 `arg='demo-req/bugs/BUG-20261229-01'` 是在宿主根下已放置同名干扰目录时测的：旧版 `old_state=ok` 但路径是非法根下目录故 `old_ok=False`；新版 `same_path=False` 是从非法干扰目录改道到了资产根真落点，`new_ok=True`。后两行未放干扰路径的普通裸 slug/ID 均 `same_path=True`。）
- 副作用分类结论：**无安全副作用，无 fail-open**：
  1. **合法实体路径**：过 `direct` 闸原样早退，路径与状态逐字节不变（`Valid direct path unchanged: True`）。
  2. **纯逻辑形态引用**：原本因项目根缺该目录而报错的 `<base>/<container>/<ID>`、`archive/...`，现在三个入口与 plan 一样解析到资产根内合法落点——这是 F 明示的「四个调用点自动受益」，不是意外副作用；且 `sync-changes` 等对 `<base>/changes/<CHG>` 取 `requirement_lineage_base` 的逻辑与传完整实体路径时完全一致，归档 base 只读门（`:2034-2035`）等后续业务门仍在。`fact-snapshot` 写快照、`sync-changes --apply` 写并操作作用于解析后同一合法节点。
  3. **裸 slug 多命中 `ambiguous` 契约未被新分支吞掉**：新分支虽然不做外层形状正则（裸 slug 也会进 `_requirements_base / text`），但 `resolve_requirement_root_by_slug` 遇到活跃+归档碰撞时返回 None（`workflow_plan.py:1615-1618`），会继续下行到原裸 slug 分支得出 `ambiguous`。实测宿主（同时建活跃 `demo-req` 与 `archive/2026-12/demo-req`）输出：`bare slug collision orig: ambiguous patched: ambiguous`——保持 fail-closed 多候选语义不变。
  4. 唯一需知悉的解析优先级变化：本地布局非法的同名目录不再遮蔽合法逻辑引用而直接报错，而是改道到资产根内同名合法落点（对写命令同样如此）；目标必过 `resolve_requirement_root` 合法闸与后置业务校验，方向与 r3「不被非法本地同名目录卡死」的设计意图一致，可接受。

## 3. §4.5 文字

**A 的 `单案修复（无留出集）`（r3 `:268`）——够收口用。**
- **选择理由与三态口径**：明写「方案自定，不推给评审人」（r3 `:267`），A 的理由与 r2 两路复评结论一致（同一 `startswith(".atlas/tasks/")` 前缀分支 + 尾部放行条件，G1 与归档 G3 同走 `extra_other` 同构，不硬凑闭族），不再宣称闭族。
- **残留风险**：写明了具体未覆盖组合（「finish 归档索引迁移 + 未暂存卡面 + 审查产物」）与现有兜底（白名单钉 M327、A 的另一卡代码未审守恒断言、progress 同判断言）——具体可核对，不空泛。
- **观察行五要素**（对照 `AGENTS.md` 观察项硬要求）逐项齐全且有具体值：
  - owner：`@sunwenzhe`
  - 补验期限：`2027-01-31`
  - 升室判据：`任一真实采纳仓出现「卡面放行后产品代码漏审且 verify PASS」实证 ≥1 例`（正对准 A 放行后最需要防的假绿风险，可观测可判）
  - 出室判据：`升室或至期零实例归档`
  - 车道：`【慢车道：契约/门禁面】`（与 A 改封口门慢车道一致）
  - §3 账本行（r3 `:237`）也已列入这条单案修复观察行，且区分了观察行出室与工单核销两种写法。
  - 非阻塞执行注记：落刀批经 `atlas_ledger.py append` 落 `QUEUE.md` 时，按 `QUEUE.md:104` 现行机器行格式补齐「标题前缀 + 车道标签 + `升室判据：`/`出室判据：` 字段冒号 + `｜` 分隔」（r3 用 `升室判据 =` 是散文表述，落盘时对齐机器行分隔格式），append 到文件尾后按 `duty-review/README.md` §3 归位观察室即可。

**B/C「候选闭族，留出案由落刀后 fresh-context 审查者构造并当场重放」（r3 `:269-270`）——可接受。**
- 独立性更有保障：留出案不再由实现作者自造自证，而是交给步骤 3 的 **fresh-context 独立审查者**（符合 `shared/independent-review.md:106` fresh context 硬要求）构造并当场重放，逐条判定「判据输出翻转 / 变异增量杀伤 / 结构不可达」三条。
- 有防硬凑降级兜底：判不出可行留出集 ⇒ 自动转 `单案修复` 并同样挂观察行、写残留风险；三态结论落刀批实跑后才填，未跑不预判（r3 `:264` 的三态未预判纪律也由 `:269` 保留）。
- 概念混淆已清理：r3 `:270` 把原先混称的「反面包（两版均 PASS）」改名为「行为对照（pre/post 两版表现一致，非闭族『反面包』）」，正面回应了 r1 B-M8 的「反面包」概念指摘。
- 非阻塞落刀注记：落刀批 fresh-context 审查者做 B/C 闭族终判时，按闭族契约核对「反面包」项是否须由变异注入/退化判据红承担（不能把 `:270` 的两版一致行为对照直接当作闭族反面包红），确认满足后再在 `bugs.md` 挂 `留出验证` 指针行。

## 新增 Findings（如有）

无新增 Critical / Major / Minor。上文三条仅属落刀执行注记（`skipped_acs` 最终去重、`atlas_ledger.py append` 行格式对齐、闭族反面包判据归位），均不改变 r3 设计正确性，不阻塞通过。

## 结论

**通过。**
- 三项确认全部闭合：A-C3 余项按 r3 正文原样实现跑 14 句（S1–S9 + 补句 + (i)–(iv)）全部方向正确，无逗号切分漏认领、无 `不做修改` 自撞、无表格 `|` 分家，Critical 误漏认领路径已封住；A-M8 采用方案 (b) 后同名干扰目录实测解析到资产根内真落点、两类 `LayoutError` 场景实测经 `_plan` 返回 `die` 退出码 2 不回落，另外三个调用点无安全副作用且保留 `ambiguous` 语义；§4.5 的 A 单案修复理由/残留风险/观察行五要素齐可收口，B/C 交给落刀后 fresh-context 审查者当场构造重放并带降级兜底的路径可接受。
- 至此 A 路 r1（14 条）与 r2 复评（A-C3 余项 + A-M8 + A-m5/m6/m7）全部闭环。可按 r3 落刀；落刀批按上述三条执行注记对齐 `skipped_acs` 去重、`QUEUE.md` 机器行格式与闭族反面包终判即可。