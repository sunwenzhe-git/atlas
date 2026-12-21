# REVIEW-20261221-02-r2 · RFC-20261221-02 独立复核（r2）

> 轮次：**r2** · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（fresh context，只读）
> 冻结输入：`proposals/RFC-20261221-02-requirement-split-declaration.md`（r2）+ r1 评审 a/b + 仓内参考文件 + 用户三条拍板
> 事实基线：`HEAD = 04a347c` + 当前工作树（含上一轮撤回的 8 个未提交改动）

---

## 0. 结论摘要

r2 在文本上处置了 r1 的两条 Critical（作用域错判、同节点冒领），取证精度也修到位；但**核心承诺的验收路径仍不可执行**，且 r1 的 A-M1/M2/M3/M7 与 B-M6 只做了声明层处置，落地语义仍有洞。**结论：需修订**——必须修 R2-C1、R2-M1、R2-M2、R2-M3、R2-M4、R2-M5；R2-m12 等建议同批。

---

## 1. r1 findings 核对

### 1.1 A 路

| r1 编号 | 判定 | 说明 |
|---|---|---|
| A-C1 | 部分修 | 错判已删，但替代的验收约定不可执行 → R2-C1 |
| A-C2 | 已修（实质） | 同节点约束与 verify/finish 三处口径一致（`workflow_verify.py:301-321,399-412`、`workflow_plan.py:1181-1204`、`workflow_finish.py:924-945`） |
| A-M1 | 部分修 | 派生视图每次重写未定义人工行/豁免保留；非 split 重跑丢指纹/组行 → R2-M1 |
| A-M2 | 部分修 | tier 明确作废但退役七类面、DEF 必填字段、N==1 口径、在途预算回落未落 → R2-m2/m10/m11 |
| A-M3 | 部分修 | `acs` 源从 requirement.md 换成 items.md 原文列是行为变更，三个后果未处置 → R2-M3 |
| A-M4 | 大部分修 | 候选表判据、转义 vs `first_table` 互斥 → R2-M4 |
| A-M5 | 已修 | 行序 → 卡号 + split_group 稳定身份 + WARN |
| A-M6 | 已修（基本） | split_source 闭集；残留直填模式定义 → R2-m3 |
| A-M7 | 部分修 | 遗漏 5 项 → R2-M5 |
| A-M8 | 部分修 | 塌组护栏仍缺 → R2-M2 |
| A-M9 | 已修 | `first_table(("原文",))` 首列同口径 |
| A-M10 | 已修 | 连带面锚值实测一致 |
| A-M11 | 已修 | 发版核销三段 |
| A-m1..m13 | 大部分已修 | A-m9 并入 R2-M4；A-m12 残留否决词登记 → R2-M5 |

### 1.2 B 路

| r1 编号 | 判定 | 说明 |
|---|---|---|
| B-C1 | 已修 | 同 A-C2 |
| B-M1 | 已修 | fail-closed 四态 |
| B-M2 | 部分修 | 预填侧同 A-M1 → R2-M1 |
| B-M3 | 部分修 | 同 A-C1 → R2-C1 |
| B-M4 | 大部分修 | 同 A-M4 → R2-M4 |
| B-M5 | 已修（基本） | 残留措辞与单卡↔多卡旧卡问题 → R2-M2 |
| B-M6 | 部分修 | 同 A-M8 → R2-M2 |
| B-m1 | 已修 | split_source |
| B-m2 | 部分修 | 同 A-M2 |
| B-m3 | 部分修 | 重跑不带 `--requirement` 时 details 覆写丢组行 → R2-M1 |
| B-m4 | 部分修 | 同 A-M7 → R2-M5 |
| B-m5 | 已修 | golden 4 夹具重录 8/8、CHANGELOG 升级须知 |
| B-m6 | 已修 | §4.5 三态 |
| B-m7 | 已修 | 证伪条件与共担不冲突 |
| B-m8 | 已修 | 归档只读 |
| B-m9 | 未修 | 人工行/豁免被重写 → 并入 R2-M1 |
| B-m10 | 已修 | 预填 ≠ verify 干净 |
| B-m11 | 部分修 | acs 源变更导致常驻 WARN → R2-M3 |
| B-m12 | 已修 | 漏领集合；残留与 verify 谱系级口径差 → R2-m7 |

**统计**：r2 实质修复 20 条、部分修复 12 条、未修 2 条。

---

## 2. r2 新增缺陷与风险

### Critical

#### R2-C1 · §2.2 验收约定在未改门禁下不可执行；提示面还在鼓励无边界并行

- **现象**：`RFC:103`「全部写完 → 逐卡暂存 → 逐卡 verify/finish」：同树「全部写完」意味着 B 卡改动已在工作树。
  1. 只暂存 A → `finish --unit A` 新鲜度门判未暂存/未跟踪脏（`workflow_finish.py:703-712`、`:793-801`）⇒ `freshness_fail`（`:1134-1137`）；
  2. 全部暂存再逐卡 verify ⇒ `staged_candidate` = 全暂存区（`scripts/atlas_review.py:326-347`），A 的 `review_scope.files` 含 B；封口门实审集≡暂存集则放行（`workflow_finish.py:148-239`）→ 跨卡污染全绿。
- **影响**：核心承诺在单树内无法兑现；指针段 `patches/project-wiring/agent-pointer.md:15-16` 现写「拆开并行做（子 agent / 多会话都行）」，旧「同一工作树一次只推进一张卡」边界已随撤回删除，RFC §3 未回写，执行器照做会撞 `freshness_fail`/`scope_stale`。
- **修改建议**：① 验收约定钉成可执行二选一：(a) 同一工作树全部暂存后逐卡 verify/finish，并明写每卡审查面 = 全暂存区、互相污染、本轮不承诺逐卡独立审查；(b) 要暂存面只含本卡则其他卡改动不得存在于该工作树（多副本/分支），否则 freshness 必红。② §3 补指针段与 quick-start 的并行边界回写。③ 补负判据：`verify --unit A` 后 `review.json.review_scope.files` 是否含 B 路径。

### Major

#### R2-M1 · 派生视图每次重写会抹掉人工行与豁免；非 split 重跑丢指纹与组行

- **现象**：① `RFC:83` 规定每次重写 `requirement-items.md`，但该文件是 verify/finish 领取对账权威（`workflow_verify.py:128-129,301-321,413-427`、`workflow_finish.py:924-945`）；执行器仍可能手写追加行或 `领取条目数：0（本卡不承接需求条目）` 豁免（`workflow_verify.py:109-112`），一次重跑被覆盖 ⇒ 对账静默改变。② 非 split 重跑（`plan --unit X` 不带 `--requirement` 或落点无 split.md）`write_task_card:1428-1460` 重建 meta 只继承 status/created_at/paths ⇒ 抹掉 `split_group`/`split_entries`，漂移 WARN 下次无从比较；`:1423-1424` 把 details 覆写回纯指针，丢掉 `> 拆分声明组：` 行。
- **修改建议**：① 重写策略改为仅覆盖机器预填行，人工追加行与豁免标记原样保留，或非 todo 卡 fail-closed；② `write_task_card` 明确非 split 重跑沿用 prev 的 `split_group`/`split_entries` 并 WARN；③ `details` 在 effective_root 来自 prev 时保留组行；④ §3 补 `scripts/atlas_workflow.py:365` / `:443-449` 提示改写（split 模式不再手写领取行）。

#### R2-M2 · 无 `--requirement` 重跑 / 单卡↔多卡转换 ⇒ 伪 `<ID>` 卡、整组孤儿、旧 `<ID>` 卡阻塞收口

- **现象**：① `plan --unit <ID>` / `run --unit <ID>` 不带 `--requirement` 走 `scripts/atlas_workflow.py:263-264` 恒单卡，写出/覆写 `.atlas/tasks/<ID>/`，把 `<ID>-01..NN` 打成孤儿（`_prune_orphan_cards:138`）；护栏（B-M6）未落，报告在伪卡写出之后。② 单卡→split（N≥2）旧 `<ID>` 卡不在孤儿面（regex `^{unit}-\d+$`），保持活跃；`workflow_verify.py:330,360-364` 的 `all_done` 要求全部 archived+completed ⇒ 收口被永久挡住。③ `RFC:85` 措辞「不在本轮 `<unit>` / `<unit>-NN` 集合内」有歧义。
- **修改建议**：① plan 在「本轮只产出单卡 `<unit>` 而 `<unit>-NN` 活跃卡存在」时 fail-closed 或先 WARN 再写；② `RFC:85` 改为「本轮实际产出卡 id 集合」并覆盖双向转换；③ 升级须知写明重跑必须带 `--requirement <落点>` 及 `--tasks` 删除后失败形态（unrecognized arguments exit 2）。

#### R2-M3 · split 模式把 `acs` 提取源从 requirement.md 换成 items.md 原文列 ⇒ 结构性空 AC 后果未处置

- **现象**：`RFC:80` `acs` 源 = 组标题 + items.md 原文列；现状单卡 AC 来自 `requirement.md` 全文（`workflow_plan.py:262-263,321`）；items.md 原文是需求原件逐字转录，AC 责任列与 delta 在确认稿。后果：① `render_prd_markdown:373` 写 `atlas-acceptance: none` ⇒ `validate_task_card.py:313-325` `card_none_fields_missing`/`card_none_illegal`（`atlas_check.py:107-109` 调度）；② finish E2E 关联门无 AC 直接 SKIP（`workflow_finish.py:646-648`）；③ `_warn_unclaimed_acs` 常驻 WARN + `affected_domains` 空退化（`workflow_dispatch.py:94-102`）。
- **修改建议**：① acs 候选源并入 requirement.md 对应段落或全文（保持单卡同源）；② 若坚持只用 items.md，须写明 `acs=[]` 的三后果与补齐路径（执行器补 AC / `none(reason=…;owner=…;due=…)` / E2E 门 SKIP 含义）并进残留风险；③ 明确 `_warn_unclaimed_acs` 去留。

#### R2-M4 · split.md 需转义感知解析，但 items.md 复用 `first_table`（不认 `\|`）——「同一口径」与「支持转义」互斥

- **现象**：`RFC:67` 要求 split.md 支持 `\|` 转义；`RFC:66/89/124` 要求 items.md 复用 `first_table`。实测 `workflow_verify.py:57-75` `first_table` 是 `s.strip("|").split("|")` 裸切：不认 `\|`、不要求分隔行、只取第一张表头含 needle 的表。若为 split.md 升级 first_table，会同时改变 verify/finish/progress 判据（与「不改 verify/finish 判据」冲突）；items.md 的错列风险被静默继承。
- **修改建议**：§2.1.1 明确 split.md 用新解析器（转义/多表/分隔行/列数 fail-closed），items.md 用 `first_table`（不认 `\|`、只取首张含「原文」表），把限制写进契约改动面；`first_table` 下沉只搬不改（finish/progress 导入面同步）。

#### R2-M5 · 契约 / 提示面 / 收口面遗漏 5 项（否决词登记撞判据⑦）

1. **契约条款漏项**：`rings/facts/reference.md:536`（§12.3③ 领取引用）需改；§12.1 节点文件表（`:513` 一带四件套）未登记 `split.md`。
2. **CLI 提示漏项**：`scripts/atlas_workflow.py:365`（plan 收尾）与 `:443-449`（dispatch 提示）仍教人「开工前在卡 requirement-items.md 写领取引用行」。
3. **否决词登记与判据⑦冲突**：`shared/closeout.md:21` 触发表要求否决词同批登记进 `tests/test_canonical_consistency.py` 判据⑦黑名单；若登记 `--tasks`，判据⑦扫面 `docs/**.md` 会在 `docs/guide/changelog.md:13/14/203/206` 历史镜像上立刻红，豁免锚固定 5 项不含新决策号。
4. **契约双写撞仓库面治理门**：`scripts/repo_surface.py:110-155` 扫 `shared/`、`rings/` 等 Markdown 正文块（`min_block_chars=120`、`duplicate_allow=[]`）——同一段 ≥120 字规范句同时写进 `shared/single-source.md` 与 `rings/facts/reference.md` ⇒ `仓库面治理` FAIL。
5. **提示面并行边界缺失**（与 R2-C1 同源）。
- **修改建议**：§3 补 5 行——① 补 reference §12.3③ 与 §12.1 节点文件表；② 改 `atlas_workflow.py:365,443-449` 提示；③ 否决词决策（不登记 `--tasks`，理由写进 DESIGN 行；或扩豁免锚并注释）；④ 契约双写改为「一处正文 + 另一处按名引用」，避免 ≥120 字整段重复；⑤ 指针段/quick-start 并行边界。

### Minor

| # | 问题 | 证据 | 建议 |
|---|---|---|---|
| R2-m1 | base 有 split.md 而落点为增量节点（无自己的 split.md）⇒ 走单卡；「不向上回退」未写 | `RFC:65,67` | §2.1.1 补一句不向 base 回退查找 |
| R2-m2 | N==1 split 的 tier 与 `依赖：` 守卫口径未定义 | `RFC:77,89,90`、`workflow_plan.py:309,331-333` | 钉死：split 存在即按组卡，不写 tier、requirement 正文不跑「依赖：」守卫 |
| R2-m3 | `split_source` 漏直填模式定义 | `RFC:86`、`atlas_workflow.py:352-353` | 写成 `requirement` = 给了 `--requirement`（落点或直填）且无 split.md |
| R2-m4 | 「多张候选表」未定义；标题不得复制正文不可机判 | `RFC:67,71` | 候选表 = 表头逐字等于 `组\|条目\|依赖\|标题` 的表，≥2 张即 PlanError；标题纪律降人读 |
| R2-m5 | BOM：`utf-8` 保留 `\ufeff` ⇒ 表头逐字比对假失败 | `RFC:67`、`workflow_plan.py:486` | 用 `utf-8-sig` 或 BOM 计入 fail-closed 文案 |
| R2-m6 | 预填来源路径含空格时 `SOURCE_REF_RE` 不匹配 | `workflow_verify.py:54`、`workflow_plan.py:1199-1204` | 预填前校验逻辑路径无空白，否则 fail-closed 提示 |
| R2-m7 | plan 漏领节点级 vs verify 漏领谱系级口径差未说明 | `RFC:72`、`workflow_verify.py:399-423` | §2.1.1 写明两者口径差与含义 |
| R2-m8 | `first_table` 下沉后 finish/progress 导入面未列 | `RFC:89,124` | 补「verify 保持 re-export，finish/progress 导入不变」或同批改 |
| R2-m9 | 排版提示在 split 模式仍会打印 | `RFC:88`、`atlas_workflow.py:288-293` | split 模式抑制该提示 |
| R2-m10 | DEF dropped 条目必填字段未给；tier 退役未按七类面覆盖 | `RFC:131`、`shared/schemas/deferred.json`、`global-rules.md:85-91` | §3 给出 surfaces/closeout.kind 与 why |
| R2-m11 | 升级须知未写 `--tasks` 删除失败形态与在途卡 tier 消失致预算回落缺省 2 | `RFC:92,107-108`、`workflow_causes.py:170,253-263` | 升级须知补两行 |
| R2-m12 | 测试迁移清单漏 `test_plan_rejects_dependency_declaration_in_single_card`（`:191-197` 断言 `--tasks`） | `RFC:129-130` | 加入迁移清单 |
| R2-m13 | 跨节点 ID 报错指出来源节点需实现时只读搜谱系 | `RFC:66` | 落刀用 `requirement_lineage_nodes` 只读搜索 |

---

## 3. r2 事实断言核验

r2 取证与连带面锚值逐条实测通过（`workflow_plan.py:265/272`、`atlas_workflow.py:1346/1402`、`single-source.md:45/76`、`workflow_verify.py:301-321`、`reference.md:530`、`workflow_plan.py:777-789`、作用域证据、测试名 25/26、DEF-20261221-01、golden 4 夹具、ledger/map/eval 工具、gates 计数 236）；后置登记门实跑 0 命中。**无虚报**；问题全部落在设计自洽与收口面。

---

## 4. 与用户三条拍板 / 单源符合性

| 项 | 判定 |
|---|---|
| ① split.md 放 requirements/<slug>/split.md | ✅ 每节点一份，未推翻 |
| ② `--tasks` 真删 | ✅ 删除清单基本穷尽，缺 QUEUE:108 历史锚判定与 R2-M5 5 项 |
| ③ 整体发版 | ✅ |
| 单源 | ✅ 方向正确；**弱点在 R2-M1 覆盖语义与 R2-M2 旁路重跑** |
| 不违反单源最强反方 | 成立；不是第二份正文 |

---

## 5. 可行性、可逆性、验收

- 可复用机制齐备；主要成本 = R2-M1/M2/M3/M4/M5。
- 不可逆面三处：派生视图重写覆盖人工行（R2-M1）、无 requirement 重跑覆写既有 `<ID>` 卡 `prd.md`（R2-M2）、`--prune-orphans` 真删 todo 子卡。建议 §2.3 写明「本轮新增破坏性写只有派生视图重写，孤儿默认只报告」。
- 测试覆盖够；缺 R2-M1/M2/M3 三组用例。

---

## 6. 最终结论

**需修订（不可直接落刀）**。必须修：R2-C1、R2-M1、R2-M2、R2-M3、R2-M4、R2-M5；建议同批 R2-m2/m8/m10/m11/m12。方向成立。
