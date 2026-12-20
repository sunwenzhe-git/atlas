# RFC-20261220-02 · `workflow verify` 执行项目测试（**已撤回：改落「说真话」收窄版**）

- **状态**：**已撤回（评审后收窄落地，2026-12-20）**——两轮对抗评审均判「需重大调整」，第二轮的 5 条 P0 里有 3 条会让功能**静默失效或锁死任务**；维护者按建议改为只做「说真话」的只读提示面，本 RFC 的自动执行设计**不落地**，留档供以后重开时参考。
  - **实际落地**（收窄版，见 §7）：`--check-cmd` help 改口 + verify 结论面只读提示项目测试命令 + `shared/independent-review.md` 登记「verify ≠ 跑测试」。约 30 行，零执行面。
- **日期**：2026-12-20 · **owner**：@sunwenzhe
- **演进车道**：**慢车道**（改判分语义 + 执行层脚本）
- **v1 评审留痕**：结论「需重大调整」（P0×5 / P1×10 / P2×5，12 条必修）。
- **v2 评审留痕**：结论仍「需重大调整」（P0×5 / P1×12 / P2×12），且**新挖出 5 条 v1 未见的 P0**（见 §评审记录·第二轮）。
- **维护者口径（2026-12-20）**：「跑个测试也没啥毛病吧」——本意是「该跑」；两轮评审证明的是「**怎么跑**的连带成本远超预期」，故本 RFC 收窄为「把命令告诉用户，让它自己决定跑不跑」。

---

## 0. 术语与 v1 错误更正

### 0.1 v1 的两处致命错（已修正，如实留痕）

| v1 主张 | 实际 | 本稿处理 |
|---|---|---|
| 数据源 = `product/stack-profile.yaml` 的 `tests[].run_command` | **该字段不存在**。`_support/stack_profile.py:22-28` 的 `_DEFAULTS` 键空间无 `tests` 顶层段；`templates/stack-profile.yaml:34` 的 `tests: null` 是 `adapters:` 下的**适配器名**。真实数据落 `.adapter-out/tests/<app>.json` | 数据源改为 `.adapter-out/tests/<app>.json`，按 `apps[].name` 枚举（§2.1） |
| `--check-cmd` 失败「只 WARN 不 FAIL」，故项目测试该 FAIL 形成不对称 | **两者都是 FAIL**。`atlas_review.py:596-600` 追加 `status="FAIL"`，`:846` `failed=any(...)`，`:853` `return 1`；`tests/test_atlas_review.py:543-549` 钉死 | 删除「不对称」论证。§2.3 重写为「避免重复执行」 |

### 0.2 术语

| 术语 | 本文含义 |
|---|---|
| **项目测试命令** | `.adapter-out/tests/<app>.json` 里 `items[].run_command`，由 `adapters/tests.py` 按后缀族/配置族推定 |
| **适配器快照** | 上一次 `refresh_structure --chain` 写下的 `.adapter-out/` 产物（可能陈旧或缺失） |
| **三态** | `no_tests`（真没测试）/ `command_undetermined`（有测试文件但命令未取定，必须出声）/ `executed`（跑了，带结果） |

---

## 1. 现象与取证（保留 v1 有效部分）

### 1.1 病：verify 默认不跑测试

1. `scripts/atlas_workflow.py:637-659` `build_verify_review_cmd` 只在 `args.check_cmd` 存在时传 `--check-cmd`；
2. `scripts/atlas_review.py:586` toolchain 阶段以 `if args.check_cmd:` 为前提——不传就一个测试都不跑；
3. `:1335` 该参数的 help 却写着「执行确定性测试命令（如 pytest/npm test）」——**说明与实际行为不符**。

### 1.2 为什么「不做」不成立（对 v1 结论的自我修正）

v1 曾说「Atlas 刻意把测试划在项目侧（`shared/independent-review.md:222/234`），故不该补」。**维护者已拍「跑测试没毛病」**，且该契约那句话的语义是「实例⑤审查者**不聚焦**细节」——它约束的是**审查者的判断范围**，不是「verify 命令不许跑测试」。两者不冲突。故本条不再是阻碍。

### 1.3 已有两条执行路径（必须裁清，不能造第三条而不说明）

| 路径 | 位置 | 失败语义 |
|---|---|---|
| 验收执行器 | `scripts/atlas_verify.py`（run 步 = `atlas_check` 全量真跑） | 阻断 |
| 后端测试执行 | `_support/backend_exec_v2.py:225-315`（按 `backend_test.targets[]`，120s 超时） | **不阻断**（`docs/guide/backend-abi-v2.md:165`：「测试失败非 0 不阻断：结果文件才是事实」） |

**本 RFC 是第三条**，且失败语义与第二条相反。§2.5 专门裁决三者关系。

---

## 2. 提案

### 2.1 数据源与三态判定

**读 `.adapter-out/tests/<app>.json`**，按 `stack-profile.yaml` 的 `apps[].name` 逐个枚举（与 `scripts/refresh_structure.py:204-226 render_tour()` 同口径，**复用其去重逻辑 `if rc and rc not in test_cmds`，不写第二份**）。

**三态判定**（治 v1 的 P1-6：不能把「命令未取定」洗成「没测试」）：

| 判定 | 条件 | 行为 |
|---|---|---|
| `no_tests` | 无 `.adapter-out/tests/*.json`，或所有 items 的 `run_command` 全空 **且** 适配器无冲突记录 | `SKIP`，原因「项目未声明测试命令」，不判失败 |
| `command_undetermined` | 有测试文件但 `run_command=null` 且 `adapters/tests.py:148-189` 记了冲突（后缀族 vs 配置族） | `SKIP` + **stderr 出声**「有测试文件但命令未取定（原因）」——不与 `no_tests` 合并 |
| `executed` | 至少一条 `run_command` 非空 | 去重后串行执行（§2.2） |

**适配器快照陈旧/缺失**：`no_tests` 的 SKIP 原因里明写「`.adapter-out/tests/` 缺失或为空——先跑 `refresh_structure --chain`」，让用户知道是快照问题而非真没测试。

### 2.2 执行机制（安全面，治 P0-3）

**`shell=False` + `win_compat` 跨平台**，复用 `_support/backend_exec_v2.py:87-98 _run()` 的成熟形态：

```python
argv = win_compat.split_command(run_command)      # Windows 走 _split_windows
target = win_compat.subprocess_target(argv[0], argv[1:])  # .cmd/.bat 经 COMSPEC
subprocess.run(target, cwd=root, capture_output=True, text=True,
               encoding="utf-8", errors="replace", timeout=timeout, shell=False)
```

**命令白名单**（堵「仓内文件 ⇒ 任意命令执行」）：只认 `adapters/tests.py:55-63` 的 9 个常量族形态（`python -m pytest` / `npx playwright test` / `npx vitest run` / `npx jest` / `npm test` / `mvn test` / `./gradlew test` / `gradle test` / `go test ./...`）。**白名单外 ⇒ `SKIP` + 出声**，不执行。

> 理由：`.adapter-out/tests/*.json` 可被任何能写该目录的人/agent/PR 改写；verify 又常被 agent 自动触发（`cmd_run` 全链）。若不设白名单，改一个 JSON 就能让 verify 执行任意命令。

### 2.3 `--check-cmd` 与项目测试的关系（治 P0-2 的重复执行）

**规则：`--check-cmd` 存在时，跳过项目测试阶段。**

依据：`:1332` 的 parser help 就是「独立审查与**测试并轨**」、`:1335` 是「执行确定性测试命令（如 pytest/npm test）」——用户按现状传 `--check-cmd "pytest"` 就是在跑测试。再跑一遍项目测试 = 同一套测试跑两次（最坏 2×900s）+ 失败记两次账。

**结论面必须写清是哪一种**：

```
项目测试：未执行（已用 --check-cmd 接管）
项目测试：执行 python3 -m pytest → PASS (521s)
项目测试：跳过（项目未声明测试命令）
```

### 2.4 脏面处置（治 P0-4：测试写盘打红 finish 的门）

**风险**：测试跑工作树会写盘（coverage / 快照 / DB / lockfile），可能打红两道 finish 门：
- `_support/workflow_finish.py:364-370` `review_worktree_stale`
- `_support/workflow_finish.py:722-790` `freshness_fail`（豁免前缀 `refresh_structure.py:60-72`：`.atlas/` `.adapter-out/` + 资产目录）

**已确认的风险削减**：`.gitignore` 已含 `.pytest_cache/` 与 `__pycache__/`（`:4`/`:6`），最常见的测试产物**不进 git status**，不触发脏面门。

**残余处置**：
1. 跑前 `git status --porcelain` 快照；
2. 跑后新增的**非 gitignore** 脏面路径 ⇒ 逐条列在结论面；
3. 若新增脏面落在任务 scope 内 ⇒ `FAIL`，cause = `project_tests_dirty`（uncharged，见 §2.6），提示「测试写盘污染了被审内容，清理后重跑」；
4. scope 外 ⇒ 仅 WARN 列出，不阻断（避免因 coverage 目录之类误伤）。

### 2.5 三条执行路径的裁决（治 P1-8）

| 路径 | 归谁 | 何时跑 | 失败语义 | 本 RFC 是否改 |
|---|---|---|---|---|
| `atlas_verify.py` 验收执行器 | 验收环 | 真跑日 / 验收 | 阻断 | 不改 |
| `backend_exec_v2` | 后端 ABI 测试面 | `backend_test.targets[]` 声明时 | **不阻断**（结果文件才是事实） | 不改 |
| **本 RFC：verify 项目测试** | 执行层 | 每次 verify | **阻断**（但 uncharged，见 §2.6） | 新增 |

**为什么不合并**：三者输入面不同（验收环 / 后端 ABI 声明 / 适配器快照），合并会把三套契约耦死。**但失败语义相反这件事必须在文档里说明白**——本 RFC 在 `shared/independent-review.md` 补一行区分。

### 2.6 记账、退出码、origin（治 P1-2 / P1-5）

**新增 cause（必须显式登记，否则 `workflow_causes.py:130-137` 静默归 `unclassified` 且保守扣预算）**：

| cause | charged | 退出码 | 理由 |
|---|---|---|---|
| `project_tests_failed` | **true** | 1 | 测试红 = 判定失败，与 `verify_command_failed` 同轨 |
| `project_tests_timeout` | **false** | 2 | 超时属环境面，仓内先例 `backend_exec_v2.py:95-96` 把超时归 `_NotReady` |
| `project_tests_dirty` | **false** | 2 | 测试写盘污染，非实现者判定失败 |
| `project_tests_skipped` | **false** | 0 | 不构成暂停 |

**预算影响**：默认 `max_verify_attempts=2`（`workflow_causes.py:186`）。`project_tests_failed` charged ⇒ 两次测试红锁成 rc=3。**这是有意的**（测试红两轮没修好，该人工介入），但必须在结论面明说剩余次数。

**origin 顺序（关键，防门漏）**：`create_workflow_origin` 在 `atlas_workflow.py:798-805`（review 通过后立刻写）。测试阶段必须在 **origin 之前**，或测试 FAIL 时**撤销 origin**——否则 finish 仍可凭 origin + PASS 报告收口，门形同虚设。

### 2.7 行为矩阵（治 P1-1 / P1-3 / P1-4）

| 场景 | 项目测试是否执行 |
|---|---|
| `--dry-run` | **不执行**，只打印将跑的命令 |
| 审查已 FAIL（rc=1） | **不执行**（跑 900s 纯浪费），结论面写「审查未通过，测试未执行」 |
| 审查 PENDING（session 执行器，rc=2） | **不执行**，PENDING 轮不产生测试结论；复跑时再跑 |
| 审查 PASS | 执行 |
| `--no-project-tests` | 不执行，**结论面 + attempts 留痕**（cause `project_tests_skipped`） |
| `--check-cmd` 存在 | 不执行（§2.3） |

### 2.8 参数

- `--no-project-tests`：跳过（留痕走 `project_tests_skipped`）；
- `--test-timeout <秒>`：默认 **900s**（依据见 §5.2 修正）。

**不加**项目级开关（`atlas.config.yaml`）：理由改为「逐次显式 + 留痕」优于「项目级静默关」，且避免 `atlas.config.yaml` 加字段的连带（`_support/layout.py` 解析、`validate_stack_profile` 校验）。

### 2.9 落点（治 P1-1）

**在 `scripts/atlas_workflow.py:cmd_verify` 的审查之后、`create_workflow_origin` 之前**（约 `:796`）。`_support/workflow_verify.py` 是判据库（`coverage_matrix_findings` / `mechanism_*`），**不在这里加主流程**。v1 §6 的「`_support/workflow_verify.py` 新增测试执行阶段 + `atlas_workflow.py` 只做透传」是自相矛盾的，已删。

---

## 3. 不做什么（划界）

| 不做 | 理由 |
|---|---|
| 跑 lint / type-check | `shared/independent-review.md:234`：「代码规范由目标项目自己的 lint / typecheck / test 机器门承担」 |
| 自动修复测试失败 | 修测试 vs 修实现是判断题，D203 ① 不产需要创造判断的动作 |
| 按任务 paths 收窄 | 需框架知识；落点应是 `adapters/tests.py`（框架知识合法落点），不是 verify |
| 改 `adapters/tests.py` | 它的产出已够用；问题在消费侧 |
| 合并 `backend_exec_v2` / `atlas_verify.py` | 输入面不同，合并会耦死三套契约（§2.5） |
| 给 `finish` 加同一道门 | 单源纪律；verify 是入口，拦住即可 |

---

## 4. 落地后写在哪（生效载体，补 v1 遗漏）

| 改动 | 载体 | 是否机器判 |
|---|---|---|
| 项目测试阶段 | `scripts/atlas_workflow.py:cmd_verify`（新增函数 + 接入） | 是 |
| 参数 | `scripts/atlas_workflow.py`（argparse `:1320-1340` 区） | 是 |
| cause 词表 | `_support/workflow_causes.py` 的 `CAUSES` | 是（词表自检断言） |
| 契约：verify ≠ 测试的唯一性说明 | `shared/independent-review.md` §10.4 补一行（区分三条路径，§2.5） | 否 |
| 契约：shell 串边界 | `shared/stack-profile.md:110` 附近补「项目测试走 argv 不走 shell」 | 否 |
| 门册 | `shared/gates.md` 补「verify 项目测试」行（判据 / 不查什么 / 盲区） | 否（登记面） |
| 模板注释 | `templates/stack-profile.yaml` 的 `adapters.tests` 行说明消费方 | 否 |
| 测试 | `tests/test_atlas_workflow.py`（见 §4.1） | 是 |
| CHANGELOG | `CHANGELOG.md` `[Unreleased]` | 否 |

### 4.1 测试落点（治 P1-10 / M11）

**必须同步处理的既有钉子**（`tests/test_atlas_workflow.py` 大量真 e2e `run(root,"verify",...)`）：

- 9 处手搓 `argparse.Namespace` 需加 `getattr(args, 'no_project_tests', False)` 兜底：`:496/912/3261/3352/3380/3939/3971`、`tests/test_bug_workflow_integration.py:575/618`；
- `monkeypatch subprocess.run` 只 fake 含 `atlas_review.py` 的 argv（`:3295-3299` 等）——新阶段**必须显式隔离**，否则这些钉子会真跑测试；
- 全等断言 `:3358-3360`（payload）、`:3391-3395`（rows）、`:3977` 会被新增键/记账行打红，需同步更新。

**新增测试**（正反 + 变异钉）：

| # | 断言 |
|---|---|
| T1 | 无 `.adapter-out` ⇒ `SKIP` + 原因含「先跑 refresh_structure」 |
| T2 | 有快照但 `run_command` 全空 ⇒ `no_tests` SKIP |
| T3 | 有冲突记录 ⇒ `command_undetermined` SKIP + stderr 出声（**与 T2 区分**） |
| T4 | 白名单外命令 ⇒ SKIP + 出声，**不执行**（变异钉：删白名单 ⇒ 真执行 ⇒ 红） |
| T5 | `--check-cmd` 存在 ⇒ 项目测试不执行（变异钉：删该分支 ⇒ 重复执行 ⇒ 红） |
| T6 | 测试 FAIL ⇒ `project_tests_failed` charged + 不写 origin（变异钉：删 origin 撤销 ⇒ 红） |
| T7 | 超时 ⇒ `project_tests_timeout` **uncharged** + rc=2 |
| T8 | `--dry-run` ⇒ 不执行（变异钉：删 dry-run 判断 ⇒ 真跑 ⇒ 红） |
| T9 | 审查已 FAIL ⇒ 不执行 |
| T10 | `--no-project-tests` ⇒ 不执行 + attempts 有 `project_tests_skipped` 留痕 |
| T11 | 命令去重与 `render_tour` 口径一致（防第二份实现漂移） |
| T12 | Windows：`./gradlew test` / `npx` 走 `subprocess_target`（CI windows job 断言） |

---

## 5. 证伪条件

1. **`--no-project-tests` 被常规使用**：连续 3 个采纳仓的实际使用里该逃生阀成为肌肉记忆 ⇒ 说明代价超收益，应改默认关。
2. **超时命中率 > 20%** ⇒ 全量执行不现实，应改为收窄（那时才值得把框架知识塞进 adapters）。
3. **测试绿但代码有问题的情况没减少** ⇒ 说明测试覆盖不足，加门是治标。

### 5.2 900s 依据（修正 v1 的薄弱论证）

v1 用「本仓全量 pytest 8:41 ≈ 521s」论证——但**本仓自身按机制会 SKIP**（仓库根无 `.adapter-out/`、无 `product/stack-profile.yaml`），证据与机制不匹配。修正为：900s = 采纳仓典型全量测试时长的保守上界，且**由 `--test-timeout` 可覆盖**；上线后按 §5.2 的命中率观测校准。

### 5.3 子进程树（补 P2-5）

`subprocess.run(timeout=)` 只杀直接子进程，pytest/npx 会留孤儿。**处置**：POSIX 用 `start_new_session=True` + 超时后 `os.killpg`；Windows 用 `CREATE_NEW_PROCESS_GROUP` + `taskkill /T`。仓内先例：`_support/backend_exec_v2.py` 当前也未处理，本 RFC **如实登记为已知盲区**，不假装解决（若要一并修，属另案）。

---

## 6. 待评审确认（v2 新增/保留）

1. **§2.3 跳过规则**：`--check-cmd` 存在时跳过项目测试——是否过于激进？（替代方案：命令串归一化后相同才跳过）
2. **§2.6 charged 归属**：`project_tests_failed` 扣预算导致「两次红锁 rc=3」是否合适？还是该像 `project_tests_dirty` 一样 uncharged？
3. **§2.4 scope 外脏面只 WARN**：会不会漏掉真实的污染？
4. **§5.3 子进程树**：登记为盲区是否可接受，还是必须本批解决？

---

## §评审记录

### 第一轮（v1 → v2）

**形态**：`tech-proposal-reviewer` 单评审人一轮对抗评审（模型见会话记录）。
**结论**：**需重大调整**（P0×5 / P1×10 / P2×5，12 条必修全采纳）。

| 必修项 | 处置 |
|---|---|
| M1 数据源改 `.adapter-out/tests/<app>.json` | ✅ §2.1 |
| M2 重写 §2.3 + 消除重复执行 | ✅ §0.1 + §2.3 |
| M3 `shell=False` + 白名单 | ✅ §2.2 |
| M4 脏面处置 | ✅ §2.4（+ 确认 `.gitignore` 已含 pytest 缓存） |
| M5 审暂存区 vs 跑工作树 | ✅ §2.4 第 3 条（scope 内 FAIL） |
| M6 落点定死 + dry-run/PENDING/已红 | ✅ §2.7 + §2.9 |
| M7 cause 词表 + origin 顺序 | ✅ §2.6 |
| M8 三态细分 | ✅ §2.1 |
| M9 三条执行路径裁决 | ✅ §2.5 |
| M10 Windows + 契约引用修正 | ✅ §2.2 + §4.1 T12 + §4 契约行 |
| M11 既有钉子同步 | ✅ §4.1 |
| M12 默认关先观测 | ⚠️ **未采纳**：维护者已明确「跑测试没毛病」，默认开；但 `--no-project-tests` 留痕已补（§2.8） |

### 第二轮（v2 → 撤回）

**形态**：`tech-proposal-reviewer` 第二轮对抗评审（fresh context）。
**结论**：**仍需重大调整**（P0×5 / P1×12 / P2×12）。**5 条 P0 中 3 条会让功能静默失效或锁死任务**——这是决定收窄的关键。

| 编号 | 问题 | 为什么致命 |
|---|---|---|
| C1 | `project_tests_skipped` 写的「退出码 0」不存在 | `workflow_causes.py:100-104` 只返 1/2/3；`tests/test_atlas_workflow.py:3392-3405` 遍历全词表断言该映射 ⇒ **落地即红** |
| C2 | `command_undetermined` 不可判定 | `adapters/tests.py:206-214` 的 payload 无 `conflicts` 字段，冲突只在 stderr ⇒ 三态无法从快照判定 |
| C3 | 「测试必须在 origin 之前」是空门 | `workflow_receipt.py:88` 默认 `shadow`，`workflow_finish.py:1219` 的 `validate_workflow_origin` **只在 enforce 分支调用** ⇒ 默认配置下不写 origin 也拦不住 finish |
| C4 | §2.2 代码块零异常兜底 | 命令不在 PATH ⇒ 未捕获异常 ⇒ `record_attempt` 不执行 ⇒ **预算门被静默绕过** |
| C5 | scope 外只 WARN 方向反了 | `workflow_finish.py:776-790` 的 `freshness_fail` 是 **charged** ⇒ verify 期 WARN 只是把红延后并**升级为扣预算** |

另有一条**功能级**缺陷：白名单写 `python -m pytest`（Windows 形态），而 `adapters/tests.py:54` 在 POSIX 上是 `python3 -m pytest` ⇒ **精确匹配不上 ⇒ 每次 verify 都 SKIP ⇒ 功能静默失效**，且会被 §5.1 的证伪条件误读成「用户不想要」。

**撤回决定（2026-12-20，维护者「按你建议的来」）**：不落地自动执行。理由：

1. **爆炸半径超收益**——治的病是「help 文案骗人」，代价是 13 项必修 + ~200 行 + 改 6 个契约文件 + 每轮评审都在发现新 P0；
2. **`--check-cmd "pytest"` 今天就能用**，没人被卡住，只是不知道要传——病是「骗」不是「缺」；
3. **Atlas 自己的立场**：`shared/independent-review.md:222/234` 把测试门划在目标项目侧；采纳仓的测试该在采纳仓自己的 CI 跑，Atlas 硬插一手还要替它处理 e2e、快照、覆盖率、进程孤儿。

---

## 7. 实际落地（收窄版，2026-12-20）

| 改动 | 载体 |
|---|---|
| `--check-cmd` help 从「执行确定性测试命令（如 pytest/npm test）」改为「执行确定性检查（工具链，如 lint / typecheck）；verify 默认不跑项目测试，命令见结论面的提示行」 | `scripts/atlas_workflow.py:1332-1338` |
| verify 子命令 help 去掉「与测试并轨」 | 同上 `:1332` |
| 只读提示函数 `project_test_commands` / `project_tests_hint`：从 `.adapter-out/tests/<app>.json` 读命令并去重（口径同 `refresh_structure::render_tour`），**只读不执行** | `_support/workflow_verify.py` 末尾 |
| verify 结论面输出提示行（**一律走 stderr**；传了 `--check-cmd` 则不提示） | `scripts/atlas_workflow.py:786-798` |
| 契约登记「verify ≠ 跑测试」+ 三条执行路径区分 | `shared/independent-review.md` §10.4 |
| 清 4 处仍在说「测试并轨」的活文档（派工单 / 任务卡 / usage / playground 脚本）——不清理则用户照样被骗 | `_support/workflow_dispatch.py:131`、`_support/workflow_plan.py:403`、`scripts/atlas_workflow.py:5`、`scripts/run_playground_full_workflow.py:119` |
| 测试 8 条（三态 / 跨 app 去重 / 坏 JSON fail-soft / `--check-cmd` 抑制 / 只读零副作用）+ 变异钉（合并三态 ⇒ 红，已实测） | `tests/test_workflow_verify_test_hint.py` |
| JSON stdout 钉 1 条（提示混进 stdout ⇒ `json.loads` 抛错 ⇒ 红，已实测变异） | `tests/test_atlas_workflow.py::test_verify_json_stdout_stays_parseable_with_test_hint` |

**落地时踩到并修掉的回归（如实记）**：初版把提示行写进 stdout，直接打红 3 个既有 `--json` 钉子——`--json` 的 stdout 契约是单行合法 JSON。改为**一律 stderr**，并补上面那条 JSON stdout 钉防复发。

**零执行面、零 cause 词表改动、零 finish 连带、零契约新增字段。**

实际输出形态：

```text
项目测试：未执行。要跑：--check-cmd "npx vitest run" / --check-cmd "python3 -m pytest"
项目测试：未执行。适配器发现测试文件但未取定运行命令（后缀族与配置族冲突，见 refresh_structure 的 WARN）
项目测试：未执行（无适配器快照；先跑 refresh_structure --chain 才有命令可提示）
```

### 7.1 重开条件（若以后要做自动执行）

本 RFC 的设计记录（v2 的 13 项必修 + 两轮评审意见）保留完整，重开时直接续：

1. **finish 侧先有门**（C3）：`receipt_mode` 默认切 `enforce`，否则 verify 期阻断是劝告性的；
2. **e2e 必须先排除**（M7）：`classify()` 已产 `type`，默认只跑 `unit`/`integration`；
3. **失败先 uncharged**（M10）：观测假红率再议升档；
4. **进程组清理**（M12）必须本批做，不能登记为盲区。
