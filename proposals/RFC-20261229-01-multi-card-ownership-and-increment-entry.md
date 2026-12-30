# RFC-20261229-01 · 多卡归属与增量入口六缺陷（封口门卡面放行 / 回推按卡归属 / 旧冲突清账 / AC 认领与域推断 / `--unit` 口径 / plan 落点解析，r3）

> 提案编号：`RFC-20261229-01`（r3：r1 双评 27 条 + r2 复评 9 条全部处置；**A 路 r3 确认「通过」、B 路 r2 复评「修后通过」且 r3 已按其建议修订——双评收敛**）
> 提案作者：@sunwenzhe（起草：agent）
> 关联状态：**已定案（Accepted）· 双评收敛 + 维护者拍板 · 已落并推送**（落刀 2026-12-29 → 2026-12-30，记录见 §7；提交见 §7.6，已在 `origin/main`；发版与关闭 issue 未做）——r1：A 需重大调整 / B 修后通过 → r2 复评：A 修后通过（13/14）/ B 修后通过（13/13）→ r3：A 确认通过（14 句探针全对 + A-M8 闸实测）→ 落刀批 fresh-context 独立审查：修后可合入（Major 1 / Minor 6，全部处置，§7.4）
> 维护者复核委托原话（2026-12-29 会话，步骤 3 高风险档）：「我没法复核，你自己复核吧，不是有一个atlas-playground项目吗」——agent 在自养宿主做真实终端复核，留痕按「维护者委托」口径，不记为人工亲测
> 关联 issue：`sunwenzhe-git/atlas#152`（design-conflict）、`#153`（bug）、`#154`（bug）、`#155`（tool-semantic），均 §15 类别 4
> 维护者授权原话（2026-12-29 会话）：「https://github.com/sunwenzhe-git/atlas/issues，修一下这些bug」——授权范围 = 修这四个 issue
> 维护者拍板原话（2026-12-29 会话，看过 r1 方案一览后）：「合理就行」；提交授权原话：「可以提，给你权限」——方案方向已拍；r1→r2 的修订全部在已拍方向内（缩小改动面或补安全阀），无升级项
> 演进车道：**慢车道**（`_support/workflow_finish.py`、`_support/workflow_progress.py`、`_support/bug_backflow.py`、`_support/bug_record.py`、`_support/workflow_plan.py`、`_support/recall.py`、`_support/change_set.py`、`scripts/atlas_bug.py`、`scripts/atlas_workflow.py`、`templates/bug/record.schema.json`、`patches/project-wiring/agent-pointer.md`、`skills/atlas-change/SKILL.md`、`rings/facts/reference.md`、`shared/gates.md`、`duty-review/QUEUE.md`、`duty-review/bugs.md`、`tests/`）
> 影响范围：共享内核 (`_support`) | 脚本工具 (`scripts`) | 模板 schema (`templates`) | 环契约 (`rings`) | 装配指针段 (`patches`) | 技能面 (`skills`) | 门册 (`shared/gates.md`)
> 评审留痕：`proposals/REVIEW-20261229-01-a-multi-card-ownership-and-increment-entry.md` / `proposals/REVIEW-20261229-01-b-multi-card-ownership-and-increment-entry.md`（r1）；处置见 §6；步骤 3 独立代码审查（落刀批）= `proposals/REVIEW-20261229-01-c-multi-card-ownership-and-increment-entry.md`，处置见 §7.4
> 决议记录：不适用（非门类：无新增门、无 WARN 升 FAIL；子案 A/B 是**收窄**既有 FAIL 的触发面，按 `shared/global-rules.md` §6 四段变异 + M 钉登记，编号落刀时按 `shared/gates.md` 现有上限顺延，本稿不预铸）

---

## 0. 一句话

四个 issue 报了六个缺陷，全部复现成立；#152「两道门双向互斥」的主张经复现**不成立**，真实病灶是卡面文件进暂存面被封口门判红（命中 `RFC-20261223-05` §2.6 立的观察项升室判据）。六个子案都是补既有裁决留下的缺口，不推翻任何已落决策。r1 双评抓出三处安全阀失效（C 事务层 / C 判据基准 / D-2 否定词），r2 已全部修进设计。

## 1. 现象与取证 (The Problem & Evidence)

复现脚本在 `/tmp/atlas-repro-152-155/{gates,backflow}/`（只读复现，未改仓内文件；宿主夹具照 `tests/test_atlas_workflow.py:3426` 与 `tests/test_bug_backflow.py:59` 搭；两路评审各重跑一遍，输出一致）。行号为源仓 `f0dd0e7` 实况；issue 写的是装配后 `.atlas/` 副本行号，同文件去前缀后一致。

### 1.1 子案 A（#152）· 卡面进暂存面 ⇒ `scope_stale`

**触发形态**：任务卡面 `.atlas/tasks/<unit>/**`（或 finish 归档后的 `.atlas/tasks/archive/<YYYY-MM>/<unit>/**`）进了暂存面，而独立审查的实审集只含产品代码。

```text
staged: ['.atlas/tasks/T-A/implement.jsonl', '.atlas/tasks/T-A/prd.md', '.atlas/tasks/T-A/task.json', 'server/a.py']
_scope_matches -> ok=False
reason: 暂存面多出实审集之外的非审查产物路径：.atlas/tasks/T-A/implement.jsonl .atlas/tasks/T-A/prd.md .atlas/tasks/T-A/task.json（纳入实审需重新审查）
```

代码锚：`_support/workflow_finish.py:317`（`extra = staged - recorded`）、`:333-336`（`extra_other` = extra 中不以审查产物前缀开头且不在 `allowed_extra`）、`:362-364`（报错）、`:375-382`（尾部放行：`extra_bug` / `absorbed` 两个 True 分支之后是「整体摘要不一致（罕见）」catch-all）。审查产物前缀只有 `product/reviews/`、`product/e2e/reviews/`（`_support/layout.py:533-539`），`.atlas/tasks/` 不在其列。

**与 issue 主张的差异（复现否定「双向互斥」）**：

| 场景 | 封口门 | 新鲜度门 | 结论 |
|---|---|---|---|
| A、B 两卡代码都暂存，审查覆盖 A+B，卡面不暂存 | `True` | `PASS` | **两门同时过**——指针段 `patches/project-wiring/agent-pointer.md:19-20` 推荐路径走得通 |
| 只暂存 A，B 留在工作树 | — | `FAIL`「未申报的未暂存/未跟踪改动（server/b.py）」 | `RFC-20261221-01` §2.1 硬边界 1「同一工作树一次只推进一张卡」的预期拦截，非缺陷 |
| A、B 都暂存，审查只覆盖 A | `False`「多出…server/b.py」 | — | `rings/facts/reference.md:541` 末段与 `agent-pointer.md:20`「每张卡 verify 审的是整个暂存区」的预期行为，非缺陷 |
| **卡面进暂存面，审查不含卡面** | `False` | — | **真病灶**（本子案） |

finish 自身不对卡面做 `git add`；但卡面已在索引时，`_reindex_archived_card`（`_support/workflow_finish.py:1212-1229`，`git update-index`）会把它们迁成 `.atlas/tasks/archive/…` 的 7 个索引项——与 issue 实测「多出 7 个文件」数目吻合。交错路径下 verify B 若审查不含归档路径，同样落 `extra_other`（函数级复现：`暂存面多出实审集之外的非审查产物路径：.atlas/tasks/archive/2026-12/T-A/task.json`；与 G1 同走 `extra_other` 分支，**同构样本，不作留出集**，见 §4.5）。

**既有裁决**：`RFC-20261223-05` §2.6「本批明确不做：修改 finish `_scope_matches` / `review_allowed_extras` 放行暂存 `.atlas/tasks/**`……仍按既有 `extra_other` 指引 unstage」，同节立观察行 `duty-review/QUEUE.md:104`「升室判据：任一真实采纳仓因暂存 .atlas/tasks/** 被 finish 判 scope_stale ≥1 例」。#152 实测即该例 ⇒ **升室，由本子案承接**。

### 1.2 子案 B（#153-1）· 回推快照不按卡归属

**触发形态**：暂存区同时含本节点实现 `src/login.py` 与另一卡文件 `server/other.py`（含路由字面量 `"/api/other-thing"`）。

```text
fingerprint_excludes: ('.atlas/tasks/', 'product/requirements/demo-req/bugs/BUG-20261229-01')
task_paths(root, "BUG-20261229-01"): []          # record.id 恒为节点目录名，与任务卡 id 无同 ID 约定
implementation_files paths: ['server/other.py', 'src/login.py']
conflict: {"path": ".../BUG-20261229-01/requirement.md", "old": "", "new": "/api/other-thing",
           "reason": "代码新增行为标识符 /api/other-thing，文档/AC/E2E 无对应", "status": "open"}
```

代码锚：`scripts/atlas_bug.py:463-466`（只传 `exclude_prefixes`，不按卡过滤）、`_support/bug_backflow.py:355-360`（`fingerprint_excludes` = `.atlas/tasks/` + 本节点前缀）、`:733-751`（新增强锚未命中文档 ⇒ `add_pending(target_doc, 1, "", token, …)`，`target_doc = docs[0]` = 本节点 `requirement.md`，`:748`）。签这类冲突要在确认稿里插入含该路由的文本（`_decision_replacements` 要求 `old` 非空且唯一，`scripts/atlas_bug.py:155-156`；`:939` `text.count(old) == 1`），即污染无关确认稿。`source_snapshot` 的六个生产调用点 = `scripts/atlas_bug.py:465,512,518,543` + `_support/bug_backflow.py:1222`（solution 分支）、`:1253`（`validate_backflow`）。

### 1.3 子案 C（#153-2）· 旧 open 冲突不清账

**触发形态**：首跑两文件都暂存（落下含 `/api/other-thing` 假冲突的 3 条 open）→ `git restore --staged server/other.py` → 重跑。

```text
== run #2 == record.source implementation_files: ['src/login.py']
fake conflict still present: True   status: open
record['impact'] pending for fake conflict: 0        # impact 整体替换，pending 已消失
partial decisions cover 2 of 3 -> RAISED: 决策未覆盖全部 conflict：conflict-657544145c84
```

代码锚：`scripts/atlas_bug.py:515`（`record["impact"] = impacts` 整体替换）、`:521-529`（`merged` 以旧 `conflicts` 起底，只覆盖本轮出现的 id，**无删除/降级分支**）、`:169-174`（`open_ids - covered` 非空即拒）。`CONFLICT_STATUSES = ("open", "resolved")`（`_support/bug_record.py:23`）、`templates/bug/record.schema.json:74` enum 同为两值；ready/applied 的 `const: resolved` 在 `:209`；needs_decision 须含 open 在 `:230-238`。

### 1.4 子案 D（#154）· 「语义不变」行被认领 + 域 slug 推断错

**触发形态**：确认稿正文写「AC-AAA-001 语义不变，本卡不改」；产品事实域文件 `product/facts/aaa-bbb-facts.md` 定义 `AC-AAA-001`；requirement.md 机器行 `**affected_domains**：aaa-bbb`。

```text
scan_known_acs: {"AC-AAA-001": "product/facts/aaa-bbb-facts.md"}
read_requirement_fields affected_domains: 'aaa-bbb'
decompose_requirement -> acs: ["AC-AAA-001"]   affected_domains: ["aaa"]
plan JSON requirement.affected_domains: ["aaa-bbb"]   # 摘要读机器行
task.json affected_domains: ["aaa"]                   # 落卡用 AC 推断 ⇒ 自相矛盾
```

代码锚：`_support/workflow_plan.py:455-459`（单卡 `acs = _mentioned_acs(text, known_acs)`）、`:527-528`（`_mentioned_acs` 纯 token 边界匹配，不看语义）、`:548-555`（`_infer_domains` 取 AC 编号第 2 段小写当域 slug）、`:465`/`:510`（`affected_domains = _infer_domains(item_acs)`）、`:2179`/`:2214`（落 task.json 取 `task["affected_domains"]`）。`read_requirement_fields`（`:704-724`）只被缺字段 WARN（`:811-816`）与 JSON 摘要（`:842-871`）消费，**落卡不用它**。同一 AC 中段算法还被 `_support/recall.py:12,416` 导入并写进 `dispatch-manifest.json` 的 `domains.ac` / `domains.union`（`:483-488`）。契约口径 `rings/facts/reference.md:569`（`affected_domains` 行：「新功能无旧 AC 时必须显式填写，不得从空推断默认『通用』」）；`:568` 是 `primary_domain` 行（「只能由显式 `affected_domains` 推导」的主语是 `primary_domain`）。

### 1.5 子案 E（#155-1）· `--unit` 文案与校验冲突

```text
atlas change --unit demo-req --requirement demo-req#R-01 --report x.md --stage prod --dry-run --json
  -> rc 1  "requirement.md 类型必须为需求变更或缺陷"      # 解析到父 base，进既有落点分支的类型门，不走 bootstrap 引导
atlas change --unit some-new-slug ...   -> rc 2  "增量节点编号非法：'some-new-slug'（须为 CHG-YYYYMMDD-NN）"
atlas change --unit BUG-20261229-02 ... -> rc 2  "增量节点编号非法：'BUG-20261229-02'（须为 CHG-YYYYMMDD-NN）"
atlas bug     --unit BUG-20261229-02 ... -> rc 0  {"status": "preview", "would_create": true}
atlas change --unit legacy-chg --requirement demo-req#R-01 --stage integration --dry-run --json
  -> rc 2  status: conflict                                  # 旧顶层变更节点：合法回推，--requirement/--stage 均被消费
```

代码锚：`scripts/atlas_bug.py:319`（`必须提供 --unit <slug>`）、`:341-342`（「此处 --unit 为落点 slug」）、`:352`（`bootstrap_defect(root, args.unit, …)`）、`:374-381`（既有落点分支：`:376-378` 类型门、`:379-381` `--requirement` 一致性硬校验）、`:406-407` / `:427-431`（`--stage` 写入 `record["stage"]`）、`_support/bug_backflow.py:135-171`（裸 slug 必须 fullmatch `BUG-/CHG-YYYYMMDD-NN`；含 `/` 必须 `<base>/<container>/<ID>`）。**既有落点分支里 `--requirement` 与 `--stage` 都被消费，只有 `--report` 未被读取**（r1 写「静默忽略」有误，r2 更正）。`atlas change` 默认 `kind="需求变更"`（`scripts/atlas_change.py:17`），`BUG-` 编号按 `CHG-` 校验必败。

同口径文案位置：`skills/atlas-change/SKILL.md:10,12,35,40`；`patches/project-wiring/agent-pointer.md:22`（`--unit <落点slug>`，装配进采纳仓 AGENTS.md）。

### 1.6 子案 F（#155-2）· plan `--requirement` 不认两段逻辑形态

```text
product/requirements/demo-req/bugs/BUG-20261229-01            -> ok
product/requirements/demo-req/bugs/BUG-20261229-01/requirement.md -> ok
BUG-20261229-01                                              -> ok
demo-req/bugs/BUG-20261229-01   (项目根下无此目录)            -> 需求落点引用无法解析：…（需求直填文本/普通文件通道已退役）
demo-req/bugs/BUG-20261229-01   (项目根下有同名目录)          -> 需求落点路径非法：…（须位于配置资产根的 requirements/<slug>/）
```

代码锚：`_support/workflow_plan.py:1510-1564`（`resolve_requirement_argument`：目录/文件直判 → `resolve_requirement_root(root, root/text)` → `:1537` 含 `/` 或 `\` 即 absent，**不试 requirements 根相对**）、`:1653-1698`（`resolve_requirement_root` 原生支持 `<base>/<container>/<ID>`、`archive/<YYYY-MM>/<base-slug>` 三段与 `archive/<YYYY-MM>/<base>/<container>/<ID>` 五段）、`scripts/atlas_workflow.py:348-362`（`path_like` 只认 `requirements/` / `<assets>/requirements/` 前缀，否则挂「退役」后缀）、`:363-368`（布局校验 None 即 die，不回落；`LayoutError`/`OSError` 另一分支）。四个调用点 `:333,1986,2020,2076`（plan / fact-snapshot / sync-changes / preview）。

**与 issue 主张的差异**：issue 说「传相对项目根真实存在的目录」报「退役」——复现显示该形态报的是「路径非法」；报「退役」的是**不带资产根前缀的两段逻辑形态**。但缺口真实：`<base>/<container>/<ID>` 是仓内既有的引用形态（`_increment_destination` 接受它作 `--unit`，`_support/bug_backflow.py:153-160`），plan 入口却不认，且报错把它误导成「直填文本退役」。

---

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)

**A · 封口门把 `.atlas/tasks/**` 当流程产物放行（含尾部放行条件）；progress 同判；指针段补一句口径；按卡隔离明确不做。**
- `_scope_matches`：`extra` 中以 **`.atlas/tasks/`（带尾斜杠）** 开头的路径单列为 `extra_card`，不进 `extra_other`；尾部放行条件由 `if not parts and extra_bug` 改为 `if not parts and (extra_bug or extra_card)`——否则仅多出卡面时会落到 `:380-382` 的「整体摘要不一致（罕见）」catch-all 仍判红（r1 漏了这一环，A-M1 / B-m2）。
- `_support/workflow_progress.py:328` 的同一分类同步剔除卡面；其尾部在 `parts` 为空且 `staged_set != recorded` 时已返回「未漂移」（`:378-380`），补一条「同一暂存面 progress 与 finish 同判不漂移」断言钉住（r1 引 M327「两侧不分叉」指代错位——M327 钉的是 verify↔finish 回推产物白名单，本条另立）。
- 多树口径：成员树路径形如 `<member>/.atlas/tasks/...` 不命中根相对前缀，保持红（保守，不扩面）。
- 放行理由：封口门的职责是「进提交的产品代码与需求文档要么被审过、要么是有记录的产物」；卡面是 Atlas 自己的流程产物，审查者本就不审它，新鲜度门对 `.atlas/` 也早已豁免（`scripts/refresh_structure.py:62-73`）。产品代码的逐文件内容/模式校验、`missing`、审查产物拦截均独立于 `extra_other`，`.atlas/` 之外的路径不可能借卡面前缀逃审——覆盖要求零削弱（G2(c) 仍红）。
- 指针段 `agent-pointer.md:19` 句末补「其它卡的产品代码也要一并暂存，留一半在工作树会被 finish 的新鲜度门拦」（与 E 的 `:22` 改动共用同一次 golden 重录）。
- **明确不做**：按卡隔离门禁作用域（issue 方案 a/b）。依据 = `reference.md:541` 末段与 `agent-pointer.md:20` 定案的「每张卡 verify 审整个暂存区」（冗余但不漏审）；真并行走已落的 worktree（`agent-pointer.md:21`，2026-12-24 试点）。`RFC-20261221-01` §2.1 硬边界 1「同一工作树一次只推进一张卡」维持。要改为按卡隔离属 DR1 重案，#152 未提供新证据（实测的红在 A 落地后全部可按指引走通）。

**B · 回推快照只排除「被活跃的其它任务卡认领、且本节点关联卡未认领」的暂存路径；过滤在 diff / 非 blob / sha 之前生效。**
- 新 helper `owned_source_snapshot(root, req_root, mode, base, artifact_paths, *, trees, exclude_prefixes, head)`：**唯一输入身份 = `req_root`**（r1 写 `--unit` / `task.id` 混用，会让写入侧与验证侧关联卡集合不同，A-M3）。所有调用点都从 `req_root` 推导：
  - 关联卡 = **活跃未归档**卡（`load_tasks(include_archived=False)`）中 `requirement_root` 指向本节点者（比较经 `logical_requirement_root_ref` 归一，不拿归档实体路径裸比）；`self_claimed` = 其 `paths` 并集；
  - 其它卡 = 活跃卡中非关联卡；`other_claimed` = 其 `paths` 并集；
  - **排除集**：`self_claimed` 为空（无关联卡或关联卡无 `paths`）⇒ 排除集为空、行为同现状（显式短路，不靠集合差公式——`∅` 做被减数时公式结果不同）；否则对**每个暂存文件逐一**判「命中任一其它卡 pattern ∧ 不命中本卡任一 pattern」求差（不是 pattern 字符串相减；目录前缀重叠同语义）。r1 §2.1 与 §2.2 表述不一致，r2 写死。归档卡的 `paths` 是死声明，不计入（A-M2：仅被归档卡声明的文件必须留在视野）。
- 生效位置：排除集以**精确文件路径**并入底层 `source_snapshot` 的 `artifact_paths` 参数，在 `:473` 非 blob 判定与 `:480` 文件收集之前剔除——diff 范围、非 blob 拒绝（其它卡暂存的 symlink/gitlink 不再炸本节点回推）、`sha256` 计算都在过滤之后，hash 与文件列表自洽（A-M3 ②、B-M1 ④）。solution 分支（`_support/bug_backflow.py:1222`）`implementation_files` 恒空，helper 不介入。
- 等价判定：`source_equivalent` 增 `ownership_excluded` 参数，对 `record_source.implementation_files` 剔除同一排除集；**两个调用点**（`scripts/atlas_bug.py:470` 的 `_same_source`、`_support/bug_backflow.py:1260` 的 `validate_backflow`）同步传参——漏传 `:470` 会让存量 applied 记录复跑时失去幂等短路（B-m5）。存量已 applied 且暂存含其它卡文件的记录不会被误判 stale（A-M3 ①、B-M1）。
- 输出：排除路径打 stderr WARN，并进**五处** `_emit` payload 顶层键 `out_of_scope_staged`（`scripts/atlas_bug.py:487-488` applied 早退、`:551-553` dry-run、`:563-564` `unchanged: True` 幂等早退、`:570-572` conflict、`:592-596` 成功；不进 record）。
- 匹配语义单源：卡 `paths` 可写 glob（指针段 `:16` 标 `<glob...>`），归属过滤直接 `from _support.workflow_context import hit_path` 复用既有单源（`_support/workflow_context.py:252`；`workflow_progress.py:34` 与 `scripts/atlas_review.py:275` 本就从那里 import，`bug_backflow.py:27` 已有该模块 import）——不搬函数、`change_set.py` 零改动（r2 写「落位 `change_set.py`」会让既有 import 方断裂，A-m5 / B-M9；两路处置建议不同，取改动面更小的 B 路方案）。`change_set.scope_paths` 的严格语义（`/` 结尾前缀 / 文件精确）不动。
- **安全阀**：无主路径（不属于任何活跃卡）一律留在视野——本节点无关联卡、或关联卡 `paths` 为空 ⇒ 排除集为空、行为同现状。

**C · 旧 open 冲突只在「无决策文件的分析跑」转 `obsolete`；事务落盘只刷本轮签字的 `open`。**
- 合并层（`scripts/atlas_bug.py:521-529`）：**仅当 `not args.decision_file`**，旧条目 `status == "open"` 且 id ∉ 本轮 `conflicts` ⇒ 置 `obsolete`，条目与 reason 原样留痕。带 `--decision-file` 的跑沿用现状合并（只覆盖本轮出现的）。
  - 为什么必须限定分析跑（A-C2）：带决策文件时 `analysis_source` 排除了签字目标文档（`:507-514` `analysis_artifacts |= decision_paths`），由该文档 diff 引发的其它真冲突本轮不产出；若在此时按「本轮没出现」判 `obsolete`，它们会被豁免签字一路落到 `applied`（评审实测 D = `product/facts/auth-facts.md` 暂存删除某 AC 行、决策只覆盖其中一条，终态 `applied` 且 `validate_backflow findings: []`，而确认稿仍引用该 AC）。分析跑的快照不含 `decision_paths`，「本轮没出现」才等价于「已失效」。
  - 带决策跑遇到未覆盖的旧 open 时，`_decision_replacements` 的报错补一句引导：「若其中有本轮已不再产生的旧冲突，先不带 `--decision-file` 重跑一次分析」。
- 事务层（`_support/bug_backflow.py:985`）：`record["conflicts"] = [{**item, "status": "resolved"} if item.get("status") == "open" else item …]`——只把本轮签字覆盖的 `open` 置 `resolved`，`obsolete` 与既有 `resolved` 原样保留（r1 漏改，A-C1 / B-C1：原行无条件全量刷 `resolved`，随后 `write_record` 校验「resolved 缺 decision」失败整体回滚）。`:974-976` 只对 open 做文档检查、`:986-987` impact 全量改 action，均不需要动。
- `resolved` 条目沿用 `RFC-20261223-05` §2.2 的保留逻辑；冲突之后重新出现（文件加回暂存）⇒ 分析跑覆盖回 `open`（旧状态非 `resolved`，不走保留分支）。
- 配套：`CONFLICT_STATUSES` 与 `templates/bug/record.schema.json:74` enum 加 `obsolete`；`:209`（ready/applied 时 conflicts 状态）由 `const: resolved` 改 `enum: [resolved, obsolete]`；`:230-238`（needs_decision 须含 open）不变；`_support/bug_record.py:541-559` 的 open / needs_decision 判定不变（obsolete 不是 open、不需要 decision）。`tests/test_bug_record_schema.py:125` 的 `const == "resolved"` 断言改为 enum 断言。
- `RFC-20261223-05` §2.4「所有 open conflict 必须覆盖」零削弱：分析跑转 `obsolete` 的判据是「本轮 `analyze_impact`（快照未因决策文件排除签字目标文档，仍按既有规则排除 `existing_artifacts` 与 B 的它卡认领路径）没有产出它」；带决策跑不转。

**D · 域归属以机器行为准、推断只作带 WARN 的建议默认值；AC 认领跳过「精确不变短语 ∧ 无肯定认领动词」的分句并持久可见；新增机器行撤销。**
- D-1 `affected_domains`（r1 规则撞了「键在值空 = 已声明空」契约且未定义反查不到的落点，B-M5）：
  - 机器行**键在有值** ⇒ 以既有 `_parse_domain_list`（`_support/workflow_plan.py:895-900`，顿号/逗号切分）取值为准；
  - 机器行**键在值空** ⇒ 尊重已声明空 `[]`，不反查；
  - 机器行**键缺** ⇒ 按 AC 定义所在域文件反查真实 slug 作建议默认值 + stderr WARN「由 AC 定义所在域反推（建议值），请在机器行显式确认」；
  - 反查限定 `lay.facts_dir` **直属**且文件名匹配 `<slug>-facts.md` 的来源（`scan_known_acs` 用 `rglob` + `setdefault`，`README.md` 或子目录 md 不算域文件）；反查不到 ⇒ `[]` + WARN。
  - 空值渲染口径如实：`prd.md`「影响业务域」对空值显示「通用」是 `:566` / `:2075` 的既有行为，本 RFC 不改它，WARN 里提示补机器行（`reference.md:569` 的「不得从空推断默认通用」针对的是新功能无旧 AC 的场景，由 WARN 承接）。
- 新函数 `resolve_ac_domains(root, acs)` 承载反查；plan 的 `:465` / `:510` **与 `_support/recall.py:416`** 都改用它，`_infer_domains` 删除（r1 写「删」却没看到 `recall.py:12` 的模块级导入，会 `ImportError` 拖断 `workflow_dispatch` 导入链；而若本地复制旧函数绕过，AC 中段推断会继续静默写进 `dispatch-manifest.json` 的 `domains.ac` / `domains.union`——A-M4、B-M3）。
- D-2 `_mentioned_acs` 改**分句组级**判定（r1 的整行 + 16 词子串匹配会误吞「修改既有 AC-X 的校验规则」这类认领句；r2 的分句 + 「无肯定动词」又被「AC-X 行为不变，仅调整超时上限」证伪——逗号把 AC 所在分句与动词所在分句切开，前者「无动词」即跳过，仍漏认领；而 `task.json.acs` 缩水会直接缩小 finish 的 E2E 红门检查范围，评审实测 `red` 用例从 FAIL 变 PASS——A-C3、B-M6）：
  - 切分：按 `。；;，,` 与换行切分；**`|` 不作切分符**（否则表格里 AC 单元格与写「语义不变」的描述单元格分家，否定语义永远到不了 AC）。
  - **AC 归属窗口**：含某 AC token 的分句，其判据范围 = 该分句 **加上其后连续的不含任何候选 AC token 的分句**（遇到下一个含候选 AC token 的分句即停——天然保护「AC-A 语义不变，本卡实现 AC-B 的重试」这类同行多 AC 互不串扰）。
  - 判定：窗口内 AC token 不认领，当且仅当窗口**命中精确不变短语闭集** 且 **剥离全部命中的不变短语后**的剩余文本**不命中肯定认领动词闭集**。先剥离再查动词——否则闭集自带的「不做修改」会被 `修改` 自己打败（「做」不是「不」，负向后行挡不住）。
  - 精确不变短语闭集（代码常量为唯一源）：`语义不变`、`行为不变`、`逻辑不变`、`保持不变`、`维持不变`、`不变`（后接分隔符 / 结尾 / 右括号，排除「不变量 / 不变式」）、`保持原样`、`维持原状`、`不做修改`、`不修改`、`不改动`、`不改`、`非本卡范围`、`非范围`、`不在本卡`、`不在范围`、`范围外`、`不涉及`、`不受影响`、`不影响`。`既有 / 沿用 / 保持 / 维持` 单词不是否定词。
  - 肯定认领动词闭集（代码常量为唯一源）：`实现`、`修改`（负向后行同时排除 `不` 与 `做`）、`新增`、`支持`、`满足`、`覆盖`、`完成`、`交付`、`重构`、`重写`、`优化`、`调整`、`修复`、`变更`、`扩展`、`微调`、`收紧`、`放宽`、`缩短`、`延长`、`减少`、`增加`、`替换`、`删除`。
  - 两个闭集以 `_support/workflow_plan.py` 的代码常量为唯一真相源；`rings/facts/reference.md` §12.3 只写规则与常量指针，**不抄词表**（两份裸清单无对账必漂移，B-m7）；测试断言常量含关键样本并钉住 r1/r2 全部探针句。
  - 误判方向如实：含动词的不变声明（「AC-X 行为不变（仅重构内部实现）」）会认领 = 现状；窗口剥离后仍不含任何动词的修改描述才可能被跳过，而它须同时含精确不变短语——残余 = 未收进动词表的修改措辞配「X 不变」句型，`skipped_acs` 让它可复核；finish 侧不对认领全集对账是既有缺口（见下方明确不做）。**落刀批独立审查 M1 更正**：r3 词集漏了「改为 / 改成 / 补上 / 换成 / 只调 / 更新」等**常见**修改表达，「AC-X 语义不变，仅把超时上限改为 5s」这类真实认领句被误跳（实测 `task acs: []`）——残余面比「生僻词」大；落刀批把常见修改 / 替换 / 删改 / 开关表达与「调 / 改 / 换 / 删 / 补 / 加 / 拆」单字扩入 `AC_CLAIM_VERBS`（多收只会多认领 = 回到修复前行为，漏收才缩小 E2E 红门范围），并把审查者全部探针句钉进 `test_plan_ac_claim_window_rule`。残余仍如实存在：`skipped_acs` + stderr WARN 是**必须人工过目**的复核面，不可静默放行。
  - 可见性：plan JSON 增 `skipped_acs: [{ac, line, snippet}]`（结构化信号）+ stderr WARN——不写入 `task.json`，不称「持久」（A-m6）；`_warn_unclaimed_acs` 收到的是 `{s["ac"] for s in skipped_acs}` 字符串集合（它按 `ac not in skip` 比较，直接传 dict 列表恒不匹配），不再对被跳过的 AC 报口径矛盾的「未被任何组认领」。
  - 拆分路径（`:502-504`）共用同一函数：组标题与 `items.md` 原文列同样按窗口规则跳过不变声明 AC（区别于修复前的纯 token 匹配）；`items.md` 原文「逐字不改写」（`reference.md:514`），用户无法改写规避——概率低，但 §2.3 登记为行为变化并补 split 用例。
- **明确不做**：(1) 新增 `**认领 AC**：` 机器行（r1 D-3）——它的唯一动机是给 D-2 的粗粒度误跳打补丁，还要扩 `REQUIREMENT_FIELD_KEYS`（连带 `tests/test_atlas_workflow.py:3820`、`reference.md:630`、`shared/single-source.md:78`、`shared/gates.md:64` 四处 12 键硬钉）且在 split 路径下作用域未定义（A-M5）；D-2 收窄到分句后，WARN 引导改为「把本卡认领单独写一行」即可零成本消除误跳。(2) finish 侧对「认领全集」的独立对账门——`task.json.acs` 漏了就没有 E2E 检查是既有缺口，属门类变更，本 RFC 只以 `skipped_acs` 可见信号缓解，不新增门。(3) 单卡路径 AC 来源整体收敛到 `items.md`（issue 方案 a 前半）。

**E · `--unit` 文案对齐 + 类型门报错点换引导 + kind 前缀双向提示。**
- 文案：`skills/atlas-change/SKILL.md:10,12,35,40`（r1 漏 `:10`）、`patches/project-wiring/agent-pointer.md:22`、`scripts/atlas_bug.py:319,341-342` 统一为「新建增量节点：`--unit` 传**新节点编号**（缺陷 `BUG-YYYYMMDD-NN` / 需求变更 `CHG-YYYYMMDD-NN`），父落点由 `--requirement` 推导；回推既有变更/缺陷节点：传节点编号或路径」。
- 防呆（r1 用「父目录名 ∉ {bugs, changes}`」代理「目标是 base」，会误伤契约保留的旧顶层变更/缺陷节点 `product/requirements/<slug>/`——其父目录名是 `requirements` 但类型合法、`--requirement`/`--stage` 都被正常消费；A-M6 / B-M7）：改为在**既有类型门报错点** `scripts/atlas_bug.py:376-378` 加分支——`declared ∉ REPORT_PATH_CHOICES` 且带 `--requirement`（新建意图）⇒ 换成引导文案「`--unit` 指向既有需求 `<path>`（类型 = `<declared>`），不是可回推的变更/缺陷节点；新建增量节点请把 `--unit` 改为新节点编号（`BUG-/CHG-YYYYMMDD-NN`），父落点由 `--requirement` 推导；回推既有变更/缺陷节点请传其节点编号或路径」。不新增独立分支，旧顶层节点（类型 ∈ 闭集）不进此报错点、零影响。实现细节：分支条件保留 `not field_findings`（`类型` 重复等字段错误仍报原始 `field_findings`）；`declared` 为 `None`（base 省略 `类型` 字段，`reference.md:529` 允许）时文案占位显示「初始需求」。
- 不再写「回推该 base 请去掉 `--requirement/--report/--stage`」：`--stage` 会真实写进 `record["stage"]`，去掉会静默丢失阶段更新；`--requirement` 有一致性硬校验。
- 前缀提示双向：传入编号匹配**另一种** kind 的形态时，报错按传入前缀给方向——`BUG-` 对应缺陷：用 `atlas bug` 或 `--kind 缺陷`；`CHG-` 对应需求变更：用 `atlas change` 或 `--kind 需求变更`。零行为变化。

**F · plan `--requirement` 接受 requirements 根相对的逻辑形态；直判实体过布局校验才早退；报错不再误导。**
- `direct` 早退加合法性闸（A-M8）：`resolve_requirement_argument` 的 `:1526-1528` 对 `detect_requirement_root(root/text)` 的结果直接返回——项目根下有同名干扰目录（含 `requirement.md`）时，它抢在逻辑形态分支之前返回一个布局非法的实体目录，r2 承诺的「根下同名目录回落」在控制流上不可达。改为：`direct is not None` 且 `resolve_requirement_root(root, direct)`（包 `try/except (LayoutError, OSError)`，对齐 `:1531-1534`）非 None 才早退；布局非法的 `direct` 不早退、继续下行。四个调用点（plan / fact-snapshot / sync-changes / preview）同口径受益。
- 插入点：`resolve_requirement_argument` 的 `:1536`（`resolve_requirement_root(root, root/text)` 返回 None）之后、`:1537`（含 `/` 或 `\` 早退）**之前**——落到 `:1537` 之后永远走不到（A-m4 ①）。新增分支：按 `resolve_requirement_root(root, _requirements_base(root) / text)` 解析（形状校验由它原生承担：`<base>/<container>/<ID>`、`archive/<YYYY-MM>/<base-slug>` 三段、`archive/<YYYY-MM>/<base>/<container>/<ID>` 五段，不在外层双写形状清单；B 路复评建议的更小写法）；该分支内 `_requirements_base(root)` 同样包 `try/except (LayoutError, OSError)` 返回 None。
- `_resolve_plan_requirement` 回落三约束（守住就不把 fail-closed 变 fail-open，A-m4 ②）：只对 `:364` `resolve_requirement_root` 返回 **None** 回落重试逻辑形态；**不吞** `:367-368` 的 `LayoutError` / `OSError`（布局损坏或 `requirements` symlink 逃逸仍立即 die）；回落得到的终选仍须过 `resolve_requirement_root` 复核。`direct` 闸落地后 `:364` 的 None 分支基本不再触发，保留作兜底。
- 报错：含路径分隔符（`/` 或 `\`）的引用解析失败，统一报「需求落点引用无法解析：…（已查：实体路径 / requirements 根相对路径 / 裸 slug / 裸节点 ID）」，去掉「直填文本已退役」归因，但**保留**末尾「先运行 `atlas workflow requirement …` 建落点」操作指引（r1 会连带删掉它）；「退役」后缀只留给无分隔符的纯文本。
- `--requirement` help（`scripts/atlas_workflow.py:2480`）同步补「requirements 根相对形态」。
- 四个调用点（plan / fact-snapshot / sync-changes / preview）自动受益；测试覆盖写操作入口 `sync-changes --apply` 的逻辑形态解析。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)

**最强反方**（r1 双评实证后的版本）：「B 用任务卡 `paths` 当归属依据，等于把回推门的视野交给一张可能写错的声明；D-2 的否定判据无论怎么收窄都是启发式，漏认领会缩小 E2E 红门范围；C 的自动降级总有可能把真冲突清掉。」
- 对 B：它否决的是 issue 方案 a 的原形「按本卡 paths 过滤」（漏声明即逃逸）。排除方向反过来——只排除**被活跃的另一张卡认领、且本节点关联卡没认领**的路径，无主路径与仅被归档卡声明的路径全留；一个文件要逃出本节点回推，必须同时「本节点关联卡没声明它 ∧ 另一张活跃卡声明了它」，那是归属争议而非漏审，且 WARN + `out_of_scope_staged` 列出。
- 对 D-2：r1 的整行子串匹配被反方推翻（A-C3 实测），r2 的「分句 + 无动词」又被「AC-X 行为不变，仅调整超时上限」推翻（逗号切开 AC 与动词）。r3 的「归属窗口 + 先剥离再查动词」让这句话正确认领；漏认领现在只剩「未收进动词表的生僻修改词配 `X 不变` 句型」这一残余，`skipped_acs` 让它可复核。finish 不对认领全集对账如实登记为既有缺口，不靠 D-2 宣称解决。
- 对 C：带决策文件那一跑**不转** `obsolete`，正是为了让「本轮没出现」只在分析跑（快照含全部实现 diff）等价于「已失效」；`obsolete` 条目留在 record 可审，不是删除。
- 对 A：封口门从未为卡面完整性背书——现状只是要求卡面 unstage，操作者随后照样能提交被改过的卡面。放行改变的只是「卡面可以和代码同一提交」。
- 对 E：按**节点类型**而非父目录名判，旧顶层变更/缺陷节点不进报错点。

**证伪条件**（形态复用 `shared/independent-review.md` §11 `discriminating_check{command, expected_if_false}`）：
1. B：{command = 两活跃卡各有 `paths`、暂存区含双方文件 + 一个无主文件 + 一个仅被归档卡声明的文件，跑 `atlas change --dry-run --json`；expected_if_false = `out_of_scope_staged` 含无主文件或归档卡声明文件，或 `conflicts` 仍含另一卡文件里的标识符} ⇒ 归属过滤失效或过宽。两卡重叠声明同一文件 ⇒ 该文件须留在两侧视野。
2. A：{command = 暂存区 = 产品代码 + 另一卡代码 + 卡面，审查只覆盖本卡代码，跑 `atlas workflow verify --unit <ID>`；expected_if_false = verify PASS} ⇒ 放行过宽，吞掉了漏审。另一条：暂存区仅比实审集多出卡面、无回推 `allowed_extra`，expected_if_false = `scope_stale` 或「整体摘要不一致」⇒ 尾部放行条件没接上。
3. C：(a) {command = 首跑落下 open 冲突后撤出触发文件，**不带**决策文件重跑；expected_if_false = 该冲突仍 `open`，或被**删除**而非 `obsolete`}；(b) {command = 承 (a) 后带决策文件签剩余 open；expected_if_false = 事务报「resolved 缺 decision」回滚，或落盘后 `obsolete` 条目变成 `resolved`}；(c) {command = 暂存文档 D 引发多条 open，决策只覆盖其中一条且该决策 `path` 指向 D，**直接带**决策文件重跑；expected_if_false = D 引发的其余冲突被标 `obsolete`，或事务落 `applied` 而非拒绝}。
4. D：(a) {command = 确认稿只写「AC-X 语义不变」且无其它提及，跑 `atlas workflow plan`；expected_if_false = `task.json.acs` 含 AC-X 且 `skipped_acs` 未列出}；(b) {command = 确认稿写「修改既有 AC-X 的校验规则」；expected_if_false = AC-X 未被认领}；(c) {command = 机器行 `affected_domains` 缺省，AC 定义在 `product/facts/aaa-bbb-facts.md`；expected_if_false = `task.json.affected_domains == ["aaa"]`}；(d) {command = 确认稿写「AC-X 行为不变，仅调整超时上限」或「AC-X 不做修改」或表格行 `| AC-X | 语义不变，非本卡范围 |`；expected_if_false = 第一句 AC-X 未被认领，或后两句 AC-X 被认领}（A-C3 反例）。
5. E：{command = `--unit <旧顶层变更节点> --requirement <其关联需求> --stage integration --dry-run`；expected_if_false = 报新建引导而非进入回推分析}。
6. F：{command = `_requirements_base` 抛 `LayoutError` 的宿主传 `<base>/bugs/<ID>`；expected_if_false = 未 die 而是回落解析成功}。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)

- **兼容性**：
  - A 只放松，无存量资产受影响。
  - B 对「无关联卡 / 关联卡无 `paths`」的节点行为不变；多卡时 `source.sha256` 随过滤变化，存量 applied 记录靠 `source_equivalent` 两侧同规则过滤保持等价。**残余漂移如实登记**：record 落盘后活跃卡集合变化会让排除集变化，两个方向后果不同——排除集**收窄**（关联卡归档、`plan` 重跑把 `paths` 改窄）⇒ 原被排除的文件重回视野 ⇒ 重算的快照不再等价 ⇒ 判 stale 要求重分析（「归属声明变了就该重审」的保守方向）；排除集**扩大**（新卡认领了原无主文件）⇒ record 侧按同一排除集过滤后仍等价 ⇒ 保持幂等、不 stale。不承诺零漂移。（落刀批独立审查 m5 更正：r3 原文把「新卡认领原无主文件」也写成判 stale，与实现方向相反。）
  - C 旧 record 无 `obsolete` 值，新版本读到旧 record 不受影响；**旧版本读到含 `obsolete` 的新 record**：`read_record` 本身只读不校验，拒绝发生在回推写盘（`write_record` → `validate_record`）或 `validate_backflow` 时，按运行时 `CONFLICT_STATUSES` 判「status 非法」阻断——版本回退前须先重跑分析或清理 `obsolete` 条目（r1 写「被 enum 拒」不精确，B-m1）。
  - D 改变缺省行为：以前机器行缺省时静默写 AC 中段，现在写域文件反查的建议值 + WARN（反查不到则 `[]`）。`task.affected_domains` 被 `_support/workflow_dispatch.py:110` 与 `scripts/atlas_workflow.py:1328-1331` 的 `select_specs(..., domains=…)` 消费——值变会改变派工/预演注入的域规范集合，反查不到变空时注入减少；重跑 `plan` 对非 `todo` 卡的覆盖行为沿用既有规则（`:2205-2212` 会重写 `acs` / `affected_domains`）。不打包票「一定变对」（r1 表述过满，B-M5）。
  - D-2 对 split 路径同样是行为变化：组标题与 `items.md` 原文列里的不变声明 AC 以前被纯 token 匹配认领，现在按窗口规则跳过（`items.md` 原文逐字不改写，用户不能靠改写规避；出现精确不变短语的概率低，但非零）。
  - E 类型门报错点换文案：只影响「`--unit` 指向类型不合法的落点 ∧ 带 `--requirement`」这一形态（以前报类型错，现在报引导）；旧顶层变更/缺陷节点零影响。
  - F 只增加可解析形态；报错文案变化会影响依赖报错原文的测试，同批改。
- **存量项目**：需重跑装配才能拿到指针段新文案（`agent-pointer.md:22`、`:19`）；其余改动随 `install.py --update` 生效。
- **新增必填前置的旧资产兼容（`RFC-20261204-02` §6，T3）**：不适用——不在 `validators/` 或 `_gate_preconditions` 新增必填字段（D-3 撤销后 `REQUIREMENT_FIELD_KEYS` 不变）。
- **执行耗时**：B 多一次 `load_tasks` + 一次全量 entries 预取；其余零增量。
- **长期维护成本**：D-2 的两个闭集（精确不变短语 / 肯定认领动词）是唯一的新词表，以 `_support/workflow_plan.py` 的代码常量为唯一真相源（钉在测试里），`rings/facts/reference.md` §12.3 只写规则与常量指针。生命周期锚 = 若将来单卡路径也收敛到 `items.md` 结构化来源，D-2 可整体退役。

---

## 3. 改动面清单 (Affected Surface)

- [ ] **契约/文档**：
  - `rings/facts/reference.md`：§12.3 第 5 条（`:541`）改写「`_mentioned_acs` 分句级不变声明跳过 + `skipped_acs`」与「`affected_domains` 机器行优先 / 域文件反查建议值」口径；`:513` 字段表补 `affected_domains` 来源说明（不加新键）
  - `shared/gates.md`：封口门行补「`.atlas/tasks/**` 卡面产物放行」；`:69` 回推封印门行第 3 列补 B 的「排除被活跃其它卡认领的暂存路径（WARN + `out_of_scope_staged`）」与 C 的 `obsolete` 口径，第 4 列删过时的「finish 暂存任务卡（观察室另记）」；A / B / C 的 M 钉登记（B-M4）
  - `CHANGELOG.md` `[Unreleased]`、`DESIGN.md` §12 决策行
- [ ] **代码逻辑**：
  - A：`_support/workflow_finish.py`（`_scope_matches` 卡面分类 + 尾部放行条件）、`_support/workflow_progress.py:328`
  - B：`_support/bug_backflow.py`（`owned_source_snapshot` helper、`source_equivalent` 加 `ownership_excluded`、`validate_backflow` 的 `:1253` 快照与 `:1260` 等价调用；`:1222` solution 分支不动）、`scripts/atlas_bug.py:465,470,512,518,543` + 五处 `_emit`。`hit_path` 不搬、`change_set.py` 零改动（直接从 `workflow_context` import）
  - C：`scripts/atlas_bug.py:521-529`（分析跑才转 obsolete）、`:169-174`（报错补引导）、`_support/bug_backflow.py:985`（只刷 open）、`_support/bug_record.py:23`、`templates/bug/record.schema.json:74,209`
  - D：`_support/workflow_plan.py`（`_mentioned_acs` 窗口判定 + 两个闭集常量 + `skipped_acs`、新 `resolve_ac_domains`、删 `_infer_domains`、`:455-468`、`:502-514`、`_warn_unclaimed_acs`）、`_support/recall.py:12,416`。`requirement_change_package_summary` **不动**——它是机器行的只读摘要，「键缺 ⇒ null」是 `tests/test_atlas_workflow.py:3975,4196` 钉死的 JSON 形态，与落卡的建议默认值各司其职（B-m6 / A-m7）
  - E：`scripts/atlas_bug.py:318-347,376-378`、`_support/bug_backflow.py:163-167`
  - F：`_support/workflow_plan.py:1510-1564`（`:1526-1528` `direct` 加合法性闸；`:1536`–`:1537` 之间插入）、`scripts/atlas_workflow.py:331-369,2480`
- [ ] **提示面**：`patches/project-wiring/agent-pointer.md:19,22`、`skills/atlas-change/SKILL.md:10,12,35,40`
- [ ] **账本**：`duty-review/QUEUE.md`（观察行 `:104` 升室出室核销——走 `atlas_ledger.py append`；已拍待落刀区工单行 `:117` 落刀后追加核销行并归位，两种行写法不混用；另按 §4.5 为 A 的 `单案修复` 挂一条观察行：owner / 补验期限 / 残留风险指针）、`duty-review/bugs.md`（新流水线缺陷按「自感知上报」段登记 + 修后出库；留出验证走完时挂 `- 留出验证：RFC-20261229-01 / REVIEW-20261229-01-*` 指针行）
- [ ] **测试防线**（全部 Red First，红必须是断言失败）：
  - A（`tests/test_atlas_workflow.py`）：「卡面进暂存面不判 scope_stale」「仅多出卡面、无 `allowed_extra` ⇒ 放行（钉尾部条件）」「另一卡代码未审仍判 scope_stale（守恒）」「progress 与 finish 同一暂存面同判」+ M 钉（摘放行分支 ⇒ 红；摘尾部条件 ⇒ 「仅卡面」用例红）
  - B（`tests/test_bug_backflow.py`）：「另一活跃卡认领路径出视野 + WARN + `out_of_scope_staged`」「无主路径留视野」「仅被归档卡声明的文件留视野」「两卡重叠声明留两侧」「多关联卡并集」「无关联卡 / 空 `paths` 行为不变」「过滤后 record 跑 `validate_backflow` 不 stale」「存量 applied 记录含跨卡暂存经 `source_equivalent` 等价」「其它卡暂存 symlink 不炸本节点」「同一跨卡暂存连跑两次不带决策文件：第二次 `unchanged: true` 且 JSON 仍含 `out_of_scope_staged`」「存量 applied 记录复跑触发 `_same_source` 早退、不重分析不追加 history」+ M 钉（摘归属过滤 ⇒ 跨卡冲突复现红）
  - C（`tests/test_bug_backflow.py`、`tests/test_bug_record_schema.py`）：「撤出后分析跑旧 open ⇒ obsolete」「resolved 保留不变」「重新出现 ⇒ 回 open」「端到端：含 1 obsolete + 剩余 open 全签 ⇒ applied，落盘/重读 obsolete 仍 obsolete，`validate_backflow` 零 findings」「带决策文件跑：签字目标文档引发的 open 不转 obsolete，未覆盖时拒绝且 `record.json` / 文档零写入」+ schema `enum` 守恒断言（改 `:125`）+ M 钉（恢复 `:985` 全量刷 ⇒ 端到端红；放开带决策跑转 obsolete ⇒ A-C2 反例红）
  - D（`tests/test_atlas_workflow.py`、`tests/test_workflow_progress.py`）：「AC-X 语义不变 ⇒ 不认领 + WARN + `skipped_acs`」「修改既有 AC-X 的校验规则 ⇒ 认领」「保持 AC-X 兼容但修改超时 ⇒ 认领」「修改 AC-X，不影响 AC-Y ⇒ X 认领 Y 不认领」「AC-X 的不变量校验，本卡实现 ⇒ 认领」「**AC-X 行为不变，仅调整超时上限 ⇒ 认领**」「**AC-X 不做修改 ⇒ 不认领**」「**表格行 `| AC-X | 语义不变，非本卡范围 |` ⇒ 不认领**」「**AC-A 语义不变，本卡实现 AC-B 重试 ⇒ 只认领 AC-B**」「两个闭集常量含关键样本」「机器行有值以机器行为准」「键在值空 ⇒ `[]` 不反查」「键缺 ⇒ 域文件反查」「反查限 `-facts.md` 直属，README 不算」「反查不到 ⇒ `[]` + WARN」「`recall.py` 的 `domains.ac` 与 plan 同源」「**split：组内 `items.md` 原文含 `AC-X 语义不变` ⇒ 该卡 `acs` 不含 AC-X 且进 `skipped_acs`**」
  - E（`tests/test_bug_backflow.py` 或 `tests/test_atlas_workflow.py`）：「`--unit <base> --requirement` ⇒ 引导文案」「`--unit <省略类型的 base> --requirement` ⇒ 引导文案显示『初始需求』」「`--unit <旧顶层变更节点> --requirement --stage` ⇒ 进入回推分析（守恒）」「`BUG-` 传 `atlas change` ⇒ 提示用 `atlas bug`；`CHG-` 传 `atlas bug` ⇒ 提示用 `atlas change`」
  - F（`tests/test_atlas_workflow.py`）：「`<base>/bugs/<ID>` 解析成功」「`archive/<YYYY-MM>/<base-slug>` 解析成功」「根下同名干扰目录回落逻辑形态（钉 `direct` 合法性闸）」「`LayoutError` 仍 die」「含分隔符报错不带退役后缀且保留建落点指引」「`sync-changes` 逻辑形态解析」
  - 三层联动（平台夹具 / 地图锚 / 门册用例数）按 `AGENTS.md`「新增一个 `def test_` 要连带改三层」执行，先跑 `scripts/sync_artifacts.py` 再跑三件套；M 编号以 `tests/` docstring 内实收最大号为准顺延（`ledger_snapshot.py:172` 派生源只数字面），再由 `sync_artifacts.py` 派生门册上限；测试只加在既有四个文件内，不新建第 5 个测试文件（免触发平台夹具分区）
- [ ] **版本装配**：installer golden（`fresh.json` / `update.json` / `guard-dirty.json` / `guard-untracked.json` 的包文件哈希）——指针段改动必然触发；按 `skills/atlas-issue-fix` §4「先落本批提交 → 临时 worktree `harness.py --record` → golden 作第二批提交」录制，并跑 `harness.py --check` 核对 `behavior` 面无变化。维护者已授权提交（「可以提，给你权限」）；**不 push**
- [ ] **留出验证（§4.5）**：见 §4.5

---

## 4. 验证与测试结果 (Verification)

落刀批填写；命令以源仓 `AGENTS.md` 为单源：

```bash
uv run --offline --no-project --python 3.12 --with pytest python3 scripts/sync_artifacts.py
uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/test_platform_skips.py tests/test_map_anchors.py tests/test_canonical_consistency.py -q
ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q
python3 scripts/atlas_check.py --fast
python3 tests/test_install_selfcheck.py
rm -rf /tmp/probe && mkdir -p /tmp/probe && bash install.sh --target /tmp/probe --force
```

### 4.5 留出验证

- **触发面核对**：以 (b) 为主——改门判据（A 触 `_support/workflow_finish.py` 封口门、B/C 触 `_support/bug_backflow.py` 回推封印门）且路径落在 DR4 段级锚路径族；r1 评审用 §3 计划改动面调用 `closeout_derive.derive` 命中步骤 `1,2,3,5,7,13`。(a) `bugs.md:46`「判据可被形态 / 措辞 / 配置满足」族锚只贴合 D（误认领缩水 E2E 范围 = 门看着绿），B/C/E/F 是 fail-closed 误咬、卡死或参数报错，不贴该族锚。两条都触发 ⇒ 留出验证必填；落刀批须贴 `git diff --name-only` 与 `scripts/closeout_derive.py --diff-base <base>` 的**原始输出**（proposal 阶段无代码 diff，不拿落刀前输出冒充）。
- **留出集与三态选择（方案自定，不推给评审人）**：
  - **A = `单案修复（无留出集）`**（r1 A-M7 / B-M8 与 r2 两路复评一致认可）。理由：A 的判据对所有 `.atlas/tasks/**` 路径都是同一个 `startswith(".atlas/tasks/")` 前缀分支 + 尾部放行条件，G1 与归档 G3 同走 `extra_other`，再换目录 / 增删文件都是同夹具变体，构造不出同时满足「变异增量杀伤」与「结构不可达」的留出案，不硬凑闭族。**残留风险**：真实多卡交错下「finish 归档索引迁移 + 未暂存卡面 + 审查产物」的组合形态未经独立留出集覆盖，靠既有白名单钉（M327 等）、A 的两条守恒断言（另一卡代码未审仍红）与 progress 同判断言兜底。**观察行**：落刀批经 `atlas_ledger.py append` 挂 `QUEUE.md` 观察室一行——owner @sunwenzhe｜补验期限 2027-01-31｜升室判据 = 任一真实采纳仓出现「卡面放行后产品代码漏审且 verify PASS」实证 ≥1 例｜出室判据 = 升室或至期零实例归档｜车道【慢车道：契约/门禁面】。
  - **B / C = 候选闭族**：留出案由落刀后的 fresh-context 代码审查者（步骤 3 的独立审查者）构造并**当场重放**，不由作者自证；独立性三条（判据输出翻转 / 变异增量杀伤 / 结构不可达）由其在 `pre-fix 红 → post-fix 绿` 实跑中逐条判定。判定无可行留出集 ⇒ 转 `单案修复`，同样挂观察行并补残留风险。三态结论落刀批实跑后填写，未跑前不预判。
- **行为对照（pre/post 两版表现一致，非闭族「反面包」）**：G2(a)（A、B 都暂存且审过 ⇒ 两版均 PASS）、G2(c)（审查漏覆盖另一卡代码 ⇒ 两版均 FAIL）、E 的旧顶层变更节点回推（两版均进入回推分析）。

---

## 5. 与既有裁决的关系（不推翻，补缺口）

| 既有裁决 | 本 RFC 的处置 |
|---|---|
| `RFC-20261221-01` §2.1 硬边界 1「同一工作树一次只推进一张卡」；`reference.md:541` 末段与 `agent-pointer.md:20`「每张卡 verify 审整个暂存区」；`agent-pointer.md:21` worktree 真并行 | **维持**；A 只放行卡面产物，不动代码覆盖要求；按卡隔离明确不做 |
| `RFC-20261223-05` §2.6「明确不做放行暂存 `.atlas/tasks/**`」+ `QUEUE.md:104` 观察行 | **升室承接**：观察行判据已被 #152 实测命中，落刀批追加出室核销 |
| `RFC-20261223-05` §2.2 resolved 保留逻辑 / §2.4「所有 open conflict 必须覆盖」 | **维持**；C 只在分析跑处理本轮未产出的旧 open，带决策跑不转，resolved 条目逻辑不动 |
| `RFC-20261223-04`（`trees` 多仓过滤） | **正交**；B 的归属过滤叠加在 `exclude_prefixes` 与 `trees` 之后，不互相覆盖 |
| `rings/facts/reference.md:569`（`affected_domains` 显式填写口径）；`:568`（主语 `primary_domain`） | **对齐**；D-1 机器行优先，AC 域文件反查显式降为带 WARN 的建议默认值 |
| `rings/facts/reference.md:519`（旧顶层变更/缺陷节点保留） | **维持**；E 防呆按节点类型判，旧顶层节点零影响 |
| `RFC-20261103-04-installer-golden` 流程 | **沿用**；指针段改动按其两批提交口径录制 |

---

## 6. 双评合流单（r1 → r2 处置）

r1 冻结哈希 `dd8bf3da1c52b272`；评审进行中主会话仅在头部追加拍板原话（非方案内容），方案正文零改动。两路均按 `KICKOFF` §4.1 先独立复述；复述与作者意图一致，不产生 finding。合流规则：同题双命中取高级别；全部采纳，无分歧需升级。

| 编号（取高级别） | 级别 | 双命中 | 处置 | r2 落点 |
|---|---|---|---|---|
| A-C1 / B-C1 | Critical | ✓ | 采纳：`:985` 只刷 open；端到端事务测试；M 钉 | §2.1-C 事务层、§3 C 测试 |
| A-C2 | Critical | — | 采纳：`obsolete` 只在无决策文件的分析跑转；带决策跑报错补引导；A-C2 反例入证伪 3(c) | §2.1-C 合并层 |
| A-C3 / B-M6 | Critical | ✓ | 采纳：D-2 改分句 + 精确不变短语 + 无肯定动词双闭集；`skipped_acs` 持久可见；`_warn_unclaimed_acs` 口径对齐；finish 对账门明确不做并登记残余风险 | §2.1-D、§2.2、§2.3 |
| A-M1 / B-m2 | Major | ✓ | 采纳：尾部放行条件 `extra_bug or extra_card`；progress 同判断言；M327 指代更正 | §2.1-A |
| A-M2 / B-M2 | Major | ✓ | 采纳：其它卡只取活跃卡；排除集写死 `other_claimed − self_claimed`；`:1222` 不介入；补归档卡 / 重叠 / 并集 / 验证面四类守恒测试 | §2.1-B、§3 B 测试 |
| A-M3 / B-M1 | Major | ✓ | 采纳：helper 唯一身份 `req_root`；排除集并入 `artifact_paths` 在 diff/非 blob/sha 前生效；`source_equivalent` 加 `ownership_excluded`；残余漂移如实登记 | §2.1-B、§2.3 |
| A-M4 / B-M3 | Major | ✓ | 采纳：新 `resolve_ac_domains`，plan 与 `recall.py:416` 同源，`_infer_domains` 删除；`reference.md:541` 改写；`test_bug_record_schema.py:125` 改 enum 断言；12 键联动随 D-3 撤销不需要 | §2.1-D、§3 |
| A-M5 | Major | — | 采纳（随 D-3 撤销消解）：split 下 `认领 AC` 粒度问题不再存在 | §2.1-D 明确不做 (1) |
| A-M6 / B-M7 | Major | ✓ | 采纳：防呆改在类型门报错点按节点类型判；删「静默忽略」「去掉 --stage」表述；文案补 `SKILL.md:10`；前缀提示双向 | §1.5、§2.1-E |
| A-M7 / B-M8 | Major | ✓ | 采纳：撤「G3 未参与探针」；G1/G3 同构不留出；A 预判单案修复口径；触发 (b) 为主；QUEUE/bugs.md 入 §3 并区分两种行写法 | §3 账本、§4.5 |
| B-M4 | Major | — | 采纳：`gates.md:69` 改写过时「不查」句并补 B/C 口径；A/B/C 配 M 钉 | §3 契约/文档 |
| B-M5 | Major | — | 采纳：键在有值 ⇒ `_parse_domain_list`；值空 ⇒ `[]`；键缺 ⇒ 反查限 `-facts.md` 直属；反查不到 ⇒ `[]` + WARN；删「变对而不是变坏」 | §2.1-D-1、§2.3 |
| A-m1 / B-m4 | Minor | ✓ | 采纳：M327 指代更正；尾斜杠 + 多树口径；出处改引 `reference.md:541/569`、`agent-pointer.md:20/21` | §2.1-A、§1.4、§5 |
| A-m2 / B-m3 | Minor | — | 采纳：四处 `_emit` 补 `out_of_scope_staged`；匹配单源 `hit_path`；archive 占位符改 `<base-slug>`；报错保留建落点指引；`:2480` help 入改动面 | §2.1-B、§2.1-F |
| A-m3 / B-m1 | Minor | — | 采纳：复用 `:895-900` 切分；`-facts.md` 校验；schema 行号 `:230-238`；C 兼容性措辞精确化 | §1.3、§2.1-C/D、§2.3 |
| A-m4 | Minor | — | 采纳：插入点 `:1536`–`:1537`；回落三约束；分隔符含 `\`；`sync-changes --apply` 补测试 | §2.1-F |

### 6.1 r2 复评 → r3 处置

r2 冻结哈希 `81cf510af1f19332`。A 路复评「修后通过」（r1 闭合 13/14，A-C3 余项未闭合）；B 路复评「修后通过」（r1 闭合 13/13）。复评新增 9 条，全部采纳；A-m5 / B-M9 两路建议不同，取改动面更小者并留痕。

| 编号 | 级别 | 处置 | r3 落点 |
|---|---|---|---|
| A-C3（余项） | Critical | 采纳：不切 `|`；AC 归属窗口向后合并到下一个含 AC 分句；先剥离不变短语再查动词；动词表补参数修改词；补三条反例测试与证伪 4(d)；残余如实登记 | §2.1-D-2、§2.2、§3 D 测试 |
| A-M8 | Major | 采纳方案 (b)：`resolve_requirement_argument` 的 `direct` 早退加 `resolve_requirement_root` 合法性闸，非法不早退继续下行；四个调用点同口径；新分支 `_requirements_base` 包 try/except；`:364` 回落保留作兜底 | §2.1-F、§3 F 测试 |
| B-M9 / A-m5 | Major / Minor | 两路分歧：A 建议搬 `change_set.py` + re-export，B 建议不搬直接 import。**取 B（零改动）**，分歧留痕 | §2.1-B、§3 B |
| B-m5 | Minor | 采纳：五处 `_emit`（补 `:563-564`）；`atlas_bug.py:470` 传 `ownership_excluded`；补两条测试 | §2.1-B、§3 B |
| B-m6 / A-m7 | Minor | 采纳：`requirement_change_package_summary` 不动（「键缺 ⇒ null」有钉） | §3 D |
| B-m7 / A-m6 | Minor | 采纳：§2.3 补 split 行为变化；补 split 用例；闭集单源 = 代码常量、`reference.md` 只写指针；`_warn_unclaimed_acs` 收字符串集合；「持久」改「结构化信号 + WARN」 | §2.1-D-2、§2.3、§3 D |
| B-m8 | Minor | 采纳：§4.5 写死 A 的理由 / 残留风险 / 观察行要素；B/C 留出路径自定；「反面包」改名「行为对照」；§3 补单案修复观察行 | §4.5、§3 账本 |
| A-M3 / A-M6 实现提醒 | — | 采纳：`source_equivalent` 两处调用传参；`requirement_root` 经 `logical_requirement_root_ref` 归一比较；排除集按文件逐一求差；E 分支保留 `not field_findings`、`declared` 为 None 显示「初始需求」 | §2.1-B、§2.1-E |
| B-M4 提示 | — | 采纳：M 编号以 `tests/` 实收最大号为准 | §3 测试 |

---

## 7. 落刀批记录（2026-12-29 → 2026-12-30）

> 落刀在 `main`：提交见 §7.6。授权原话：提交「可以提，给你权限」；推送「推吧」（2026-12-30）；发版与关闭 issue 未授权、未做。**落位更正（2026-12-30）**：最初提交在分支 `fix/issues-152-155-multi-card-ownership`，维护者原话「为什么不直接提交到main分支，我是创建者不需要走pr」——已快进并入本地 `main` 并删除分支，随后直推 `origin/main`（`f0dd0e7..5ec12c7` 及之后的记录更正提交）。**保护规则如实**：远端 `main` 有两个 active 规则集 `protect-main` / `protect-main-pr-checks`（「Changes must be made through a pull request」），本次是维护者以创建者权限旁路直推；推送输出里的 `Bypassed rule violations` 即此。`gh api …/branches/main/protection` 返回 404 只说明没有经典分支保护，不等于没有规则集——本批曾据那条 404 误写「无分支保护」，此处更正。直推意味着 CI 三轨 tests 与文档部署是事后运行，不是合并前的门。本节回填 §4 / §4.5 的实跑输出，并记录落刀期间的方案增补与独立审查处置；r3 正文除两处带标注的更正（§2.1-D-2 残余声明、§2.3 漂移方向）外零改动。

### 7.1 验证命令与结果

| 命令（源仓口径） | 结果 |
|---|---|
| `uv run --offline --no-project --python 3.12 --with pytest python3 scripts/sync_artifacts.py` | 实时 collected 3442 → **3520** 节点（`tests/test_bug_backflow.py` +27 个 `def test_`、`tests/test_atlas_workflow.py` +22 个，均只加在既有文件内）；`〔数:用例数.test_atlas_workflow.py〕264 → 286`；`〔数:变异编号上限〕M425 → M431`；地图行数 / 计数声明改写 9 处；`--check` 全绿 |
| 三件套 + `test_sync_artifacts.py`（`ATLAS_TEST_ENV=macos`） | **45 passed**（实时 collected ⇔ 四轨夹具零漂移） |
| `ATLAS_TEST_ENV=macos uv run … python3 -m pytest tests/ -q` | 审查补修前一轮：**3491 passed / 10 skipped / 14 subtests passed，exit 0**（661 s）；补修后终轮：**3510 passed / 10 skipped / 14 subtests passed，exit 0**（757 s） |
| `uv run … python3 scripts/atlas_check.py --fast` | `OK`；后置登记 `ok`（`base=HEAD` 新增文本无未登记后置措辞；后置账本 open 10 / 到期 0 / 临期 0） |
| `uv run … python3 tests/test_install_selfcheck.py` | `PASS` |
| `rm -rf /tmp/atlas-probe && mkdir -p /tmp/atlas-probe && bash install.sh --target /tmp/atlas-probe` | rc 0；装配出的 `AGENTS.md` 指针段含「其它卡的产品代码也要一并暂存…」与 `atlas bug --unit <BUG-YYYYMMDD-NN> …` 新口径 |
| `python3.12 proposals/RFC-20261103-04-installer-golden/harness.py --check-behavior` | behavior 面 7/8 PASS；`guard-untracked` 唯一差异 = 输出里内嵌的源包摘要行（`3d89e5000f9d35d4` → `71d9246ca0d60833`，随任何包改动必变）；payload 面按 §3 约定在提交一之后重录（提交二）。HEAD 自身对 4 个场景已是 FAIL（上一批未重录），本次重录一并收敛 |
| `uv run … python3 scripts/closeout_derive.py --diff-base main` | 原始输出见 §7.1.1（命中步骤 `1,2,3,5,7,13`，与 §4.5 预判一致） |

#### 7.1.1 `closeout_derive` 原始输出

```text
本清单不含语义触发行，正文自查
本轮改动 29 个文件（atlas 自有对账面 20 个；业务面 9 个，只计条数）
[自动] 步骤 1 —— 触发：任一工作单元收尾；改 `DESIGN.md` §12 决策（尤其含「被否：」的行）/ 撤回或收窄某项能力宣称；改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩；改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 1）
[自动] 步骤 2 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 2）
[人工] 步骤 3 —— 触发：改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 3）
[人工] 步骤 5 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 5）
[人工] 步骤 7 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 7）
[人工] 步骤 13 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 13）
[WARN] atlas 自有面文件未命中任何触发行：patches/project-wiring/agent-pointer.md（触发表可能漏了一行，或这张表该扩了）
```

`git diff --name-only HEAD`（25 files changed, 1419 insertions(+), 97 deletions(-)，不含 `.gitignore` 与未跟踪的 3 份 proposals；终值以提交为准）：

```text
CHANGELOG.md
DESIGN.md
_support/bug_backflow.py
_support/bug_record.py
_support/layout.py
_support/recall.py
_support/workflow_finish.py
_support/workflow_plan.py
_support/workflow_progress.py
docs/map/atlas-map.html
docs/map/cli.md
docs/map/gates.md
duty-review/QUEUE.md
patches/project-wiring/agent-pointer.md
rings/facts/reference.md
scripts/atlas_bug.py
scripts/atlas_workflow.py
shared/gates.md
skills/atlas-change/SKILL.md
templates/bug/record.schema.json
tests/fixtures/platform_collected/common.json
tests/platform_skips.json
tests/test_atlas_workflow.py
tests/test_bug_backflow.py
tests/test_bug_record_schema.py
```

未跟踪新增：`proposals/RFC-20261229-01-multi-card-ownership-and-increment-entry.md`、`proposals/REVIEW-20261229-01-{a,b}-multi-card-ownership-and-increment-entry.md`。工作区另有并行会话的 `M .gitignore`，**不属本批**，提交时显式排除（独立审查 m6）。

### 7.2 变异钉四段对拍（`shared/global-rules.md` §6）

每枚：基线 GREEN → 注入 RED（断言失败）→ 逐字节还原（`cmp`）→ 复绿。脚本与逐枚日志留 `/tmp/atlas-mutation/`。

| 钉 | 注入 | 变红的用例 |
|---|---|---|
| **M426** | `_apply_transaction` 恢复全量刷 `resolved` | `test_stale_open_conflict_becomes_obsolete_on_analysis_rerun` |
| **M427** | 库层 `merge_conflicts` 摘 `allow_obsolete` 守卫 | `test_merge_conflicts_marks_obsolete_only_on_analysis_run` |
| **M428** | `_scope_matches` 摘卡面分类（`extra_card = []`） | `test_scope_allows_staged_task_card_products` |
| **M429** | 尾部放行条件退回 `if not parts and extra_bug` | `test_scope_allows_staged_task_card_products` |
| **M430** | `ownership_exclusion` 提前返回空集 | `test_backflow_excludes_paths_claimed_by_other_active_cards`（连带 2 条） |
| **M431** | CLI 接线 `allow_obsolete=not args.decision_file` → `True` | `test_decision_run_never_waives_opens_raised_by_signing_target_document` |

**补证两枚（审查补修的红，先修后测，用变异补证）**：AM1 = 回退 split 路径「正文 skip 与已认领求差」⇒ `test_plan_split_body_invariant_does_not_list_claimed_ac` 红；AM2 = 回退域反查的真实路径比较 ⇒ `test_plan_domain_lookup_follows_symlinked_facts_root` 红。两枚均四段通过、逐字节还原。

**未登记的补充变异 M427b（发现缺口）**：把 M427 的注入点换成 CLI 接线时，当时三条 CLI 用例仍全绿——即「带决策跑不转 obsolete」只在库层有钉、接线层无端到端钉。能把这一层打红的形态只有 §4.5 留出案 C(c)；该案由独立审查者构造重放后回填为 **M431**。

**变异脚本事故（如实）**：M427 首跑时脚本因 `（$EXPECT）` 全角括号紧跟变量名触发 `set -u` 中止，未走到还原步骤，`scripts/atlas_bug.py` 一度停在注入态；随即从变异前备份逐字节还原并清字节码缓存，核对注入点复位后才继续。后续每枚结束都以 `cmp` 对备份复核。

### 7.3 atlas-playground 真跑（步骤 3）

> **复核路径**：维护者原话「我没法复核，你自己复核吧，不是有一个atlas-playground项目吗」。步骤 3 的人工路径由维护者**委托 agent** 在 `atlas-playground` 上真跑完成，另派 fresh-context 独立代码审查（§7.4）。**不记为人工亲测。**

做法：`git clone ~/Desktop/atlas-playground` 两份，分别用 `git archive HEAD`（基线，装配戳 `e113bddf5dd0dfe3`）与工作区（修复版，装配戳 `71d9246ca0d60833`）`install.sh --update` 装配，再跑同一脚本 `/tmp/atlas-step3/playground-run.sh`（真实 CLI、真实 git 暂存面；日志 `/tmp/atlas-step3/run-head.log` / `run-fix.log` / `run-a2.log`）。

| 子案 | HEAD 基线 | 修复版 |
|---|---|---|
| E1 `atlas change --unit pw-a --requirement pw-a#R-01 …` | rc 1「requirement.md 类型必须为需求变更或缺陷」 | rc 1「`--unit` 指向既有需求 …（类型 = 初始需求）… 新建增量节点请把 --unit 改为新节点编号…」 |
| E2 `atlas change --unit BUG-…` | 「须为 CHG-YYYYMMDD-NN」 | 追加「`BUG-` 对应缺陷：用 `atlas bug` 或 `--kind 缺陷`」 |
| E3 `atlas bug --unit BUG-… --requirement …` | rc 0 `created` | rc 0 `created`（守恒） |
| F `plan --requirement pw-a/bugs/BUG-…` | rc 2「无法解析…已退役」 | rc 0；实体路径 / 裸编号两形态两版均 rc 0（守恒） |
| D `plan`（确认稿「AC-CFG-001 语义不变，本卡不改」+「实现 AC-CFG-002」，AC 定义在 `settings-facts.md`，机器行缺） | `acs = ['AC-CFG-001','AC-CFG-002']`、`affected_domains = ['cfg']`、无 WARN | `skipped_acs = [{ac: AC-CFG-001, line: 10, snippet: "AC-CFG-001 语义不变"}]`、`acs = ['AC-CFG-002']`、`affected_domains = ['settings']`、1 条不变声明 WARN + 1 条域反推 WARN |
| B run 2（另一卡 B2 的 `site/other/other.js` 进暂存面） | 无 `out_of_scope_staged`；冲突含 `/api/other-thing` | `out_of_scope_staged = ['site/other/other.js']`；无该冲突（与 run 1 结果一致 ⇒ 走 `unchanged` 幂等分支 rc 0） |
| C run 3（撤出本卡触发改动，不带决策文件重跑） | 三条旧 open 原样 `open` | `record.json`：`needs_decision`，旧 open 转 `obsolete`，只剩新的「改动未命中 spec paths」open |
| A `_scope_matches`（真实 `PW-A` review.json + 暂存归档卡 `prd.md`） | `False`：「暂存面多出实审集之外的非审查产物路径：…/PW-A/prd.md」+「review_scope 缺 Git 文件模式锚」 | `False`：不再点名卡面；剩余红因 = 旧版审查报告缺 Git 文件模式锚（`RFC-20261226-01` 的既有门，与本批无关） |
| A2 同上 + 按当前索引重建 scope 锚 | `False`：「暂存面多出…prd.md」 | `True` |

A2 的读法：归档报告早于「文件模式锚」契约，原样对拍只能看到「红因里卡面那一项消失」；重建锚后才能看到放行翻绿。重建的是 scope 锚（`review_scope_core.build_manifest`，同一实审文件、当前索引内容），报告本体（PASS、schema 4）是真的。

**真跑脚本自身的两处错（如实）**：① 裸 `python3` 解析到系统 3.9，而 atlas 要求 ≥3.10（`Path.write_text(newline=)` 3.10 才有）——首轮 E3 的 Traceback 是脚本用错解释器，不是产品缺陷，改用 3.12 后消失；② A2 首跑取错键名（`sha256` 而非 `scope_sha256`），scope 无内容锚走了「旧报告兼容：无锚不比对」直接放行——改键名后得到上表的真值。

### 7.4 独立代码审查（fresh-context）与处置

审查者 = 未参与实现的独立上下文 agent（工单 `/tmp/atlas-step3/review-brief.md`，报告 `/tmp/atlas-review-independent/report.md`，随本批归档到 `proposals/REVIEW-20261229-01-c-multi-card-ownership-and-increment-entry.md`）。**判定：修后可合入；Critical 0 / Major 1 / Minor 6。**

| 级别 | 发现 | 处置 |
|---|---|---|
| **Major M1** | D-2 认领动词闭集漏「改为 / 改成 / 补上 / 换成 / 只调 / 更新」等常见修改表达 ⇒ 真实认领句被误跳，`task.json.acs` 静默缩水（`plan` CLI 实跑 `task acs: []`）；r3 把残余说成「生僻词」，比实际小 | **采纳并修**：`AC_CLAIM_VERBS` 扩入常见修改 / 替换 / 删改 / 开关表达与「调 / 改 / 换 / 删 / 补 / 加 / 拆」单字；审查者全部探针句（10 句）钉进 `test_plan_ac_claim_window_rule`（+8 参数，先红后绿）；§2.1-D-2 残余声明与 `rings/facts/reference.md` §12.3 改为「`skipped_acs` 是必须人工过目的复核面」 |
| Minor m1 | split 路径：组已认领 AC-X 时，正文「AC-X 语义不变」仍把 X 列进 `skipped_acs` 并报 WARN，与 `task.acs` 自相矛盾 | **采纳并修**：正文 skip 与已认领 AC 求差；WARN 来源标签按组 / 正文分开、组来源注明行号相对拼接源；回填 `test_plan_split_body_invariant_does_not_list_claimed_ac` |
| Minor m2 | facts 根是项目内符号链接时域反查恒空（一侧 resolve、一侧不 resolve） | **采纳并修**：「直属」按真实路径判（两侧同 resolve）；回填符号链接用例 + 「逃出项目根 ⇒ fail-closed」守恒用例 |
| Minor m3 | `_support/solution_task.py` 自有 `_infer_domains` 仍按 AC 中段猜域，solution 成员卡落卡未收敛 | **不扩本批范围**：solution 成员卡流程（含其 token-only 的 AC 推导）是另一条链路，无对应测试面；登记 `QUEUE.md` 观察室一行；`CHANGELOG` / `reference.md` 的范围表述改为「`plan` 落卡与派工清单」，明写 solution 路径不在口径内 |
| Minor m4 | §3 承诺的 `sync-changes` 逻辑形态测试缺失 | **采纳**：回填 `test_sync_changes_accepts_logical_increment_form`（`<base>/changes/<ID>` 与裸编号两形态解析到所属 base） |
| Minor m5 | §2.3「新卡认领原无主文件 ⇒ 判 stale」与实现方向相反 | **采纳**：§2.3 改为「排除集收窄 ⇒ stale；扩大 ⇒ 等价、保持幂等」并标注更正 |
| Minor m6 | 工作区混入并行会话的 `.gitignore` 改动 | **采纳**：提交面显式排除 |

审查者同时复核了 M426 / M427 / M429 的变异（各按声明变红）、`rings/facts/reference.md` 未抄词表、legacy `prd/` 与 README 首命中的保守落空行为与文档一致。

### 7.5 留出验证三态结论（回填 §4.5）

留出案全部由独立审查者构造并当场重放（`pre-fix` = `git archive HEAD` 快照；变异 = 工作区拷贝单点改坏），脚本在 `/tmp/atlas-review-independent/{harness_b,harness_c}.py`。

- **A = `单案修复（无留出集）`**（维持 §4.5 判定）。观察行经 `atlas_ledger.py append` 挂 `QUEUE.md`：owner @sunwenzhe｜补验期限 2027-01-31｜升室判据 = 任一真实采纳仓出现「卡面放行后产品代码漏审且 verify PASS」实证 ≥1 例｜出室判据 = 升室或至期零实例归档。
- **B = `闭族成立`**。主案 `archived_node`：需求节点本身归档到 `<base>/archive/2026-12/<node>`，活跃卡 `requirement_root` 仍写活跃逻辑形态——`pre-fix`：`out_of_scope_staged` 无此键、冲突含 `/api/other-thing`、record 含 `server/other.py`；`post-fix`：`['server/other.py']`、无该冲突、record 不含；变异（`ownership_exclusion` 提前返回）回 `pre-fix` 输出。补充两案：其它卡 `paths: ["**"]`（无主文件也被认领）、两张关联卡 `paths` 并集。三独立性（输出翻转 / 变异杀伤 / 结构不可达）逐条成立。**三案已回填为回归测试**（`test_backflow_archived_node_with_logical_card_root`、`test_backflow_other_card_wildcard_claims_every_unowned_path`、`test_backflow_multiple_own_cards_union_their_paths`）。
- **C = `闭族成立`（obsolete 生命周期核心）**。主案 `C_H1`：触发源是 facts 文档 diff 的两条 open，撤出文档后只剩确认型 diff——`pre-fix`：rc 1「needs_decision 必须至少有一个 pending impact」且两条仍 `open`；`post-fix`：rc 0 `applied`、两条 `obsolete`；变异（关掉 obsolete 转换）回 `pre-fix`。**已回填**（`test_withdrawing_document_trigger_marks_obsolete_and_applies`）。
- **C 的决策守卫层 = `仅变异钉`（非 pre/post 留出）**。C(c)（签字目标文档在暂存 diff、多条 open、决策只覆盖一条、直接带决策文件重跑）：`pre-fix` 与 `post-fix` **行为同为拒绝**（rc 2、其余 open 保持 open、文件零改动），差异只有 `post-fix` 多出引导后缀——修复前没有 `obsolete` 概念，不存在可翻转的预置缺陷，独立性 ① 不成立；独立性 ②（接线变异 `allow_obsolete=True` ⇒ 落 `applied`、open 被标 obsolete、签字文档被写改）与 ③（作者用例无此形态）成立。结论：C(c) 不计留出集，**回填为 M431**。

另：落刀中发现并钉住的 C 真实形态——触发改动全部撤出、暂存面清空时，`analyze_impact` 结构上必产一条「改动未命中 spec paths」open，故「零 open ∧ 无可确认文档」不可达，旧 open 照常随 `needs_decision` 落盘为 `obsolete`（`test_withdrawing_all_triggers_persists_obsolete_on_empty_staging`，回归钉，非 Red First）。

### 7.6 提交与可逆性（撤销步骤）

| 提交 | 内容 |
|---|---|
| `f422d83` | `fix(workflow,bug): 多卡归属与增量入口六缺陷（#152–#155，RFC-20261229-01）`——实现 + 测试 + 契约 / 提示面 + 联动夹具 + RFC / REVIEW |
| `cf01e57` | `chore(installer): 重录装配 golden（包随 RFC-20261229-01 更新）`——在该提交的临时 worktree 里 `harness.py --record`；behavior 面除输出里内嵌的源包摘要行外零变化 |
| `444330d` | `chore(closeout): 落刀收口`——§7.6 提交号回填 + `QUEUE.md` 落刀完成行 |
| `5ec12c7` | `docs(closeout): 落位更正`——三笔提交快进并入 `main` 后的 §7 落位表述 + `QUEUE.md` 落位更正行 |
| （本行所在提交） | 推送与保护规则更正：`origin/main` 已收到上述提交；「无分支保护」的误写改为规则集 + 创建者旁路 |

**风险档**：高（改流水线核心规则 + `shared/*.md` / `rings/*/reference.md`）。可逆性确认：代码与契约可一步 `git revert cf01e57 f422d83`（纯文档的 `444330d` 及之后两笔不必撤）；**数据面不能一步 revert**，撤销步骤如下。

1. `git revert cf01e57 f422d83`（先 golden 后实现），重跑 `install.sh --update` 让采纳仓装配回旧版。
2. **含 `obsolete` 冲突的 `record.json` 必须先清理，否则旧版判该节点记录非法**（HEAD 版脚本实跑：`show` 报 `conflicts[0].status 非法`，`run` 报 `bug_backflow_invalid`——fail-closed，不会静默放行，但该节点的 verify / finish 被卡）。在装配旧版之后、对每个采纳仓执行：

   ```bash
   grep -rl '"status": "obsolete"' --include=record.json .   # 先列出受影响节点
   python3 - <<'PY'
   from pathlib import Path
   import sys
   sys.path.insert(0, ".atlas")   # 装配副本（源仓自身用 "."）
   from _support.bug_record import read_record, refresh_hashes, write_record
   root = Path.cwd()
   for path in root.rglob("record.json"):
       if '"obsolete"' not in path.read_text(encoding="utf-8"):
           continue
       record = read_record(path.parent)
       record["conflicts"] = [c for c in record["conflicts"] if c.get("status") != "obsolete"]
       if record.get("backflow_status") == "needs_decision" and not any(
               c.get("status") == "open" for c in record["conflicts"]):
           record["backflow_status"] = "pending"
       refresh_hashes(record)
       write_record(path.parent, record, root=root)
       print("cleaned", path)
   PY
   ```

3. **B 收窄过视野的 applied / needs_decision 记录**：旧版把其它卡文件重新纳入快照，会报「实现 diff 已变化，回推记录过期」——对这类节点用旧版重跑一次分析（`atlas change --unit <节点> --from staged`），或先把其它卡的文件退出暂存面。
4. **无需迁移**：D 产出的 `task.json.affected_domains`（机器行值或真实域 slug）与收窄后的 `acs` 对旧版只是普通数据；要回到旧的认领结果，用旧版重跑 `plan` 即可。E / F / A 纯代码路径，revert 即复原。

### 7.7 残余风险（如实）

- **多树（`review_scope.trees`）下的 B / C 没有端到端夹具**：只做了代码阅读（`owned_source_snapshot` 与 `source_snapshot` 同走 `_raw_entries`，成员路径形如 `<member>/<rel>`，卡 `paths` 为根相对）；`<member>/.atlas/tasks/**` 在根相对卡面前缀下不命中，保守保持红。
- **D-2 的误跳面收窄了但没消失**：未收进词表的修改措辞配「X 不变」句型仍会被跳过；`skipped_acs` + WARN 是唯一信号，finish 侧对认领全集的对账是既有缺口（本 RFC 明确不做）。
- **A 的残留**（§4.5 已登记）：真实多卡交错下「finish 归档索引迁移 + 未暂存卡面 + 审查产物」的组合形态无独立留出集，靠守恒钉兜底；playground 真跑只到门函数层（`_scope_matches`），未跑完整 `verify → finish` 链路。
- **`solution_task.py` 成员卡**仍按 AC 编号中段猜域、按纯 token 推导成员 AC（观察行）。
- **性能**：D 的窗口判定在 300 个已知 AC × 3000 分句的合成确认稿上约 1.4–3.1 s（审查者实测），常规规模几十毫秒；未做多 split 组下重复 `scan_known_acs` 的整体 `plan` 耗时测量。
- **步骤 3 的人工路径是委托复核**：维护者未亲测；发版前建议在真实采纳仓走一遍多卡收口。
