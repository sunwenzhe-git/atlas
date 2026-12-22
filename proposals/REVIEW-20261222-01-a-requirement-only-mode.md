# REVIEW-20261222-01-a · RFC-20261222-01 r1 独立评审（A 路）

> 轮次：r1 · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（只读，fresh context）
> 冻结输入：`proposals/RFC-20261222-01-requirement-only-mode.md`（215 行，未跟踪）+ 其引用的仓内文件
> 事实基线：`HEAD = ed9ec5b`
> 结论：**需重大调整**（方向与七条拍板一致、无方向性错误；2 Critical + 14 Major）

## 独立复述

- **(A) 执行层 requirement-only**：`plan`/`run` 的 `--requirement` 必填且只收需求落点（文本/普通文件 exit 2）；退役无参重跑保指针与占位卡；新增 `atlas workflow requirement --slug`；`write_task_card` 必填 `requirement_root`；删直填 `requirement-items.md` 与覆盖矩阵直填分支；活跃无根卡 verify/finish/plan 硬拒（新 cause `requirement_mode_required`），归档旧卡只作历史；无父级历史缺陷改为自建初始需求落点。
- **(B) solution 跨仓分层**：父仓完整需求落点 `requirements/<REQ-id>/`；成员仓 `跨仓子需求` 落点（成员需求唯一正文，`**跨仓来源**` 元数据）；父清单 `requirements[]` 删 `scope`、增必填 `requirement_root`；`solution task create` 读成员落点建 requirement 模式卡、成员卡 `acs` 取成员 AC；新增 `atlas solution requirement create`（父落点 + 成员落点 + 回填清单）；父仓窄写边界扩到成员 `requirements/<task_slug>/`。

## 事实核验（要点）

| 断言 | 核验 | 备注 |
|---|---|---|
| `scripts/atlas_workflow.py:273-347` 同参数文本/文件回退；`:349` 占位 | ✅ | cmd_plan 实际到 `:547`，区间偏大 |
| `workflow_plan.py:373-560` decompose / `:1595-1647` 直填骨架 / `:1648-1750` write_task_card | 结论成立、区间偏大 | 直填分支 `:396-421`；直填骨架 `:1595-1622` |
| `workflow_verify.py:116-127` 双表头；`:235` 无根跳过 | ✅ 精确 | |
| `workflow_finish.py:961-969` 无落点不收口 | 结论成立、定位偏 | 真实机制在 `:1501-1503`/`:244`/`:908-914` |
| `shared/single-source.md:13,77-78` 直填保留 | ✅ | 另 `:79,:80` 也含直填口径，改动面漏列 |
| `rings/facts/reference.md:535-539` | 部分 | 漏 `:530`（§12.2 直填保留）与 `:588`（§12.6 直填模式行） |
| `solution_task.py:335-422` / `:262-284` scope | ✅ 精确 | |
| `shared/solution.md:47-54,95` | ✅ | 窄写边界同口径句还有 `:3`、`:130` |
| `solution.py:417` 已知键 | ✅ | 另 `:660-662` scope 必填、`:2064` 写 scope |
| `tests/test_atlas_workflow.py` **144 处** `--requirement` | ❌ | 实测 **148 处**；另 `test_solution_task.py` 5、`test_bug_workflow_integration.py` 2 |
| 删除 `--direct` | ❌ 自相矛盾 | 全仓无 `--direct`；§2.3 自认不存在 |
| 已归档旧卡不参与判据 | verify 侧成立；**finish 侧不成立** | `cmd_finish` 用 `include_archived=True`（`atlas_workflow.py:1127`），新前置须显式判 `_archived` |
| `requirements_digest` 是否受字段切换影响 | 正面核验 | `solution.py:1395-1412` 只投影 5 键，不含 `scope/task_slug`，换字段不使存量锁摘要失配 |

## Critical

- **C1 自举死锁**：`requirements[].requirement_root` 必填（parse 层）⇄ `solution requirement create` 需先读清单里已声明成员行才能建落点/回填；新仓 `requirements: []` 拿不到 `task_slug`，先手写清单又因落点不存在而 `load_manifest` 失败。建议：parse 层只校验 `requirement_root` 形态，存在性/类型/跨仓来源校验放 `solution check`；或 create 允许创建清单行（含 `--task-slug`）。
- **C2 父仓写成员 `requirements/` 打红 `solution check --strict` 且无人提交**：成员仓变 dirty ⇒ strict FAIL；父仓不能提交成员仓；提交后 head 变化 ⇒ 锁漂移 FAIL；封条要求成员卡由成员仓 git 跟踪。RFC 未给提交次序/中间态；`shared/solution.md:3/:130/:176` 等窄写边界句未全列。

## Major

- **M1** `requirement_mode_required` 记 `charged=True` 与词表语义冲突；旧卡 verify 两次即撞 `budget_exceeded`，重建指引不可达。改 `charged=False`（rc2，结构非法/前置），或前置于预算门且不记账。
- **M2** 新前置位置/dry-run/归档目标/JSON payload 未定义：verify 顺序 `staged_empty → worktree_dirty → backflow → 预算门 → 机制门 → topology → governance → 审查`；覆盖/落点对账是审查后 WARN；`run --dry-run` 短路。
- **M3** `plan` 拒绝同 unit 活跃旧卡范围不明；`--prune-orphans` 对无根 todo 卡无守卫（`atlas_workflow.py:243-251` 只在有 `requirement_root` 时保护）会静默 `rmtree`；`write_task_card:1671-1679` 的 `prev_root` 回落是第二条保指针路径；`raw_req is None` 的 split 拦截成死代码。
- **M4** 活跃旧卡唯一出路写成「清理旧卡目录」丢证据且归档 ID 不可复用；应写两条出路（人工置 completed → archive → 换新 unit；归档旧卡只能换 unit）。
- **M5** 新 `items.md` 生成形态未对齐：`_node_items_map(strict=True)` 要含「原文」列表；`_requirement_item_exists` 要 `| R-NN |`；增量门 `条目总数 == 行数` FAIL；ID `R-\d{2,3}`；「无结构化行按正文非标题行提取」若不进表会全线失配。
- **M6** `跨仓子需求`/`跨仓来源` 连带面漏改：`tests/test_atlas_workflow.py:3870` `len(REQUIREMENT_FIELD_KEYS)==11` 硬钉；`workflow_plan.py:623`、`fact_writeback.py:4`、`validate_increment_lineage.py:228` 的「11 键」文档；`REQUIREMENT_TYPES` 消费点（verify/finish/bug_backflow/plan）；`bug_backflow.defect_intent` + `validate_bug_ledger` 陷阱（缺陷报告落根会撞 FAIL）。
- **M7** 成员卡 acs 改成员 AC 会把成员 E2E 前置从恒 SKIP 变实判，存量 red 用例可能一次性打红成员卡。
- **M8** `solution task acceptance --backfill` 仍写父 AC；`--resume` 幂等判据依赖 `req["scope"]` 悬空；`_pointer` 写 scope。
- **M9** 漏改文件清单：`atlas_bug.py:311-317` + `test_bug_workflow_integration.py:767,777`；`workflow_progress.py:370,67`；`atlas_continue.py:705`；`atlas_review.py:626`；`templates/atlas.solution.yaml:32,38,45`；`rings/facts/reference.md:530,588`；`single-source.md:79,80`；`shared/solution.md:3,130`；`atlas_workflow.py:8` docstring / `bin/atlas.js:64`；M230/M236 等既有钉（M236 语义相反需反转/退役）。
- **M10** manifest 硬切换：`scope` 若从 known 删除会落入 `unknown` 只 WARN，不是显式报错；`_manifest_text` 整文件重写会丢注释/未知键，回填须行级保字节（仿 `fix_acs`）。
- **M11** `task_slug` 收紧打红存量清单（如 `web_api`），升级须知未写；`_valid_task_slug` 与 `_slug_ok` 两份判据未收敛。
- **M12** §4.5 留出验证缺节/缺触发面原始输出/缺三态 QUEUE 行与残留风险；触发 (b) 草案轮 `git diff --name-only` 为空需显式声明落刀轮补。
- **M13** 候选态仍只 WARN：新建落点不确认也能 plan 全绿，#114 的无声默认换了入口；需显式决策（硬拒或登记后置）。
- **M14** 新命令原子性/幂等/失败回滚未定义；半截落点会被 `_valid_requirement_dir` 当合法；并发同 slug 无抢占语义。

## Minor

m1 行号偏差；m2 测试用法 148 非 144；m3 `--direct` 自相矛盾；m4 `requirement --requirement <文本>` 与 `plan --requirement <落点>` 同 flag 语义相反，建议 `--text/--from-file`；m5 `solution requirement create` dry-run 约定未钉；m6 `validate_increment_lineage` 已接受 base 任意类型（无需改，写明）；m7 落刀首跑点名三测试 `test_platform_skips.py`/`test_map_anchors.py`/`test_canonical_consistency.py`；m8 门册 `gates.md:63` 双词表描述失效；m9 `verify --json` 无落点 `requirement` 键恒缺的钉需退役/重定义。

## 建议

1. **拆 RFC**：A = 执行层 requirement-only；B = solution 跨仓分层（独立破坏面/回滚面）。
2. 若不拆：先落落点生成能力再切 `scope → requirement_root`，避开 C1。
3. 最小化 A：「plan 缺 `--requirement`/传文本 exit 2」+「活跃无根卡 verify/finish FAIL（uncharged）」即可拿到大部分收入。
