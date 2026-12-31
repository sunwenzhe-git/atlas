# RFC-20261231-05 · 归档卡增量指路与快照条目隔离（#183–#185）

> r2 · 2026-12-31 · 慢车道方案，[A 路](REVIEW-20261231-05-a-issues-183-185-workflow-guidance-and-items.md)与 [B 路](REVIEW-20261231-05-b-issues-183-185-workflow-guidance-and-items.md)复核通过，维护者拍板「可以，落吧」已落刀。本地分支 `fix/issues-183-185` 实现提交 `27191aa6`、golden 提交 `2823a0f`（基线 `e454ab6a`），并已合并最新 `main`（`7e7e41e5`）为 `41654a9f` 与合并后 golden `bd31f63e`，分支为 `main` 的后代可直接 `--ff-only`；步骤 3 人工复核、合入本地 `main`（主工作区有新并行 WIP）、推送与关闭 issue 由维护者决定，当前尚未执行。正文行号基线 `e454ab6a`。
> 来源：[关联需求参数形态 #183](https://github.com/sunwenzhe-git/atlas/issues/183)、[跨仓路由 #184](https://github.com/sunwenzhe-git/atlas/issues/184)、[快照误入条目 #185](https://github.com/sunwenzhe-git/atlas/issues/185)。三个 issue 均为 OPEN、无评论。

## 1. 哪些人会遇到什么

| 场景 | 隔离 Git 仓实测（源包脚本） | 修正目标 |
|---|---|---|
| #183 单仓已完成卡 | `workflow verify --unit T-demo` 返回 2，提示中的 `--requirement product/requirements/demo#R-01` 交给 `atlas_change.py --unit CHG-20261231-97 --report rep.md --stage prod --dry-run` 返回 2「关联需求形态非法」；仅改 `demo#R-01` 即 0、`preview` | 命令填需求短名，目录只用于说明文件位置 |
| #184 成员仓已完成卡 | `meta.solution` 非空时仍先指本地变更，再指父仓 `create`；仅有 `类型=跨仓子需求` 时只指本地。隔离仓 Python 3.12 实跑合法 `xc#R-01`，返回 `created`，`xc/changes/CHG-20261231-97/record.json` 存在 | 直接指向既有父需求的变更或缺陷命令，用父仓条目 |
| #185 无表格、无列表的草稿 | `workflow requirement --slug fs --from-file draft.md --json`，BOM + `**fact_snapshot**：` + 缩进 `domain-a：sha256:` 接 64 个 a，空行接一句正文，结果为 2 条，正文排到 R-02。改成 `如下` 加 `domain-a：product/facts/domain-a-facts.md @ e454ab6a sha256:` 接 64 个 b 也是 2 条；单行 `无` 为 1 条 | 快照保留在确认稿里，不占条目号；正文从 R-01 起 |

DR1：`28b3efb0`、`DESIGN.md:715` D247、`proposals/RFC-20261231-02-issues-175-181-pipeline-fixes.md:101-112` 的 #175/#176 已落地。`tests/test_atlas_workflow.py:6370,6381` 恰好断言了不可消费的路径和 `create`；`:6387-6428` 覆盖了标题、键冲突，但未核对非碰撞快照的输出条目。以上命令结果是修订这两处预期的新证据。无意改变 `completed` 仅表示卡已归档的含义。

## 2. 决策与取舍

### A. #183、#184：先判断属于哪个仓，再拼提示

只在 `scripts/atlas_workflow.py:1542-1614` 的归档 `completed` 分支调整增量指路。保留归档位置、`finish --unit` 重试、防手工移动提示、`no_task_card`、rc 2、JSON 结构与不写 attempts 的行为。其余状态及活跃卡不动。

1. **安全定位**。收拢在现有 `_safe_archived_base_ref` 及其调用处，卡顶层 `requirement_root` 只作仓内逻辑引用。先检查原始字符串再构造路径：仅接收规范仓根相对 POSIX 路径，拒绝首尾空白、绝对路径（含盘符）、反斜线、危险字符、空段、`.`、`..`。从仓根沿未解析路径逐级拒绝符号链接，再校验解析后仍在仓内；不能先 `resolve()` 消掉别名。按配置资产根核实 `resolve_requirement_root`，再以 `requirement_lineage_base` 把合法 `changes/`、`bugs/` 节点还原成根需求（`_support/workflow_plan.py:1697,1986`）。只读合法根的 `read_requirement_fields`；整个定位与读字段过程统一捕获 `OSError, RuntimeError, ValueError, LayoutError, PlanError`，失败记为根未知，不回显异常或原始值，不妨碍独立的跨仓指针判断。不得从未核实路径直接截末段。
2. **跨仓优先**。`task.json` 的 `meta` 为字典且 `meta.solution` 为去空白后非空的字符串，或安全根的 `类型=跨仓子需求`，任一命中均只给父仓增量提示；指针单独命中时不要求成员目录仍存在。仅在两者均未命中时区分缺省与损坏：`meta` 缺省或字典中无该键可按根判断，显式非字典 `meta` 或非字符串、空白 `solution` 则只提示核对。明确「若需变更既有父需求，请在父仓根目录核对 `atlas.solution.yaml` 与父需求 `items.md` 并执行」；`meta.requirement` 是查找线索（`_support/solution_task.py:861`），不是 `meta.solution` 的值。固定模板，不把元数据值拼入命令。不得混入本地 `atlas change`、`atlas bug`、成员 `changes/`、`bugs/`、新建父需求 `create` 或成员 `plan` 指令。

   ```text
   atlas solution requirement change --requirement <父REQ-id> --id CHG-YYYYMMDD-NN --related <父REQ-id>#R-NN --from-file <path> --dry-run
   atlas solution requirement bug --requirement <父REQ-id> --id BUG-YYYYMMDD-NN --related <父REQ-id>#R-NN --from-file <path> --dry-run
   ```

   两处父 ID 同值，R 编号取父条目；`<path>` 是父仓根相对路径或绝对路径，`--stage` 省略默认 `prod`，其他阶段显式指定 `--stage integration` 或 `--stage test`（`scripts/atlas_solution.py:320,651-657`）。预览核实后将 `--dry-run` **换成** `--apply`。以 `shared/solution.md:86-87`、`scripts/atlas_solution.py:297-324`、`_support/solution.py:4442-4498` 为准；父仓须合法且父根已确认、已拆或已收口。此命令建父节点，不承诺自动改清单。
3. **单仓**。仅对已核实的活跃根、类型为初始需求（含约定的缺省类型）、根状态为 `已确认`、`已拆` 或 `已收口`（`_support/bug_backflow.py:134-135`）给本地模板，保留「若本需求已收口」条件。候选、缺失和非法状态只提示核对。两条命令均完整输出，示例中 `demo` 取已核实的根目录短名：

   ```text
   atlas change --unit CHG-YYYYMMDD-NN --requirement demo#R-NN --report <path> --stage <prod|integration|test> --dry-run
   atlas bug --unit BUG-YYYYMMDD-NN --requirement demo#R-NN --report <path> --stage <prod|integration|test> --dry-run
   ```

   说明如何替换编号、根 `items.md` 中真实存在的条目、报告路径与阶段，正式执行去掉 `--dry-run`。落地时 `<path>` 统一写作 `"<path>"`（双引号包裹占位符），兼容含空格报告路径，本地与父仓四处一致。落点说明仍用安全的仓根相对路径，保留 `plan/dispatch/verify`。卡归档不等于根归档：实体在 `requirements/archive/` 的单仓根只说明只读（`_support/bug_backflow.py:147-157`）。其余无法判定的情况（含已删除节点、异常字段）只提示核对所属仓与根需求，不给猜测的可执行命令。此处取代旧 `<base>#R-NN` 回退断言，保留不泄露脏路径的保证。

**最强反方与证伪**：允许带目录的锚点可方便手填，但 `REQUIREMENT_RELATED_RE`（`_support/workflow_plan.py:832`）同时服务短名和限定增量引用，`_related_target`（`_support/bug_backflow.py:125-138`）与父仓 `--related` 又有不同限制。只修提示，不扩大语法，保留原合法 `slug/changes/ID#R-NN` 等形态。若合法根上的实发模板不能被消费者接受，则 A 不通过。仅修 #183 会让跨仓误写真的可执行，故两条一起验收。

**#184 的可选拦截不纳入本案**：手输本地命令确实能创建成员节点；纠正提示不能阻止它。`shared/solution.md:65,186` 区分成员正文和父需求增量，未将全部成员局部改动定义为父需求改动。禁止本地新建会让现有成功路径失败，且父仓复用 `bootstrap_defect`。本案不加类型拒绝、不迁移已有节点、不改变本地或父仓写权限；若产品要求是强制父仓独占所有成员增量，则必须改判本案范围，不能凭提示修正宣称已防绕过。

### B. #185：只从条目输入中排除前导快照映射

`_support/workflow_plan.py:1240-1334,1353-1452,1562-1571`：渲染去重按固定头碰撞键决定，根需求通常没有 `fact_snapshot` 固定头。条目提取过滤键行，却留下映射行。`_global_fact_snapshot_segment:969-995` 遇空行不停，用其整段做减法会吞掉正文；直接换成去重正文既留有非碰撞键，又可能丢掉 `_heading_title` 所需的 H1。

- 在共用 `_extract_requirement_entries` 入口先对提取副本做 `str(text or "").removeprefix("\ufeff")`，仅去一个开头 BOM。`scripts/atlas_solution.py:705,723` 的 UTF-8 读取可保留 BOM，实测共用入口会把键、映射、正文算作三条。处理后的副本参与结构化与兜底两种提取，不改变渲染输入。
- 仅逐行兜底时按**原草稿行序**识别前导元数据，复用前导 H1、元数据键和围栏识别。前导空行、至多一个 H1、空行和连续元数据键可进入，首个正文、其他标题或围栏结束前导识别。按去 BOM 后、未剥围栏的原行标出映射行号，沿用 `strip_fences` 的逐行对齐，兜底忽略标出行。表格、列表优先级及围栏规则原样。
- 只有前导 `**fact_snapshot**`（中英文冒号，键和值去首尾空白，值为空或 `如下`）能开启映射。只排除紧接的连续完整行：允许行两端和分隔符两侧水平空白，域键 `[A-Za-z0-9][A-Za-z0-9._-]*` 或 `__global__`，分隔符 `：`/`:`；值整行匹配 `sha256:[0-9a-fA-F]{64}` 或 `相对路径 @ 短提交号 sha256:64位十六进制`。生产格式从右端锚定 `[ \t]+@[ \t]+[0-9a-fA-F]{4,64}[ \t]+sha256:[0-9a-fA-F]{64}`，前面保留非空路径（可含空格与 `@`）；兼容 `git rev-parse --short` 配置长度（实际生产者 `_support/fact_writeback.py:561-592`）。遇空行、键、标题、围栏或首个不匹配行即停，停止行仍按原规则处理。`无`、普通冒号句、正文中的示例、截断摘要均不触发宽泛删除。不得复用 `strip_leading_requirement_header:1395-1407` 的「含冒号」条件删除条目。
- 共用入口 `extract_requirement_entries`（`_support/solution.py:4232,4268` 父/成员草稿）同输入同结果。标题从原文取，确认稿、首部 INFO、JSON 字段、编号上限、零条目规则保持原语义。仅有快照时按原零条目策略报错且不落目录；内部 `allow_zero=True` 仍可返回空。存量文件不重算、不重编号。

**最强反方与证伪**：整段跳过可兜住任意手写格式，但一条正常冒号需求丢失就会悄悄缩小覆盖。只识别有完整证据的映射；若生产者样本仍进条目，或同形正文在块外丢失，则 B 不通过。确认稿排版与快照字段校验不在本案内。

## 3. 改动面、验收与兼容

- 实现仅 `scripts/atlas_workflow.py`、`_support/workflow_plan.py`。测试以 `tests/test_atlas_workflow.py` M450/M451 现有用例为起点，父仓复用 `tests/test_solution_requirement_create.py:581` 的合法父仓夹具。正式实施同步 `shared/gates.md` 既有回归说明、`DESIGN.md` 决策、`CHANGELOG.md` 与派生夹具/地图。工作区并行修改不作基线、不覆盖；实施按可隔离的干净提交重新核对差异。
- **A1**：活跃根卡与其变更、缺陷卡，含自定义资产根；从真实 stderr 提取命令，替换占位参数，按 argv 调用真实 `atlas_change.py` / `atlas_bug.py` 预览，不用 shell、不在测试中重写 `--requirement`；断言 rc 0、preview、目标目录正确且无写入。反例带目录前缀仍 rc 2。覆盖候选/缺失/非法状态、归档根、脏路径（含 `./`、双斜线及尾斜线）、已删节点、链接别名与循环、缺失或异常元数据、非 completed、`--json` 与 `--dry-run`，核对暂停原因与无 attempts。
- **A2**：仅指针、仅根类型、两者同时存在、指针存在但落点已删、旧成员增量卡均走父仓；检查两条命令与本地错误指路的缺席。用不同于成员短名的父 ID 和父条目替换模板，从真实输出驱动 `atlas_solution.py` 两种预览，rc 0 且两仓均无新节点。保留现有 `--apply` 与父仓收口用例。
- **B1**：`--from-file`（含 BOM）和 `--text`，简写/生产格式（含空格、`@` 路径）、多域及 `__global__`、H1 和交错元数据，另给 `extract_requirement_entries` 直接传带/不带 BOM 的同文；比对 dry-run 数量、JSON `items` 整数、`items.md` 的逐字正文/编号/总数、确认稿标题和非碰撞快照均保留。过空行、下一键、标题、围栏或普通正文后同形行不删除；单行 `无`、紧接冒号句、列表、表格、纯快照、公开提取入口分别对照。
- **验证纪律**：以消费者真跑和产物对照替代仅搜索提示词；按 `AGENTS.md`、`shared/closeout.md` 完成测试联动、全量、装配、独立复验和清账。复核时分别回注路径前缀、错误父命令与映射泄漏，按 `shared/global-rules.md` §6 证明。此为验收要求，不是已通过声明。
- 门类决议：不适用（非门类）。无新门、无 WARN 升 FAIL；纯元数据草稿回到现有零条目判定。无 CLI 参数、机器输出结构、存量数据或装配接线更改。

## 4. 落地与收口核对记录（2026-12-31）

- **实施位置与授权**：维护者原话「可以，落吧」。主工作区 `main`（`e454ab6a`）存在并行未提交 WIP 且改动同批文件，按 §3 在基于 `e454ab6a` 的干净 worktree 分支 `fix/issues-183-185` 实施，不覆盖主工作区在飞文件。Red First：先改 M450 断言得 `AssertionError`（旧代码只给 `atlas change` 且含路径前缀），实现后绿；先加 M451 #185 断言得 `assert 4 == 2`（快照两行混入条目），实现后绿。未新增 `def test_`，沿用 M450/M451 扩展，`shared/gates.md` 同步说明。
- **独立复验与增量修复**：fresh-context 独立复验确认 #183/#184 原问题及 18 个路径/指针变体消失、父仓预览 rc=0，并查出 3 个同族边界遗漏：`meta: null` 未区分缺键、`#\t标题` H1 未复用 `_LEADING_H1_RE`、映射冒号前空白未允许。三处均先 Red First（`AssertionError`）后最小修复，相邻需求子集 90 passed。
- **四段变异证明（`scripts/mutation_proof.py`）**：8/8 PASS（基线绿、注入红、sha256 逐字节一致还原、复绿）：M450 共 4 变体（摘归档增量指引、`--requirement` 回注 `{base_rel}#R-NN`、摘跨仓父仓分流、`"meta" in task` 改回 `solution_meta is not None`）；M451 共 4 变体（摘快照映射下标排除、H1 改回 `startswith("# ")`、正则摘冒号前空白、摘 `strip_leading_requirement_header`）。证据落盘 `/tmp/atlas-183-185-mutation/`。
- **步骤 3 触发与交叉检查**：`closeout_derive.py --diff-base HEAD` 原始输出：
  ```text
  本清单不含语义触发行，正文自查
  [自动] 步骤 1（含 DESIGN §12 / 共享内核 `_support/` / 脚本 / 核心链路契约触发）
  [自动] 步骤 2 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩
  [人工] 步骤 3 —— 触发：改动触及核心业务链路 / 权限 / CI / 依赖 / 契约
  [人工] 步骤 5、[人工] 步骤 7、[人工] 步骤 13
  ```
  `git diff --name-only`：`CHANGELOG.md`、`DESIGN.md`、`_support/workflow_plan.py`、`docs/map/atlas-map.html`、`docs/map/cli.md`、`duty-review/QUEUE.md`、`scripts/atlas_workflow.py`、`shared/gates.md`、`tests/test_atlas_workflow.py`（另加本 RFC 与两份 REVIEW 新文件）。
  Always-Human 命中第 5 条 `shared/gates.md`（既有钉说明更新，无新增门/门判据升降级），步骤 3 不代签，留维护者人工复核。与 `bugs.md`「工作流 / 审查 / 回推 / 写回」同根归纳对照：①「同一判据多处计算」——命令生产端参数拼接与 `_related_target` 消费判据对齐、条目提取共用入口统一快照边界；③「从正文推断机器字段区分声明与举例」——快照排除限定前导 `fact_snapshot` 键且为完整映射格式，块外同形行按正文保留，不误删。归档指引族在本入口各分支闭族覆盖；快照过滤对完整映射格式闭集，其它自由手写格式按设计不删（保守不误删正文）。
- **可逆性**：不迁移、不重编号、不改落盘 schema，仅改只读提示文案与新草稿条目输入筛选；可一步 `git revert` 撤销本批提交。
- **审批边界**：步骤 3 待维护者人工复核；未推送远端、未发版、未评论或关闭 GitHub issue。
