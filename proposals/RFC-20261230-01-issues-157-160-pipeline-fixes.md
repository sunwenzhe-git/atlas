# RFC-20261230-01 · 自感知上报四案：多卡实审集口径 / AC 参照认领 / 归档提醒与合并快检基线归因 / 上报离线投递契约（#157–#160，r3）

> 提案编号：`RFC-20261230-01`
> 提案作者：@sunwenzhe（起草：agent）
> 关联状态：**已拍板方向 · r1 双评均「修后通过」→ r2 复评 A 路「通过」（0 Major / 1 Minor A2-m1）、B 路「修后通过」（0 Critical / 2 Major / 3 Minor）→ r3 全量处置完成、待两路 r3 增量确认**（维护者 2026-12-30 先授权「4个问题修一下」，后看过四案取证与选项说明，对四案方向逐一拍板选定推荐项；原话见下）
> 关联 issue：`sunwenzhe-git/atlas#157`（design-conflict）、`#158`（bug）、`#159`（design-conflict）、`#160`（tool-semantic），均 §15 类别 4（用户显式要求上报）
> 维护者授权原话（2026-12-30 会话）：「https://github.com/sunwenzhe-git/atlas/issues Use Skill: atlas-issue-fix 4个问题修一下」
> 维护者拍板原话（2026-12-30 会话，四问选项作答，逐字）：#157「修派工单+指针，不动门（推荐）」；#158「补参照短语与否定正则（推荐）」；#159「提示 git add + 基线差集（推荐）」；#160「加 --offline 与三态出口（推荐）」。工单已写入 `duty-review/QUEUE.md` 已拍待落刀区（`RFC-20261230-01`）
> 分诊：路径=慢车道方案｜改动面=慢车道（`_support/workflow_plan.py`、`_support/workflow_finish.py`、`_support/post_merge_check.py`、`scripts/atlas_review.py`、`scripts/atlas_workflow.py`、`scripts/atlas_report.py`、`shared/global-rules.md`、`shared/independent-review.md`、`shared/gates.md`、`shared/single-source.md`、`rings/facts/reference.md`、`patches/project-wiring/agent-pointer.md` 等）｜依据=下 §1 各子案实跑输出与 file:line
> 演进车道：**慢车道**（四子案均触 `_support/` 或 `scripts/` 或 `shared/` 或装配指针段）
> 决议记录：不适用（非门类：无新增门、无 WARN→FAIL 升格、不引入 `0/1/2` 之外的退出码数字（不采 issue #160 的 `10`）；其中 `atlas report` 为独立 CLI（不受 `_support/workflow_causes.py` cause 表约束），其默认降级路径首次使用退出码 `1`（原仅用 `0`/`2`），`worktree merge` 仍只用 `0`/`1`。子案 A 只改派工提示与候选口径，不改任何门判据；子案 B 改 `plan` 认领启发式词表/正则，非门判据；子案 C ① 只在归档收口加未暂存提醒（不自动 `git add`），② 收窄合并后快检判 `status="FAIL"` / 退出 1 / 给 `revert_hint` 的触发面为「本次合并新引入或加重」的失败——循 `RFC-20261229-01` 子案 A「收窄既有 FAIL 触发面 = 非门类」先例，按 `shared/global-rules.md` §6 做四段变异 + M 钉登记；子案 D 改 `atlas_report.py` 工具 CLI 参数/退出码/离线文件头）
> 评审留痕：`proposals/REVIEW-20261230-01-a-issues-157-160-pipeline-fixes.md` / `proposals/REVIEW-20261230-01-b-issues-157-160-pipeline-fixes.md`（r1 记录在前，r2 复评在同一对文件文末追加小节，原 r1 记录保留；r3 增量确认随后追加——比照 `RFC-20261229-02` 留痕惯例）
> 基线：代码基线 `95f7e1a`（`v0.7.0-beta.10`，r1 评审时 HEAD）；r2 阶段 HEAD 为 `5d5d412`——主会话核实基线 golden 欠账后按 `RFC-20261229-02` `1e3ad7c` 先例，在 `95f7e1a` 干净临时 worktree 用**正式口径（默认 `bash install.sh`，裸 `harness.py --record`）** 独立落的一笔 `chore(installer)` 基线清偿提交（仅 `guard-untracked.json` 一行包摘要戳 `330cf38ee7258668`→`2f872bf8bb8bb865` 变化，默认口径 `--check` 已 8/8 PASS，零实现/契约改动）。工作树预存 `M .gitignore`（`.trae/mcp.json` 无关本地改动，本批不碰不 add）与 `M duty-review/QUEUE.md`（本批已拍待落刀工单行，属本批，随本批入库）

---

## 0. 一句话

四个 issue 都是真摩擦，但 issue 原文的解法各有「会撞既有裁决或误伤上游目标」的部分；按维护者拍板的四条方向做根因对齐：

- **子案 A（#157）**：不改新鲜度门与封口门判据（守 D240/D214）。真实断点是 `--staged` 审查派工单把其它卡暂存文件标成「疑似超出任务卡 `paths`」且从不定义 `selected[]` 该含什么，导致子代理只选本卡 `paths` 后 `review.json` 判 **PASS**，`verify` 和 `finish` 却双双判 `scope_stale`。修法 = 派工单/背景与契约单源明确「`--staged` 应审范围覆盖全部暂存非豁免候选（剔除审查产物与 `.atlas/tasks/` 卡面）：round 1 全部列入 `selected[]`/`completed[]`，round ≥ 2 未继承的「本轮必审」列入 `selected[]`/`completed[]`、继承条目不重复进 `selected[]`」，候选口径同步剔除 `.atlas/tasks/`，并把 `agent-pointer.md:19-21` 的前提与默认推荐写准确。
- **子案 B（#158）**：在 D-2 既有「窗口命中否定短语 ∧ 剥离后无肯定动词 ⇒ 不认领 + WARN/`skipped_acs`」框架内，补参照/基准短语（`回归基准` 等）与有界否定正则（`不受…影响`、`不做(任何)修改` 等），消除「不受本次**修改**影响」里「修改」被当成正向动词与精确词表跨不过修饰语的盲区。`affected_domains` 短 slug 在 beta.10 D-1 已修，不重复改、不让 `primary_domain` 越权。
- **子案 C（#159）**：① 守住 D241「不自动 `git add` 卡面」与 D228/D241 的 `card_untracked`、Confirmed 证据门，在 `finish` / `archive` 明确提醒未暂存/未跟踪账本文件并给出可粘贴的 `git add -- "<归档目录>"` 命令；② `worktree merge` 在合并前先记一次 `atlas_check --fast --json` 基线，只对**本次合并新引入或加重**的失败判 `status="FAIL"`（退出 1 + 给 `revert_hint`）；合并前已存在且签名完全未变的存量失败单列展示、退出 0、不给撤销合并建议（撤销合并本就不能消除它们）。
- **子案 D（#160）**：保留默认路径 `git credential fill` 探测（保 §15 无环境 token 自动上云，补 `GIT_TERMINAL_PROMPT=0` 防交互卡死），新增 `--offline`（绝不读凭据、绝不联网）、`--dry-run`、`--json`、`--sync-offline <file>`。退出码用既有 0/1/2：`0` = 调用意图达成（已上云，或显式 `--offline`/`--dry-run` 成功），`1` = 想上云但失败已仅落本地队列，`2` = 参数/配置错误；离线文案与机读字段明确「未上传云端」，离线文件头保存完整标题/kind/trigger/状态供补传。

四案互不依赖、同一批次落刀（共用 `agent-pointer.md` 与 `tests/test_atlas_workflow.py`，一次 golden 重录）。

---

## 1. 现象与取证 (The Problem & Evidence)

取证环境：源仓 `main` `95f7e1a`；另在 `/tmp` 用源包 `install.sh --target <目录> --force` 做了**真实装配**的采纳仓 `/tmp/atlas-repro-157-160` 与 `/tmp/atlas-clean-159` 做端到端实跑（未改仓内任何实现文件；仓内 git 全程干净）。

### 1.1 子案 A（#157）· `verify` 派工口径与全暂存区封口不自洽（不动门即可闭环）

**issue 主张与实测复核**：
- #157 实测的两半现象均属实：① `check_structure_freshness` 对非豁免目录未暂存文件判 FAIL（本批实测 `check_structure_freshness` 在仅暂存 `server/a.py`、`server/b.py` 未暂存时返回 `status="FAIL"`，reason「产品侧存在未申报的未暂存/未跟踪改动（server/b.py）：先暂存并入审查…」）；② 暂存面含另一卡 `server/b.py` 而 `review_scope.files` 只含 `server/a.py` 时 `_scope_matches` 判 `False`（`extra_other`）。
- **关键新证据（超出 #152 / `RFC-20261229-01` 之处）**：`RFC-20261229-01` §1.1 判「指针段推荐路径走得通」的前提是「**审查覆盖 A+B**」，并假定 `agent-pointer.md:20` 写的「`review_scope.files` 含其他卡的改动，门不拦」会自动成立。本批在真装配仓走**官方真实命令链**（`requirement` → `plan --paths server/a.py`（卡 TA）与 `plan --paths server/b.py`（卡 TB）→ 两文件改动均 `git add` → `atlas workflow verify --unit TA`）实测：
  1. `verify TA` 首次派工生成 `product/reviews/2026-12-30-impl-review-TA/review-request.md`（session 执行器 PENDING），原文节选：
     ```text
     ## 范围边界（机器核对）
     - **疑似超出任务卡 `paths`（`server/a.py`）的文件共 1 个**（多卡统一暂存时可能含其他在途卡改动，请逐一核实归属与是否需求外变更）：
       - `server/b.py`
     ...
     ## 审查范围
     - 应审文件：在产物 `manifest.coverage.selected[]` 中逐项列出本次实审范围（缺该项 ⇒ 应审 N 不可得，转换器拒绝产出）
     ```
     派工单**从未说 `selected[]` 应含全部暂存文件**，反而把 `server/b.py` 标成「疑似超出任务卡 `paths`」。且探索预算行写「实审集（你产物 `manifest.coverage.selected[]` 的 N 个文件）」——`selected` 由子代理自填定义、循环自指。
  2. 审查者按派工单字面只审本卡 `paths`（写 `cli.json`：`selected=["server/a.py"]`、`completed=["server/a.py"]`、`focus_questions` 三键 `none`）→ `atlas review` 返回 `ok`、落盘 `review.json` **`status: PASS`**（N=M=1，内容封口通过），**但紧接着 `verify TA` 自身报**：
     ```text
     "status": "paused", "paused_reason": "scope_stale"
     ERROR: 暂存面多出实审集之外的非审查产物路径：server/b.py（纳入实审需重新审查）
     ```
     `finish TA` 同样 rc=1 报同一 `scope_stale`。也就是说：按现行 `agent-pointer.md:19`「统一暂存 → 逐卡交错 `verify A → finish A`」，**连 `verify A` 本身都过不去**（`verify` 内部在 `atlas review` ok 后还有一道 `_scope_matches` 封口核对），而 `:20` 声称的「`review_scope.files` 含其他卡的改动，门不拦」在子代理按 `paths` 收敛时不成立。
  3. **正面对照**：把同一 `cli.json` 的 `selected`/`completed` 改为两暂存文件 `["server/a.py", "server/b.py"]` 后，重跑 `verify --unit TA --round 2` → **rc=0（`status: ok`）**，`finish --unit TA` → **rc=0（`status: completed`）**。证明在 D240「每次 verify 审整个暂存区」模型下链路本身完全走得通，卡点只在派工提示引导子代理漏选暂存文件。

**代码锚（源仓 `95f7e1a` 行号，已逐行实核）**：
- `scripts/atlas_review.py:414-433` `_scope_check_lines(candidates, task_paths)`：不区分 `--staged` 还是分支区间，对 `outside` 一律输出「疑似超出任务卡 `paths`…」；两个调用点 = `build_background` `:462`、`write_review_request` `:590`（二者都能拿到 `args.staged`）。
- `scripts/atlas_review.py:952-955` `_staged_candidates`：只剔 `review_artifact_prefixes`（`product/reviews/` 等），**不剔 `TASK_CARD_PREFIX`（`.atlas/tasks/`）**——于是已暂存的卡面文件也进 `scope_candidates` 和 round ≥ 2 `_incremental_breakdown` 的 `must_review`（`:1029`），与 `write_review_request:599`「禁入 … `.atlas/tasks/` 的历史轮产物」及 `_scope_matches` 对卡面的放行（`_support/workflow_finish.py:340` `extra_card`）口径打架。注意多树口径：`_scope_matches` 放行的是根相对 `.atlas/tasks/` 前缀，成员子树 `<member>/.atlas/tasks/` 不匹配根前缀仍算 `extra_other`；`_staged_candidates` 也用同一根相对 `startswith` 判定即与封口完全一致。
- `scripts/atlas_review.py:1486-1514`：`reviewed = receipt_paths("completed")`（子代理自报）→ `build_manifest(..., reviewed ∪ inherited)` → `cli_review_convert.py:311-314` `scope_paths` = `reviewed_files` → 写进 `review.json.review_scope.files`。`independent-review.md:214` 规定 `session` 的 N = 子代理自填 `selected[]` 去重数，所以子代理把 `selected` 和 `completed` 都写成自己 `paths` 内文件时 N=M、报告 PASS，没有任何机器环节把 `selected` 对齐到暂存候选全集。
- `scripts/atlas_review.py:566-582`：round ≥ 2 的 `incremental` 节已有「本轮必审…须全部列入 `coverage.selected[]`」的先例写法（`must` 来自 `_staged_candidates`）；本子案把同一明确性补到 round 1 的「审查范围」与全轮次的「范围边界」，不改 round ≥ 2 继承机制本身。
- `patches/project-wiring/agent-pointer.md:19-21`：`:19` 只提「一并暂存，留一半在工作树会被 finish 的新鲜度门拦」未提「实审集也须含一并暂存的文件」与「交错期再改已暂存文件会撞 `review_worktree_stale`」；`:21` 把 worktree 写成「需要真并行多张卡时」的可选支，未说明「各卡只想审本卡代码 / 一边写 B 一边收口 A」应选 worktree 或严格串行。

**为什么 issue 方案 a 与「逐卡 commit 再 finish」不能采（维持既有裁决，不翻 D240）**：
- 方案 a（新鲜度按本卡 `paths` 收窄）= `RFC-20261229-01` §2.1 A「明确不做」与 `DESIGN.md` **D240** ③ 已否的「按卡隔离门禁作用域」（旧行号：`DESIGN.md:708` ③ 与 `RFC-20261229-01:133`）；且 D214（`DESIGN.md:680` ②③）已定新鲜度「半暂存恒 FAIL / 未申报 FAIL / 整体不降 WARN」。#157 的新证据指向的是**派工提示断点**，不需要靠推翻 D240 解决（正面实跑已证明不动门能走通）。
- 「两卡都写完后逐卡 commit 再 finish」撞 `shared/independent-review.md:223` 硬口径：「收口前不提交实现：受审实现已提交 ⇒ `scope_stale`……支持的操作顺序 = `verify → finish → commit`」。只有**严格串行**（A 完整 `verify → finish` 并 commit 后，再开始写 B）才符合 `RFC-20261221-01` §2.1 与 `independent-review.md:223`。
- 另实测确认三道门合力的边界：审后若继续改动任一已暂存文件（哪怕属于 B 卡），`worktree_staleness`（`_support/change_set.py:276-309,334-375` 按**工作树内容**哈希 `staged ∪ task.paths`）与 `reviewed_worktree_edits`（`workflow_finish.py:509-545`）会让 A 的 finish 撞 `review_worktree_stale`——所以同树不 commit 交错的前提只能是「全部写完且交错期不再改动已暂存文件」，必须写进指针段。

### 1.2 子案 B（#158）· AC 认领闭集漏「参照基准」与带修饰语的否定句

**代码锚（源仓 `95f7e1a` 行号）**：
- `_support/workflow_plan.py:553-558` `AC_INVARIANT_PHRASES`：19 个字面短语，含 `不受影响`、`不影响`、`不改动`、`不做修改`、`不在范围` 等，**不含** `回归基准`、`保持现状`、`不重验` 等参照措辞。
- `:575-580` `_AC_INVARIANT_RE` 与 `_AC_CLAIM_VERB_RE`：前者由 `AC_INVARIANT_PHRASES` 加裸「不变」（限定后接结尾/右括号）拼成；后者 `修改` 只做了 `(?<![不做])修改` 负向后行，其余动词原样匹配（含 `变更` 与单字 `改`）。
- `:584-620` `_ac_claim_skips`：按 `_AC_CLAUSE_RE = [^。；;，,\n]+` 切句（`|` 不切）；窗口 = 含该 AC 分句 + 其后连续不含候选 AC token 的分句（`:606-608` 遇含候选 AC 分句即停）；仅当 `_AC_INVARIANT_RE.search(window)` 且剥离 `_AC_INVARIANT_RE` 后的剩余文本无 `_AC_CLAIM_VERB_RE` 命中时跳过（`:610-613`）；同一 AC 任一窗口认领即认领（`:600-616` 循环）。`_warn_skipped_acs`（`:623-638`）打 stderr `WARN（AC 认领）` 并给「若本卡确需认领，请把认领单独写一行」指引；plan JSON 带 `skipped_acs`（不写 `task.json`，见 D240 定案）。

**纯函数实测（`workflow_plan._ac_claim_skips(s, ["AC-ITEM-001"])`，本批逐句实跑）**：

| 探针句 | 现况返回 | 目标行为 |
|---|---|---|
| `无新增或修改产品事实层 Rule/AC；验收以 items.md R-01 与本稿 §三 为准，回归基准为既有 AC-ITEM-001（列表项既有行为均不受本次修改影响）。`（issue #158 原句） | `[]`（误认领） | SKIP |
| `回归基准为既有 AC-ITEM-001` / `以既有 AC-ITEM-001 为回归基准` | `[]` | SKIP |
| `AC-ITEM-001 行为保持现状（不重验）` / `AC-ITEM-001 行为保持现状` | `[]` | SKIP |
| `AC-ITEM-001 仅作对照，不承接本次验收` | `[]` | SKIP |
| `AC-ITEM-001 不在本次修改范围` | `[]` | SKIP |
| `AC-ITEM-001 不做任何修改` | `[]` | SKIP |
| `修改既有 AC-ITEM-001 的校验规则` | `[]` | CLAIM（守恒） |
| `以 AC-ITEM-001 为回归基准，同时修改 AC-ITEM-001 的超时上限` | `[]` | CLAIM（窗口 2 含 `修改` 动词） |
| `AC-ITEM-001 不受影响，但需同步更新其文案` | `[]` | CLAIM（剥离后剩 `更新` 动词） |
| `AC-ITEM-001 行为不变，仅调整超时上限` | `[]` | CLAIM（D-2 守恒） |
| `AC-ITEM-001 保持现状，新增一个可选字段` | `[]` | CLAIM（`新增` 动词未被剥离） |

**根因双层**：
1. 精确词表匹配不到中间插入修饰语的否定句：`不受本次修改影响` 不含子串 `不受影响`；`不在本次修改范围` 不含 `不在范围`；`不做任何修改` 不含 `不做修改`。
2. 未整体剥离的否定修饰语里的名词性「修改/变更」泄漏成正向动词：`不受本次修改影响` 若只剥掉 `回归基准`，剩余部分含 `本次修改`——`修` 前一字是 `次`，`(?<![不做])修改` 拦不住，单字 `改` 更会命中 `_AC_CLAIM_VERB_RE`。因此解法必须让正则**整段吞掉** `不受…影响` 这类否定结构（先剥后查动词），而不是只加 `回归基准` 一个词。

**域归属部分核实**：#158 证据 #4 自标为「历史同版前实例」；beta.10 已落 D-1（`_support/workflow_plan.py:668-706` `resolve_ac_domains` 按 `facts_dir` 直属 `<slug>-facts.md` 反查真实 slug，`:717-729` `_card_affected_domains` 机器行键在有值以机器行为准、键在值空 `[]`、键缺才反查建议值 + WARN）。issue 建议的「优先用 `primary_domain`」与 `rings/facts/reference.md:568`（`primary_domain`「只能由显式 `affected_domains` 推导」、只作导航）相抵触，不采。只要参照 AC 不再被误认领（`acs == []`）且机器行 `**affected_domains**：` 按零 delta 契约（`reference.md:576`）键在值空，`task.json.affected_domains` 即为 `[]`，短 slug 推断不再触发。

### 1.3 子案 C（#159）· 归档账本未暂存无提示 + 合并后快检把存量失败算到本次合并头上

**① 归档落盘与索引现状（代码锚）**：
- `_support/workflow_finish.py:1050-1157` `_archive_index_edits` docstring（`:1052`）明写「按已暂存对象迁移路径……**绝不扫入目录中新文件**」；`_reindex_archived_card`（`:1219-1236`）只跑 `git update-index` 迁移已在索引中的条目，失败写 `index_warning`。
- `plan` 的 `write_task_card` 只写文件不 `git add`；若卡面在 `finish` 前从未 `git add`（操作者只 `git add` 代码），归档后 `prd.md` 在索引里不存在 ⇒ 整目录 `??`。
- 即使卡面先前已被跟踪，本批在真装配仓走官方链路（`TA` `finish` rc=0 归档后）实测 `git status --short .atlas/tasks`：
  ```text
  D  .atlas/tasks/TA/task.json
  R  .atlas/tasks/TA/coverage-matrix.md -> .atlas/tasks/archive/2026-12/TA/coverage-matrix.md
  R  .atlas/tasks/TA/prd.md -> .atlas/tasks/archive/2026-12/TA/prd.md
  R  .atlas/tasks/TA/requirement-items.md -> .atlas/tasks/archive/2026-12/TA/requirement-items.md
  A  .atlas/tasks/archive/2026-12/TA/task.json
  ?? .atlas/tasks/archive/2026-12/TA/attempts.jsonl
  ?? .atlas/tasks/archive/2026-12/TA/delivery.json
  ?? .atlas/tasks/archive/2026-12/TA/impact-reconcile.skip.json
  ```
  `attempts.jsonl` / `impact-reconcile.skip.json` 在 verify/finish 中产生且未暂存、`delivery.json` 在 `scripts/atlas_workflow.py:1889` `record_delivery` 才写入（晚于 `finish_task:1614` 的 `_reindex_archived_card`），三者都留在归档目录未跟踪状态。
- `cmd_finish` 文本输出（`scripts/atlas_workflow.py:1917-1919`）只有一行 `归档：moved -> <path>`，**没有任何提示告知归档目录还有未暂存/未跟踪账本文件、需要 `git add`**；`cmd_archive`（`:2153-2165`）同样只列路径。`agent-pointer.md:24` 也只写「完成后任务移入 `.atlas/tasks/archive/<YYYY-MM>/`」。
- 未跟踪卡面场景实测（`/tmp` 临时 git 仓，仅落归档目录不 `git add`）：`validate_task_card.py` 退出 1，同时报 `card_untracked`（`prd.md` 未被 git 跟踪）、`card_none_fields_missing`（若 `none` 无三字段）与 `confirmed_evidence_missing`（`Confirmed` 状态为 `pending` 不在 `verified/assumed/unverified` 闭集内，`validators/validate_task_card.py:213-215`）。

**② 为什么 `card_untracked`、`none` 三字段、Confirmed `pending` 三道判据本身不动（守 D228/D241）**：
- `card_untracked` 立法本意是跨仓 C 批「CI 按锁 clone 后工作区无未跟踪文件，卡必须入 git 索引」（`proposals/RFC-20261111-03` `:1398`），并在昨日落刀的 D241（`RFC-20261229-02:145`）被明确确认「属既定设计，保留不改」；D241 还定了「不自动 `git add` 卡面」（`RFC-20261229-02:180` 指出自动 `git add` 正面撞 `_archive_index_edits` 纪律与暂存面纪律）。注意 `card_untracked` 只看 `git ls-files`（索引，`_tracked_files` `validate_task_card.py:45-55`），所以 `git add` 归档目录（无需 commit）即可消该码。
- `none` 三字段与 Confirmed 证据状态是 `RFC-20261111-03` / D228 的证据质量判据（`D241` ③ 与 `RFC-20261229-02:63` 明示有意不改）；且 `plan` 骨架默认产 `atlas-acceptance: none`（无三字段，`workflow_plan.py:735`）与 `pending` 行（`:757-759`）——pilot F4（`research/2026-12-24-parallel-worktree-pilot.md:28`）早已记录「finish 放行的卡合并后 `atlas_check --fast` 会红」这三类。
- **推论（重要）**：就算按 #159 原文采纳「`finish` 自动 `git add` 归档目录」，#159 自己证据 #3 里的 `confirmed_evidence_missing`（`pending`）与 pilot F4 的 `none` 三字段**照样让 `atlas_check --fast` 在合并后红**！因此只修归档暂存不能消掉「无关红 ⇒ 建议 revert」，**合并后快检的归因边界（②）才是防误回滚的治本处**。

**③ `post_merge_check` 现状与实跑复现（代码锚 + 实测）**：
- `scripts/atlas_workflow.py:2416-2442` `cmd_worktree` merge：`state = post_merge_check.pre_merge_state(root, branch)`（只记 git 三个 rev，不跑快检）；`_merged()` 里 `pmc = post_merge_check.run_check(root, HERE)`，`pmc["revert_hint"] = post_merge_check.revert_hint(root, state)` **无条件挂载（连 `status=="ok"` 时 JSON 里也挂非空可执行 revert 命令）**；末尾 `return EXIT_GATE_FAIL if pmc["status"] == "FAIL" else 0`。
- `_support/post_merge_check.py:87-116` `run_check`：跑 `<root>/.atlas/scripts/atlas_check.py --root <root> --fast --json`（或同目录回落），`status ∈ ok | FAIL | unavailable`（超时记 `FAIL` 且 `fails=[]`）；返回键目前为 `{status, fails, duration_ms, detail}`，没有标记 `rows[]` 是否成功解析。`render_text`（`:141-157`）在 `status=="FAIL"` 时无差别列出全部 `fails` 并输出 `撤销本次合并：<hint>`。
- `cmd_worktree`（`worktree` 子命令）外层持 `WriteLock`（`scripts/atlas_workflow.py:2645-2648`）；既有合并后快检已在同一位置调用 `run_check`，`RFC-20261227-01` r2 评审与 `RFC-20261229-02` 实测均确认 `atlas_check --fast` 不抢 `WriteLock`、不与写链互锁。`--dry-run` 在 `:2413-2415` 提前返回，不进 `pre_merge_state` 也不跑快检；`--no-check` 走 `skipped` 分支。
- **干净仓隔离实跑**（真 `install.sh` 装配 `/tmp/atlas-clean-159`，主干事先存在一张未跟踪归档卡 `OLD1/prd.md` 致 `card_untracked` FAIL；分支 `wt-side2` 只新增 `s2.txt` 与主干零重叠、真合并提交 `d72536f0`）：
  - 合并前 `atlas_check --fast` 的 `validate_task_card` FAIL detail 记为 `D`；
  - `worktree merge --name side2` 文本模式 rc=1，输出：`已合并 wt-side2` → `合并后快检：FAIL` → `FAIL validate_task_card …card_untracked…` → `撤销本次合并：git revert -m 1 d72536f0…`；
  - 原样执行该 `git revert -m 1 d72536f0…`（rc=0，合并提交被撤掉）后，`validate_task_card` FAIL detail **逐字节仍等于 `D`**！
- 另一实测（同一装配仓保留 `finish` 后的正常暂存状态跑 merge）：revert 提示打印的区间 `git revert` 因索引有未提交的暂存改动直接失败（git sequencer 要求索引干净），exit 128 `your local changes would be overwritten by revert`。

### 1.4 子案 D（#160）· `atlas report` 凭据探测、离线歧义与离线文件不自描述

**代码锚（源仓 `95f7e1a` 行号）**：
- `scripts/atlas_report.py:41-65` `get_token()`：先读 `ATLAS_REPORT_TOKEN`/`GITHUB_TOKEN`/`GH_TOKEN`，全空时执行 `subprocess.run(["git", "credential", "fill"], input=..., timeout=5)` **未传 `env`** ⇒ 未设 `GIT_TERMINAL_PROMPT=0`，在无缓存凭据且交互终端可用时 `git` 可能弹凭据询问直到 5s 超时；从 `password=` 取 `ghp_`/`gho_`/`github_pat_` 前缀。
- `:139-174` `main()`：参数 `--title`、`--conflict` 硬编码 `required=True`；`:156` 无条件 `token = get_token()`；`:158-162` 有 token 就 `send_github_issue` POST 到公开仓 `DEFAULT_REPO = "sunwenzhe-git/atlas"`（无确认、无 `--offline`/`--dry-run`）；`:166-174` 离线分支（含 POST 异常降级与无 token 两条路）写 `save_offline` 后打印 `📁 已自动沉淀至本地离线暂存队列: <path>` 与 `（配置 GITHUB_TOKEN 后重新运行即可自动推送）`，`return 0` ——与云端成功 `:162` 退出码完全相同，文案「已自动沉淀」未写「未上传云端」，且「重新运行即可自动推送」要求重传全部长文本参数、且会因 `:71` 重新生成当前时间戳与 `:105` 文件名后缀递增而产重复记录。
- `:100-115` `save_offline(root, title, body)`：只写 `body`（`format_markdown` 产物）——**正文里没有完整 `title`**（标题只被 `re.sub` 截 40 字符进文件名 `:103`）也没有 `kind` 之外的结构化原参数（`trigger` 只体现在文案里），文件内也没有可机判的 `delivery_status` 字段。已有单测 `tests/test_atlas_report.py:76` 断言 `save_offline` 写出文件 `== body` 原文。
- 调用入口：`bin/atlas.js:680-692` `case 'report'` 把 `args.slice(1)` 原样拼在 `--root <cwd>` 后传给脚本 ⇒ **不支持位置子命令 `atlas report sync`**（会报 `unrecognized arguments`）；但**所有 `--flag` 形式的参数零改动 `bin/atlas.js` 直接透传**。`bin/atlas.js:154-160` `exitWithResult` 原样以 Python 退出码 `process.exit(res.status)` 退出，不吞非零码、不额外打印崩溃栈。
- 仓内消费者盘点：全仓 grep `atlas report` / `atlas_report`，脚本调用方只有 `bin/atlas.js`；`extensions/pi.ts:1105,1211` 与 `patches/project-wiring/agent-pointer.md:27` 只是提示模型去运行命令的文字，**没有任何脚本按退出码 0 解析离线降级结果**。测试面只有 `tests/test_atlas_report.py`（4 条：`format_markdown` 2 条、`--help` 1 条、并发 `save_offline` 1 条，均不打真网）；`shared/gates.md:161` 登记其为弱判据（形态）并注明「`main()` 的网络与鉴权路径不查（不入网）」。消融语料 `tests/ablation_corpus/cases.json` 不含 `atlas report`。
- 文档与契约锚：`shared/global-rules.md:144-145` §15 写「自动调用 `atlas report` … 将结构化记录静默上报」「上报后向用户明确说明已沉淀现场」；`docs/innovations/self-reporting.md:74` 明写「凭据依次从 `ATLAS_REPORT_TOKEN` / `GITHUB_TOKEN` / `GH_TOKEN` / git credential 探测」（证明 `git credential` 是**文档化的既定凭据链**，支撑无环境 token 的采纳仓自动上云——#157–#160 这类上报本身正是靠它才能自动到达 GitHub 设计池）。`docs/.vitepress/dist/` 经 `git check-ignore` 核实为忽略构建产物，不手改。

---

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)

#### A · 派工口径对齐「`--staged` 实审整个暂存非豁免面」，门判据零改动（#157，维护者拍板「修派工单+指针，不动门（推荐）」）

1. **规则单源入契约 + 运行时抽取（循 `约定对照` 先例）**：
   - 在 `shared/independent-review.md` §10.1 的 `:203`（`增量复审覆盖` bullet）之后、`:204`（`约定对照` bullet）之前插入一条单行 bullet（B 路哨兵实测此位置及「约定对照」前后任意同级位置均不影响 `_load_convention_rules_text` 抽取 `1.`/`2.`；此处放最顺且远离两条子项之间）：

     `- **--staged 应审口径**（2026-12-30，issue #157）：`--staged` 审查的应审集 = 暂存面的全部候选文件（非豁免口径：剔除审查产物目录与 `.atlas/tasks/` 卡面，含其他卡 `paths` 内的暂存文件）：round 1 将候选全部列入 `manifest.coverage.selected[]` 与 `completed[]`；round ≥ 2 按派工「本轮必审」清单列入 `selected[]` 与 `completed[]`，自动继承条目交由审查编排并入封口、不重复写入本轮 `selected[]`/`completed[]`。任务卡 `paths` 外的暂存文件提示只用于审查焦点三问与 `checks[]` 核对归属/越界，不是免审清单；未纳入实审且未被封口豁免的暂存文件仍由 verify/finish 的 `scope_stale` fail-closed 兜底。派工单（session）按上述分轮口径给出候选/清单指引，自动背景（cli）附本口径原文并在「范围边界」节列出 `paths` 外暂存候选（CLI 实审面仍以其 `--staged` diff 全集为准）。`

     （落盘为正常 Markdown 行；该 bullet 正文以 `` `--staged` 审查的应审集 = 暂存面的全部候选文件 `` 开头，其中「全部候选文件」四字连续出现。）
   - `scripts/atlas_review.py` 新增 `_STAGED_SCOPE_RULE_FALLBACK`（值 = 上面 bullet 全角冒号 `：` 后的**正文句逐字**，注释注明与 §10.1 `--staged 应审口径` 正文同步）与 `_load_staged_scope_rule_text(root: Path) -> str`：
     - 候选路径顺序与 `_load_convention_rules_text` 完全相同：`root/.atlas/shared/independent-review.md`、`root/shared/independent-review.md`、`HERE.parent / "shared" / "independent-review.md"`。
     - 对每个存在的文件：`text = path.read_text(encoding="utf-8", errors="replace")`（OSError 跳过该路径）；先 `m = re.search(r"^###\s+10\.1\b.*$", text, re.MULTILINE)`（无则下一路径）；在 `text[m.end():]` 中找下一个 `re.search(r"^###\s+", text[m.end():], re.MULTILINE)` 得节切片 `seg = text[m.end() : m.end() + next_m.start()]`（无下一 `###` 则到文末）。
     - 在 `seg` 中 `re.search(r"^[ \t]*-[ \t]+\*\*--staged 应审口径\*\*[^\n]*$", seg, re.MULTILINE)`——**用 `[ \t]*` 不用 `\s*`**，杜绝跨空行吞换行（A-m2 坑）。命中后：
       `line = m2.group(0).strip()`
       `body_text = re.sub(r"^-\s+\*\*--staged 应审口径\*\*[^：\n]*：\s*", "", line, count=1).strip()`
       若 `body_text` 非空 ⇒ **返回 `body_text`（纯正文句，不含 `- ` 与 `- **--staged 应审口径**：` 标签前缀）**；为空则继续下一个候选路径。三路径都未得到非空正文 ⇒ 返回 `_STAGED_SCOPE_RULE_FALLBACK`。
   - `shared/single-source.md` §1 表在「独立审查的约定对照义务」行（`:32`）下**加一行**三列表格登记 `独立审查 --staged 应审口径` → `.atlas/shared/independent-review.md` §10.1（说明派工单/背景经 `atlas_review._load_staged_scope_rule_text` 运行时抽取，不另存第二份正文）。已实测无测试冻结 `single-source.md` 行数、地图无该行数锚。

2. **候选口径与封口豁免口径对齐（必要配套，不改门）**：
   - `scripts/atlas_review.py:45` `from _support.layout import ...` 加 `TASK_CARD_PREFIX`。
   - `_staged_candidates`（`:952-955`）改为同时剔除 `review_artifact_prefixes(root)` 与根相对 `TASK_CARD_PREFIX`（`.atlas/tasks/`），docstring 写明「暂存候选剔除审查产物与根相对 `.atlas/tasks/`（同 finish 封口门豁免前缀；多树成员子树 `<member>/.atlas/tasks/` 不命中根前缀，两侧同样保守保留）」。不剔则派工单「列候选全进 `selected`」会与同单「禁入 `.atlas/tasks/`」及封口放行打架、甚至诱发 `selected` 有卡面而 `completed` 无卡面的 `M<N` WARN。
   - 一致性核对（两路已独立核实）：`_staged_candidates` 与 `_scope_matches` 的 `staged` 同源（单树均 `git diff --cached --name-only --no-renames`，多树均 `change_set.staged_files(root, trees)`）且剔除同一根相对前缀 ⇒ 两侧逐字节一致；`_staged_candidates` 只供 `scope_candidates`（`:1360,1422`）、`_incremental_breakdown`（`:1029`）与 `_inherit_prior_scope`（`:983` 默认），**不进 `candidate_fingerprint`（`staged_candidate`）**，故派工绑定指纹口径不变且内部一致；`allowed_extra`（回推产物）仍在候选内属超集方向（封口只罚漏审 `extra` 不罚多审）。

3. **`_scope_check_lines` 区分 `--staged` 与分支模式，保住三个既有早退分支**：
   - 签名改为 `_scope_check_lines(candidates: list[str] | None, task_paths: list[str] | None, *, staged: bool = False) -> list[str]`；`build_background`（`:462`）与 `write_review_request`（`:590`）两处调用均传 `staged=bool(getattr(args, "staged", False))`。
   - **函数最前 `:418-425` 的 `not globs`（`未声明 paths`）、`unavailable`、`empty` 三个早退分支原样保留在最前**（`tests/test_atlas_review.py:928` 断言无 `paths` 时含 `` 未声明 `paths` ``，不得被 staged 分支截胡）。
   - 早退之后的正常分支：`staged=False` 逐字保持现文案；`staged=True` 时：
     - `outside` 非空：
       `- 本卡 paths（`…`）外的暂存候选文件共 {n} 个（多卡统一暂存时可能含其它在途卡改动，同属本次 --staged 实审范围）：` + `  - `<p>`` 逐条列 `outside` 文件 + `- 归属核对：上述 paths 外文件仍须按「审查范围」节口径纳入实审（round ≥ 2 见上文必审/继承划分）；paths 外提示仅用于审查焦点三问与 checks[] 核对本卡改动是否越界，不是免审清单。`
     - `outside` 为空：
       `- 待审 {k} 个暂存候选文件全部落在任务卡 paths（…）内（同属本次 --staged 实审范围）。`

4. **`write_review_request` 的 `## 审查范围`（round 1 与 round ≥ 2 分开，消除 `M != N` 风险与「下文」指反）**：
   - 位置保持在 `*incremental` 之后、`## 产物` 之前不变。基础两行**所有模式都保留不动**：
     `- 模式：{mode}` 与 `- 应审文件：在产物 `manifest.coverage.selected[]` 中逐项列出本次实审范围（缺该项 ⇒ 应审 N 不可得，转换器拒绝产出）`（保留原反引号格式逐字）。随后：
   - `args.staged` 为 True 时先追加一行 `f"- 应审口径：{rule}"`（`rule = _load_staged_scope_rule_text(root)`，纯正文无 `- ` 前缀，拼接后干净无叠字），再按 `round_no = int(getattr(args, "round", 1) or 1)` 分两支：
     - **round 1（`round_no < 2`）**：追加列表头
       `f"- 本次暂存候选文件（共 {len(scope_candidates)} 个，须全部同时列入 coverage.selected[] 与 coverage.completed[]）："`（当 `scope_candidates` 非 None 且非空）及逐条 `  - `<p>``（用 `for p in list(scope_candidates or []):` 生成列表行；`scope_candidates == []` 时写一行 `  - （本次暂存候选为空）`，`scope_candidates is None` 时列表头写 `- 本次暂存候选文件：候选不可得`）。
     - **round ≥ 2（`round_no >= 2`）**：**不在本节重列含继承条目的候选全集**，只追加一行：
       `- 本轮实审清单：以上文「增量复审覆盖」节的「本轮必审」清单为准，把其中每个文件同时列入 coverage.selected[] 与 coverage.completed[]；自动继承条目不要写入 selected[] 或 completed[]，由 atlas review 自动并入 scope-manifest 完成全暂存封口。`
       理由（A-M1 实证）：`expected = len(selected)`、`reviewed = len(completed)`，`count_floor` 判 `reviewed != expected` ⇒ `WARN` ⇒ `finish` 以 `review_not_passed` 阻断；round ≥ 2 正确形态是 `selected == completed == must_review`，继承由 `inherited` 并入 `scope_manifest`（`cli_review_convert.py:333-335` 只核对 `review_round == 本轮` 集合 == `completed`），既有 `incremental` 节（上文 `:566-582`）已列出精确 `must` 清单。
   - `args.staged` 为 False（`--from..--to` 区间审查）：不追加任何行，`## 审查范围` 保持原有两行逐字不变。
   - `build_background`：在 `lines` 构造里（`:461-465`）当 `getattr(args, "staged", False)` 为 True 时，紧跟 `*_scope_check_lines(scope_candidates, task_paths, staged=...)` 之后插入一行 `f"- 应审口径：{_load_staged_scope_rule_text(root)}"`（`cli` 执行器自动背景与 session 背景同函数受益；候选列表本身不额外重复列，契约 bullet 对 cli 背景的义务表述与 `_scope_check_lines` + 本行完全对应）。

5. **不加新审查门**：不把「`selected` ⊇ 候选」做成新机器 FAIL（守 D240 与 `independent-review.md:203` 既有分工）；少选仍由既有全暂存区封口 `scope_stale` fail-closed 兜底。

6. **指针段与指南同步（`agent-pointer.md` 原地改行，保持全文件 29 行不变）**：
   - `agent-pointer.md:19` 保留 `"逐卡交错"` 子串（守 `tests/test_project_wiring.py:60`）：「多卡共用同一工作区且不 commit 时，次序固定为**全部写完 → 统一暂存 → 逐卡交错 `verify A → finish A → verify B → finish B`**（别先全量 verify 再逐个 finish；变更/缺陷节点 verify/finish 会自动暂存产物）。前提三条：① 其它卡代码一并暂存，留在工作树未暂存会撞 `freshness_fail`；② 交错期间不再改动任何已暂存文件，否则撞 `review_worktree_stale` 或新鲜度门；③ 每次 `verify` 按派工单「审查范围」把暂存候选纳入实审，覆盖**整个暂存区**（不只审本卡 `paths`）。」
   - `agent-pointer.md:20` 原文不动（保留 `"整个暂存区"`，本批修复后该句成为真实行为）。
   - `agent-pointer.md:21`（原地改一行，保持 29 行，同步 C 的快检口径与 A 的 worktree 推荐及正确 `--name` 写法）：「各卡要**独立实审**或一边写 B 一边收口 A ⇒ 用 **一张卡一个 worktree** 或**严格串行**（A `verify → finish` 后把代码与归档账本一起 `git add` 提交，再开始写 B；不要在 `finish` 前先 commit 受审实现，会撞封口门 `scope_stale`）。worktree 用法：主树 `atlas workflow worktree init --name <name>`（建分支 `wt-<name>` + 拷 `.atlas` 装配件 + refresh baseline）；在新 worktree 内照常 `requirement → plan → dispatch → 实现+git add → verify → finish → git commit`；回主树 `atlas workflow worktree merge --name <name>`（自动并集 `requirements/_index.md`）；**合完自动快检**（`merge` 自带 `atlas_check --fast`：本次合并新引入或加重的失败 ⇒ 退出 1 并给撤销命令；合并前已存在且未变化的存量失败 ⇒ 列出但不退出 1、不给撤销命令；`--no-check` 可跳过）；`verify` 幂等（PASS 后复跑直接复用，显式 `--round` 才开新轮）。」
   - `agent-pointer.md:24` 收口行末尾补「若归档目录有未暂存/未跟踪账本文件，按 finish 提示执行 `git add -- "<归档目录>"` 随代码一并提交（否则 `card_untracked` 判红）」。
   - `agent-pointer.md:27` 见 D.5。
   - `docs/guide/quick-start.md:149` 原地改该行（不增删 `quick-start.md` 行数）：保留正确 `worktree init --name profile` / `worktree merge --name profile` 写法，同步写清同树三前提与 merge 快检按基线差集归因的新口径（且不出现 VETO 词 `红时当场出声并给出撤销提示` 或 `红 ⇒ 退出 1 并给撤销提示`）。

#### B · AC 认领闭集补参照短语与有界否定正则，域口径守 D-1 不动（#158，维护者拍板「补参照短语与否定正则（推荐）」）

1. **常量与正则（`_support/workflow_plan.py:553-576`）**：
   - `AC_INVARIANT_PHRASES` **保留既有 19 项原顺序不动**（`tests/test_atlas_workflow.py:1296-1300` 逐项断言 19 个旧短语在元组内），末尾追加 9 个字面短语（合计 28 项，与旧 19 项交集为空、无重复）：
     `"回归基准", "回归参照", "保持现状", "维持现状", "仅作对照", "仅作参照", "仅作参考", "不重验", "不承接"`。
   - 新增模块常量 `AC_INVARIANT_EXTRA_PATTERNS`（元组，代码唯一真相源，附中文注释说明有界性与用途；docstring 不以 M 号开头）：
     ```python
     AC_INVARIANT_EXTRA_PATTERNS = (
         r"不受[^。；;，,、\n]{0,8}?影响",            # 不受(本次修改/本卡改动…)影响——整段剥离，内部「修改/变更」不外泄为动词
         r"不[做作](?:任何)?(?:修改|改动|变更)",        # 不做修改 / 不做任何修改 / 不作改动 / 不作变更
         r"不在(?:本卡|本次|当前)?(?:修改|改动|变更)?范围",  # 不在(本次)(修改)范围
         r"非(?:本卡|本次|当前)?范围",                # 非(本次)范围
     )
     ```
     有界安全性（A 路实跑病理输入 0.01–0.62ms 验证）：`[^。；;，,、\n]{0,8}?` 排除全部切句符与 `window` 分句连接符 `，`（不可能跨分句吞动词）且上限 8 字（每起点 ≤8 步有界回溯，无 ReDoS）。
   - `_AC_INVARIANT_RE`（`:575-576`）改为 `[*AC_INVARIANT_EXTRA_PATTERNS, *sorted(AC_INVARIANT_PHRASES, key=len, reverse=True), r"不变(?=$|[)）\]】])"]` 按此序 `join` 编译——**扩展正则放最前**保证整段优先剥离；`_AC_CLAIM_VERB_RE` 与 `AC_CLAIM_VERBS` **一字不动**。

2. **提示与文档口径同步**：
   - `_ac_claim_skips` docstring 与 `_mentioned_acs` docstring 把规则描述更新为「不变 / 非范围 / 参照否定声明」窗口判定（公式与窗口边界不变）。
   - `_warn_skipped_acs`（`:635`）中段子串改为 **`被判为不变声明/参照声明，未计入本卡 acs`**（保留连续子串 `不变声明`、`未计入本卡 acs`、`WARN（AC 认领）` 前缀与「若本卡确需认领，请把认领单独写一行」指引——已核 `tests/test_atlas_workflow.py:1242` 正向断言 `"不变声明" in proc.stderr` 与 `:1405` 负向断言 `"不变声明" not in proc.stderr` 均保持绿；B 路沙箱实测改 `不变声明/参照声明` 后相关测试通过）。
   - `rings/facts/reference.md:541` **原地改该行（保持 `reference.md` 全文件 630 行不变）**，精确整段替换其中一处连续原文：
     - 旧串（`reference.md:541` 原文逐字）：
       `窗口命中精确不变短语 ∧ 剥离不变短语后不命中肯定认领动词 ⇒ **不认领**（两个闭集以 `_support/workflow_plan.py` 的 `AC_INVARIANT_PHRASES` / `AC_CLAIM_VERBS` 常量为唯一真相源，本表不抄词表；含动词的不变声明仍认领——宁多认不漏认`
       （实现替换前先断言 `text.count(旧串) == 1`；若 Markdown 反引号转义差异以 `Path.read_text` 实际子串核对后替换，严禁留「两常量」第二处括号。）
     - 新串：
       `窗口命中不变 / 非范围 / 参照否定词表或有界正则 ∧ 剥离命中段后不命中肯定认领动词 ⇒ **不认领**（词表、有界正则与动词表分别以 `_support/workflow_plan.py` 的 `AC_INVARIANT_PHRASES`、`AC_INVARIANT_EXTRA_PATTERNS`、`AC_CLAIM_VERBS` 三个代码常量为唯一真相源，本契约不抄词表；含肯定动词的不变/参照声明仍认领——宁多认不漏认`
     - 其余（窗口边界、`**残余如实**：未收进动词表的修改措辞…`、`skipped_acs` + WARN、不写 `task.json` 等）原样保留；本批不在该行另加第二处常量清单括号。

3. **`affected_domains` 与 `primary_domain` 零改动**：`_card_affected_domains` / `resolve_ac_domains` / `decompose_requirement` 域赋值不动（D-1 维持）。参照 AC 正确进 `skipped_acs` 后，`task["acs"]` 不再误含它，`prd.md` 的 `atlas-acceptance:` 与派生验收义务自然不含它；机器行 `**affected_domains**：` 键在值空时 `task["affected_domains"]` 为 `[]`（`_parse_domain_list("") == []`，A 路实测核实）。

#### C · 归档未暂存显式提醒（不自动 `git add`）+ 合并后快检按合并前基线归因（#159，维护者拍板「提示 git add + 基线差集（推荐）」）

**C-1 · `finish` / `archive` 账本暂存提醒（纯增量提示 + 唯一 JSON 键路径，不自动 `git add`、不改 `validate_task_card`）**

1. 在 `_support/workflow_finish.py`（`_reindex_archived_card` 之后）新增只读查询函数 `archive_index_reminder(root: Path, rel_path: str) -> dict | None`：
   - 入口归一：`rel_posix = str(rel_path).replace("\\", "/").strip()`；`if not rel_posix or not (root / ".git").exists(): return None`。
   - 两次只读子进程调用统一参数：`["git", "-c", "core.quotePath=false", ...]`，`cwd=str(root.resolve())`、`capture_output=True`、`timeout=15`：
     - `["git", "-c", "core.quotePath=false", "ls-files", "--others", "--exclude-standard", "-z", "--", rel_posix]`
     - `["git", "-c", "core.quotePath=false", "diff", "--no-ext-diff", "--name-only", "-z", "--", rel_posix]`（`--no-ext-diff` 防外部 diff 驱动在 `WriteLock` 内挂起；不带 `--exit-code`，故 `git diff` 有差异时 rc 仍为 0）
     - 外层包 `try ... except (OSError, subprocess.SubprocessError): return None`（`TimeoutExpired` 是 `SubprocessError` 子类、`FileNotFoundError` 是 `OSError` 子类，均覆盖）；任一 `returncode != 0` 也 `return None`（fail-soft 不影响已完成归档，绝不向 stdout 漏子进程输出）。
   - 两路 stdout 按 `b"\0"` 切分（`os.fsdecode` 或 `item.decode("utf-8", "surrogateescape")`），去空串、把 `` 换 `/` 后合并 `sorted(set(...))` 得 `files`；`files` 非空返回 `{"path": rel_posix, "files": files, "command": f'git add -- "{rel_posix}"'}`（**无冗余 `count` 键**，显示处用 `len(files)`）；为空返回 `None`。

2. `scripts/atlas_workflow.py` 接线（`archive_index_reminder` 加入 `:82-87` import）：
   - `cmd_finish`：在 `archive_dir = ...` 前预置 `archive_reminder = None`（仅局部变量，不进 `res` 顶层）；在 `if archive_dir:` 块内、`record_delivery` 的 `try/except` **之后**（与 `if archive_path.is_dir():` 同级，确保 `delivery.json` 已落盘且无论 `record_delivery` 成败都检查）执行：
     `archive_reminder = archive_index_reminder(root, str(archive_dir))`（**第二参传仓相对字符串 `archive_dir`**，不传绝对 `archive_path`）；
     非 None 时写 `res["archived"]["git_add_reminder"] = archive_reminder`（**唯一 JSON 键路径 = `archived.git_add_reminder`**；`--json` stdout 仍只有 `:1896` 的 `json.dumps(res)`）。
     输出通道：
     - 文本模式：在 `:1919` `归档：...` 行后加打 `  账本暂存提醒：归档目录含 {len(archive_reminder['files'])} 个未暂存/未跟踪文件，提交前请执行：{archive_reminder['command']}（随代码一并 git add 后再 commit；否则 validate_task_card 报 card_untracked）`。
     - `--json` 模式：只往 **stderr** 打 `WARN: 归档账本有未暂存/未跟踪文件，提交前请执行：{archive_reminder['command']}`。
   - `cmd_archive`（`:2153` `_reindex_archived_card(...)` 之后、`:2154` `if ...: moved.append` **之前**——注意原 `moved.append` 在 `:2155`、`:2154` 是 `if` 判断，为保证「归档成功且未暂存」都进 `moved` 或挂在归档项上：放在 `_reindex_archived_card` 之后直接写 `info["git_add_reminder"]`，只在 `:2154` 原条件满足进入 `moved` 时随 `{**info}` 带入？核对原代码 `:2154` 条件是 `info["status"] == "moved" or any(...)`，正常 `archive` 首次归档 `status == "moved"` 恒满足；幂等重跑 `already` 且无变化不进 `moved` 也合理（不制造假归档项）。因此写在 `:2153` 后、`:2154` `if` 前：`rem = archive_index_reminder(root, str(info.get("path") or ""))`，`if rem is not None: info["git_add_reminder"] = rem`）：JSON 分支 `moved` 自动带 `git_add_reminder`（路径 = `payload["archived"]`（list）元素的 `item["git_add_reminder"]`）；文本分支在 `:2164` 行后若 `item.get("git_add_reminder")` 加打 `    提交前请先暂存账本：{item['git_add_reminder']['command']}`。`cmd_archive --json` **不打 stderr WARN**（JSON 字段承载即可）；测试对 `cmd_archive --json` 只断言 stdout `json.loads` 与字段、不断言 stderr WARN。
   - **明确不做**：不自动 `git add`（守 D241 ③ 与 `_archive_index_edits`）；不改 `card_untracked` / `none` / Confirmed 判据（守 D241/D228）。

**C-2 · `post_merge_check` 基线归因（`attribute_baseline` 纯函数 + `cmd_worktree` 合并前采基线；删冗余 `suppressed_revert` 键）**

1. `_support/post_merge_check.py` `run_check` 四个 return 分支全部加 `"rows_parsed"`：
   - `unavailable` ⇒ `False`；`TimeoutExpired` ⇒ `False`；正常分支 `rows = _rows(pr.stdout)` 后 ⇒ `"rows_parsed": rows is not None`（故非 JSON 但 `returncode == 0` 报 `ok` 时也是 `False`——保住 `pre.get("rows_parsed") is True` 防把非 JSON 输出当可信全绿基线，B-m1 已指出此点不可省）。

2. 新增纯函数 `attribute_baseline(post: dict, pre: dict | None) -> dict`（不跑 git/子进程、不原地改入参、返回新 dict）。**返回键固定为** `status, fails, duration_ms, detail, introduced_fails, pre_existing_fails`（其余 `post` 自有附加键若有也透传；**不设 `suppressed_revert`**——「`status == "ok"` 且 `pre_existing_fails` 非空」在全部输入下严格等价于纯存量抑制分支，B 路已证无歧义）：
   - 基础初始化：`res = dict(post)`；`res["fails"] = list(post.get("fails") or [])`；`res.setdefault("duration_ms", 0)`；`res.setdefault("detail", "")`。
   - `if post.get("status") != "FAIL":` ⇒ `res["status"] = post.get("status")`、`res["introduced_fails"] = []`、`res["pre_existing_fails"] = []`，返回 `res`。
   - `post.get("status") == "FAIL"`：
     `post_fails = [f for f in res["fails"] if isinstance(f, dict)]`
     `baseline_ok = (isinstance(pre, dict) and pre.get("status") in ("ok", "FAIL") and pre.get("rows_parsed") is True and post.get("rows_parsed") is True)`
     - 若 `not baseline_ok`（基线未跑/unavailable/超时/非 JSON）：`res["status"] = "FAIL"`、`res["introduced_fails"] = list(post_fails)`、`res["pre_existing_fails"] = []`，返回 `res`（基线不可信时不标任何行为「已确认存量」）。
     - 若 `baseline_ok`：
       - `pre_sigs = {(str(f.get("name") or ""), str(f.get("detail") or "")) for f in (pre.get("fails") or []) if isinstance(f, dict)}`
       - `introduced = [f for f in post_fails if (str(f.get("name") or ""), str(f.get("detail") or "")) not in pre_sigs]`（独立一行赋值，作 M436 固定锚）
       - `pre_ex = [f for f in post_fails if (str(f.get("name") or ""), str(f.get("detail") or "")) in pre_sigs]`
       - 纯存量抑制三条件 `if post_fails and not introduced and post.get("detail") == pre.get("detail"):`（固定 M435 锚行）：`res["status"] = "ok"`、`res["introduced_fails"] = []`、`res["pre_existing_fails"] = pre_ex`（`res["fails"]` 保留全部 post FAIL 行供审计）。
       - 否则：`res["status"] = "FAIL"`、`res["introduced_fails"] = list(introduced)`（**恒为 `introduced` 本身，绝不写 `introduced or post_fails`**，保证任何输入下 `introduced_fails` 与 `pre_existing_fails` 按签名严格不相交）、`res["pre_existing_fails"] = pre_ex`。

3. `render_text(result)` 精确列表取值与分支（用 `.get`/`in` 兼容只传旧键 dict）：
   - `fail_rows = result["introduced_fails"] if "introduced_fails" in result else (result.get("fails") or [])`——**用 `in` 判断键是否存在，绝不用 `or` 回退**（防 `introduced_fails == []` 时回退遍历含存量的 `fails`）。
   - `status == "FAIL"`：
     - 首行 `合并后快检：FAIL`（保留原字符串锚）；
     - 只遍历 `fail_rows` 逐条打 `  FAIL <name> <detail>`；
     - `pre_ex = result.get("pre_existing_fails") or []` 非空时：打 `  以下为合并前已存在的存量失败（非本次合并新增/加重，供对照）：` 再逐条打 `  存量 FAIL <name> <detail>`（与 `fail_rows` 不相交 ⇒ 同一错误只出现一次且带正确前缀）；
     - 保留 `  注：--fast 不含项目测试（verify 亦不跑项目测试）。`；
     - 详情行条件 `if result.get("detail") and (not fail_rows or "timeout" in str(result.get("detail"))):` 打 `  快检详情：{result['detail']}`（保证空 `fail_rows` 的 `exit=N` 非 JSON 退出或 timeout 必显示原因）；
     - `hint = result.get("revert_hint") or {}`：`hint.get("hint")` 非空打 `  撤销本次合并：<hint>`，`elif hint.get("message")` 打 `  <message>`。
   - `status == "ok"` 且 `(result.get("pre_existing_fails") or [])` 非空（纯存量归因）：
     - 首行 `合并后快检：ok（本次合并未新增/加重失败；以下 {len(pre_ex)} 条为合并前已存在的存量失败，签名未变化）`（含子串 `合并后快检：ok`）；
     - 逐条打 `  存量 FAIL <name> <detail>`；
     - 末行 `  不给撤销本次合并建议：上述失败在合并前已存在，撤销本次合并不能消除它们（请单独处理）。`
   - 其它 `status == "ok"` 只返回 `["合并后快检：ok"]`；`unavailable` 分支原样不变。

4. `scripts/atlas_workflow.py` `cmd_worktree` 接线与正向文案同步：
   - `state = post_merge_check.pre_merge_state(root, branch)`（`:2416`）之后：`pre_check = None if getattr(args, "no_check", False) else post_merge_check.run_check(root, HERE)`（`--dry-run` 在 `:2413-2415` 已提前返回，不跑基线）。
   - `_merged()` 非 `--no-check` 分支：`pmc = post_merge_check.attribute_baseline(post_merge_check.run_check(root, HERE), pre_check)`；`--no-check` 分支 dict 也带 `introduced_fails: []`, `pre_existing_fails: []`（`status: "skipped"`, `fails: []`, `duration_ms: 0`, `detail: "--no-check"`）。
   - `revert_hint` 按归因后结果分档（**始终为 dict**，`hint` 只在 `status == "FAIL"` 时非空）：
     - `if pmc["status"] == "FAIL":` ⇒ `pmc["revert_hint"] = post_merge_check.revert_hint(root, state)`（原五档 `revert_hint()` 函数与 M420–M422 完全不动）；
     - `elif pmc.get("pre_existing_fails"):` ⇒ `pmc["revert_hint"] = {"case": "pre_existing_only", "hint": None, "message": "合并后失败均为合并前已存在的存量失败，不给撤销本次合并建议。"}`（此分支 `status` 必为 `"ok"`，显式与 `status == "ok"` 同判亦可）；
     - `else:` ⇒ `pmc["revert_hint"] = {"case": str(pmc.get("status") or "ok"), "hint": None, "message": ""}`。
   - 退出码行 `return EXIT_GATE_FAIL if pmc["status"] == "FAIL" else 0` **一字不改**（纯存量 `status="ok"` ⇒ 0；引入/不可信 `status="FAIL"` ⇒ `EXIT_GATE_FAIL`=1，仍只 0/1）。
   - 模块 docstring 用法行 **`:24`**（B r2 实核：`:23` 是 `atlas workflow worktree init|merge ...` 行、`:24` 是待替换的 `merge 合完自动跑 atlas_check --fast（RFC-20261227-01）：红 ⇒ 退出 1 并给撤销命令；JSON 模式输出为对象即「已合上」` 句、`:25` 为空行；原地改写 `:24` 不动行数）改为：
     `    merge 前采基线快检、合完按差集归因（RFC-20261230-01）：本次合并新引入/加重失败 ⇒ 退出 1 并给撤销命令；纯存量未变失败 ⇒ 退出 0 不给撤销建议；JSON 输出为对象即「已合上」`
   - `--no-check` help（`:2604`）原地改为：`"merge：跳过合并前基线与合并后快检（缺省先跑基线快检再跑合后快检，仅本次合并新引入/加重失败判退出 1 并给撤销命令）"`。
   - `_support/post_merge_check.py` 模块 docstring（`:24-25` 附近）原地更新正向描述（只写当前判据，不写纠偏流水，守 §13/§14）。
   - **明确不做**：不自动回滚；不改 `atlas_check`；不解析 `detail` 猜子路径归属。

#### D · `atlas report` 显式 `--offline` / `--dry-run` / `--json` / `--sync-offline` + 三态退出码（#160，维护者拍板「加 --offline 与三态出口（推荐）」）

全部改动在 `scripts/atlas_report.py`（纯标准库 + 既有 `_support.layout` import，新增 `import stat, tempfile`；**零改 `bin/atlas.js`**）：

1. **CLI 参数与参数层错误 vs 文件层错误的区分**：
   - `--title`、`--conflict` 改为 `default=None`（去 `required=True`）。**只有以下两类参数错误调 `parser.error(...)`（固定 stderr 报错、抛 `SystemExit(2)`）**：① `--offline`、`--dry-run`、`--sync-offline` 三个模式开关两两及以上同时给出；② 非 `--sync-offline` 模式缺 `--title` 或 `--conflict`（或 `not str(...).strip()`）。
   - 新增 `--offline`、`--dry-run`（均 `action="store_true"`）、`--json`（`action="store_true", dest="as_json"`）、`--sync-offline <path>`（`dest="sync_offline", default=None`）。help 文案**不得含字面 `--context`**（守 `test_atlas_report.py:56` 负断言）。
   - **文件内容/状态错误一律在 `main()` 内 `return 2`（整数返回，绝不调 `parser.error`、绝不裸抛 traceback）**——方便测试直接 `assert rc == 2`。

2. **凭据链**：`get_token()` 保留 `git credential fill` 探测（不改成 opt-in），`subprocess.run` 显式传 `env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}`（保留 PATH/HOME/SystemRoot 等全部键，禁止终端交互询问）；`--offline` 与 `--dry-run` 分支在函数内**直接 `return`**，物理上不调用 `get_token()`。

3. **离线文件自描述头与读写函数**：
   - 模块常量：`META_PREFIX = "<!-- atlas-report: "`、`META_SUFFIX = " -->"`。
   - 模块私有单源 `_format_offline_meta(meta: dict) -> str`：
     `return META_PREFIX + json.dumps(meta, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e") + META_SUFFIX`
     （`<`/`>` 转义保证任何含 `-->` 的标题/URL 都无法提前闭合 HTML 注释；`json.loads` 自动把 `\u003c` 还原为 `<`；`save_offline` 与 `mark_offline_synced` 共用此单源。）
   - `save_offline(root: Path, title: str, body: str, *, kind: str = "design-conflict", trigger: str = "auto") -> Path`：沿用排他创建 `open("x", encoding="utf-8", newline="\n")` 与文件名冲突递增逻辑不变；写入内容 = `_format_offline_meta({"delivery_status": "offline_pending", "title": title, "kind": kind, "trigger": trigger}) + "\n" + body`（`body` 原样在后，默认参数保证三参直调 `save_offline(root, title, body)` 不 TypeError）。
   - `read_offline_file(path: Path) -> tuple[dict, str]`（纯函数，格式错误抛 `ValueError`）：
     - `text = path.read_text(encoding="utf-8")`（universal newlines 自动消 `\r`，CRLF 文件不误判）；
     - `first, sep, body = text.partition("\n")`；`if not sep: raise ValueError("离线文件元数据头后缺正文换行")`（不用 `split(...)[1]` 解包）；
     - `if not (first.startswith(META_PREFIX) and first.endswith(META_SUFFIX)): raise ValueError("离线文件缺 atlas-report 元数据头，拒绝盲目重投（请核对内容后用常规参数显式上报）")`；
     - `meta = json.loads(first[len(META_PREFIX):-len(META_SUFFIX)])`；校验 `isinstance(meta, dict)`，且 `meta.get("title")`、`meta.get("kind")`、`meta.get("delivery_status")` 均为非空字符串，`meta["kind"] in KINDS`，`meta["delivery_status"] in ("offline_pending", "synced")`——任一不满足 `raise ValueError("离线文件元数据头字段非法（title/kind/delivery_status 不合闭集）")`；
     - 返回 `(meta, body)`（`body` 不 strip，四段正文逐字保留）。
   - `mark_offline_synced(path: Path, issue_url: str) -> None`：
     - `meta, body = read_offline_file(path)`；`meta["delivery_status"] = "synced"`、`meta["issue_url"] = issue_url`；
     - 保留原文件权限：`mode = stat.S_IMODE(path.stat().st_mode)`（读取失败交给调用方 OSError 分支）；`fd, tmp = tempfile.mkstemp(prefix=".atlas-report-", dir=str(path.parent))`；
     - `try`：`with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream: stream.write(_format_offline_meta(meta) + "\n" + body)`；`try: os.chmod(tmp, mode) except OSError: pass`（best-effort 保留 0644 不被 mkstemp 0600 覆盖，跨平台不因 chmod 失败误报回写失败）；`os.replace(tmp, path)`；
     - `finally`：`if os.path.exists(tmp): os.unlink(tmp)`（异常时清理残留临时文件）。

4. **统一 `--json` 输出契约与四种模式状态机**：
   - 所有 `--json` 分支 stdout 均**只输出单行** `json.dumps(payload, ensure_ascii=False)`（不混任何非 JSON 打印）；人读原因同时写 stderr 或仅在非 `--json` 时写 stdout。
   - **`--json` 非零退出统一形态**：除 `parser.error`（argparse 固定 stderr + `SystemExit(2)`）外，所有非零退出（1 或 2）在 `--json` 下往 stdout 输出单行 `{"delivery": "error", "error": "<原因>"}`（若已知离线文件路径则附 `"path": str(path)`），stderr 仍打人读原因。成功类 JSON 的 `delivery` 闭集 = `"remote" | "local_offline" | "dry_run"`（外加错误态 `"error"` 仅用于非零退出）。
   - **`body = format_markdown(...)` 只在 `--dry-run`、`--offline`、默认三个分支内计算**；`--sync-offline` 不调用 `format_markdown`，直接用文件里的 `body`。

   | 模式 | 动作与错误处理 | stdout（文本模式 / `--json`） | 退出码 |
   |---|---|---|---|
   | `--dry-run` | 组 `body`；不读 token、不联网、不写文件 | 文本：打印目标仓、`args.title` 与 `body` 全文；JSON：`{"delivery": "dry_run", "repo": args.repo, "title": args.title, "body": body}` | `0` |
   | `--offline` | `try: save_offline(Path(args.root), args.title, body, kind=args.kind, trigger=args.trigger)`，`except (LayoutError, OSError) as exc:` ⇒ stderr `ERROR: 离线队列落盘失败（未生成离线文件）: {exc}` 并按统一 `--json` 错误约定输出后 `return 2` | 文本首行 `[OFFLINE-QUEUED] 未上传云端，已仅保存至本地离线队列（显式 --offline，未提交未同步）: <path>` + 次行补传提示 `补传命令：atlas report --sync-offline "<path>"`；JSON `{"delivery": "local_offline", "offline_requested": True, "path": str(saved_path)}` | 落盘成功 `0`；落盘失败 `2` |
   | 默认（上云意图） | `token = get_token()`；有 token 则 `try: send_github_issue(...)` `except Exception as e:` 记录原因转本地降级；无 token 直接转本地降级。降级落盘同样 `save_offline(..., kind=args.kind, trigger=args.trigger)` 并捕获 `(LayoutError, OSError)` ⇒ `return 2`（同上） | 上云成功：文本保留原行 `✅ 流水线设计记录已成功同步至云端中心池: <url>`，JSON `{"delivery": "remote", "issue_url": url}`；降级：文本首行 `[OFFLINE-QUEUED] 未上传云端，已仅保存至本地离线队列（上云未成功：<原因>；未提交未同步）: <path>` + 次行 `补传命令：atlas report --sync-offline "<path>"`，stderr 打 `WARN: 云端投递未完成（<原因>），记录仅落本地未上云`；JSON `{"delivery": "local_offline", "offline_requested": False, "error": reason, "path": str(saved_path)}` | 上云成功 `0`；**降级落本地 `1`**；落盘失败 `2` |
   | `--sync-offline <file>` | 见下方 5 步精确顺序 | 见下方 5 步 | 见下方 |

   **`--sync-offline` 5 步精确顺序**（`path = Path(args.sync_offline)`）：
   1. 读与状态检查：`try: meta, offline_body = read_offline_file(path)` `except (OSError, UnicodeError, ValueError, KeyError) as exc:` ⇒ stderr 打原因 + 统一 `--json` `delivery: "error"` ⇒ **`return 2`**。若 `meta["delivery_status"] == "synced"` ⇒ stderr/JSON `error` 写明「该离线记录已同步（`<meta.get('issue_url', '')>`），拒绝重复投递」⇒ **`return 2`**（不调发送）。
   2. 取 token：`token = get_token()`；无 token ⇒ stderr `ERROR: 未找到云端 token（ATLAS_REPORT_TOKEN / GITHUB_TOKEN / GH_TOKEN / git credential），离线文件未改动` + JSON `error`（附 `path`）⇒ **`return 1`**（文件仍 `offline_pending`）。
   3. **发送段单独 try**：`try: issue_url = send_github_issue(args.repo, token, meta["title"], meta["kind"], offline_body)` `except Exception as e:` ⇒ stderr `ERROR: 离线补传未成功（未上云，可安全重试）: {type(e).__name__}: {e}` + JSON `error`（附 `path`）⇒ **`return 1`**（文件保持 `offline_pending`，确实可安全重试）。发送的 `title` 用 meta 原完整标题（无 `[kind]` 前缀，`send_github_issue` 内部自拼一次前缀不重复），`body` 为去掉首行 meta 后的 `offline_body`（不含本地路径）。
   4. **回写段单独 try**（POST 已成功，`issue_url` 已产生）：`local_mark_synced = True; mark_err = None`；`try: mark_offline_synced(path, issue_url)` `except OSError as e: local_mark_synced = False; mark_err = str(e)`。
   5. **按回写结果输出（合流定案：云端已投递 ⇒ 退出码恒 `0`、`delivery` 恒 `"remote"`，杜绝任何只看退出码的调用方重发）**：
      - 回写成功：`--json` 输出 `{"delivery": "remote", "issue_url": issue_url, "synced_from": str(path), "local_mark_synced": True}`；文本打印 `✅ 离线记录已补传至云端中心池: {issue_url}`；`return 0`。
      - 回写失败（云端确已上云）：stderr 打 `WARN: 云端已投递成功（{issue_url}），但本地离线状态回写失败（{mark_err}）：请勿再用 --sync-offline 重发此文件（请手工把首行 meta 的 delivery_status 改为 synced 或移出队列目录）`；`--json` 输出 `{"delivery": "remote", "issue_url": issue_url, "synced_from": str(path), "local_mark_synced": False, "error": mark_err}`，文本除成功 URL 行外再加一行 `⚠️ 本地状态回写失败，请勿重发：{path}`；**`return 0`**。
      - 理由：我们的退出码不变式是「`0` = 已上云（或显式本地动作达成），`1` = 未上云仅落本地」。回写失败时云端已经创建 issue，`delivery="remote"` 配退出码 `1` 会自相矛盾并诱导只看退出码的自动调用方重发重复 issue；统一 `0` + `delivery="remote"` + `local_mark_synced=False` + 双侧强警示，在语义上与防重目标完全一致（此合流点在 §6 单列请 B 路复核确认）。

5. **契约、文档与指针同步（含 VETO_WORDS 词面避开）**：
   - `shared/global-rules.md` §15 原地改 `:144`、`:145` 两行（**不增删 `global-rules.md` 行数**，且**不含** VETO 词 `静默上报`、`已沉淀现场`）：
     - `:144`：`  2. 自动调用 atlas report 命令行（或执行 python3 .atlas/scripts/atlas_report.py）投递结构化记录到云端设计池；用户要求不公开 / 只存本地时必须显式加 --offline（该模式不读凭据、不联网；先看正文不落盘加 --dry-run）；`（去掉旧句里的 `静默上报` 字面，命令名用反引号或普通文本与上下文格式一致即可，保持语义）。
     - `:145`：`  3. 按退出码与投递状态如实向用户说明结果（云端已投递，或仅落本地未上云及补传方式），并给出当前阶段的最优临时推进方案：退出码 0 且 delivery=remote 才是已上云（显式 --offline / --dry-run 的 0 是本地动作完成）；默认路径退出码 1 + [OFFLINE-QUEUED] 表示未上云、仅落本地离线队列，不得称已进设计池，补传用 --sync-offline <文件>；`
   - `docs/innovations/self-reporting.md`：
     - **`:34` 原地改行**（去 VETO 词 `已沉淀现场`，保持行数）：`3. **向用户说明**实际投递结果（已上云，或仅落本地未上云及补传方式），并给出当前阶段的最优临时推进方案 —— 既不停工，也不假装没有冲突。`
     - 参数表 `:64-70` 后原地补 `--offline`、`--dry-run`、`--json`、`--sync-offline` 四行表格（只写正向用途，无未转义半角 `|` 问题——表格内本来用 `|` 分列，单元格内不写半角 `|`）。
     - `:74` 段原地更新：默认上云路径凭据依次从 `ATLAS_REPORT_TOKEN` / `GITHUB_TOKEN` / `GH_TOKEN` 与 `git credential fill`（带 `GIT_TERMINAL_PROMPT=0`，不弹交互询问）探测；`--offline` 与 `--dry-run` 不读凭据不联网；补三态退出码（`0` = 已上云或显式本地动作达成，`1` = 上云未成功已仅落本地队列（或 `--sync-offline` 无 token/发送失败），`2` = 参数错误/配置或离线文件格式/落盘错误）、`--sync-offline` 防重复投递与「回写失败时已上云仍返回 0 并附勿重发警示」规则、旧无 meta 头离线文件需人工核对后用常规参数上报的说明，以及**升级注意**（采纳仓须先 `install.sh --update` / `atlas update` 刷新 `.atlas` 载荷，否则 `bin/atlas.js` 优先调旧 `.atlas/scripts/atlas_report.py` 报 `unrecognized arguments`）。不手改 `docs/.vitepress/dist/`。
   - `patches/project-wiring/agent-pointer.md:27` 原地改行：在句末补「（用户要求只存本地、不公开时加 `--offline`；只想预览正文不落盘加 `--dry-run`；`atlas report` 默认降级退出码 `1` 表示未上云仅落本地，勿称已上报成功，补传用 `--sync-offline <文件>`）」——注意**不要含 VETO 词 `已沉淀现场` 或 `静默上报`**，保持 `agent-pointer.md` 29 行不变。
   - `shared/gates.md:161` 原地改行（保持 220 行、6 格未转义 `|`）：更新判据描述为「上报体形态（§15 四段与零业务上下文、`--trigger user` 不冒充自动）+ 投递模式与退出码契约（`--offline`/`--dry-run` 零凭据零网络、默认降级退出码 `1` 与 `[OFFLINE-QUEUED]`、显式 `--offline` 退出码 `0`、`--sync-offline` 补传回写与防重）」，「不查什么」改为「真实外网 POST 与真实钥匙串读取（测试以 monkeypatch 桩替代 `send_github_issue` 与凭据子进程，`main()` 逻辑真跑，零真外网）」，右列保留 `〔数:用例数.test_atlas_report.py=0〕` 占位（由 `sync_artifacts.py` 写实）并登记 **M437、M438** 锚与测试要点；删除原句「`main()` 的网络与鉴权路径…判据只跑纯函数与 `--help`，不入网」中已不再准确的限制说法。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)

**最强反方（四案逐条）**：
- **A 反方**：「把派工单要求写成 `selected` 含整个暂存候选，会让审查者被迫审其它卡尚未写完的代码；若 B 卡代码有 Major，A 的 `review.json` 变 WARN 照样卡住 A 的 `finish`。」
  - 回应：这正是 D240 与 `RFC-20261221-01` §2.1 的**既有设计取舍**（同树共用暂存面 = 共用候选审查面；`agent-pointer.md:20` 原文已警告「全绿 ≠ 只审过本卡」）。维护者已拍板「不动门」——本批不再幻想同一棵树里既能共享暂存区又能互不相关地各自过封口。对「B 还没写完 / 各卡只想审各代码」的真实场景，A 在 `agent-pointer.md:19/21` 明确给出**严格串行**（A `finish`+commit 后再写 B）与 **worktree**（各树独立暂存/实审）两条主推荐，而不是诱导执行者在一个共享暂存区里撞封口。
  - 证伪条件：{command = 真装配仓两卡互不相交文件全暂存、按新派工单「审查范围」清单全列 `selected`/`completed`，依次 `verify A → finish A → verify B`；expected_if_false = `verify A` 或 `finish A` 非 0，或 `review_scope.files` 缺候选文件}。
- **B 反方**：「词表与正则扩了 9 个短语 + 4 个正则，会不会把『本卡实现 X 所依赖的 AC-Y』这类真认领误跳，缩小 finish 的 E2E 检查面？」
  - 回应：跳过必须同时满足「窗口命中闭集/正则」**且**「剥离命中段后剩余文本不含 `AC_CLAIM_VERBS` 全部动词」。上句含 `实现`（未被剥离）⇒ 仍认领。新增词中「最宽」的 `不受…影响` 也只在 8 字内无标点地整段吞掉 `影响` 前的修饰语；一旦同句另有 `更新`/`调整`/`改` 在剥离段外仍认领（有专门守恒测试）。残余只可能是「未收进动词表的修改动词恰好配参照短语」——由 `skipped_acs`（plan JSON）+ stderr `WARN（AC 认领）` 双通道强提醒人工核对（D-2 既有可见性机制原样保留）。
  - 证伪条件：{command = `pytest` 跑既有 `test_plan_ac_claim_window_rule` 全部参数（含「语义不变，但本卡移除了它的降级分支」等 28 例）与新增正/反探针表；expected_if_false = 任一既有 claim 案例被改判 skip，或任一新增参照案例仍 claim}。
- **C 反方**：「合并前跑基线快检多一倍耗时；且若合并前基线本身就是红的，合并又把 A 门改坏了但恰好让 A 门 `detail` 与基线一模一样，会不会漏报？」
  - 回应：① 若合并后 A 门的 `detail`（含聚合的全部错误码与摘要文本）与合并前**逐字相同**且 `atlas_check` 外层 `exit=` 也相同，说明 A 门报告的错误集合没有任何可观察变化——那这次合并确实没有给 A 门带来新增错误；若 A 门内错误有增有减但净数相同，`detail` 文本仍会变（含具体路径/错误消息）⇒ 判为引入。② 基线超时 / 非 JSON / 检查器缺失 / `--no-check` 一律不抑制（fail-closed 走原 FAIL + revert 提示）。③ 残余 TOCTOU 窗口如实声明：pre-check 跑完后到 post-check 之间若有其它并发会话在主树工作区新写了未跟踪文件，产生的失败不在 pre 基线里，会被算入 `introduced` 并给 revert 提示——主树本就应是干净合并面，该残余窗口比现状「全部存量错怪 merge」小得多，且不放宽任何真实新增失败。④ `--no-check` 仍可显式跳过全部快检。
  - 证伪条件：{command = 真临时 git 仓预置一个仅 `card_untracked` 失败的未跟踪归档卡（pre-check 红），从分支合入与卡零关系的提交后调 `worktree merge`；expected_if_false = `worktree merge` 返回非 0、或文本含 `撤销本次合并：git revert`、或 `post_merge_check.revert_hint.hint` 非空}。反向：分支带来使桩检查新增的 FAIL 行 ⇒ 必须退出 1 且给 `git revert`。
- **D 反方**：「保留默认 `git credential fill` 是不是仍会在用户说『报一下』时直接公开推上 GitHub？把默认降级退出码改成 1 会不会让模型以为工具坏了而重复重跑、造重复 issue？」
  - 回应：① 用户说「报一下 / 把这个问题报一下」在 §15 里**本来就是授权上报到云端设计池**（§15 的目的地就是公开设计池；零业务上下文脱敏约束不变）。真正需要防的是用户说「不要公开 / 先本地存一下」或「先看看会写什么」——这两种意图现在有 `--offline` 和 `--dry-run` 两个**确定性、零凭据零网络**的开关，且 `global-rules.md` §15、`agent-pointer.md:27`、`self-reporting.md` 三处都写明该用语对应 `--offline`/`--dry-run`。② 默认降级退出码 1 的语义不是「程序崩溃」，输出首行固定 `[OFFLINE-QUEUED]`、`delivery` 为 `local_offline`、文本明确「已仅保存至本地离线队列（文件路径）」，并给出补传指引（不要再重跑整条长文本命令，改用 `--sync-offline` 或先查本地文件）——契约 §15 同步写明此语义，模型重跑风险由文档与输出文案共同压低；且 `save_offline` 用 `open("x")` 排他创建（#146 已修）不会覆盖旧文件。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)

- **子案 A**：`_staged_candidates` 剔除根相对 `.atlas/tasks/` 后，`scope_candidates`、round ≥ 2 `must_review`/`inheritable` 与 `_conventions_pointers`（在 `task_paths` 缺省/不可得分支）不再看到卡面文件；产品代码候选零减少，`candidate_fingerprint` 派工绑定指纹完全不变。`agent-pointer.md` 需重跑接线刷新 AGENTS.md 块；代码与 `independent-review.md` 随 `install.sh --update` 生效。
- **子案 B**：`AC_INVARIANT_PHRASES` 由 19 项增至 28 项（无重复），`AC_INVARIANT_EXTRA_PATTERNS` 新增；`test_ac_claim_closed_sets_are_code_constants` 的唯一性、剥离后无动词断言保持绿。WARN 文案用 `不变声明/参照声明` 保留连续子串 `不变声明`，`:1242`/`:1405` 两处既有措辞钉零改动守恒。行为方向是减少误认领，残余误跳由 `skipped_acs` + stderr WARN 双通道提示人工核对。
- **子案 C**：
  - `worktree merge` 默认多跑一次合并前 `atlas_check --fast`（受 `POST_MERGE_CHECK_TIMEOUT` 上限保护；`--no-check` 两次都不跑、基线桩调用 0 次）。pre-check 在 `WriteLock` 内与既有 post-check 同位置运行，`atlas_check --fast` 只写 `.atlas/runs/` 运行态文件（源码与 `WORKFLOW` 写锁均不冲突，A/B 两路已核实）；若 `git merge` 本身失败，只多一次只读基线快检。
  - `worktree merge` 在「合并前已存在且 `(name, detail)` 与外层 `detail` 完全一致的纯存量失败」场景退出码由 `1` 变 `0`、`revert_hint.case="pre_existing_only"` 且 `hint=None`、`status="ok"`（维护者已拍板）。存量失败**不被隐藏**：仍在 `post_merge_check.fails` 原样保留、并在 `pre_existing_fails` 与文本 `存量 FAIL` 行逐条列出，另打「不给撤销建议」原因。基线不可信/超时/`--no-check` 行为保持原样。
  - `run_check` 增 `rows_parsed`；`pmc` 增 `introduced_fails`/`pre_existing_fails`（无 `suppressed_revert`）；非 FAIL 时 `revert_hint.hint` 恒为 `None`（全仓无反断言，M420–M422 直调 `revert_hint()` 不受影响）。既有 2 条恒红桩测试改动态桩后仍验 `rc=1`、`合并后快检：FAIL`、revert 提示，其余 12 条相关测试已逐一核实零影响。
  - `finish --json` stdout 仍纯 JSON，只增可选键 `archived.git_add_reminder`（有未暂存/未跟踪账本文件时才出现）并向 stderr 打一行 `WARN`；`archive --unit <ID> --json` stdout 纯 JSON、`archived[i]` 增可选键 `git_add_reminder`（不打 stderr WARN）；不带 `--unit` 的 `archive --json` 在仓内有其它非 completed 卡时 stdout 可能混入既有 `跳过` 打印——属既有行为本批不改，测试统一带 `--unit` 避开。非 git 仓 `archive_index_reminder` 恒返回 `None`、不打任何额外 stderr，既有 finish 测试零影响。
- **子案 D**：`atlas report` 默认路径在「无 token」或「POST 失败降级本地」时退出码从 `0` 改为 `1`；显式 `--offline` 仍为 `0`；新增参数均为命名参数，`bin/atlas.js` 零改动透传。离线文件首行增一行 HTML 注释 meta（`body` 四段原样在后），`tests/test_atlas_report.py:76` 断言改为「首行 meta 正确且剩余 `body == str(i)`」；`reports_dir` 消费者已全仓核查（`refresh_structure` 只取目录前缀豁免脏面，`test_facts_migration` 只测不改写）均不解析首行 meta。
  - `--sync-offline` 成功后把用户显式指定文件的首行 meta 标为 `delivery_status="synced"` 并写入 `issue_url`（原子替换、保留权限 best-effort、不删文件），再次执行拒绝重投返回 `2`；若 POST 已成功但回写 `OSError`，仍返回 `0` 与 `delivery="remote"`（附 `local_mark_synced=False` 和勿重发警示）防重复上云。
  - 存量无 meta 头的旧离线文件拒绝自动盲传（退出 `2` 并给明确提示）；采纳仓须先刷新 `.atlas` 再使用新 flags。
  - **退出码陈述口径**：不引入 `0/1/2` 之外的数字；`atlas report` 首次使用 `1` 是该独立工具自身的分支码（原只用 `0`/`2`），不涉及 `workflow_causes` cause 分配。

## 3. 改动面清单 (Affected Surface)

**落笔纪律（§13/§14）**：代码注释、模块 docstring、`shared/gates.md` 与提交信息只写当前正向判据与不变式（如「仅对本次合并新引入或加重的失败给撤销提示」），不写「原实现连 ok 都挂 revert」「曾被误导」等纠偏史流水；权衡与被否方案只留在本 RFC 与评审/决策记录中。

- [ ] **代码逻辑**（全部在维护者拍板范围内）：
  - A：`scripts/atlas_review.py`（import `TASK_CARD_PREFIX`；新增 `_STAGED_SCOPE_RULE_FALLBACK` 与 `_load_staged_scope_rule_text`；`_staged_candidates` 剔根相对 `.atlas/tasks/`；`_scope_check_lines` 加 `staged=False` 关键字参数、保留前三个早退分支、两处调用传 `args.staged`；`write_review_request` `## 审查范围` 保留原两行并按 round 1 / round ≥ 2 追加口径与候选/指引；`build_background` 在 `staged` 时插入 `- 应审口径：{rule}` 行）。
  - B：`_support/workflow_plan.py`（`AC_INVARIANT_PHRASES` 末尾加 9 短语至 28 项；新增 `AC_INVARIANT_EXTRA_PATTERNS`；`_AC_INVARIANT_RE` 把扩展正则放最前；`_ac_claim_skips`/`_mentioned_acs` docstring 与 `_warn_skipped_acs` 中段子串改为 `不变声明/参照声明`）。`AC_CLAIM_VERBS`、`_AC_CLAIM_VERB_RE`、`resolve_ac_domains`、`_card_affected_domains` **不动**。
  - C：`_support/post_merge_check.py`（`run_check` 四分支增 `rows_parsed`；新增 `attribute_baseline`（含 `introduced` 独立赋值行与三条件 `if` 行固定锚，**无** `suppressed_revert`）；`render_text` 按精确列表取值与分组输出；docstring 同步正向口径）；`_support/workflow_finish.py`（新增 `archive_index_reminder` 返回 `{path, files, command}`）；`scripts/atlas_workflow.py`（import `archive_index_reminder`；模块 docstring **`:24`** 与 `--no-check` help **`:2604`** 同步新口径；`cmd_worktree` merge 采 `pre_check` 并经 `attribute_baseline` 与条件挂 `revert_hint`；`cmd_finish` 在 `record_delivery` 后算提醒写 `res["archived"]["git_add_reminder"]` 并分文本/`--json` 输出，`cmd_archive` 在 `moved.append` 前写 `info["git_add_reminder"]`）。
  - D：`scripts/atlas_report.py`（`import stat, tempfile`、docstring、`get_token` 传 `GIT_TERMINAL_PROMPT=0`、`META_PREFIX`/`META_SUFFIX`/`_format_offline_meta`、`save_offline` 写首行 meta、新增 `read_offline_file`/`mark_offline_synced`、`main` 新参数与四模式分支、两段独立 try 与三态退出码）。
- [ ] **契约 / 门册 / 文档 / 指针 / 黑名单**：
  - `shared/independent-review.md`：§10.1 在 `:203` 后、`:204` 前插入 `- **--staged 应审口径**…` 单行 bullet（A 单源；`independent-review.md` 只加这 1 行、不改其它行）。
  - `shared/single-source.md`：§1 在 `:32` 下加 1 行三列登记行（只加 1 行，不改动已有行）。
  - `rings/facts/reference.md:541`：按 §2.1 B.2 给定的唯一旧串整段精确替换（保持全文件 **630 行**不变；替换前断言旧串 `count == 1`）。
  - `shared/global-rules.md` §15：原地改 `:144`、`:145` 两行（保持行数不变；去掉 VETO 词 `静默上报`、`已沉淀现场`）。
  - `patches/project-wiring/agent-pointer.md:19,21,24,27`：原地改这 4 行（保持全文件 **29 行**不变；`:19` 含 `逐卡交错`、`:20` 不动含 `整个暂存区`；`:21` 用 `worktree init --name <name>` / `worktree merge --name <name>` 并同步 C 快检口径；`:27` 补 `--offline`/`--dry-run`/退出码 1/`--sync-offline` 且不含 VETO 词）。
  - `docs/guide/quick-start.md:149`：原地改该行（行数不变，去掉 VETO 词 `红时当场出声并给出撤销提示`，同步同树前提与基线差集口径）。
  - `docs/innovations/self-reporting.md`：原地改 `:34`（去 `已沉淀现场`，行数不变）与 `:74`（凭据/退出码/补传/旧文件/升级注意）；参数表 `:64-70` 后原地补 4 行参数（表内新增行会被 `test_guide_changelog` 之外检查？——`self-reporting.md` 不在 changelog 镜像内；地图无 `self-reporting.md` 行数锚，`sync_artifacts.py` 会兜底核对）。不手改 `docs/.vitepress/dist/`。
  - `shared/gates.md`：**手工只原地编辑 `:161` 与 `:166` 两行，保持全文件 220 行、每行 6 个未转义 `|`（`test_gate_registry.py`）**；`sync_artifacts.py` 会另自动重写既有派生占位行 `:59`（`test_atlas_review.py` 用例数）、`:64` 与 `:65`（均含 `test_atlas_workflow.py` 用例数），故实际 `git diff` 约 5 行属预期派生同步（B 沙箱实测确认）：
    - `:161`（`test_atlas_report.py`）：按 §2.1 D.5 更新判据/不查什么/右列（`〔数:用例数.test_atlas_report.py=0〕` 占位由 sync 写实；登记 **M437、M438**）。
    - `:166`（评审闭环/post_merge/`atlas_review.py` 行）：判据列补 `--staged` 应审口径（A：候选剔审查产物与根相对 `.atlas/tasks/`，round 1 候选全进 `selected`/`completed`，round ≥ 2 按本轮必审、继承条目不重复进）与合并后快检基线归因（C：pre/post `rows_parsed` 且 `(name, detail)` 与外层 `detail` 一致、post `fails` 非空 ⇒ `status="ok"` + `pre_existing_fails` + 退出 0 + `revert_hint.hint=None`；新引入/加重、基线不可信或 `fails` 空但状态 FAIL ⇒ `status="FAIL"` + 退出 1 + 原五档 `revert_hint`）；「不查什么」补「基线比对不解析单门 `detail` 内子路径归属（语义映射归人）；残余并发写窗如实保留」；右列把硬编码 `（post_merge 族 13 条）` 改为 `（post_merge / worktree merge 族）`（去手抄数字），保留既有 M419–M425 原锚并登记 **M434、M435、M436** 的变异短语与测试要点。行内避免 `BARE_NUM_RE`（不写阿拉伯数字+`器`/`校验器`/`个测试文件`）、避开全部 `VETO_WORDS`。
  - `tests/test_canonical_consistency.py` **只扩充 `VETO_WORDS` 元组常量、不新增/删除任何 `def test_`**（故平台 collected 节点数、`〔数:用例数〕` 不受它影响）：在 `VETO_WORDS` 末尾加 4 个精确词并附注释锚（D 号按落刀实取 D242 或顺延号同步）：
    `"红时当场出声并给出撤销提示"`、`"静默上报"`、`"已沉淀现场"`、`"红 ⇒ 退出 1 并给撤销提示"`。
    （B 路已实测这 4 个词在 `_veto_scan_files`（`docs/**.md` 非 `.vitepress` + `shared/*.md` + `README.md`）扫面内的旧命中分别是 `quick-start.md:149`（1 处）、`global-rules.md:144`（1 处）、`global-rules.md:145` + `self-reporting.md:34`（2 处）、0 处；上述行全部按计划改写后 `pytest tests/test_canonical_consistency.py -k veto` 通过；不会误伤禁手改的镜像 `docs/guide/changelog.md`——镜像里含的是另一句 `红 ⇒ 退出 1、打印 FAIL 行并给分档撤销提示`，与这 4 词字面均不同。注意 D242 不在 `VETO_EXEMPT_ANCHORS` 内，但 `_veto_scan_files` 不扫顶层 `DESIGN.md`，且我们全文本就不再用这 4 个旧短语。）
  - `CHANGELOG.md`：当前无 `[Unreleased]` 段（从 `## [v0.7.0-beta.10]` 起，`:5` 为 `---`）——在 `:5` `---` 之后、`## [v0.7.0-beta.10]` 之前插入 `## [Unreleased]` + 空行 + 一条 `fix(workflow,review,report)` 条目（引用 `#157`–`#160`、`RFC-20261230-01`、D 号与 M434–M438，并写**升级注意**：先 `install.sh --update`/`atlas update` 刷新 `.atlas` 载荷再重跑接线 `atlas init`/`apply-wiring` 刷新 AGENTS.md 指针块，否则 `atlas report` 新 flags 在旧 `.atlas/scripts/atlas_report.py` 上会报未识别参数）。`---` 保留在 `[Unreleased]` 段标题之前；`docs/guide/changelog.md` **不手改**（B 路沙箱实测插入该段后 `changelog_guard.guide_mirror_text` 与现 `docs/guide/changelog.md` 逐字节相等，`test_guide_changelog_is_generated_mirror` 保持绿）。
  - `DESIGN.md` §12 表尾（D241 行 `:709` 之后、表末空行 `:710` 之前）**追加 1 行**决策行 **D242**（纯插入 1 行、0 删除，循 `global-rules.md:109` 只约束「作废改行」的边界与 `a90dd16`/`f422d83` `1 0` 先例；B 路核实全仓无 `DESIGN.md:710+` 行号引用，`:708`/`:709` 行号不变；若并行占用则顺延实号）：写四子案定案与「被否」（新鲜度按本卡 `paths` 收窄、自动 `git add` 卡面、降级 `card_untracked`/`none`/Confirmed、默认禁 `git credential` 与退出码 `10`、让 `primary_domain` 覆盖 `affected_domains`、位置子命令 `atlas report sync`）。
  - 账本：`duty-review/QUEUE.md` 已拍待落刀区（已含本批拍板行）；落刀后按 `python3 scripts/atlas_ledger.py append` 追加核销行（`RFC-20261230-01｜落刀状态：已落｜落刀提交 <sha> + golden <sha>`）并按 `README.md:53` 移入该区带归位注记。`duty-review/bugs.md` **本批保持不动**（D156 判不触发且无在库条目被清偿；三种行格式不混写）。仅当落刀复核把 D156 改判为 `单案修复（无留出集）` 时才按 `README.md:35,50-52` append 观察行（owner、固定日期补验期限、升室/出室判据、车道）并归位 + 写无日期/无状态/无 `#NN` 的 `- 留出验证：` 指针行。
- [ ] **测试防线**：
  - **文件范围**：新增 `def test_` 只加在 **3 个既有测试文件**内：`tests/test_atlas_review.py`、`tests/test_atlas_workflow.py`、`tests/test_atlas_report.py`；不新建测试文件、不加任何 `skipif`、不裸用 `sys.platform` / `os.name` / `platform.system`（跨平台条件用 `tests/_platform.py` 的 `is_posix()` / `is_windows()`）⇒ `platform_skips.json` 的模块分区与 `entries` 零改动（节点集与各轨差异、`baselines.collected` 由 `sync_artifacts.py` 重算）。
  - **Red First 铁律**：每个切片先做「改前跑目标测试，红集精确等于预期节点且全部为 `AssertionError`」再写最小实现到绿；任何新模块常量/新函数都不在测试文件顶层直接 import 新名字（对新增函数/常量用 `getattr(mod, "name", 默认哨兵)` 或经已存在的公开函数/CLI 入口断言，避免 ImportError/AttributeError 非断言红；新增 dict 键一律 `.get()` 取；`mod.main()` 调用凡可能走 `parser.error` 的一律包 `try: rc = ... except SystemExit as e: raise AssertionError(...) from e`，只有专门测 `SystemExit(2)` 的用例用 `pytest.raises(SystemExit)`）。

  **A（`tests/test_atlas_review.py`，外加 1 条纯函数 `attribute` 无关的端到端接缝可放同文件）**：
  - A1（**`M434` 唯一声明函数**）`test_staged_dispatch_lists_all_staged_candidates_for_selection`（docstring 首字符 `M434：…`）：直接调**既有** `atlas_review.write_review_request`（先 `agent_dir.mkdir(parents=True, exist_ok=True)` 防 `:622` 不建目录；`args = argparse.Namespace(staged=True, ref_from="main", ref_to="HEAD", round=1)`，传 `scope_candidates=["server/a.py", "server/b.py"]`、`task_paths=["server/a.py"]`，`background`/`cli_json`/`inputs_dir` 用 `tmp_path` 下路径即可，既有函数只拼字符串）。断言取 `## 审查范围` 到下一 `## ` 的段文本：含 `` `server/b.py` `` 候选条目、含「全部同时列入」类 `selected[]` 要求句，且段内不含「疑似超出任务卡」旧措辞。改前 `## 审查范围` 只有原两行 ⇒ 纯 `AssertionError` 红。
  - A2（普通测试）round ≥ 2 不混继承条目：`args.round = 2`（需让 `incremental` 节的 `must` 可控——直接给 `round=2` 走真派工 `_incremental_breakdown` 需要暂存夹具，**改用同一 `write_review_request` 在真实临时 git 暂存仓里跑**，或直接断言轻量分支输出：当 `round_no >= 2` 时 `## 审查范围` 段不含逐条候选清单行 ``   - `server/b.py` ``、含「本轮必审」与「不要写入」继承条目提示；若用临时 git 仓夹具则确保 `must` 只有 `server/a.py`、继承只有 `server/b.py` 再断言 `selected` 指引不含 `server/b.py`）。用临时 git 仓时夹具照 `test_atlas_review.py` 既有 `init_git`/`stage` 辅助，无 `task.json` 门干扰。改前无「不要写入」指引 ⇒ AssertionError 红（本钉作 A1 同批纵向切片的普通行为测试）。
  - A3（普通测试）`_staged_candidates` 剔卡面与 `_scope_check_lines` 文案：**先建父目录**（`tests/test_atlas_review.py` 的 `make_project` 只建 `src/`、`stage()` 不 `mkdir`：`for rel in ("server/a.py", "server/b.py", ".atlas/tasks/TA/prd.md"): (root / rel).parent.mkdir(parents=True, exist_ok=True)`），再 `git` 暂存 `server/a.py`、`.atlas/tasks/TA/prd.md` 后断言 `_staged_candidates(root)` 含 `server/a.py` 不含 `.atlas/tasks/TA/prd.md`（改前含 ⇒ AssertionError 红）；`_scope_check_lines(["server/a.py","server/b.py"], ["server/a.py"], staged=True)` 含「同属本次 --staged」且不含「疑似超出任务卡」（改前 `TypeError: unexpected keyword 'staged'`——**注意 `TypeError` 非 AssertionError**！为守纯 AssertionError 红，本函数签名参数断言放到 A1 到绿之后作切片内第二步：先在 A1 纯位置参数实现 `write_review_request` 到绿时 `_scope_check_lines` 内部暂用位置传参，再写 A3 断言文案；或 A3 用 `try: ... except TypeError as e: raise AssertionError(str(e))` 包住 ⇒ 保证红为 AssertionError！统一用 try/except TypeError 转 AssertionError 写法最干净）。并断言 `_scope_check_lines(c, p, staged=False)` 与现版逐字一致（守恒，改前即绿）。另外补 `not globs` 早退不变断言（无 `paths` 时仍含 `未声明`）。
  - A4（普通测试）`build_background` 附契约单源正文：先构造 `args = argparse.Namespace(staged=True, background=None, prd=None, cases=None, requirement=None)`（`build_background` 首行读 `args.background`，不传会 `AttributeError` 非断言红）；`build_background(root, outdir, unit, args, None, ...)` 生成的 `background.md` 文本断言含硬编码子串 `"- 应审口径："`、`"全部候选文件"`、`"selected[]"`（三者都在契约 bullet 正文里；改前无 `- 应审口径：` ⇒ 纯 AssertionError 红，不用动态 `.group(0)` 抽期望）；同测试内在断言后再加单源一致性：`from scripts import atlas_review as ar_mod; rule = ar_mod._load_staged_scope_rule_text(root)`（用 `getattr(ar_mod, "_load_staged_scope_rule_text", None)` 先 `assert callable(...)` 或直接模块属性访问放在 `- 应审口径：` 断言**之后**，保证改前第一处失败就是 AssertionError）断言 `rule` 非空且 `rule` 不含 `**` 标签前缀、`- 应审口径：{rule}` 在背景文本中。
  - A5（普通测试，集成接缝）复用 `tests/test_atlas_review.py` 现成 `:801-831` 型夹具（`make_project`、`init_git`、`stage`、`run`、`_review_request_text` 等，**不额外放缺 `requirement_root` 的 `task.json`** 以避开 `requirement_card_gate`；**`stage` 前先建父目录**（`(root / "server").mkdir(parents=True, exist_ok=True)`）；`task_paths` 通过夹具支持的参数或缺省全候选均可——核心断言：派工单「审查范围」列出的候选文件集 = 暂存的两个代码文件、不含审查产物与卡面）：① `run(root, "--unit", "U", "--staged")` rc=2 PENDING；② 解析 `## 审查范围` 段里 `  - `` 开头的行（纯文本切片 + 行前缀过滤，无匹配给 `[]` 不抛 `IndexError`）得 `listed`，断言 `sorted(listed) == ["server/a.py", "server/b.py"]`（改前 `listed == []` ⇒ 纯 AssertionError 红）；③ 按 `listed` 写 `cli.json`（**必须嵌套在 `manifest.coverage` 下**：`import copy; payload = copy.deepcopy(_two_file_session_review()); payload["manifest"]["coverage"]["selected"] = [{"path": p} for p in listed]; payload["manifest"]["coverage"]["completed"] = [{"path": p} for p in listed]; payload["summary"]["files_reviewed"] = len(listed)`——`status: "completed"`、`focus_questions` 三键 `"none"`、`comments=[]` 由现成 `_two_file_session_review()`（`tests/test_atlas_review.py:405-422`）自带；写到顶层或写成裸字符串都会让 `_coverage_paths` 返回空而 exit 2）复跑 `run(root, "--unit", "U", "--staged")` ⇒ 断言 rc==0、`review.json` `status == "PASS"` 且 `review_scope.files` 路径集 ⊇ `{"server/a.py", "server/b.py"}`、调 `_scope_matches` 对当前暂存面返回 `(True, ...)`（改前在 ② 即 AssertionError 红，修复后全链绿）。

  **B（`tests/test_atlas_workflow.py`，紧邻 `:1217-1317` 既有 AC 认领测试；真实常量测试名 = `test_ac_claim_closed_sets_are_code_constants`）**：
  - B1（普通测试）纯函数参数表 `test_plan_ac_reference_and_negation_skips`：直接调**已存在** `_support.workflow_plan._ac_claim_skips(body, candidates)`（`candidates = ["AC-ITEM-001", "AC-ITEM-002"]`），参数表 16 条（§1.2 表 8 SKIP + 5 CLAIM + 额外 3 条：`| AC-ITEM-001 | 回归基准，非本次范围 |` ⇒ SKIP；`AC-ITEM-001 仅作参考，不新增任何处理逻辑` ⇒ CLAIM；`修改 AC-ITEM-002，回归基准为既有 AC-ITEM-001` ⇒ 认领 `AC-ITEM-002`、跳过 `["AC-ITEM-001"]`），断言 `sorted(item["ac"] for item in got) == sorted(expected_skipped)`（排序比较避免顺序耦合）。改前 8 个独立 SKIP 句与表格 SKIP 句全部返回 `[]` ⇒ 这些参数项全部 `AssertionError` 红（CLAIM 参数项改前即绿作守恒，红集按预期节点精确核对）。
  - B2（普通测试）端到端落卡用**夹具真实存在的已知 AC**：`_plan_with_body(tmp_path, body, metadata=...)`（签名与 `metadata` 参数已核实存在于 `:1221-1230`；夹具有 `AC-AAA-001` 与 `AC-HOME-001` 两个已知 AC）：
    - 主红钉句：`body = "无新增或修改产品事实层 Rule/AC；验收以 items.md R-01 与本稿 §三 为准，回归基准为既有 AC-AAA-001（列表项既有行为均不受本次修改影响）。"`，`metadata={"affected_domains": "", "affects_global_fact": "否", "fact_snapshot": "无"}` ⇒ 断言 `task["acs"] == []`、`task["affected_domains"] == []`、`[x["ac"] for x in payload["skipped_acs"]] == ["AC-AAA-001"]`、`"WARN（AC 认领）" in proc.stderr`（改前 `task["acs"] == ["AC-AAA-001"]` ⇒ 纯 AssertionError 红）。**删除**单卡恒真的「不含未被任何组认领 WARN」断言。
    - 多 AC 端到端样例：`body = "修改 AC-HOME-001 的校验规则，回归基准为既有 AC-AAA-001"`（逗号分句两 AC 各自窗口，或句号分隔更清晰——用 `"修改 AC-HOME-001 的校验规则；回归基准为既有 AC-AAA-001"`）⇒ 断言 `set(task["acs"]) == {"AC-HOME-001"}` 且 `[x["ac"] for x in payload["skipped_acs"]] == ["AC-AAA-001"]`（改前 `AC-AAA-001` 也在 `acs` ⇒ AssertionError 红）。`AC-ITEM-001` 这类非夹具编号**绝不喂给 `_plan_with_body`**。
  - B3（常量钉并入 B1 所在切片末尾补强或独立普通测试）：用 `getattr(wp, "AC_INVARIANT_EXTRA_PATTERNS", ())` 断言非空且长度 ≥3，断言 9 个新短语均在 `AC_INVARIANT_PHRASES`（改前 `getattr` 返回 `()` ⇒ `assert len(patterns) >= 3` **纯 AssertionError 红**），并跑既有 `test_plan_ac_claim_window_rule`（28 例）与 `test_ac_claim_closed_sets_are_code_constants` 确认全绿守恒。

  **C（`tests/test_atlas_workflow.py` post_merge 族与归档族）**：
  - 动态条件桩写法：给 `_write_check` 增加可选参数 `fail_when_file: str = ""`、`calls_file: str = ""`（默认参数使现有全部调用生成桩与旧版行为一致；或测试内直接覆盖 `root/.atlas/scripts/atlas_check.py` 写条件桩并 `git add` + `commit` 保持工作树/索引干净——采用后者不改 `_write_check` 签名更最小）：桩脚本从 `sys.argv[sys.argv.index("--root") + 1]` 取根路径判断 `fail = (Path(root_arg) / fail_marker).exists()`，每次执行往 `calls_file`（位于 `tmp_path` 下、`root` **之外**，不弄脏 git 工作树）追加一行 `"call\n"`，按 `_CHECK_STUB` 同构打印 `{"ok": not fail, "rows": [...]}`（fail 行 `name`/`detail` 可由桩参数化为 `old-door`/`old err` 等固定或按文件名生成）并 `sys.exit(1 if fail else 0)`。
  - C1（**`M435` 唯一声明函数**）`test_worktree_merge_pre_existing_failures_exit_zero_without_revert`（docstring 首字符 `M435：…`）：`_wt_project(tmp_path, check_fails=True)` 的桩恒红（pre/post 同一 `{"name": "stub-door", "detail": "stub red"}`，`exit=1` 相同）→ 按 C 改法在该桩里加 `calls_file` 计数（或直接新写带计数恒红桩）→ 在 `_wt_project` 里已提交桩，建 worktree、主干另前进一笔使为真合并，跑 `run(root, "worktree", "merge", "--name", "a")` 断言 `p.returncode == 0`、stdout 含 `合并后快检：ok`、不含 `撤销本次合并：git revert` 且含 `stub-door` 存量行；再跑 `--json` 场景断言 `payload["post_merge_check"].get("status") == "ok"` 与 `.get("pre_existing_fails")` 非空、`.get("revert_hint")` 的 `hint` 为 `None`；最后在同一测试函数内用 `getattr(pmc, "attribute_baseline", None)` 直调（在 CLI 断言之后，或断言前用 `assert attr is not None`——放最后保证改前先由 `p.returncode == 0` 抛 AssertionError 红）断言三条件纯存量时返回 `status == "ok"` 且 `pre_existing_fails == post["fails"]`。改前 `p.returncode` 为 1 ⇒ 纯 AssertionError 红。
  - C2（普通测试，调用次数与 `--no-check`）：桩每次往 `calls_file` 写一行；非 `--no-check` 的 merge 断言调用增量 `after - before == 2`（改前只调 1 次 ⇒ 纯 AssertionError 红——可作 C2 的 Red First 断言！），`--no-check` 的 merge 断言增量 `after - before == 0`（改前即绿守恒，但 C2 函数整体因上一断言改前红）且输出 `已跳过合并后快检`、退出 0；`--dry-run` 增量 `== 0`。计数一律取调用前后差值。
  - C3（**`M436` 唯一声明函数**）`test_worktree_merge_mixed_preexisting_and_new_failures_only_reverts_for_new`（docstring 首字符 `M436：…`）：桩根据主树中两个 marker 文件存在与否分别产生行——`old-marker` 存在 ⇒ 加 `{"name": "old-door", "detail": "old err"}`；`new.txt`（分支合入文件）存在 ⇒ 加 `{"name": "new-door", "detail": "new err"}`。先在主树放 `old-marker` 并 commit（pre 已含 `old-door` FAIL），分支加 `new.txt` 后 `worktree merge`（真合并或 ff 均可，记录 `pre_head`）断言：
    - `p.returncode == 1`、`stdout` 含 `合并后快检：FAIL` 与 `撤销本次合并：git revert`，且 `old-door` 只出现在 `存量 FAIL` 行不重复出现在首段 `  FAIL ` 列表（用 `lines` 计数断言）；
    - `--json` 断言必须**新建独立 `tmp_path` / 独立夹具重演**同一 `old-marker` + `new.txt` 场景后只跑一次 `worktree merge --name a --json`（不得在同一已合并分支上重跑：第二次 `git merge` 为 `Already up to date`，pre/post 均含 old+new，`introduced_fails` 必为空集而假红）；解析 `pmc = payload["post_merge_check"]` 断言 `.get("introduced_fails") == [{"name": "new-door", "detail": "new err"}]`（**精确列表等值**）与 `.get("pre_existing_fails") == [{"name": "old-door", "detail": "old err"}]`（**精确列表等值**）；文本断言与 JSON 断言分两套夹具或同一测试内两套独立临时仓；
    - 同测试函数尾部用 `getattr(pmc_mod, "attribute_baseline", None)` 补两条纯函数断言（实现后真跑）：① `pre`/`post` 同为 `[F_old]` 但 `detail` 分别 `"exit=1"`/`"exit=2"` ⇒ `status == "FAIL"`、`introduced_fails == []`、`pre_existing_fails == [F_old]`，且 `render_text` 输出里含 `old-door` 的 `FAIL` 行**恰好 1 条**（A-M3 重叠回归）；② `post` 为 `status="FAIL"`, `fails=[]`, `detail="exit=2"`, `rows_parsed=True` 时 `status` 仍为 `"FAIL"`。
    改前 C3 在 `.get("introduced_fails") == [...]` 处因返回 `None` 触发**纯 AssertionError** 红（CLI 退出码在改前也是 1，但键断言必红）。
  - C4（普通守恒，docstring 不以任何 M 号开头）`test_worktree_merge_baseline_unavailable_or_timeout_keeps_fail_and_revert`：① 合并前桩退出 2 且打印非 JSON、合并后桩输出正常 JSON FAIL（可用桩检测环境标记文件实现 pre 非 JSON post JSON）⇒ 仍退出 1 且有 `git revert`（改前即绿守恒）；② pre 超时/`unavailable`、post FAIL：**改为进程内调用**（`mod = _wf_mod()`；`monkeypatch.setattr(pmc_mod, "run_check", fake_seq)` 后以 `argparse.Namespace(action="merge", name="a", path=None, json=True, dry_run=False, no_check=False)` 调 `mod.cmd_worktree(ns, root)` 并读 `capsys`，参照 `:777-794` 进程内调用式样；**`run()` 是子进程，进程内 monkeypatch 不生效**；若坚持走 `run()` 子进程则在桩脚本里读环境标记文件区分 pre/post，不用 monkeypatch。只 patch `run_check` 返回包装、不替换 `attribute_baseline` 本身 ⇒ 不触「测试替身掩盖门本体」同根）⇒ `attribute_baseline` 直调断言 `status == "FAIL"` 与 `revert_hint` 挂载逻辑保留。再含 1 条守恒断言：pre 绿、post 红 ⇒ 退出 1 且 `revert_hint.hint` 非空、`introduced_fails` 等于全部 post fails（改前即绿）。
  - C5（普通测试，更新既有 2 条恒红桩用例）：`test_worktree_merge_post_check_red_exits_gate_fail_with_revert_hint`（`:5806`）与 `test_worktree_merge_json_reports_post_check`（`:5821`）把桩改为「合入 `new.txt` 后才 FAIL」（用上面的 `fail_when_file` 桩写法，在 `worktree init` 前写好并 commit 保持主树干净）；**保留原函数名与 `:5807` docstring 首段 `M419` 声明不动**，原断言（`rc==1`、`合并后快检：FAIL`、`git revert -m 1`、`case=="ff"`/`"merge"`）全保留。另在 `test_worktree_merge_post_check_ok_and_no_check_skip` 或新普通测试里断言良性合并 `((payload.get("post_merge_check") or {}).get("revert_hint") or {}).get("hint") is None`。
  - C6（普通测试，归档提醒）拆两条（均先走公开命令入口跑 Red First）：
    - 主红钉用低成本 `archive --unit <已完成ID>`（`task.json` 最小字段参照既有 `:943-945`，`status="completed"`；夹具先 `_git_repo` 初始化并 commit 基线，在归档前把卡目录留在未跟踪状态或加入一个未跟踪文件 `notes.txt`）：跑 `run(root, "archive", "--unit", uid, "--json")` ⇒ `p.stdout` 直接 `json.loads`（带 `--unit` 避开 `:2144` 对非 completed 卡的 stdout `跳过` 打印），断言 `items = [i for i in payload["archived"] if i["id"] == uid]` 非空、`rem = items[0].get("git_add_reminder")` 为 dict 且 `rem.get("command") == f'git add -- "{rel_dir}"'`（`rel_dir` 为 `.atlas/tasks/archive/<YYYY-MM>/<uid>` posix 相对路径，不含盘符/`/` 绝对前缀）且 `notes.txt` 在 `rem.get("files")` 内（改前 `rem` 为 None ⇒ 纯 AssertionError 红）。文本模式同场景断言 stdout 含 `git add --` 提醒行。
    - 第二条测 `cmd_finish --json`（轻量链：`_git_repo` + `make_clean_project` + `_plan_and_dispatch`（`:3712`）+ `_write_pass_review`（`:698`）+ 提交代码与卡面使工作区干净、无 `_meta.json` ⇒ freshness SKIP；注意 `finish` 前卡文件已 commit 跟踪 ⇒ 归档迁移后 `delivery.json` 等新文件仍未跟踪 ⇒ `rem` 必非 None）：跑 `run(root, "finish", "--unit", uid, "--json")` 断言 rc==0、`json.loads(p.stdout)` 成功且 `(payload.get("archived") or {}).get("git_add_reminder")` 非 None 且 `p.stderr` 含 `WARN` 与 `git add --`；执行该 `command`（`git add`）后调用已实现的 `archive_index_reminder(root, rel_dir)`（此处用模块属性访问，放在行为断言之后）断言返回 `None`；非 git 目录直调返回 `None`（实现后细测）。

  **D（`tests/test_atlas_report.py`）**：
  - **隔离与执行 helper（必写，防污染源仓）**：本文件内小 helper `_run_main(mod, monkeypatch, capsys, tmp_path: Path, *argv: str, expect_system_exit: bool = False)`：内部固定把 `["prog", "--root", str(tmp_path), *argv]` 传给 `monkeypatch.setattr(sys, "argv", ...)`，调用 `mod.main()`；默认把 `SystemExit` 捕获并 `raise AssertionError(f"意外 SystemExit({e.code})")`（`expect_system_exit=True` 时返回捕获到的 `e.code`），返回 `(rc, out, err)`（**每次调用内部在返回前先 `out, err = capsys.readouterr()` 清缓冲**，杜绝多次 `main()` 混串 `JSONDecodeError: Extra data`）。所有用例 100% 经此 helper 或显式传 `--root str(tmp_path)`，**绝不落文件到源仓根 `product/`**（`repo_surface` 未登记 `product` 顶层目录）。离线文件定位用 `--json` 返回的 `payload["path"]` 或 `q = tmp_path / "product" / "atlas-reports"` 下 `set(q.glob("*.md"))` 前后差集，不假设目录内文件总数；`--dry-run` 断言用**独立净目录**（如 `dry_root = tmp_path / "dry"`，`_run_main(..., dry_root, "--dry-run", ...)` 后 `not (dry_root / "product" / "atlas-reports").exists()`）；若与 `--offline` 共用 `tmp_path` 则断言运行前后 `set(q.glob("*.md"))` 差集为空，不断言目录不存在。
  - D1（**`M437` 唯一声明函数**）`test_offline_and_dry_run_never_touch_credentials_or_network`（docstring 首字符 `M437：…`）：monkeypatch `mod.get_token` 为 `def fake_tok(): tok_spy.append(1); return None`、monkeypatch `mod.send_github_issue` 为 `def fake_send(*a, **k): send_spy.append(1); return "url"`（间谍只记录列表不抛错，防被 `except Exception` 吞掉）；① 跑 `--offline --title "含 --> 与引号\"长标题" --conflict "c" --kind bug --trigger user --json` ⇒ 断言 `rc == 0`、`tok_spy == []`、`send_spy == []`（M437 核心断言），从返回 `out` 的 `json.loads(out)` 拿 `path`，读首行用 `mod.read_offline_file(Path(p))`（放在 `rc == 0` 断言后用模块属性 `getattr` 调，或直接文本断言首行 meta JSON `json.loads(line[len: -len:])` 不依赖新函数也能测）断言 `meta["title"]` 为完整原标题、`meta["kind"] == "bug"`、`meta["trigger"] == "user"`、`delivery_status == "offline_pending"`；② 用新净目录 `dry_root = tmp_path / "dry"` 跑 `--dry-run`（helper 清缓冲）断言 `rc == 0`、`tok_spy == []`、`send_spy == []` 且 `not (dry_root / "product" / "atlas-reports").exists()`（改前 `--offline` 触发 argparse `SystemExit(2)` 被 helper 转成 **AssertionError 红**）。两个模式合在这一个函数里 ⇒ `M437` 只声明一次。
  - D2（**`M438` 唯一声明函数**）`test_default_delivery_offline_fallback_returns_exit_1`（docstring 首字符 `M438：…`；用 `@pytest.mark.parametrize("fail_mode", ["no_token", "http_error"])`——`parametrize` 同属一个 AST `FunctionDef`，`declared_pin_sites` 只记一次不撞重号）：`fail_mode == "no_token"` 时 monkeypatch `get_token` → `None`；`fail_mode == "http_error"` 时 `get_token` → `"tok"` 且 `send_github_issue` 抛 `RuntimeError("net down")`。各跑默认模式（文本或 `--json` 分别在两参数分支断言）：断言 `rc == 1`（M438 核心断言，改前返回 0 ⇒ **纯 AssertionError 红**）、离线文件已生成、stdout 含 `[OFFLINE-QUEUED]` 与「未上传云端」（`--json` 分支用返回的 `out` 直接 `json.loads`，断言 `payload["delivery"] == "local_offline"` 且 `offline_requested is False`）；随后在同一参数用例里跑显式 `--offline` 断言 `rc == 0` 且 `delivery == "local_offline"`、`offline_requested is True`。
  - D3（普通测试）`--sync-offline` 正常补传、防重、非默认 `kind`/`trigger` 与回写失败：
    - 先跑 `--offline --title <特殊原标题含 --> > --conflict <含四段标记的正文> --kind bug --trigger user --json` 落盘并读出 `path`；
    - monkeypatch `get_token` → `"tok"`、`send_github_issue` 为记录调用参数并返回 `"https://github.com/sunwenzhe-git/atlas/issues/9999"` 的桩：跑 `--sync-offline <path> --json` ⇒ 断言 `rc == 0`、`json.loads(out)` `delivery == "remote"` 且 `local_mark_synced is True`；发送参数 `title == <原标题>`（无双重 `[bug]` 前缀）、`kind == "bug"`、`body` 不含 `<!-- atlas-report:` 且含原 `body` 四段与「用户显式要求上报」；重读离线文件 meta 断言 `delivery_status == "synced"` 且 `issue_url` 匹配。
    - 紧接着再跑 `--sync-offline <path>` ⇒ 直接断言 `rc == 2`（实现里该分支 `return 2` 不抛 `SystemExit`）且发送桩调用次数仍为 1。
    - `--sync-offline` 无 token ⇒ `rc == 1`，文件 meta 仍 `offline_pending`；加 `--json` 再跑无 token 分支断言 `json.loads(out)["delivery"] == "error"`（每次用 helper 已自动清 `capsys`）。
    - 坏文件 / 无 meta 头 / `kind` 非法 / 只有首行无换行的文件：断言 `main` 经 helper 返回 `rc == 2`（不抛裸异常）。
    - 回写失败窗口（实现后补强）：monkeypatch `mod.mark_offline_synced` 抛 `OSError("disk full")`，`send_github_issue` 返回合法 URL ⇒ 断言 `send` 恰调 1 次、`rc == 0`、`json.loads(out)` `delivery == "remote"`、`local_mark_synced is False`、文件 meta 仍 `offline_pending`、stderr 含「勿」重发提示（`--json` 下 `out` 仍纯 JSON 可解析）。
  - D4（普通测试）参数错误与 `--json` 错误形态、meta 转义与 CRLF、权限保留：
    - 互斥 `--offline` + `--dry-run`、`--offline` + `--sync-offline`、非 sync 缺 `--title`、缺 `--conflict` ⇒ `pytest.raises(SystemExit)` 且 `.value.code == 2`（或 helper `expect_system_exit=True` 断言返回 2；缺参守恒改前即绿）。
    - meta 标题含 `-->`、`<script>`、换行、双引号、超 40 字中文时，`read_offline_file` 读回 `meta["title"]` 与 `body` 逐字等于原值，且首行除 `META_PREFIX`/`META_SUFFIX` 外不含 `<` 或 `>`；把离线文件首行换行改为 `\r\n` 后 `read_offline_file` 仍能解析（CRLF 兼容）；`--sync-offline` 回写后文件权限（POSIX 下 `stat.S_IMODE`）不变（非 POSIX 跳过权限断言：**不**裸写 `os.name` / `sys.platform` / `pytest.mark.skipif`（`tests/test_platform_skips.py:142-150` AST 禁用裸平台条件），改为 `from _platform import is_posix` 写 `if is_posix(): assert stat.S_IMODE(path.stat().st_mode) == expected_mode`；不产生 skip 声明，`platform_skips.json` `entries` 零改动）。
  - D5（普通测试）`get_token` 环境参数：monkeypatch 清空三个 token 环境变量，`monkeypatch.setattr(mod.subprocess, "run", fake_run)` 其中 `def fake_run(*args, **kwargs): captured.update(kwargs); return subprocess.CompletedProcess(args[0], 0, stdout="password=ghp_fake123\n", stderr="")`（**必须 `*args, **kwargs` 接住全部关键字参数**，防 `TypeError` 被 `get_token` 内 `except Exception` 吞掉）⇒ 断言 `get_token()` 返回 `"ghp_fake123"` 且 `(captured.get("env") or {}).get("GIT_TERMINAL_PROMPT") == "0"`（改前 `env` 为 None ⇒ `(None or {}).get(...)` 为 None ⇒ **纯 AssertionError 红**）。另测 `--help` 既有测试保持绿（新 help 文案无 `--context`）。
  - 更新既有 `test_offline_reports_keep_distinct_bodies_on_same_second`：`text = path.read_text(encoding="utf-8")`，`first, _, rest = text.partition("\n")`，断言 `first.startswith(mod.META_PREFIX)`、`json.loads(first[len(mod.META_PREFIX):-len(mod.META_SUFFIX)])["title"] == titles[i]`（或按调用顺序核对 meta `title` 集合与 `rest` 集合一一对应——`pool.map` 保序，`files` 顺序与 `titles` 一致，故逐个对应断言成立）且 `rest == str(i)`（保留 #146 并发不覆盖原意）。

  **M 钉固定变异定义表（M434–M438，每号只在指定 1 个测试函数 docstring 首段声明一次）**：

  | 编号 | 唯一声明测试函数（所在文件） | 变异注入（多行上下文锚先 `assert src.count(anchor) == 1`） | 预期红断言与红集 |
  |---|---|---|---|
  | **M434** | `test_staged_dispatch_lists_all_staged_candidates_for_selection`（`tests/test_atlas_review.py`） | `write_review_request` round 1 暂存候选循环行：将带上下文的 `for p in (scope_candidates or []):`（或落刀实际生成的唯一列表生成行，连同前后行组多行锚）替换为 `for p in []:`（列表行全部不生成） | M434 函数在 `assert "`server/b.py`" in scope_sec` 抛 `AssertionError`（红集恰 = 该 1 节点） |
  | **M435** | `test_worktree_merge_pre_existing_failures_exit_zero_without_revert`（`tests/test_atlas_workflow.py`） | `attribute_baseline` 纯存量抑制条件 `if post_fails and not introduced and post.get("detail") == pre.get("detail"):` 改为 `if False and post_fails and not introduced and post.get("detail") == pre.get("detail"):` | M435 函数断言 `p.returncode == 0` 抛 `AssertionError`（红集恰 = 该 1 节点） |
  | **M436** | `test_worktree_merge_mixed_preexisting_and_new_failures_only_reverts_for_new`（`tests/test_atlas_workflow.py`） | `attribute_baseline` 的 `introduced` 列表推导赋值行（带前后行上下文锚）替换为 `introduced = list(post_fails)` | M436 函数断言 `.get("introduced_fails") == [{"name": "new-door", "detail": "new err"}]` 精确等值失败抛 `AssertionError`（红集恰 = 该 1 节点；守恒用例 C4 的 docstring 不以 `M436` 开头故不混入声明） |
  | **M437** | `test_offline_and_dry_run_never_touch_credentials_or_network`（`tests/test_atlas_report.py`） | `main()` 的 `if args.offline:` 独立分支条件改为 `if False:`（带前后行上下文锚确保 `count == 1`） | M437 函数断言 `tok_spy == []`（`--offline` 落入默认分支调了 `get_token` ⇒ `tok_spy == [1]`）抛 `AssertionError`（红集恰 = 该 1 节点） |
  | **M438** | `test_default_delivery_offline_fallback_returns_exit_1`（`tests/test_atlas_report.py`） | 默认路径降级落盘打印之后的 `return 1` 改为 `return 0`（带上行 `save_offline`/输出上下文锚确保 `count == 1`） | M438 函数断言 `rc == 1` 抛 `AssertionError`（`parametrize` 2 个节点同属该 1 个 `FunctionDef`，红集 = 该函数全部参数节点） |

  - **四段变异协议执行法（`shared/global-rules.md` §6 硬条）**：不裸调 `scripts/mutation_proof.py` CLI（其 `main()` 无参数、`proof()` 不查唯一命中/AssertionError 且无 `try/finally`，B-m4 实读确认）。改为写一个 `/tmp/run_m434_m438.py` 驱动脚本（**不入库**，跑完留输出文本摘录进 RFC §7.2 后删临时脚本）：每枚变异先在内存读目标文件 `raw`（记 `sha256_before`），构造带唯一上下文的 `old` 子串并 `assert raw.count(old) == 1`，再 `try: 写入变异字节; 删目标模块对应 __pycache__/*.pyc; 以 PYTHONDONTWRITEBYTECODE=1 子进程跑 pytest（用 uv Python 3.12 环境，-k 指定精确测试节点）` → 断言 `rc_red != 0`、合并输出含 `AssertionError`、不含 `ImportError`/`SyntaxError`/`ERROR collecting`，且 pytest 报告失败节点集与预期红集完全一致；`finally` **无条件把 `raw` 原字节写回目标文件并 `assert sha256(读回字节) == sha256_before`**（②③ 字节逐字还原机器保证）。还原后清 `.pyc` 再跑一次目标测试确认 GREEN。基线先跑 GREEN（①），三段按 ①→②（含 `mutated_bytes != raw` 断言）→③→④ 串行执行并记录输出。
- [ ] **三层联动**：改完测试与代码先跑 `uv run --offline --no-project --python 3.12 --with pytest python3 scripts/sync_artifacts.py`，再跑三件套 `pytest tests/test_platform_skips.py tests/test_map_anchors.py tests/test_canonical_consistency.py -q` 与 `tests/test_gate_registry.py`。`gates.md` 行数保持 220、地图对 `gates.md` 的 `:3-9`/`:57` 行锚不受影响（B 路已核）。
- [ ] **installer golden（正式口径 = 默认 `bash install.sh`，绝不加 `--installer`）**：
  - 主会话已实核 `cf01e57`（`RFC-20261229-01` golden）把 `c477d53` 误录的 `["python", "<PKG>/install.py"]` 纠正回提交态统一的 **`["bash", "<PKG>/install.sh"]`**，提交说明写明「临时 worktree 里裸 `harness.py --record`；重录后裸 `--check` 8/8 PASS」。A-m6/B-m7 里关于加 `--installer install.py` 的建议会把 8 个 JSON 的 `"installer"` 字段从 bash 翻成 python 造成噪声——**本批不采 `--installer` 参数，统一跑裸 `--record` / `--check` / `--check-behavior`**。
  - 解释器要求：`harness.py` 把 `ATLAS_PYTHON` 钉为 `sys.executable`（靠 `normalize_text` 把临时解释器路径归一成 `<PYTHON>` 保证确定性），因此必须用 **`uv run --offline --no-project --python 3.12 --with pytest python3 proposals/RFC-20261103-04-installer-golden/harness.py ...`**（B 与主会话共同实测：不带 `--with pytest` 时 `uv run --no-project --python 3.12 python3` 会落回系统 `/usr/bin/python3` 3.9.6 导致 `install.sh` 报低于 3.10 退出 2；带了 `--with pytest` 才是真 Python `3.12.16`）。
  - 基线状态：`95f7e1a` 原有 `guard-untracked` 摘要戳欠账已由本批**前置独立提交 `5d5d412`** 清偿完毕，当前 `main`（`5d5d412`）裸 `--check` 已实测 **8/8 PASS（rc=0）**——基线干净，本批 golden 增量不夹带欠账。
  - 本批 golden 增量录制顺序（按 `skills/atlas-issue-fix` §4）：完成步骤 3 人工审批并落**本批实现/契约/测试/文档提交**后 → 在该提交上建干净临时 detached worktree（不在临时树再改文件）→ 跑 `harness.py --record`（裸参数）→ 核 `git diff --stat` 只动预期场景 JSON，逐场景核对：`--check-behavior` 对**录制前旧 golden** 的结果（在临时 worktree 里 `--record` 前先跑一次 `--check-behavior` 留基线行为对照）仅有预期的文案/帮助文本行差异或 0 差异，无退出码意外差异；payload `tree` 差异只来自本批包文件哈希（`agent-pointer.md`、`independent-review.md`、`global-rules.md`、`gates.md`、`_support/*`、`scripts/*` 等）与派生 `.atlas/MANIFEST.json` / `VERSION` 摘要行 ⇒ 把变更的 `.json` 拷回主仓工作树并 `git add` 仅这些 golden 文件作**第二批独立 `chore(installer)` 提交** → 在主仓跑裸 `harness.py --check` 确认 8/8 PASS（rc=0）→ 清理自建临时 worktree（不碰他人 worktree）。
- [ ] **步骤 3 人工审批与步骤 4 A 档（见 §4.6）**：严格在步骤 7 本批实现提交前完成负责人亲测复核确认与可逆性确认。

## 4. 验证与测试结果 (Verification)

落刀批填写。命令以源仓 `AGENTS.md` 为单源（`uv run` 跑 `python3 scripts/...` 或 pytest 一律带 `--with pytest` 确保真用 Python 3.12）：

```bash
# 切片期目标子集（示例）
uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/test_atlas_report.py tests/test_atlas_review.py -q
# 三层联动与三件套
uv run --offline --no-project --python 3.12 --with pytest python3 scripts/sync_artifacts.py
uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/test_platform_skips.py tests/test_map_anchors.py tests/test_canonical_consistency.py tests/test_gate_registry.py -q
# 改测试后必带 ATLAS_TEST_ENV 全量
ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q
# 门自检与装配面
python3 scripts/atlas_check.py --fast
python3 tests/test_install_selfcheck.py
rm -rf /tmp/probe && mkdir -p /tmp/probe && bash install.sh --target /tmp/probe --force
# 收口派生、清账、changelog shadow（--diff-base 写实际基线提交 sha，不用尖括号占位防 shell 重定向）
python3 scripts/closeout_derive.py --diff-base 5d5d412
python3 scripts/atlas_defer.py report
python3 scripts/changelog_guard.py
```

### 4.5 留出验证（DR1/D156 触发核对）

- **触发 (a)（引子族锚 / ≥3 独立审查重复 finding 同一运行弱点）：判不适用（不触发）**。§1 未引 `bugs.md` 任何同根归纳作引子族锚；r1 双评 findings 是针对提案文本/测试规格的评审意见，不是同一运行弱点在真实运行中 ≥3 次复发。逐子案对 `bugs.md:46` 族根因（「校验器可执行性判据被文本形态/措辞满足而放行坏产物，门看着绿东西用不了」，且 `bugs.md:46` 自标首批与复见案已全部出库）核对：A 不放宽门（少选仍 `scope_stale` FAIL，方向是实审更全而非放行）；B 修启发式误认领（多认 AC 强加验收负担，非放行坏产物），且非校验器可执行性门；C 修 fail-closed 误咬归因且基线不可信一律仍红；D 修上报工具自身的投递结果表达并把默认假成功从 `0` 收紧为 `1`（减少假成功而非放行坏产物）——D 亦不贴 `:46`。
- **触发 (b)（改动路径命中 DR4 段级锚路径族）：计划面核对判不适用（不触发）**；`bugs.md` 实况为 **5 个含同根归纳的段、共 8 条 `- 同根归纳` 行**（行号 `9,10,16,17,19,30,37,46`；`## 图谱通道` 段无归纳行），逐条「锚 → 路径族」映射如下（B 路独立核对表采纳）：

  | 段（行号） | 归纳行 | 子族根因路径族 | 本批 §3 计划改动面对照结论 |
  |---|---|---|---|
  | structure 事实抽取（`:7`） | `:9` 形态缺口骗过既有闸 | `adapters/`、结构抽取/渲染、`refresh_structure` | 不覆盖：不改适配器与结构抽取渲染 |
  | structure 事实抽取（`:7`） | `:10` 测试替身掩盖真实形态 | 门/守卫本体在测试里被整体 monkeypatch 替换导致真实入口未验证 | 不覆盖：C 用桩 `atlas_check.py` 只控制外部检查输出，M435/C1 走真 `worktree merge` CLI 子进程端到端链且 `attribute_baseline` 本体不打桩；D 只在网络/凭据外部边界打桩，`main`/`save_offline`/`read_offline_file` 真跑并实读落盘文件断言。落刀不新增把 `attribute_baseline`/`_ac_claim_skips` 本体 patch 掉测外层命令的假用例 |
  | E2E（`:13`） | `:16` 契约与生成器不同步 | `rings/e2e/`、`gen_e2e_scripts.py`、`validate_e2e_*` | 不覆盖：不触 E2E 契约/生成器 |
  | E2E（`:13`） | `:17` 节拍类门槛 | E2E 动作时序/探针 | 不覆盖：无 E2E 时序改动 |
  | E2E（`:13`） | `:19` 默认值与真实条件不符 | 生成链默认值与运行环境判据 | 不覆盖：不改生成链默认值 |
  | 执行层回收（`:28`） | `:30` 裸 `subprocess.run(timeout=)` 只杀直接子进程 | `proc_group`、门/校验执行器超时进程组回收调用点 | 不覆盖：`run_check` 已走 `proc_group.run_with_group_kill` 且本批不改调用方式；`archive_index_reminder` 只跑只读 `git ls-files`/`git diff --no-ext-diff` 短命令（无写树孙进程、15s 超时纯本地读） |
  | 安装与装配（`:34`） | `:37` 装配残留物与守卫语义未分层 / 发版口径 | `install.sh`、`install.py`、adopt/update 守卫、发版脚本 | 不覆盖：不改安装器/守卫/发版脚本；golden 重录只是同步载荷摘要 |
  | 自感知上报（`:44`） | `:46` 判据被形态满足（门假绿） | 可执行性判据被文本形态满足而放行坏产物的校验器判据子族（非 `atlas report` CLI 协议本身） | 不覆盖（异根）：C 改合并后快检归因（fail-closed 误咬）非放行坏实现；D 改 `atlas report` 投递协议且把假成功收紧为 1，不因文件落在同名段标题下就字面算同根 |
  | 图谱通道（`:40`） | 无归纳行 | 已退役 | 不适用 |

- **计划改动面 `closeout_derive` 预核**（B 路沙箱 22 文件实测，正式原始输出落刀批在 §7 贴真实 `git diff --name-only` 与运行输出）：派生步骤命中 `1, 2, 3（人工）, 5（人工）, 7（人工）, 13（人工）`；`closeout_derive` 输出步骤与前缀告警、本身不含 DR4 路径族表；其 `[WARN] atlas 自有面文件未命中任何触发行：patches/project-wiring/agent-pointer.md` 是 `gates.md:62` 已声明告警宇宙的既定表现，非阻断，不为消它改触发表。
- **落刀后独立复核条款（不可省）**：落刀后由 **fresh-context 代码审查者**（c 路）按 `shared/independent-review.md:189` 用真实 `git diff --name-only` 与 `python3 scripts/closeout_derive.py --diff-base <实现基线sha>` **重跑并粘贴原始输出**（含 D242 宣称 sweep 核对），独立给出触发 (a)/(b) 结论；若维持不触发 ⇒ 不写 `bugs.md`、不挂 D156 观察行；若改判触发 ⇒ 按 `gates.md` §2.5 走三态（留出案由该独立审查者构造并当场重放、不由作者自证，未满足留出独立性三条则如实判 `单案修复（无留出集）` 并按上文规则挂 QUEUE 观察行与 `bugs.md` 无日期/状态/`#NN` 指针行）。

### 4.6 收口步骤 3 人工审批（不可 agent 代签）与步骤 4 A 档、判据类审查要求

1. **风险定档与「永远人工路径」**：本批改 `shared/*.md`（`global-rules.md`、`independent-review.md`、`gates.md`、`single-source.md`）与 `rings/facts/reference.md` ⇒ 命中 `shared/closeout.md:89` **永远人工路径第 5 条**（「无论任务类型为何，严禁 Agent 自动代勾放行，必须由人工……亲测复核」；`closeout.md:90` Agent 审查 `status=PASS` 永远不算人工审批名额）；同时改认领/快检归因判据与契约属**高风险**档（单人维护团队降级 = **1 位人工 + 独立 fresh-context 审查者复核**）。维护者本次拍板与「4个问题修一下」授权满足的是 `global-rules.md` §7 确认门，**不替代** `closeout.md` 步骤 3 的负责人亲测复核与人工名额。
2. **执行顺序（严格按 `closeout.md` 触发表 `3 → 1` 与 `1 → 2 → 5 → 7`）**：
   - 先完成：Red First 切片实现到绿 → 三层联动与三件套 → M434–M438 四段对拍 → `ATLAS_TEST_ENV=macos` 全量、`atlas_check --fast`、selfcheck、空目录探针 → c 路 fresh-context **落刀后独立代码审查**（处理 findings 至通过/修后通过）→ 步骤 1 门自检逐行读（此时未提交本批实现，diff 在工作树中，`closeout_derive` 可正常派生）。
   - **随后、步骤 7 本批实现 `git commit` 之前**：把「步骤 3 人工审批包」（变更摘要、可复跑验证命令清单与实测结果、c 路独立审查结论、可逆性说明）呈交维护者（负责人），请其在真实终端亲测复核确认放行并确认可逆性；**未获负责人明确亲测确认前，不做本批实现 commit、不宣称步骤 3 完成、不推送**。（若负责人明确选择按 `RFC-20261229-01` 先例委托在 `atlas-playground` 真跑复核，则如实记录委托原话并标「维护者委托复核，非人工亲测」——绝不把 agent 自跑伪写为人工亲测。）
   - 负责人确认的可逆性：本批无数据迁移/schema 变更、不改写用户产物，可用 `git revert <实现sha>` 回退；须注意回退实现后**重录的 golden 若不回退会与本包摘要不一致**，故撤销步骤 = `git revert <golden提交sha> <实现sha>`（逆序 revert 本批实现与 golden 两笔）并在实现提交说明里写明可逆性与回退范围。
   - 负责人亲测确认方式、原话/时间、可逆性说明记入 §7；若批次已因例外先行本地 commit，必须在 §7 如实标注时序偏差并在推送前取得负责人追认（本批默认严格先批后 commit）。
3. **步骤 4 A 档七检查点自查**：在 §7 逐条填写（① 复现路径：`/tmp` 真装配仓端到端输出与 §1 命令；② Red First：逐切片红集节点与 `AssertionError` 输出摘录（区分标注改前即绿的守恒测试，绝不把守恒伪写为 Red First）；③ 最小 diff：逐文件说明与本 RFC §3 对应；④ 边界值：D 的标题含 `-->`/换行/CRLF/无尾换行/非法 `kind`/`OSError` 回写失败，C 的空 `fails`/基线超时/非 JSON/`detail` 变/`detail` 不变而 exit 变、路径含空格中文，B 的多 AC 窗口与动词剥离；⑤ 状态转换：`--sync-offline` 的 `offline_pending → synced` 与回写失败保持 `offline_pending`、合并后快检各状态；⑥ 回归范围：§5 表与既有 14 条 post_merge/worktree、28 条窗口、2 条 WARN 措辞钉、3 文件全部测试；⑦ 闭环证据：红转绿日志 + 四段对拍 sha256 还原记录 + 全量测试与门输出 + issue 锚）。
4. **c 路判据类审查两必填字段**（`shared/independent-review.md:239-242`）：因 diff 改 `_ac_claim_skips`/`attribute_baseline` 判据与 `gates.md` 判据行，派 c 路代码审查时明确要求报告附 **`真实样本@commit`**（指名仓内真实提交/已落盘真实复现样本路径与哈希，不用审查者现造夹具充真实样本）与 **`应判不中的反例`**（必须判通过/放过的输入，如 B 的正认领句、C 的基线不可信仍 FAIL 与非零新增失败、D 的显式 `--offline` 退出 0 与 `--sync-offline` 成功），缺一按契约不得判通过。

## 5. 与既有裁决的关系（DR1 核对：不推翻门判据裁决，仅 C-2 按拍板收窄合并后快检归因触发面）

| 既有裁决 / 旧行号 | 处置与 DR1 依据（旧行号 + 新证据） |
|---|---|
| **D240 ③**（`DESIGN.md:708` ③「明确不做：按卡隔离门禁作用域（`RFC-20261221-01` §2.1 硬边界 1 维持，真并行走 worktree）」）与 `RFC-20261229-01:133`、`:43`「A、B 都暂存，审查只覆盖 A ⇒ scope_stale 是预期行为」 | **维持，不推翻**。A 不动新鲜度门与 `_scope_matches` 判据；补的是 `RFC-20261229-01` 未查到的**派工单引导漏选**断点（`review-request.md` 把 `server/b.py` 标「疑似超出任务卡 paths」且不规定 `selected` 内容，实测导致 `review.json` PASS 而 `verify`/`finish` 自身判 `scope_stale`）。本批正面实测：实审覆盖暂存全集后 `verify → finish` 全通，证明在 D240 模型内闭环 |
| **D214**（`DESIGN.md:680` ②③：半暂存恒 FAIL、未申报 FAIL、整体不降 WARN；#78 关闭回执） | **维持，不推翻**。新鲜度门判据一字不改；`agent-pointer.md:19` 把「未暂存他卡代码会撞新鲜度门、交错期改已暂存文件会撞陈旧锚」写进前提 |
| `shared/independent-review.md:223`（收口前不提交实现，`verify → finish → commit`）与 D240 ③ | **维持并写明**：明确否定「两卡写完先逐卡 commit 再 finish」的说法；同树不 commit 之外的替代路径写为 worktree 或严格串行（`finish` 后再 commit） |
| `shared/independent-review.md:214`（session N = `selected[]` 自报）与 `:203`（少审由 finish `scope_stale` 兜底） | **维持**。不新增「selected ⊇ 候选」机器门，只在 §10.1 新增 `--staged 应审口径` 规则句并接入派工单/背景与契约单源抽取；漏选仍由既有 `scope_stale` fail-closed 兜底 |
| **D-2 AC 认领规则**（D240 ② 与 `rings/facts/reference.md:541`：分句窗口 + 先剥离不变短语再查动词 + `skipped_acs` + WARN + 常量单源） | **延续并扩词表/有界正则**：判定公式、窗口边界、`AC_CLAIM_VERBS`、代码常量单源、`skipped_acs` + stderr WARN 全部不变；只让「回归基准 / 不受本次修改影响」这类参照与否定句命中剥离端，既有 28 例探针全部回归守恒 |
| **D-1 域归属**（D240 ②：`affected_domains` 机器行优先 / 键空 `[]` / 键缺反查 `<slug>-facts.md` 建议值）与 `reference.md:568`（`primary_domain` 只能由 `affected_domains` 推导） | **维持**。不采 #158 的「优先用 `primary_domain`」；短 slug 问题属 beta.10 前实例，已由 D-1 修复 |
| **D241**（`DESIGN.md:709` ②③ 与 `RFC-20261229-02:145,170,180`：`prd.md` 的 `card_untracked` 保留不改、不自动 `git add` 卡面、`none` 三字段与 Confirmed 证据门不改）与 **D228**（`DESIGN.md:695` Confirmed 证据门立即要求） | **全部维持，不推翻**。`validators/validate_task_card.py` 零改动；C-1 不自动 `git add`，只在归档后给出显式 `git add` 命令提醒；存量 `pending`/`none` 红在合并后快检里靠 C-2 正确归因（不再误导 `git revert`）而不降门 |
| **`RFC-20261111-03` C 批**（`proposals/RFC-20261111-03` `:1368,1398`：成员卡必须入 git 索引，CI clone 依赖） | **维持**（见上，不降级 `card_untracked`） |
| **DR1 部分收窄一处——`RFC-20261227-01` 件 1 退出码与撤销提示触发面**：旧行号 = `proposals/RFC-20261227-01:80-82,98-99`（「合并成功但快检有 FAIL ⇒ `EXIT_GATE_FAIL`（1）」「快检有 FAIL ⇒ `status="FAIL"` + `revert_hint`」）、`patches/project-wiring/agent-pointer.md:21`（「`merge` 自带 `atlas_check --fast`，红 ⇒ 退出 1 并给撤销提示」）、`docs/guide/quick-start.md:149`（「`merge` 合完自动跑 `atlas check --fast`，红时当场出声并给出撤销提示」）与 `_support/post_merge_check.py:24,141-154` | **部分收窄（DR1 旧行号 + 新证据齐备 + 维护者已拍板）**。新证据：① 真装配仓 `/tmp/atlas-clean-159` 实测合并前已存在的 `card_untracked`（detail `D`）与合并 commit `d72536f0` 零文件重叠，merge 后给 `git revert -m 1 d72536f0…` 且 rc=1，**执行该 revert（rc=0）后 `validate_task_card` FAIL detail 逐字节仍为 `D`**（撤销药方完全不能消除失败）；② 另一实测在保留 `finish` 后索引暂存态时，按提示执行 `git revert` 直接 exit 128 `your local changes would be overwritten by revert`；③ D241 已因同类「`card_pointer_missing` 非合并引入却建议 `git revert`」收窄过 `validate_task_card` 源头，本批从 `post_merge_check` 归因层补齐所有校验器通用的存量失败边界。收窄仅限「pre/post 快检签名与退出 `detail` 完全一致、无任何新增或变化的 FAIL 行」；基线不可信/超时/`--no-check` 与非零 `post` 无 `fails` 行仍 fail-closed 按原行为处理；`worktree merge` 退出码只用 0/1 不新增数字 |
| **`shared/global-rules.md` §15 自动上云与文档化凭据链**（`global-rules.md:144-146`；`docs/innovations/self-reporting.md:74` 明列 `git credential` 探测） | **保留默认凭据链，不采 #160 的「git credential 默认改 opt-in」**：若默认禁 `git credential fill`，无环境 `GH_TOKEN` 的采纳仓模型自动上报会全部落本地队列而永远进不了云端设计池（直接破坏 §15「全 user 即自动路径没在工作」的上游目标）。改为给「不想公开/先离线」意图提供硬保证 `--offline`（绝不读凭据不联网）+ `--dry-run`，并把默认路径「未上云仅落本地」的退出码从 `0` 收窄改为 `1`（消除退出码歧义；已核实全仓无脚本解析 `atlas report` 离线退出码，仅模型调用）。退出码仍 0/1/2 闭集（`2` 与 argparse / 既有 `LayoutError return 2` 同源），不采 issue 的 `10`（避开 `_support/workflow_causes.py:31`「4–129 不分配」惯例）。`atlas report` 首次在默认降级分支使用 `1`（独立 CLI 原用 0/2），不引入 0/1/2 外数字；§15 措辞与 `atlas report` 默认离线退出码变更已获维护者本次选项拍板确认 |

---

## 6. 双评合流单（r1 → r2 处置）

### 6.1 r1 双评结果与冻结信息

- **r1 冻结正文 SHA-256 前 16 位**：`b8a52b2a2376d975`（全值 `b8a52b2a2376d975596d79f6b25368a698828576e3df5c037d3c71f5d62de0e0`，A/B 两路开始与结束两次核对均一致；评审期间 RFC 正文未改）。
- **基线**：`95f7e1a`（A/B 评审全程只读，仓库 `git status` 前后一致）。
- **A 路结论**：**修后通过**（0 Critical/Blocker，6 Major `A-M1`–`A-M6`，7 Minor `A-m1`–`A-m7`）→ `proposals/REVIEW-20261230-01-a-issues-157-160-pipeline-fixes.md`。
- **B 路结论**：**修后通过**（2 Critical `B-C1`/`B-C2`，7 Major `B-M1`–`B-M7`，9 Minor `B-m1`–`B-m9`）→ `proposals/REVIEW-20261230-01-b-issues-157-160-pipeline-fixes.md`。
- **合流规则**：四分法处置；两路独立双命中合并计数、取更严或更精确表述；A/B 单路证据充分者直接采纳并实核。r1 共 31 条原始 findings（去重收敛为 21 组），无「判断面驳回不改」争议项（除下表说明的两处措辞/回写退出码合流取舍，均给出两路共同可满足方案）。主会话在 r1 → r2 期间对两路报告中的事实断言又做了一次独立复核，**新发现两路共有的一处工具链事实误判**（golden installer 参数），已在 §6.3 单列纠正并先清偿了真实基线欠账。

### 6.2 r1 findings 处置表

| Finding（同组双命中并列） | 级别 | 处置 | 落点与关键修法 |
|---|---|---|---|
| A-M2 / B-C1 WARN 文案丢连续子串 `不变声明`（`:1242`/`:1405`） | Major / Critical | **必修·采纳**（两路双命中） | 统一改为 `不变声明/参照声明`（取 A 保子串方向 + B 的名词对称词面；两路建议的 `不变声明/参照否定` 与 `不变声明/参照声明` 均含连续 `不变声明`，选后者，两路原断言都能过——r2 复评请 A 确认此词面变体无碍）。§2.1 B.2、§2.3 同步更正原「已 grep 无断言」误述为明确引用 `:1242`、`:1405` |
| B-C2 B 测试用未知 `AC-ITEM-001` 喂 `_plan_with_body` 致假绿 + 测试名不存在 + 恒真断言 | Critical | **必修·采纳** | 拆纯函数参数表（`candidates=["AC-ITEM-001","AC-ITEM-002"]` 调既有 `_ac_claim_skips`）与端到端 `_plan_with_body`（用夹具真实已知的 `AC-AAA-001`/`AC-HOME-001`）；更正常量测试名为 `test_ac_claim_closed_sets_are_code_constants`；删单卡恒真 WARN 断言 |
| A-M1 round ≥ 2 `## 审查范围` 全列候选含继承条目且「下文」指反，致 `selected`/`completed` M≠N WARN | Major | **必修·采纳** | round 1 列全部候选且写全进 `selected[]`/`completed[]`；round ≥ 2 不列含继承的全集，指向**上文**「本轮必审」并明写继承条目**不要**写进 `selected[]`/`completed[]`；契约 bullet 正文同步写清两轮差异 |
| A-M3 `attribute_baseline` else 分支 `introduced or post_fails` 自塞存量行重叠 + `render_text` 循环列表不明 + 空 `fails` 不显原因 | Major | **必修·采纳** | else 固定 `introduced_fails = list(introduced)` 不 `or`；`render_text` 用 `"introduced_fails" in result` 判键（不用 `or`）遍历 `fail_rows`，存量只进 `存量 FAIL` 段不重复；`not fail_rows` 时也输出 `快检详情：{detail}` |
| A-M4 / B-M2③ POST 成功后 `mark_offline_synced` 回写失败窗口处理 | Major | **必修·采纳（合流取 A 的退出码方案 + B 的强警示）** | `send_github_issue` 与 `mark_offline_synced` 分两段独立 `try`：发送异常返回 `1` 不改文件（可安全重试）；POST 已成功但回写 `OSError` ⇒ 返回 **`0`** 且 `delivery="remote"`、附 `local_mark_synced=False` 与 stderr/stdout 双侧「**请勿重发**、给 `issue_url`、手工标 synced 指引」。**合流理由（单列请 B r2 复核确认）**：B 建议回写失败返回 `1` 虽有警示文字，但只看退出码判断「未上云需重试」的自动调用方会重发；而 A 的 `rc=0` 严格匹配我们自定不变式「`0` = 已上云」和 `delivery="remote"`，从机器层根绝重复投递。回写失败场景已加专门测试钉 |
| A-M5 / B-M2② `save_offline` 漏传 `kind`/`trigger` 与模式前预组 `body` | Major | **必修·采纳** | 两处 `save_offline` 明写 `kind=args.kind, trigger=args.trigger`；`format_markdown` 只在 dry-run/offline/默认分支内计算，`--sync-offline` 不调用；D3 测试改用 `--kind bug --trigger user` 断言 meta 与补传 `kind` |
| B-M2① `read_offline_file` 漏校验 `kind` 与错误退出方式冲突（`return 2` vs `parser.error`） | Major | **必修·采纳** | `read_offline_file` 校验 `title`/`kind`/`delivery_status` 非空字符串、`kind in KINDS`、`delivery_status ∈ {offline_pending, synced}`；`parser.error` 仅用于参数互斥与非 sync 缺参，文件格式/重复同步/落盘错误一律 `return 2` |
| A-M6（4 组）Red First 非 AssertionError 红/实现后假红风险 | Major | **必修·采纳** | A3 硬编码子串断言 + 实现后补单源断言；A5 用安全文本解析不抛 IndexError、夹具不落缺 `requirement_root` 的 `task.json`（改用 `test_atlas_review.py:801-831` 型现成夹具）、直调 `write_review_request` 先 `mkdir`；C 测试统一 `arch.get("git_add_reminder")` / `archived` list 元素 `item.get(...)`（删除错误的顶层 `archive_index_reminder` 键）；`--json` 断言只在 `finish --json` 与带 `--unit` 的 `archive --json` 上做；`cmd_archive` 不断言 stderr WARN；D 每次 `main()` 后经 helper 立即 `capsys.readouterr()` 清缓冲；A3 对新增 `staged=` 关键字参数用 `try/except TypeError` 转 AssertionError |
| B-M1 D 测试未隔离 `--root <tmp_path>`（污染源仓顶层 `product/`） | Major | **必修·采纳** | 强制统一 `_run_main` helper 固定拼 `--root <tmp_path>` 并逐次清 `capsys`；文件用 `--json` 返回 `path` 或目录前后差集定位；`--dry-run` 断言 `atlas-reports` 目录不存在 |
| B-M3 / A-m4 `reference.md:541` 替换残留「两闭集」括号、漏 `AC_CLAIM_VERBS`；19 项笔误 | Major / Minor | **必修·采纳** | 改为整段一次替换原括号句（三个常量 `AC_INVARIANT_PHRASES`/`AC_INVARIANT_EXTRA_PATTERNS`/`AC_CLAIM_VERBS` 写全，不另加第二处括号），保持 630 行；全文 `20` 改 `19` |
| B-M4 步骤 3 人工审批与「永远人工路径」、步骤 4 A 档、判据类两必填字段缺失 | Major | **必修·采纳** | 新增 §4.6 专节并改 §7 计划：明确 `shared/*.md` 与 `reference.md` 命中永远人工路径第 5 条、高风险档；严格按 `3 → 1 → 2 → 5 → 7` 在实现 `git commit` **之前**取得负责人亲测确认与可逆性确认（c 路独立审查另作高风险复核席，不替代人工亲测）；撤销步骤写明逆序 revert golden + 实现两笔；步骤 4 A 档七检查点在 §7 自查；c 路派工强制附 `真实样本@commit` 与 `应判不中的反例` |
| B-M5 `VETO_WORDS` 登记缺失 + 漏改 `self-reporting.md:34` 与 `atlas_workflow.py:25`（B 笔误写 24，主会话核实为 25） | Major | **必修·采纳** | 按 B 沙箱已验通过的 4 词（`红时当场出声并给出撤销提示`、`静默上报`、`已沉淀现场`、`红 ⇒ 退出 1 并给撤销提示`）加入 `VETO_WORDS`（只改常量不加 `def test_`）；同步改 `global-rules.md:144-145`、`quick-start.md:149`、`self-reporting.md:34`、`atlas_workflow.py:25` 与 `:2604` help，避免撞 `docs/guide/changelog.md` 镜像 |
| B-M6 §4.5 未给结论、漏 D、错写同根归纳数、`bugs.md` 摇摆段 | Major | **必修·采纳** | §4.5 整节替换：给 (a)/(b) 明确「不适用（不触发）」结论与 5 段 8 条归纳映射表（含 D 分析）；更正 `bugs.md` 保持不动（D155 校不晚于当日，无「冻结基准日」误述；区分三种行格式）；保留落刀后 fresh-context 审查者按真实 diff 重跑复核条款 |
| B-M7 / A-m3 C-1 键路径/stderr WARN 矛盾、`archive_index_reminder` 传参/异常/`rel_posix` 细节 | Major / Minor | **必修·采纳** | 唯一键路径 `archived.git_add_reminder`（finish）与 `archived[i].git_add_reminder`（archive）；`cmd_archive` 在 `moved.append` 前传 `info.get("path")` 写 `info` 且不打 stderr WARN；`cmd_finish` 传仓相对 `archive_dir`；函数入口 `.replace("\\", "/")`、`capture_output=True`、`timeout=15`、`try/except (OSError, subprocess.SubprocessError)` 与非零 rc 返回 None |
| A-m1 / B-m6 `agent-pointer.md:21` worktree 示例缺 `--name`（exit 2） | Minor | **必修·采纳** | 改为 `worktree init --name <name>` 与 `worktree merge --name <name>`，保持 `agent-pointer.md` 29 行与 `逐卡交错`/`整个暂存区` 措辞钉 |
| A-m2 契约 bullet 背景义务与 `build_background` 差一层；抽取 `\s*` 跨行与叠字 | Minor | **必修·采纳** | 契约 bullet 末尾分写 session（列候选/清单指引）与 cli 自动背景（附口径原文 + `_scope_check_lines` 列 `paths` 外暂存候选，CLI 实审面以 diff 全集为准）义务，与 `build_background` 实现一一对应；抽取正则用 `[ \t]*` 不跨行、先截 `### 10.1` 到下一 `###`，清洗标签返回纯正文（`body_text`），调用处统一 `- 应审口径：{rule}` 无叠字 |
| B-m1 删冗余 `suppressed_revert` 与 `count`，`git diff` 加 `--no-ext-diff` | Minor | **采纳** | 删 `suppressed_revert`（用 `status=="ok"` 且 `pre_existing_fails` 非空判定）与 reminder `count`（用 `len(files)`）；保留 `introduced_fails`/`pre_existing_fails`/`rows_parsed`（含 `pre.rows_parsed is True` 必留理由）；`git diff` 加 `--no-ext-diff` |
| B-m2 `gates.md` 实际 5 行改动（含派生 59/64/65）与 `:166` 手抄 `13 条` | Minor | **采纳** | §3 明写手改 161/166、派生重写 59/64/65 共约 5 行；`:166` 去手抄 `13 条` |
| B-m3 动态桩写法与调用次数增量断言 | Minor | **采纳** | 写明覆盖写条件桩并 commit、`calls.log` 放 `tmp_path` 下 `root` 外、次数断言用 `after - before` 增量；列明其余 12 条既有测试不受影响 |
| B-m4 `mutation_proof.py` 非完备 CLI/无 finally | Minor | **采纳** | 改为 `/tmp` 自写带守卫驱动：唯一命中断言、`try/finally` 字节还原 + sha256 核对、清目标 `.pyc` + `PYTHONDONTWRITEBYTECODE=1`、红输出必须含 `AssertionError` 且无导入/收集/语法错误、红集节点精确核对 |
| B-m5 `_scope_check_lines` 早退顺序、`_conventions_pointers` 表述、A 测试复用现成夹具 | Minor | **采纳** | 三个早退分支保持最前；更正 `_conventions_pointers` 影响面表述；A5 直接复用 `test_atlas_review.py` 现成 helper 链；`_load_staged_scope_rule_text` 切片截到下一 `###` |
| B-m7 golden 基线核对与欠账清偿顺序 | Minor | **部分修正（见 §6.3）** | 采纳「基线欠账先独立提交清偿再录本批增量」原则；**不采纳**其中 `--installer install.py` 参数（经主会话实核会把入库 golden 的 `installer` 字段从 bash 改成 python，属 A/B 两路共同误判，详见 §6.3） |
| B-m8 `QUEUE.md` 预存改动归属、升级注意与回 GitHub issue | Minor | **采纳** | 更正基线工作树说明（`QUEUE.md` 工单行属本批）；`CHANGELOG.md` 与 `self-reporting.md` 写升级注意；§7 补回 #157–#160 评论与按维护者指令处理推送/发版/关单 |
| B-m9 退出码措辞、§14 正向陈述、`--diff-base` 实参 | Minor | **采纳** | 退出码陈述改为「不引入 0/1/2 外数字；`atlas report` 首次使用 1」；加 §3 落笔纪律段；计划命令写 `--diff-base 5d5d412`（落刀按实际基线替换） |
| A-m5 M434–M438 固定变异锚点与每号单函数声明 | Minor | **采纳** | §3 新增「M 钉固定变异定义表」精确到函数名/变异行/断言；M436 断言写精确列表等值；M437 间谍用计数列表 `tok_spy == []` 不被异常吞；M438 参数化一个 `FunctionDef` 不撞重号；普通测试 docstring 一律不以任何 M 号开头 |
| A-m7 D 离线文件 CRLF/截断、`mkstemp` 权限与转义单源、`save_offline` OSError、`--json` 错误输出 | Minor | **采纳** | `read_text` universal newlines + `partition("\n")`；`_format_offline_meta` 单源共用；`mkstemp` + `os.chmod` best-effort 保权限 + `finally` 清临时文件；`save_offline` 捕 `(LayoutError, OSError)` 返回 `2`；`--json` 非零退出统一输出 `{"delivery":"error",...}`（除 `parser.error`） |

### 6.3 两路共同误判的纠正：golden 正式录制口径是默认 `bash install.sh`（裸 `harness.py`，不带 `--installer`）

r1 的 A-m6 与 B-m7 都建议 `--record` / `--check` 带 `--installer install.py`（并因此建议把 `installer` 标签变化当预期），主会话按此实测后当场发现异常并复查了 git 历史与 `harness.py` 源码，事实如下（供两路 r2 复评核实）：

1. **入库 golden 的统一录制器是 `bash install.sh`**：8 个 `.json` 里 `"installer"` 字段提交值均为 `["bash", "<PKG>/install.sh"]`（`harness.py:308` 直接记录实际用的 installer 命令）。`c477d53`（`RFC-20261229-02` 实现批，提交说明明写 `--installer install.py`，基于 `a90dd16` worktree；`git show --stat a90dd16` 本身未改 golden）曾误录导致字段变成 `["python", "<PKG>/install.py"]`，随后 **`cf01e57` 专门把它纠正回 `["bash", "<PKG>/install.sh"]`**——`cf01e57` 提交说明原文：「在 `f422d83` 的临时 worktree 里 `harness.py --record`……重录后 `--check` 8/8 PASS」。
2. **`--installer install.py` 跑 `--check` 结果为何是 7/8**：`--check --installer install.py` 用 `install.py` 跑场景去比 bash 录的基线，`installer` 字段本身在 `--check` 里不按字符串比较所以另外 7 个能 PASS，只剩 `guard-untracked` 的 `run[0]` 第 7 行摘要戳不一致——**该摘要戳差异是真实存在的基线欠账，但把 golden 换成 `install.py` 录制则是错误方向**（会翻转全部 8 个文件的 `"installer"` 字段）。
3. **必须用带 `--with pytest` 的 uv Python 3.12 跑 `harness.py`**：`harness.py` 钉 `ATLAS_PYTHON = sys.executable`。实测 `uv run --offline --no-project --python 3.12 python3`（**不带 `--with pytest`**）的 `sys.executable` 仍是 `/Library/Developer/CommandLineTools/usr/bin/python3`（**3.9.6**），会让 `install.sh` 报低于 3.10 退出 2；加上 `--with pytest` 后 `sys.executable` 才是 uv 的 Python **`3.12.16`**，且 `harness.py` 的 `normalize_text` 会把 `sys.executable` 归一化为 `<PYTHON>`，不受 uv 临时目录随机后缀影响。
4. **正式命令（已实跑验证）**：`uv run --offline --no-project --python 3.12 --with pytest python3 proposals/RFC-20261103-04-installer-golden/harness.py --check`（裸 `--check` / `--record`，**不带 `--installer`**）。按此命令实测：`95f7e1a` 基线为 7 PASS / 1 FAIL，唯一 `guard-untracked` 第 7 行包摘要戳 `330cf38ee7258668` → `2f872bf8bb8bb865`；在 `95f7e1a` 干净临时 worktree 跑裸 `--record` 确认**只有 `guard-untracked.json` 该 1 行变化、`installer` 字段保持 `bash` 不变**后，已作为独立 `chore(installer)` 基线清偿提交 **`5d5d412`** 落库，主仓复跑裸 `--check` 输出 **8/8 PASS（rc=0）**（无管道掩码直接验退出码）。故本批实现与 golden 基线现已干净。

### 6.4 r2 复评结果与 r3 处置

- **r2 复评结论**：A 路 **通过**（0 Major / 1 Minor `A2-m1`，见 REVIEW-a 文末 `## r2 复评`）；B 路 **修后通过**（0 Critical / 2 Major `B2-M1`/`B2-M2` / 3 Minor `B2-m1`–`B2-m3`，见 REVIEW-b 文末 `## 5. r2 复评记录（B 路）`）。两路对两个交叉确认点（WARN 词面 `不变声明/参照声明`、§6.3 golden 裸 `--check`/`--record`（默认 `bash install.sh`）口径与 `5d5d412` 基线清偿）均明确认可，并各自撤回 r1 `--installer install.py` 建议。
- **r3 处置表（全部采纳，逐条精确落文）**：

| Finding | 级别 | 处置 | r3 落点 |
|---|---|---|---|
| A2-m1 三处测试夹具参数坑（A4 Namespace 字段缺、A3/A5 `stage` 前未建 `server/` 父目录、A5 `cli.json` 未点明 `manifest.coverage` 嵌套与现成 `_two_file_session_review()` 复用） | Minor | **采纳** | §3 A3/A4/A5 三行原地写死：A4 用 `Namespace(staged=True, background=None, prd=None, cases=None, requirement=None)`；A3/A5 加父目录 `mkdir`；A5 ③ 改为 `copy.deepcopy(_two_file_session_review())` 填 `manifest.coverage.selected/completed` 与 `summary.files_reviewed` |
| B2-M1 §3 D4 用裸 `os.name` 做 POSIX 权限断言撞 `tests/test_platform_skips.py` AST 卫生禁面 | Major | **采纳** | §3 D4 改 `from _platform import is_posix` + `if is_posix(): assert ...`；§3 文件范围补「不裸用 `sys.platform` / `os.name` / `platform.system`」 |
| B2-M2 `atlas_workflow.py` docstring 原句实为 `:24` 非 `:25`（`:25` 为空行）致 B-M5 未闭环 | Major | **采纳** | §2.1 C-2 与 §3 C 两处 `:25` → **`:24`**，并写明 `:23`/`:24`/`:25` 实测行内容 |
| B2-m1 D1 在 `--offline` 后复用同一 `tmp_path` 再断言「`--dry-run` 后 `not q.exists()`」会假红 | Minor | **采纳** | §3 D helper 改为「`--dry-run` 用独立净目录 `dry_root = tmp_path / "dry"` 断言不存在；共用 `tmp_path` 时断言 `glob` 前后差集为空」；D1 ② 同步改 `dry_root` |
| B2-m2 C3 若在同一已合并分支上重跑 `--json` merge 会因 `Already up to date` no-op 假红 | Minor | **采纳** | §3 C3 `--json` 断言改为独立 `tmp_path`/独立夹具重演场景只跑一次 merge，并写明不得重跑原因 |
| B2-m3 C4 进程内 `monkeypatch` `run_check` 对 `run()` 子进程无效 | Minor | **采纳** | §3 C4 ② 改为进程内调 `_wf_mod().cmd_worktree(ns, root)` 配 `monkeypatch.setattr(pmc_mod, "run_check", fake_seq)`（参照 `:777-794`），或走子进程时改用桩脚本环境标记文件 |
| B r2 交叉确认点补充：§6.3 历史归因「`a90dd16` 误录」欠精确（实际错录提交为 `c477d53`） | Minor 事实更正 | **采纳** | §6.3 与 §3 golden 段均更正为 `c477d53`（提交说明明写 `--installer install.py`，基于 `a90dd16` worktree；`a90dd16` 本身未改 golden） |

- **r3 冻结哈希**：正文自不含自指哈希——冻结 SHA-256 记录在 `proposals/REVIEW-20261230-01-{a,b}-issues-157-160-pipeline-fixes.md` 的 r3 增量确认与 §7 落刀记录中（r3 只做机械文本更正，无设计改动）。

## 7. 落刀批记录（落刀后填写）

### 7.1 基线与冻结输入

- 实现起点基线：`5d5d412e834af6d480208e60f3634811d85147d9`（`chore(installer): 清偿 guard-untracked 基线包摘要戳欠账（基线 95f7e1a）`）。实现与验证期间并行会话在 main 落库 `c3f2a99c8e920175357c884b100a85d92d4e682f`（`fix(tooling,docs): 月复盘预防实践——联动税预检、计数去手抄与发版/观察室约定`，含 D243/D244、preflight 测试新节点与夹具 3529、CHANGELOG 一行）；本批随后基于 `c3f2a99` 对齐：`DESIGN.md` 相对 `c3f2a99` 只增 D242 一行；夹具以 `c3f2a99` 为底重算 **3570** 节点（3529 + 本批 41）；`git diff c3f2a99 --stat` 本批 26 个已跟踪文件 = `1256 insertions(+), 91 deletions(-)`，另 4 个 proposals 新文件。并行会话提交不属本批，不改写、不并入；`.gitignore` 的 `.trae/mcp.json` 行是既有并行 WIP，排除在提交外。
- 冻结输入：RFC r1/r3 正文 `SHA-256 = 216a3f81809522365e14e32a87239ee37062f45e126c57753c0c0981b1b62837`（627 行，§1–§6；本 §7 为落刀后回填，回填后整文件哈希变化不代表评审输入变化）；`REVIEW-20261230-01-a/-b`（r3 通过）；落刀后独立代码审查 `REVIEW-20261230-01-c`（初判「修后通过」→ 处置 2 Major + 5 Minor → r2 复核「通过」）。
- 落刀文件清单（26 已跟踪 + 4 新 proposals）：`CHANGELOG.md`、`DESIGN.md`（仅 D242）、`_support/{post_merge_check,workflow_finish,workflow_plan}.py`、`docs/guide/quick-start.md`、`docs/innovations/self-reporting.md`、`docs/map/{atlas-map.html,cli.md,gates.md}`、`duty-review/QUEUE.md`（拍板工单 1 行）、`patches/project-wiring/agent-pointer.md`、`rings/facts/reference.md`、`scripts/{atlas_report,atlas_review,atlas_workflow}.py`、`shared/{gates,global-rules,independent-review,single-source}.md`、`tests/fixtures/platform_collected/common.json`（+41 本批节点）、`tests/platform_skips.json`（四轨 `collected=3570`）、`tests/test_atlas_{report,review,workflow}.py`、`tests/test_canonical_consistency.py`（`VETO_WORDS` +4）；新文件 `proposals/RFC-20261230-01-…`、`proposals/REVIEW-20261230-01-{a,b,c}-…`。不在本批：`.gitignore`（既有并行 WIP）、并行会话 `c3f2a99` 自身内容。

### 7.2 Red First 证据（基线 `5d5d412` 临时 worktree + 最终三份测试文件）

- 在 `5d5d412` 临时 worktree 拷入最终 `tests/test_atlas_{report,review,workflow}.py`，跑本批新增/改动节点选择器（`-k "test_offline_and_dry_run or test_default_delivery_offline_fallback or test_sync_offline or test_offline_meta_roundtrip or test_get_token_passes or test_staged_ or test_plan_ac_reference or test_plan_reference_declaration or test_plan_mixed_claim or test_ac_claim_reference or test_worktree_merge_pre_existing or test_worktree_merge_runs_pre_and_post or test_worktree_merge_mixed or test_worktree_merge_baseline_untrusted or test_archive_json_and_finish_json or test_finish_json_exposes_git_add_reminder"`）→ `33 failed, 12 passed, 408 deselected in 7.70s`（日志 `/private/tmp/red-baseline-157-160.log`）。
- 33 条 FAILED 全为 `AssertionError`（`grep -c '^FAILED '`=33；无一条非 AssertionError；无 `ImportError/SyntaxError/ERROR collecting/AttributeError/TypeError/KeyError/IndexError/FileNotFoundError` 命中）。分布：D 7、A 5、B 17（9 SKIP 新参数 + `multi_ac_window` + 2 端到端 + 常量）+ C 4（M435/M436/C2 + C4 三参数；C4 由 m3 增 `unavailable`/`non_json` 后共 3 参数，较 r1 期的 31 条多 2 条）。
- 12 条基线即绿（守恒，非 Red First，不伪写为红）：4 条既存 `test_staged_*`（`test_staged_mode_runs_successfully` / `test_staged_mutex_with_from_to` / `test_staged_paths_keeps_both_sides_of_rename` / `test_staged_review_records_deleted_side_of_rename`）+ 8 条 B 参数表「必须仍认领」负向守恒参数 `skipped9`–`skipped16`。

### 7.3 M434–M438 四段变异对拍

驱动 `/private/tmp/run_m434_m438.py`（唯一 anchor 命中数断言、变异红须 `AssertionError` 且无收集/导入/语法错误、红节点集精确等值、`try/finally` 字节级还原 + sha256 核对、清 `__pycache__`、`PYTHONDONTWRITEBYTECODE=1`）。终版日志 `/private/tmp/m434_m438_run.log`：**5/5 PASS**（ALL PASS）。

| 钉 | 目标 / 变异 | 红节点（精确） | 还原 sha256 前缀 | 结果 |
|---|---|---|---|---|
| M434 | `scripts/atlas_review.py` round1 派工候选行 | `tests/test_atlas_review.py::test_staged_dispatch_lists_all_staged_candidates_for_selection` | `62ca6c3ec5d3ab4d` | PASS |
| M435 | `_support/post_merge_check.py` 纯存量抑制判据 | `tests/test_atlas_workflow.py::test_worktree_merge_pre_existing_failures_exit_zero_without_revert` | `a3159bb1dd576ab1` | PASS |
| M436 | `_support/post_merge_check.py` `introduced` 归因过滤 | `tests/test_atlas_workflow.py::test_worktree_merge_mixed_preexisting_and_new_failures_only_reverts_for_new` | `a3159bb1dd576ab1` | PASS |
| M437 | `scripts/atlas_report.py` `--offline` 分支守卫 | `tests/test_atlas_report.py::test_offline_and_dry_run_never_touch_credentials_or_network` | `80f8f40005305987` | PASS |
| M438 | `scripts/atlas_report.py` 默认降级 `return 1` | `tests/test_atlas_report.py::test_default_delivery_offline_fallback_returns_exit_1[no_token]`、`[http_error]` | `80f8f40005305987` | PASS |

### 7.4 机器验证（最终待提交树 = `c3f2a99` + 本批 26 文件，隔离干净 worktree `/private/tmp/atlas-iso-157-160`，不含并行 WIP 与 `.gitignore`）

| 检查 | 结果 | 日志 |
|---|---|---|
| `ATLAS_TEST_ENV=macos … pytest tests/ -q` | `3560 passed, 10 skipped, 14 subtests passed in 735.79s`，rc=0 | `/private/tmp/full-test-iso2.log` |
| 三件套 + gate_registry | `44 passed in 4.81s`，rc=0 | `/private/tmp/iso-twin2.log` |
| `sync_artifacts.py --check`（隔离树） | 实时 collected 3570，`检查结果：全绿`，rc=0 | 隔离树实跑 |
| `python3 scripts/atlas_check.py --fast`（隔离树） | `OK`（后置登记：无未登记后置措辞；open 10｜到期 0｜临期 0），rc=0 | `/private/tmp/iso-check2.log` |
| `python3 tests/test_install_selfcheck.py`（隔离树） | `PASS`，rc=0 | `/private/tmp/iso-selfcheck2.log` |
| 空目录探针 `bash install.sh --target /tmp/probe-iso2 --force` | rc=0 | `/private/tmp/iso-probe2.log` |
| `python3 scripts/closeout_derive.py --diff-base c3f2a99`（隔离树） | rc=0；本轮改动 30 文件（atlas 自有 19 / 业务面 11）；自动 1、2；人工 3、5、7、13；WARN `patches/project-wiring/agent-pointer.md`（`gates.md:62` 已声明告警宇宙） | `/private/tmp/iso-derive2.log` |
| `python3 scripts/atlas_defer.py report` | `总计 28｜open 10｜到期 0｜临期 0｜done 10｜dropped 8` | 隔离树实跑 |
| `python3 scripts/changelog_guard.py` | 提交后主仓复核：`PASS：range origin/main..HEAD（2 提交，触装配面 feat/fix 1 笔）——CHANGELOG.md [Unreleased] 有新增（CHANGELOG.md +1 行）`，rc=0（提交前对 `5d5d412` 基线当时为 PASS） | 提交后实跑 |

### 7.5 c 路落刀后独立代码审查与处置

- 初判：**修后通过**（`proposals/REVIEW-20261230-01-c-issues-157-160-pipeline-fixes.md`；0 Critical；2 Major：M1 `DESIGN.md` 混入非本批 D243/D244、M2 平台夹具混入并行 WIP `test_preflight` 新节点；5 Minor：m1 `cmd_archive` moved 条件多 `git_add_reminder`、m2 D 测试缺口（回写失败未重读 pending / 非法 kind / 空 title / `--offline`+`--sync-offline` 互斥）、m3 C 测试缺口（空格中文路径 / 基线 unavailable 与非 JSON 直测）、m4 回写段只捕 `OSError`、m5 `self-reporting.md` 措辞精度）。
- 处置：M1 随并行提交 `c3f2a99` 条目化消解（本批相对 `c3f2a99` 只增 D242 一行）；M2 以 `c3f2a99` 为底在隔离树重算夹具 3570（保留并行提交自带 preflight 节点 + 本批 41 节点），`--check` 全绿；m1 恢复 RFC §2.1 C-1.2 原条件；m2/m3 补测试（`tests/test_atlas_report.py` 增 pending 重读/坏 kind/空 title/互斥；`tests/test_atlas_workflow.py` 增中文空格路径直调 `archive_index_reminder` 与 C4 三参数 `timeout`/`unavailable`/`non_json`）；m4 捕获放宽至 `(OSError, ValueError, UnicodeError)`；m5 文档精确化。
- r2 复核：**通过**（2 Major + 5 Minor 逐条实核闭合，无新 finding；报告 `## 10`）。判据类两必填字段见报告 §2/§10.2：`真实样本@commit`（旧样本 = `5d5d412` 源码装配产物并附哈希；新样本 = 当前包真装配实跑落盘文件 + 哈希）与 `应判不中的反例`（A 少选仍 `scope_stale`、B 正认领句仍认领、C 基线不可信仍 FAIL / 新引入仍 FAIL、D 显式 `--offline` rc0 与 `--sync-offline` 成功）。DR1/DR4：**触发 (a) 不触发、触发 (b) 不触发**（不写 `bugs.md`、不挂 D156 观察行；见报告 §3/§10.4）。步骤 4 A 档七检查点核对见报告 §4/§10.2（①–⑦ 均满足）。

### 7.6 步骤 3 人工审批（负责人亲测复核与可逆性）

- 2026-12-30，作者向维护者（负责人）呈交步骤 3 审批包（改动范围、最终树验证结果：全量 3560 passed / 三件套 44 passed / `atlas_check --fast` OK / selfcheck PASS / 空目录探针 rc0 / Red First 33 断言红 / M434–M438 5/5 / c 路 r2 通过；可逆性 = 逆序 `git revert <golden提交> <实现提交>` 两笔，默认仅本地提交不推送不发版）。
- 维护者经结构化选择明确回复：**「委托代跑复核并提交（记委托复核）」**（2026-12-30，AskUserQuestion 选项原话）。按 §4.6.2 与 `RFC-20261229-01` 先例如实记为：**维护者委托复核，非人工亲测**；不把 agent 自跑伪写为人工亲测。负责人通过该选择确认可逆性说明与本批本地提交范围（实现批 + golden 重录两批，不推送、不发版、不关 issue）。
- 复核口径：以 §7.4 最终待提交树隔离 worktree 实测结果与 c 路 fresh-context 独立审查（r2 通过）为委托复核依据；提交后若维护者另行亲测发现问题，按 §7.9 逆序 revert 两笔回退。

### 7.7 步骤 4 A 档七检查点自查（作者自填）

1. **复现路径**：§1 的 `/tmp/atlas-repro-157-160`（#157 派工单候选/scope_stale）与 `/tmp/atlas-clean-159`（#159 合并 revert 后失败不消）两处真实装配仓；c 路由当前包新装配仓重跑 A/B/C/D 全链落盘样本（见 c 报告 §2.1/§9.5）。
2. **Red First**：§7.2（33 条全 `AssertionError`；12 条守恒已单列，不伪写为红；守恒 = 4 既存 `test_staged_*` + 8 条 B 正认领参数）。
3. **最小 diff**：26 个 ours 文件与 §3 改动面清单逐项对应（`git diff c3f2a99 --stat` 见 §7.1）；无越界改动；并行会话 `c3f2a99` 与本批 `DESIGN.md` 干净叠加（仅 D242 一行）；m1 修正 `cmd_archive` 条件回到 §2.1 原文。
4. **边界值**：D：`-->`/`<tag>`/换行/超长中文标题往返、CRLF、无尾换行、非法 `kind`（`bogus`）、空 `title`、`--offline --sync-offline` 互斥、`--offline --dry-run` 互斥、`--sync-offline` 无 token/回写 `OSError`/坏文件、`GIT_TERMINAL_PROMPT=0`；C：空 `fails`、基线 `timeout`/`unavailable`/非 JSON（`rows_parsed=False`）、纯存量 `detail` 变、pre 绿 post 红、`--no-check`/`--dry-run` 不跑、归档目录/文件含空格中文；A：候选剔 `.atlas/tasks/`、round 1/round ≥2、少选仍 `scope_stale`；B：多 AC 窗口与 8 条动词剥离守恒。缺口（若有）= 无已知未测边界（RFC §4.6 所列均已有测试）。
5. **状态转换**：`--sync-offline` `offline_pending → synced`（成功回写）、`synced` 拒绝重投 rc2、无 token 保持 pending 不改文件、回写失败仍 pending（重读断言）且 rc0 + `delivery=remote` + `local_mark_synced=false` + 勿重发警示；合并后快检 `ok`（纯存量）/ `FAIL`（新引入 / 混合 / 基线不可信 / detail 变）/ `skipped(--no-check)` / `unavailable` 各状态覆盖。
6. **回归范围**：§5 表维持项与既有 14 条 post_merge 测试、28 例 AC 窗口、2 条 WARN 措辞钉、3 文件全部测试在最终树全量 `3560 passed, 10 skipped` 中全绿；既有两条恒红桩改条件桩保留原断言（非弱化）。
7. **闭环证据**：Red First 日志 `/private/tmp/red-baseline-157-160.log`、四段对拍 `/private/tmp/m434_m438_run.log`（5/5）、最终树全量 `/private/tmp/full-test-iso2.log`、三件套 `/private/tmp/iso-twin2.log` 与门/自检/探针日志（§7.4）、issue `#157`–`#160` 与 D242 / M434–M438 锚；c 路报告含 `真实样本@commit` 与 `应判不中的反例`。

### 7.8 宣称 sweep

| 载体 / 行 | 宣称要点 | 实现 / 测试证据 | 判定 |
|---|---|---|---|
| `DESIGN.md` D242 | 四子案定案、被否项、M434–M438、DR4 复核口径 | 与实现/测试/门册一致；相对 `c3f2a99` 仅本行 | 一致 |
| `CHANGELOG.md` `[Unreleased]` 新条 | ① `--staged` 派工/契约 §10.1/指针；② AC 参照与否定；③ 归档提醒 + merge 基线差集归因；④ report 四开关/三态退出码/meta 头；升级注意 | 代码与测试逐项对应；`changelog_guard.py` 提交后复核 | 一致 |
| `shared/gates.md:161,166` | report 判据扩投递模式/退出码与用例计数；merge 前基线/合后归因各状态；`--staged` 口径 | 实现与测试逐项对应；`sync_artifacts --check` 全绿 | 一致 |
| `shared/global-rules.md:144-145` | 自动投递链、`--offline`/`--dry-run`、退出码三态、`--sync-offline` | 实现与测试对应；旧 VETO 词已删（`test_canonical_consistency` 绿） | 一致 |
| `docs/guide/quick-start.md:149` | 同树三前提；worktree `--name`；merge 基线差集归因；存量不退出 1 不给撤销建议 | 与 `agent-pointer.md`/代码一致 | 一致 |
| `docs/innovations/self-reporting.md:34,71-78` | 真实投递结果说明、四新参数（`--offline` 成功 0/落盘失败 2；`--json` 参数错误走 argparse exit 2 无 JSON）、凭据链 `GIT_TERMINAL_PROMPT=0`、三态退出码、防重/回写失败 0+remote | 与 `atlas_report.py` 及测试一致（m5 已精确化） | 一致 |
| `shared/independent-review.md` §10.1 与 `shared/single-source.md` 新行 | `--staged 应审口径` 单源正文；`atlas_review._load_staged_scope_rule_text` 抽取与 `_STAGED_SCOPE_RULE_FALLBACK` 逐字一致 | c 路实跑比对 True；A 测试钉住 | 一致 |
| `rings/facts/reference.md:541` | 三常量（`AC_INVARIANT_PHRASES` 28 / `AC_INVARIANT_EXTRA_PATTERNS` 4 / `AC_CLAIM_VERBS`）与窗口规则；630 行保持 | 与 `_support/workflow_plan.py` 一致；B 测试钉住 | 一致 |
| `patches/project-wiring/agent-pointer.md:19,21,24,27` | 同树三前提、worktree/串行主推荐、merge 归因、归档提醒、report 离线/降级/补传 | 与代码一致；29 行保持；`closeout_derive` WARN 属既定宇宙 | 一致 |
| `scripts/atlas_workflow.py:24` docstring、`--no-check` help | merge 前采基线、按差集归因、纯存量退出 0 不给建议 | 与 `cmd_worktree` 一致 | 一致 |
| `docs/map/*` | 行数与变异上限 M438 | `test_map_anchors` + `test_gate_registry` 绿 | 一致 |

### 7.9 可逆性与回退范围

- 本批无数据迁移、无 schema 变更、不改写用户产物；实现可逆。
- 撤销步骤 = `git revert <golden提交sha> <实现提交sha>`（逆序：先撤 golden 重录再撤实现；只撤实现不回退 golden 会与本包摘要不一致），会在实现提交说明写明。
- 落刀提交锚（2026-12-30，本地 `main`，未推送）：
  - **实现批**：`fe21df4391aa337fbc8d42280baa81f9bdea4b6d`（`fix(workflow,review,report): 自感知上报四案（issue #157–#160，RFC-20261230-01）`，30 文件 = 26 个 ours 已跟踪文件 + RFC + REVIEW a/b/c；细分相对 `c3f2a99` 为 26 文件 `+1256/-91` + 4 新 proposals）。
  - **golden 增量**：`684f3543c18cbf37d818de377fdd0c1e9d78487e`（`chore(installer): 重录本批装配载荷 golden 增量…`，4 文件：`fresh` / `update` / `guard-dirty` / `guard-untracked`；`installer` 字段保持 `["bash","<PKG>/install.sh"]` 不变；包摘要戳 `2f872bf8bb8bb865 → f9a482d6fb681a0c`）。在 `fe21df4` 干净临时 worktree 以默认口径裸 `harness.py --record`（不带 `--installer`）重录；重录前 `fe21df4` 裸 `--check` 为 4/8 FAIL（fresh/update/guard-dirty/guard-untracked，日志 `/private/tmp/golden-check-before.log`）；重录后在 `684f354` 干净临时 worktree 裸 `harness.py --check` → **8/8 PASS**（`全部场景与基线一致（8 个）`，rc=0，日志 `/private/tmp/golden-check-after.log`）。
  - **回退命令**：`git revert 684f3543c18cbf37d818de377fdd0c1e9d78487e fe21df4391aa337fbc8d42280baa81f9bdea4b6d`（逆序：先撤 golden 再撤实现）。
  - **收口记账**：`duty-review/QUEUE.md` 已按 README §3 经 `atlas_ledger.py append` 追加 RFC-20261230-01 落刀核销行并归位到「已拍待落刀」区（含两笔提交锚）；`atlas_defer.py report`：`open 10｜到期 0｜临期 0`；`atlas_check --fast` OK；`changelog_guard.py` PASS；本 §7 回填与 `QUEUE.md` 核销行由紧随的 docs 提交入库。

### 7.10 回 GitHub issue 与推送 / 发版

- 实现提交完成后再向维护者确认：推送（不自动 push）、发版（不自动 release）、回 `#157`–`#160` 评论与关单（引用真实 `#N`、D242、M434–M438 与提交锚；未推送前不声称远端生效）。
