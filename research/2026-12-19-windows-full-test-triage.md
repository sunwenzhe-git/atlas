# 三平台全量基线分诊与跨平台兼容治理记录（2026-12-19）

关联提案：`proposals/RFC-20261219-01-three-platform-compatibility-governance.md`
基线采集模式：`baseline_mode=raw`（裸 `python -m pytest tests/ --collect-only -q` 与 `python -m pytest tests/ -q --junitxml=junit.xml`）

## 1. 四环境 Raw 基线总账

| 基线目标 | CI Run ID | 运行 URL | 环境 (`ATLAS_TEST_ENV`) | Collected | Tests | Failures | Errors | Skipped | 耗时 (s) |
|---|---|---|---|---:|---:|---:|---:|---:|---:|
| `01e74c0` (PR #108 原树) | `50483828816` | https://github.com/sunwenzhe-git/atlas/actions/runs/50483828816 | `ubuntu-posix` | 3405 | 3419 | 1 | 0 | 14 | 254.7 |
| `01e74c0` (PR #108 原树) | `50483828816` | https://github.com/sunwenzhe-git/atlas/actions/runs/50483828816 | `macos` | 3405 | 3419 | 0 | 0 | 14 | 767.1 |
| `01e74c0` (PR #108 原树) | `50483828816` | https://github.com/sunwenzhe-git/atlas/actions/runs/50483828816 | `windows-git-bash` | 3405 | 3419 | 174 | 0 | 26 | 1217.9 |
| `01e74c0` (PR #108 原树) | `50483828816` | https://github.com/sunwenzhe-git/atlas/actions/runs/50483828816 | `windows-native` | 3405 | 3419 | 188 | 0 | 26 | 1530.8 |
| `f956597` (`tmp/three-platform-bootstrap`) | `50483835250` | https://github.com/sunwenzhe-git/atlas/actions/runs/50483835250 | `ubuntu-posix` | 3431 | 3445 | 1 | 0 | 12 | 479.8 |
| `f956597` (`tmp/three-platform-bootstrap`) | `50483835250` | https://github.com/sunwenzhe-git/atlas/actions/runs/50483835250 | `macos` | 3431 | 3445 | 0 | 0 | 12 | 763.1 |
| `f956597` (`tmp/three-platform-bootstrap`) | `50483835250` | https://github.com/sunwenzhe-git/atlas/actions/runs/50483835250 | `windows-git-bash` | 3431 | 3445 | 174 | 2 | 24 | 1034.7 |
| `f956597` (`tmp/three-platform-bootstrap`) | `50483835250` | https://github.com/sunwenzhe-git/atlas/actions/runs/50483835250 | `windows-native` | 3431 | 3445 | 188 | 2 | 24 | 1510.9 |

注：`collected=3405`/`3431` 来自 `--collect-only -q` 实际叶子节点，junit `<testsuite tests="...">` 因 `unittest.subTest` 展开为 `3419`/`3445`。

### 与外部约 225 条失败口径差异说明

- `01e74c0` 在 GitHub `windows-2022` runner 上的实测失败为 `windows-native` **188 条**、`windows-git-bash` **174 条**（差异 14 条全数来自 `tests/test_ablation.py` 的 POSIX `sh -c` baseline smoke）。
- 外部本地 Windows 此前测得的约 **225 条** 差异约 37 条，根因为：
  1. PR #108（`01e74c0`）已修掉首批 `win_compat` 锁/命令行/安装器编码问题；
  2. GitHub `windows-2022` runner 默认启用了文件权限与最新工具链（含 Git for Windows 与符号链接能力），而无管理员/无开发者模式的本地 Windows 会额外触发 symlink / 路径 / `node_modules` Playwright 不可用问题；
  3. bootstrap 后树（`f956597`）新增 `test_atlas_verify_playground.py` 的 Windows `@playwright/test@latest` 激活，因此从原树「skipped（2 条）」暴露为 fixture 调 `bash install.sh` 触发 WSL stub 的「setup error（2 条）」。
- Ubuntu `01e74c0` 与 `boot` 的 1 条失败同为 `tests/test_backflow.py::test_drift_check_detects_write`：同 ext4 mtime tick 内把 `"v1\n"` 覆写为同长度 `"v2\n"`，导致仅比较 `(st_mtime_ns, st_size)` 的 `_stat_of` 漏检。

### 冻结基线（最终全绿树，2026-12-19 收口）

- 冻结 commit：`0a9780966a05522e3e809c190647ab9502dfa1e7`（`tmp/three-platform-bootstrap`），最终四轨全量 run `50500814109`（https://github.com/sunwenzhe-git/atlas/actions/runs/50500814109），4/4 job success。
- 四环境实测（`mode=full`、`skip_audit_passed=true`，collected 均为 3455）：

| 环境 | passed | failed | errors | skipped（= `accepted_skips`） | fixed 展开 | triggered runtime_guard |
|---|---:|---:|---:|---:|---:|---:|
| `ubuntu-posix` | 3442 | 0 | 0 | 13 | 5 | 8 |
| `macos` | 3442 | 0 | 0 | 13 | 5 | 8 |
| `windows-git-bash` | 3428 | 0 | 0 | 27 | 17 | 10 |
| `windows-native` | 3423 | 0 | 0 | 32 | 22 | 10 |

- 与 `f956597` 基线的差异：Windows 两轨各新增 2 个 `tests/test_guarded_continuation.py` 的 p1 只读 git 包装器用例实际触发（`test_p1_readonly_git_closure_covers_progress_index_judgment`、`test_progress_falls_back_to_path_level_when_show_is_not_allowlisted`）——Windows 无 `shasum` 且不能以 PATH 包装器拦截 git 调用，属 `runtime_guard` 登记面，`accepted_skips` 由 25→27、30→32。
- `tests/fixtures/platform_collected/<env>.json` 四份与最终 artifact 的 `collected_nodes` 逐节点相等（3455，无 collection skip），未随本批改动。
- 残余失败清零的根因与修法见 §2 与 §7。

## 2. Windows 失败按文件与根因全量分类

| 测试模块 | `01e74c0` GB | `01e74c0` Native | `boot` GB | `boot` Native | 根因大类 | 归属与治理方案 |
|---|---:|---:|---:|---:|---|---|
| `tests/test_bug_backflow.py` | 33 | 33 | 33 | 33 | Git CRLF (`core.autocrlf=true`) + 字节哈希对比 | 夹具临时仓禁 `core.autocrlf=false` + 文本/CRLF 安全清理 |
| `tests/test_playground_task_oracles.py` | 17 | 17 | 17 | 17 | 测试夹具 `bash -lc "python3 ..."` 撞 WSL stub | 改为直接 `[sys.executable, "-c", ...]`，跨四环境直接运行 |
| `tests/test_ablation.py` | 0 | 14 | 0 | 14 | 测试默认 smoke 命令传 POSIX `sh -c ...` | 测试夹具改用跨平台 `[sys.executable, "-c", ...]` 命令串 |
| `tests/test_atlas_check.py` | 11 | 11 | 11 | 11 | 测试假 Playwright 二进制未放 `.cmd` / 节点路径假设 | 夹具补 Windows `.cmd` 桩，保留产品 `pw_runner` Windows 真实入口契约 |
| `tests/test_atlas_review.py` | 11 | 11 | 11 | 11 | Fake CLI 仅写 `.py` (`WinError 193`) 且产品缺 `.cmd`/`.bat` 包装 | 产品 `_support/win_compat.py::executable_argv` + `atlas_review.py` 包装 `COMSPEC /c`；测试写 `.cmd` shim |
| `tests/test_fact_writeback.py` | 11 | 11 | 11 | 11 | Git 临时仓 `core.autocrlf` 导致工作树 ≠ HEAD blob | 产品/夹具临时仓固定 `core.autocrlf=false`，LF 写入 |
| `tests/test_gen_e2e_scripts.py` | 9 | 9 | 9 | 9 | Fake Python/teardown 脚本使用 `.sh` (`UNKNOWN`) | 夹具改用 `.cmd` shim + `join_command` |
| `tests/test_backend_abi_v2.py` | 8 | 8 | 8 | 8 | `/etc/passwd` 在 Windows 非 `Path.is_absolute()` + 路径 `\` 分隔 | 产品 `_support/backend_abi_v2.py` 用 `posixpath.isabs` + `.as_posix()`；夹具统一 POSIX 相对路径 |
| `tests/test_facts_migration.py` | 6 | 6 | 6 | 6 | 产品输出未用 `.as_posix()` 导致预览/json/crosswalk 含 `\` | 产品 `scripts/atlas_facts_migrate.py` 统一输出与匹配 POSIX `/` 路径 |
| `tests/test_validate_bug_ledger.py` | 5 | 5 | 5 | 5 | 产品诊断路径输出未 `.as_posix()`（外加 12 个 `subTest`） | 产品 `validators/validate_bug_ledger.py` 报告相对路径统一 `.as_posix()` |
| `tests/test_atlas_solution.py` | 4 | 4 | 4 | 4 | 产品诊断路径分隔符 / CRLF 行尾保留逻辑 / `.git/objects` 只读删除 | 产品 `_support/solution.py` 相对路径 POSIX 化与 CRLF 保留；测试 `.git` 安全删除 |
| `tests/test_recall_wiring.py` | 4 | 4 | 4 | 4 | 临时 git 仓 `core.autocrlf` 与路径 `/` 归一化 | 临时 git 仓禁 `autocrlf` + `_support/impact_reconcile.py` 路径归一化 |
| `tests/test_solution_e2e_view.py` | 4 | 4 | 4 | 4 | `.git/objects` 只读文件 `WinError 5` + `join_command` 引号格式差异 | 夹具安全清理只读 `.git`；产品与断言对齐 `split_command` 还原真实 argv |
| `tests/test_atlas_workflow.py` | 3 | 3 | 3 | 3 | 暂存摘要 CRLF 漂移 + 歧义路径诊断 `\` 分隔符 | 夹具禁 `autocrlf` + `_support/workflow_plan.py` 相对路径 `.as_posix()` |
| `tests/test_duty_signals.py` | 3 | 3 | 3 | 3 | 直接调用 `"bash"` 撞 Windows System32 WSL stub | 使用 `_support.win_compat.bash_executable()`；`windows-native` 标 `platform_skip`（`windows-git-bash` 必跑） |
| `tests/test_e2e_external_holdout.py` | 3 | 3 | 3 | 3 | 夹具调 `"bash install.sh"` 撞 WSL stub | 改为 `[sys.executable, str(PKG_ROOT / "install.py"), ...]` |
| `tests/test_assembly_surface.py` | 2 | 2 | 2 | 2 | `npm` 无 `.cmd` 包装 (`WinError 2`) + manifest 摘要 CRLF 字节差 | `npm` 经 `executable_argv` / `shutil.which("npm")`；摘要/文件写入固定 LF |
| `tests/test_backflow.py` | 2 | 2 | 2 | 2 | `_stat_of` 同 tick 漏检 + NTFS 无 POSIX 可执行位 | 产品 `scripts/backflow.py::_stat_of` 引入内容 sha256；POSIX `S_IXUSR` 断言拆出并在 Windows 登记 `platform_exclusive` |
| `tests/test_e2e_auth_preflight.py` | 2 | 2 | 2 | 2 | Windows `TemporaryDirectory` 清理仍占用句柄 / 锁文件 (`WinError 32`) | 产品 `_support/auth_state.py` 关闭临时文件与锁句柄后再删除/替换 |
| `tests/test_e2e_console.py` | 2 | 2 | 2 | 2 | 日志路径 `\` vs `/` + Windows 8.3 短路径 `RUNNER~1` 大小写差异 | 路径比较统一 `.resolve()` + 规范化 `.as_posix()` |
| `tests/test_guarded_continuation.py` | 2 | 2 | 2 | 2 | 假执行器/锁或 bash 路径未生成 `frozen/gc.log` | 排查并修复测试假执行器脚本为 `.cmd` / 跨平台写入 |
| `tests/test_orchestrator_rehearsal.py` | 2 | 2 | 2 | 2 | 夹具调 `"bash install.sh"` 撞 WSL stub | 改为 `[sys.executable, str(PKG_ROOT / "install.py"), ...]` |
| `tests/test_tools.py` | 2 | 2 | 2 | 2 | `_support\case_id.py` 反斜杠 + `mutation_proof` 换行/字节检查 | `Path.as_posix()` 统一相对路径；`mutation_proof` LF 字节写入 |
| `tests/test_workflow_context.py` | 2 | 2 | 2 | 2 | `scripts/atlas_workflow.py` 未配置 UTF-8 流导致 cp1252 `UnicodeEncodeError` | 产品加 stdout/stderr UTF-8 `reconfigure`；子进程显式 `encoding="utf-8"` |
| `tests/test_workflow_receipt.py` | 2 | 2 | 2 | 2 | `.adapter-out/topology.json` CRLF / 路径哈希与重建 tree 冲突 | 产品 `_support/workflow_receipt.py` / `runtime_topology.py` 规范化路径与 LF JSON |
| `tests/test_adapter_api.py` | 1 | 1 | 1 | 1 | Windows 默认文本换行符使 `at_limit.go` 字节数超阈值 | 测试夹具显式 `newline="\n"` 或二进制写 `\n` |
| `tests/test_atlas_ledger.py` | 1 | 1 | 1 | 1 | Windows 并发追加 `198/200` 丢行（文件锁与 EOF seek 竞争） | 产品 `_support/win_compat.py` 与 `scripts/atlas_ledger.py` 锁前开句柄、锁内 seek 末尾并 `flush`+`fsync` |
| `tests/test_backend_exec_v2.py` | 1 | 1 | 1 | 1 | `/tmp/exec.ndjson` 在 Windows 未识别为绝对路径 | 产品 `_support/backend_exec_v2.py` 补 POSIX/NT 双绝对路径识别 |
| `tests/test_blind_arms.py` | 1 | 1 | 1 | 1 | NTFS 无 POSIX `0o600` 权限位（返回 `0o666`） | POSIX 权限位校验拆出并在 Windows 登记 `platform_exclusive` |
| `tests/test_day0_ux.py` | 1 | 1 | 1 | 1 | 只读命令判定未按 Windows 路径/命令格式切分 | 产品 `scripts/atlas_check.py` / `_support/day0_ux.py` 使用 `split_command` 并识别 Windows 可执行路径头 |
| `tests/test_deferred_ledger.py` | 1 | 1 | 1 | 1 | `/abs/...` 在 Windows 未判为绝对路径 | 产品 `validators/validate_deferred_ledger.py`（或 schema 检查）补 POSIX `/` 绝对路径判定 |
| `tests/test_docs_governance.py` | 1 | 1 | 1 | 1 | `--no-impact` 客观证据路径分隔符 `\` vs `/` 匹配失败 | 产品 `_support/docs_governance.py` 路径规范化 `.as_posix()` |
| `tests/test_legacy_migration.py` | 1 | 1 | 1 | 1 | `bin/atlas.js` 在 PATH 找到 Python 3.15 无 `pytest` | 测试传入 `ATLAS_PYTHON=sys.executable`（与运行期相同环境） |
| `tests/test_promotion_readiness.py` | 1 | 1 | 1 | 1 | 直接调 `"bash"` 运行 `scripts/duty_signals.sh` 撞 WSL stub | 用 `bash_executable()` 并在 `windows-native` 标 `platform_skip` |
| `tests/test_review_scope.py` | 1 | 1 | 1 | 1 | `/etc/passwd` 在 Windows 报成「路径逃逸」而非「绝对路径」 | 产品 `_support/review_scope_core.py` 先判 POSIX/NT 绝对路径再判逃逸 |
| `tests/test_runtime_topology.py` | 1 | 1 | 1 | 1 | 测试 hook 判断 `".atlas/spec/structure/global" in str(path)` 撞 `\` | 测试改为 `".atlas/spec/structure/global" in path.as_posix()` |
| `tests/test_solution_definition_contract.py` | 1 | 1 | 1 | 1 | `_support/solution_task.py::_pointer` 生成 `..\product\...` 反斜杠指针 | 产品指针写入统一 `.as_posix()` |
| `tests/test_solution_task.py` | 1 | 1 | 1 | 1 | `python -I` 忽略 `PYTHONUTF8=1` 导致 `charmap` 报错 | 产品 `scripts/atlas_solution_task.py` / CLI 入口启动时 `reconfigure(encoding="utf-8", errors="replace")` |
| `tests/test_atlas_verify_playground.py` | 0 | 0 | 2 | 2 | `boot` 启用 Playwright 后 setup 调 `"bash install.sh"` 撞 WSL stub | setup 改用 `[sys.executable, str(PKG_ROOT / "install.py"), ...]`，四环境全跑 |

## 3. CROSS-04 产品 POSIX 调用点三态审计表

| 调用点 | 原写法 | 审计处置 | 说明 |
|---|---|---|---|
| `install.py:813` | `run(f"python3 {wiring_dir}/apply-wiring.py ...")` | **改写** | 改为 `join_command([sys.executable, ...])` |
| `install.py:1009` | `say("诊断：python3 ...")` | **改写** | 改为 `join_command([sys.executable, ...])` |
| `_support/incident.py:116` | `f"python3 {shlex.quote(...)} --root ..."` | **改写** | 改为 `join_command([sys.executable, str(cli), "--root", str(root)])` |
| `_support/workflow_finish.py:765` | `"python3 .atlas/scripts/refresh_structure.py --root . --chain"` | **改写** | 改为 `join_command([sys.executable, ".atlas/scripts/refresh_structure.py", ...])` |
| `validators/validate_testids.py:80` | `"python3 .atlas/scripts/atlas_check.py --fast"` | **改写** | 改为 `join_command([sys.executable, ..., "--fast"])` |
| `validators/validate_e2e_index.py:57` | `"python3 .atlas/scripts/atlas_check.py --fast"` | **改写** | 改为 `join_command([sys.executable, ..., "--fast"])` |
| `scripts/e2e_trigger.py:39` | `"python3 .atlas/scripts/e2e_console.py --root ."` | **改写** | 改为 `join_command([sys.executable, ".atlas/scripts/e2e_console.py", "--root", "."])` |
| `scripts/atlas_review.py:142,589,601` | `_run` 直接传 argv；`check_cmd`/`fix_cmd` `shell=True` | **改写 + 平台专属契约** | `_run` 经 `executable_argv` / `subprocess_target` 显式支持 `.cmd`/`.bat` 并带 UTF-8 解码；`check_cmd`/`fix_cmd` 保留为「平台 shell 字符串」契约并写入 `shared/stack-profile.md` |
| `install.sh` / `scripts/duty_signals.sh` | POSIX shell 脚本 | **平台专属登记** | `install.sh` 保留薄 wrapper（`windows-git-bash` / `ubuntu-posix` / `macos` 可跑）；`duty_signals.sh` 为 POSIX/Git Bash 脚本 |
| `bin/platform.js` / `_support/win_compat.py` | 常量 `IS_GIT_BASH` / 无禁用开关 | **改写** | 新增 `ATLAS_DISABLE_GIT_BASH=1` 动态禁用开关（仅 win32 生效）；`win_compat.py` 新增 `executable_argv` |
| `scripts/atlas_workflow.py` 等 CLI 入口 | 缺 stdout/stderr UTF-8 重配置 | **改写** | 增加 UTF-8 `reconfigure(encoding="utf-8", errors="replace")` 防 `python -I` / cp1252 崩 |
| 各脚本头与 docstring 示例 `python3 ...` | 文档注释与 help 文本 | **纯文档不改** | 纯用法说明，不影响运行期 |

## 4. `text=True` UTF-8 编码审计摘要

- 静态 AST 扫 `scripts/`、`_support/`、`validators/`、`patches/`、`tests/` 共检出 **447 处** `text=True` 调用，其中 **396 处** 未显式传 `encoding=`（`scripts/` 39、`_support/` 37、`validators/` 1、`tests/` 319）。
- 产品关键子进程链路（`scripts/release.py`、`scripts/preflight.py`、`scripts/atlas_review.py`、`scripts/atlas_workflow.py`、`tests/run_parallel.py`）与 CLI stdout/stderr 均统一显式使用 `encoding="utf-8", errors="replace"`，消除 `python -I` 或 Windows cp1252/cp936 解码崩溃。

## 5. 测试条件与 Skip 清单锚点（供 `tests/platform_skips.json` 回引）

<a id="skip-posix-exclusive"></a>
- **POSIX 独占语义（Windows 双轨 `platform_exclusive`）**：
  - `tests/test_cli_commands.py`：POSIX 全局 prefix 布局与 `chmod`/non-root 权限语义、`versioned python` 回退、系统无 Git Bash 的 `resolve_bash` 兜底等。
  - `tests/test_windows_portability.py`：`test_posix_argv_split_matches_shlex`、POSIX `/bin/false` 探针、`test_probe_replaces_invalid_utf8`、`test_installer_auto_probe_*`（POSIX shell fixture）。
  - `tests/test_backflow.py`：`test_apply_copies_and_preserves_exec_bit` 中 `S_IXUSR` 校验拆分为独立 POSIX 测试。
  - `tests/test_blind_arms.py`：`0o600` POSIX 文件模式位校验拆分为独立 POSIX 测试。

<a id="skip-git-bash-only"></a>
- **Windows Git Bash 独占或 Native 跳过（仅 `windows-native` 触发）**：
  - `tests/test_windows_portability.py::test_installer_probes_real_python`：`install.sh` 薄 wrapper 实测在 `ubuntu-posix`、`macos` 与 `windows-git-bash` 三轨执行，仅 `windows-native` 跳过。
  - `tests/test_duty_signals.py` 与 `tests/test_promotion_readiness.py` 的 `duty_signals.sh` 执行用例：使用 `bash_executable()`，在 `ubuntu-posix`、`macos` 与 `windows-git-bash` 三轨执行，仅 `windows-native` 跳过。

<a id="skip-win-exclusive"></a>
- **Windows 独占语义（`ubuntu-posix` + `macos` `platform_exclusive`）**：
  - `tests/test_windows_portability.py`：`test_windows_blocking_lock_waits_past_crt_limit`、`test_windows_cmd_shim_executes_without_shell`、`test_windows_cmd_shim_special_chars_and_comspec`、`test_windows_argv_split_preserves_paths_and_quotes`、`test_pw_runner_windows_cli_js_and_spaces`。

<a id="skip-capability-bun"></a>
- **可选宿主能力缺失（`capability_missing`）**：
  - `tests/test_apply_wiring.py`、`tests/test_guarded_continuation.py`、`tests/test_guarded_continuation_p2.py`：缺少 `bun` 时跳过扩展执行级用例。

<a id="skip-capability-ablation-host"></a>
- **外部宿主矩阵参数（`capability_missing`）**：
  - `tests/test_ablation_guard_corpus.py::test_corpus_runs_against_host`：未设置 `ATLAS_CORPUS_HOST` 时跳过外部宿主矩阵。

<a id="skip-capability-tag"></a>
- **发布 Tag 上下文能力（`capability_missing`）**：
  - `tests/test_release_gate.py::test_seal_upstream_bind_constant_matches_first_d_tag`、`test_prd_schema_constant_matches_release_tag`：仅发布 tag CI 环境触发（`GITHUB_REF_TYPE != tag` 时跳过）。

<a id="skip-runtime-guard"></a>
- **运行时环境守卫（`runtime_guard`，`expected_on` 固定四环境全集）**：
  - `tests/test_cli_commands.py` 模块守卫（缺 `node`）、`tests/test_day0_ux.py`（缺 `node`）、`tests/test_orchestrator_rehearsal.py`（缺 `install.py`/副本态）、`tests/test_duty_bug_families.py`（缺 `duty-review/families.py`）、`tests/test_atlas_verify_playground.py`（缺 Playwright 依赖或固化资产）、`tests/test_atlas_check.py` / `tests/test_gen_e2e_scripts.py` / `tests/test_map_anchors.py`（缺 `node`）、`tests/test_nested_repo_gitlink_guard.py` / `tests/test_e2e_console.py`（缺 `git` 或非子仓父树）、`tests/test_deferred_ledger.py`（到期/临期运行时条件）、以及各模块在「无 `install.py` / `install.sh` / `docs/map` 的已装配采纳仓副本态」下的自保跳过。

<a id="skip-playground"></a>
- **Playwright 真跑回归（`tests/test_atlas_verify_playground.py`）**：
  - 四个 CI job 均预装 `@playwright/test@latest` 与 Chromium 浏览器，并硬断言 `_pw_skip_reason() is None`；bootstrap 后确认在四环境均直接运行，不再无条件跳过。

## 6. 模块互斥分区总表（`tests/platform_skips.json` 对账源）

- **核心产品冒烟模块（`core_product_modules`，四环境零跳过）**：
  - `tests/test_cross_platform_smoke.py`
- **产品路径模块（`product_path_modules`，严禁全模块跳过）**：
  - `tests/test_atlas_check.py`、`tests/test_atlas_check_e2e_skip.py`、`tests/test_atlas_ledger.py`、`tests/test_atlas_report.py`、`tests/test_atlas_review.py`、`tests/test_atlas_solution.py`、`tests/test_atlas_trace.py`、`tests/test_atlas_verify.py`、`tests/test_atlas_verify_playground.py`、`tests/test_atlas_workflow.py`、`tests/test_backflow.py`、`tests/test_bug_backflow.py`、`tests/test_bug_workflow_integration.py`、`tests/test_cli_commands.py`、`tests/test_cli_review_convert.py`、`tests/test_cross_platform_smoke.py`、`tests/test_day0_ux.py`、`tests/test_e2e_auth_preflight.py`、`tests/test_e2e_console.py`、`tests/test_e2e_console_solution.py`、`tests/test_e2e_external_holdout.py`、`tests/test_e2e_hidden_absent.py`、`tests/test_e2e_trigger.py`、`tests/test_fact_writeback.py`、`tests/test_facts_migration.py`、`tests/test_gen_e2e_scripts.py`、`tests/test_gen_layout_spec.py`、`tests/test_guarded_continuation.py`、`tests/test_guarded_continuation_p2.py`、`tests/test_impact_reconcile.py`、`tests/test_impact_report.py`、`tests/test_incident.py`、`tests/test_install_profile.py`、`tests/test_install_selfcheck.py`、`tests/test_legacy_migration.py`、`tests/test_orchestrator_rehearsal.py`、`tests/test_project_wiring.py`、`tests/test_recall_wiring.py`、`tests/test_refresh_facts.py`、`tests/test_review_closure.py`、`tests/test_review_scope.py`、`tests/test_runtime_topology.py`、`tests/test_solution_e2e.py`、`tests/test_solution_e2e_cli.py`、`tests/test_solution_e2e_console.py`、`tests/test_solution_e2e_validators.py`、`tests/test_solution_e2e_view.py`、`tests/test_solution_guards.py`、`tests/test_solution_task.py`、`tests/test_structure_validator.py`、`tests/test_validators.py`、`tests/test_windows_portability.py`、`tests/test_workflow_context.py`、`tests/test_workflow_progress.py`、`tests/test_workflow_receipt.py`、`tests/test_workflow_state_matrix.py`、`tests/test_write_claim.py`、`tests/test_adopt_static.py`、`tests/test_apply_wiring.py`、`tests/test_deferred_ledger.py`、`tests/test_docs_governance.py`
- **非产品 / 源仓工程门禁模块（`non_product_modules`）**：
  - `tests/test_ablate_all.py`、`tests/test_ablation.py`、`tests/test_ablation_guard_corpus.py`、`tests/test_ac_adapters.py`、`tests/test_ac_crosswalk.py`、`tests/test_adapter_api.py`、`tests/test_adapter_models.py`、`tests/test_adapter_routes.py`、`tests/test_apply_record.py`、`tests/test_assembly_surface.py`、`tests/test_atlas_eval.py`、`tests/test_backend_abi_v2.py`、`tests/test_backend_exec_v2.py`、`tests/test_backfill_contract.py`、`tests/test_blind_arms.py`、`tests/test_bug_record_schema.py`、`tests/test_canonical_consistency.py`、`tests/test_closeout_derive.py`、`tests/test_copy_drift.py`、`tests/test_coverage_dim_prompt_anchors.py`、`tests/test_decision_record_check.py`、`tests/test_duty_bug_families.py`、`tests/test_duty_signals.py`、`tests/test_frontend_reuse_patch.py`、`tests/test_gate_payload_policy.py`、`tests/test_gate_registry.py`、`tests/test_gen_fixture_schemas.py`、`tests/test_governance_calibration.py`、`tests/test_governance_contracts.py`、`tests/test_governance_wiring.py`、`tests/test_graph_backend.py`、`tests/test_installer_golden.py`、`tests/test_layout.py`、`tests/test_ledger_snapshot.py`、`tests/test_line_anchor.py`、`tests/test_map_anchors.py`、`tests/test_nested_repo_gitlink_guard.py`、`tests/test_no_framework_names.py`、`tests/test_path_at_single_source.py`、`tests/test_platform_skips.py`、`tests/test_playground_task_oracles.py`、`tests/test_prd_contract_ac.py`、`tests/test_prd_schema.py`、`tests/test_preflight.py`、`tests/test_promotion_readiness.py`、`tests/test_proposal_protocol.py`、`tests/test_pytest_dispatch.py`、`tests/test_recall_campaign.py`、`tests/test_recall_report.py`、`tests/test_release_gate.py`、`tests/test_repo_surface.py`、`tests/test_review_report.py`、`tests/test_run_parallel.py`、`tests/test_run_workspace.py`、`tests/test_semantic_contracts.py`、`tests/test_shared_kernel.py`、`tests/test_skill_apply.py`、`tests/test_skill_atlas_ablate.py`、`tests/test_skill_e2e.py`、`tests/test_skill_frontmatter.py`、`tests/test_skill_onegate.py`、`tests/test_solution_definition_contract.py`、`tests/test_solution_history_prefix.py`、`tests/test_solution_versions.py`、`tests/test_stack_profile_graph.py`、`tests/test_suite_hygiene.py`、`tests/test_sync_automation.py`、`tests/test_task_acceptance_backfill.py`、`tests/test_task_card.py`、`tests/test_text_surface_usage.py`、`tests/test_tools.py`、`tests/test_validate_adr.py`、`tests/test_validate_bug_ledger.py`、`tests/test_validate_increment_lineage.py`、`tests/test_validate_walkthrough.py`、`tests/test_version_fallback.py`
- **收集基面 fixture 刷新方式（`tests/fixtures/platform_collected/<env>.json`）**：
  - Schema：`{"env": "<env_label>", "source_commit": "<sha>", "nodes": [...], "collection_skipped_modules": [{"module": "...", "reason": "..."}]}`；
  - 从远程全量 CI artifact 的 `collected.txt` / `skip-audit.json` 或四环境本地 `python3 -m pytest tests/ --collect-only -q -p no:cacheprovider` 刷新四份 JSON，并同步更新 `tests/platform_skips.json::baselines`。

## 7. 残余失败清零（bootstrap 后树，2026-12-19 第二批）

第一批（§2）修完后，`0374190` 上仍有 44 条 Windows 失败与 2 条四环境共有红。按根因逐条清零：

| 测试节点 | 平台 | 失败形态 | 根因 | 修法 |
|---|---|---|---|---|
| `test_no_framework_names.py::test_shared_rings_templates_patches_have_no_framework_names` | 四环境 | `shared/gates.md:150 含 'junit'` | 契约文本引入被禁框架名 | `shared/gates.md` 该行改「测试统计无错」表述 |
| `test_validators.py::test_testids_fail_detail_includes_repair_hint` | 四环境 | 断言 `复跑: python3` 与实际 `sys.executable` 不符 | 产品已改为跨平台解释器，断言未跟改 | 断言改为 `复跑:` + `scripts/atlas_check.py --fast` |
| `test_atlas_check.py::test_review_input_manifest_uses_stack_profile_cases_dir_override` | Windows | `NotImplementedError: Non-relative patterns are unsupported` | Windows `Path('/tmp/...').is_absolute()` 为 False ⇒ 走 `root.glob` 分支 | 新增 `_is_abs_pattern()` 同时识别 POSIX `/` 与 `C:\` 形态 |
| `test_atlas_check.py::test_ablation_gate_healthy_active_is_ok` / `test_ablation_gate_expired_warns` | Windows | 门回 `触达文件被第三人改动` | 夹具把 `mode` 硬写 `"0o644"`，Windows 实际权限位不同 | 夹具按真实文件 `st_mode & 0o777` 取值 |
| `test_bug_backflow.py::test_run_bootstraps_*` | Windows | `product\requirements\...` ≠ `product/requirements/...` | `str(Path.relative_to())` 在 Windows 产反斜杠 | `scripts/atlas_bug.py` 四处输出改 `.as_posix()` |
| `test_e2e_auth_preflight.py::test_write_state_is_private_and_meta_only_has_hashes` | Windows | `(33206 & 511) == 384` 失败 | NTFS 无 POSIX `0o600` 语义 | 权限位断言限定 `is_posix()`，Windows 不做等价断言 |
| `test_fact_writeback.py::test_differential_validate_rejects_silent_interpreter` / `test_run_validator_rejects_other_exit_codes` | Windows | `WinError 193`（直接执行 `.py`） | 夹具用 `#!/bin/sh` 脚本当解释器 | 夹具改 `write_py_cli_shim`（Windows `.cmd`），产品 `_run_validator` 经 `subprocess_target` 包装 |
| `test_gen_e2e_scripts.py::test_teardown_*`（9 条） | Windows | `EINVAL` / `args.txt` 缺失 / `os.geteuid` 不存在 | teardown 模板直调 `.cmd` shim；Windows 无 `geteuid`；8.3 短路径 | 模板 `.cmd` 经 `ComSpec /c`；仓内判断加 `realpathSync` 规范化；测试 `hasattr(os, "geteuid")` 守卫；挂死夹具用批处理自旋 |
| `test_guarded_continuation.py::test_p1_*` / `test_progress_falls_back_*` | Windows | `frozen/gc.log` 不存在 | Windows 无法以 PATH 包装器拦截 `git` 调用 | 两例在 Windows 显式 `runtime_guard` 跳过（`expected_on` 仍为四环境全集），并在基线记录实际触发 |
| `test_playground_task_oracles.py`（12 条） | Windows | `node --input-type=module <<'JS'` 被当参数 | heredoc 需 bash，Windows 无 bash | `_oracle_argv` 解析 heredoc ⇒ `node --input-type=module -` + stdin |
| `test_recall_wiring.py::test_dispatch_freezes_snapshot_and_manifest_once` | Windows | `aoci_candidates_2hop == []` | FRAS 快照用文本模式落盘，Windows 转 CRLF ⇒ blob 哈希不符 ⇒ 快照被弃 | `_support/recall.py` 改用 `git show` 原始字节 `write_bytes` |
| `test_recall_wiring.py::test_finish_reconcile_v2_*` / `test_v2_*`（3 条） | Windows | `status=skip` / `KeyError: 'mode'` | 同上，快照不可用导致 v2 通道退化为 SKIP | 同上（字节快照修复后 v2 正常） |
| `test_solution_e2e_view.py::test_missing_member_blocks_dependent_parent_case` | Windows | `WinError 5` 删 `.git/objects` | 只读对象文件 | 改用 `_platform.rmtree_force` |
| `test_ablation.py` / `test_install_selfcheck.py`（6 条） | Windows | `OSError: Git Bash disabled` | 夹具用 `bash_executable()` 跑 `install.sh` | 改 `[sys.executable, install.py]`；副本态守卫改判 `install.py` 存在 |
| `test_atlas_solution.py::test_b_v18_init_fail_closed_when_reader_version_unknown` | macOS | `shutil.Error`：模板 `.git/objects/maintenance.lock` 中途消失 | 模板 git 仓后台 maintenance 与 `copytree` 竞态 | 模板仓 `gc.auto=0` / `maintenance.auto=false`，`copytree` 忽略 `*.lock` |
