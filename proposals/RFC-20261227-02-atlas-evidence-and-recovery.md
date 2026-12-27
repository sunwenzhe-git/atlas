# 核验、写回与恢复按当前任务和实际产物判定

> 提案编号 RFC-20261227-02
>
> 提案作者 @RicePeng
>
> 关联状态 草案
>
> 影响范围 工作流、验收、需求、跨仓、结构、装配
>
> 决议记录 不适用（沿用现有命令和校验器，修正输入归属、复用条件与失败恢复）。涉及核心规则，须由维护者人工复核。
>
> [独立审查与复现记录](REVIEW-20261227-02-atlas-evidence-and-recovery.md)

## 1. 现象与取证

在 b7c64f7 的隔离 Git 项目中，通过公开命令复现以下问题。表中编号链接提供最小操作、实际返回与对照。测试使用合成项目、回执和受控故障，未引用采纳项目数据。

| 报告 | 触发条件与应恢复的约束 |
| --- | --- |
| [#131](https://github.com/sunwenzhe-git/atlas/issues/131) | 同一候选三条命令分别失败，只修好第一条却可归档。校验拒绝的报告仍可复用，换基线后的删除及提交后的导航也与正式门不一致。 |
| [#132](https://github.com/sunwenzhe-git/atlas/issues/132) | 相同任务号、不同需求会复用在途或已归档证据。多卡派工与核验按不同顺序选号，重排依赖后自动派工漏检。 |
| [#133](https://github.com/sunwenzhe-git/atlas/issues/133) | 日志最后一个对象缺换行时，追加后丢掉两条事件。完整执行回执的审计失败被当成执行未知，重试还会缺少预期摘要。 |
| [#134](https://github.com/sunwenzhe-git/atlas/issues/134) | 多域更新覆盖共享总表候选，部分写入后重做成功域。确认稿分离暂存和条目预览也缺少双侧核对。 |
| [#135](https://github.com/sunwenzhe-git/atlas/issues/135) | 旧卡中的代码标题会截断需求，链接搬迁可能断开。归档目录与索引半完成后重试不修复。 |
| [#136](https://github.com/sunwenzhe-git/atlas/issues/136) | 工作流回推选中同名无关缺陷，预览和查询写入。暂存失败与决策编号复用会令已应用的文档和审计历史不一致。 |
| [#137](https://github.com/sunwenzhe-git/atlas/issues/137) | 外部绑定过期、遗留浏览器结果、半份归档可能制造成功。默认真实浏览器路径与回填路径不同。 |
| [#138](https://github.com/sunwenzhe-git/atlas/issues/138) | 合法空格使写入未命中，混合全批清除失败诊断，单案跟踪被算作全批齐全。 |
| [#139](https://github.com/sunwenzhe-git/atlas/issues/139) | 本次命令未生成新结果，旧 JUnit 仍报通过。注释中的退役编号可充当有效验收标准。 |
| [#140](https://github.com/sunwenzhe-git/atlas/issues/140) | 上游锁解析失败被专项检查过滤成空通过。成员错误影响聚合，严格分支检查与按提交检出指引冲突。 |
| [#141](https://github.com/sunwenzhe-git/atlas/issues/141) | 同路径的两张合法成员卡按成员先后签错验收标准。上下文、归档、重名与旧卡迁移判断存在相邻偏差。 |
| [#142](https://github.com/sunwenzhe-git/atlas/issues/142) | 刷新丢失标记外说明，采集缺口和空集合可能令旧事实获得新基线，自定义接口描述地址被忽略。 |
| [#143](https://github.com/sunwenzhe-git/atlas/issues/143) | 同一中文路径以显式路径和 Git 差异输入结果不同。隐藏或折叠未跟踪文件改变基线判断。 |
| [#144](https://github.com/sunwenzhe-git/atlas/issues/144) | 已跟踪的宿主文件有编辑时被覆盖，旧装配漏认转义路径。目录冲突或接线标记损坏时已有部分落盘。 |
| [#145](https://github.com/sunwenzhe-git/atlas/issues/145) | Windows 预览与实际调用 npm.cmd 不一致，全局前缀误判。指定项目检查仍按当前目录选版本，提示污染 JSON。 |
| [#146](https://github.com/sunwenzhe-git/atlas/issues/146) | 同秒离线保存同名或截短后同名的问题，第二份覆盖第一份，两次却均提示保存成功。 |

## 2. 决策与权衡

### 2.1 核心决策

按原有身份解析任务、成员及当前候选。复用证明要满足首次接纳时的必要条件。预览和查询不产生写入，写入前核对目标，部分完成后按实际产物恢复。显示路径、提示和汇总从执行入口采用的事实派生。

### 2.2 最强反方与证伪条件

复用旧摘要、旧文件名或上一次成功可以节省重新运行的时间。若只看这些标记即可区分同名异源、同一候选的多条命令、当日残缺归档和部分写回，那么上述反例应在原版本被拒绝或无损恢复。实际反例表明这些信息不能单独证明结果。反方向也需验证，正常同一需求重跑、齐全归档、合法同版本签字、完整检查和未修改的装配都应继续可用。

### 2.3 兼容性与维护成本

沿用现有命令、文件和既有校验器，维护责任归各入口所属模块。只在候选复用、目标判定和写入时补足局部核对，避免在每次查询重跑构建。旧格式按既有支持范围读取，不能安全推定的身份或结果给出恢复提示。升级通过正常装配更新取得，不改采纳仓库已有业务数据。

## 3. 改动面

本批按问题分开提交实现与回归，统一同步门册计数、平台夹具和源包地图。以同一 PR 的文件清单及逐项回归为准。


### 3.1 对齐 v0.7.0-beta.7

主干前进到 `38081c3` 后，本提案改用编号 `20261227-02`。原始复现与下文旧版测试记录保留各自的提交范围。整合验证见 [PR #147](https://github.com/sunwenzhe-git/atlas/pull/147)。

- 检查账本读取旧的明文和单项摘要格式，写回时只保留命令摘要。多条失败逐项解除，重新绑定保留历史，归档时单独迁移索引内的旧账本。
- 事实写回沿用主干的原行校验和字节回滚。重试前核对已应用域、变更摘要、文件和索引，再累积共享总表的候选内容。
- 安装器按 `MANIFEST.platform` 判断每个文件的归属。写入前检查布局、接线和真实触点，独占创建临时文件，保留未选平台的登记。
- 四个平台共享 `common.json`，各平台只记录增删差异。测试清单、门册计数与地图锚点由同步脚本生成。

## 4. 验证与测试结果

### 4.1 回归范围

验收以同一候选、实际任务归属、磁盘内容和 Git 暂存内容为准。§1 的每条报告都列有复现操作。新增回归同时检查返回值和产生的文件，覆盖重复执行、输入改变、索引锁、未暂存编辑、路径冲突和失败恢复。测试使用隔离仓库，未执行真实全局升级，未发送离线队列中的测试问题。

### 4.2 宿主装配与工作流

使用 `atlas eval host --strict` 将 `b7c64f7` 和 `18e25b8` 分别更新到同一合成宿主的独立检出。用 `atlas eval gate --strict` 读取台账，结果为 PASS。装配清单、宿主说明、技能副本和接线标记均完整。规划、派工成功，无合格报告时拒绝收口。跨需求同号任务防覆盖与同秒离线队列防覆盖均从失败变为通过。合计 2 项始终通过、2 项转为通过、0 项回归，锚点缺失和基础设施告警均为 0。

### 4.3 实际执行入口

- Windows Chrome 与 Playwright 执行合成站点，用默认、显式目录分别读取报告并回填。用真实 pytest 对照上一轮 JUnit 与本轮提前退出、失败和恢复成功。
- 在隔离 PATH 中用本地 `npm.cmd` 记录升级参数。交叉指定新旧项目根目录，标准输出均可按单个 JSON 解码。
- 两个成员使用相同相对路径、不同验收标准，交换成员顺序后分别检查签发值和校验结果。Linux 下用 Bun 的模拟 Pi 宿主验证续跑，归档前后保留非托管上下文。
- 用发布标签 `v0.7.0-beta.6` 首装并派发一张普通任务卡，再以候选版本执行普通更新。在途状态、任务文件、需求与事实保持原样。发布版的有效成员卡由新旧校验器分别验证，均为 0 错误、0 告警。

### 4.4 测试与自检

- `18e25b8` 在 WSL Ubuntu、Python 3.12、Node 20、Bun 和 Chromium 下，通过 `.github/scripts/pytest_dispatch.py --run --mode full --env ubuntu-posix` 运行全套测试。收集 3,334 项，3,326 项通过，8 项按平台条件跳过，0 项失败、0 项错误，跳过审计通过。另有 14 个子测试通过。
- 同一实现的 Windows 原生定向回归通过 25 项，包含真实 Chrome。Windows 全量结果另列于 PR。本机普通进程创建符号链接返回 WinError 1314，原版也能复现。未绕过系统权限或把跳过项计入通过。
- `scripts/sync_artifacts.py --check` 通过，平台清单、地图、规范一致性和安装基准共 48 项通过。源包 `scripts/atlas_check.py --fast` 返回 OK。

### 4.5 留出验证

**结论为未闭族。** 本次验证支持下列具体修复。异常终止、第三方执行器及其他仓库布局仍有未覆盖的组合。

**触发核对。** §1 从实际复现的问题出发，未以历史编号直接判定缺陷。独立审查再次发现了同类的证据归属、写入边界和输入漂移问题。触发 (b) 成立。对照 `duty-review/bugs.md` 同根归纳段，手工核对如下。

| 段级锚 | 本次路径及判断 |
| --- | --- |
| structure 事实抽取 ①② | `adapters/api.py`、`scripts/refresh_structure.py` 命中。按真实 FastAPI 配置、文件解码结果、标记边界验证。 |
| E2E ①③ | `_support/e2e_*.py`、`_support/pw_runner.py`、`scripts/atlas_verify.py`、`scripts/e2e_console.py`、`validators/` 命中。检查脚本和索引、真实报告及应用内容是否属于同一批。 |
| 安装与装配 | `install.py`、`bin/atlas.js`、`patches/project-wiring/apply-wiring.py` 命中。推导器未覆盖接线脚本，将其纳入逆序标记与失败前无写入的回归。 |
| 执行层回收、图谱通道、自感知上报 | 未改进程回收、退役图谱或采集判据。工作流、续跑修改归属和恢复，`atlas_report.py` 只改离线文件命名和创建。仅凭脚本名称会误判命中。 |

**留出与对照。** 在最初探针及首批实现之外，独立审查提供了新的触发条件。六个用例分别引入执行期间修改输入、准备阶段失败且存在旧跟踪包、应用身份不可得、另一需求的在途同组卡、手写区内的分隔符示例、宿主目录被普通文件占用。它们改变文件类型、生命周期、归属或解析上下文，观察的是执行结果、实际写入和证据归属。正向对照检查原有失败证据、成功批复用、空暂存区、幂等刷新、安装预览。

下列操作仅限一次性测试副本。固定测试与其余文件为 `862ae0b`，只将下列四个实现文件替换为首批实现 `298b684`。由此可单独观察增量修复，不能把这一结果用作原版全部缺陷的红证。替换实现后六项新用例失败，五项对照仍通过。逐字节恢复实现后再次验证。

```bash
cases=(
  tests/test_atlas_verify.py::test_verify_rejects_input_drift_during_a_run
  tests/test_atlas_verify.py::test_failed_preparation_does_not_inherit_old_trace
  tests/test_atlas_verify.py::test_missing_app_identity_cannot_reuse_success
  tests/test_atlas_workflow.py::test_run_only_dispatches_cards_planned_for_this_requirement
  tests/test_refresh_facts.py::test_refresh_preserves_both_sides_and_rejects_ambiguous_markers
  tests/test_install_selfcheck.py::test_update_stops_before_replacing_a_file_at_a_host_directory
)
controls=(
  tests/test_atlas_verify.py::test_run_failure_report_keeps_gate_rows_and_evidence
  tests/test_atlas_verify.py::test_exactly_one_real_run_per_green_batch
  tests/test_atlas_workflow.py::test_run_stops_before_verify_when_index_empty
  tests/test_refresh_facts.py::test_idempotent
  tests/test_install_selfcheck.py::test_f54_dry_run_writes_nothing_and_leaves_no_residue_on_fresh_target
)
mods=(scripts/atlas_verify.py scripts/atlas_workflow.py scripts/refresh_structure.py install.py)
# 当前目录为仅用于对照的 862ae0b 副本
python3 -m pytest -q --tb=short -p no:cacheprovider "${cases[@]}" "${controls[@]}"
# 11 passed in 13.22s
for p in "${mods[@]}"; do git show "298b684:$p" > "$p"; done
python3 -m pytest -q --tb=short -p no:cacheprovider "${controls[@]}"
# 5 passed in 4.37s
python3 -m pytest -q --tb=short -p no:cacheprovider "${cases[@]}"
# 6 failed in 5.65s
git restore --source=862ae0b --worktree -- "${mods[@]}"
for p in "${mods[@]}"; do git show "862ae0b:$p" | cmp - "$p"; done
git diff --exit-code --quiet
python3 -m pytest -q --tb=short -p no:cacheprovider "${cases[@]}" "${controls[@]}"
# 11 passed in 10.34s
```

四次 pytest 合计约 34 秒。用例设计与独立审查同步完成，未单独计时。评审过程见 [REVIEW-20261227-02](REVIEW-20261227-02-atlas-evidence-and-recovery.md)。

<details>
<summary>路径交叉检查原始记录（第三轮独立复核与最终实现）</summary>

第三轮审查者在 `d76f56d` 独立运行 `git diff --name-only b7c64f7 d76f56d` 和 `python scripts/closeout_derive.py --diff-base b7c64f7`。文档收尾前在 `18e25b8` 复跑，两份路径清单和两份推导结果分别完全一致，原始输出合列如下。

```text
$ git diff --name-only b7c64f7 18e25b8
CHANGELOG.md
_support/backend_exec_v2.py
_support/bug_backflow.py
_support/e2e_external.py
_support/e2e_index_core.py
_support/evidence_archive.py
_support/fact_writeback.py
_support/guarded_continuation.py
_support/layout.py
_support/pw_runner.py
_support/review_policy.py
_support/solution.py
_support/solution_e2e.py
_support/solution_seal.py
_support/solution_task.py
_support/workflow_dispatch.py
_support/workflow_finish.py
_support/workflow_plan.py
_support/workflow_progress.py
_support/workflow_verify.py
adapters/api.py
bin/atlas.js
docs/guide/backend-abi-v2.md
docs/guide/solution.md
docs/map/adapters.md
docs/map/atlas-map.html
docs/map/cli.md
docs/map/e2egen.md
docs/map/gates.md
docs/map/graph.md
docs/map/index.md
extensions/pi.ts
install.py
patches/project-wiring/apply-wiring.py
proposals/RFC-20261227-02-atlas-evidence-and-recovery.md
scripts/atlas_apply_seal.py
scripts/atlas_bug.py
scripts/atlas_check.py
scripts/atlas_continue.py
scripts/atlas_report.py
scripts/atlas_review.py
scripts/atlas_solution.py
scripts/atlas_verify.py
scripts/atlas_workflow.py
scripts/e2e_console.py
scripts/impact_reconcile.py
scripts/impact_report.py
scripts/refresh_structure.py
scripts/validate_review_report.py
shared/gates.md
shared/solution.md
tests/fixtures/platform_collected/macos.json
tests/fixtures/platform_collected/ubuntu-posix.json
tests/fixtures/platform_collected/windows-git-bash.json
tests/fixtures/platform_collected/windows-native.json
tests/platform_skips.json
tests/test_adapter_api.py
tests/test_apply_record.py
tests/test_atlas_check.py
tests/test_atlas_report.py
tests/test_atlas_solution.py
tests/test_atlas_verify.py
tests/test_atlas_verify_playground.py
tests/test_atlas_workflow.py
tests/test_backend_abi_v2.py
tests/test_backend_exec_v2.py
tests/test_bug_backflow.py
tests/test_bug_workflow_integration.py
tests/test_cli_commands.py
tests/test_fact_writeback.py
tests/test_guarded_continuation.py
tests/test_guarded_continuation_p2.py
tests/test_impact_reconcile.py
tests/test_impact_report.py
tests/test_install_selfcheck.py
tests/test_multi_repo_review_scope.py
tests/test_project_wiring.py
tests/test_refresh_facts.py
tests/test_requirement_only_mode.py
tests/test_solution_e2e_cli.py
tests/test_solution_e2e_view.py
tests/test_solution_task.py
tests/test_task_card.py
tests/test_workflow_progress.py
validators/validate_backend_abi_v2.py
validators/validate_task_card.py
$ python scripts/closeout_derive.py --diff-base b7c64f7
本清单不含语义触发行，正文自查
本轮改动 86 个文件（atlas 自有对账面 71 个；业务面 15 个，只计条数）
[自动] 步骤 1 —— 触发：任一工作单元收尾；改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩；改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 1）
[自动] 步骤 2 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 2）
[人工] 步骤 3 —— 触发：改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 3）
[人工] 步骤 5 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 5）
[人工] 步骤 7 —— 触发：改共享内核（`_support/`）；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 7）
[人工] 步骤 13 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 13）
[WARN] atlas 自有面文件未命中任何触发行：patches/project-wiring/apply-wiring.py（触发表可能漏了一行，或这张表该扩了）
```

</details>
