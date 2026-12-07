# REVIEW-20261207-02：Workflow 统一导航收口与 RUNBOOK 清理（RFC-20261207-02）双评留痕

> 审查对象（冻结）：`proposals/RFC-20261207-02-workflow-next-step-and-runbook-sync.md`（v1）  
> 派工：`skills/atlas-onegate` §4 并行双评——同一文件、逐字相同指令、两名互不可见只读审查者（RFC-02 Reviewer A / RFC-02 Reviewer B）。  
> 合流规则：严重度沿用闭集、定级不一致取高、真分歧不做假合流、四分法处置。

## 1. 轮次与结论

| 轮次 | 审查者 A | 审查者 B | 合流处置 |
| :--- | :--- | :--- | :--- |
| R1（RFC v1） | `PASS_WITH_CHANGES`（2 Critical / 4 Major / 2 Minor） | `PASS_WITH_CHANGES`（1 Critical / 4 Major / 3 Minor） | 两路发现全部为可核实源码契约与守卫事实，无真取舍分歧；合流修正后进入实施 |

## 2. 双评合流与四分法处置

| 编号 | 级别（取高） | 来源 | 问题与实核锚点 | 处置类型 | 处置结果 |
|---|---|---|---|---|---|
| F1 | **Critical** | A-C1, B-C1 | `cli_review_convert.py:371` 产出 `WARN` 报告时 `ok=True`，而 `workflow_finish.py:287-290` 强校验 `status == "PASS" and ok is not False`，`WARN` 导至 `finish` 会扣预算且退出码 1 | 自证面直接修 | 改判 `status == "PASS" and ok is not False` 才推荐 `finish`；`WARN`/`FAIL` 均停 `verify` 并点明原因；M298 增加 `{"status": "WARN", "ok": True}` 不得推荐 `finish` 负断言 |
| F2 | **Critical** | A-C2, B-M1 | 新增 `M298` 触发 `docs/map/gates.md:67,92` 的 `〔数:变异编号上限=M297〕` 派生占位更新，原改动面漏列 `docs/map/gates.md` | 自证面直接修 | §2.1(3) 与 §3 补入 `docs/map/gates.md` 同步与 `ledger_snapshot.py --write` |
| F3 | **Major** | A-M1, B-M4 | `scan_review_rounds` 只扫 `findings/`，忽略 `review.json` 与 `review_scope`；且 `test_guarded_continuation.py:406-411` 严禁非白名单 `git` 子进程 | 自证面直接修 | 优先纯文件读取最新审查目录 `review.json`（回退 `findings/*.rN.json`），并用纯 Python `hashlib.sha256` 对 `review_scope` 与 `staged` 做只读新鲜度核对，零新增 `git` 调用 |
| F4 | **Major** | A-M2, B-M4 | `todo` 存在未完成 `depends_on` 时 `dispatch` 必拒；`in_progress` 声明 `paths:` 时全局 `staged` 会串台误导未动工任务走 `verify` | 自证面直接修 | `task_next_action` 增加 `completed_ids`（`todo` 未解锁返回 `stage="blocked"`）并按 `_classify_staged(staged, paths)["inside"]` 判定 scoped `verify` |
| F5 | **Major** | A-M3, B-M2, B-M3 | `RUNBOOK.md:93`（5 skills）、`:67-71`（旧需求结构）、`:104-107,127`（`atlas/` 与 `install.sh` 自检旧述）漏改；提案描述 `atlas_check.py --only` 为不存在的参数 | 自证面直接修 | 补全 `RUNBOOK.md` 清理清单与 `install.py` 正本实况描述；替换 `check-all.py` 为真实 `pytest tests/` 与 `scripts/atlas_check.py --fast` |
| F6 | **Major** | A-M4, B-M4 | `progress_snapshot` 对 `missing` / `group` / `todo` / `completed` 的 `next_step` 契约未明写；`M298` 应在 `shared/gates.md` §4.1 `C-17` 登记且禁框架词 | 自证面直接修 | 补全全状态 `next_step` 契约；明确登记在 `shared/gates.md` §4.1 `C-17`（owner 写明模块，无 `pytest` 等框架词与裸计数） |
| F7 | **Minor** | A-m1, A-m2, B-m1, B-m3 | `cmd_status` 应惰性单次求值 `staged_files` 守住 `status-first` 零 git 路径；补齐 `todo` 残留 `dispatch.md` 与 `planning` 旧词表边界单测；`finish` 文案提示若无新增未审改动即可收口 | 自证面直接修 | 全部采纳落地；`cmd_status` 空账本行为与 `bin/atlas.js` 保持现状不变 |
