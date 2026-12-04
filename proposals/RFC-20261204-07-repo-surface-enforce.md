# 仓库面治理升级为 FAIL：把 shadow 观测面收成廉价阻断门

> 提案编号：`RFC-20261204-07`
> 提案作者：@maintainer
> 关联状态：已定案 (Accepted)（维护者拍板「升」）
> 影响范围：脚本工具 (scripts) | 核心契约 (shared) | 测试防线 (tests) | 文档 (docs)
> 上游：`RFC-20261204-06`（shadow 首版）；决策记录：`research/decisions/2026-12-04-repo-surface-enforce.md`

---

## 1. 现象与取证 (The Problem & Evidence)

### 1.1 触发形态（抽象）

* **规则 / 环节**：`atlas_check --fast` 是收尾时最便宜的整仓口径；`仓库面治理` 却只写 `WARN`。
* **触发时机**：新增/移动顶层目录、复制正文、清理历史脚本，而尚未跑全量 `pytest`。
* **具体行为**：未登记条目在 `--fast` 只出 WARN、整体仍 `OK`；发现点被推到全量套件的
  `tests/test_repo_surface.py`。

### 1.2 客观证据与日志 (Minimal Evidence)

影子期实测（注入仓库根空目录 `rogue/`，同一未登记条目）：

```text
$ mkdir -p rogue && python3 scripts/repo_surface.py
[WARN] 未登记：rogue
仓库面治理：发现未登记项（shadow：不阻断；确认后补登记或整改）
repo_surface_exit=0

$ python3 scripts/atlas_check.py --fast
  WARN 仓库面治理                      未登记 rogue（shadow：不阻断）
OK
```

`repo_surface.py` 自带 `--strict` 本可 exit 1，但 `atlas_check` 走的是 `check()` + 自写行，
所以**默认路径无牙**。RFC-06 §2.2 已预登记这一反方：「shadow 不阻断等于没有牙」。

---

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)

* `scripts/atlas_check.py::check_repo_surface`：有违规 ⇒ 写 `FAIL`（`atlas_check` 退出 1）；
  文案去掉「shadow：不阻断」。
* 检查器执行异常 ⇒ `FAIL`（fail-closed）：登记表在而检查器坏掉，属于「回执缺失」，
  不能退化成 WARN 假绿；非源仓（无登记表）仍 `SKIP`。
* `scripts/repo_surface.py` 的默认 shadow / `--strict` 语义**不变**（只读排查入口）。
* 不新增 `validators/` 必填前置，不改扫描面、`min_block_chars`、`duplicate_allow` 判据。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)

* **最强反方**：阻断会把「登记表没跟上」变成红灯，并行会话新增目录时互相阻塞；登记表
  本身可能腐烂。
* **为何仍成立**：① 阻断只发生在根面发生**未登记变更**时，正常改动不触碰根面；
  ② 登记成本是补一行 JSON，远低于全量套件成本；③ 全量测试早已把同一判据当硬门，
  升级只是把发现点前移，不新增判据面。
* **证伪条件**：干净仓被判 FAIL（假红）累计 ≥2 次，或注入未登记条目仍 exit 0（漏报）⇒
  回滚 WARN 并重开评审。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)

* **兼容性**：仅源仓；采纳仓装配态无 `docs/governance/repo-surface.json` ⇒ 入口 `SKIP`，零影响。
* **新增必填前置（T3）**：无。
* **耗时**：仍是 95 个 Markdown 的毫秒级遍历，判据不变。
* **并发**：升级后，并行会话往根面新增未登记条目会让 `--fast` 红。这是**期望行为**
  （先补登记再收尾），不是回归；冲突面由登记表单行化解。

---

## 3. 改动面清单 (Affected Surface)

- [x] **代码逻辑**：`scripts/atlas_check.py::check_repo_surface`（WARN → FAIL；异常 fail-closed）
- [x] **测试防线**：`tests/test_repo_surface.py` 增 M 系列变异钉（M291 FAIL 分支 / M292 `--strict` 退出码）
- [x] **门册登记**：`shared/gates.md` §2.2 `仓库面治理` 行由 shadow 改为 FAIL 语义，补 M 钉列
- [x] **决策记录**：`research/decisions/2026-12-04-repo-surface-enforce.md`（立项）
- [x] **派生计数**：按 `ledger_snapshot --write` / `refresh_count_anchors --write` / `test_map_anchors --fix` 机械写回（用例数 14→15、变异编号上限 M290→M292）
- [x] **留出验证（§4.5）**：pre-fix 红 / post-fix 绿 / 反面包通过（见下）

---

## 4. 验证与测试结果 (Verification)

```bash
python3 -m pytest tests/test_repo_surface.py -q
# 15 passed

python3 -m pytest tests/test_repo_surface.py tests/test_canonical_consistency.py \
  tests/test_map_anchors.py tests/test_ledger_snapshot.py -q
# 64 passed

python3 scripts/atlas_check.py --fast        # 干净源仓：ok 仓库面治理；exit 0
python3 scripts/atlas_check.py --fast        # 注入 rogue/：FAIL 仓库面治理；exit 1

python3 scripts/decision_record_check.py \
  --path research/decisions/2026-12-04-repo-surface-enforce.md
# [PASS] 0 份有违规
```

* **定向测试**：`tests/test_repo_surface.py` 15 passed；与 canonical / map_anchors / ledger 合并 64 passed。
* **变异钉四段协议**：
  * **M291**：把 `check_repo_surface` 的 FAIL 分支改回 WARN ⇒
    `test_violation_is_fail_not_warn` FAILED（`'WARN' == 'FAIL'`）；还原后复绿。
  * **M292**：把 `repo_surface.main` 的 `args.strict and not result["ok"]` 摘掉 ⇒
    `test_shadow_exits_zero_and_strict_exits_one` FAILED（`0 == 1`）；还原后复绿。
* **atlas_check --fast**：干净源仓 `ok` / exit 0；注入 `rogue/` 后 `FAIL` / exit 1（见 §4.5）。
* **全量套件**：`pytest tests/ -q` = `2887 passed, 10 skipped, 14 subtests passed`（851s，exit 0）。
* **Tier A（采纳面）**：`atlas_eval.py host --strict --retries 1`（base `HEAD` → cand `WORKTREE`）：
  `pass2pass=5 / pass2fail=0 / fail2fail=0 / new_red=0`，`gate_green 14 → 14`，exit 0。
  证据：`atlas-playground/.atlas/runs/eval-host/20261204-repo-surface-enforce/ledger.json`。
* **自检结论**：定向 + 全量 + 变异钉四段 + 留出三态全部通过；`atlas_check --fast` 干净仓 `OK`。

### 4.5 留出验证（系统性修复必填；`RFC-20261026-03`）

* **触发面核对**：(a) 系统性修复——同一根因（shadow 无牙）在 RFC-06 §2.2 与本次升级中被
  两次识别，按系统性修复补留出验证；(b) `closeout_derive --diff-base HEAD` 原始输出：

```text
本清单不含语义触发行，正文自查
本轮改动 6 个文件（atlas 自有对账面 3 个；业务面 3 个，只计条数）
[自动] 步骤 1 —— 触发：任一工作单元收尾；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩；改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 1）
[自动] 步骤 2 —— 触发：改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 2）
[人工] 步骤 3 —— 触发：改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 3）
[人工] 步骤 5 —— 触发：改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 5）
[人工] 步骤 7 —— 触发：改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 7）
```
* **pre-fix 红**：注入 `rogue/` 后 `repo_surface.py` 默认 exit 0、`atlas_check --fast` 仅
  `WARN` 且整体 `OK`（§1.2 原始输出）。
* **post-fix 绿**：同一 `rogue/` 下实测：

```text
$ mkdir -p rogue && python3 scripts/atlas_check.py --fast
  FAIL 仓库面治理                      未登记 rogue
FAIL
atlas_exit=1
```

* **反面包**：① 干净源仓 ⇒ `ok 仓库面治理` 且 exit 0；② 无登记表目录（非源仓）⇒ `SKIP`，
  `tests/test_repo_surface.py::test_missing_registry_is_skip_not_pass` 钉住 exit 0。
* **三态结论**：pre-fix 红、post-fix 绿、反面包不误伤 ⇒ `通过`。
* **评审与合流**：单点判据改动，按仓库慢车道补 M291/M292 与门册行；无新增语义判据。

---

## 5. 后续（不在本提案内）

* 影子期已在 RFC-06 观察；本提案关闭「升级需另立提案」的尾项。
* 若后续出现假红/漏报，按 §2.2 证伪条件回滚。
