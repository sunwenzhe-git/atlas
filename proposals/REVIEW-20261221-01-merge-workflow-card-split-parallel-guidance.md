# REVIEW-20261221-01-merge · RFC-20261221-01 双评合流单（r1）

> **轮次**：r1 · **提案**：`proposals/RFC-20261221-01-workflow-card-split-parallel-guidance.md`
> **两份原始意见**：`proposals/REVIEW-20261221-01-a-workflow-card-split-parallel-guidance.md` · `proposals/REVIEW-20261221-01-b-workflow-card-split-parallel-guidance.md`
> **合流规则**：`proposals/KICKOFF-requirement-protocol.md` §4（刻度复用取高 / 双评命中标注 / 真分歧不做假合流 / 落盘并引用两份编号）
> **提案方**：@sunwenzhe（主会话）· **日期**：2026-12-21

---

## 结论

两评一致判「**需重大调整**」。A1 的对症性与三个落点成立，但提案正文有 **2 条 Critical + 12 条 Major** 需改，其中 **5 条是写进正文的事实错误**（不是措辞问题）。提案方全部采纳，**无一条反驳**。提案当前状态：**草案（r1），不可落刀**。

---

## 1. 独立复述对照（§4.1：作者对照意图）

两评复述与提案方意图**一致**，不产生 finding：

- **「提议做什么」**：两评均复述为「零代码快车道、只碰三个提示面文件、三条硬边界 + 一条反向提醒 + 一条 status 指引、四条明确不做、行为面收益不宣称」——与意图一致。
- **「现有系统如何工作」**：两评均复述出「提示面未提 `--tasks` + 单卡模式拒绝依赖 / verify 审暂存区全集 + 三条扣预算 cause / 卡 id 是位置序号 / verify·finish 精确匹配」——与意图一致。
- **一处值得记的观察**：两评都把我 §1.2 的「当前唯一安全的并行单位是 worktree」这句**断言**复述进了心智模型——说明该句确实会进读者（进而进执行器常驻上下文），这正是 B-C1 判 Critical 的落点。

---

## 2. 双评命中（两路独立定位同一问题；刻度取高）

| # | 问题 | A | B | 取高 | 独立理由判定 |
|---|---|---|---|---|---|
| **D1** | worktree 处方被写成已验证的安全并行单位 | M2 | **C1** | **Critical** | A 从 `QUEUE.md:47/64` 升室判据 + `ANALYSIS-20261212-03:78`「未真跑验证」切入；B 从该分析 §6 前置问题「两路矛盾、需病案才能定」+「该文本将进执行器常驻上下文」切入 ⇒ 独立定位，**双评命中** |
| **D2** | 硬边界 2 的 `<ID>-NN` 绝对化在单卡形态下打出 `no_task_card` | M3 | M3 | Major | A 定位单卡 id = `<ID>`（`_support/workflow_plan.py:297`「卡身份仍是 `<unit>`（不造单元素组）」）；B 另加「`dispatch` / `run` **可用组号**」（范围过宽）⇒ 独立理由，**双评命中** |
| **D3** | 漏 `atlas workflow run` / 重跑丢 `--tasks` ⇒ 多卡组塌成单卡 | M4 | M4 | Major | A 定位 `cmd_run` 第一步调 `cmd_plan`（`scripts/atlas_workflow.py:1268-1272`）+ `run` 在文档面零记载；B 定位「不带 `--tasks` 等于把清单清零」+ 孤儿保护只 WARN ⇒ **双评命中** |
| **D4** | 域相关两处断言与代码不符 | M7（`domains[].globs` 是声明式**正向**映射） | M1（`recall.py:437-441` 有 WARN 级域对账）+ m3 | Major | A 与 B 命中**不同侧面**（正向映射存在 / WARN 对账存在）⇒ 两处都要改，**双评命中（不同定位）** |
| **D5** | §1.3 行 1 删掉 issue 原文「卡内子步骤」后判「不成立」，应为「部分成立」 | M1 | M2 | Major | A 指出仓内确无卡内子步骤表达；B 指出提案自相矛盾（既说能力已存在、又说无法安全落地）⇒ **双评命中** |
| **D6** | 证据 C「静默分叉，无门发现」措辞过宽 | m5 | **M5** | Major | A 指出 WARN 覆盖非 todo 卡的 title / `depends_on`；B 另加 `requirement_root` 也在保留列 + 缩组有孤儿保护 ⇒ **双评命中** |
| **D7** | QUEUE 升室判据①未判 + 车道冲突（并注行是慢车道、A1 是快车道） | M5 | M7 | Major | A 指出升室判据①与证据 B 同机制；B 另加写通道纪律（`scripts/atlas_ledger.py append`）⇒ **双评命中** |
| **D8** | 四条「不做」缺后置三态落点 | m8 | **M8** | Major | A 指出三态归属未声明；B 给出具体登记形态（B = open + `trigger.event`；A2 / 域切点 / atlas-apply = dropped + reason）⇒ **双评命中** |
| **D9** | 证据 B 行号偏移（`:703-720` 实为 `_worktree_dirty_paths`） | m4 | m6 | Minor | 同一定位 |
| **D10** | 派工单小节数不准 | m3（§1–§6） | m1（模板只有 §1/§2/§3/§5 + 派工时追加 §6） | Minor | B 更精确（模板无 §4） |

---

## 3. 单评命中（仅一路）

| # | 级别 | 问题 | 出处 |
|---|---|---|---|
| **S1** | **Critical** | 证据 B 只覆盖「审查后混入 ⇒ 判红」，漏掉「审查前混入 ⇒ 判据错配仍**全绿**」；§2.2 证伪条件 #1 因此是恒真 / 假绿判据 | A-C1 |
| **S2** | Major | 改指针段属用户确认门（`shared/gates.md:137`，明写「不设机器判据」），§3 未登记该义务 | A-M6 |
| **S3** | Major | §2.4 A2 依据 ② 说「并入 A1 提示面即可零代码达成」，但 §2.1 文本清单里没有这一项 ⇒ #110 的「Atlas 资产不留痕」诉求实际无人承接 | B-M6 |
| **S4** | Major | 安装器 golden 4 夹具 × 2 条钉住指针段 sha256，§4 验收命令不含 `harness.py --check` ⇒ 落刀后 golden 静默漂移 | B-M9 |
| **S5** | Minor | `--tasks` 出现处列举不全（漏 `docs/guide/changelog.md:190,193`、`DESIGN.md:688,692`） | A-m1 |
| **S6** | Minor | §2.4 B 依据 ② 引文错配（`RFC-20261128-01-batch3:7` 是「本批不可越」的批次边界，不是 B 的立项判据；两句原文只出自 `rings/facts/reference.md:614`） | A-m2 |
| **S7** | Minor | 反向提醒「N 次结构刷新」不必然（finish 不提交、HEAD 不动时一次刷新即可） | A-m6 |
| **S8** | Minor | `plan --paths` 对**全组每张卡**写同一份 paths（`scripts/atlas_workflow.py:300-304`），按卡范围只能在 dispatch 侧传 | A-m7 |
| **S9** | Minor | §2.2 把「措辞钉只证改动已落位、不证模型遵守」归到 `proposals/README.md` §2.1（原句在 §2；§2.1 的对应句是 `:48`） | B-m2 |
| **S10** | Minor | 未声明档位却引用 `KICKOFF` §4.1（该节只在「仓内完整设计文档 + 已判全档 + 实际并行双评」三条同时满足时启用） | B-m4 |
| **S11** | Minor | `docs/guide/quick-start.md` 落在后置登记门扫描面内，落刀文本须避开后置措辞 | B-m5 |
| **S12** | Minor | §1.3 行 2 判「不成立」略粗（「plan 产一张任务卡」在默认路径成立，不成立的只是「× 仓」这个机制轴） | B-m7 |
| **S13** | Minor | §3 要求并注行「带车道标注」与该行既有【慢车道：门禁/契约面】冲突（并注不推动变更，车道标注非必填） | B-m8 |

---

## 4. 提案方逐条回应（§4 规则 3：真分歧不做假合流）

**无一条反驳，全部采纳。** 核实方式分两档如实标注：

**我实读复核为真的（不是转述采信）**

| 项 | 我实读的证据 |
|---|---|
| S1 | `scripts/atlas_review.py:326-348` `staged_candidate` 取**全暂存区**（`git diff --cached --raw`，只排除审查产物前缀）；`_support/workflow_finish.py:148-177` `_scope_matches`「整体摘要一致即放行（快速路径）」；`:705-709` 新鲜度门 docstring 明写「暂存面（索引侧）不入判据」；`_support/workflow_progress.py:44-48` `_classify_staged` 自述「中性计数」；`duty-review/QUEUE.md:47` 升室判据① = 「出现『paths 外暂存被按本卡 AC 审过』实证」 |
| D1 | `proposals/ANALYSIS-20261212-03-…md:78`「在案状态是『未真跑验证』，不是『已出病案』」；`:81`「账本是『一卡一份、按 git 合并』还是『共享一份、走 append 通道』——两路矛盾，需病案出现才能定」 |
| D2 | `_support/workflow_plan.py:296-298`「清单只声明一张卡：卡身份仍是 `<unit>`（不造单元素组）」+ `:323-325` `single_task = {"id": unit, …}` |
| D3 | `scripts/atlas_workflow.py:1259-1272` `cmd_run` 第一步 `rc = cmd_plan(sub_args, root)`；`:1378-1381` `run` 有 `--requirement` / `--tasks` / `--prune-orphans` |
| D4 | `scripts/refresh_structure.py:110-111`「域条目非法（需 id + 非空 globs）」；`:252-256` `render_domain` 用 globs 写 `paths:` front-matter；`_support/recall.py:437-441` `domain_path_conflict` / `declared_domain_unmapped` 两条 WARN |
| S4 | `proposals/RFC-20261103-04-installer-golden/{fresh,guard-dirty,guard-untracked,update}.json` 各 2 条 `agent-pointer` sha256（`b3bc8830…`）；`tests/test_installer_golden.py:4`「不跑 8 个装配场景（那是 harness --check 的事）」 |
| D7 | `scripts/atlas_ledger.py` `append --file duty-review/QUEUE.md --line …`（O_APPEND 单次 write）；`duty-review/QUEUE.md:64` 标【慢车道：门禁/契约面（执行层 workflow + 账本）】 |
| S2 | `shared/gates.md:137` 用户确认门：`覆盖既有产物 / 改 stack-profile.yaml / 改 AGENTS.md 指针段或装配接线 / 改通用模板与校验脚本 ⇒ 先取确认`，末列「不设机器判据」 |
| S6 | `proposals/RFC-20261128-01-batch3-…md:7` 原文是「硬边界（父提案已定，本批不可越）…仍不做：…机器切片提案…」 |
| D9 | `_support/workflow_finish.py:703` 是 `_worktree_dirty_paths`，`check_structure_freshness` 在 `:722` 起 |
| D10 | `_support/recall.py:508` `lines = ["", "## 6. 召回校准（advisory）", ""]` |
| S8 | `scripts/atlas_workflow.py:300-304` `for t in tasks: … t["paths"] = paths`（逐卡赋同一份） |

**其余（我核了关键行号、结论采信）**：D5 / D6 / D8 / S3 / S5 / S7 / S9 / S10 / S11 / S12 / S13。

**提案正文的事实错误清单（5 条，必须改，非措辞问题）**

1. 「当前唯一安全的并行单位是 worktree」+ §2.4 B①「答案是 worktree / 账本合并」——原文是**未决**（两路矛盾，需病案才能定）。
2. 证据 B 漏了「审查前混入 ⇒ 跨卡污染验收范围且**门不拦、全绿**」这一更危险方向；连带 §2.2 证伪条件 #1 是恒真假绿判据。
3. 硬边界 2 的 `<ID>-NN` 绝对化（单卡 id 就是 `<ID>`）；「不用组号」对 `dispatch` / `run` 过宽。
4. 域相关两处断言（「只有反向映射」「两套来源无校验」）与代码不符。
5. §3「版本装配：无」+ §4 验收命令漏 golden 重录与 `harness.py --check`（落刀后静默漂移）。

---

## 5. 升级维护者裁决（§4 规则 3：影响验收口径或不可由提案方单方定的取舍）

提案方对两评**无分歧**，故无「真分歧」升级；下列 5 项影响验收口径或属取舍，交维护者拍板：

| # | 裁决项 | 选项 |
|---|---|---|
| **U1** | **r2 是否重新派双评** | 协议要求「作者补充文档后进入 rN+1，生成新哈希并重新派工，原轮复述与 findings 原样保留」（`KICKOFF` §4.1）。成本 ≈ 25 分钟、两路各约 400 万 token。① 全量重派 r2 双评（最严）② 改完只做单评复核 ③ 改完不重派、作者自证 + 落刀前维护者抽查 |
| **U2** | **worktree 处方给不给** | B-C1 建议干脆不给（写「Atlas 当前没有已验证的并行单位」）；A-M2 建议写「属在案未验证路径，要用须先登记并按 `QUEUE.md:47/64` 升室判据报备」。指针段措辞由此定 |
| **U3** | **A1 是否承接 #110 的「并行子步骤留痕」** | S3 指出 §2.4 拿它当 A2 不做的理由，但 §2.1 文本清单没接 ⇒ 落刀会空转。① 加进 A1 文本（指针段一句「并行子步骤与依赖记进任务卡 Plan / dispatch.md」）② 改为「本 RFC 不承接，登记观察项」 |
| **U4** | **后置三态是否本轮登记** | D8 建议：B 登记 `deferred.json` open + `trigger.event` =「真实病案 n≥3 或成本份额 >5%」，A2 / 域切点 / atlas-apply 登记 `dropped` + `reason`。写 `.atlas/deferred.json` 属落刀批动作；是否本轮就登记 |
| **U5** | **golden 重录是否与 A1 同批** | 落刀必做（否则静默漂移），但重录 4 夹具是独立批（近期 `31ba424`「安装器 golden 全量重录」即此类）。① 与 A1 同批 ② 落刀批只改提示面、golden 重录紧随独立提交 |

---

## 6. 处置与下一步

- **两份原始意见已落盘**（r1 复述与 findings 原样保留，r2 不覆盖）：`proposals/REVIEW-20261221-01-a-…md` · `proposals/REVIEW-20261221-01-b-…md`
- **提案当前状态**：草案（r1）——**不可落刀**（5 条事实错误在正文）
- **待 U1–U5 拍板后**：改 RFC 进 r2（修 5 条事实错误 + 按 D2 / D3 / D4 / D6 / D7 / D8 / S2 / S3 / S4 / S5–S13 补正文），r2 头部记 r1 两份 REVIEW 编号与本合流单编号
- **本轮验证（提案稿，未落刀）**：`python3 scripts/atlas_check.py --fast` → **OK**（含「后置登记：新增文本无未登记后置措辞」）；`tests/test_project_wiring.py` + `tests/test_canonical_consistency.py` + `tests/test_map_anchors.py` → **47 passed**
