# RFC-20270101-01 · 写回门前移、确认稿骨架、结构基线锚与单卡领取预填（#186–#189）

> r6 · 2027-01-01 · 慢车道方案，[A 路](REVIEW-20270101-01-a-issues-186-189-writeback-prefill-and-baseline-anchor.md)r1–r3 与 [B 路](REVIEW-20270101-01-b-issues-186-189-writeback-prefill-and-baseline-anchor.md)r1–r3 均通过（B 路 r3「通过」，A 路 r3「修后通过」的两处口径 P1 已修入本版）。**维护者已拍板，本地实施完成**（2027-01-01，含 §5 的预检范围收窄），实现与复验见 §4。正文行号基线 `4403de6c`（`main`）。
> 来源：[确认稿模板缺写回必填项 #186](https://github.com/sunwenzhe-git/atlas/issues/186)、[finish 先归档后写回 #187](https://github.com/sunwenzhe-git/atlas/issues/187)、[结构基线等式自锁 #188](https://github.com/sunwenzhe-git/atlas/issues/188)、[单卡不预填领取表 #189](https://github.com/sunwenzhe-git/atlas/issues/189)。四条均 OPEN、无评论，同批自动上报于 `v0.7.0-beta.15`。
> 提案作者：@sunwenzhe-git｜影响范围：脚本工具（`scripts/`）、共享内核（`_support/`）、门册（`shared/gates.md`）。
> 决议记录：子案 B2 为门类（plan 新增 exit 2 拦截），附 `research/decisions/2027-01-01-plan-writeback-precheck.md`（`decision_record_check.py` PASS）；其余子案不适用（非门类）。

## 1. 现象与取证

四案同属「需求落点收口链」上的判据错位：判据的**判定位点**与**数据形态**不匹配——模板不写门要的字段、归档发生在门之前、基线锚在会漂移的量上、机器能算的行留给手抄。

| 案 | 触发形态 | 源码取证（基线 `4403de6c`） | 修正目标 |
|---|---|---|---|
| #189 | 无 `split.md` 的默认单卡 plan | `_support/workflow_plan.py:2541-2557` `write_claim_items` 的 `entries is None` 分支只写表头与分隔行；`:2859-2860` 非 split 卡恒传 `task.get("split_entries")` = `None`；`:2658-2678` `write_coverage_matrix` 只写表头。同函数 `:2564-2580` 的 split 分支写全 `\| R-NN \| <落点>#R-NN \|` 与 `领取条目数：N` | 单卡默认预填本节点全部条目，矩阵同步出行 |
| #186 | 初始需求建稿后置「已确认」直接 plan | `:1713` `render_requirement_doc` 仅写 `**类型**`/`**状态**`；`:1274-1279` 缺 `affected_domains`/`fact_snapshot` 只进 findings，`:430-431`（`scripts/atlas_workflow.py`）只打 WARN；`_support/fact_writeback.py:2180-2208` 同一组字段在 finish 写回门 fail-closed | 模板内置收口必需骨架；plan 用同一判据只读预检 |
| #187 | 首轮实审集含确认稿，finish 归档后写回门失败 | `scripts/atlas_workflow.py:2008` `finish_task`（内部 `:1799` `archive_task`）返回后 `:2032` 才 `run_closeout_gate`；`:2052-2053` 失败只设 `paused_reason`；`:1677-1699` `_verify_requirement_gate` 对归档卡一律 `no_task_card` 并指回 finish | 写回门只读预演前移到归档前；归档卡指路不再互指 |
| #188 | 已开户结构事实的仓做常规迭代 | `_support/workflow_finish.py:1079` 读工作树 `_meta.json`、`:1099` 要求 `baseline.commit ≡ HEAD`；`scripts/refresh_structure.py:969-979` 产品侧任一 status 条目即拒推进、`:992` 锚到 `rev-parse HEAD`；`_support/change_set.py:160-175` `status_entries` 保留 XY 两列而 `refresh_structure.py:957` 丢弃；`_support/workflow_causes.py:44` 计 charged | 锚到暂存树摘要；暂存不计脏；基线落后改 uncharged |

**#188 的四条互锁**（每条独立可复现，合起来才是自锁）：

1. **R3 暂存算脏**：`maybe_advance_baseline` 把纯暂存（XY 的 `Y==' '`，工作树 ≡ index）与工作树分叉一并当脏 ⇒ 暂存态下 `--chain` 永不自动推进。D214（`DESIGN.md:680`）已用 `--advance-baseline` 扩越脏树解决「可达性」，但保留了「暂存实现算脏」判据。
2. **R4 虚假溯源**：推进时 `baseline.commit = rev-parse HEAD`，而事实表由适配器按**工作树**生成（`refresh_structure.py:881-886` 无 `cwd`、`load_adapter:455-462` 直读 `.adapter-out/*.json`）⇒ 含未提交新键的事实表被锚到不含该键的提交。
3. **R5/R6 过门态唯一**：`clean_exempt_prefixes`（`:62-73`）豁免整个 `.atlas/` ⇒ `_meta.json` 未暂存改动不算脏；但内容封口 `_support/workflow_finish.py:401-409` 三分类（`review_artifact_prefixes` / `allowed_extra` / `TASK_CARD_PREFIX`）不含 `.atlas/spec/` ⇒ 暂存即 `scope_stale`。唯一能过 finish 的态 = 「`_meta.json` 已改且未暂存」。
4. **R7 提交即红**：提交含 `_meta.json` ⇒ HEAD 前移 ⇒ `baseline.commit ≠ HEAD` ⇒ 下一卡必红。等式在「基线文件受跟踪且随代码入库」的工作流下**提交后不可能成立**。

**DR1 声明**：子案 D 改变以下已落裁决——RFC-20261122-05 / D214 的 `baseline ≡ HEAD` 等式、D214 保留的「暂存实现算脏」判据（`shared/gates.md:51` 登记的 F26 自进前置④）、D214 ④ 中 `freshness_fail` 的「基线落后」一支计费。旧行号 = `_support/workflow_finish.py:1099`、`scripts/refresh_structure.py:957-984`、`shared/gates.md:51,63`、`DESIGN.md:680`；新证据 = #188 的提交后实测（`check_structure_freshness` 在仅提交基线文件后立即 `FAIL`）与 R4 的 `git show <C0>:<路由文件>` 零命中对照。

**既有钉的预期改写集**（Red First 时逐条先红）：

- `tests/test_atlas_workflow.py:1869-1882`（`test_plan_with_requirement_writes_items_and_matrix`）断言 plan 后 `coverage_matrix_findings(task_dir) == []` 且矩阵只有表头，注释写明「骨架示例沿用既有零领取口径」——它恰好钉住了 #189 的缺陷形态。改写后断言预填 N 行与一条汇总 WARN。
- `tests/test_atlas_workflow.py:3893`（`test_finish_structure_blocks_stale_baseline`，M196）断言 rc 1——该场景（手写 meta 无 `index_digest`、代码变更后提交）在新判据下仍拒收、文案不变，但 D3 把 rc 改 2、cause 改 `structure_baseline_stale`。
- `tests/test_guarded_continuation_p2.py:214-219` 断言陈旧 baseline 的 `cause == "freshness_fail"`——同上改 `structure_baseline_stale`。
- `tests/test_atlas_workflow.py:6571-6586` 断言 `count("**fact_snapshot**：") == 1`——B1 的 extra_fields 覆盖规则须保它绿（对拍，不改预期）。

**同根对照**（`duty-review/bugs.md`「工作流 / 审查 / 回推 / 写回」段）：#187 命中②「归档、写回、暂存分步完成时逐个注入中途失败」；#188 与 #189 命中「自感知上报」段「判据可被形态 / 措辞 / 配置满足（门看着绿、东西用不了）」；#186 对应 E2E 段①的同形风险「契约新增字段或守卫面与生成器实现不同步」。留出验证与范围见 §4.5。

## 2. 决策与取舍

### A. #189：单卡默认预填，零领取保留显式出口

`write_task_card`（`_support/workflow_plan.py:2755`）新增关键字参数 `requirement_item_ids: list[str] | None`。`:2859-2860` 的 `entries` 三级回退，**每级只认 `is None`**（`[]` 是显式空拆分，按真值回退会把它扩写成全节点）：`task.get("split_entries")` → 增量合并后保留在 meta 的 `split_entries`（`:2805-2811`，存量卡曾有 split 归属而本轮无 `split.md` 时不扩写）→ `requirement_item_ids`；三级皆空 ⇒ 现行空骨架。两个调用方各自传入：`cmd_plan`（`scripts/atlas_workflow.py:605-615`）复用 `:407` 已解析的 `req_root`，取 `requirement_item_ids(req_root)` 的键序（`:260-293`，与 verify 同 `first_table` 口径）；成员仓 `_support/solution_task.py:65-75` 的包装层 `_write_task_card` 加 member root 入参、`:851` 调用点（持有 `member`）传入，经 `resolve_requirement_root(member_root, rel)`（`:494-498` 先例）解析后同法取键序——成员仓与根仓同批接线，不留「静默不预填」的缺省。`requirement_item_ids` 解析失败回退空骨架时 stderr 打 WARN 点名落点——空骨架自带零领取标记，不点名就等于机器代写「本卡不承接需求条目」。`write_coverage_matrix`（`:2658-2678`）新建时读同目录领取表的机器行 ID，每个 ID 预填一行，四列格值均为 `UNRESOLVED`。

**孤儿扫描的骨架判据同步**（B 路 r2 N1、A 路 r3）。`_orphan_guards`（`scripts/atlas_workflow.py:169-219`）按数据行采样：`:175` / `:217` 矩阵「含任何数据行 → 保护」，`:207` 领取表 `expected` 取自 `split_entries`。预填后 split 子卡的矩阵也有 `UNRESOLVED` 行 ⇒ 旧判据把纯机器骨架的子卡判成人工内容 ⇒ `--prune-orphans` 失效（落刀实证：3 条既有孤儿钉先红）。改为同一判法：**整文件等于生成器输出才算骨架**——按当前 meta 重生成领取表（split 卡用 `split_entries`，单卡用落点 `items.md` 的 ID）与矩阵骨架，与盘上文件逐字节比对，两文件都相等才视为纯骨架、可清；任一不等 ⇒ 保护。只采样数据行不够宽——表外人工文本、`CLAIM_NONE_MARKER` 行、三步出口做到一半的卡都会被误清。输入无法确定（缺 `requirement_root` / 落点不可解析）⇒ 保护。同一 unit 重跑时，拆卡收回成单卡的原子卡、单卡拆成多卡的原单卡都可能成为孤儿。

- **为什么预填 `UNRESOLVED` 而非留空**：`matrix_row_findings`（`_support/workflow_verify.py:535-548`）对留空逐格报「列留空」，N 条目 ⇒ 4N 条 WARN；对 `UNRESOLVED` 汇总为一条「存在 UNRESOLVED（待裁决面）」（A 路核验：恰一条，无其他 finding）。plan 时点的格值语义正是「尚未判定」，且骨架说明行（`:2669-2670`）已把 `UNRESOLVED` 列为合法值。
- **零领取出口是三步**（A 路 r2）：verify 只在零行时认标记（`_support/workflow_verify.py:458`），所以收窄出口 = ① 计数行改为 `领取条目数：0（本卡不承接需求条目）` ② 删掉全部机器行 ③ 清掉矩阵对应行（矩阵已存在不重写，`:2664`；不清则 N 条幽灵行 WARN）。骨架说明行同步写成这三步。`write_claim_items` 合并分支在文件已含 `CLAIM_NONE_MARKER` 时整文件不动并打 WARN——否则 `:2646-2650` 会在标记行之外再插一条 `领取条目数：N` 并回填机器行，0/N 并存；该守卫 split 与非 split 两分支共用（split 分支同样有此缺陷）。
- **不变**：三级皆空仍写空骨架；已存在文件沿用「跳过 / 合并机器行、保留人工行与豁免标记」逻辑（`:2582-2655`）；split 分支的机器行合并逻辑不动；`task.json` 不新增键（预填 ID 不进 meta）。
- **如实声明**：预填后 plan 重跑会把被人工删掉的机器行加回（split 分支现行行为 `:2626-2635`）；人工收窄走上面的三步出口，而非只删机器行。
- **最强反方与证伪**：预填让「漏领只 WARN」的软纪律失去发现漏填的机会——但单卡对单落点的默认语义本就是全领，漏领 WARN 在此形态下只会来自手删机器行，不是真漏。若出现「落点 `items.md` 含不应被本卡承接的条目且无 `split.md`」的合法场景 ⇒ A 不通过；该场景的正解是写 `split.md`。

### B. #186：模板自带骨架，plan 用同一判据只读预检

**B1 模板内置**（`render_requirement_doc:1711-1736`）。对「初始需求」类型，在 `**状态**` 行后追加三行变更包元数据：`**affected_domains**：`（值空 = 已声明空，`read_requirement_fields:1177-1187` 取空串、`_parse_domain_list` 得 `[]`；不能写「无」——会被当域 slug）、`**affects_global_fact**：否`（闭集值，`:1281`）、`**fact_snapshot**：无`（门只看键存在性 `fact_writeback.py:2180-2182`；零域时 `register_fact_snapshot:653-656` 本就无登记对象，按 `global-rules.md` §5 可无项显式写「无」；A 路核验：`_snapshot_span:537-557` 只认键行，登记时整段替换首行为「如下」，相容）。文末追加 `## 按域变更 delta` 节，节体内单独一行「无」（`DELTA_HEADING_RE:37` 不要求序号，避免与用户自加节撞号）。

- **缺省行只在 body 与 `extra_fields` 均无该键时追加**（B 路 r2 F2）：`--from-file` 稿（RFC-20261231-05 #185 后快照可留在确认稿里）与 `_migrate_one_card` 迁入稿都可能自带 `**fact_snapshot**：` 或 `## 按域变更 delta` 节；无条件追加会让键计 2（`tests/test_atlas_workflow.py:6579-6586` 钉「未传 extra_fields 时保留草稿原样」）或让 delta 节计 2（`no_fact_delta_declared` 要求全文恰一节 ⇒ 合法稿反被 B2 拦下）。键的检测复用 `read_requirement_fields` 同一正则、节的检测复用 `DELTA_HEADING_RE`——不按字面整行比对，松拼写的标题才不漏判。`extra_fields` 同名键同样覆盖缺省行（三键皆然），`:6571-6578` 的 `count == 1` 钉保持绿。
- **注释规约**（A 路 B-3）：说明「何时填域、如何改为域小节 + delta 表、用 `atlas workflow fact-snapshot` 登记」的 HTML 注释**每条单行内联**、**放在 delta 节之外**，且行首不得出现 `#` 接「按域变更 delta」或「域：」的字面——delta 解析与零域声明以 raw 全文为基面（`fact_writeback.py:2185-2186` 直读，不 `strip_fences`、不剥 HTML 注释），多行注释内的示例标题会被当真，节体内的注释行可能被 `_is_delta_table_row` 判残留。
- 受影响的三个「初始需求」调用方同得骨架：`cmd_requirement`（`scripts/atlas_workflow.py:303-306`）、`_migrate_one_card`（`:1076`）、solution 父落点（`_support/solution.py:4234-4235`）；成员切片（`kind="跨仓子需求"`）与其他类型不动。「候选」态下 `requirement_change_package_findings:1265` 零输出，新字段不产生 WARN。

**B2 前置修补：`dry_report` 封口**（A 路 B-1、N-1，两处 P0；落刀实证第三处）。`_run_closeout_gate_locked` 有**三处**写盘点在 `dry_report` 守卫之外，dry 预演名不副实：

- `fact_writeback.py:2414-2417` `if req_text_current is not None: writeback.write(doc, req_text_current)`，与 `:2395` 的 `if not dry_report:` 同缩进；`req_text_current` 由快照 rebase 路径置值（`:2329-2331`，触发 = 快照行与域事实文件 sha 不符）。后果：dry 改写 `requirement.md`。
- `:2500-2515` `if all_applied:` 块内的状态行推进 `writeback.write(doc, advanced)`——评审漏报，Red First 实证：前两处封口后钉仍红在 `requirement.md` 索引 33（「已拆」→「已收口」）。后果：dry 把落点推进为已收口。
- `:2545-2560` `_stage_with_retry` 与两条 `attempts_append`（`:2553-2560`）整段无守卫，夹在 `:2514` 块与 `:2562` 块之间。后果最重：dry 下 `domains_rec` 已是 `applied`、`written_files_sha256` 取自未写盘的原文件（`:2438-2439`），台账里多出一条假 attempt；随后的真实门 `current_attempt`（`:722-725`）取到它 ⇒ `_domain_artifacts_intact`（`:136-152`）原样成立 ⇒ `:2285` 标 `reused`、`:2291` 跳过写盘 ⇒ delta 从未写入域事实，而 `all_applied` 为真、状态行推「已收口」、索引刷新；`attempt_written_files`（`:769-789`）同时把假 `written_files` 放进新鲜度门 `allowed_extra`。

现状唯一 `dry_report=True` 调用方是测试（`tests/test_fact_writeback.py:2497`），洞不咬人；本批 B2 与 C1 都要靠它做只读预演。封口：`:2414` 加 `and not dry_report`；状态行推进的写盘与 `metadata_files` 进 `if not dry_report`，`status_advanced` 在 dry 下仍置为预演结论；`:2545-2570` 整段套 `if not dry_report:`（不早退——其后 `:2580-2592` 是 gate 返回字段的只读组装）。`:2085` docstring 的调用方清单补 plan 预检与 finish 归档前预检。不改非 dry 行为。钉 M471 = `test_closeout_gate_dry_report_writes_nothing`。

**B2 plan 同源预检**（`scripts/atlas_workflow.py:430-431`）。触发条件 = 非 `--dry-run` ∧ `affected_domains` 键存在（含空值）∧ 状态 ∈ {已确认, 已拆} ∧ 类型 ∉ {缺陷, 跨仓子需求}（与 `:1272` 的 `defect` 豁免同口径；plan 期尚无关联卡，`requirement_closeout:1521-1531` 的 `bool(related)` 恒假 ⇒ 必 `pending`，不能用它判 `required`）。触发时经 `precheck_writeback` 调用 `run_closeout_gate(root, req_rel, dry_report=True, _lock_held=...)`——plan 入口全程持 `WriteLock`（`atlas_workflow.py:2836`，置 `args._lock_held`），`run_closeout_gate` 自取的锁不可重入（`fact_writeback.py:2085-2092`），不透传必返回锁冲突。透传规则写成一句：**`skipped_reason ∈ WRITEBACK_PRECHECK_BLOCKING` 才拦**（`frozenset({"change_package_incomplete", "delta_parse_failed"})`，住 `fact_writeback.py`，与 C1 共用），⇒ exit 2、不生成任务卡、不入 attempts，findings 原样透出；**其余一律放行**——包括软 skip（`already_closed` / `state_not_ready` / `increments_pending` / `children_pending` / `archived_requirement` / `requirement_root_unresolvable` / `facts_layout_conflict`）、`status == "error"`、conflict 与成功形态，只 WARN 或静默。它们不是确认稿形态问题，plan 阶段也不该拦。

- **耗时如实**：dry 预演每域会跑差分校验器两次（`:1907-1946`，临时目录物化 index，无仓内副作用）——plan 多出的耗时 = 一次完整写回门的只读部分。

- **单一实现**：B2 不复制判据，直接调写回门本体；finish 侧 `:2157-2208` 的只读段落不改。
- **最强反方与证伪**：plan 阶段硬拦会把「先建卡再慢慢补确认稿」的工作流堵死——但该工作流的终点本就是 finish 必败（#186 本体），提前到 plan 只是让失败发生在改代码之前。若出现「plan 时 delta 节尚不可知、必须建卡实现后才能确定受影响域」的合法类型 ⇒ B2 不通过；此时应收窄触发条件而不是放宽预检。证伪命令：对已确认的初始需求落点删去 delta 节后 `atlas workflow plan --json`，预期 rc 2、stderr 含 `delta_parse_failed`，与其他 plan 错误相同，不写 attempts。

### C. #187：写回门只读预演前移到归档前，归档卡指路不再互指

**C1 归档前预检**。与 plan 共用 `precheck_writeback` 透传结果，只在已声明 `affected_domains` 的末卡执行。`_support/workflow_finish.py:1765-1776` 现有归档前预检位（RFC-20261231-01 子案 F / #174 的 `precheck_change_merge`）**之内**——即嵌套在 `product_fact_writeback == "required"` 的分支里（`:1770`），与 `precheck_change_merge` 同层——追加：`run_closeout_gate(root, req_root, dry_report=True, _lock_held=True)`（`finish_task` 此时在 `lock_ctx` 内，`:1750-1751`），`skipped_reason ∈ WRITEBACK_PRECHECK_BLOCKING` ⇒ `raise FinishError(cause="fact_writeback_conflict")`，卡不置 `completed`、不归档，修完直接重跑 verify / finish。放到 `required` 分支之外会让非末卡被拦而归档后的写回门本体根本不跑。

- **判定集只含两项**（A 路 C-1）：`:2157-2208` 区间还含状态门（`:2159-2161`）与 `increments_pending`（`:2164-2177`），现行语义是软 skip（增量先收口是合法流）；预检只认确认稿形态的两项，软 skip、`status=error` 与 conflict 原样透传不拦。A 路核验：只读段输入全部读需求落点与谱系目录，不读 task.json，归档前后两时点输入一致，前移语义成立。
- **不变**：写回门本体与写盘时机不动（仍在 `cmd_finish:2030-2035`）；`fact_writeback_conflict` 仍为 charged；`--force` 不绕（与 `precheck_change_merge` 同位同待遇）；已归档卡重跑路径（`archive_month(...) is not None`）不跑预检。
- **最强反方与证伪**：归档前预检通过、归档后写回仍可能因写盘阶段失败产生半收口——本子案只消除「确认稿形态」这一类可预知的半收口，不承诺零半收口。写盘阶段的失败需要回滚归档或恢复路径，属 C2 议题。

**C2 归档卡指路**。`_verify_requirement_gate:1677-1699` 归档分支读同目录 `delivery.json`（`record_delivery:1400-1402` 写 `{"version": 1, …}`，`requirement ∈ {closed, pending, manual, blocked, not_applicable}`）；`requirement == "blocked"` 时不再指「重跑 finish」，改为如实指出：本卡已归档但需求收口未完成；修复确认稿会改变实审内容，须为该卡出新一轮审查后再 finish，命令 `atlas review --unit <ID> --staged --round <N+1>`。

- **入口可达性**：`resolve_task_dir`（`_support/guarded_continuation.py:390-399`）兜底扫归档区，`archived=True` 时跳过 WriteLock 竞态块（`scripts/atlas_review.py:1280-1291`），`_run_review` 对无活跃 `task.json` 的卡跳过 `requirement_card_gate`（`:1306,1317-1319`）。新报告落 `product/reviews/<当日>-impl-review-<ID>/`，finish 侧 `_latest_review_dir`（`workflow_finish.py:495-508`）取为最新。
- **派工面来源**（A 路 C-2）：`active_task=None` 时 `--staged` 应审集 = 暂存面全部候选文件（`atlas_review.py:260` 默认豁免口径），不依赖 task.json；派工单会带「本卡未声明 paths」的退化提示（信息性）。round ≥ 2 的 scope 继承只吞「内容未变且已暂存」面（`:1106-1122`），确认稿已变 ⇒ 不继承 ⇒ 落入新实审集。
- **N 的取法与兜底**：N 取归档时最新 `review.json` 的 round；报告缺失、损坏或无 round 字段 ⇒ 文案退化为不带具体轮次的指引（「取 `product/reviews/` 下该卡最新报告 round + 1」）。下一轮 N+1 已达 `ROUND_CAP`（`shared/gates.md:53`）⇒ 文案改指该行的升级通道，不拼 `N+1`。仅接受正整数轮次，其他值提示人工核对。
- **范围声明**：C2 只修文案，不新增状态转换。为归档卡重开审查的 verify 层通道或 `archive --restore` **明确不做**（维护者拍板，`DEF-20270101-01` 已标 dropped）：理由 = C1 消除确认稿形态错误导致的半收口，不排除写盘时才发生的实际冲突。存量卡已有复审入口（`atlas review --staged --round N+1` 对归档卡可用，C2 文案指向它）；恢复路径是新的状态转换，需要对称实现归档索引修复，代价与收益不匹配。重开条件 = 再次出现「归档 + `delivery.json.requirement == blocked`」的卡且 C2 文案指出的出路走不通。

### D. #188：锚到暂存树摘要，暂存不计脏，基线落后改 uncharged

**D1 暂存树摘要锚**。`scripts/refresh_structure.py` 新增 `product_index_digest(root) -> str | None`：`git ls-files -s -z` 枚举**根仓** index 条目（含 stage 列），剔除 `clean_exempt_prefixes` 命中项，任一条目 stage ≠ 0（未合并索引）⇒ 返回 `None`；否则按路径排序后对 `mode SP oid SP stage TAB path NUL` 序列取 sha256。**推进侧与校验侧都只算根仓、不带 `trees`**（A 路 r3）：推进侧 `maybe_advance_baseline` 本就 root-only（`:949` 的 `status_entries(root, strict=True)`），若校验侧聚合成员树而推进侧不聚合，多树卡会恒不等、永久 FAIL；root-only 同时与脏面判据排除成员树根（`_worktree_dirty_paths:1048-1049` 的 `member` 前缀）同口径——成员仓的结构事实由成员仓自己的 finish 负责，父仓只经 D4 观测。`maybe_advance_baseline` 推进时写入 `meta["baseline"]["index_digest"]`；摘要为 `None` ⇒ 不推进，与 HEAD 不可得同待遇（否则会写 `index_digest: null`，校验侧按「不存在」静默回退 commit 判据）。`baseline.commit` 保留为信息性字段。`_meta_note` 改为「`index_digest` = 事实表所描述的暂存态摘要；`commit` = 推进时 HEAD（记录用）」。

`check_structure_freshness:1058-1140`：`baseline.index_digest` 存在 ⇒ 与当前 `product_index_digest(root)` 比较，相等才进入脏面三分诊；不等 ⇒ `FAIL`「结构事实落后当前暂存面——先重刷」；当前摘要为 `None`（未合并索引）⇒ `FAIL`「存在未合并索引，结构事实新鲜度不可证」；不存在（存量 `_meta.json`）⇒ 沿用 `commit ≡ HEAD`。首次经新版重刷即自动升级，不迁移存量。`:1140` PASS reason 的「baseline ≡ HEAD」措辞同批改为「事实摘要 ≡ 暂存态」。

`product_index_digest` 在 finish 侧**单独** `try/except` 导入，不并进 `_load_refresh_helpers`（`workflow_finish.py:1036-1041`）的整体 import：旧 `scripts/` 配新 `_support/` 的混装下整体 import 会 `ImportError` ⇒ 整门 FAIL「装配残缺」；单独导入缺失 ⇒ 回退 commit 判据并留痕。

**D1 早退条件同步**（A 路 r1 中间发现，P1）。`:982-984` 的「已与当前 HEAD 对齐 ⇒ 不重复推进」早退位于写 `meta["baseline"]`（`:992`）之前。新判据下若只比 commit：存量 meta 已有 `index_digest`、HEAD 未动、暂存面已变时，`--chain` 早退不刷新摘要 ⇒ finish 按摘要不等红 ⇒ 重刷再次早退，形成死循环。以 `index_digest` 对齐为早退条件（允许单独提交元数据造成 HEAD 前移）；摘要不等时继续走推进、刷新 `index_digest`。

**D1 摘要豁免面的盲区声明**（A 路 D-1）。摘要沿用 `clean_exempt_prefixes`（`.atlas/`、`.adapter-out/`、资产目录）有两个理由：`_meta.json` 自身在 `.atlas/spec/structure/` 下，不豁免即摘要自引；与脏面判据同口径。代价：「仅提交 `.atlas/`、`.adapter-out/`、资产目录内文件」不触发重刷，而现状的 commit 等式会因 HEAD 前移触发。这些前缀按 `global-rules.md` §10 不是产品代码宿主，适配器读它们是误用；本批把这条盲区写进 `shared/gates.md:63`「不查什么」列，不假装没有。A 路 r2 建议补「适配器输入面 ∩ `clean_exempt_prefixes` = ∅」的钉——适配器输入面由目标项目 `stack-profile.yaml` 的 `adapters:` 段决定，机器无法枚举，本批**不铸这条钉**，按 `global-rules.md` §17 口径如实登记为纪律面盲区；自定义适配器读豁免区时由维护者人工核对。

**D2 暂存不计脏**。`maybe_advance_baseline:957-962` 的脏面判据从「任一 status 条目」收窄为「工作树分叉」：只取 XY 的 `Y != ' '`（含 `??`）的条目，再过滤豁免前缀与 `structure.local_dirty_paths` 申报面。纯暂存（`Y == ' '`）不再拦推进。与 finish 侧 `_worktree_dirty_paths`（`workflow_finish.py:1045-1055`，走 `change_set.unstaged_content_paths`）同口径。漂移冻结（`:935-937`）与被拦类别裁决（`baseline_advance_decision:911-920`）不动——新增键仍需 `--advance-baseline` 人工背书。A 路核验：`status_entries(root, strict=True)` 带 `--no-renames`，R/C 双记录分支不触发，`Y` 列判据不丢工作树分叉信息。

**D3 计费口径**。`check_structure_freshness` 的 `FAIL` 返回新增 `cause` 键：摘要不等 / commit 落后 ⇒ `structure_baseline_stale`；半暂存与未申报脏面 ⇒ `freshness_fail`（不变）。`_validate_finish_gates:1661-1662` 取 `structure.get("cause") or "freshness_fail"`。`_support/workflow_causes.py:36-83` 增 `"structure_baseline_stale": False`（uncharged，exit 2）——刷基线不需要改业务代码，与 `worktree_dirty`（`:69`）同轨。`atlas workflow status` 的 charged 聚合（`scripts/atlas_workflow.py:2363-2391`）随之不再把基线刷新计入实现失败；`vf_fail` 尺数可解析行数、不读 `charged`，不受影响。

**D4 成员仓基线观测面**（B 路 F4、r2）。`_support/solution.py:842-849` `_atlas_baseline` 读成员仓 `baseline.commit`，`:1060` 入成员状态，`:1730` 原样写进锁，`:4701-4704` 与锁值比较、`strict` 下 FAIL。新版下暂存态推进只改 `index_digest` 不改 `commit`，只读 commit 会漏报；若直接把该键换成摘要，旧版读者读新版写的锁（摘要 ≠ commit）会恒报漂移，违背「不比现状差」。改为双键：`atlas_baseline` 保留 = `commit`（兼容旧读者），新增 `atlas_baseline_digest`（仅 meta 有摘要时写）；`:4701` 两侧锁/当前皆有摘要键才比摘要，否则比 commit。基线版本 `_support/solution.py::read_lock` 校验版本和成员对象形态，不限制成员附加键；`:4848` 是清单检查，并非锁检查。`:4703-4704` 文案改为打印实际比较的键名与值，否则摘要不等时会显示两个相同的 commit。`atlas_baseline` 在 `tests/` 零钉，无既有用例接住，D4 钉全为本批新增。

- **如实声明**：D1+D2 下零漂移重锚会变频繁（暂存态即可自进），成员仓的 `index_digest` 随之更常变 ⇒ solution 锁在 `strict` 下的「成员 Atlas baseline 漂移」FAIL 会比现状多。这是基线真实变动的如实反映，不是回归；用户侧的动作仍是重锁。

**四条互锁的解除对照**：D2 解 R3；D1 解 R4 与 R7（提交不改变 index 内容 ⇒ 摘要不变）；R5/R6 保留封口强度，流程改为实现先暂存，再刷新，把结构文件一起暂存后运行 verify，最后 finish。审后新增文件仍须重审，不新增豁免。

- **如实声明（人审豁免组合，A 路 D-2）**：override 在工作树分叉时推进后，分叉文件若事后被申报进 `structure.local_dirty_paths`，则既不算脏也不动摘要，事实表描述的申报本地面不被锚见证——这是申报面既有的人审豁免语义（loud log + 归档 `task.json` 留痕），本批在 `_meta_note` 与 `gates.md:63` 改述中点名。
- **不变**：`--apply` 默认零变化承诺（`:489` 既有钉）；`--force` 不绕新鲜度门；脏面三分诊（半暂存恒 FAIL / 未申报 FAIL / 申报豁免留痕）；多树 `trees` 语义（摘要与脏面都沿 `change_set` 既有口径）。
- **兼容**：存量 `_meta.json` 无 `index_digest` ⇒ 旧判据；旧版重刷过的 `_meta.json` 在新版 finish 仍按 commit 等式判——不比现状差。
- **最强反方与证伪**：摘要在 finish 合法态下才等价于「事实表对应的代码态」——若 override 推进时工作树 ≠ index，摘要记录的是 index 态而事实表描述工作树态；此后把脏改动 `git add` 会改变摘要 ⇒ finish 红 ⇒ 重刷。这是多一次刷新，不是漏放。真正的反例是「override 推进后工作树分叉、用户**不**暂存直接 finish」——由脏面三分诊拦下（未申报未暂存 ⇒ FAIL），不依赖摘要。若能构造「摘要相等而事实表已过期」且输入落在非豁免前缀的用例 ⇒ D1 不通过。证伪命令：暂存新增路由的源文件后 `refresh --chain --advance-baseline`，再 `git commit` 仅含 `.atlas/spec/structure/`，随后只读调 `check_structure_freshness(Path('.'))`，预期 `status=PASS`（现状 `FAIL`）。
- **其他备选**：
  - **仅放行纯基线提交**（`git diff --name-only baseline HEAD` 全落在 `.atlas/spec/structure/` ⇒ 视为新鲜）：只解 R7，不解 R3 / R4，且要求基线文件单独成一个提交——把纪律负担转给用户。不采。
  - **issue 方案 B**（读 INDEX 的 meta、`.atlas/spec/structure/**` 纳入 finish 统一暂存或封口豁免）：若「读 INDEX」即为锚暂存树，与 D1 同功效也能解 R7；但它把 `_meta.json` 拖进暂存面，就必须同时扩内容封口豁免（B-① 与 B-③ 耦合），代价高于「让 `_meta.json` 留在 `.atlas/` 脏面豁免里、随代码提交」。不采。

## 3. 改动面清单

- [x] **代码**：`_support/workflow_plan.py`（A、B1）、`_support/solution_task.py`（A 成员仓接线：包装层加 member root 入参）、`_support/fact_writeback.py`（`dry_report` 封口：重锚、状态行、暂存与台账、判定集常量、`:2085` docstring）、`_support/workflow_finish.py`（C1、D1、D3）、`_support/solution.py`（D4 双键）、`scripts/atlas_workflow.py`（A 调用方与孤儿骨架判据 `:169-219`、B2、C2）、`scripts/refresh_structure.py`（D1、D2）、`_support/workflow_causes.py`（D3）
- [x] **契约 / 门册 / 台账**：`shared/gates.md:63`（新鲜度门判据改述 + 「不查什么」列补摘要豁免盲区）与 `:51`（baseline 自进前置④改述）（D3 的 `structure_baseline_stale` 同步在新鲜度行）；`DESIGN.md` §12 新增 D250（DR1 引 D214 与 `gates.md:51`）；`CHANGELOG.md` 新建 `[Unreleased]` 段一行
- [x] **文档同步**（B 路 F3）：`docs/map/cli.md:19`（逐字写死的「baseline≡HEAD ∧ …」判据改述；`atlas_workflow.py | 2851` 行数锚走 `sync_artifacts.py`）、`docs/design/structure-ring.md:61`（四前置叙述）、`docs/map/adapters.md:55`（前置④「产品侧工作树干净」）、`docs/guide/quick-start.md:103`（「手填领取表」指引改为「核对预填、补证据格」）
- [x] **决议记录**：`research/decisions/2027-01-01-plan-writeback-precheck.md`（B2 门类，已落并随 RFC 同步至 r6）
- **测试设计范围**（Red First；每钉四段变异证明后铸 M 号，从 M471 起）：
  - A：改写 `test_plan_with_requirement_writes_items_and_matrix:1869-1882` 的预期（领取表 N 行 + `领取条目数：N`、矩阵 N 行 `UNRESOLVED`、`coverage_matrix_findings` 恰一条汇总）；新增：重跑幂等且 `test_plan_requirement_root_skeleton_idempotent:2702-2712` 的人工行保留；文件含 `CLAIM_NONE_MARKER` 时重跑整文件逐字节不变且恰一条计数行（A-1，split 与非 split 各一）；`requirement_item_ids` 缺省回退空骨架；`requirement_item_ids` 解析失败回退空骨架并 stderr WARN 点名落点（F9）；存量卡 meta 有 `split_entries` 而本轮无 `split.md` 时领取表不扩写，且 `split_entries == []` 的显式空拆分同样不扩写（A-3）；成员仓路径预填与根仓同形（A-2）；**孤儿**（落点 `tests/test_atlas_workflow.py`，既有 `--prune-orphans` 的 split 钉 RFC-20261221-02 作 Red First 驱动）：纯预填单卡可清；含 `CLAIM_NONE_MARKER` 行 / 表外人工文本 / 任一格非 `UNRESOLVED` / 删过机器行 / 落点 `items.md` 已变 ⇒ 保护。
  - B1：初始需求建稿含三行元数据与 delta 节「无」；HTML 注释逐条单行、位于 delta 节外、无被 `DELTA_HEADING_RE` / `DOMAIN_SUB_RE` / `_is_delta_table_row` 命中的行（B-3）；候选态 `requirement_change_package_findings` 零输出（F9）；**`--from-file` 稿自带 `**fact_snapshot**：` 或 `## 按域变更 delta` 节 ⇒ 键计 1、节恰一、草稿原样保留**（B 路 r2 F2）；模板稿置「已确认」后 `run_closeout_gate(dry_report=True)` 无两项拦截码，真实 finish 写回门以 `no_fact_delta` 推进状态行；在模板稿上填域后 `atlas workflow fact-snapshot` 块替换与首行「无」相容；`extra_fields` 同键覆盖缺省行且 `:6571-6586` 保持绿（F2）；需求变更 / 缺陷 / 跨仓子需求模板逐字不变；`_migrate_one_card` 与 solution 父落点产出含骨架。
  - B2 封口（含状态行推进在内的三处写路径）：构造快照行与域事实 sha 不符的已确认落点，`run_closeout_gate(dry_report=True)` 前后 `requirement.md`、`apply-attempts.jsonl`、快照文件逐字节不变、`git status --porcelain` 不变、索引无新增暂存（B-1、N-1）；随后真实门**无 `reused`** 且域事实文件实际被改写、状态行推进（N-1 的假 attempt 不残留）。
  - B2：已确认落点缺 delta 节 ⇒ plan rc 2、无卡生成、attempts 无新行、findings 透出；预检不拦 `already_closed` / `increments_pending` / `children_pending` 或 `status=error`；其他状态门独立判定；候选态与缺陷类型不触发预检；plan 全程持锁下预检不报锁冲突（B-2，`_lock_held` 透传）。
  - C1：夹具沿用 `test_finish_prechecks_change_merge_before_archive_and_verify_detects_archived:6289`（M449）——首轮实审集含确认稿、写回门 `delta_parse_failed` ⇒ finish 后卡仍在活跃区、`status` 保持 `in_progress`、`archive/` 下无目录；修好重跑 verify + finish 正常收口；`increments_pending` 等软 skip 不被预检拦成硬失败（C-1）；非末卡（`product_fact_writeback != "required"`）不跑预检。按 bugs.md ②在预检后、`archive_task` 前、归档后逐点注入中途失败，核对重跑幂等。
  - C2：归档 + `delivery.json.requirement == "blocked"` ⇒ verify 文案不再含「重跑 finish」、含 `atlas review --unit <ID> --staged --round <N+1>`；`review.json` 无 round 字段时文案不带具体轮次（C-3）；N 达 `ROUND_CAP` 时文案指升级通道（F10）；非 blocked 归档卡文案逐字不变；按文案对归档卡实跑 `atlas review --staged --round <N+1>` 派工并转换后，新报告 `required_files` 非空且覆盖 staged delta，finish 能取到新报告（C-2）。
  - D1：仅提交 `.atlas/spec/structure/` 后 `check_structure_freshness` PASS（现状 FAIL）；暂存新增源文件后摘要不等 ⇒ FAIL；存量无 `index_digest` 的 meta 走旧判据；**HEAD 未动、暂存面变化 ⇒ `--chain` 刷新 `index_digest`（早退不吞）**；纯暂存 + 零漂移 ⇒ `--chain` 自动推进、commit 不变、摘要不变、finish PASS；未合并索引 ⇒ 校验 FAIL 且不推进（N-2）；多树卡 root-only 推进后 finish PASS 往返（A 路 r3）；混装（`_support` 新、`scripts` 旧）下 `product_index_digest` 导入缺失 ⇒ 回退 commit 判据而非整门 FAIL（D-3）。
  - D2：`tests/test_refresh_facts.py` 暂存态零漂移 `--chain` 自动推进（`test_chain_advances_baseline_when_clean:503` 同夹具改造）；工作树分叉仍拒（`test_advance_skips_when_product_dirty:553` 预期核对）。
  - D3：既有钉改写 `tests/test_atlas_workflow.py:3893`（rc 1→2）与 `tests/test_guarded_continuation_p2.py:214-219`（cause 改 `structure_baseline_stale`）；新增 `attempts.jsonl` 记 `cause=structure_baseline_stale, charged=false`；半暂存仍 `freshness_fail` rc 1。
  - D4：成员仓 meta 有 `index_digest` 时锁含 `atlas_baseline_digest`；存量 meta 无摘要时不写该键；`:4701` 对「摘要变、commit 不变」能报且文案打印实际比较的键名；**反向两条**：旧锁（无摘要键）+ meta 无摘要 ⇒ 不报，新锁（有摘要键）+ meta 无摘要 ⇒ 不报（B 路 r2）；**回环**：写入含摘要键的锁后再跑 solution check，不因未知键 FAIL（B 路 r3）。
- **留出验证**：见 §4.5，按工作流、结构事实分别对照，不推断全族覆盖。
- [x] **版本装配**：installer golden 重录（`_support/`、`scripts/` 内容漂；在落刀提交的临时 worktree 里 `harness.py --record`，作第二批提交）；`test_install_selfcheck.py` 与空目录探针照跑。

## 4. 验证与测试结果

分支 `fix/issues-186-189` 原始基线 `4403de6c`，本地实现 `9008c531`、安装快照 `0b040e31`。发布时将核准的文件合并至最新主线，维护者追加授权推送、发版及关闭四案。仅提交本批行，不纳入并行巡检。步骤 3 涉及 `shared/gates.md`，维护者对方案及快照的核准不等于人工亲测，未代签合入审批。

| 入口或失败点 | 修复前 → 实施验证 | 不变项与边界 |
|---|---|---|
| 建稿、实际 plan、写回预演 | M474 缺域键；M475 已声明域而删节仍能建卡 → 模板有唯一的零域节，坏稿 rc 2、无新卡。M471 用真实快照漂移和写锁验证：域文件、确认稿、台账及 Git 状态不变，正式写回无假复用。 | 缺 `affected_domains` 的旧稿 WARN；有键但值空仍检查。全局声明缺全局变更表属于闭包错误；合法全局变更仍提示人工处理。非 Git 初始零域稿不暂存，明确提示人工收口。 |
| 末卡及归档复审 | M476 坏稿从 `completed` 变 `paused`，保留活跃目录。隔离项目不带 `--force`，两轮 `verify` 均在真实派工清单中包含确认稿，输入测试审查回执后最终 `closed/moved`。M477 实跑 blocked 卡指引的 `atlas review --unit U --staged --round 2` 并通过内容核对。 | 不移动历史归档目录。到轮次上限提示人工升级，不拼不可用的普通指令。 |
| 暂存、刷新、成员锁 | M478–M480：纯暂存可推进；仅提交账本不反复改写；单改源文件要重刷；新旧锁按摘要或提交号比较；摘要格式为 64 位小写十六进制。 | 半暂存仍失败。旧脚本缺摘要能力的混装探针：警告并回退旧判断；当前脚本遇坏摘要不放行。 |
| 单卡和成员卡 | M472、M473：空表变成领取引用和对应矩阵；新格 `UNRESOLVED` 只汇总一条提醒。重新规划保留零领取计数声明和已有覆盖证据。 | 纯预填孤儿按两表全文重建核对；表外备注或改过的证据受保护。 |

- macOS 全量命令 `ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q --tb=short`：3700 passed，10 skipped，14 subtests passed。首轮 7 个失败中的 3 个在 `4403de6c` 同样失败：跨年后重签固定时间早于首次签署，测试改为取初签后 1 秒，正式校验器不变。另 4 项分别修正旧退出码预期、纯实现跨平台样例、预填矩阵夹具及非 Git 全局写回分支。隔离副本按文件组复跑 627 + 327 项通过。
- `sync_artifacts.py --check` 无漂移；平台/地图/契约 44 项通过。`atlas_check.py --fast` OK；源包缺装配态校验器、报告、E2E 项目、适配器输出和版本戳的行均为 SKIP，不计通过。`test_install_selfcheck.py`、空目录安装通过，九个装配件与源码字节相等。八场景行为对账及重录后完整对账通过，四份快照只改九个载荷的双路径摘要和清单。`atlas_defer.py report` 到期 0、临期 0。
- 四段变异：`scripts/mutation_proof.py` 隔离副本 13/13，基线绿、注入断言失败、SHA 字节还原、复绿；M471 分拆快照重锚、状态、台账三处；M472–M477 分别撤领取、标记保护、默认节、建卡拦截、归档前拦截、受阻提示；M478 回注自引、M479 反转暂存与计费、M480 仅比提交号。独立复验见 A 路实现复验段；增量复验 347 + 12 项通过。

### 4.5 留出验证

触发 (a)/(b)：`bugs.md` 工作流段①②③ → 写回、归档、模板与领取；structure 段② → 刷新及新鲜度。使用真实 Git 额外对照，不以同夹具或仅文案差异宣称闭族。`4403de6c` 与本批相同输入：嵌套成员仓、实现与元数据一起入库，刷新后两版 PASS，提交后 FAIL → PASS；仅改模式仍 FAIL。双卡删节时首卡均可归档，末卡从 `1 completed active=False` 变 `1 paused active=True`。上述两项也在安装副本复现；未证明对整个历史子族的增量杀伤，三态按**未闭族**保守记录，结论限本批触发形态。

原始命令输出（仅本批 37 个实现文件的隔离工作树；快照独立提交）：

```text
$ git diff --name-only
.atlas/deferred.json
CHANGELOG.md
DESIGN.md
_support/fact_writeback.py
_support/solution.py
_support/solution_task.py
_support/workflow_causes.py
_support/workflow_finish.py
_support/workflow_plan.py
docs/design/structure-ring.md
docs/guide/quick-start.md
docs/map/adapters.md
docs/map/atlas-map.html
docs/map/cli.md
docs/map/gates.md
docs/map/index.md
duty-review/QUEUE.md
proposals/REVIEW-20270101-01-a-issues-186-189-writeback-prefill-and-baseline-anchor.md
proposals/REVIEW-20270101-01-b-issues-186-189-writeback-prefill-and-baseline-anchor.md
proposals/RFC-20270101-01-issues-186-189-writeback-prefill-and-baseline-anchor.md
research/decisions/2027-01-01-plan-writeback-precheck.md
scripts/atlas_workflow.py
scripts/refresh_structure.py
shared/gates.md
tests/fixtures/cross_platform_core/product/requirements/REQ-001/requirement.md
tests/fixtures/platform_collected/common.json
tests/platform_skips.json
tests/test_apply_record.py
tests/test_atlas_review.py
tests/test_atlas_solution.py
tests/test_atlas_workflow.py
tests/test_fact_writeback.py
tests/test_guarded_continuation_p2.py
tests/test_refresh_facts.py
tests/test_requirement_only_mode.py
tests/test_solution_task.py
tests/test_workflow_progress.py
$ python3 scripts/closeout_derive.py --diff-base 4403de6c
本清单不含语义触发行，正文自查
本轮改动 37 个文件（atlas 自有对账面 23 个；业务面 14 个，只计条数）
[自动] 步骤 1 —— 触发：任一工作单元收尾；改 `DESIGN.md` §12 决策（尤其含「被否：」的行）/ 撤回或收窄某项能力宣称；改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩；改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 1）
[自动] 步骤 2 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 2）
[人工] 步骤 3 —— 触发：改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 3）
[人工] 步骤 5 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 5）
[人工] 步骤 7 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 7）
[人工] 步骤 13 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 13）
```

## 5. 维护者拍板（2027-01-01）

会话指令原话：「$atlas-issue-fix https://github.com/sunwenzhe-git/atlas/issues 这几个bug修一下」。四问拍板（均选推荐项，原话已经 `atlas_ledger.py append` 记入 `duty-review/QUEUE.md` 已拍待落刀区）：

| # | 问题 | 拍板 |
|---|---|---|
| Q1 | #188 锚点方案 | **全量 D1–D4**（暂存树摘要锚 + 纯暂存不算脏 + 基线落后改 uncharged + 成员仓观测面，一次解 R3/R4/R7） |
| Q2 | #187 历史半收口卡 | **只修文案，恢复路径明确不做**（理由见 §2.C 范围声明） |
| Q3 | #186 plan 预检档位 | **硬拦 exit 2**；追加拍板「收窄触发条件（推荐）」：缺 `affected_domains` 的旧稿仍 WARN，键存在才预检。空值不是缺键。 |
| Q4 | 落刀与提交范围 | **分支 `fix/issues-186-189` + 本地提交，不推送** |

## 6. 评审记录

- **r6（2027-01-01）**：A 路 r3「修后通过」（两处口径 P1：D1 推进侧与校验侧摘要口径、孤儿骨架判据过宽），B 路 r3「通过」（5 条 P2）。全部修入：D1 两侧都 root-only（与脏面判据排除成员树根同口径，成员仓交 D4）、摘要为 `None` 不推进；孤儿判据改「整文件等于生成器输出才算骨架」（内存重生成逐字节比对）；D4 锁 schema 核实为 WARN（`:4848`）、补回环钉、文案打印键名；B1 键/节检测复用同一正则；解析失败回退打 WARN；盲区钉不可机器枚举、如实登记为纪律面。
- **r5**：A/B 两路 r2 增量复核均「修后通过」并留新残留，全部修入：A 路 **N-1（P0）**——`fact_writeback.py:2545-2560` 的 `_stage_with_retry` + `attempts_append` 是第二处 `dry_report` 守卫外的写盘点，dry 预演留假 attempt 致真实门复用跳写盘却推「已收口」，与 B-1 合并为「`dry_report` 封口」；B 路 F2 残留——B1 缺省行改为「body 与 `extra_fields` 均无该键 / 该节才追加」；B 路 F4 残留——D4 改双键；B 路 N1——孤儿扫描骨架判据同步。其余精确化：三级回退只认 `is None`、零领取出口三步、marker 守卫两分支共用、C1 嵌套在 `required` 分支内、B2 透传规则改「除两项拦截码外一律放行」、`product_index_digest` 带 stage 列且单独导入、成员仓承诺接线。处置表见两份 REVIEW 末节。
- **r4**：A/B 两路 r1（收窄版，各 ≤30 次工具调用）均「修后通过」。A 路 1 P0 + 7 P1 + 4 P2，B 路 4 P1 + 6 P2。主要改动：C1 由「抽函数」改为「直调 `run_closeout_gate(dry_report=True, _lock_held=True)` + 共用判定集常量」；补 B2 前置修补（`fact_writeback.py:2414`）；D 案新增 D4；既有钉改写集补 `:3893` 与 `test_guarded_continuation_p2.py:214-219`。
- **r3**：A 路 r1（首轮）被账号限额中断于收尾，中间发现 D1 早退条件已修入。
