# Spec — issue #79 修复方案（v2）

> 版本：v0.2 · 2026-11-27
> 状态：待子 agent 评审
> 关联：https://github.com/sunwenzhe-git/atlas/issues/79
> 只改源包 `/Users/sunwenzhe/Desktop/atlas`；不碰 v3 工作区；不做 git 写操作。

## 1. 病灶（代码事实）

1. `validators/validate_bug_ledger.py` L119-122：需求落点下的 `bugs/` 只要**非空**就 FAIL
   （`_nonempty_dir`），而同级的 `changes/` 完全不查；同文件 L108-110 对资产根 `bugs/`
   却用更窄的 `_legacy_bugs_dir`（仅识别台账型文件）。三处判据宽严不一。
2. 真正的风险是「一个需求落点出现两份机器台账」，判据却按**目录名**开枪：
   放一张截图/一篇说明在 `bugs/` 也 FAIL；而 v3 现场用 `work/bugs/BUG-*.md` 绕过（扫描只看
   一级 `bugs/`），说明名判据既过宽又可绕。
3. `_support/bug_record.py` L27 把报告路径写死为 `work/缺陷报告.md` / `work/变更请求.md`，
   schema enum、dedupe 前缀、`atlas_bug`、`bootstrap_defect`、`requirement_relation_findings`
   依次复制这一约束——单一文件被强制多套一层 `work/`。
4. 「收口后必须搬 `requirements/archive/`」只存在于文档（`rings/prd/reference.md` §12.1、
   `shared/single-source.md`、`shared/layout.md`），代码并不强制；文档与 `.atlas/tasks/archive/`
   形成二次归档负担。

## 2. 目标

- 判据改为**台账事实**：一个需求落点最多一份 `record.json`，且只能在落点根；来源材料目录
  （`bugs/`、`changes/`、任意嵌套）不再因名字受罚。
- 报告路径允许**扁平等价**：`缺陷报告.md` / `变更请求.md`（落点根）与 `work/` 版本二选一；
  两者并存判歧义 FAIL。
- `requirements/archive/` 降级为**可选镜像**，任务归档仍以 `.atlas/tasks/archive/` 为准。
- 保持：`.atlas/bugs/`、资产根 `bugs/` 的 legacy 双落点判定；record schema 状态机与哈希链；
  一变更/缺陷一个 slug 落点的模型。

## 3. 方案

### 3.1 校验器（`validators/validate_bug_ledger.py`）

1. 删除 L119-122「`requirements/<slug>/bugs` 非空即 legacy」分支。
2. 新增 `canonical_ledger` 检查：遍历活跃与归档的每个 req_root，用
   `os.walk(req_root, followlinks=False)` + 每层 `os.scandir` 按
   `name.casefold() == "record.json"` 找 `parent != req_root` 的候选（覆盖 `bugs/`、
   `changes/`、`work/bugs/`、任意深度的普通目录、大小写变体）；symlink **文件**直接视为
   台账，symlink **目录**只查目标顶层（不递归，防 symlink 到 `/` 造成遍历逃逸）。
   候选还须**像台账**才判 FAIL：JSON object 且含 `dedupe_key` / `backflow_status` /
   `schema_version` 中**至少两个**键（避免来源材料里同名证据 JSON 误伤）；symlink 文件
   直接视为台账（可疑即拒）。
   命中 ⇒ `res.add("canonical_ledger", "FAIL", "发现需求目录内的第二份机器台账（只允许 <req_root>/record.json）：…")`；
   无命中 ⇒ PASS。
   `bugs/`、`changes/` 下的 legacy `BUG-*.md` 报告按**来源材料**放行（不再按目录名判），
   与资产根 `bugs/` 的 legacy 判据分开：后者是全局并行落点，仍 FAIL。
3. `canonical_landing` 只保留 `.atlas/bugs` 与资产根 `bugs/` 两条来源，文案与判据不变。
4. 其余逻辑（报告/记录校验、类型分诊、dedupe）不动。

### 3.2 报告路径单源（`_support/bug_record.py`）

```python
REPORT_PATH_CHOICES = {
    "缺陷": ("work/缺陷报告.md", "缺陷报告.md"),
    "需求变更": ("work/变更请求.md", "变更请求.md"),
}
REPORT_PATHS = {k: v[0] for k, v in REPORT_PATH_CHOICES.items()}   # 默认写路径（兼容）
ALL_REPORT_PATHS = tuple(dict.fromkeys(p for v in REPORT_PATH_CHOICES.values() for p in v))
```

- 新增 `resolve_report_path(req_root, kind) -> str`：存在的 choices 唯一 ⇒ 返回它；多个 ⇒
  `BugRecordError("报告路径歧义…")`；一个都没有 ⇒ 返回 `REPORT_PATHS[kind]`（默认 `work/`）。
- 新增 `report_ambiguities(req_root) -> list[str]`（无 record 也可调用）：同一类型 choices
  中多于一个真实文件即返回路径。`validate_record`（有 `requirement_root` 时）与校验器
  「类型正确但缺 record」分支都调它 ⇒ FAIL「报告路径歧义」。
- `validate_record`：`report.path` 必须 ∈ 该类型 choices（类型未知 ⇒ `ALL_REPORT_PATHS`）。
- `dedupe_identity` 按全部 choices 前缀解析；旧「无前缀」缺陷键语义固定为
  `缺陷 + work/缺陷报告.md`（跨记录比较只看关联需求+报告哈希，扁平旧键不会误撞）。
- 新记录默认写路径保持 `work/`（`REPORT_PATHS`）；扁平是兼容/可选手写形态，不是新默认。
- `_document_path_findings` 排除集合改为 `{RECORD_FILE, *ALL_REPORT_PATHS}`。
- `new_record` 接受 `ALL_REPORT_PATHS`，`kind` 由 choices 反查；默认值不变。

### 3.3 写入口（保持默认不改行为，只放宽识别）

- `scripts/atlas_bug.py`：`declared` 合法性用 `REPORT_PATH_CHOICES`；`report_rel` 改用
  `resolve_report_path(req_root, declared)`（已有扁平报告时跟扁平，不重造 `work/`）。
- `_support/bug_backflow.py`：`defect_intent` 识别集合改 `ALL_REPORT_PATHS`；
  `bootstrap_defect` 保持写 `work/`（新建落点无歧义，少造分支）。
- `_support/workflow_plan.py`：`requirement_relation_findings(require_report=True)` 改为
  「任一 choice 存在即通过」，提示文案列出两种路径；`REPORT_PATH_CHOICES` 在函数内惰性
  import（bug_record 已顶层 import 本模块，避免循环）。
  `requirement_pointer_text` 的「work/ 来源材料」改为「来源材料（`work/` 或落点根报告）」，
  同步 `tests/test_atlas_workflow.py:1642` 的子串断言。

### 3.4 schema（`templates/bug/record.schema.json`）

- `report.path.enum` → 四值。
- `dedupe_key` 顶层 pattern 增加扁平前缀；`allOf` 条件规则扩为四条（每个路径一条），
  非缺陷路径禁止无前缀旧键，缺陷保留无前缀兼容。

### 3.5 文档与决策

- `rings/prd/reference.md` §12.1（`work/` 改可选 + 扁平等价；`bugs/`、`changes/` 可作来源
  材料；`archive/` 标可选镜像）、§12.5 第 6 条。
- `shared/single-source.md` 需求落点行 / 来源材料行；`shared/layout.md` 第 38 行与目录树注释；
  `skills/atlas-change/SKILL.md`；`shared/gates.md` 第 63 行（校验器契约仍写死拒绝
  `requirements/<slug>/bugs/`）。
- `DESIGN.md`：D211 ③/⑦、D213 ② 追加「报告路径可选 / 按台账判」修订括注；D212 ④ 同步；
  新增 D217 记录本决策（引 issue #79）。
- `docs/map/cli.md`（`bug_backflow.py` 883 行、`bug_record.py` 577 行、
  `validate_bug_ledger.py` 224 行等）与 `docs/map/atlas-map.html` 的行数/文案锚：
  改完代码后按 `tests/test_map_anchors.py` 的 `linecount_stale` 实况回写。
- `CHANGELOG.md` 新增 `[Unreleased]` 一行（`docs/guide/changelog.md` 是剥离 Unreleased 的生成
  镜像，无需手改）。

### 3.6 测试（复用现有两个测试文件，不新建文件以免计数漂移）

- `tests/test_validate_bug_ledger.py`
  - `test_rejects_requirement_local_bugs_directory` → `test_allows_requirement_local_material_dirs`
    （`bugs/`、`changes/` 只放 `.md` ⇒ 不 FAIL；保留大写 `Bugs/` 子例）。
  - 新增 `test_rejects_nested_record_json`（`bugs/record.json`、`work/bugs/record.json`、
    大写 `Record.json`、symlink 目录内台账 ⇒ `canonical_ledger` FAIL 且 detail 含相对路径）。
  - 新增「证据 JSON 同名但不像台账 ⇒ 不误伤」正例。
  - 新增扁平报告落点端到端 PASS；`work/` 与扁平并存 ⇒ 歧义 FAIL（含无 record 分支）。
  - 保留 `.atlas/bugs`、资产根 `bugs`、symlink、dedupe、分诊等既有用例。
- `tests/test_bug_record_schema.py`：enum 断言改 `set(ALL_REPORT_PATHS)`；dedupe/条件 pattern
  补扁平变体与错配反例（`需求变更:缺陷报告.md` 须拒）；`new_record` 扁平通过；
  `resolve_report_path` 三态（无 ⇒ work 默认 / 唯一 ⇒ 命中 / 双份 ⇒ 抛歧义）。

## 4. 验收

- AC1 `bugs/` 只放来源材料（`.md` / 附件）⇒ 整体不 FAIL。
- AC2 任意嵌套 `record.json`（含 `work/bugs/`、`changes/*/record.json`）⇒
  `canonical_ledger` FAIL 并点名路径。
- AC3 `.atlas/bugs/`、资产根 `bugs/` 的 `canonical_landing` 文案与既有测试不变。
- AC4 扁平 `缺陷报告.md` / `变更请求.md` 的 record 通过校验；`work/` 版本仍通过。
- AC5 同类型 `work/` 与扁平同时存在 ⇒ FAIL 含「歧义」。
- AC6 `atlas_bug` / `bootstrap_defect` / `requirement_relation_findings` / `new_record`
  对扁平与 `work/` 行为一致。
- AC7 schema 接受四值、拒绝错配（缺陷配变更请求等）与非法路径。
- AC8 定向测试全绿：
  `pytest tests/test_validate_bug_ledger.py tests/test_bug_record_schema.py
  tests/test_bug_backflow.py tests/test_bug_workflow_integration.py -q`；
  `python3 scripts/atlas_check.py --fast` 无新增 FAIL。不跑全量。

## 5. 风险 / 非目标

- 放宽后历史仓「`bugs/` 有文件就红」会转绿：正是 issue 诉求；机器台账仍唯一。
- schema 从 2 值到 4 值：必须同步 `test_bug_record_schema.py` 的 enum 与 pattern 断言。
- 非目标：不改一变更/缺陷一 slug 的落点模型；不改 record 键集/状态机；不搬历史文件；
  不改 `.atlas/tasks/archive` 机制；不新增 validator 文件。
- 不做 git add/commit/push；不碰 v3。

## 6. 评审修订（2026-11-27 子 agent 对抗评审）

- 补 `docs/map/cli.md` / `atlas-map.html` 行数锚、`shared/gates.md` 第 63 行、D211③⑦/D213②。
- `canonical_ledger` 加「像台账」判定（≥2 个标记键）、symlink（文件直接拒；目录查顶层）、
  大小写变体；legacy `BUG-*.md` 明确放行为来源材料。
- 报告歧义提为独立可调用检查（无 record 也报）；裸 dedupe 键语义钉死为 work/ 默认。
- `requirement_pointer_text` 与对应测试断言同步。
- 保留四值对称 + 默认写 `work/`（不回退为「扁平成新默认」），理由：存量仓与契约面
  已绑定 `work/`，扁平只作为无损兼容入口。

## 7. 变更记录

- 2026-11-27 · v0.1 · 初稿（前序会话）。
- 2026-11-27 · v0.2 · 改为「台账事实判据 + 扁平等价 + 归档可选」，补入口/循环导入/计数漂移约束。
- 2026-11-27 · v0.3 · 按子 agent 评审补地图锚、gates/DESIGN 同步、台账形态判定与歧义独立检查。
