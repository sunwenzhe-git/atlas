# REVIEW-20261231-04-b · 发版链路提速（独立评审 B）

> 评审对象：`proposals/RFC-20261231-04-release-pipeline-speedup.md`
> 评审角色：独立评审 B（fresh-context，只读；聚焦最小性 / 契约一致性 / 可执行性 / 测试与门覆盖 / 仓规纪律）
> 核验基线：`f7db5236`（`chore(release): v0.7.0-beta.14`；注：本地 `git tag -l` 最新仅至 `v0.7.0-beta.13`）
> **评审结论：`修后通过`**（2 Critical + 4 Major + 6 Minor；主体方向合理、零弱化发版闸、无需重录 installer golden，但存在 1 处真实调用 bug 与 1 处跨 RFC 编号冲突，落刀前必改）

---

## 必查核验表

| 检查项 | 结论 | 证据（`file:line`） |
|---|---|---|
| `RFC-20261231-04` 编号空闲 | 通过 | `proposals/` 下仅 `01/02/03` 既有提案，`04` 未占用 |
| `D248` 编号空闲 | 通过 | `DESIGN.md:715` 末条为 `D247`；`RFC-20261231-03` 未预留 `D248` |
| `M457–M460` 编号空闲 | **不通过（冲突）** | `shared/gates.md:166` 与 `tests/test_atlas_workflow.py:1343` 当前上限 `M456`，**但**已双评通过待拍板的 `proposals/RFC-20261231-03-weekly-retro-eight-preventions.md:121-125` **已预分配 `M457–M465`**（`M457–458` D、`M459` F、`M460` B/E、`M461–462` G、`M463–465` H） |
| `RFC-20261223-03` §2.1(a)「不适用（非门类）」 | 通过 | 对照 `proposals/RFC-20261223-03-gate-admission-and-sunset-discipline.md:49-65`：不新增 `atlas_check` 门、不将 WARN 升 FAIL、不弱化 `REQUIRED_CI_JOBS`（`scripts/release.py:92-96`）与 `REQUIRED_WORKFLOW_PUSH_RUNS`（`scripts/release.py:108-111`） |
| `shared/global-rules.md` §1 跨项目无具体框架名 | 通过 | 仅出现仓内工具/CI 名（`pytest`、`git`、`npm`、`GitHub Actions`、`PowerShell`、`Git Bash`） |
| `shared/global-rules.md` §5 占位符禁令 | 通过 | 0 命中 `TODO/TBD/待定/待补充/视情况而定/后续补充/[必填/[条件必填`；`RFC:8`「待生成」属评审前正常状态 |
| `shared/global-rules.md` §11 / `AGENTS.md` 后置三态 | 通过（附 Minor） | 匹配 `_support/deferred.py:30-41`（`UNREGISTERED_RE`/`GATE_RE`）0 命中；`RFC:76`「暂不做」未撞正则但建议改「明确不做」 |
| Installer golden 同步需求 | 不需重录（已核实） | `install.sh`、`install.py`、`proposals/RFC-20261103-04-installer-golden/fresh.json` 对 `release.py`/`preflight.py`/`run_parallel.py`/`pytest_dispatch.py` 均 0 命中 |
| `tests/run_parallel.py` CLI 标志核验 | **不通过（bug）** | `--jobs N` → `--workers N` 匹配 `tests/run_parallel.py:429`；**但** `RFC:59` 在 `*selected` 前加 `"--"` 会把全部文件打入 `flags` 导致误跑全量（见 C-1） |
| `shared/gates.md` 精确锚点与联动税 | 缺口 | RFC §3 未写明 `M` 钉回填行号（`shared/gates.md:148`、`:215`）及 `pytest_dispatch.py` 无独立门行（见 M-2） |
| 关键源码行号准确性 | 基本准确（2 处微偏） | `release.py:109`、`:1505-1535`、`preflight.py:259`、`run_parallel.py:37-65`、`pytest_dispatch.py:515-526`、`tests.yml:228,429,708` 精确；2 处微偏见 m-2 |

---

## 分级 Findings

### Critical（阻断落刀，必改）

1. **C-1 · `preflight.py` 调 `tests/run_parallel.py` 多加 `"--"` 分隔符，会导致误跑全量且每个 worker 重复跑 `*selected`（可执行性 / 正确性）**
   - 位置：`RFC §2.2`（`:59`）⇄ `tests/run_parallel.py:224-276, 299, 344-346, 428-429`
   - 证据：`RFC:59` 拟执行 `[..., "tests/run_parallel.py", *parallel_args, "--", *selected, "-q"]`。但 `_split_passthrough` 在遇到 `--` 后置 `saw_double_dash = True`，其后**全部 token 无条件 `flags.append(tok)`**（`:232-235, 271-272`）。结果 `selected=[]`、`nodeids=[]`、`is_full_run=True`（`:345`），`targets` 退化为 `all_files`（`:346`），不仅跑 `_run_hygiene` + 全量测试，还把 `*selected -q` 作为 trailing args 拼进**每一个** worker 命令（`:299`）。
   - 修复：改为 `[sys.executable, str(root / "tests" / "run_parallel.py"), "--root", str(root), *parallel_args, *selected]`（去掉 `"--"` 与冗余 `"-q"`——`_run_task:299` 已自带 `"-q"`；显式传 `--root` 防止 `run_parallel.py:428` 默认回 `PKG_ROOT` 而非 `preflight.py` 的 `root`）。`M459` 需断言 `"--" not in cmd` 并用实际子集 `--list` 验证 `targets == selected`。

2. **C-2 · 预分配编号 `M457–M460` 与已双评通过的 `RFC-20261231-03` 正面撞号，且同触 `scripts/release.py` 与 `pytest_dispatch.py`**
   - 位置：`RFC` 标题/§3/§4（`:106,110-124`）⇄ `proposals/RFC-20261231-03-weekly-retro-eight-preventions.md:3,91,121-125`
   - 证据：`RFC-20261231-03`（r3 A/B 均通过、待拍板）已占 `M457–M465`；且其 §G（`:91`）同样改 `scripts/release.py`（`cmd_release` 版本写入前），§F（`:122`）同样改 `.github/scripts/pytest_dispatch.py` 与 `tests/test_pytest_dispatch.py`。
   - 修复：本 RFC 变异钉顺延至 **`M466–M469`**（或在合入顺序声明中明确：若本批先落则重排 `-03` 编号），并注明与 `-03` §G/§F 串行合入、不互覆。

### Major（强烈建议同批修正）

3. **M-1 · `M457–M460` 断言与边界规格存在 4 处缺口**
   - `RFC §2.1 / §4`：`M457` 需同时断言 `sync_version_files` 未被调用，且覆盖 `git status --porcelain=v1 -z` 的 `R`/`C` 双 token（`XY new\0orig\0`）与未跟踪路径；测试需 monkeypatch `compute_next_beta_version`、`is_proxy_alive`、`check_release_commit_scope`、`run_test_suite`、`sync_version_files`、`run_cmd`。
   - `M458`：`run_test_suite(skip_preflight=True)` 的早返回必须在 `base = _last_release_tag()`（`scripts/release.py:497`）**之前**，否则无发布 tag 时会误退 `_run_full_suite()`；补充该用例并确认 CLI 用 `add_mutually_exclusive_group()`（exit 2）以及 `cmd_release` 内部也守互斥。
   - `M459`：除 `"--" not in cmd` 外，需明确 `--serial` 与 `--jobs` 同传时的语义（忽略或报错）。
   - `M460`：`tests.yml` 断言必须按 job/step 限定（`windows` 与 `windows-native` 的 `Run full pytest suite` 各为 `--shards 4`，`posix` 保持 `--shards 2`），不可只做全文 `"--shards 4" in text` 子串匹配。

4. **M-2 · `shared/gates.md` 精确回填行号与 `pytest_dispatch.py` 归属行缺失**
   - 位置：`RFC §3`（`:106`）⇄ `shared/gates.md:148, 215`
   - 证据：`scripts/release.py` + `scripts/preflight.py` 登记在 `shared/gates.md:148`（对应 `M457/M458`→`M466/M467`）；`tests/run_parallel.py` 登记在 `shared/gates.md:215`（`C-18`，对应 `M459`→`M468`）；`.github/scripts/pytest_dispatch.py` 在 `shared/gates.md` **无独立门行**，RFC 需显式指定 `M460`（→`M469`）落 `:148` 发版 CI 闸行还是补注于 `:215`。
   - 注：`docs/map/index.md:101` 与 `docs/map/atlas-map.html:657` 仅文本提及 `scripts/release.py`，无行数/符号锚；新增 `def test_` 触发的 `tests/platform_skips.json` + `tests/fixtures/platform_collected/` 三层联动税按 `AGENTS.md` 由 `sync_artifacts.py` 统一对齐（建议 §3 点名）。

5. **M-3 · `_check_clean_worktree_for_release(allowed_paths)` 参数语义自相矛盾且缺 `-z` 解析细节**
   - 位置：`RFC §2.1`（`:42-44`）⇄ `scripts/release.py:1519-1532`
   - 证据：括号内先写「保留 `VERSION_TARGETS` 之外的改动检查」又写「版本落点若已有未提交改动同样拒发」。应明确定死：**前置校验传 `allowed_paths=frozenset()`（全树须净）**，**同步后复查（`:1519-1532`）传 `mod_set`**；`git status --porcelain=v1 -z` 遇 `R`/`C` 必须消费连续两个 NUL token（不可直接 `line[3:]`）。另注 `tests/test_release_gate.py:569` 在 `cmd_publish_only` 桩了 `"git status --porcelain"`，当前不受影响，但若未来复用该 helper 需同步改桩。

6. **M-4 · `test_atlas_workflow.py` 4 分片验证不可退化为 `--list`**
   - 位置：`RFC §4.5`（`:124`）
   - 证据：`--list` 只验证收集与分片切片，无法验证 4 个并发子进程运行 `test_atlas_workflow.py` 时是否存在共享状态/临时文件竞争。必须将「实跑一次 `tests/run_parallel.py --workers 4 tests/test_atlas_workflow.py` 全绿」列为必做验证，去掉「或 `--list`」退路。

### Minor（顺手修正）

7. **m-1 · 仓外 `project-release/SKILL.md` 漏列 Step 2 与 `wait_for_ci_green` 过时描述**：`SKILL.md:43`（步骤 2）仍写「`release.py` 在版本同步后会扫 `git status --porcelain`」，前置检查落地后需同步更新；步骤 5（`:46`）所提 `wait_for_ci_green` 实为 `run_release_full_ci_and_wait` 的薄包装（`scripts/release.py:1073-1075`）。
8. **m-2 · 两处源码行号/函数名微偏**：`RFC:37` 将 `scripts/release.py:940-1035` 标为 `run_release_full_ci_and_wait`，实际 `:924-1036` 是 `_dispatch_full_gate_once`，`run_release_full_ci_and_wait` 在 `:1041-1071`；`RFC:33` 写 `L1595-1630`，实际 CLI `parser` 始于 `:1592`；`RFC:43` 写 `L1520-1532`，`if not dry_run:` 守卫在 `:1519`。
9. **m-3 · `preflight.py` 的 CI 收益口径宜写准**：`.github/workflows/tests.yml:200` 仅在 `push`/`PR`（非 `full_suite` dispatch）调用 `scripts/preflight.py`，不在发版全量 dispatch 关键路径；`RFC §0` 写「`CI` 环境同样受益」无误，但宜注明属 push/PR 预检轨而非发版 18.5m 关键路径。
10. **m-4 · `RFC:76` 用词**：建议将「暂不做节点级分片改动」统一为「明确不做节点级分片改动」，与 `§0` 及后置三态措辞完全对齐。
11. **m-5 · 字节回退除数微小差异**：`tests/run_parallel.py:164` 用 `st_size / 2048.0`，`RFC §2.3` 拟在 `pytest_dispatch.py` 用 `st_size / 2000.0`（无害，顺手对齐即可；并记明两处实测权重表解耦复制、后续由实测周期刷新）。
12. **m-6 · 基线标签陈述**：`f7db5236` 为 `chore(release): v0.7.0-beta.14` 且 `git show --stat f7db5236` 确改 6 个版本文件（`VERSION_TARGETS` 实有 7 项，`docs/.vitepress/config.mts` 未变，与 `SKILL.md:45`「版本七落点」一致），但本机 `git tag -l` 未见 `v0.7.0-beta.14` 本地 tag（若远端已打，建议核实或写 `f7db5236` 提交为准）。

---

## 总结

架构与最小性均成立（零新增依赖、零弱化发版闸、无需 golden 重录，且精确切中实测瓶颈）。**落刀前仅需修 C-1（删 `"--"` 补 `--root`）与 C-2（变异钉顺延 `M466–M469` 并声明与 `RFC-20261231-03` 串行合入），同时补齐 M-1~M-4 的断言与台账行号**，即可按 `修后通过` 直接推进。

---

# REVIEW-20261231-04-b (r2 增量复评)

- **结论**：**通过**
- r1 全部 2 Critical + 4 Major + 6 Minor 均已闭环，无新增阻断缺口：
  - C-1（删 `"--"` 与冗余 `"-q"`，显式传 `--root`，真实 `--list` 4 文件子集断言）：闭环
  - C-2（顺延至 `M466–M469` / `D248`，避让 `-03`，串行合入声明）：闭环
  - M-1（`M466–M469` 断言与边界规格完备）：闭环
  - M-2（`shared/gates.md:148`/`:215` 与三层联动税、`pytest_dispatch.py` 归属行、无需 golden 重录）：闭环
  - M-3（前置 `frozenset()` / 同步后 `frozenset(mod_set)`、`-z` 无 `.strip()` 双 token 解析、`test_release_gate.py:569` 隔离）：闭环
  - M-4（实跑 `tests/run_parallel.py --workers 4 tests/test_atlas_workflow.py` 全绿）：闭环
  - m-1~m-6：全部闭环
- 非阻断顺手修正：`RFC:52`（`:299`）与 `RFC:86`（`:297`）的实际行号为 `tests/run_parallel.py:303`（`def _run_task` 在 `:302`），提交前顺手改准。
