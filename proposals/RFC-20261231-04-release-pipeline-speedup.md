# RFC-20261231-04 · 发版链路提速：脏树前置 / 预检并行化 / 耗时加权分片与 Windows 4 片 / `SKILL.md` 去双跑

> 提案编号：`RFC-20261231-04`（r2，已闭环 r1 A/B 全部 findings）
> 提案作者：@sunwenzhe（起草：agent）
> 关联状态：**已双评（r1 A/B 均修后通过）· 维护者已授权落刀（「你这些优化时间的都一起给个方案，子agent评审完，就按你推荐的落，现在时间确实太慢了，不行」，已记 `duty-review/QUEUE.md`）**
> 分诊：路径=慢车道方案｜改动面=慢车道（`scripts/release.py`、`scripts/preflight.py`、`.github/scripts/pytest_dispatch.py`、`.github/workflows/tests.yml`、`tests/run_parallel.py`）+ 快车道（仓外 `~/.agents/skills/project-release/SKILL.md`）｜依据=`v0.7.0-beta.13`（run `52917899839`）与 `v0.7.0-beta.14`（run `52930893243`）实测耗时与源码核验
> 演进车道：**慢车道**（触 `scripts/`、`.github/workflows/`、`.github/scripts/`、`tests/run_parallel.py`）
> 决议记录：**不适用（非门类）**——对照 `proposals/RFC-20261223-03-gate-admission-and-sunset-discipline.md` §2.1(a)，本提案不新增 `atlas_check` 门、不将 WARN 升为 FAIL、不弱化任何 CI 发版闸（三轨全量 CI、artifact/junit/skip-audit 校验、`REQUIRED_WORKFLOW_PUSH_RUNS` 与 `REQUIRED_CI_JOBS` 均原样保留）。
> 评审留痕：`proposals/REVIEW-20261231-04-a-release-pipeline-speedup.md` / `proposals/REVIEW-20261231-04-b-release-pipeline-speedup.md`
> 并发协同：与已双评待拍板的 `proposals/RFC-20261231-03-weekly-retro-eight-preventions.md`（预留 `M457–M465`）避让撞号，本提案变异钉取 **`M466–M469`**、决策号 **`D248`**；与 `-03` 的 §G（`scripts/release.py`）及 §F（`.github/scripts/pytest_dispatch.py`）串行合入、不互覆。
> 基线：`f7db5236`（`chore(release): v0.7.0-beta.14` 提交，`origin/main`）

---

## 0. 一句话摘要

将单次发版从实测 **~35 分钟**（本机 `--check` ~8m + `--auto` ~8m + 远端 CI ~18.5m + publish 27s）压缩至 **~10–12 分钟**（零弱化门禁、零新增第三方依赖、零改动 job 名与 artifact 协议、无需重录 installer golden）：

- **子案 A（`scripts/release.py` + 仓外 `project-release/SKILL.md`）**：① 脏树检查前置到 `is_proxy_alive` 交互提示（或 `check_release_commit_scope()`）、`run_test_suite()` 与 `sync_version_files()` **之前**（并行会话留有未跟踪/未提交文件时 <1s 拒发，零白跑、零留脏版本文件；前置校验传 `allowed_paths=frozenset()` 全树须净，保留同步后复查传 `mod_set` 防中途写入）；② 新增 `--skip-local-preflight` 显式开关（仅跳过本地重复 `preflight.py`，在 `base = _last_release_tag()` 之前早返回，保留 3s `test_canonical_consistency.py`、版本敏感复检与远端三轨全量 CI 发版闸；与 `--full-tests` 互斥）；③ 更新仓外 `~/.agents/skills/project-release/SKILL.md` 步骤 2 / 3 / 5（说明脏树前置、勿串跑 `--check && --auto`、`CHANGELOG.md` 补完先提交、`--check --skip-local-preflight` 语义、`run_release_full_ci_and_wait` 函数名）。
- **子案 B（`scripts/preflight.py` + `tests/run_parallel.py`）**：① `scripts/preflight.py` 在命中 ≥4 个测试文件、未传 `--serial`、未置 `ATLAS_RUN_PARALLEL_ACTIVE=1` 且 `(root / "tests" / "run_parallel.py").is_file()` 时，默认改走纯标准库并行执行器 `tests/run_parallel.py`（命令不带 `"--"` 与冗余 `"-q"`，显式传 `--root <root>`；透传 `rc == 2` 不压成 `exit 1`；校验 `--jobs >= 1`；CI 的 push/PR 预检轨同样受益，但不在发版 18.5m dispatch 全量关键路径）；② 按 `v0.7.0-beta.13` 真实 CI `junit.xml` 耗时更新 `tests/run_parallel.py::FILE_WEIGHTS`（**保留既有低权重覆盖项** `test_validators.py` / `test_e2e_console.py` / `test_canonical_consistency.py`，回退权重封顶 `15.0s`），并将 `tests/test_atlas_workflow.py`（实测 359s）加入 `SHARD_COUNTS`（4 片）。
- **子案 C（`.github/scripts/pytest_dispatch.py` + `.github/workflows/tests.yml`）**：① `_split_full_files` 从「按文件字节数 LPT 分片」升级为「按实测耗时权重（自包含 `FILE_RUNTIME_WEIGHTS`，含 Top 25 实测耗时与既有 3 条低权重快文件，未登记文件按字节数回退并封顶 `15.0s`）LPT 分片」，消除字节倒挂导致的严重负载不均；② `tests.yml` 两条 Windows 全量轨 `--shards 3` → `--shards 4`（公开仓 `windows-2022` 为 4 vCPU / 16 GB RAM，零新增 runner、零改 job 名/artifact 名/marker 协议）；`POSIX` 保持 `--shards 2`（不在关键路径）。
- **明确不做**：移除或跳过 `tests.yml` 的 `push` 触发（`52930856750` 实测仅 ~5m 且与 `full_suite` 并行运行，不在关键路径，且 `release.py:109` `REQUIRED_WORKFLOW_PUSH_RUNS` 与 `test_release_gate.py` 均钉住该触发）；不引入第三方 `pytest-xdist`（仓库已有零依赖 `tests/run_parallel.py` 与 `pytest_dispatch.py --shards`）；明确不做节点级分片改动 `pytest_dispatch.py`（`359s` 远小于 4 片均值 `2341.7 / 4 = 585s`，文件级实测权重分 4 片即可接近均衡）。

---

## 1. 现象与实测证据（基线 `5a5687b` / `v0.7.0-beta.13` 与 `f7db5236`）

### 1.1 `v0.7.0-beta.13` 三轨 CI 实测（run `52917899839`）与 `beta.14` 复验（run `52930893243`）

| 轨 | 分片 | 开始 → 结束 | 墙钟耗时 | `junit` 总时间 | 理论完美均衡下限 | 失衡损耗 |
|---|---|---|---|---|---|---|
| `POSIX batch preflight` (`beta.13`) | `--shards 2` | `06:43:34 → 06:48:41` | **5m07s** | — | — | 非关键路径 |
| `Windows native` (`beta.13`) | `--shards 3` | `06:43:31 → 06:57:54` | **14m23s** | `1821.3s` | `10.1m`（3 片）/ **`7.6m`（4 片）** | **4.2m** |
| `Windows smoke (Git Bash)` (`beta.13`) | `--shards 3` | `06:43:31 → 07:01:54` | **18m23s** | `2341.7s` | `13.0m`（3 片）/ **`9.8m`（4 片）** | **5.4m** |
| `Publish to npm` (`52920316831`) | — | `07:02:44 → 07:03:11` | **27s** | — | — | — |

`beta.14`（run `52930893243`）实测再次印证分片严重失衡：`Windows native` 三个分片墙钟分别为 `441.86s`（7m21s）、`564.92s`（9m24s）、`789.68s`（13m09s），最慢片比最快片慢 **5m48s**；`Windows smoke (Git Bash)` 墙钟 **18m08s**。

Top 25 耗时测试文件（`beta.13` `full-suite-windows` `junit.xml`，秒）：`test_atlas_workflow.py` **359.0**、`test_apply_record.py` **248.9**、`test_atlas_solution.py` **186.2**、`test_atlas_review.py` **117.1**、`test_bug_workflow_integration.py` **115.0**、`test_bug_backflow.py` **98.1**、`test_copy_drift.py` **80.1**、`test_fact_writeback.py` **79.0**、`test_recall_campaign.py` **76.5**、`test_atlas_eval.py` **56.2**、`test_solution_definition_contract.py` **56.2**、`test_atlas_verify_playground.py` **52.5**、`test_gen_e2e_scripts.py` **51.5**、`test_solution_e2e_view.py` **46.8**、`test_workflow_progress.py` **44.2**、`test_atlas_check.py` **41.2**、`test_install_selfcheck.py` **38.9**、`test_e2e_external_holdout.py` **38.7**、`test_solution_task.py` **30.5**、`test_blind_arms.py` **23.6**、`test_guarded_continuation_p2.py` **23.5**、`test_refresh_facts.py` **23.4**、`test_ablation.py` **19.5**、`test_review_closure.py` **18.2**、`test_atlas_verify.py` **17.7**。

字节数与耗时严重倒挂实测（必须保留低权重覆盖并封顶回退）：
- `tests/test_validators.py`: 294,292 B vs `run_parallel.py:54` 实测 **6.0s**；
- `tests/test_e2e_console.py`: 92,913 B vs `run_parallel.py:55` 实测 **8.0s**；
- `tests/test_canonical_consistency.py`: 51,119 B vs `run_parallel.py:56` 实测 **8.0s**；
- 反例：`tests/test_apply_record.py`: 64,501 B vs 实测 **248.9s**。

### 1.2 源码取证

- `scripts/release.py:1505-1535`：`cmd_release` 先跑 `run_test_suite()`（~8m）与 `sync_version_files()`（`VERSION_TARGETS` 共 7 项；`f7db5236` 实改 6 个文件），**最后**（`:1519-1532`）才扫 `git status --porcelain` 报 `工作树存在版本落点之外的未提交改动`。
- `scripts/release.py:1592-1630`：CLI `parser` 始于 `:1592`，无 `--skip-local-preflight` 开关；`run_test_suite` 位于 `:483-516`（`base = _last_release_tag()` 在 `:497`）。
- `scripts/preflight.py:259-264`：单进程 `pytest *selected -q`；且对任意非零返回统一 `return 1` 并报 `pytest exit {rc}`。
- `tests/run_parallel.py:37-65, 164, 224-276, 303, 344-346, 428-429`：`FILE_WEIGHTS` 过时；`SHARD_COUNTS` 缺 `test_atlas_workflow.py`；回退公式为 `st_size / 2048.0`；`_split_passthrough` 遇 `"--"` 后全部 token 进 `flags`（因此调 `run_parallel.py` 时绝不可在 `*selected` 前加 `"--"`）。
- `.github/scripts/pytest_dispatch.py:515-526`：`_split_full_files` 仅按 `stat().st_size` 分片，`loads = [0] * count`。
- `.github/workflows/tests.yml:228,429,708`：POSIX `--shards 2`（`:228`），Windows 两轨均为 `--shards 3`（`:429, :708`）；`:200` `preflight.py` 仅在 push/PR 预检轨运行，不在发版全量 dispatch 关键路径。
- `scripts/release.py:924-1036`（`_dispatch_full_gate_once`）与 `:1041-1071`（`run_release_full_ci_and_wait`；`wait_for_ci_green` 在 `:1073-1075` 仅为薄包装）：先触发并等待 `full_suite` dispatch，再核验已并行完成的 push workflows。
- `/Users/sunwenzhe/.agents/skills/project-release/SKILL.md:39,43,45-46`：步骤 2 仍写「版本同步后会扫」、步骤 3 未明示勿串跑 `--check && --auto`、步骤 5 沿用 `wait_for_ci_green` 旧述。

---

## 2. 决策与取舍（含最强反方与证伪条件）

### 2.1 子案 A：`scripts/release.py` 脏树前置 + `--skip-local-preflight` + 仓外 `SKILL.md` 去双跑

1. **脏树前置校验 helper `_check_clean_worktree_for_release(allowed_paths: frozenset[str] = frozenset()) -> list[str]`**（`scripts/release.py`）：
   - 运行列表命令 `["git", "status", "--porcelain", "-z"]`（禁止 `shell=True`，**禁止对整个 `stdout` 做 `.strip()`**——首条 `" M foo.py\0"` 会丢前导空格导致截断路径首字母）。
   - 按 `"\0"` 切分迭代：跳过空串；取 `xy = entry[:2]`、`new_path = entry[3:]`（`-z` 无 C 引号转义，不 strip 引号或空格）；若 `xy[0] in "RC" or xy[1] in "RC"`，额外消费下一个 token 为 `orig_path`；将 `{new_path, orig_path}` 中非空且不在 `allowed_paths` 内的路径记为 stray。
   - **前置校验**（在 `is_proxy_alive` 交互确认之前、仅 `not dry_run` 时硬阻断；`dry_run=True` 打印 WARN 不阻断演练）：调用 `_check_clean_worktree_for_release(frozenset())`（全树须净，含 `VERSION_TARGETS` 在内若未提交也拒发，避免误吞脏改动）。
   - **同步后复查**（`:1519-1532`）：保留并复用同一 helper，传 `allowed_paths=frozenset(mod_set)`，拦截测试/同步窗口内新出现的并行会话文件（同时校验 `new_path` 与 `orig_path`，防 `mv stray README.md` 绕过）。
   - **测试桩兼容性**：`tests/test_release_gate.py:569` 仅在 `cmd_publish_only` 桩 `"git status --porcelain"`，本 helper 仅接入 `cmd_release`，不受影响。
2. **`--skip-local-preflight` 开关**：
   - CLI 使用 `parser.add_mutually_exclusive_group()` 放置 `--full-tests` 与 `--skip-local-preflight`（同传立即 exit 2，覆盖 `--check` 等全部模式）；
   - 函数级 `run_test_suite(full: bool = False, skip_preflight: bool = False)` 与 `cmd_release(..., skip_local_preflight: bool = False)` 新增参数均带默认值 `False`，并在 `run_test_suite` 内同步校验 `if full and skip_preflight: raise ValueError(...)`；
   - **短路顺序（关键）**：`if skip_preflight: return` 必须位于 `test_canonical_consistency.py` 通过**之后**、`base = _last_release_tag()` / `if full or not base:` **之前**，防止无发布 tag 时误退 `_run_full_suite()`；
   - **硬约束**：仅跳过本地 `preflight.py` 耗时步骤；保留 3s `test_canonical_consistency.py`、`run_version_sensitive_tests()` 与 `run_release_full_ci_and_wait()`；`--check --skip-local-preflight` 因 `dry_run=True` 本就跳过版本敏感复检与 CI 闸，故只跑 3s `test_canonical_consistency.py`（在 `--help` 与 `SKILL.md` 明示）。
3. **仓外 `/Users/sunwenzhe/.agents/skills/project-release/SKILL.md`**：
   - 步骤 2（`:39,:43`）：明确漏写 changelog 补进 `CHANGELOG.md` 后**先提交**；说明 `release.py` 在测试/同步前与同步后**两次**校验工作树干净（`-z` 路径解析）；
   - 步骤 3（`:44`）：明确禁止串联 `--check && --auto`（`--auto` 自带同一套预检）；同 HEAD 刚跑完本地 `ATLAS_TEST_ENV=macos` 全量时可传 `--auto --skip-local-preflight`；注明 `--check --skip-local-preflight` 只跑 `test_canonical_consistency.py`；
   - 步骤 5（`:46`）：`wait_for_ci_green` 更新为 `run_release_full_ci_and_wait`（注明前者为薄包装）。
- **最强反方**：跳过本地 preflight 会不会让坏提交推上 `main` 占用一次 CI？——只有同 HEAD 刚跑完本地全量时才显式传 `--skip-local-preflight`，且远端三轨全量 CI 仍硬拦在打 tag 与 npm publish 之前，坏包不可能进 npm。
- **证伪条件**：存在未提交 stray 文件（含 `R`/`C` 与未跟踪）时 `cmd_release` 仍调 `run_test_suite` 或 `sync_version_files`；`--skip-local-preflight` 绕过 `test_canonical_consistency.py` 或在无 tag 时退回全量；`--full-tests --skip-local-preflight` 未报 exit 2 / `ValueError`。

### 2.2 子案 B：`scripts/preflight.py` 默认接入 `tests/run_parallel.py` + 刷新权重与 `test_atlas_workflow` 分片

1. **`scripts/preflight.py` 并行化**：
   - 新增 `--serial` 开关（强制单进程回退）与 `--jobs` 可选正整数参数（透传为 `--workers N`；前置校验 `--jobs >= 1`，否则打印 `ERROR` 并 `return 2`；`--serial` 与 `--jobs` 同传时**显式忽略 `--jobs` 并走单进程**，无报错惊喜）；
   - 当 `not args.serial and len(selected) >= 4 and os.environ.get("ATLAS_RUN_PARALLEL_ACTIVE") != "1" and (root / "tests" / "run_parallel.py").is_file()` 时，调用：
     ```python
     cmd = [sys.executable, str(root / "tests" / "run_parallel.py"),
            "--root", str(root), *parallel_args, *selected]
     ```
     （**绝不加 `"--"`**，不加冗余 `"-q"`，显式传 `--root`；`tests/run_parallel.py:303` 已自带 `"-q"`）；
   - **退出码透传**：委托 `run_parallel.py` 时若 `rc == 2`（发现/未登记脚本/参数/重入错误），原样 `return 2` 并打印 `结果：ERROR（run_parallel exit 2）`，不压成 `exit 1` 或误报 `pytest exit 2`；其余非零仍 `return 1`。
   - 夹具仓无 `tests/run_parallel.py` 时自动走单进程 `pytest`，兼容既有 `test_preflight.py`；`scripts/preflight.py` 在 `pkg_digest.py:90` `NON_ASSEMBLED_SCRIPTS` 内，不引发采纳仓摘要漂移。
2. **`tests/run_parallel.py` 权重与分片更新**：
   - 在 `FILE_WEIGHTS` 更新/补齐 `beta.13` 实测 Top 25 耗时（秒），**同时保留既有 3 条低权重快文件覆盖项**（`test_validators.py: 6.0`、`test_e2e_console.py: 8.0`、`test_canonical_consistency.py: 8.0`）；
   - 未登记文件回退权重封顶于 Top 25 最小值 `17.7s` 以下：`min(15.0, max(1.0, (root / rel).stat().st_size / 2048.0))`；
   - `SHARD_COUNTS` 新增 `"tests/test_atlas_workflow.py": 4`（301 个顶层 `test_*` 函数已 AST 核验无重复/无测试类/无 conftest/无共享写盘；仅 `workers >= 4` 且无 filter 时分片）。
- **最强反方**：并行跑 `preflight` 时若某两文件偶发共享资源竞争？——`tests/run_parallel.py` 已在全量套件长期稳定运行（注入 `PYTHONDONTWRITEBYTECODE=1`、`-p no:cacheprovider`、隔离 `ATLAS_ABLATION_HOME`），且保留 `--serial` 一键回退；本批验收必**实跑** `tests/run_parallel.py --workers 4 tests/test_atlas_workflow.py` 全绿。
- **证伪条件**：`test_preflight.py` / `test_run_parallel.py` 任一失败；命令含 `"--"` 或 `run_parallel.py --list` 对 4 文件子集误跑全量；`rc == 2` 被压成 `1`；`ATLAS_RUN_PARALLEL_ACTIVE=1` 或 `--serial` 未走单进程。

### 2.3 子案 C：`.github/scripts/pytest_dispatch.py` 耗时加权 LPT 分片 + Windows `--shards 4`

1. **`.github/scripts/pytest_dispatch.py`**：
   - 内置自包含常量 `FILE_RUNTIME_WEIGHTS: dict[str, float]`（含 `beta.13` `full-suite-windows` `junit.xml` Top 25 实测耗时秒数 + `test_validators.py: 6.0`、`test_e2e_console.py: 8.0`、`test_canonical_consistency.py: 8.0` 三条低权重覆盖；与 `run_parallel.py` 故意解耦，随周期性实测刷新）；
   - `_split_full_files(root, files, shards)`：权重函数改为 `FILE_RUNTIME_WEIGHTS.get(rel, min(15.0, max(1.0, (root / rel).stat().st_size / 2048.0)))`（除数与 `run_parallel.py:164` 对齐为 `2048.0`，上限 `15.0`），`loads = [0.0] * count`，保持 `shards ≤ len(files)` 每片至少 1 文件与确定性排序。
2. **`.github/workflows/tests.yml`**：
   - `:429`（`Windows smoke (Git Bash / CLI)` 的 `Run full pytest suite`）：`--shards 3` → `--shards 4`；
   - `:708`（`Windows native (PowerShell, no bash)` 的 `Run full pytest suite`）：`--shards 3` → `--shards 4`；
   - `:228`（`POSIX batch preflight`）：维持 `--shards 2`（非关键路径）。
- **最强反方**：公开仓 `windows-2022` 为 4 vCPU / 16 GB RAM（若未来转为私有仓则仅 2 vCPU / 7 GB RAM），4 并发 git 子进程在 NTFS / Windows Defender 下可能有轻微 IO 争用。——上线后观察下一版 CI 各分片耗时，若反慢或偶发超时则单行回退 `--shards 3` 并保留耗时加权 LPT（净收益仍 ≥4.2–5.4m）。
- **证伪条件**：`test_pytest_dispatch.py` / `test_release_gate.py` 任一失败；高权重小文件扎堆同桶或未登记 >500 KB 文件压过 Top 25 文件；`tests.yml` 任一 Windows 全量 job 未设 `--shards 4` 或 POSIX 被误改。

---

## 3. 改动面清单与台账回填落点

| 子案 | 文件 | 改动内容 | 风险 |
|---|---|---|---|
| A | `scripts/release.py` | `_check_clean_worktree_for_release(allowed_paths)`（`-z` 无 `.strip()` 双 token 解析）；前置 `frozenset()` 检查与同步后 `mod_set` 复查；`--skip-local-preflight`（`add_mutually_exclusive_group()` + `ValueError`，早返回在 `_last_release_tag()` 前） | 低 |
| A | `~/.agents/skills/project-release/SKILL.md`（仓外） | 更新步骤 2 / 3 / 5 | 低 |
| B | `scripts/preflight.py` | 默认 `len(selected) >= 4` 走 `run_parallel.py --root <root> ... *selected`（无 `"--"`/无冗余 `"-q"`），`--serial`、`--jobs`（`>= 1`）、重入守卫、`rc == 2` 透传 | 低-中 |
| B | `tests/run_parallel.py` | 保留低权重项 + 更新 Top 25 `FILE_WEIGHTS` + 回退封顶 `15.0`；`SHARD_COUNTS` 增 `tests/test_atlas_workflow.py: 4` | 低 |
| C | `.github/scripts/pytest_dispatch.py` | `_split_full_files` 改用自包含 `FILE_RUNTIME_WEIGHTS` + 封顶 `15.0`（除数 `2048.0`）+ `loads = [0.0] * count` | 低 |
| C | `.github/workflows/tests.yml:429,708` | Windows 两轨全量 `--shards 3` → `--shards 4`（POSIX `:228` 保持 `--shards 2`） | 低 |
| 测试与台账 | `tests/test_release_gate.py`、`tests/test_preflight.py`、`tests/test_pytest_dispatch.py`、`DESIGN.md`（`D248`）、`shared/gates.md`（`:148` 回填 `M466`/`M467`/`M469`，`:215` 回填 `M468`）、`docs/map/*`、`tests/platform_skips.json`、`tests/fixtures/platform_collected/*`、`CHANGELOG.md` | 单测 + 四段变异证明 + `sync_artifacts.py`（无需重录 installer golden：四脚本均不在 `fresh.json` 内） | 低 |

---

## 4. 验收断言与变异钉（`M466–M469`）

1. **M466（子案 A 脏树前置，`tests/test_release_gate.py`，记 `shared/gates.md:148`）**：
   - 断言：非 `dry_run` 且工作树存在未跟踪文件或 `R`/`C` 双 token（`XY new\0orig\0`）改动时，`cmd_release` 在 `run_test_suite` 与 `sync_version_files` **之前**抛 `RuntimeError`（两者调用计数均为 0；测试 stub `compute_next_beta_version`、`is_proxy_alive`、`check_release_commit_scope`、`run_test_suite`、`sync_version_files`、`run_cmd`）；`dry_run=True` 仅 WARN 不阻断；首条 `" M foo.py\0"` 不被 `.strip()` 截断首字母；同步后复查拦住 `mv stray README.md`。
   - 变异注入：摘掉前置脏树检查（或对 `-z` 输出误调 `.strip()`）⇒ 红。
2. **M467（子案 A `--skip-local-preflight`，`tests/test_release_gate.py`，记 `shared/gates.md:148`）**：
   - 断言：`run_test_suite(skip_preflight=True)` 在无发布 tag（`_last_release_tag() -> None`）时仍只跑 `test_canonical_consistency.py`、不调 `preflight.py` 也不退 `_run_full_suite()`；`cmd_release` 仍调 `run_version_sensitive_tests()` 与 `run_release_full_ci_and_wait()`；CLI `--full-tests --skip-local-preflight` exit 2，函数直调 `run_test_suite(full=True, skip_preflight=True)` 抛 `ValueError`。
   - 变异注入：让 `skip_preflight` 移到 `_last_release_tag()` 之后或连 `test_canonical_consistency.py` 一并跳过 ⇒ 红。
3. **M468（子案 B `preflight.py` 并行分流，`tests/test_preflight.py`，记 `shared/gates.md:215`）**：
   - 断言：`len(selected) >= 4` 且存在 `tests/run_parallel.py` 时调用命令含 `"--root", str(root)`、**不含 `"--"`** 且无冗余 `"-q"`，并用真实 `run_parallel.py --list` 对 4 文件子集验证 `targets == selected`；`--serial`（含与 `--jobs 2` 同传时忽略 `--jobs`）或 `ATLAS_RUN_PARALLEL_ACTIVE=1` 走单进程 `pytest`；`--jobs 0` 返回 exit 2；`run_parallel.py` 返回 `rc == 2` 时 `preflight.py` 原样返回 `2`（标注 `run_parallel exit 2`）；夹具仓无 `run_parallel.py` 时回退单进程 `pytest`。
   - 变异注入：摘掉 `ATLAS_RUN_PARALLEL_ACTIVE` 重入守卫、忽略 `--serial`、把 `rc == 2` 压成 `1` 或重新插入 `"--"` ⇒ 红。
4. **M469（子案 C 耗时加权分片与 Windows 4 片，`tests/test_pytest_dispatch.py`，记 `shared/gates.md:148`）**：
   - 断言：`_split_full_files` 传入字节极小但权重极高文件（`test_apply_record.py`/`test_atlas_workflow.py`）、低权重超大文件（`test_validators.py`）与未登记 >500 KB 文件时，高权重文件分散到不同桶、未登记大文件权重封顶 `15.0` 不压过 Top 25、每片非空；按 job/step 结构解析 `tests.yml`，断言 `windows` 与 `windows-native` 的 `Run full pytest suite` 各为 `--shards 4`，`posix` 保持 `--shards 2`。
   - 变异注入：`_split_full_files` 退回纯 `stat().st_size` ⇒ 负载分布断言红。
5. **总验证（缺一不可）**：
   - 四段变异证明 `M466–M469`（`PYTHONDONTWRITEBYTECODE=1`、清 `__pycache__`、逐字节还原）；
   - **实跑** `tests/run_parallel.py --workers 4 tests/test_atlas_workflow.py` 全绿（不降级为 `--list`）；
   - `uv run --offline --no-project --python 3.12 --with pytest python3 scripts/sync_artifacts.py`；
   - `ATLAS_TEST_ENV=macos ... pytest tests/test_platform_skips.py tests/test_map_anchors.py tests/test_canonical_consistency.py tests/test_release_gate.py tests/test_preflight.py tests/test_pytest_dispatch.py tests/test_run_parallel.py tests/test_sync_artifacts.py -q`；
   - `python3 scripts/atlas_check.py --fast` 与 `python3 scripts/atlas_defer.py report`。
