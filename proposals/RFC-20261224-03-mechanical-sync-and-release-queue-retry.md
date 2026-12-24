# RFC-20261224-03 · 联动税一键同步 + 发版闸对队列取消容错（维护者 2026-12-24 拍板「做3和4」）

- **状态**：**已落刀（2026-12-24，提交 `943de80`）**
- **日期**：2026-12-24 · **owner**：@sunwenzhe
- **改号注记**：本稿初拟 `RFC-20261224-02`；同日并行会话另有 `proposals/RFC-20261224-02-process-lean-three-cuts.md`（草案 r1）先占 02 ⇒ 本稿顺延为 `RFC-20261224-03`（已落实现仍按本稿）。
- **依据**：维护者 2026-12-24 会话原话「把联动税做成一个命令｜发版闸对 macOS 队列容错，做3和4」（对当日 issue #120 复盘建议 3/4 的选定）；`tests/test_platform_skips.py`（四轨夹具）/ `scripts/ledger_snapshot.py` / `tests/test_map_anchors.py`；`scripts/release.py::run_release_full_ci_and_wait`；实测 2026-12-24：两次 macOS 全量 job 排队 15 分钟无 runner 被 GitHub 自动取消（16:28 定时 / 19:17 发版闸；jobs API `runner_name=""`、`steps=[]`、`conclusion="cancelled"`），`release.py --auto` 因此停在打 tag 前。
- **分诊**：路径=维护者授权直修（会话原话即该范围授权；**不走 A/B 双评 RFC 批次**——维护者当轮明确要压工具化摩擦）；改动面=慢车道（`scripts/`、`tests/`、门册行内、D 行）
- **决议记录**：不适用（非门类：新增源仓自用工具 + 发版闸对基础设施排队取消的容错；不新增校验器门、不将 WARN 升 FAIL）

---

## 1. 任务 3：联动税一键同步 `scripts/sync_artifacts.py`

**病灶**：每改一处要人工连锁对齐四类机械面——四轨平台夹具重录（4 个 JSON + baselines）、`〔数:〕` 派生占位、地图符号行锚、地图行数/计数声明——当日 issue #120 手工做了 2 次夹具重录 + 多次锚/计数改写，一次 ~20–30 分钟且易漏。

**定案**：`scripts/sync_artifacts.py`（**源仓自用**）一条命令幂等对齐四类，全部复用既有单源助手：

1. **平台夹具**：四轨 `tests/fixtures/platform_collected/<env>.json` 的 `nodes` 按实时 `pytest --collect-only` 整体重录（`.github/scripts/pytest_dispatch.count_collected` 同源），`tests/platform_skips.json` 四轨 `baselines.collected` 同步。
2. **派生数字占位**：`shared/gates.md` / `DESIGN.md` / `docs/map/*.md` 的 `〔数:key=value〕` 按 `scripts/ledger_snapshot.derive·rewrite` 唯一源重写。
3. **地图符号行锚**：`tests/test_map_anchors.py::fix_drifts`。
4. **地图行数/计数声明**：新增 `tests/test_map_anchors.py::fix_linecounts`（md `` `path`(N 行) `` 与表格 `` | `path` | N | ``；html 文件条目「N 行」与「出厂测试 ×N / tests/ N 文件 / N 个测试文件 / 契约 ×N / 内核 ×N」）；`test_map_anchors.py --fix` 同步调用它。

- `--check`：只报告漂移、不写盘（有漂移 exit 1）；前置失败（无法收集测试 / 缺夹具 / 占位不可对账）exit 2 响亮。
- **明确不做**：不自动改版本串（发版纪律）、不改 § 锚 / 锚的语义对位、不动 changelog 镜像。
- 测试：`tests/test_sync_artifacts.py`（3 条：夹具改写幂等 / 占位改写漂移项 / 源仓 `--check` 集成自检）+ `test_fix_linecounts_rewrites_md_and_html`。

**成本/收益（§12 先量）**：工具 ~180 行 + 测试 4 条；每次改测试/代码后 1 条命令替代 3–4 次手写脚本。
**最强反方**：又添一件要维护的脚本（「越改问题越多」）。回应：它把分散在 4 处的手工步骤收敛成一个复用现成单源函数的薄 orchestrator（无新门、无新契约、可比静态检查更早发现漂移）；删它 = 删一个文件。**证伪条件**：若上线后 2 周内没有一次用它对齐（全走手工），说明它没被用——按后置三态登记后置（`DEF-*`）或删。

## 2. 任务 4：发版闸对「排队取消」容错（`scripts/release.py`）

**病灶**：发版闸要求 nonce 关联 dispatch 全量 run 的四个必需 job 各 success（且 artifact / push run 校验通过）；GitHub 托管 `macos-15` runner 偶发排队 ≥15 分钟未分到机器被自动取消（`conclusion="cancelled" ∧ runner_name 空 ∧ steps 空`）→ `ci_gate_verdict` 把 `cancelled` 当 bad → `release.py` 在打 tag 前中止（当日 beta.5 实况）。

**定案**：
- `is_runner_queue_cancellation(job)`：`conclusion=="cancelled" ∧ runner_name 空 ∧ steps 空`（**只认排队未启动形态**；跑了步骤才 cancelled / failure / timed_out 都不算）。
- `dispatch_queue_only_cancellation(run, jobs, required_jobs)`：run 已完成、必需 job 无缺失、至少一个排队取消、其余 job 全 success ⇒ True。
- `_full_gate_with_retries(attempt_fn, max_attempts, on_retry=)`：**仅** `DispatchQueueCancelledError` 重试；真失败 / 超时 / 其它异常直抛一次（不把真红洗成重试）。默认 **2 次尝试**（首次 + 1 次重 dispatch），`ATLAS_CI_DISPATCH_ATTEMPTS` 可调。
- `_dispatch_full_gate_once` = 原单次 dispatch 主体（行为不变；verdict `bad` 时先判 queue-only 再抛既有 RuntimeError）；`run_release_full_ci_and_wait` 改为外层重试壳 + 复查 tip。
- **明确不做**：不为其它 job 失败/超时重试；不放宽 `ci_gate_verdict` 的 `cancelled` 默认 bad 语义；不改 push-run 校验面（`verify_head_push_workflows` 保持）。
- 测试：`tests/test_release_gate.py` +2（`test_queue_cancelled_dispatch_is_retryable_predicate` / `test_full_gate_retry_policy_only_queue_cancelled`）；`shared/gates.md :144` 发版闸行同步（行内改，保持 215 行）。

**主动自限**：这是对**基础设施排队**的容错，不是对结论的放宽——任何在 runner 上跑过的失败结论原样硬拦。

## 3. 改动面与验收

| 文件 | 改动 |
|---|---|
| `scripts/sync_artifacts.py` | 新工具（源仓自用） |
| `tests/test_map_anchors.py` | `fix_linecounts` + `--fix` 调用 + 新用例 |
| `scripts/release.py` | 队列取消谓词 / 重试助手 / `_dispatch_full_gate_once` 拆分 + `run_release_full_ci_and_wait` 重试外壳 |
| `tests/test_release_gate.py` | +2 用例 |
| `tests/test_sync_artifacts.py` | 新文件，3 用例 |
| `tests/platform_skips.json` + 四轨夹具 | `product_path_modules` 增 `tests/test_sync_artifacts.py`（62/71）；夹具重录 3210→3216、`baselines.collected` 同步（**由本批新工具自身执行**） |
| `shared/gates.md` | `:144` 行内补队列取消容错；〔数:出厂测试文件〕132→133（sync 改写） |
| `docs/map/*` | 由 sync 按实况重写（`出厂测试文件` 计数 + html 计数串 3 处）——工具自用实证 |
| `AGENTS.md` | 「怎么少踩」段补 `sync_artifacts.py` 一行 |
| `DESIGN.md` | D237 决策行 |
| `CHANGELOG.md` | 新 `[Unreleased]` 段两行 |
| `duty-review/QUEUE.md` | 已拍待落刀区授权原话行 + 落刀核销行 |

**验收**：`tests/test_sync_artifacts.py` / `tests/test_map_anchors.py` / `tests/test_release_gate.py` / `tests/test_platform_skips.py` / `tests/test_canonical_consistency.py` 全绿；`sync_artifacts.py --check` 在仓库全绿；全量 `pytest tests/` + `atlas_check --fast` + 装配面自检 + 空目录探针。

## 4. 评审与留痕

维护者 2026-12-24 会话原话「把联动税做成一个命令｜发版闸对 macOS 队列容错，做3和4」= 该范围授权直接落刀；未经 A/B 双评的取舍已如实登记（分诊行）。原话经 `atlas_ledger.py append` 记入 `duty-review/QUEUE.md` 已拍待落刀区；落刀后追加核销行。

---

### 落刀记录（2026-12-24）

- 提交 `943de80`（21 文件）：`scripts/sync_artifacts.py`、`tests/test_sync_artifacts.py`、`scripts/pkg_digest.py`（NON_ASSEMBLED_SCRIPTS 登记 sync_artifacts）、`scripts/release.py`、`tests/test_map_anchors.py`、`tests/test_release_gate.py`、`tests/platform_skips.json` + 四轨夹具（3210→3216）、`shared/gates.md :144`、`docs/map/*`（由 sync 自身改写：〔数:出厂测试文件〕132→133 + html 计数串 3 处）、`AGENTS.md`、`DESIGN.md` D237、`CHANGELOG.md`（收拢入 `[v0.7.0-beta.5]` 段）、`docs/guide/changelog.md` 镜像重生成、`duty-review/QUEUE.md`（已拍/核销行）。
- 验证：`sync_artifacts.py --check` 全绿；受影响子集（sync/map/release/platform_skips/canonical）全绿；pkg_digest 相关套件（assembly_surface / atlas_check / atlas_eval / copy_drift / sync_automation / tools）151 passed；`atlas_check --fast` OK；`test_install_selfcheck.py` PASS；空目录探针 rc=0（sync_artifacts 不随装配，NON_ASSEMBLED_SCRIPTS 生效）。
- 首轮全量暴露 1 条：`test_assembly_surface` 报 `sync_artifacts` 依赖未装配脚本 `ledger_snapshot` ⇒ 登记 `pkg_digest.NON_ASSEMBLED_SCRIPTS` 后该套件复绿（该门有效）；全量四轨由发版闸在 943de80 上复核。
- 发版实况：`v0.7.0-beta.5` 两次中止于打 tag 前——① GitHub 托管 macOS runner 排队 15 分钟无 runner 被自动取消（发版闸判红）；② 本地基线被 sync 改成 3216 与旧 run（3210）不匹配（artifacts 校验拦下）；本提交后对新 HEAD 重跑 `--publish-only 0.7.0-beta.5`（即由本批队列重试容错自身承接）。
