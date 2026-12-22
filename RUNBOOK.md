# atlas 复现手册（RUNBOOK）

> **换工作区 / 重跑整个 atlas 时先读本文件**，按 §0 → §1 → §2 → §3 → §4 顺序执行。
> 只记**可操作步骤与前置**；设计依据见 `DESIGN.md`，执行契约见 `shared/` + `rings/*/reference.md` + `apply/reference.md`。

---

## 0. 前置：Node.js + Python 3.10+

Atlas 自带执行层（`atlas workflow`），**没有宿主执行器要安装或对齐版本**。只需：

```bash
node --version      # >= 18
python3 --version   # >= 3.10；旧版/缺失时自动降序探测 python3.15…3.10（Windows 用 python --version / py -3）
```

- 换机 / 换工作区后重做本步即可；不存在“全局 CLI 与项目 pin 版本对齐”的步骤。
- `atlas update` 只刷新 `.atlas/` 白名单子目录，`.atlas/tasks`、`.atlas/spec`、`atlas.config.yaml` 与 `AGENTS.md` 指针段不受影响。

---

## 1. 装配 atlas 包

```bash
atlas init --target <项目根> --dry-run   # 先看计划（或 bash install.sh --target <项目根> --dry-run）
atlas init --target <项目根>             # 实装
```

装：整包 → `<项目根>/.atlas/`；全量 `skills/*/` 副本 → 默认 `.agents/skills/`（若目标项目已存在 `.claude/skills/` 或 `.codex/skills/` 则一并同步）；资产根骨架（默认 `product/`，由 `atlas.config.yaml` 解析）；**执行层骨架**（`.atlas/tasks`、`.atlas/spec/structure`、`.atlas/spec/conventions`）；**项目接线**——`AGENTS.md` 的 atlas 指针段、extractor 测试配置、`.gitignore`、pi 宿主扩展（幂等；`--no-wiring` 可跳过）；并**清理历史单入口 `atlas` skill 与源包已不在列的 `atlas-*` skill**。

- 已装配过的目标默认走升级保护——更新使用 `atlas update`（或 `bash install.sh --update --target <项目根>`），新项目开户与 `--dry-run` 不受限。

- 「项目级资产更新」不再是补丁步骤：`atlas workflow plan` 把它写进任务卡，`atlas workflow dispatch` 把它写进派工单（决策 D64/D66）。
- 手动重放项目接线：

```bash
python3 patches/project-wiring/apply-wiring.py --target <项目根> --apply
```

---

## 2. 首建项目级资产（三环全量）

按 `结构 →产品事实→ E2E`：逐个触发 `atlas-structure` / `atlas-facts` / `atlas-e2e`，或用 `atlas-apply` 的 `all` 模式一次按序跑三环（**E1：原型环已移除**，2026-09-27；应然 UI 的 testid 应然随用例分片产出，见 `rings/e2e/reference.md` §4/§6.2）。

- **门控**：`product/facts/facts.md` §零若有待决策，产品事实只产全局、E2E 只落空骨架——先清零产品待决策再往下。
- 结构事实落 `.atlas/spec/structure/`；A（技术栈/启动）与 H（测试/运行）落项目根 `README.md`。

---

## 3. 接需求（需求式增量）

走 Atlas 执行层：先 `atlas workflow requirement --slug <slug> --text <需求正文>`（或 `--from-file`）建需求落点并置 `**状态**：已确认`，再 `atlas workflow plan --unit <需求ID> --requirement <需求落点> [--paths <glob...>]` 建卡（requirement 模式唯一入口：`--requirement` 必填且只收落点；默认一需求一卡；需求节点有 `split.md` 拆分声明时按组分卡：≥2 组 ⇒ `<需求ID>-01..NN`、1 组仍单卡 `<需求ID>`，条目只引用本节点 `items.md` 的 ID、依赖列写组 id），`atlas workflow dispatch` 出派工单（派工单只含任务卡 / AC / 受影响域 / 最小结构上下文与执行指令，**不含** `atlas-apply` 的 `apply` 指令）；跨环资产更新另由 `atlas-apply` 承接：

读需求卡 → 推导影响面 → 按 `facts → e2e` 增量更新 → 跑机器校验 → 写 `.atlas/tasks/<需求ID>/atlas-apply.md`。

随时可用 `atlas workflow status` 或 `atlas workflow progress --unit <任务ID>` 查看只读进度与下一步命令。

---

## 4. 收口

**收口按 `.atlas/shared/closeout.md` 逐步跑**（门自检 → 装配面核对 → 回灌登记 → 提交）；**门总账** = `.atlas/shared/gates.md`（一门一行、含显式盲区与取证等级；**不在表 = 不存在**）。

实现后：真实应用跑 E2E（**E1 单段**：`stack-profile.yaml` 的 `e2e.app_base_url`）→ 全 `green`（或 `blocked` 带原因）→ 显式刷结构事实（`python3 .atlas/scripts/refresh_structure.py --root . --chain`；facts 由 agent 维持、无适配器的仓追加 `--advance-baseline` 显式背书）→ `atlas workflow finish --unit <需求ID>`。finish **硬校验结构事实新鲜度**（baseline ≡ HEAD 且无非豁免未暂存/未跟踪改动；跳过刷新 ⇒ FAIL 带修复命令，`RFC-20261122-05`）。

- `e2e.app_base_url` 为空 ⇒ E2E 跑不起来：`atlas_check` 记 **`SKIP`**（显式可见跳过），**不得**当作已验收。真栈跑通前，E1 口径下的实现类工作无法验收。
- 首跑前先读 `rings/e2e/reference.md` §5.4 的**首跑分类协议**（mock 语义残留 / 命名漂移 / 真缺陷三分类，不分类不得批量回写状态）。

---

## 5. 状态自检（换机 / 接手先跑；**不在此处写死状态**）

状态随每轮变化，写死即过期（实例：本节曾是 2026-09-20 的快照，三轮后仍在报“四环已就绪 / 原型待跑”）。**当前进度与下一步的落点** = 项目内任务/评审记录，按当轮实际产出就近登记。

```bash
node --version && python3 --version             # 前置（§0）
ls .atlas/rings/                                # 期望：e2e facts structure（三环）
ls <平台>/skills/atlas-*                        # 期望：源包全量 atlas-* skill 目录
python3 .atlas/scripts/atlas_check.py --root . --fast   # 门一行一门：ok|FAIL|WARN|SKIP
```

- 结果里 `SKIP` 是**一等结论**（“未走到这一步”），不是通过；红/绿结论以门自己的输出为准。
- 接手 / 换机：`duty-review/env-reds.md` 的条目是**上一台机器**的状态；换机后同红不复现 ⇒ 按该文件 §3「换机后不复现」删行。

---

## 6. 改 atlas 包之后

- 改契约 / 模板 / 校验器：先改源包（canonical），再在目标项目运行 `atlas update`（或 `bash install.sh --update --target <项目根>`）。
- 跑回归：`npm test`（等价 `python3 tests/run_parallel.py`，单文件筛选用 `python3 -m pytest tests/test_<模块>.py -q`）+ `python3 scripts/atlas_check.py --fast`。
- 回归出红：先过 `duty-review/env-reds.md`（判定与登记口径见该文件 §1–§3）；命中既有环境红 ⇒ 引用 `ENV-xx`，不当本批引入；不命中 ⇒ 按新红排查，证明非本批引入后再登记。
- **容器与装配面是同一条判据面**：`install.py` 的自检只检查“它在装配时声称会落下的文件” ⇔ 包内确实存在（`tests/test_install_selfcheck.py`）。新增/删除包内件时它必须一起绿，否则新项目开户会以“装配失败”退出。

### 机器校验命令（改过 `product/` 后跑）

```bash
python3 .atlas/scripts/atlas_check.py              --root .         # 门总览（逐行读；SKIP 必须带原因）
python3 .atlas/validators/validate_stack_profile.py --root .
python3 .atlas/validators/validate_structure.py     --root .
python3 .atlas/validators/validate_facts.py           --root .
python3 .atlas/validators/validate_testids.py       --root .
python3 .atlas/validators/validate_e2e_index.py     --root .
python3 .atlas/scripts/gen_e2e_scripts.py           --root . --apply   # 需 e2e.app_base_url
python3 .atlas/scripts/refresh_structure.py         --root . --apply
```

---

## Guidance

换工作区重跑时**按 §0 → §1 → §2 → §3 → §4 顺序**；§0 只核对 Node.js / Python 3.10+。改动源包后跑 `npm test`（或 `python3 tests/run_parallel.py`）与 `python3 scripts/atlas_check.py --fast`。
