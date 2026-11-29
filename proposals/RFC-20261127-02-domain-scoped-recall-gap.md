# RFC-20261127-02：按域召回的缺口补齐——派工前交叉校准、收口漏召回分类，以及可回放的召回率度量

> 提案编号：`RFC-20261127-02`
> 提案作者：@sunwenzhe-git
> 关联状态：草案 (Draft)
> 影响范围：核心契约 (shared) | 执行层工作流 (`_support/`) | 脚本工具 (scripts) | 适配器只读面 (adapters) | 测试防线 (tests) | 文档宣称面 (docs)
> 关联决策：D202（退役外部 AST 图谱、确立两级语义透镜）｜D79④（impact 观察窗升档）｜D156（系统性修复留出验证）
> 关联提案：`RFC-20261119-01-retire-ast-graph-and-aoci-adoption.md`

---

## 0. 一句话结论

不建全仓索引也能把漏召回压下去：**派工前用仓内已有的域映射与 FRAS 行做一次交叉校准，把"没账的模块"显式点名；收口时先把对账从"人记得跑"接线成机器必跑，再把漏报分成"认识的模块漏了"与"冷门模块没账"两档——前者在观察窗后升级为会拦，后者继续告警并进入补账；最后用归档任务的"预测集 vs 实际 diff"回放来量化每一步到底有没有用。**

不宣称"保证不漏"。落地后的口径是：**漏在已登记面上的，收口会拦住并要人给理由；漏在未登记面（冷门模块、跨仓）的，Atlas 会明确说"这块我没账"，但不会假装知道。**

### 0.1 约束对照

| 约束 | 本方案怎么守 |
|---|---|
| 不回到全仓平铺索引、不引入图数据库 | A/B/C 只读现有 `_meta.json.domains` 与两级 `cognition.fras`；2-hop 是进程内 O(边数) 邻接，不落常驻索引 |
| 只读调研 + 写 RFC，不改代码、不提交 | 本文件是唯一产物；文中所有改动面都是"拟"，未落码 |
| 「FRAS 由 Atlas 只读、不生产」可质疑 | 只在方案 C 质疑，并给出维护成本与质量风险；A/B 不改变生产方 |
| 不能宣称"保证不漏" | §5 明列盲区；台上口径见 §6 |
| 废弃代码/废弃仓库要人登记 | 不改变；C3 的 `[RETIRED]` 仍是人工标记，Atlas 不自动发现 |
| 多仓 Phase 1（federated）/ 跨仓 Phase 4 | §2.5 单独说明：本方案只覆盖单仓，不改变跨仓边界 |

---

## 1. 现状取证

### 1.1 召回链路事实图（先纠正三处口径）

按代码实读，当前链路不是"域判断 → 注入 → 收口"这么直的一条：

```text
atlas workflow plan
  └─ affected_domains = _infer_domains(AC ID)        # 机械推导，不是 Agent 自由判断
       └─ task.json { paths?, affected_domains }
atlas workflow dispatch
  └─ scopes = --paths 或 task.paths
       ├─ scopes 非空 → select_specs 只按 paths 命中，**完全不看 domains**
       └─ scopes 为空 → 才用 domains 匹配 domains/<domain>.md
            └─ dispatch.md（规范正文，最多 3 份）
atlas apply / 实现前
  └─ impact_report.py → 读两级 cognition.fras → 反向 1-hop → aoci_candidates
       └─ 实装把它们写进 layers[]，于是进入 impact_reconcile 的 predicted 集
atlas workflow finish / closeout
  └─ impact_reconcile 是**收口文档里的人步骤**，不是 finish 的机器前置
```

先纠正三处常见口径，否则后面的方案会打歪：

1. **`affected_domains` 在当前实装里不是"拆卡时 Agent 自己判断"**：它由 `_infer_domains` 从 AC 命名段机械推导（[workflow_plan.py:124-131](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_plan.py#L124-L131)，调用点 `:105`/`:117`）。Agent 若手改 `task.json`，没有任何校验器把域 id 与仓内真实域表对齐。
2. **有 `paths` 时，域字段对注入没有作用**：`select_specs` 的路径分支先返回（[workflow_context.py:312-327](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_context.py#L312-L327)），`domains` 只在无路径时兜底（`:329-334`）。因此"域判错"真正伤到的，是**无路径任务**的兜底注入与 PRD 指针；有路径任务的主要风险是**路径集本身不全**。
3. **`aoci_candidates` 事实上已经进对账集**：RFC-20261119-01 §2.5 写的是"候选集入独立字段、不进 predicted"（[RFC-20261119-01:63](file:///Users/sunwenzhe/Desktop/atlas/proposals/RFC-20261119-01-retire-ast-graph-and-aoci-adoption.md#L63)），但实装把 `aoci_candidates` 直接塞进 `layers[].files`（[impact_report.py:205-211](file:///Users/sunwenzhe/Desktop/atlas/scripts/impact_report.py#L205-L211)），而 `impact_reconcile` 的 predicted 会并入 `layers[].files`（[impact_reconcile.py:111-118](file:///Users/sunwenzhe/Desktop/atlas/scripts/impact_reconcile.py#L111-L118)）。**契约与实装相反，本 RFC 以实装为真**，并把这个偏差作为要一并收口的点。

### 1.2 四个漏点逐条定位

#### 漏点 1：域判断错 / 路径不全

| 项 | 事实 |
|---|---|
| 谁负责 | 拆卡：`_infer_domains`（`workflow_plan.py:124-131`）；派工：`assemble_curated_context` 读 `affected_domains`（`workflow_dispatch.py:98`）后交给 `select_specs`（`:114`） |
| 触发 | AC 前缀与 `_meta.json.domains[].id` 不是同一套命名（例如 AC 段是 `ORDER`、域 id 是 `trade`）⇒ 无路径兜底时 `_domainhit_path`（`workflow_context.py:286-296`）按域 id 去匹配 `domains/<d>.md` 文件名，匹配不到就静默退回 `tour.md`（`:336-338`） |
| 更常见 | 拆卡时没给 `--paths`（`scripts/atlas_workflow.py:191-193`），派工时也没给 `--paths` ⇒ `select_specs` 只注入域薄指针，**不注入任何代码文件清单**（`workflow_context.py:329-334`） |
| 已有交叉证据面 | `_meta.json.domains[].globs` 是机器域表（`refresh_structure.py:99-111`），且 `domain_of()` 已实现最长 glob 命中（`:328-334`）；目前**没有任何调用方拿它校验 `affected_domains` 或任务路径** |
| 后果 | 少注入一个域的规范/指针；若路径本身漏了，域字段救不回来（路径分支优先） |

#### 漏点 2：跨域依赖没记上 / 只做一跳

| 项 | 事实 |
|---|---|
| 谁负责 | `adapters/_graph.py::reverse_1hop_callers`（`:302-324`），消费方 `scripts/impact_report.py:187-192` |
| 机制 | 遍历所有 `cognition.fras`，取 `R:` 边指向本次触达文件的行，返回**源文件路径**（`_graph.py:317-323`）。只做反向一跳，没有第二跳 |
| 漏法 A（边没登记） | R 边是模型/人写的；A 域改了，B 域对 A 的依赖若没写进 B 的 FRAS 行，B 永远不会被召回。**加跳数救不了缺边** |
| 漏法 B（传递链） | A→B→C 且两条边都登记了，改 A 时只召回 B，不召回 C；`docs/innovations/code-graph.md:26` 明确"一跳就停，多跳归 agent" |
| 契约偏差 | 候选集实装进 `layers[]` 并进入 predicted（见 §1.1 第 3 条），所以 1-hop 漏的边缘文件会以 `miss` 出现在对账 WARN 里——但只是 WARN，且对账未必被跑（见 §1.3） |
| 全局件 | `global/cognition.fras` 能收编跨切面公共件，但同样要求人行已写；没写就是没账 |

#### 漏点 3：冷门模块没建语义行

| 项 | 事实 |
|---|---|
| 覆盖判定 | `impact_report.py` 只判"仓内有没有任何 `cognition.fras`"（`:190`），**不判单个文件有没有行**；有任意 FRAS 时，冷门文件的候选集为空，不区分"确实无人依赖"与"没建账" |
| 派工面 | `select_specs` 未命中时只打印"未匹配到带 `paths:` 的规范"（`workflow_context.py:374-376`），不区分"该模块没规范"与"该模块没被任何域 glob 覆盖" |
| 解析容错 | `read_cognition_fras` 对形态不合法的行直接 `continue`（`_graph.py:279-280`），不计数、不出声 ⇒ 写坏的行等于不存在 |
| 首次触碰 | RFC-20261119-01 §2.4 承诺"首改诚实化 + 收口棘轮生长"（`:57-60`），但当前没有任何产物要求收口时为本次触达文件补行；下一次仍是冷门 |
| 后果 | 漏在冷门模块时，对账 `miss` 可能出现，但无法归因；若连 `impact.json` 都没有，则完全不可见 |

#### 漏点 4：语义行过期

| 项 | 事实 |
|---|---|
| 契约承诺 | RFC-20261119-01 §2.4：FRAS 条目记录文件 blob sha，消费时失配抛 WARN（`:60`） |
| 实装 | `read_cognition_fras` 的解析正则只有 `F/R/A/S` 四段（`_graph.py:274`），返回字典也只有 `path/tag/f/r/a/s`（`:291-298`）。**FRAS 读取路径内没有 sha 计算或失配分支**；全仓其他位置的 sha256（如 `scripts/review_scope.py`）服务审查/封印，cgc 时代的 `freshness_key`（`_graph.py:151-162`）只服务旧索引 marker，均与 FRAS 行无关；对照 `tests/test_impact_report.py:80-83` 的夹具行也没有 sha 字段 |
| 结论 | **漂移检查当前不存在**，不是"只报 WARN 不补"；过期行被静默信任。已有的 `WARN` 承诺只停留在提案文本里 |
| 次生风险 | 过期行的 R 边可能指向已改名/已删除路径；`reverse_1hop_callers` 不校验路径存在性（`_graph.py:317-323`），死行仍会被当成候选源 |

### 1.3 收口兜底的真实强度（比口径更薄）

| 兜底 | 当前实现 | 真实强度 |
|---|---|---|
| 需求条目没被任何卡领走 | `workflow_verify.requirement_root_findings` 以 WARN 打到 stderr，不改退出码（[workflow_verify.py:4-6](file:///Users/sunwenzhe/Desktop/atlas/_support/workflow_verify.py#L4-L6)、`:323-324`） | 只点名，不拦 |
| 影响面差集漏改/多改 | `impact_reconcile` 双向差集 ⇒ WARN（`impact_reconcile.py:119-122`） | 只告警；**且是收口文档里的人步骤，不是 `finish` 机器前置**（`shared/gates.md:57` 明写"调度者 = 人/收口流程"；`shared/closeout.md:19` 是触发行）。人不跑 = 没发现 |
| 验收准则对不上测试 | `validate_ac_alignment` 零挂载在 `mode: enforce` 才 FAIL；**缺省 `advisory`**（`validate_ac_alignment.py:549`、`:355-358`），解析失败同理（`:342`） | 默认只 WARN；"会拦"不是缺省行为 |
| 改坏了别的域、且无 AC 覆盖 | 无专门判据 | 只能靠回归 E2E 和人眼 |
| 注入是否被读 | `dispatch.md` 是建议性文档，无回执、无围栏 | 注入 ≠ 已读；实际 diff 是唯一可信事实 |

> 额外的文档漂移（不阻塞本案，但应同批收口）：`docs/guide/token-engineering.md:247` 仍写"AST 依赖图谱"，与 D202 已退役口径冲突。

---

## 2. 方案与权衡

> 与 `TEMPLATE.md` 的对应：§2.1–§2.3 = 备选方案（各自带成本与误报）；§2.4 = 最强反方与证伪条件（对应模板 §2.2）；各方案内的"成本/误报"段 = 代价与兼容性影响（对应模板 §2.3）；§2.5 = 跨仓与退役边界。

### 2.1 方案 A：派工前低成本校准（只读，不建索引）

**补的漏点**：1（域/路径）、2 的一部分（传递链）、3 的可见性、4 的代理信号。

| 子项 | 做法 | 落点（拟） |
|---|---|---|
| A1 域三源交叉 | 域信号取三源：①AC 前缀（现有）；②任务路径经 `_meta.json.domains[].globs` 最长命中（复用 `domain_of`）；③路径是否出现在 `current/<domain>/cognition.fras`。三源取并集；未知域 id、AC 源与路径源冲突、声明域在路径上零命中 ⇒ 在 `dispatch.md` 出一行 WARN，并只补**域指针/域内已知文件清单**（不塞整份规范正文，避免挤掉 3 份预算） | `workflow_dispatch.py`、`workflow_context.py`、`workflow_plan.py` |
| A2 无路径显式化 | 任务既无 `task.paths` 也无 `--paths` 时，不再静默只注域指针：WARN 明说"本次无改动路径，代码召回不成立"，并附该域 FRAS 已知文件清单（上限 30 条，只列路径） | `workflow_dispatch.py:66-69`、`render_specs` |
| A3 FRAS 反向 2-hop | 从全部 FRAS 行建一次反向邻接（内存中，O(边数)），在 1-hop 基础上再扩一跳；输出独立字段 `aoci_candidates_2hop`，带 `via`（A→B→C 的中间文件），**不进 predicted**，只作 advisory；上限 20 条 | `_graph.py`、`impact_report.py` |
| A4 冷门清单 | 对本次给定路径逐个查"是否出现在任何 FRAS 行"；不在 ⇒ 列入 `cold_files`，在 `dispatch.md` 明说"以下文件无账，请直读源码并在收口时考虑补行"。不臆造语义 | `workflow_dispatch.py`、`_graph.py` |
| A5 漂移代理（零生产方改动） | 只对**本次相关行**做两条确定性检查：①行指向的文件不存在 ⇒ `dead_row` WARN；②`git log -1 --format=%ct -- <path>` 晚于 FRAS 文件最后提交 ⇒ `possibly_stale` WARN。不自动改行、不写盘 | `impact_report.py`、`_graph.py` |
| A6（可选，先度量再定） | 对改动文件里的顶层符号做**定向**引用扫描（reactive grep，非全仓索引），命中路径上限 20，advisory。用于补"R 边没登记"的缺口 | 独立小函数，默认关闭 |
| A7 注入清单 | 每次 dispatch 落 `dispatch-manifest.json`：注入了哪些规范/FRAS 候选/冷门清单、各自字符数、触发的域信号、是否命中上限。用于事后度量和审计 | `workflow_dispatch.py` |

**成本**

- **轮次**：0 额外 Agent 轮次。全部在 `plan`/`dispatch` 一次命令内完成。
- **token**：A1/A2/A4 只加路径与短句，上限合计约 30 条路径 × ~60 字符 + 3 行 WARN ≈ 2k 字符（按中文粗估 1–2k token）；A3 上限 20 条路径 ≈ 1.2k 字符。与"全仓索引 14 万 token"不在一个量级。
- **维护**：零新增常驻资产。域表已有 `_meta.json`，FRAS 已有生产方；`dispatch-manifest.json` 是派生小文件，随任务归档。
- **误报代价**：A3 的 2-hop 会多召回"依赖的依赖"（改 A 不一定要改 C）——因此**只做 advisory、不进 predicted**，不污染 over；A1 的域冲突 WARN 在 AC 前缀与域 id 命名不统一时会偏吵，需要一张归一化别名表（或直接要求 AC 段 = 域 id，由 PRD 校验器兜底）。A6 的误报最高（同名符号、生成文件、测试），故默认关闭。
- **不补**：R 边缺失时 A3 仍召不回；A5 只是代理，不是真 sha；冷门模块只能"点名"，不能自动生成语义。

---

### 2.2 方案 B：收口从"只告警"升级为"分类后可拦"（观察窗制）

**补的漏点**：1/2/3/4 的**发现**面，外加当前最大的隐性漏洞——对账根本没被机器调用。

| 子项 | 做法 | 说明 |
|---|---|---|
| B0 机器接线 | `workflow finish` 在**入口、状态写入与归档之前**自动跑 `impact_reconcile`，并显式传 `--diff-base`；若宿主已先提交实现，则用 `diff_base` 覆盖，不依赖暂存区。actual 口径：①有 `impact.json` 时，base 取其 `inputs.diff_base`（预测生成前的起点），`git diff --name-only <base>` ∪ `git ls-files --others --exclude-standard`；②无 `impact.json` 时，base 取新增的 `task.base_commit`（拆卡时记录），同样并入未跟踪文件。**不得只用 `git diff --cached` 充当 actual**：实现可能已提交（此时暂存区为空）或半暂存（此时只覆盖一半）。若实现已提交且 `inputs.diff_base`/`task.base_commit` 都缺失，只能退 `HEAD`：此时标 WARN"无基准、无法逐文件对账"，**不得把空 diff 当 PASS** | 先解决"WARN 可能没跑"；这是零新增判据、只改调度方 |
| B1 miss 分类 | 对账落盘新增：`actual_files`（实际 diff 全集）、`miss_known`、`miss_cold`、`cross_domain_leak`、`waiver`。`known` 的**单一定义**：文件在**预测生成时点**（`impact.json.head` / `task.base_commit`）的 FRAS 中有行，且该行通过 A5 新鲜度检查；否则为 `cold`。`_meta` 域 glob 只用于越域判定，**不用于 known**；判定时点不得回看到收口提交（否则 C1 收口补行会把冷门追溯成 known） | 需要 `impact-reconcile.json` schema 升版（v2），旧文件按 v1 只读兼容 |
| B2 已知面漏报升档 | 沿用 D79④ 的同一形态：shadow 期只记录不拦；`miss_known` **连续 3 单为 0 且无同文件重复漏报**后升 FAIL；`over` 继续 WARN。作为**新增门行**，不替换原 `miss` 门（原门仍按 `gates.md:57` 的连续 3 单 `miss=0` 升档）；两门重叠时以更严者为准，不重复计罚 | 判据值必须写进 `shared/gates.md` 的门行，不由作者口头承诺；不新造"≥10 单/80%"这类未登记阈值 |
| B3 越域改动 | 实际 diff 文件经 `domain_of` 映射到域 D；`D is None`（根文件/无域）⇒ 不判越域。`affected_domains` 先按 `_meta` 域 id 归一化，未知 id 不参与判定，改用"路径隐含域集合"作声明集；实际域不在声明集且不是 global/shared ⇒ `cross_domain_leak`。shadow 后升 FAIL | 这是"改坏别的域且无 AC 覆盖"的唯一确定性信号；global/shared/无域豁免 |
| B4 需求条目漏领 | 需求落点收口（全部关联卡 completed）时，`漏领` 从 WARN 升 FAIL；卡侧写 `不承接需求条目` 或落点侧写放弃决定即可豁免 | 误报最低：真没人领 = 真没人做 |
| B5 豁免 | `task.json.impact_waiver` 或 `impact-waiver.md`：必须写理由 + 审查人；进入对账 JSON，不得静默 | 防"为了过门删判据"；豁免本身留痕 |

**成本**

- **轮次**：0 额外轮次（finish 内多一次本地脚本调用）。
- **token**：仅当 WARN/FAIL 输出时产生几十行文本；不注入 Agent 上下文。
- **维护**：`impact-reconcile.json` 多四个字段；`shared/gates.md` 多一段判据与观察窗；收口人要学会写 waiver。
- **误报代价（逐项）**：
  - `miss_known` 误拦的典型情形是"顺带重构改了依赖方"或"`impact_report` 的 `--paths` 本身输入不全"。前者用 waiver；后者其实是真问题（输入不全），但错误信息应指向"补预测输入或声明豁免"，不能只骂实现者。
  - 过期 FRAS 会把普通文件误标成 `known` ⇒ 必须让 A5 的 `possibly_stale` 把该文件降级为 WARN，**漂移信号是 known 判定的前置门**。
  - 多域共管文件（同一文件被两个域 glob 命中）不判越域；只判"一个域都不在声明里"。
  - 生成物/第三方/vendor/测试夹具按路径族豁免。
  - 量级：若 shadow 期误拦率 ≤1/20，代价约为每 20 单多一次 waiver 填写 + 一次评审确认，不阻塞开发，只阻塞"无解释的收口"。
- **不补**：仍然不保证不漏；`cold` 永远只 WARN；跨仓不在本方案内。

---

### 2.3 方案 C：FRAS 生命周期改造（质疑"只读不产"，重成本）

**补的漏点**：3、4 的**源头**。

| 子项 | 做法 |
|---|---|
| C1 收口补行棘轮 | 收口时，实际 diff 里属于业务域、且无 FRAS 行的文件，必须二选一：补一行（由实现 Agent/人写，Atlas 不写语义），或在 `cold_files` 登记"本次直读源码、不补行"的理由。Atlas 只做**结构校验**：路径存在、`R:` 指向存在、字段形态、`S:` 配额。"不得重复 `apis.md`/`data-models.md` 实体事实"属于**语义审查清单**，交人/评审判断，不放进 Atlas 机器判据 |
| C2 逐行 sha（可选字段） | 在 FRAS 行尾增加可选 `sha:<git blob>`；生产方（人或 `atlas fras stamp` 这类**只算哈希、不产语义**的派生命令）维护。消费时失配 ⇒ WARN，并按 B1 把该行排除出 `known` |
| C3 退役标记（仍要人登记） | 允许人工写 `[RETIRED]` 标记；Atlas **不自动发现**废弃代码/废弃仓库。没有标记的废弃行会继续被召回，这是已知盲区 |
| C4 为什么可以质疑"只读" | "只读"保证了无写冲突，但也保证了漏点 3/4 **永远不会自愈**。把"语义作者"留在 Agent/人手里、只让 Atlas 校验结构与哈希，边际职责很小；真正的成本在每单收口多写几行、以及行质量问题（可能写成正确的废话，需靠 `S:` 配额与审查压住） |

**成本**

- **token**：每单收口多写 1–10 行，约几百到两千 token；比 A 高一个量级，但只发生在收口，不在探索期。
- **轮次**：若校验器驳回形态，可能多一轮返工；设计上应把结构校验放在写入前的一次性预检，减少往返。
- **维护**：最高。要么外部生产方接受"收口补行"，要么接受"Agent 兼任生产者"；FRAS 质量成为新的审查面。
- **误报代价**：若把"必须有行"做成硬门，琐碎文件（测试、生成物、配置）会被迫写废话；必须用路径族豁免 + `cold` 理由登记。漂移 WARN 在格式化提交下会吵，需只对本次相关行检查。

**结论**：C 是唯一能从源头减少冷门与过期的方案，但维护成本与"正确废话"风险最高。**建议不以 C 起步**，用 §4 的度量决定是否进入 Phase 2。

**三方案横向对照**：

| 方案 | 补的漏点 | token | 轮次 | 维护成本 | 误报代价 | 改判据 |
|---|---|---|---|---|---|---|
| A 派工前校准 | 1、3 可见性、2 的传递链、4 的代理 | 每次 dispatch +1–2k 字符 | 0 | 低（复用 `_meta`/FRAS，仅多一个派生清单） | 2-hop 多召回（advisory，不入 predicted）；域冲突 WARN 可能偏吵 | 否（全 advisory） |
| B 收口分类升档 | 1/2/3/4 的发现，外加"对账没被跑" | 仅输出文本 | 0 | 中（schema v2 + 观察窗 + waiver） | 已知面误拦（顺带重构/输入不全），靠 waiver 与 shadow 期控 ≤1/20 | 是（shadow 后） |
| C FRAS 生命周期 | 3、4 的源头 | 每单收口多写 1–10 行（粗估几百到两千 token） | 可能 +1 返工轮 | 高（行质量成为新审查面） | 琐碎文件被迫补行/写成废话；漂移 WARN 偏吵 | 是（若做成硬门） |

---

### 2.4 最强反方与证伪条件

**最强反方论证**：

> 漏召回的瓶颈不是"还缺一个召回器"，而是**输入本身不可信 + 判据没被执行**。`affected_domains` 来自 AC 前缀，路径来自 Agent 自报；再叠一层 2-hop、域交叉、符号 grep，只是在不可信输入上做更多推断，最坏情况是把真正的依赖埋进更多候选里。更危险的是度量：`over` 永远只 WARN，预测集越宽，recall 越好看，但精度越差——这套指标会奖励"多报"，最后大家学会把预测写宽，漏召回没治好，收口先被噪音淹没。FRAS 行又是模型写的，过期与幻觉会让 `known` 分类和 2-hop 一起失真。

这个反方否决了三个备选：

- **否决"直接上全仓索引/图数据库"**：成本与 D202 的实测结论不变，且解决不了"输入不可信"。
- **否决"把 miss 无条件升 FAIL"**：过期行与合法顺带改会造成大量误拦，收口会被 waiver 淹没。
- **否决"只做度量、不改任何行为"**：度量能说清好坏，但不能让漏召回的发现更早；B0 的机器接线是零判据成本，应该先做。

**证伪条件（`discriminating_check` 形态）**：

```text
command:  在留出集（最近 30% 归档任务）上跑
          python3 scripts/recall_report.py --root <采纳仓> --archive .atlas/tasks/archive \
            --variant current,plus_domain,plus_2hop --holdout last30 --json
expected_if_false:
          plus_2hop（或 plus_domain+plus_2hop 并集）相对 current 的 hard_miss 总数没有下降，
          或 over 总数相对增幅 > 20% 且 hard_miss 无下降，
          或 shadow 期人工抽检显示 `known` 分类不足以支撑升档（抽样量与判据在 Phase 2 启动前预注册，不得事后调参）。
```

出现任一项，即判方案 A/B 的当前形态不成立：先回退到 B0（只接线、不分类），保留度量，不进入升档。

---

### 2.5 跨仓与退役边界（显式）

- **跨仓不在本 RFC 内**：`atlas solution` 当前是 Phase 1 `federated`，父仓只持清单/锁/跨仓 E2E，成员仓各自持有 `.atlas` 与 FRAS；跨仓影响面明确属 Phase 4（[solution.md:4](file:///Users/sunwenzhe/Desktop/atlas/shared/solution.md#L4)、`:167`）。因此：**成员 A 改了共享契约，不会自动召回成员 B 的消费者**。当前唯一跨仓面是 `requirements[].case_ids` 的跨仓 E2E 与 `solution check`。本方案不改变这一点；若要做跨仓召回，需要 Phase 4 的跨仓 R 边或父仓级 contract→consumer 登记，单独立 RFC。
- **废弃代码/废弃仓库仍要人登记**：Atlas 不会自动发现。C3 的 `[RETIRED]` 也只是人工标记；未标记的废弃行会继续进入召回候选。这是本方案明确不改的边界。
- **注入不是围栏**：A 的产物仍是 `dispatch.md` 建议，Agent 可以无视；B 的发现面才是确定性的。任何"已注入 ⇒ 已召回"的说法都不成立，度量只能测**表面覆盖**，不能测**是否被读**。

---

## 3. 改动面清单（本草案不改码；落地时按此清单）

- [ ] **契约/门册**：`shared/gates.md:57` 增补 `miss_known` / `cross_domain_leak` 分类、同一形态观察窗（新增门行，不替换原 `miss` 门）、waiver 语义；`shared/closeout.md` 步骤 1 与 finish 前置同步；`apply/reference.md:123-131` 更新 `aoci_candidates` 是否入 predicted 的真值口径。
- [ ] **执行层**：`_support/workflow_dispatch.py`（A1/A2/A4/A7）、`_support/workflow_context.py`（域/路径交叉与渲染）、`_support/workflow_plan.py`（域 id 校验 + 落 `base_commit`）、`_support/workflow_finish.py`（B0 接线，提交/归档前）、`_support/workflow_verify.py`（B4）。
- [ ] **适配器/脚本**：`adapters/_graph.py`（可选 `sha:` 解析、2-hop 辅助、坏行计数）、`scripts/impact_report.py`（2-hop 独立字段、A5 漂移代理、冷门清单）、`scripts/impact_reconcile.py`（v2 字段、`actual_files`、`predicted_digest` 与分类）。
- [ ] **新脚本**：`scripts/recall_report.py`（只读回放与度量，不进 `atlas_check`）。
- [ ] **测试防线**：`tests/test_workflow_context.py`、`tests/test_atlas_workflow.py`、`tests/test_impact_report.py`、`tests/test_impact_reconcile.py`、`tests/test_workflow_finish.py`；新增 `tests/test_recall_report.py`。
- [ ] **文档**：`docs/innovations/code-graph.md`、`docs/guide/token-engineering.md:232-247`、`docs/map/graph.md` 同步；修正 RFC-20261119-01 §2.4 关于行级 sha 的承诺与实装不一致（当前未实装）。
- [ ] **版本装配**：若新增脚本/测试文件，按四表同批更新装配面与测试计数棘轮（不在本草案内展开）。

---

## 4. 推荐方案与验证

### 4.1 推荐：A + B0 先行，B1/B2/B3 按 shadow 数据升档，C 以度量结果决定

分三期，每期都有独立的退出条件：

| 期 | 内容 | 退出条件 |
|---|---|---|
| Phase 1（预防 + 接线，零新 FAIL） | A1/A2/A4/A5/A7 + B0 | `dispatch-manifest` 连续产出；`impact_reconcile` 由 finish 自动触发并保持 v1 兼容输出；全量测试绿；现有 WARN 语义不变 |
| Phase 2（度量 + shadow） | A3 + B1 分类（只记录，v2 字段）+ `recall_report` | 留出集 N ≥ 20 单；人工抽检 `known` 分类可支撑升档（抽样量/判据启动前预注册）；over 增幅 ≤ 20% |
| Phase 3（升档，按需） | B2/B3/B4 升 FAIL；若 `cold` 占比高再上 C1/C2 | 观察窗满足；维护者拍板；D156 留出验证闭合 |

**为什么不是先上 C**：C 的每单成本最高，且它解决的"冷门没行/行过期"在 Phase 2 的度量里可以量化（`cold_share`、`stale_row_rate`）。先度量再决定，避免用最贵的机制去治一个还没量过的病。

### 4.2 召回率怎么算（可回放，不建索引）

**数据源**：采纳仓 `.atlas/tasks/archive/<YYYY-MM>/<ID>/` 下的 `impact.json`（预测输入 + 预测集）与 `impact-reconcile.json`（收口时的 miss/over 台账）。两者都在现有流程里落盘，不需要新埋点。

**集合重建（逐任务 t）**：

```text
P_t = touched_files ∪ inputs.paths ∪ ⋃ layers[].files      # 现有 predicted 口径
O_t = impact-reconcile.json.over                              # 预测有、实际无
M_t = impact-reconcile.json.miss                              # 实际有、预测无
A_t = (P_t − O_t) ∪ M_t                                       # 重建实际 diff 全集

校验（不是 M_t∩O_t，那个恒为空）：
  abs(A_t) == impact-reconcile.actual_count
  abs(A_t) == predicted_count − abs(O_t) + abs(M_t)
```

> `A_t` 重建只对"reconcile 与 impact.json 同源"成立；v2 起直接以 `actual_files` 为准，v1 才走重建。`impact_reconcile` 的 actual 只含 `git diff`，不含未跟踪文件；v1 无法区分是否新增过未跟踪文件，统一标 `actual_may_miss_untracked`，主结论优先用 v2 样本。

**指标**：

| 指标 | 公式 | 用途 |
|---|---|---|
| `recall_t` | `abs(P_t ∩ A_t) / abs(A_t)` | 主指标；按任务取中位数与 p10，不取平均（防止大任务掩盖） |
| `hard_miss_t` | `abs(M_t ∩ known_t)`；`known_t` = **预测时点** FRAS 有行且该行通过 A5 新鲜度检查（不含 `_meta` 域 glob） | 真正"该召回却没召回"的量；方案 A/B 要压的就是它 |
| `cold_share_t` | `abs(A_t ∩ cold_files) / abs(A_t)` | 冷门模块占实际改动的比例；决定 C 是否值得上 |
| `over_rate_t` | `abs(P_t \ A_t) / abs(P_t)` | 预测偏宽；升 recall 时不得显著恶化 |
| `injected_chars_t` | 取 `dispatch-manifest.json` 的注入字符数 | token 成本，按 p50/p90 报 |
| `domain_leak_t` | `A_t` 中映射到未声明域的 actual 文件数 | 域判断/越域信号的真值 |

**变体对照**（同一批任务、同一代码态）：

- `current`：现有 `impact.json` 的 P_t。
- `plus_domain`：A1 的域/路径交叉（不加文件，只改"是否该出 WARN"与注入指针）——用 `domain_leak_t` 的检出率衡量，不混入 recall。
- `plus_2hop`：P_t ∪ A3 的 2-hop 候选。
- `plus_symgrep`（可选）：P_t ∪ A6 的定向引用扫描。
- `plus_all`：`plus_domain ∪ plus_2hop`（`plus_symgrep` 单独报，不混入默认并集）。

**实现约束**：

- 只读：`recall_report.py` 不写任务目录，不跑 Agent，不启动浏览器；只读归档 JSON 与 `git show`（FRAS 在任务收口提交时的内容用 `git show <commit>:<path>` 取）。
- 回放基准：actual 的 base 取 `impact.json.inputs.diff_base`（与 `impact_reconcile` 同语义）；为空退 `impact-reconcile.diff_base`；仍取不到才标 `base=weak`，不计入主结论。FRAS 的 known/新鲜度取**预测时点** `impact.json.head`，用 `git show <head>:<fras>` 取，不用收口提交。
- 一致性闸：`abs(A_t) == actual_count` 且 `abs(A_t) == predicted_count − abs(over) + abs(miss)`；不满足标 `skip_reason=inconsistent`。v2 有 `predicted_digest` 时直接比对 `impact.json` 内容摘要；v1 若 `impact-reconcile.head_report != impact.json.head`，标 `skip_reason=prediction_drift`（不用 mtime，归档/新克隆后 mtime 不可信）。
- 时点：`known_t` 与 A5 漂移判定都取**预测时点**（`impact.json.head` / `task.base_commit`），actual diff 取收口前 `diff_base` 起的差集；两者不能混用，避免 C1 收口补行把冷门追溯成 known。
- 输出 `covered_tasks / skipped / weak_base` 三个计数；样本 < 20 单时只出描述性统计，不宣称显著。

**报告形态**：每任务一行（recall / hard_miss / cold_share / over / chars / leak），末尾聚合中位数与 p10；JSON 与 Markdown 双份，字节确定性（无时间戳），便于把同一份报告贴进评审。

### 4.3 变异钉子（M-R 系列，落地时配）

| 钉 | 摘除什么 | 期望变红 |
|---|---|---|
| M-R1 | 摘 A3 的 2-hop 扩展（只留 1-hop） | 三段链留出案例的 `hard_miss` 回升，`recall` 下降 |
| M-R2 | 摘 A1 的域三源并集（退回只信 AC 前缀） | 域命名不一致夹具的 `domain_leak` 未被点名 |
| M-R3 | 摘 A4 的冷门清单 | 无 FRAS 行夹具不再出现在 `cold_files`，`cold_share` 归零（假绿） |
| M-R4 | 摘 B1 的 `known` 判定（全部当 cold） | `miss_known` 恒为 0，升档永不可能触发 |
| M-R5 | 摘 B0 的 finish 接线（退回人跑） | 不对账的夹具不再产生 `impact-reconcile.json`，finish 仍放行 |
| M-R6 | 摘 A5 的路径存在性检查 | 死行夹具仍被当成候选源 |

每颗钉按 `proposals/README.md` 的负断言消融规则：先摘守卫实跑确认变红，再还原；只证明"该红的红了"，不证明"该绿的绿"不算完。

### 4.4 回归与不回归

- 现有 `tests/test_impact_report.py`（双跑字节一致）、`tests/test_impact_reconcile.py`、`tests/test_workflow_context.py`、`tests/test_atlas_workflow.py` 必须全绿；新增字段不得改变旧字段语义。
- `impact-reconcile.json` 升 v2 时，旧 v1 文件只读兼容；`impact_reconcile` 对缺 `actual_files` 的旧台账仍能出旧格式结论。
- 注入体积：`dispatch.md` 新增段必须有硬上限（A2/A3/A4 各自上限），并纳入 `dispatch-manifest.json` 的字符统计；不得挤占 `MAX_SPECS=3` 的规范预算。
- 确定性：`recall_report` 与 `impact_report` 一样，同代码态双跑字节一致；禁止时间戳。

### 4.5 留出验证（D156 触发与独立性）

本 RFC 触及 `scripts/`、`_support/`、`shared/`，触发 D156 (b) 路径族。§1 的四个漏点没有 `bugs.md` 同根族锚，暂不触发 (a)；若评审出现 ≥3 条重复 finding，则按 (a) 同批补锚。落地时必须补齐以下留出验证并附原始输出：

- **留出集**：按时间切分，最近 30% 的归档任务只用于验证，不参与任何阈值/上限的选择；再留一个**整域留出**（选一个域，完全不用于调参），防止规则只对某域过拟合。
- **pre-fix 红**：在实现 A3/B1 之前，先在留出集上跑 `current`，把"存在 hard_miss 且 2-hop 可覆盖"的任务按规则（不是看结果挑）登记为预注册案例；实现后同一批案例必须翻转。禁止实现后再回头挑案例。
- **独立性三条**：
  1. **判据输出翻转**：预注册案例的 `hard_miss` 从 ≥1 变 0，或 `miss_known` 从 WARN 变 FAIL；仅 WARN 文案变化不算。
  2. **变异增量杀伤**：既有钉全绿，摘掉 A3/B1 后预注册案例变红。
  3. **结构不可达**：留出夹具必须是三段跨域链 + 一个冷门文件，不能由既有 `test_impact_report.py` 的两行单域夹具只改路径/日期得到。
- **三态**：本草案为 `未闭族`；落地时按实跑结果写 `闭族` / `未闭族` / `单案修复（无留出集）`，不得空口宣称闭族。

---

## 5. 已知盲区（不装懂）

1. **注入不等于读**：本方案提高的是"摆到 Agent 面前的东西更全、更早"，不是"Agent 一定看"。发现面仍靠实际 diff。
2. **冷门永远存在**：没有 FRAS 行的模块，A 只能点名，B 只能记 cold；要根治只能上 C，而 C 依赖人/Agent 写行。
3. **R 边缺失不是跳数问题**：A3 只能利用已登记的边；没登记的跨域依赖仍会漏，除非用 A6 的定向扫描（误报高，默认关）。
4. **行质量不可机器保证**：FRAS 是模型/人写的，`known` 分类只能证明"有账"，不能证明"账是对的"。
5. **跨仓**：Phase 1 federated 下不存在跨仓召回；Phase 4 之前不要宣称能覆盖。
6. **废弃代码/仓库**：Atlas 不自动发现；未登记退役的行会继续被召回。
7. **度量样本**：采纳仓归档任务数量有限时，指标只能作为趋势与回归对照，不能当统计显著性结论。

---

## 6. 台上能讲的大白话

> 落地以后，Atlas 对"功能做不全"能说到这个程度：**开工前，它会拿仓里已有的域表和语义行对一遍——你写的域和你要改的路径对不上、或者你要改的模块根本没建账，它当场点名，不再让你闷头开干；收口时，凡是改到了它有账的模块却没被预测到，不再只是黄色提醒，而是拦住收口，要你说清楚为什么。没建账的冷门模块和跨仓依赖它还是会漏，但它会明确告诉你"这块我没账"，而不是假装看全了。**
