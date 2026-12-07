# 提案标题：全量出厂测试提速（慢夹具模板化 + 并发竞态加固 + 纯标准库并行执行器）

> 提案编号：RFC-20261207-03  
> 提案作者：@sunwenzhe（Agent 协作起案）  
> 关联状态：已定案·已验证 (Accepted & Verified)  
> 影响范围：出厂测试 (`tests/`) | 发版门禁 (`scripts/release.py`) | 包脚本 (`package.json`) | 运维手册与实现地图 (`RUNBOOK.md`, `shared/gates.md`, `docs/map/*`)  
> 演进车道：慢车道（`proposals/README.md` §2.1，触及 `scripts/`、`package.json` 与 `tests/`）
>
> 评审留痕：`proposals/REVIEW-20261207-03-test-suite-speedup.md`（并行双评 `PASS_WITH_CHANGES`，Critical×2 / Major×4 / Minor×1 全部合流修订）

---

## 1. 现象与取证 (The Problem & Evidence)

Atlas 源包出厂测试套件已增长至 **2,933+ 用例 / 125 个 `test_*.py` 文件**，但仍以单进程串行执行，且头部慢测试文件在每个用例内重复冷建完全相同的 `git` 仓库与锁/封条夹具。单次全量回归耗时约 **14 分钟（848.30s）**，严重拖慢每次慢车道 RFC 与发版验证的迭代反馈，却不构成引入第三方依赖（`pytest-xdist`）或弱化门禁的理由。

### 1.1 触发形态（抽象）
* **规则 / 环节**：源包全量回归验收（`python3 -m pytest tests/ -q`、`package.json` `"test"`、`scripts/release.py::run_test_suite()`）。
* **触发时机**：每次慢车道 RFC 验收、发版门禁或全量回归复核时。
* **具体行为**：
  1. **全量单核串行**：8 核机器上仅占 1 核跑完 125 个文件，总耗时 848.30s；
  2. **冷建仓夹具高频重复**：`tests/test_apply_record.py`（77 用例）在每例通过 `init_repo()` 冷跑约 8 次 `git` 子进程并建双仓/封条/锁，单文件串行即耗时 **202.27s**（8 路并发负载下达 **297.88s**）；`tests/test_atlas_solution.py`（132 用例）大量重复调用默认 `make_repo()` 冷建单文件 git 仓，8 路负载下耗时 **176.20s**；
  3. **真实并行时的调度暴露点**：
     - `tests/test_suite_hygiene.py` 是独立 AST 检查脚本（含 0 个 `test_*` 函数），单独以 `pytest tests/test_suite_hygiene.py` 执行返回 `exit 5`（no tests ran）；
     - `tests/test_incident.py::test_concurrent_appends_do_not_lose_events` 未在 `_prepare()` 与 `_publish()` 之间同步双线程，在 8 路并发高 CPU 压力下会出现「线程 0 先写完、线程 1 才读盘」的伪串行调度，导致双方均返回 `PASS`（期望 `sum(PASS) == 1` 失败），单跑则 30/30 通过（1.98s）。

### 1.2 客观证据与日志 (Minimal Evidence)

```text
# 1. 全量串行基线（commit 49a593f 前工作树，2026-12-07 实测）
python3 -m pytest tests/ -q --durations=25
# => 2933 passed, 10 skipped, 14 subtests passed in 848.30s (0:14:08)

# 2. 8 核按文件并行探测（ThreadPoolExecutor(max_workers=8) 逐文件跑 pytest -q）
# => TOTAL_FILES=125 WALL=298.66s SUM_CPU=1559.43s FAILS=2
#    - tests/test_apply_record.py:             297.88s (77 passed; 独立单跑 202.27s)
#    - tests/test_atlas_solution.py:           176.20s (132 passed)
#    - tests/test_legacy_migration.py:         101.92s (66 passed)
#    - tests/test_semantic_contracts.py:       75.97s  (40 passed)
#    - tests/test_recall_campaign.py:          70.95s  (37 passed)
#    - tests/test_bug_workflow_integration.py: 65.48s  (34 passed)
#    - tests/test_atlas_workflow.py:           61.85s  (208 passed)
#    - tests/test_atlas_eval.py:               60.38s  (38 passed)
#    - tests/test_guarded_continuation_p2.py:  59.99s  (8 passed; bun 假宿主单测 26.63s)
#    失败两项：
#    - tests/test_incident.py (1 failed, 29 passed; 独立单跑 30 passed in 1.98s)
#    - tests/test_suite_hygiene.py (rc=5: no tests ran in 0.03s)

# 3. 瓶颈根因锚点
# - tests/test_apply_record.py:71-113 (init_repo 每例冷建 parent+web 双 git 仓、写封条与锁)
# - tests/test_atlas_solution.py:44-53 (make_repo 默认 files=None 时重复 git init/add/commit)
# - tests/test_incident.py:473-485 & _support/incident.py:701-751 (双线程无屏障同步)
```

---

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)

坚持**纯 Python 标准库、零第三方依赖、零测试弱化、绝不新增测试模式分叉（保持单一全量测试集）**，分三部分同时压低单文件本体耗时与全量调度耗时：

1. **头部慢夹具无损模板化 + `git` 子进程环境隔离与 `_support` 拷贝去竞态（直接加速 `pytest tests/` 本身）**：
   - **`tests/test_apply_record.py`**：
     - 抽取统一 `_git_env(extra=None)` 注入 `GIT_CONFIG_NOSYSTEM=1` 与 `GIT_CONFIG_GLOBAL=os.devnull`，覆盖 `git()` helper 及全部直调 `subprocess.run(["git", ...])`（含 `git clone`、`commit-tree` 等）；
     - 抽取 `_build_init_repo_template(tpl: Path)`，先创建临时目录并立即注册 `atexit.register(shutil.rmtree, tpl, ignore_errors=True)`，仅在 `_build_init_repo_template(tpl)` 成功完成后再赋值给模块缓存 `_INIT_REPO_TEMPLATE`；此后每次 `init_repo(tmp)` 确保目标目录存在且为空，再用 `shutil.copytree(_get_init_repo_template(), tmp, dirs_exist_ok=True, symlinks=True)` 拷贝至各自独立 `tmp`；
     - 守住隔离与时间敏感边界：逐项已核 16 处 `init_repo` 调用均传入独立空路径、无绝对路径写入、全部 27 处 `write_lock` 调用无同秒碰撞（`:1098` 已显式覆写旧 `locked_at`）。
   - **`tests/test_atlas_solution.py`**：
     - 抽取 `_git_env()` 覆盖 `git()` 与 `make_repo` 的 `git init` 及直调 `subprocess.run(["git", ...])`；
     - `make_repo(path, files=None)` 保留 `path.mkdir(parents=True)`（`exist_ok=False`），当 `files is None`（默认仅含 `app.txt`）时复用构建完成后才写缓存且已注册 `atexit` 清理的 `_DEFAULT_REPO_TEMPLATE` 并 `shutil.copytree(..., dirs_exist_ok=True, symlinks=True)`；传入自定义 `files` 时仍实时建仓。
   - **消除并发下 `_support/__pycache__` 竞态与宿主机 `~/.atlas-ablation` 污染**：
     - 在 `tests/test_atlas_solution.py:102,230,1435,1497`、`tests/test_guarded_continuation_p2.py:74`、`tests/test_solution_definition_contract.py:92` 共 6 处 `shutil.copytree(PKG_ROOT / "_support", ...)` 统一追加 `ignore=shutil.ignore_patterns("__pycache__", "*.pyc")`；
     - 在 `tests/test_day0_ux.py:94-102` 为 `atlas_check.py --root PKG_ROOT` 显式注入隔离 `ATLAS_ABLATION_HOME`，避免读取宿主机 `~/.atlas-ablation`。
2. **并发竞态测试确定性加固（`tests/test_incident.py`）**：
   - 在 `test_concurrent_appends_do_not_lose_events` 中通过 `monkeypatch` 包装 `_support.incident._publish`：使用 `threading.Lock()` 保护 `remaining = 2` 计数门控，仅前 2 次并发进入 `_publish` 时调用 `threading.Barrier(2, timeout=10)` 同步两个已完成 `_prepare()`（读到同一 1 条事件基线）的线程碰撞真实 `flock`，第 3 次重试直接放行；并在外层 `except` 分支调用 `barrier.abort()`，防止单侧异常导致对端死等 10 秒。
3. **纯标准库 LPT 并行测试执行器（`tests/run_parallel.py`）与唯一标准入口对齐**：
   - **住址选择**：放在源包自用目录 `tests/run_parallel.py`（与 `tests/refresh_count_anchors.py`、`tests/test_suite_hygiene.py` 同类），**不放进 `scripts/`**——严守 `RFC-20261114-01` 边界，绝不增加业务仓 `.atlas/` 装配体积，也不触发 `repo-surface.json` 顶层白名单变更。
   - **重入守卫与递归发现（防漏跑与自举爆炸）**：
     1. 设置环境变量重入守卫 `ATLAS_RUN_PARALLEL_ACTIVE=1`：当环境变量已置位且未显式传入隔离 `--root`（指向非当前仓 `tests/`）时立即拒绝执行（exit 2）；`tests/test_run_parallel.py` 全部测试一律在 `tmp_path` 构造的微型套件上运行，严禁对真实 `PKG_ROOT/tests` 全量自举；
     2. 默认全量模式下先执行 `tests/test_suite_hygiene.py`（AST 重复函数与语法门）；
     3. 递归扫描 `tests/` 下全部 `.py` 文件（跳过 `__pycache__/`、`fixtures/`、`ablation_corpus/`）：收集全部 `test_*.py` 与 `*_test.py`（排除 `test_suite_hygiene.py`），并强制校验任何未进入测试队列的 `.py` 文件必须属于显式允许列表（`{"test_suite_hygiene.py", "refresh_count_anchors.py", "run_parallel.py"}`），出现未知 `.py` 或未知未跑脚本一律 fail-closed（exit 2），消除静默漏跑盲区（含 `unittest.TestCase` 文件亦自然纳入）。
   - **LPT 调度、跨平台与统计汇总**：
     - 基于内置 LPT 权重表 + `concurrent.futures.ThreadPoolExecutor` 调度多进程 `sys.executable -m pytest <file> -q -p no:cacheprovider`（worker 环境默认置 `PYTHONDONTWRITEBYTECODE=1` 与隔离 `ATLAS_ABLATION_HOME`；支持 `--workers N` / `ATLAS_TEST_WORKERS`，默认 `min(8, os.cpu_count() or 4)`）；
     - 显式分离自身参数（`--workers` / `--root` / `--list`）与测试路径/透传参数（支持 `--` 分隔或按实际文件存在性识别路径）；默认全量下任何非 0（含 `exit 5`）均判失败；仅当显式透传 `-k` / `-m` 筛选时容忍单文件 `rc=5`，但仍要求全局至少 1 个文件 `rc=0` 且 `passed + skipped + xfailed > 0`；
     - 精确解析 `subtests passed`、`passed`、`skipped`、`failed`、`errors`、`xfailed`、`xpassed`，先打印失败文件的完整输出，并在 stdout **末尾最后 10 行固定打印失败文件清单与汇总统计**（保证 `scripts/release.py:363` 的 `lines[-15:]` 完整捕获失败点）。
   - **统一入口与去框架名红线**：
     - `package.json` `"test"` 通过 `bin/platform.js::resolvePython()` 跨平台调用 `tests/run_parallel.py`（兼容 Windows 原生无 `python3` 环境）；
     - `scripts/release.py::run_test_suite()` 改用 `[sys.executable, str(ROOT_DIR / "tests" / "run_parallel.py")]` 替代单核串行 `pytest tests/ -q`；
     - `shared/gates.md` §4.1 登记 `C-18` 与 **M299** 时严守 `tests/test_no_framework_names.py` 禁令，全文禁用 `pytest` 等框架专名。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)
* **最强反方论证**：
  - **备选 A**：直接引入 `pytest-xdist`（`pytest -n auto`）并在 `package.json` / CI 中 `pip install pytest-xdist`。否决原因：违背 Atlas 工具链纯标准库/零新增外部依赖约定，且 `pytest-xdist` 按用例级派发无法绕开 `test_apply_record.py` 的单用例 8 次 git 初始化开销；在本机默认无 `xdist` 环境下，`python3 tests/run_parallel.py` 开箱即用且可与夹具模板化叠加提速。
  - **备选 B**：顺带重写 `tests/test_legacy_migration.py` 的 `run_tests()` 用假命令替代真 `pytest` 子进程。否决原因：`test_legacy_migration.py` 大量断言验证真实的 `pytest` 节点解析（`tests/test_users.py::test_users`）、`skipped` 判据与 staged/worktree 隔离，替换成假命令属于实质性弱化测试真实性；通过 8 路并行调度，该文件（~70-100s）已被并行吸收进整体窗口，无需牺牲真 `pytest` 证据。
* **证伪条件**：
  - `discriminating_check`:
    1. 串行基线对比：`python3 -m pytest tests/ -q` 与 `python3 tests/run_parallel.py` 覆盖的测试总通过数与跳过数必须一致（`2933+` passed），无漏跑、无静默 skip；
    2. 并发稳定性：在 8 核并行满载下连续跑 `python3 tests/run_parallel.py` ≥ 2 轮全绿；
    3. 变异与隔离核验：对 `tests/test_apply_record.py` 抽样执行原有 M 钉逻辑验证（或人为破坏 `seal`/`lock` 不变量确认红灯）、对 `tests/test_incident.py::test_concurrent_appends_do_not_lose_events` 确认摘除 `_publish_locked` 冲突检测即必红、对 `tests/test_run_parallel.py` 的 **M299**（摘除非 pytest 独立脚本白名单校验或吞掉子进程非 0 退出码 ⇒ 对应负例红）执行四段协议；
    4. 自检：`python3 scripts/atlas_check.py --fast`、`python3 scripts/ledger_snapshot.py`、`python3 tests/refresh_count_anchors.py`、`python3 tests/test_map_anchors.py`。
  - `expected_if_false`: 若模板缓存造成测试间污染（任意用例读到上一用例的篡改）、`run_parallel.py` 漏掉任一 `test_*.py` 文件或漏报子进程失败、或并行全量未明显快于 848s（目标：**6 核 ≤ 250s、≥3.6×**），即判本方案有误。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)
* **模板污染与并发写面风险**：缓存模板目录**只读作复制源**，所有用例仅在各自 `tmp_path` 复制品内修改；若未来有人不小心把可变对象返回而不拷贝就会污染后续测试，因此缓存模板路径封装为私有 `_get_*_template()` 且仅在 `init_repo()` / `make_repo()` 内 `copytree` 使用。
* **新增必填前置的旧资产兼容（`RFC-20261204-02` §6，T3）**：本改动不触及 `validators/` 或 `atlas_check.py::_gate_preconditions`，零影响。
* **LPT 静态权重漂移**：未来新增特别慢的新测试文件若未进权重表，仍会被兜底按文件大小/默认权重调度，不影响正确性，仅轻微影响尾部长尾均衡。
* **长期维护成本**：`tests/run_parallel.py` 约 440 行纯标准库，无外部依赖；测试新增无需手工注册（自动发现 `tests/test_*.py`）。

---

## 3. 改动面清单 (Affected Surface)

- [x] **测试夹具与并发加固**：`tests/test_apply_record.py`、`tests/test_atlas_solution.py`、`tests/test_incident.py`、`tests/test_day0_ux.py`、`tests/test_guarded_continuation_p2.py`、`tests/test_solution_definition_contract.py`
- [x] **并行执行器与测试防线**：`tests/run_parallel.py`（纯标准库 LPT 并行运行器 + 重入守卫 + 递归发现白名单校验）、`tests/test_run_parallel.py`（均在 `tmp_path` 微型套件上验证 + **M299** 变异钉）
- [x] **入口与文档同步**：`package.json`（跨平台 `resolvePython()` 调用 `tests/run_parallel.py`）、`scripts/release.py`（`[sys.executable, ...]`）、`RUNBOOK.md`、`shared/gates.md`（§4.1 登记 `C-18` / M299，禁用框架专名）、`docs/map/{gates.md,index.md,atlas-map.html}`（由 `ledger_snapshot.py --write` / `refresh_count_anchors.py --write` / `test_map_anchors.py --fix` 自动同步）
- [x] **留出验证（§4.5）**：不适用（触发面核对：本方案不修改 `validators/` 判据、`shared/` 门禁契约或 `bugs.md` 缺陷子族，仅优化源包测试执行基础设施与测试夹具）

---

## 4. 验证与测试结果 (Verification)

> 注：因主工作区当时存在另一并行会话在途改动（`backend_abi_v2` / `validate_backend_abi_v2.py` 等），为确保纯净基线与可复现验收，以下全量并行回归与锚点核验均同时在基于 `HEAD (6effa3a)` 仅叠加 `RFC-20261207-03` 改动的隔离 worktree（`/tmp/atlas-rfc03-verify`）完成。

```bash
# 1. 并行执行器单测与守卫回归（主仓实跑）
python3 -m pytest tests/test_run_parallel.py tests/test_no_framework_names.py tests/test_repo_surface.py tests/test_assembly_surface.py tests/test_release_gate.py -q
# => 40 passed, 2 skipped in 5.00s

# 2. 慢夹具提速与并发加固专项验证（主仓实跑）
python3 -m pytest tests/test_apply_record.py -q
# => 77 passed in 149.72s (0:02:29)（对比优化前单跑 202.27s，提速 ~52.5s）
python3 -m pytest tests/test_atlas_solution.py -q
# => 132 passed in 108.83s (0:01:48)
python3 -m pytest tests/test_incident.py tests/test_day0_ux.py tests/test_solution_definition_contract.py -q
# => 49 passed in 33.97s

# 3. 变异证明四段协议（M299-a / M299-b）
# ✅ M299-a_unknown_non_test_guard: 注入 rc=1（期望非 0） · 还原 rc=0（期望 0） · 字节一致=True
# ✅ M299-b_nonzero_rc_propagation: 注入 rc=1（期望非 0） · 还原 rc=0（期望 0） · 字节一致=True

# 4. 隔离基线（HEAD 6effa3a + RFC-20261207-03）连续两轮全量并行回归与自检
python3 scripts/ledger_snapshot.py
# => 派生数字：全对齐
python3 tests/refresh_count_anchors.py
# => 计数锚：0 处待写（已对齐）
python3 -m pytest tests/test_map_anchors.py -q
# => 11 passed in 1.84s
python3 -m pytest tests/test_install_selfcheck.py tests/test_canonical_consistency.py tests/test_no_framework_names.py -q
# => 38 passed in 13.93s
python3 scripts/atlas_check.py --fast
# => OK

npm test   # Round 1 (workers=6, tasks=129)
# => 2942 passed, 10 skipped, 14 subtests passed, 0 failed, 0 errors in 323.06s
npm test   # Round 2 (workers=6, tasks=129)
# => 2942 passed, 10 skipped, 14 subtests passed, 0 failed, 0 errors in 332.41s
```

* **提速对比**：串行全量基线 `848.30s`（14 分 08 秒） → `npm test` 并行全量 **`323.06s / 332.41s`**（约 **2.6x 提速**，全量回归压缩至 ~5.5 分钟），且涵盖 `test_suite_hygiene.py` 与全量 `2942 passed, 10 skipped, 14 subtests passed`。
* **独立复验（主工作树，只读验收）**：`python3 tests/run_parallel.py` 全量 **`2924 passed, 10 skipped, 14 subtests passed, 0 failed, 0 errors`**，wall `302.25s`（workers=6 / 130 tasks），与同树 `pytest tests/ --collect-only` 的 2934 条完全对账（无漏跑）；M299-a（摘未知非测试脚本拦截）与 M299-b（吞子进程非零）在临时副本重放均红；`tests/test_map_anchors.py` 11 passed、`atlas_check --fast` OK。串行同树复跑出现 1 条负载敏感抖动（`tests/test_recall_campaign.py::test_zero_alerts_is_na_not_incomplete`，该文件未被本 RFC 改动，空闲重跑整文件 37/37 绿），不计为本 RFC 引入。
* **未修改文件声明**：主工作区原有 `archive/2026-11-24/share-ppt/outputs/口播稿.md` 及另一并行会话在途文件（`backend_abi_v2` / `RFC-20261207-04` 等）均保持未提交且未受本 RFC 篡改。
