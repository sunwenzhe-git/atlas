# REVIEW-20261207-03：全量出厂测试提速（RFC-20261207-03）双评留痕

> 审查对象（冻结）：`proposals/RFC-20261207-03-test-suite-speedup-and-parallel-runner.md`（v1）  
> 派工：`skills/atlas-onegate` §4 并行双评——同一文件、逐字相同指令、两名互不可见只读审查者（Reviewer A：夹具隔离与并发安全；Reviewer B：执行器架构与契约合规，均按 `KICKOFF-requirement-protocol.md` §4.1 先写两段独立复述再核背景）。  
> 合流规则：严重度沿用闭集、定级不一致取高、真分歧不做假合流、四分法处置。

## 1. 轮次与结论

| 轮次 | 审查者 A | 审查者 B | 合流处置 |
| :--- | :--- | :--- | :--- |
| R1（RFC v1） | `PASS_WITH_CHANGES`（0 Critical / 2 Major / 2 Minor） | `PASS_WITH_CHANGES`（2 Critical / 2 Major / 1 Minor） | 两路发现全部为可核实源码/门禁约束与并发安全边界，无真取舍分歧；四分法全量合流修订后进入实施 |

## 2. 双评合流与四分法处置

| 编号 | 级别（取高） | 来源 | 问题与实核锚点 | 处置类型 | 处置结果 |
|---|---|---|---|---|---|
| F1 | **Critical** | B-C1 | `tests/test_no_framework_names.py:19-21,69-86` 禁止 `shared/*.md` 正文出现独立词 `\bpytest\b`；若按初稿在 `shared/gates.md` §4.1 登记 M299 时写入「非 pytest 独立脚本」必红 | 自证面直接修 | `shared/gates.md` §4.1 登记 `C-18` 与 M299 全文禁用框架专名，改用中性描述（「非测试框架收集的独立检查脚本白名单校验」「子进程非零退出码汇总」） |
| F2 | **Critical** | B-C2, A-m2 | `tests/test_run_parallel.py` 若对真实 `PKG_ROOT/tests` 自举会引发递归进程爆炸；仅扫顶层 `test_*.py` 会漏掉子目录或 `*_test.py`，而 `test_bug_backflow.py` 等 3 份 `unittest.TestCase` 文件不含顶层 `def test_*` 不可按顶层函数名排除 | 自证面直接修 | `tests/run_parallel.py` 加重入守卫环境变量 `ATLAS_RUN_PARALLEL_ACTIVE=1`（非隔离 `--root` 立即拒绝）；递归发现 `tests/` 下全部 `.py`（跳过 `__pycache__`/`fixtures/`/`ablation_corpus/`），收集 `test_*.py` 与 `*_test.py` 并对非测试 `.py` 强制显式白名单 fail-closed 校验；`test_run_parallel.py` 全用 `tmp_path` 微型套件 |
| F3 | **Major** | A-M1 | 8 路并行下 `test_atlas_solution.py:102,230,1435,1497`、`test_guarded_continuation_p2.py:74`、`test_solution_definition_contract.py:92` 共 6 处 `shutil.copytree(PKG_ROOT / "_support", ...)` 未忽略 `__pycache__`/`*.pyc`，跨进程写 `.pyc.<pid>` 会与 `copytree` 竞态失败；`test_day0_ux.py:94-102` 跑 `atlas_check.py --root PKG_ROOT` 读宿主机 `~/.atlas-ablation` | 自证面直接修 | `run_parallel.py` 子进程默认注入 `PYTHONDONTWRITEBYTECODE=1` 与隔离 `ATLAS_ABLATION_HOME`（未显式设置时）；上述 6 处 `copytree` 统一补 `ignore=shutil.ignore_patterns("__pycache__", "*.pyc")`；`test_day0_ux.py:94-102` 显式注入隔离 `ATLAS_ABLATION_HOME` |
| F4 | **Major** | A-M2 | `tests/test_incident.py::test_concurrent_appends_do_not_lose_events` 的 `_publish` `Barrier(2)` 包装需用 `threading.Lock` 保护前 2 次进入计数（防第 3 次重试阻塞 10s），且 `_prepare` 早退异常时需调用 `barrier.abort()` 防对端死等 | 自证面直接修 | 采用带 `threading.Lock()` 的 `remaining = 2` 门控 + `except` 分支调用 `barrier.abort()` 立即唤醒对端，确保并发冲突确定且无超时卡顿 |
| F5 | **Major** | B-M1 | `run_parallel.py` 需正确分离自身参数与透传参数（处理 `-k` 筛选引发单文件 `rc=5` vs 全量模式严禁 `rc=5`），正确区分 `subtests passed` 与 `passed`，并在 stdout 末尾 10 行固定打印失败清单与汇总数字供 `release.py:363` `lines[-15:]` 截取 | 自证面直接修 | 显式分离 `--workers` / `--root` / `--list` 与路径/透传参数；无 `-k`/`-m` 时任何非 0 均 FAIL，带筛选时允许单文件 `rc=5` 但要求全局总通过/跳过 > 0；精确解析 `subtests passed` 与其余状态并在尾部固定打印 compact 汇总 |
| F6 | **Major** | B-M2, A-m2 | `package.json` `"test"` 若硬写 `python3` 会打破 Windows 原生兼容性；`scripts/release.py::run_test_suite()` 需传 `[sys.executable, ...]` 而非裸 `"python3 ..."`；`atlas_check.py:1388`（`test_day0_ux.py:101` 锁定）保持不变，仅更新 `package.json`、`release.py` 与 `RUNBOOK.md` | 自证面直接修 | `package.json` `"test"` 经 `bin/platform.js::resolvePython()` 跨平台拉起 `tests/run_parallel.py`；`scripts/release.py` 使用 `[sys.executable, str(ROOT_DIR / "tests" / "run_parallel.py")]`；`RUNBOOK.md` 并列说明 `npm test` / `python3 tests/run_parallel.py` 与单文件筛选命令 |
| F7 | **Minor** | A-m1, B-m1 | `test_apply_record.py` 与 `test_atlas_solution.py` 存在多处直调 `subprocess.run(["git", ...])` 未经过 `git()` helper；模板缓存须在构造完成后再写模块缓存变量并先注册 `atexit`；工作树注记当前 `HEAD`（`6effa3a`）及未跟踪测试文件说明 | 自证面直接修 | 提取统一 `_git_env()` 覆盖两文件全部 `git` 子进程调用；先 `atexit` 注册再构建完成赋值；保持 `make_repo` `exist_ok=False` 目录前提；在 RFC §1.2/§4 准确标注基线快照 |
