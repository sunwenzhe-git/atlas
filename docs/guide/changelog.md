> **本页为生成物，请勿手改。** 由 `scripts/release.py` 从根 `CHANGELOG.md` 生成；要改请改根文件。

# 更新日志 (CHANGELOG)

本项目遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/) 语义化版本规范与 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.0.0/) 变更记录规范。

---

## [v0.7.0-beta.17] - 2027-01-02

- fix(workflow): 必须写回的末卡在归档前检查旧稿缺字段；已归档卡改稿后，`verify` 和 `finish` 都给出暂存复审指令，写回失败返回非零。非拆分单卡首次预填，重跑 `plan` 保留人工领取范围和覆盖证据（#191、#192）。

- fix(review-scope): 修复 `_support/review_scope_core.py::_resolve_commit` 在 SHA-256 仓库存在真实提交时，因 64 位 OID 未匹配 40 位正则而落入 `allow_unborn_head` 静默返回空串的缺陷；`rev-parse --verify` 成功后若非 40 位提交 OID 直接抛 `ScopeError`，未出生 `HEAD`（`rev-parse` 非零且 `symbolic-ref` 有效）行为保持不变。
- fix(change,backflow): 打通多仓/独立嵌套子仓的变更回推链路（`RFC-20270101-02` / #190，钉 `M481`–`M484`）：`atlas change` / `atlas bug` 新增 `--tree` 并与 `atlas workflow verify` / `finish` 共享树解析、强规范化与逐树重钉（`solution` 节点前置判定且不透传成员 `--tree`）；`record.schema.json` 与 `bug_record.py` 增加可选多树字段 `source.trees` 与共现必填 `implementation_files[].tree`（`schema_version` 仍为 `1`，单树保持 100% 字节兼容）；`_diff_chunks` 与 `index_worktree_findings` 改为逐树执行并防路径穿越/中间目录 symlink，`validate_backflow` 无论是否传 `review_data` 均重钉并比对 `review_scope.trees`，`seal_bug_anchor` 拒用单树封口 `staged` 多树台账；`other_increment_doc_excludes` 排除 `<assets_root>/requirements/_index.md`（仅 `blob`，不吞 symlink）；SHA-256 多树 `staged` 显式 exit 2 拒止。升级注意：新版多树 `record.json` 含 `source.trees`/`tree`，旧装配副本需跑 `install.py --update`。

## [v0.7.0-beta.16] - 2027-01-01

- fix(workflow): 初始需求带写回骨架，已声明域的确认稿在建卡和末卡归档前核对写回格式；预演不落盘，归档受阻卡给出暂存复审指引。单卡自动预填领取表与覆盖矩阵。结构基线按暂存代码摘要核对，纯暂存可刷新，基线落后返回 2，不计实现失败；成员锁兼容旧提交号（#186–#189）。
- docs(duty-review): 收录四项工程实践分析及评审结论，更新巡检队列和观察清单。

## [v0.7.0-beta.15] - 2026-12-31

- test(ci,release): 修复 Windows CI 上 golden_preflight 测试组入口误报「要求干净工作区」（新钉 M470）：测试自造仓混有 LF/CRLF blob，`git clone` 未自带 `-c core.autocrlf=false` 时，Windows runner 全局 `autocrlf=true` 的初始检出把 LF 文件转成 CRLF 落盘，`_repo_state` 随即判脏；clone 现自带 local 配置，并以 `GIT_CONFIG_GLOBAL` 复刻 runner 环境的回归钉保证 POSIX/Windows 双平台可复现。
- feat(workflow): `progress` 在进行中的任务卡上只读整理本节点领取条目原文、卡上验收标准定义、精确关联的 E2E 用例/分片及历史检查与审查报告路径；不推断条目与验收标准的对应，不把历史结果当成本次验收，`--json` 仅新增 `evidence` 字段。

- fix(workflow): `progress` 分列任务归档与本卡上次交付记录，展示领取引用去重数及覆盖表缺口，保留 JSON 原有计数。新卡用范围、测试与审查要求代替自勾选，普通领取表免手填数量；派工单逐行保留验收编号，统一在实现后、核验前补覆盖证据。

- fix(workflow,report): 单卡可在确认稿中显式区分认领和参照的 AC，旧稿和拆卡保留原判据；报告拒绝空前缀标题，独立复验来源与用户上报分列。源仓修复流程补同根检索、跨入口核对和提交前复验（`RFC-20261231-03`）。
- test(ci,release): 回推报告测试检查换行与摘要一致性，Windows 原生环境加跑改动测试，正式发布前隔离核对装配快照；源包摘要先验真再归一，异常不自动改写基线（`RFC-20261231-03`）。
- fix(workflow,plan): 自感知上报三案归档指引与快照条目隔离（#183–#185，`RFC-20261231-05`，决策行 `DESIGN.md` D249，扩展 M450/M451）：① `workflow verify` 命中已归档 `completed` 卡时，单仓合格活跃根（初始需求且已确认/已拆/已收口）改给裸 `<slug>#R-NN` 的完整 `atlas change` 与 `atlas bug` `--dry-run` 命令（`"<path>"` 兼容空格），跨仓卡（`meta.solution` 非空或根类型 `跨仓子需求`）只给父仓 `atlas solution requirement change`/`bug` 指引（替代误写的 `create`，模板经真实 CLI 预览 rc=0，本地目录前缀与占位路径照抄报错已修）；候选/已归档根/非规范路径/链接别名/已删节点/损坏 meta 只给核对提示，退出码 2、`no_task_card` 与原 `finish` 重试指引不变。② `requirement --from-file`/`--text` 与共用条目提取入口对前导 `fact_snapshot` 的完整映射行（含生产 `路径 @ 短提交 sha256:...` 格式）不再计入 `items.md` 条目号，提取副本去一个前导 BOM，块外同形正文不误删，确认稿与已有落点保持不变。升级注意：成员仓 `跨仓子需求` 本地手工 `atlas change` 未新增硬拦截，跨仓增量请按指引回父仓执行。
- perf(release,preflight,ci): 发版链路提速（`RFC-20261231-04`，决策行 `DESIGN.md` D248）：① `scripts/release.py` 将脏树检查前置到代理提示、测试与版本同步之前（`git status --porcelain -z` 列表命令、禁 `.strip()`、处理 `R`/`C` 双 token；前置 `frozenset()` 全树须净，保留同步后 `mod_set` 复查）；② 新增 `--skip-local-preflight`（与 `--full-tests` 互斥并在 `_last_release_tag()` 前早返回，保留 `test_canonical_consistency.py`、版本敏感复检与远端三轨全量 CI 发版闸）；③ `scripts/preflight.py` 命中 ≥4 文件默认走 `tests/run_parallel.py --root <root> ... *selected`（支持 `--serial`/`--jobs >= 1`，透传 `rc == 2`）；④ `tests/run_parallel.py` 按 `v0.7.0-beta.13` `junit.xml` 刷新 `FILE_WEIGHTS`（保留低权重快文件、回退封顶 `15.0s`）并为 `test_atlas_workflow.py` 开启 4 分片；⑤ `.github/scripts/pytest_dispatch.py` 升级自包含 `FILE_RUNTIME_WEIGHTS` 加权 LPT 分片，`.github/workflows/tests.yml` Windows 两轨 `--shards 3 → 4`（POSIX 维持 `2`）。

---

## [v0.7.0-beta.14] - 2026-12-31

- fix(docs,plan): 澄清 `requirement.md` 的 `**类型**：初始需求` 为非增量根需求（base）唯一事实身份而非初稿（issue #182，零迁移不改四值闭集）：`render_requirement_doc` 在 `初始需求` 首部元数据后附加一行自明 HTML 注释提醒勿手工改写枚举，`atlas change` 误指 base 报错补充身份说明，同步 `rings/facts/reference.md` §12.2 与 `shared/single-source.md`。
- fix(workflow,plan,backflow,writeback): 自感知上报七案（#175–#181，`RFC-20261231-02`，决策行 `DESIGN.md` D247）：① `verify` 命中已归档 `completed` 卡时保留原 `finish` 重试指引，安全推导 `<base>` 并追加带必填 `--report`/`--stage` 的 `atlas change` 增量入口指引（exit 2 不变）；② `render_requirement_doc` 前剥离正文前导单个 H1 与固定头碰撞元数据行（连续前导 `**key**：` 段交错保留非碰撞键、`fact_snapshot` 仅碰撞时剥离映射行），`requirement --from-file` 改 `utf-8-sig` 并在 stderr 打印剥离键值 INFO（不污染 `--json`）；③ `bug_backflow` Markdown `_identifiers` 跳过 `ac`、`analyze_impact` `added` 未命中分支全 Markdown 来源跳过 `ac`/`error`、`other_increment_doc_excludes` 排除子节点 `<base>/work/**` 及非本节点顶层 base 权威元数据文件（`requirement.md`/`items.md`/`record.json`），守住 `product/facts/**` 与 M388a/M431/C_H1/M439/M440/M444；④ hardened `attempt_written_file_hashes`（仅 `applied` + 64-hex、跨域冲突剔除）与独立 `_matches_post_write`（显式 `git_mode`/非 symlink/HASH_SHA256/CRLF 回验）接入 `_scope_matches`、`check_task_review_passed`（覆盖 `reviewed_worktree_edits` 早退与 `worktree_staleness`）及 `workflow_progress._scope_drift`，兑现 `post_review_writes` 契约；⑤ `_check_stage_inputs` 先拒 symlink/非普通文件并与 `register_fact_snapshot` 同源（`HEAD:./{rel}`）对已跟踪/已暂存/HEAD 删索引目标强制校验 `worktree == index`，阻断整文件 `git add` 卷入他人未暂存 hunk；⑥ `workflow_plan._strip_ac_non_claims` 撤销 `_AC_PAREN_RE` 括号包裹改为全窗口多字否定动词剥离（DR1 修订 D245 子案 E），修正 `test_atlas_workflow.py:1340` 预期并补 4 条正反回归。

---

## [v0.7.0-beta.13] - 2026-12-31

- fix(backflow,review,workflow,writeback): 自感知上报七案（#168–#174，`RFC-20261231-01`，决策行 `DESIGN.md` D246）：① `bug_backflow` 新增 `other_increment_doc_excludes` 结构性排除其它 `changes/<OTHER>/`、`bugs/<OTHER>/` 落点文件（不碰顶层同级，守 M388a/M388b），`_identifiers` 仅对 Markdown（不含 `.txt`）跳过 `api` 正则（守 M431/C_H1/M439/M440），`executable_files` 跳过非代码文档后缀；② 新增精确 `lineage_base_doc_excludes` 排除子节点 lineage base 的 `requirement.md`/`items.md`（全链路接入快照/`source_equivalent`/`validate_backflow`/`validate_review_anchor`/`atlas_bug`），`_normalize_change_doc_for_sha` 仅剥离 `_bump_version_and_change` 自动生成的固定格式回推表格行（含全自动新建空节表头），base 并入提示默认指引裸 marker（兼容 `sha256:`）；③ `atlas_review.staged_candidate`（单树与多树 `full_rel`）及 `candidate_fingerprint` 透传 `active_task` 共用 `declared_review_extras` 豁免（`workflow_verify.check_candidate` 维持全暂存口径）；④ `run_closeout_gate` 补 `WriteLock` + `_lock_held`（`atlas_workflow.py` 与 `atlas_continue.py` 均透传持锁态防自锁死）、落盘前 `work_sha` 漂移 fail-closed、`historical_sync_errors`/`delivery.warnings` 独立透出与 `post_review_writes` 锚后受控写面声明；⑤ `atlas_bug` 报错（保留完整连续子串）与 `--from` help 补 `--from staged` 口径说明，保留 `obsolete` 重现回 `open` 契约；⑥ 抽出复用前置 skip 判定的只读 `precheck_change_merge` 在 `finish_task` 归档前拦截（`base_merge_unstaged` 归 uncharged exit 2 `bug_backflow_unstaged`，内容冲突留 exit 1 `fact_writeback_conflict`），`verify` 直扫归档区给出准确状态与重试指引（禁手工 `mv` 嵌套）。升级注意：采纳仓刷新 `.atlas` 后，若旧在途 `review-dispatch.json` 暂存了豁免文件，首次复跑将合法触发一次 `cli.stale/` 归档重派工。

---

## [v0.7.0-beta.12] - 2026-12-30

- fix(backflow,review,plan): 自感知上报五案（#163–#167，`RFC-20261230-02`，决策行 `DESIGN.md` D245）：① `bug_backflow` 仅对 `conflict.old` 非空与 `conflict.new` 非空统一词边界闭合（自由锚保留逐字），`field_value` 改三分支同引号配对 + span 级纯语法 tag 去噪，removed 弱 token 无可执行 hunk 按文档聚合 1 条 `no_text`（有可执行 hunk 并入 `adapter-proof`）；② `atlas_bug` 拆开分析/签字校验基线（不排除 `decision_paths`）与落盘 `record["source"]`（继续排除 `decision_paths`），消除双影响文档 `source_sha256` 漂移并守 M394/M427/M431；③ `atlas_review` 全链路（含 `_inherit_prior_scope`）透传 `active_task` 并接入 `declared_review_extras` 豁免，`_staged_paths` 改 `-z` 修复中文报告路径转义失配；④ `review-dispatch.json` 落盘 `required_files`/`required_kind`，`session` 消费 `cli.json` 先保 `selected[]` 必填再校 `required_files ⊆ completed[]` fail-fast exit 2（`review_artifact_incomplete`），旧登记平滑回落 `scope_stale`；⑤ `workflow_plan._ac_claim_skips` 保留句界分隔符（遇 `。；;\n` 停窗）、括号限定语内剥离多字否定动词（方案 E-1）、`不受…影响` 放宽至 `{0,24}`。升级注意：采纳仓先 `install.sh --update` / `atlas update` 刷新 `.atlas` 载荷。

---

## [v0.7.0-beta.11] - 2026-12-30

- fix(tooling,docs): 2026-12-30 月复盘预防三项——`preflight` 在改测试/平台夹具/账本/判据面时自动并入 `tests/test_sync_artifacts.py`（只读 `--check`）做联动税检查、`tests/ci_smoke.list` 加 4 个 Windows 换行/写盘回归节点；`shared/closeout.md` 与 `duty-review/README.md` 去掉手抄的「同根归纳」计数并澄清 `atlas report` 自动建的 issue 仍入对照池；`DESIGN.md` 新增 D243/D244（发版批次化/tag↔npm 账实核对、观察室超限整理规则，规则面无新门）。
- fix(workflow,review,report): 自感知上报四案（#157–#160，`RFC-20261230-01`，决策行 `DESIGN.md` D242）：① `--staged` 派工单「审查范围」按 round 列出全部暂存候选（剔审查产物与 `.atlas/tasks/`）并要求纳入 `selected[]`/`completed[]`，round ≥ 2 指向本轮必审、继承条目不重复写入；契约 §10.1 新增 `--staged 应审口径` 单源正文；agent-pointer 写准同树交错三前提与 worktree/严格串行主推荐；② `plan` AC 认领补 9 个参照短语与有界否定正则（回归基准 / 充分修饰的否定句不认领，动词闭集与窗口机制不动；残余误跳仍走 `skipped_acs` + WARN）；③ `finish`/`archive` 归档后对未暂存/未跟踪账本输出 `git add -- "<归档目录>"` 提醒（不自动暂存）；`worktree merge` 合并前采 `atlas_check --fast` 基线，仅本次合并新引入/加重的失败判退出 1 并给撤销提示，合并前已存在且签名未变的存量失败逐条列出但不退出 1、不给撤销建议；④ `atlas report` 增 `--offline` / `--dry-run` / `--json` / `--sync-offline <文件>`：默认凭据链加 `GIT_TERMINAL_PROMPT=0`，默认上云失败仅落本地退出 1、显式离线/预览退出 0、参数/文件/落盘错退出 2，离线文件首行带完整标题/kind/trigger 元数据头，补传成功回写 `synced` 防重复投递。升级注意：采纳仓先 `install.sh --update` / `atlas update` 刷新 `.atlas` 载荷并重跑接线刷新 AGENTS.md 指针块后生效。

## [v0.7.0-beta.10] - 2026-12-30

- fix(workflow): 多卡归属与增量入口六缺陷（#152–#155，`RFC-20261229-01`）：① finish / progress 的内容封口对暂存面里的卡面产物 `.atlas/tasks/**` 放行，多出的产品代码仍判 `scope_stale`；② 需求变更 / 缺陷回推的实现快照按卡归属收窄——命中其它活跃卡 `paths` 且未命中本卡 `paths` 的暂存路径出视野（stderr WARN + JSON `out_of_scope_staged`，`validate_backflow` 同口径，无主路径留视野）；③ 不带 `--decision-file` 的分析跑把本轮未再产出的旧 `open` 冲突标 `obsolete`（留痕不签字），事务落盘只刷本轮签字的 `open`，`record.json` schema 的 `conflicts[].status` 增 `obsolete`；④ `plan` 的 AC 认领按分句窗口判定——「精确不变短语 ∧ 无肯定认领动词」的提及不认领（JSON `skipped_acs` + WARN），`affected_domains` 以机器行为准、键缺时按 AC 定义所在 `<slug>-facts.md` 反查作建议值（`plan` 落卡与派工清单 `domains.ac` 同源，不再按 AC 编号中段猜域；solution 成员卡 `task create` 路径未在本批收敛，已挂观察行）；⑤ `atlas change` / `atlas bug` 的 `--unit` 文案与报错统一为「新建传新节点编号（`BUG-` / `CHG-YYYYMMDD-NN`），回推传既有节点编号或路径」，`--unit` 指向既有需求时在类型门给引导；⑥ `plan --requirement` 认 `<base>/bugs|changes/<ID>` 两段逻辑形态。
- fix(task-card): `card_pointer_missing` 收窄到跨仓成员卡（`task.json` 的 `meta.solution` 非空）——本地任务卡（`workflow plan` 建卡与归档均不生成跨仓指针 `solution.md`）无指针时不再误报 `card_pointer_missing`；指针存在时仍按 `acs:` 右集与 `card_untracked` 原判据校验，方案层 AC 无右集仍报 `card_acceptance_out_of_scope`，域级 AC 存在性、`none` 三字段与 Confirmed 证据判据不变（`RFC-20261229-02`，#156）。升级注意：成员仓执行 `install.sh --update`（或 `atlas init --update`）刷新 `.atlas` 后生效。

---

## [v0.7.0-beta.9] - 2026-12-28

- fix(workflow): 需求变更收口不再向 `base/requirement.md` 自动追加 `## 变更 <CHG-id>` 节，改为核验显式语义重写后的来源 marker（`<!-- atlas:merged-change:<CHG-id> sha256:<norm-sha256> -->`；`sha256` 统一 LF 并剥离机器改写的 `**状态**`/`**fact_snapshot**` 块）、`items.md` 新增条目与 `AC_ID_RE` 覆盖；预检前置且直返 `conflict` 零写盘，索引 blob 同步校验 `sha256`；存量裸 marker 与存量 `已收口` 手工变更节向后兼容（`RFC-20261228-01`，#150）。升级注意：在途未收口变更执行 `finish` 时须先重写 `base/requirement.md` 并 `git add`。
- feat(solution): 新增 `atlas solution requirement change|bug|close` 支持 solution 根父需求增量；`record.json` schema 增 `source.mode="solution"`（仅在合法 federated solution 根允许以非空 `documents[]` 替代 `implementation_files`，单仓 `staged`/`range` 约束不变，`atlas.solution.yaml` 仅 `confirmed`）；`solution check` 复用 `validate_increment_lineage.validate_base` 与 `validate_record` 校验 `requirements[]` 父需求 `changes/`/`bugs/`（同步阻断 `lock --update`）（`RFC-20261228-02`，#151）。

## [v0.7.0-beta.8] - 2026-12-27

- 工作流逐项保留失败检查的命令摘要，按需求和依赖派工。多仓进度、审查报告复用和续跑审计核对当前候选（#131–#133）。
- 归档同步完成字段并保留换行，旧卡迁移保留代码示例。修复多域事实写回和缺陷回推中的覆盖、部分重试及预览写入问题（#134–#136）。
- 后端验收隔离旧结果，E2E 成功档随执行工具变化失效，逐案检查跟踪记录。签发证据按所属成员核对验收条款，兼容旧表并排除退役和引用清单（#137–#141）。
- 刷新结构时保留手写段落，区分空结果与采集缺口。影响分析正确识别中文路径及未跟踪文件（#142、#143）。
- 首装与升级在写入前检查宿主改动和骨架路径冲突，修复 Windows 升级入口、跨目录检查及离线上报重名覆盖（#144–#146）。

## [v0.7.0-beta.7] - 2026-12-27

- `atlas review` 的自动 background 接线 §10.5「按域审查指引（REVIEW 模板）」：资产根 `reviews/` 下全部 `REVIEW-*.md` 按文件名排序列为指针（不复制正文；无文件显式写「无（缺文件 = 合法降级）」；显式 `--background` 原样收编不注入；契约 §10.5 补注入规则）——落刀期发现该条款此前「契约有、实现无、使用零」，同批修（RFC-20261227-01 §8）。
- `atlas workflow worktree merge` 合完自动跑 `atlas_check --fast`（`--no-check` 跳过；检查器先找装配副本、缺失回落运行脚本同目录，带超时与进程组清理）：红 ⇒ 退出 1、打印 FAIL 行并给分档撤销提示（真合并 `git revert -m 1` / 快进且区间无合并提交 `git revert <pre>..HEAD` / 其余不给自动命令），同屏披露 `--fast` 不含项目测试；零新退出码（RFC-20261227-01 件 1）。
- `atlas review` 派工单与自动 background 新增「本仓约定（对照审查）」：按范围文件列出命中的 `.atlas/spec/conventions/*.md` 指针（至多 3 份，排除 `testid.md`，排序沿用 `select_specs` 具体度键）；义务两条单源 §10.1——约定是证据源、不是判级器（纯偏离应定 Minor 不阻断）、过时写 `cli.json.warnings` 的 `convention_stale` 对象；探索预算 `N+8` → `N+8+k`（RFC-20261227-01 件 2）。
- `shared/closeout.md` 步骤 3 风险表两格：中风险 + 负责人确认可一步 revert；高风险 + 负责人确认可逆性，不能一步 revert 的（如数据迁移、对外契约变更等）由实现方起草撤销步骤、负责人确认，随落主干那笔提交的说明落盘（RFC-20261227-01 件 3）。
- `atlas-onegate` 在需求回读时优先列出影响实现、产品行为或验收标准的术语；能自行查证的现状和基线不再反问用户。
- 修复工作流核验、收口和写回的错误成功状态，校准跨轮审查、验收留痕、资产目录（#123–#129）。
- 显式检查失败记录绑定命令：同一候选换一条命令通过不再清除失败记录，须用同一条命令重跑并通过；阻断说明指明该命令（#123 补口）。
- 旧卡 `migrate-legacy` 随正文复制 `work/` 到新落点，只改写能解析到项目内目标的相对链接（锚点保留），外部链接、代码内与解析不到的引用原样保留并告警（#128）。
- 第四轮起复议的 `escalation` 补齐 `approved_by`：转换器加 `--escalate-approved-by`（三项齐备才记录）、校验器 round ≥ 4 必填非空字符串、`atlas review` / `workflow verify` 透传（#124）。
- 先提交再收口的诊断可区分：全部提交 / 部分提交报 `scope_stale` 并指明已提交或不在暂存面的文件，工作树内容又变仍报 `review_worktree_stale`；契约写明 `verify → finish → commit` 顺序（#127）。
- 需求确认稿可带「确认来源与实现方假设」节：`状态：已确认` 只以需求方确认为前提，审查背景内联该节并把「待确认」假设进入实现同判为 finding（#122 轻版）。
- 交付证据一致性与安全写回（RFC-20261226-01）：平台安装按 MANIFEST 登记逐文件确认归属，无主同名/本地修改默认停止且 `--force` 只覆盖已登记普通文件；事实 `modify/retire` 必填原行、合入失败回滚、已应用域按摘要/内容/索引核对重试；审查候选加入 Git 文件模式，命令只存摘要并支持 `--rebind-check` 留痕重绑，进度与收口共用审后工作树比较；`finish` 的 `delivery` 分列任务归档、需求写回、索引许可及未证实的 E2E 执行证据，真实写回失败返回非零且保留归档和恢复指令；四轨夹具收敛共享 `common.json` + 每轨差异。

## [v0.7.0-beta.6] - 2026-12-25

### 越界信号机算、三问内联与极简 `focus_questions` 门（issue #121 / RFC-20261225-01，2026-12-25 落刀）

- feat(review): `scripts/atlas_review.py` 复用 `_support/workflow_progress.py::_classify_staged` 在 `review-request.md` 与 `background.md` 置顶输出超出 `task.paths` 的文件清单（无 `paths` 时显式提示无法机判）；从 `active_task["requirement_root"]`（及显式 `--requirement` 回退）解析真实需求落点并排展示确认稿 `requirement.md` 与原始口径 `items.md`/`work/`；运行期从 `shared/independent-review.md` §10.4 单源抽取内联三问正文；`session` 骨架增加 `executor: "session-subagent"` 与极简 3 键 `focus_questions` 并传 `--require-focus-questions`。
- feat(review): `_support/review_policy.py` 新增 `validate_focus_questions`（3 键严格闭集 `impact_radius`/`responsibility`/`special_cases_legacy` ∈ `{"none","finding"}`，标 `finding` 须有 `checks[]` 条目）；`scripts/cli_review_convert.py` 对 `session` 及带字段输入在写盘前校验（exit 2 零半截产物）并落盘 `focus_questions`/`focus_questions_required` 与 README 摘要；`scripts/validate_review_report.py` 独立于 `schema_version` 校验（历史 v4 与外部 CLI 零追溯红）。
- docs(wiring,skill,contracts): `patches/project-wiring/agent-pointer.md` 补 1 行改动边界红线；`_support/workflow_dispatch.py` `dispatch.md` §5 补 1 句执行边界；`skills/atlas-onegate/SKILL.md` §3 补外部/自动代码评审建议五分拣；`shared/independent-review.md`、`shared/closeout.md`、`shared/gates.md`（M401–M404 与 `research/decisions/2026-12-25-scope-boundary-and-three-questions-closure.md` 出院证）同步。
- 测试：`tests/test_atlas_review.py` +2、`tests/test_cli_review_convert.py` +2、`tests/test_review_report.py` +1、`tests/test_project_wiring.py`、`tests/test_skill_onegate.py` +4 定向变异；四段变异证明 M401–M404 全过；夹具/计数/锚经 `sync_artifacts.py` 对齐（3218→3227）。

### 流程减负：复核收窄 + 发版不重复本地全量（RFC-20261224-02，2026-12-25 落刀）

- docs(skill): `atlas-issue-fix` §2.3 定义 r2+ 复核范围五项（r1 findings / §6 处置表 / 自批基线 diff〔批基线 = r1 留痕 HEAD sha，不用 tag〕/ 新增改动测试 / 落刀记录）+「跑相关测试 + 最小探针」「无处置 hunk 单列」「以五项为界、不扩为全仓复读」；§2.2 派工句。
- feat(release): `scripts/preflight.py` 新增 opt-in `--require-tests`（带旗标且没有可运行的测试 ⇒ exit 2「按无法界定处理」；不带旗标 = CI push/PR 既有入口保持 0；`--list` 仍 0）；`scripts/release.py` 的 `run_test_suite` preflight 调用加该旗标 ⇒ 发版本地 `--check` 遇无可运行测试自动退全量；模块 docstring 退出码句同步。
- docs(skill): 用户级 `project-release` atlas 节第 3 步改为「默认不加 `--full-tests`；全量归发版闸 CI 三轨 + 批末本地 macOS 全量」。
- 测试：`tests/test_preflight.py` +1（旗标三态）/ `tests/test_release_gate.py` +1（release 传旗标断言）；夹具/计数由 `sync_artifacts.py` 对齐。

### CI 去掉 macOS 轨（维护者 2026-12-24「我们本地就是mac，我不需要啊」）

- ci(tests): `.github/workflows/tests.yml` 删 `macos` job（`macos_pytest` 输入与 env 一并去；`full_suite` 描述改 3 jobs）——macOS 轨由本地 `ATLAS_TEST_ENV=macos` 全量覆盖（维护者本机即 macOS）；`scripts/release.py` REQUIRED_CI_JOBS / EXPECTED_FULL_ARTIFACTS 四→三（POSIX + Windows ×2）、`_build_dispatch_inputs` 去 `macos_pytest`；`shared/gates.md :144`、`DESIGN.md` D238、`AGENTS.md` 同步；`tests/test_release_gate.py` 三轨化。平台夹具四轨（`platform_collected/*.json`）不变——本地 macOS 轨仍用 `macos.json`。

## [v0.7.0-beta.5] - 2026-12-24

### 零产品事实 delta 的变更收口（issue #120，2026-12-24）

- fix(workflow): 收口门对「零受影响事实面」的需求变更不再死锁——delta 节体内显式声明一行 `无`/`不适用`（`_support/fact_writeback.py::no_fact_delta_declared`；围栏外计数、节内不得留表/域小节）后，空集视为全部事实面已应用（vacuous）：照常并入 base、推进「已收口」、记账、刷 `requirements/_index.md`（索引刷新条件改 `any_applied or status_advanced`），gate 回传 `no_fact_delta`；未声明/缺节/解析失败 ⇒ `change_package_incomplete`/`delta_parse_failed` + 写法 finding（不写盘不推进）。`all_applied` 去 `bool(domain_results)`（空集只经已声明路径到达）；删死常量 `DOMAIN_HEADING_RE`，节标题正则/节跨度/`DOMAIN_SUB_RE`/表格行判定与解析器共用（标题带尾文仍解析）。
- fix(workflow): `workflow_verify` 人工假收口 WARN 对已声明零事实面节点豁免（与门同源判定），未声明照报并附「写一行 无」指引；连带修 `_advance_status_line` 不容忍冒号后空白（`**状态**： 已拆` 曾导致域事实已写盘而节点永不推进的半收口）。
- feat(workflow): 新增 `atlas workflow sync-changes --requirement <落点> [--apply] [--json]`——存量已收口未并入 base 的变更节点只读预览三态（待并入/已并入/在途）/ `--apply` 经既有 `sync_closed_changes_into_base` 并入 + `git add` + base `apply-attempts.jsonl` 记账（`--apply` 持 `WriteLock`；归档 base 拒绝）。
- docs(contracts): `rings/facts/reference.md` §12.6/§12.8/§12.10、`shared/gates.md`、`skills/atlas-change/SKILL.md` 同步零事实面写法与收口口径；`DESIGN.md` D236；`docs/map/cli.md` + `atlas-map.html` 锚同步（`tests/test_fact_writeback.py` 46→57 条，M396–M400）。
- fix(workflow): r2 复核补口（A-N1 / A-m1 / A-m3 / B-M-j1 / M-j2）——多「按域变更 delta」节拒认（判定须全文恰一节，防后节真表被静默忽略）；标题正则分隔符限同行空白 `[ \t]+` 且按行首 `#` 计级（旧 `\s+` 可跨行冒领 / TAB 标题级数错）；`_advance_status_line` 改 `[^\S\n]*` 容忍全角空格并跳过围栏示例行；表格行判定提公用 `_is_delta_table_row`；补 `main()` 级写锁测试（持锁 `--apply` exit 2 / `--apply --dry-run` 预览零写盘）；`gates.md:63` 登记 M397；`single-source.md` 行号锚校正。
- **升级注意（采纳仓）**：零产品事实 delta 的需求变更要在收口前于「按域变更 delta」节体内单独写一行 `无`（或 `不适用（理由…）`）；存量人工置已收口的零域节点补写该行后 verify 假收口 WARN 即豁免，并入 base 可经 `atlas workflow sync-changes --requirement <base> --apply` 补齐。

### 联动税一键同步 + 发版闸对队列取消容错（2026-12-24 维护者拍板「做3和4」）

- feat(tooling): 新增 `scripts/sync_artifacts.py`（联动税一键同步，源仓自用，`RFC-20261224-03`）——四轨平台夹具（`tests/fixtures/platform_collected/*.json` 的 `nodes` 按实时 `pytest --collect-only` 整体重录 + `platform_skips.json` 四轨 `baselines.collected`）/ 派生数字占位（`shared/gates.md`、`DESIGN.md`、`docs/map/*.md` 的 `〔数:〕` 按 `ledger_snapshot` 唯一源）/ 地图符号行锚（`fix_drifts`）/ 地图行数·计数声明（`tests/test_map_anchors.py::fix_linecounts`，`--fix` 同步调用）一条命令幂等对齐；`--check` 只报告（有漂移 exit 1），前置失败 exit 2；测试 `tests/test_sync_artifacts.py`（3 条，含源仓 `--check` 集成自检）+ `test_fix_linecounts_rewrites_md_and_html`。
- fix(release): `scripts/release.py` 全量闸门对「GitHub 托管 runner 排队超时被取消」（`conclusion=cancelled ∧ runner_name 空 ∧ steps 空`）自动重 dispatch（默认 2 次尝试：首次 + 1 次重试，`ATLAS_CI_DISPATCH_ATTEMPTS` 可调）；真失败 / 超时 / 缺必需 job 仍照旧中止在 tag 前（`is_runner_queue_cancellation` / `dispatch_queue_only_cancellation` / `_full_gate_with_retries` / `_dispatch_full_gate_once`；`tests/test_release_gate.py` +2）；`shared/gates.md :144` 发版闸行同步。

### 发版闸全量分片（Windows 慢轨并行）+ 本地不重复全量（2026-12-24）

- feat(ci): `.github/scripts/pytest_dispatch.py` 增 `--shards N`（full 模式）——按文件字节 LPT 分片并发 N 个 pytest 子进程（`--shard-files` + `--baseline-mode raw`），父进程合并 `skip-audit.json`（collected=并集、计数求和）/ `junit.xml`（拼 `<testsuites>`）/ marker（含 `shards`），再跑与单进程 full 相同的 `audit_check` 与基线口径；`.github/workflows/tests.yml` 四轨 full 步骤加 `--shards`（POSIX 2 / macOS 2 / Windows git-bash 3 / Windows native 3）；测试 `tests/test_pytest_dispatch.py::test_full_shards_merge_audit_junit_and_marker`。

## [v0.7.0-beta.4] - 2026-12-24

### 立项改判（合理 + 用户体验即可立项）+ 周评审重评与三件落地（2026-12-24）

- **改判（维护者 2026-12-24）**：`atlas-ablate` §3.5 立项判定——撤销 G1 双证据门槛（真实任务 n≥3 / 成本份额 >5%）与 G4 `budget_cap` 上界；G0 改「受益面」、判准 = 用户体验净改善（更省 token / 流程更顺更快 / 更少摩擦返工 / 更准更可靠 / 更省心）；**不等真实病案、不设改动大小门槛**。`scripts/decision_record_check.py` 只判材料齐套（可选数值字段可省）、`research/decisions/TEMPLATE.md` + `proposals/README.md` + `RFC-20261204-04` 注记同步；契约测试 `tests/test_skill_atlas_ablate.py` / `tests/test_decision_record_check.py` 同批修订。
- feat(ablate): 编号唯一性查重（beads 抄件 A）——`scripts/ledger_snapshot.py` 新增 `declared_pin_sites`；`tests/test_canonical_consistency.py::check_pin_registration` 增「同号多声明 ⇒ 红」并设 `LEGACY_DUP_PINS` 棘轮基线（11 个历史存量，只许少不许多）；m193 用例扩「同号双声明必须红」。
- feat(skill): `scripts/skill_contract_check.py`（gstack 抄件 B，WARN 试点）——只读核对 skill 声明产物在不在（试点 `atlas-structure` / `atlas-facts`），只提醒不阻断、exit 0 恒定；`tests/test_skill_frontmatter.py` +2。
- feat(usage): `scripts/text_surface_usage.py --inventory` 增两项派生列——「被动 token 估」（skill frontmatter 粗估，gstack 抄件 C）与 `--retention-baseline <dir>` 「基线片段保留率」（hermes 抄件 D2；均只读、不设门）。
- docs(ablation): `research/2026-11-21-ablation-outcome-campaign-runbook.md` §4 新增第 12 条「判分器自检三纪律」（gstack 抄件 A）；`duty-review/TRENDING-WEEKLY-PROMPT.md` 硬规则补「引文纪律」「锚自查」（icm 抄件 B/F）；`proposals/ANALYSIS-20261224-03-weekly-reviews-g1-recheck.md` 重评 15 份被旧门槛挡住的周评审（8 件候选 → 6 落 / 1 已在案〔`RFC-20261220-01`〕/ 1 维护者拍「先不做」）。
- feat(workflow): 并行 worktree 产品化（2026-12-24 试点）——`research/2026-12-24-parallel-worktree-pilot.md`（双 worktree 各跑一卡，隔离成立/顺；摩擦 F1–F5 + 一页用法）；新子命令 `atlas workflow worktree init|merge --name <name>`（init=建 `wt-<name>` worktree + 拷 `.atlas` 装配件〔除 tasks/spec/runs〕+ refresh baseline；merge=合回并自动并集 `requirements/_index.md`）；`scripts/atlas_workflow.py` verify 幂等（同候选已 PASS 直接复用、不再开新 round，显式 `--round` 才开新轮；测试 `test_worktree_init_and_merge_smoke` + F5 断言）；`scripts/refresh_structure.py` 的 `baseline.branch` 只在首建缺省时填（消除多 worktree 合并 `_meta.json` 必冲突）；`patches/project-wiring/agent-pointer.md` 并行 worktree 条更新为 `worktree init/merge` 用法；`docs/map/cli.md` 行数锚 2103→2243 + 命令列补 worktree。

### 一份需求一份唯一事实：需求变更收口并入 base（issue #119，2026-12-24）

- fix(workflow): 恢复「外层 `requirements/<base>/requirement.md` + `items.md` = 需求唯一最新事实」——需求变更收口门（`_support/fact_writeback.py::run_closeout_gate`）在置 `已收口` 前把变更节点确认稿正文与 `items.md` 新增条目并入所属 base（`## 变更 <CHG-id>` 节 + `<!-- atlas:merged-change:<CHG-id> -->` 幂等标记；仅新增条目原样并入并同步 `条目总数`（同 ID 异内容/base 无 items 或缺表头 fail-closed）；旧仓已有 `## 变更 <CHG-id>` 手工节只补 marker + 条目不重复正文；base 状态行不动）；同批 `sync_closed_changes_into_base` 幂等补并存量已收口未并入节点；`merge_change_into_base` 取代 `increment_never_mutates_base`（`shared/gates.md`）；`validate_increment_lineage` 仅对带同标记且逐格相等的 base↔已收口变更重复条目放行。
- fix(workflow): `atlas workflow finish` 的收口写回门不再只在文本分支调用——`--json` 与文本模式都过门（`writeback_gate` 进 JSON 输出），避免 JSON 调用路径绕过写回与并入 base；`fact_writeback_allowed_files` 授权集补 base `requirement.md`/`items.md`。
- **升级注意（采纳仓）**：base `items.md` 若缺失或缺 `ID` 表头，而变更节点带条目表，变更收口会被 fail-closed 阻断；请先补齐 base 的 `items.md`（或把既有条目移回 base）。
- docs(contracts): `shared/single-source.md`、`shared/layout.md`、`rings/facts/reference.md` §12、`shared/gates.md` 同步「base 是唯一最新需求事实，变更/缺陷是增量；需求变更收口并入 base，缺陷默认恢复既有行为」；`base 不可变`/冻结初始稿旧口径作废（`RFC-20261202-01` 的落点归属保留，事实归属改判）。

---

## [v0.7.0-beta.3] - 2026-12-23

### 单仓暂存删除路径解析修复；多仓逐树封口（issue #117，2026-12-23）

- fix(review): 单仓暂存/范围模式删除路径封口修复——`git_status_map` 改 `git status --porcelain -z --no-renames` 且保留非 `??` 状态（改名折叠不吞旧路径；`git rm --cached` 的 `D` 不被 `??` 覆盖）；`atlas_review._staged_paths` 与 `workflow_finish.staged_files` 补 `--no-renames`（与 `staged_candidate` / `change_set.staged_files` 同口径）；`_inherit_prior_scope` 传 `status_map`（round ≥ 2 暂存删除可继承）；`entry_for` worktree 模式按 `base` 树存在性识别已提交删除（范围模式不再报「文件不存在」）；只读 git 包装器白名单模板同步。修复前 `atlas review --staged` 遇改名删除 / `git rm --cached` 报 `index 中文件不存在`。
- test: `tests/test_review_scope.py` +3（改名旧路径 / `git rm --cached` / 范围已提交删除）、`tests/test_atlas_review.py` +5（`_staged_paths` 两侧 / 改名旧路径进 coverage / 删除继承 / 范围删除 e2e / round2 删除继承 e2e）、`tests/test_workflow_progress.py` +2（`staged_files` 两侧 / finish 改名封口）；四轨夹具 3159→3169；本轮再新增 `tests/test_multi_repo_review_scope.py` 9 条，四轨夹具 3169→3178、baselines/门册用例数与地图行数锚同批刷新。
- feat(review): 多仓逐树内容封口落刀（scope 契约 v2）——`scope-manifest` / `review_scope` 写 `trees[]`（每树钉 40 位 `base/head` OID，index `head=INDEX`）、`files[].tree`、删除条 `base_sha256`；摘要统一为纯函数 `manifest_digest(trees, files)`（`review_round` 入摘要）。`atlas review` / `review_scope.py` / `cli_review_convert.py` / `validate_review_report.py` / `workflow verify` / `finish` / `progress` / `closure` / `bug_backflow` 全链接入 `--tree` 与 `resolve_review_trees`（显式 `[.]∪树` ＞ solution `members[].path` ＞ 最近报告回退 ＞ `.`；不扫 `.gitmodules`）；`executor=cli` 多树启动前拒绝；v1 报告只读兼容；`change_set` / `workflow_finish` / `workflow_progress` 的暂存、漂移、陈旧锚与缺失四态逐树对齐。
- docs(proposal): `proposals/RFC-20261223-04-multi-repo-review-scope-trees.md`（issue #117，草案 r6）——多仓逐树内容封口（scope 契约 v2 `trees[]` + `files[].tree`）与删除项基线树锚（`base_sha256`，基线 commit 钉 OID）；r1–r5 双评留痕 `REVIEW-20261223-04-{a,b}*.md`（r5 A 通过、B 修后通过）；r6 按 r5 复核意见修补（无 solution 文件回落 `[.]`、`bug_backflow` 复用 RFC-05 `exclude_prefixes` 与成员-only 边界、`--tree .` 声明成员边界、删除条判据/锚点/证伪 `base/head`）。已按 r6 落刀。

### 回推冲突降噪与稳定锚（issue #118，2026-12-23）

- fix(change): 需求变更/缺陷回推降噪与稳定锚（`RFC-20261223-05`）——弱标识符（`field`/`field_value`）仅保留“删除且文档仍引用”阻断，`error` 收窄为 `E_`/`ERR_` 前缀；实现指纹排除 `.atlas/tasks/**` 与当前需求节点子树，旧记录用实现文件等价豁免避免降级；adapter 冲突改为需求节点常量 ID，决策支持双空无文本签字、事务开始/当前模拟哈希二选一、`(path,id)` 确定性排序与不含 `decision_paths` 的基线 source；无 frontmatter 文档自动追加变更记录。补 M387a–M394 变异钉与 `tests/test_bug_record_schema.py` 空 old 守恒断言；`templates/bug/record.schema.json` 放开 `decisions[].old` 空串（仅运行时双空冲突允许）。

### 维护者 issue 修复流程 skill（atlas-issue-fix，2026-12-23）

- docs(skill): 新增 `skills/atlas-issue-fix/SKILL.md`（`RFC-20261223-06`，A/B 双评通过）——Atlas 源仓修 GitHub issue 的分诊硬闸：改动面触慢车道（`shared/`/`rings/`/`validators/`/`scripts/`/`_support/`/`templates/`/`patches/`/`install.py`）先 RFC + A/B 双评 + 维护者拍板，通过前不改实现代码；不触慢车道面的小修走 Red First + 最小 diff；收口指回 `closeout.md`/`AGENTS.md` 单源。同步 `tests/test_install_selfcheck.py::NON_RING_SKILLS`、`shared/gates.md` 白名单文案、`docs/map` skills 计数锚（9→10）与 installer golden。

---

## [v0.7.0-beta.2] - 2026-12-23

### 流程面消融与门治理（2026-12-23）

- **破坏性变更**：`atlas-ablate` 减法判据由四护栏收敛为两护栏（`ba5aa8d`）：退役「② 双证据立案 / ③ 最小持续 2 代」，只留「① 保险型豁免 / ② 复归触发器」。
- refactor(review): 退役行级锚定测量面 `anchoring-stats`（`6e4f1ed`）——删 `_support/line_anchor.py` + 转换器写盘统计 + 死测试锚提示；`existing_code` 保留为建议摘录。
- refactor(ablate): 源码面 5 个零引用符号退役（`9573029`，−30 行）——`port_free` / `PROTO_DEFAULT` / `FORCE_SWITCH_VERBS` / `parse_seed_line` / `_scope_at`。
- docs(ablate): 流程面到达率三态（`e905496` + `0ebc93f` 固化 SKILL §2 / runbook §8.1）、流程门清点 §10（`b3272f7`）、代际报告与 runbook §13（`86b317c`）。
- docs(ablate): 门准入与退役纪律（`RFC-20261223-03`，`c26aa43`）——新增门/升格须附 `research/decisions/` 出生证 + 出院证；每代「到期待复核」三筐 + 出生证答案索引 + 纪律体检。
- docs(ablate): 流程足迹量尺（`RFC-20261223-01`，`15e54a3`）——SKILL §2 新增 `artifacts` / `vf_fail` 两量（固定白名单、只在层 3 A/B 臂内描述性读数）；runbook §8.1 ⑦ + 措辞钉 + QUEUE 三条观察行。

### 装配器触点守卫按覆盖面判定 + dry-run 预告（issue #116，2026-12-23）

- fix(install): `--update` 脏树守卫按安装器实际覆盖/清理的触点判定——只拦 `AGENTS.md`、`.atlas` 白名单包目录（`shared` / `rings` / `apply` / `scripts` / `templates` / `adapters` / `validators` / `patches` / `_support` / `extensions`）、随包根级文件（`LICENSE` / `NOTICE` / `package.json` / `VERSION` / `MANIFEST.json`）与历史清理目录 `.atlas/tests`；项目保留资产（`.atlas/tasks/`、`.atlas/spec/`、`.atlas/runs/`、`.atlas/config.yaml` 等）不再误判为装配触点。守卫在 `--dry-run` 下同口径执行：预览报同样阻塞原因、零落盘（不再 dry-run 过、真跑拒）。
- test(install): `tests/test_install_selfcheck.py` +1（保留资产脏/未跟踪放行 + 真触点 dry-run/真跑同拒 + `--force` 同口径）；四轨平台夹具/基线、地图行数锚同批更新。

### 自证型流程门退役：verify 尝试预算门 + 机制文档机器面 + anchoring 残留（2026-12-23 维护者拍板；子 agent 评估 3 删 1 留）

- **破坏性变更**：退役 `verify` 尝试预算门——`charged ≥ max_verify_attempts` 不再以 rc3 拦停；删除 `EXIT_BUDGET` / `budget_exceeded` / `max_verify_attempts` / `verify_attempts_tiers` / `verify_attempts_tier` 档位链与 `install.py` 的 `workflow` 配置模板段（`.atlas/config.yaml` 仅保留 `structure.local_dirty_paths` 模板）。**保留** `attempts.jsonl` 双轨失败记账与退出码封闭分配（0/1/2/130），作观测面与流程足迹 `vf_fail` 数据源。
- **破坏性变更**：整删机制文档机器面——`verify` 前置「机制文档触及申报判决门」（`mechanism_undeclared` / `mechanism_paths_invalid`、卡目录 `mech-declares.md` 申报面）与审查后 WARN 提示族（疑似死 paths / 词表点名 / 死测试锚 / 申报死行）。删 `_support/workflow_verify.py` 机制块、`shared/gates.md` 对应门行与 C-14/C-15、`shared/single-source.md` 机制文档登记行与写法纪律条目、README/docs/map 陈述。
- chore(review): 清理 anchoring-stats 退役残留（`shared/independent-review.md` 死指针与行级锚定义、`scripts/atlas_review.py` unanchored 统计句；`existing_code` 保留为建议摘录）；`duty-review/QUEUE.md` 对行级锚测量面 / 尝试分档 / 机制文档机器面三条观察项加退役并注。
- test/docs: `tests/test_atlas_workflow.py` 删 27 条已退役机制测试（预算门与档位 9 条 + 机制文档 18 条），改写退出码分配/状态聚合/记账断言；`shared/gates.md` 用例数占位同步（240→213）；四轨平台夹具 3185→3158、`platform_skips.json` baselines、地图行数锚、安装器 golden 8/8 同批同步。

### 治理能力吸收 7 域整链退役（RFC-20261223-02，2026-12-23）

- refactor(retire): 退役 2026-11-26 `RFC-20261125-01` 治理能力吸收的 7 个「从未启用」能力域整链——`validate_incident` / `validate_docs_governance` / `validate_runtime_topology` / `validate_contracts` / `validate_receipt` / `validate_calibration` / `validate_migration` 及对应 `_support` 六模块、7 CLI、`adapters/topology_*`、11 schema、9 测试文件；连带退役共用同一批账本的 P5 分类/度量面（`atlas classify` / `calibrate` / `metrics`、`classification_contract` / `governance_metrics` / `governance_corpus`、`governance-common.json`）。`atlas incident` / `docs` / `topology` / `contracts` / `receipt` 子命令及 `atlas migrate`（旧工具迁移）一并移除：`atlas migrate` 只保留 `migrate facts`。**破坏性变更**（0.7.0-beta.1 之后）；仍在用这些能力的项目请 pin `v0.7.0-beta.1` 或更早；回滚 `git revert <retirement-sha>`。
- chore(test): 校验器 21 → 14、机制 31 → 24；删除 9 个治理测试文件与 `tests/test_atlas_workflow.py` 的治理钩子用例；四轨 `platform_collected` 按实时 collected 重写（3539 → 3200）、`platform_skips.json` 模块清单与 baselines 同步；`ci_smoke.list`、`tests/run_parallel.py` 权重同步；`tests/ablation_corpus` 去掉 7 门 case；安装器 golden 8 场景重录；门册/地图锚/计数同批刷新。
- docs(contracts): `shared/gates.md` 删 7 门行、`shared/stack-profile.md` 删 `topology` 类别、`templates/stack-profile.yaml` 删 `topology: null`、`shared/single-source.md` 删死指针；`bin/atlas.js` 帮助去掉 8 个命令。
- fix(check): 源仓后置账本到期/清偿判据并入「后置登记」门——`validate_deferred` 只在采纳仓 `.atlas/validators/` 装配里跑（源仓永远 SKIP）；改以同源 `validators/validate_deferred.py::validate` 自查源仓 `.atlas/deferred.json`，`open/到期/临期` 进 check 输出。

---

## [v0.7.0-beta.1] - 2026-12-22

### 执行层只保留 requirement 模式（issue #114，RFC-20261222-01，2026-12-22）

- feat(workflow): `atlas workflow plan`/`run` 的 `--requirement` 必填且只收需求落点（普通文本/普通文件/无参占位/无参重跑保指针全部退役 exit 2）；新增 `atlas workflow requirement --slug <slug> (--text|--from-file)` 原子建落点（四列表 `ID|页码|章节|原文` + `条目总数：N`，0/>999/含未转义 `|` 拒绝）；`split_source` 收窄为 `requirement|split_file`。
- feat(workflow)+feat(schema): `write_task_card` 必填 `requirement_root` 并改增量 merge 写（保留未知键/治理键/`meta`/`assignee`；新增 `extra_meta`/`assignee` 原子写）；已有卡 `prd.md` 局部更新（header/ATLAS `atlas-acceptance:`/§1；§2/§3/人工节逐字节保留）；新增 `atlas workflow migrate-legacy` 一次性转换旧活跃直填卡（默认 dry-run、`--apply` 才写且才持锁；merge 写保留全部键、旧表另存 `requirement-items.legacy.md`、豁免零条不伪造 R-01、`repair` 幂等、不删卡不改状态）。
- fix(workflow): 状态门 A 分层（plan 只放行已确认/已拆，候选/缺/非法/已收口 exit2，归档回落同样过门 A；verify/finish 只硬拒候选/缺/非法，放行已收口与归档回落）；活跃无根旧卡在 verify/finish/plan 硬拒（`requirement_mode_required`/`requirement_unconfirmed`/`requirement_root_unresolvable`，均 `charged=False` uncharged rc2，`--force` 不绕；卡不存在不记账、dry-run 不记账）；`coverage_matrix_findings` 三态（旧直填四列表 WARN 指引 migrate-legacy 并短路）；`validate_backflow` 增 `warnings` 通道，无父级缺陷落点报告文件只出 `WARN（缺陷意图）`，`record.json` 仍按类型非法 charged FAIL。
- docs(contracts): `shared/single-source.md`、`rings/facts/reference.md`、`shared/gates.md`、`shared/layout.md`、`patches/project-wiring/agent-pointer.md`、`skills/atlas-change/SKILL.md`、`skills/atlas-structure/references/spec-task-planning.md`、`docs/guide/quick-start.md`、`RUNBOOK.md`、`README.md`、`bin/atlas.js` 同步 requirement 模式；DESIGN 新增 D232 并作废 D215 直填部分。
- feat(solution): solution 跨仓需求分层（RFC-20261222-02，同批）：父完整需求标准落点 + 成员 `跨仓子需求` 落点（`跨仓来源` 12 键）；清单 `requirements[].scope` 废弃改必填 `requirement_root`；新增 `atlas solution requirement create`（宽松读清单 + 父/成员落点 + `(id,member)` 行级保字节回填 + 合法已存在 `backfill` + 写后复解析回滚）；`solution task create` 成员 AC 推导/状态门/旧卡 `action=migrate`（封条父仓路径判据 + `seal reanchor` 指引）；`solution check` 新 FAIL/WARN code 全套 + `lock --update` 前置校验；`validate_task_card._prd_ac_tokens` layout-aware 同源；父仓窄写边界扩至成员 `requirements/<task_slug>/`。
- test: 新增 `tests/test_requirement_only_mode.py`、`tests/test_solution_requirement_create.py`；迁移 `tests/test_atlas_workflow.py` / `tests/test_solution_task.py` / `tests/test_atlas_solution.py` / `tests/test_task_acceptance_backfill.py` / 进度·状态·上下文夹具；平台四轨夹具/基线、门册用例数、地图锚、installer golden 同批更新；DESIGN 新增 D233。
- fix(workflow): requirement 落点（`requirement.md`/`items.md`）改为精确 UTF-8 字节写入，修复 Windows 换行翻译导致 `migrate-legacy` 幂等 `repair` 误报内容不一致。

---

## [v0.6.0-beta.4] - 2026-12-22

### 增量复审的内容封口继承：全暂存区封口不再误杀前轮已审未变化文件（issue #112，2026-12-22）

- fix(review): round ≥ 2 会话复审只审上轮问题文件（探索预算增量限制）时，未变化且前轮已审的暂存文件按「路径 + 当前内容摘要 == 前轮记录」自动继承进本轮 v4 内容封口（条目带 `review_round` 来源轮次，同路径取最新轮），`workflow finish` / `verify` 的全暂存区封口不再把首轮已审文件当新增范围判 `scope_stale` 扣重试额度；轮间已改且本轮未审的暂存文件仍 fail-closed（继承跳过 ⇒ 封口红点名）。
- feat(review): round ≥ 2 派工包新增「增量复审覆盖」节——上轮 findings 涉及文件（探索预算禁读历史轮产物，焦点由派工单点名）/ 本轮必审（暂存面较上轮新增或已变化，须全部列入 `coverage.selected[]`）/ 自动继承（上轮已审且未变化，转换时并入封口，无需重审）。
- fix(review): 转换器核验继承来源——`review_round` 标记条目必须在对应轮 `findings/<unit>.r<轮>.json` 的 `review_scope.files` 有同内容记录，未审路径不得借继承混进封口；本轮实审计数与 `reviewed_files` 对账只数本轮条目（形态门 `review_policy` 同口径，「继承条目按来源轮另计」）。
- test: `tests/test_atlas_review.py` +2（round 2 增量继承后全暂存区封口 PASS / 轮间已改未审仍 `scope_stale`）、`tests/test_cli_review_convert.py` +3（伪造继承拒收 / 合法继承保留来源轮 / 越界来源轮拒收）、`tests/test_review_report.py` +1（形态层本轮对账与来源轮越界）；变异 **M357**（撤掉继承）/ **M358**（撤掉继承来源核验）四段对拍咬合。
- chore(golden): 安装器 golden 重录（源包脚本变化）。
- chore(test): 平台夹具四轨按实时 collected 重写（3497→3503）；门册用例数、地图行数锚与变异编号上限同批更新。

### 指针段并行前馈补可执行收口形态（issue #113，2026-12-22）

- fix(pointer): 指针段「拆开并行做」前馈追加两条子弹：① 多卡收口次序固定——全部写完 → 统一暂存 → 逐卡交错 `verify A → finish A → verify B → finish B`，别先全量 verify 再逐个 finish（变更/缺陷节点 verify / finish 会自动暂存产物，早先的 verify 会撞 `scope_stale` 判红扣预算）；② 每张卡 verify 审的是**整个暂存区**——`review_scope.files` 含其他卡的改动，门不拦，全绿不等于只审过本卡，卡自带 `paths` / 覆盖矩阵才把审查对到本卡。治 issue #113 报的「前馈放开并行、门禁未同口径表述」design-conflict；门禁面零改动（`DEF-20261222-02` 拍板不变）。**升级影响**：采纳仓须重跑 `atlas init` / `install.py --update` 才咬合。
- docs(quick-start): 收口条同口径补多卡收口次序与审查面一句。
- test(wiring): `test_snippet_exists` 措辞钉「逐卡交错」「整个暂存区」（两句被改写时必须显式动测试）。
- docs(design): `DESIGN.md` 新增 D230 决策行。
- chore(golden): 安装器 golden 重录（指针段源副本与装配副本 sha256 变化），8/8 复校全绿。

## [v0.6.0-beta.3] - 2026-12-22

### 撤回指针段的 `--tasks` 拆卡指引，改一句前馈（issue #110 方向纠正，2026-12-21）

- fix(pointer): 撤掉 v0.6.0-beta.2 写进 `patches/project-wiring/agent-pointer.md` 的 `--tasks` 拆卡指引与三条硬边界（多卡 = 清单每条一张卡 / 清单定稿后再 plan / 留痕落点 `work/` 等），开工行恢复原样；只留一句前馈：「大的需求里如果有**能独立验证**的部分，拆开并行做（子 agent / 多会话都行），别串行硬扛；小需求别硬拆。」——维护者判定：要的不是一个需求拆多张平级卡（`--tasks` 是与 `--requirement` 平级的人工旁路，违 `single-source.md` §1/§45/§76 的单源原则），而是**一个需求一张卡、拆在卡内、能独立验证的部分并行做**；且不要机制、不要反馈。
- docs(quick-start): 删掉 v0.6.0-beta.2 补的那段并行边界。
- chore(duty-review): `QUEUE.md` 观察室那条 #110 并注移入归档区并标撤回（观察室行不删）。
- chore(golden): 安装器 golden 重录 8/8（指针段再变）。
- 未撤：`scripts/atlas_workflow.py` 的 `_group_hint`（`verify` / `finish` 收到组号时点名组内卡号）——与方向无关的独立报错修正，保留。

### 需求拆分声明 `split.md` 取代 `--tasks` 清单（RFC-20261221-02，2026-12-21）

- feat(workflow): `atlas workflow plan --requirement <落点>` 支持需求节点同目录 `split.md` 拆分声明（表 `| 组 | 条目 | 依赖 | 标题 |`，4 列固定）：条目只引用本节点 `items.md` 的 ID（同节点校验；幽灵/跨节点/空条目/重复组 id/依赖未知/自依赖/成环/畸形表/symlink/不可读/多候选表 ⇒ exit 2）；≥2 组按行序建 `<ID>-01..NN` 平级卡、1 组 `<ID>`；依赖列映射 `depends_on`（复用环检测与 dispatch 依赖门）；每卡 `acs` = 组标题 + 引用条目 `items.md` 原文列命中的域级 AC（`AC-<DOMAIN>-NNN` 且 ∈ `scan_known_acs`；非法词形/方案层/截断 token 过滤 + 双源 WARN；AC 须写进组标题，AC-less 组卡在成员仓不可用）、`affected_domains` 由 AC 反推；卡 `requirement-items.md` 由 plan 预填并刷新机器行（人工行/豁免行保留；解析失败不覆盖）；`split_source` 闭集改为 `unit|requirement|split_file`；无 split.md 时 plan 收尾无条件 stderr 提示（覆盖 `--json`）入口；重跑漂移/组序插组/同落点其他 unit/无 `--requirement` 遇 split 组卡（exit 2）/已归档组卡按 `split_group`+`split_entries` 跳过（`archived_skipped`；N==1 撞归档 exit 2；全归档 0 卡 exit 2 先于写卡与 prune）/孤儿扫描含 base 卡且只删纯机器骨架（人工领取行、覆盖矩阵数据、既有守卫、跨需求 requirement_root 归一不同 ⇒ 保护）；`dispatch --unit` 组优先仅当与 base 卡归一 requirement_root 相同（不同 die 点名）；`cmd_archive` 补 `_reindex_archived_card` 索引跟迁、`archive_task` 补源目录 symlink 断言；`get_next_runnable_task` completed 集含归档并坏归档回落活跃集；AC 候选 `AC_RE` 加 token 边界防截断（跨模式收紧）。
- **破坏性变更**：删除 `plan --tasks` / `run --tasks` 参数、`_load_tasks_file`、`scan_task_items` / `TASK_ITEM_RE` / `_parse_dep_tokens` / `_resolve_depends_on`；旧清单不再消费（传 `--tasks` ⇒ argparse unrecognized arguments exit 2）；无自动迁移。**升级须知**：把旧清单改写为需求节点 `split.md` 再重跑 `plan --requirement <落点>`（重跑必须带 `--requirement`）；单卡正文「档位：」保留，多卡按档位通道随旧清单删除（新建 split 组卡回落全局缺省 2，在途旧卡已写 `verify_attempts_tier` 由 `write_task_card` 继承保留，非 todo 改 tier 打 WARN；split 模式忽略 requirement.md 行首「档位：」行并 WARN，单卡仍 fail-closed）；组标题写 AC（`AC-<DOMAIN>-NNN` 且已沉淀产品事实；非法词形/方案层/截断 AC 被过滤出 acs + WARN，逃生口 = 条目不领 / 先迁移产品事实 AC 编号 / 深层 facts 抄进 `facts/*.md` / 退回单卡仅规避 split 过滤不规避校验器词形判据）；`split.md` 定稿后再 plan、在途不插组不重排（位置 id 复用会就地覆写）；已废清单通道归档卡撞 id 换 `--unit`；旧 base 卡残留分节点处置（初始需求 `finish --force`；变更/缺陷原地 `status=completed` 后 `atlas workflow archive --unit <ID>`，必须 mv 不得 cp，先清同 ID 双份卡）。
- docs(contracts): `shared/single-source.md` §1/§4 登记 `split.md`；`rings/facts/reference.md` §12.1/§12.2⑤/§12.3③④⑤/§12.4① 更新；`DESIGN.md` 新增 D229 并注 D221/D225；`docs/guide/quick-start.md` / `RUNBOOK.md` / `docs/map/cli.md` / `docs/map/atlas-map.html` 改写；`tests/test_canonical_consistency.py` 否决词登记（仅 DESIGN D229 与 VETO_WORDS；扫面文档禁用该连续串）。
- chore(deferred): `atlas defer` 新增 dropped 条目（split 档位列 / 多卡按卡判档通道；同树多卡暂存面隔离 / verify 按卡作用域）。
- chore(golden): 安装器 golden 全量重录（8/8）；平台夹具四轨按实时 collected 重写；门册用例数与地图四处行数锚同批更新。

## [v0.6.0-beta.2] - 2026-12-21

### 执行层并行边界提示面补齐（issue #110，2026-12-21）

- feat(pointer): `patches/project-wiring/agent-pointer.md` 开工行补 `[--requirement <需求落点>] [--tasks <清单文件>]`，并写进三条硬边界（同一工作树一次只推进一张卡——verify 审整个暂存区、finish 要求全仓无未暂存改动，两卡都暂存后再 verify 会跨卡污染验收范围且门不拦 / 清单定稿后再 plan、在途不插不重排、重跑带上同一份 `--tasks` / 留痕落点 `work/` 或卡内 `deferred.md`，不写 `prd.md` / `dispatch.md`）+ 反向提醒（小需求不硬拆）+ 范围提醒（`plan --paths` 对全组生效，按卡范围在 dispatch 传，且只影响派工最小注入）。**升级影响**：采纳仓须重跑 `atlas init` / `install.py --update` 才咬合。
- fix(workflow): `verify` / `finish` 收到**任务组标识**（如 `T-15`，组内是 `T-15-01`…）时不再只报「任务卡不存在」，改为点名组内卡号并指向 `atlas workflow status`（`_group_hint`，`scripts/atlas_workflow.py`）。退出码不变（`no_task_card` / 2），不新增判据——组确实存在，旧文案会误导执行器以为卡没了。配套把指针段与 quick-start 里「verify/finish 用具体卡号」那条**删掉**（已由工具 carry），`--tasks` 那条压成半句（工具已对孤儿出 WARN）。新增 `tests/test_atlas_workflow.py::test_verify_and_finish_point_group_id_at_member_cards`；平台夹具 3485→3486、门册用例数 235→236、地图行数锚 1440→1461 同批更新。
- docs(quick-start): 人类面补同一句并行边界与两条配套。
- docs(runbook): 更正 `RUNBOOK.md` 的假陈述——派工单**不含** `atlas-apply` 的 `apply` 指令（`_support/workflow_dispatch.py` 全文 199 行无该指令），跨环资产更新另由 `atlas-apply` 承接。
- docs(design): `DESIGN.md` D225 改动面的 `rings/prd/reference.md` §12.3 加更正注——该路径已随 #103 `prd/`→`facts/` 改名迁至 `rings/facts/reference.md`，条款实际落在 `rings/facts/reference.md:538`。
- chore(golden): 安装器 golden 全量重录（8/8 场景；`--record` 后 `--check` 复校全绿）。载荷变化 = 指针段源副本与装配副本、`AGENTS.md` 注入段、`.atlas/MANIFEST.json` 摘要。
- chore(deferred): 后置三态落账——`DEF-20261221-01`（B 档卡内子步骤依赖图，open，触发器 2027-06-30；G1 未达：病案 1 < n≥3、成本份额未估）/ `DEF-20261221-02`（A2 派工单 §5，dropped）/ `DEF-20261221-03`（域切点正名，dropped）/ `DEF-20261221-04`（atlas-apply 拆卡指引，dropped）。
- chore(duty-review): `duty-review/QUEUE.md` 观察室并注 #110 = 「并行多会话下的规划文件与账本隔离三例」行的第 2 个同类信号（病案数仍 1），走 `scripts/atlas_ledger.py append` 写通道。

## [v0.6.0-beta.1] - 2026-12-21

### `prd_schema` 只支持 2：档位判定只读 front matter（issue #109，2026-12-21）

- fix(solution,facts): `prd_schema_too_low` 改为只读 front matter 的声明——`prd_schema` 低于 2（含未写，按 1）即 FAIL，高于 2 仍 `prd_schema_unsupported`。退役按「首次提交日期 vs 手填发布日」判新文件的日期判据、常量 `PRD_SCHEMA_2_FROM`（自引入起为 `None`，判据从未触发，只剩 `prd_schema_gate_unarmed` WARN 空响）、1 档到 2027-06-30 的 `evidence_deadline_approaching` 缓冲，以及发版门 D-40「常量 = 0.4.0 tag 日期」断言。`solution check` 与成员侧 `validate_facts` 共用 `prd_schema_findings(text, rel)` 单源，「PRD schema 档位」独立行并入「PRD 证据列」行（`DESIGN.md` D228）。
- fix(solution): `migrate --to 2` 对缺失的 `prd_schema` 补 2（原补 1，在新判据下等于写出会被判红的值）；已有值一律不动。**升级影响**：存量产品事实若停在 `prd_schema: 1` 或未写 ⇒ `validate_facts` / `solution check` 报 `prd_schema_too_low`，按提示把 front matter 改成 `prd_schema: 2` 并给 Assumptions 表补 `证据状态` / `证据指针` 两列（没有 Assumptions 表的只需改声明）。
- fix(task-card): `validators/validate_task_card.py` 的 Confirmed 证据列不再按产品事实 `prd_schema` 档位分档——缺表 / 缺列 / 缺证据指针立即 FAIL（退役 `prd_schema()` 档位探测、`SCHEMA_RE` 与「`prd_schema: 1` 到 2027-06-30 只 WARN」缓冲）。**升级影响**：任务卡 Confirmed 表缺 `确认项` / `证据状态` / `证据指针` 列的，在 `prd_schema: 1` 仓里也从 WARN 变 FAIL。
- test: `tests/test_prd_schema.py` / `tests/test_atlas_solution.py` 按新判据重钉（无 git 目录下同样判得出 `prd_schema_too_low`、退役符号不存在、注入 1 ⇒ FAIL → 逐字节还原 ⇒ PASS）；四轨 `platform_collected` 按实时 collected 整体重写 3486→3485，`platform_skips.json` 各轨 `accepted_skips` −1。

## [v0.5.0-beta.23] - 2026-12-20

### E2E 悬停前置可见性等待 + 真跑环境打通（2026-12-20）

- fix(e2e): `hover` 动作前必发 `await <locator>.waitFor({ state: 'visible' })`。现场 = 禁用按钮上首跑偶发 `Element is not visible`（`E2E-APP-AGENT-DETAIL-001` / 7,092ms / 元素已 resolve 且 `aria-label` 与 `disabled` 属性都对，只在 hover 步失败，`force: true` 已加仍报）；根因 = 渲染窗内元素已挂载但尚未有可见盒子（`force` 只跳 actionability 检查，指针动作仍需可算命中点）。**与 force 正交**（`native` 变体同样先等），`click` 不加（其可见性由 force 语义承担）。契约 = `rings/e2e/reference.md` §5.5 `hover` 行；钉 = `tests/test_gen_e2e_scripts.py::test_hover_emits_visible_wait_before_action`（M354）。**如实声明**：原红随后 3 连绿、修前无法复现 ⇒ 按「单次现场修的，无复现验证」结案，验收 = 原现场不再出现而非能复现原红。
- test(e2e): 打通真跑环境后复验 `issue #63` ③ 根（`tests/test_atlas_verify_playground.py` **2 passed 真跑**，此前长期 SKIP）⇒ 整条出库；①② 根早已随 `a01dac2` 门退役无对象。

### 兜底审查报告补 schema_version（`RFC-20261220-03` 收窄版，2026-12-20）

- feat(e2e): `auto_heal_review_report()` 的 payload 增 `"schema_version": 2`——该报告 `checks` 为空、无 delta 对账、无 `scope-manifest`，v2 是该形状的最小合法档位（v3 需 `delta_only`、v4 需 `--scope-manifest`）。不写则四处 `data.get("schema_version", 1)` 回落把它当 v1 读，让「任一 Critical 即阻断」的最严语义落到一份没有任何 finding 的兜底报告上。双评 A/B 均判「需重大调整」后砍掉原三步走的 (b)(c)，三条退回 `DEF-20261220-02/03/04`。钉 = 兜底报告必带该键。
- test(review): 补 v1 防绕过闸回归钉 `test_v1_reports_block_on_any_critical_without_exemption`——`_support/review_policy.py:128` 的 `if schema_version < 2: return True` 此前**零测试覆盖**（M100 只钉 v2 签字严格性），删掉不会有任何用例变红，而它守的是「`--schema-version 1` 不得成为绕过后门」。6 条断言 + `return True → False` 变异验证。

### 子进程超时清理进程组（2026-12-20）

- fix(review,backend): 裸 `subprocess.run(timeout=)` 超时只杀直接子进程，`npx` / `gradle` / `pytest-xdist` 起的孤儿会在门返回后继续跑并继续写工作树（对阻断门尤其有害：收口侧的新鲜度门 / 陈旧锚会在「无测试结论」的情况下变红）。新增 `_support/proc_group.py::run_with_group_kill` 统一实现——POSIX 用 `start_new_session=True` + `os.killpg(SIGKILL)`，Windows 用 `CREATE_NEW_PROCESS_GROUP` + `taskkill /F /T`；安全阀 = 子进程 pgid 等于调用方 pgid 时退回只杀直接子进程（`start_new_session` 失效时 `killpg` 会连调用方一起杀，实测表现为 pytest 静默消失零输出）。接入两处：`scripts/atlas_review.py` 的 `--check-cmd` / `--fix-cmd` 此前**完全没有超时**（`shell=True` 无 `timeout=`）⇒ 传个会挂住的命令 verify 永久卡死，新增 `--check-timeout`（默认 1800s，超时 FAIL 并明示「进程组已清理」）；`_support/backend_exec_v2.py::_run` 保留 120s 超时但改走进程组清理。钉 = `tests/test_proc_group.py` 6 条（含孤儿孙进程写标记文件的真杀验证）+ `test_atlas_review.py` 1 条；变异实测有效（摘 `start_new_session` ⇒ 孤儿存活写标记 ⇒ 红；换回裸 `subprocess.run` ⇒ 挂 60s 后红），**但未铸 M 编号**（见 `duty-review/bugs.md` 同批登记）。
- fix(check): 主干补接进程组清理——`scripts/atlas_check.py::run()` 此前仍是裸 `subprocess.run(timeout=)`，而它是最大的外部命令消费者（Playwright E2E 真跑 `:1366`、external 靶场 `reset:` `:1237`/`:1339`）。根因 = `proc_group` 落地时没有一道「所有带 `timeout=` 的子进程调用必须走它」的守卫。同批修 `proc_group` 自身缺陷：`encoding` / `errors` 被无条件传给 `Popen`（`Popen` 见 `encoding` 即开文本模式）⇒ `text=False` 也回 str，破坏 `_decode_output` 的多编码回退。钉 = `test_run_timeout_kills_the_whole_process_group`（M352）+ `test_text_false_returns_bytes`（M353）。

## [v0.5.0-beta.22] - 2026-12-20

- fix(review): 跨轮审查按内容来源识别真实漂移，报告工作树不可用时给出告警，重复代码优先核实报告行区间。截断 UTF-8 报告按产物不完整处理，Windows 保留 Git 中文路径与检查进程诊断（#107）。
- feat(ci,win): 完成三平台四轨（Ubuntu POSIX / macOS / Windows Git Bash / Windows Native PowerShell）兼容性治理与 CI 全矩阵门禁：`tests.yml` 新增 `macos-15` 轨、`workflow_dispatch` 参数校验（`pytest_dispatch.py`）、Playwright 最新稳定版解析链闭合与 `ATLAS_DISABLE_GIT_BASH` Git Bash 隔离；`release.py` 升级为 `dispatch_nonce` 关联全量 run、四环境 full-suite artifact/junit 下载校验、按 `(workflow_path, event)` 校验 push 最新 run 及打 tag 前远端 tip 复检；完成产品 POSIX 调用点与 Windows `.cmd`/UTF-8/原子追加日志/`newline="\n"` 修复，补齐 `tests/platform_skips.json` 双层跳过审计、`tests/test_platform_skips.py` 与四环境核心全流程测试 `tests/test_cross_platform_smoke.py`。
- fix(win): 四轨全量残余失败按根因清零（`0a97809` 冻结基线，run `50500814109` 四 job 全 success、四环境 `0 failed / 0 errors`、`skip_audit_passed=true`）——`make_review_inputs.py` 识别 POSIX/NT 双绝对路径形态（Windows `Path('/tmp/...').is_absolute()` 为假导致 `NotImplementedError`）；`atlas_bug.py` 输出的 `requirement_root` / 多命中诊断 / `record` 统一 `.as_posix()`；`_support/fact_writeback.py` 校验器启动经 `subprocess_target` 支持 Windows `.cmd` shim；`_support/recall.py` 的 FRAS 快照改用 `git show` 原始字节落盘（文本模式在 Windows 转 CRLF 使 blob 哈希不符，导致预测快照被弃、v2 对账退化为 SKIP）；`gen_e2e_scripts.py` 的 teardown 模板对 `.cmd`/`.bat` 解释器经 `ComSpec /c` 包装并用 `realpathSync` 消解 8.3 短路径；`test_atlas_solution.py` 模板仓关闭后台 `gc.auto`/`maintenance.auto` 并在 `copytree` 忽略瞬态 `*.lock`（macOS 全量 flake）。基线冻结：Windows 两轨各新增 2 个 `test_guarded_continuation` p1 只读 git 包装器 `runtime_guard` 实际触发（`accepted_skips` 25→27 / 30→32），`duty-review/env-reds.md` 的 ENV-01 因转绿删行。

## [v0.5.0-beta.21] - 2026-12-19

### 会话审查派工绑定（issue #105，2026-12-19）

- fix(review): 会话执行器（`impl_review.executor: session`）派工时把 (需求 ID, round, 候选内容) 登记到 `<报告目录>/review-dispatch.json`，复跑时三者全对齐才消费 `cli.json`——此前只判断 `cli.json` 是否存在，暂存内容改版后旧审查结论可直接给新版产出新一轮 PASS（`--round 2` 或 `atlas workflow verify` 的自动递增轮都会命中）。候选 = `--staged` 的暂存区改动（逐路径 mode 与 blob）或 `--from..--to` 解析后的提交对加范围内各文件的工作树内容摘要；不符或没有派工登记 ⇒ 旧产物归档 `cli.stale/` 并按当前候选重新派工（仍「待审」exit 2），本轮已转换过则指引递增 round。同一候选同一轮可断点续跑；审查产物目录内的暂存变化不计入候选。范围模式的 `--from/--to` 解析不了（非 git 仓 / 坏 ref）时在派工前即拒绝。

### workflow 状态与正式检查一致性（issue #106，2026-12-19）

- fix(workflow): `atlas workflow verify` 在审查子进程返回 0 之后的复核失败（如 review.json 为 WARN）按 cause 记入 `attempts.jsonl`——`review_not_passed` / `scope_stale` 扣预算，报告缺失 / 半截不扣；`--json` 输出 `paused_reason`。该路径此前只返回退出码 1，不留痕不计数（M348）。
- fix(workflow): `atlas workflow progress` / `status` 的下一步建议与正式检查同判：报告完整性与通过判据共用 finish / verify 复核的读面，逐轮 `findings/*.rN.json` 只作历史展示——只有 findings 显示 PASS 而未生成 review.json 时不再建议 `finish`（M345）。
- fix(workflow): 进度探针按封口门同判据比对索引内容（`atlas review --staged` 产出的 `hash_source: index` 报告此前不比内容）：同一路径改成新内容并重新暂存、多出非审查路径、实审文件被取消暂存 ⇒ 回 `verify`；回推登记产物等合法产物不再把缺陷 / 变更卡导回 `verify` 空转（M344）。两处只偏保守（多导一次 `verify`、不误判 `finish`）的登记边界见门册 C-17 盲区列。
- fix(workflow): verify 来源标记按任务落 `.atlas/runs/workflow-review-origin/<任务ID>.json`——多卡并行时先 verify 的卡不再被后 verify 的卡顶掉来源标记，receipt enforce 模式下各卡按自己的标记收口；升级前落在单文件槽的标记对同一任务仍有效（M346）。
- note(workflow): 进度 / 状态探针的只读 git 白名单新增实测模板 `git show <SPEC>`（读索引与 HEAD blob）；白名单未放行该模板的只读包装器下，探针退回路径级判断（M347）。

### quick-start 补 `.atlas/` 提交面说明（2026-12-19）

- docs(guide): `docs/guide/quick-start.md` 写明 `.atlas/` 里哪些要提交——装配包（契约、校验器、模板）被默认规则忽略、`atlas update` 整包刷新；`.atlas/spec/`（结构事实）与 `.atlas/tasks/`（任务账本）随项目变化，须进仓库（同事克隆后缺它们会按「未开户」跳过结构刷新与收尾检查）；并列出 Atlas 不写规则的两态（项目无 `.gitignore` / 已有自定义 `.atlas` 规则）需自行确认。

## [v0.5.0-beta.20] - 2026-12-17

### 产品事实迁移的仓库边界（issue #104，2026-12-17）

- fix(deps): `package.json` 补声明 `extensions/pi.ts` 引用的 `typebox` 依赖——此前主树跑全量测试恒红 4 条（bun 解析 `typebox` 失败），全新 clone / CI 靠 bun 自动安装缺包掩盖了漏声明。
- fix(migrate): `atlas migrate facts` 只迁移当前仓——嵌套 Git 仓（`.git` 目录 / worktree 子模块的 `.git` 文件）与 `atlas.solution.yaml` 声明的成员仓不读取、不改写；整目录搬迁遇嵌套仓或与成员仓重叠时拒绝写入（预览与 `--apply` 同拦）。成员仓迁移需逐仓单独执行；父仓 ac-crosswalk 的成员路径只随成员仓实际落点同步（成员仓后迁移时重跑本命令补同步），未迁移成员的行保持原路径；`<assets>/atlas-reports/` 历史归档与任意层级的 `.atlas` / `reviews` / `archive` 不再进入引用改写面。

## [v0.5.0-beta.19] - 2026-12-17

### 产品事实命名与旧仓显式迁移（#103，2026-12-17）

- feat(facts): 产品事实落点由 `product/prd/` 改为 `product/facts/`（全局 `facts.md`、域级 `<domain>-facts.md`）；环、skill、模板、校验器同步更名为 `rings/facts`、`atlas-facts`、`templates/facts`、`validate_facts`。旧仓 `prd/` 与 `-prd.md` 保留兼容读取，`atlas_check` 给 `legacy_facts_dir` WARN；需求确认稿 `requirement.md`、任务卡 `prd.md` 与机器字段 `prd_version` / `prd_schema` 不变。
- feat(migrate): 新增 `atlas migrate facts`（默认预览，`--apply` 才写入）：按资产根搬迁目录、改名全局/域级文件、更新现行引用；已收口需求的提交绑定快照与审查证据不重写，symlink / 目标冲突 / 混用后缀拒绝写入。
- fix(facts): 产品事实新旧双落点冲突、混用文件名由布局解析与校验器显式报红；写回与 `check` 在读面/写面统一守卫，避免分裂真相源。

## [v0.5.0-beta.18] - 2026-12-16

### 判分面八缺陷修复批（RFC-20261216-01，2026-12-16）

- fix(workflow): `atlas workflow verify` 与 finish 共用 `review_allowed_extras`（回推产物 + attempt 写回），不再把合法回推产物判 `scope_stale`；receipt 有 `review_scope.files` 时逐文件复算、无 `files` 保留旧整体摘要，审查集含/不含回推产物两态都过（M327）。
- fix(release): 发版闸要求 `POSIX batch preflight`、`Windows smoke (Git Bash / CLI)`、`Windows native (PowerShell, no bash)` 三个 job 真实出现且 success；任何 job `failure/cancelled/timed_out/action_required` 仍拦，缺 job 首轮点名（M328）。
- fix(preflight): 改动 `validators/**` 时在账本窄集之外并路径/文件名/`validators.<stem>`/`from validators import <stem>` 反查；`scripts/atlas_check.py` 并定向专测，避免改校验器却漏跑其专测（M329）。
- fix(workflow): finish 与 plan 的 AC 匹配改为 token 边界，`AC-HOME-01` 不再命中 `AC-HOME-011`，邻号 AC 不再借绿/误杀/写进任务卡（M330）。
- fix(structure): `apis` 的 shared→domain 迁移按列继承手写语义列（域非空优先、shared 兜底）；`data-models-shared.md` 去掉误导性空字典（M331）。
- fix(structure): 指针行三列判等、漂移键仍用两列；两 app 同 `spec_entry` 不再折叠成一行或互相抄语义（M332）。
- fix(install): 装配判据改为“`.atlas` 中 `runs/` 之外有条目”：`atlas check --fast` 的 debris 可正常 `init`，全新 clone 与中断装配可 `update`，ABLATION 仍按 P3-b 拒绝（M333）。
- chore(golden): 归一化 `.atlas/VERSION` 首行、`.atlas/MANIFEST.json` 的 `digest` 与 `package.json` 哈希、`.atlas/package.json` 版本、版本戳输出行；纯版本发版不再触发重录，载荷变化仍重录。

### 纯接口用例的 `testid:` 允许显式空清单（issue #100，2026-12-16）

- fix(e2e): `validators/validate_e2e_index.py` 的「分片块字段齐」不再把纯接口用例的显式空 `testid:` 报成 `缺:testid`——每条 `expected` 都是 `api` 主动接口断言、每条 `step` 都不触达页面元素（`goto` / `refresh` / `send`）且 `testid:` 键写在块里时放行；省略键、混入元素步骤 / 元素断言 / `request` 被动断言仍 FAIL 并点名 `缺:testid`。配套 `scripts/gen_e2e_scripts.py`：该形态不再发射页面就绪锚点 `atlasAwaitAnyDeclared(page, [], …)`（空清单恒不命中，修复前每条用例在等待上限处超时红），守卫导航照旧。判据单源 `_support/case_block.py::is_pure_api_block`，索引校验器与生成器共用；空清单写法 `testid: []` / `testid: ""` / 仅注释与裸 `testid:` 等价（`parse_block` 解析侧归一，`成员依赖` 同款先例——不归一会被读成 `["[]"]` 这类真值假项，含元素操作的用例反而绕过判据）；含元素面用例的行为逐字不变（`DESIGN.md` D226）。

### E2E 外部执行接入与宿主 AI 自主接线（RFC-20261216-02 / issue #101，2026-12-16）

- feat(e2e): `e2e.runner` 扩三态 `node-playwright`（缺省）/ `external`（纯外部，无浏览器与 `app_base_url` 依赖）/ `hybrid`（两轨并存）；外部用例只挂索引页面表 `路由 = external:<target>` 的分片页，禁止用例级 `runner` 覆盖、与 `/` 页混写、同靶场活跃用例共用同一 `exec_ref`（M337 / M338）。
- feat(e2e): 新增独立 `shared/schemas/e2e-external-report.json` 与判分内核 `_support/e2e_external.py`，`result` / `result_command` 统一只收完整信封；探针先行、按靶场全 active `exec_ref` 覆盖、`source: manual` 硬拒、纯离线报告强校 `target_revision` 7–40 位 SHA 前向匹配与工作区干净（仅豁免 `.atlas/`、`.adapter-out/`、`e2e_reviews_dir/` 与 `structure.local_dirty_paths`）、多靶场与 `hybrid` 按 `FAIL > SKIP > PASS` 聚合（M339）。
- fix(e2e): `atlas_verify` 改读 `atlas_check --json` 结构化门行，见 `E2E 真跑 = SKIP/FAIL` 立即停环——不回填索引、不写当日留档，重起靶场后当日重跑不再被短路（M340）；`e2e_console` 按 `case_runner` 分流执行外部单条、按靶场隔离适配器指纹，未配置 `run_case_command` 时禁用假单条按钮（M341）。
- test(e2e): 新增三例真装配留出夹具（`tests/test_e2e_external_holdout.py`，真实 `bash install.sh` + 真实子进程 + 本地 TCP socket，零 monkeypatch）：停服 `env_not_ready` 不动索引不产留档、重起回填 `green` 并过 `workflow finish` 前置；多靶场互不顶替；`hybrid` 下 `validate_testids` 零误报且四类离线负例逐条按预期原因判红。
- fix(e2e): 落刀后独立复核暴露的六处假绿/误判通道一并收口——活跃用例集改以索引主表对账 manifest（过期生成物不再「零用例全通过」）；`command` 豁免新鲜度改为「本次报告确由该命令产出」（`result` / `result_command` 均按产物 `mtime` 判定，no-op 命令不再买断豁免）；脏面改取 `git diff HEAD`（含已暂存未提交）；`structure.local_dirty_paths` 不得覆盖 `product/e2e/cases/`、索引、`scripts/` 与 `stack-profile.yaml`；`hybrid` 下 UI 轨失败同样清外部快照；声明 `command` 却无探针时按未就绪处理（M342）。

---

## [v0.5.0-beta.17] - 2026-12-16

### `render_apis` 重写 `global/apis-shared.md` 保留既有行语义列（issue #99，2026-12-16）

- fix(structure): `scripts/refresh_structure.py::render_apis` 的 shared 分支改传已读取的 `sold = old_rows_by_key(spath, API_HEADER, ["方法", "路径"])` 给 `merge_cells`（与域级分支一致），不再传空字典 `{}`。修复前落在 `global/apis-shared.md` 的端点与 D 类指针入口行在补写 `用途 / 请求要点 / 响应要点` 后，每次 `--apply` / `--chain` 都会被静默清空、dry-run 持续报 `facts ~`；修复后同键行保留既有语义列、`enum` 列（`方法` / `路径` / `来源模块`）仍以适配器为准、重跑字节幂等（`facts =`）。

---

## [v0.5.0-beta.16] - 2026-12-16

### api 类别域归属支持 `domains[].api_paths` 二级分域（issue #98，2026-12-16）

- feat(structure): `_meta.json.domains[]` 新增可选字段 `api_paths`（非空字符串列表，支持 `"/api/orders/*"` 或 `"GET /api/orders/*"` 形态）。`scripts/refresh_structure.py::domain_of` 对 `api` 类别按两级顺序归属：先按 `globs` 匹配 `source_file`（命中即用，拆分仓行为不变）；未命中时再按 `(method, path)` 匹配各域 `api_paths`（沿用 `_lit` 最长字面量优先，同路径含动词前缀优先于无动词；多域最高分打平 ⇒ stderr `WARN` 并退回 `global/apis-shared.md`，不静默取第一个）；`api_paths` 不影响 `routes` / `models` 与路径召回调用方。
- fix(structure): `validators/validate_structure.py` 与 `refresh_structure.load_meta` 校验 `domains[].api_paths` 形态，拒绝标量字符串或含空/非字符串元素，防止按字符拆串误匹配；同步更新 `rings/structure/reference.md`、`shared/stack-profile.md`、`templates/structure/_meta.json` 与 `shared/gates.md`。

> **升级须知（单入口路由文件采纳仓）**：在 `_meta.json.domains[]` 为各域补充 `api_paths` 后重新接入 `adapters.api` 并运行 `refresh_structure.py --apply`（或 `--chain`），接口事实会自动按路径规则分回各域 `current/<domain>/apis.md` 并保留既有语义列；未命中域的接口保留在 `global/apis-shared.md`。

---

## [v0.5.0-beta.15] - 2026-12-16

### api 适配器支持 Go 组根空路径 `""` 注册（2026-12-16）

- fix(api): `adapters/api.py` 的 `GO_METHOD_RE` 允许匹配空字符串路径 `""`，`extract_go_routes()` 在接收者经 `_go_group_prefixes` 判定为路由组变量（`known` / `unknown` / `excluded_map`）或当前函数作用域存在 `<recv>.Group(...)` 调用时，将 `""` 按组根合成完整前缀（`_join_route(prefix, "")`，死方法进 `excluded`、不可知进 `skipped`）；`q.Get("")` 等非路由组接收者仍按原逻辑排除，避免 `q.Get("delay_ms")` 类调用误入路线且不再静默丢弃 `group.GET("", h)` 组根端点。

> **升级须知（已装配的 Go 采纳仓）**：升级后重跑 `refresh_structure.py --apply`（或 `--chain`），此前被漏抽的组根端点会以完整组前缀落入对应域的 `apis.md`，旧表同键语义列继续保留、新增行按 `validate_structure` WARN 补填即可。

---

## [v0.5.0-beta.14] - 2026-12-15

### `refresh_structure.domain_of()` 剥除 `source_file` 行号后缀（issue #97，2026-12-15）

- fix(structure): `scripts/refresh_structure.py::domain_of` 在做 `fnmatch` 匹配前剥除 `source_file` 末尾的 `:行号` / `:起-止行号` 后缀（`_LINE_SUFFIX_RE`，与 `validate_structure.py` 同正则）。修复前 `adapters/api.py` 与 `adapters/routes.py` 产出的带行号 `source_file` 在非通配结尾 glob 下恒不命中，导致 `api` 项全部落入 `global/apis-shared.md`（域级 `current/<domain>/apis.md` 不更新）且 `routes.md` 新增行「域」列算成 `—`；`app_of` 与持久化 `来源文件` 列保留行号不变。
- fix(structure): `render_apis` 在 `items` 或 `pointers` 非空且无 shared 行（`srows` 为空）时，清理已有的适配器托管 `global/apis-shared.md`（有 `atlas:facts` 标记后用户尾注时只清事实表、保留尾注；无标记手写文件与 dry-run 均不动），避免升级重跑后 bug 期残留表与域级表并存造成漂移。

> **升级须知（已装配且受影响的采纳仓）**：升级后重跑 `refresh_structure.py --apply`（或 `--chain`），接口事实会自动分回各域 `current/<domain>/apis.md`，纯适配器托管的冗余 `global/apis-shared.md` 会自动清理；`global/routes.md` 中既有被标为 `—` 的行可按需要刷新/补齐域列。

---

## [v0.5.0-beta.13] - 2026-12-15

### api 适配器 B4 跨包证据面按构建单元收窄（issue #96，2026-12-15）

- fix(api): Go 零调用点判定的跨包保守检查（B4）只在被分析包的**构建单元**内取证：有 `go.mod` 时 = 本 module 根 + 经本地 `replace` / `go.work` 可到达它的其他 module 根；无 `go.mod` 时 = 最近的 git 仓根，仓根之下再无边界时退回整个 `--root`。多仓工作区（solution 根下并置多个独立仓 / module）里，别的仓的 MB 级生成文件与尾段同名的包导入不再把本仓的零调用点 `RegisterRoutes` 方法整体打回 `skipped`（此前 B4 索引按整个 `--root` 建立，任一成员仓有超限文件即触发）。同 module 跨包调用、同仓多 app 的跨 `--app` 导入、`replace` / `go.work` 联动的调用方照旧留 `skipped`。

> **升级须知（已装配的多仓 Go 采纳仓）**：此前被别的仓拖累而卡在 `api_coverage.skipped` 的零调用点方法，升级重跑后迁入 `excluded`，接线前置随之解除；只含一个 module 的仓行为不变。

### 源仓自管理 trace 只读聚合查询（2026-12-15）

- feat(trace): 新增 `atlas trace <引用>`（`scripts/atlas_trace.py`，Atlas 源仓自管理工具，不装配进采纳仓）：按一个 trace 引用（RFC / REVIEW / ANALYSIS / D 决策行 / M 变异钉 / #issue / commit sha / 任务 unit）聚合 `proposals/`、`git log` 与 `.atlas/runs/check-events.jsonl` 三个来源。引用按类别做边界锚定防误匹配（`#9` 不命中 `#95`、`D12` 不命中 `D123`）；短 sha 有歧义时明确报 ambiguous，不静默取第一个；源缺失或未命中如实报告。纯只读：不写盘、不改状态、不参与任何门禁。`shared/gates.md` §2.5 登记该查询与变异钉 M325；采纳仓行为不变。

---

## [v0.5.0-beta.12] - 2026-12-15

### api 适配器零调用点组参数分档（issue #95，2026-12-15）

- fix(api): `api_coverage` 对齐 `models_coverage` 拆为 `skipped`（阻断接线）与 `excluded`（`excluded_items` + `excluded[]`，不阻断接线与 `--apply`/`--chain`）。可证明零调用点的 Go 组类型参数注册方法/函数（及其派生子组）不产出 `items` 也不再计入 `skipped`，改记 `api_coverage.excluded` 并向 stderr 打印 `[api] 按契约排除...`。
- fix(api): 零调用点准入守住四重保守边界（B1 同包全文本含点分/链式/表达式/结构体嵌入未命中接收者调用入 `skipped`；B2 同包函数/方法值引用入 `skipped`（文件分隔行不参与扫描）；B3 同包存在 `> 1 MiB` 或不可读兄弟文件留 `skipped`；B4 从仓根出发按外部目录级聚合判断跨包导入+调用/引用与超限/不可读头部兜底，导入路径按仓内 `go.mod` 的 `module`/`replace` 解析本地目录，含跨文件同包与三包 DI 接口分派），并维护 `seen_calls` 与 `unknown > excluded` 作用域优先级，避免在线路由被误排进 `excluded`；读不出的 Go 源文件自身记入 `skipped` 工具缺口。

> **升级须知（已装配的 Go 采纳仓）**：`api` 产物在 `items` 形态下新增 `excluded` / `excluded_items` 两键，原落入 `skipped` 的零调用点死 `RegisterRoutes` 方法会迁至 `excluded`，不再阻塞 `refresh_structure --apply` 与接线前置。

---

## [v0.5.0-beta.11] - 2026-12-15

### 采纳仓实测反馈（issues #91–#93，2026-12-15）

- fix(structure): `refresh_structure.py --apply` 半成品保护——`*_coverage.skipped` 非空、或产物带 `adapter_version` 而 `stack-profile.adapters` 未声明该类别接线 ⇒ 整类不写盘、保留既有手工事实（此前只凭 `.adapter-out/` 里有文件就整表重写，手工精编的语义列被无声冲掉）；首建不拦；人工确认走新增 `--accept-incomplete`，接受行为响亮留痕。
- fix(structure): `app_of` 认 `apps[].path` 为 `.` / `./` / 空（= 项目根本身，单应用仓常这么写）——此前既不等于 source_file 也不是其路径前缀 ⇒ 归属恒 None，路由表「应用」列退化成「—」，与既有手工事实行键整表对不上、阻断接线。多 app 时最长路径前缀仍优先。
- fix(models): `models_coverage` 分两档——`excluded[]` = 按契约判定「它不是表」（请求 / 响应载荷 DTO、无持久化证据结构体），`skipped[]` = 工具没覆盖到（读不出 / 解析失败）。接线前置只对 `skipped` 判非空；混记会让含载荷 DTO 的仓永远过不了前置。
- fix(routes): `__tests__/` 目录与 `*.test.*` / `*.spec.*` 不参与路由识别——夹具里内联的样例路由表此前被当站点级表产出假路由（实测多出 `/only-in-test`、`/spec-only`），或让覆盖完整的仓因整文件进 `skipped` 而永久过不了接线前置。
- fix(writeback): 收口门差分校验按**运行中代码所在的包**定位 `validate_prd.py`（此前按项目根找 `validators/`，而项目根下有该目录的只有 Atlas 源仓自身）——装配后的业务仓此前每个域都被判 `failed`、PRD 事实不落盘、需求状态无法机器推进；校验器改用当前解释器启动（不再固定 PATH 上的 `python3`）；校验器崩溃不再被读成「无新 FAIL」放行；环境前置不满足记域 `skipped` + 人工义务清单，不冒充域内容失败。差分校验本体此前在测试里被整体打桩，两种目录布局都没跑过——本批补 7 条不打桩用例（含装配后布局端到端）。

> **升级须知（已装配的采纳仓）**：`models` 产物新增 `excluded` / `excluded_items` 两键，旧 `skipped` 里被排除的结构体会迁到 `excluded`——接线判定只看 `skipped`（`excluded` 只作审计，不进接线前置）。收口门在非 git 索引态（候选树物化失败）现在记 `skipped`（`differential_env_unavailable`）而非 `failed`，人工义务清单会点名；域全部是这类 skip 时顶层 `status` 记 `blocked_env`（新档），不再与内容冲突同槽 `conflict`。被半成品保护拦下的类别**不推进结构 baseline、不清结构漂移标记**（否则 finish 的新鲜度门会假 PASS），只有 `--advance-baseline` 显式人工背书才越。

### api 适配器 Go 前缀解析（issue #94，2026-12-15）

- fix(api): 函数定义表按**接收者类型 + 函数名**登记，方法调用点按接收者类型归因——同一包内每个 handler 类型各有一个同名 `RegisterRoutes` 时（Go 主流写法），此前只有文本里第一个定义进表，其余作用域不知道形参是路由组，组内相对路径被当完整路径发出（实测 121 条 / 0 条带前缀）；接收者类型只认能静态读出的写法（形参、`&T{}` / `T{}` / `new(T)` / `NewT()`、`var` 声明），读不出（接口分派、range 变量、被赋过读不出的值）⇒ **同名定义一律不可知**、进 `api_coverage.skipped`——一个读不出的调用点足以让另一个挂载点跟着不可知，不得让它无声消失。普通函数与方法不再互相串线；包级 `var` 在目录内任何文件都认。
- fix(api): 形参 / 实参按**顶层逗号**切分（括号内的逗号不切）——形参含函数类型（`mw func(int, int) error`）时组参数段位置被顶偏、永远对不上实参、整条被 skipped。
- fix(api): 整包前缀证据面按目录**只算一次**（此前每个 `.go` 文件都重读整包、重算一遍，124 个文件的目录 = 整包分析 ×124）；单文件超过 1 MiB 不并入证据面（生成代码常是 MB 级，实测 4MB 级文件单次分析 15 秒不返回、整次导出 7 分钟被人工终止），这类文件里的注册点**整条不产出**、前缀原因进 `skipped`；本文件没有注册点就不触发整包分析；定义区间判定改二分（此前是定义数 × 调用点的二次方，生成代码拆成多个小文件时仍会拖到分钟级）。实测同一夹具由「20 秒不结束」降到 0.26 秒。

> **升级须知（Go 采纳仓）**：`apis` 事实表里此前以组内相对路径（半截路径）落盘的行，重跑 `refresh_structure --apply` 后会变成完整路径——行键变化，语义列不继承，需按 diff 重填。超过 1 MiB 的文件不参与前缀分析，其中的路由**不会再出现在事实表里**（此前会以半截路径出现），`api_coverage.skipped` 会点名；接口分派形态的包会整批进 `skipped`（此前部分挂载点会以猜测的前缀落盘）。包级组变量、辅助函数造组、函数体外注册这三类仍会产出半截路径，已登记 `DEF-20261215-02`。

## [v0.5.0-beta.10] - 2026-12-15

### plan 拆卡改为显式清单（issue #87，2026-12-15）

- fix(workflow): `atlas workflow plan --requirement` 恒单卡——不再把 `###` 标题、编号列表与验收勾选框当任务标记（此前模板化确认稿被拆 9 卡、标题残留 `**`）；多卡改走 `--tasks <清单文件>`，清单内每条 `- [ ]` 一张卡，条目正文继续支持「依赖：」「档位：」；单卡含「依赖：」仍拒绝并提示 `--tasks`；裸 slug / CHG-id / BUG-id 在 plan / fact-snapshot / preview 统一解析（多命中 exit 2）。
- fix(workflow): 重跑 plan 不再默认删除不再生成的 `<unit>-NN` 子卡——默认只报告，`--prune-orphans` 显式清理，且含 `dispatch.md`/`deferred.md`/`attempts.jsonl`/`work/` 的卡始终保留。

> **升级须知（已用 `plan --requirement` 建过多卡的仓）**：旧子卡不会再被自动删除（默认只列 ID 提醒）；确认不再需要后跑一次 `plan ... --prune-orphans`，或把原需求改写成 `- [ ]` 清单继续用 `--tasks` 维护。单卡模式的卡正文仍是需求落点指针，不复制正文。

### 第二轮采纳方实测反馈（2026-12-15）

- fix(api): 组前缀解析的证据面扩到**同目录整包**（Go package 是目录级）。此前只扫单文件文本，最常见的「`router.go` 装配 + `handler.go` 分文件」布局下，handler 里找不到同文件调用点 ⇒ 组参数一律不可知 ⇒ 整批进 skipped（实测 129 条里 128 条被 skipped，仅 1 条裸 `/health` 通过）。
- fix(models): 契约 `shared/stack-profile.md` 的载荷后缀清单与代码对齐（此前多写 `Params` / `Input` / `Output` / `Body` 四个，文档说排除、代码实际照收，读者按文档预期会误判）。新增一条钉子锁住「契约⇔代码一致」。

## [v0.5.0-beta.9] - 2026-12-15

### 多仓接入残留修复（2026-12-15，采纳方实测反馈）

- fix(pkg): `docs/guide` 纳入 npm 分发白名单——README 场景 E 与 adopt 交尾都指向 `docs/guide/solution.md`，此前安装包里找不到该文件。
- fix(solution): 全局 PRD 骨架豁免跨越 `lock --update`——填完定义源并重锁后不再转 FAIL「缺必填章节」（此前文档写的下一步正好把门打红）。
- fix(api): 组类型参数跨函数传参继承调用点前缀（`RegisterRoutes(api)` 形态）；函数定义本身不再被当成调用点，避免形参名盖掉真实前缀。
- fix(models): TS 侧按持久化证据过滤请求 / 响应载荷（`*Request` / `*Response` / `*Payload` / `*Dto` / `*Command`），被排除的进 `models_coverage.skipped`，其枚举与指向它的 `relation` 一并清理；`*Query` / `*View` / `*State` / `*Config` / `*Params` 等歧义后缀不误伤。

> **升级须知（Go 与 TS 两个采纳仓必读）**：本版起 `apis` 事实表的行键会从「组内相对路径」变为「完整路径」，`data-models` 会掉掉被判定为请求载荷的行。重跑 `refresh_structure --apply` 后 diff 会显示为「删旧行 + 加新行」，且**语义列（用途 / 请求要点 / 响应要点）不会继承**（行键变了，按旧键取不到）——需按 diff 重新填写。若既有 E2E 的 `seed:` 引用了被排除的实体，该用例会翻红：那实体本来不是表，请改用真实模型。

## [v0.5.0-beta.8] - 2026-12-14

### 多仓接入（issue #86 / RFC-20261214-02）

- fix(solution): `atlas solution task create --apply` 从**真实命令行入口**不再崩溃（`ModuleNotFoundError: No module named '_support'`，自 v0.4.0-beta.8 起失效）——按路径加载的 `workflow_plan` 自引导包根，并补一条从命令行入口真跑的子进程级测试；装配副本过期时 `atlas solution` 命令补提示（跑 `atlas update`）。
- fix(solution): 开户骨架的判定拆成「域级」「全局」两个独立判断——填完定义源不再让全局 PRD 的骨架豁免跟着消失（此前首填那一刻 PRD 门转红、报「缺必填章节」）；骨架判据从「逐字节相等」改为「无实质内容」，改 `status` / 去尾空格 / CRLF 差异不再整块失豁免，而正文任何增删改仍转红。
- fix(solution): 没有首锁（成员仓未提交）时也认得出原样骨架，不再按普通 PRD 报占位符红。
- fix(solution): 骨架 §五 的域列改为校验器认得出的形态；旧形态继续识别（兼容期至 2027-06-30），且渲染器与 `extra` 判据同批落刀。
- fix(solution): 定义源被删除时报 `definition_source_missing` 并给恢复命令，不再误报 `prd_date_missing`。
- fix(cli): `ATLAS_PYTHON` 现在也被主 CLI 采用；给了但不可用时点名变量并退出，不再静默回退到别的解释器。
- feat(solution): `adopt` / `init` 成功后打印多仓玩法摘要与三条下一步；`solution check` 把成员就绪拆成「未装线束 / 已装线束·未开户」两档（资产根读成员自己的配置，不写死 `product/`）；四处 FAIL 补起点。
- docs: 新增《多仓接入玩法》一页（职责矩阵 / 成员开户 / 第一条跨仓需求 walkthrough / 需求路由 / 日常锁维护），README 场景 E 与 quick-start 场景 F 均加入口。

### 事实抽取（RFC-20261214-02 批 3；**采纳仓重跑 `refresh_structure --apply` 后请按 diff 核对接口表与数据表**）

- fix(api): Go 路由组前缀按函数作用域合成——`g := r.Group("/api/v1")` 之后 `g.GET("/users")` 产出 `/api/v1/users`；前缀定不出来的一律不产出并逐文件进新增的 `api_coverage.skipped`（此前会把组内相对路径当完整路径发出，不同端点还会撞成同一条）。
- fix(models): Go 数据模型只收有持久化证据的结构体（`gorm:` / `db:` / `bson:` / `xorm:` tag 或 `TableName()`）；`*.pb.go` 整体排除；被排除的逐文件进新增的 `models_coverage.skipped`（此前 proto 生成件与只带 `json` tag 的请求 DTO 都被当成表）。
- fix(structure): 链条模式下 `api_coverage` / `models_coverage` 的缺口会在刷新面再响一次（此前被 `capture_output` 吞掉，等于静默丢弃）。

---

## [v0.5.0-beta.7] - 2026-12-14

- fix(solution): 多仓初始化时识别原样 PRD 骨架，首次填写可保留原锁和版本号，真实定义变更仍须升版评审；修正自定义资产根校验，补齐成员初始化提示（#85）。
- fix(routes): 展开嵌套子路由，逐文件报告无法确定的子树与空产出，防止部分结果被当成完整路由表（#85）。
- fix(cli): macOS / Linux 的默认 Python 不可用或过旧时，CLI 与安装脚本自动尝试版本化命令名（#85）。

- chore(release): npm 发布改用 GitHub Actions Trusted Publishing（OIDC），发版脚本推 tag 后由工作流发布并补建 Release，不再需要长期 npm token；`--local-publish` 保留本机发布通道。

## [v0.5.0-beta.6] - 2026-12-14

- test(workflow): 派工单回归测试改为检查生成器执行说明，覆盖原命令、参数换序与脚本直跑三种单跑审查形态；收口触发表「域实现完成」行只指向步骤 10，与正文“任务 verify 不替代本步”统一，避免被读成 verify 通过即可免域审。
- docs(review): 按域审查模板增补可选提示——本域常用数字指标时，列出哪些既有行为不能为数字变坏（提速不得删内容或默认展开、提覆盖率不得软化断言、提转化不得缩分母）。
- fix(workflow): Python 3.13 及以上版本核验需求落点时，符号链接循环仍报告“路径不可解析”，正常归档引用仍可回查。
- fix(defer): 后置登记不再把“在后续会话复用”当作承诺，仍检查“后续会修复”和“后续会话再做”。

## [v0.5.0-beta.5] - 2026-12-12

- fix(workflow): 派工单不再引导单跑实例⑤审查——`dispatch` 的任务卡完成清单与「执行规范与完成定义」第 4 步统一指向 `atlas workflow verify`（verify 内置暂存区独立审查与测试并轨），消除「先 `atlas review --staged` 再 `verify`」导致的同一暂存内容被完整审两轮；`apply/reference.md` 同步描述，`tests/test_atlas_workflow.py` 增「派工单不得出现单跑 review」断言。同批清掉同类残留 4 处：`finish` 缺报告时的阻断提示改指 `verify`，`shared/closeout.md` / `shared/layout.md` / `rings/structure/reference.md` 的「review --staged 之前」时序统一改为「核验（verify 内含独立审查）之前」。隔离实测（普通任务夹具，控制流证据，不代表审查质量）：旧指示 review 调用 2 次 / round 2，单入口 1 次 / round 1，verify 与 finish 均 rc=0。
- feat(atlas-ablate): v3.2 口径修正——成本份额工具化与消融自减负（`RFC-20261212-01` / D224，双子 agent 评审 + 交叉复核收敛）——`scripts/ablate_all.py` 新增 `share`（基线行自身耗时 ÷ 中位行耗时Σ）、`cost.threshold`（max(5%, 实测极差 ÷ 中位行耗时Σ)）、`cost_candidates`（未剔除保险型）与 `drift_check`（负 Δ 之和 ÷ 行耗时Σ），成本候选不再靠人工从整轮差里读；层 3 新增行使登记（候选行在 A 臂未行使 ⇒ 未考到、不进分母；行使未触发 = 零信号；取证看会话窗门事件与后置全门册两处）、B 臂单样本判负先复跑（每代上限 2 跑）、≥2 机制捆绑前须做完双摘三重证据；种子探针 4 跑降 1 跑（门册命中与盲评命中分两格记，降级只看盲评格）；每代基数 10 跑降 7 跑，复跑与补题走例外通道；runbook 账本表形补「行使」「返工轮次」两列，并追加 G1 成本占比更正（≈25% → ≈17%）。M323–M324 两枚变异钉（门册 §2.5 登记）；`tests/test_ablate_all.py` 11 条、`tests/test_skill_atlas_ablate.py` +52 条措辞钉（含 runbook §3/§4/§9）。

## [v0.5.0-beta.4] - 2026-12-10

- feat(e2e): 版面骨架声明 → 视觉面结构断言通道（`RFC-20261209-02` / D223，双评修后通过）——页面写几行骨架声明（`区块: 名 = testid` + 关系行 `上方/下方/左边/右边/内` + `版式:` 继承），`scripts/gen_layout_spec.py` 确定性编译为 `layout.spec.ts` 随真跑量真实 `boundingBox` 验关系成立，摆错当场红且精确指名。词表四行型封闭（陌生即中止）；版式继承（槽位全绑校验 + 自有区块合法 + 差异关系限版式未声明对）；锚点只用既有 testid 零账本增量；三类红口径（①判据缺陷 ②锚点缺席/溢出 ③几何关系不成立）；`atlas_check` 增「版面骨架对账」WARN（生成物干跑对账，零新增阻断门）；契约 `rings/e2e/reference.md` §13（含 §13.4 `inside` 不适用可滚动容器）。M303–M306 + M313–M318 十枚变异钉；真跑 Playwright 修复五缺陷（视口硬编码 / 漏读 viewport / 丢 base query / HTML 注释写进 .ts / 无 SPA 就绪等待）；用例名带 `E2E-<PAGE>-900` 合规 ID（控制台归组）。试点实证：v2 真实仓两页全绿、playground 真红捕获。对外呈现：README 七节 + `docs/innovations/visual-skeleton.md` + 官网（v0.5.0-beta 口径）。
- feat(duty): 外部项目版本追踪 WATCHLIST（`ANALYSIS-20261210-02`，评审修后通过）——`duty-review/WATCHLIST.md` 8 个已评估外部项目（flux / nop-entropy / superpowers / evals / harness² / BMad / OpenSpec / spec-kit），触发器分类型（有 release 盯 release / 无 release 盯 commit Atom），每周六随 Trending 周扫对比版本（周扫 prompt 第 0.5 步），产出按既有「外部情报·」格式进 QUEUE 观察室（每轮 ≤5 条），吸收与否人拍板；`duty-review/TRENDING-WEEKLY-PROMPT.md` 同步。
- docs(site): 视觉面版面结构断言对外呈现（README 七节 + innovations 篇 + 官网首页 + vitepress 导航）。
- chore(duty): RFC-20261210-01/02 落刀核销补 sha + 观察室两行（钉唯一性缺口 / 盲评仪器）+ WATCHLIST nop 行回写（本体已读、ANALYSIS-20261129-03 判机制无新增，盯新形态）。

- feat(atlas-ablate): 层 3 盲评出包仪器与判词机械核对 + skill 描述非空钉（`RFC-20261210-02`，harness² 窄吸收；1+2 绑拍、3 单拍；双评三轮通过，拍板原话「做吧」）——新增源仓自用 `scripts/blind_arms.py`（`order` 开跑前核两臂基线并给顺序；`pack` 由 git 枚举相对各臂基线的改动与未跟踪文件，装配体永不入包且逐路径留痕，两臂基线在 `.atlas/` 之外不同即拒，一次性随机串只进 0600 映射文件且不得在包内或同父目录，修改时间归零，臂名/来源目录名做路径与内容绊线且无放行开关，噪声带说明落包根 `NOISE.md`；`check` 按 rubric v1 固定格式先规整再机械核对，四态 `ok`/`malformed`/`inconsistent`/`unjudgeable`，多判者统一方向后相反记 `不可判（判者矛盾）`）；新增 `research/2026-11-21-ablation-rubric-v1.md`（v0 原样保留）与 runbook §2/§2a/§4 四处、`skills/atlas-ablate` 判分节一行；新增 `tests/test_skill_frontmatter.py` 逐个校验 `skills/atlas-*/SKILL.md` 的 `name` = 目录名且 `description` 非空（支持折叠写法）。M319–M322 四枚变异钉；`pkg_digest.NON_ASSEMBLED_SCRIPTS` 同批收编。
- fix(contract): 契约与指南死指针清扫——把 47 处「让人去做一件做不了的事」的文本改为现行落点：收口清单、全局规则、门册、独立审查、单一真相源、E2E 契约、apply 契约与模板里指向已退役台账/知识库、不存在的脚本、旧布局路径的指令，以及采纳指南里过时的 Trellis 依赖说法与旧校验器、地图与概念文档里的旧命令；skill 正文「台账随批挪卷」对齐单源正文并补措辞钉（`RFC-20261210-01`，三轮双评修后通过，Tier A 回归绿灯）。
- fix(contract): 回灌登记面退役——`ATLAS-UPSTREAM.md` 登记表（早期采纳仓副本先行时代的回灌清单，源包独立成仓后停更）不再作为契约登记面：收口步骤 5 改为「登记 = 提交（触装配面的 feat/fix 批按既有规则写 CHANGELOG 行）」，副本侧改动上移以向源仓提 issue / PR 为在途登记；同批改写复盘条款、传播义务、回灌工具与安装器提示里对它的 12 处活引用，删已退役的「vault 同步」项（`RFC-20261209-04`，两轮双评修后通过）。
- fix(duty): 账本 append 通道补尾换行分隔——既有账本末尾无换行时，追加行粘在原末行行尾（行数不增、原末行内容被污染）；现分隔符与行数据并入同一次 write（`O_APPEND` 单次写原子性不变，并发时至多多出一个空行），补回归用例（无尾换行 / 有尾换行 / 空文件三形态）。
- feat(duty): 进化批四件落刀（`RFC-20261209-01`，拍板「ABCD 全要」，双评 11 意见全采纳）——**A 账本写通道**：`scripts/atlas_ledger.py` CLI + `_support/ledger.py` 原语（`O_APPEND` 单次 write，双进程并发 200 行证伪用例；M301）；`deferred.save_ledger` 写侧收编单源；duty-review/README §1 通道条文 + closeout §0 开工引用。**B 病案派工前注入（源仓自举侧）**：评审派工（onegate §4）/ 落刀开工（closeout §0）/ 巡检（README §1）按环检索 bugs.md「同根归纳」行（每环 ≤1 行 ≤6 行，不命中不附）。**C 拍板留痕区**：QUEUE 三区→四区（已拍待落刀；状态闭集 待落/已落/已撤；核销=追加行末行生效），本批自登记自核销。**D 尝试次数分档（计数族）**：plan「档位：」保留行（闭集三值，fail-closed）→ task.json `verify_attempts_tier` → 门取值链 `unit_attempts_limit`（卡档位→config `verify_attempts_tiers` 映射→全局缺省；三档数值 QUEUE 案 15 待拍、模板不预置 ⇒ 行为零变化，M302）；实测回填 n=7 分布与形态弱相关（案 15 如实呈现）。零新机器门（检测面/定点改写挂观察室）；BACKLOG:57 不适用声明。
- feat(workflow): plan 多小项拆解默认独立卡，先后关系改显式「依赖：」声明——多小项卡默认互相独立、可并行派发；依赖只由小项正文行首保留行声明（组内序号 `01` 或完整任务号 `<unit>-NN`，多值保序去重）；无法解析 / 自依赖 / 不在组内 / 成环 / 单卡含声明 / 空值声明六形态 fail-closed（exit 2，不落任何卡）；重跑 plan 改写非 todo 卡依赖或标题时 stderr WARN。测试 +12 用例（workflow 全量 235 绿），双轮独立评审终判通过，`DESIGN.md` D221。
- feat(atlas): frontend-design skill 全退役——skill 本体（304KB / 53 份 references）+ `validate_design_exemptions` 豁免对账门 + `product/design.md` 视觉档案契约整体拆除（零现役消费者：试跑仓从未产出档案、门恒 SKIP）。接线面同批清理：install.py 装配自检行、`atlas_check` 注册元组与三态前置、`shared/gates.md` 门行、`shared/layout.md` 资产条目、`rings/prd` 走查对照分句、消融守卫词表与语料成对、docs 十处（README/guide/ecosystem/map 两文件/concepts/iron-gates/design 两文件/RUNBOOK）、installer golden 8 场景重录。评审 `proposals/REVIEW-20261209-01`（修后通过，1 Critical + 7 Major 全采纳）。

## [v0.5.0-beta.3] - 2026-12-08

- feat(atlas-ablate): 层 2 语料补齐增量谱系与源仓专用门——`validate_increment_lineage` 物化为真实坏谱系（父需求 + 变更节点漏 `record.json`）；`仓库面治理` / `后置登记` 改为真实夹具并标 `host=source`，语料入口按宿主模式分流（源仓复用 `scripts/atlas_check.py`）；采纳仓宿主 25/25 命中、源仓宿主 2/2 `guard_needed`。
- fix(atlas-ablate): 消融语料锚点改为行级替换，消除宿主装配摘要漂移（`replace_line` mutation + 自检钉子）。
- refactor(atlas): G1 两门退役（`validate_e2e_mocks` + 内联 `生成物最新`）与 atlas-ablate v3.1 测量修订（摘除臂 / 正交前提 / 三重证据 / 五值判定，人工例外见 campaign-runbook）。
- fix(test): 后置登记门用例隔离 `ATLAS_DEFER_DIFF_BASE`（CI 批次基点会让临时仓扫描退化为 SKIP，测不到 FAIL 判据）。

## [v0.5.0-beta.2] - 2026-12-08

- docs(atlas-ablate): 源码面减法增补「删前不变量枚举」执行批前置步（`RFC-20261208-02`，双评修后通过）——执行批落刀前对每个被删对象过三问（隐式加载通道 / 公共面重导出 / 连带死重）：①② 命中先补测试或钉、随批提交再删；③ 命中同批对该模块双键扫描，零引用并入本批候选清单、回流记「连带 0」；三问皆无报告行显式写「无隐式不变量承载」；减法报告「源码面」节增「不变量承载」列；契约钉 29→34，`DESIGN.md` D220。
- test(solution): 清单夹具迁移补齐与分类断言同步——`test_solution_e2e.py` / `test_e2e_console.py` 手写清单夹具迁移至 v2（补 `acceptance_cutover`），`test_gate_payload_policy.py` 期望分类对齐现行门册；全量 2977 passed / 0 failed。
- refactor(retire): cgc/graph 历史包袱减负批（D202 退役的文件面收口，2026-12-08）——`adapters/_graph.py` 收敛为纯 FRAS 辅助层（删除 cgc 探测/索引/查询 shim、`graph:` 段解析与 `INDEX_MARKER` 等退役符号，342→91 行）；routes 适配器移除 `--backend` 旗标与双通道降级分支，统一 regex 枚举（输出 `backend: regex` 恒定）；`validate_stack_profile` 的 `graph:` 段改显式拒收 FAIL（含 `graph: null`，文案带删除修法），移除 prototype N/A 行与 backend_test v1 平铺字段校验（白名单收窄为 `mode` / `targets`，`adapters/ac` 的 `wire_project` 接线钩子保留、v1 平铺键降级为默认 extractor）；`atlas solution check` 移除 `--allow-dangling-acs` 宽限旗标、版本门与 CLI 侧 semver 装载（0.4.0 退役点已过，内核比较器不受影响）；`atlas_check` 移除存量装配出厂测试预算门（`RFC-20261114-01` 摘 tests 后无合法通过态；消融语料条目与门册行同步退役，`run()` 超时部分输出钉保留）；`install.py` 移除极早期 `<平台>/atlas` 旧单入口清理；测试四面重写（`test_graph_backend` / `test_stack_profile_graph` / `test_impact_report`、`test_routes_graph_backend` 删除）+ 契约/地图/README/rings 同步。

## [v0.5.0-beta.1] - 2026-12-07

- feat(assembly): 业务仓 `.atlas/scripts/` 装配减负（`RFC-20261207-05`）——`pkg_digest.NON_ASSEMBLED_SCRIPTS` 单源过滤 13 项源仓/宿主专属脚本，`install.py` / 摘要 / `backflow` 三端同口跳过；`copy_drift` 读盘放行未改动旧残留并阻断本地篡改与 post-RFC 放回；`atlas eval` 直连 `PKG_ROOT` 消除旧副本遮蔽；M300 四项变异钉 + 旧装配升级矩阵，§4.5 留出验证判闭族。
- feat(governance): 通用后置项账本、ABI v2 接线与测试运行器批次（`RFC-20261207-04` / `RFC-20261207-03`）——`.atlas/deferred.json` 账本、`atlas defer` CLI、`validate_deferred` 到期门与 closeout 步骤 13；ABI v2 schema / 执行生产者 / 校验器接线并退役 `validate_ac_alignment`；并行测试运行器与装配裁剪。
- feat(ux,workflow): Day-0 引导收敛与 Workflow 统一导航（`RFC-20261207-01/02`）。
- fix(recall): wall 时间护栏单样本不判定，提速目标按 6 核实测校准（`RFC-20261207-03`）。
- fix(governance): 消融目录计数钉与环引用误判修复，回填 `RFC-20261207-03` 验收。
- fix(structure): 结构产物原子写与行切分单源收敛——`refresh_structure` 原子写失败保留旧文件；`validate_e2e_index.tables` 复用 `ac_coverage.split_md_row`；`atlas_check` 前置表提出循环。
- chore(governance): 后置账本接入 CI 扫描与决策记录；`DEF-20261207-01/02` 转 open（owner @sunwenzhe，2027-03-31 到期）。
- docs(duty-review): 归档满期观察项 `RFC-20261107-01`。

## [v0.4.0-beta.28] - 2026-12-06

- feat(structure): `.atlas/spec/conventions/` 受控纯前馈自主沉淀（`shared/layout.md` §4.1 单源落地）——`validators/validate_structure.py` 新增 `conventions/*.md`（跳过 `testid.md`）纯形态校验（多行块列表 `paths:` 禁 `**`/`*` 逃逸、剥头正文 >80 行 WARN、占位符/密钥/反引号引用路径可定位 FAIL）及 4 条单测 + 变异钉 **M295**；`_support/workflow_dispatch.py` 派工单 `## 5` 与 `shared/closeout.md` 补日常开发沉淀指引与 `atlas review` 前暂存时序约束；修复结构契约引用 `skills/` 导致的跨项目悬空路径。
- docs(duty-review): 收录 `ANALYSIS-20261206-01`（Claude Code `harness-audit` 深度分析，已双评并拍板 A 维持观察）与 12-06 巡检队列状态更新。

## [v0.4.0-beta.27] - 2026-12-05

- feat(install): 升级前副本漂移前置清单（`RFC-20261205-03`）——`atlas update` 在整包覆盖前用 `.atlas/MANIFEST.json` 基线比对副本现状，手改/删/增逐文件指名并 exit 2（`--force` 越过；旧装配/半态 WARN 放行）；装配自检改为遍历全部平台目录；新增 `copy_drift` 单源与 8 条回归用例。
- feat(check): 「装配版本」门增加副本侧漂移复算（`QUEUE.md` 归档区「副本侧篡改复算缺口」行另一半）——源包健康但 `.atlas` 副本手改时 WARN 逐文件指名；源包已漂移时在既有 WARN 尾追加；`--fast` 不做副本全量复算，不改退出码。
- fix(digest): `.atlas/package.json` 纳入摘要白名单（reader_version 来源可见）；旧基线缺键不误报。

## [v0.4.0-beta.26] - 2026-12-05

- fix(validators): 任务状态词表单源化为 `todo`，`planning` 降可见遗留态（`RFC-20261205-02` / `REVIEW-20261205-01`）——走查门主扫集改 `{todo, in_progress}`，「已跑 apply、尚未派发」的 `todo` 任务不再被 SKIP；`planning` 仍扫 + WARN 迁移、`completed` 不扫；DESIGN（D218）/ apply / 实现地图 / 门册 / apply skill 同步，历史裁决行不改写；新增状态矩阵与 skill 契约钉（M293/M294），D156 三态 = 单案修复 + QUEUE 观察。
- docs(duty-review): 12-05 Trending 周扫批收口——agent-beacon / OpenWorker / gortex 三份 ANALYSIS 判不立项（三路对抗评审修后通过），QUEUE 三行、三并注、一更正，双评审实核锚点条款落周扫提示词 §4。

## [v0.4.0-beta.25] - 2026-12-05

- feat(gate): 仓库面治理落地（顶层白名单 + 重复正文 shadow 扫描，`RFC-20261204-07`），随后由 shadow 升为 FAIL；单源登记与检查器说明同步，仓库面治理用例计数同步至 17。
- feat(skill): 立项判定协议与文本面取证（`RFC-20261204-01/04`）；onegate 吸收术语前置 / 实验优先 / 目标两档并配套契约测试，行为面 eval 5 条均 3/3。
- fix: 修复 T7 dogfood 暴露的 4 个源包缺陷；兼容 git 2.56 的 merge 历史识别与残留引用重写；merge 冲突夹具补提交者身份并断言冲突状态、撤回生产兜底；`local_only` 登记项允许在干净检出缺席（handoff）。
- test: 动词词表生成器与校验器对账钉；编排器常驻演练与 P2 升级兼容触发登记；消融目录计数随新增内联门更新。
- docs: 新增 `Project Harness` 概念定义页与 `Atlas HarnessCard`，补 AI 检索入口与英文概念页互链；导航栏版本号改为读取 `package.json`；术语表单源登记；RFC-05 复评拍板 Phase 1 维持暂不立项。
- docs(research): 落盘三份外部情报深度分析（`ANALYSIS-20261205-01/02/03`：Agent 自维护事实时效、ShellBench 交付证据、Lattice 企业级 Harness）与决策记录（2026-12-05，三案均判不立项）及对应 duty-review 观察行。

## [v0.4.0-beta.24] - 2026-12-04

- feat(workflow): 需求变更/缺陷节点下沉 `<base>/changes|bugs/<ID>/`（`RFC-20261202-01` 批 1–4）：解析器两层化、谱系条目并集、`validate_increment_lineage` FAIL 闭合、存量 WARN 清单与 `reviews/legacy-increment-landing.md` 豁免签认、`atlas change|bug inventory --legacy`。
- test: 补齐增量下沉回归与评审假绿用例；`docs(contract)`/`docs(proposals)` 同步下沉契约并落档父案 RFC 与独立评审记录，`docs(map)` 同步校验器计数与地图锚。
- docs(research): 落盘「不采用减少 AI Review 路线」负向决策记录（2026-12-03）。
- docs(archive)/docs(ops): 口播稿人名统一为中文译名；duty-review 巡检状态行更新。

## [v0.4.0-beta.23] - 2026-12-02

- fix(kernel): BOM/CRLF 解析、hash 守卫值与 Windows 反斜杠路径统一（`_support/case_block.py` / `stack_profile.py` / `gen_e2e_scripts.py` / `validate_e2e_index.py`）。
- feat(workflow): 工作树漂移前置门 + 审查陈旧锚 + `impact_reconcile` 内容哈希（`worktree_dirty` / `review_worktree_stale`，A1+B+C，#81/#82）。
- test(ablation): 收录层 2 守卫语料与固定回归；出厂测试文件计数 112→113。
- feat(ablate): 报告摊开观察名单老化与「人工拍板候选」，四护栏判据不变。
- perf(task-card): 逐卡两条 `git ls-files` 改为一次集合查询（5 卡实测 140.44ms→15.46ms）。
- fix(fixtures): 评测夹具从 `specs/` 迁到 `tests/fixtures/`；promotion 证据路径同步，`specs/` 清空。
- fix(workflow): 半截/缺 `status` 的 `review.json` 判 `review_artifact_incomplete`（需重跑审查），不再伪装成正常审查结论。
- fix(test): 消除 promotion 端到端用例的日期时间炸弹（`observed=date.today()`）。
- docs: 统一「需求条目 / 结构事实抽取」等措辞；补 `CONTRIBUTING.md`；收录 duty-review、research 层 3、proposals ANALYSIS/REVIEW/RFC 与 share-ppt 归档更新。
- chore(archive): `archive/` 新归档目录本地保留、不入库（显式规则，已跟踪历史归档不受影响）。

## [v0.4.0-beta.22] - 2026-12-01

- chore: 删除误提交的评测产物（`specs/rfc-20261127-03` 运行产物）并忽略 playground 运行目录。
- docs: 移除全仓错误的「逆向」表述，统一为「结构抽取 / 静态分析」等准确措辞。
- docs(i18n): 新增英文版 README（`README.en.md`），中文 README 未动。
- docs(i18n): 新增 `docs/en` 英文一页概念总览，不改 VitePress 配置与既有中文页。
- chore(pkg): npm 包描述改为英文，其余字段不动。
- fix(tests): 恢复被误删的评测夹具（7 个被测试引用的输入/留证文件），解除全量测试 collect error；运行产物仍不入库。
- fix(tests): canonical 扫描面改用 git 跟踪集合，未跟踪目录不再影响门禁结论；补双向钉（跟踪文档幽灵引用仍红、同内容放未跟踪目录不红）。

## [v0.4.0-beta.21] - 2026-12-01

- docs(contracts): 修正 `RFC-20261127-03` §1.3 三处旧口径——`docs/innovations/code-graph.md` 与 `apply/reference.md` 的「aoci 独立不入对账」改为按实装（aoci 同批写入 `layers[].files`、随 predicted 进对账集；finish 自动调度唯一 `impact_reconcile`，人侧只消费同摘要报告）；`docs/guide/token-engineering.md` 仓储检索层由「AST 依赖图谱」改为两级 FRAS 语义透镜（D202 已退役外部 AST 图谱）；docs/map 行数/行号锚同步。
- docs(review): 设计文档全档评审补「独立复述」软产物（`RFC-20261130-01` 已拍板 A·落刀）——审查者先只读目标文档写独立复述再读背景材料；复述并入既有 findings，不新增机器门；台账 `REVIEW-20261130-01`。
- feat(recall)+feat(eval)+feat(check): `RFC-20261127-03` **P2 分类 + E1/E2**——① P2/F2：`impact_reconcile` v2 报告补 `miss_known/miss_cold/miss_stale/miss_invalid`（actual 中未预测文件按预测时 FRAS 快照状态拆分）、`cross_domain_leak`（声明域外实际文件）与 `waiver` 占位，`recall_report` 可直接消费（hard_miss/cold/domain_leak 有值）；② E1：`atlas eval run/host --strict` 两臂对称重试 + 逐 attempt 证据（status/output_sha256/state_sha256）+ gate_command 证据（rc/output_sha256/fail_lines/ok_lines），`atlas eval gate --strict` 判退出码/FAIL 行/flaky/证据完整性（缺证据 ⇒ INCONCLUSIVE exit 2，不得默认 PASS；legacy 行为不变）；anti-noop 摘要补 `agents/`/`bin/`/`install.sh`/`package.json` 前端安装面（pkg_digest 不覆盖面）；`host`/`campaign` 强制源包路由沿用既有实现与钉；③ E2：`check-events.jsonl` 可选关联字段 `run_id/unit/case_id/prediction_digest/rc` + 行级 `skip_reason`（观测面，不参与 PASS/FAIL，写失败不改变门禁结论）。门册/README 同步 + 新增 strict/E2/F2 测试与 M-EVAL-1/M-EVAL-2 变异钉。验证：全量 pytest、`atlas_check --fast`、`atlas eval host` Tier A（legacy + strict）全绿。
- feat(recall)+feat(workflow): `RFC-20261127-03` **P1 确定性接线**——`atlas workflow dispatch` 实现前冻结不可变预测快照（`prediction-snapshot.json`：prediction_id/head/FRAS 字节快照/clean_proof；脏树/非 git/FRAS 脏记 `not_ready`，零新 FAIL 不阻断派工）并落 `dispatch-manifest.json`（域三源交叉/冷门/漂移/二跳暴露集/注入字符）与 dispatch.md 召回校准段，task.json 写 `prediction_id/base_commit/tree`；`atlas workflow finish` 入口自动调度唯一 `impact_reconcile`，产出 v2 报告（绑定预测时点、actual 覆盖 committed+staged+untracked 并逐条落排除面、逐文件 known/cold/stale/invalid 取预测时 FRAS 快照），无实现前快照显式 SKIP `prediction_missing`/`prediction_blocked_dirty`、禁止后置补造；手动 CLI 保持 v1 只读兼容。`adapters/_graph.py` 补 `read_cognition_fras_line` 语法单源（recall helper 原引用不存在函数，此前从未走真实链路）。门册/收口契约同步 + `tests/test_recall_wiring.py` 6 条接线测试 + M-REC-5/M-REC-7 变异钉。验证：全量 2714 passed；`atlas_check --fast` OK；`atlas eval host` Tier A 4/4 pass2pass（gate_green 12→12）。

## [v0.4.0-beta.20] - 2026-11-30

- fix(windows): 安装与消融测试改用 Git Bash 绝对路径探针，跳过无发行版的 WSL `bash.exe`；Windows smoke/native CI 全绿。

## [v0.4.0-beta.19] - 2026-11-30

- fix(ci): Windows smoke 显式前置 Git Bash 目录，避免 Python 子进程误调用 System32 的 WSL `bash.exe`。

## [v0.4.0-beta.18] - 2026-11-30

- fix(portability): Windows `core.autocrlf` 下 semantic projection 改用 Git clean filter 后的 blob ID 对账，source hash 统一绑定 canonical blob，修复 beta.17 Windows smoke 的 26 个 `UNVERIFIED` 失败；新增 CRLF 工作树回归测试。

## [v0.4.0-beta.17] - 2026-11-29

- feat(recall)+feat(eval): 单仓召回快照、三臂 sandbox campaign、召回报告与统一升档就绪台账（`RFC-20261127-03` P1–P3 工具面）——新增 `_support/recall.py` 冻结预测时点快照与派工信号；`scripts/recall_campaign.py` 执行 off/base/candidate 三臂隔离评测并校验预算、fresh session、产物哈希、逐臂对账与预注册护栏；`scripts/recall_report.py` 输出时间切分/整域留出召回报告；`scripts/promotion_readiness.py` 以 closed schema 只读评估升档台账，默认 `hold`、不自动升档；`atlas eval campaign` 与 Node CLI 接线完成，`duty_signals.sh` 增加只读台账段；36 任务 oracle 正反对照与 109 条聚焦测试通过；clean 36-task campaign 证据（`a239be6`）显示 off/base/candidate 34/32/31、三臂各 2 个 escaped defect，P3 维持 `not_ready`。咬合点：采纳仓 `install.sh --update` 刷新装配副本后生效。
- feat(apply): adopt 开户交尾补「手写区填实」件（`RFC-20261129-02` 双轮对抗评审收敛，维护者拍「按你推荐的来」落刀 `1a7d490`）——AGE onboarding mission 内核交尾化吸收：agent 读仓产 AGENTS.md 手写区填实草稿（每条线索带 file:line 出处、读不出写「未探明」且「未探明」>50% 判读仓失败），人当场确认后写入 AGENTS.md 指针段外（段外唯一写入、确认闸强制）；断点续跑枚举扩第四件（指针段外无手写内容⇒做件 / 有⇒默认跳过 / 显式要求⇒diff 追加不替换），adopt 触发列补 retrofit 分支（存量欠填仓重跑 adopt 只补缺件）；不进执行层 onboarding 开户判据、机器面零新增。来源 = `proposals/ANALYSIS-20261129-03` + `proposals/RFC-20261129-02`（QUEUE AGE 行）；升级同步出声提示（v3 三行欠账类）挂 QUEUE 观察行另案候选；docs/map 锚同步（341 行 + 四处行号 +1）；golden 装配面重录归并行在飞 golden 批（harness 明文非 CI 门）。
- feat(cli)+fix(check): 装配副本新鲜度出声（`RFC-20261129-01` 双评审修后通过，维护者拍板落刀）——① P1 `bin/atlas.js` check 分发层版本握手：`.atlas/package.json` version ≠ CLI 包 version ⇒ 门行之前 stdout 出 banner「源包已前进于装配态…跑 atlas update」（副本门册随装配定格、只有 CLI 前端保证随 npm 升级为新——升级后未重装配窗口的静默恒绿由此闭合；同时注入 `ATLAS_PKG_ROOT` 仿 migrate 先例，为二期同版复算预留）+ 新钉 `test_atlas_cli_banner_lagging_assembly`（落后/一致双态，跑真 CLI）；② P2 `scripts/atlas_check.py` 装配版本门两分支 SKIP→WARN（源包不可达 / 摘要计算失败 = 对账面失效出声），**翻案登记**：`tests/test_atlas_check.py::test_check_version_skips_legacy_or_lost_source` 旧裁决「SKIP 不误报」退役随钉重写（WARN 断言 + 文案三件套：成因枚举 / 单一修复动词 `atlas update` / npx 复发预告）；③ 顺手修 `install.py` 编辑残留重复块（清理工具导入失败路径 `if _foreign:` NameError 崩溃风险）与六处「瘦桩」失真注释（实际形态 = 整目录副本 + 自包含正本）；④ `shared/gates.md` 装配版本行判据格同步。来源 = `proposals/ANALYSIS-20261129-01`（agent-browser「skill 与 CLI 同版分发」机制吸收，`duty-review/QUEUE.md` agent-browser 行）；二期（同版复算 + 副本侧篡改复算）挂观察行不落本刀。
- docs(contracts): RFC-20261128-01（需求作为完整变更包，域产品事实=当前应然视图）第一批契约与模板——`shared/single-source.md` / `shared/layout.md` / `rings/prd/reference.md` 三面：需求与域产品事实=多对多「影响」关系、落点保持扁平不按域物理嵌套；需求元数据（`primary_domain`/`affected_domains`/`affects_global_fact`/`fact_snapshot`）+ 按域变更 delta（操作闭集 `add/modify/retire` × 目标类型闭集 `FN/RULE/AC/COPY`）+ 每条 AC 唯一 `owner_requirement` + 父子切片（`parent_requirement`/`children`/`slice_order`/`slice_disposition`）+ 收口时序（`已拆` 且实现验证后按事实面应用 delta、全部受影响事实面成功才置 `已收口`，多域部分失败保持 `已拆`；本批只立契约面不设新机器门，机器面归第二/三批）；规范权威改判（维护者拍板）：原文=证据与逐字转录真源，确认稿=已确认范围内目标行为规范，确认稿与原文冲突登记重确认不静默二选一（旧「冲突时原文优先」退役）；存量落点需求字段可缺省、直填模式不受影响。
- feat(workflow)+feat(validators): RFC-20261128-01（需求变更包）**第二批机器面 B2**落刀（提案双评+聚焦复评通过，只读软校验零写回）——`_support/workflow_plan.py` `read_requirement_fields` 键集扩 11 键（变更包六字段；`fact_snapshot` 仅键存在语义，重复行取首现；修空值行跨行捕获毒值 bug）+ `requirement_change_package_findings` 状态门控 WARN（plan {已确认,已拆}、verify {已拆} 本卡落点作用域；候选/已收口/状态缺失非法/归档回落 ⇒ 零 WARN；缺陷豁免仅键缺两条、值面照常）+ `requirement_pointer_text` 对齐规范权威改判（钉串逐字取 single-source §4）+ `write_requirements_index` 按域派生索引（标记对三态幂等 + symlink 设防 + 原子写，plan 落点模式刷新、滞后已声明）；`scripts/atlas_workflow.py` plan/verify WARN 接线 + `--json` 透传 `requirement` 摘要（直填键恒缺）+ finish 待写回计划纯输出；`_support/workflow_finish.py` `requirement_closeout` 扩 `change_package`/`writeback_plan` 键级纯报告（判定输入零变化，负断言钉住）；`validators/validate_prd.py` 新独立行「需求变更包追溯」（source_requirement_ids 引用 + 域 slug 合法性，全 WARN 零 FAIL 不并入参数 4 聚合）；契约增量 = `rings/prd/reference.md` §12.6/§12.8 两行机器行格式 + `shared/gates.md` 需求落点 WARN 族行扩表与退役终点注记（M265–M270 六钉，test_atlas_workflow.py 163→185）。咬合点：采纳仓 `install.sh --update` 刷新装配副本后生效。
- feat(workflow)+feat(governance): RFC-20261128-01 **第三批 B3**落刀（提案双评均 FAIL→7 条 P1 结构空洞修补→双复评 PASS，终稿 `d48d6545…4aea6`，台账 G1–G29+NB1/NF1–NF6 全处置）——新模块 `_support/prd_tables.py`（域级表锚单源：validate_prd 内联锚=待迁移债+同口径钉）+ `_support/fact_writeback.py`（delta 解析 fail-closed〔批内重复目标/COPY 复合锚 `<FN-ID>#<场景>`/整行转义〕/快照登记〔HEAD blob⇔工作树哈希前置〕/漂移逐行 before 匹配+自动 rebase/按域行编辑+四联动/attempt 台账落点根 jsonl/差分校验〔基线树物化〕/冲突摘要/预览）；收口门挂 cmd_finish（宽车道：元数据齐全走机器写回+状态行机器推进，不齐走现有人工提示；NB1 allowed_extra 并入 written_files）；`atlas workflow fact-snapshot`/`preview` 两子命令（fact-snapshot 进 mutating/WriteLock）；治理链 D8：`_support/guarded_continuation.py` authorized_write_set 新分支 + `scripts/atlas_continue.py` write-fact-writeback 阶段 + `extensions/pi.ts` codemode 注册；verify 人工假收口 WARN；契约增量 rings §12.6/§12.8/§12.1 + gates 收口门行 + B2 退役注记改判（宽车道 ⇒ WARN 不退役）；`__global__` 写回降范围留人工。咬合点：采纳仓 `install.sh --update` 刷新装配副本后生效。
- fix(portability)+docs: Windows 运行时路径可执行修复与 docs/map portability 计数锚同步（a4792fa/1ae132b）；并行窗口新批出厂测试计数 106→110/共享内核 47 快照回锚 + golden 重录 8/8（e81a656）；AGE 吸引子引导工程概念注进 README §二 执行循环块、标语/定义/npm 描述不动（f6a7941，QUEUE AGE 行拍板①）；proposals/README 补登 RFC-20261128-01 父提案与 B2/B3 批指针（5f1d4a0）；两篇公众号文章评估判不立项 ANALYSIS-20261129-02 落盘 + QUEUE 错题本观察行（d45bd0d）。

## [v0.4.0-beta.16] - 2026-11-27

- fix(workflow): 需求落点判据改按台账事实 + 报告路径扁平等价（issues #79，`D217`）——`validate_bug_ledger` 不再因 `requirements/<slug>/bugs/` 非空判 FAIL，`bugs/`、`changes/` 作来源材料放行；落点内任意嵌套（含 `work/bugs/`、大小写、symlink）第二份 `record.json` 新增 `canonical_ledger` FAIL（同名但不像台账的证据 JSON 不误伤）；报告路径允许 `work/` 与落点根扁平二选一（同类型并存判歧义，默认写路径仍 `work/`），`record.schema.json` 四路径与 dedupe 条件同步；`requirements/archive` 降为可选镜像，任务归档仍以 `.atlas/tasks/archive/` 为准。

## [v0.4.0-beta.15] - 2026-11-27

- feat(workflow)+fix(workflow): Guarded Continuation **P1 只读链**落刀（GDR PoC：经 Pi 原生嵌套工具的只读续跑链，`tmp/guarded-continuation-p1` worktree 验证后回 main；playground 真模型 RPC 烟测 + bun 假宿主全环绿）；同线双评审修后收敛（`af0776e`）：Critical 三钉全修——F1 失败链误签 `SUCCEEDED` 伪成功、F2 `RECORDED` 治理关闭面、F3-B `turn_end` 碰撞门，另收 F4 早退 `ISOLATED` / F5 证据双向 / F7 approve 守卫；配套 `tests/test_guarded_continuation.py`（v16 `M1`–`M3` 钉，pytest 9 用例）与计数锚回写（全量 2501 绿）；四臂实验 3×4：D-A 省 1 请求、token 减 63%+，对 C 打平=治理面价值（D2 拍板）。P2 业务写链见下条。
- fix(map): 交互图几何修复与讲述文案大白话样张批——① 全景第 9 步 `flow→gates`/`flow→review` 出线锚悬空（11-23 执行层入图时 `sy:232/245` 被迫压到卡外，左端悬空不可考）：新增 `bhv` 底缘出线路由，两边改从卡底竖降进走廊再右行，右半段竖道/入点不变；② workflow 子图 5 处断言违例清零（`w-bug→w-verify` 竖道纵穿「预算门+记账」「line_anchor 锚定」两卡改走右缘 x=726、dispatch 共源出线 `sy:186/208` 拆锚、w-bug 卡 vb/分区扩到完整入画）；③ 门禁/执行层详情页与 TOUR 第 8/9 步文案改大白话样张（RFC/D 编号撤出正文、`⇒≡∧` 符号换词、黑话人话在前原文括号在后），「编排 21 器 + 11 门行」散 prose 同步门册 §2.2 口径改 10；改后 `atlas-map.check.js` 九视图七项断言全过、锚门全绿。
- feat(gc-p2): Guarded Continuation P2 业务写链（`RFC-20261127-01` 双评审通过，把 `atlas workflow finish` 纳入 Pi 治理链）——① 从 `_support/workflow_finish.py` 抽出纯只读 `plan_deferred_findings` / `_preflight_staged_topology` / `preflight_finish`（零 `deferred`/`attempts`/receipt/`.adapter-out` 写入），并强化 `archive_task` 三级目录 `dir_fsync`；② 全写者（`_support/workflow_finish.py` `finish_task`/`archive_task` 含 `_lock_held` 防自死锁、`scripts/atlas_workflow.py` 写入口、`scripts/atlas_continue.py lock-hold` 管线持锁 + `stdin` 租约 token）共享 `fcntl.flock` 长生命周期 `WriteLock`（`O_CREAT|O_RDWR|O_NOFOLLOW`，禁 `O_TRUNC` 毁锁与 `unlink`）；③ `extensions/pi.ts` P2 票据绑定 `run_id` 与两段不可逆 UI 确认、强制 M3 完整开户门槛（`onboarding === "done"`）与双启动器门禁、`AUDIT_FAILED` 移出自动解锁终态、`layoutValue`/`turn_end` 补 `-B` 防 target 仓产 `.pyc`、注册 `atlas_workflow_finish_{preflight,deferred,commit,archive}` codemode 子工具与双重能力校验；④ 逐动作 `wal.jsonl` `INTENT`/`COMMITTED`/`UNKNOWN` 状态机、提交后指纹与非授权树复核、归档守恒与证书归档路径核验，`UNKNOWN` 禁覆写与禁自动重放（`recover-continuation` 只读诊断 `diagnose-unknown` 并经人工确认仅关闭为 `CLOSED_FAILED`）；⑤ 新增三层测试 `tests/test_guarded_continuation_p2.py`（`M260`–`M264`）、更新 `shared/gates.md`（`C-16`）、`install.py` 自检声明与文档计数量 103→104。
- chore(golden)+fix(map): installer golden 全量重录（P1 / eval / docs 四批叠加改了装配面——`extensions/pi.ts`、`shared/gates.md`、`rings/structure/reference.md`、`apply/reference.md`、`scripts/atlas_eval.py`、`scripts/duty_signals.sh` 等，重录前 `--check` 报 9 件内容漂移，重录后 8/8 场景一致）；出厂测试文件计数快照回锚提交树口径 102→103（`tests/test_guarded_continuation.py` 落仓后，`docs/map/index.md` / `docs/map/gates.md` / `docs/map/atlas-map.html` / `shared/gates.md` 四处副本由两个唯一写者重写，写后自检全绿）。注：上节 beta.14 段内 docs(drift) bullet 末尾「〔数:共享内核〕43→42 回锚」「随批重录 golden」两句写于未推的本地分叉线，对 main 线不成立（共享内核锚已由 P1 批以 43 落真；golden 实由本条随 [Unreleased] 补录）。

## [v0.4.0-beta.14] - 2026-11-26

- docs(drift): 结构事实刷新触发面残留清扫——D205 退役 `after_archive` 钩子后仍有活文档宣称钩子自动刷新，统一回写「收口后 / CI 显式 `refresh_structure.py --chain`（finish 新鲜度门拒收没刷的收口）」口径：`rings/structure/reference.md` §7 触发列与两条 hook 纪律行、`shared/gates.md` 三行触发列、`apply/reference.md` 三处、`docs/design/structure-ring.md`、`docs/guide/quick-start.md` 与 `README.md`（接线清单与场景 C）、`tests/test_apply_wiring.py` docstring 对齐实际覆盖；顺带把用户确认门行残留的 `workflow.md` 死条款按 `global-rules.md` §7 签名清单对齐；`docs/map` 数字快照〔数:共享内核〕43→42 回锚提交树口径（并行会话未跟踪件在场时按工作树点数的陷阱复发，干净树重推）。装配面三件（gates / rings-structure / apply 契约）随批重录 installer golden。
- feat(eval): 新增跨仓宿主沙箱对照（`atlas eval host`）与自进化巡检轨迹/车道对齐（`RFC-20261126-03` / `D216`，独立对抗评审两轮通过）——`scripts/atlas_eval.py` 新增 `host` 子命令（双仓 worktree 最外层统一清理、`install.py --update --force` 默认启用 skills 与接线写隔离宿主、`WORKTREE` 通过 `pkg_digest` + `install.py` sha256 拒绝空跑、`measure_gate` 前截取 `check-events.jsonl` 增量、兼容 `atlas eval gate`），`bin/atlas.js` 对 `host` 直走 `PKG_ROOT`；`scripts/duty_signals.sh` 新增只读运行态轨迹摘要段（`git-common-dir` 定位同级 `atlas-playground`、防源仓全 `SKIP` 自影、剔除 `ablation_id`/`SKIP`/`N/A`/`duration_ms=null` 并分列 `clean`/`wip_dirty`）；对齐 `duty-review/README.md` 与 `proposals/README.md` 快慢车道全仓覆盖及 Tier A/B 区隔；新增 `M257`–`M259` 变异钉与 `tests/test_duty_signals.py`。
- fix(workflow): finish 结构事实新鲜度门死锁解除（issues #78，`RFC-20261126-01` 双评审修后通过）——新旋钮 `.atlas/config.yaml` 的 `structure.local_dirty_paths`（常驻永不入库本地面申报；`/` 结尾=前缀、否则精确匹配，判据单源 `refresh_structure.load_local_dirty_paths`，非法条目 fail-soft 跳过）；finish 脏面三分诊：半暂存（暂存∩脏）恒 FAIL、未申报 FAIL 文案带申报片段、申报面 PASS 且 reason 逐条留痕（人审点=归档 task.json 入库可审）；`--advance-baseline` 扩越脏树拒进（loud log 列被忽略面，facts=人工背书的 worktree 态）；advance 侧 porcelain 补 `-c core.quotePath=false` 与 finish 同口径；`freshness_fail` 充值、`--force` 不绕、自动 `--chain` 对未申报面仍拒均不变。
- fix(wiring): 无父级缺陷直填路由 + AGENTS.md 指针块置顶注入（issues #77，`RFC-20261126-02` 双评审修后通过）——`atlas bug/change` 无落点报错改双通道（有父级 `--requirement` 建落点；无父级走 `atlas workflow plan --unit <任务卡ID>` 直填，`--unit` 记号区分落点 slug 与任务卡 ID；台账必须锚定需求立场不变）；`atlas-change` 技能与 agent 指针段各加路由入口；指针块改**置顶注入**三态幂等（无块⇒头部前置、尾部旧块⇒迁移置顶内容逐字节不变、头部⇒原位替换；头部=BOM+YAML front-matter 之后；标记计数 ≠1 报错不改），存量仓 `install.sh --update` 自动迁移（`audit`/`adopt` 档 `--no-wiring` 需手动跑 apply-wiring）。

## [v0.4.0-beta.12] - 2026-11-26

- feat(governance): 落地 RFC-20261125-01 P0–P5 治理能力吸收——版本化 schema/黄金语料、OpenSpec/Trellis/legacy 代码优先迁移、Incident 与 Docs Governance、Compose/Helm/Kong Runtime Topology、Semantic expected/observed/graph 对账、base+staged binary patch+tree receipt 重放、分类置信度/校准/治理度量；全链路 shadow/enforce/off、UNVERIFIED/rc2、原子代际与回滚，M245–M251 假绿变异证明，双评审修后通过；默认保持 shadow，未获得真实项目域校准证据前不宣称 enforce。

## [v0.4.0-beta.13] - 2026-11-26

- feat(workflow): 需求变更/缺陷统一 `atlas change` 入口并自动触发回推——verify 在独立评审前自动分析、校验与暂存 exact 产物；finish 缺失/过期自动补跑，产物变化强制 reverify；新增 v2 `change_backflow` 审查锚与旧 `bug_backflow` 只读兼容；`atlas bug` 保留缺陷别名，workflow 本地旧脚本按能力门回落包内新版。

## [v0.4.0-beta.11] - 2026-11-26

- fix(workflow): 缺陷落点强制关联既有需求条款，校验器与 finish 拒绝已存在的 standalone 缺陷，避免 bug 被单独建成需求。

## [v0.4.0-beta.10] - 2026-11-26

- fix(package): npm 分发面显式排除 `__pycache__` 与 Python 字节码，新增打包干跑回归，避免发布本机解释器缓存。

## [v0.4.0-beta.9] - 2026-11-26

- fix(workflow): 缺陷修复回推与 canonical 落点封印（issues #75/#76，`RFC-20261125-03`）——新增 `atlas bug` 的 bootstrap/影响面/签字回推/反向查询，`record.json` 存审计元数据与 append-only 历史；finish 强制 staged 实现指纹、index/worktree 一致、产物暂存与 `review.json.bug_backflow` 独立锚，`--force` 不绕；新增 `validate_bug_ledger` 拒绝 `.atlas/bugs/`、资产根缺陷 bugs 与 `requirements/<slug>/bugs/`；staged review scope 改哈希 index blob，write_claim 创建后写失败自动清理。
- docs(guide): 生态选型文对齐 Atlas 自建执行层、语义透镜、覆盖维度与停更/协议事实；新增 2026-11-24 分享 PPT 口播稿、工具速查卡、痛点机制对照表与交接提示词归档。

## [v0.4.0-beta.8] - 2026-11-25

- feat(workflow): 需求落点统一承载初始需求、需求变更与缺陷（`RFC-20261124-01` / D211）——三类增量共用 `requirements/<slug>/` 与既有四态状态机；新增类型、稳定 `<slug>#R-NN` 基线关联、缺陷报告证据分层、无卡分诊关闭、归档路径唯一回落、跨落点冒领拒绝、重跑 plan 指针保持与类型感知 finish 回写；`_index.md` 明确为派生导航视图，旧需求缺省初始需求、零迁移；workflow 测试 94 → 159 条。

## [v0.4.0-beta.7] - 2026-11-23

- feat(workflow): 机制文档触及申报判决门（`RFC-20261123-01`，tech-proposal-reviewer 评审「修后通过」2 Blocker + 4 Major + 5 Minor 全采纳）——机制篇触及面由 WARN 提示升格为**申报制 FAIL 门**（verify 前置判定带，审查启动前）：暂存 diff `--no-renames`（剔除 `.atlas/` 前缀）× 篇 `mechanism-paths:` 交集 ∧ 篇未跟改 ∧ 卡内无 `not-involved: <理由>` 申报 ⇒ FAIL rc1 + 扣预算 `mechanism_undeclared`（cause 词表 +2 双成员，模块 docstring 定义同步改为「需实现侧动作才能过」）；词表两档机器化逆紧（字面 / `dir/**`，裸 `**`/中段 `**`/单星/`?` 拒）⇒ FAIL `mechanism_paths_invalid`（`pending` 豁免覆盖判定不豁免词形）；申报面 = 卡目录 `mech-declares.md`（文法 fail-closed，零新 CLI 参数，随卡归档可审计）；FAIL 文案带可复制申报行 + 解析后精确落点；触及提示 WARN 同日退役（playground 装配态实测 B1 实证「篇 ∈ 暂存照样出声」——提示不判同步，直接翻转即 100% 误拦；升格兑现 = 设计变更非留样张数据，如实登记）；提示族残部保留审查后 WARN（死 paths / 词表点名 / 死测试锚 + 新增申报死行）；`--dry-run` 不判决不记账、`--json` 输出 `gate_fail` 形态；gates.md 门册 C-15 + 双变异钉 M205/M206；`tests/test_atlas_workflow.py` 判决族 +14；single-source §1/§4 升格兑现记与纪律④改写；RFC-20261122-04 §6 手写区文本升级注记（update 推不到须人工贴）
- docs(contract): §18 实现期机器面三分——「不在实现期设机器门」（D186 措辞，早于执行层自立）按机器面三分退役（D210 措辞对齐批，维护者当日拍板；权威裁决在案 = `RFC-20261119-02` 终局拍板 + `RFC-20261122-07`/`05`）：归属行改「写码动作由宿主 agent 执行，atlas 不产需要创造判断的业务实现」；§18 新增机器面三分行（内容面 = 任务卡/契约注入 + `frontend-reuse.md` 执行期程序契约 + check 行为者；过程面 = 执行层回收门 + finish 新鲜度门；lint 级样式判定仍归目标项目，atlas 不设）；`docs/design/overview.md` ② 同步；DESIGN.md D186 行尾收窄括注 + D210 行；零新决策零新机器面；installer golden 重录
- docs(archive): 日期留档目录归拢 `archive/`——根目录清出 11-17/11-21/D205 spec 三处（git mv 保历史），11-18/11-20 纯本地随迁 + exclude 改前缀，唯一活引用 `ledger_snapshot.py` 出处注释同步；`archive/<日期>/<任务>/`（work/ + outputs/）为唯一住址，禁止根目录日期目录
- docs(map): 实现地图对齐 11-21/22 架构现实——执行层四步闭环（plan/dispatch/verify/finish）入图、cgc 退役面「语义透镜」正名、边动作说明补齐

## [v0.4.0-beta.6] - 2026-11-22

- feat(review): 行级锚定测量面第一期（`RFC-20261122-08`，双评审修后通过 + 复核五处方全落）——实例⑤评审产物行号的确定性测量面：派工包骨架加 `existing_code` 逐字锚字段 + 产物段两指令（含 heart→consequences→glue 排序学说 rider）；算法单源 `_support/line_anchor.py`（OCR resolver.go 同款移植：L1 diff hunk 新侧〔hunk 头计数器推算〕→ L2 全工作树回退；anchored 谓词 = 区间相交含子集；diff 基准三模式 staged=`git diff --cached`/range/delta，一律 `-U0 --no-renames`）；`cli_review_convert.py` 写盘链尾落 `anchoring-stats.json` 六态统计（anchored/mismatch/unresolved/unanchored(legacy|no_field)/unresolvable）+ stderr WARN——**WARN 不置红**：不改写行号、不进指纹、v4 判收链零变化、永不 die（写失败降级 WARN）；gates.md 观察面登记行（升档 = 连续 ≥2 判据窗 `mismatch/(anchored+mismatch+unresolved) > 10%`；摘除 = 连续 ≥3 窗全零；聚合探针建时点 = 第 3 判据窗或任一窗漂移信号先到为准）；`tests/test_line_anchor.py` 10 用例 + **M203/M204** 变异四段验证；棘轮 tests 88/内核 29/门册 192 行/转换器 483 行/变异上限 M204；**首窗实测**（ANCHOR-W1 playground 真实四阶段链）：anchored 2/2、R-2 相交谓词实战验证、独立审查抓到注入违例判收 FAIL 正确（留档 `BENCHMARK-20261122-08-first-anchor-window`）
- docs(runbook): `RFC-20261122-06` OpenWiki/WikiBench 情报吸收——层3任务构造协议 §2a（期望事实清单=AC 投影细化挂盲评消费位）+ 锚定核验观察 §4.5 + 拍板竞争假设旁注 + QUEUE 观察行（OKF 6 个月出室）
- docs(research): 外部情报深度调研备忘两份（`ANALYSIS-20261122-01/02`：alibaba/open-code-review 混合评审管线四问源码级评估 + plannotator 人机异步评审面三问评估，含对抗评审拍板记录）+ `RFC-20261122-08` 第一个真实锚定判据窗留档（ANCHOR-W1：anchored 2/2，观察窗开启）+ QUEUE 观察行注记（含拍板记录）
- feat(workflow): 执行层回收面硬化（`RFC-20261122-07`，tech-proposal-reviewer 两轮「修后再审→修后通过」全链，维护者拍板六项全按建议执行）——①**失败双轨分类学 + 尝试预算**：cause 封闭词表（12 值域 + fallback `unclassified` 保守扣，单源 `_support/workflow_causes.py` 新增）双轨记账进 `.atlas/tasks/<id>/attempts.jsonl`（行内带 unit、append-only、单写者 = verify/finish 失败与预算拒绝路径；plan/dispatch/archive 显式排除）；charged ≥ `workflow.max_verify_attempts`（缺省 2，对齐 D203 审修循环口径）⇒ verify 拒绝继续该单元（**退出码 3** + `budget_exceeded` 留痕行不计数），治「宿主 agent 撞门打转烧 token」；uncharged（暂存空/PENDING 待审/顺序/环境）永不计数；**N1 三态状态机零触碰**（预算全落状态机外元数据）；直跑 `atlas review --staged` 绕行面 = 显式人工责任；②**退出码封闭分配** 0/1/2/3/130：finish 的 FinishError 按 cause 分流（门红/扣预算 ⇒ 1；`no_review_report`/`environment`/顺序 ⇒ 2——两条既有钉随语义合法更新）、归档类 1→2、130 由 SIGINT 信号死亡天然产生；③**deferred 存量缺陷台账**：`extract_deferred_findings` 在 finish 门判定**之前**提取（open pre_existing Critical/Major 阻断收口也落账——复核轮 Major 修正），D154 状态闭集、fingerprint 幂等 + 回退键、只登记不分诊（sweep LLM 分诊轮不吸收，防自动化假绿红线）；status 聚合 attempts/坏行/deferred 开放（含归档卡）+ `--json` 逐卡字段 + `paused_reason` 暂停面；④**测试纪律两件**：负断言消融规则进 `proposals/README.md` §2（M197/M199/M201/M202 摘守卫见红自我适用 5/5）；机制文档判据行 Tested-by 锚**可选但存活**（`_dead_anchor_findings` 并入 verify WARN 提示族随装配分发；节点级不机器判盲区声明；升格条件两代实证 ≥2 例）；⑤**config**：`.atlas/config.yaml` create-if-missing（--update 保留采纳仓编辑）fail-soft 缺省 2、写 0 关预算被回缺省拦住（N2）；gates.md §2.1 预算门登记 + §4.1 约束登记 C-13/C-14；+16 测试、M197–M202 六钉（含三条既有钉随 cause 语义合法更新）；快照刷新（共享内核 28、自检声明 72、变异编号上限 M202）
- feat(workflow): finish 结构事实新鲜度硬前置（`RFC-20261122-05`，tech-proposal-reviewer 修后通过，2C+5M+4m 全采）——收口链「显式刷结构事实 → finish」从纪律钉进机器：`finish_task` 新增三态前置 `check_structure_freshness`（`baseline.commit ≡ HEAD` 短 SHA 双向前缀 ∧ 无非豁免**未暂存/未跟踪**改动 ⇒ PASS；坏 JSON / baseline 占位〔`[必填`/`—`〕/ baseline 落后 / git 探测失败〔`.git` 在而不可用，不与「非 git」混叠〕/ `LayoutError` / 判据单源导入失败 ⇒ FAIL 带修复命令；无 `_meta.json`（未开户）/ 无 `.git` ⇒ SKIP），结论随 `e2e_precondition` 先例落 `task.json.structure_freshness` 并进 finish 输出行；**暂存面不入判据**（收口契约 = 实现恰在暂存区，由 review 封口门 `_scope_matches` 背书——评审 C1：脏判据含暂存面会与封口门合取不可满足，「先提交再 finish」必撞封口门）；**空转态出路**（评审 C2）：`--advance-baseline` 扩越 F26 前置③（facts 由 agent 维持、无适配器的仓唯一可达重锚通道，FAIL 文案双通道 `--chain` / `--advance-baseline`）；判据单源抽 `refresh_structure.sha_matches_prefix`（惰性 sys.path 导入，ImportError ⇒ FAIL 指名重装配，不走 atlas_check WARN 降级——评审 M2）；`--force` 不绕本门（M4）；未终审键级漂移经 F26 baseline 冻结在有已提交改动时间接阻断 finish，终审通道 = `--advance-baseline` / 下轮零漂移 `--apply`（M3 明写间接后果，gates.md 盲区列同步）；+11 测试（C1 形态 e2e：暂存实现 + v4 scope 封口 ⇒ 两门共存放行；空转态出路 e2e：重锚后 PASS；未暂存脏三态）；**M196** 变异四段（摘 `finish_task` 门调用 ⇒ 钉红，还原逐字节复绿）；gates.md §2.1 登记 + `refresh_structure` 行补 advance-baseline 扩展 + RUNBOOK/cli.md 同步；全量 1968 绿；咬合点 = 采纳仓 `install.sh --update`（升级后首次 finish 若 baseline 落后 ⇒ FAIL 一次，按文案重锚即过）
- feat(e2e): 壳前缀统一——`e2e.route_style: hash`（`RFC-20261122-01`，tech-proposal-reviewer 独立评审修后通过，B1–B3/M1–M4 全采）——HashRouter + 子路径壳前缀 + 宿主注入 query 三合一靶场（`app_base_url = http://h/shell/?tenant=T`）下，生成器此前只并 query 不并壳路径、不做 hash 重组 ⇒ 业务段 goto 发射后丢壳前缀（404），只能逐条手写全形态地址。新增闭集键 `route_style`（单源 `stack_profile.normalize_route_style`，词表外 fail-loud；`path` 形态不预留）+ 内核单源 `url_merge.merge_base_prefix`（判别式钉死：含 `#` = 全形态原样仅 query union；业务段重组进 hash；幂等；`style=None` 字面委托 `merge_base_query` = 未声明项目逐字节零变化），五个导航发射面一次收口（goto / 守卫〔先重组后注入，M1〕/ 零步基线 / 具名靶场 / 控制台手工打开）；校验器 `_route_hit` style=hash 归一比对（存量全形态与业务段迁移期共存，B3①）+ 页面表全形态迁移 WARN（折入现有行不加门）；hash-only 守卫形态不收（B1：解析层即被行内注释剥空）；API/probe 面明示不在范围（M2）。契约面 reference.md §3.2/§5.5 ⑥ + shared/stack-profile.md 键表；+11 测试（判别式全例/幂等/双跳/委托电池/四面统一/同壳异壳靶场/坏词表/未声明零变化/混合形态/迁移 WARN/手工打开）
- feat(workflow): 机制文档机器面（`RFC-20261122-04`，tech-proposal-reviewer 对抗评审「修后采纳」三 Major 全采）——「这个机制怎么转」的单主题指南（惯例 `docs/architecture/<机制>.md`，一篇一机制；与 ADR 分界 =「怎么转」归此、「为什么这么定」归 ADR）获得机器面：①frontmatter `mechanism-paths:` key 全仓发现（剪枝点目录/node_modules/构建产物；**永不入 `.atlas/spec/`**——防注入截断并保结构环「仅三类文件带 paths:」规范句）；②`verify` 新增**提示语族** WARN（`_support/workflow_verify.py::mechanism_doc_findings`）：暂存区 diff（`--no-renames`，改名两侧都算改动防丢旧路径命中）× 各篇 paths 交集 ⇒ 触及提示（命中数+前 3 预览，措辞锁「查看该机制篇是否跟改」，与缺口族 #71–#74 分族防误升格）+ **疑似死 paths**（globs 对 `git ls-files` 零命中——治 paths 自身静默死，评审 M2）+ 单星 glob 词表拒收（防宽 glob 狼来了，评审 M3；词表只认字面段与 `dir/**`）；`pending` 冷启动豁免（评审 s1）；单次点名上限 5、超出汇总一行；③契约登记 `single-source.md` §1「机制叙事文档」行 + §4 提示族条款（升格条件 = 上线首周留样张误报率数据 + 实际漏单，另案）；④glob 引擎语义对齐 `workflow_context._glob_regex` 并附跨引擎一致性钉；⑤**写法纪律正本进装配面**（`single-source.md` §4，随 install/upgrade/update 分发换仓跟随——维护者挑战「手写区换仓就丢」后更正，评审 m3 归属判错；采纳仓手写区文本降级为可选可见性强化）。+6 测试；存量 15 篇分诊迁移 = 采纳仓侧另批（RFC 附录带手写区纪律文本与分诊三步；v3 已当日分诊落地）
- feat(workflow): 需求落点模式 + 产品资产正名（`RFC-20261122-03`，双评审修后通过、D1–D5 全按推荐拍板）——①**需求层落点**：`<assets_root>/requirements/<slug>/`（`requirement.md` 确认稿=需求 PRD + `items.md` 落点条目表=条目正文唯一住址 + `work/需求PDF-全文.md` 转换稿 + 状态行 候选→已确认→已拆→已收口，收口归档镜像 tasks/archive；登记 `_index.md` 不进 prd 追溯总表——行形态门二值判不了需求登记行，且 `prd/` 下除 `reviews/` 外无子目录）；②`plan --requirement` 支持**落点模式**（指向落点目录/`requirement.md` 即触发，直填旧路径逐字节不变）：卡条目表 = **领取引用表**（`ID=落点条目ID`、`来源=<落点路径>#<ID>`，不复制正文），卡 `prd.md` §1 正文指针化（plan 渲染通道不再把确认稿正文复制进卡），确认门软校验（状态行缺失/候选 ⇒ WARN 不拦停），重跑沿用已存落点；③`verify` 双词表（原文/来源）兼容存量卡 + 跨卡落点对账 `requirement_root_findings`（漏领/幽灵引用/零领取未豁免/状态机不一致 ⇒ **WARN 纪律面**；条目↔卡 = at-least-once 共担合法，按覆盖性不按计数；对账扫含 archive 卡）；④`finish` 收口双回写提醒（按域沉淀回产品事实 + 落点状态推进，纪律面不设门）；⑤**正名**：prd 环 §0 改「产品应然事实登记」（域级/全局**产品事实**，与 structure「结构事实」对仗），`prd` 落点名历史遗留注记，「PRD」唯一指需求类文档，「基线」词表封口（三义不再扩）；`single-source.md` §1 改判 2026-09「不另建 inbox」（需求层=唯一真相源非第二正文源）+ §3 迁移仪式登记（存量卡随 archive 自然清退的有边界豁免）+ §4 五层权威源排序写死（需求原文 > 需求 PRD > 任务 PRD > 设计文档 > 代码惯例）；`layout.md` 登记 `requirements/`。**升级指引（采纳仓手写区人工同步清单，update 推不到）**：权威源排序行补「需求 PRD（确认稿）」位、转换稿落点行改需求落点、条目表格式行按直填/落点双模式改写。+12 测试（落点判定四态 / 指针不复制 / 引用表四态 / 跨卡七场景 / 重跑幂等 / finish 提醒）；RFC-20261122-03 存 proposals（含双评合流单 §6）
- feat(workflow): in_progress 任务进度只读探针（`RFC-20261122-02`）——新增 `atlas workflow progress --unit`（纯派生：不写盘、不改状态、零新字段、零新门），聚合四路既有证据回答「做到哪」：派工（dispatch.md + AC/paths）/ 实现（暂存区 diff ∩ paths，**中性计数**「paths 内 N / paths 外 M」，明示范围外含其他在途任务正常暂存）/ 审查（`product/reviews` 轮次跨日扫描，「跨 N 日共 M 轮」分段 + 最近轮 status，轮号按日重置不连续）/ 对账（coverage-matrix 逐列已填/总行/UNRESOLVED）；`--json` 机读；git 不可用与暂存为空分开呈现（复用 `staged_files` 的 `None`/`[]` 语义）；组 ID 列成员卡不猜落点；**盲区注记：命中 = 路径级存在性非内容级证据，AC 结论只认 verify**。配套：reviews 命名契约单源下沉（`scan_review_rounds` 公共构造，`_next_review_round` 取号与探针跨日扫描共用，命名契约改名全消费点自动跟随）；`workflow_verify` 的 `strip_fences`/`first_table` 与 `workflow_context` 的 `hit_path` 提公共入口；探针死代码零容（坏卡拦截复用 `load_tasks` 指名 PlanError，评审 Minor-8 假设的静默跳过路径不存在）；+14 测试（`tests/test_workflow_progress.py`，四格正钉 + 归因变异钉 + 跨日排序钉 + 反面包 + 取号回归）

## [v0.4.0-beta.5] - 2026-11-21

- feat(e2e): 文案齐套判据（`#74`）——`validate_e2e_index` 新增「文案齐套」检查：域级 PRD `**文案规范**` 表「场景 | 文案」列 ⇄ 分片 step/expected 的 text/contains/waitFor 期望值差集（`$变量` 运行时取数不比对、`#` 注释先剥、占位 `[必填]`/「不适用（…）」/待定不收）；漏断言 ⇒ **WARN 纪律面**（升格 FAIL 另案）；全占位/无表 ⇒ `N/A` 门控态；v3 真实仓实测 57 条声明文案 37 条漏断言出声；门册行与 docs/map 同步、用例数锚 205→210（+5 测试）
- feat(workflow): 需求条目覆盖三件套（`#71/#72/#73`）——`single-source.md` 登记「需求原文（外部原件的仓内转换稿）」为真相源（带页码锚、空白页保留）并把权威源排序写死（需求原文 > 任务 prd.md > 设计文档 > 代码惯例；矛盾登记冲突按 §15 上报，不许就地二选一）；`plan --requirement` 自动生成 `requirement-items.md` 条目表骨架（`ID | 页码 | 章节 | 原文`，文末总数自检；重跑不覆盖已填）与 `coverage-matrix.md` 覆盖矩阵骨架（行=条目 ID，列=PRD/设计文档/实现/E2E）；`verify` 独立审查通过后跑条目覆盖对账（新增 `_support/workflow_verify.py`：矩阵缺席 / 格留空 / 值出词表 / UNRESOLVED / 条目⇄矩阵双向差集 ⇒ **WARN 纪律面起步**，升格 FAIL 另案；非需求驱动卡沉默不判）；`dispatch` 输出开工前提醒
- feat(release): 发版提交白名单——`chore(release)` 只准含 7 个版本落点，夹带即拒且不带逃生口；查两处（测试门禁前查 HEAD + 建提交后复查），堵「手工预制发版提交→复用发版」旁路（复盘 R5；`787dd42` 曾夹带 install.py/golden/specs 20 文件）
- feat(ledger,guide): 裸数字 lint（`--lint-bare-numbers`，M194）+ `docs/map` 五处「12 器」转派生占位（实为 13）+ 新派生键 前置SKIP器/前置SKIP清单（散文写 7 列 6 的枚举漂移一并治）+ guide changelog 镜像化（release.py 从根 CHANGELOG 生成，退役人工写入口）+ preflight 触发映射补派生源 `scripts/atlas_check.py`、`validators/`（复盘 R1/L1/C3/R4）
- feat(skill): atlas-ablate 重定位「自进化减法引擎」（D206）——目的从门禁价值证明改为自进化减负（周期锚=模型代际，目标函数=质量×速度×token）；漏斗制三层（成本账本筛短名单→守卫语料豁免→捆绑摘除 A/B，每代 ≈12–30 任务跑，零新代码）；减法判据四护栏（保险型豁免=30案台账+灾难面／双证据立案／最小持续2代／复归触发器）+ 降频档位；质量判分（后置未参战门册+人盲评二元+质量噪声带）；跨代账本三指纹+方向性案例研究措辞；旧「不给删留结论」纪律作废（四护栏承接）；SKILL 重写 + 层3 runbook 落 research/（双评审首轮各3 Blocker 修后再审，修订版终审双通过）
- fix(ergonomics): `workflow_finish` scope 拦截三分类诊断（W2-②）——extra（审查产物误入暂存面 ⇒ 指名 unstage 指引，重跑 verify 无效）/ missing / changed（⇒ 重新审查）分道指路，替换原「请重新运行 verify」死循环指引；`atlas review` 会话派工包新增「探索预算（硬）」节（W1 模板化：只读指针与实审集、工具上界 N+8、复审收窄、异常扩面须登记 warnings；`independent-review.md` §10.4 同步补方向性纪律行）
- feat(gate): `validate_prd` 新增「版本口径一致」独立行（W3-① 缩形，首版 WARN）——frontmatter version ⇔ 变更记录最新数据行 + 规则/AC 表内 semver 字面量全链一致（自进化 campaign T3/T4 四次实证失败全部命中本面）；+3 测试（17 条）
- docs(rubric): 层 3 盲评 rubric v0 落 research（五维二元 + indistinguishable 纪律 + 版本化头），runbook §4.3 挂指针
- fix(gate): `validate_task_card` 收域级 AC 词形 + PRD 存在性校验（D208）——workflow plan 生成的域级 AC 验收行不再必然 `card_acceptance_invalid`；域级编号须在采纳仓 PRD 真实存在（杜撰 ⇒ 新码 `card_acceptance_absent`，比原形态校验更严）；方案层 token 投影语义不变；+3 测试（27 条）
- feat(ablation): RFC-20261101-04「不做（永不）：整线束 on/off」显式收窄为工具面（D207）——装配级 L0 宏观锚改双独立快照人工流程（每代 ≤6 跑，预登记五件套），不经 ablation 工具、不进活仓切换
- feat(canonical): 变异钉双向化——新增 `check_pin_implementation`（门册登记 ⊖ 线束实现即红，M195），盘点清残留：真幽灵 M21/M25 补实现、9 枚实现存在未标号补标、M2x 简写与 M65 陈旧指向修正、`变异编号上限` 派生改扫 docstring（夹具载荷钉号不再当事实）；判据类 review 必填「真实样本@commit + 应判不中的反例」（复盘 R3/P3）

## [v0.4.0-beta.4] - 2026-11-20

### 🧭 偏差处置与 ADR 否决态（`RFC-20261120-01`）

* `validate_adr` 新增 `rejected` 合法状态：`accepted` / `rejected` 的 Decision 必须非空（rejected 写「为什么不引入」）；ADR 模板同步枚举，并加双源一致性钉；
* `apply` 契约新增 §5.3「偏差三岔口」：实现期偏差按 `spec_gap` / `spec_amend` / `out_of_scope` 归因，只有 `spec_amend` 回写上游；
* 收口清单新增步骤 12（偏差三岔口对账）与触发行，编号口径改为 1–5、7–12；`atlas_check` 结构漂移 WARN 追加处置指引。

### 🔒 执行层收口（`#68` `#69` `#70`）

* `atlas review` 新增 `impl_review.executor: cli|session`：无可用 CLI 时生成 `review-request.md` 派工包并以「待审」（exit 2）退出，会话子代理写 `cli.json` 后复跑完成转换/校验；`finish` 仍只认 `review.json` PASS（`#68`）；
* `finish` 读取任务 AC 关联的 E2E 结论：`red` 阻断收口，索引缺失 / 无 AC 映射 / `skipped` 显式 `SKIP` 并落 `task.json`；验收走查留痕单独记录（`#69`）；
* `finish` 收口后幂等归档到 `.atlas/tasks/archive/`；`load_tasks` 默认只看活跃任务，`status --all` 展示归档；新增 `atlas workflow archive` 供既存 `completed` 单元一次性迁移（`#70`）。

---

## [v0.4.0-beta.3] - 2026-11-20

### 🧭 只读上下文预览

* 新增 `atlas workflow context`：按文件路径打印会注入的结构规范与约定，只读、不写盘、不改任务状态；
* `--paths`（改动文件/目录，可多个）与 `--unit`（读任务卡 `paths` / `affected_domains`）二选一，都没有时 exit 2；`--json` 输出命中清单，便于脚本消费；
* 显式 `--paths` 不回落 `tour.md`，与 `dispatch` 的注入口径一致；
* 约定规范的排序改为只按**实际命中**的 glob 计具体度：通用指南列了更多目录，也不会挤掉对口的领域约定（如改前端时优先 `conventions/frontend/` 而非 `conventions/guides/`）。

### 🧷 项目接线

* `.gitignore` 接线新增 `.atlas` 白名单块：默认 `.atlas/*` 忽略引擎镜像，`!.atlas/tasks/`、`!.atlas/spec/` 放行项目规范与任务账本；带标记幂等，用户已手写任意 `.atlas` 规则时保留其口径不覆盖。

### 📜 许可与署名

* 新增根 `NOTICE`（Apache-2.0 §4d），并随 `.atlas/` 装配分发、纳入 MANIFEST 摘要与自检声明；
* `docs/`、`rings/`、`skills/` 中面向人的说明性文字单独按 CC BY 4.0 授权（`docs/LICENSE`：署名 + 附原文链接 + 标明修改），代码仍为 Apache-2.0；
* 新增 `CITATION.cff`（GitHub 显示 “Cite this repository”）；README 增「出处与署名」段：采用本方法论的衍生项目请注明来源。

---

## [v0.4.0-beta.2] - 2026-11-20

### 🧭 执行层最小上下文注入

* `atlas workflow dispatch` 按 `--paths` / 任务卡 `paths` 匹配 `.atlas/spec/**` 的 `paths:` 索引，只注入命中的结构事实与约定（结构优先、约定至多补 1 份、上限 3 份）；无路径时按 `affected_domains` 回退，完全无信号才注入 `tour.md`；
* glob 语义对齐 Trellis：`**` 跨目录、`*` 不跨目录，目录 scope 与尾斜杠可命中；支持行内数组 / BOM / 行内注释 / 去重，绝对路径按项目根相对化，逃出根不命中；
* `plan` / `run` 支持 `--paths`；重跑 `plan` 继承已存路径，同具体度下约定不再挤掉域透镜；注入围栏按正文最长反引号串自动加长。

### 🔒 执行层稳定性

* `finish` 按完整任务 id 精确匹配审查目录，杜绝 `T-1` 复用 `T-10` 的报告；收口前比对 `review_scope` 摘要，审查后暂存区内容变化会阻断；
* `dispatch` 拒绝对 completed / 前置依赖未满足的任务重复派发；`finish` 拒绝账本外或越界 unit；`plan` 重跑清理未派发的孤儿子卡；
* 任务账本改为原子写（tmp + replace），坏卡显式报错而非静默跳过；`run --dry-run` 不再落盘，`verify` 空暂存区提前返回 2，`status --unit` 生效。

### 📚 规范开户口径

* 规范开户合并进 `atlas-structure`（开户模式），references 随技能分发；`testid.md` 明确由 E2E 环生成，结构环不双写；
* `AGENTS.md` 托管段收成 Trellis 式瘦指针：`.atlas/` 知识索引 + 装配≠开户 + plan/dispatch/verify/finish 入口 + §15 上报出口；恢复 Windows `python` 口径；
* 同步 `docs/map` 计数与命令面（`--paths`、patches 1 族）、README、`shared/layout` 与 `apply/reference` adopt 说明。

## [v0.4.0-beta.1] - 2026-11-19

### 🧭 执行层自主化：移除 Trellis，Atlas workflow 接管

* 执行层改由 `scripts/atlas_workflow.py` + `_support/workflow_{plan,dispatch,finish}.py` 承载；Trellis 不再是运行时、装配、契约、模板与用户文档的前置依赖；
* 任务与结构事实落点统一到 `.atlas/tasks/`、`.atlas/spec/structure/`、`.atlas/spec/conventions/`；`install.py` 骨架、validators、adapters、rings、skills 与 pi 扩展同步切换；
* 删除 4 族仅改 `.trellis/workflow.md` 的 workflow 补丁与 `run_python.js`；`--no-patch` / `--no-trellis` 退役，`--profile` 收敛为 `audit=--no-wiring`、`adopt=--no-wiring`、`strict=无附加旗标`；
* 装配步骤由 6 步收敛为 4 步；`install.sh` 仍为薄 wrapper，`install.py` 为唯一装配单源；历史 `proposals/`、`research/`、`handoff/`、changelog 与对比/迁移文档按约定保留。

### 🧪 全量消融诊断（atlas-ablate）

* 新增 `skills/atlas-ablate` 与 `scripts/ablate_all.py`：触发即全量，自动枚举 `VALIDATORS` 全量 + `atlas_check` 内联门行，在项目外隔离副本逐机制摘除、单轮观测、逐字节还原；
* 不使用 git 写操作、不触碰目标工作树；基线 FAIL 或还原 sha256 不一致即停；输出 `matrix.json` / `summary.md`，不宣称净收益、不自动建议删除。

### 🔍 存量采纳与只读诊断

* 新增 Java Spring/JPA/JUnit 静态抽取（`adapters/java_web.py`、`java_tests.py`、`_jpa.py` 增强）与 `scripts/adopt_static.py`、`validators/validate_adopt_facts.py`；AC 草稿须 `confirmed: true` 才能进 PRD；
* `atlas_check` 的 FAIL 载荷改为只读 `remediation_hint`，新增全载荷扫描，禁止 `--apply` / `--record` / `release --file` 等可执行文案；`--json` 增加 `schema_version`；
* 装配新增 `--profile=audit|adopt|strict` 旗标宏与 `--dry-run` 展开。

### 🧾 基线

* 装配器 golden 快照按无 Trellis 的新装配行为重录；harness 场景移除 `.trellis` 种子与已退役旗标，`--check` 全场景通过。

## [v0.3.0-beta.6] - 2026-11-19

### ⚡️ 架构减负与执行层演进：退役外部 AST 图谱，确立轻量语义透镜 (D202)

* 彻底退役基于 cgc / FalkorDB 的外部代码图谱隔离层，清理沉重外部图数据库容器依赖与死代码；
* 确立业务域内（`structure/current/<domain>/cognition.fras`）与全局跨切面（`structure/global/cognition.fras`）两级轻量语义透镜，为 Atlas 自建执行层提供穿透调用的拓扑 (R) 与防改崩硬约束 (S)；
* `impact_report.py` 支持单跳反向依赖提取进独立 `aoci_candidates` 字段，无语义索引时诚实返回 `status: not_ready` 且预测集退化为任务卡声明集；
* `validate_stack_profile.py` 对存量声明了 `graph` 段的项目输出显式退役 `WARN` 提示（不静默吞掉）；
* 全套测试链、地图锚点保活门及装配四表面对齐。

## [v0.3.0-beta.5] - 2026-11-19

### 🛡 Pi 宿主扩展：turn_end 门禁告警按失败签名去重

* 项目里存在历史遗留的门禁失败时，`turn_end` 原先裸看退出码，每个带工具调用的回合都复读同一句「可能触发门禁异常」，真新增反而被淹没（issue #67）。现在消费 `atlas_check.py --fast --json` 的失败集，以 sha256(门名+退出码+详情) 为签名，与 `.atlas/runs/pi-turn-failures.json` 基线差分：只有新增/变化的失败才告警（点名新红门），同一失败复读静默；首轮静默建基线（升级后第一轮不提示历史失败）；失败集合收缩也回写基线，修复后复发能再提醒一次；`--json` 输出不可解析时静默且不动基线，执行异常不伪装成门禁回归。执行级判据挂假宿主真扩展跑通 issue 全部六场景 + 升级路径。

## [v0.3.0-beta.4] - 2026-11-17

### 🧭 `atlas upgrade` 跟着运行路径装，不再诱导 sudo

* 机器上有两份安装时（例如用户 prefix `~/n` 与系统 `/usr/local`），`upgrade` 原先固定按 npm 默认 prefix 安装，撞上 root 所有的目录报 EACCES，并建议 `sudo npm install -g`。现在优先升级**正在运行的那份**（按它所在的 prefix 传 `--prefix`）；检测到默认 prefix 不一致时打印两份路径、标明哪份生效，只动正在运行的那份；目标不可写时给出非 sudo 处置（用户级 prefix / nvm/fnm / install.sh）。源码树运行时明确提示会按 npm 默认 prefix 新增一份。

## [v0.3.0-beta.3] - 2026-11-17

### 🛡 清单版本门：0.3.0 预发布不再被误判成旧读者

* 全局安装 0.3.0-beta.2 在 v2 清单仓库上 `atlas solution check` 直接 exit 2（`manifest_schema_unsupported`），并连带打穿父仓 `check --fast` 的 AC 对齐与 apply record 两条检查；根因是门拿正式版号 `0.3.0` 当界，而 `0.3.0-beta.2 < 0.3.0` 按 semver 成立。门改用 0.3.0 预发布线（`0.3.0-0`），比较器语义不变：0.2.x 仍只读 v1，不可解析仍不放行，0.3.0 正式版读 v2（含正反例钉）。

### 🧩 分层与版本比较（P1 / 2A）

* 两份 semver 比较合成一份：判不出版本时统一「不放行」，不再出现两处结论相反；并加了一条钉，同一组输入在两处必须一致（`49c58e3`）；
* 给「内核反过来依赖校验器」加了棘轮：现有几处登记在案、每处写明暂时拆不掉的原因，新增一处就红；相关 docstring 改成如实说明这是已知倒置（`f2b3b45`）。
* `_support/solution.py` 顶部加了分节地图，并把两个被反向调用的路径助手下沉到 §2（`70f9d4b`）；只调位置、不拆文件（P4 结论 C）。

### 🚦 批次门与记账

* 新增「按这批改了哪些文件挑测试」的批次预检：改完就能跑，跑不到测试的文件会显式标「无覆盖」，不静默放过（`54918df`）；
* CI 的 POSIX 任务改用同一条预检入口，不再单独写死两个测试文件；Windows 仍保留固定基线作平台对照（`9a685de`）；
* changelog 守卫搬进 `scripts/`、随装配下发；判定改为只认根 `CHANGELOG.md`，每批一行（`e0b0d59`、`7831b68`）；
* 决策作废统一成「只改该行」的行级标记（删除线 + `【已作废 日期：原因 / 承接 D 号】`），只约束增量，存量不迁移（2026-11-17）。

### 🧪 E2E 账本：缺来源按 E1 切点归因

* 旧账里没有 `source` 的事件不再一律当成 prototype：早于 2026-09-27（E1 退役日）才算原型存量，之后或判定不了归 `unknown`；写侧本来就恒写来源，新事件不会再被算进退役来源（`dbb64f5`）。

### 🧾 账本单一源（补记 11-17 已推送批次）

* 提案评审模板开始强制写「最强反方」和「怎么证伪它」，评审不再只看结论（`de6990a`）；
* 新增一个自动算账的小工具：测试文件数、校验器数、变异编号上限等从源算，不再手抄（`9d0d52d`）；
* 实现地图的数字快照改成自动对账：只改数字不改地图，门会直接红（`23d771e`）；
* 门册里手写的各类计数改成占位，删掉五条「按句式猜数字」的旧正则（`b0c230d`）；
* 实现地图各章的版本号只在页头写一次，不再逐章手抄（`99acadc`）；
* 门册「校验器数量」也改成自动算，并把口径落进决策 D201（`7fb581a`）；
* 实现地图文件条目里漏网的「N 个测试文件」纳入自动计数（`1a17306`）；
* 门册「编排门行」的行数改为自动算，不再手写（`0357bea`）；
* 新增一道检查：测试里声明的变异钉必须与门册登记一致，少登记就红（`0eac771`）；
* 留档 2026-11-17 的设计缺陷审计与账本单一源设计案（`96fcd8b`）。

---

## [v0.3.0-beta.2] - 2026-11-15

### 🧪 E2E 文本期门：R3 机器化 + R11 扩面到 `select`

* `validators/validate_e2e_index.py`：`同控件回读禁令` 纳入 `select`；新增门 **`断言异源（R3）`**——非 `initial:` / `unchanged:` 断言若全部落在被交互动作操作过的控件上 ⇒ FAIL（`waitFor` / `read` 不计入，`request` / `api` 天然异源）；契约 `rings/e2e/reference.md` §5.6 / §8.2 同步；
* `validators/validate_e2e_mocks.py`：`mode: on` 时每份 fixture 缺 `<fixture>.schema.json` ⇒ **FAIL**；新增 `scripts/gen_fixture_schemas.py`（`--write` 落盘，只锁形状）；
* `scripts/gen_e2e_scripts.py`：`hidden` 发射改为「先 `not.toHaveCount(0)` 再 `toBeHidden()`」，新增断言动词 `absent`（`toHaveCount(0)`）；
* 契约 `rings/e2e/reference.md` §5.8 增「系统级套件另环」；新增项目侧 `product/e2e/system/` 样板（无环境 skip，不冒充通过）。

### 🧪 AC 文法扩容与解析器口径统一

* `_support/solution.py`：`requirements[].acs` 去掉旧正则副本，与 D 批 crosswalk 共用 `_AC_TOKEN_RE` 单源——`AC-V2-DP-01`（连字符前缀段 + 2 位序号）通过，`AC-SYNC-006` 等 3 位旧号继续可用，**4 位及以上仍判非法**；
* `_support/ac_crosswalk.py`：成员 PRD 域取 front matter 的 `domain_code`（`domain` 是域 slug，不是同一口径），无 `domain_code` 时回落 `domain`；冲突仍报 `member_domain_mismatch`，`detail.source` 标明取用字段；
* `scripts/atlas_apply_seal.py`：`--card` 按成员仓内相对路径解析；卡未声明 `atlas-acceptance` 时封条照签但打 `[WARN]`，不再静默签出空投影；
* `validators/validate_prd.py`：`prd/` 白名单只放行 `ac-crosswalk.md` / `ac-crosswalk-waivers.md`；`domain_code` 允许连字符段（`V2-DP`）；
* 发版门清障：`shared/gates.md` 与 `docs/map` 计数锚随实况回正；`rings/e2e/reference.md` 系统级套件条目去掉具体测试框架名。

---

## [v0.3.0-beta.1] - 2026-11-14

### 🔐 验收面：`SEAL_UPSTREAM_BIND_FROM` 落值 D 批首版 tag 日期（案 10 A / D-48）

* **常量武装**：`_support/solution.py` 的 `SEAL_UPSTREAM_BIND_FROM` 由 `None` 改为 `"2026-11-13"`（D 批首版 tag `v0.2.0-beta.34`，提交 `b529a55` 的 UTC 日期；§2.5 常量发版门）——`seal_upstream_unbound` 追溯窗口自该日起算 90 天，逾期未绑定由 WARN 转 FAIL（`frozen` 仍永久 WARN）。

### 🤖 巡检面：`families.py --json` 双轨批（`RFC-20261114-06`）

* **人读轨不动，尾部加机器段**：`duty-review/families.py` 新增 `--json`（扫描剥离旗标，`--json <path>` 与 `<path> --json` 皆通），输出 compact 单行 JSON（`ledger` / `cutoff` / `families[{family,count,exact,last_date,active,verdict,warns[]}]` / `warns`）；显式挑字段序列化（rows 内含 `ids` / `exact_ids` 两个 set，直接 `json.dumps` 必炸），不重复人读文本；台账缺 ⇒ 空族 + `cutoff=null`，不崩不编造。无旗标输出逐字节不变（实测同台账 sha256 一致）。
* **`duty_signals.sh` 两次调用**：`:30` 原行一字不动，其下加 marker `== bugs.md 族 JSON (机器段,供脚本取数) ==` + `--json` 调用；文件头自述改「人读为主，尾部机器段供脚本取数」。JSON 机器段实测 922 字节（≤1KB 增量线）。
* **钉与变异**：`tests/test_duty_bug_families.py` 19 → 22 条（同源逐字段对照 / warns 双轨等值 / no-flag 单源直通）；变异 MB24–MB26 四段协议。介质（`bugs.md` / `QUEUE.md`）不动——承 D154 拒 JSON/SQLite 搬介质，只加读取侧出口（D200）。

### 🤖 同步自动化：changelog 批次规则 + docs/map 计数锚刷新器（`RFC-20261114-04` 阶段 0/1/2a）

* **批次收口 changelog 规则**（`shared/closeout.md` §1 落档）：批次 = 未推送提交或 `--range`；只对**触装配面**的 feat/fix 要求两份 `[Unreleased]` 各 ≥1 行新增；docs / test / chore 豁免；
* **docs/map 计数锚刷新器**：`tests/refresh_count_anchors.py` 薄 CLI——缺省 dry-run，`--write` 写 `N 行` 锚 / index.md 实收快照 / html `N 行` 与 ×N 计数，写后同进程复跑三函数、余漂非零 exit 1；检测真源复用 `test_map_anchors` 四函数；
* **changelog_guard shadow 模式**：违规批次先照常放行、旁路留证（shadow 不阻断发版），积累实证后再转硬门。

### 🔧 修复：适配器扫描面两条（issue #64 / #65）

* **#64**：默认扫描面按 stack-profile `apps[]` 收窄，并输出排除计数；
* **#65**：非 UTF-8 源文件逐文件跳过并 WARN，不中断整次扫描。

### 🤝 协作方法面：`atlas-onegate` 入装配 + KICKOFF 协议档（`RFC-20261114-07` 落刀批）

* **`skills/atlas-onegate`**（随装配分发）：需求起手三件套 + 一次对齐门（零口令）、三类才问人（缺信息 / 缺权限 / 真取舍，其余假设推进留痕）、方案细节与代码 review 意见四分法处置、全档提案并行双评审（同一冻结输入 + 合流四规则）——用户不再做确认 / 评审接力的传话中枢；
* **`proposals/KICKOFF-requirement-protocol.md`**：协议正文（非 RFC 工作方法档）+ proposals/README 指针 + README「九、自带技能生态」第 5 节。

---

## [v0.2.0-beta.36] - 2026-11-14

### 📦 装配面：装配集摘除出厂测试目录 `tests/`（`RFC-20261114-01`）

* **四表同批摘除**：`install.py pkg_dirs` / `pkg_digest.ASSEMBLY_COVER_DIRS` / `package.json files` / `backflow.BACKFLOW_DIRS` 不再携带 `tests/`——出厂测试回归**源包验收面**，采纳仓不再为「没见过的疤痕」付全量出厂价（动机实证：采纳仓对齐门 9m22s + 7 failed 与采纳方无关的红）。新装配态下对齐测试门落 F53 三态 SKIP（文案出路修订：无跑齐义务 + 残留随更新移除）。
* **历史装配残留清理闸**：`.atlas/tests` 显式清理（MANIFEST 基线闸：纯出厂残留删、基线外/hash 不符拒绝 `--force` 越过）。
* **守恒钉**：新增 `tests/test_assembly_surface.py` 四表守恒钉 + `test_tools` F30 反向钉（cover ⊆ pkg_dirs ∪ {skills}）+ golden 重录（装配集四表一变即 `--record` 纪律）。

### 🔧 修复：playground 真跑门不可用（issue #63）

* **对齐测试门在装配副本恒红的真根因**：`tests/test_atlas_solution.py` 的 3 条 B-0 安装器集成测试（V-06 拒升 / `main()` 写前拒 / `package.json` 落点）直接引用源包根的 `install.py`，漏挂装配态守卫 ⇒ 装配副本里 `FileNotFoundError` 恒红——即使时间无限，装配态对齐门也过不去。补挂同文件既有先例的 `skipif`（源包态照跑、装配态如实 SKIP），双侧实测（源包 3 passed / 装配 3 skipped）。
* **超时静默截断改为可诊断**：`atlas_check.run()` 超时不再只回 `"TIMEOUT"`，回传已捕获的部分输出与预算值；对齐门超时行专有文案 = 预算值 + 实跑秒数 + 最后进度行。判据不变（超时依旧 FAIL 进 failures），钉 = `test_factory_timeout_row_is_diagnosable`（M-63a/M-63b）。
* **对齐门预算提值 900s → 1800s**（判据面变更，随方案上报待追认）：装配副本全量出厂测试实测 535s（静默）/ 681s（1 并行会话负载）/ 发版日 ~3× 推算 ~1600s，900s 余量仅 1.68× 即 issue #63 撞顶形态；`FACTORY_TIMEOUT_S` 常量化。结构性出路（按文件分片）另案 RFC。
* **真跑回归外层预算 900s → 2400s**：旧外层小于门内预算——负载日对齐门装不进 900s 时外层先杀，是 issue #63「900s 无输出不退出」的第二层根因（真跑门未触达的直接原因）。外层必须 ≥ 门内上限 + E2E 段。
* **fixture 注红批 trace 断言跟进 D194 落点**：D194（beta.35）把运行产物移出仓（`/tmp/atlas-e2e/<basename>/`：`current/` 为运行目录、失败构件由 config 的 global teardown 归档 `evidence/`），fixture 仍断言仓内 `runs/.atlas-run` ⇒ 恒空——beta.35 发版全量回归排除 playground，这层咬合迟到一批，issue #63 复跑咬出。断言改指 D194 落点并带注红时间窗（防同名仓历史证据喂出假绿）。
* **实测定标**（2026-11-13，装配副本 76 文件 / 1750 项）：串行全量 535s（3 failed / 1686 passed / 61 skipped——3 失败即上述漏守卫）；单文件耗时分布前二 = `test_apply_record` 245.7s（76 测试 × 嵌套 git init/commit 子进程密集）/ `test_atlas_solution` 111.5s，前 10 文件占 78%。

## [v0.2.0-beta.35] - 2026-11-13

### 🧪 E2E 环：`read` 运行时取数原语 + 存在类数据纪律（D191）

* **`read` 动词**：`read <testid>[N] -> <名>`（渲染后可见文案 trim）/ `read <testid>[N] <attr> -> <名>`（属性）。值段 `$<名>` 引用（fill/type 值与 text/contains/value/attr 期望值；成对双引号承载含空格值）；变量用例级、先读后用、不得重复定义；含变量断言不参与零步基线。动机：存在类数据（预期命中/操作已存在记录的目标值）此前只能编造生成期字面量，换环境必挂且 fill 回读恒真假绿（现场：某跨网同步记录页 007 编造 24 位编号 6s 假绿通过）。
* **§5.7 存在类/输入类二分（硬）**：输入类值字面量合法；存在类值禁止编造——合法来源三分 = 运行时 `read` / `seed:` / `mock:` fixture，皆不可行 ⇒ 回 prd 环重敲 AC。
* **§5.6 R11 同控件回读禁令（机器门）**：非豁免前缀的 `value X v`，X 曾被同值 fill/type 且其间无 refresh/goto ⇒ 文本期 FAIL；空值豁免（清空语义）。校验器四新门：`read 语法合法` / `read 变量先读后用` / `同控件回读禁令`（FAIL）+ `存在类锚定提示`（同一 ≥12 位数字字面量同现 step 与 expected ⇒ WARN，走 D10）。§12 D1/D10 补判例。生成物对无 `read`/引号/`$` 的存量分片逐字节零变化。

### 🧪 E2E 环：`send` 请求动作与变量插值（D199）

* **`send` 动词**：发请求并捕获响应标量供后续步骤引用；变量插值扩展到 testid / api·send 路径 / 请求体，未捕获的字段引用在生成期报错。

### 🖥️ 评审控制台：持窗收窗时点唯一化 + 视口/配色声明式（D126 / D188 / D190）

* **起跑下一条前收掉旧保留窗口**：跑完与超时仍绝不自动关，唯一自动结束时点 = 下一条起跑；成员仓分组只渲染头部摘要（名 / 计数 / 评审四态 / 状态），不展开成员用例。
* **`e2e.viewport` / `e2e.color_scheme`**：声明式落到 `use.viewport` / `use.colorScheme`，非法值生成期报错；`validate_stack_profile` 同步形态门。

### 🔐 E2E 登录态：执行前预检 + 一次性登录入口（`RFC-20261112-01`）

* **`atlas e2e login`**：打开完整靶场地址 → 人工登录 → probe 判定 → 原子落盘 state / meta（`0600`，meta 只存哈希与指纹）；只在 `app_login.mode: real` 可用，probe 不过不写盘、不覆盖旧 state。
* **执行前预检**：按 fabricated / imported / real / empty 分治过期信号（JWT `exp` / `meta.expires_at` / cookie `expires`），无法判定即 fail-closed。

### 🔧 修复

* **评审新鲜度改绑用例内容指纹**（D198）：`fp.case` = 真相源 `atlas-case` 块归一化哈希；spec 重生成、`.atlas` 重放、共享/应用代码变化不再作废已审，只有步骤/断言/选择器等内容真变才 `stale`。
* **控制台运行目录移出仓库**（D194）：`.atlas-run/` 不再参与脚本指纹，运行产物不污染评测面。

---

## [v0.2.0-beta.34] - 2026-11-13


### 🚦 验收资产契约 C 批（封条与任务卡门，`RFC-20261111-03`）

* **`atlas-acceptance:` 专用验收行**：任务卡投影只认专用行（围栏块 / HTML 注释内不计、不认裸 AC token）；`validate_task_card` 纳入 `atlas_check.VALIDATORS`（K-01…K-22）。
* **封条归父仓**（`atlas apply seal`）：`card_untracked` 无宽限 FAIL（成员卡跟踪为严格态硬前置）；`card_absent` = 封条 task.path 在 active 与 `archive/*/<ID>/` 双查双缺 FAIL（本地 `--allow-card-absent` 才 WARN）；归档后封条不动。
* **任务卡 Confirmed 表证据状态列**：`prd_schema: 2` 立即要求（缺列 / `verified` 无证据指针 / `assumed` 无默认值来源各成码）；`1` 缓冲至 `2027-06-30`（含前 WARN）、`2027-07-01` 起 FAIL。
* **`atlas solution task acceptance --backfill`**：从验收指针回填专用行；拒绝覆盖已有验收行（K-11），dry-run 零写。

### 🚦 验收资产契约 D 批（crosswalk 与契约 AC 门，`RFC-20261111-03`）

* **crosswalk 六列对账**：`_support/ac_crosswalk.py` 独立解析器（纯函数 `parse_crosswalk` + findings 入口），C-01…C-11；`check_solution` 与 `validate_ac_alignment` 双接线；坏行闭集 `header_missing / column_count / ac_format / prd_path / member_field_empty`。
* **豁免资产**：`<assets_root>/prd/ac-crosswalk-waivers.md` + `waiver_baseline_digest` 首锁不可变；`crosswalk_orphan_member_ac` 默认不报（C-10）——**#51 双向对账只落单向，成员 AC → 方案 AC 默认无人判**（§9 留拍板）。
* **封条 upstream[] role→path 固定绑定**：manifest / prd-global / prd-domain / ac-crosswalk / e2e-index / e2e-case / stack-profile，全在父仓可解析；`seal_upstream_unbound` WARN→FAIL 窗口由 `SEAL_UPSTREAM_BIND_FROM` 控制（C 批落 `None` = 追溯窗口未启动，D 批首 tag 发版按 §2.5 常量发版门落 UTC 日期）；frozen 封条永久 WARN 不升级。
* **历史防篡改**：`moved_to` 与 `reanchor` 同封条互斥（写侧拒 + 读侧 FAIL）；`retired` 锚 `epoch_origin` 固化不重指；`epoch_origin_history` append-only 校验（堵删项洗掉重指痕迹）；单提交仓 TOFU。
* **续签链复算**：`renewal_seq` + `previous_seal_sha256/commit`；普通续签复算 case / link 变化，缺对应 reason ⇒ `seal_renewal_reason_missing`（T-08/T-09/T-12），写了无变化 ⇒ `seal_renewal_reason_superfluous`。

### 🚦 #59 定义源契约收尾（`RFC-20261111-03`）

* **命令面输出契约**：`lock --update` 打印 old→new（path / prd_version / prd_date / sha256[:8]，路径或版本变化加印 REVIEW-ID）；`check` 每次输出「定义源: …」行。
* **写侧拒绝静默替换**：同版本换内容（D-03）/ 换路径无评审（D-04）/ 抬版本无评审（D-30）一律拒签。
* **`definition_commit_pending`**：首刷前 `commit: null` 仅 WARN；锁历史任一版本出现过非 null 后，null ⇒ `definition_commit_unverifiable` FAIL；`--allow-unverifiable-chain` 只降「对象本地缺失」一支。
* **R2 口径**：机器只承诺「变更可见 + 不可静默替换」；同域副本抬版本洗白不设机器防承诺，人审 PRD diff 兜底（残余边界实录见 `duty-review/bugs.md` #59 追踪口子）。

### 🔧 修复（随本批发版清偿）

* **docs/map 计数与锚同步**：VALIDATORS 10→12、出厂测试 62→74、`atlas_check.py` 1052→1058 行、`main()` :966、内核 17 件、门行表行号校准；**origin 既有计数红回正**（`test_validators.py` 201→194 条 AST 实收、DESIGN.md 12 器清单）。
* **i3-reachable 同秒竞态**：手工写锁固定旧 `locked_at`，整文件语境必现的「锁逐字节相同 ⇒ commit 无差异 exit 1」拆雷。
* **门册三修**：发版门行 `pytest.skip` 框架名违规改写；E2E 真跑行回长即拆（撤下无提交树锚点的 D198 子句，D198 条款待其落地批自行入册）；duty 基线自感知族最近日期复冻（11-11，出库归纳行带日期）。

---

## [v0.2.0-beta.33] - 2026-11-10

### 🧭 多仓方案层 E2E：父仓只读聚合视图（二期，RFC-20261108-02）

* **只读聚合视图**：`atlas solution e2e status [--requirement <id>] [--json] [--snapshot]` 输出「父仓跨仓用例 + 成员本地 E2E 摘要」（`--json` 带 `kind: solution-e2e-readonly-view` / `readonly: true`）；不调执行器、不写成员 `e2e-index.md` / `cases/` / `events.jsonl`，重算结果只留在内存与 `--json` 输出。
* **成员根重算**：成员用例的 `review_state` 用成员自己的根（`repo_provenance(member)` + `review_fingerprint(member)`）计算，禁止用父仓根判成员 current；父仓用例用父仓根 + `solution_root=True`（无 run-time `prov` ⇒ `stale`），单仓控制台的既有分支不变（无 prov ⇒ `legacy`）。
* **verdict 合成**：`FAIL > BLOCKED > INCOMPLETE > PASS`——全部选中用例 green 且 `review_state=fresh` 才 PASS；`覆盖就绪` 域仍有零挂靠 AC ⇒ INCOMPLETE；成员 `no_local_e2e` 合法不判红，`index_invalid` / `missing` 进视图告警并计入 `blocked_by_members`。
* **唯一写动作 `--snapshot`**：只落 `<assets_root>/e2e/reviews/aggregate/<日期>-<REQ|ALL>.json`（`reviews` 保留名 `aggregate`），文件头声明「非成员状态第二份账本」。

### 🖥️ 成员控制台：父仓一键拉起与成员命名空间

* **自动拉起成员控制台**：solution 根启动后按「父仓端口 + 1 + 清单序号」为每个成员拉起控制台；已有响应则复用（退出不回收），端口被其他进程占用则跳过并披露原因、不抢占，10s 未就绪如实报失败并附日志尾部；正常退出 / Ctrl-C / SIGTERM 只回收自己拉起的子进程，`--no-spawn` 回到手动模式。不新增 HTTP 路由，父仓仍不接管执行与回写。
* **无本地索引的成员**：成员状态非 `ok`（如 `no_local_e2e`）时不拉起控制台、不渲染入口链接 / PID / 端口 / 日志路径，保留该成员行并标注「无本地 E2E 索引（<成员状态>），未启动控制台」；端口推导不变。
* **草稿键命名空间**：控制台草稿键加成员前缀，避免多成员页签间互相覆盖；顺带修掉成员名与相对路径相同时的重复渲染。

### 📋 台账

* `duty-review/bugs.md` #56 状态收口为 `已出库`（装配副本判据⑧修复已随 beta.32 出库，采纳仓复验通过）。

## [v0.2.0-beta.32] - 2026-11-08

### 🧭 多仓方案层 E2E：父仓持跨仓 E2E（一期，RFC-20261108-02）

* **新增 CLI**：`atlas solution e2e init|status|verify`——`init` 幂等补父仓 `e2e-index.md` 骨架（`solution-flow` 虚拟页写 `未实现` + `覆盖就绪: 否`，反向视图行留空单元格）；`status` 只读输出选择器命中数 / `BLOCKED` / `N/A` 与退出码；`verify` 只跑父仓 E2E 专项检查，FAIL 退出 1。
* **清单选择器**：`requirements[].case_ids` 是父仓跨仓用例唯一真相；仅单成员需求允许 `cross_repo_e2e: none`，同一 `requirement.id` 出现 ≥2 个成员行时必须给 `case_ids`，缺失或写 `none` ⇒ `atlas solution check` FAIL；`case_ids` 为空 ⇒ 运行期 `BLOCKED`，不退化成「跑全部」或 PASS。
* **父仓校验分支**：`validate_e2e_index` 父仓模式校验 `关联AC` 命中 `solution-prd.md` 定义行、索引 `需求` 列与清单一致，并输出孤儿用例审计（WARN）；`validate_testids` 在 solution 根判 N/A，不把成员合并成单站点扫描。
* **控制台 provenance**：父仓账本按成员根记录 provenance / 指纹，评审新鲜度按父仓模式分支——无 run-time `prov` ⇒ `stale`，单仓模式保持 `legacy`；`reviewed.pass` 绑定最近一次 run 的 `prov` / `run_id`，重签不重跑仍为 `stale`。
* **判据⑧副本态**：`.atlas/tests` 对齐测试改用装配戳（`VERSION` / `MANIFEST.json`）识别装配副本，副本态判 N/A，不再因根 `skills/` 缺失 fail-closed 判整门 FAIL（#56）。
* **边界**：一期只支持经统一入口网关的同源跨仓流；成员本地 E2E 不迁移、不接管；只读聚合视图属二期（未放行）。

### 🧭 实现期纪律、收口分档与 SKILL 体积预算（RFC-20261107-01 / D185 / D186 / D187）

* **新增 · 实现期纪律**：`shared/global-rules.md` §18——实现期新假设落 Trellis 任务 Plan / Design，不另建台账；命中用户确认门四条签名动作即停并取确认；假设会改变 AC / 范围 / 用户可见行为 ⇒ 回流 PRD 决策，不在实现期就地改口径。
* **收口步骤 4 分 A/B 档**：bug fix 仍走原 7 个检查点（逐字不变）；实现类任务（feature / refactor）走 B 档 4 项——可追溯性、纯空白证据命令、纯后端验证命令、测试反模式，**只作证据观察、不判分、无退出码**。触发表新增「实现类任务」行，标注为语义触发行、不自动派生。
* **新增 · SKILL.md 体积判据⑧**：`skills/*/SKILL.md` 字符数须 < 20,000（预算常量写在测试侧）；超限即 FAIL 并列出超限文件与字符数。
* **PRD 术语表新增第四列「禁用别名」**：模板表头 / 分隔 / 占位同批四列；旧三列仍合法、存量项目不迁移，不新增校验判据。
* **定位表述收紧**：分清「不写业务代码」与「实现期设纪律」——`docs/design/overview.md`、`shared/independent-review.md`、`shared/single-source.md`、`shared/layout.md`、`shared/closeout.md` 同步；`README.md` 原句保留。
* **行为不变项**：未新增校验器，未改 `validate_prd.py`，未新增机器门（判据⑧除外）；实现期纪律为纪律面，无机器判据。

## [v0.2.0-beta.31] - 2026-11-07

### 🔒 solution：锁即可复现 pin + `check --strict` CI 门禁（RFC-20261104-02 增量）

* **Phase 1 既有能力（2026-11-04/05，非本次变更）**：`atlas solution init|adopt|status|check|lock`（仅 `federated`）与 `atlas solution task`——父级只读整合成员仓，外加窄写成员任务卡；成员目录保持 untracked、不被 ignore。
* **新增 · 成员 `url`**：清单可声明 `members[].url`；只接受 `http/https/ssh/git/file` 或 `user@host:path`，http(s) userinfo、密码、token/签名查询参数一律拒绝写入清单与锁。
* **新增 · 锁作为可对账 pin**：锁须被父仓 Git 跟踪且与父仓 `HEAD` 一致，`url` / `path` 须与清单一致；`lock --update` 在 detached HEAD 下拒绝写入 `branch: "HEAD"`。
* **新增 · `solution diff`**：只读对账，按成员输出自锁以来的 commit / diffstat、已暂存 / 未暂存 / 工作区改动；锁中 commit 不在本地时提示先 fetch。
* **新增 · `check --strict`**：锁缺失 / 未被父仓跟踪 / 与 `HEAD` 不一致 / 锁↔清单 `url`·`path` 不一致 / 成员 dirty 或无法判断 / 缺 URL / 成员·契约漂移 ⇒ `FAIL`，`overall=FAIL` 时 exit 1；默认 `check` 仍为 WARN。
* **加固 · 已跟踪路径 / gitlink 硬拒绝**：`init` / `adopt` 写清单前检查 `git ls-files -s`，成员路径已被父仓跟踪（含 mode `160000`）直接拒绝，并给出 `git rm --cached` / `.gitmodules` 修复指引。
* **加固 · 嵌套 ignore 与 symlink 逃逸**：`.gitignore` / `.ignore` / `.rgignore` 沿成员路径逐级检测；成员 symlink 指向根外时契约哈希返回 `missing`，不读取根外文件。
* **CI 还原口径**：父仓只存清单与锁；CI 按锁逐成员 clone + checkout 后执行 `atlas solution check --strict`，不提供自动还原命令。可直接复制的命令样例见 `shared/solution.md` §5.1。
* **风险**：成员目录是 untracked；在 solution 根执行 `git clean -ffdx` 会删除整个成员工作区及未提交改动。

### 🧭 solution 分期口径统一与 README 多仓场景

* **口径**：`shared/solution.md`、`shared/layout.md`、`docs/guide/quick-start.md` 拆清 `unified` 与成员代码提交属 Phase 2、`import`/`export` 属 Phase 3、多 host / `targets[]` / 跨仓图谱等属 Phase 4 可选增强，不再写成「Phase 2/3」区间；`shared/solution.md` 补「Phase 2 交付后绿地项目恢复默认 `unified`」。
* **RFC 勘误**：RFC-20261104-02 在 Phase 1「无语义硬门」后加状态注记，说明 `check --strict` 是 opt-in 的结构/可复现门、默认仍 WARN、不判语义兼容。
* **README**：新增「场景 E：多个独立子仓（solution）」——父级一次 `init` 只建清单、锁与骨架；父仓 `git diff` 看不到成员内容，改用 `atlas solution diff`；CI 按锁 clone + checkout 后跑 `check --strict`；`unified` 属 Phase 2；`git clean -ffdx` 风险提示。

## [v0.2.0-beta.30] - 2026-11-06

### 🧭 E2E 覆盖维度生成纪律三件套（RFC-20261106-01）

* **契约**：`rings/e2e/reference.md` §6.1 新增「逐维自检」生成提示（C01–C14 逐维自答表，命中落用例；「界面不可表达 ⇒ 记缺口」唯一落点 = 域级 PRD §六 Assumptions & Defaults，禁挂「不可验 AC 清单」）与「数据构造」提示（C03/C12 生成期给具体值，料不足先回 prd 环补六件套、不得自造文案）；`apply/reference.md` §5 新增「PRD AC 表第 4 列默认声明」流程义务（表头不符逐字判据须同批校正；服务端维度分流后端列 D153；adopt 开户轮豁免；只及本次受影响行、不溯及存量）。
* **定位**：全部提示级 / 流程级——零新门、零新字段、零校验器改动；`gen_e2e_scripts.py` 不动，生成物逐字节零变化承诺保持；对账仍由既有「AC × 覆盖维度」门（WARN）承担，WARN→FAIL 棘轮与「四类义务回归」待试跑项目四判据实测后另案（设计决策 D184）。
* **测试**：新增 `tests/test_coverage_dim_prompt_anchors.py` 三条文本锚钉（§6.1 自检块维度记号集合 == §5.2 现解析闭集【等值断言】/ 数据构造块在位 / apply 块结构前缀）；计数面随实况刷新（`shared/gates.md`、`docs/map/` 三处 56→57、328→331）。
* **首轮实测与升级出口区隔**：试跑仓四判据首跑（D184 首次真实咬合）——声明率 100% / 对账门 N/A→PASS / 抽检三行吻合 / 类型分布未移动（根因 = 表达边界：C03 值域撞 R9 恒真、`unchanged:` 需提交性动作 ⇒ 记缺口落域级 PRD §六，不硬造）；RFC §4 补「记缺口维度不计入缺口计数」区隔，词汇边界挂观察室（触发 = 第二个真实消费面）。

## [v0.2.0-beta.29] - 2026-11-05

### 🧭 多仓 solution 层 Phase 1（federated，RFC-20261104-02）

* **新增**：`atlas solution init|adopt|status|check|lock`（`_support/solution.py` + `scripts/atlas_solution.py`）——父级 meta git 仓只跟踪 Atlas 资产、清单、锁与父级 PRD，成员仓保持独立。Phase 1 只交付 `federated`；`unified` 与 `solution commit` 显式回绝并指向 Phase 2。
* **底座硬约束**（实测得出，已写进契约）：成员目录必须 untracked 且不被任何 ignore 规则命中——`.gitignore` 会同时盲掉宿主内容搜索与代码图谱；`status.showUntrackedFiles=no` 会盲掉所有 status 消费者。守卫覆盖 ignore 四栈 / gitlink（mode `160000`）/ 非 git 成员 / 清单路径逃逸，Phase 1 一律 WARN，不新增语义硬门。
* **契约/文档**：`shared/solution.md`、`shared/layout.md` §5、`shared/gates.md` solution 行、`templates/atlas.solution.yaml`、`docs/guide/quick-start.md`。
* **装配**：`install.py` 新增 `--no-trellis`（solution init 不再触发交互式 trellis 初始化、不写 `.trellis` 骨架）；`bin/atlas.js` 接 `solution` 子命令并透传包根。
* **E2E 控制台**：脏检查与应用指纹认得成员（`git status --porcelain -z --untracked-files=all`，只过滤 untracked 成员路径，指纹加 `member/` 前缀）；非 git 仓与成员外目录显式降级。
* **测试**：`tests/test_atlas_solution.py` 24 条、`tests/test_solution_guards.py` 11 条、`tests/test_solution_e2e_console.py` 5 条。

### 🧭 solution task：父级需求派发成员任务卡（RFC-20261105-02）

* **新增**：`atlas solution task <需求ID> [--dry-run|--apply] [--resume] [--update] [--members a,b]`（`_support/solution_task.py`）——读 solution 清单与父级 PRD 的 `requirements[].scope`，逐成员调用成员仓的 `task.py create --no-start --meta solution/requirement/member`，再写任务目录下的 `solution.md` 与 `add-context implement|check`。缺省只预演、不写盘；建卡后不领取、不改代码、不提交；部分失败即停并逐条报告。
* **判据**：AC 定义前置检查、成员 `task.py` 能力探测、跨日 slug 撞名检测、归档目录布局兼容、精选上下文缺失时 `--resume` 修复并 WARN；指派人依次取需求声明 → 环境变量 → 成员 `.trellis/.developer` → 主 worktree。
* **测试**：`tests/test_solution_task.py` 16 条（内嵌 fake `task.py` 复刻真实 CLI 语义）；另在真实 Trellis 副本跑通 create / meta / no-start / add-context / start / archive 全链，经 `ATLAS_REAL_TRELLIS_TASK` 门控。

### 🧭 E2E 运行证据三点归档（RFC-20261104-01 S1）

* **新增**：`_support/evidence_archive.py` 共享内核——起跑前 / 每个失败或超时 / 收跑后三点归档；manifest 按内容 sha256 去重、进程锁、独占目录、符号链接越界拒绝、归档失败只 WARN 不抛。消费者：`e2e_console.py`（`_kill` 改 SIGTERM → grace → SIGKILL）、`atlas_verify.py`（pre-run 与 fail 两处，报告带 `evidence_archive`）、`gen_e2e_scripts.py`（发射 `globalTeardown` 接线 + 逐用例 trace 策略清单 + 根 `.gitignore` 忽略行）。
* **修**：`globalTeardown` 零模块加载副作用、全部工作收进单个 try/catch、失败只写一行 `ATLAS-EVIDENCE` WARN 且不改判运行结果；发射物 `execFileSync` 加 timeout（缺省 120s，非法值/0 回退缺省，`ATLAS_EVIDENCE_TIMEOUT_MS` 可覆盖）兜断挂死；`stdio` 改 `pipe` 让子进程 stderr 可见（缺 python 的解释不再静默）。
* **launcher**：`run_python.js` 在 ESM 宿主（`"type": "module"`）下经 dynamic import 运行。
* **测试**：内容钉 + 行为钉（缺 python ⇒ exit 0 带 WARN / 子进程 exit 1 ⇒ WARN 带 stderr 末行 / 挂死 ⇒ timeout 兜断且 rc 0 / 非法值回退仍归档）；变异 M191 摘 try/catch ⇒ 行为钉红。
* **口径同步**：共享内核 11→12、install 自检 65→66、`docs/map` 计数与 `rings/e2e/reference.md` 归档点。

### 🧭 E2E 索引表头采信收紧 + 未采信逐表诊断（RFC-20261103-08 / RFC-20261105-01，D156）

* **修**：AC×覆盖维度列按表头名 `适用覆盖维度` 定位（不再按第四格位置），错表头不会被静默读成声明（变异 M174）；`collect_e2e_declared_dims` 要求前三列固定为 `AC ID / 场景 / 回指规则`（第二列允许 `场景（Given / When / Then）` 括注），坏表整表 N/A 且不抹掉同文件好表；`场景数量 / 场景说明` 这类以「场景」开头的异义列不再被采信；`_script_inventory()` 单源化，`scripts_hash` 与 `script_file_map` 共用同一白名单（M175），运行产物不再进 `scripts_hash`（缺陷 #31 指纹假漂移）。
* **新增**：`collect_unaccepted_dim_tables` 与 `declared_ac_dims` 同遍扫描、互不依赖，逐表点名未采信表（文件 / 列 / 表头 / 原因），诊断在 PASS / WARN / N/A 三出口共用同一 note——合法好表不再压掉同文件坏表的告警。
* **文档**：`templates/` 与 `docs/` 三处半句补「未采信表诊断」，级别不变只加 detail；写明前三列固定是语义与次序固定、非逐字固定。
* **测试**：`tests/test_validators.py` 计数 183→184→185→187（主钉 + 对偶钉 + 前缀两形态 + `atlas-prepare` key 形态钉）；变异 M188/M189/M190 的注入面与留证如实登记（M190 实测只咬收集器守卫行，另两面属设计约束，不宣称已验证）。

### 🧭 评审闭包：连续 carried 缺前提只 WARN + Major 需可触发路径（RFC-20261104-01 S2/S4）

* `review_closure.py`：上一轮取 events 中 `< latest` 且 `kind=="check"` 的最大轮号（不再用跨轮去重的 `prior_round`）；轮差 1 且两轮均 open ⇒ 最新轮须带 `premise` + `discriminating_check{command, expected_if_false}`，缺失进 `premise_required` + warnings，退出码仍 0、不进 `atlas_check`；同轮重复只在本轮内去重、等级取最严档；上一轮已 resolves 关闭后重开不算连续。
* `review_policy.py`：可选 `premise` / `discriminating_check` 形状校验（形状面 exit 2）。
* 契约：`shared/independent-review.md` §10.4 要求 Major 写触发条件与已检查的上游守卫，给不出可触发路径的候选直接丢弃（不降级为 Minor）；§10.5 与 `templates/reviews/README` 同步该纪律。
* **测试**：`tests/test_review_closure.py` +10、`tests/test_review_report.py` +1；变异 M176/M176b 四段协议已过（报告不入库）。

### 🧭 消融普查与研究留档

* P6 全门册 LOGO 消融普查：10 个校验器各摘一轮、全程逐字节还原、0 轮异常退出，含盘点 / 签名矩阵 / 成本份额 / 语料矩阵 / 缺口清单与复算声明（覆盖率 10/17，文档口径 10/34）。
* 消融扩批：7 行 inline 记录 + 语料矩阵。
* 提案对账：批量回填已落地 RFC 的状态与主键（20261015 / 1016 / 1017 / 1026 / 1101 / 1103 系列）、D156 单案签字口径、执行层边界（P1-3）、REVIEW-20261104-01/-02 的评审应修收口；QUEUE 机器状态行刷新与 2026-11-03 巡检记录。

## [v0.2.0-beta.28] - 2026-11-03

### 🧭 E2E 就绪触发段（RFC-20261103-07）

* **新增**：`patches/workflow-e2e-trigger/` 补丁族 + `scripts/e2e_trigger.py`——在 Phase 2 最后一轮质量检查之前挂入 E2E 触发段：只做就绪归因并委托既有执行器（`atlas_verify`），不生成脚本、不启动控制台；`atlas_check` 的 E2E 行新增机读 `skip_reason`（五态），人读 detail 与 SKIP 判定不变。
* **契约/文档**：`apply/reference.md`、`rings/e2e/reference.md`、`shared/gates.md`、`docs/map` 同步。
* **测试**：`tests/test_e2e_trigger.py`、`tests/test_atlas_check_e2e_skip.py`。

### 🧭 Windows CI 首跑修复 + 文档校准

* **CI**：`windows` 的 CLI exit-code smoke 改为捕获 rc（GitHub bash 的 `-eo pipefail` 会先中断步骤）；job 级加 `PYTHONUTF8=1`（Windows 的 Python 默认 cp1252 解码 node 的 UTF-8 中文输出会崩）；`windows-native` 改为断言全新脚手架的 `check --fast` **fail-closed exit 1**，并用 resolver 确定性断言替换不可靠的 PATH 影子探针。
* **文档**：RFC-20261103-04 §4.3 真机清单修正（控制字符 / `check --fast` 期望 / CI 描述漂移）；`docs/map` 计数与快照同步。

## [v0.2.0-beta.27] - 2026-11-03
### 🧭 atlas eval 跑分器（RFC-20261103-06）

* **新增**：`atlas eval run/gate`——同一组 case、base/candidate 两 commit 的 `git worktree --detach` 对照跑分，出机读 ledger；case 命令 `shlex`+`shell=False`（与 ablation 同口径）+ 逐 case timeout；worktree 默认清理、`--keep-worktrees` 留现场；同 sha 拒绝。
* **判据**：回归门只判三条——pass→fail（error/timeout 视 fail 侧）、锚缺失（不静默 SKIP）、gate_green 下降（解析不到 ok/PASS ⇒ null+WARN 跳过）；fail2fail 只 WARN；锚缺失 case 不参与 pass/fail 分类。**不宣称净收益/反事实**；ledger 继承「单项目单环境、不可外推」腿注。
* **case 源**：注册表只存稳定锚（`DESIGN.md` D 行片段 / pytest 节点）；`bugs.md` 出库即删，不作 case 源。门登记 `shared/gates.md` 2.1（独立 CLI，不进 atlas_check）。
* **测试**：新增 `tests/test_atlas_eval.py` 18 条；变异 M171（摘 pass→fail）/ M172（摘锚缺失）四段协议各红、逐字节还原。
* **评审修后（2026-11-03，tech-proposal-reviewer「修后落地」）**：B1 锚收集只按退出码判（节点名含 error 不再被子串误杀，M173）；M1 `--retries` 节拍类复跑确认；M2 `anchor_ok_base` + 新增即红 `new_red` ⇒ FAIL（不再落 f2f-WARN）；M3 worktree 部分失败回滚 + run 前 prune + `--worktree-root`；M5 净贡献措辞 / `--baseline` 幽灵 / 两段 §4.5 合并 / 样例注册表；m4–m8 同批。测试 10 → 18。

### 🧭 实例⑤审查一键编排（RFC-20261103-05）

* **新增**：`atlas review --unit <需求ID> --from <ref> --to <ref>` 把 closeout 步骤 10 的 6 步收成一个入口：inputs（可选）→ 指针化 background → preview 取 N → CLI review → scope manifest（coverage.completed / `--reviewed-files`）→ converter → validator（带 `--scope-manifest`）→ closure。只编排不重写判据；子步失败按原退出码透传；`--dry-run` 只读预览；`--cli` 可覆盖 `impl_review.cli`。
* **契约/模板**：`shared/stack-profile.md` §2 新增 `impl_review: {cli, llm}`；`templates/stack-profile.yaml` 增注释块；`_support/stack_profile.py` 解析该段；`shared/closeout.md` 步骤 10 增「可用 atlas review」一句（判据正文不复制）。
* **测试**：新增 `tests/test_atlas_review.py` 13 条（全链 v4 / dry-run 不写盘 / preview 与 review 失败透传 / `llm` 缺 SKIP / `--cli` 覆盖 / delta flags / inputs 失败只 WARN / 指针化 background / **真 CLI flag 形态锁**）；变异 M169（validator 漏带 scope manifest）/ M170（preview N 解析删掉）四段协议已咬合（各红、逐字节还原）。`shared/gates.md` 实例⑤行补一键入口。

### 🧭 评审范围内容封口 + apply 基线（RFC-20261103-01）

* **新增**：`scripts/review_scope.py` + `_support/review_scope_core.py`——对 CLI 实审集生成内容清单（`{path, sha256, status, size}` + 根 `scope_sha256`），支持 `manifest` / `verify` / `baseline` / `baseline-check`；只覆盖实审集（不收全工作区），改一字节/删除必红，只改 mtime 不误伤，绝对路径/`..`/符号链接/目录/缺失文件 exit 2，大文件退 `size_mtime` 并显式标注。
* **接线**：`review.json` 升 schema v4（`review_scope` 字段；v3 及以下不要求，存量不回扫）；`cli_review_convert.py` 增 `--scope-manifest`（v4 必须，manifest 文件集/内部摘要/stale 内容三面拒产）与 `--accept-scope-drift --accept-by --accept-reason --user-confirmed`（写 `review_scope_drift`，标记 `reviewed=false`）；`validate_review_report.py` 增 `--scope-manifest`（只对**本轮新产出报告**复算；旧轮不带 ⇒ WARN）；`review_closure.py` 增跨轮 `scope_drift` 观察（prior 实审文件变了且未纳入最新实审集 ⇒ WARN，签字确认 ⇒ `scope_drift_accepted`）。
* **apply 基线**：`review_scope.py baseline` 记录 apply 起始既有 dirty 集到 `.atlas/runs/<unit>/apply-baseline.json`；`baseline-check` 未变化自动排除、与本次改动重叠才 WARN（只告警不阻断，尊重 Trellis 边界）。
* **测试**：新增 `tests/test_review_scope.py` 9 条；`tests/test_review_report.py` 45 → 51、`tests/test_cli_review_convert.py` 51 → 59、`tests/test_review_closure.py` 42 → 46；变异 M165（校验器复算）/ M166（manifest 文件集对账）/ M167（闭包漂移检测）/ M168（baseline overlap）四段协议待回填。`shared/gates.md` 新增登记行；契约 §3/§11、`docs/concepts/review.md`、`shared/closeout.md` 步骤 10、`docs/map` 计数同步。


### 🧭 证据面 ⇄ 判分面 + 门登记表瘦身（RFC-20261103-02 / -03）

* **契约（新增）**：`shared/global-rules.md` §17「证据面 ⇄ 判分面（硬）」——证据载体（失败回放 / 截图）与判分载体（含通过结论与期望值的文件）必须可区分且有清单；面向改进 / 诊断 / 执行的消费者只读证据面。**纪律面、无机器门**，升格条件 = 第一个此类消费者出现，或运行目录出现清单外第三类载体。`rings/e2e/reference.md` §7.1 补 `.atlas-run/` 二分表（证据面 = `trace.zip` / `test-failed-*.png` / `*.webm`；判分面 = `results.json` / `.last-run.json`），`shared/single-source.md` 登记为唯一清单；`proposals/BACKLOG-execution-layer.md` §5 记判分载体物理落点待定界。
* **契约（瘦身）**：`shared/gates.md` `E2E 真跑` 行 11,696 → 1,597 字符——判据格前 914 字节与基线逐字节一致（含原尾随空格），历轮咬合流水归 `DESIGN.md` D 行，控制台 / 生成器侧判据指针化到 `rings/e2e/reference.md` §5.5 §7.1 §10 与 D110–D174。同批修 3 处格内游离竖线（`validate_stack_profile` / `cli_review_convert` / `atlas_eval`），全表 53 行均可按未转义 `|` 稳定切成 6 格。`shared/global-rules.md` §13 补「门登记表同口径」：登记行只写判据 + 等级 + 一行锚，流水不进表。
* **测试**：新增 `tests/test_gate_registry.py` 3 钉（`E2E 真跑` 行 ≤1,600 且唯一 / 全行恰 6 格 / 无空格格）+ 登记行解析函数；`tests/test_duty_bug_families.py` 基线复冻到 2026-11-03（#31 成为首条带 `〔…〕` 字段的库内条目）。
* **缺陷登记**：`duty-review/bugs.md` #31 —— `results.json` 未被指纹免疫闭集排除（`e2e_console.py` 目录族不含 `.atlas-run`），真跑后控制台已审条目假 `stale`，违反 D128 立条目标；实证 = `REVIEW-20261103-01` Major-2，修复另案。
* **评审**：`REVIEW-20261103-01/02` 双「修后通过」；必修项已落（`.last-run.json` 归类依据改引 `DESIGN.md:597` + 机器面闭集、`DESIGN.md` D144 补 M149/M150 咬合叙述与 D103 回指改口、判据格逐字节恢复）。

### 🧭 Windows 装配入口 fail-closed + Trellis 探测平台自适（2026-11-03 外部现场）

* **修复**：Windows 原生 PowerShell 下 `atlas init` 用 `which trellis` 判依赖（原生 Windows 没有 `which`）⇒ 已装 Trellis 仍报「未检测到」；随后 `bash` 落到 `C:\Windows\System32\bash.exe`（WSL 中继壳），未装发行版时抛 `execvpe(/bin/bash) failed`，`install.sh` 一步未跑；而 `res.status || 0` 在 spawn 失败（status = null）时还会洗成 0（假成功）。
* **口径**：新增 `bin/platform.js` 单源平台探测——Trellis 探测 POSIX `which` / Windows `where`；bash 只认 Git Bash 绝对路径，**绝不回落 System32 中继壳**；Windows 路径参数转 `/`；bash 环境缺 `python3` 时前置失败并给出 Git Bash / WSL2 两条路；`spawnSync` 失败（status = null）不再被 `|| 0` 洗成成功。
* **文档**：README 依赖准备补 Windows 运行边界（Git Bash / WSL2；原生 PowerShell/CMD 不支持）。
* **测试**：`tests/test_cli_commands.py` 11 → 15。

### 🧭 Windows 归档钩子平台化 + windows-latest CI（B-lite）

* **修复**：`apply-wiring.py` 往 `.trellis/config.yaml` 写 refresh hook 时固定用 `python3`，而 Trellis 以 `subprocess.Popen(cmd, shell=True)` 执行钩子（Windows 落到 cmd.exe）⇒ `python3` 命中 WindowsApps 商店 stub，钩子 fail-open **静默失效**——Git Bash 路径下同样成立。现按写入平台写 `python` / `python3`；幂等/迁移判据由整串命令收窄为平台无关的 `HOOK_CORE`（`.atlas/scripts/refresh_structure.py --root .`），跨 OS 重跑 `atlas update` 只归一解释器、不双注册。
* **CI**：新增 `.github/workflows/tests.yml`——ubuntu 基线（CLI + wiring 测试）与 windows-latest 烟测（Git Bash 探针、exit-code、无 POSIX 环境的 fail-closed 模拟、Git Bash 装配链路 advisory）。
* **测试**：`tests/test_project_wiring.py` 12 → 16；`tests/test_cli_commands.py` 两条直传 bash 临时路径的用例在 win32 跳过（Windows 由 CLI 轨覆盖）。
* **未决**：装配器 Python 化（`proposals/RFC-20261103-04-windows-native-installer.md`）。

### 🧭 Python 探测单点收敛（RFC-20261103-04 第 2 步）

* **新增**：`bin/platform.js` 增 `resolvePython`——Windows 先 `py -3`，再用 `where python` 的真实路径（剔除 WindowsApps 商店 stub），实跑 `--version` 校验 3.10+；POSIX `python3` → `python`。只认能跑到版本的真实解释器。
* **接线**：`bin/atlas.js` 的 check / console / report 与 init 资产根校验统一走 `runPython`；`extensions/pi.ts`（`/atlas status` 与 turn_end 守卫）按平台取解释器并支持 `ATLAS_PYTHON` 覆盖；`adapters/tests.py` 的 `RUN_PYTEST` 按平台取名。
* **边界**：`install.sh` 仍在 bash 内调用 `python3`（第 4 步 Python 化后解除）；本步先终结 `atlas check` 在 Windows 上的 ENOENT 断面。
* **测试**：`tests/test_cli_commands.py` 15 → 18（Python 候选顺序 / 版本解析 / 本地解释器）；`tests/test_tools.py` 断言改为平台口径。

### 🧭 装配器 golden 快照 harness（RFC-20261103-04 第 3 步）

* **新增**：`proposals/RFC-20261103-04-installer-golden/harness.py`——8 场景（fresh / update / dry-run-fresh / guard-dirty / guard-untracked / ablation-active / invalid-config / missing-layout）跑当前 bash 安装器，记录退出码 + 归一化输出（绝对路径 / 时间戳 / 版本号 → 占位符）+ 目标树逐文件 sha256（`.git/` 除外；`.atlas/VERSION` 时间与源包路径行、`.atlas/ABLATION` 的 started 时间戳归一化）。
* **基线**：同目录 8 份 JSON（约 248K）；`--check` 确定性自检 8/8 PASS。移植后用 `--check --installer install.py` 对同一基线比对。
* **纪律**：harness 与基线必须留在装配集之外（proposals/ 不进 `.atlas/`）——放 `scripts/` 里加一行就会改源包摘要，把要冻结的基线自己冲掉（当日实证）。包内容变更后需 `--record` 重录。
* **定位**：移植期安全绳，非长期 CI 门。

### 🧭 装配器单源切换：install.py + 薄 wrapper（RFC-20261103-04 第 4 步）

* **切换**：`install.sh`（740 行 bash）退化为 45 行薄 wrapper（头部用法说明 + `exec python3 install.py`）；装配单源 = `install.py`（835 行）。`bin/atlas.js` 的 `runInstaller` 改走 `resolvePython`（win32 `py -3` → 真实 python 路径，版本校验 3.10+）——**Windows 原生 PowerShell/CMD 只要装了 Python 即可 `atlas init`**，Git Bash / WSL2 不再是必要条件。子进程统一注入 `PYTHONUTF8=1`。
* **验收**：golden harness 双轨 8/8 全绿（`bash install.sh` 与 `python3 install.py` 各跑一遍，逐字节对齐同一基线）；63 条自检声明、F34/F55/F54、消融互锁、首建提示全部同语义。
* **门具同步**：`test_install_selfcheck` 解析对象改 `install.py`，判据 4（bash `$var` 非 ASCII）退役、换为「install.sh 必须薄 wrapper」守卫；backflow / F30 / F47 三张表同步钉改读 `install.py` 的 `pkg_dirs`；canonical 计数门自检源改 `install.py`；`gates.md` 接线测试 12→16 修正；docs/map 计数与锚点同步。
* **边界**：需要 Python 3.10+；`--dry-run` 的 `trellis init` 语义未动（RFC §6 未决）；golden 基线仍是移植期安全绳，包内容变更后需重录。

### 🧭 Windows 原生轨 CI + 文档收口（RFC-20261103-04 第 6 步）

* **CI**：新增 `windows-native` 作业（纯 PowerShell、最小 PATH 剔除 Git）——bare `atlas init` → `check --fast` → `update --dry-run`（断言 `VERSION` 逐字节不变）、GBK(936) 控制台不崩、`WindowsApps` stub + 坏 `py` 被拒（exit 2）、坏 py 回退 `where python` 真实路径；Git Bash 轨的装配器用例由 advisory 转正。
* **文档**：`AGENTS.md` 指针段加平台约定一行（Windows 用 `python` 替代 `python3`）；README 增加「平台支持矩阵」（macOS/Linux、Windows 原生、Git Bash、WSL2、无 Python fail-closed 五档）；RFC §4.3 附外部用户 5 分钟真机验收清单。
* **待办**：真机一次 bare PowerShell 全流程（中文 locale / 企业策略 / 无 Python 裸机文案）；CI 推送后才会真跑。

### 🧭 Windows §6 四项拍板落地（Git Bash 探测 / dry-run 零落盘 / 钩子启动器 / beta 口径）

* **Git Bash**：`install.sh` wrapper 自动探测解释器（`ATLAS_PYTHON` > `python3` > `python`），不再要求额外造 `python3` 别名；口径定为「可用（可选兜底）」。
* **`--dry-run`**：干跑不再执行 `trellis init`（此前会写 `.trellis/`），只打印跳过提示；golden 新增 `dry-run-trellis` 场景（假 trellis 会造目录，快照证明未执行），9 场景基线全绿。
* **钩子平台中立（选 B）**：新增 `scripts/run_python.js`（92 行，运行时解析 Python 3.10+、剔除 WindowsApps stub、转发 argv/退出码、强制 `PYTHONUTF8=1`）；`.trellis/config.yaml` 钩子统一为 `node .atlas/scripts/run_python.js .atlas/scripts/refresh_structure.py --root . --chain`，跨 OS 同一串可用；`apply-wiring.py` 自动把旧 `python3`/`python`/`py -3` 形态就地升级，不双注册。自检 65 条（+Python 启动器）。
* **发布口径**：README 矩阵标 Windows 原生「支持（beta，待真机复验后转正）」，发布说明同口径；真机通过后去 beta。
* **测试**：`tests/test_run_python_launcher.py` 4 条（argv/退出码/缺参数/UTF-8）；`test_project_wiring.py` 改为启动器语义（16 条）；全量跑绿。RFC §6 由「未决」改为「已拍板」。

## [v0.2.0-beta.26] - 2026-11-02

### 🧭 签字与取证必须是非空字符串（RFC-20261101-03）

* **收紧**：`disposition_by` / `disposition_evidence` / `resolves[].by` / `resolves[].evidence` / `verification.by` 此前经 `str()` 判非空 ⇒ `by: 123`、`evidence: ["x"]` 算「已签字取证」；而 Critical 脱断与台账判 `resolved` 都吃这一条。新增单源 `review_policy.signed_str` / `has_signed_disposition`，五处调用改齐。**合并前评审补第二批**：`--resolves` 顶层**批级缺省签字人**同判据（`{"by": 123}` 曾被 `str()` 洗成 `"123"` 并继承进每一条 ⇒ Critical 被数字签名关掉，端到端复现后修掉）、`verification.evidence`、`escalation.approved_by` 一并走 `signed_str`。
* **形状层**：`--resolves` 里 `by`/`evidence` 给了就必须是字符串 ⇒ 转换器拒绝产出、中间轮**逐条取舍**（坏的那条不作关闭证据 + warnings，同轮合法声明照常承重；整批没收＝假失忆）、**重复指纹整组作废**（同一 fingerprint 多条冲突声明不按书写顺序挑赢家，其他指纹照常承重）、最新轮 exit 2。
* **零回扫**：实测全仓 + 真实四轮语料的非字符串签名命中 0 处，语料台账 `PASS resolved 16` 与形态门 `PASS` 均不变。
* **测试/设计**：`tests/test_review_closure.py` 37 → 42（M17 / M98 / M102）、`tests/test_review_report.py` 41 → 45（M48 / M99 / M100 / M101）、`tests/test_cli_review_convert.py` 49 → 51（M49 / M51）；第二批五枚新钉四段协议 5/5 按预期红并逐字节还原，第三轮复核补 M102（重复指纹整组作废）单钉红/还原复绿；`DESIGN.md` D181；契约 §3/§11、`shared/gates.md`、`docs/map` 快照。

### 🧭 消融事务工具 + 消融残留门（RFC-20261101-04）

* **新增**：`scripts/ablation.py`（begin/restore/status；项目外 per-root 状态 + pending/active + 锁/原子写；全路径 preflight、备份校验、smoke 后复算）；`atlas_check` 内置「消融残留」门（无 active=N/A；健康 active=ok+剩余，异常=WARN；出生 WARN、永不 FAIL）。
* **范围**：P3-a 只支持现有普通文件的修改/删除；P3-b 已补 run / install.sh --update 互锁 / host F5 WARN / --state 状态面。
* **测试/设计**：`tests/test_ablation.py` 23 条（M164）、`tests/test_atlas_check.py` 49 → 60 条（M163）；`install.sh` 自检 62 → 63；P3-b 的 run/state/host/install 互锁均有用例；`DESIGN.md` D182；`docs/map` 计数同步。

### 🧭 留出验证自述盲区硬化（D156 补强）

* **触发 (b) 取证**：作者侧 §4.5 / closeout 定档必须粘贴 `git diff --name-only` 与 `scripts/closeout_derive.py` 的原始输出；评审侧 §9 必须自行重跑并留原文，不得只引作者自述。
* **不新增机器判据**：语义映射不可机判，维持 `shared/gates.md` §2.5 流程门；本次只加固取证形状，不建硬门。

### 🧭 非门约束登记 + C-03 基线不写钉（RFC-20261101-01）

* **新增（非门）**：`shared/gates.md` §4.1 约束登记表，8 条代码/设计孤岛约束；不参与判定、不计入门总数、不进 `atlas_check`；不新建 shared 文件。
* **测试**：`tests/test_validate_ac_alignment.py` 62 → 63；新增 FAIL / parse_errors / PASS 三态基线不写钉；变异 M162a/M162b。
* **编号卫生**：graph 非 git 变异 M59 → M161，消除与装配版本 M59 重号。
* **同步面**：`docs/map` 行数 153 → 170、`atlas-map.html` 计数；`shared/gates.md` AC 行 62 → 63。

### 🧭 实例⑤审查报告 coverage 权威 + CLI 失败面（Batch A/B，RFC-20261031-01）

* **修复**：`cli_review_convert.py` 以 CLI `manifest.coverage.completed[]` 为实审 M 权威（无 coverage 才回退 `summary.files_reviewed`）；`summary` 与 coverage 冲突以 coverage 为准并写入 `cli_warnings`；报告新增 `cli_status` / `failed_files` / `waived_files` / `reused_files` / `cli_warnings`。
* **状态**：`partial` / `failed` 或 `failed_files` 非空 ⇒ 状态下限 `WARN`（不降级阻断性 `Critical`）；`skipped` / `unknown` 只记录；coverage 缺 `completed[]` 拒绝产出。
* **校验**：`validate_review_report.py` 复算 CLI WARN 下限并新增 CLI 状态行；`_support/review_policy.py` 单源 `cli_warn_floor` 与字段形态校验。
* **测试**：`tests/test_cli_review_convert.py` 12 → 25；`tests/test_review_report.py` 18 → 27。
* **契约/设计**：`shared/independent-review.md` §3/§10.2、`docs/concepts/review.md` §3、`docs/gates/iron-gates.md` §8、`shared/gates.md`、`DESIGN.md` D178。
* **Batch B（delta v3）**：`delta_only` 新报告使用 `schema_version=3`，必须 `head_sha` + 非空 `reviewed_files`（coverage completed / 显式 `--reviewed-files`）；`selected_files`/数量/成员/target 对账只 WARN；v2 delta 缺 `head_sha` 只 WARN（兼容）；clean delta 不再误红（2 completed + 1 reused ⇒ 如实 M<N WARN）。测试 `test_cli_review_convert.py` 25 → 41、`test_review_report.py` 27 → 39。

### 🧭 跨轮 finding 闭环台账（D5，RFC-20261031-02）

* **新增（观察面）**：`scripts/review_closure.py` WARN observer——读多轮 `findings/<unit>.r*.json` + 最新 `review.json.resolves`；prior open Critical/Major（`pre_existing` 除外）未 `carried`/`resolved` ⇒ WARN；<2 轮 SKIP；不进 `atlas_check`。
* **是否算关闭按上一轮级别从严**：prior `Critical` 在新一轮降级成 `Major` 再挂 `intentional`/`ignored`（无签字取证）不免责，仍按 `carried` 跟踪，且降级本身记 `level_downgraded` WARN；`findings/` 出现非本 unit 的孤儿文件 ⇒ WARN（跨轮改 `--unit` 名会让闭环义务凭空清零）。
* **真实报告**：r1/r2 首跑 **12 条 prior Major unaccounted**；r2-v3 单轮目录 SKIP。
* **测试/设计**：`tests/test_review_closure.py` 该批 19 条（经 `43dca7f` 与 `RFC-20261101-02` 扩至 34 条、M1–M13）；`DESIGN.md` D179（D180 续）；契约 `shared/independent-review.md` §11、`shared/closeout.md` 步骤 10、`shared/gates.md` §4。

### 🧭 跨轮关闭持久化 + 升级可见性 + scan 通道词表（D5-a/b/c，RFC-20261101-02）

* **修复（D5-a）**：`review_closure.py` 的闭合改按**该指纹最后一次证据**判——任一中间轮正式关闭（`resolves` 声明或同指纹带取证重报）即记 `resolved`（`via` 记 `resolves@rN` / `re-reported-closed@rN`），不再要求每轮重贴历史声明；更晚一轮又以 open 出现则作废，声明轮次必须晚于最后一次 open。真实四轮语料：修前 `WARN unaccounted 13` ⇒ 修后 `PASS resolved 16`。
* **可见性（D5-b）**：README 渲染 `escalation`（round ≥ 4 收敛上限的升级复议）与跨轮关闭声明条数，不再只留在 `review.json`。
* **scan 通道（D5-c）**：`CLI_STATUSES` 加 `success`（`ocr scan` 完成态，不再假记 `unknown`）；无 `manifest.coverage` 时落 `cli_warnings` 点名「实审数取自评、可被高估」（只点名，不改状态）。
* **入口**：`cli_review_convert.py --resolves <file>`（`[...]` 或 `{by, resolves}`，条目缺 `by` 继承顶层缺省）；`review_closure.py --emit-skeleton <file>` 输出待填义务骨架。
* **单源**：`resolves` 形状判据下沉 `_support/review_policy.resolves_shape_errors`（转换器与闭环共用）。
* **测试/设计**：`tests/test_review_closure.py` 19 → 34（M6–M13）、`tests/test_cli_review_convert.py` 41 → 49（M42–M46）、`tests/test_review_report.py` 39 → 41（M45 编号属转换器 / M47）；`DESIGN.md` D180；契约 §11 / closeout 步骤 10 / gates §4 / docs+map 快照。

## [v0.2.0-beta.25] - 2026-10-31

### 🧭 前端复用优先：程序契约 + Trellis 面包屑注入（D177）

* **新增（执行期契约）**：`shared/frontend-reuse.md` —— 适用四档、当前模块交互清点、四层查找（同面板 sibling → 业务组件 → 公共组件 → 组件库）、五列复用记录、surface 维度、新模块目录一次性确认；明确「非门、非真相源」，普通修复不强制。
* **新增（Trellis 注入）**：`patches/workflow-skill-routing` 扩 4 条面包屑（planning / in_progress + inline）+ 2.2 末注；直接指向 `.atlas/shared/frontend-reuse.md`，不新建 skill / 补丁包。
* **澄清（E2E）**：`rings/e2e/reference.md` §4 明确同一能力的不同 surface 都算必要元素；§5.8 明确临时网络打桩只作本地交互核对，不记作 E2E 通过。
* **测试 / 同步面**：新增 `tests/test_frontend_reuse_patch.py` 9 条；`shared/single-source.md` 登记复用决策记录 owner；`docs/map` 快照同步（共享契约 7→8、出厂测试 42→43）；`DESIGN.md` D177。

## [v0.2.0-beta.24] - 2026-10-30

### 🧭 E2E 容忍前提措辞 + PRD 派生字段默认语义（issue #47，D176）

* **新增（E2E 文本期门）**：`validate_e2e_index.py` 新增「容忍前提措辞」WARN——`step`/`expected` 注释尾巴与 `precondition` 命中 `存量` / `可能停在` / `视情况` / `随机` / `取决于历史` ⇒ WARN；行内 `容忍: <理由>` 豁免；本项**刻意读注释**（契约 §5.5 唯一例外），代码部分不扫（业务文案不误报）。
* **新增（PRD 门）**：`validate_prd.py` 新增「派生字段默认语义」WARN——字段规范表可选列 `派生/重置`（表头前缀匹配；模板默认带列，存量无列 = N/A）所声明的字段须在 §六 有一行含该字段名且「采用的默认值」非空；独立 check 行，不并入参数 4 聚合。
* **契约 / 模板**：`rings/e2e/reference.md` §5.5 + §8.2；`rings/prd/reference.md` §3 字段规范 / §六 / §7 附加机器检查；`templates/prd/domain.md` 字段表可选列。
* **测试**：`tests/test_validators.py` 180 → 182；变异 M160a–d 四段协议（摘词表 / 改扫代码 / 恒 N/A / 只认列）全咬、还原逐字节一致。
* **设计**：`DESIGN.md` D176。

## [v0.2.0-beta.23] - 2026-10-30

### 🧭 登记测试有效性与 CRAP 候选观测面（D175）

* **新增**：`shared/gates.md` §3 新增两个候选观测面缺口行：「测试 ⇔ 生产代码变异（变异得分）」「实现代码 ⇔ 覆盖×复杂度（CRAP）」，§4 新立「候选观测面（非门）」小节登记。来源 = ub-mode（Uncle Bob）变异测试 / CRAP 分数思想。
* **非门**：候选形态 WARN/N-A，不建 FAIL 门、不进 `atlas_check`、不装工具进 Atlas 依赖；升格条件 = 真实仓**副本**试跑信噪比证据。与 M 系列变异钉正交（M 向判据注入脏数据，变异测试篡改生产代码考测试）。
* **试跑收口（同日）**：go/no-go 已过——三工具原生支持六语言（文章「Python 生态、TS 需换 StrykerJS」有误）；Python 夹具三工具全通；cn-console TS 副本与 nanwang Java 副本 crapper/dryer/mutator 均实测通过（Java 变异 84.6%、~6.6s/变异体）；全部跑在一次性 /tmp 副本（原目录只读）。**已拍板采纳为 WARN 级观测面**：crapper/dryer 全仓扫描（按第一方范围圈定）+ mutator 按批 `--changed` 触发，仍非门。
* **同步面**：`DESIGN.md` D175、`docs/map/gates.md` 与 `docs/map/atlas-map.html` 行数锚（149 → 152 行）。

### 🧷 评审重审范围收敛到「真正变化的内容」（D174）

* **改进**：控制台评审陈旧度从「HEAD 指针 + 整目录 `scripts_hash`」改为**逐用例内容指纹**。只改一条 test ⇒ 只有该条需重审；同文件块外代码变化 ⇒ 该文件其余用例需重审；共享脚本（spec / config / setup / prepare 的静态 import 闭包）或应用代码内容变化 ⇒ 全部需重审。commit 与提交账本本身不再作废评审。
* **指纹形状**：逐用例快照落 `prov.fp = {script, block, rest, shared, app}`；应用代码读**工作区内容**（git 已跟踪 + 未忽略新文件，排除 E2E 环 / `.atlas` / `node_modules` / `*.md`）；未被引用的探针脚本不参与；相对 import 解析不出 ⇒ 保守回退全部非 spec 脚本。
* **兼容**：旧账本条目（无 `fp`）沿用 D128 的 HEAD + 全局散列口径（fail-closed），重新评审提交后升级。
* **测试**：`tests/test_e2e_console.py` 25 → 28。
* **契约 / 设计**：`rings/e2e/reference.md` §10.1、`DESIGN.md` D174、`shared/gates.md`、`docs/innovations/e2e-console.md` §5、`docs/map` 行数与锚。

### 🛡️ E2E 审查门输入指纹 + 页面级覆盖就绪（issue #48 / #49）

* **修复（#48）**：`gen_e2e_scripts.py` 的独立审查门在读取最新报告 `status` 之外，核对 `inputs/MANIFEST.json` 与本次待生成分片的 `sha256`；分片在审查后变化 ⇒ `stale`，`--apply` 拒绝写盘。`basis: auto-baseline` 的报告不再与真审同权，只在 `origin: adopt` / `e2e.review.mode: auto-baseline` 显式通道放行（WARN）。
* **修复（#49）**：页面表新增可选 `覆盖就绪` 列（`是/否/—`）；`是` 让「实现中」页参与 AC 反向覆盖与 AC×覆盖维度对账，缺列 / `—` 回落 `实现状态 == 已实现`；零挂靠 AC 无页归属，反向覆盖门仍要求域内全部页覆盖就绪（避免误报），有页级用例的 AC 与维度门按页级 ready。`validators/validate_e2e_index.py` 的两道追溯门从「域全已实现」改为页级 ready；模板 / 契约同步。
* **测试**：`tests/test_gen_e2e_scripts.py` 118 → 124；`tests/test_validators.py` 168 → 180；`tests/test_atlas_check.py` 48 → 49。
* **契约 / 设计**：`rings/e2e/reference.md` §3.2 / §8.2 / §12.6、`shared/independent-review.md` §4、`templates/e2e/e2e-index.md`、`DESIGN.md` D173、`shared/gates.md` 计数。

---

## [v0.2.0-beta.22] - 2026-10-30

### 🧭 FAIL 修复指引试点（RFC-20261030-01）

* **新增**：`validate_testids` / `validate_e2e_index` / `validate_ac_alignment` 的 7 条核心 FAIL 追加 `｜修复: <最小动作>｜复跑: <命令>` 后缀；不改判定、状态与退出码，PASS / WARN / N/A 不加。
* **命令自适配**：装配态提示 `python3 .atlas/scripts/atlas_check.py --fast`，源包态提示 `python3 scripts/atlas_check.py --fast`，不依赖全局 CLI。
* **文档**：`docs/concepts/architecture.md` 新增「Agent Harness 五子系统 ⇄ Atlas 资产」类比映射；`shared/gates.md` 登记反馈格式约定。
* **同步面**：`shared/gates.md` 门册计数（`tests/test_validators.py` 168 条 / `tests/test_validate_ac_alignment.py` 62 条）、`docs/map/gates.md` 行数与测试文件数（36 → 42）。

---

## [v0.2.0-beta.21] - 2026-10-29

### 🐛 api 适配器运行时 schema 只认构造调用（D172 / #46）

* **修复**：`adapters/api.py` 的运行时 schema 判定从文本正则改为 AST 构造调用——注释、文档字符串、正则源码、测试夹具里的 `FastAPI(`/`APIRouter(` 字面量不再把项目误判成「有描述」⇒ 不再产出悬空的 `spec_entry="/openapi.json"` + `items=0` 假指针（此前适配器自身源码即可自触发，实测复现于本仓根）。
* **口径**：`from fastapi import FastAPI as App` 的别名构造也认；测试文件（`tests?/`、`test_*.py`、`*_test.py`、`conftest.py`）整类不作描述源判定；无法解析的源码 WARN 跳过、不回退文本匹配。真构造调用仍产指针（有回归钉防修成假阴性）。
* **共享忽略集**补 `.adapter-out`（atlas 中间产物单一位点，不再被当业务源码枚举）。
* **同步面**：`shared/stack-profile.md` §3.5（字面量不是证据的口径）、`DESIGN.md` D172、map 行数锚。

---

## [v0.2.0-beta.20] - 2026-10-29

### 🔌 AC 门适配器化与三形态适用性（D163 / RFC-20261029-01）

* **架构**：新增 `adapters/ac/` 提取器注册表与 `adapters/ac/pytest.py`；`validate_ac_alignment.py` 不再包含 `ast`、具体框架名或 `test_*.py` 命名约定，只消费归一化记录。
* **三形态**：非空 apps 且无 `backend/fullstack` ⇒ 整门 `N/A`；apps 缺失 ⇒ `[UNVERIFIED]`；未注册 extractor ⇒ `[UNVERIFIED]`（advisory WARN / enforce FAIL）。
* **诚实状态**：有 backend app + PRD AC 但零挂载 ⇒ advisory `[ZERO-COVERAGE]` WARN（原 PASS）；`parse_errors` ⇒ `[PARSE]` WARN/FAIL；`scan_face` ⇒ `[SCAN]` WARN；均不再被维度子项吞掉。
* **装配**：`apply-wiring.py` 不再把任意 `backend_test:` 当 Python 证据（非 Python 项目不再误建 `pytest.ini`）；`atlas_check` 的 AC 前置改为 PRD 目录，域级 `*-prd.md` 项目不再被 SKIP。
* **契约**：`shared/stack-profile.md` / `shared/gates.md` 的 AC 行去 pytest 化；新增 `docs/guide/backend-test.md` 示例页；`templates/stack-profile.yaml` 通用化。
* **测试**：新增 `tests/test_ac_adapters.py`、`tests/test_no_framework_names.py`；更新 AC 形状矩阵、apply-wiring、atlas_check、install 自检。

### 🧹 §1 契约清理（Batch B / D163）

* **框架名清理**：`shared/`、`rings/`、`templates/`、`patches/` 的测试框架名清理完毕；守恒测试从 `validators/` 扩到这四个目录（文本按词边界、Python 按 AST，`expression` 不误报）。
* **pytest 配置兜底迁移**：`apply-wiring.py` 不再包含 pytest 配置/探测逻辑，改为调用 `adapters/ac/` 的 extractor hook；未知 extractor 跳过，不写任何配置。
* **测试**：`tests/test_apply_wiring.py` 改为验证 adapter hook；`tests/test_no_framework_names.py` 新增契约/模板/补丁扫描。

### 🧪 TS / Vitest / Jest AC 提取器（Batch C1 / D164）

* **新增**：`adapters/ac/js.py`，注册 `vitest` / `jest` 两个内置 extractor；AC 放标题 `[AC-...]`，dims 放紧邻 JSDoc `@atlas-dims`，waiver 放标题或 `@atlas-waiver`。
* **语义**：`.skip` / `.todo` / `xit` / `xdescribe` / `describe.skip` ⇒ skipped + weak；`.fails` / `.skipIf` ⇒ weak；`.only` / `fit` / 动态标题 / `test.each` ⇒ 扫描面 WARN；`product/e2e/` 下的 Playwright 用例不串入后端通道。
* **测试**：`tests/test_ac_adapters.py` 增 Vitest/Jest 记录抽取、skip/waiver、describe 级作用域、动态标题、E2E 排除；`tests/test_validate_ac_alignment.py` 增 TS 端到端（覆盖 PASS / 无主 AC / 无 waiver skip）。
* **文档**：`docs/guide/backend-test.md` 的 Vitest/Jest 段从「目标形态」改为「已内置」；`install.sh` 自检补 `adapters/ac/js.py`。

### 🧪 JUnit 5 extractor + 外部 extractor 命令协议（Batch C2 / D165）

* **新增**：`adapters/ac/junit.py`，内置 `junit5` extractor；识别 `@Test` / `@ParameterizedTest` / `@RepeatedTest` / `@TestFactory`、`@DisplayName`、`@Disabled` / `@Ignore`、`@Tag("atlas-dims-Cxx")`；不引 JavaParser/JVM。
* **新增**：`adapters/ac/command.py` + `backend_test.extractor_command` 外部协议；argv 字符串、`shlex.split`、`shell=False`、120s 超时、10MB stdout 上限、`schema_version: 1`；非 0 / 超时 / 非法 JSON ⇒ `[EXTRACTOR]` FAIL。
* **规则**：`extractor_command` 与 `extractor` / `framework` 互斥；外部命令无项目级 wire hook，不写测试配置。
* **测试**：`tests/test_ac_adapters.py` 增 JUnit/外部命令；`tests/test_validate_ac_alignment.py` 增 JUnit/外部命令端到端；`tests/test_validators.py` 增 profile 形态/互斥；`tests/test_apply_wiring.py` 增外部命令不写配置。
* **文档**：`docs/guide/backend-test.md` 的 JUnit 段改为“已内置”，外部 extractor 段补 JSON schema 与安全边界；`install.sh` 自检 61 条。

### 🧱 Java/Spring API + JUnit 测试清单结构适配器（Batch D1 / D166）

* **API**：`adapters/api.py` 新增 Spring 分支——`@RestController` / `@Controller` 类上的 `@RequestMapping` 作 base path，方法级 `@GetMapping` / `@PostMapping` / `@PutMapping` / `@DeleteMapping` / `@PatchMapping` / `@RequestMapping` 组合；`@RequestMapping` 未声明动词记 `ANY`（不猜）。
* **测试清单**：`adapters/tests.py` 新增 `.java` 盘点（`*Test.java` / `*Tests.java` / `*IT.java`）与 Maven/Gradle 配置探测；命令 `mvn test` / `./gradlew test`（无 wrapper 用 `gradle test`），后缀族/配置族冲突仍置 null + WARN。
* **契约**：`shared/stack-profile.md` 的 `api.method` 补 `ANY` 语义（动词未声明，不猜）。
* **测试**：`tests/test_adapter_api.py` 增 Spring 端点/多 base path/非 controller；`tests/test_tools.py` 增 Maven/Gradle/Java+pytest 冲突；变异 M-JAVA1..M-JAVA4 均咬。

### 🧱 JPA 模型抽取 + 单 app 多模块测试盘点（Batch D2a / D167）

* **JPA**：`adapters/models.py` 新增 `@Entity` / `@Table` / `@Column`（name/nullable/unique/length）/ `@Id` / `@GeneratedValue` / `@Enumerated` + `enum` 取值 / 关系注解；无注解字段也收，`@Transient` 与 `static` 跳过；无 `@Table` 时表名用类名（不猜命名策略）。
* **多模块**：单 app + `test_dir: .` 时 JUnit extractor 递归盘点各模块 `src/test/java`；新增两模块 2/2 覆盖钉。多 backend app 仍 N/A（D2b）。
* **测试**：`tests/test_adapter_models.py` 增 JPA 表/字段/约束/枚举/关系、非 entity 与 `@Transient` 忽略；`tests/test_validate_ac_alignment.py` 增多模块端到端；变异 M-JPA1..M-JPA3 均咬。

### 🔗 多 backend app 的 AC 门改为统一 `test_dir` 全局对账（Batch D2b / D168）

* **变更**：移除「`>1` 个 backend/fullstack app ⇒ 整门 N/A」；多个 backend app 共享统一 `test_dir`（建议 `.`），按全局 AC 覆盖对账，不按 app 拆分；`backend_test` schema 不变。
* **测试**：多 app 同 `test_dir` PASS；多 app + `test_dir: .` 两应用 2/2 覆盖；变异 M-MULTI1 咬住「恢复 N/A」。
* **文档/契约**：`shared/stack-profile.md`、`shared/gates.md`、`iron-gates`、`docs/guide/backend-test.md` 同步多 app 口径。

### 🧱 JPA 跨文件继承/Embeddable + Go 结构适配器（Batch D3 / D169 / D170）

* **JPA**：新增 `adapters/_jpa.py` 跨文件类图；`@Entity` 合并 `@MappedSuperclass` 链字段，`@Embedded` 展开为 `field.nested`；不推断 JPA 继承策略、不猜命名策略。
* **Go API**：`adapters/api.py` 识别 gin/echo/chi/net/http 常见注册；无动词记 `ANY`，`_test.go` 不扫。
* **Go 测试清单**：`adapters/tests.py` 盘点 `*_test.go` + `go.mod`，命令 `go test ./...`；配置族冲突仍置 null + WARN。
* **Go 模型**：`adapters/models.py` 解析 struct 的 `gorm`/`json`/`db` tag 与 `TableName()`，不猜表名。
* **测试**：`tests/test_adapter_models.py` 12 条、`tests/test_adapter_api.py` 9 条、`tests/test_tools.py` 31 条；变异 M-JPA4/M-JPA5/M-GO1..M-GO3 均咬。

### 🧪 真实仓烟测修复（D171）

* **`.scratch` 排除**：共享忽略集补 `.scratch` / `target` / `.gradle` / `.idea`，影子测试不再污染测试清单。
* **MyBatis-Plus**：`_jpa.py` 支持 `@TableName` / `@TableId` / `@TableField` 与普通基类字段继承；跳过 getter 的 `return` 行，消除 `type=return` 与重复字段。
* **NestJS / Midway**：`api.py` 支持 `@Controller(prefix)` + `@Get/@Post/.../@All`，无动词记 `ANY`。
* **测试**：新增 `.scratch` 排除、MyBatis getter、NestJS 控制器钉；变异 M-REAL1..3 均咬。
* **真仓烟测**：nanwang（Spring Boot + MyBatis-Plus）AC 1/1 PASS、数据模型生成；cn-console（NestJS + Midway）AC 1/1 PASS、API 51 条、测试清单 20 条、`atlas check --fast` 无失败。

* **边界**：MyBatis XML/注解 SQL 不产模型；NestJS DTO `class` 未纳入 TS 模型（当前真实 core 无 DTO 类）；`.scratch` 是约定不是通用构建目录。

---

## [v0.2.0-beta.19] - 2026-10-28

### 🐛 审查报告定位与记录类留痕分家（D161 / #44 / #43）

* **修复（#44）**：`acceptance-*` / `first-run` / `verify` 三类留痕不再被「日期前缀最大」的报告定位误当审查报告。判定 = 保留名且无 `review.json` ⇒ 跳过；保留名带 `review.json` ⇒ 按报告校验（防改名绕过）；非保留名缺 `review.json` ⇒ 仍候选，缺报告 = 未审、不回退旧报告。
* **单源**：`atlas_check` 的「审查报告形态」门改为复用 `gen_e2e_scripts.latest_review_report()`，同日基线消歧口径随之统一。
* **修复（#43）**：`validate_prd` 参数 0 把 `product/prd/reviews/` 列为唯一保留子目录（独立审查报告留痕），其余子目录仍 FAIL；`closeout_derive` 审查报告路径 token 补 `<资产根>/prd/reviews/`。
* **同步面**：`shared/independent-review.md` §4、`rings/e2e/reference.md` §5.4/§7.1/§12.6、`rings/prd/reference.md` §2、`shared/layout.md`、`docs/concepts/layout.md`、`docs/design/prd-ring.md`。

### 🐛 走查门相对 root 崩溃（D162 / #45）

* **修复**：`validate_walkthrough.run()` 在布局解析后统一 `root = lay.root`，消除 `lay.prd_dir.relative_to(root)` 的绝对/相对混用；`atlas_check --root .` 首次触达「第 2 问=是 + 域级 PRD」不再抛 `ValueError`。
* **测试**：`tests/test_validate_walkthrough.py` 新增相对 root 回归钉（`chdir` + `run(Path("."))` + `main(["--root","."])`）。

---

## [v0.2.0-beta.18] - 2026-10-28

### 🔌 项目接线：结构事实刷新钩子改挂 `after_archive`（D159）

* **修复**：Trellis 的 `after_finish` 只清活动任务指针、不搬目录；归档（`task.py archive`，也是 `/trellis-finish-work` 的实际动作）只触发 `after_archive`。原接线（D38 的 `after_finish`）在「收尾即归档」的流程里几乎不触发，收口时刻结构事实不刷新。
* **变更**：`patches/project-wiring/apply-wiring.py` 改登记 `after_archive`；存量 `after_finish` 中的同一条 refresh 命令**迁移**过去（自定义尾参 hook 原样保留），同一任务只挂一处、避免双跑。
* **注释勘误**：`scripts/refresh_structure.py` 与 `tests/test_refresh_facts.py` 把「写出 ⇒ 读回」不变式的决策号由 D84 更正为 **D85**（D84 是路由挂载前缀合成）。
* **同步面**：`shared/gates.md`、`rings/structure/reference.md`、`apply/reference.md`、`patches/project-wiring/README.md`、`agent-pointer.md`、`patches/workflow-plan-apply/1.6-plan-apply.insert.md`、`install.sh` 自检文案、`docs/**`。
* **测试**：`tests/test_apply_wiring.py` / `tests/test_project_wiring.py` 更新并新增迁移用例。
* **新增（D160）**：接线默认写 `session_auto_commit: false`——Trellis 归档/记账不再自动 commit，提交由人 review；用户显式设置的键尊重不动。

---

## [v0.2.0-beta.17] - 2026-10-27

### ✨ `fill` 空串约定：值 `""` / `(空)` = 清空输入（D158）

* **新增**：`fill` 动作值 `""` / `(空)` ⇒ 发射 `fill("")`（清空输入），与 `value` 断言的 B173-1 空串约定对称；此前字面发射两个引号字符，「清空即恢复」类判据无法表达（现场实证）。
* **零变化面**：普通值 fill 与旧口径逐字节一致；`type` 不变（空值仍报错）。
* **契约**：`rings/e2e/reference.md` §5.5 `fill` 行补空串约定；`DESIGN.md` D158。

---

## [v0.2.0-beta.16] - 2026-10-27

### ✨ E2E 多靶场：用例级 `靶场:` 字段 + `e2e.targets` 登记表（D157）

* **新增**：`e2e.targets`（stack-profile 可选子段，`<名>: <路由>` 闭集登记表）+ 分片 `atlas-case` 块可选标量字段 `靶场:`（值 = 登记名）。同一页用例子集需要目标**结构性前提**（不同文档 / 不同发布态）时，可钉到具名靶场；地址仍单源于 profile（自由路径 / 临时靶场仍禁，命令行 `--target` 不回归）。
* **生成器**：用例 URL = `targets[<名>] ?? 页面表路由`；`守卫:` 缺省、`goto`/`refresh` 落点同源；零步基线按靶场分组——default 组保持现名，具名组加 `__<名>` 后缀且只收该组用例探针（R9 每靶场各验各的初始态）。
* **校验双保险**：`validate_stack_profile` 新门「e2e.targets 形态」（名字 `[a-z0-9-]+`、路由 `/` 开头）；`validate_e2e_index` 新门「靶场 取值合法」（钉名必须在闭集内）+ `goto`/`守卫` 路径门放行已登记靶场路由。
* **零变化承诺**：未声明 `targets` 且无用例钉名 ⇒ 生成物与 beta.15 逐字节一致（真实项目 sha 实测 + 出厂测试钉住）。
* **契约**：`rings/e2e/reference.md` §5.4 靶场唯一教义修订 + §5.5 `靶场:` 字段条目 + §5.1 字段表 + §7.1 地址来源；`shared/stack-profile.md` §2 `targets` 行。

---

## [v0.2.0-beta.15] - 2026-10-27

### 🩹 发版口径修复：补齐 beta.13/14 条目与镜像

* **背景**：beta.13/14 两次 chore(release) 只动版本戳（README / config.mts / map / package.json），未写 CHANGELOG 条目（2026-10-27 巡检发现，bugs.md「安装与装配」段在案）；本版补录上述两节，并把 `docs/guide/changelog.md` 镜像同步为同源基础。
* **同批入库**：当轮巡检台账（QUEUE.md 状态行 + bugs.md「发版口径回归」条目）。

## [v0.2.0-beta.13] - 2026-10-27

### 🧾 后端通道 AC × 覆盖维度对账（D153，RFC-20261026-02 Batch A）

* **能力**：PRD 表新增第 5 列 `后端适用覆盖维度` + 测试侧 `@pytest.mark.ac(..., dims=[...])`；`validate_ac_alignment.py` AST 提取（decorator / parametrize / class+module `pytestmark`，docstring AC 兜底记 weak-only）；后端门**只 WARN 不 FAIL**（`mode: enforce` 不升级，不在观测面未收口时钉死用户）；E2E 第 4 列原样不动，两个门各查各的。
* **单源解析**：`_support/ac_coverage.py`（区间展开 / CJK 邻接 / 精确 token / 表切分与 `validate_e2e_index.tables()` 逐 parity），E2E 校验器改纯提取复用；`Result.status` 闭集扩 `N/A`，atlas_check / detail 面同步。
* **钉**：出厂假绿测试 +55（ac_alignment / shared kernel / atlas_check 等）；全量 743 passed / 4 skipped；变异 **M156a–f**。附带 `proposals/BACKLOG-execution-layer.md`（EL-01..EL-16 执行层待办）。

### 📒 bug 台账条目级机器字段（D154，RFC-20261026-04）

* **能力**：`duty-review/families.py` 分层日期来源 + 运行面坏形状 WARN + 「精确病案数」显示列；判据三项与「案数上界」计量不动（评审必修 1 采 (i)）；新条目必带〔日期(必填)｜状态｜族(仅记录)｜证(D 行>M 钉>留档)〕尾缀。
* **同场**：claude-code 钩子条撤案（D110/D124/D150 已 fail-closed 三面，外证互证）；console 搜索面 `c.testid` 空值兜底。
* **钉**：test_duty_bug_families 4→11（含现行库基线冻结对照）；变异 **M157a/M157b**；与 D153 拆分后合流全量 750 passed / 4 skipped。

### 🗺 map doclink + 连线拆道解耦

* 「完整 L1 文档」链接 file: 环境走 `vscode://file` 通道（与关键文件行同仓根推导），不再跳浏览器裸文本。
* 连线拆道：apply 四模式→三问门四线并一、绕底回边共锚共道、五张子图同病同修（gates/graph/adapt/e2egen/cli）；灭 v 路由反向穿卡线。
* **钉**：`atlas-map.check.js` 新增第七项「连线共道」断言（共线段重叠 >6px 红），首跑咬出存量 21 处，修完归零。

### 🧪 台账日期越界校验 + 留出验证制度化（D155 / D156，RFC-20261026-03）

* **D155**：台账字段日期补日历关 + 未来关（形态过正则 ≠ 可用日期），走既有坏形状出口（WARN + 回退）；留出验证 = 归零路径（判别钉 T/T+1 + 送达钉 CLI 分列）。
* **D156**：试点通过后制度化——gates §2.5 流程门（146→147）、proposals §4.5、duty-review 闭族三态、independent-review 触发 (b) 检查项；指针行形状钉 18→19。
* **收尾登记**（D156 补，`1f8656c`）：可复算命令秒表入库（19 钉 0.41s / pre 0.73s / fast 0.10s / 全量 200.6s，人时不可回溯如实标注）；「散文日期不校两关」观察行挂 QUEUE 观察室；触发 (b) 维持人侧落点（closeout 步骤 3 + §9 互引）。

## [v0.2.0-beta.14] - 2026-10-27

### 🚀 GitHub Release 跟随 tag 自动补建 + 状态落差可见

* **能力**：tag 推送后按 prerelease 语义自动补建 Release——正文取 CHANGELOG 对应段；缺失时以相邻 tag 为对比基线生成 notes；同 tag 已存在幂等跳过，失败只告警不阻断 npm 发布。
* **配套**：token 三级回退（GITHUB_TOKEN/GH_TOKEN/GITHUB_PAT → gh auth token → git 凭据）；`--status` 新增 Release 与最新 tag 落差行；显式版本号补 semver 白名单校验（此前未校验即拼进 shell 命令与 URL）。
* **钉**：test_tools +8（prerelease / 正文回退 / 基线 / 幂等 / 无 token / 失败不抛 / 草稿过滤 / 非法版本）；SKILL 增第 7 条纪律。

## [v0.2.0-beta.12] - 2026-10-26

### 项目级资产根可配置（D152 / issue #42）

* **能力**：项目根 `atlas.config.yaml`（git 跟踪）声明 `layout.assets_root`（默认 `product`）与可选 `layout.adr`（默认 `<assets_root>/adr`）；所有机器门、脚本、适配器、模板、pi 扩展经 `_support/layout.py` 单源解析，存量项目无配置零变化。
* **装配**：`atlas init` 首次 TTY 询问资产根，或 `--assets-root` / `--adr-dir` 非交互；首装写配置并渲染 `stack-profile.yaml` 的 e2e 三路径；`atlas update` 只读、不换根；非法配置 `atlas_check` FAIL / update 零写；双根与 profile 路径漂移首版 WARN。
* **契约**：`shared/layout.md` §1.1 新增；ADR / design / PRD / E2E 写侧与 closeout、refresh、review-inputs、console 同步；e2e 三路径仍由 `stack-profile.yaml` 显式覆盖。
* **钉**：`tests/test_layout.py` 33 条 + 各消费者 override；全量 704 passed / 4 skipped；playground 2 passed；隔离副本变异 M-layout-1..5 全红 → 还原逐字节一致 → 复绿。

## [v0.2.0-beta.7] - 2026-10-25

### 🏃 真跑日批：D80② 升档兑现（D149）+ 真跑日协议（D148）+ D108 落点勘误

* **D80② 升档兑现（D149）**：`e2e.app_login` 未声明 ⇒ 生成器推 **`NOT_READY`（退出码 3 + 机读键 `"app_login"`）**，与 `app_base_url` 同一通道族（`--json` 面 `{"ok": false, "not_ready": "app_login", …}`），不再「占位生成 + WARN」半生成——硬前提的输入不得靠「缺失即静默放行」吸收；文案按 D103 相抵点指路：「有门但三态都装不下」（图形验证码 / 服务端 cookie 会话 / 登录响应体无令牌）⇒ 人工会话取出，不是「补声明」的对象。RFC-20261015-02 预告的时间锚「下一次真跑准备日」到期执行。钉：旧钉改判（半生成 ⇒ 全不生成）+ 新 `--json` 面钉；变异 **MB17**（退回 WARN 半生成）/ **MB18**（机读键写错或缺 message）。
* **真跑日协议（D148）**：runbook `docs/guide/real-run-day.md`——detached worktree 隔离执行（不碰用户 checkout、不提交）/ D145 manifest 配对先行 / 七项咬合清单 / **注红条款**（注红 red 不计缺陷判据）。首轮已执行出库，回写见 duty-review 三件（QUEUE / README / bugs.md）。
* **D108 落点勘误 + 留存窗口补定**：失败留证实际落 **`.atlas-run/`**（生成物早有显式 `outputDir`，Playwright 构件目录跟着 outputDir 走——D108 首版契约误写缺省 `test-results/`，2026-10-25 真跑日实咬勘误，构件形态 = `trace.zip + test-failed-*.png` 成对）；**留存窗口 = 到下一次 `playwright test` 起跑**（Playwright 启动即清空 outputDir ⇒ 跨轮取证须起跑前归档）。契约 §7.1 / 生成物注释 / RFC 勘误节同批改口；咬合点不变 = 重装配（`install --update` / 首装），不溯及已装配副本。
* **真跑日首轮三发现入档**（均为观察、不计缺陷）：① 落点勘误（上行）；② 留证留存窗口（升格条件 = 首个有缺陷指控价值的构件在复跑起跑后被清空）；③ 「栈起没起」探针盲区首个活体实证（前端 200 / 内网后端不可达 ⇒ 白屏全红、形似用例失败实为环境红）+ 半就绪变体（网关 200 / 业务 API 悬挂，唯有打真实业务 API 才能判）。另：案 9（`e2e_index` WARN 基线 7 条）升室待拍板；WS-C 回执状态收窄、WS-D 观察锚写作约定随批落地；消融首跑复核留档 `research/2026-10-23-ablation-first-run-recheck.md`。

## [v0.2.0-beta.6] - 2026-10-23

### 🧱 装配基线 manifest：漂移逐文件指名（D145）

* **能力**：`.atlas/MANIFEST.json` 逐文件摘要（`{digest, files}`），与 `.atlas/VERSION` 同点、**同一次遍历**产出；写序「先 MANIFEST 后 VERSION」⇒ VERSION 在场即基线已齐（半态可判定）。`check_version` 先做 manifest↔戳配对校验，配对后漂移**逐文件指名**（改/增/删各 cap 10 + 计数）；旧装配无 manifest ⇒ 聚合口径 + ok 行尾注「正式判据未齐」，不新增红；`install.sh` 落戳后硬校验 manifest 在场。
* **口径**：判定「装配态一致」= 摘要相等 ∧ manifest 完整；未逐项解释的差异（`backflow.py` 三态）只能记「不一致（已解释）」，运行时仍 WARN（漂移是常态信号）。
* **钉**：manifest 形态/配对/空装配 + 逐文件指名 / cap 10 / 不配套 / 形态非法 / 旧装配尾注 + F54 干跑扩 manifest 断言；变异 **M-new-1/4/5**。

### 📋 域级 PRD 变更记录 5 列 + 「只重验受影响项」通则（D146）

* **契约**：§七 表头升级为 `版本/日期/变更内容及原因/影响/结论与后续`；「影响」点名受影响域/AC/用例，未触达验证面写 `无（未触达验证面）`。validator 独立 check 行：5 列 PASS / legacy 3 列 WARN（下次真实变更时随迁，不单跑迁移轮）/ 表头不可辨或「影响」空 ⇒ FAIL / 节在无表 WARN。
* **通则**：`global-rules` §16「变更后只重验受影响项；未受影响结论沿用并留痕」，机器落点指认 D128 stale / `backflow` 三态 / apply §3.2，不新增门；全局 `十一` 修订记录 4 列不扩（边界句）。
* **钉**：改变更记录四态；变异 **M-new-3**。

### 🕳 显式「无」通则 + `FORBIDDEN` 单源（D147）

* **契约**：可无内容不得留空白，`无`（理由可选）或既有语义词（`不适用（理由：…）` / `未覆盖（沿用实然）` / 控制台「未创建」）；词表单源 = `global-rules` §5，`FORBIDDEN` 增补 `[必填` / `[条件必填` 并三处同步 + 守恒钉。
* **机器检查（首版 WARN）**：域级 §六 空表/空节无显式结论 ⇒ WARN（翻转触发器：连续两收口周期真实遗漏 ≥1 且误报 0 ⇒ 升 FAIL；统计落 per-域收口留痕 README「可无项空表：N / 误报：N」）；§七「影响」空白 ⇒ FAIL。
* **钉**：§六 四态 + 词表守恒；变异 **M-new-2**。

### 🐛 E2E `select` 点中错误选项（D144）

* **病灶**：`atlasSelect` 采样后按**整页 DOM 下标**再点击。一个面板同时挂多个下拉（关闭态节点仍在 DOM、rc-select 另有零宽 `role=option` 镜像），组件重排后同一数字指向别当下拉的选项 ⇒ 选「不限时间」却点中「自定义范围」镜像节点，重试至 30s 超时。全量 41 条 2/2 红、单跑 2/2 绿（顺序依赖的假绿）。
* **修复**：唯一命中改为给该元素打一次性标记，点击锚定标记本身（走 Playwright actionability）；每次采样先清遗留标记 ⇒ 选择器无歧义；标记失效 ⇒ 重新采样打标再点，有界 3 次，仍不成则带可见选项响亮失败。轮询、三级降级、歧义即拒、原生 `<select>` 分支不变。
* **钉**：`tests/test_gen_e2e_scripts.py::test_select_clicks_the_marked_option_not_a_global_index`；既有 D112/D117 两条钉按新形态更新（返回 token 而非 idx、候选选择器出现次数 2 → 1）。

---

## [v0.2.0-beta.5] - 2026-10-23

### ✨ E2E `request` 请求载荷断言（D142）

* **能力**：`request <api> <json-path> <expected>`，断言某 step 后**新出现**的匹配请求；api 带点后缀（歧义拒绝），path 支持点号/`[N]`/`[key=value]`，值分 `(缺席)` / `null` / `""` 三态；无新请求、中间路径缺失、过滤不唯一、越界、解析失败均 fail-loud。
* **隐私**：含 request 断言的用例默认 `trace: off`（`ATLAS_REQUEST_TRACE=1` opt-in），失败消息不打印载荷；零步基线、testid 提取均豁免 api 后缀。
* **钉**：生成器动作锚定/trace off/零变化、Node 真求值三态与新请求、校验器正反例；变异 **M145–M147**。

### 🧭 人工走查项结构化块（D143）

* **能力**：`manual.md` 兼容旧单行；新增 `## <ID> <标题>` + `atlas-manual` 块（`page / precondition / step / evidence`），步骤行 `操作 | 观察 | 命令(可空)`；id/title 只从标题行取。
* **控制台**：按步渲染、命令可复制；账本仍用例级。解析单源 `_support/manual_block.py`，旧行零迁移。
* **钉**：控制台解析/旧行兼容/块内 id 拒绝、校验器页面/步骤/重复 ID；变异 **M148**。

### 🩹 `after:<N>` 步骤锚错位（D136）

* **假红修复**：`refresh` 发射「先等后刷」两个动作槽位，而锚点按动作下标挂载 ⇒ 从 `refresh` 起 `after:N` 整体前移一格（实测 `after:9` 落在「重新打开面板」之前，面板未开时必红）。
* **定案**：`refresh` 两行合并为一个动作槽位，动作槽位与 step 严格 1:1，生成物逐行内容不变。
* **钉**：`test_after_anchor_stays_aligned_when_step_emits_multiple_lines`。

---

## [v0.2.0-beta.4] - 2026-10-23

### 🧷 testid 提取器容忍 `setAttribute` 尾逗号（D135）

* **修复**：Prettier `trailingComma: all` 会把多行 `el.setAttribute("data-testid", "x")` 写成尾逗号形态，旧正则漏抽导致已实现 testid 被判缺失；`SETATTR_TESTID` / `SETATTR_TESTID_TPL` 现允许值后可选 `,`。
* **钉**：`test_f22_imperative_testid_extraction_and_counts` 增加多行 + 尾逗号样本（Red First），变异 **M135**。

---

## [v0.2.0-beta.3] - 2026-10-23

### 🩹 `value` 断言读可见文本（D133）

* **假红修复**：Ant Design Select 交互后会在触发器内注入 `aria-live` 播报 span（`opacity:0`），旧实现用 `innerText` 把选中文案读两遍，`value` 断言在「先选择再断言」的用例上必红而页面本身正常。
* **定案**：新增 `atlasVisibleText` 助手（临时移出不可见子树 → 读 `innerText` → `try/finally` 恢复 style），`atlasValueOf` 与 `atlasExpectValue` 统一走它；原生表单元素的 `toHaveValue` 路径不变。
* **钉**：`test_value_reads_visible_text_excluding_a11y_mirror` 从生成物抽助手在 Node 里真求值（隐藏播报不计入、style 恢复、发射面无裸 `innerText` 回退）。

### ⌨️ E2E 新增 `type` 逐字输入动词（D134）

* **场景**：带掩码 / 受控输入的控件（如 Ant Design RangePicker 的日期输入）用 `fill` 一次性写 DOM 不会触发组件内部解析，模型状态不提交；逐条 `press` 每次只发单键、无法形成连续输入链。
* **定案**：`type <tid> <text>` → `locator.pressSequentially(text)`，逐字触发 `keydown/keypress/input`；**不先清空**原值（替换语义用 `fill`），值必填；动作词表 13 → 14。
* **钉**：样例守恒 +1、`test_type_verb_emits_press_sequentially_without_clearing`（发射形态 / 空值中止 / `[N]`）+ 校验器动作侧 `test_e2e_index_type_is_action_not_assertion`；变异 **M134**。

---

## [v0.2.0-beta.2] - 2026-10-22 - 2026-10-22

### ✨ E2E hash 查询参数（D132）

* **`hash参数:` + `e2e.query_preset.hash_keys`**：HashRouter 页面 `#` 之后的查询前提；`goto` 值内联 hash 查询，生成器把它注入守卫导航的 hash 段，base query 仍留在 `#` 之前；零步基线与 `参数:` 同纪律不施加；路径门两侧去双查询后比对。
* **钉**：生成器 +6（守卫/步骤双发射、零步基线排除、未白名单、死声明、值形态、`url_merge` 原语）；校验器 +7（正向、未白名单、白名单外、死声明、值形态、未声明 hash 键、双载体）。`shared/gates.md` 的 `tests/test_validators.py` 计数已同步 **138**。

---

## [v0.2.0-beta.1] - 2026-10-21

### ✨ 评审 / 覆盖 / 事故三条反馈闭环（D128–D131）

* **【D128 人工评审绑定提交指纹】**：控制台账本与逐用例快照绑定 `prov: {head_sha, scripts_hash, git_dirty, actor_type}`，`scripts_hash` 对生成脚本与 `atlas-prepare.mjs` 敏感、**对运行期产物免疫**；服务端按当前指纹复算 `review_state` 四态（`fresh`/`stale`/`legacy`/`unreviewed`），代码或脚本一变即标 **STALE 需重审**并禁用勾选，读不到指纹时 fail-closed；重跑自动清旧勾选；`reviewed_scope` 落账本与控制台顶栏。钉 4 条，变异 **M129**；
* **【D129 独立审查报告 `schema_version: 2`】**：新增单源内核 `_support/review_policy.py`（校验器 / CLI 转换器 / 生成器三方共用同一状态映射）；finding 级 `fingerprint`（剥行号，跨轮去重）/ `pre_existing`（存量缺陷降为 WARN 下限、不阻断本次收口）/ `disposition`（`fixed`、`false_positive` 须签字 + 取证）/ `verification`；**轮次上限**：第 4 轮起必须登记 `escalation` 升级复议；v1 历史报告保持旧语义且不回扫。钉 4 + 3 + 1 条，变异 **M130 / M130b / M130c**；
* **【D130 AC × 覆盖维度矩阵】**：前端适配版 `C01`–`C14` 闭集；用例分片新增可选 `覆盖维度:`，域级 PRD §五 新增可选第 4 列 `适用覆盖维度`（支持 `C01-C03` 区间与中文邻接写法）；`validate_e2e_index.py` 增「AC × 覆盖维度」行：缺维度 / 词表外写法 ⇒ **WARN**，未声明 ⇒ **N/A**（不给存量项目造红门）。钉 1 条（四态），变异 **M131**；
* **【D131 收口风控与事故闭环】**：`shared/closeout.md` 补**步骤 3 变更风险定档**（三档 + `auth/permission/routing/CI/deps/contracts` 为 Always-Human 路径，禁止 Agent 代勾）与**步骤 4 缺陷修复验证 7 检查点**（含 Red First 先失败测试）；步骤 11 与 `duty-review/` 引入**事故追问**——逃逸缺陷须标注「哪层本该接住」并落成 E2E 回归用例或变异钉；新增 `templates/reviews/README.md` 按域审查指引（`independent-review.md` §10.5 承载引用，不造第二真相源）。

### 🩹 独立评审抓出的缺陷（当场修并重跑全量）

* **Blocker**：`app.js` 同作用域重复 `const canCheck` ⇒ JS SyntaxError（控制台整页白屏），而字符串 grep 拦不住 ⇒ 已修，并把钉子改成按**出现次数**判 + `node --check` 实验；
* **Major**：`clean_target_file` 剥不掉 CLI 恒产的 `path:12-15` 行号区间 ⇒ 指纹跨轮漂移、去重门永不命中；`legacy` 未等同 `stale` ⇒ 旧账本可被重勾洗白；
* **Minor**：`scripts_hash` 钩子候选顺序对齐 Runner 执行面；生成器 critical 判定改走同一 policy；`current=None` 不再冒充已核验；`--schema-version 1` 不得绕过轮次上限；维度解析支持区间展开且不再误杀含「维度」的数据行；
* **登记面**：`install.sh` 补登记 `_support/review_policy.py` 与 `templates/reviews/README.md`（**49** 条 check）；修正 `gates.md` 对「closeout 步骤 4」的死引用与 README/docs 中过期的「M93」；对外文档（README + `docs/innovations` + `docs/gates`）补齐四项新能力。

> **验证**：全量 `549 passed / 4 skipped`；空目录装配探针 `exit 0`（0 条 FAIL）；五片变异四段协议（基线绿→注入红→逐字节还原→复绿）全部成立；真实 git 靶场端到端复验 `fresh → stale → 落库 stale → 重跑 fresh → legacy`。**控制台 UI 的徽标与禁用态未经真浏览器人工点击复核**（按纪律须你自己有头亲测一次）。

---

## [v0.1.0-beta.37] - 2026-10-21

### 🩹 控制台「已提交」视图累积合并（D127）

* **【D127 部分提交不再抹掉历史】**：
  - `scripts/e2e_console.py` 新增 `Ledger.committed_snapshot(source)`，按 append-only 事件顺序合并所有 submit 快照（后提交覆盖同名用例）；`cases_payload` / `_submit` 改用该视图；
  - 修复「重复提交后已执行/已评审用例变回未跑」；`last_submit` 保留最近事件语义；
  - 钉 = `tests/test_e2e_console.py::test_committed_snapshot_merges_partial_submits`，变异 **M128**（退回 last_submit ⇒ 钉红）。

---

## [v0.1.0-beta.36] - 2026-10-21

### 🔧 `select` 选项候选集排除内部子节点防假歧义 (D122 补漏)

* **【D122 子节点排除】**：
  - `scripts/gen_e2e_scripts.py` 的 `atlasSelect` 候选集追加 `:not([class*="select-item-option-content"]):not([class*="select-item-option-state"])`，排除选项内部子节点；
  - 避免无 `title` 属性的 Ant Design 自定义选项内部子元素重复命中 `select-item-option` 类名前缀，消除多重命中导致的假歧义（`ambiguous`）报错；
  - 钉 = `tests/test_gen_e2e_scripts.py` 候选集排除规则断言。

---

## [v0.1.0-beta.35] - 2026-10-21

### 🔧 控制台持窗模式关闭 Playwright 自身 test timeout (D126 / issue #39)

* **【D126 控制台持窗模式 `--timeout=0`】**：
  - `scripts/e2e_console.py` 在 `self.keep_open`（持窗模式）下向 Playwright CLI 传递 `--timeout=0`，消除留窗时由于 Playwright 原生 30s test timeout 在 fixture teardown 中超时导致浏览器被强制关闭的问题；
  - 控制台的 wall-clock `--timeout` 是唯一超时真相源（到点 kill 并如实报超时）；自动关窗模式保持原生 30s 兜底防孤儿进程；
  - 契约 `rings/e2e/reference.md` §10.1「执行」与 `DESIGN.md` D126 同步；钉 = `tests/test_e2e_console.py::test_runner_disables_playwright_test_timeout_only_in_hold_mode`，变异 **M127**。

---

## [v0.1.0-beta.34] - 2026-10-20

### 🔧 控制台前置准备钩子环境与前端诊断补齐 (D125)

* **【D125 NODE_PATH 同步注入与 UI 诊断分流】**：
  - `scripts/e2e_console.py` 调用项目 `product/e2e/scripts/atlas-prepare.mjs` 前置钩子时，若探测到 `nm_dir`，同步注入 `NODE_PATH`，确保前置脚本依赖解析环境与真跑子进程严格对齐，消除在未自建 `node_modules` 目录下运行时模块解析 `ERR_MODULE_NOT_FOUND` 的缺陷；
  - `templates/e2e/console/app.js` 前端 UI 正式消费 `d.prep_failed`：状态 pill 显示为「前置失败」（warn 级），错误摘录与通告显式提示「前置数据准备 atlas-prepare 失败，与用例脚本本身无关」，消除误导使用人员改动用例脚本的假象；
  - 契约 `rings/e2e/reference.md` §10「执行」与 `DESIGN.md` D125 决策行同步；钉 = `tests/test_e2e_console.py` prepare 四元组扩为五元组（含 NODE_PATH）+ `test_console_app_js_handles_prep_failed_distinctly`，变异 **M126**。

---

## [v0.1.0-beta.33] - 2026-10-20

### 🔧 prepare 用例上下文 / select 候选集 / ESM upload 路径 / 就绪门浏览器判据（D121–D124 / #37 / #38）

* **【D121 用例级 prepare】**：
  - `scripts/e2e_console.py` 调用项目 `product/e2e/scripts/atlas-prepare.mjs` 时在子进程 env 注入 `ATLAS_CASE_ID`（当前用例 ID），项目脚本可据此只准备该用例依赖的数据，避免一组用例的前置缺失把无关用例挡在 prepare 阶段；
  - 不读取该变量的存量脚本行为逐字节不变（纯增量、向后兼容）；
  - 契约 `rings/e2e/reference.md` §10「执行」与 `e2e_console` docstring 同步；钉 = `tests/test_e2e_console.py` prepare 四元组含 case id，变异 **M121**（摘 env 注入 ⇒ 钉红）。

* **【D122 `select` 选项候选集】**：
  - `scripts/gen_e2e_scripts.py` 的 `atlasSelect` 候选集在 `[role=option],[role=menuitem]` 之外追加 `[class*="select-item-option"]:not([class*="select-item-option-content"]):not([class*="select-item-option-state"])`：Antd Select 的可见项无 `role=option`（role 项是零宽 a11y 镜像），此前下拉已打开也采不到；同时排除选项内部 `-content`/`-state` 子节点，避免无 title 时同一选项重复命中造成假歧义；
  - `atlasPick` 与最终点击使用同一选择器；几何可见门、三级降级与歧义拒绝语义不变；
  - 契约 `rings/e2e/reference.md` §5.5 同步；钉 = gen 套件候选集断言（两处），变异 **M122**（摘类名 ⇒ 钉红）。

* **【D123 ESM 项目的 upload fixture 路径】**：
  - `scripts/gen_e2e_scripts.py` 生成期读取 `package.json` 的 `type`：`module` 项目发射 `fileURLToPath(new URL('../fixtures/<rel>', import.meta.url))` 并导入 `node:url`，避免 ESM 下 `__dirname` 未定义导致 upload 用例必红；CJS 项目保持 `resolve(__dirname, …)` 逐字节不变；
  - 契约 `rings/e2e/reference.md` §5.5/§7.1 同步；钉 = 新增 `test_upload_renders_esm_safe_path_for_module_projects`（gen 91 → 92），变异 **M123**（去掉 esm 分支 ⇒ ESM 钉红）。

* **【D124 E2E 就绪门浏览器判据（issue #38）】**：
  - 就绪判据分层：① 模块可解析（D101 已有）+ ② **浏览器可执行存在**（新内核函数 `_support/pw_runner.py::probe_browser`：node 侧 `chromium.executablePath()` 自算路径、Python 只判存在——自动吃 `PLAYWRIGHT_BROWSERS_PATH` 与版本 revision；`ATLAS_PLAYWRIGHT_CHANNEL` 已设 ⇒ 旁路走系统通道浏览器）。npm 装包不自动下载浏览器，此前缺浏览器会在 launch 阶段才炸而门谎报就绪；
  - `atlas_check`「E2E 真跑」门不成立 ⇒ **FAIL 指名 `npx playwright install chromium`**（不用 issue 原案的 SKIP：依赖装了一半 ≠ 前置未声明，与「运行器可执行不存在 ⇒ FAIL + 提示」同族）；`e2e_console` 起跑前置同一内核 ⇒ 起跑前诚实拒绝；
  - 契约 `rings/e2e/reference.md` §10「执行」、gates.md 2.2 行同步；钉 = 门侧 `test_check_e2e_fails_loud_when_browser_missing` + 控制台探针三态（含 channel 旁路不 spawn）/ `test_start_refuses_when_browser_missing`（既有 6 条真跑钉补旁路假件；`tests/test_atlas_check.py` 30 → 31），变异 **M124 / M125**（各摘一侧判据退回恒真 ⇒ 钉红），四段协议、还原逐字节一致。

---

## [v0.1.0-beta.32] - 2026-10-19

### 🎯 同名多实例元素序位下标支持（#31，D120）

* **【#31 步骤动词与断言动词多实例序位 `[N]` 支持】**：
  - `scripts/gen_e2e_scripts.py` 全面支持目标 testid 带 `[N]` 下标语法（0 起始，如 `click list-btn[1]`、`fill input[2] val`、`visible item[1]`），发射为 Playwright 原生 `.nth(N)` 定位器；省略下标时保持缺省 `.first()` 语义（100% 向后兼容）；
  - `atlasSelect`、`atlasExpectValue`、`atlasDownload`、`tsLoc`、`tsVis`、`tsVisible` 等生成物 helper 同步适配 `nth` 参数；
  - `validators/validate_testids.py` 的 `case_testid_usage` 自动剥离 `[N]` 下标，双向集合门与应然落点门无缝对接基准 testid。

---

## [v0.1.0-beta.31] - 2026-10-19

### 🩹 自感知缺陷与工件健壮性一揽子修复（#25 / #27 / #28 / #29 / #30 / #34 / #35，D119）+ 等待超时上限口径统一（D118）

* **【等待超时上限口径统一】（`scripts/gen_e2e_scripts.py`, 7e9316c；D118, MD118）**：
  - 生成物中页面就绪锚点（连带 `waitFor` / `download` / `select` 就绪轮询）使用的等待上限与断言侧统一抬升为 20s（`ATLAS_WAIT_TIMEOUT_MS` 缺省 20,000ms），并提供环境变量覆盖口；消除慢页面首屏就绪超时被误报的假红。
* **【#35 登录预置深度取值与 JSON 支持】**：
  - `scripts/gen_e2e_scripts.py` 生成的 `atlas-auth.setup.ts` 中，令牌键取值改用 `tokenKey.split('.').reduce(...)` 点号路径解构，彻底解决嵌套响应体（如 `data.token`）取到 `undefined` 击崩浏览器 context 的缺陷；非字符串或空值大声抛出带状态码与截断响应体的 Error 并阻断损坏的 `state.json`；
  - `stack-profile.yaml` 的 `app_login` 支持可选声明 `body_format: form | json`（缺省 `form` 严格保持向下兼容），`validate_stack_profile.py` 补充枚举校验；
  - 登录异常与非合法 JSON 响应统一 try-catch 拦截，且启动时优先保留本地合法存量 `stateFile`（保护人工 `codegen` 录制产物不被覆写）。
* **【#27/#33 测试目录与文件过滤】**：
  - `validators/validate_testids.py` 扫描过滤 `__tests__`、`test`、`tests`、`__mocks__`、`__snapshots__`、`e2e`、`fixtures` 目录及 `*.test.*`、`*.spec.*`、`*.cy.*`、`*.stories.*` 文件；契约 `rings/e2e/reference.md` 明确「测试断言是页面元素的回声，不是页面声明处」，消除测试代码带来的全站重复假红。
* **【#34 应然先行落点门分档】**：
  - `validators/validate_testids.py` 应然落点门与双向集合门对齐，联动 `product/e2e/e2e-index.md` 页面表 `实现状态`；未实现/实现中页面的未落地落点降级为 `WARN`（未实现页落点先行待落地），正向前置设计不再被误判为 `FAIL（虚假陈述）`；翻档为已实现后严格保持 FAIL 严判。
* **【#29 域级 PRD 核心资产门】**：
  - `validators/validate_prd.py` 增加对域级 PRD 核心资产（二、四、五章及 `#### 结构类 AC 清单` 小节）的机器存在性严判，杜绝空壳域 PRD 假绿通道，同时兼容存量接管开户最小集。
* **【#25 结构环事实载体解绑根 README】**：
  - `_meta.json` 引入可选字段 `truth_carriers`，支持语义别名（如 `quickstart` / `test_status`）与自解释注释；契约散文与生成器提示文解绑根 README，适配 Agent-first 与不写根 README 的存量项目。
* **【#28 存量零 testid 三步推进链】**：
  - 契约 `rings/e2e/reference.md` 明确推进责任方与三步链，利用现成索引中的 `blocked` 状态与 Playwright 原生 `test.skip(reason)` 隔离待埋点状态与业务真失败。
* **【#30 独立审查 executed 标记与控制台守卫】**：
  - `review.json` 引入 `executed: boolean`（缺省 true 向后兼容），自愈基线写入口注入 false（状态下限为 WARN）；
  - `scripts/e2e_console.py` 的 `snapshot()` 在读索引前增加存在性守卫，抛 `SnapshotError` 防线程崩溃。

---

## [v0.1.0-beta.30] - 2026-10-19

### 🧷 执行串行落门（D115）+ `attr` 空值形态（D116）+ `select` 就绪门按命中态轮询（D117）

* **【用例执行必须串行（并发 = 1）：正文落定 + 机器门】（9ecd57a；D115）**：
  - 该纪律此前只活在实现里（生成器发射 `workers: 1` / 控制台「一次一条」），契约正文无正面条款、生成器注释还把出处写成 `rings/e2e §8`（实为校验清单，引用漂移）；更关键：**没有任何机器判据** ⇒ 手改 config 或封装运行注入 `--workers=N` 无人报错，而靶场是共享有状态环境 ⇒ 打乱「零步基线先于改态用例」的定义序 = 恒真误报 / 前提被前序污染。
  - 定案：① 契约 §7.1 增正文条「用例执行必须串行（并发 = 1）」（跨域并行仅在声明**独立靶场**时允许，同域顺序不得改变）；② `atlas_check` 增常驻门「**执行串行**」：读 `playwright.config.ts`，缺 `workers: 1` 或 `fullyParallel: false` ⇒ **FAIL**（正确性纪律，不降 WARN）；③ 生成器注释出处改为 §7.1。
  - 钉与变异：`test_config_declares_serial_execution` / `test_serial_execution_gate_bites_on_parallel_config`（**逐判据隔离**：只破 `workers` / 只破 `fullyParallel` 都必须 FAIL）；**MD115a**（摘生成器发射）/ **MD115b**（摘门判据）均红、还原逐字节一致。
* **【`attr` 动词补空值形态 `""` / `(空)`：断言「该属性缺席或为空串」】（1501569；D116）**：
  - 补上「否定属性」表达面（现场：研发态入口**不带**合规文案 `aria-label` 才是该 AC 的可证伪机器面；而「入口可用」在同一控件上不是稳定态，观测面只能靠边界标记）。此前 `attr` 只能「属性等于某值」，生成器直接拒空值。
  - 两处发射点统一 `?? ''` 归一后比对，断言行走 `expect.poll`（与探针同形 = 单源）；注意缺席属性 `getAttribute` 返回 `null` **不是 `""`** ⇒ `toHaveAttribute(name, "")` 对缺席判 FAIL（半通状态），不得用它发射空值档；非空期望逐字节不变。钉 = 同族钉子扩展（空值两写法须发射 `?? '').toBe('')`、**不得**出现 `toHaveAttribute`；非空仍走原路径）；**MD116**（空值档退回 `toHaveAttribute(name, "")`）⇒ 红。
* **【`select` 就绪门改为按命中态轮询采样】（5d06ea3；D117，v2 真跑现场 2 red + trace 取证）**：
  - 非原生分支原以全局候选集 `[role=option],[role=menuitem]` 的 `attached` 作就绪门——被测页顶部导航本身常驻 9~10 个 `[role=menuitem]` ⇒ 门被环境项秒满足；rc-select 下拉挂载后有「未定位（零盒）」窗口，几何可见过滤的采样落在该窗口 → 候选只剩导航项（失败文案 `可见选项=["应用市场",…]`；失败快照反证 listbox 内选项齐 = 采样比「可见」早一步）。整份 `--repeat-each=3` 复现 **2 红 / 12**。
  - 定案：就绪与采样**合并一个判据**——`page.evaluate` 返回三值 `status`（`unique` / `none` / `ambiguous`），外层 `expect.poll`（与页面就绪锚点同一轮询原语，**不引入固定等待**）等到 `status !== 'none'`；**0 命中 = 未就绪** ⇒ 轮询至上限；**>1 命中 = 歧义** ⇒ **立即**拒绝（D112 语义不变）；唯一 ⇒ 点击。三级降级、几何可见过滤、响亮文案、原生分支逐项不变。被否：锚触发器 `aria-owns`（只部分组件族成立，违「语义不定 DOM 机制」）；固定 `waitForTimeout` 间隔（撞 §5.5 固定等待门，本单首版即被吹红）；「未就绪」立即拒绝（收窄适用面）。
  - 钉 = `test_select_polls_until_options_are_positioned_and_refuses_ambiguity`（旧就绪门必须消失 / 轮询原语 = `expect.poll` / 三值齐 / 歧义立拒 / 原生分支仍在；D112 原钉按三值形态重构）；**MB16**（轮询退回单次采样）⇒ 红。
* **取证**：全量 `pytest tests -q` ⇒ **519 passed / 0 failed / 4 skipped**（beta.29 基线 516 ⇒ +3 钉）；`DESIGN.md` D115 / D116 / D117 三决策行；契约 `rings/e2e/reference.md` §7.1 + §5.5 两行动词行同步。

---

## [v0.1.0-beta.29] - 2026-10-19

### 🧲 守卫单段化修正：删去「纯在场声明」运行期段，退回单段页面就绪锚点 (D114 v2 修正 / issue #26)

**背景（现场回灌，首版发布后当天即证伪）**：D114 首版的第 ② 段 `guard_only`（`testid:` − step/expected 目标逐个 `toHaveCount(1)`）与静态双向集合门相抵——该门要求「源码里的每个实然 testid 必须被某条用例的 `testid:` 声明」，于是「**声明但不操作 / 不断言**」是它的**唯一合法补全形态**；再对这类 id 在 `goto` 时刻要求运行期在场 = 把「静态门的补全需求」误当成「初始态断言」：面板 / 弹层未打开时该元素必然为 0，两条**合法用例**在守卫处死锁（`Expected 1 / Received 0`）。

**修正（669cab3）**：守卫 = **单段页面就绪锚点**（全量声明清单、`expect.poll`、超时点名整份清单）。其余 id 一律不在 `goto` 时刻要求在场：被 step 触达的由该 step 原生自动等待承接、被 expected 触达的由断言自动轮询承接（§5.5 §B99 语义不变）；**「仅声明」的 id 只参与静态校验，不承担运行期在场义务**。

**钉与取证**：`test_guard_is_anchor_only_and_never_backfills_presence` **替换**原拆段钉（混合夹具含「仅声明」id ⇒ 锚点带全量清单、任何 presence 循环都不得出现）；变异 **MD114**（恢复全量 presence 循环）⇒ 3 枚钉红、还原逐字节一致；全量 `pytest tests -q` ⇒ **516 passed / 0 failed / 4 skipped**（编译产物压力无回归）。登记面：`rings/e2e/reference.md`、`DESIGN.md`（D114 行修订）。

---

## [v0.1.0-beta.28] - 2026-10-19

### 🧲 元素齐全守卫拆两段：「页面就绪锚点 + 纯在场声明」，动作产物元素改由自动等待承接 (D114 / issue #26)

**背景**：守卫面 = 用例 `testid:` 全量清单（#R2）后，**动作产物元素**（初始态必然 0）在未执行任何 step 前即死锁；契约把解法指向实现侧 `hidden` 占位槽 ⇒ 把测试义务搬进产品 DOM，并衍生三条无机器判据的隐式约定（占位须排在动作目标之后 / 字面按声明文件唯一 / 可交互态取断言反面）。次生：`count` 断言被迫写「真实数 + 1」、前一用例残留被折叠成「页面未加载」（`Expected 1 / Received 2`）。

**定案（`scripts/gen_e2e_scripts.py`，a76c33f）**：守卫拆两段——
- ① **`atlasAwaitAnyDeclared` 页面就绪锚点**：任意一个声明 id 在场即视为页面已渲染（`expect.poll` 原生轮询、超时点名整份清单）；
- ② **`guard_only` = `testid:` − (`step` 目标 ∪ `expected` 目标)** 仍逐个 `toHaveCount(1)` 严判。已被 step/expected 触达的 id 不预先要求在场（分别由该 step 的原生自动等待、该断言的自动轮询承接，§5.5 §B99 语义不变）。守卫面不会退化成空表（锚点恒发射且带全量清单）⇒ **实现侧不再需要 `hidden` 占位槽、count 断言回到纯业务数**。

**兼容面**：存量占位槽不强制回退（保留即继续满足第 ② 段，count 的 +1 亦不变）⇒ 对存量生成物为增量可用。

**钉与取证**：`tests/test_gen_e2e_scripts.py` 85 → **86**（新增 `test_guard_splits_anchor_from_presence_only_ids`；#R2 三枚旧钉按新形态重构而非删除）；变异 **MD114**（`guard_only` 回退全量 presence）⇒ 3 枚钉红、还原逐字节一致；全量 `pytest tests -q` ⇒ **516 passed / 0 failed / 4 skipped**。登记面：`rings/e2e/reference.md` §7.1 守卫条重写、`DESIGN.md` D114。

---

## [v0.1.0-beta.27] - 2026-10-19

### 🔧 testid 双向集合门的「动态名」诊断：文案与应然集合口径对齐 + 判据由词形改结构 (D113, M96/M97)

**背景**：`validators/validate_testids.py` 的「分页双向集合相等」门在 FAIL 时附带的诊断宣称「动态列表项如 `*-item` 切勿列入用例 `testid:` 块，**仅在 step/expected 中引用即可**」——但该豁免自 2026-09-25（§B40/§B64）起已不存在：`shard_testids` 的用例侧集合 = `testid:` 声明 ∪ `step`/`expected` 派生，**两侧都进同一门**，照建议操作仍判「缺失」。且触发判据为词形启发式（缺失名含 `item` 子串）：同类 `` `<prefix>-<运行期序号>` `` 不触发（漏提示），而名字恰含该子串的真漏实现反被附上错指引（错提示）。

**定案**：只修诊断、**判定强度零变化**。① 文案改指契约 §4 已给的正规形态（容器 + 计数 / 稳定样例行 / 类型级静态名）；② 判据由词形改为**结构**——取源里模板 testid 的**结构模式**（`${…}` → `.+?`、字面段 `re.escape`；只保留字面总长 ≥ 3 的模板，避免退化成 `^.+?$` 匹配一切）；③ 收集走 `collect_testids_expanded` 的**可选出参**（不动返回元数：该 5 元组已被 4 处调用方按位解包）。

**被否**：用「静态前缀」当判据（模板以 `${slug}` 开头时前缀为空，而这恰是最常见形态 ⇒ 判据恒不触发）；真开「按序号寻址」的豁免通道（削弱静态门——模板整段删除后不再报红；且当前无具体需求，缺口已上报上游 issue #24）。

**钉与变异**：`tests/test_validators.py` +2；变异 **M96**（整段回退旧诊断 ⇒ 钉子红）/ **M97**（只退判据为词形子串 ⇒ 钉子红），四段协议通过、还原逐字节一致。

---

## [v0.1.0-beta.26] - 2026-10-19

### 🎯 `select` 动词的选项定位：由「可访问名全等」改为三级降级 + 命中不唯一即拒绝 (D112, MB14/MB15)

**背景**：`atlasSelect` 在非原生分支发射 `getByRole('option', { name: label, exact: true })`——即「可访问名**全等**」。而组件常把描述文案塞进选项内（ant Select 的标准用法）⇒ 选项的可访问名 = **标签 + 描述**（现场实测 `文本对话基于LLM的对话型交互，适合进行复杂的多轮对话`）⇒ 全等恒不命中，用例卡在 **30s 定位超时**（不是断言失败，现场看不出真因）。

**定案**：
- **三级降级定位**：① `title` 属性全等 → ② 可见文本前缀 → ③ 名称包含。
- **候选只取几何可见元素**（`getBoundingClientRect()` 非零），hidden 选项不参与匹配。
- **命中数 ≠ 1 ⇒ 拒绝**并抛出「列出可见选项」的错误——**宁可响亮失败，也不 `.first()` 静默选错项**（某标签是另一标签前缀时，单档包含匹配会选错 = 假绿通道）。
- **原生 `<select>` 分支不变**（`selectOption({ label })`）；语义仍是「在该控件上选中 label 的那一项」，DOM 机制不进契约。

**钉与变异**：`tests/test_gen_e2e_scripts.py` +1（五条判据）；变异 **MB14**（摘掉唯一性拒绝）/ **MB15**（把 `exact: true` 写回发射），两枚四段协议通过、还原逐字节一致。

**装配**：咬合点 = 下一次 `install.sh --update`。

## [v0.1.0-beta.25] - 2026-10-18

### 🧩 E2E 执行面两案：用例前数据准备钩子（D110）+ refresh 落盘节拍参数化（D111）

* **【用例执行前自动执行项目数据准备脚本】（`scripts/e2e_console.py`，ce7f181；v3 现场实证移植，bugs.md 005/006 链 companion；D110）**：
  - 项目自带 `product/e2e/scripts/atlas-prepare.mjs` ⇒ 每条用例执行前先跑它（cwd = 项目根，**180s 上限、不计入用例超时窗**）。共享型靶场是有状态环境（SPA + 服务端态），用例 precondition 属文档性声明、运行器不自动归零 ⇒ 残留实体会让 count 类断言系统性偏移——本钩子把「清零 → 静置 → 复跑」的净场协议从人工纪律落成**执行器机制**。
  - 失败 / 超时 ⇒ **拒绝执行该用例**并按 `done` 事件完整形状（带 `prep_failed: true` 标记 + tail）如实上报——不静默跑一条注定偏移的用例。
* **【refresh 落盘节拍参数化】（`scripts/gen_e2e_scripts.py`，1dcff13；D111）**：
  - `refresh` 动词发射**先等后刷**两行：`ATLAS_REFRESH_SETTLE`（默认 0）注入的 `waitForTimeout` 先于 `page.reload()`——节流型自动保存的项目（v3 现场 ≈15s 节流）运行时给落库等待窗，步骤编辑内容不丢。
  - 三条口径：**默认 0 ⇒ 生成物行为与既有契约一致**（毫秒数属项目侧运行时前提，零业务常数进生成器，对齐 `ATLAS_SLOWMO` / `ATLAS_EXPECT_TIMEOUT` 注入先例）；它不是 §5.5「固定 sleep」禁令所指（该禁令禁**用例侧**把共享靶场节拍写死进用例，本行是执行环境配置面）；单一注入面 = 生成物字面内联，无覆盖口。
* **两案正名入册（0ba3ec3）**：`DESIGN.md` D110 / D111 决策行；契约正文 = `rings/e2e/reference.md` §7.1（准备钩子）+ §5.5 动词表 `refresh` 行（先等后刷）；控制台 docstring 同步；钉 2 条 + 变异 **M94/M95**（四段协议，还原逐字节一致）。
- **取证**：全量 `pytest tests -q` ⇒ **512 passed / 0 failed / 4 skipped**（beta.24 基线 510 ⇒ +2 钉，无红）。

---

## [v0.1.0-beta.24] - 2026-10-18

### 🧭 逐用例宿主注入 URL 参数通道：`goto` 查询门重靶 + 项目级白名单 (D109, MB12/MB13)

**背景**：`会话:`（D89）只解决 **sessionStorage** 那一个消费面；而某类应用的被测参数**只从载入地址的常规查询串读**（`window.location.search`）⇒ 契约内**无合法写法**（`goto` 带 `?` 是硬 FAIL、`auth` 只管登录态、`seed:` 绑数据实体）。D104 ① 已记下这条「三条各自成立 ⇒ 无合法写法」，当日改选 B′（base query 全局转发），把「`会话:` 扩 URL 参数档」列入被否清单。采用方现场（2026-10-18）：两条用例被迫写成同一前提（都走 sessionStorage）⇒ **重复**，查询串那一面**零覆盖**。

**重靶取证（本次的依据）**：原门（§5.7，2026-09-23；事故 `3509 §B20` = `E2E-LOGIN-003` 断言 `?state=forbidden` 演示横幅自身的文案）的**靶子随 E1 原型环退役而消失**——`?state=` 只出现在 `DESIGN.md:460` 的**已作废**决策行（D8 两段式 / D56 原型交互分级）；E1 后无任何决策行重新论证该门；`bugs.md` 与 `CHANGELOG.md` 零起该门事故；今日它的身份是「无合法写法」的**阻碍** = 制造成本。该门今日真正剩下的是**另一族**纪律「前置数据态只能用真实界面动作达到」，而这族边界在重靶前后都由**项目级白名单**守，与「`goto` 带不带 `?`」无关。

**定案**：
- **门重靶**：`goto 不带查询参数` → **`goto 查询键须已声明`**（键须 ① ∈ `e2e.query_preset.keys` ∧ ② ∈ 本用例 `参数:`）。**原靶仍在 FAIL 面内**：未声明键照样红。
- **新字段 `参数:`**（用例块，可选）：**只声明键**；值内联在 `step` 的 `goto` 查询串里（单一来源）。**守卫导航取该用例首个带参 `goto` 的查询串**——否则守卫读的是无前提的 DOM。
- **并集档转正**：`_support/url_merge.merge_base_query` 的「目标自带 `?` ⇒ 原样返回」暗位（原注释写着「§5.7 下不可达，为未来扩展留位」）改为 base 与目标 query **求并集**（base 在前、**同键 ⇒ 用例胜**）；既有生成物无一带 query 的 `goto` ⇒ **零回归**。
- **三道新门 + 生成期同源中止**：`参数 声明有效`（纯键 / 去重 / 白名单 / 防死声明）、`参数 值形态`（URL 安全集——生成物是 `page.goto('<url>')` 的**单引号拼接面**）、`会话`·`参数` 同键不叠写。
- **被否**：值只写 `参数:` 行而 `goto` 保持无 query（其「保住 §5.7 事故防护」的立论取证后作废，取舍只剩成本与表达力，B 胜）。
- **边界（如实登记）**：允许带白名单查询串后，「数据态直达」那族纪律的**机器面只剩白名单本身**——与 `会话:` 同族、是本设计的本来形态，登记以防后人以为还有别的网在兜。

**钉与变异**：`tests/test_validators.py` 116 → **123**；`tests/test_gen_e2e_scripts.py` +6；变异 **MB12**（并集档退回「原样返回」⇒ 单元钉 + 守卫承载钉齐红）/ **MB13**（守卫不追加用例参数 ⇒ 守卫面钉红），两枚四段协议通过、注入 diff 存档。

**装配**：咬合点 = 下一次 `install.sh --update`（契约与生成器同批生效）；派生件无 query 的既有用例**逐字节零变化**。

## [v0.1.0-beta.23] - 2026-10-18

### 🎞️ E2E 真跑失败自动留证：trace / screenshot 只在失败落盘 (RFC-20261018-01, D108)

**背景**：外部发版雷达首跑 5 条机制级情报（OpenHands v1.26 `browser record` 等）经独立评审裁定**唯一有仓库实锤缺口**的采纳项。此前真跑偶发红（节拍类）现场的取证上限 = 文本尾部 80 行（采集点 `scripts/e2e_console.py:520`、落账条件 `:591-592`、docstring `:582`），元素几何 / 命中点 / 时序类判据只能靠 `/tmp` 临时探针（跨会话不可复算，D98 动词批与案 6 两次付费先例）；`duty-review/bugs.md:17` 未解观察（hover 禁用按钮首跑偶发 `Element is not visible`、3 连跑全绿）的**升判条件**「复现 ≥2 次且有固定节拍证据（trace / 连续截图）⇒ 转 DR4」悬空在等一个不存在的证据源。

**定案**：
- **两轨同构补两键**：生成物 `playwright.config.ts`（python 轨 / node 轨两分支）的 `use:` 对象各补 `trace: 'retain-on-failure'` + `screenshot: 'only-on-failure'`——失败现场自动落 trace（DOM 快照 + 网络 + 操作日志，trace viewer 逐帧回放）与截图到 Playwright 缺省 `test-results/`；**全绿轮零新增构件**。**无覆盖口**（给留证键加环境开关 = 给「成功轮也留证」开后门）。
- **不溯及已装配副本**：本能力的**咬合点 = 下一次 `install.sh --update` / 首装重装配**；重装配前「契约已声明留证而现场无 trace」属**如实态、非缺陷**，巡检不得误报（对齐 `shared/single-source.md` §3 迁移仪式「新源生效 ⇔ 旧源显式失效」）。
- **留证含业务内容，只落采纳仓本地**（`test-results/`），不进 atlas 上报通道（§15 零业务上下文出站面不破）；**不解决 D103 盲区**（人工会话取出类的「CI 不可复现」真身是登录态，trace 只重放已发生的失败）。
- **被否**：`video` 缓行（trace 自带逐帧回放器，video 是粗粒度投影，多一键 = 双轨同构面 +2 无收益）；全量常录 `on`（磁盘 × 每用例、成功轮留证无消费方）；**失败自动重试 N 次**（与「节拍类首跑不坐实、复跑复现才改判」方向相反，会把真缺陷静默吸收成绿——防复读机裁决已落 `duty-review/QUEUE.md` 归档区，外部情报再提 retry 引用可径行否决）；托管云沙盒会话（同归档区裁决）。

**接线与取证**：契约条 = `rings/e2e/reference.md` §7.1「失败留证（硬，失败才落盘）」；门行 = `shared/gates.md` 2.2「E2E 真跑」补失败留证段；决策行 = `DESIGN.md` D108；`tests/test_gen_e2e_scripts.py` +3 钉（双轨同构 / 值形态封闭 / 无覆盖口）：**MB10**（摘 none 轨 trace 键）/ **MB11**（值改 `on`）四段协议双绿（注入 rc=1 → 还原逐字节一致 → 复绿），注入 diff 摘录于 `proposals/REVIEW-2026-10-18-e2e-failure-evidence.md`；全量 `pytest tests -q` ⇒ **497 passed / 4 skipped**（基线 494 ⇒ +3 钉，无红）。评审轮记（两轮，含五条情报全裁定 + 引用核验）= `proposals/RFC-20261018-01-e2e-failure-evidence.md` §6。**观察室 +3**（`duty-review/QUEUE.md`：键盘三态原语 / 目录化扩展 / 上报机检增强，各带升室条件）。

### 🔧 E2E 真跑：node 轨运行器判据换本体（D101；issue #24）

**背景**：百炼/v2前端真跑准备日，`product/e2e/scripts` 下 `playwright test --list` 报 `Cannot find package '@playwright/test'`——而 `atlas_check` 的「E2E 真跑」门与 E2E 控制台**两侧都放行了**：判据都是「可执行文件存在」。项目 `package.json` 声明 `"type": "module"` ⇒ 生成物走 ESM 解析 ⇒ Node 的 ESM 解析器**不读 `NODE_PATH`**（该通道属 CJS）⇒ 全局兜底（F19）找得到 binary、解析不到模块：错误落到运行期，且被门计成「跑失败 / 无结果」（真原因不可见）。`shared/gates.md` 2.2「E2E 真跑」行早已写明「解释器按**依赖可导入性**选（不按路径存在）」——是实现漂离了已落口径。

**定案**：
- **判据本体** = 「从 `e2e.scripts_dir` 出发 `@playwright/test` 可解析」（探针 = `node --input-type=module -e "import('@playwright/test')"`，解析基准 = cwd，本机实测）。
- **单源内核** `_support/pw_runner.py`（新）：二进制解析 / 探针 / 修复收敛到一处——消除 `scripts/atlas_check.py` 与 `scripts/e2e_console.py` 的两份拷贝（含两份 `_is_node_playwright`）。
- **全局兜底改为可生效的修复**：不可解析且运行器来自全局 ⇒ 执行器在 Node 的 `node_modules` 搜索路径上补**幂等软链** + 复检，并输出「用了全局什么」；门侧修复成功 ⇒ 降 **`WARN`**（跑得起来，但结论依赖机器全局状态、非项目自足），不可修复 ⇒ `FAIL` 点名真原因。项目自装目录里缺模块 = 项目自身缺口 ⇒ **不修只报**（避免把全局版本混进项目依赖）；链接位被非本工具占用 ⇒ **拒绝覆盖**。
- `NODE_PATH` 保留（CJS 项目的真通道）但**不再冒充判据**。

**取证**：`pytest tests -q` ⇒ **476 passed / 0 failed / 4 skipped**（beta.22 基线 472 passed ⇒ +4 钉）；`tests/test_atlas_check.py` 24 → **25 条**、`tests/test_e2e_console.py` 9 → **12 条**；变异 **M88**（判据退回「binary 存在即 ok」）/ **M89**（摘软链步）/ **M90**（摘 `global_note`）三枚咬合、还原逐字节一致；`install.sh` 自检 44 → **46 条**（+`_support/pw_runner.py`；并顺手补存量漏登记的 `_support/case_id.py`——它一直在装配面上却不在自检清单里）。

**落地文件**：`DESIGN.md`（D101）/ `shared/gates.md`（2.2 真跑行判据与钉 + 2.3 计数行）/ `shared/stack-profile.md`（`e2e.node_modules` 字段语义）/ `rings/e2e/reference.md` §7（运行器前置）/ `_support/pw_runner.py`（新）/ `scripts/atlas_check.py` / `scripts/e2e_console.py` / 两个 tests / `install.sh`。**未做**：未改生成器（生成期代表不了运行机器，运行器可解析性由消费者在起跑前判）。

### 📋 复发自动可见（DR4 口径 B）+「可执行性判据本体」写成流程门（D102；承接 issue #24）

**背景**：D101 那条属「**判据可被形态满足**」族（`#1/#4/#6/#7` 首批 beta.17 已修一轮，`#20` / `#24` 两轮复见）。而 DR4「同类 ≥3 次 ⇒ 需立机器门**或契约条款**」此前**全凭人工裁量**——族规模没人算、复发靠撞见。维护者 2026-10-17 拍板选项 **B**：两件都做。

- **口径 B（族规模）**：实现 = **单源模块** `duty-review/families.py`（原稿是 shell 内联 python —— 无钉、形状一漂即**静默归零**，而静默归零恰好让本机制要治的「复发靠撞见」原样回来），`scripts/duty_signals.sh` 只读调它。聚类单元 = `duty-review/bugs.md` 的段 + 段首「同根归纳」行，计数 = 段内 `#NN` 去重（上界近似），**升室判据 = 同根归纳在案 ∧ 案数 ≥3 ∧ 段内最近日期在近 30 天**；只满足前两项 ⇒ 记「族已静默」不升室（防同一族清算完还天天喊 = 红灯训练成噪声）。与既有**口径 A**（fix 类提交触达路径 30 天 ≥3，判**复发速率**）互补。实跑 = **3 族升室候选**（E2E 14 案 / 安装与装配 3 案 / 自感知 8 案）+ **1 族自动静默**（structure）。新增 `tests/test_duty_bug_families.py`（4 条：解析面 = 文件面 / 真实库数得出族规模 / 判定真值表 + 活跃窗边界 / 空输入不炸），变异 **M91**（计数正则退回行首 ⇒ 静默归零 ⇒ 钉红）；全量 **480 passed / 4 skipped**、测试文件 32 → **33**（gates 计数行同步）。
- **契约条款（语义项，明示不设机器判据）**：`shared/gates.md` 2.5 新增「**可执行性判据本体**」流程门——判据必须问「**能不能真的用**」，不得以「东西在不在 / 文字写没写」代替；这类前置判据须具备 ① 一次性功能性探针（真跑一次：import / `--list` / dry-run）② **反面包**（东西在、但用不了 ⇒ 必须红）③ 失败原因不得被吞。附同族先例六条与人工追问清单三条。
- **为什么不做通解**：判「判据 ≠ 性质」要读意图 ⇒ 语义，机器判不了；硬立通用门 = 用可被形态满足的门治可被形态满足的病（同族递归）。该族复发**都发生在老门老代码上**（纪律只覆盖「新增/修改门」那一刻）——机器门治不了「没人回头看」，故本决策只做「让复发被看见 + 给写门一把尺子」。
- **登记面**：`DESIGN.md` D102 / `shared/gates.md` 2.5 / `duty-review/README.md` §2+§4 / `scripts/duty_signals.sh` / `duty-review/bugs.md`（自感知段补「同根归纳」锚行——此前该族无锚，只能靠 E2E 段虚高计数间接看见）。

### 🪲 「E2E 真跑」门：标量取值剥行内注释（issue #25；D94 ③ 残余的现场实证）

**现场**：百炼/v2前端全量门（重装配到 D101 后首跑）—— `e2e.reset 失败（exit 127）：/bin/sh: null: command not found`。`stack-profile.yaml` 写的是 `reset: null   # 真跑前靶场重置 shell 命令串`（**合法 YAML**：`#` 前有空白 ⇒ 行内注释），门把注释整段当值去执行 ⇒ **假红，且在跑到用例之前**（真跑还没开始，「谁红、为什么红」两件事一起被错认）。

**修法**：`scripts/atlas_check.py` 的 `check_e2e` 四处标量取值（`cases_dir` / `app_base_url` / `reset` / `node_modules`）统一过内核 `strip_inline_comment`（与 D94 **同一函数对象**；本文件首次引入该内核依赖）。此前四处各用正则直取 ⇒ 正是 D94 ③ 明写「其余文本期门仍在本次收敛面之外，登记为残余」的那一类。

**钉与取证**：`tests/test_atlas_check.py` 25 → **27 条**（双侧：注释不得污染取值 ⇒ `reset: null # 说明` 不执行；真写的发令必须照发 ⇒ `reset: echo …` 落文件 —— 防「把门修哑」）；变异 **M92**（四处取值退回 `m.group(1)` ⇒ 红，还原逐字节一致）；`pytest tests -q` ⇒ **482 passed / 4 skipped**。

**残留（仍开，非本批）**：全源包其余剥注释站点未收（`validators/validate_e2e_index.py` 10 处手写 `split("#",1)[0].strip()` 等）⇒ D94 ③ 的待办**部分**清偿、未字面全真；**新增观察**：`reset` 取值清洗用 `.strip("\"'")`（两端同时剥，非「剥成对引号」）⇒ 结尾带引号的合法发令会被吃一个字符（无现场证据，未改，登记备查）。

### 📋 `e2e.app_login` 不开第四形态：不可自动预置的靶场走「人工会话取出」**描述路径**（D103；issue #26）

**现场**（百炼/v2前端真跑准备日）：靶场**有访问门**但三态**都装不下** —— 图形验证码（`login_captcha`）+ 服务端 **cookie 会话**（`COOKIE_JSESSIONID`）+ 登录**响应体无令牌**（`data` 是 URL 串）；而 `validate_stack_profile` 只喊「请声明」⇒ **死胡同**（真跑门已能跑到用例，三条红全在未登录态）。

**定案（维护者拍板原话）**：「我想让 ai 主动给人生成这种类似的命令，然后登录完就完全没问题了」+「不用非要机器门吧，描述不是也可以」⇒ **不加字段、不加门**，落**描述 + 出路文案**：

- `rings/e2e/reference.md` §7.1 增「**人工会话取出（描述路径，非机器门）**」节：AI 主动给人 `playwright codegen --save-storage=<e2e.scripts_dir>/.atlas-auth/state.json "<e2e.app_base_url>"`，人登录一次；**四条纪律** = 关窗才落盘 / 会话短命令要**立即**跑 / `<scripts_dir>/.gitignore` 已含 `.atlas-auth/` 且生成器 setup 有**幂等守卫**（无凭据 + 已有合法 state ⇒ 保留，不覆盖人的会话）/ 它是**运行期凭据不是应然资产**。
- `shared/stack-profile.md` §2：`app_login` 行注明「**三态之外不设第四态**」。
- `validate_stack_profile` 的 WARN：由「请声明」改为**给出路**（含命令原型）；钉 `test_stack_profile_login_unstated_warn_gives_a_way_out`（`tests/test_validators.py` 112 → **113 条**）+ 变异 **M93**（把出路换成一句空话 ⇒ 红；还原逐字节一致）。
- **对 D80 ② 的注记（显式登记，不静默）**：D80 的「段缺失不再是合法降级 ⇒ 升档 = `not_ready: app_login`」与本行**相抵于一类项目**（有门但无形态可声明）——该升档落地时**须先把这一类排除**，否则会把「如实未声明」罚成 `not_ready`（`shared/gates.md` 2.2 行已登记该相抵点）。

**被否**：补第四形态 `manual`/`session_import`（契约增量四处同改 + 把**不可复现**固化成标准姿势）；把这类靶场塞进 `real`（一个形态说两件事）；用 `mode: none` 充数（与事实相反）。

**能力边界（不得 oversell）**：该路径**不可复现**（每轮要人登录 ⇒ CI 上不可用）、会话短命 ⇒ 是**兜底**而非 `app_login` 的替代形态；**无机器判据**，如实登记为纪律与盲区面。

**取证**：`pytest tests -q` ⇒ **483 passed / 4 skipped**。

### 🪲 变异证明**证据形态**补强：报告必须含注入 diff（独立评审驱动；M88/M90 复验）

**来源**：`proposals/REVIEW-2026-10-17-source-batch.md`（独立评审，干净上下文）判「同批 M88/M90 的变异证据**不足以支撑自述机制**，全批缺注入 diff ⇒ 独立复现性不足」。本条只动**证据面**，不动任何判定逻辑。

- **工具**（`scripts/mutation_proof.py`）：报告新增 **`## 注入 diff`** 段（`injected_diff()`，`difflib` unified diff ±3 行）——没有它，「反向破坏的是不是自述那一处」无法独立复现，证据止于作者自述。四段协议不变。
- **M88 复验（红因错位已修）**：原报告红因实为**夹具假 `Proc` 缺 `stderr`** ⇒ `atlas_check.run()`（`:122`）崩，**从未触到 status 断言** ⇒ 钉子会响但机制未被证明。六处假 `Proc` 补 `stderr=""` 后重跑：红因已对齐为「status 仍 `FAIL`、但 detail 退化成『无结果』」= **判据被绕过导致真原因丢失**本身。
- **M90 复验**：断言补具名消息（原为空 `AssertionError:`），报告现含注入描述 + diff ⇒ 与 M89 共用用例但**注入面不同**，可辨。
- **M88–M93 六枚全部带 diff 重跑**：`/tmp/atlas-mutation-2026-10-17/`（每份含原/后 sha256 + 基线 + **注入 diff** + 注入后 + 还原后）。
- **钉**：`tests/test_tools.py::test_mutation_proof_happy_path` 补三条断言（报告含 `## 注入 diff` / `-ok` / `+bad`）⇒ 工具能力不会静默丢。
- **登记面**：`shared/gates.md` 2.5「变异证明」行（查什么 + 假绿测试列）与 2.2「E2E 真跑」行（复验注记）。
- **取证**：`pytest tests -q` ⇒ **483 passed / 4 skipped**。

### 🔧 E2E：宿主注入型 base query 由生成物转发（D104；issue #27；两轮独立评审后落刀）

**病灶**：某类应用把宿主注入的前提（tenant）**只从 `window.location.search` 读**（无 sessionStorage 回落）⇒ `会话:` 通道（D89，sessionStorage）**送不到**；`goto` 又不得带 `?`（§5.7）；而 base 一旦带 query，**绝对路径会丢 query**（`new URL('/console/#/x', '…?switchAgent=7202')` ⇒ query 消失）。三条各自成立 ⇒ 无合法写法 ⇒ 真跑导航落到「请选择业务空间」，白屏假红。

**两轮评审**：`proposals/REVIEW-2026-10-17-source-batch.md`（2 MUST / 5 SHOULD）+ `proposals/REVIEW-2026-10-17-Bprime.md`（10 MUST / 2 SHOULD / 3 OBSERVE）。

- **第一案 A 被落刀实测推翻**：让路由列允许 `#/…` 相对形态（`new URL('#/x', base)` 能保住 base 的 path+query），但 `.atlas-case` 里 `goto #/…` 的 `#` 前有空格 ⇒ 按 D94 行内注释语义被截断成 `'goto'`（`守卫:` 标量同样）⇒ **物理不可写**；救它要改 D94 刚收敛的共享注释语义（`proposals/RFC-20261017-01` §9.1）。
- **定案 B′（评审建议的生成期纯函数变换，不是运行期助手）**：路由列保持**路径形态**（`/console/#/app/agent/detail`，`#` 紧邻 `/` ⇒ 不被注释吞）⇒ 上一轮评审的四处消费者**无需改**；改由**生成期**把 base 的 query 并进**三处**导航发射面（step `goto` / 元素齐全守卫 / 零步基线 `data.url`），单源 = 新增 `_support/url_merge.py`；控制台手工「打开」（**第五消费者**）的 `base + path` 拼接同步修正为 `origin + 合并路径`。
- **口径三条**：base 无 query ⇒ 生成物**逐字节零变化**；`ATLAS_BASE_URL` **只覆盖 host、不覆盖 base 的 query**；**边界明示**——base query 成为前提后，「它缺席时」的行为无法用同一份用例表达（`会话:`/`auth: none` 不同消费面，不构成逃逸口），要 opt-out 须另起决策行（触 D99）。
- **落刀现场补一处（D104 ⑦，D94 ③ 残余清偿）**：step 的 `goto` 曾丢 hash 段 —— `parse_line` 用 `line.partition("#")`（任何 `#` 都截断，D94 ② 的列表项例外），路径形态 `/console/#/…` 被砍成 `/console/`；改走内核 `strip_inline_comment` 后值保真、尾随说明照剥（改判 D94 ② 该例外，旧行号 + 新证据已登记）。余两处 `partition("#")` 无现场证据、未动。
- **钉与变异**：值保真（含列表项）/ 三处齐并 / 无 query 零变化 / 控制台绝对地址；变异 **MB1/MB2/MB3/MB4** 四枚咬合、还原逐字节一致（报告在 `/tmp/atlas-mutation-2026-10-17/`，含注入 diff）。
- **取证**：`pytest tests -q` ⇒ **487 passed / 4 skipped**；`install.sh` 自检 46 → **47 条**（+`_support/url_merge.py`）。
- **登记面**：`DESIGN.md` D104 / `rings/e2e/reference.md` §3.2 + §5.5 / `shared/stack-profile.md` §2 / `shared/gates.md`（`生成物最新` 零变化钉 + 2.2 真跑行）/ `duty-review/bugs.md` #27。

### ⏱️ E2E 断言超时下限：生成的运行器配置必须声明 `expect.timeout`（D105；issue #28）

**现场**（#27 落地后）：三处导航 URL 全对、元素**真在**（探针实测 `disabled=true` + 合规 `aria-label`），真跑仍 `3 failed 1 passed`。根因 = 生成的 `playwright.config.ts` **没有 `expect` 段** ⇒ 继承 Playwright **默认 5s**，而该应用首屏实测 **14,184 ms**（dev bundle 13.8MB）⇒「元素还没渲染」被误判成「元素不存在」= **假红**。

- **定案**：生成器在两处 config 分支发射 `expect: { timeout: Number(process.env.ATLAS_EXPECT_TIMEOUT ?? 20_000) }`。
- **它不是「固定等待」**：`expect` 是轮询式 auto-wait，本改只抬**上限**（不引入 sleep，不破 §5.5 禁令）。
- **被否**：只给守卫加 timeout（其余断言仍 5s）；调 test 超时（兜底不解决断言级假红）；固定 sleep（契约明禁）。
- **代价（如实）**：真失败从 5s 变 20s 才红；慢环境可用 `ATLAS_EXPECT_TIMEOUT` 调低。
- **钉与变异**：`test_runner_config_declares_expect_timeout_floor` + 变异 **MB5**（摘发射 ⇒ 红，还原逐字节一致）。
- **取证**：`pytest tests -q` ⇒ **488 passed / 4 skipped**。

### 🧭 E2E 执行入口的 cwd 口径统一：真跑门改以 `<scripts_dir>` 为 cwd（D106；issue #29）

**现场**：#27 / #28 落地后真跑仍 `3 failed 1 passed`，而**同一份产物** `cd scripts` 直跑 **8.2s 全绿**。差异 = **cwd**：生成物里的相对路径（`storageState: ".atlas-auth/state.json"`、`outputDir: ".atlas-run"`、mock fixture）**全是 cwd 相对**的，`atlas_check` 却用 `cwd=项目根` + `-c <相对路径>` 跑 ⇒ storageState 被解析到 `<root>/.atlas-auth/`（**并在那儿写下空 state**，实测 `{"cookies":[],"origins":[]}`）⇒ 读不到人工会话 ⇒ 未登录态跑用例 ⇒ 断言等满 20s **假红**。控制台本来就是 `cd scripts` 再跑。

- **定案**：真跑门改 `cwd=<scripts_dir>` + `-c playwright.config.ts`（与执行器同一口径）；契约侧新增「**执行 cwd（硬）**」条。
- **被否**：把生成物相对路径改成绝对路径（派生件带机器绝对路径 ⇒ 不可移植、破「生成物 = 确定性派生物」）；只修 setup 的 state 路径（其余相对路径仍漂）。
- **教训（写进 D106 ④）**：**「同一产物在两个入口下跑出不同结论」先查 cwd / 环境**，否则会把执行器差异误判成用例或实现缺陷（本轮先误判为超时不足——由 D105 兜住超时面——再查出真因）。
- **钉与变异**：`test_check_e2e_runs_with_scripts_dir_as_cwd`（截 `run()` 的 (cmd, cwd)）+ 变异 **MB6**（退回 root ⇒ 红，还原逐字节一致）。
- **取证**：`pytest tests -q` ⇒ **489 passed / 4 skipped**。

### 🧪 零步基线的每个探针必须「缺席即判不成立」（D107；issue #30）

**现场**：`atlas_check --page app-agent-detail` ⇒ 两条真用例全绿，唯零步基线 `Test timeout of 30000ms exceeded`。带参页面的页级路由本就不渲染详情（`D104` 允许的形态），而 `attr` 探针发射 `getByTestId(t).first().getAttribute(n)` —— **没有 `count()` 守卫**，Playwright 对**未挂载**元素的 `getAttribute` 会等到默认超时 ⇒ 4 探针 × 2 趟撑爆 test 预算。契约 §5.5 早已明写「基线探不到元素按 `null = 不成立` 处理」⇒ **等挂载 = 违约**。

- **定案**：`attr` 探针加 `count() > 0 &&` 前置（缺席 ⇒ `false` = 不成立）；并升为**生成器通用不变式**：任何探针表达式都必须带缺席守卫（`count()) > 0` / `tsVis(` / `tsVisible(` / `atlasValueOf(`）。
- **被否**：加大 test 超时（把等挂载合法化）；带参页面跳过基线（§5.5 已选择回 `null`）；只在项目侧声明 `守卫:`（那是资产选择题，不修 atlas 违约面）。
- **钉与变异**：`test_zero_step_probes_never_wait_for_attachment`（对**全部**探针做通用守卫检查）+ 变异 **MB7**。
- **出库**：探针行为属**运行面** ⇒ 待下一轮真跑复验后出库。
- **取证**：`pytest tests -q` ⇒ **490 passed / 4 skipped**。

### 🧹 D94 ③ 残余清偿：剥注释口径**全域单源**（`D94 ⑥`；MB8/MB9）

D94 当初把「其余文本期门」登记为残余（改口径会变动其它门的既有判定）。本批一次清偿：

| 面 | 原状 | 改法 |
|---|---|---|
| `validators/validate_e2e_index.py` 的 `_code()` | `line.split("#", 1)[0].strip()` = **第二份口径**（任何 `#` 都截断） | 走内核 `strip_inline_comment` |
| 同文件 **9 处**内联 `split("#", 1)[0]` | 同上 | 全改 `_code(...)` |
| `scripts/gen_e2e_scripts.py` **3 处**内联 `split("#", 1)[0]` | 同上（本批结构钉抓出来的，原清单没数到） | 全改 `strip_inline_comment(...)` |
| `_parse_mock_line` 的 `partition("#")` | 同上 | 走内核 |
| `initial:` 理由检测的 `partition("#")` | 撞上断言值里的 `#`（如 `/console/#/x`）⇒ 把**路径尾巴当理由** = **假「有理由」**（假 PASS） | 走内核，理由 = **真注释**之后的内容 |
| `e2e.reset` 取值清洗 `.strip("\"\'")` | 从**两端**剥集合内任意字符 ⇒ 结尾带引号的合法发令被吃掉一个字符（静默改义） | 只剥**成对**引号（`_reset_command`） |

- **钉**：**结构钉**（行解析器的**代码行**里不得出现 `split("#"` —— 它当场抓出 3 处漏网）+ `initial:` 假理由**双侧**（无真理由 ⇒ WARN / 有真理由 ⇒ PASS）+ `_code` 保真 + `_reset_command` 行为（**穿门实际调用的那个函数**，不钉 helper 本体）。
- **变异**：**MB8**（`_code` 退回 split ⇒ 结构钉 + 假理由钉红）· **MB9**（`_reset_command` 退回两端同剥 ⇒ 红因正是「结尾引号被吃」）。
- **残留**：**无** —— D94 ③「剥注释全局一个函数对象」从「收敛面内成立」变为**字面全真**。
- **取证**：`pytest tests -q` ⇒ **494 passed / 4 skipped**（`test_validators` 114→116、`test_atlas_check` 28→29）。

## [v0.1.0-beta.22] - 2026-10-17

### ⚙️ E2E 生成链第三动能 `dispatch` + 台账收口三件（D98/D99/D100；v3 定形首跑全绿）

**背景**：v3 platform-frontend 切片定形首跑四轮迭代（2026-10-16 首跑 7/11 → 四跑聚焦）。004「连发新增 → 点选 → 删除」复跑复现，暴露「常态遮罩 + 入场动画」表面下 **force/native 双模双灭**（force 点击在动画窗口被吞 5s 轮询不动；native 因可点性检查永不过而整用例挂死）；黑盒探针定界（动画窗内直发两删连中）后维护者拍板新增第三动能。同日**产品侧（spark-flow）修复便利贴编辑内容保存管道**（追路探针 A/B 双版复核：零停顿链贴纸+内容双落库），净场协议（清零 → 静置 >15s 节流窗 → 复清）复跑 **11/11 全绿**，留档采纳仓 `product/e2e/reviews/2026-10-17/`。

**契约与生成器（D98 `dispatch` 动词）**：
- `rings/e2e/reference.md` §5.5 新增 `dispatch <tid>`：React 合成事件直发——`dispatchEvent('click')`，**不经 hit-testing / 不做可点性检查**，不追加 force（绕行本义无此概念）；适用边界（硬）与 `native` 同家族——被测属性是「可操作性 / 不可交互 / 用户不可达」的用例**不得用**（可点性绕过 ⇒ 无法证伪）；**值域封闭**：无第三位，出现任何取值 ⇒ 校验器 FAIL + 生成器报错中止。
- `scripts/gen_e2e_scripts.py`：`ACTION_VERBS` +1 词条（守恒样例表同步）、发射分支 + 值域报错；`validators/validate_e2e_index.py`：词表同步 + 值域邻位 FAIL（文本期双保险——兼治「旧安装副本对陌生第三词静默吸收」，v3 现场实证）。
- 变异 **M87**：摘 dispatch 发射分支 ⇒ 发射钉红，还原逐字节一致（sha `348d8316…`）；钉子 `test_dispatch_verb_emits_synthetic_event_without_force` + `test_dispatch_verb_value_domain_in_index_gate`；`tests/test_validators.py` **112 条**（gates 行计数同步）。

**台账收口**：
- `DESIGN.md` §13①：协议定形首跑**已完成**（2026-10-17 v3 全片 11/11）；确知仍开 = E0 产物残留重生成（绑真跑准备日）。
- **D99（原 §14 首行）**：`stack-profile.yaml` 字段集**定稿**——冻结现行实现实收面为 v1（读取面 `_support/stack_profile.py` ⇔ 声明面 `shared/stack-profile.md` §3 对账即清单），后续字段变更一律起独立决策行；两栏制不采（第二真相源，D86 同族）。
- **D100（原 §14 第二行）**：git pre-commit 校验兜底**不启用**——校验靠显式跑（`pytest tests/` 全量 + `scripts/atlas_check.py` 前闸），启用留待 CI 一起落（D72 ④ 前置形态同步收口）；pytest 最小钩不采（维护者明示接受「跳过验证直接提交」窗口风险）。
- `shared/gates.md` 2.2「E2E 真跑」行补**第 2 次咬合 + 定形全片证据**（2026-10-17 v3，逐格纪律：只升本行）。

**被否 / 边界**：固定 sleep（「共享靶场必飘 ⇒ 假绿通道」原判据不变）；产品侧 settle/防抖（本条不约束 spark-flow，005 的内容缺陷由产品自修走）；005 用例降级只证贴纸本体（案 6 备选 B 留档未启用）。

**内部运营**：`duty-review/` 三件（README 巡检协议 + QUEUE 决策队列 + bugs.md 按环分类存量 bug 库——未随包分发）与 `scripts/duty_signals.sh`（只读信号收集，随包）上线——每日 20:30 定时巡检，DR1–DR5 拍板判据切断「AI 提题 → AI 评审 → AI 拍板」无人在环闭环；bugs.md 全部「已修·待复验」条目当日真跑复验出库（007/#R2/004/006/005）。

---

## [v0.1.0-beta.21] - 2026-10-16

### 🪲 E2E 生成链四处缺陷闭环：标量注释污染 · 元素守卫空转 · 守卫门不剥注释 · `force` 与被测属性相抵（Issue #R1–#R4 / D94–D97）

**背景**：卢森堡文件上传禁用需求的 E2E 环执行期间撞出四条链路缺陷。合起来才致命的一环：R1 制造污染 → R3 的门把污染判成 PASS ⇒ **无门可见**，污染直达 Playwright 的 URL 字面量。

**修复（源包）**：

- **R1/D94（标量注释污染 ⇒ 剥注释收敛为单源出口）**：`_support/case_block.py` 的**标量键分支**改经内核 `_support/stack_profile.strip_inline_comment`（经包内 bootstrap 取用**同一函数对象**，不新增第二份实现）；`validators/validate_e2e_index.py` 的 `goto` 门两处 + `会话` 门手写 `split("#", 1)[0].strip()` 收敛为同一函数。**列表项逐字节不变** —— 列表项的 `#` 是给人读的 note，由消费侧 `parse_line` 单点消费（docstring 写明「标量剥 / 列表项不剥」的理由，防下一轮再被误判为口径分裂而改坏）。
- **R3/D94（守卫门自带剥注释）**：`validators/validate_e2e_index.py` 的 `守卫` 门内取值路径先经同一 `strip_inline_comment` 再进 `_route_hit`（与 `goto` 门 / `会话` 门对齐）。**能力边界**：不关闭「合法前缀 + **无注释的真垃圾尾**」（`/x/1/FUZZY` 仍 PASS，需值形态判据 + 契约增量，登记为独立待办）；前缀命中口径不动。
- **R2/R2'/D95（元素齐全守卫空转 ⇒ 回归契约正文，⚠ 行为恢复）**：`scripts/gen_e2e_scripts.py` 的守卫 id 面从 `case["step"][0]`（首步为 `goto`/`refresh` 时为**空表** ⇒ 守卫静默消失）**回归** `case.get("testid")`（= 契约 §7.1「每条用例的 `testid:` 清单守卫」的应然清单）。
  **⚠ 这是对采用方的行为恢复，非纯 bugfix**：未被契约合规（无 `hidden` 占位槽，`rings/e2e/reference.md` §4）的动态元素守卫会**开始真红** —— 那是正确反馈，不是回归；静态侧由 `validate_testids.py` 的「应然落点 / 常驻槽位」门前置拦截，二者互为双保险。
- **R4/D96（`force` 与被测属性相抵）**：`rings/e2e/reference.md` §5.5 的 `click` / `hover` 条目补**缺省 `{ force: true }` 的授权 + 适用边界（硬）+ `native` 步级开关 + 值域封闭**；`scripts/gen_e2e_scripts.py` 的 `click`/`hover` 读第三位，`native` ⇒ 不追加 `force`（保留 `.first()` 的 strict-mode 修复）；校验器 `step 动词合法` 邻位新增「step 开关取值合法」（坏值 ⇒ FAIL，与生成器中止双保险）。
- **S1/D97（同类未爆现场：零步基线侧）**：零步基线探针的 `case_testids` 逐项经同一 `strip_inline_comment`（否则与走已剥 `parse_line` 的 `step_operated_testids` 集比对时会静默不命中 ⇒ F24 规则二的「纯在场守卫豁免」失效）。
- **R1 同类（守卫面侧，`check` 复核 C3）**：`scripts/gen_e2e_scripts.py` 的元素守卫 id 面逐项经同一 `strip_inline_comment`（`testid:` 项与 `step:` 项同形，可带行内说明；不剥则守卫面发射带注释的 id ⇒ `toHaveCount(1)` 恒不命中 ⇒ 假红）。至此 `case["testid"]` 的三个消费者（守卫面 / 零步基线探针 / 应然落点门前置）口径一致。

**证据纪律**：六条修复各带「坏输入必红 → 还原后绿（逐字节一致）」成对证据（变异 **M79–M84 / M86**）；重定向尺子而非删断言（原把空表钉成期望的 `test_guard_only_watches_first_step_target` 改为断应然清单）；`tests/test_suite_hygiene.py` 不回归。

**独立复核（`trellis-check`，2026-10-16）**：自行复跑 M79/M83/M84 三条变异（未用作者自备工具）⇒ 3/3 成立（逐字节还原 sha256 前后一致）；逐条读 `git diff tests/` ⇒ 未见解重弱化（3 条被删断言均在新增处有对应物，无 `or True`、无新增 `skip`/`xfail`）；同时抓出两处**引证错误**（生成物 diff 行数夸大 24→实为 18；残留行号清单少报 10 处实况）——已在本版按实况订正。

- `_support/case_block.py` / `validators/validate_e2e_index.py` / `scripts/gen_e2e_scripts.py`：剥注释单源收敛 + 守卫面回归 + `force` 开关 + F5 同类现场；
- `rings/e2e/reference.md` §5.5：`click` / `hover` 条目补默认 `force` 的授权 / 边界 / 开关 / 值域；
- `tests/test_shared_kernel.py`（+2：标量剥·列表项不剥 + `strip_inline_comment` 同一函数对象 `is` 钉）；`tests/test_gen_e2e_scripts.py`（尺子重定向 + 新增「首步 `goto` ⇒ 守卫非空」/ 守卫面剥注释 / `native` / 坏值中止 / F5 五条钉）；`tests/test_validators.py`（+2：守卫门剥注释绕过 `parse_block` 的钉 + 开关值域 FAIL 钉）；

**未做（登记为独立待办，非本版范围）**：

- **值形态判据**：`/x/1/FUZZY` 这类「合法前缀 + **无注释的真垃圾尾**」仍判 PASS（需在 `_route_hit` 前叠「值形态」判据 + `reference.md` §8.2 契约增量；当前前缀命中口径是有意设计，单独收紧会把合法带参路径打红）。
- **其余文本期门的剥注释口径收敛**：`validators/validate_e2e_index.py` 仍有 **10 处**手写 `split("#", 1)[0].strip()`（139/271/722/732/763/780/812/824/833/856；全源包共 17 处），与内核口径**不等价**（内核认引号 + 要求 `#` 前有空白）——改动会变其它门的既有判定，不在本版签字面内。因此「剥注释全局一个函数对象」**在本次收敛面内成立**（`is` 已证），**非全局字面全真**。
- `DESIGN.md`：D94–D97 决策行（含 F2 的「行为恢复」措辞与 R3 的能力边界登记）。

## [v0.1.0-beta.20] - 2026-10-16

### 🔧 装配器语义两案：干跑不落版本戳 + 脏树守卫分「已跟踪/未跟踪」两语义 (Issue #21/#22: F54/F55, D92/D93)

**背景**：两条 §15 自感知上报（tool-semantic，2026-10-16 14:50）同指 `install.sh` 装配器的「断言语义被形态短路」。① issue #21：版本戳落盘是全脚本唯一的裸写（`run()` 外、无 `DRY_RUN` 判据），而守卫挂干跑放行下 ⇒ `--update --dry-run` 干跑即真写 `.atlas/VERSION`（载荷一文件未拷），配合一次被守卫拒住的真跑 = 副本「戳新 / 内容旧」，且 `atlas_check` 的装配版本门是**自写自读闭环**（只比戳与源包摘要），读到新戳报 ok「一致」——对账门被一次干跑洗成假绿；干跑**首装**还经 `stamp_file` 的 `mkdir` 残留 `<target>/.atlas/`，卡住随后的真首装（临时守卫判「已装配过」恒拒）。② issue #22：旧守卫只读 porcelain 的**路径列**，`.atlas/` 整目录未跟踪被 git 折叠成 `?? .atlas/` 后照被 `.atlas/*` 模式命中 ⇒ 守卫恒拒 ⇒ `--force` 被逼成 `--update` 的常规前缀——守卫真正要护的东西（副本侧未提交的线束改动）反而失去保护（issue 现场证据：副本与源包实差仅 3 文件 + `__pycache__`，并无需要保护的本地改动）。

**修复**：①（D92/F54）戳写入整体挂干跑闸门——干跑只出声 `[dry-run] 装配版本戳（未落盘）`；真跑路径逐字节不变（落戳仍最后一步、失败仍 F37 硬错）；不采「包进 run()」（`run()` 对裸 heredoc 管段不生效，是假闸门）。②（D93/F55）守卫读**整行** porcelain（XY 状态列 + 路径），状态 `??` 进未跟踪桶、其余进脏桶：脏桶非空 ⇒ F34 行为逐字节不变（拒 / `--force` 越过，文案保留）；未跟踪桶非空且脏桶为空 ⇒ **WARN 放行**，文案**双摘要可见化**（副本 `.atlas/VERSION` 首行 ⇔ 当前源包 `pkg_digest` 摘要同录出声）+ 回灌出路先行（ATLAS-UPSTREAM.md / `scripts/backflow.py`）；两桶皆非空 ⇒ 拒优先，拒通知并录未跟踪项。`--force` 语义未漂移，仍 = 越过拒绝的 exceptional 姿势。

**取舍记录**：评审 B-1（major）首选「副本戳 == 当前源包摘要才放行、否则回落拒」不采——npm 升级链路最常见形态恰是「未跟踪且已过期」，每次合法升级被逼 `--force` = issue 病灶复现；采纳下限 = 双摘要可见化让丢失风险出声。issue 建议③（给装配版本门加副本内容抽检）不采并留档——副本清单可比口径（副本本地改动 / VERSION 自环 / `runs/` / `__pycache__`）未立案就上判据 ⇒ 回灌批在路即 WARN 风暴，留待独立 RFC。

- `install.sh`：守卫两语义拆分（新增 `compute_src_digest`）+ 戳挂干跑闸 + 头部用法注释补守卫语义；
- `tests/test_install_selfcheck.py`：+2 集成钉（干跑两态双证 = 存量 VERSION 逐字节不变 + 全新 target 无 `.atlas` 残留；未跟踪放行 + 双摘要文案 + 已跟踪拒回归 + F34 文案保留）；变异 **M77**（摘干跑闸）/ **M78**（未跟踪桶改指脏桶）均红，还原逐字节一致（post-batch sha `ee5ac3d0…`）；
- `scripts/gen_e2e_scripts.py`：Playwright 点击与悬停动作默认追加 `{ force: true }`，避免真实 UI 中由于悬浮遮罩、动画或父容器事件拦截导致的动作执行超时；
- `shared/gates.md`：「装配版本」行 + 「tests/test_install_selfcheck.py」行各补 F54/F55/M77/M78 登记；`DESIGN.md` D92/D93；`proposals/RFC-20261016-03-dryrun-stamp-and-untracked-guard.md`（v2，含独立评审处置表 §6：1 major + 6 minor/suggestion 全处置）。

---

## [v0.1.0-beta.19] - 2026-10-16

### 🔧 生成器抗脆弱增强：动态元素守卫解死锁 + Playwright Strict Mode 兼容 + 登录态幂等保护 (`scripts/gen_e2e_scripts.py`)

- **前置守卫解死锁**：前置在场守卫仅断言 `step[0]` 的操作目标，动态生成的 testid 不再被前置判定死锁；若 `step[0]` 为 `goto`/`refresh` 等无 testid 操作，守卫安全为空。
- **Strict Mode 鲁棒性兼容**：单体动作与单体状态断言（`click`/`fill`/`visible`/`text` 等）统一发射 `.first()` / `.filter({ hasText: ... }).first()`，彻底消除界面中多实例同名元素导致的 Playwright strict mode violation 异常；`count` 断言保持原样。
- **登录态持久化保护**：生成器的 `auth setup` 脚本在 `stateFile`（如 `state.json`）已存在且非空时跳过覆写，保护开发者录制或现场生成的真实会话不被重跑覆盖。

---

### 🔧 包自检门前置降级 —— 缺 `.atlas/tests` 记 `SKIP`，不再恒红 (Issue #17: F53, D91)

**背景（残余面）**：issue #17 的装配面根因（`package.json.files` 漏 `tests` ⇒ 经 npm 装配的项目恒无 `.atlas/tests`）已在本日 beta.18 批（D86/F47）修掉，但 `scripts/atlas_check.py` 的包自检门（`check_factory`）本身**无前置判据**：存量装配（beta.17 及以前发行版的 npm 装配态）与源包开发态（仓根无 `.atlas/`）下 `pytest .atlas/tests` 收集失败（退出码 4）⇒ 全量模式恒红 `FAIL`，而 `--fast` 一跑就 OK——同一扇门两条路给两个相反结论（「红灯训练成噪声」族）。另有一个评审实出的现存假绿：`.atlas/tests` 被**文件**占用（装配损坏）时 pytest 收集 0 条退出码 0 ⇒ 被判 `ok`。

- **前置判据**：`.atlas/tests` **不是目录**（不存在 / 被文件占用）⇒ **`SKIP`**（不进 `failures`、不压垮整体判定），文案两层 = 判据面（实测路径 + 旧发行版装配态 / 源包开发态 / 装配损坏三形态点名）+ 出路（源包 `pytest tests`；项目侧重装走齐 `install.sh` / `atlas upgrade`）。同文件三态先例：`_GATE_PRECONDITIONS` / `GEN_NOT_READY`。
- **目录在场 ⇒ 行为逐字节不变**：真跑 pytest，真红仍 `FAIL`——降级只吃「断言对象不在场」这一种，防把真失败一并洗绿。
- **评审（tech-proposal-reviewer，1 blocking + 5 major/minor 修后采纳）**：blocking 件 = `DESIGN.md` D86 曾在根因未修时明文否决「遇缺就 SKIP」——按**收窄**处置而非推翻：D91 单列 + D86 行尾收窄注记，并把「装配面根因（装配三表同步）永远不得改靠 SKIP 吸收」单独立句；其余 = file 形态一道覆盖（上假绿关闭）、pytest 可用性盲区进门册「不查什么」、出路动作词齐组进钉、变异号登记、在场零用例（`no tests ran`）取舍显式化。
- **钉**：A-1（三形态 SKIP + 出路词齐组：`pytest tests` / `install.sh` / `atlas upgrade`）+ A-2（反面钉：目录在场注入必红 ⇒ 仍 `FAIL`）；变异 **M76**（前置分支置死 ⇒ A-1 红；还原逐字节一致，sha `2494e04f525be144`）。
- **登记补遗**：发版口径收拢为单版本——本条目一次性收录当日五个批次（F49–F53）的全部内容；另将 F49–F52 批已被占用而未落册的 **D87–D90 四行决策补记进 `DESIGN.md`**（内容自各批提交正文还原）。

**取证**：`tests/test_atlas_check.py` 22 → 24 条全绿；`pytest tests -q` ⇒ **455 passed / 4 skipped**（落地前基线 453 passed / 4 skipped，+2 钉无红）；`scripts/atlas_check.py --fast` 源包态自证 OK；`tests/test_canonical_consistency.py` 9 绿（计数 24 条为 pytest 实收口径）。登记面：`proposals/RFC-20261016-02-factory-gate-precondition.md`（v2 含评审处置 §6）、`shared/gates.md` 2.2 对齐测试行、`DESIGN.md` D91 + D86 收窄注记。

---

### 🔧 `守卫:` 路径 —— 元素齐全守卫在带参页面上不再导航到匹配不上的地址 (Issue #23: F52, D90)

**背景（两条条文合取后不可用）**：契约 §3.1 明定「带参路由取**业务段**」（`/projects` 而非 `/projects/:id`）⇒ 索引页面表 `路由` 列**按设计**不承载路径参数；而生成器 `page_urls()` 把该列当**唯一 URL 来源**，用于用例体开头的**元素齐全守卫**导航。带参页面的守卫因此落到路由匹配不上的地址：页面不渲染 ⇒ 守卫在 `goto` 后即红，用例自身的带参 `goto` 来不及生效。同一列还被 §8.2 的「`goto` 路径 ∈ 页面表」门当**前缀锚**用 ⇒ **一个字段被两种相反语义的用途消费**。

- **契约 §5.5 新增可选标量键 `守卫:`**：值 = 一条具体路径，生成器的**守卫导航**改用它；**缺省回落页面表 `路由` 列** ⇒ **对无参页面逐字节零变化**（零变化承诺同 §5.8）。
- **值仍不得私藏于分片**：`守卫:` 必须命中页面表 `路由` 列（口径同 §8.2：精确，或**非根路由**的子路径前缀命中）⇒ 新门行 **「守卫 路径 ∈ 页面表」**；判定逻辑抽成 `_route_hit()` 与 `goto` 路径门**共用**（同一套口径，避免两处各写一遍）。
- **零步基线仍用页面表 `路由`**：本字段是用例级的（同页不同用例可指不同实例），基线是页级产物；基线在带参页面上探不到元素时按「null = 不成立」处理 ⇒ 不产生假阳性。
- **一处实现坑（已记入内核注释）**：`守卫` 是**标量键**，**不得**登记进 `_support/case_block.py` 的 `_BLOCK_KEYS` —— 该元组内每个键都初始化为 list，入了就变成数组（实测踩到：`case.get("守卫").strip()` 报 `'list' object has no attribute 'strip'`）。

**取证**：新增钉子 4 条 —— 校验器 2（正向 1：`/home/42` 前缀命中 `/home` ⇒ PASS；坏输入 1：页面表外路径 ⇒ FAIL）、生成器 2（**带 `守卫:` ⇒ 守卫导航用该具体路径**；**零变化承诺**：同一用例带/不带 `守卫:` 各生成一次，两份产物**只差那一行**且该行含 `page.goto(`）。源包全量 **453 passed / 0 failed / 4 skipped**。`shared/gates.md` 计数登记 106 → 108（该门本轮第四次咬合）。

---

### 🔧 会话前提：`会话:` 通道 —— 宿主注入型会话态成为可声明、可隔离、可机检的前提 (Issue #13: F51, D89)

**背景（现场实证）**：有类需求的**被测属性本身就是**「会话被宿主以某个注入参数载入 ⇒ 界面呈相应形态」（身份 / 租户 / 管控 / 灰度类标记）。契约原无通道：`goto` 带 `?` 即 FAIL（§5.7/§8.2）、`auth` 只管登录态、`seed:` 绑数据实体 ⇒ 这类用例只能写成散文 `precondition`，而断言在初始态即成立 ⇒ 撞 §5.6 R9 恒真禁制，两条豁免通道又都不适用。

- **契约 §5.5 新增可选字段 `会话:`**（`- <键>=<值>`）：**前提构造，等同 `step`**；生成器编译为**首屏导航前**注册的 `addInitScript`，写入 **`sessionStorage`**。
  - 为何是 `sessionStorage`（用户裁定 Q1-A）：`storageState` 只覆盖 localStorage，而它跳标签页 / 跳用例持续 ⇒ 会污染后续用例（含「不传参 ⇒ 保持可用」类**对照用例**）。代码注释里写明了这条理由，防后人「优化」成 localStorage。
  - **与 R9 的关系（关键）**：**零步基线不施加 `会话:`**（基线是独立生成的页级测试体）⇒ 依赖该前提的断言在基线（默认会话）下不成立，R9 自动满足，不必也不得去借 `initial:`。
- **取值优先级（用户裁定 Q2-C）**：用例声明的值兜底，运行期环境变量 `ATLAS_SESSION_<键规范化>` **优先覆盖**；两者皆空 ⇒ **运行期报错中止**（不静默跑成默认态 = 假绿）。敏感值只经环境进入。
- **键白名单 = `stack-profile.yaml` 的 `e2e.session_preset.keys`**（`shared/stack-profile.md` §2 新行）：白名单外 / 整段未声明 ⇒ **文本期 FAIL + 生成器中止**（双保险）。白名单是**项目级声明**，正是 §5.7 禁令的边界落点：会话 / 身份 / 权限 / 灰度类注入键是**前提**（与 `app_login` 预置会话同类），**数据实体状态仍只能用真实界面动作达到**——不得把「某个数据对象已存在」走私成会话键。
- **落点**：`rings/e2e/reference.md` §5.1/§5.5 + `shared/stack-profile.md` §2 + `_support/case_block.py`（`_BLOCK_KEYS` 增 `会话`）+ `_support/stack_profile.py`（`_E2E_SUBBLOCK_KEYS` 增 `session_preset`，并补**块列表**解析：`<键>:` + `- 项`，惰化物化 ⇒ 对既有 profile 零行为变化）+ `scripts/gen_e2e_scripts.py`（`atlasSessionPreset` helper + 发射先于 `page.goto` + 白名单中止）+ `validators/validate_stack_profile.py`（段/键形态两行）+ `validators/validate_e2e_index.py`（门行「会话 取值合法」）。

**取证**：新增钉子 8 条 —— 校验器 4（正向 1 / 坏输入 3）、生成器 4（发射先于首航 / 未声明白名单 ⇒ exit 2 / 键在白名单外 ⇒ exit 2 / **零步基线测试体里不得出现 `atlasSessionPreset`**）。源包 **449 passed / 0 failed / 4 skipped**。`shared/gates.md` 计数登记 102 → 106（该门本轮第三次咬合）。契约字段登记门亦咬合一次：生成器先引用了 `e2e.session_preset` 而 §2 未声明 ⇒ 红，按门要求补契约后才复绿。

---

### 🔧 应然落点：应然 testid 的承载元素成为声明式、可机检的资产 (Issue #20: F50, D88)

> 本批动 `rings/e2e/reference.md` §5.1/§5.5、`_support/case_block.py`、`validators/validate_testids.py`。

**背景（现场实证）**：应然 testid 清单取自 AC 文字，而双向集合门只比「值集合相等」⇒ 一个**永不渲染的死字面量**就能把门凑绿而用例仍红。真实案例：某需求三条应然 id 里有两条所描述的控件在该产品里**根本不存在**（该类型控件在对应面板只渲染一句提示文案），分片却按 AC 文字为它们立了 id；门只会把「前端没这个字面量」报成缺口，**无法指出「这个控件压根没有」**。

- **契约 §5.5 新增可选字段 `落点:`**：行形态 `- <tid> <相对项目根的路径>`，声明应然 id 的承载元素；写明分档与理由：**声明了但不对**（文件不存在 / 文件内解析不到该 id）= 假陈述 ⇒ FAIL；**未登记** = 纪律缺口（存量清零过渡）⇒ WARN。
- **契约 §5.1 字段表**同步登记该键。
- **`_support/case_block.py`**：`_BLOCK_KEYS` 增 `落点`（单源解析器是它的唯一入口）。
- **`validators/validate_testids.py`**：
  - 新增 `file_testid_decls(clean_text, pages)` —— 把「单文件可解析的 testid 声明」抽成**单源**函数（静态字面量 / 同文件静态常量 + 单层引用 / 可枚举模板 / 命令式注入），`collect_testids_expanded` 与新的落点门**共用**（否则「抽取器看到了、落点门看不到」会成为新的半通状态）；
  - 新增 `shard_landings(cases, pages)`：按 **tid_owner** 归页（与 `shard_testids` 同规——否则跨页共享元素在市场分片登记、却要按 app 页查）；
  - 新增门行 **「应然落点」**。
- **顺带修一处同族缺陷**：`case_testid_usage` 原为**手写行扫描**（只认 `step`/`expected`/`testid` 三个小节键）⇒ 新增一个数组键就会把它的条目误吸进 testid 集合（本轮实测：`testid 命名规范` 报 `home-title web/src/home.html` 为违规名）。已改为走单源 `parse_block`。

**取证**：`tests/test_validators.py` +4（正向 1；坏输入 3：指向不存在文件 ⇒ FAIL / 文件内解析不到该 id ⇒ FAIL / 未登记落点 ⇒ WARN）；另修两处受影响的既有夹具（模板展开用例补落点、adopt 单向子集用例的文件名与落点对齐）。源包 **441 passed / 0 failed / 4 skipped**。`shared/gates.md` 计数登记 98 → 102（该门本轮再次咬合）。采用方端到端变异证明：把一条落点改指不存在的文件 ⇒ 「应然落点」FAIL 并指名；恢复 ⇒ PASS。

---

### 🔧 testid 契约：共享元素「一零件一名」+ 同文件静态常量解析 (Issue #19: F49, D87)

> 本批只动 `rings/e2e/reference.md` §4 与 `validators/validate_testids.py`。**双向集合门的强度未放宽**；新增的只是一条**静态可枚举**的声明形态。

**背景**：采用方现场撞到的形态 —— 同一共享组件在多页 / 多语境渲染同一语义元素，而应然 testid 按页命名；契约原先只承认「恰一处静态字面」（`data-testid={变量}` 对抽取不可见），使「一个零件一个名」这条路在抽取器侧**没有合法声明形态**。已按采用方裁定（跨页也只取一个名）落策略。

- **契约 §4 新增「共享元素取名策略：一零件一名」**：共享元素只取**一个** testid，页面段 = **归属页**（`tid_owner`），不随渲染页变化 ⇒「同一 testid 在多个页面渲染」**合法**（唯一性判据 = **声明处计数**，不是渲染点计数）。契约就此**不采用**「按当前页 slug 派生前缀」的模板机制作为共享元素的默认形态（`${slug}` 模板仍合法，但只用于共享外壳确实按页派生前缀的场合）。
- **契约 §4 新增「抽取器接受的声明形态」清单**：静态字面量 / **同文件静态字符串常量 + 单层引用** / 可枚举模板字面量 / 命令式注入（`dataset` / `setAttribute`）。**非静态初始化式、跨文件导入、未在本文件声明的标识符一律不解析 ⇒ 报缺失**（宁缺不猜）。
- **`validators/validate_testids.py`**：新增 `CONST_DECL` + `IDENT_TESTID_ATTR`，把 `const X = 'a-b-c'` … `data-testid={X}` 解析为与字面量**同档**的声明 —— 计入**声明处计数**（跨文件重名照报）、参与双向集合**两侧**判罚（孤儿照判）；同一常量在同文件被引用 ≥2 次计入「同文件重复声明」。
- **契约 §4「常驻槽位口径」补一句**：占位槽的可交互态应取**与用例断言期望相反**的态（断言 `disabled` 的入口用未禁用占位、断言 `enabled` 的用已禁用占位）——守卫照命中，而真实元素缺席时断言**照样红**，不得以占位元素充当断言证据（假绿通道，`shared/independent-review.md` §2 第 3 条）。

**取证**：`tests/test_validators.py` **+4**（正向 1：常量引用 ⇒ PASS；坏输入 3：非静态初始化式 ⇒ 缺失 FAIL / 跨文件导入 ⇒ 缺失 FAIL / 同常量引两次 ⇒ 同文件重复 WARN 并指名）。源包全量 `pytest tests/ -q` → **437 passed / 0 failed / 4 skipped**。`shared/gates.md` 的 `tests/test_validators.py` 计数登记 **94 → 98**（该门本轮**咬合一次**——按「红检查是证据」改登记而非放宽判据）。

---

## [v0.1.0-beta.18] - 2026-10-16


### 🔧 路由适配器识别完整性与挂载前缀合成 · 事实区渲染往返不变式 (Issue #15/#16/#17: F46/F47/F48, D83–D86)

> 本批钉号用 `M-R*` 前缀（与在飞批的 M 号段解耦，避开并发占用）。

* **【routes 适配器：两形态识别 + 挂载前缀合成】（`adapters/routes.py`, `shared/stack-profile.md` §3.2, `rings/structure/reference.md` §4 C + §6.2, `shared/gates.md` 2.1 + §3, `tests/test_adapter_routes.py`；`proposals/RFC-20261016-01`，issue #15；F46 / D83+D84）**：
  - **候选判据从「文件名」改成「内容」**（数组形态 + JSX `<Route>` 形态，含**同文件嵌套深度栈**）⇒ 模块入口表（`index.*`）不再被静默排除；接入项目实测 **19 → 52 条 / 1 → 10 个源文件**。
  - **挂载前缀合成**（新增能力）：站点表条目「路径 → 懒加载 / 导入的模块文件」即挂载关系；模块级表的**模块相对**路径必须合成成全站路径后再入表——否则多模块同名路径撞上渲染行键 `(应用, 页面/路由)` 被 `dedup_by_row_key` 折叠成**假事实**（比缺口更糟）。
  - **歧义口径写死**（评审 F2）：入边 ≥2 / 成环 / 基名不可求值 ⇒ **未解析 + 计数，条目一律不产出**（宁缺不产假路径）；站点级 vs 模块级用**本地证据**（本文件是否挂载了自己的 router）判，**不看 basename**——否则「别名解析失效」会被字面量 basename 兜住（缺陷不可观测），而「无入边 + 无 basename」的模块表会静默退化成站点级、把相对路径泄成全站路径。
  - **覆盖率出声**：输出 JSON 增 `route_coverage`（契约正文已登记）+ stderr 逐文件列未解析原因；**明确不收**页内 tab 驱动的伪路由（不是路由声明，继续由 agent 语义撰写）。
  - 钉（均逐字节还原复绿）：**M-R3** 候选闸还原成文件名 / **M-R4** 合成退化为模块相对路径 / **M-R5** 未解析仍产出相对路径 / **M-R6** 别名解析退回尾段字面相等 / **M-R7** 子路由按「无 basename」误判站点级。
* **【事实区渲染：「写出 ⇒ 读回」不变式 + 渲染即自校】（`scripts/refresh_structure.py`, `rings/structure/reference.md` §6.2, `tests/test_refresh_facts.py`；`proposals/RFC-20261016-01`，issue #16；F47 / D85）**：
  - 单元格换行 → `<br>`（**保行结构**，不用空格把成员粘起来）+ 裸 `|` 转义 ⇒ 逐单元格往返一致；此前多行取值把一行撑成多行，`parse_rows` 丢首行、跳续行 ⇒ **事实丢行 + 每轮判「新增」**（漂移标记常驻、baseline 棘轮**永不释放**）。真实数据实测：1987 条 / 88 条含换行 ⇒ 修后第二遍 **0 漂移、字节幂等、1939 行全部读回**。
  - `_norm` 把 `<br>` 与换行视作**等价**（键稳定从此无条件成立）；**渲染即自校**对渲染出的字符串逐单元格比对、与是否写盘解耦（dry-run 同样出品），不一致 ⇒ stderr `WARN[render_table]`。
  - 钉：**M-R1** 摘掉单行化 / **M-R2** 换行→空格（防「用空格糊过去也算修好」）/ **M-R9** `_norm` 不折叠 `<br>` / **M-R10** 摘掉自校调用（自校必须**活着能咬**）。
* **【装配面三表同步：`package.json.files` 补 `tests`】（`package.json`, `tests/test_tools.py`；`proposals/RFC-20261016-01`，issue #17；F48 / D86）**：F30 只钉了 `install.sh` ⇔ `pkg_digest` 两张表，**第三张漏了 `tests`** ⇒ npm 分发不含 `tests/` ⇒ 经 npm 全局包装配的项目**恒无** `.atlas/tests` ⇒ `atlas_check` 全量模式的包自检门恒红（采用者自己修不了，而 `--fast` 一跑就 OK）。补 `files` 条目 + 守恒钉第三条腿；钉：**M-R8** 从 `files` 摘掉 `tests` ⇒ `test_f47_npm_files_cover_assembly_list` 红。

### 🚪 走查断链与登录预置两案落地 (Issue #10/#11: RFC-20261015-01/02, 评审修后采纳)

* **【走查与 E2E 控制台：术语交叉指认 + `manual.md` 产出方 + 存在性披露】（`rings/e2e/reference.md` §6.2/§5.4 末/§10 执行纪律/§10.1, `rings/prd/reference.md` §4·八, `shared/gates.md` 2.5, `docs/design/e2e-ring.md`, `scripts/e2e_console.py`, `templates/e2e/console/app.js`, `tests/test_e2e_console.py`；`proposals/RFC-20261015-01`，issue #10；D81）**：
  - 「走查」一词被两道不同阶段的门共用（跨 `3507 AQ` / `3508 §170` 两份决策记录复用同一 B124 标签）⇒ 读成「硬软自相矛盾」。定案 = **仓库既有的两名各自保留 + 撞车点交叉指认**：`走查单确认门`（硬，= e2e §6.2 前置门）、`验收走查门`（不阻塞后续域）；`rings/e2e/reference.md:383` / `:569` / prd §八 标题下三处互指。**不发明第三名、不全局改名**（波及 7 源文件 + 开户模板节标题，可逆性最差）。明示翻转触发器：确认门连续挡住两批以上需求的 e2e 落笔（gates 台账可查）⇒ 重议改软。
  - **`manual.md` 定位收窄 = 「控制台盖不住的手工项」**（B124 原话），不是走查单载体——收口走查的符合性对照物明文指向**已确认的 §八 节**（`rings/e2e/reference.md:176`）；issue 的「双写无主」判为**伪冲突**，不建回填协议、不做回指弱关联。
  - **产出方**：e2e 环在页面表就绪后盘点落项（§10 新增执行纪律 5）；**验收走查现场**新识别的手工项**授权人侧当场直写**（评审补的盲区——现场发现时 e2e 环已收工，无授权落点会让缺陷在运行时复发）；控制台写盘点不变（账本 + 索引）。
  - **存在性披露**：§5.4 收口走查留痕 README 增**「手工项：N 项 / 已评估：0 / 待评估」**评估行（不发明 §11 新报告行——「评估过没有」是 per-域跨时间状态，不是「每次变更」状态）；控制台 `manual_state: missing` ⇒ meta 行显式「未创建」——「文件缺失 = 空清单不阻塞」保留，但**「没有」与「忘了」不得同形**（**M73**：摘通道 ⇒ `test_manual_absence_is_disclosed_not_silent` 红）。不采纳 issue 的「开户落空 manual.md」：零占位符（`global-rules.md` §5）+ 空文件不区分「评估过为 0」与「忘了」。
  - **顺序死锁不改门即消解**：§八 的入口来自功能六件套，不依赖 e2e 环的索引页面表；「manual.md 页面列须按压页面表路由」的前置依赖只在把 `manual.md` 当走查载体时才被造出来——不造该依赖（§6.2 补边界句：门只约束「本环不落笔用例」）。
* **【靶场登录预置：`app_login.mode` 增 `none` + 「段缺失 = 合法降级」撤销（分两阶段升档）】（`shared/stack-profile.md` §2, `rings/e2e/reference.md` §5.8/§7.1, `apply/reference.md` adopt 行/三问门, `templates/stack-profile.yaml`, `scripts/gen_e2e_scripts.py`, `validators/validate_stack_profile.py`, `_support/stack_profile.py`, `tests/` 五文件, `shared/gates.md` 2.2/2.1；`proposals/RFC-20261015-02`，issue #11；D80）**：
  - **`mode: none` = 靶场无访问门的显式声明**（家族先例 `e2e.mock.mode: off` / `e2e.review.mode: off`——「在 X 段里用 mode 值声明 X 通道不需要」）：不生成登录预置设施（`atlas-auth.setup.ts` 不出、配置无 setup 项目 / storageState）、不打警告；段内五取证字段残留 ⇒ 校验器 FAIL + 生成器报错（与 `fabricated` 的「收窄」相反 = **「全弃」**）；**空段 = 未声明**（**M71**：none 分支仍生成设施 ⇒ `test_setup_mode_none_generates_no_login_facilities` 红）。
  - **语义改判**：段缺失 = **未声明**（不再是「合法降级」——硬要求（§7.1 登录态（硬））的输入不得靠「缺失即静默放行」吸收）。**分两阶段**：第一阶段 `validate_stack_profile` **WARN 指名**（`app_base_url` 已声明 ⇒ 项目准备真跑；**文案中性**——本器判不了靶场有没有门，不得断言「每次都需人工登录」；未声明 base_url 不提前吹，**M70**）；**第二阶段 = 下一次真跑准备日（时间锚，无条件）** 推给生成器 `not_ready`（退出码 3 + 机读键 `not_ready: "app_login"`，与 `app_base_url` 同通道，SKIP 原因两态扩三态）。**第 1 次咬合（升档依据）= 2026-10-15 现场**（pass1→pass5 会话失效 + 人工登录复用），登记 `gates.md` 2.2「E2E 真跑」行。**连带面明示**：升档日 `生成物最新` 门一并 SKIP 为有意回退；enforcement 点（生成器）与 gate 点（真跑门）解耦是有意设计——迁移窗口内盘上旧脚本不误杀。
  - **产出方补齐（与 #10 同一病理）**：adopt 开户问数「**靶场接入取证**」（`app_base_url` + 登录形态三选一必须显式——`real` 四值 / `mode: none` / `fabricated` + `storage_key`；凭据只提醒来源，**询问不落盘**）；三问第 3 问判「是」而未声明 ⇒ 兜底追问（UX 加速器，判据正文仍是机器门）。
  - **`yaml_scalar` null 家族收窄为 YAML 口径**（只认 `null` / `~` / 空；裸 `none` = 合法字符串）：旧口径把裸 `none` 吞成 null ⇒ 缺省判据把它读成 `real`，三态判据静默失效（**M72**；全量回归无受影响夹具）。
  - **词表守恒补缺**：`APP_LOGIN_MODES` 是唯一无「⊆ 模板 ⊆ 契约正文」守恒钉的 MODES 族（`SEED_MODES` / `ORIGINS` / `RUNNERS` 都有）⇒ 本批补上（`test_validators.py` 89→**91** 条 / `test_gen_e2e_scripts.py` 53→**55** 条）。变异 **M69**（none 字段互斥卸恒真 ⇒ 残留夹具变绿）。
  - **升档迁移动作（存量项目）**：`app_base_url` 已声明 + `app_login` 缺失的项目，在升档日前**加一行** `app_login: {mode: none}`（无门）或补齐 `real` 四值（有门）；`real/fabricated` 已声明的项目零影响。
* 两方案评审 = tech-proposal-reviewer 子代理「**修后采纳**」（v2 各按其修正点落地：修 3 处事实错误 / 重写自相矛盾的升档条件 / 指定机读键 / 换出更省的留痕落点；完整修订记录见两份 RFC 文末）；设计记录 = `DESIGN.md` D80 / D81；全量 **418 passed / 4 skipped**（bun 执行级 skip 为既有），canonical 一致性全绿。

### 🧩 用例 ID 文法单源与 `PAGE` 段推导写全 (Issue #14: F45, D82)

* **【`PAGE` 段推导写全 + 文法单源 + 无裸正则普查钉】（`rings/e2e/reference.md` §5.3, `_support/case_id.py`, `validators/validate_e2e_index.py`, `scripts/e2e_console.py`, `templates/e2e/e2e-index.md`, `templates/e2e/case-shard.md`, `tests/test_validators.py`, `tests/test_e2e_console.py`, `tests/test_tools.py`, `shared/gates.md`；issue #14；D82）**：
  - **契约写全推导**：§5.3 原只写「`PAGE` = 页面 slug 的**大写**」，多段 slug 无解 ⇒ 补「**只做大小写变换、不做分段变换**」——连字符原样保留、不设收敛、不设 `slug → PAGE` 映射表；单段 / 多段各给一例，并写出机器可读形态。`slug.upper()` 即 `PAGE`，故 `PAGE` 段与 slug 双向可推，「全站唯一由 `PAGE` 段保证」自然成立。
  - **文法单源**：同一文法体原在索引校验器与控制台两处各存一份、各自只支持单段（前者 `ID 格式` 门对多段 slug 恒红，后者从生成产物反查用例 ID 时静默取不到）⇒ 经 `_support/case_id.py` 收敛为唯一实现（同语言逐字节双拷贝的单源先例 = `_support/case_block.py`）。**锚点仍各留**：整格判定（`^…$`）与「从生成产物取 ID 前缀」不是同一判定，不合并。载体已就位（`_support` 已在装配白名单、`load_module` 已泛化查找、两消费方已 `import`）⇒ 新增 1 文件 + 2 处取用，**不动**装配与加载机制。
  - **无裸正则污染门**（`tests/test_tools.py`，**M75** 咬合）：① 文法持有者集合恰为 `{_support/case_id.py}` —— 判据按**常量内容**（含 `E2E-` 且含三位尾号锚）而非固定子串，故字符类等价改写（`[A-Z\d]`）、相邻字符串拼接、更松的 `\w+` 形态一并被咬；② 实际取用者 ⇔ `CONSUMERS` 登记面，两个方向都红。**已知残留已登记**：把文法拆到多个常量再拼装、或经 `re.escape` 构造的写法仍绕过（属刻意构造，与「按源码文本找正则」路线的边界一致）。
  - **反向两态留档**（`global-rules.md` §6）：**M74** 把单源文法改回单段 ⇒ 文法钉子红、逐字节还原后复绿；**M75** 在普查面内注入自写裸正则 ⇒ 普查钉红、删除后复绿。两态均断言「注入前基线 GREEN / 注入前字节确实改变且锚点恰好命中 1 次 / 还原后 sha 相同」。
  - **不新增报响门**：控制台取不到 node id 时下游已返回 409（不是假绿通道）；立门会在「生成前的合法中途态」假红（`未就绪 ≠ 失败` 同族）且触 §12 先量。本批只对齐文法。
  - **模板占位符**给形态引导（`PAGE` = 页 slug 的大写原文），脚手架不再留白。
  - **实测**：源包 `pytest tests/ -q` = `423 passed, 4 skipped`（本批净增 5 条）；本项目 `validate_e2e_index.py` 的 `ID 格式` 门由 FAIL 转 PASS，6 条存量 ID 一条未改（零迁移）；其余门逐项同态。
  - 被否：纯同步钉（不共享实现 —— 把登记面内的漂移留给守卫，而跨语言对才用同步钉）；收敛为单段（各读数实测碰撞或丢双射，且需新增映射表）；顺手统一 `AC_RE`（PRD 环明文禁止多段 `CODE`，单段是有意收紧）。

## [v0.1.0-beta.17] - 2026-10-15


### 🧹 门册五件遗留态收口 (Leftover-State Batch: D79)

* **【真跑记录裁决与升档规则落档】（`shared/gates.md` 上限声明/2.2/2.4, `DESIGN.md` §13 项, `rings/e2e/reference.md` §16, `shared/single-source.md` §3；D79 ①）**：
  - 以 gates 2.2 行的仓内记录（逐页真跑 + 咬出真红，`3508 §166`/`§187`/`§190`）为事实，纠正三处 2026-09-28 批的「真栈未跑/未发生」残留措辞（完成门 = 域收口事件、与真跑门独立）；「暂不真跑」裁定标注为已被执行反推，双台账会话号（`3509 §111`/`3508 §111`）并列引用。
  - 取证上限改**逐格**：`真跑级` 只给字面咬过的行、须附咬合证据；未覆盖行保持出厂级、不预填；**首跑协议 = 1 app × 1 页最小切片**，留档 `product/e2e/reviews/<日期>/`；完成门与真跑门是独立升档通道；E0 产物残留重生成绑真跑准备日。
* **【AC 反向覆盖：升 FAIL 规则落档 + 死指针修正】（`validators/validate_e2e_index.py`, `shared/gates.md` 2.1/§3；D79 ②）**：
  - 触发 = 零挂靠清零 + 清零态实测全绿一次 ⇒ WARN 分支改 FAIL（不设 profile 开关——灰度即「看起来在跑」面）；升档日 source/copy 分叉按回灌批收口。校验器 WARN detail 里指向外仓 `product/issues.md` P9 的死指针改为 gates 行锚（台账不在本仓）。
* **【D77 否决面词汇钉（canonical 判据⑦，治标）+ closeout 宣称 sweep】（`tests/test_canonical_consistency.py`, `shared/gates.md` 2.6, `shared/closeout.md`, `docs/design/overview.md`, `docs/design/prd-ring.md`；D79 ③）**：
  - 黑名单词（判据⑦词表，五个；词表本体见 `tests/test_canonical_consistency.py` 的 `VETO_WORDS`）出现在 git 跟踪源 md 的活语境 ⇒ 红；豁免锚 = 行内 `D77/D78`（局部自持，**不得**并入 `RETIRE_MARKS`——共享会把豁免串门到 ①③⑤）；扫面收窄到 `docs/**.md`（除 `.vitepress`）+ `shared/**.md` + 顶层 `README.md`（rglob 不认 .gitignore，dist 编译产物会漂判据）；`rings`、`apply`、`patches` 三目录不扫 = 显式盲区。
  - **判据落地首跑即咬 4 处漏网活体**（`overview.md:20/:57/:143`、`prd-ring.md:124` 的 Leiden/拓扑聚类宣称——D78 ④ 收窄批的漏网，教训 = sweep 按词 grep、不按已知清单改文件），同批全部收窄为多信号投票 + D77 锚。
  - closeout 新触发行：改 §12 被否裁决 ⇒ 全仓 grep 否决词 + 同批登记进黑名单（钉=治标本面，语义自洽终归人）。变异 M67：摘掉黑名单一个词 ⇒ 喂坏输入用例红（还原逐字节一致）。
* **【impact 对账观察窗（不加代码）】（`shared/gates.md` 2.1, `scripts/impact_reconcile.py` docstring；D79 ④）**：
  - 台账 = `impact_reconcile` **已无条件落盘**的 `impact-reconcile.json`（每单一份）；升 FAIL 触发 = 裁决日起**连续 3 单**漏报（miss）为 0 且无**同文件**重复漏报（对账本来就只判文件级）；升档后分档 = **miss ⇒ FAIL、over 保持 WARN**（多报是预测偏宽的良性量，收口不得被它钉死）；判据值全落 gates 行、不赖仓外 `3509 §B191-1` 台账数字。
* **【装配版本门 WARN 文案升级】（`scripts/atlas_check.py`, `scripts/pkg_digest.py`, `shared/gates.md` 2.2, `tests/test_atlas_check.py`；D79 ⑤）**：
  - WARN detail 给齐**两支路生效路径**（npm 全局源包态 `atlas upgrade` → `atlas update`；本地源仓态重跑 `install.sh`）+ `backflow.py` 三态明细通道（版本门不做第二套文件级 diff——防腐）；同批回写三处旧文案字样 + 测试断言钉（**M68**：从 detail 摘掉动作词 ⇒ 红，还原逐字节一致）。

### 📐 图谱收益实测收窄与接线/gitignore 自动化 (Graph Value Recalibration & Wiring)

* **【图谱「提议」按栈门控 + 收益宣称按实测收窄】（`shared/stack-profile.md` §2/§3.6, `rings/structure/reference.md` §6/§7, `templates/stack-profile.yaml`, `scripts/impact_report.py`, `DESIGN.md` D78, `docs/innovations/code-graph.md`, `docs/design/structure-ring.md`, `docs/concepts/rings.md`, `docs/guide/token-engineering.md`, `README.md`；issue #2 复审）**：
  - cgc 0.6.13 实测（前端形态夹具独立复测）：**JSX 组件引用不产生任何调用边**（`CALLS` 与启发式调用边均不覆盖 `element: <Comp />` 形态），且 atlas 消费层只认 `CALLS` 边（`_graph.callers` 写死边型）⇒ 图谱对纯 UI 栈两条消费面近乎零收益——`routes` 图谱枚举通道与 regex **产出恒等**，`impact` 对组件叶面系统性失真；逻辑调用链照常有效。
  - **提议按栈门控**：仅当 `apps[]` 存在 `kind ∈ {backend, fullstack}` 的 app 时才探测并提议声明 `graph` 段；纯 `frontend` / `mobile` 不提议（不探测、不提、不推销）。撤回排定的「体检报告图谱探测提醒」——对目标栈无收益的能力不需要发现通道。
  - 收益口径分两层写死：**消费层**（atlas 只读 `CALLS` 边）是不随 cgc 版本漂移的不变式；**后端层**（0.6.13 边型普查）随版本可能变化，由 `pinned` 探测 WARN 感知。
  - 文档同步收窄：`docs/design/structure-ring.md` 的「调用拓扑候选域聚类 / Leiden」宣称（与 D77 ① 直接冲突，03 收窄漏网）、`docs/concepts/rings.md`、`docs/guide/token-engineering.md`（advisory ≠ 阻断）、`docs/innovations/code-graph.md` 与 `README.md` 的开场措辞；`impact_report` 常驻「无调用方命中」提示句补 JSX 渲染引用。
* **【接线第 5 触点：`.gitignore` 自动追加 `.adapter-out/`】（`patches/project-wiring/apply-wiring.py`, `shared/stack-profile.md` §3.1/§3.6, `shared/gates.md` 2.3；issue #8 的后续）**：
  - issue #8 把 atlas 全部中间产物统一到项目根 `.adapter-out/` 之后，**所有**接线项目的 `git status` 都会出现未跟踪噪声（不只图谱用户）。接线在目标项目**已有** `.gitignore` 时幂等追加一行；`.adapter-out` 子串已存在 ⇒ 跳过；`!.adapter-out` 负模式 ⇒ 跳过不与用户规则打架；**无 `.gitignore` ⇒ 不首创**（报告给一行建议）。**本触点无退役对称**：单向追加、永不回收——`.gitignore` 不是 wiring 建的文件（与 `pytest.ini`「逐字节相等才清」不同，明写承认）。门面 2.3 行四触点 → 五触点，计数随 `tests/test_apply_wiring.py`（20 条）/ `tests/test_project_wiring.py`（12 条）刷新。
* **【跨产物声明一致门：D 类接线态 ⇔ 形态 / 缺口登记】（`validators/validate_structure.py`, `rings/structure/reference.md` §7，`shared/gates.md` 2.1）**：
  - 契约 §3.5 把「D 类有机器可读描述 ⇒ 指针形态 ⇒ `adapters.api` 置 null」写死，但接线态与形态声明**分属两个产物**（profile ⇔ `_meta.json`），此前无任何机器判据——混写（如 profile 还声明着 `api` 而 `_meta.categories.D` 记的是指针）没有门咬。现 `validate_structure` 判：`adapters.api` 已接线但 `categories.D` **锚定声明**为指针 / 未取证形态、或 `adapter_gaps` 登记 `api` ⇒ `WARN` 指名（锚定声明口径 = F38 同族：
    token 首位 + 显式分隔符，散文提及不算声明）；profile 缺失 / `adapters.api` 未声明 ⇒ 不产行。同日实测咬合：标签前缀正则会把「未取证」本身当 `<标签>:` 前缀吃掉 ⇒ 判据顺序定为「声明位直取优先、标签兜底」（更新至 `_d_form_token` 注释与 F43 钉子）。变异证明：M64，`tests/test_structure_validator.py`（24 条）。
* **【`apis.md` 指针形态判据锚定化（F44，issue #6 同族兄弟残留）】（`validators/validate_structure.py`）**：
  - 旧判据是无锚定全文子串 `"真相源" in t`：清单型 `apis.md` 的语义段只要写一句「本域接口真相源由网关维护」，整表就被误判「清单与指针混写」FAIL——与 issue #6 的 `categories.A/H` 措辞判形态同一族疾病，落在兄弟判据上。现改**锚定声明**：行首（或表格单元格首）出现 `真相源` token、其后接显式分隔符或就此结束才算指针形态；散文提及一律不算，真按指针落笔时豁免照常成立。`表格列` 门里对指针文件的豁免同步换用同一判据。变异证明：M66，判据退回全文子串 ⇒ `test_f44_list_form_prose_mention_of_zhenxiangyuan_not_flagged` 红（还原逐字节一致）。


* **【`.adapter-out/` 单一位点 = 项目根】（`scripts/refresh_structure.py`, `scripts/atlas_check.py`, `adapters/_graph.py`, `shared/stack-profile.md` §3.1/§3.6, `DESIGN.md` D41/D77, `rings/structure/reference.md` §6.1；issue #8）**：
  - 设计档案 `docs/design/structure-ring.md` 的目录树**从一开始**就把 `.adapter-out/` 画在**项目根**（「适配器提取中间件、图谱新鲜度标记」同处），而实现漂成了两处：图谱层在项目根、结构环产物在 `.trellis/spec/structure/` 下 ⇒ 同名两处。现场因此出现「`git status` 里有 `.adapter-out/`，而「结构漂移」门说『无 .adapter-out 产物目录』」的自相矛盾——排查者会先怀疑门坏，而不是去比对基准。
  - 三消费者（`refresh_structure` 写入 / 漂移门读取 / `_graph` 标记）统一到项目根；漂移门的 SKIP 文案**带上实际路径**，同类「SKIP 与现场不一致」一眼能看出问的是哪条路径。新增 `test_f41_adapter_out_single_location` 把三者钉在一起（此前是两处硬编码字面量，无任何测试关联）。
  - **顺带修掉一个移动暴露的真缺陷**：`CLEAN_EXEMPT_PREFIXES`（F26 基线自进前置④「产品侧干净」）此前靠 `.trellis/` **顺带**豁免 `.adapter-out/`；移到项目根后若不显式豁免，atlas 自己写的中间目录会被读成「产品侧有未提交改动」⇒ **基线自进永久冻结**（比原缺陷更难察觉：门不报错，只是再也不前进）。已把 `.adapter-out/` 加入豁免前缀。
  - 代价：项目应在 `.gitignore` 加一行 `.adapter-out/`（对所有项目都成立，不再只是图谱用户）。
* **【接线缺口可见化：`_meta.json.adapter_gaps`】（`validators/validate_structure.py`, `rings/structure/reference.md` §6.1/§7/§9, `templates/structure/_meta.json`；issue #3 ④）**：
  - 接线前置未满足时（适配器 0 命中 / 产出不自洽），契约要求「不接线 + 登记缺口」。不登记的话两种性质完全不同的处境在产物里**同形**（都是 `maintained_by: agent`）：(a) 设计结论「源即真相，不接」；(b) **工具覆盖不足**（逐件判定表判「接」，但本栈 0 命中）。采用者会把 (b) 读成 (a)，而该类别的 `structure ↔ 代码` 对账平面**永久缺口、且无人知道它不是预期的**——`§B118` 论证了「把缺口伪装成配门比诚实缺口更糟」，本条补其反面：**把工具覆盖不足伪装成审慎的设计结论，同样是伪装**。
  - 此前契约把落点写成「写进台账（`§B118`）」，而 `3509` 台账**不在本仓** ⇒ 缺口被记录在采用者读不到的地方。现改为落 `_meta.json.adapter_gaps`（类别 → 为什么没接）：`validate_structure` 对非空值出 `WARN` 逐条指名（**不置红**——未接本身不是缺陷，但必须可见），形态非法 ⇒ `FAIL`；`atlas_check` 体检报告直接可见。

### 🐛 自感知上报四项缺陷清偿 (Self-Reported Defects: Four Fixes)

* **【装配版本门：摘要恒空致门恒 ok】（`scripts/pkg_digest.py`, `scripts/atlas_check.py`, `install.sh`；F37，issue #1）**：
  - 过滤口径由**绝对** parts 改**根相对** parts：npm 全局安装的源包位于 `<prefix>/lib/node_modules/<pkg>`，绝对 parts 必然命中 `SKIP_DIRS` 里的 `node_modules` ⇒ 每个文件都被滤掉 ⇒ `files == []` ⇒ 摘要恒为 `sha256('')[:16]`；而落戳与重算**两侧同错** ⇒ 恒等 ⇒ 「装配版本」门在任何内容漂移下都不报红（实测 `digest(绝对全局路径) == e3b0c44298fc1c14`）。
  - 「装配集为空」由静默空摘要改为**响亮报错**（`EmptyAssembly`）：`atlas_check` 侧 WARN（不得滑成 SKIP——本仓 SKIP 语义是「合法降级」），`install.sh` 侧落戳失败改**硬错**（「装配 0 文件」不得被记成一次合法装配）并附一行手工诊断命令。
  - 历史坏戳 `e3b0c44298fc1c14` 单列一条**根因级** WARN（重跑 install.sh），不混进「源包已前进/落后」那条对账文案。
* **【tests 适配器：对 `.test.ts` 给出 Python 运行命令】（`adapters/tests.py`, `shared/stack-profile.md` §3.2；F40，issue #4）**：
  - 运行命令改由测试文件**后缀族**推定（`.py` ⇒ Python 族；`.ts/.js/.tsx/.jsx` ⇒ Node 族，playwright > vitest > jest > `npm test`），配置只在同族内细化命令——不再「项目根有 pytest 配置 ⇒ 全仓测试都按 pytest 跑」。
  - 后缀族与配置族**冲突**时不产矛盾条目：item 仍出、`run_command` 置空（**无主张**）+ stderr WARN，**退出码恒 0**（非零会被 `refresh_structure --chain` 当成适配器失败而中止整条链）。
  - **配置探测扫整项目**，不随 `--app` 收窄——配置是项目级的、落在项目根；旧实现逐 app 调用时拿不到根级配置，命令被静默降级成空。
  - 接线前置由「产出非空」扩为「产出非空**且逐条自洽**」：`§B118` 只覆盖了「产出为空」那一类假绿灯，没覆盖「产出非空但内容错」。
* **【structure 类别覆盖：散文可满足 A/H 枚举判据】（`validators/validate_structure.py`, `templates/structure/_meta.json`, `rings/structure/reference.md` §7；F38，issue #6）**：
  - `_cat_token` 由关键词**全文子串匹配**改**锚定声明位置**：可选 `<标签>:` 前缀（保住 F17 的 `A: covered` 容错），token 之后须接显式分隔符或串尾，取证文本接在其后。旧实现把**描述未完成**的措辞判成**已完成**（`待核准：…核准后补写为 added` 通过），而 H 恰是 `adopt` 下唯一不得 `skipped` 的类别。
  - 同步 `templates/structure/_meta.json` 的占位写法（原 `[covered|skipped：<取证>]` 会教出非法形态）与 §7 的写法规定。
* **【prd 域间依赖门：判据存在却无对应规格】（`validators/validate_prd.py`, `rings/prd/reference.md` §4/§7；F39，issue #7）**：
  - 节点 id 正则 `\w+` → 含连字符（带连字符的域 slug 此前**不可用作节点 id**）；`domain_name` 由 `\S+` 改**整行**读取并剥引号（含空格的中文名此前**读不出来** ⇒ 与「标签须与 `domain_name` 逐字相同」组合成**无合法写法**）；裸 slug 节点也认。
  - 边抽取不再整段 `findall`：支持**链式** `a --> b --> c` 与**边标签** `a -->|前置| b`（旧实现**静默丢边**），`%%` 注释剥除，`-.->` 仍不入边集。
  - FAIL 文案分两类根因：「标签未解析」与「边集真不一致」。
  - 契约补齐「§五 mermaid 写法约定」（节点 / 标签 / 箭头 / 方向 / 粒度 / 注释 + 可照抄示例）——判据的写法要求不再只活在源码里。

*(以下为上一轮未发布内容)*

### 🔌 前端栈适配器覆盖与图谱消费面如实化 (Frontend Adapter Coverage & Honest Graph Surface)

* **【适配器认主流前端栈】（`adapters/routes.py`, `adapters/api.py`, `adapters/models.py`, `adapters/_lib.py`）**：
  - 真实存量项目实测：**routes / api / models 三类产出全为 0** ⇒ 按 §6.2 只能退回「agent 手写」（慢，且带解析瑕疵）。本轮把三类的 TS 形态补齐：
    - `routes`：收**声明式路由表**（含 `rout` 的数组绑定，如 `routesList` / `otherRouters`），不再要求父目录叫 `router`、不再只认 `.ts`；反引号路径与 `element: <X />` 一并收；注释行（`//`、`/* */`）不再被当成活路由。
    - `models`：收**契约层声明文件**（`types/` `api/` `dto/` …）里 `export` 的 `interface` / `type … = {`；`?` ⇒ 可空、`readonly` ⇒ 只读、字面量联合 ⇒ 枚举、`extends` ⇒ 父字段并入；非 `export` 局部类型、无字段体的类型别名、组件 Props（UI 管道）与 `*.d.ts` 一律不收。
    - `api`：收 **TS 的 RPC / action 调用**（首参为点分方法名的 `request(…)` / `*Fetch<…>(…)`），`path` 记方法名本身、不合成 URL。
  - 新增共用工具 `_lib.strip_js_comments`（引号感知：`'https://x'` 里的 `//` 不是注释）。
  - **修复**：`api` 的「有机器可读描述」分支此前**不可达**——描述文件搭源码后缀遍历永远找不到 `.json` ⇒ 自带 `openapi.json` 的项目会得到空事实表；改为按文件名单独探测（整项目范围）。
  - 测试：新增 `tests/test_adapter_api.py`，扩写 `tests/test_adapter_routes.py` / `tests/test_adapter_models.py`，登记变异证明 **M52 / M53 / M54**。
* **【图谱消费面如实化】（`README.md`, `docs/innovations/code-graph.md`, `shared/stack-profile.md`）**：
  - 原文称图谱供给结构抽取「跨文件端点到模型映射 / 级联依赖自动归域」（如实化判据：`DESIGN.md` D77），与实装不符——`_graph.py` 的消费面只有 `routes` 的**文件枚举通道**与 `apply` 的**影响面基准**两处，域聚类与解析层都不走图谱。图示与正文按实情改写，并写明「它不做什么」。
  - **画像确认门内新增探测与提议**：`graph` 段在模板里是注释态，不提议就永不生效（实测用户装好后端而全程无人提过）；同时要求提议口径如实，别把能力说大。
* **【结构环：域清单确认门】（`rings/structure/reference.md`, `skills/atlas-structure/SKILL.md`）**：
  - 在「提议候选域」与「铺域级文件」之间加一道用户过目门；未经确认就产出的，报告里必须点名「未确认」。域 id 是全链路键，PRD 定稿合并/拆分会让在未确认粒度上先铺的产出整批重排。
* **【F 类退役残留清除】（`DESIGN.md`, `skills/atlas-structure/SKILL.md`, `docs/ecosystem/skills.md`）**：
  - 设计 token（F 类）2026-09-30 已整体退役，但设计档案与 skill 瘦桩仍把它列为现行产出 ⇒ 按「退役即删」清掉残留陈述。
* **【装配集同步】（`scripts/pkg_digest.py`, `shared/gates.md`）**：`extensions/` 已纳入装配拷贝集而摘要白名单未覆盖（F30 门红）⇒ 补齐；门总账计数按实况更新。

### 🧭 图谱与抽取口径收口（设计评审驱动，2026-10-15 第二轮）

* **【图谱落点与工作树纪律】（`adapters/_graph.py`, `shared/stack-profile.md` §3.6, `DESIGN.md` D77）**：
  - **标记落点定形 = 项目根 `.adapter-out/`（本层自己的运行时目录）**：本轮一度把它挪进结构环的 `--out` 产物目录，**已回退**——§3.1 那条路径是给适配器产物定的，而本层不是适配器、消费者还跨 structure/apply 两个环，挂进单环目录会让只跑 apply 的项目凭空长出 `spec/structure/`。真正缺的是**约定本身没写下来** ⇒ 现在写进 §3.6，并明确「启用图谱的项目应 gitignore `.adapter-out/`」；
  - 新增两条**硬约束**：**后端自己的索引库不得落进项目工作树**（否则新鲜度键自激成永不稳定的全量重建）；**图谱通道的文件清单必须过与 regex 通道同一份 `IGNORE_DIRS` 剪枝**（`cgc index` 无 exclude 旗标，依赖目录进池即产假事实，`routes._prune`）；
  - 非 git 工作树 ⇒ 显式 WARN + 每次全量重建（此前直接硬崩，违背「声明了而环境不满足 ⇒ 响亮降级」）；`ensure_index` 记明**单进程假设**；
  - 图谱能力在设计档案里**此前零记录**（同期实现层增强 D70/D73/D76 都有 D 号）⇒ 补 **D77**，把消费面、落点、枚举纪律、启用方式一次定形。
* **【api 口径：RPC 形态与 D42 窄化】（`adapters/api.py`, `shared/stack-profile.md` §3.2/§3.5, `DESIGN.md` D42）**：
  - RPC / action 形态的 `method` 由 `POST` 改记 **`RPC`**——调用点看不出传输动词，写 `POST` 是不可取证的猜测（`path` 仍记方法名本身，不合成 URL）；
  - **D42 窄化声明**：其「不收前端 client 调用」以「存在后端 / 描述侧真相源」为前提；纯前端无描述态下前端调用点即 D 类唯一机械可抽源（此前本轮实现整体踩在这条未退役的反向决策上）；
  - 转指针形态（探测到机器可读描述 ⇒ 丢弃源码抽到的端点）**必须出声**：stderr 报出丢弃条数，不再静默清空。
* **【行键粒度：适配器不去重，渲染期折叠】（`scripts/refresh_structure.py`, `shared/stack-profile.md` §3.2, `DESIGN.md` D69）**：
  - 新增 `dedup_by_row_key`：同一事实文件内的重复行键折叠为首行（行键级合并以「行键唯一」为前提）；
  - 适配器**保持不去重**——实测真项目 25 个重复（方法,路径）键**全部跨域**，是「同一端点被两个域各调一次」的合法事实，全局去重会抹掉另一个域唯一的那条。
* **【models 枚举补面与措辞更正】（`adapters/models.py`）**：
  - 新增**同文件「别名 / 枚举名 → 取值」旁表**：`export type S = 'a' | 'b'` 与 `export enum S {…}` 自身不成行（`table · field` 是行键，接不住独立枚举），但引用它们的字段现在能拿回取值（真项目实测补回 45 处、枚举 67 → 112）；
  - 更正失实措辞：跨文件类型引用是**直接丢弃**（渲染期只做 `source_file` → 行的域归属、不解析类型引用，且 `关系` 是适配器列），不是「留给渲染期」；
  - 「先量」统计：stderr 报出顶层枚举/别名声明数与补回处数（`global-rules.md` §12）。
* **【静默跳过一律出声】（`adapters/routes.py`, `shared/closeout.md`）**：
  - routes 的**常量路径**条目（`path: SOME_CONST` 静态不可求值）跳过时 stderr 报数——静默会让 §9 报告的「取证范围」少报；契约同步写明 `auth` 只记可静态取证的**认证**门、且渲染表当前无该列；
  - `closeout.md` 触发表新增一行：结构环产出/刷新域级文件时须对账**域清单确认门**（未过目的候选域要么过目、要么登记待确认）。
  - 新增/更新判据：M55（图谱枚举剪枝）/ M56（渲染期行键折叠）/ M57（RPC 方法值）/ M58（非 git 降级）。

### 🔎 D 类形态改判：先问人，再问代码（2026-10-15 第三轮）

* **【判定主体纠正】（`shared/stack-profile.md` §3.5, `rings/structure/reference.md` §4 D / §6 步 1 / §9, `templates/structure/_meta.json`）**：
  - 原口径「项目**是否自带**机器可读接口描述**由适配器探测**」把「仓内探测不到」等同于「无描述」——而描述**常常不在本仓库**（网关 / 独立文档站 / 运行时端点）。实测有接入项目的 `categories.D` 记着「后端经网关暴露 RPC action；网关文档地址不随仓库分发」：仓内探测不到，但描述确实存在；照旧口径会被误判为「无」⇒ 去枚举调用点，产出一张本不该存在的清单。
  - 改判：D 类形态**先问用户**（与 A 类「先问是否纳入」、图谱「探测后提议」同一批确认门问题）；答「有」（地址可在仓外）⇒ **指针形态** + `adapters.api` 置 `null`（**不接源码枚举适配器**，否则清单与指针混写）；答「无」⇒ 才落源码枚举；**未答 ⇒ 不得当「无」**，记 `categories.D` 并在 §9 点名「未取证」。
  - 顺带更正：§3.5 原文举例「用一个读取该描述的适配器（**如 `openapi`**）」，而包内并无出厂 `openapi` 适配器（`adapters/` 只有 routes / api / models / tests）⇒ 如实写明「包内暂无出厂实现；仓内文件形态项目可自带，**仓外地址形态无需适配器**、指针由 agent 记」。

---

## [v0.1.0-beta.16] - 2026-10-15

### 🚀 结构环链路闭环与 R8 完结收口 (Structure Ring Chain Close-Out & R8 Closure)

* **【链路闭环与诚实基线】（`scripts/refresh_structure.py`, `validators/validate_structure.py`, `templates/`）**：
  - 适配器链路全闭环（F25），打通结构环元数据消费与验证；
  - 诚实基线推进（F26）与单遍渲染优化（F27），规避渲染冗余与基线偏离；
  - 引入 Tour 消费者挂载（F29）与装配集合指纹比对（F30，`pkg_digest.py`）；
  - 严格规范 TODO 标记校验（F31）与桩代码自动补齐生成（F32）。
* **【安装与治理安全加固】（`install.sh`, `scripts/atlas_check.py`, `validators/validate_adr.py`）**：
  - 安装器工作区脏树拦截守卫（F34），避免污染开发中未提交的工作区；并在纯拷贝态下优雅跳过无 `install.sh` 的自检用例；
  - 规范级相对引用锚点支持（F34b）与指针形态覆盖豁免机制（F33）；
  - ADR 循环依赖修复指引与收口记录矩阵（F36），提升架构决策记录的自愈排查效率。

---

## [v0.1.0-beta.15] - 2026-10-15

### 🔧 规范与门禁一致性加固 (Canonical Consistency & Reconcile Closure)

* **【门禁用例实收口径对齐】（`shared/gates.md`, `tests/test_canonical_consistency.py`, `README.md`）**：
  - `gates.md` 逐文件用例计数登记改按 pytest 实收口径（AST 顶层 `test_*`），消除因字符串字面量 fixture 内嵌被测写法导致的幽灵计数偏差（全仓真实用例数对齐 AST 实收口径）；
  - 新增 M10 钉子门禁，确保登记口径真实可证伪；
  - README tests 徽章去写死数字，从根因上杜绝版本发布时的徽章数值漂移。
* **【R6 闭环一致性实施】（`scripts/gen_e2e_scripts.py`, `validators/validate_testids.py`, `patches/project-wiring/apply-wiring.py`）**：
  - 严格执行三把钥匙契约（`review: null` / 未声明走缺省严格门）；
  - `validate_testids.py` 收窄同文件重复告警，仅针对静态属性同形态重复报警，豁免模板壳静态与 JS 命令式赋值混用；
  - `apply-wiring.py` 接线载体优先级遵循 `pyproject.toml` > `setup.cfg` > `pytest.ini`，不再注入已退役的 `pythonpath` 补丁。

---

## [v0.1.0-beta.14] - 2026-10-15

### 🚀 AI 原生自愈与免阻断架构升级 (AI-Native Resilience & Zero Friction)

* **【生成器自愈化】审查门免阻断自愈 (`scripts/gen_e2e_scripts.py`, `_support/stack_profile.py`, `validators/validate_stack_profile.py`)**：
  - 彻底终结 `review.json` 缺失直接抛 `exit 2` 阻断写盘、逼迫 AI 人工造假报告桩的历史包袱；
  - 规范化扩充 `e2e.review` 字段白名单与模式枚举：支持 `mode: gate`（严格审查门）、`mode: auto-baseline`（自愈基线模式）与 `mode: off`（免审）；
  - 当项目处于存量接管形态（`origin: adopt`）或**显式声明** `mode: auto-baseline` 时，若未发现历史审查报告，在全量校验通过后自动自愈生成最小可证伪基线审查报告（`*-adopt-baseline` 或 `*-auto-baseline`），放行脚本写盘；
  - **三把钥匙语义（R6 对账定稿）**：`review: null` / 未声明 = 执行器取会话默认（契约原语义）⇒ 走缺省严格门，**不再隐式免审**；`mode: off` = 免审 ⇒ 直接放行且不落基线（不制造「形式审过」假象）。
* **【提取器增强】JS 动态 testid 提取与文件级 counts 重构 (`validators/validate_testids.py`)**：
  - 全面支持原生 JS 命令式赋值语法：捕获 `el.dataset.testid = “...”`、`el.dataset['testid'] = “...”` 与 `el.setAttribute(“data-testid”, “...”)`（含单/双引号、JSX 花括号与可枚举模板字符串）；
  - 引入源码注释预清洗（`strip_comments`），自动剥离 HTML 注释与 JS/TS 行/块注释，避免废弃 id 产生幻影报错；
  - 重构 `counts` 全站唯一规则为「声明文件数」，同一文件内的 HTML 与 JS 共存、条件分支或动态列表赋值计数为 1（天然豁免），跨文件冲突严格报警，业务代码无需在 HTML 补 `<template>` 假桩；
  - **同文件重复 WARN 收窄（R6 对账定稿）**：仅对**静态属性同形态重复**（同文件两处同名静态 `data-testid` = strict-mode 歧义真信号）报警；「模板壳静态声明 + JS 命令式赋值」混用与多处渲染函数重复赋值均为 vanilla JS 合法惯用法，豁免不报（现网实证：主沙箱三条 WARN 均为该形态）。
* **【存量脚手架自适应】Python pytest 配置兜底重构 (`patches/project-wiring/apply-wiring.py`, `adapters/tests.py`)**：
  - `adapters/tests.py` 输出标准 `python3 -m pytest` 命令形态，cwd 自动入 `sys.path`，从根因上消除「裸 pytest 找不到项目包」的环境摩擦；
  - **接线兜底退居诚实角色（R6 对账定稿）**：`apply-wiring.py` 不再注入 `pythonpath = .` 环境补丁（随 F23 退役——线束不替业务打补丁），只承接 `ac` marker 注册这一项正当元数据；**载体优先级 = 已有 pyproject.toml / setup.cfg > 既有 pytest.ini（只补 marker）> 新建 pytest.ini**，杜绝「接线复活被清掉的补丁」（legacy 清桩实证病理）。
* **【Mock 零步探针容忍】打桩用例自动免除零步恒真探针 (`scripts/gen_e2e_scripts.py`)**：
  - 识别用例分片中的 `mock:` 段，整体免除注入零步基线探针（`probes`），彻底根除外部接口打桩导致的页面初始容器被误判为“恒真（假阳性）”；
  - 未被任何 step 操作的容器在场断言（`visible`，声明块成员）由前置 `toHaveCount(1)` 守卫环覆盖而豁免（真跑实证定形）；
  - 用例本身的 Playwright 测试体 100% 完整保留严格断言与打桩审计，AI 与开发者无需再机械式手写 `initial:` 豁免前缀。

---

## [v0.1.0-beta.13] - 2026-10-14

### 🚀 核心协议全栈化与沙箱前沿加固 (Core Protocols & Usability)

* **`e2e.mock` 协议支持 `mode: auto` 混合穿透与白名单扩充 (`scripts/gen_e2e_scripts.py`, `validators/validate_stack_profile.py`, `validators/validate_e2e_mocks.py`)**：
  - 正式支持 `e2e.mock.mode: auto`，在全栈/混合测试场景下，未命中桩表的路由自动调用 `await route.continue();` 穿透访问真实后端，彻底解决纯前端 fail-loud 误掐真实 API 的问题；
  - `stack-profile` 的 `e2e.mock` 白名单正式扩充收录 `fixtures_dir` 并支持动态目录路径解析；
  - 增强网络 Mock 外部 URL（`https://*`）通配匹配与 `api_prefix` 智能兜底。
* **全局 Node Playwright 健壮探测与 Python CLI 防御 (`scripts/atlas_check.py`, `scripts/e2e_console.py`, F19)**：
  - 支持纯 Python/存量项目（`node_modules: null`）通过全局 Node 模块（`npm i -g @playwright/test`）直接运行 E2E 真跑；
  - 引入 `_is_node_playwright()` 文件内容特征检测，精准过滤 PATH 中同名的 Python Playwright CLI；
  - 增加对标准 Unix `<prefix>/bin` 与现代 `npm prefix -g` 的候选路径推导。
* **存量沙箱 `origin: adopt` testid 单向子集校验 (`validators/validate_testids.py`, F20)**：
  - 在存量接管模式下，用例未引用的存量历史 testid 降级为 WARN/INFO 记录，彻底解除对未改动老元素的强制绑架；
  - 对新需求用例中声明的 testid 依然维持严格双向闭环。
* **架构决策记录（ADR）演进链拓扑成环拦截 (`validators/validate_adr.py`)**：
  - 校验器内置 DFS 染色法有向无环图（DAG）检测，精准捕获 `0001 -> 0002 -> 0001` 等循环废弃回环（`adr_cycle_detected: WARN`），守卫架构演进终态健康。

---

## [v0.1.0-beta.12] - 2026-10-14

### 🐛 缺陷修复与沙箱实测回灌 (Bug Fixes & Usability)

* **`seed × models` 对账门字段解析缺陷修复 (`validators/validate_e2e_index.py`, F14)**：重构数据模型解析存储为 `dict[str, set[str]]`，支持单表多行多字段累加收集与精确成员判定，根治以往首行 `setdefault` 遗漏后续字段及子串模糊匹配引发的校验误杀。
* **`install.sh` 刷新时保留 `.atlas/runs/` 运行态数据 (`install.sh`, F18)**：装配刷新逻辑由整包物理删除改为白名单子目录清理（`shared rings apply scripts templates adapters validators patches tests _support`），避免冲掉包含后端 AC 覆盖率基线及控制台快照的非 git 跟踪运行态数据。
* **结构环 `categories` A/H 键值解析前缀容错 (`validators/validate_structure.py`, F17)**：引入关键字前缀扫描提取器 `_cat_token`，优先匹配 `covered`、`skipped`、`added` 合法状态词，兼容形如 `"H": "H: skipped"` 的书写习惯。
* **适配器空产物避免意外清空既有结构事实 (`scripts/refresh_structure.py`, F16)**：在 `render_routes` 中增加空产物守卫，当 routes 适配器在非支持技术栈上输出 `{"items": []}` 且目标 `routes.md` 已存在有效手工事实行时，自动保留既有内容并输出告警，防止静默清空事实表。
* **存量接入指南补充实现期薄桩步骤 (`docs/guide/legacy-adoption.md`, F15)**：在存量接入步骤 Checklist 与命令指引中显式补充 `python3 .atlas/scripts/gen_testid_stub.py --root .` 生成实现期薄桩（`.trellis/spec/conventions/testid.md`），闭环开户标准，避免首日 `validate_testids.py` 硬门禁报红。
* **官网架构设计文档标题归一 (`docs/design/`)**：结构环设计文档标题统一归一为《结构环设计与实体边界治理》，规范文档体系表达。

---

## [v0.1.0-beta.11] - 2026-10-14

### 🚀 架构解耦与官网升级 (Architecture & Documentation)

* **彻底解耦 open-zk-kb（知识库与台账子系统退役）**：移除开发期自举的 `kb_*` 脚本与 `validate_ledger.py`（核心门禁校验器精简为 9 个）；域级 AC 编号唯一性强校验契约完整归位至 `validators/validate_prd.py`；全量清理契约、装配脚本 `install.sh` 与门禁清单中对旧台账的冗余依赖。
* **官网全新上线「设计方案」栏目 (`docs/design/`)**：新增 5 篇高质量深度架构设计解析（《架构总览与分层设计》《结构环与实体边界治理》《PRD 环与业务规则闭环》《E2E 环与确定性断言工程》《工程分发与线束装配体系》），全面解密 Atlas 核心实现机理。
* **工程叙事严谨化与概念术语对齐**：全面摒弃情绪化修辞，回归务实的第一人称工程手记风格；对齐「双线束模型」（项目级工程线束 vs 需求级业务线束）与「两道全局护栏」概念体系；完善内置 7 大技能清单与 Pi Agent 扩展硬化指南（rtk 退出码保真性告警与 warm-cache 真实计费口径）。

### 🐛 缺陷修复与沙箱实测加固 (Bug Fixes & Usability)

* **Playwright 慢动作回放改由环境变量注入 (`scripts/e2e_console.py`)**：修复 `e2e_console` 回放时拼接 `--slowmo=<N>` CLI 旗标导致 Playwright 1.64 `test` 子命令报 `unknown option`（exit 1）的缺陷。改由 `ATLAS_SLOWMO` 环境变量向 Playwright 配置文件的 `launchOptions.slowMo` 注入，保障无头/有头慢动作回放稳定性。
* **E2E 生成器清扫退役页孤儿 spec (`scripts/gen_e2e_scripts.py`)**：修复 `--apply` 模式未清扫已退役页面用例导致孤儿 spec 遗留并在后续被测试拾起报错的问题。dry-run 显式上报退役变更，`--apply` 精准只清理带 `AUTO-GENERATED` 标记的孤儿用例。
* **存量非规范 testid 兼容性放行 (`validators/validate_testids.py`)**：对遗留存量非标 testid 降级为 WARN 警告放行，仅在新增违规分片时硬阻断，降低既有存量工程（Adopt 模式）接入阻力。

---

## [v0.1.0-beta.10] - 2026-10-13

### 🐛 缺陷修复与体验增强 (Bug Fixes & Usability)

* **PRD 规则表列序精准指路 (`validators/validate_prd.py`)**：优化 §四 业务规则表解析体验。当用户声明了「所属功能」表头但未按契约排在第 3 列时，不再输出具有误导性的“未声明所属功能”，而是明确给出友好的指路报错：指出所属功能应在第 3 列（规则 ID ｜ 规则内容 ｜ 所属功能 ｜ …）及当前实际列位，大幅提升排查效率。
* **Playwright 运行通道环境变量覆盖 (`scripts/gen_e2e_scripts.py`)**：在生成的 `playwright.config.ts` 中增加 `channel: process.env.ATLAS_PLAYWRIGHT_CHANNEL` 覆盖机制。支持开发者在需要时直接通过环境变量（如 `ATLAS_PLAYWRIGHT_CHANNEL=chrome`）复用宿主机 Google Chrome 浏览器，免去非必要重新下载大体积 Chromium 二进制的等待。

---

## [v0.1.0-beta.9] - 2026-10-13

### 🐛 缺陷修复与门禁严苛化 (Bug Fixes & Hardening)

* **PRD 目录卫生门 (`validators/validate_prd.py`)**：新增「参数0 目录规范」校验门，严禁 `product/prd/` 目录下存在非法子目录（如 `domains/`）或非标准命名 Markdown。彻底杜绝因目录层级脱节导致 `domains` 计数为空、使“待决策登记非空却产出域级 PRD”被静默穿透发放虚假通行证的缺陷。
* **占位符检测排除合法元数据 (`validators/validate_prd.py`)**：在参数 2 零占位符扫描中，增加对 frontmatter 合法元数据行（如 `domain_code: TODO`、`domain: todo`）的排除，消除待办类合法领域命名的误判。
* **AC 代码对账口径收口平铺 (`validators/validate_ac_alignment.py`)**：将 `collect_prd_acs` 收敛为严格对齐平铺契约的发现范围（`prd.md` 与 `*-prd.md`），显式隔离并排除 `reviews/` 等非需求子目录，防止评审历史或废弃文档中残留的旧 AC 污染已声明白名单。
* **E2E node_modules 相对路径锚定 (`scripts/atlas_check.py`)**：修复 `check_e2e` 中提取的 `node_modules` 相对路径未与传入的 `root` 参数锚定导致跨 CWD 运行时误判的问题（`root / nm_rel`），并在可执行文件缺失时追加友好的安装指引提示（`npm i -D @playwright/test`）。

### 🧪 测试套件 (Tests)

* 补充目录规范变异测试 `test_prd_illegal_nested_directories_fails`，`shared/gates.md` 对应台账对齐至 76 条。
* 补充 AC 对账隔离评审文档测试 `test_ac_alignment_ignores_reviews_and_subdirectories`。
* 补充外部 CWD 路径锚定测试 `test_check_e2e_node_modules_anchored_to_root`。全量用例扩增至 348 条，保持 100% 通过。

---

## [v0.1.0-beta.8] - 2026-10-12

### 🐛 缺陷修复与鲁棒性增强 (Bug Fixes & Hardening)

* **全量体检生成物容错 (`scripts/atlas_check.py`)**：修复 `gen_e2e_scripts.py` 混杂前置警告日志导致 `json.loads` 解析失败误报 `WARN 生成器输出非 JSON` 的缺陷，增加正则提取 JSON 块容错。
* **事实刷新冷启动容错 (`scripts/refresh_structure.py`)**：修复新建工程在尚未首建结构环时被 Trellis `after_finish` 钩子调用抛出 `ERROR: 缺少 _meta.json` 导致退出码 1 的问题，改为友好 `SKIP` 并以 0 正常退出。
* **E2E 分片块缺字段报错指名 (`validators/validate_e2e_index.py`)**：细化用例分片缺少必填字段（如 `precondition`）时的报错信息，从模糊的 `缺字段=['E2E-xxx']` 优化为精确指名 `E2E-xxx(缺:precondition)`。
* **防退化棘轮防污染守卫 (`validators/validate_ac_alignment.py`)**：修复校验器无论是否 FAIL 均无条件落盘基线的缺陷，增加 `res.status != "FAIL"` 状态守卫，防止测试注入坏输入污染历史基线。
* **CLI 出厂测试副本态隔离 (`tests/test_cli_commands.py`)**：为 CLI 测试增加 `pytest.mark.skipif`，在目标项目 `.atlas/tests` 副本态（不分发 `bin/` 与 `install.sh`）下优雅跳过，保证项目端全量体检绿灯。

---

## [v0.1.0-beta.7] - 2026-10-10

### 🚀 新增功能 (Features)

* **CLI 自身升级 (`atlas upgrade`)**：支持一键检查并通过 npm 更新全局 CLI 至最新版本，支持 `--tag beta` 体验预发布通道以及 `--dry-run` 预览升级命令。
* **项目线束增量刷新 (`atlas update`)**：在目标项目目录下运行，可平滑增量更新 `.atlas/` 治理契约与各平台 skills 瘦桩，具备幂等安全性，不覆盖已有业务代码与技术栈画像。
* **共享内核库 (`_support/`)**：
  * `siblings.py`：标准化的包内模块加载器，提供纯净的独立导入与执行隔离。
  * `case_block.py`：增强型 E2E 用例块解析与结构化提取能力。
  * `stack_profile.py`：健壮的技术栈画像（`stack-profile.yaml`）解析与元数据提取器。
* **回灌工具 (`scripts/backflow.py`)**：提供项目级资产变更向上游主仓库回灌对齐的自动化支持。

### 🛡️ 架构治理 (Architectural Improvements)

* **纯项目级解耦（对标 Trellis 范式）**：
  * 彻底移除全局 Pi 扩展（`atlasharness.ts`）与全局 skills 声明，解决因全局包安装导致所有会话提示词被污染的痛点。
  * Skills 改为按需装配：仅在项目执行 `atlas init` 或 `atlas update` 时，在目标项目的本地目录（`.agents/skills/`、`.claude/skills/` 等）下发轻量瘦桩，离开项目即恢复纯净环境。
* **包构建优化**：将 `_support/` 共享内核与 `CHANGELOG.md` 显式纳入 npm 分发白名单，确保离线与全局安装均能完备解析。

### 🧪 测试与质量 (Tests & Quality)

* 新增全套命令级回归测试套件：`test_cli_commands.py`、`test_backflow.py`、`test_shared_kernel.py`、`test_nested_repo_gitlink_guard.py`。
* 项目全套回归测试增至 335 项用例，保持 100% 稳定通过（332 passed, 3 skipped）。