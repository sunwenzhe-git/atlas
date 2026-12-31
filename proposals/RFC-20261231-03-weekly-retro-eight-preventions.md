# RFC-20261231-03 · 一周复盘：怎样少修第二遍（八项预防，r3）

- 状态：**已落本地 main 并推送（提交 `c504bcd1`，RFC-20261231-03）**；r3 独立评审 A、B 均通过，维护者已确认八项实施。维护者 @sunwenzhe，起草：会话助手。原话「8批都推，前提是你给个方案，并且已经过了评审」，双评后对八项实施回复「可以」。设计确认不代替人工亲测、载荷快照核准或公开写操作授权。
- 评审：同目录 `REVIEW-20261231-03-{a,b}-weekly-retro-eight-preventions.md`。准入记录：`research/decisions/2026-12-31-test-hygiene-lint-and-windows-changed-tests.md`（D/F，连同 G/H 的拒绝条件；其余为非门类）。
- 统计冻结 `3dc3a05c`；方案核对基线 `f7db5236`（仅多 beta.14 版本提交，不混入统计）。RFC-20261231-02 与 #182 已进入基线。涉及源仓维护、测试、CI、脚本与共享契约；整体按慢车道。

**结论**：最值得消掉的是同一修复的第二次发现成本。先在设计时列齐所有使用同一规则的入口，再用另一个入口验证修复；能靠机器判断的换行、选测、快照与声明问题交给工具。正常的评审、测试和快照更新不是返工。八项均为本案实施范围，按 §2 顺序验收，按依赖合批，不要求八次发布。

## 1. 证据与归因

### 1.1 七日范围和分类

北京时间 2026-12-25 00:00 至 12-31 16:06:34（含，最后一天为截点），按提交者时间、issue 创建时间。复算：

```bash
git log 3dc3a05c --since='2026-12-25 00:00:00 +0800' --format='%h %ci %s'
git log 3dc3a05c --since='2026-12-25 00:00:00 +0800' --no-merges --grep='^fix' --name-only --format='' -- scripts/ _support/
gh issue list --state all --limit 120 --search 'created:2026-12-24T16:00:00Z..2026-12-31T08:06:34Z' --json number,title,createdAt,body,comments
```

- 108 个提交：按标题前缀 fix 46、test 10、feat 5、docs 20、chore 22、其他 5。非合并 fix 中 `scripts/atlas_workflow.py` 19 次、`_support/workflow_finish.py` 15 次、`_support/workflow_plan.py` 14 次。热度只用于定位，不以文件重叠推断根因。
- 58 个 issue（#121–182 去掉 PR #130、147、148、149）。下表主归类覆盖全窗，每单只列一次；一单可能有多个症状，不等于 58 个独立缺陷。

|主要问题|编号|要保护的结果|
|---|---|---|
|需求语义、入口、拆卡与认领|121、122、150、151、154–156、158、167、175、176、181、182|确认内容与卡片一致，示例或引用不冒充实施承诺|
|审核及验收证据|123、124、126、127、129、131、137–140、165、166、170|同一候选、同一轮结果、同一范围，失败不能被旧成功替代|
|归属、回推和冲突|132、136、141、152、153、157、161–164、168、169、172、173、177、178|不同卡、需求和仓库不串账；分析和决策重放不漂移|
|写盘、归档和恢复|125、128、133–135、142、144、159、171、174、179、180|失败不记成功，重试不重复写，不夹带人工修改|
|环境、工具与投递|143、145、146、160|环境差异不改变判定，离线与公开投递可区分|

### 1.2 触发形态、修复差值与成本

1. **同一规则有多个消费者。** #165→#170：派工单 `_staged_candidates` 已扣除回推产物，`staged_candidate` 的候选摘要却仍受同一产物影响（`git show 92dc42f -- scripts/atlas_review.py` 对照 `abc1c53`）。#169→#178：只测本节点与加入无关节点结果不同。#171→#179：输出列明受控写入，并不等于封口与进度两边都认可它。修复应问：同一份输入换入口，哪些结果应该相同、哪些差异有意保留？不同目的的豁免不强并成一张名单。
2. **从自然语言反推责任。** #154→#158→#167→#181 的差值是不变措辞、参照、跨句、括号外否定。`f422d83`、`fe21df4`、`92dc42f`、`28b3efb0` 分别收窄误判。#181 的反例说明：给限制写上理由不等于用该例验证过。以声明给单卡提供确定路径，旧稿仍按 D247。
3. **写入顺序是另一类问题。** #125 暂存失败仍记合并、#134 部分成功后重做、#174 归档早于写回预检：验证要覆盖第 k 步失败再重跑。#171 验内容锚、#174 验失败恢复，分别对应 M447/M449，不能仅按相近时间算重复。#161/163、#162/164 是相似报告，不能推断为两次修复失败。撤回 r1 的「40% 重报率」；#157、167、170、177、178、179、181 是可逐单核验的续报样本，不外推为总体发生率。
4. **探测时点偏晚。** 下表 6/8 次发版准备在三环境全量中两条 Windows 均失败，POSIX 同跑成功；对应 push 成功。实际标签已包含修复。版本提交到修复间隔 16m49s–30m23s，不是用户受影响时长。`c3f2a99` 固定四个老节点没有覆盖 beta.11 的新节点。

|beta|版本提交 → 修复与标签|Tests dispatch run|差值|
|---|---|---|---|
|7|60d1bdf → 23406c3|52055043539|复制夹具固定字节|
|9|6dc327d → f0dd0e7|52211804812|保留编辑，比较时不绑定行尾|
|10|3d09636 → 95f7e1a|52663611737|报告写盘换行与内存摘要|
|11|8f86441 → d19e317|52718306261|原生路径和 POSIX 输出|
|12|421feba → 4fdf19f|52762503268|变量写报告与内存摘要|
|13|977541b → 5a5687b|52915600948|新测试直接用字符串及 bytes 字面量|

`gh run view 52915600948 --json jobs,headSha`（逐行代入 run），`git rev-list -1 v0.7.0-beta.13`（逐版代入）。beta.6、8 未见这一模式。静态探针只匹配变量会漏 .13，且把 `test_assembly_surface.py:95–96` 的 A/B 无行尾文本误报；只按内容匹配还误伤 `test_review_scope.py:116–127` 的索引哈希和 `test_workflow_progress.py:338–355` 的另一文件。限定 `new_record` 报告摘要后，只读原型在 .10/.12/.13 原提交各中一个，`3dc3a05c` 的 `tests/test_*.py` 零命中。不是正式测试或全部 Windows 问题的证明。

5. **登记与发现分开算。** 42 份有来源，33 份长文案 + 7 份短文案为用户触发，2 份自动，另 16 份无字段。40/42 仅表示已登记样本的来源，不能证明是谁发现、未报告多少或模型漏认率。30 条标题 strip 后恰为 `[Proposal]:`（#121、122、150、151、157–182），20 条带离线头、10 条没有。网页模板有同值，`send_github_issue` 当前却发 `[{kind}] {title}`；客户端及中间步骤未知，不能把模板当成已证实的根因。
6. **机械开销和真正返工分开。** `git log 3dc3a05c --since='2026-12-25 00:00:00 +0800' --no-merges --format='%h %s' -- 'proposals/RFC-20261103-04-installer-golden/*.json'`：16 个触及快照，12 个为独立重录或清偿（含 `test(installer-golden)`），其中 2 个明确补欠账 `1e3ad7c`、`5d5d412`。`5ec12c7`、`8ec13c9` 连改落位/推送叙述，`3aed912` 是另一项账本修复。`git show --numstat fe21df4` 的 3221 新增行含提案 1965、测试 775；不能全算实现。六批 1229-01 至 1231-02 的 REVIEW 总字节分别 191094、230077、222527、7165、8690、13238（按每批 `wc -c proposals/REVIEW-20261231-02-*.md` 同法核算），体量不是人时。复验复用报告，不扩审查路数。

## 2. 八项措施：改什么、反方与保持不变的边界

### 2.1 A / P1 把同类历史放到修复者能找到的位置

`duty-review/bugs.md` 末尾加 `## 工作流 / 审查 / 回推 / 写回`，段首三条 `- 同根归纳`：同一判据先比生产、摘要和消费；多步写入核失败与重试；从正文推断字段先区分声明与引用。`duty-review/README.md` §4 同步适用分节，保留 DR4 的路径与段级两种信号。分节供检索，不把三者算一个缺陷族。用 `scripts/atlas_ledger.py append --file duty-review/bugs.md --line ...` 单写者逐行追加；写前查重、核末段、遇中断只续缺行，出现并发插行停下核对。归纳不夹编号日期，同批更新 `tests/test_duty_bug_families.py::FROZEN_BASELINE` `{新段: (0, '', '案数不足')}` 与旧段数注释；实录留出时同通道追加无日期、状态、案号的 `- 留出验证：RFC-20261231-03 / REVIEW-20261231-03-a`。反方：只加文字不能证明使用过；所以和 C 一起用 #165/#170 做回放，不新增巡检权限。

路径提示的唯一载体为 `duty-review/README.md` §4 的归档段：`workflow_*`、`atlas_workflow`、`atlas_review`、`atlas_bug`、`bug_backflow`、`fact_writeback` 指向新段，`atlas_report` 指向自感知段；双命中两段都读。`tests/test_duty_bug_families.py` 的 injection 用例只核 README 中实际路径示例、段名与 `families.parse_sections` 返回的真实分节及归纳行，移走指针或改错目标须红，不造运行时路由器。DR4 判据仍在 README §2。

### 2.2 B / P7 让离线补传带上可分诊的标题

`.github/ISSUE_TEMPLATE/pipeline-proposal.md` 移除预填 title 键，只改善网页；源仓 `skills/atlas-issue-fix/SKILL.md` §1 指向现行投递和查重路径：授权后新报用 `atlas report`，已有离线记录用 `--sync-offline`，不能照搬离线文件做正文。`scripts/atlas_report.py` 在新报/离线保存/补传的公共标题校验处拒绝空白和仅前缀的输入，格式或元数据非法在取凭据前 exit 2；既有 CLI 离线提示复用，不引入网络兜底。`tests/test_atlas_report.py` 用假 sender 验实际标题、去离线头、已同步拒重投和零联网。反方：外部客户端不受控，故只对本工具及网页预填负责。

存量采用上面 30 条的编号白名单，先只读列出旧→新，合法元数据优先，否则按缺陷本体人工拟题；拒空、换行、业务信息，逐条人工核验。不新开或重投。**公开写须另获明确授权**，获准才重读当前标题与更新时间、变化即跳过，逐条写后回读，失败列出已改/未改；恢复也需授权且仅对未再次变更者。验收以 §1 原查询限定这些编号再做 `title.strip() == '[Proposal]:'`，不扫短标题，不越窗改老单。

### 2.3 C / P2 在修复前找齐同一规则的使用者

仓内 Skill §1 看前案、修复提交、上次理由和反例；关键字只是线索，不决定重复关闭。§2 在原 RFC 改动表列「入口/输入 → 应同或应异 → 处置/验证」，从报告里的抽象条件查写入者、读取者、独立计算者。新增名单须说明既有函数为何不能用；能共享就复用，不能共享就加同输入对照。§3 的最小改动只处理同一行为，并不授权跨范围重构。反方：全仓扫词成本高；从被改判据和调用链查起，未命中写检索范围，不要求无关入口改动。用 #165 的派工与摘要、#174 的预检与重跑做双样本，漏掉任一消费者即不达标。

### 2.4 D / P3 对报告测试做窄范围换行检查

复用 `tests/test_platform_skips.py::inspect_test_file_ast` 的树和报错通路，不二次扫全仓。只针对 `_support.bug_record.new_record` 第四参数或 `report_sha256=`（直接或模块导入，含显式别名）能静态定位到的 `sha256(...).hexdigest()`；摘要可经一次局部变量。识别 UTF-8 字符串字面量或一次赋值的常量，含 LF，写盘值与 `.encode()`、`.encode('utf-8')` 或 bytes 字面量相同，且同一直线代码块中唯一对应的 `write_text` 使用默认换行或 `None`。写与算摘要不限定相对次序，使用处必须引用有效定义。看第 4 位置或关键字 `newline`；显式 LF、空串、读盘字节、无 LF 不报。编码/换行未知、重赋值、分支、跨作用域、同内容多目标、`**kwargs`、动态拼接、跨 helper、流式哈希不推断；嵌套函数独立遍历去重，输出 `rel:行号` 和 `write_bytes` 或 `encoding='utf-8', newline='\n'` 配 `read_bytes()` 建议。不得改动上述三个合法反例。反方：同内容也可能不同文件；这是特定夹具写法约束，不判生产错误。任何真实误报先收窄规则，运行差异交 F，禁止逐文件豁免。

### 2.5 E / P6 在收口前验证变体，不再等人催

仅源仓重报修复或慢车道缺陷修复，在提交前的现有实现独立复核任务中指定 fresh-context 审查者只读复放原触发形态和一个不同入口/故障点，判据类附真实样本@commit 与应判不中的反例，记录输入、预期、实际、残留和差异解释。无既有复核时由非作者独立复核人执行相同检查，不增加常驻第三路，不另写 C 报告。单批复用原留痕，每个不同根因一行；同一处置的纯文案不触发。残留或无法验证都不算通过，修后只重验受影响项。`skills/atlas-issue-fix/SKILL.md` §2 和收口指针承载；`shared/closeout.md` 步骤 4 两档之后仅指向源仓补充检查，不改 A 档七条，不增加采纳仓义务。

本批残留在原案解决，不另建单。确需独立投递的新问题仍遵守授权和脱敏；`atlas_report.py` 增 `--trigger reverify` 与独立来源文案，`shared/global-rules.md` §15 区分触发来源与问题类别，用户明确要求仍记 user。旧离线正文、旧枚举与缺 trigger 均兼容。反方：多一个标签不能降低逃逸；以复验能否在收口前发现已知残留为验收，来源只作分布观察。

### 2.6 F / P4 推送时在 Windows 原生环境跑本次改动的测试

三环境都加跑会重复付费：六次失败两条 Windows 均红，故**只增加 windows-native**。在 `.github/workflows/tests.yml` native smoke 成功后，仅正常 main push / PR 执行，不触发定时、raw、手动派工和 full。保留 smoke 全部条目及 400 节点预算。新步只调 Python，不依赖 POSIX job 的变量或 bash。`.github/scripts/pytest_dispatch.py` 在 selected 增互斥的事件选集入口，使用环境中的 SHA 与事件名；不拼接 shell 或把文件名当 flags。push 用 before，PR 用 base.sha 与实际 checkout 的 merge-base；首推全零与不可达旧基点走 HEAD 下全部合格测试并明确告警；其它非法 SHA、Git 调用故障、无法收集均 exit 2，不吞错。

用 Git 参数数组和 `--name-only -z --diff-filter=ACMRT --find-renames`，只收当前树存在的 `tests/**/test_*.py` 普通非链接文件，改名取新名、删除不执行；路径穿越、非法目标和异常类型变化响亮失败。按 `_validate_test_target` 校验后直接传目标数组，不经字符串重拆。整文件已在 smoke 中可去重；只有个别用例在 smoke 的文件仍跑整文件。空集显式 summary、exit 0，非空一次执行并沿用 skip 审计、失败码，独立 `--out-dir` 保护 smoke 的 junit、marker、审计。输出基点、文件、实际节点、耗时；选测不伪造 full。400 是 smoke 限制，不是 selected 截断线；超预算如实记账，不把漏跑说成绿。

成本预估：`gh run list --event push --workflow tests.yml --branch main --limit 100 --json headSha,createdAt` 取截至 `5a5687b` 的连续 11 个 SHA，相邻两次比较，按 `3dc3a05c` 的 common 节点扣除 smoke 估计 10 个区间共 2175 节点、均值 217.5、峰值 627，非实际 runner 耗时。历史六个故障文件均在对应改动范围，beta.9 改动与版本同推，不能保证抢在发布闸前发现。仅改产品代码、共享测试工具、跨环境特有行为仍由原全量负责。

### 2.7 G / P8 自动检查与生成装配快照候选，主树不自动提交

保留 `DESIGN.md` D243 的发版闸、版本白名单和独立快照提交。`scripts/release.py` 的正式 `cmd_release`（含 `--auto`）在预制提交核查后、版本写入前，`cmd_publish_only` 在写镜像及 push 前，共用只读前置。`--check/--dry-run/status` 不录制、不写。固定干净提交 SHA，临时 detached worktree 内运行 `proposals/RFC-20261103-04-installer-golden/harness.py --record --golden-dir <隔离目录>`，用当前默认安装器及全八场景。复用 `compare_split` 分类并对完整结构做等式校验；runs、场景、安装器、目录/键集合、额外变化、混合差异或缺文件均不可自动接受，包括 guard-untracked 中未通过下述验真的摘要变化。原始退出码非零、候选缺失或清理失败均中止。不要把差异列表的截断预览当全量白名单。

**r3 先处理版本引起的假红，再启用发布前置。** 在 `f7db5236` 执行 `uv run --offline --no-project --python 3.12 --with pytest python3 proposals/RFC-20261103-04-installer-golden/harness.py --check`：3.56 秒，7/8，唯一差异为 `guard-untracked` 的 `runs[0].output` 第 7 行。隔离副本其余文件固定，仅用 `git show 3dc3a05c:package.json` 与 `git show f7db5236:package.json` 分别提供版本文件，得到 `df1199a0dee1c576`（8/8，3.38 秒）与 `7494a9ce606d40dd`（7/8，3.40 秒）。`scripts/pkg_digest.py` 将 package.json 计入源包摘要；3.9 的解释器错误不算行为失败，正式前置使用受支持的同一 Python 解释器，缺环境即报环境错误。

在 `harness.py::sc_guard_untracked` 的 `ctx.run` 之后、返回场景前，针对实际输出只接受恰好一行完整的「本副本（fixture-stamp）与当前源包（16 位小写十六进制）不一致——覆盖自负。」（含原缩进），先以 `scripts/pkg_digest.py::digest(ctx.pkg)` 独立复算，与捕获值逐字相等才把该值替为 `<SOURCE_DIGEST>`。缺行、重复、值不符、格式或上下文变化直接失败，`--record` 同样拒绝产出该场景；不改生产摘要、其他行、场景、退出码或其他哈希。已存 `guard-untracked.json` 只需在人工核准后把对应一处期望值迁到标记，不能对期望和实际同时做宽泛正则替换。`tests/test_installer_golden.py` 增正确/错值/重复/缺行/改文案/其他场景反例；M462 同组加摘验真分支必红。启用前必须用同一候选实现分别配两个版本文件复跑 8/8，再变异错误摘要、行为和载荷确认拒放行。涉及的载荷增量与这一行迁移分开给 diff，不能直接覆盖基线。

只有八场景与目标 SHA 的已跟踪快照完全相同才可继续；仅 tree.files 已有路径的内容哈希变化也停止，给可重跑的隔离录制与比对命令、基线 SHA 和路径；提供单独显式候选导出到全新空目录供人工确认，不写工作区。提交、推送仍按授权走原流程。`finally` 只清本次 worktree，拒强删他人改动；返回前复查 HEAD、索引和工作区，发现并发变化停下。反方：多跑一轮场景；先量基准耗时，发布前发现漏录，不靠 `test_installer_golden`（只测归一化）；不以重录数量下降为指标。

### 2.8 H / P5 用声明消除单卡歧义，不让旧稿少验

验收条件编号简称 AC。单卡可在确认稿的元数据区显式列出 `**认领 AC**：AC-AAA-001, AC-BBB-002`；明确仅引用的编号写 `**参照 AC**：AC-CCC-003`。**没有这两行的单卡保留当前启发式、stderr 与 JSON 行为**，不清空旧卡。`split.md` 仍用组标题和条目原文，单组也走 split；拆卡与新字段并用则在写卡前报冲突并给迁移指引，避免误以为全局声明已分配。`_mentioned_acs` 不改签名和旧路径。反方：单列认领就能做得更短，却无法区分刻意排除与无意漏填；只在主动声明时要求对账。

- 在 `_support/workflow_plan.py` 的字段读取层复用 `strip_fences` 和键定义，限定首个 H1 后、首个正文小节前连续元数据区；新键只从此区取，正文/围栏示例不能开模式或截断旧快照块。检查 `REQUIREMENT_FIELD_KEYS`、`_global_fact_snapshot_segment`、`strip_leading_requirement_header`、`--from-file` 与迁移对照，禁止从正文自动提升声明。已有字段解析不改，声明行不算正文提及。
- 任一新键激活显式模式，认领键必有，零认领写 `无`；参照键可省。用中英文逗号分隔、去首尾空白、保序去重。重键、空值、空项、`无` 混写、未知、非已知域级词形、集合相交、正文已知候选未被任一栏覆盖均 `PlanError`、exit 2，给行号和建议，写卡、改状态、prune 前失败；方案层 AC 沿用专属投影，不经此字段降级。对账取去首部/围栏后的正文已知域级编号，用既有边界匹配，不按肯定否定词筛选。`plan` 与 `run` 不读 stdin。
- 显式模式只把认领写入 `task.json.acs`；参照进入原 `skipped_acs` 结构 `{ac,line,snippet}`，指向声明行，stderr 中性提示，不新增卡字段。逐项核 `affected_domains` 显式优先/缺省反查、prd、coverage、派工与 finish；重跑若比现有同卡少任何已认领项，拒绝覆盖，保留原卡，提示核对并按既有变更流程处理。既有卡不自动迁移。同步 `rings/facts/reference.md:541`、`shared/single-source.md` 指针与 CLI 说明。

## 3. 改动面及验证成本

A–H 文件见各节，另含 `tests/test_duty_bug_families.py`、新 `tests/test_skill_atlas_issue_fix.py`、`tests/test_atlas_report.py`、`tests/test_platform_skips.py`、`tests/test_pytest_dispatch.py`、`tests/test_release_gate.py`、`tests/test_atlas_workflow.py`、`scripts/atlas_workflow.py`、`shared/gates.md`、`DESIGN.md`、`CHANGELOG.md`、`duty-review/QUEUE.md`。新增测试模块手工分区，`sync_artifacts.py` 对齐四轨差异/公共节点、baselines、门册数字和地图，不代替分区、变异登记与 golden。当前不改版本、全局 Skill 安装或其他仓库。

源仓 Skill 参照 `tests/test_skill_onegate.py`，每个行为点正断言 + 删句命中对应违规码 + 移位变异。按 `proposals/README.md` §2/2.1 跑自养宿主 `atlas eval host` Tier A，行为对照记 `research/` 评测记录；没有实测写未纳入，不以措辞证明收益。无 `validators/` 或 `_gate_preconditions` 新必填前置；H 须用上版真实无声明资产回放。A/B/C/E 复用既有登记和报告，不追加常驻审查轮次；G 记录八场景实耗。快照和状态回填以提交、实际 ref 和验证输出为据，不从计划推断已推送。

## 4. 验收和证伪（设计要求，不是执行结论）

下表为 `python3 -m pytest <目标> -q -k '<选择>'` 的拟增断言组。新增 M 号为预分配，实施前与门册重查；参数组不是测试节点计数。任一不符即证伪对应措施。每个负断言逐字节做基线绿 → 确认注入改变且预期断言红 → 原字节还原 → 清缓存复绿，登记实际输出。

|项|目标与选择|反事实与反例|
|---|---|---|
|A|`tests/test_duty_bug_families.py -k 'frozen or parses_every or injection'`|新段缺失、归纳前缀被删均须红，旧段结果不漂|
|B/C/E|`tests/test_skill_atlas_issue_fix.py -k contract`|逐项删/移补传、复验分诊、同义入口、原理由核实、残留反馈等关键句；另以 #165/#170 验是否发现遗漏|
|D M457–458|`tests/test_platform_skips.py -k 'crlf_hash or real_repo_platform'`|摘掉调用或字面量分支，历史三例至少一红；误配嵌套作用域、位置换行、显式 None、先算后写、别名独立验|
|F M459|`tests/test_pytest_dispatch.py -k changed_tests`|真实微型 Git 仓覆盖 A/M/R/D、空集、空格、坏基点、PR 与审计失败；摘掉选测调用或选集漏新文件应红。核实 workflow 接线与 Windows 实跑|
|B/E M460|`tests/test_atlas_report.py -k 'trigger or offline or title'`|错标 reverify、非法标题触网、补传漏标题或带头则红；旧离线及 user/auto 不变|
|G M461–462|`tests/test_release_gate.py -k golden`|真实候选差异分别注入哈希、输出、缺场景、并发漂移；去掉前置则假发布调用被触达而红；干净场景与预览反例，测试不联网不发布|
|H M463–465|`tests/test_atlas_workflow.py -k 'ac_claim or reference or split or declared_ac'`|旧稿与拆卡原断言不变；声明与词表相反时以声明为准；漏项、重复、冲突、跨组、覆盖缩水均不得写；摘校验则红|

批末按 `AGENTS.md` 跑 `sync_artifacts.py --check`、三件套、带 `ATLAS_TEST_ENV=macos` 的 3.12 全量、`atlas_check --fast`、装配自检、空目录探针和 `harness.py --check`。不可用的环境单列，不能推定 Windows 已绿。评估是否减少返工：`gh issue list --state all --limit 120 --json number,body,createdAt,comments` 以实际修复版本为界，逐单匹配「同一已承诺行为 + 修复版可复现」，记录前案/新案/版本/反例；同案重投不计。`gh run list --workflow tests.yml --event workflow_dispatch --limit 100` 逐个核实首轮失败 job。量少不算成功。

### 4.5 留出验证

(a) 复盘主链作为问题样本，不作留出；无证据将三条报告直接等同三次独立评审 finding。(b) 设计阶段 `git diff --name-only f7db5236` 输出空（新稿未跟踪）；`python3 scripts/closeout_derive.py --diff-base f7db5236` 在仅 r1 两件与 A 留痕时原文：

```text
本清单不含语义触发行，正文自查
本轮改动 3 个文件（atlas 自有对账面 0 个；业务面 3 个，只计条数）
[自动] 步骤 1 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 1）
[人工] 步骤 13 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 13）
```

本案按系统性触发处理，不拿空 diff 豁免。执行时按各批真实基线重贴两条输出，独立评审另跑。路径映射：工作流→`workflow_plan`/CLI/卡；安装与装配→release/harness；自感知→report；D/F 为源仓测试和 CI，非 E2E 业务用例。D/F/G/H 每项在编码前由独立复核人封存未参与设计的真实或构造输入及预期，分别观察报错集合、执行节点集、发布是否中止、卡片 AC 集；原探针和既有回归仅作阳性/反例。要求旧版断言失败、新版同输入通过、另有合法反例、既有钉绿但留出能杀的独立变异和结构不可达说明。缺任一不得判闭族；实测失败记未闭族；无可行独立集须评审确认并经账本追加观察行（owner、期限、升出室判据、车道），记单案修复和残余。未实施不预填三态。

## 5. 人工确认与撤销

本稿只请求对八项设计的确认，包含 A 账本协议、B 模板、D/F/G/H 准入记录 G3、E 来源契约、F Windows CI、G 正式发布前置、H 单卡可选声明。`shared/global-rules.md` §7 与 `shared/closeout.md` 步骤 3 的 CI/共享契约等人工路径须人工真实终端复核；高风险按两人或单人维护者加独立评审并确认可逆性。审批不是代签，不含改公开 issue、提交、推送或发版。授权与核销分开经 `atlas_ledger.py append` 记录。

可按子案撤接线，恢复前一规则及同步测试。G 无主树提交需回滚；H 若已有声明资产，先列出声明及现有卡 AC，对照旧解析器在副本生成的差集，人工确认等价后才能撤声明支持，不能直接回退造成重认领或少验；E 的旧离线补传保留已渲染来源。G 增补的 `proposals/RFC-20261103-04-installer-golden/{harness.py,guard-untracked.json}` 与 `tests/test_installer_golden.py` 纳入 §3、§5 人工确认；撤回时先移除发布前置，成对恢复归一化和期望行。对外操作独立确认并保留旧值。没有独立通过的子案不进实施。

r2 双评均通过（被审 RFC 摘要 `e64d744aa3d0a3f5ced84134baf5301640c3e2fa9b7bd0e9dc2b08349e34f18d`）。r3 差异：A 检索提示与 injection 测试、E 提交前复验约束归位；契约锚 `rg -n 'AC 认领按分句窗口' rings/facts/reference.md` 实测 541；G 补版本单变量实测及摘要验真前置。未改变八项范围。

## 6. 评审与处置

r1 原文摘要 `931e4f48dbe40af7339a3c7efe7b08ea0b580cd5395b58051dbc31bb4fd31521`。A 路首评见同号 REVIEW-a。以下只表示方案修订，不表示实现完成。

|A 路编号|处置|
|---|---|
|AC1 / AC2 / AC3|§2.6 改 native 单入口；§2.1 补冻结字典、追加协议；§2.7 用候选与真实前置替代自动提交|
|AM1 / AM2|§1.2、§2.2、§2.4 撤回模板归因与误报，按真实报告入口与三组历史回放|
|AM3 / AM4|§2.5 复用审查者与原留痕，不增第八条或用来源衡量效果|
|AM5 / AM6|§2.8 保留旧稿与拆卡；定义声明对账、解析范围、非交互及错误退出|
|AM7|§4 重写可复算断言、留出与触发，删除未经验证的结论|
|Am1 / Am2 / Am3|§1 统一七日时区、基线、来源、精确标题及成本计数；不再汇总不等价的名单|
|Am4 / Am5 / Am6|smoke 不变；D 报路径行号；H 明确参照与漏项，不靠提示词猜测|
|BC1 / BM8|§2.6 只加原生 Windows；真实 Git 夹具 + workflow 调用验证，不用分片假装省节点。F 十推均值 >400 即撤 F 新接线，其他项独立。|
|BC2|采纳不自动写 main。保留正式发布前的阻断而非仅提醒：`5d5d412` 证明部分漏录能跨过已有 pytest；只读诊断不能以重录吞差异。新接线在正常 `run_test_suite` 前，测试隔离临时仓和默认绑定 cwd，替换所有外部发布动作。|
|BC3 / BM7|§2.8 和 §4.5 保留原单卡与 split 用例；实跑单列耗时、评审轮次与结果。B 提的中转 bytes、属性值超出 D 的静态能力，只当 F 运行面样本；解包只作合法反例。|
|BM1 / BM2|A 的 README §4 列全分节含执行层回收；`workflow_*`、`atlas_workflow`、`atlas_review`、`atlas_bug`、`bug_backflow`、`fact_writeback` 对新段；上报工具 `atlas_report` 对自感知段，双命中读两段。`python3 -m pytest tests/test_duty_bug_families.py -k 'frozen or parses_every or injection' -q` 加路径样例与段落关联断言，不称机器自动注入。|
|BM3|B 以 §4 原入口为准，不改变凭据来源：没有证据证明缺凭据造成空标题，也不扩大读取权限。`95f7e1a` 原错 `BugRecordError: report.sha256 与 work/变更请求.md 当前内容不一致`。|
|BM4 / BM5|E 限提交前，独立只读，附真实样本@commit 和应判不中反例，修后重跑，原有报告逐轮追加且不覆盖。保留 reverify 区分流程要求和自发发现，否则 auto 持续被高估；不增加自感知触发类别。|
|BM6|M457 复用现场活测试，不另加整仓扫描；D 接收者不限变量，遮蔽别名、动态 `**kwargs` 不静态定罪。|
|Bm1–3|更新基线与范围，改装配载荷批才核重录；按编号窗口核题，有合法 kind 则用 `[{kind}] {title}`，跳过标题与空行拟摘要，拒绝无可用本体的条目。|
|Bm4–6|E 不再新建第三份报告；旧词表仅用于未声明及拆卡路径，显式模式不用；见各项反方及原错。|
|Bm7–8|DESIGN 只在既有决策位行内补锚，不插八行；门册按 `test_gate_registry.py` 六格非空、无游离竖线，地图节号另核；A 写审查原则，不先称 H 已落。|

装配补充：账本、CI、测试、网页模板和源仓 release 流程为源仓维护；`skills/`、`atlas_report.py`、workflow 脚本、内核和契约按实际安装清单核对副本。A 的新增分节、冻结测试和协议 §7；E 的 `shared/closeout.md`、`shared/global-rules.md`；H 的 `rings/facts/reference.md`、`shared/single-source.md` 与覆盖保护均明确列在 §5 的设计确认范围；实施提交须附撤销步骤。

## 7. 实施与复核记录（2026-12-31，已落本地 main `c504bcd1`）

实际基线 `e454ab6a`，已包含 RFC-20261231-04 的脏树前置、跳过本地预检选项与原有 Windows 四分片。以隔离副本核对本批；不含并行 RFC-20261231-05 的业务代码、测试及其派生增量。测试、Skill 和门册已接线，CI 与共享契约的人工终端复核、载荷快照确认、提交仍不代签。`QUEUE.md` 无提交号不写已落核销行。

### 7.1 差异与验证

- A/C/E：开工与技能断言在旧文本上 3 红，补新分节及位置约束后通过。独立复放 #165/#170 的候选范围与 #174 的失败后重试，证据见 `research/2026-12-31-issue-fix-skill-eval.md`。不把文本在场等同模型执行。
- B/E：新报和补传都在取凭据前检查标题。仅前缀旧件需核实首行 title 再补传，保留原有多行标题往返；无 trigger 的旧件兼容，有非法来源返回 2。假 sender 验实际标题、正文和去头，未触碰线上 issue。M460 将复验错标为 user、新报或补传放开空前缀均使定向断言失败，逐字节恢复复绿。
- D：历史三版 `3d09636`、`421feba`、`977541b` 各命中一次，`95f7e1a`、`4fdf19f`、`5a5687b` 各零次，三个合法反例零误报。实际编号 M457 为历史形态，M458 复用真实仓扫描；去掉调用、跳过字面量、注入真实旧写法均红，恢复复绿。
- F：仅 native 的正常 push / PR 新增一步。push 基点缺失或非祖先保守全选 HEAD 跟踪测试，PR 用 merge-base；不含未跟踪文件。M459 摘执行调用、漏选新增文件均从 7 绿变 6 红再复绿。实际 Windows runner 未调度。
- G：M461 摘两个发布入口前置、M462 摘摘要验真均使对应断言变红，恢复复绿。macOS 隔离候选用 beta.13、beta.14 的 package.json 分别复跑八场景，均 8/8。对已有期望只迁移已审定的 guard-untracked 一行：`--check-behavior` 8/8，`--check-payload` 4/8（fresh、update、guard-dirty、guard-untracked 各有 18 个 tree.files 哈希变化）。四个场景的键集合、目录、运行输出和退出码未变；独立候选 `--check` 8/8。新增接线要求正式发布前先核准载荷增量，不能拿候选自对照替换人工判断。
- H：显式模式原断言 18 红；相关用例 108 绿。M463/464/465 摘掉显式分支、正文覆盖和重跑保护分别 1/2/1 红，字节还原复绿。真实 `plan → dispatch → finish` 采用测试审查回执：当 `AC-AAA-001` 认领、`AC-HOME-001` 参照，前者关联 red 阻止归档（exit 1），仅后者 red 可归档（exit 0）。本案按正文对账，H1 标题不作正文；完全去掉字段走旧判据，不能把显式模式保护外推到无声明模式。

### 7.1.1 载荷确认与最终对账

维护者明确确认「可以，更新呗，然后呢」。核准对象为本批 4 个场景、各 18 个 `tree.files` 指纹（载荷补丁 SHA-256 `088bd81ab001082a334af8749b3ca9fab6ae6ab06ebe5fc27d9ad9fdb69cb704`），不含额外并行改动。

- 独立基线：干净 `e454ab6a` 按顺序应用本批实现补丁和载荷补丁，8 份快照与候选逐字节相同，Python 3.12 `harness.py --check` 实测 8/8。
- 共享工作树：确认时 4 份正式快照已更新，旧补丁检查无法直接应用。逐键三方核对，每份 13 项与获批值相同，另 5 项为并行改动叠加后的 workflow_plan、atlas_workflow 两处源文件及对应安装副本、MANIFEST；另外 6 项为并行批次的 dispatch、progress、verify 及安装副本。获批 18 项均未保留旧值。未用历史哈希回写或覆盖并行修改。实际 `harness.py --check` 8/8，安装和发版回归 54 通过、1 条非标签环境跳过，派生件 3687 节点对齐。此结果不是对并行批次的代签，也不表示已提交或已发布。

### 7.2 留出与反例（§4.5 实施记录）

独立输入清单 SHA256 `76a693d3d412267a1f7fcf1ed4757168d772225f9af137fc678cea46cd3b28f2`。旧版来自 `git archive e454ab6a`。三轮设计审查，实施另作独立复验；隔离全量运行耗时见下，不把多任务重叠时间求和。

|面|旧版 → 实施版与独立杀伤|本次判定|
|---|---|---|
|D|原封存跨作用域常量和未显式编码不在可推断集合，另有一条误把局部一次赋值判为重赋值；不能靠修正期望制造翻转。另跑合规诊断 6/6|单案修复（无合格留出集）；动态数据流不查|
|F|基线没有事件选测入口；原探针误把带 smoke-list 的选测步当成 smoke，本身不作红证。按真实入口回放 8/8；普通 diff 加入未跟踪文件后原 7 测全绿而独立用例红，恢复 8/8。不同于全选回退|本地事件选集闭合；不外推到真实 Windows 执行环境|
|G|旧版 2/5 → 新版 5/5；只忽略 runs.exit 时既有 20 测全绿而两个发布入口的独立断言红，恢复 5/5。与修改输出/载荷不同|八场景对账中退出码差异子族闭合；不等于已准发|
|H|旧版 2/13 → 新版 13/13；合法旧稿和围栏均兼容。封存样本与正式新增断言重合，无法证明独立增量|单案修复（无独立增量留出集），不称全族关闭|

D/H 观察见 `duty-review/QUEUE.md` 同号观察行（补验期限 2027-01-14）。F/G 增量差异已纳入常规测试，独立性判定按纳入前的实测。隔离 `ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q --tb=short`：3675 passed、10 skipped、14 subtests passed（1280.14s）。全量启动后增补上述两条反例、不改节点数，最终隔离十组复跑 188 passed、1 skipped（非发布标签）。共享树首次全量 7 failed、3667 passed、10 skipped，失败为 5 条 plan 及 2 条 progress 的运行中断言差异；当前同七节点定向重跑 7 passed，不当作共享树全量绿。源仓快检 OK，安装自检、空目录装配、宿主 strict 4/4 通过，派生件检查无漂移。

### 7.3 本批路径交叉核验（隔离工作树原始输出）

`git diff` 不列未跟踪的 6 件，派生器另计 RFC、两份 REVIEW、准入与 Skill 评测记录和新 Skill 测试。路径映射按 §4.5；无产品项目工作流改动混入。

```text
$ git diff --name-only e454ab6a
.github/ISSUE_TEMPLATE/pipeline-proposal.md
.github/scripts/pytest_dispatch.py
.github/workflows/tests.yml
CHANGELOG.md
DESIGN.md
_support/workflow_plan.py
docs/map/atlas-map.html
docs/map/cli.md
docs/map/gates.md
docs/map/index.md
duty-review/QUEUE.md
duty-review/README.md
duty-review/bugs.md
proposals/RFC-20261103-04-installer-golden/guard-untracked.json
proposals/RFC-20261103-04-installer-golden/harness.py
rings/facts/reference.md
scripts/atlas_report.py
scripts/atlas_workflow.py
scripts/release.py
shared/closeout.md
shared/gates.md
shared/global-rules.md
shared/single-source.md
skills/atlas-issue-fix/SKILL.md
tests/fixtures/platform_collected/common.json
tests/platform_skips.json
tests/test_atlas_report.py
tests/test_atlas_workflow.py
tests/test_duty_bug_families.py
tests/test_installer_golden.py
tests/test_platform_skips.py
tests/test_pytest_dispatch.py
tests/test_release_gate.py
$ python3 scripts/closeout_derive.py --diff-base e454ab6a
本清单不含语义触发行，正文自查
本轮改动 39 个文件（atlas 自有对账面 24 个；业务面 15 个，只计条数）
[自动] 步骤 1 —— 触发：任一工作单元收尾；改动触及核心业务链路 / 权限 / CI / 依赖 / 契约；改 `DESIGN.md` §12 决策（尤其含「被否：」的行）/ 撤回或收窄某项能力宣称；改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 1）
[自动] 步骤 2 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 2）
[人工] 步骤 3 —— 触发：改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 3）
[人工] 步骤 5 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 5）
[人工] 步骤 7 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 7）
[人工] 步骤 13 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 13）
```
