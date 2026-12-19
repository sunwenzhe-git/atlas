# RFC-20261219-01 三平台兼容治理最终方案（第二轮评审修订版）

> 提案编号：RFC-20261219-01
> 提案作者：@sunwenzhe
> 关联状态：草案 (Draft，按两轮独立评审修订)
> 影响范围：CI（`.github/workflows/tests.yml` / `.github/scripts/`）· 发版闸（`scripts/release.py` / `tests/test_release_gate.py` / `shared/gates.md`）· 预检（`scripts/preflight.py` / `tests/test_preflight.py`）· 跨平台内核（`bin/platform.js` / `_support/` / `install.py` / `scripts/atlas_review.py`）· 测试夹具（`tests/`）· 文档（`README.md` / `README.en.md` / `CONTRIBUTING.md` / `CHANGELOG.md`）
> 关联：issue #107（已由 `01e74c0` / PR #108 合入修复）；`RFC-20261103-04-windows-native-installer.md`；`.github/workflows/tests.yml`

---

## 1. 现象与取证

### 1.1 触发形态

- 用户本机是 macOS，没有 Windows 机器；Windows 原生（PowerShell / CMD）是 beta 支持面。
- 外部 Windows 现场用本机 PowerShell 跑全量 pytest（约 3,400 个用例）出现 **225 项失败**；同一环境或测试夹具问题会让多条用例一起失败。
- 当前 CI 的覆盖不足：
  - **macOS 无 CI**：正式支持平台没有持续验证；
  - **Linux/Ubuntu 只有增量预检**：`scripts/preflight.py` 按本批改动选测，不覆盖每次提交的全量；
  - **Windows 只有固定子集**：`windows`（Git Bash）与 `windows-native`（PowerShell）各跑写死的几个文件，`workflow_dispatch` 没有参数，不能按需远程运行任意测试；
  - **发版闸只要求 3 个 job**：`POSIX batch preflight` / `Windows smoke (Git Bash / CLI)` / `Windows native (PowerShell, no bash)`，没有 macOS；
  - **发版前全量链路未机器化**：`release.py` 按 check-run 名字建 dict（重名覆盖）且 `CI_POLL_TIMEOUT_SEC = 900`，与三平台全量耗时矛盾；
  - 结果是：CI 全绿仍不能证明三个平台都能正常使用；本地无 Windows 时改到 Windows 相关代码无法随手验证。

### 1.2 客观证据（含两轮评审补充核实）

- 当前 main（`01e74c0`，2026-12-19 合入 PR #108，修复 issue #107 的 5 条边界）：`python -m pytest tests/ --collect-only -q` 约 3,380 条用例；`tests/test_*.py` 共 134 个文件。
- `.github/workflows/tests.yml`：
  - `posix` job（`POSIX batch preflight`）跑 `scripts/preflight.py --base ...`（增量选测）+ 后置登记扫描；
  - `windows` job（`Windows smoke (Git Bash / CLI)`）固定跑 `test_cli_commands.py`、`test_project_wiring.py`，以及 `test_windows_portability.py` / `test_atlas_verify.py` / `test_ablation.py` / `test_install_selfcheck.py` / `test_incident.py` / `test_semantic_contracts.py` / `test_guarded_continuation_p2.py`；
  - `windows-native` job（`Windows native (PowerShell, no bash)`）固定只跑 `tests/test_windows_portability.py` + PowerShell `init -> check -> update` 烟测、GBK 编码烟测、Python resolver 检查；
  - 触发：`push` main / `pull_request` / `workflow_dispatch`（无 `inputs`）；无 `macos` job；无 `schedule` 触发器。
- 外部现场的失败分类（尚未逐项复核）：
  - **A 测试夹具假设 POSIX**：直接执行 `.py` 触发 `WinError 193`；把 `D:/...` 路径传给 bash 找 `install.sh`；创建 symlink 触发 `WinError 1314`；`/etc/passwd` 在 Windows 被拒且错误文案不同；工作树 CRLF 与 Git 暂存区 LF 比较不一致（关闭 `core.autocrlf` 后该例通过）。
  - **B 产品代码问题**：issue #107 列出的 5 条边界（换行、失效工作树、重复行、截断 UTF-8、Windows 编码）已由 `01e74c0` 合入修复；本方案以该提交后的树为基线重新采集并验证不回退。
  - **C 环境能力不足**。
  - 225 条中 20 条在 #107 修复前基线已复现；其余尚未逐项归因。
- 产品 POSIX 调用点（评审核实，纳入 CROSS-04 三态处置清单）：
  - `install.py:813` dry-run 提示写死 `python3 {wiring_dir}/apply-wiring.py ...`；`install.py:1009` 诊断提示写死 `python3`；
  - `scripts/atlas_review.py:589,601` 的 `subprocess.run(..., shell=True)`（`check_cmd` / `fix_cmd` 走平台 shell，Windows 为 cmd.exe）；
  - `_support/incident.py:116` 提示用 `shlex.quote` 生成单引号命令，Windows cmd/PowerShell 不可直接执行；
  - `_support/pw_runner.py` 的 symlink/路径分支；
  - `_support/workflow_finish.py:765`、`validators/validate_testids.py:80`、`scripts/e2e_trigger.py:39`、`bin/atlas.js` 使用说明中的 `python3` 等候选命中；实施时用全仓 grep 扫描逐项给三态结论（改写为 `[sys.executable, ...]` / 平台专属登记 / 纯文档不改）。
- 关键耦合（评审核实）：
  - `scripts/release.py` 的 `REQUIRED_CI_JOBS` 与 `tests/test_release_gate.py::test_required_jobs_match_workflow_file` 要求与 `tests.yml` 的 job `name:` 集合**逐字相等**；`test_release_gate.py` 现有 `runs[1]` 位置断言与 `^    name:` 正则脆弱，须改为按名字映射；
  - `tests/test_release_gate.py:227` 用源码字符串断言 `wait_for_ci_green(head_sha`，改造等待函数时须同步更新；
  - `scripts/preflight.py:43-57,109-131`：`.github/` 只映射到 `ASSEMBLY_TESTS`，其中没有 `tests/test_release_gate.py`；`tests/test_preflight.py` 对窄集精确断言，改 `ASSEMBLY_TESTS` 必须同步更新该测试；
  - `tests/run_parallel.py` 的 `NON_TEST_ALLOWLIST` 对 `tests/` 下非测试 `.py` 是闭集；`subprocess.run(..., text=True)` 未显式 `encoding="utf-8", errors="replace"`，Windows 无 `PYTHONUTF8=1` 时有解码风险；
  - 新增测试文件会改变 `docs/map/index.md` / `docs/map/gates.md` / `shared/gates.md` 的计数锚点（`〔数:...〕`），收口须执行 `scripts/ledger_snapshot.py --write`、`tests/refresh_count_anchors.py --write`、`tests/test_map_anchors.py --fix`；
  - 修改 `bin/platform.js` / `_support/` 会影响 `tests/test_installer_golden.py` 与装配面/摘要测试；这些属随包分发文件，`shared/global-rules.md` §7 确认门需维护者拍板并补采纳仓兼容证据；
  - `docs/guide/changelog.md` 是 `CHANGELOG.md` 的生成镜像，人工写入口只在根 `CHANGELOG.md` 的 `[Unreleased]`；`docs/guide/contributing.md` 是流水线 RFC 协同页，远程测试使用文档落根 `CONTRIBUTING.md` / `README.md` / `README.en.md`；
  - `duty-review/env-reds.md` 的 ENV-01 已于 2026-12-17 到期，需在本批处理（修绿删除 / 更新复验期限 / 按平台专属登记）；
  - 测试面规模远大于单文件：134 个 `test_*.py`，skip/skipif 与 `chmod`/`symlink`/`bash`/`/tmp`/`/etc/` 等 POSIX 夹具命中分布在几十个测试文件，必须依据真实基线节点清单处置。
- 仓库形状：全仓仅 2 个 `.sh`——`install.sh`（80 行，已经是 `install.py` 的薄 wrapper）与 `scripts/duty_signals.sh`（186 行，源仓开发巡检脚本，不参与采纳仓装配与 Windows 产品路径）；3,380 条测试本来就是 Python（pytest）。
- 已有平台标记先例：`tests/test_windows_portability.py`、`tests/test_cli_commands.py` 已用 `@pytest.mark.skipif(os.name == "nt", reason=...)` / `pytestmark`；全仓约 21 处 `skipif` 涉及 `nt` / `win32`。

### 1.3 问题定义

不是“Windows 跑不跑得动产品”的单点问题，而是三平台治理缺位：

1. **测不了**：本地无 Windows 机，CI 无 macOS，Windows 只有固定子集，无法按需验证任意测试。
2. **边界与门禁没写死**：全量 225 红出现时，每次重新判断修测试、修产品还是声明不支持；发版闸也不包含 macOS；发版前全量链路不可机器验证。
3. **跨平台能力散落**：测试夹具与业务代码各自处理路径、编码、换行、进程、符号链接，没有失败的统一归因与 skip 登记纪律，导致问题反复出现并掩盖真正的产品缺陷。

---

## 2. 最终目标与验收口径（一次性终态，不分期）

### 2.1 最终目标

- **G1 三平台同权验证**：Ubuntu / macOS / Windows 原生（PowerShell）/ Windows Git Bash 四个环境都由 CI 覆盖；每个平台验证同一核心业务流程（安装/初始化 -> 创建任务 -> 派发 -> 检查 -> 独立审查 -> 验证 -> 归档/更新），并覆盖中文与空格路径、暂存/未暂存修改、异常退出恢复。
- **G2 可远程按需测**：本地无 Windows 时，可用 GitHub Actions `workflow_dispatch` 远程跑任意 Windows 测试（Git Bash 或 PowerShell）、macOS 与 POSIX 指定测试，并拿到日志与 artifact。
- **G3 失败驱动的跨平台适配**：复用现有 `bin/platform.js`、`_support/win_compat.py` 等模块；按基线失败样本逐项抽取最小公共函数（路径/编码/换行/子进程/文件系统/Git），每个新 helper 必须有真实调用点与回归测试；不设“先做统一抽象层”的交付要求，不引入新框架。
- **G4 存量测试全量收敛**：基于 `01e74c0` 在 Windows / macOS / Ubuntu 重新采集基线，对全部失败按根因一次修完——产品缺陷修实现并补回归测试；测试代码缺陷修夹具与平台假设；环境能力不足做探测与明确诊断；平台专属功能限定适用平台并在对应平台强制验证。禁止批量跳过测试或放宽断言；skip 进入登记表并经静态 + 运行时两层机器校验。
- **G5 门禁与文档对齐**：新增 macOS CI job 并纳入发版必需 job；发版前四环境全量链路机器化；同步 `scripts/release.py`、`tests/test_release_gate.py`、`shared/gates.md`、`scripts/preflight.py`、`tests/test_preflight.py`、docs/map 计数锚点、golden/装配面与 CHANGELOG 镜像。
- **G6 跨系统状态一致**：同一项目跨系统使用，任务状态、审查结论与验证结果保持一致，并有可执行测试、golden 快照与 artifact 证据。

### 2.2 非目标（明确排除）

- 不把源码/测试改写为 Node.js，不更换 pytest。
- 不建立本地 Windows VM / 双机开发流；GitHub Actions 固定 Windows / macOS runner 就是远程验证环境。
- 不允许用批量 skip、放宽断言或删除断言来换绿；默认不新增 `tests/conftest.py` 或根 `pytest.ini`（如确需引入 marker 注册，先验证子进程测试 rootdir 影响）。
- 不改变采纳仓现有项目数据与配置兼容性；Windows 原生支持等级保持 beta，验收达标后再评估转正。
- 不为了“统一适配层”另造新框架或重写现有 `_support`。
- 不把平台专属行为强行改造成跨平台行为（显式登记后可在对应平台强制验证）。

### 2.3 可判定验收指标

- **环境标签（四轨）**：`ubuntu-posix`、`macos`、`windows-git-bash`、`windows-native`；`platform_skips.json` 用 `expected_on` 列表（而非单一 platform 字段）表达某节点在哪些环境必须跳过。
- **Windows native 全量**：四 job 已安装 Playwright/Chromium 且 `probe`/`probe_browser` 就绪；`python -m pytest tests/ -q` 退出码 0；`failed = 0`、`errors = 0`；基线分两份记录并写入 triage：`01e74c0` 原树 collected 清单 + bootstrap 后树 collected 清单，验收以 bootstrap 后树基线为准。
  - **取消 8% 作为主要判据**：每个环境实际 skipped 规范 nodeid 集合（含 collection skip，由跳过审计插件输出）必须等于 `tests/platform_skips.json` 中 `expected_on` 含该环境的 fixed 条目展开集；登记为 `runtime_guard` 的节点不参与 expected 集合，但其 `expected_on` 必须为四环境全集（AST hygiene 禁止用 runtime_guard 表达缩窄平台条件），实际触发时要求当时 env_label ∈ expected_on 且单列记录，不触发不要求出现；出现未登记 skipped 节点即失败；参数化节点使用 `--collect-only` 得到的真实 nodeid，不手写基名；模块条目在运行时按该模块实际 collected 节点展开（collection skip 无 collected 节点时用 `tests/test_x.py::<collection-skip>` 键）；
  - 登记表每条都有 `kind`（闭集）、`reason`、`owner`（`maintainers` 白名单）、`triage_ref`（指向 triage 文档真实小节）、按 kind 的未过期 `expires`（`platform_exclusive` <=180 天，其余 <=30 天）；新增/变更条目须同批更新 `triage_ref` 并经维护者评审（PR 审批属语义面；可机器检查 owner 白名单/triage_ref/expires 与冻结基准）；
  - `product_path_modules` 与 `non_product_modules` 在 manifest 中构成全部 `tests/test_*.py` 的**完整互斥分区**（实施时显式列出完整文件清单并落盘，**不按字符串扫描生成**；明确 `test_cli_commands.py`、`test_orchestrator_rehearsal.py`、`test_atlas_verify_playground.py`、`test_cross_platform_smoke.py` 归产品路径，`test_duty_bug_families.py` 归非产品路径；清单不留省略号，机器校验 union = 全部 test_*.py 且互斥）；
  - 产品路径规则（替换“禁止模块级 skip”）：**完整运行中任一产品路径模块不得全部 collected 节点均被跳过**；模块级条件守卫登记为 `runtime_guard`（按实际 collected 节点展开），条件为假时不要求出现；若整个模块在固定环境必跳，必须登记为 `platform_exclusive` 模块条目并展开全部节点；模块内单节点固定 skip 必须登记为 `platform_exclusive`/`capability_missing`/`dependency_missing`；单节点 `runtime_guard` 允许但须登记；
  - `core_product_modules = ["tests/test_cross_platform_smoke.py"]`：**零 skip 声明、四环境实际 skipped 节点 = 0**。
- **macOS 全量**：同样 0 failed / 0 errors（Playwright/Chromium 就绪）；实际 skipped 集合与登记表 `macos` expected 对账；ENV-01 按 `duty-review/env-reds.md` 规则做真实根因 triage（修绿删行 / 更新复验期限），不用平台 skip 替代根因定位。
- **Ubuntu/POSIX 全量**：`pytest tests/` 全绿（发版前或手动/定时全量）；`POSIX batch preflight` 在 PR 上全绿。
- **Windows Git Bash job**：现有 smoke + PR smoke 清单 + `install.sh` wrapper 测试全绿。
- **发版前四环境全量链路**：`scripts/release.py` 的 `cmd_release` 与 `cmd_publish_only` 共用同一等待路径；通过 `dispatch_nonce` + `display_title` 精确关联到具体 run id（分页、时间窗）；等待超时可配置且大于 job 90 分钟超时（默认 10800s，显式 = 90min job + queue_budget + buffer）；四 job 全 success、无重名/缺失；四个 full-suite artifact 存在且 release 下载校验 marker JSON（`mode=full`、`skip_audit_passed=true`、`collected` 对齐基线、head_sha 匹配）与 junit 统计；CI 成功后、打 tag 前再验证远端分支 tip == `head_sha`，tag 显式指向 `head_sha`。
- **远程回路**：在无 Windows 的 macOS 上，`gh workflow run tests.yml --ref <远端分支> -f windows_track=native -f windows_pytest="tests/test_cli_commands.py -q"` 可运行并产出日志 + junit + skip-audit artifact；参数解析/路径校验/互斥有本地单测。
- **核心流程**：`tests/test_cross_platform_smoke.py` 在四环境通过（中文/空格路径、暂存/未暂存、异常退出恢复）；状态快照与仓库内 golden `tests/fixtures/cross_platform_core/expected_state.json` 精确相等，并上传 artifact。
- **仓库自检**：本地全量 `pytest tests/` 与 `python3 scripts/atlas_check.py --fast` 绿；docs/map 计数锚点、CHANGELOG 镜像、后置登记扫描、`tests/test_installer_golden.py`（随包文件改动必然触发）均绿。

---

## 3. 最终方案设计

### 3.1 CI 全矩阵与触发/条件矩阵

| Job 名（`name:` 逐字） | 平台（固定 runner） | 每次 PR | 定期 / 手动 / 发版前全量 | 发版必需 |
|---|---|---|---|---|
| `POSIX batch preflight` | Ubuntu（固定标签如 `ubuntu-22.04`） | ✅ 增量预检（现有）+ PR smoke 清单 | ✅ 全量（`schedule` / 手动 / `release.py` 触发） | ✅ |
| `macOS (core smoke / platform-neutral)`（新增） | macOS（固定标签如 `macos-14`，实施时记录架构） | ✅ 固定 smoke 清单 | ✅ 全量 `pytest tests/`（`schedule` / 手动 / `release.py` 触发） | ✅ |
| `Windows smoke (Git Bash / CLI)` | `windows-2022` | ✅ 现有 smoke + PR smoke 清单 | ✅ 全量（`schedule` / 手动 / `release.py` 触发） | ✅ |
| `Windows native (PowerShell, no bash)` | `windows-2022` | ✅ 现有 smoke + PR smoke 清单（无 Git Bash 依赖） | ✅ 全量 `pytest tests/`（`schedule` / 手动 / `release.py` 触发） | ✅ |

- **PR 固定 smoke 清单**：统一路径 `tests/ci_smoke.list`（不另设 `.github/scripts/ci_smoke_list`）；loader 在 `.github/scripts/pytest_dispatch.py --smoke-list tests/ci_smoke.list`；清单上限 **<= 400 个 collected 节点**，冻结前先实测 collected 数并记录；CI 在 `--collect-only` 校验并打印实际节点数；`scripts/preflight.py` 显式将 `tests/ci_smoke.list` 映射到相关测试，`tests/test_preflight.py` 补对应精确断言；loader 单测覆盖；现有 `windows` job 的固定文件集并入清单。
- **Playwright / Chromium 依赖（P1-1 修复：解析链闭环）**：
  - CI 在仓库根执行最新稳定版安装：`npm install --no-save --no-package-lock @playwright/test@latest` + 按实装 `@playwright/test` 版本缓存 `PLAYWRIGHT_BROWSERS_PATH` 并按需 `npx playwright install chromium`，显式断言 `.bin/playwright` 与 `@playwright/test/cli.js` 存在；
  - `tests/test_atlas_verify_playground.py::_pw_skip_reason()` 不再在随机临时目录做 ESM 解析：改为探测稳定解析根（`PKG_ROOT` 或 fixture 的临时项目目录），CI 显式断言 `_pw_skip_reason() is None`；`playground` fixture 创建临时项目后把 `PKG_ROOT/node_modules` 以目录链接/junction 挂到 `<playground>/node_modules`（Windows 用 `mklink /J`，无权限时明确失败/诊断，不依赖 `os.symlink` 成功），并在临时 `product/stack-profile.yaml` 写 `e2e.node_modules: node_modules`；CI 在实际临时项目路径运行 `pw_runner.probe`/`probe_browser`（给 `pw_runner.py` 补 CLI 入口或用 `python -c`）断言就绪；
  - 安装耗时计入 90 分钟实测；ENV-01 必须按 `duty-review/env-reds.md` 在此解析链修好后复现具体 run 步失败并给出根因/修复动作，不用规则例外或平台 skip 绕过。
- **触发与 step 条件矩阵**：

| 事件 / 输入 | ubuntu(posix) | macOS | windows(Git Bash) | windows-native | 说明 |
|---|---|---|---|---|---|
| `push main` / `pull_request` | preflight + smoke 清单 | smoke 清单 | 现有 smoke + 清单 | 现有 smoke + 清单 | dispatch/full 步骤 `if: github.event_name == 'workflow_dispatch'` 为假 |
| `schedule` | 全量 pytest | 全量 pytest | 全量 pytest | 全量 pytest | 各 job 跳过 PR preflight/smoke，跑全量条件步骤 |
| `workflow_dispatch` + `full_suite=true` | 全量 pytest | 全量 pytest | 全量 pytest | 全量 pytest | 要求 `windows_track=both`；普通 smoke/preflight 步骤跳过；任何 `*_pytest` 非空即 fail closed |
| `workflow_dispatch` + `full_suite=false` | 普通 preflight/smoke（若 `posix_pytest` 非空追加指定测试） | 普通 smoke + `macos_pytest`（若非空） | 普通 smoke + `windows_track` 命中时跑 `windows_pytest` | 普通 smoke + `windows_track` 命中时跑 `windows_pytest` | 未命中 Windows 轨仍跑普通 smoke，不 no-op；job conclusion 有效 |

- 所有 `workflow_dispatch` 输入按**字符串**传递（REST API `inputs` 值如 `"true"`/`"false"`）；`full_suite` 用 `type: choice`（`false`/`true`）避免布尔/字符串歧义；每 job 首个 step 调用 `pytest_dispatch.py --validate-inputs`，冲突/非法输入在最早步骤 fail closed。
- **发版前全量链路（B1 修订）**：
  - `scripts/release.py` 新增统一 helper `run_release_full_ci_and_wait(head_sha, branch)`，`cmd_release` 与 `cmd_publish_only` 均走它；`cmd_publish_only` 在 `sync_guide_mirror` 产生提交后重新解析 head 再走同一路径；
  - 生成 `dispatch_nonce`（uuid hex），确认远端分支 head == `head_sha`（不一致 fail closed）；通过 Actions dispatch API 以 `ref=<branch>` 发送**全字符串** inputs：`full_suite="true"`、`windows_track="both"`、`expected_head_sha=head_sha`、`dispatch_nonce=...`；
  - workflow 顶层 `run-name: "tests-${{ inputs.dispatch_nonce || github.run_id }}"`；checkout `ref: ${{ inputs.expected_head_sha != '' && inputs.expected_head_sha || github.sha }}`；首个 step 校验 `git rev-parse HEAD == inputs.expected_head_sha`；四个 job 的 checkout 统一 `fetch-depth: 0`（含 tags/历史，供 release/map/canonical 类测试使用）；
  - workflow_dispatch API 不返回 run id：`release.py` dispatch 后按 `event=workflow_dispatch` + `created` 宽时间窗（取响应头 `Date` 或本地时间前 5 分钟起，避免时钟偏移）**分页**轮询 `GET /repos/{owner}/{repo}/actions/workflows/tests.yml/runs?per_page=100`，按 `display_title == "tests-<nonce>"` 精确匹配；匹配后校验该 run 的 `head_sha == expected_head_sha`；发现超时默认 180s 可配；首次实测确认 `run-name` 渲染形态；
  - 然后按该 **run id** 拉取 run 状态与**分页** `GET /actions/runs/{run_id}/jobs`：四个 job 名各出现恰好一次且 conclusion=success（重名/缺失/必需 job 跳过均判 bad）；等待超时 `CI_FULL_POLL_TIMEOUT_SEC` 默认 **10800s**（显式 = 90min job + queue_budget + buffer），可用 `ATLAS_CI_TIMEOUT_SEC` 覆盖；
  - **无条件 marker/junit 校验（仅 normal 模式；P1-3 修复）**：各 job 全量/指定测试经 `pytest_dispatch.py` 调用 `pytest.main([...], plugins=[SkipAuditPlugin])` 产出 junit、`skip-audit.json` 与 `full-suite-ok-<head_sha>.json`（字段：`mode: full|selected`、`job`、`env_label`、`head_sha`、`collected`、`baseline_collected`、`passed`、`failed`、`errors`、`skipped`、`skip_audit_passed`）；随后 `if: always()` 且 `baseline_mode != 'raw'` 的校验 step 检查 marker 存在、`head_sha` 等于实际 `git rev-parse HEAD`、`skip_audit_passed=true`、junit tests>0 / failures=0 / errors=0，否则 job 失败；artifact 上传步骤 `if: always()`；**`baseline_mode=raw` 完全跳过 dispatcher/plugin/manifest/audit/marker 强制校验**，只跑裸 `python -m pytest tests/ -q`（含 `--collect-only` 输出）并上传 `baseline-<env>-<sha>` artifact（不与 full-suite artifact 混淆）；两份基线（`01e74c0` 原树与 bootstrap 后树）都用 raw 模式采集，完整 manifest 落盘后 normal 模式再启用严格审计；
  - artifact 名显式 slug 化：`full-suite-<posix|macos|windows|windows-native>-<head_sha>`（指定测试用 `selected-` 前缀）；`release.py` 通过**分页** `GET /actions/runs/{run_id}/artifacts` 找到四个 artifact 后**下载 zip 并解析 marker JSON 与 junit**：要求 `mode == full`、`skip_audit_passed == true`、`collected == baseline_collected`（各环境基线记录在 `platform_skips.json` 或独立 baseline JSON）、head_sha 匹配、tests>0/failures=0/errors=0，并解析 skip-audit 结果；**校验 marker 的 `job`/`env_label` 与 artifact 名中 slug 一一对应、四个 artifact 恰好覆盖四个不同 job/env（禁止同名/错包/重复）**；拒绝“selected artifact 冒充 full / audit 未跑 / collected 过小”；
  - **保留“任何 job 红仍拦”契约（P1-2 / P1-01 / P1-02 修复：按 (workflow, event) 枚举 run 并校验 run 级结论）**：
    - nonce dispatch run 四 job 全绿后，按 `head_sha` 分页枚举 GitHub Actions workflow runs（`GET /repos/{owner}/{repo}/actions/runs?head_sha={sha}&per_page=100`，按 `total_count`/`Link` 翻页），按 **`(workflow_path, event)` 分组**取最新一次 run：`tests.yml` 必须检查 `event=push` 的最新 run（不能被更新的 workflow_dispatch run 遮蔽），`deploy.yml` 检查 `event=push` 的最新 run；nonce dispatch run 另按 run id + 非空 `dispatch_nonce` 校验四 job；
    - 每个约定 run 必须存在且 `status == "completed"`；**同时校验 run 级 `conclusion`**：`conclusion != "success"`（含 failure/startup_failure/cancelled/timed_out 等）即 bad，`jobs` 为空或缺少预期必需 job 也判 bad（不因空 jobs 集合判绿）；通过后再拉该 run 的分页 jobs，任一 job conclusion ∈ `CI_BAD_CONCLUSIONS` 即 fail closed（非必需 neutral/skipped 放行）；dispatch run 另校验四 job 恰好一次 + success；
    - **不再用 check-run name->run 字典跨 run 合并**，也无需 `check-runs` 端点判断；同一 `(workflow, event)` 旧 run 被同组更新 run 取代时仅留审计不阻断（重跑同 workflow 成功产生的新 run 可覆盖旧 bad，重跑记录写入发布/triage 记录）；将 `ci_gate_verdict` 扩展/重构为消费 workflow runs/jobs 结果（保留 required 缺失 waiting、any-bad、neutral/skipped 放行语义），更新 `tests/test_release_gate.py::test_m328_ci_gate_requires_all_jobs_and_deploy_red_blocks` 覆盖“Deploy 红仍拦 + 非必需 job 红仍拦 + dispatch 四 job 全绿”，并补：push run 失败 + dispatch run 绿 ⇒ 必须拦、push run in_progress 必须等待 completed、run failure + 0 jobs、startup_failure、同名多 run、in-progress 非必需 job、Deploy 延迟出现、历史 cancelled 被最新 run 取代、分页、headers 用例；`shared/gates.md` 的“任何 job failure/cancelled/timed_out 仍拦”不变；
    - **失败/取消后重试语义**：发版失败不打 tag、不发布；下一次发版以新的 release commit/新 SHA 重新走全流程；同 SHA 重跑由维护者显式重跑对应 workflow run，最新 run 成功覆盖旧 bad 并在发布记录写明；规则写进 `release.py` 与文档并测试；
  - **打 tag 前二次竞态检查**：等待 CI 成功后、`git tag` 前通过 `git ls-remote <remote> <branch>` 或 branches API 再校验远端分支 tip == `head_sha`，不一致 fail closed；`git tag` 显式指向 `<head_sha>` 而非当前 HEAD；补对应 mock 单测与真实 dispatch 场景测试；
  - push main 的 push-event run 与 dispatch run 并存：发版闸只认带 nonce 的 workflow_dispatch run，不按 check-run 名跨 run 合并；`cmd_release`/`cmd_publish_only` 共用同一路径；
  - 顺序：版本敏感复检 -> release commit/push -> dispatch 全量并等待（替代旧 `wait_for_ci_green` 作为发版闸）-> 远端 tip 复检 -> tag 指向 `<head_sha>`；同步更新 `tests/test_release_gate.py` 源码字符串断言（断言新 helper 调用顺序）与 mock 测试（dispatch 204、分页、nonce 匹配、竞态 SHA 不符、重名/跳过 job、artifact 缺失/空/内容不符、marker mode=selected/audit=false/collected 过小、超时可配、分支 tip 变化、`cmd_publish_only` 路径）。
- 发版闸 `REQUIRED_CI_JOBS` 扩为四个 job 名；同步 `tests/test_release_gate.py` 的 `REQUIRED_JOBS` 常量与断言（按名字映射，去除 `runs[1]` 位置依赖）、`shared/gates.md` 判分面八缺陷行。
- **保持 job `name:` 与 `REQUIRED_CI_JOBS` 集合严格相等**；不新增第五个独立 job，全量报告作为现有 job 内条件步骤。
- **macOS 基线**：CROSS-01 同时采集 macOS 基线；固定 runner 版本/架构并记录（`/tmp -> /private/tmp` realpath、大小写不敏感文件系统、系统 Python 版本差异）；macOS 全量纳入发版前全量链路。

### 3.2 远程 Windows / macOS / POSIX 测试回路

`workflow_dispatch.inputs`（全部字符串传递）：

| 输入 | 类型 | 默认 | 语义 |
|---|---|---|---|
| `windows_track` | choice `native` / `git-bash` / `both` | `native` | 指定 Windows 两 job 中哪些执行 `windows_pytest`；`full_suite=true` 时必须 `both`（否则 fail closed） |
| `windows_pytest` | string | `""` | 仅选中的 Windows 轨执行；空串 = 不执行；`full_suite=true` 时非空即 fail closed |
| `macos_pytest` | string | `""` | 仅 macOS job 执行；空串 = 不执行；`full_suite=true` 时非空即 fail closed |
| `posix_pytest` | string | `""` | 仅 POSIX job 执行；空串 = 不执行；`full_suite=true` 时非空即 fail closed |
| `full_suite` | choice `false` / `true` | `false` | `true` 时四 job 全量 `pytest tests/`；要求 `windows_track=both` |
| `expected_head_sha` | string | `""` | 非空时须为**完整 40 位 SHA**（短 SHA 拒绝或规范化后比较），checkout 后校验 `git rev-parse HEAD` 一致，不一致 fail closed |
| `dispatch_nonce` | string | `""` | 写入 `run-name`，供 `release.py` 精确关联 run |
| `baseline_mode` | choice `normal` / `raw` | `normal` | `raw` 时**所有 `.github/scripts` 步骤（含 `--validate-inputs`、dispatcher、plugin、probe/audit/marker）全部 `if: inputs.baseline_mode != 'raw'` 跳过**；每 job 只跑裸 `python -m pytest tests/ --collect-only -q > collected.txt` + `python -m pytest tests/ -q --junitxml=junit.xml`（分别上传 `baseline-<env>-<sha>` collected/junit/日志 artifact）；`normal` 模式要求 `tests/platform_skips.json` 完整（分区/baselines/entries），缺失时 fail closed，raw 不允许冒充 normal |

实现要点：

- **raw 模式前置与细节**：`baseline_mode=raw` 下 `--validate-inputs`、dispatcher、skip 审计插件、Playwright probe/audit、marker 校验等全部 `.github/scripts` 相关步骤必须显式 `if: inputs.baseline_mode != 'raw'`（`01e74c0` 原树 checkout 后没有 `.github/scripts/pytest_dispatch.py`）；raw 的 `--collect-only` 与 `--junitxml` 拆为**两个独立步骤**并 `if: always()`/`continue-on-error`（前步失败不得吞掉其余 collected/junit 上传），artifact 名 `<sha>` 取 checkout 后 `git rev-parse HEAD`（不依赖可能为空的 `expected_head_sha` 输入），上传 `baseline-<env>-<sha>` collected/junit/日志 artifact；raw 跳过 `--validate-inputs` 属**维护者模式**（文档声明，仅用于基线采集，不接受普通测试轮次）；normal 模式启用门槛 = `tests/platform_skips.json` 完整落盘（完整分区/baselines/entries）且 bootstrap 后树基线已入 triage，缺 manifest 时 normal fail closed 并给出固定报错文案（如 `normal mode requires complete tests/platform_skips.json baselines`）；**首次 normal 启用流程**：用 raw 基线临时填入 `baselines`，在首个 normal 启用 commit 全量通过后冻结 `baselines`（并把该 commit 记入 triage）；raw 不可冒充 normal。
- **解析/执行脚本**：新增 `.github/scripts/pytest_dispatch.py`，脚本顶部显式插入仓库根到 `sys.path`（`Path(__file__).resolve().parents[2]`）后再导入 `_support.win_compat.split_command`；单测覆盖从仓库根以子进程启动（`sys.path[0]` 非仓库根的场景）；提供 `--validate-inputs`、`--smoke-list`、`--run`、`--audit-check` 子模式；读取环境变量中的原始参数，用 `split_command` 切分（不用 POSIX `shlex.split`）。
- **运行时 skip 审计插件**：`.github/scripts/skip_audit_plugin.py`（或 `pytest_dispatch.py --run` 内嵌插件类），通过 `pytest.main(args, plugins=[SkipAuditPlugin()])` 加载；在 `pytest_runtest_logreport` 中记录规范 `report.nodeid`、outcome、`wasxfail`、skip reason，写出 `skip-audit.json`；`xfail` 不进入 skipped 集合；CI 的 PR smoke 与全量步骤都经该插件运行（本地开发仍可裸 `pytest`）。
- **参数白名单与路径校验**：
  - 位置参数只允许 `tests/test_*.py` 或 `tests/test_*.py::<nodeid>`；把 `\` 与 `/` 统一规范化后 `Path.resolve()`，必须位于 `tests/` 下、拒绝绝对路径、`..`、symlink 逃逸、非 `test_*.py` 文件；文件必须存在；带 nodeid 时先 `pytest --collect-only -q file::nodeid` 确认节点存在（不存在 fail closed 并给诊断）；
  - 旗标白名单：`-q`、`-k`、`-m`、`-x`、`--tb=short|line`、`--maxfail=<N>`、`--durations=<N>`；明确拒绝 `--ignore`、`--deselect`、`-p`、`-c`、`-o`、`--rootdir`、`--basetemp`、`--confcutdir`、`--junitxml` 等改变收集根/插件/忽略集/写盘的参数；未知参数 fail closed；
  - 空串 = 不执行该 step；`full_suite=true` 与任何非空 `*_pytest` 互斥；`windows_track=both` 时两轨都跑指定测试；输入校验失败在 job 最早 step 失败；
  - 本地单测 `tests/test_pytest_dispatch.py` 覆盖白名单/拒绝项/路径规范化/逃逸/nodeid 不存在/互斥/`split_command` 跨平台引号/子进程启动模拟；同步 `scripts/preflight.py::ASSEMBLY_TESTS` 与 `tests/test_preflight.py` 精确断言。
- **产物**：dispatch 与全量步骤由 dispatcher 从 `RUNNER_TEMP` 环境变量在 Python 内构造 `junit.xml`、`skip-audit.json`、`full-suite-ok-<head_sha>.json`（避免 Git Bash/PowerShell 反斜杠拼接问题）；`actions/upload-artifact@v4` 在 `if: always()` 上传，artifact 名 `full-suite-<posix|macos|windows|windows-native>-<head_sha>`（指定测试用 `selected-` 前缀）；不含密钥。
- 用法（本机 macOS）：
  ```bash
  gh workflow run tests.yml --ref <远端分支> \
    -f windows_track=native \
    -f windows_pytest="tests/test_x.py -q"
  gh run watch
  gh run view --log
  ```
- 约束：`--ref` 只能指向远端已存在分支/tag；本地未提交改动需先推临时分支（如 `tmp/win-probe`）；**bootstrap（workflow/脚本）需先合入默认分支或确认分支可被 dispatch 使用**，之后才能采集基线；`01e74c0` 原树不含新 dispatcher，原树基线用 `baseline_mode=raw`（不依赖 `.github/scripts` 的裸 `pytest tests/`）采集或明确由外部现场记录替代；文档落 `CONTRIBUTING.md` 与 `README.md`。
- 成本控制：PR 只跑固定 smoke 清单（<=400 节点）；全量仅在 `schedule`、手动 `full_suite=true`、`release.py` 发版前触发；每 job `timeout-minutes: 90` 并记录实测耗时。

### 3.3 跨平台适配（失败驱动）与 skip 机器校验

- **不做统一抽象层交付**：复用 `bin/platform.js`、`_support/win_compat.py` 现有能力，按基线失败样本抽取最小公共函数；每个新 helper 必须有真实调用点与回归测试，不为抽象而抽象。
- **`bin/platform.js` / `_support/win_compat.py` 开关（B3 修订）**：
  - 新增环境变量 `ATLAS_DISABLE_GIT_BASH=1`：Node 的 `resolveBash(platform, env)` / `bashCandidates(platform, env)` **每次调用时动态读取 env**；`IS_GIT_BASH` 改为按传入 `env.MSYSTEM` **每次计算**，不得保留模块加载时常量；顺序固定为：① 先 `if (platform !== 'win32')` 返回该平台正常值（`resolveBash` 返回 `'bash'`、`bashCandidates` 返回 `['bash']`，**非 Windows 平台不受开关影响**）→ ② 在 win32 分支内、`IS_GIT_BASH`/candidates/`MSYSTEM` 检查之前判断 `env.ATLAS_DISABLE_GIT_BASH === '1'`，命中时 `resolveBash` 返回 null、`bashCandidates` 返回空数组（`MSYSTEM` 存在也禁用）；Python 的 `bash_executable()` 同理：先 `os.name != 'nt'` 返回正常 bash，再在 win32 路径读取 `os.environ.get('ATLAS_DISABLE_GIT_BASH')` 短路（位于 `shutil.which`/ProgramFiles 之前，兼容现有 monkeypatch 的 `SimpleNamespace(environ={...})`，不调用不存在的 `getenv`）并抛明确 OSError；开关默认关闭；单测补“非 Windows + 开关开启仍返回 bash/bashCandidates 正常值”“win32 + MSYSTEM 存在 + 开关开启仍禁用”“environ 无该键保持原行为”三例；
  - 单测覆盖：运行时注入/移除 env、fake `wc.os.environ` 无该键、`MSYSTEM` 存在时仍被禁用、非 Windows 平台不受影响；现有 `test_windows_portability.py`/`test_cli_commands.py` monkeypatch 用例显式清理或覆盖开/关分支。
- **产品 POSIX 调用点三态审计（逐项定案，不留条件式承诺）**：
  - 改写为 `[sys.executable, ...]` / `join_command(...)` 跨平台启动：`install.py:813,1009`、`_support/incident.py:116`（用 `join_command([sys.executable, ...])` 生成 Windows 可执行的展示串，补夹具断言）、其它运行期提示；`_support/workflow_finish.py:765`、`validators/validate_testids.py:80`、`scripts/e2e_trigger.py:39` 按运行期提示 vs 纯文档判定改写或标“纯文档不改”；
  - `scripts/atlas_review.py:589,601` 的 `check_cmd` / `fix_cmd`：保留并明确为“平台 shell 字符串”契约（POSIX sh / Windows cmd 语义，不保证跨平台语法；核心流程与跨平台验收不依赖它），写入 `shared/stack-profile.md`/相关契约说明，并用测试锁定；
  - `impl_review.cli` 固定为**单一可执行入口路径**（不扩为命令串）：POSIX 夹具写可执行包装脚本、Windows 写 `.cmd` shim（绝对解释器路径 + `%~dp0` 绝对脚本路径）；产品 `scripts/atlas_review.py` 显式支持 Windows 下 `.cmd`/`.bat`：用统一 helper（`_support/win_compat` 内 `executable_argv(cli, args)`）在 win32 + 该后缀时组装 `[COMSPEC or cmd.exe, /c, ...]` 调用并单测；单测覆盖 `.cmd` 与 `.exe` 两形态、含空格/中文/`&|>` 的路径与参数引用、`COMSPEC` 缺失兜底，并保留既有 `test_windows_cmd_shim_executes_without_shell`；真实 Windows CI 的核心流程用 `atlas review` 跑 `.cmd` shim 锁定行为，不依赖 Python 隐式行为；
  - 审计由全仓 grep 生成逐文件/逐节点三态表（改写 / 平台专属登记 / 纯文档不改），落 triage 文档；小检查点必须带对应断言。
- **环境标签与测试 helper（B2/B3 修复：四轨可区分）**：
  - workflow 四个 job 各自设置 `ATLAS_TEST_ENV`：`ubuntu-posix` / `macos` / `windows-git-bash` / `windows-native`；本地开发缺省按平台推断（macOS→macos，Linux→ubuntu-posix，Windows→按 `ATLAS_DISABLE_GIT_BASH` 推断 native/git-bash）；新增 `tests/_platform.py`（同步 `tests/run_parallel.py::NON_TEST_ALLOWLIST` 与 `tests/test_run_parallel.py`）提供 `env_label()` 与 `platform_skip(expected_on=[...], kind=..., reason=...)` 装饰器/模块 helper；
  - 所有测试平台条件改用 helper/`ATLAS_TEST_ENV`，`tests/test_platform_skips.py`（AST hygiene）拒绝测试代码再新增裸 `os.name == "nt"` / `sys.platform == "win32"` 条件；已有条件逐节点迁移并在 triage 记录清单：至少 `test_cli_commands.py`（9 处）、`test_windows_portability.py`（14 处）、`test_duty_signals.py`、`test_playground_task_oracles.py`、`test_promotion_readiness.py`、`test_install_selfcheck.py`、`test_atlas_verify_playground.py` 等；明确“仅 native 跳过 / Git Bash 运行”的节点（如 `install.sh` wrapper 直测在 `windows-git-bash`、`ubuntu-posix`、`macos` 运行，仅 `windows-native` 跳过），确保 Git Bash 验证面不被 `win32/nt` 条件吞掉；
  - `platform_skips.json` 的 `expected_on` 与测试条件使用同一组环境标签，静态层校验 helper 参数与 manifest 一致。
- **skip 登记与两层机器校验（B2 重写）**：
  - 新增 `tests/platform_skips.json`（字段结构，实施时写入**完整显式列表**，禁止省略号占位）：
    - `version`、`maintainers`（owner 白名单，初始 `["@sunwenzhe"]`，可配置）；
    - `product_path_modules`、`non_product_modules`：全部 `tests/test_*.py` 的**完整互斥分区**（实施时生成并提交完整文件列表；机器校验 `union == 全部 tests/test_*.py`、无交集、无遗漏；明确 `test_cli_commands.py`、`test_orchestrator_rehearsal.py`、`test_atlas_verify_playground.py`、`test_cross_platform_smoke.py` 归 `product_path_modules`，`test_duty_bug_families.py` 归 `non_product_modules`）；
    - `core_product_modules`: `["tests/test_cross_platform_smoke.py"]`；
    - `baselines`: `{ "<env>": {"collected": N, "accepted_skips": M, "triggered_runtime_guards": ["nodeid..."], "raw_01e74c0_collected": K} }`（四环境各一份；`accepted_skips` = 该环境基线 artifact 中实际 skipped nodeid 数量；`triggered_runtime_guards` = 基线 artifact 中实际触发的 runtime_guard nodeid 规范集合，供机器对账；`raw_01e74c0_collected` 记录原树基线 collected 数）；
    - `entries`: 每项 `{node, kind: platform_exclusive|capability_missing|dependency_missing|runtime_guard, expected_on: [四环境标签...], reason, owner, expires, triage_ref}`；`node` 为 collected 真实 nodeid（含参数化 `[param]`）或 `tests/test_x.py`（模块条目）；**collection skip 规范键 = `tests/test_x.py::<collection-skip>`**（当模块无 collected 节点时使用；模块有 collected 节点时按节点展开）；
    - `fixed` 类（前三种）参与 expected 对账；`runtime_guard` 不参与 expected 集合，但 `expected_on` 必须为四环境全集（禁止用 runtime_guard 表达特定平台跳过；AST hygiene 拒绝 `kind="runtime_guard"` 搭配缩窄的 `expected_on`）；运行时若实际触发则要求当时 `env_label ∈ expected_on` 并单列，不触发不失败；`xfail` 不进入 skipped；
    - 模块条目展开规则：该模块有 collected 节点则展开为全部节点；若因 collection skip 无任何 collected 节点，则 expected 保留 `tests/test_x.py::<collection-skip>` 键；
  - **静态层**（`tests/test_platform_skips.py`）：以**每环境 `pytest --collect-only -q` 节点清单为固定 fixture 基面**——文件落 `tests/fixtures/platform_collected/<env>.json`（四环境各一份，schema 含 `nodes: [nodeid...]` 与 `collection_skipped_modules: [{module, reason}]`，由 raw 基线 artifact 固化；提供生成/刷新说明与 schema 测试；CI 在对应环境校验 fixture 与实时 collect 一致）；静态层可在任意宿主用四份 fixture **校验全部四环境的 manifest 分区/expected_on/expires/triage_ref/展开结果**（不只当前环境条目），CI 各自再做当前环境实测一致性校验；AST 解析全部 `tests/test_*.py` 声明：
    - **collection-skip 例外**：模块因 `pytest.importorskip`/`allow_module_level` 无 collected 节点时，允许使用 `tests/test_x.py::<collection-skip>` 规范键（不按“无法映射 collected 节点”误杀）；
    - 闭集语法：`@pytest.mark.skip/skipif`、模块/类/函数 `pytestmark`、`@unittest.skip`、`from pytest import skip`、测试函数/fixture 内显式 `pytest.skip()`、`pytest.param(..., marks=...)`、`self.skipTest`/`raise unittest.SkipTest`、`pytest.importorskip`、`pytest.xfail`（单列非 skip）；遇到无法识别形态 fail closed；
    - **helper 内 `pytest.skip` 必须改写**：`test_skill_apply._read_skill`、`test_assembly_surface._install_pkg_dirs`、`test_windows_portability._make_dir_link` 等共享 helper 不得隐藏跳过，改为返回状态/布尔并由调用测试用 `platform_skip` 装饰器显式声明（或直接 `pytest.skip(reason)` 写在测试/fixture 函数体内）；静态层只接受可见于测试/fixture 的声明；
    - **参数化与模块展开**：声明在 `test_x.py::test_y` 上时按对应环境 collected 清单展开到所有匹配节点（含 `[param]` 后缀）；`pytest.param(..., marks=...)` 单节点 marks 必须由 manifest 显式列出真实 `[param]` nodeid（静态只验证存在性与声明来源）；manifest 中固定 skip 必须写展开后的真实 nodeid；模块级 `pytestmark` 展开为模块全部 collected 节点（collection skip 用 `::<collection-skip>` 键）；无法映射到任何对应环境 collected 节点的声明失败；
    - reason：静态要求源码含非空字面量/变量 reason；动态 reason（如 `pytest.skip(detail)`）由运行时插件校验非空；`owner` 必须属于 `maintainers` 白名单；`triage_ref` 指向真实 triage 文件锚点；`expires` 按 kind：`platform_exclusive` 可长于 30 天（<=180 天），其余 <=30 天；过期失败；未知 kind/重复节点/未知环境标签/分区不完整失败；
    - 产品路径规则（替换“禁止模块级 skip”）：**完整运行中任一 `product_path_modules` 不得全部 collected 节点均被跳过**；该判定统计模块全部实际 skipped 节点（**已登记并实际触发的 runtime_guard 不豁免全模块 skip 校验**；runtime_guard 只允许单节点条件跳过且必须登记）；模块级条件守卫（如 `test_cli_commands.py:18`、`test_orchestrator_rehearsal.py:35`、`test_duty_bug_families.py:76`、`test_atlas_verify_playground.py:168`）登记为 `runtime_guard`，条件为假时不要求出现；若整个模块在固定环境必跳，必须登记 fixed 模块条目并展开全部节点；单节点 fixed skip 按 kind 登记，单节点 runtime_guard 允许但须登记；`core_product_modules`（`test_cross_platform_smoke.py`）零 skip 声明、四环境实际 skipped = 0；补“产品模块因 runtime_guard 全 skipped 仍判红”元测试夹具；
    - 分区清单：实施时**显式列出**完整 `product_path_modules` / `non_product_modules` 并写入 manifest 与 triage（不按字符串扫描生成）；测试直接扫描真实仓库断言并集等于全部 `tests/test_*.py`、互斥、无遗漏，且明确文件归类与上述说明一致。
  - **运行时层**（`pytest_dispatch.py --run` + `skip_audit_plugin`）：
    - 插件同时实现 `pytest_runtest_logreport`（记录规范 `report.nodeid`、outcome、wasxfail、reason）与 `pytest_collectreport`（捕获 `importorskip` / `allow_module_level` 等 collection skip，记录 `tests/test_x.py::<collection-skip>` 或模块路径 + reason），写出 `skip-audit.json`；不靠 junit classname 反推；运行时校验所有 skip reason 非空（含动态 reason）；`xfail` 排除出 skipped 集合；增加含 `pytest.importorskip` 的元测试夹具锁定 collection skip 键行为；
    - `pytest_dispatch.py --audit-check <env-label> <skip-audit.json> [--collected <collect-only 输出>]`：**仅全量运行做全量精确对账**；若用于 smoke/selected 子集，先按本次 collected 节点过滤 expected 集合再对账（避免“少去必跳”误报）；实际 skipped 集合（含 collection skip 键/展开）与 fixed expected 精确相等，多出未登记/少去必跳失败；actual runtime_guard 必须命中登记表且 `env_label ∈ expected_on`；全量步骤后四环境都跑审计；到期与分区静态校验在每次 CI 运行执行。
  - **防滥用**：取消 8% 比例主判据；可机器检查 `maintainers` owner 白名单 + triage_ref + 按 kind 的 expires 上限 + `baselines` 中 per-env `collected`/`accepted_skips` 基线。**统计口径拆分（修正自相矛盾）**：
    - `fixed_expanded_set(env)` = manifest 中 `expected_on` 含该环境的 fixed 条目按该环境 collected 节点展开后的集合；
    - `registered_runtime_guards(env)` = 登记为 runtime_guard 的条目（不参与 expected）；
    - `triggered_runtime_guards(env)` = 运行时基线 artifact 中实际发生 skip 的 runtime_guard nodeid 集合；
    - 运行时精确对账：`actual_skipped_set(env) == fixed_expanded_set(env) ∪ triggered_runtime_guards(env)`，且 `triggered_runtime_guards ⊆ registered_runtime_guards`；`baselines[env].triggered_runtime_guards` 与 `accepted_skips` 必须能由基线 skip-audit artifact 机器重算核对（静态测试读取该集合与 fixture 对账）；
    - `accepted_skips(env) == len(actual_skipped_set(env))`（实际 skipped nodeid 数，含模块展开/参数化节点）；`accepted_skips` 变化（fixed 展开新增或 triggered runtime_guard 集合变化）必须能映射到 manifest 条目或基线 artifact 变化，否则静态测试失败；静态测试分别报告 fixed 展开集大小、registered runtime_guard 数、triggered runtime_guard 数，**不再要求它们相等**；
    - `triage` 校验只验证每条 manifest 条目有真实 `triage_ref` 锚点、基线变化能对应到条目变更（manifest diff 与 triage 行新增/修改对应），**不以 triage 行数等于 skipped node 数**；基线扩大（`accepted_skips` 增加或 fixed 展开集新增）必须同批更新 triage 表对应行与 `expires`；
    - 为“注册未触发 runtime_guard / 模块条目展开多节点 / 多环境 expected_on / collection skip 无 collected 节点”各加元测试夹具；PR 审批本身属语义面，如实声明无法由仓库内机器验证。
  - 默认不引入 `tests/conftest.py` / 根 `pytest.ini`。

### 3.4 存量测试全量收敛（基于 `01e74c0` 重新采集）

**实现依赖顺序（前置因果，不是分期交付）**：先落地 §3.2 workflow dispatch 与安全参数脚本（不含测试修复）→ 采四环境基线 → 全量归因 → 按类修复 → 门禁/文档/锚点收口。否则无 Windows 环境无法得到真实失败清单。bootstrap 提交尽量小、可独立回滚，triage 文档钉住基线 commit SHA。

1. **采集基线**：先以 bootstrap 分支的 workflow dispatch 采集 `01e74c0` 原树基线（`expected_head_sha=01e74c0` + `baseline_mode=raw`，避免旧树缺少 `.github/scripts` 导致 dispatcher 不存在；或明确由外部现场记录替代并说明差异），再采集 bootstrap 后树基线；在 Windows PowerShell / Git Bash、macOS、Ubuntu 各跑全量（junit + skip-audit/日志 artifact），记录环境（runner 镜像/架构、Python/Node/Git 版本、locale、`core.autocrlf`）、`--collect-only` 节点数、collected/skip/failed/error 数、代表失败节点与错误指纹，落 `research/2026-12-19-windows-full-test-triage.md`（只写节点与指纹，不含业务数据）；解释与外部 225 条的复现/差异；两份 collected 基线写入 `platform_skips.json::baselines` 与 triage。
2. **Windows native Git Bash 隔离（B3 修订）**：
   - `windows-native` job 设置环境变量 `ATLAS_DISABLE_GIT_BASH=1`；**步骤内用 PowerShell 改写 PATH 并写入 `GITHUB_ENV`**：过滤所有含 `Git/bin`、`Git/usr/bin`、`Git/mingw64/bin`、`Git/mingw64/usr/bin`、`WindowsApps` 的条目，**保留原始 `Git/cmd` 目录（`git.exe` 所在处，不复制 `git.exe`，避免破坏相对 DLL/libexec）**；改写后验证 `git --exec-path` 与 `git status` 正常；保留 `SystemRoot`/`System32`/`ProgramFiles` 等系统变量；不改 job 级 `env` 的 PATH（`GITHUB_ENV` 写入时统一用 `PATH` 并验证 PowerShell 下可见）；
   - 能力探针 step **只断言产品函数**：Node `resolveBash('win32', env)`（或带开关的默认调用）返回 null；Python `bash_executable()` 抛 OSError；`where.exe bash` 输出仅作信息记录（System32 WSL relay 可存在，不要求必须不存在，不因其 `--version` 输出失败）；开关生效后任何测试调用 helper 都会失败/跳过；探针失败即 job 失败；
   - 全量执行前先 `python -m pytest tests/ --collect-only -q` 检查 collection error，保存输出 artifact；逐项清点模块顶层 POSIX 副作用（import 期读 `/etc/passwd`、调 bash、建 symlink 等）并修复为平台安全；
   - **bash 依赖测试处置**：实施开始用 grep 全量扫描（`bash`、`install.sh`、`bash_executable`、`duty_signals.sh`、`#!`、无平台条件的 `skipif` 等）生成**逐文件逐节点三态表**（改写 / 平台专属登记 / 纯文档不改）落 triage；已知至少覆盖：
     - 改写为 `sys.executable install.py`：`test_ablation.py`、`test_atlas_verify_playground.py`、`test_orchestrator_rehearsal.py`、`test_e2e_external_holdout.py`、`test_install_selfcheck.py` 集成用例（wrapper 薄性检查保留；该文件副本态守卫登记为 `runtime_guard`，不进入 core 零 skip 闭集）；
     - 平台专属登记（Git Bash/POSIX 轨验证）：`test_duty_signals.py`、`test_playground_task_oracles.py`、`test_promotion_readiness.py` 的 duty_signals 用例、`test_cli_commands.py` 传路径给 bash 的用例、`test_windows_portability.py` POSIX shell 夹具、`install.sh` wrapper 直测用例、`test_guarded_continuation_p2.py` 的 bun/shasum 条件跳过（登记 dependency_missing 或 runtime_guard，逐节点定案）、`test_atlas_check.py` node 不可用条件跳过等；
     - `test_windows_portability.py` / `test_cli_commands.py` 现有 monkeypatch 测试在 `ATLAS_DISABLE_GIT_BASH` 下显式清理环境或补关分支用例；
     - `test_atlas_verify_playground.py` 的 ENV-01 单独按 `duty-review/env-reds.md` 做根因 triage（修绿删行或更新期限），不改写为平台 skip。
3. **按根因修复**：
   - **产品代码缺陷**：修实现并补回归测试；#107 已由 `01e74c0` 修复，纳入回归确认不掉；CROSS-04 审计清单逐项处置（§3.3）。
   - **测试代码缺陷（优先改平台中立）**：
     - 启动子进程统一 `[sys.executable, script]` + 参数列表，不直接执行 `.py`；`install.sh` wrapper 只在 Git Bash job 覆盖；
     - 假 CLI / 假可执行脚本夹具统一跨平台启动形态（解释器参数数组或平台 shim；`impl_review.cli` 保持单路径契约，Windows 用 `.cmd` shim，产品侧必要时 `cmd /c` 包装并由测试覆盖）；
     - 临时文件用 `tmp_path`、空设备用 `os.devnull`；绝对路径夹具用真实平台绝对路径（不用 `/etc/passwd` 充当 Windows 绝对路径）；
     - 测试创建的临时 git 仓显式 `git -c core.autocrlf=false` / `git config core.autocrlf false`，不依赖开发者全局 git 配置；
     - 目录 symlink 改 junction（`mklink /J`）或能力探测后登记 skip；文件 symlink 在无权限环境登记 skip 并给 reason；
     - 读写/子进程显式 `encoding="utf-8"`（CI 已有 `PYTHONUTF8=1`）；字节敏感断言用 `write_bytes` / `newline="\n"`；
     - `tests/run_parallel.py`：`subprocess.run(..., text=True)` 显式 `encoding="utf-8", errors="replace"`；Windows `--workers` 上限（如 `min(4, cpu_count)`）并在 Windows 自测（`tests/test_run_parallel.py` 补 Windows 路径/输出形态），不通过则 Windows 全量先走 `pytest tests/`；**UTF-8 范围口径**：受控子系统（`run_parallel.py`、`test_run_parallel.py`、`atlas_review.py`、`release.py`、`preflight.py`）全部调用点显式 encoding；全仓其余约 375 处 `text=True` 列入 triage 审计清单，Windows 本地入口继续依赖并强制 `PYTHONUTF8=1`，新增/修改代码必须显式 encoding，存量按基线失败驱动清扫（不承诺一次性全改）；验收记录实际覆盖清单与剩余审计项。
   - **环境能力不足**：探测实际能力并给明确诊断；skip 全部登记。
   - **平台专属功能**：限定适用平台，在对应平台强制验证（如 Windows 专属用 `os.name == "nt"` 钉住；`duty_signals.sh` 等源仓 POSIX 开发脚本只在 POSIX/Git Bash 验证并登记）。
4. **纪律**：禁止批量跳过测试、放宽断言或删除断言换绿；禁止把产品路径测试模块整文件标为平台专属；skip 按 §3.3 两层机器校验。

### 3.5 核心业务全流程验证（B4 修订，可执行载体）

- **夹具仓库** `tests/fixtures/cross_platform_core/`：含合法 `product/stack-profile.yaml`、`product/facts/facts.md`（含 AC 表）、`product/e2e/e2e-index.md` 与用例分片、`product/requirements/REQ-001/requirement.md`（**必须位于资产根 `requirements/<slug>/` 下**，仓库根同名 `requirement.md` 会被 `workflow plan` 判为非法落点；也可改为传需求正文）；实现时先用真实 `node bin/atlas.js check --fast` 验证退出 0 再冻结夹具清单。**占位符场景单独断言**：全新 `atlas init` 脚手架 `check --fast` 退出 1（现有 PowerShell smoke 覆盖，跨平台测试同步断言），两者分开。
- **确定性审查 CLI shim**：`tests/fixtures/fake_review_cli.py`（无网络/无 LLM/无浏览器）实现 `review --preview` 输出 `Will review 1`、`review --output ...` 写出合法 coverage/空 comments 报告；环境变量 `FAKE_FAIL_ONCE=1` 配合**仓库外 marker 文件**（如 `tmp_path / fixture-state / fail-once.marker`，绝对路径由 env 传入）让首次调用退出 7、第二次成功。
- **跨平台 shim 形式**：POSIX 写可执行包装脚本（shebang 指向测试进程 `sys.executable`）；Windows 写 `.cmd`，内容用**绝对 Python 路径**与 `%~dp0` 定位 `fake_review_cli.py`（不依赖 `PYTHON_EXE` 等未定义环境变量）；产品 `scripts/atlas_review.py` 通过 `_support/win_compat.executable_argv(cli, args)` 在 win32 + `.cmd`/`.bat` 后缀时显式用 `COMSPEC or cmd.exe /c` 调用并单测；测试在临时仓库的 `product/stack-profile.yaml` 内写入 `impl_review.executor: cli` 与 `impl_review.cli` = 仓外临时目录生成的 shim **绝对路径**（每次测试生成，不把绝对路径录入 golden）；Windows CI 的核心流程必须真实用 `atlas review` 跑 `.cmd` shim 验证。
- **可执行测试文件** `tests/test_cross_platform_smoke.py`（新增后刷新计数锚点）在临时仓库 `tmp_path / "项目 样例"`（中文+空格）执行，夹具文件统一用 `write_bytes`/LF 写入避免 Windows 文本模式 CRLF 污染：
  1. `git init -q`、`git config user.name/email`、`git config core.autocrlf false`，复制夹具、写入含上述绝对 shim 路径的 `product/stack-profile.yaml` 并做初始 commit；
  2. `node bin/atlas.js init --target <repo> --assets-root product --no-skill --no-wiring` 装配 `.atlas/`；`node bin/atlas.js check --fast` 退出 0；
  3. `node bin/atlas.js workflow plan --unit REQ-001 --requirement <repo>/product/requirements/REQ-001/requirement.md`（**在资产根 `requirements/<slug>/` 下**）→ `node bin/atlas.js workflow dispatch --unit REQ-001`；
  4. **未暂存/暂存语义用例**：修改已跟踪文件并 `git add`，再对同文件写入未暂存修改；`node bin/atlas.js workflow verify --unit REQ-001` 期望退出 2 且输出包含 `worktree_dirty`（断言脏工作树被拒，并记入 attempts 一条 cause=`worktree_dirty`）；随后用 `git checkout -- <file>` 恢复工作树到 index，断言 `git diff --quiet`（无 unstaged）且 `git diff --cached --name-only` 仍包含该文件（暂存改动保留，不能误以为已清空）；若需要记录“无未提交改动”则在下一步 `git commit` 或保持暂存状态由 verify 消费；
  5. **干净暂存 + 异常退出恢复**：带 `FAKE_FAIL_ONCE=1` 与仓外 marker 跑 `node bin/atlas.js workflow verify --unit REQ-001`，期望非零、状态未判 PASS 且 attempts 追加失败记录（cause 如 `blocking_critical`/实际实现值；不通过直接 `atlas review` 注入）；去掉 env/清理 marker 后重跑 `workflow verify --unit REQ-001` 成功，按 `product/reviews/*-impl-review-REQ-001/review.json` 唯一命中（或显式 `--out`）断言 PASS；
  6. `node bin/atlas.js workflow finish --unit REQ-001`（任务归档到 `.atlas/tasks/archive/<YYYY-MM>/REQ-001/` 或实际实现归档目录）；
  7. `node bin/atlas.js update --dry-run` 零写盘（断言 `.atlas/VERSION` 与工作树无变化）。
- **状态快照与归一化**：快照写到仓库外的 `tmp_path / "state-snapshot.json"`（不污染工作树）；字段与来源固定：`unit`、`task_status`（从归档后任务记录 `.atlas/tasks/archive/<YYYY-MM>/REQ-001/task.json` 或实际归档路径读取）、`review_conclusion`（唯一 review.json 的 verdict/status）、`verify_status`（verify 退出/结果）、`finish_status`（finish 退出/结果）、`receipt`（读 `.atlas/runs/workflow-receipt.json`；`has_receipt`、`mode`、`files_sorted` 相对 POSIX 路径；无 receipt 时固定 `has_receipt=false, mode="absent", files_sorted=[]`）、`attempts`（按顺序读取归档任务目录下 `attempts.jsonl` 的 **`cmd`/`cause`/`charged`** 字段——实际 `record_attempt()` 写入 `{ts, unit, cmd, cause, charged}`，无 `status`；golden 记录 step4 的 `verify/worktree_dirty`（charged=false）与 step5 注入失败的 `verify/blocking_critical`（charged=true）两条顺序记录，并确认该失败路径不产生额外 `no_review_report`/`finish` 行）；归一化规则：绝对路径转相对 POSIX 路径、剥离时间戳/日期目录/随机 ID/commit SHA/绝对路径、文件权限固定 0644 或忽略、列表排序；输入字节与 `core.autocrlf=false` 固定消除 CRLF/哈希差异；golden `tests/fixtures/cross_platform_core/expected_state.json` 先用真实链路跑通后录制再提交断言；artifact 上传供四环境对照。
- 不启动浏览器、不连网络、不调用 LLM；仅用 Node/Python/Git 本地能力；四环境 CI 都执行该测试。

### 3.6 工作项清单（一次性交付，统一评审与验收）

| 编号 | 工作项 | 关联改动 |
|---|---|---|
| CROSS-01 | 远程回路 bootstrap + 四环境基线与全部失败归因 | `.github/workflows/tests.yml`、`.github/scripts/pytest_dispatch.py`、`tests/test_pytest_dispatch.py`、`tests/ci_smoke.list`、triage 记录 |
| CROSS-02 | 跨平台进程调用与解释器适配（产品调用点三态审计 + 夹具启动方式） | `bin/platform.js` / `_support/win_compat.py` / 夹具 |
| CROSS-03 | 测试夹具治理 + 四轨标签 helper + skip 登记与两层机器校验 | `tests/` 夹具、`tests/platform_skips.json`、`tests/test_platform_skips.py`、`tests/_platform.py`（`ATLAS_TEST_ENV`/`platform_skip` helper） |
| CROSS-04 | 产品 POSIX 调用点修复（含 `install.py:813,1009` / `atlas_review.py:589,601` / `incident.py:116` / `pw_runner.py` / `workflow_finish.py:765` / `validate_testids.py:80` / `e2e_trigger.py:39`；#107 回归确认） | 产品代码与回归测试 |
| CROSS-05 | 四环境核心业务全流程测试、golden 快照与跨系统一致性证据 | `tests/test_cross_platform_smoke.py` + `tests/fixtures/cross_platform_core/` + CI artifact |
| CROSS-06 | CI 全矩阵、发版前全量链路、预检与文档/锚点/ENV-01 收口 | `.github/workflows/tests.yml`、`scripts/release.py`、`tests/test_release_gate.py`、`scripts/preflight.py`、`tests/test_preflight.py`、`shared/gates.md`、docs/map 锚点、golden/装配面、`CHANGELOG.md`、`CONTRIBUTING.md`、`README.md`、`README.en.md`、`duty-review/env-reds.md` |

---

## 4. 备选方案与最强反方

### 4.1 备选与否决

- **备选 1：只做最小远程回路 + 跳过 POSIX 测试**。否决：用户明确要求一次性终态；只跳过不修夹具和适配层，产品缺陷与散落平台判断仍在，macOS 继续无 CI，发版闸仍不覆盖 macOS。
- **备选 2：全量改写为 Node.js**。否决：3,380 条测试本来就是 Python；`RFC-20261103-04` 已否决全量 Node 安装器；换语言不解决 symlink 权限、CRLF/autocrlf、POSIX 路径等 OS 语义，还要重写依赖 Python `ast` 的校验器与测试。
- **备选 3：在 Windows 上追求所有测试（含 POSIX 专属）无条件全绿**。否决：大量用例验证的就是 POSIX 行为（bash、权限位、`/etc` 路径），应限定适用平台并在对应平台强制验证，而不是为了全绿弱化断言；通过 skip 登记与两层校验防滥用。
- **备选 4：本地 Windows VM / 买 Windows 机器**。否决：重、慢、许可与 ARM 差异；GitHub Actions 固定 runner 是现成远程真机。
- **备选 5：用 WSL2 当 Windows 测试环境**。否决：WSL2 是 Linux 用户态，测不到原生 Windows 路径、编码、换行、权限语义；Git Bash 与 PowerShell 两条轨才覆盖真实 Windows 行为。
- **备选 6：先写统一跨平台抽象层再做测试**。否决：评审指出缺少重复点清单/API/迁移边界，容易演变为大重构；改采失败样本驱动的全部最小提取（§3.3）。
- **备选 7：发版闸按 check-run 名等绿**。否决：重名覆盖、push+dispatch 双 run 歧义、无法确认全量步骤真执行；改为 nonce 关联 run id + jobs/artifact 校验（§3.1）。

### 4.2 最强反方与证伪条件

- **最强反方论证**：范围大，可能演变为大重构和长期双平台维护；为了通过可能用 `skipif` 把 Windows 失败“合法化”形成假绿；每 PR 多跑 macOS/Windows 全矩阵会显著拉长 CI 时间与费用；Git Bash 预装的 runner 可能让 native 测试误绿；发版闸 nonce/dispatch 关联本身增加复杂度。
- **证伪条件**（任一出现即判本方案不达预期，需回评审调整）：
  1. 归因后产品正常使用路径（`atlas init/update/check/workflow/*`）在任一平台仍有非 skip 失败；
  2. Windows native / macOS 全量 0 failed 时，实际 skipped 集合与 `platform_skips.json` expected 不等等、出现产品路径测试模块 skip、登记表存在过期/无 reason/无 owner 条目；
  3. 远程 dispatch 无法复现外部现场 225 失败（环境差异未解释），或 `--collect-only` 在 Windows/macOS 仍报 collection error；
  4. 四环境全量单次超过 job 90 分钟 timeout 或 release 等待超过配置超时，或发版前全量 run 无法通过 nonce 关联/artifact 校验；
  5. 新增 workflow 逻辑、macOS job、helper 或锚点更新导致 `tests/test_release_gate.py`、`tests/test_preflight.py`、`tests/test_run_parallel.py`、`tests/test_map_anchors.py`、`tests/test_sync_automation.py`、`tests/test_installer_golden.py` 或本地全量 pytest 红。

---

## 5. 改动面清单

- [ ] `.github/workflows/tests.yml`：新增 `macos` job；`schedule`；`run-name` nonce；`workflow_dispatch` inputs（全字符串/choice，含 `baseline_mode=raw`）与目标 job 条件矩阵；四 job 安装最新稳定版 `npm install --no-save --no-package-lock @playwright/test@latest`（按实装版本号缓存 `PLAYWRIGHT_BROWSERS_PATH`）+ `npx playwright install chromium`，校验 `.bin/playwright`/`@playwright/test/cli.js`，跑 `pw_runner.probe`/`probe_browser` 并断言 `_pw_skip_reason() is None`；条件 Windows/macOS/POSIX dispatch 步骤；**全部 `.github/scripts` 步骤（含 `--validate-inputs`）`if: inputs.baseline_mode != 'raw'`**；normal 模式全量步骤产出 junit+skip-audit+marker 并按 `if: always()` 校验；raw 模式精确命令 `python -m pytest tests/ --collect-only -q > collected.txt` + `python -m pytest tests/ -q --junitxml=junit.xml` 并上传 `baseline-<env>-<sha>` collected/junit/日志 artifact；四 job `fetch-depth: 0` 与 `ATLAS_TEST_ENV`/`ATLAS_DISABLE_GIT_BASH`；固定 runner 标签；artifact 上传（显式 slug + head sha）；`expected_head_sha` 校验要求完整 40 位 SHA。
- [ ] `.github/scripts/pytest_dispatch.py`（新增）：仓库根 `sys.path` 引导、参数白名单/路径规范化与逃逸/nodeid 校验、互斥/空值保护、`--smoke-list` loader、`--run`（加载 skip 审计插件）、`--audit-check`（全量精确对账/子集按 collected 过滤）、失败摘要输出、`baseline_mode=raw` 模式。
- [ ] `.github/scripts/skip_audit_plugin.py`（新增）：`pytest_runtest_logreport` + `pytest_collectreport` 输出规范 nodeid / outcome / wasxfail / skip reason / collection skip 的 `skip-audit.json`，并运行时校验 reason 非空。
- [ ] `tests/ci_smoke.list`（新增，唯一路径）：PR 固定 smoke 清单；冻结前实测 collected 数并记录（上限 <= 400），CI `--collect-only` 校验。
- [ ] `tests/test_pytest_dispatch.py`（新增）：白名单/拒绝项、跨平台引号、路径逃逸、nodeid 不存在、互斥、smoke list 上限；子进程从仓库根启动覆盖。
- [ ] `scripts/release.py`：`REQUIRED_CI_JOBS` 增加 macOS job 名；统一 `run_release_full_ci_and_wait`（nonce + 分页/宽时间窗 run 匹配 + 分页 jobs/artifacts + artifact 内容校验 + 可配置超时 10800s + `expected_head_sha` + CI 成功后远端 tip 复检 + tag 显式指向 head_sha；`cmd_release`/`cmd_publish_only` 共用）；重名/缺失/跳过 job 判 bad；扩展 `github_api` 返回契约（headers/分页）并同步全部现有调用点与测试 mock（`get_github_latest_release`/`create_github_release`/`test_release_gate.py` 的 2-tuple mock），或新增兼容 helper；`github_download_artifact` 处理 302 跨主机剥离 Authorization、410/过期/非 zip 响应；jobs/artifacts 按最新 `run_attempt` 过滤；dispatch run 全绿后按 head_sha 分页枚举约定 workflow 的 `(workflow_path, event)` 最新 run（`tests.yml` push / `deploy.yml` push）并校验 run 级 conclusion + 非空 jobs + jobs any-bad（不再用 check-run name->run 字典跨 run 合并）。
- [ ] `tests/test_release_gate.py`：`REQUIRED_JOBS` 常量与断言同步（四 job）、按名字映射去除 `runs[1]`、补 macOS 缺失/失败/重名/artifact 缺失/内容不符/超时/竞态/分支 tip 变化/分页/Date 头/二进制下载/302 鉴权剥离/410/run_attempt/非 dispatch 空 inputs 的 `--validate-inputs` 用例、Deploy 红与非必需 job 红仍拦（保留 M328 语义）、push run 失败+dispatch 绿、push run in_progress、run failure+0 jobs、startup_failure、同名多 run/最新 run 覆盖旧 bad/Deploy 延迟出现/in-progress 非必需 job、更新源码字符串断言为新 helper 顺序。
- [ ] `scripts/preflight.py` + `tests/test_preflight.py`：`.github/` 与窄集并入 `tests/test_release_gate.py`、`tests/test_pytest_dispatch.py`、`tests/test_platform_skips.py`、`tests/test_cross_platform_smoke.py`；显式映射 `tests/ci_smoke.list`、`tests/platform_skips.json`、`tests/fixtures/platform_collected/<env>.json`、`tests/fixtures/cross_platform_core/*` 到对应测试；`tests/_platform.py` 映射到 `tests/test_platform_skips.py` + 所有引用 `_platform` 的测试（或并入全量选择）；确保 `test_platform_skips.py`/`test_release_gate.py`/`test_pytest_dispatch.py` 进入 `ci_smoke.list` 或 preflight 映射；同步 `test_ledger_and_assembly_narrow_sets` 精确断言与新临时夹具内容。
- [ ] `shared/gates.md`：判分面八缺陷行发版要求 job 描述同步为四个 job；若新增门/改契约行同步 docs/map。
- [ ] `tests/`：A 类夹具修复 + `tests/_platform.py`（`ATLAS_TEST_ENV`/`platform_skip` helper，同步 `tests/run_parallel.py::NON_TEST_ALLOWLIST` 与 `tests/test_run_parallel.py`）+ `tests/fixtures/platform_collected/<env>.json`（四环境 collected fixture，含 `nodes` + `collection_skipped_modules`，生成/刷新说明与 schema 测试）+ `tests/platform_skips.json`（完整分区、`baselines` 含 `triggered_runtime_guards`、entries）+ `tests/test_platform_skips.py`（四环境 fixture 基面校验全部条目、真实仓库分区扫描、skip 形态/collection-skip/产品模块全 skipped 元测试）+ `tests/test_cross_platform_smoke.py` + `tests/fixtures/cross_platform_core/` + `tests/test_atlas_verify_playground.py`（`_pw_skip_reason` 稳定根探测、fixture `node_modules` 目录链接/junction + `e2e.node_modules: node_modules`、probe 断言）。
- [ ] `tests/run_parallel.py` 与 `tests/test_run_parallel.py`、`scripts/atlas_review.py`、`scripts/release.py`、`scripts/preflight.py`：**受控子系统清单内所有** `subprocess.run(..., text=True)` 调用点显式 `encoding="utf-8", errors="replace"`；全仓其余约 375 处列入 triage 审计清单并保持 `PYTHONUTF8=1` 入口依赖，新增/修改代码必须显式 encoding；Windows worker 上限与自测。
- [ ] `bin/platform.js` / `_support/win_compat.py`：`ATLAS_DISABLE_GIT_BASH` 动态开关（含 `IS_GIT_BASH` 按 `env.MSYSTEM` 每次计算）与测试；`executable_argv`（Windows `.cmd`/`.bat` 显式 `cmd.exe /c`，含空格/中文/特殊字符/`COMSPEC` 兜底及 `.cmd`/`.exe` 测试）与测试；`install.py` / `scripts/atlas_review.py` / `_support/incident.py` / `_support/pw_runner.py` / `_support/workflow_finish.py` / `validators/validate_testids.py` / `scripts/e2e_trigger.py`：按 CROSS-02/04 三态审计修复并补断言；同步 `tests/test_installer_golden.py`、装配面/摘要测试、`test_install_selfcheck.py` 与 monkeypatch 兼容。
- [ ] 文档：`README.md` 平台支持表/CI 口径；`README.en.md` 同步同一平台矩阵与 CI 覆盖说明；`CONTRIBUTING.md` 远程测试用法、三平台验收、平台中立与 skip 登记规则（`docs/guide/contributing.md` 保留流水线 RFC 协同内容不改）；`CHANGELOG.md` `[Unreleased]` 记录本批；`docs/guide/changelog.md` 由发版镜像生成，不手改。
- [ ] `duty-review/env-reds.md`：ENV-01 按既有生命周期规则处理（根因 triage 后修绿删行或更新复验期限；规则不允许“转平台专属登记”）。
- [ ] **无条件收口项**（因 CROSS-02/04 必改随包文件）：`shared/global-rules.md` §7 维护者确认；`tests/test_installer_golden.py` 重录（留回退说明）；`tests/test_install_selfcheck.py`（保留 Git Bash/POSIX 下 `install.sh` wrapper 运行时覆盖，不只静态行数检查）；`atlas update --dry-run` 零写盘证据；D156 采纳仓兼容/留出说明；`scripts/ledger_snapshot.py --write`、`tests/refresh_count_anchors.py --write`、`tests/test_map_anchors.py --fix`；`tests/test_canonical_consistency.py` 新增测试函数后的计数/锚点核对；`python3 scripts/atlas_check.py --fast` 后置登记扫描（triage/文档避免未带 `DEF-YYYYMMDD-NN` 的后置措辞，确需后置走 `scripts/atlas_defer.py add`）。
- [ ] `research/2026-12-19-windows-full-test-triage.md`（或 RFC 附录）：四环境基线（`01e74c0` 与 bootstrap 后两份 collected，raw 模式）、环境记录、失败节点与错误指纹、产品 POSIX 审计三态表、bash 依赖逐节点清单、skip 登记基线与完整分区；文中避免未登记后置措辞。

---

## 6. 验收标准与验证

最终态验收（一次性全部满足）：

1. **Windows native**：`python -m pytest tests/ -q` 0 failed / 0 errors；collected 对齐 bootstrap 后基线；`--collect-only` 无 collection error；四 job 安装 `@playwright/test@latest` + Chromium，`.bin/playwright`/`@playwright/test/cli.js` 存在，`_pw_skip_reason() is None` 且 fixture 临时项目（`node_modules` 目录链接/junction + `e2e.node_modules: node_modules`）下 `pw_runner.probe`/`probe_browser` 为真，`test_atlas_verify_playground.py` 不整模块 skipped；实际 skipped 规范 nodeid 集合（`skip-audit.json`，含 collection skip 键/展开）与 `platform_skips.json` 的 `windows-native` fixed expected 精确相等，`runtime_guard` 实际触发须登记、`env_label ∈ expected_on` 且 reason 非空；登记表条目带 kind/reason/owner（`maintainers` 白名单）/triage_ref/按 kind 的未过期 expires；`product_path_modules` 无整模块全 skipped（模块级守卫条件为假时不要求出现）；`core_product_modules` skipped = 0；`ATLAS_DISABLE_GIT_BASH=1` + PATH 清理（保留原 `Git/cmd`，验证 `git --exec-path`/`git status`）下 probe 断言 Node `resolveBash` null / Python `bash_executable` 抛错，测试不依赖 Git Bash。
2. **macOS**：全量 `pytest tests/` 0 failed / 0 errors（ENV-01 按 env-reds 根因 triage 处置；Playwright/Chromium 已装）；实际 skipped 集合与登记表 `macos` expected 精确相等；固定 runner 版本/架构与实测耗时记录。
3. **Ubuntu/POSIX**：全量 `pytest tests/` 绿；`POSIX batch preflight` 绿。
4. **Windows Git Bash**：现有 smoke + PR smoke 清单 + 四轨标签 helper 转换后原本被 `os.name=="nt"` 跳过的 `install.sh`/Git Bash 用例在该轨真实运行并全绿；保留 `install.sh` wrapper 运行时覆盖。
5. **发版闸与全量链路**：`tests/test_release_gate.py` 证明四 job 缺失/失败/跳过/重名/artifact 缺失/内容不符/`expected_head_sha` 不符/竞态/分页/分支 tip 变化/**按 `(workflow_path, event)` 分组取 `tests.yml` push 与 `deploy.yml` push 最新 run 后 run 级 conclusion 非 success / 0 jobs / startup_failure / jobs 任一 bad（含 Deploy）**均会拦；push run 失败+dispatch 绿、push run in_progress 必须等待；`release.py` dispatch 带 nonce 发送全字符串 inputs，按 run 列表宽时间窗分页精确匹配 run，等待超时可配置（默认 10800s）；四 job success 且四个 full-suite artifact 下载校验 marker JSON（`mode=full`、`skip_audit_passed=true`、`collected` 对齐基线、head_sha 匹配、`job`/`env_label` 与 artifact slug 一一对应且四 job 互异）与 junit（tests>0/failures=0/errors=0）；拒绝 selected artifact/audit 未跑/collected 过小；`cmd_release`/`cmd_publish_only` 共用同一路径；`REQUIRED_CI_JOBS` 与 `tests.yml` job `name:` 逐字一致；M328 Deploy 红语义保留；同 `(workflow, event)` 同名多 run 取最新、旧 bad 被最新 run 覆盖语义已测。
6. **远程回路**：`gh workflow run tests.yml --ref <分支> -f windows_pytest="..."` 在 PowerShell / Git Bash 两轨均能运行并产出日志 + junit + skip-audit artifact；参数白名单/路径逃逸/nodeid/互斥/fail-closed 有本地单测；条件矩阵按 §3.1 执行；`tests/test_pytest_dispatch.py` 通过；`tests/ci_smoke.list` collected <= 400 校验通过；`preflight.py`/`test_preflight.py` 映射同步；`baseline_mode=raw` 可采集 `01e74c0` 原树与 bootstrap 后两份基线（raw 不强制 marker/audit，artifact 独立 `baseline-*`）。
7. **skip 机器校验**：静态层 `tests/test_platform_skips.py`（含 skip 形态自测夹具、每环境 collected fixture `tests/fixtures/platform_collected/<env>.json` 基面（含 `collection_skipped_modules`）、任意宿主校验全部四环境 manifest、真实仓库完整分区扫描、collection skip 元测试、registered/triggered runtime_guard 分列）与运行时 `skip-audit.json`（含 collection skip 规范键、动态 reason 非空、runtime_guard env_label 检查）对账在四环境通过（actual == fixed expected ∪ triggered runtime_guard）；无过期/未登记/无 reason skip；产品路径模块无整模块全 skipped（runtime_guard 不豁免，元测试锁定）；core 模块零 skip；`baselines`（collected/实际 skipped 数 `accepted_skips`/`triggered_runtime_guards` 规范集合/`raw_01e74c0_collected`）已记录且可由基线 artifact 重算核对、未被无理由扩大；`accepted_skips` 不与登记条目数或 triage 行数错误等同。
8. **核心业务全流程**：`tests/test_cross_platform_smoke.py` 在四环境通过（中文/空格路径、git 初始化/autocrlf=false、`--unit`/`--requirement <asset-root>/requirements/REQ-001/requirement.md`、同文件暂存后再改触发 `worktree_dirty` 且 `git checkout --` 后 `git diff --quiet`/cached 仍含文件、干净暂存态 `workflow verify` 注入 `FAKE_FAIL_ONCE` 记录 attempts 后重试成功、review 唯一发现/显式 `--out`、`finish` 后从归档读取快照、`update --dry-run` 零写盘）；`state-snapshot.json`（仓外）与 `expected_state.json` 精确相等（含两条 attempts）；占位符 `check --fast` 退出 1 单独断言通过；无网络/LLM（测试自身不启动真实浏览器；Playwright 仅用于产品路径模块探针）。
9. **仓库自检与收口**：本地全量 `pytest tests/` 与 `python3 scripts/atlas_check.py --fast` 绿；`tests/test_map_anchors.py`、`tests/test_canonical_consistency.py`（新增测试函数后的计数/锚点核对）、`tests/test_sync_automation.py`、`tests/test_preflight.py`、`tests/test_installer_golden.py`（无条件重录并留回退说明）绿；docs/map 锚点与 CHANGELOG 镜像一致；ENV-01 按 env-reds 规则处置完毕；后置登记扫描无未登记措辞；随包文件改动按 `shared/global-rules.md` §7 取得维护者确认，补 golden/selfcheck/update dry-run 与采纳仓兼容证据（D156 留出或等价说明）。
10. **留出验证**：本 RFC 不改门/校验器/契约判据；若实施中触及 `validators/` 或 `atlas_check.py` 的 `_gate_preconditions` 新必填前置，按 `RFC-20261204-02` §6 另评 T3；当前不适用。

---

## 7. 风险与边界

- **CI 成本**：macOS/Windows runner 比 Linux 慢，且四个 job 需下载 Playwright/Chromium；PR 只跑固定 smoke 清单（<=400 节点，先实测再冻结），全量仅在 `schedule`/手动/发版前；固定 runner 标签与每 job `timeout-minutes: 90`，实测后按需调整；发版等待超时默认 10800s（90min job + queue_budget + buffer）可配置；浏览器按实装最新稳定版本号做路径缓存。
- **skip 滥用**：取消 8% 比例主判据，改为静态 collected 节点基面 + `skip-audit.json`（含 collection skip）规范 nodeid 精确对账、runtime_guard 分类、登记表 owner 白名单/triage_ref/expires、冻结基线数量、产品路径模块整模块全跳过禁止、core 模块零 skip、证伪条件共同约束；PR 审批本身属语义面，如实声明无法由仓库内机器验证。
- **跨平台层过度设计**：G3 已收缩为失败驱动的全部最小提取；每个新 helper 必须有真实调用点与测试；禁止为抽象而抽象。
- **本地未提交改动的反馈**：远程 dispatch 依赖推送远端分支；Windows 平台分支逻辑仍优先用 monkeypatch 单测在 macOS 覆盖（现有 `test_windows_portability.py` 做法）；bootstrap 需先让默认分支可见才能采集基线，基线记录区分 `01e74c0` 原树与 bootstrap 后树两份 collected。
- **发版链路复杂度**：nonce 关联与 artifact 校验增加实现量，但消除 check-run 重名与 push/dispatch 双 run 歧义；所有等待逻辑用本地 mock 单测证明。
- **既有约束**：保持 `tests.yml` job `name:` 与 `REQUIRED_CI_JOBS` 集合严格相等；保持 `install.sh` 薄 wrapper；保持 `NON_TEST_ALLOWLIST` 闭集守卫；不手改 `docs/guide/changelog.md`。
