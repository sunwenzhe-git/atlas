# 提案标题：Workflow 统一导航收口与 RUNBOOK 退役残余清理

> 提案编号：RFC-20261207-02  
> 提案作者：@sunwenzhe（Agent 协作起案）  
> 关联状态：已定案·已验证 (Accepted & Verified)  
> 影响范围：共享内核 (`_support/workflow_progress.py`) | 执行层 (`scripts/atlas_workflow.py`) | 运维手册 (`RUNBOOK.md`) | 门册与实现地图 (`shared/gates.md`, `docs/map/{cli.md,gates.md,atlas-map.html}`) | 测试 (`tests/test_workflow_progress.py`)  
> 演进车道：慢车道（`proposals/README.md` §2.1，触及 `_support/` 与 `scripts/`）
>
> 评审留痕：`proposals/REVIEW-20261207-02-workflow-next-step-and-runbook-sync.md`（并行双评 `PASS_WITH_CHANGES`，Critical×2 / Major×4 / Minor×3 全部合流修订）

---

## 1. 现象与取证 (The Problem & Evidence)

遵循「单一标准工作流模型（不引入多模式分叉）」与既定投入决策（`research/decisions/2026-12-04-RFC-20261204-01-p2-p3.md` 对 P2/P3 暂不立项），针对执行层日常流转体验与运维手册漂移两处高杠杆问题立项收敛：

### 1.1 触发形态（抽象）
* **规则 / 环节**：`atlas workflow status` / `atlas workflow progress` 只读状态展示（`scripts/atlas_workflow.py` + `_support/workflow_progress.py`）与复现手册（`RUNBOOK.md`）。
* **触发时机**：开发者或 Agent 在任务迭代中途查看任务进度/台账，或新接手者按 `RUNBOOK.md` 复现装配与验证流程时。
* **具体行为**：
  1. `atlas workflow status`（`scripts/atlas_workflow.py:1007-1051`）仅输出任务状态与 `attempts` / `deferred` 计数，不给出每张活跃/未归档任务的确定性下一步命令；`atlas workflow progress`（`_support/workflow_progress.py:128-182`）在审查已 `PASS` 时也不提示 `atlas workflow finish --unit <ID>`；
  2. `RUNBOOK.md:20-33` 仍保留 D202 已退役的 `0.5 图谱前置`（`cgc --version` 与 `127.0.0.1:7897`）；`:43,93` 仍写旧版「5 个 skill 瘦桩」（实为全量 `skills/*/` 正本副本按 `.agents/skills/`、`.claude/skills/`、`.codex/skills/` 同构存在性探测，无一不存时默认 `.agents/skills/`）；`:67-71` 仍写旧的单卡 `prd.md` 结构；`:39-40,51,104,107,127` 沿用历史嵌套路径 `atlas/`、`install.sh` 自检与不存在的 `python3 check-all.py`。

### 1.2 客观证据与日志 (Minimal Evidence)

```text
1. scripts/atlas_workflow.py:1007-1051 & _support/workflow_progress.py:92-182
   - cmd_status 文本与 JSON 均未输出下一步命令；
   - progress_snapshot / render_progress 在最新审查已 PASS 时未提示 `atlas workflow finish --unit <ID>`；
   - scripts/cli_review_convert.py:371 中 WARN 报告亦置 `ok=True`，而 _support/workflow_finish.py:287-290 严格要求 `status == "PASS"` 且 `ok is not False`。

2. RUNBOOK.md:20-33, 39-43, 51, 67-71, 93, 104-107, 127
   - :20-33 仍指导安装已退役的 cgc 与 127.0.0.1:7897 代理；
   - :43,93 写旧版 5 个 skill；
   - :105,127 写不存在的 "python3 check-all.py"。
```

---

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)

在不新增任何运行模式、不改变任何状态机状态词表与退出码、不引入白名单外 `git` 子进程（守住 `tests/test_guarded_continuation.py:406-411` `_WRAPPER_TPL`）的前提下，实施以下收敛：

1. **`atlas workflow` 单源只读下一步导航（`_support/workflow_progress.py`、`scripts/atlas_workflow.py`）**：
   - 在 `_support/workflow_progress.py` 新增单源纯函数 `task_next_action(root: Path, task: dict, *, completed_ids: set[str] | None = None, latest_review: dict | None = None, has_dispatch: bool | None = None, staged: list[str] | None = None, staged_loader: Callable[[], list[str] | None] | None = None) -> dict[str, str]`：
     - **`todo`**：若 `depends_on` 存在未落入 `completed_ids` 的依赖 → `stage="blocked"`、`command=""`、`summary` 指明等待前置依赖完成；否则 → `stage="dispatch"`、`command=f"atlas workflow dispatch --unit {uid}"`（即使磁盘残留 `dispatch.md` 仍需 `dispatch` 置 `in_progress`）。
     - **`in_progress`**：
       - 无 `dispatch.md` → `stage="dispatch"`、`command=f"atlas workflow dispatch --unit {uid}"`；
       - 读取最新审查产物（纯文件读：优先读最新 `*-impl-review-<uid>/review.json`，无则回退 `findings/<uid>.rN.json`）：
         - 仅当 `str(rv.get("status") or "").strip().upper() == "PASS"` 且 `rv.get("ok") is not False` 时继续核对暂存新鲜度（纯 Python，不调 `git status`）：若 `review.json` 含 `review_scope.files` 且 `staged` 非空，若出现未在 `recorded` 内的非豁免暂存路径、或 `hash_source == "worktree"` 且对应文件工作树 sha256 与记录不符，则判为已过期并落入 `stage="verify"`；否则 → `stage="finish"`、`command=f"atlas workflow finish --unit {uid}"`（提示「最新审查已 PASS，若无新增未审改动可执行 finish 收口」）。
       - 若未满足 `PASS` 条件：检查暂存（仅在此路径按需惰性取一次 `staged`）：若 `task.get("paths")` 非空，使用 `_classify_staged(staged, paths)["inside"]` 判定（避免多任务全局暂存串台），未声明 `paths` 时看 `staged` 非空 → `stage="verify"`、`command=f"atlas workflow verify --unit {uid}"`（若最新轮为 `WARN`/`FAIL`，提示先处置 findings 后复跑）；否则 → `stage="implement"`、`command=f"atlas workflow verify --unit {uid}"`（提示按派工单实现并 `git add` 后运行 `verify`）。
     - **`completed`**：未归档（`not task.get("_archived")`）→ `stage="archive"`、`command=f"atlas workflow archive --unit {uid}"`；已归档 → `stage="archived"`、`command=""`。
     - **其余态（含 `planning` 等）** → `stage="unknown"`、`command=""`。
   - **`progress_snapshot` 与 `render_progress`**：
     - `progress_snapshot()` 对所有返回形态均在顶层附带 `"next_step"`（`missing` → `stage="plan"` / `atlas workflow plan --unit {unit}`；`group` → `stage="group"` / `""` 列成员提示；`todo` / `in_progress` / `completed` / `unknown` 均调 `task_next_action`），**绝不改变 `snap["stages"]` 键集**；
     - `render_progress()` 保留 `todo`/`completed` 原有关键提示词，并在 `in_progress` 文本结尾第 0 列追加 `建议下一步: <command>（<summary>）`。
   - **`cmd_status`**：
     - 保持空账本既有行为不变；基于全量任务（含归档）收集 `completed_ids`，并对 `staged_files(root)` 采用**惰性单次缓存闭包**（守住 `status-first` 零 git 路径）；
     - `--json` 为每条 task 增量附加 `"next_action"` 字段；文本模式对有 `command` 的未归档任务追加 `      下一步: <command>（<summary>）`。
2. **`RUNBOOK.md` 过期内容清理（遵守 `global-rules.md` §14 零反刍）**：
   - 删除 `RUNBOOK.md:20-33` 已退役的 `0.5 图谱前置`；
   - 更新 `:39-43, 51, 93` 为现行仓库根入口（`atlas init` / `atlas update` / `install.sh`）、全量 `skills/*/`（默认 `.agents/skills/`）与 `patches/project-wiring/apply-wiring.py`；
   - 更新 `:67-71` 兼容需求落点 `plan --requirement` 流程；
   - 更新 `:104-107, 127`：`install.py` 自检单源、与真实回归命令 `python3 -m pytest tests/ -q`（单测筛选 `python3 -m pytest tests/test_<模块>.py -q`）+ `python3 scripts/atlas_check.py --fast`（不虚构 `--only` 参数）。
3. **实现地图、门册与变异证明同步**：
   - `tests/test_workflow_progress.py` 新增全状态导航、依赖阻塞、`WARN` 不可 `finish`、`review_scope` 过期回退 `verify`、`paths` 防串台、`planning` 兼容与只读不变式测试，并登记 **M298**（摘除 `status == "PASS"` 校验分支 ⇒ `{"status": "WARN", "ok": True}` 错导 `finish` 钉红）；
   - 在 `shared/gates.md` §4.1 约束表末尾新增 `C-17`（owner 写明 `_support/workflow_progress.py` / `scripts/atlas_workflow.py`，不标「出厂级」、不含测试框架名或裸计数）登记 **M298**；
   - 运行 `scripts/ledger_snapshot.py --write`（同步 `docs/map/gates.md` `M297 → M298`）、`tests/refresh_count_anchors.py --write` 与 `tests/test_map_anchors.py --fix`（同步 `docs/map/cli.md`、`docs/map/atlas-map.html`）。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)
* **最强反方论证**：另一种备选是在 `cmd_status` / `progress` 中直接调用 `workflow_finish.check_task_review_passed` 来 100% 复用 `finish` 前置校验。但该备选被否决：`check_task_review_passed` 内部依赖 `git ls-files` / `git diff --quiet` / `git status --porcelain`，会违反 `tests/test_guarded_continuation.py:406-411` 对 `atlas_workflow_status` / `atlas_workflow_progress` 的只读 `git` 命令白名单，导致假宿主测试以 `rc=126` 崩溃。因此，采用「纯文件读 `review.json` + 纯 Python `sha256` 校验 `review_scope` + 惰性单次 `staged_files`」是唯一既准确又守住安全边界的正解。
* **证伪条件**：
  - `discriminating_check`: `python3 -m pytest tests/test_workflow_progress.py tests/test_atlas_workflow.py tests/test_workflow_state_matrix.py tests/test_guarded_continuation.py tests/test_bug_workflow_integration.py tests/test_canonical_consistency.py tests/test_map_anchors.py tests/test_no_framework_names.py -q`、M298 四段协议、`atlas eval host` Tier A。
  - `expected_if_false`: 若 `WARN` 报告仍推荐 `finish`、`snap["stages"]` 键集变化、`status-first` 触发未允许 `git` 命令、或摘除 `status == "PASS"` 判据时 M298 不红，即判本方案有误。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)
* **只读与边界诚实**：受只读 `git` 白名单约束，不执行 `git status` 检查未暂存工作树微调；该层仍由 `finish` 的 `worktree_staleness` 门兜底。
* **新增必填前置的旧资产兼容（`RFC-20261204-02` §6，T3）**：未在 `validators/` 或 `_gate_preconditions` 新增任何必填字段或前置。

---

## 3. 改动面清单 (Affected Surface)

- [ ] **代码逻辑**：`_support/workflow_progress.py`、`scripts/atlas_workflow.py`
- [ ] **文档与地图**：`RUNBOOK.md`、`shared/gates.md`（§4.1 `C-17`）、`docs/map/{cli.md,gates.md,atlas-map.html}`、`proposals/RFC-20261207-02-workflow-next-step-and-runbook-sync.md`、`proposals/REVIEW-20261207-02-workflow-next-step-and-runbook-sync.md`
- [ ] **测试防线**：`tests/test_workflow_progress.py`（新增全状态导航、依赖阻塞、`WARN` 负控、`review_scope` 过期、`paths` 隔离、`cmd_status` 文本/JSON 与 **M298** 变异钉）
- [ ] **慢车道验收**：定向测试 + 全量 `pytest tests/` + `atlas_check.py --fast` + M298 四段协议 + `atlas eval host` Tier A
- [ ] **留出验证（§4.5）**：不适用（触发面核对：不修改 `validators/` 判据、`shared/` 门禁契约或 `bugs.md` 子族）

---

## 4. 验证与测试结果 (Verification)

```bash
# 1. 定向测试与守卫回归（覆盖 workflow、guarded_continuation、canonical、map、repo_surface、no_framework_names、day0_ux 等 12 文件）
python3 -m pytest tests/test_workflow_progress.py tests/test_atlas_workflow.py tests/test_workflow_state_matrix.py tests/test_guarded_continuation.py tests/test_bug_workflow_integration.py tests/test_canonical_consistency.py tests/test_map_anchors.py tests/test_repo_surface.py tests/test_no_framework_names.py tests/test_shared_kernel.py tests/test_day0_ux.py tests/test_copy_drift.py -q
# => 361 passed in 101.52s

# 2. 变异证明四段协议（M298）
# ✅ M298: 注入 rc=1（期望非 0） · 还原 rc=0（期望 0） · 字节一致=True

# 3. Atlas 快速自检、账本派生与计数锚核对
python3 scripts/atlas_check.py --fast
python3 scripts/ledger_snapshot.py
python3 tests/refresh_count_anchors.py

# 4. 跨仓宿主 Tier A 回归（atlas-playground）
python3 scripts/atlas_eval.py host --cases /Users/sunwenzhe/Desktop/atlas-playground/eval-cases.json --harness-base HEAD --harness-cand WORKTREE --harness-root /Users/sunwenzhe/Desktop/atlas --host-root /Users/sunwenzhe/Desktop/atlas-playground --out /Users/sunwenzhe/.gemini/antigravity/brain/d6faf120-6928-4cf1-b1dc-cfe13a7e6b85/scratch/eval-host
# => cases 5   pass2pass=5 pass2fail=0 fail2pass=0 fail2fail=0 anchor_missing=0 new_red=0 new_ok=0   gate_green 14→14
```

* **定向测试结果**：`361 passed`（提交前建议补跑全量 `python3 -m pytest tests/ -q`）
* **自检结论**：`OK`；`派生数字：全对齐`；`计数锚：0 处待写（已对齐）`
* **跨仓宿主回归**：`atlas eval host` Tier A 5/5 `pass2pass`，`gate_green 14→14`

### 4.5 留出验证（系统性修复必填；`RFC-20261026-03`）

不适用（触发面核对：本方案未修改 `validators/` 判据、`shared/` 门禁契约或 `bugs.md` 子族）。
