# RFC-20261222-02 · solution 跨仓需求分层（父完整需求落点 + 成员仓 `跨仓子需求` 落点，r4）

- **状态**：**r4 实现已落刀工作树（2026-12-22；待维护者指示提交/推送/发版，同批 0.7.0）**
- **日期**：2026-12-22 · **owner**：@sunwenzhe
- **关联 issue**：`sunwenzhe-git/atlas#114`（§15 类别 4 自感知上报；与 RFC-20261222-01 同源拆出）
- **关联 RFC**：`proposals/RFC-20261222-01-requirement-only-mode.md`（执行层 requirement-only；本 RFC 依赖其落点/卡原语，两份同批落刀，顺序见 §2.4）
- **评审留痕**：r1 `proposals/REVIEW-20261222-01-a-requirement-only-mode.md` / `-b-…`；r2 `…-a-r2-…` / `…-b-r2-…`；r3 `…-a-r3-…` / `…-b-r3-…`（r3 终审修后通过；意见处置见 §5）
- **档位声明**：**全档**——跨 solution 契约 / 执行层 requirement 类型 / manifest schema / 跨仓写入边界 / 装配面
- **演进车道**：**慢车道**（`shared/solution.md` / `shared/single-source.md` / `shared/layout.md` / `shared/gates.md` / `_support/` / `scripts/` / `templates/` / `tests/` / `docs/map/`）
- **维护者已拍板（本 RFC 不再重开）**：
  1. 父仓完整需求也走**标准 requirement 落点**（`<solution assets>/requirements/<REQ-id>/`）；
  2. 成员仓 `requirements/<task_slug>/` 是成员那份需求的**唯一正文源**，类型 **`跨仓子需求`**（新增 `REQUIREMENT_TYPES` 值）；
  3. 父仓 `atlas.solution.yaml` `requirements[]` **`scope` 废弃**，改必填 `requirement_root` 引用成员仓落点；
  4. 成员卡使用**成员自己的 AC**（如 `AC-WEB-001`）；父仓 `AC-SOLUTION-*` 只服务父仓跨仓 E2E / crosswalk；
  5. 父仓创建完整需求时**可跨仓写成员 `requirements/<task_slug>/`**（窄写边界扩到此处；不写成员产品事实/代码）；
  6. 状态门 A 同样适用于 `solution task create`（父/成员落点须 `已确认`/`已拆`）；旧跨仓卡用迁移路径，不保留运行时双轨。

---

## 1. 现象与取证

### 1.1 触发形态（抽象）

- **规则 / 环节**：`atlas solution task create`（`_support/solution_task.py:335-421`）、`atlas.solution.yaml` `requirements[]`（`_support/solution.py:400-430,650-710,2057-2064`）、`shared/solution.md:47-54,95,176`
- **触发时机**：父仓把跨仓需求分派到成员仓
- **具体行为**：旧 `task create` 直写无 `requirement_root` 的成员卡；成员卡 `acs` 取父 `AC-SOLUTION-*`；成员需求正文只有父清单 `scope` 单行，成员仓无自己的需求落点；在只保留 requirement 模式后会被活跃无根卡门拒绝；`scope` 与成员落点正文并存会成为第二真相源。

### 1.2 客观证据（本仓 HEAD 实测）

```text
_support/solution_task.py:335-421 create_tasks：_write_task_card 直写 task.json 无 requirement_root；:402-415 设 meta/assignee
_support/solution_task.py:262-285 _pointer 写 acs/scope（:279 scope）
_support/solution_task.py:365     --resume 判据 = 指针含 req["scope"]
_support/solution_task.py:46-60   _write_task_card 按文件路径加载 workflow_plan.write_task_card（第二调用点）
_support/solution.py:240-245      _valid_task_slug（只拒 / \ .. 与 MM-DD- 前缀）
_support/solution.py:417          requirements 已知键含 scope，无 requirement_root
_support/solution.py:660-662      validate_manifest 强制 scope 非空
_support/solution.py:698/:2064    dict 构造 / _manifest_text 写 scope
_support/solution.py:837-854      _member_assets_root（宽松读 config，非成员侧判据单源）
_support/layout.py:509-531        load_layout（成员侧严格 layout 单源；缺 config 返回默认 product，坏 config/逃逸/非目录抛 LayoutError）
_support/solution.py:1395-1413    requirements_digest 只投影五键（id/member/acs/case_ids/cross_repo_e2e）
_support/solution.py:3599         check_solution load_manifest 首行（新语义移出 parse，留结构错捕获）
scripts/atlas_solution.py:459     check exit1 on FAIL（fix-acs 复检 :491）
_support/solution.py:3974-4053    fix_acs 按 id 唯一块定位（不能照抄给多成员 id）
_support/workflow_plan.py:1648-1747 write_task_card 白名单重建 meta（丢未知键）
shared/solution.md:3,47-54,95,130(§5),173,176  父级只读整合 + 窄写成员任务卡；solution 根不创建 .atlas/tasks
shared/layout.md:127              目录注释同口径
shared/gates.md:63,64,73,78,79    11 键措辞 / 直填 / 窄写 / 卡与指针 git 跟踪
docs/guide/solution.md:15,28,123-160 角色与 requirements[] 示例（scope 在 :131/:138）
templates/atlas.solution.yaml:32,38,45 requirements[] 模板含 scope
scripts/atlas_solution.py:284-304 task 子命令；:297-304 + :104-152 acceptance backfill 读父 AC
bin/atlas.js:37,72-80             solution 命令帮助与示例（非 :64）
tests/test_solution_task.py, tests/test_atlas_solution.py, tests/test_solution_*.py 大量 requirements scope 夹具
```

---

## 2. 决策与权衡

### 2.1 三层模型与数据契约

```text
父仓（solution 根）
├── <solution assets>/requirements/<REQ-id>/       # 父完整需求：标准落点（初始需求，候选态）
│   ├── requirement.md（完整需求正文 + 状态，人工确认）
│   └── items.md（四列表）
├── atlas.solution.yaml requirements[]              # 每成员一行
│     id / member / task_slug / acs(父 AC-SOLUTION-*) / case_ids / cross_repo_e2e / assignee
│     requirement_root: <成员项目根相对路径，如 product/requirements/<task_slug>>
└── <solution assets>/facts/solution-facts.md       # 跨仓 AC 定义（AC-SOLUTION-*）

成员仓 web
└── <member assets>/requirements/<task_slug>/       # 成员那份需求唯一正文源
    ├── requirement.md：**类型**：跨仓子需求 / **状态**：候选… / **跨仓来源**：<solution>#<REQ-id>
    └── items.md：成员条目表（四列 ID|页码|章节|原文）
```

- **父完整需求落点与生命周期（r2 M1）**：
  - 路径 `<solution assets>/requirements/<REQ-id>/`，`REQ-id` = `requirements[].id`，须满足需求 slug 语法 `[A-Za-z0-9][A-Za-z0-9._-]{0,63}`；类型 `初始需求`、四态状态机、`items.md` 四列表；
  - **solution 根不创建 `.atlas/tasks`**（保留 `shared/solution.md:173`）：`atlas workflow plan`/`run` 在检测到 solution 根（存在 `atlas.solution.yaml`）时显式拒绝（exit 2，指引 `atlas solution task create --requirement <REQ> --apply`）；父落点不参与执行层拆卡、不跑 `verify`/`finish`/`requirement_closeout`/B2 变更包 WARN/假收口 WARN；
  - **父落点状态/对账（r3 R17）**：父落点状态由父仓人工维护：`solution requirement create` 置 `候选`；人确认后置 `已确认`；`solution task create` 要求父落点状态 ∈ {已确认, 已拆}（同门 A），候选/缺状态/非法/已收口 exit 2；`solution check` 对父落点缺失/非法 FAIL，候选给 `awaiting_confirmation` WARN（不阻断建其他内容）；「关联成员卡全部归档且 completed」判据走成员侧单源 `is_archived_task_dir`（`workflow_plan.py:1750-1757`，归档形态 `archive/<合法 YYYY-MM>/<ID>`，不用父仓 `find_task` 的 `rglob` 猜）；满足时 `solution check` 仅提示可人工置父落点 `已收口`（不自动写）；`已收口` 不得再建新卡；父落点 `_index.md` 尽力刷新（非真相源，失败 WARN）；父落点不复制 `AC-SOLUTION-*` 定义（在 solution-facts）；
  - **父落点解析路径单源（r3 R3）**：父落点/索引路径一律用 `load_layout(root).assets_root`（不用宽松 `_assets_root`）；`solution check` 与 `solution requirement create` 的父落点定位/写入走同一严格 layout；`_assets_root` 存量调用点收敛列出（§3）；
  - **父/成员条目不互对账（r3 R14/m11）**：父 `items.md` 与成员 `items.md` 不作集合覆盖对账（机器只经 crosswalk 映射 AC）；`solution check` 不比较两者条目集合；
- **成员 `跨仓子需求` 落点**：
  - 路径 `<member assets>/requirements/<task_slug>/`；成员资产根单源 = **`_support.layout.load_layout(member)`**（与成员侧执行层 `_requirements_base` 同源；`_member_assets_root` 仅作 config 缺失兜底且与 `load_layout` 不一致即 exit 2；`member_onboarding`/`_has_atlas_assets` 一并改用 `load_layout`；**不得写死 `product/`**）；`load_layout` 缺失 `atlas.config.yaml` 返回默认 `product`（不抛），但 `solution requirement create` 要求成员 `atlas.config.yaml` **存在**且 `load_layout` 成功；坏 config/逃逸/非目录 ⇒ LayoutError ⇒ exit 2 指引 `atlas init`；
  - `**类型**：跨仓子需求`（进 `REQUIREMENT_TYPES`）；`**跨仓来源**：<solution>#<REQ-id>`（进 `REQUIREMENT_FIELD_KEYS`，11→12）；**字段顺序钉死**：创建器将 `**跨仓来源**` 放在整个 `fact_snapshot` 段之后（无 `fact_snapshot` 则在状态后），避免终止键截断 `fact_snapshot` 映射段（`workflow_plan.py:664-690`）；`**状态**` 四态；`items.md` 四列表（`R-\d{2,3}` + `条目总数：N` 同行数）；成员正文只在此处，父仓不复制；
  - 成员卡 `acs` = 成员需求内容（`requirement.md` 正文 + `items.md` 原文列，剥离围栏）中命中成员仓 `scan_known_acs(member)` 且过 `AC_DOMAIN_CARD_RE` 的域级 AC（如 `AC-WEB-001`）；至少 1 个合法成员 AC，否则 `solution task create` exit 2 指引在成员需求正文/条目点名成员 AC（不得空 acs 卡；父 `AC-SOLUTION-*` 不参与、方案层/非法词形过滤掉）；**同源（r3 R9）**：`validators/validate_task_card.py::_prd_ac_tokens` 改走 `load_layout(root).facts_dir` rglob（与 `scan_known_acs` 同源；词形 `AC_DOMAIN_CARD_RE` 已有）并补 `tests/test_task_card.py`，避免自定义 assets_root 成员 `atlas check` 误报 `card_acceptance_absent`；`task create` 要求成员 `member_onboarding == done`（资产/事实可读）否则 exit2 指引 adopt；
  - **收口语义**：`requirement_closeout` 对 `跨仓子需求` 返回 `product_fact_writeback="conditional"`（成员产品事实如有变化按需回写；父仓 solution-facts 由父仓完整需求责任面维护）；`requirement_root_findings` all_done 文案同口径（提示推进已收口 + 成员产品事实按需经 finish conditional 处理，不催父仓 facts）；`requirement_change_package_findings` 对 `跨仓子需求` **整项豁免**（不进 B2 字段/值面 WARN，元数据来源=父清单/crosswalk，写入早退分支）；`workflow_verify.py:365-389` 假收口 WARN 同豁免（`kind != "缺陷"` 分支需排除 `跨仓子需求`）；`requirement_relation_findings` 不要求关联需求/报告、校验 `跨仓来源` 格式（`<solution>#<REQ-id>` 非空）；`validate_increment_lineage` 已接受任意 base 类型（无需代码，补测试钉）；允许其像普通 base 挂 `changes/`、`bugs/` 增量节点；
  - 连带：`REQUIREMENT_TYPES` 四消费点（`workflow_verify.py:353`、`workflow_finish.py:903`、`bug_backflow.py:917`、`workflow_plan.py:1363`）；`REQUIREMENT_FIELD_KEYS` 11→12 全部连带：`tests/test_atlas_workflow.py:3869-3870` 改 12、`workflow_plan.py:623/666` 两注、`fact_writeback.py:4` 注、`validators/validate_increment_lineage.py:228` 注、`shared/gates.md:63`「11 键」措辞；
  - **报告/record 陷阱**：新建成员落点不写 `record.json`/`缺陷报告.md`/`变更请求.md`；成员落点出现 `record.json` 仍按 `validate_bug_ledger:249-250` FAIL；出现报告文件名且无 record 时按 RFC-01 的 `defect_intent` 豁免走非阻断 WARN（`validate_backflow.warnings`，不 charged）；`validate_bug_ledger:264-269` 无 record 非变更类型 continue 保持；测试补两态；
- **成员 AC 行为变化（已声明）**：旧卡 acs 为父 AC ⇒ 成员 `check_e2e_precondition` 恒未命中 SKIP；改成员 AC 后会命成员 e2e 索引（`red` FAIL / `skipped` SKIP）；升级须知要求先核对 e2e-index `关联AC`/状态；父跨仓 E2E 仍按父 `requirements[].acs`/`case_ids`/`cross_repo_e2e`，两套 AC 口径与 crosswalk 写入 `shared/solution.md`。

### 2.2 `atlas.solution.yaml` schema、解析与迁移状态机（r2 C1' 修订）

- **parse 层只识别、不判新语义（解除自举死锁与迁移指引不可达）**：
  - `parse_manifest_text` 已知键加入 `requirement_root`；`scope` 保留识别为 legacy 标记（不再要求非空，不抛 parse 错）；`requirements[]` 行允许缺 `requirement_root`；`validate_manifest` 不再对 `id` slug、`task_slug` 语法/长度/前缀、`(member,task_slug)` 唯一、`requirement_root` 形态/末段抛 `SolutionError`——这些全部移至 `check_solution` 的 FAIL 行 + 迁移指引（同缺 root/残留 scope 同档），parse 只保留真正的结构错误（坏 YAML/缺必要块/重复 `(id,member)` 等）；**既有 parse 硬校验（`acs` 空/`_AC_TOKEN_RE`、member 不在 members、`case_ids` 文法/重复、`cross_repo_e2e`、同 id 选择器互斥、`_validate_name`）不再阻塞迁移**：`solution requirement create` 入口用**宽松读**（`parse_manifest_text` 直读、跳过 `validate_manifest`；只要求 `solution`/`members`/`requirements` 存在且目标 `(id,member)` 行可定位；`acs`/`case_ids` 等非法留给后续 `solution check` FAIL）；`validate_manifest` 输出 dict 新增 `requirement_root`、`requirement_root_present`、`scope_present`（与 `case_ids_present` 同构，presence 判定空 `scope:` 行也命中）；
  - `scripts/atlas_solution.py` 的 `check` / `task status` / `requirement create` 入口对剩余 `SolutionError` 捕获并渲染固定迁移指引块（违规行号 + `atlas solution requirement create` 命令），仍 exit 2，不得只抛裸栈；
  - `scripts/atlas_workflow.py` 的 `plan`/`run` 在 solution 根拒绝（见 §2.1；代码列入 §3 本 RFC 面）；
- **字段与判据（`solution check`，默认 FAIL 行；`--strict` 同；缺席成员沿用 `member_workspace_absent` 口径不误判落点缺失）**：
  - `requirements[].id` 须 slug；`task_slug` 须 `[A-Za-z0-9][A-Za-z0-9._-]{0,57}`（**最长 58**；`MM-DD-` 6 + 58 = 64 ≤ `UNIT_RE` 最大 64）且不得 `^\d{2}-\d{2}-`；`(member, task_slug)` 全局唯一；违反 ⇒ FAIL + 迁移指引（改 id/task_slug 连带清单、父落点目录名、`meta.requirement`、E2E 索引 `需求` 列、`ac-crosswalk.md` `需求` 列；改 id 后 `lock --update` 因 digest 变化）；
  - `requirement_root` 必填（`check` 层；新写 `scope` 残留含 `scope:` 空值行 ⇒ FAIL 指引）：成员项目根相对路径，`load_layout(member)` 可解析，须在 `<member assets_root>/requirements/` 下且末段 == `task_slug`，指向合法 `跨仓子需求`（可唯一归档回落，`resolve_requirement_root(member,...)` 接受唯一归档实体，多命中/坏归档 FAIL）；`scope` 存在（presence）⇒ FAIL 指引 `solution requirement create` 迁移；父完整需求落点缺失/非法/类型非初始需求 ⇒ FAIL；父状态候选 WARN `awaiting_confirmation`；`solution check` 默认 FAIL 行时 exit1（`atlas_solution.py:459` 现状，`--strict` 语义不变）；新判据 code 命名固定：`requirement_root_missing`、`requirement_root_invalid`、`scope_deprecated`、`requirement_id_invalid`、`task_slug_invalid`、`task_slug_duplicate`、`requirement_type_invalid`、`requirement_source_mismatch`、`parent_requirement_missing`、`parent_requirement_invalid`（FAIL 入报告 `errors[]`）；`awaiting_confirmation`（WARN 入 `warnings[]`）；遵守 `_sort_report_arrays` `(code,path)` 排序；
  - `requirements_digest` 保持五键（`id/member/acs/case_ids/cross_repo_e2e`）不变，**禁止**把 `requirement_root`/`scope` 计入摘要；`id` 改名会改摘要，走 `lock --update` 覆盖；`waiver_baseline_digest` 重算口径同现状；
  - `_manifest_text` 去 `scope` 输出（新清单仅写 `requirement_root` 如存在，否则不写；`init`/`migrate` 不改旧 mode）；`templates/atlas.solution.yaml` 删 scope 样板补 requirement_root 说明；`docs/guide/solution.md` 五/六节新流程。
- **`atlas solution requirement create`（父需求创建 + 分工写成员落点 + 清单回填）**：
  - 用法：`atlas solution requirement create --id <REQ-id> (--text <完整需求> | --from-file <文件>) --member <name>=@<文件> | --member <name>=<文本> [--member ...] [--title <标题>] [--dry-run | --apply] [--json]`；默认 dry-run；`--member` 独立解析（只按第一个 `=` 切 `name`/值，**不复用** `_parse_member` 的 `name=path:kind` 语法；值以 `@` 开头读文件、否则按文本）；默认 dry-run、`--apply` 才写；`--apply` 与 `--dry-run` 同传 exit2；
  - 前置：`atlas.solution.yaml` **宽松读**（`parse_manifest_text`，跳过 `validate_manifest`；只需能定位该 `id` 的成员行；缺失/坏结构给指引）已声明该 `id` 的成员行（`member`/`task_slug`/`acs`/`case_ids`；允许缺 `requirement_root`/带 legacy `scope`/acs 非法由 check 另行报）；`--member` 集合恰好覆盖该 `id` 全部成员；`task_slug` 须已满足新语法（≤58）且 `(member,task_slug)` 不冲突；各成员路径存在、`atlas.config.yaml` 存在且 `load_layout(member)` 成功（未装线束/坏 layout ⇒ exit2 指引 `atlas init`）；父 `atlas.config.yaml`/`load_layout(root)` 解析父资产根（不用宽松 `_assets_root`）；父/成员落点尚未合法存在（或幂等 `backfill` 情形见下）；校验所有源文本提取 1..999 条、条目原文不含未转义 `|`、无重复/保留 slug、无碰撞；
  - 写入：先全内存预检（含清单行级新文本生成与逐字节对比校验 + `parse_manifest_text` 复解析逐键比对）通过后才写：
    1. 父完整需求落点 `<solution assets>/requirements/<id>/`：`requirement.md`（`**类型**：初始需求`、`**状态**：候选`）+ `items.md` 四列表（四列表提取同 RFC-01 规则）；
    2. 各成员落点 `<member assets>/requirements/<task_slug>/`：`requirement.md`（`**类型**：跨仓子需求`、`**状态**：候选`、`**跨仓来源**：<solution>#<id>`；`**跨仓来源**` 放 `fact_snapshot` 之后/末尾字段，无 fact_snapshot 则状态后）+ `items.md`（成员切片文本四列表）；
    3. `atlas.solution.yaml` **行级保字节**回填：按 `(id, member)` 二元组定位唯一 requirement 块（支持同 id 多成员、member 非首键、行内注释；块定位不唯一/0 或多 ⇒ 拒写零变化）；**块内已有 `requirement_root` 行 ⇒ 拒写并给手工指引（不得写重复键）**；块内 `scope:` 行恰 1 条 ⇒ 原位改为 `requirement_root: <成员项目根相对路径>`（同缩进；若 `scope:` 行带行内注释/引号 ⇒ 拒写并手工指引，不丢注释）；无 `scope:` ⇒ 必须在唯一 `task_slug:` 行后插入同缩进 `requirement_root:`（`task_slug:` 0 行或 ≥2 行 ⇒ 拒写）；`scope:` ≥2 条 ⇒ 拒写；回填值使用 `_yaml_value` 等安全序列化（不能含 `#`/引号漂移）；写后 `parse_manifest_text` 复解析逐键比对内存预期（且非目标行逐字节一致），失败回滚清单；
    - 目录用 `<assets>/requirements/.tmp/<slug>.<rand>/` 同卷容器 + `os.rename`（rename 前复检目标不存在）；失败清理临时目录与空 `.tmp/`；
    - **半完成重入（r2 M5 / r3 R6）**：落点已存在且**合法**（`requirement.md` 类型/`跨仓来源` 匹配、`items.md` 合法）且 `(id,member)` 一致但清单缺 `requirement_root` ⇒ `action=backfill`：不覆写落点，只回填清单（若落点内容与本次源文本不同给 WARN 并不改落点）；落点与本次计算逐字节一致（全字节 `requirement.md`+`items.md`）也走 `backfill`；落点非法/冲突/已合法完成 ⇒ 报错不写并给出具体手工指引；根落点/成员落点部分存在同理逐项判定；
    - `--dry-run` 执行全部校验与内存预检，只打印将写路径/条目数/清单行级 diff，不写盘；`--json` 输出 `{status, id, parent_root, members:[{member,task_slug,requirement_root,items,action}], manifest_changed, written}`；
    - 索引：成功后尽力 `write_requirements_index`（父/成员，失败 WARN 不阻断；索引非真相源）。
  - 输出提交指引（父工具不自动 commit）：各成员 `git add <requirement_root>/requirement.md <requirement_root>/items.md && git commit …`；父仓 `git add <parent_root>/ atlas.solution.yaml && git commit …`；随后先 `atlas solution check`（非 strict，确认新判据通过）→ `atlas solution lock --update` 并提交锁 → `atlas solution check --strict`；`lock --update` 先做只读新语义校验，遇 FAIL（缺 root/残留 scope/非法 id/task_slug/父落点问题）拒写锁并给指引；跨仓提交顺序与中间态（成员未提交/父清单已改 strict 红）写入 `shared/solution.md` 升级须知，不声称中间态通过；
  - 父仓窄写边界改判：`shared/solution.md` 头 `:3`、§3 `:95`、§5 `:130`、§6 `:176`、§6.1 `:173`、`shared/layout.md:127`、`shared/gates.md:73`、`docs/guide/solution.md:15/:28` 统一改为「父级只读整合 + 窄写成员 `.atlas/tasks` 与成员 `requirements/<task_slug>/`；不写成员产品事实/代码」；`gates.md:78/:79` 卡/指针 git 跟踪与 backfill 口径同步；`shared/solution.md:130` 属 §5（`## 5.` :121 / `### 5.1` :141）；
  - 父落点不参与执行层 plan（见 §2.1）。
- **旧跨仓卡与旧清单迁移**：
  - 旧清单跑 `solution requirement create --apply`（提供 `--member name=@file|text`，不再运行时读 `scope`）；成功后成员落点为 `候选`，需确认置 `已确认`；
  - 旧活跃成员卡（`meta.solution`，无 `requirement_root`）由 **`atlas solution task create --requirement <REQ> --apply`** 原地迁移（action=`migrate`；见 §2.3/§2.4；没有单独 `solution requirement migrate` 命令）；
  - 旧归档卡只作历史，不判据。

### 2.3 `solution task create` / `status` / `check` / backfill（r2 M4–M8 修订）

- **`solution task create --requirement <REQ> [--apply]`**：
  - 解析清单该 `id` 全部成员行；每行 `requirement_root` 必须存在且合法（缺/残留 scope ⇒ exit2 指 `solution requirement create` 迁移）；父落点存在且合法、状态 ∈ {已确认, 已拆}（门 A；候选/缺/非法/已收口 exit2 指引确认）；成员落点用 `load_layout(member)` 解析，类型 `跨仓子需求`、`跨仓来源 == <solution>#<id>`、状态 ∈ {已确认, 已拆}（门 A），支持唯一归档回落；`member_onboarding == done`（且用 `load_layout` 判，否则 exit2 指引 adopt）；
  - **父 AC 预检保留（r3 R12）**：`create_tasks` 仍校验父 `req["acs"]` 全部在父定义源（`ac_source_status`/`ac_missing` 既有 FAIL 保持），父 AC 用于父跨仓 E2E/crosswalk；不写成成员卡 `acs`；
  - 成员 AC 从成员需求内容推导（§2.1）；≥1 否则 exit2 指引补成员 AC；父 `AC-SOLUTION-*` 不写成卡 acs；
  - 新卡：走 requirement 模式 `write_task_card`（root 参数 + `extra_meta={"solution":...,"requirement":...,"member":...}` + `assignee` 原子写、卡 id `MM-DD-<task_slug>` 过 `UNIT_RE`（task_slug ≤58 保证）、`prd.md` 指针化、`requirement-items.md` 领取骨架、`coverage-matrix.md` 骨架；不写 `scope`；不再写后回读 `task.json` 二次 JSON 写）；`solution.md` 指针写 `requirement_root`、`requirement: <REQ>`、`acs: <成员 AC>`、父 manifest/prd 指针；`_pointer` 去 scope；
  - **旧活跃卡迁移（`--apply`）**：`find_task` 找到旧卡无 `requirement_root` 且清单/成员落点已就绪 ⇒ 原地迁移：
    - `task.json` 用 merge 写：只增 `requirement_root`，把 `acs` 更新为成员 AC、`affected_domains` 由成员 AC 反推，保留 `status/created_at/paths/verify_attempts_tier/meta/assignee` 等全部键；
    - `prd.md` **只替换 §1 正文为 `requirement_pointer_text`**，其余章节逐字节保留（`<ATLAS:START/END>` 机器区内 `atlas-acceptance:` 行定向更新为成员 AC；Confirmed 表内 `验收基准 AC-SOLUTION-*` 行定向同步为成员 AC 或标注；不得整文件重写）；`requirement-items.md` 不存在时写领取骨架；`solution.md` 指针改写新格式；
    - **封条判据在父仓（r3 R5）**：封条路径单源 = 父仓 `<assets_root>/reviews/apply/<member>/<task-id>.seal.json`（`_support/solution_seal.py:9/43 SEAL_RE`、`has_apply_seal` `solution.py:4102-4111` 扫描；不在成员卡目录）；命中 ⇒ 拒迁，指引完整命令 `atlas solution seal reanchor --review REVIEW-YYYYMMDD-NN --from-a <SHA>`（`scripts/atlas_solution.py:272-278` 必填参数）并说明前置；测试用真实封条夹具；
    - 迁移输出成员仓 `git add -f .atlas/tasks/<card-id>/`（复用 `card_tracking_commands` 口径）；迁移后落点/卡状态保留；不删卡；报告 `action=migrate`；若成员落点未置确认 ⇒ 报错指引确认，不迁移；
  - `--resume`：修复缺失 context/指针/领取骨架（判据 = `solution.md` 指针含匹配 `requirement_root` 行且一致）；`--update`：只重写 `solution.md` 指针与 `_ensure_context`，**不改** `task.json`/`prd.md`/需求落点正文；
  - `TaskError`/`PlanError` 映射：`create_tasks` 调用需求共用解析的 `PlanError` 转 `TaskError`（exit2），不裸抛；`UNIT_RE` 卡 id 校验在写前 fail-closed；
  - `solution.md` 指针不写 `scope`；`acceptance --backfill` 改读成员需求/卡成员 AC，不从父 `req["acs"]` 回落；旧指针无 `requirement_root` ⇒ 报错指向任务迁移。
- **`solution task status` / `solution check`**：
  - `check` 判据：父落点缺失/非法/类型错 FAIL；成员行缺 root/残留 scope/类型/来源/末段/路径/`(member,task_slug)` 唯一/`id`/`task_slug` 语法 FAIL + 迁移指引（code 名见 §2.2，FAIL 入 `errors[]`/WARN `awaiting_confirmation` 入 `warnings[]`）；成员路径缺席沿 `member_workspace_absent`（`--lenient` SKIP）不误报落点缺失；父落点候选给 `awaiting_confirmation` WARN；所有 FAIL 行默认输出（`check` exit1 当 overall FAIL，`atlas_solution.py:459` 现状），`--strict` 语义保持；
  - `task status` JSON 既有键保留（`acs` 仍为父 AC、`ac_missing` 语义不变）；新增 additive 键：`member_acs`、`requirement_root`、`legacy_missing_root`（bool）、`member_onboarding`；旧消费方兼容；
  - CLI 捕获 `SolutionError` 渲染固定迁移指引块（r2 C1'/C2'）；`lock --update` 先只读新语义校验，FAIL 拒写锁并给指引；
  - `parse_manifest_text` / `validate_manifest` 只结构识别，新语义判据全部在 `check`/create/task create 层（r2 C1'）。

### 2.4 与 RFC-20261222-01 的落刀顺序（编号按实际；r3 R8 三段）

两份 RFC 同批发布 0.7.0；**实现顺序**：
1. **原语批**：RFC-01 非门原语（`create_requirement_root` 支持 kind/extra_fields/status、`write_task_card` root/merge/`extra_meta`/已有卡 `prd.md` 局部更新、`atlas workflow requirement`）+ RFC-02 `solution_task.py` 第二调用点适配（同批）；
2. **B 批**：RFC-02 父/成员落点生成、清单迁移与行级回填、`solution task create` 输出 `requirement_root`、旧跨仓卡 `action=migrate`、`solution check` 判据、solution 根 `plan`/`run` 拒绝；
3. **A 门批**：RFC-01 的活跃无根门（`requirement_mode_required`/`requirement_unconfirmed`/`requirement_root_unresolvable`）与 `plan` 状态门 A 启用；
若分提交：在 A 门批启用前，不得让现有成员卡被硬拒；`migrate-legacy` 对 `meta.solution` 卡报错固定指向 `atlas solution task create --requirement <REQ> --apply`；DESIGN 决定号按实际落刀顺序取号（不预设倒挂）。

### 2.5 最强反方与证伪条件

- **最强反方**：父仓跨仓写成员 `requirements/` 突破「父级只读 + 窄写任务卡」，成员仓被写脏、提交责任跨仓；`scope` 删除与 `id`/`task_slug` 收紧破坏存量清单；成员 AC 进卡改变 E2E 前置。若成员仓不可写/无 git/需父仓完全只读，则本方案不成立。
- **证伪条件（落刀轮实跑命令序列 + 原始输出）**：
  1. 新仓：先手写 `atlas.solution.yaml` 成员行（含 acs/case_ids）→ `solution requirement create --id REQ --text ... --member web=@slice.md --apply` → 成员提交 → 父提交/锁 → `solution check --strict` 全链可执行；任一环节非预期失败 ⇒ 方案错；
  2. `solution task create --requirement REQ --apply` 生成 requirement 模式卡（`requirement_root`、成员 AC、指针/领取骨架）；成员 `verify`/`finish` 走通（含旧卡 migrate action）；失败即证伪；
  3. 缺失成员 AC/方案层 AC/旧 scope/缺 root/非法 id/task_slug/重复 `(member,task_slug)` 均被 `check`/`task create` 明确拦截并给迁移指引；不能拦截即证伪；
  4. 父仓执行 `atlas workflow plan` 被显式拒绝，不在 solution 根创建 `.atlas/tasks`；父落点候选/关闭/已收口状态门正确。
- **被否方案**：成员卡 `meta.solution` 豁免（无落点、唯一模式破）；本地落点作父 AC 投影（第二正文）；`scope` 保留标签（双正文）；父仓只引用不跨仓写（维护者已拍板可写）；`requirement_root` parse 层必填（自举死锁）；`fix_acs` 式按 id 回填（多成员拒写）；整文件重写 `prd.md`（丢证据/封条）。

### 2.6 刺痛代价与兼容性影响

- **破坏性变更（0.7.0）**：`requirements[].scope` 退役；`requirement_root` 运行期必填；`id`/`task_slug` 收紧、`(member,task_slug)` 唯一；旧 `solution task create` 卡须迁移；成员 AC 进成员卡使成员 E2E 前置从 SKIP 变实判；父仓窄写面扩至成员 `requirements/<task_slug>/`；`requirements_digest` 五键不变（root/scope 不计）。
- **升级须知**：① `atlas.solution.yaml` 成员行修 `id`/`task_slug` 合法化（`task_slug` ≤58）并保留 acs/case_ids，移除 scope 前先准备成员切片；② `solution requirement create --apply` 写父/成员落点并回填清单；③ 成员提交落点；④ 父提交完整需求/清单；⑤ 先 `atlas solution check`（非 strict，新判据通过）→ `atlas solution lock --update` 并提交锁 → `atlas solution check --strict`（`lock --update` 遇新判据 FAIL 拒写锁）；⑥ 父/成员落点置 `已确认`；⑦ `solution task create --requirement <REQ> --apply` 建卡/迁移旧卡（封条存在先按父仓封条路径执行 `atlas solution seal reanchor --review REVIEW-YYYYMMDD-NN --from-a <SHA>`）；⑧ 成员 E2E 索引核对成员 AC。
- **长期维护成本**：增父/成员两层落点与跨仓窄写；消除 `scope` 复制字段与成员卡无需求源；不扩 Phase 2/3。
- **新增必填前置兼容（T3）**：`requirement_root` 新必填，旧清单由 create 行级回填；无运行时双轨。

---

## 3. 改动面清单（落刀轮按此实现）

- [ ] **契约 / 文档**
  - `shared/solution.md`：头 `:3`、§2 `:47-54`（删 scope/增 requirement_root、id/task_slug 语法与唯一、58 上限）、§3 `:95`（requirement create/task create/status/acceptance/迁移）、§5 `:130`、§6 `:176`、§6.1 `:173`（solution 根不建 `.atlas/tasks` + 父落点职责）、`:176`（窄写边界扩至成员 requirements）、提交顺序/中间态/升级须知；`shared/single-source.md`：`跨仓子需求` 类型、`跨仓来源`、父引用不复制、scope 退役、窄写例外、状态门 A 口径；
  - `shared/layout.md:38/:73/:127`（requirements 登记 `跨仓子需求`/父仓完整需求）；`shared/gates.md:63`（11 键措辞、B2 豁免、假收口豁免）、`:64`、`:67`、`:73`（窄写改判 + check 级别/退出码）、`:78/:79`（卡/指针跟踪与 backfill）；
  - `rings/facts/reference.md` §12.1/§12.2/§12.3/§12.6/§12.10（跨仓子需求、跨仓来源、收口 conditional、父/成员单源、状态门 A 分层）；
  - `templates/atlas.solution.yaml`（删 scope，补 requirement_root 说明）；`shared/solution.md`/`docs/guide/solution.md` §二/§五/§六（scope 示例 `:131/:138` 改 requirement_root、七步流程、升级须知）；
  - `skills/atlas-change`、`atlas-onegate`、`atlas-facts`（跨仓/需求落点口径）；`bin/atlas.js:37/:72-80` help；`docs/map/{cli,index,gates,atlas-map.html}`（命令族、行数锚/符号锚、用例数、变异编号上限）；`DESIGN.md` D 号按落刀顺序取；`CHANGELOG.md` `[Unreleased]`。
- [ ] **代码**
  - `scripts/atlas_workflow.py`（r3 R2）：`cmd_plan`/`cmd_run` 顶部探测 solution 根（存在 `atlas.solution.yaml`）⇒ exit 2 指引 `atlas solution task create --requirement <REQ> --apply`（`--dry-run` 同判不短路）；测试补一条；
  - `_support/solution.py`：`parse_manifest_text`/`validate_manifest` 只结构识别（known 加 `requirement_root`、保留 `scope` legacy 标记；输出 dict 增 `requirement_root`/`requirement_root_present`/`scope_present`；新语义检查移出 parse）；`_manifest_text` 去 scope、写 requirement_root；`_valid_task_slug` 新语法/≤58/保留 `MM-DD-` 前缀守卫；`load_layout(member)` 单源并点名 `member_onboarding`/`_has_atlas_assets` 改用之，`_member_assets_root` 仅缺失兜底；父落点路径用 `load_layout(root)`；`check_solution` 新 FAIL/WARN 行与 code 名（§2.2/§2.3：入 `errors[]`/`warnings[]` 按 `_sort_report_arrays`）；`init_solution`/`migrate` 清单字段兼容；行级保字节回填 helper（按 `(id,member)` 块定位、多成员/非首键/注释支持、scope 0/1/≥2/带注释拒、已有 root 拒、task_slug 0/≥2 拒、写后 `parse_manifest_text` 复解析逐键比对失败回滚）；`lock --update` 前置只读新语义校验 FAIL 拒写；`card_tracking_commands` 复用；
  - `_support/solution_task.py`：`_write_task_card` 第二调用点适配 `write_task_card` root/merge/`extra_meta`/`assignee` 原子写（不再写后回读 JSON）；`create_tasks` 读 `requirement_root`、父/成员状态门 A、父 AC 预检保留（`ac_source_status`/`ac_missing`）、成员 `load_layout`/onboarding/AC 推导/≥1/fail-closed、建 requirement 模式卡（含 `solution.md` 指针新格式）、旧卡 `action=migrate`（task.json merge、prd §1 局部替换+ATLAS 区 `atlas-acceptance` 定向同步、封条按父仓 `<assets>/reviews/apply/<member>/<task-id>.seal.json` `SEAL_RE` 判据拒迁+完整 reanchor 指引、git add -f 指引、Confirmed 表 AC 行定向同步）、`--resume` 新锚、`--update` 只刷指针/context、`TaskError`/`PlanError` 映射；`task_status` 新键（`acs` 保留父 AC；新增 `member_acs`/`requirement_root`/`legacy_missing_root`/`member_onboarding`）；`_pointer` 去 scope；
  - `scripts/atlas_solution.py`：新增 `requirement create`（参数/默认 dry-run/`--apply`/`@file` 语法/独立 `--member` 解析/成员切片/内存预检/回填/输出指引/JSON）；`check`/`task status`/`requirement create` 捕获 `SolutionError` 渲染迁移指引块（exit2）；`check` exit1 on FAIL `:459`；`task acceptance --backfill` 改成员 AC/卡；help；
  - `_support/workflow_plan.py`：`REQUIREMENT_TYPES` 加 `跨仓子需求`、`REQUIREMENT_FIELD_KEYS` 加 `跨仓来源`；`requirement_relation_findings`（跨仓来源格式/不要求关联/报告）；`requirement_change_package_findings` 豁免直退；`create_requirement_root` 复用 RFC-01 原语并支持 kind/extra_fields/status（字段顺序 §2.1）；`write_task_card` merge/extra_meta/局部 prd 与 RFC-01 同批；
  - `_support/workflow_verify.py:353,365-389`（类型门 + 假收口豁免）、`_support/workflow_finish.py:903,893-1010,966-969`（类型门 + `requirement_closeout` 跨仓子需求 conditional/文案）、`_support/bug_backflow.py:917/920-926`（类型/缺陷意图 warnings 联动）、`_support/fact_writeback.py`（仅 docstring 11→12；B3 由 conditional 不触发不改逻辑）、`validators/validate_increment_lineage.py`（注 12 键/前缀）、`validators/validate_task_card.py`（`_prd_ac_tokens` 改 `load_layout(root).facts_dir` rglob 与 `scan_known_acs` 同源）、`validators/validate_bug_ledger.py`（测试钉住 record/report 行为，非代码改）；
  - `shared/solution.md`/`docs/guide` API 文案同步。
- [ ] **测试防线**
  - 新 `tests/test_solution_requirement_create.py`：父/成员落点生成、四列表/条目总数、类型/跨仓来源、成员自定义 assets_root、`@file`/文本、`--member` 独立解析（含 `:` 后缀不被吞）、失败集合（缺/多/少 member、非法 id/task_slug>58/59 拒/重复 (member,task_slug)、保留名、symlink、落点已存在/冲突）、dry-run 零写、宽松读旧清单成功、行级保字节回填（多成员同 id、id 非首键/注释/scope 0/1/≥2/带注释、已有 root 拒、task_slug 0/≥2 拒、写后复解析）、逐字节回滚、半完成 `backfill`（合法但内容不同 / 逐字节一致两态）、提交指引输出、lock 前置校验；
  - `tests/test_solution_task.py`：scope 夹具迁移到 requirement_root；task create 读成员落点、成员 AC 推导/无 AC/方案 AC fail-closed、父 AC 预检保留、状态门 A、member 未 onboarding 拒、旧卡 migrate（键保留、prd 非 §1 不变、封条父仓路径判据/完整 reanchor 指引、`git add -f`）、`--resume/--update`、acceptance backfill 成员 AC、status 新键（`acs` 父 AC + `member_acs`）；`find_task` 能回命中（extra_meta/assignee 原子写入）；
  - `tests/test_atlas_solution.py`/`tests/test_solution_*.py`：清单新字段、`check` FAIL 行与迁移指引（缺 root/scope 残留含空值/非法 id/task_slug/重复/来源/类型/末段/父落点/成员缺席口径/归档回落/使 FAIL 进 errors[]）、CLI SolutionError 指引、lock --update 拒绝；`tests/test_atlas_workflow.py`：`跨仓子需求` 类型、`跨仓来源` 12 键钉、豁免/conditional/假收口、与 RFC-01 卡原语；`tests/test_task_card.py`：自定义 assets_root / 子目录 AC 定义与 `_prd_ac_tokens` 同源；`tests/test_task_acceptance_backfill.py` 更新；`tests/test_bug_workflow_integration.py` 报告/record 两态；`tests/test_project_wiring.py` 指针钉；
  - 平台四轨 fixture 实时 collected 重写 + `tests/platform_skips.json` baselines；门册用例数、地图行数锚/符号锚、变异编号上限、installer golden 重录；首跑三测试。

---

## 4. 验证与测试结果（落刀轮填写）

- 相关单测：`tests/test_solution_requirement_create.py`（新增 10 条）、`tests/test_solution_task.py`（22 条）、`tests/test_atlas_solution.py`（137 条）、`tests/test_solution_definition_contract.py`、`tests/test_task_acceptance_backfill.py`（5 条）、`tests/test_atlas_workflow.py`（248 条）、`tests/test_project_wiring.py`、`tests/test_bug_workflow_integration.py` 等全部通过；
- 全量：`ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q` ⇒ **3529 passed, 10 skipped, 14 subtests passed in 608.61s**（2026-12-22 实测）；
- 自检：`python3 scripts/atlas_check.py --fast` ⇒ `OK`；装配：`python3 tests/test_install_selfcheck.py` ⇒ `PASS`（6 项 ok）；golden：`/opt/homebrew/bin/python3.12 proposals/RFC-20261103-04-installer-golden/harness.py --check` ⇒ `PASS`（8/8 场景一致）；
- **变异钉（已写入门册，四段协议逐字节还原复绿；原始证据 `.atlas/runs/mutation-proof/issue-114/M362.txt`～`M364.txt`）**：
  - **M362**（摘 `solution requirement create` 清单行级回填 / scope 替换 / 幂等 backfill）：注入 rc=1 · 还原 rc=0 · 字节一致=True；
  - **M363**（摘 `solution task create` 成员 AC 过滤 / 状态门 / 来源校验 / 旧卡 migrate 守卫）：注入 rc=1 · 还原 rc=0 · 字节一致=True；
  - **M364**（摘 `solution check` 父/成员落点 / scope / 类型来源 / 末段 / 唯一 / id·task_slug 语法 FAIL 判据）：注入 rc=1 · 还原 rc=0 · 字节一致=True；
- **结果填写**：见上；留出集与触发面 (b) 原始输出见 §4.5（`.atlas/runs/holdout/issue-114/`）。

### 4.5 留出验证（按 `RFC-20261026-03`）

- **触发面核对**：本 RFC 改门/校验器/契约，触发 §4.5 (b)；草案轮 `git diff --name-only` 无代码路径；落刀轮附 `git diff --name-only` + `scripts/closeout_derive.py --diff-base <ref>` 原始输出与路径族核对。
- **三态结论：未闭族**（不宣称闭族）。留出集（三个独立轴，分别给样本/判据）：
  - 轴 ① **装配态**：`.atlas/` 装配副本（非源包）运行 `solution requirement create`/`task create`（`_load_sibling`/按路径加载内核的不同路径）；
  - 轴 ② **自定义 `layout.assets_root` 成员**：成员 `atlas.config.yaml` 使用非默认资产根（如 `docs/product`），验证成员落点路径/成员 AC 推导与 `validate_task_card` 同源；
  - 轴 ③ **带注释/多成员同 `id` 的旧清单**：含 legacy `scope` + 注释 + 同 `id` 多成员行，验证行级 `(id,member)` 回填/单源检查迁移；
  - **pre-fix 红**：修复前旧 `task create` 产出无根卡、`solution check` 对 scope/缺 root 不报可执行指引、成员落点不生成、自定义资产根成员 `atlas check` 假 `card_acceptance_absent`；落刀前各轴实跑红并留原始输出（样本不与 §1 证据同源）；
  - **post-fix 绿**：同一留出集完成 create → 成员提交 → 父提交/锁 → check --strict、旧卡 migrate、成员 AC 推导；反面包：正常单成员/标准 `product/` 资产根/已确认落点不误拦；
  - **独立性三条**：① 判据输出翻转（旧流程对轴①/③ `solution check`/task create 不产出成员落点或误报，新流程转换/拦截翻转）；② 变异增量杀伤（M362/M363/M364 摘除时既有测试绿而留出集红）；③ 结构不可达（装配态/自定义资产根/带注释多成员旧清单不可由现有夹具只改日期串或通道得到）；
  - **残留风险**：跨仓写成员仓受成员 git/封条/自定义资产根影响；`solution check` 新 FAIL 行可能影响存量清单首次升级（需按指引迁移）；成员 E2E 实判可能暴露旧 red 用例。
- **耗时与评审**：r1 双评 + r2/r3 复核 + 落刀轮全量；结果记本节 + 评审报告；落刀轮在 `duty-review/QUEUE.md` 观察室追加一行（owner @sunwenzhe / 补验期限 2027-03-31 / 升室判据：留出集或跨仓迁移回归 / 出室判据：连续两批无同类病案 / 车道：慢车道）。

- **落刀轮实测记录（2026-12-22）**：
  - 触发面 (b) 原始输出同 `.atlas/runs/holdout/issue-114/trigger-b-raw.txt`（`git diff --name-only` + `git status --short` + `closeout_derive.py --diff-base HEAD`）；路径族命中 `_support/solution.py` / `_support/solution_task.py` / `scripts/atlas_solution.py` / `validators/validate_task_card.py` / `shared/solution.md` / `shared/layout.md` / `shared/gates.md` / `templates/atlas.solution.yaml` / `docs/guide/solution.md` / `tests/` 等；与本 RFC §3 面逐项对齐。
  - **三态结论：未闭族**（已按 ledger 通道在 `duty-review/QUEUE.md` 观察室登记观察行，owner=@sunwenzhe / 补验期限=2027-03-31 / 升室判据=留出集或跨仓迁移回归 / 出室判据=连续两批无同类病案 / 慢车道）。
  - **留出集三轴实跑**（原始输出 `.atlas/runs/holdout/issue-114/rfc02-axis1-assembled-copy.txt`、`axis2-custom-assets-member.txt`、`axis3-notes-multimember.txt` 与 `*-facts.txt`）：
    - 轴① **装配态 `.atlas/` 副本**：pre-fix 旧包无 `requirement create` 命令（argparse 拒绝）、`task create --apply` 产出无根卡（`old_cards_have_requirement_root=[False, False]`）；post-fix `.atlas/scripts/atlas_solution.py check` 报 `scope_deprecated`/`requirement_root_missing`/`parent_requirement_missing` 等 FAIL rc1，`requirement create --apply` 写父/成员落点并按 `(id,member)` 回填清单（`manifest_comment_preserved=True`、`web_scope_removed=True`、`api_inserted_after_task_slug=True`），确认后 `task create --apply` 建 requirement 模式卡（web `requirement_root=product/requirements/req-001-web` / `acs=['AC-WEB-001']`，api 同理）。
    - 轴② **自定义 `docs/product` 成员**：pre-fix 旧 `validate_task_card` 对自定义根成员假报 `card_acceptance_absent`（`old_absent=True`）；post-fix 新校验器 layout-aware 同源不报（`new_absent=False`）；`solution requirement create` 在 `web/docs/product/requirements/req-web` 建成员落点（`member_root_created=True`），`task create` 产出 `requirement_root=docs/product/requirements/req-web` 与 `acs=['AC-WEB-001']`。
    - 轴③ **带注释/多成员同 `id`/legacy `scope` 旧清单**：pre-fix 旧 `check` 不报 scope/缺 root 新语义、旧 `task create` 产出无根卡；post-fix 行级回填保留注释且非目标行逐字节一致（`comment_preserved=True`、`non_target_lines_identical=True`）、`web` scope 原位替换、`api` 插入、`layer_error_codes_after=[]`、两张成员卡 `requirement_root` 与 `acs` 分别正确。
  - **残留风险**：跨仓写成员仓受成员 git / 父仓封条 / 自定义资产根影响；存量旧清单首次升级需按指引 `requirement create` 回填；成员 E2E 改按成员 AC 实判可能暴露旧 red 用例。

---

## 5. 评审意见处置表（r1 双评 + r2/r3 复核）

| 条目 | r4 处置（含 r3 终审） |
|---|---|
| r3 R1 C1' 残留（parse 硬校验/scope_present） | §2.2：`requirement create` 用 `parse_manifest_text` 宽松读跳过 validate_manifest；acs/case_ids 等非法留给 check FAIL；validate dict 增 `requirement_root`/`requirement_root_present`/`scope_present`（presence） |
| r3 R2 缺 `scripts/atlas_workflow.py` | §2.1/§3 增 solution 根探测 plan/run 拒绝（exit2 指引）+ 测试；RFC-01 §3 标注交界 |
| r3 R3 资产根单源一半 | §2.1/§2.2/§3：`member_onboarding`/`_has_atlas_assets` 改用 `load_layout`；父落点路径 `load_layout(root)`；`load_layout` 缺 config 返回默认/坏 config 抛 LayoutError 行为写明 |
| r3 R4 行级回填三规则 | §2.2：已有 root 拒、task_slug 0/≥2 拒、scope 带注释拒、写后 `parse_manifest_text` 复解析逐键比对失败回滚 |
| r3 R5 封条位置/命令 | §2.3：封条父仓 `reviews/apply/<member>/<task-id>.seal.json` via SEAL_RE/has_apply_seal；完整 `seal reanchor --review ... --from-a ...`；真封条夹具 |
| r3 R6 半完成无出口 | §2.2：落点合法且 `(id,member)` 一致/逐字节一致 ⇒ `backfill` 只补清单；内容不同 WARN 不覆写；非法报错+手工指引；比对范围定义 |
| r3 R7 task_slug off-by-one | §2.2 改 `{0,57}`（最长 58）；三处统一，测试 59 拒 |
| r3 R8 落刀顺序矛盾 | §2.4 三段（原语批 → B 批 → A 门批）；RFC-01 §3 同步 |
| r3 R9 成员 AC 推导源不同源 | §2.1/§3：`validators/validate_task_card.py::_prd_ac_tokens` 改 `load_layout(root).facts_dir` rglob 与 `scan_known_acs` 同源 + `tests/test_task_card.py` |
| r3 R10 meta/assignee 接口 | §2.3/§3：`write_task_card(..., extra_meta, assignee)` 原子写，solution_task 不再写后二次 JSON；`find_task` 回命中证伪 |
| r3 R11 lock --update | §2.4/§2.6/§3：lock --update 前置只读新校验 FAIL 拒写；升级顺序 check(非 strict)→lock→commit→strict；digest 五键不含 root/scope 明示 |
| r3 R12 父 AC 预检 | §2.3：保留 `ac_source_status`/`ac_missing` 与父 AC 校验；父 AC 服务 crosswalk/E2E 不进成员卡 |
| r3 R13 status 键矛盾 | §2.3/§3：`acs` 保留父 AC、`ac_missing` 不变；新增 `member_acs`/`requirement_root`/`legacy_missing_root`/`member_onboarding` |
| r3 R14 跨仓来源顺序 | §2.1：钉死放 `fact_snapshot` 之后/末尾字段，避免截断映射段 |
| r3 R15 报告契约 | §2.2/§2.3：FAIL/WARN code 命名固定并入 `errors[]`/`warnings[]`，遵守排序 |
| r3 R16 行号/归属 | §1.2/§2.3/§3/§5 修正：`layout.py:509-531`、`atlas_solution.py:459`、`requirement_closeout` 归 `workflow_finish.py:893-1010/:966-969`、`solution.md:130` 属 §5 |
| r3 R17 父归档判据单源 | §2.1/§3：用成员 `is_archived_task_dir`（`workflow_plan.py:1750-1757`），非 `find_task rglob` |
| r3 R18 `--member` 解析 | §2.2/§3：独立解析只切第一个 `=`，不复用 `_parse_member` 的 `:kind` 语法 |
| r3 R19 migrate Confirmed 表/ATLAS 区 | §2.3：`atlas-acceptance:` 在 `<ATLAS>` 机器区内定向同步；Confirmed 表 AC 行定向同步或标注（不整文件重写） |
| r3 R20 §4.5 独立轴/独立性/QUEUE | §4.5：三轴分列样本/判据 + 独立性三条 + pre/post/反面包/残留 + QUEUE 观察行承诺（owner/期限/升室/出室/慢车道） |
| r1/r2 全表 | 见 r3 处置（§5 原表保留；未列项不变） |

| 条目（r1/r2，沿用 r3 处置） | 处置 |
|---|---|
| r1 A-C1/B-C1 自举死锁 | §2.2：parse 只结构识别（允许缺 root/保留 scope 识别；新语义全移 check），`solution requirement create` 前置清单成员行 + 行级回填；命令默认 dry-run |
| r1 A-C2/B-C2 迁移指引不可达 | §2.2：新语义规则从 parse 移至 `solution check` FAIL 行 + 指引；CLI `check`/`task status`/`requirement create` 捕获 `SolutionError` 渲染迁移块；成员 dirty/提交顺序/中间态写明 |
| r1 A-C3/B-C3 | 依赖 RFC-01 uncharged 门/迁移；本 RFC old cross-repo 卡 `solution task create --apply` 原地 migrate，无删卡 |
| r1 A-M1/B-M1 窄写边界 | §2.1/§2.2/§3 全列 `solution.md:3/:95/:130/:173/:176`、`layout.md:127`、`gates.md:73`、`docs/guide/solution.md:15/:28` 并改判为「+ 成员 requirements/<task_slug>/」；父落点不建 `.atlas/tasks`、plan 拒绝 |
| r1 A-M2/B-M2 成员 AC | §2.1：成员内容（requirement.md+items 原文列）→ 成员 `scan_known_acs` + `AC_DOMAIN_CARD_RE`，≥1 fail-closed，父 AC 不进卡；两套口径/crosswalk/E2E 行为变化写入升级须知 |
| r1 A-M3 成员资产根 | §2.1/§2.2/§3：`load_layout(member)` 单源，`_member_assets_root` 仅缺失兜底且不一致 exit2；成员 config 不存在/坏 layout exit2；task create 需 onboarding done |
| r1 A-M4 `id` slug 收紧 | §2.2/§2.6：`check` FAIL + 迁移指引（连带字段清单）；parse 不抛；digest 五键不变/改名走 lock update |
| r1 A-M5/B-M5 `(member,task_slug)` 唯一/末段 | §2.2：check FAIL 判据；`id`/task_slug 语法；task_slug ≤58（M6） |
| r1 A-M6/B-M9 11→12 键 | §2.1/§3：测试 12 钉、4 处注、`gates.md:63`、`validate_increment_lineage` 注/测试；字段终止键与顺序说明；`跨仓来源` 格式校验 |
| r1 A-M7/B-M7 E2E 行为 | §2.1/§2.6 已声明 + 升级须知 + 成员 e2e-index 核对 |
| r1 A-M8/B-M8 backfill/resume/pointer | §2.3：`_pointer` 去 scope 写 root/成员 AC/父指针；`--resume` 新锚；`--update` 只刷指针/context；backfill 读成员 AC；旧指针报错 |
| r1 A-M9/B-M11 漏项 | §3 补全 `solution.py` 函数清单、`solution_task.py` 第二调用点、`tests/test_atlas_solution.py`/`tests/test_solution_*`、`gates` 78/79、`layout` 127、`docs/guide/solution` 131/138、`bin/atlas.js` 37/72-80、`validate_bug_ledger` 测试；`workflow_dispatch` 噪声不入 |
| r1 A-M10/B-M10 scope 6 处 | §2.2/§3 全列 6 索引；legacy 识别、check FAIL、行级替换/回填、`_manifest_text` 不写 scope |
| r1 A-M11/B-M11 slug 收敛 | §2.2：新语法/≤58/保留 `MM-DD-` 前缀；`_valid_task_slug`/`_slug_ok` 收敛；存量升级须知 |
| r1 A-M12/B-M12 §4.5 | 独立 `### 4.5`：未闭族留出集（装配态/自定义 assets_root/带注释多成员旧清单/未开户成员旧卡）+ pre/post/反面包/残留；触发 (b) 原始输出落刀轮补 |
| r1 A-M13 候选态门 | §2.1/§2.3：父/成员落点状态 ∈ {已确认,已拆}；create 候选，确认后 task create；父落点人工状态/check 提示 |
| r1 A-M14 原子性/幂等 | §2.2：内存预检、同卷临时目录、rename 复检、失败清理、幂等 `backfill`（roots 一致且清单缺 root）、碰撞拒写 |
| r2 C1' parse 收紧仍抛错 | §2.2：全部新语义校验移出 `validate_manifest` 到 `check_solution` FAIL 行/指引；CLI 捕获 `SolutionError` 渲染迁移块 |
| r2 C2' 不存在 `solution requirement migrate` | §2.2/§2.4 统一为 `atlas solution task create --requirement <REQ> --apply` action=migrate；RFC-01 文案同批改 |
| r2 M1 父落点生命周期/`.atlas/tasks` | §2.1：父落点标准落点但只作确认稿；solution 根不建 tasks；plan/run 拒绝；状态人工维护 + check 提示/合法值；不跑 verify/finish/B2/假收口 |
| r2 M2 路径单源 | §2.1/§2.2/§3：`load_layout(member)`；`_member_assets_root` 仅兜底/不一致 exit2 |
| r2 M3 回填照抄 fix_acs | §2.2/§3：按 `(id,member)` 块定位，支持多成员/非首键/注释；scope 0/1/≥2 规则；逐字节校验失败回滚；测试对应 |
| r2 M4 迁移整文件重写 prd | §2.3：task.json merge、prd 仅 §1 替换、atlas-acceptance 行定向同步；封条拒迁/reanchor；测试非 §1 逐字节不变 |
| r2 M5 回填半完成 | §2.2：内存预检 + 幂等 backfill（内容一致只补清单）+ 不一致拒写 |
| r2 M6 task_slug 与 UNIT_RE | §2.2：task_slug ≤58 + create 写前 `UNIT_RE` 校验 + 测试 59 拒 |
| r2 M7 成员未 onboard | §2.2/§2.3：config/load_layout 前置；task create 需 onboarding done + 指引 |
| r2 M8 check 级别/退出码 | §2.2/§2.3：新判据默认 FAIL 行（check exit1 on FAIL 现状）、`member_workspace_absent` 口径、`--strict` 保持；gates:73 同步 |
| r2 M9 §4.5 单案不能确认 | 改「未闭族」+ 留出集（装配态/自定义 assets_root/注释多成员/未开户成员旧卡），pre/post 红绿与残留风险 |
| r2 Minor | m1 删 `fact_writeback _meta` 错写（只留 docstring 11→12；B3 因 conditional 不触发）；m2 `verify:365-389` 假收口豁免；m3 gates:63 11 键措辞 + `validators/` 前缀；m4 `validate_bug_ledger` 测试；m5 卡/指针 `git add -f` 指引；m6 成员落点归档唯一回落接受/多命 FAIL；m7 落刀顺序/编号按实际；m8 `requirements_digest` 五键不变、改 id 走 lock --update；m9 `@file` 语法；m10 AC 推导范围 + fail 指引；m11 父/成员条目不互对账（仅 AC crosswalk）；m12 `_index.md` 尽力刷新；m13 `--update` 只指针/context；m14 status additive JSON；m15 行号 `bin/atlas.js:37/72-80`、`solution.md:130` §5（r4 已统一） |

---

## 6. 落刀记录

- **2026-12-22**：r4 实现落刀工作树（待维护者指示提交/推送/发版；同批 0.7.0）。改动面按 §3 全量落地；M362–M364 四段变异证据 `.atlas/runs/mutation-proof/issue-114/`；留出集三轴与触发面 (b) 原始输出 `.atlas/runs/holdout/issue-114/`；QUEUE 观察行已登记（owner=@sunwenzhe / 2027-03-31 / 慢车道）。全量：**3529 passed, 10 skipped, 14 subtests passed in 608.61s**；`atlas_check --fast` OK；`test_install_selfcheck.py` PASS；installer golden `--check` 8/8 PASS。
