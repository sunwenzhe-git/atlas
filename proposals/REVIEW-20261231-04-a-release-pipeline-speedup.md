# REVIEW-20261231-04-a · Independent Reviewer A (Correctness / Invariants / Safety / Concurrency / Test Compat)

- **Target**: `proposals/RFC-20261231-04-release-pipeline-speedup.md`
- **Verdict**: **修后通过**（1 Critical, 2 Major, 6 Minor；全部修法明确、零阻断方向性问题）

---

## Findings

### Critical

1. **C1 · 子案 B：`preflight.py` 调用 `run_parallel.py` 的 `--` 分隔符位置错误，会把子集退化为「全量 × 重复选集」**
   - **Location**: `RFC §2.2`（`[sys.executable, str(root / "tests" / "run_parallel.py"), *parallel_args, "--", *selected, "-q"]`） vs `tests/run_parallel.py:229-234,273,347-348,356`
   - **Evidence**: 直接用 `rp._split_passthrough` 实测：
     - `['--', 'tests/test_preflight.py', 'tests/test_run_parallel.py', '-q']` ⇒ `selected=[]`, `nodeids=[]`, `flags=['tests/test_preflight.py', 'tests/test_run_parallel.py', '-q']`, `is_full_run=True`
     - `['--workers', '4', '--', 'tests/test_preflight.py', '-q']` ⇒ 同样 `selected=[]`, `is_full_run=True`
     - 一旦看到 `--`（`saw_double_dash = True`），后续所有 token 均进 `flags` 而非 `selected`。结果会误跑 `_run_hygiene` + 全量 `tests/`，且每个 worker 子进程还会再带 `*selected` 参数（乘法级爆炸）。
   - **Fix**: 去掉 `--` 与冗余 `-q`（`tests/run_parallel.py:297` 已自带 `-q`），并显式传 `--root`：
     `[sys.executable, str(root / "tests" / "run_parallel.py"), "--root", str(root), *parallel_args, *selected]`
     （实测 `['--workers', '4', 'tests/test_preflight.py', 'tests/test_run_parallel.py']` ⇒ `selected=['tests/test_preflight.py', 'tests/test_run_parallel.py']`, `flags=[]`, `is_full_run=False`，不跑 `test_suite_hygiene.py`）。
   - **Test hardening (M459)**: 断言生成命令中 `*selected` 位于 `--` 之前（或无 `--`），并用真实 `run_parallel.py --list` 对 4 文件子集验证仅调度 4 个文件（防回归）。

### Major

2. **M1 · 子案 B & C：未登记大文件按字节数无上限回退，会把 ~6s 的快测试排成第 4 重文件**
   - **Location**: `.github/scripts/pytest_dispatch.py:515-526`（RFC §2.3 `stat().st_size / 2000.0`）、`tests/run_parallel.py:37-58,164`（RFC §2.2「刷新 `FILE_WEIGHTS` Top 25」）
   - **Evidence**: 仓内实测字节数 vs 耗时严重倒挂：
     - `tests/test_validators.py`: **294,292 B**（回退权重 **147.1s**）vs 实测 **6.0s**（`run_parallel.py:54`）——高于 Top 25 中除前 3 名外的全部文件
     - `tests/test_e2e_console.py`: **92,913 B**（回退 **46.5s**）vs 实测 **8.0s**（`run_parallel.py:55`）
     - `tests/test_adapter_api.py`: **85,617 B**（回退 **42.8s**）
     - `tests/test_canonical_consistency.py`: **51,119 B**（回退 **25.6s**）vs 实测 **~3–8s**（`run_parallel.py:56`）
     - 若 `run_parallel.py::FILE_WEIGHTS` 被「Top 25」整体替换，这 3 条低权重记录会丢失并回退到 `143.7s/45.4s/25.0s`。
     - 反例：`test_apply_record.py` 仅 64,501 B（32.3s）却实测 248.9s。
   - **Fix**: ① `run_parallel.py::FILE_WEIGHTS` 保留既有低权重覆盖项（`test_validators.py` / `test_e2e_console.py` / `test_canonical_consistency.py`），只增补/更新 Top 25；② 两处回退权重均封顶到 Top 25 最小值 `17.7s` 以下，如 `min(15.0, max(1.0, size / 2000.0))`（`M460` 用 >500 KB 未登记假文件也能稳定验证）。

3. **M2 · 子案 B：`scripts/preflight.py` 会把 `run_parallel.py` 的 exit 2 压成 exit 1 并误报 `pytest exit 2`**
   - **Location**: `scripts/preflight.py:262-264`；`tests/run_parallel.py:345,431-433`
   - **Evidence**: 即使传入显式 `selected`，`run_parallel.py` 仍会执行 `discover_test_files(root)`（含 M299 未登记非测试脚本 fail-closed），发现/参数/重入错误返回 exit `2`；`preflight.py:262-264` 对任意非零统一 `return 1` 并打印 `pytest exit 2`。
   - **Fix**: 当委托给 `run_parallel.py` 且 `rc == 2` 时原样 `return 2` 并明确标注 `run_parallel exit 2`（不与用例失败 exit 1 混淆）；同时在 `preflight.py` 前置校验 `--jobs >= 1`（否则 exit 2）。

### Minor

4. **m1 · 子案 A：`git status --porcelain -z` 解析须处理 `R`/`C` 双 token、禁 `.strip()` stdout 与禁剥引号/空格**
   - **Location**: `scripts/release.py:1520-1532`
   - **Detail**: 使用列表命令 `["git", "status", "--porcelain", "-z"]`（勿 `shell=True`）；**禁止**对整个 `stdout` 做 `.strip()`（首条 `" M foo.py\0"` 会丢前导空格导致 `entry[3:]` 截掉首字母）。按 `\0` 切分后，当 `xy[0] in "RC" or xy[1] in "RC"` 时消费下一个 `orig_path` token；同步后复查须同时校验 `new_path` 与 `orig_path` 都在 `allowed_paths` 内（防 `mv stray README.md` 绕过）。`entry[3:]` 原样保留（`-z` 模式无 C 引号转义）。

5. **m2 · 子案 A：`--skip-local-preflight` 与空 `base` tag 的短路顺序 + 函数级互斥**
   - **Location**: `scripts/release.py:483-516`、`scripts/release.py:1592-1625`
   - **Detail**: `if skip_preflight: return` 必须放在 `test_canonical_consistency.py` 之后、`base = _last_release_tag()` / `if full or not base:` 之前，否则无 tag 时会意外退回 `_run_full_suite()`。`--full-tests` 与 `--skip-local-preflight` 互斥既在 `main()` 解析后立即 `parser.error(...)`（exit 2，覆盖 `--check` 等所有分支），也在 `run_test_suite(full=True, skip_preflight=True)` 内抛 `ValueError` 防直接调用绕过。新增参数均带默认值（`skip_local_preflight: bool = False` / `skip_preflight: bool = False`），兼容 `test_release_gate.py:675`。

6. **m3 · 子案 A：`--check --skip-local-preflight` 语义与 `SKILL.md` 未提交 `CHANGELOG.md` 提示**
   - **Location**: `scripts/release.py:1538,1563`；`/Users/sunwenzhe/.agents/skills/project-release/SKILL.md:39,41`
   - **Detail**: ① `dry_run=True` 时 `run_version_sensitive_tests()` 与远端 CI 闸本就跳过，故 `--check --skip-local-preflight` 实际只跑 3s `test_canonical_consistency.py`——在 help/SKILL 中说清以免误以为做了完整干跑；② 前置脏树检查连 `VERSION_TARGETS` 一起拒发（安全且更干净），但 `SKILL.md:39` 当前写「漏写 changelog 的 feat/fix/docs 先补进根 `CHANGELOG.md` 的 `[Unreleased]`」，请顺手补明「并先提交」，避免维护者按旧文档踩拒发。③ 前置脏树检查可放在 `is_proxy_alive` 交互提示（`release.py:1496`）之前或紧随 `check_release_commit_scope()` 之前，避免脏树仍弹交互确认。

7. **m4 · 子案 A 文档措辞一致性**：`scripts/release.py:63-71` 与 `SKILL.md:41` 均为 **7 个** `VERSION_TARGETS`，RFC §0/§1.2 写「6 个版本文件」（若指 `beta.14` 实际改动 6 个可注明，非阻塞）。

8. **m5 · 子案 C：`windows-2022` `--shards 4` 运维观察点**
   - **Location**: `.github/workflows/tests.yml:429,708`；`.github/scripts/pytest_dispatch.py:520,588-660`
   - **Detail**: `loads = [0.0] * count`（现 `[0]` 亦可运行，改浮点更整洁）。公开仓 `windows-2022` 为 4 vCPU / 16 GB RAM（`timeout-minutes: 90`），若仓变为私有则只有 2 vCPU / 7 GB RAM；4 并发 git 子进程在 NTFS / Windows Defender 下可能有轻微 IO 争用，合并后首版发版关注实际墙钟与单分片耗时，保留单行回退 `--shards 3` 的预案。

9. **m6 · 联动税提醒**：新增 `M457–M460` 测试函数后须跑 `sync_artifacts.py`（对齐平台夹具、`baselines.collected`、地图锚与 `shared/gates.md` 用例数）。

---

## Verified Clean Checks

- **子案 A 与现有测试兼容**: `tests/test_release_gate.py` 无直接调用 `cmd_release` 的用例；`test_release_order_versions_before_commit_and_tag_after_ci` 只校验源码顺序（`run_version_sensitive_tests` < `git commit` < `run_release_full_ci_and_wait` < `git tag`），前置脏树检查不影响。`--skip-local-preflight` 保留 `check_release_commit_scope()`（`:1506`）、`test_canonical_consistency.py`（`:490`）、`run_version_sensitive_tests()`（`:1538`）、`run_release_full_ci_and_wait()`（`:1563`）。
- **子案 B `test_atlas_workflow.py` 4 分片安全性**: AST 全量扫描 301 个顶层 `test_*` 函数——0 重名、0 测试类、无 `tests/conftest.py`、0 `fixture/autouse/scope=/setup_module/teardown_module`、0 测试互调、0 写 `PKG_ROOT`；唯一 `tempfile.mkdtemp`（`:1524`）在 `finally` 里 `shutil.rmtree`（`:1539`）。`run_parallel.py:165` 仅在 `shard and workers >= 4 and not has_filter` 时分片，2 核环境自动不分片。
- **子案 B 与现有测试 / CI / 装配面兼容**: `tests/test_preflight.py` 的 `_mk_root` 不含 `tests/run_parallel.py`，自动走单进程 pytest；`tests.yml:198-200` `Batch preflight` 兼容；`scripts/preflight.py` 在 `scripts/pkg_digest.py:90` `NON_ASSEMBLED_SCRIPTS` 中，不引发采纳仓摘要漂移。`tests/run_parallel.py` 接收 `--workers`（由 `preflight.py --jobs` 映射）与 `parse_known_intermixed_args` 实测兼容。
- **子案 C 与现有测试 / 协议兼容**: `tests/test_pytest_dispatch.py`（含 `test_full_shards_merge_audit_junit_and_marker:341-379`）无分片权重/内容硬断言；`tests/test_release_gate.py` 无 `--shards` 计数断言（仅校验 3 个 job `name:`）；`run_full_sharded` 各分片写独立 `.shard-{idx+1}` 目录，合并 `collected` 并集与 `junit.xml` 后再跑 `audit_check`；`test_atlas_verify_playground.py` 为单文件，Chromium 仅在单一分片内串行启动，无跨分片浏览器争用。

---

# REVIEW-20261231-04-a (r2 增量复评)

- **结论**：**通过**
- r1 全部 9 项（C1、M1、M2、m1–m6）均已闭环，无新引入阻断或退化问题：
  - C1（删 `"--"` 与冗余 `"-q"`，补 `--root` + 真实 `--list` 断言）：已闭环
  - M1（保留低权重快文件 + 回退权重封顶 `15.0`、除数对齐 `2048.0`）：已闭环
  - M2（透传 `rc == 2` + 前置校验 `--jobs >= 1`）：已闭环
  - m1（列表命令 `-z`、禁 `.strip()` stdout、`R`/`C` 双 token、校验 `new_path` 与 `orig_path`）：已闭环
  - m2（`skip_preflight` 早返回在 `_last_release_tag()` 前、CLI 互斥组、函数内 `ValueError`）：已闭环
  - m3（前置脏树在 `is_proxy_alive` 前、说明 `--check --skip-local-preflight` 与 `SKILL.md` 步骤 2/5）：已闭环
  - m4（`VERSION_TARGETS` 7 项、`f7db5236` 实改 6 项）：已闭环
  - m5（`loads = [0.0] * count` + 4 vCPU/私有仓/NTFS 观察点与回退预案）：已闭环
  - m6（`sync_artifacts.py` + `gates.md:148/:215` + 避让 `-03` 改为 `M466–M469`）：已闭环
- 落刀注意（不阻断）：① 循环内每轮重置 `orig_path = ""`；② M467 桩 `_last_release_tag` 返回 `""` 而非 `None`。
