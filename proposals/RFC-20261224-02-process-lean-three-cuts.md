# RFC-20261224-02 · 流程减负：复核收窄 · 发版不重复本地全量（第三刀已随 RFC-20261224-03 落地）

- **状态**：**已落刀（2026-12-25，提交 `cb3cc7a`）**（r1→r3 双评全通过〔r3 复核 A/B 均「通过」〕；维护者 2026-12-25「落」拍板；落刀记录见 §6）
- **日期**：2026-12-24 · **owner**：@sunwenzhe
- **依据**：维护者 2026-12-24「可以」（对「三刀写成一张流程减负 RFC 走评审」）；A `proposals/REVIEW-20261224-02-a-process-lean-three-cuts.md`、B `proposals/REVIEW-20261224-02-b-process-lean-three-cuts.md`（r1）；r2 复核留痕见 §6；`skills/atlas-issue-fix/SKILL.md:63-68`；`~/.agents/skills/project-release/SKILL.md:38`；`scripts/release.py:484-516`；`scripts/preflight.py:236-241`；`.github/workflows/tests.yml`（D238 后 `posix` / `windows` 两 job、三轨 `REQUIRED_CI_JOBS`）；`6f970f8`（D238）
- **分诊**：路径=慢车道方案｜改动面=慢车道｜依据=触 `skills/`、`scripts/preflight.py`、`scripts/release.py`（一处参数）、`tests/`、用户级 project-release 技能
- **决议记录**：不适用（非门类：刀 1 改 skill 条文；刀 2 给 `preflight.py` 加 opt-in 旗标 `--require-tests` + `release.py` 传该旗标；不新增门、不将 WARN 升 FAIL）
- **基线**：HEAD `6f970f8`（r1 撰写基线 `f9ecf59` → r2 `a64792a` → r3 `6f970f8`〔并行 D238：CI 去 macOS 轨，发版闸改三轨〕；工作树仅本 RFC 与 REVIEW 留痕未跟踪）
- **档位 / 车道**：流程减负，**慢车道**
- **触发**：维护者 2026-12-24「可以」
- **双评留痕**：r1 A `proposals/REVIEW-20261224-02-a-process-lean-three-cuts.md`（修后通过，0C+6M+9m）／B `proposals/REVIEW-20261224-02-b-process-lean-three-cuts.md`（不通过，2C+5M+6m）；r2 复核 A「修后通过（0C+1M+4m）」／B「修后通过（2 必修：B-M6/B-M7）」；r3 复核 A「通过」／B「通过」（余措辞级 3 条，已随文修）

---

## 1. 现象与取证

### 1.1 今天 issue #120 全链的实账（2026-12-24，会话实测）

| 段 | 墙钟 | 备注 |
|---|---|---|
| r1 A/B 双评（并行） | ~10 分 | 各 42–52 次工具调用、2.2–2.6M token |
| r2 复核（两路 fresh 评审人，并行） | **A 32.5 分 / B 43.4 分** | 各 55 / 69 次工具调用、2.4M / 3.7M token |
| 本地全量 `pytest tests/` | **9:02 × 3 次** | 主落刀 3198 passed → r2 补口 3200 passed → 发版 `--check --full-tests` |
| 三层联动（机械刷新） | 3 轮手写 | 夹具重录 2 轮 + 用例数锚/地图锚/变异上限/行数锚手改 |
| （偶发）子代理额度撞限 → 换模型 → 重跑 | ~55 分 | 另记：非流程成本 |

**合计约 4 小时+**。可结构性压缩的三项：复核、本地全量重复、机械联动（后者已由 RFC-03 落刀解决）。

### 1.2 规则 / 代码位置（r3 时点 `6f970f8`）

| 位置 | 现文 / 现状 |
|---|---|
| `skills/atlas-issue-fix/SKILL.md:67` | 「修订后复评，直至两路结论为『通过』或『修后通过』」——**未界定复核广度**，默认被做成第二次全量双评 |
| `~/.agents/skills/project-release/SKILL.md:38`（atlas 节第 3 步；真实文件，`~/.zcode/skills/project-release` 为软链） | 「改核心代码时 `--full-tests`」——本地全量与发版闸 CI full-suite **同一判据重复跑** |
| `scripts/release.py:484-516` `run_test_suite` | 默认：canonical + `preflight.py --base <上一 tag>` 按改动挑测试；`--full-tests`、`full or not base`、或 preflight rc==2 时退全量 |
| `scripts/preflight.py:236-241` | `if not selected:`（全部无覆盖、无任何可运行测试）⇒ 打印「未验证，不要当成通过」却 **`return 0`** ⇒ `release.py` 当成批次预检通过（A-m1 缺口） |
| `.github/workflows/tests.yml`（D238 / `6f970f8`） | 发版闸 CI **三轨**：`POSIX batch preflight` / `Windows smoke (Git Bash / CLI)` / `Windows native (PowerShell, no bash)`（`REQUIRED_CI_JOBS` 三条）；**macOS 轨已删**——macOS 全量由批末本地全量（`ATLAS_TEST_ENV=macos`）承担；push/PR 轨的 POSIX job 以同一入口跑 `preflight.py`（普通步骤，非零即红） |
| `tests/test_map_anchors.py` | `f9ecf59` 上 `--fix` 只有 `fix_drifts`（行号/符号锚）；`fix_linecounts` 是 `943de80`（RFC-03）新增，现 `--fix` 两件都有 |
| 机械联动（夹具重录 / `〔数:〕` / 锚） | **已由 `943de80` 的 `scripts/sync_artifacts.py` 覆盖**（四类对齐 + `--check`；`AGENTS.md` 指针已加；已入 `pkg_digest.NON_ASSEMBLED_SCRIPTS`） |

### 1.3 病根归纳

1. **复核无广度定义 ⇒ 第二次全量双评**：r1 已审 RFC 文本；r2 复核本应是「处置 + 修订/实现 diff + 验证」，实际变成两路 fresh 评审人从零再读全仓（55–69 次工具调用、32–43 分钟）。
2. **同一判据的两次全量 + 一个假绿缺口**：批末本地全量（AGENTS 规定，含 macOS）已够；发版 `--check --full-tests` 又与 CI 三轨 full-suite（POSIX + Windows×2；发版闸 dispatch 的同一套全量 + artifact 校验）重复（每次 9 分钟）。且 `--check` 默认依赖的 `preflight.py` 在「无可运行测试」时 rc=0，存在「未验证却放行」缺口（A-m1）；该 rc 语义又被 CI push/PR 轨共用，收紧必须做成 **opt-in**（A-r2-M1 / B-M6）。
3. ~~机械联动只有手规程~~ → 已由 RFC-20261224-03 的 `sync_artifacts.py`（`943de80`）解决，**不再属本 RFC**。

---

## 2. 决策

### 2.1 刀 1：r2 复核 = 窄复核（处置清单 + 自批基线 diff + 验证）

**复核输入五项（派工单写明）**：

1. r1 的 findings 清单（REVIEW 留痕文件）；
2. RFC §6 的 r1 处置表（逐条：已处置 / 未处置 / 部分）；
3. **自批基线的全部 diff**：`git diff <批基线>..<复核时 HEAD>`（先 `--stat` 清单，再按处置读 hunk）——**批基线 = r1 留痕 / 派工单里记录的 `git rev-parse HEAD`**（r1 开工即记；**不用 tag**）。示例：RFC-01 批（`3531889..607a439`，21 文件 +1153/−42）；本 RFC 自身 r1 基线 `f9ecf59`。r1 审的 RFC 文本常未提交 ⇒ RFC 文本修订对照 = §6 处置表 + r1 REVIEW 留痕（逐条比对，不要求 `git diff`）；实现提交走 git diff；
4. 新增 / 改动的测试用例（哪些断言钉住哪条处置）；
5. 落刀记录（变异证明 / 验证数）。

**复核动作**：

- 逐条核对处置（已处置 / 未处置 / 部分）；
- **diff 中与处置或 r1 finding 均无对应关系的新增 hunk 单列复核**（防顺手改无关行，A-m7）；
- **跑本批相关测试 + 对新增纯函数做最小 `/tmp` 探针**（A-m8；今天 N1、B-M-j1 都是靠探针/直喂发现的，只读 diff 不会自动暴露）；
- **以五项为界；需要时按 finding 定向取证，不扩为全仓复读**（A-m9；与 §2.2 B 路职责不冲突）；
- 产出：① 处置核对 ② 五项范围内的新 Critical / Major ③ 范围外发现的系统性大洞单列「范围外提示」（由维护者定是否升级为全量复核，评审不自行扩张）。

**落地面**：`skills/atlas-issue-fix/SKILL.md`：
- §2.3 第 3 条「修订后复评」扩写为：复核范围 = 五项（上列）；复核须跑相关测试与最小探针；范围外只报不查；
- §2.2 双评派工处加一句：r2+ 复核派工单写明上列五项，不做全仓复读探索。

不设机器门 / 不设工具调用硬预算。

**边界（如实）**：r1 只审 RFC 文本（未看实现）；复核的「实现 diff」就是新代码初见的全部面（RFC-01 批 `607a439` 的 21 文件；r2 发现的 N1 落在该 diff 内——A 路已核对成立）。

### 2.2 刀 2：发版不再重复本地全量 + 补「无可运行测试」假绿口（opt-in，不伤 CI）

**(a) 技能文案**（`~/.agents/skills/project-release/SKILL.md` atlas 节第 3 步，一处；真实文件、`~/.zcode/skills/project-release` 软链，单源）：

> 测试：`release.py --check`（默认：canonical + `preflight.py --base <上一 tag>` 按改动挑测试；release 侧已自动带 `--require-tests`——无可运行测试即退全量）；**默认不加 `--full-tests`**——完整全量由发版闸 CI 三轨 full-suite（POSIX + Windows×2；D238 后无 macOS 轨）与批末本地全量（`ATLAS_TEST_ENV=macos`，AGENTS 既有）共同承担；仅当手工发版（无 CI 闸）或想本地先全量时才加 `--full-tests`。

**(b) 代码补齐（A-m1 → A-r2-M1 / B-M6 改 opt-in）**：
- `scripts/preflight.py` 新增显式旗标 **`--require-tests`**：带旗标且 `not selected`（没有任何可运行测试）⇒ 文案「未验证，按无法界定处理（exit 2）」+ **`return 2`**；**不带旗标（CI push/PR 既有入口）保持 `return 0` 原语义**；`--list` 仍 `return 0`。模块 docstring 的「退出码」句同步补（A-r2-m2）。
- `scripts/release.py`：`run_test_suite` 调 `preflight.py` 时**只加 `--require-tests` 一处参数**（其余选择逻辑 / `--full-tests` / `full or not base` / rc==2 退全量 / docstring 示例**均不动**）。效果：发版本地 `--check` 遇到「无可运行测试」自动退全量（约 9 分钟），不静默零测试放行；**CI push/PR 轨不受影响**（无旗标）。

**(c) 不改**：`AGENTS.md` 批末全量（每批唯一本地全量，含 macOS）；`scripts/release.py` 除上列一处参数外全部；CI workflow 三轨判据；`release.py` docstring 的 `--auto --full-tests` 示例（保留为应急示例，差异登记 §5，B-m4）。

**对价如实**：纯 `proposals/` / 纯 docs 批次发版在本地 `--check` 现在会自动退全量（约 9 分钟）；比「未验证却放行」贵，可接受。

### 2.3 刀 3：撤回，归属 RFC-20261224-03（`943de80`）

- 并行批次 RFC-20261224-03 已落刀 `scripts/sync_artifacts.py`：四类机械对齐（四轨夹具 + `baselines.collected` / `〔数:〕` 占位〔含 `DESIGN.md` 与 `docs/map/*`〕/ `fix_drifts` / `fix_linecounts`〔`tests/test_map_anchors.py --fix` 同步调用〕）、`--check` 只报（有漂移 exit 1）、前置失败 exit 2；已入 `pkg_digest.NON_ASSEMBLED_SCRIPTS`；`AGENTS.md` 指针已加。**本 RFC 不再新增 `refresh_test_anchors.py`、测试文件与任何连带改动面**（B-C1/A-M1）。
- 该工具既有边界（A-M3 指出；**本 RFC 明确不做**，归属 RFC-03 工具面）：`sync_artifacts.py` 现只同步 `baselines.collected`，**不重算 `accepted_skips`**（对 `tests/platform_skips.json` 模块级 skip entry 对应模块新增测试时须手工 +1，否则 `test_platform_skips` 红）；`triggered_runtime_guards` 亦由审计运行产生。`source_commit` 等既有夹具键的保留以工具实现为准（A-m5）。

### 2.4 明确不做

- 不设复核机器判据 / 工具调用硬预算。
- 不改 `scripts/release.py` 除 `--require-tests` 一处参数外的任何逻辑（`run_test_suite` 选择逻辑、`--full-tests` 旗标、docstring 示例）。
- 不改 `AGENTS.md` 批末全量、不改 CI workflow（含 D238 的三轨形态）。
- 不新增脚本 / 测试文件（刀 3 已撤回）；不改 `scripts/sync_artifacts.py`、`tests/test_map_anchors.py`、`pkg_digest.py`、四轨夹具 schema。
- 不加 `DESIGN.md` §12 决策行（非设计冲突裁决）；不触 `shared/gates.md` 登记行（无新门、无新 M 钉；`preflight.py` 只在 D225 行作文件名出现，无判据列）。

### 2.5 最强反方与证伪条件

**最强反方**：

> 刀 1 收窄复核范围，会漏掉「r1 没看见、r2 才看见」的系统性大洞——今天的 N1 正是 r2 复核挖出来的。
> 刀 2 去掉本地全量，等于把全量失败推迟到推 tag 后的 CI；且 preflight 收紧后纯文档发布反而多跑 9 分钟全量。

**回应**：
- 刀 1 的复核范围**包含自批基线的全部 diff**（今天 `3531889..607a439` 的 21 文件 1153 行，N1 就写在 `_delta_section_span` / `no_fact_delta_declared` 的实现里），并要求跑相关测试 + 最小探针；限制的是「全仓漫游复读」（55–69 次工具调用的大头），不是「只看处置表文字」；范围外发现仍允许单列上报。
- 刀 2 仍保留本地两道闸（canonical + 批次预检；`preflight` 是同一改动的测试映射），CI 三轨 full-suite + 批末本地 macOS 全量兜底；`--full-tests` 仍是显式应急开关。去掉的是**同一判据的第二次本地执行**；`--require-tests` 把「无可运行测试」从假绿改成退全量——多 9 分钟换「不静默零测试放行」，值；且 opt-in 不伤 CI。

**证伪条件（`discriminating_check` 形态）**：

1. 复核按五项收窄后 2 个批次内，出现「r2 复核（五项范围内）未报、之后又在 r1 处置范围外暴露的 Critical/Major」（证据：该批 REVIEW-*-r2 + 之后修复的 RFC/issue）⇒ 判刀 1 过头，恢复全量复核；
2. 去掉 `--full-tests` 后，出现「本地 `--check` 绿而 CI 三轨红，且红因是改动相关测试（非环境/队列）」≥1 次 ⇒ 判刀 2 过头，恢复本地全量；
3. 登记位置（落刀时经 `atlas_ledger.py append`）：`duty-review/QUEUE.md` 观察室一行——owner = 维护者；补验期限 = 2027-03-31；升室判据 = 上两条件任一命中 ⇒ 回退对应刀；出室判据 = 至 2027-03-31 零命中 ⇒ 归档；车道 = 【慢车道：契约/门禁面】。

---

## 3. 机器契约与改动面

| 文件 | 改动 |
|---|---|
| `skills/atlas-issue-fix/SKILL.md` | §2.2 派工一句（r2+ 复核以五项为界、不做全仓复读）+ §2.3 第 3 条扩写复核范围/验证动作/范围外只报不查 |
| `~/.agents/skills/project-release/SKILL.md`（用户级技能，**非本仓**） | atlas 节第 3 步：默认不加 `--full-tests`；全量归 CI 三轨 + 批末本地 macOS 全量；手工发版例外 |
| `scripts/preflight.py` | 新增 `--require-tests` 旗标：带旗标且无可运行测试 ⇒ rc 2 + 文案；不带旗标 / `--list` 保持原语义（0）；模块 docstring 退出码句同步补 |
| `scripts/release.py` | `run_test_suite` 的 `preflight.py` 调用加 `--require-tests` 一处参数（其余不动） |
| `tests/test_preflight.py` | +1 用例：带 `--require-tests` 且全无覆盖 ⇒ rc 2 + 文案；不带旗标同输入 ⇒ rc 0（不回归）；`--list` 仍 0 |
| `tests/test_release_gate.py` | +1 用例：断言 `run_test_suite` 调 preflight 带 `--require-tests`（monkeypatch `run_cmd` 记录命令；若夹具过重则退为对调用行的源码断言） |
| 三层联动（由 `scripts/sync_artifacts.py` 对齐） | 新用例节点 +2 ⇒ 四轨夹具 `nodes` / `baselines.collected` 由工具按 live collected 重录（不手工拼） |
| `CHANGELOG.md` | `[Unreleased]` 一行（若落刀时已在 `v0.7.0-beta.5` 段则并入该段） |
| `duty-review/QUEUE.md` | 观察室：§2.5 两条证伪条件一行（落刀时） |

**不触**：`scripts/sync_artifacts.py`、`AGENTS.md`、CI workflow（tests.yml 三轨）、`shared/` 契约、`validators/`、`shared/gates.md`、`docs/map/*`（`preflight.py` 改动仅加分支与 docstring，行数/符号锚由 `sync_artifacts.py --check` 核；`test_preflight.py` / `test_release_gate.py` 无 `〔数:用例数…〕` token 与地图锚，实测）。

---

## 4. 验收与变异证明

### 4.1 回归断言（新增用例；红必须是断言失败）

1. `tests/test_preflight.py::test_require_tests_flag_makes_uncovered_batch_exit_2`：tmp 根 `--files scripts/brand_new.py --require-tests`（无 `--list`）⇒ `preflight.main(...) == 2`，输出含「未验证」「无法界定」；同输入**不带旗标** ⇒ `== 0`（CI 既有语义不回归）；同输入带 `--list --require-tests` ⇒ 仍 `0`（不回归既有 `test_uncovered_file_is_explicit`）。
2. `tests/test_release_gate.py::test_run_test_suite_passes_require_tests_to_preflight`：monkeypatch `release.run_cmd` 记录调用 → 断言 preflight 调用参数含 `--require-tests`（须同时让 `release._last_release_tag` 返回非空 tag，否则 `not base` 先退全量不触 preflight；若夹具过重，改为读取 `release.py` 调用行做源码断言）。
   既有 `tests/test_preflight.py` / `tests/test_release_gate.py` 全文件回归。

### 4.2 变异证明

本 RFC 不改门册登记的门 / 校验器判据、不新增门 ⇒ **无新 M 钉**（`--require-tests` 行为由 §4.1 用例钉住；`preflight.py` 不进 `shared/gates.md` 判据行）。

### 4.3 留出验证定档

- 触发 (a)：否（非单案 bug 修复；无 ≥3 重复 finding 的族锚）。
- 触发 (b)：核对——实测原始输出（`6f970f8` 树上）：

  ```
  $ git grep -n "preflight" duty-review/bugs.md
  （无输出；exit 1）
  $ git grep -n "skills/" duty-review/bugs.md
  （无输出；exit 1）
  ```

  `bugs.md` 六段同根归纳段无 `preflight` / `skills/` 路径族 ⇒ 不命中。落刀时贴 `git diff --name-only 6f970f8..<落刀 HEAD>` 清单（预期：`skills/atlas-issue-fix/SKILL.md`、`scripts/preflight.py`、`scripts/release.py`、`tests/test_preflight.py`、`tests/test_release_gate.py`、四轨夹具/baseline、`CHANGELOG.md`、`duty-review/QUEUE.md`、RFC/REVIEW）并复核仍不命中。
- 三态：**不适用（悬挂于 (b) 不命中）**；风险走 §2.5 证伪条件 + 观察行。

### 4.4 回归命令

```bash
ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest \
  tests/test_preflight.py tests/test_release_gate.py tests/test_platform_skips.py \
  tests/test_canonical_consistency.py -q
python3 scripts/atlas_check.py --fast
uv run --offline --no-project --python 3.12 --with pytest python3 scripts/sync_artifacts.py --check
ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q
```

---

## 5. 风险与兼容

- **刀 1**：收窄漏报风险见 §2.5 证伪条件；仅 skill 纪律句，无机器面、无机器门。
- **刀 2**：用户级技能改动只动 atlas 节第 3 步，hpe 节不动；`~/.zcode/skills/project-release` 是软链，改真实文件一处即生效。`preflight.py` 的收紧做成 **opt-in 旗标 `--require-tests`**，CI push/PR 入口语义不变（A-r2-M1 / B-M6）；`release.py` 仅加一处参数（放开「不改 release.py」一行）。**纯文档批次发版在本地 `--check` 会退全量约 9 分钟**（如实代价）。
- **`release.py` docstring 与 skill 默认口径差异**（B-m4）：docstring 的 `--auto --full-tests` 示例保留为应急示例，不改代码；skill 是默认口径单源。
- **`sync_artifacts.py` 既有边界**（A-M3，本 RFC 明确不做，归属 RFC-03 工具面）：`accepted_skips` 不重算——模块级 skip 对应模块新增测试时手工 +1。
- **无新门 / 无新 M 钉 / 不改契约判据**；实测 `atlas_defer.py report --unregistered` 对 r3 全文零命中。

---

## 6. 评审记录

### r1 → r2 处置（2026-12-24）

| 来源 | 编号 | 级别 | 处置 |
|---|---|---|---|
| A | A-M1 | Major | **采纳**：刀 3 撤回并归属 RFC-20261224-03（`sync_artifacts.py`，`943de80`）；§2.3 / §3 同步；r2 基线改 `a64792a` |
| A | A-M2 | Major | **随刀 3 撤回**（护栏判据矛盾消失） |
| A | A-M3 | Major | **随刀 3 撤回**；作为 `sync_artifacts.py` 既有边界登记（§2.3 / §5，`accepted_skips` 不重算）——本 RFC 明确不做 |
| A | A-M4 | Major | **采纳**：刀 3 撤回（`fix_linecounts` 归 RFC-03）；§1.2 改述 `--fix` 在 `f9ecf59` 与 `943de80` 的差异 |
| A | A-M5 | Major | **采纳**：批基线 = r1 留痕记录的 `git rev-parse HEAD`（**不用 tag**）；未提交 RFC 对照 = §6 处置表 + r1 REVIEW 留痕 |
| A | A-M6 | Major | **随刀 3 撤回**（dry-run 半写冲突消失） |
| A | A-m1 | Minor | **采纳**：刀 2 补 `preflight.py` 缺口（r3 已改为 opt-in `--require-tests`，见 A-r2-M1/B-M6）+ 对价修正 |
| A | A-m2–A-m6 | Minor | **随刀 3 撤回**（半写失败 / `count_collected` 同源 / `NON_ASSEMBLED_SCRIPTS` / `source_commit` / `--root` `--json` —— 均属 `sync_artifacts.py` 面） |
| A | A-m7 | Minor | **采纳**：§2.1 增「无对应处置的新增 hunk 单列复核」 |
| A | A-m8 | Minor | **采纳**：§2.1 增复核验证动作（跑相关测试 + 最小探针） |
| A | A-m9 | Minor | **采纳**：§2.1 / §2.2 措辞「以五项为界；定向取证不扩全仓复读」+ 派工句落 §2.2 |
| B | B-C1 | Critical | **采纳**：刀 3 撤回、归属 RFC-20261224-03（同 A-M1） |
| B | B-C2 | Critical | **采纳**：§1.2 修正——`f9ecf59` 的 `test_map_anchors --fix` 只有 `fix_drifts`（无行数/计数）；`fix_linecounts` 为 `943de80` 新增 |
| B | B-M1 | Major | **随刀 3 撤回**（不新增脚本 ⇒ 无须改 `pkg_digest`） |
| B | B-M2 | Major | **随刀 3 撤回**（无新门册行） |
| B | B-M3 | Major | **采纳**：§4.3 补触发面核对（+ 原始输出；落刀贴 diff 清单） |
| B | B-M4 | Major | **随刀 3 撤回**（`ledger_snapshot` targets / `DESIGN.md` 归 `sync_artifacts`） |
| B | B-M5 | Major | **随刀 3 撤回**（其注入点不存在）；刀 1 验证动作见 A-m8 |
| B | B-m1 / b2 / b3 / b6 | Minor | **随刀 3 撤回**（`source_commit` / Windows 归一化 / CLI 名 clash / 分区归属均属 `sync_artifacts` 面） |
| B | B-m4 | Minor | **采纳（§5 登记）**：`release.py` docstring 的 `--auto --full-tests` 示例保留作应急示例，与 skill 默认口径差异登记 §5（不改代码） |
| B | B-m5 | Minor | **采纳**：批基线改 r1 留痕 HEAD sha 并注明不用 tag（同 A-M5） |

### r2 → r3 处置（2026-12-24）

| 来源 | 编号 | 级别 | 处置 |
|---|---|---|---|
| A | A-r2-M1 | Major | **采纳**：`preflight.py` rc 收紧改 **opt-in `--require-tests`**（仅 `release.py` 传；CI push/PR 入口无旗标保持 rc 0）；§2.2(b)/§2.4/§3/§5 同步改述；§4.1 加 2 用例 + §4.4 命令 |
| B | B-M6 | Major | **采纳**：同 A-r2-M1（CI 第二消费者已堵）；CI workflow 不触 |
| B | B-M7 | Major | **采纳**：D238（`6f970f8`）后「CI 四轨」全部改「CI 三轨（POSIX + Windows×2）+ 批末本地 macOS 全量」；基线改 `6f970f8`；§1.2/§1.3/§2.2/§2.5/§5 同步 |
| A | A-r2-m1 | Minor | **采纳**：B r1 计数改 `2C+5M+6m` |
| A | A-r2-m2 | Minor | **采纳**：`preflight.py` 模块 docstring「退出码」句同步（§3 行内） |
| A | A-r2-m3 | Minor | **采纳**：§2.3/§5「登记以期另批」→「本 RFC 明确不做（归属 RFC-03 工具面）」 |
| A | A-r2-m4 | Minor | **采纳**：§4.3 贴原始输出（现贴 + 落刀重贴） |
| B | 备注（Minor） | Minor | **采纳**：§1.2「仅在 rc==2 退全量」补 `full or not base`；§2.1 示例注明属 RFC-01 批（本 RFC 基线 `f9ecf59`） |

### r3 复核（2026-12-24；A/B 均「通过」）

- 留痕：A `proposals/REVIEW-20261224-02-a-r3-process-lean-three-cuts.md`（通过）／B `proposals/REVIEW-20261224-02-b-r3-process-lean-three-cuts.md`（通过）。两路确认 A-r2-M1/B-M6（opt-in 旗标）、B-M7（D238 三轨口径）及全部 r2 minors 实质处置，r3 新增面（opt-in 旗标、`release.py` 一处参数、§4.1 两条用例、§6 表）无新 Critical/Major。
- 余措辞级 3 条随本批修：§2.2(a) 不把 `--require-tests` 写成可敲参数（release 侧自动带）；§5 字样 r2→r3；§4.1 用例 2 补「fake `_last_release_tag` 非空」提示。


### 落刀记录（2026-12-25）

- 提交 `cb3cc7a`（12 文件）：`skills/atlas-issue-fix/SKILL.md`、`scripts/preflight.py`（opt-in `--require-tests` + docstring）、`scripts/release.py`（一处参数）、`tests/test_preflight.py` +1、`tests/test_release_gate.py` +1、四轨夹具 + `platform_skips.json`（`sync_artifacts.py` 对齐 3216→3218）、`CHANGELOG.md`、`duty-review/QUEUE.md`。仓外：`~/.agents/skills/project-release/SKILL.md` atlas 节第 3 步（不进提交）。
- 验证：目标 `test_preflight + test_release_gate` 29 passed / 1 skipped；三件套 41 passed；`atlas_check --fast` OK；全量 **3208 passed / 10 skipped / 14 subtests**（8:10）。
- QUEUE：`RFC-20261224-02｜已拍 2026-12-25（原话「落」）｜待落` + 核销行已记；观察室「流程减负两刀的证伪信号」行已登记（§2.5 两条件）。
- 未推送（本地 main）。

