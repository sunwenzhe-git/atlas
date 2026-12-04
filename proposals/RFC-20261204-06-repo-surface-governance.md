# 仓库面治理：顶层白名单 + 重复正文登记 + shadow 扫描器

> 提案编号：`RFC-20261204-06`
> 提案作者：@maintainer
> 关联状态：已定案 (Accepted)（维护者选定「三层全建」）
> 影响范围：脚本工具 (scripts) | 核心契约 (shared) | 文档 (docs)
> 评审留痕：`REVIEW-20261204-06-repo-surface-governance.md`

---

## 1. 现象与取证 (The Problem & Evidence)

### 1.1 触发形态（抽象）

* **规则 / 环节**：仓库自身的文件与目录面——没有机器可读的「哪些顶层条目被允许、各自负责什么」登记。
* **触发时机**：新增/移动顶层目录、往契约面复制正文、清理历史脚本时。
* **具体行为**：靠人记忆与临场判断；`atlas docs check` / `atlas contracts check` 在源仓均 `N/A`
  （缺资产根的 `governance.yaml` / `contracts/expected.json`），无法直接复用采纳仓的治理链。

### 1.2 客观证据与日志 (Minimal Evidence)

**取证 A：上批扫描（commit `fcaf1f4`）**——全仓正文块去空白比对后，唯一真漂移是动词词表双实现，
已加对账钉；其余 6 类重复经判定为「薄封装 / 同原语 / 派生视图」，保留但**此前没有任何登记**。

**取证 B：本批暴露的两处既有红灯**（上一提交 `5475ee5` 引入，与本次治理直接同题）：

```text
$ python3 -m pytest tests/test_shared_kernel.py -q
AssertionError: 共享函数出现第二处定义（单源纪律被破坏）：
{'parse_block': ['scripts/decision_record_check.py', '_support/case_block.py']}

$ python3 -m pytest tests/test_canonical_consistency.py -q
AssertionError: code.md（被 2 处引用，例：tests/test_text_surface_usage.py:71）
```

一是同名函数第二实现，二是测试夹具写死了一个不存在的契约文件名——正是「文件/正文面无人对账」的直接后果。

**取证 C：根面实况**——20 个一级目录 + 13 个一级文件（不计 `node_modules`），无一张机器登记表（`docs/governance/` 本批新建）。

---

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)

三层，共用一个登记表与一个只读检查器：

* **L1 顶层白名单**：`docs/governance/repo-surface.json` 的 `top_level` 登记每个一级目录/文件
  （`kind` + 人读 `purpose`）；`scripts/repo_surface.py` 报告未登记 / 登记未落地 / `kind` 不符。
* **L2 重复正文登记**：`shared/single-source.md` §1 新增登记行（指向上述 JSON）；
  §3.1 新增「代码级重复：登记与判据」表，把已核的 `git checkout-index` 群、`sys.path` 引导样板、
  校验器结果对象等写清处置理由。
* **L3 重复正文扫描**：同一检查器扫活契约面 Markdown，按「去 fenced code / 去空白」归一后比对
  ≥120 字的段落；`duplicate_allow` 登记已判定保留的重复对。
* **接入**：`scripts/atlas_check.py --fast` 新增一行 `仓库面治理`，**shadow（只 WARN、不阻断）**；
  非源仓（无登记表）⇒ `SKIP`。

**为何单一脚本而不是三个**：L1 与 L3 共用同一份登记表与同一套遍历；拆成三个实现本身就是本次要治理的病。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)

* **最强反方**：登记表是又一份需要人工维护的清单，迟早腐烂；而 shadow 不阻断等于「没有牙」，
  新增的顶层目录照样能悄悄通过——这与不做没有区别，还多了一份要维护的文档。
* **为何仍成立**：腐烂由**测试面**兜住——`tests/test_repo_surface.py::test_source_repo_surface_is_registered`
  在每次全量测试里比对「实际根面 ⇔ 登记表」，新增未登记顶层条目即**红**（这是硬门，不是 shadow）。
  shadow 只约束 `atlas_check` 的 WARN 行，目的是**首日不与并发会话的未提交改动互相阻塞**。
* **证伪条件**：若连续两个模型代际内，`python3 scripts/repo_surface.py --root .` 恒为 0 未登记、
  且维护者评审确认「新增条目都能被自然登记、从未发生漏登记告警」⇒ 本机制是空转，应降级为纯文档并从
  `atlas_check` 摘除（命令与预期：`python3 scripts/repo_surface.py --root .` 期望 0；若无任何命中即空转）。
* **其他备选（否决）**：直接启用 `atlas docs check` 的 `governance.yaml` 路径——源仓无 `product/` 资产根，
  语义错位，且会把采纳仓治理链的必填前置强加给源仓。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)

* **兼容性**：仅源仓生效；采纳仓装配态无 `docs/governance/repo-surface.json` ⇒ `SKIP`，旧资产零影响。
  注意 `scripts/repo_surface.py` 会随 `scripts/` 整目录装配进采纳仓，但无登记表时在 `check_repo_surface`
  的入口即 `SKIP`、不加载、不执行（登记表在 `docs/`，不在 `install.py pkg_dirs` 内，不会随装配下发）。
* **新增必填前置（T3）**：无。未在 `validators/` 或 `_gate_preconditions` 新增任何必填字段/前置。
* **耗时**：`--fast` 多一次约 95 个 Markdown 文件的遍历，毫秒级；不改变任何既有判据与阈值。
* **长期维护成本**：两层维护面 = 一张 JSON 登记表（新增顶层条目时补一行）+ 一张 §3.1 重复登记表
  （出现第 N 处代码级重复时复核）。生命周期到「仓库面稳定到不需要白名单」为止，届时按证伪条件降级。
* **影子期**：L1/L3 在 `atlas_check` 里只 WARN；升级为 FAIL 需另行拍板（届时须补 M 系列变异钉与门册登记）。

---

## 3. 改动面清单 (Affected Surface)

- [x] **契约/文档**：`shared/single-source.md`（§1 登记行 + §3.1 代码级重复登记）、`docs/governance/repo-surface.json`（新建）
- [x] **代码逻辑**：`scripts/repo_surface.py`（新建，只读检查器）、`scripts/atlas_check.py`（新增 `check_repo_surface` 编排与 `--fast` 调用）
- [x] **测试防线**：`tests/test_repo_surface.py`（新建，14 条：绿基线 + 未登记/缺失/kind 不符/重复正文/阈值默认/fence 含空行/豁免与指纹/shadow-strict/无登记表 SKIP/atlas_check 接线）
- [x] **门册登记**：`shared/gates.md` §2.2 新增 `仓库面治理` 编排门行（编排门行 10→11）；`docs/map/index.md` 叙事清单与 `docs/map/atlas-map.html`「11 编排门行」同步
- [x] **既有红灯的最小修复**：`scripts/decision_record_check.py`（`parse_block` → `parse_yaml_block`，消除与内核的同名第二实现）、`tests/test_text_surface_usage.py`（夹具改指真实 `shared/global-rules.md`，消除悬空引用）
- [x] **派生计数**：`docs/map/index.md` / `docs/map/gates.md` / `docs/map/atlas-map.html` / `shared/gates.md`（`ledger_snapshot --write` + `refresh_count_anchors --write` + `test_map_anchors --fix` 机械写回，测试文件数 121→122、`atlas_check.py` 行数 1322→1358）
- [ ] **留出验证（§4.5）**：不适用（见下）
- [ ] **版本装配**：不涉及

---

## 4. 验证与测试结果 (Verification)

```bash
python3 -m pytest tests/test_repo_surface.py -q
# 14 passed

python3 -m pytest tests/test_shared_kernel.py tests/test_canonical_consistency.py \
  tests/test_decision_record_check.py tests/test_text_surface_usage.py -q
# 59 passed（两处既有红灯已修）

python3 scripts/atlas_check.py --fast
# ... ok  仓库面治理  顶层白名单与重复正文均无未登记项
# OK

python3 scripts/ledger_snapshot.py        # 派生数字：全对齐
python3 tests/refresh_count_anchors.py    # 计数锚：0 处待写（已对齐）
python3 tests/test_map_anchors.py -q      # docs/map 锚门：全绿
```

* **测试结果**：`73 passed, 0 failed`（上述合并口径）
* **全量套件（最终树 `5b089c2`）**：`pytest tests/` = `2885 passed / 1 flaky`；唯一失败
  `test_guarded_continuation::test_gc_bun_fake_host_full_loop` 单跑 3/3 通过，判 flaky（详见 REVIEW §3）。
* **Tier A（`skills/` 改动）**：已取得。`atlas eval host`（`--strict`，retries=1）在
  `atlas-playground` 上实跑 `3136c44` → `808aaaf`（`808aaaf` 已含本提案 `4a57399`）：
  `pass2pass=5 / pass2fail=0 / fail2fail=0 / new_red=0`，`gate_green 14 → 14`（两侧 rc=0）。
  证据：`atlas-playground/.atlas/runs/eval-host/{summary.md,ledger.json}`（2026-12-04T17:34:18+08:00）。
* **自检结论**：`OK`

### 4.5 留出验证（系统性修复必填；`RFC-20261026-03`）

* **触发面核对**：(a) 非系统性修复——无 `bugs.md` 同根引子族锚；并行双评（同一冻结输入）两份均为
  「有条件通过」，findings 属本新增代码的常规评审，不构成 D156 的「≥3 条重复 finding」系统病。
  (b) 两条原始命令输出如下：

```text
$ git diff --name-only HEAD
docs/map/atlas-map.html
docs/map/gates.md
docs/map/index.md
duty-review/QUEUE.md
proposals/RFC-20261204-03-onegate-prompt-absorption.md
scripts/atlas_check.py
scripts/decision_record_check.py
shared/gates.md
shared/single-source.md
skills/atlas-apply/SKILL.md
skills/atlas-e2e/SKILL.md
skills/atlas-prd/SKILL.md
tests/test_text_surface_usage.py

$ python3 scripts/closeout_derive.py --diff-base HEAD
本清单不含语义触发行，正文自查
本轮改动 19 个文件（atlas 自有对账面 12 个；业务面 7 个，只计条数）
[自动] 步骤 1 —— 触发：任一工作单元收尾；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩；改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 1）
[自动] 步骤 2 —— 触发：改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 2）
[人工] 步骤 3 —— 触发：改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 3）
[人工] 步骤 5 —— 触发：改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 5）
[人工] 步骤 7 —— 触发：改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 7）
```

  注：上列 `duty-review/`、`proposals/RFC-20261204-03-*`、`skills/atlas-{apply,e2e,prd}/SKILL.md`
  属并行会话的未提交改动，不在本提案切片内。本提案自身路径 = 新增 `docs/governance/`、
  `scripts/repo_surface.py`、`tests/test_repo_surface.py`；改 `scripts/atlas_check.py`（新增 shadow 行）、
  `scripts/decision_record_check.py`（函数改名）、`shared/single-source.md`、`shared/gates.md` §2.2
  （只加编排门行）、`tests/test_text_surface_usage.py`（夹具改指真实文件）、`docs/map/*` 与
  `shared/gates.md` 的派生计数机械写回。`check_repo_surface` 是 **shadow（只 WARN，不 FAIL）**，
  未改任何既有判据或阈值；不落在 DR4 段级锚路径族。
* **留出集**：不适用（新增观测面 + 两处既有红灯最小修复，非系统性修复）。
* **pre-fix 红 / post-fix 绿**：不适用。
* **反面包**：`atlas_check --fast` 在源仓为 `OK`；采纳仓无登记表走 `SKIP`。
* **三态结论**：`不适用`（新增 shadow 观测面 + 两处既有红灯的最小修复）。
* **评审与合流**：并行双评（同一冻结输入）两份均为「有条件通过」，无 P0。P1 已修：
  ① L3 先切段后剥 fence ⇒ 改为**整篇先剥 fence 再切段**（新增含空行代码块回归钉）；
  ② `duplicate_allow` 只按文件集合豁免 ⇒ 增加**正文 sha256 指纹**（换正文必重报）；
  ③ §2.2 未登记新门 ⇒ 补门行并同步「11 编排门行」；④ §4.5 证据不全 ⇒ 本节补原始输出。
  P2 中默认阈值、fence、接线已加钉；条目形状与非 UTF-8 输入已收口。

---

## 5. 后续（不在本提案内）

* L1/L3 影子期观察：若长期 0 告警且确认无价值，按 §2.2 证伪条件降级。
* 升级为阻断门（`FAIL`）需另立提案：补 M 系列变异钉、登记门册、评估对并发会话的影响。
