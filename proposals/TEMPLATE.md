# 提案标题：简明扼要陈述本次改动（如：支持 FastAPI 子路由嵌套提取）

> 提案编号：RFC-YYYYMMDD-序号（例如：`RFC-20261008-01`）  
> 提案作者：@GitHub用户名  
> 关联状态：草案 (Draft) | 已定案 (Accepted) | 已合并 (Merged)  
> 影响范围：核心契约 (shared) | 环契约 (rings) | 校验器 (validators) | 适配器 (adapters) | 脚本工具 (scripts)
>
> 评审留痕：`REVIEW-YYYYMMDD-NN-<主题>.md`（全档设计提案按 `KICKOFF-requirement-protocol.md` §4.1 附独立复述）
>
> **门类 RFC 附加义务（`RFC-20261223-03`）**：新增门或把 WARN 升为 FAIL 的提案，必须附一份 `research/decisions/<YYYY-MM-DD>-<主题>.md` 决议记录（`research/decisions/TEMPLATE.md`：`evidence_problem` / `sample_n` = 出生证，`falsification` / `deadline` / `stop_loss` = 出院证），并在正文引用其 id；非门类 RFC 写「决议记录：不适用（非门类）」。

---

## 1. 现象与取证 (The Problem & Evidence)

详细陈述你遇到的 Atlas 流水线缺陷、契约盲区或规则不合理之处。**必须带 atlas 侧的报错或最小复现取证，拒绝主观推测。只报设计问题：不写产品名、业务名词、真实数据、业务代码（`.atlas/shared/global-rules.md` §15 零业务上下文）。**

### 1.1 触发形态（抽象）
* **规则 / 环节**：（哪条契约 / 哪个校验器或提取器 / 哪一步流程）
* **触发时机**：（如：在执行 `atlas apply` 时 / 运行 `validate_testids.py` 时 / 跑 E2E 控制台慢动作时）
* **具体行为**：（描述 Atlas 的异常反应，如：校验器误报、某个语法未被识别、某个流程产生死锁）

### 1.2 客观证据与日志 (Minimal Evidence)
给出 atlas 侧的终端报错输出、Git Diff 或最小可复现片段（**不含业务代码与数据**）：

```text
# 贴出具体的报错信息、不合理的校验输出或异常日志
[FAIL] validate_structure: 未找到路由端点 ...
```

---

## 2. 决策与权衡 (The Decision & Trade-offs)

陈述针对该问题的解决思路。**必须解释为什么这么改，以及该方案的潜在代价。**

### 2.1 核心定案 (The Decision)
* **方案总结**：用一两句话陈述你拍板的最终解法（如：“在路由适配器中增加递归子路由解析逻辑，将未挂载的前缀继承给子路由”）；
* **为何这是正解**：解释该方案如何从根本上消除第 1 节的问题。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)
必填以下两项：由一条最强反方承担“否决了哪些备选”的义务，不靠凑数稻草人：
* **最强反方论证**：站在最强反对者角度，给出能推翻本方案的证据、反例或边界情形，并说明它否决了哪些备选；
* **证伪条件**：什么观测结果出现即判本方案错——写明取这条证据的具体命令 / 路径与预期差值，形态复用 `shared/independent-review.md` §11 的 `discriminating_check{command, expected_if_false}`；
* **其他备选**（可选）：确有取舍价值的其他备选及其否定理由，有则列，无则不凑数。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)
* 本次改动是否破坏了既有项目的兼容性？
* 是否增加了脚本的执行耗时？
* 存量项目拉取该改动后，是否需要重新运行 `atlas init` 或刷新事实？
* **新增必填前置的旧资产兼容（`RFC-20261204-02` §6，T3）**：若本改动在 `validators/` 或
  `atlas_check.py` 的 `_gate_preconditions` 新增必填字段 / 必填前置，必须回答
  「上一发布版装配出的模板与生成物是否满足」；不满足 ⇒ 必须评估是否需要上一版资产快照的
  升级兼容臂（P2）。取证 = `git diff` 新增前置 + 上一 tag 树 grep。
* **长期维护成本**：这套改动三年后由谁维护？新增的抽象 / 配置 / 门，生命周期到哪结束？

---

## 3. 改动面清单 (Affected Surface)

列出为了落地该决策，你具体修改了 Atlas 仓库中的哪些文件：

- [ ] **契约/文档**：如 `shared/global-rules.md`、`rings/structure/reference.md`
- [ ] **代码逻辑**：如 `adapters/routes.py`、`validators/validate_structure.py`
- [ ] **测试防线**：如 `tests/test_adapter_routes.py`（**强约束：必须包含测试用例或 M 系列变异钉子**）
- [ ] **留出验证（§4.5）**：系统性修复触发时必填（留出集 / pre-fix 红 / post-fix 绿 / 反面包 / 三态）；非触发写「不适用 + 触发面核对（a/b）」；触发面核对必须附原始命令输出
- [ ] **版本装配**：`package.json` 或 `install.sh`（若涉及）

---

## 4. 验证与测试结果 (Verification)

在提交 PR 前，本地必须运行并通过 Atlas 全套测试与自检：

```bash
# 1. 运行修改项相关的具体单元测试
pytest tests/test_adapter_routes.py

# 2. 运行出厂级全量测试套件（必须全绿）
pytest tests/

# 3. 运行 Atlas 快速自检
python3 scripts/atlas_check.py --fast
```

* **测试结果**：`XXX passed, 0 failed`
* **自检结论**：`OK`

### 4.5 留出验证（系统性修复必填；`RFC-20261026-03`）

* **触发面核对**：(a) RFC §1 引子族锚（`bugs.md` 同根归纳）或 ≥3 条独立审查重复 finding；(b) 改门 / 校验器 / 契约判据且 diff 落在 DR4 段级锚路径族（路径交叉检查 = `git diff --name-only` + `scripts/closeout_derive.py` 路径族表手工对照，记「锚 → 路径族」映射与误报；**必须粘贴两条命令的原始输出（命令 + 输出，可复算），不得只写「无命中」结论**）；都不触发 ⇒ 写「不适用」+ 核对依据。
* **留出集**：未参与挖弱点（§1 探针 / 原失败用例 / 同夹具改写 / 看到修复后才补写的期望）的案例；独立性三条 = ①判据输出翻转（verdict / 案数 / 最近日期 / 精确病案数；仅 WARN 文本 / 日志 / 通道变化不算）②变异增量杀伤（既有钉全绿而留出案红）③结构不可达（不可由既有钉夹具只改日期串 / 通道 / 增删行得到）——附预跑输出；「只换日期串 / 只换调用通道」不合格。
* **pre-fix 红**：修复前实跑命令 + 输出（红不了 ⇒ 换用例；换不出 ⇒ 三态只能走「单案修复」）。
* **post-fix 绿**：同一留出集实跑输出。
* **反面包**：合法输入不误伤（两版一致）。
* **三态结论**：`闭族` / `未闭族` / `单案修复（无留出集）`——末者须评审确认「确无可行留出集」+ QUEUE 观察行 owner / 补验期限 + 残留风险写进本节，不得宣称闭族。
* **耗时与评审**：设计 + 运行耗时、评审轮次；唯一判定记录 = 本节 + 其 REVIEW（不新增台账；`bugs.md` 指针行 `- 留出验证：RFC-… / REVIEW-…`，无状态 / 无日期 / 无 `#NN`）。
