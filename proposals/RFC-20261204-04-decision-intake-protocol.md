# 提案标题：补「立项判定」标准流程（五道闸 + 三值 + 只读检查器）

> 提案编号：RFC-20261204-04
> 提案作者：@sunwenzhe
> 关联状态：已定案（Accepted）——实现、双评与修复已完成，未提交；**2026-12-24 维护者改判：G1 双证据（n≥3 / 成本份额 >5%）与 G4 成本上界门槛撤销——合理即可立案、不等真实病案、不设改动大小门槛，判准 = 用户体验有净改善（更省 token / 流程更顺更快 / 更少摩擦返工 / 更准更可靠 / 更省心）；见 `skills/atlas-ablate/SKILL.md` §3.5 与 `scripts/decision_record_check.py` 已同步修订**
> 影响范围：脚本工具 (scripts) | 消融 skill (skills/atlas-ablate) | 决策台账 (research/decisions)
>
> 评审留痕：§5（并行双评 A/B，同一冻结输入；delta 复审两轮）

---

## 1. 现象与取证 (The Problem & Evidence)

### 1.1 触发形态（抽象）

* **规则 / 环节**：`skills/atlas-ablate/SKILL.md` §3 只定义「退役 / 减法」判据；
  `proposals/README.md` 只定义「改流水线」的准入（三位一体 + 两道闸）。
* **触发时机**：评估一个新机制是否值得投入（如 `RFC-20261204-01` 的 P2/P3）。
* **具体行为**：没有可复用的「立项」判据，结论散落在临时写的证伪条件、观察项与
  负向决策记录三种形态里；换个人 / 换次会话会给出不同结论。

### 1.2 客观证据与日志 (Minimal Evidence)

```text
# RFC-20261204-01 §6 的判定依据是临时写的，不是标准模板：
"证伪条件（两份重点契约读取率均 ≥80%）未触发，但 n=1…样本不足以立案"

# 仓库既有判据只覆盖退役：
skills/atlas-ablate/SKILL.md §3  → 保险型豁免 / 双证据立案 / 最小持续 2 代 / 复归触发器
proposals/README.md §2.1         → 分层车道与 skill 契约测试，不回答「值不值得做」

# 结果：同一批 P2/P3 的「暂不立项」没有机器可核的材料面，无法自动复判。
```

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)

新增 §3.5「立项判定（投入面）」，与 §3 退役判据对称：

* **五道闸**：G0 消费者 / G1 双证据（n≥3 或成本份额 >5%）/ G2 证伪预登记 /
  G3 复用 §3 四护栏（不另立）/ G4 成本上界（`budget_cap`）；
* **三值**：立项 / 观察（带触发条件）/ 暂不立项（带重开条件）；退役回 §3，不设第二入口；
* **一份模板**：`research/decisions/TEMPLATE.md`（含机器可读 yaml 块）；
* **一个只读检查器**：`scripts/decision_record_check.py`，只判材料齐套与阈值，不代拍板。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)

* **最强反方论证**：这种「决策表单」最容易退化成填表主义——字段齐全但语义为空
  （`consumer: 无`、`<待定>`），机器判绿反而给出虚假的程序正当性；且最终仍靠人
  拍板，等于多一层仪式。它否决了「只写一段模板 prose、不做机器检查」的轻方案。
* **证伪条件**：若后续 3 个月内新增的立项决策记录 **0 条**（`ls research/decisions/*.md`
  除 TEMPLATE 外无新增），或新增记录全部绕过检查器（`grep -L decision_record_check`
  在 `proposals/` 的 RFC 中命中），则本协议未被消费，应回退为纯 prose 指引。
* **其他备选**：把五道闸并入 `proposals/TEMPLATE.md`——被否，因为提案模板回答「方案
  怎么改」，不回答「要不要做」，混在一起会让两者都读不下去。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)

* 不修改任何既有门 / 校验器判据；新增脚本只读，不装配为门，不改变退出码语义。
* 采纳仓只装配 `.atlas/scripts/decision_record_check.py`；`research/decisions/` 不随装配，
  故协议只在源仓维护者面生效（SKILL §3.5 已写明）。
* 新增必填前置的旧资产兼容：不适用——没有改 `validators/` 或 `atlas_check.py` 的前置。
* 长期维护成本：模板 1 份 + 检查器 1 个（约 200 行）+ skill 一段；判据单源仍在
  `atlas-ablate`，检查器只承载阈值比较。

## 3. 改动面清单 (Affected Surface)

- [x] **契约/文档**：`skills/atlas-ablate/SKILL.md` §3.5；`proposals/README.md` 指针；
  `research/decisions/TEMPLATE.md`；`research/decisions/2026-12-04-RFC-20261204-01-p2-p3.md`
- [x] **代码逻辑**：`scripts/decision_record_check.py`（只读）
- [x] **测试防线**：`tests/test_decision_record_check.py`、`tests/test_skill_atlas_ablate.py`
  （含 9 条定向变异：删 G0–G4 / 三值 / 检查器路径 / 移动句必红）
- [x] **留出验证（§4.5）**：不适用（见 §4.5）
- [x] **版本装配**：不涉及（`scripts/` 由 `install.py` 整目录装配，无清单手改）

## 4. 验证与测试结果 (Verification)

```bash
python3 -m pytest tests/test_decision_record_check.py tests/test_skill_atlas_ablate.py -q
python3 -m pytest tests/test_ledger_snapshot.py tests/test_map_anchors.py \
       tests/test_canonical_consistency.py -q
python3 scripts/decision_record_check.py --root .
python3 scripts/atlas_check.py --fast
atlas eval host --cases <playground>/eval-cases.json \
  --harness-root <atlas> --harness-base HEAD --harness-cand WORKTREE \
  --host-root <playground>
```

* **测试结果**：定向 24 passed；关联 49 passed。
* **检查器**：真实记录 PASS；TEMPLATE 原样复制报 8 个 `E_PLACEHOLDER`（负例有效）。
* **自检结论**：`atlas_check --fast` OK。
* **Tier A 回归**：`atlas eval host` cases 5，pass2pass=5，fail2fail=0，`gate_green 14→14`。

### 4.5 留出验证（系统性修复必填；`RFC-20261026-03`）

**不适用**。触发面核对：

* (a) 无 `bugs.md` 同根族锚，无 ≥3 条独立审查重复 finding（双评只有 1 条 medium 重复，
  已按 finding 修）；
* (b) `git diff --name-only` 原始输出：

```text
docs/map/atlas-map.html
docs/map/gates.md
docs/map/index.md
proposals/README.md
shared/gates.md
skills/atlas-ablate/SKILL.md
```

新增的 `scripts/decision_record_check.py` 不修改任何既有门 / 校验器判据，也不在
`validators/` 路径族，故不触发留出集。

## 5. 评审记录

并行双评（A/B）同一冻结输入、逐字相同指令、独立上下文；两份总判均 PASS WITH FINDINGS。
按四分法处置：

| 评审意见 | 处置 |
|---|---|
| skill 测试只钉 G0/G1，删 G2/G3/G4 仍绿 | 采纳：补 4 个标记 + 删除变异，现「删句必红」 |
| 检查器只判非空，模板复制即过 | 采纳：拒 `<...>`/`无`/`TODO`/`N/A`/`-`；模板副本报 8 个 E_PLACEHOLDER |
| 文档称非负但代码未校验 | 采纳：补 `E_NEGATIVE` |
| `--path` 缺文件静默 exit 0；仓外路径未捕获 | 采纳：统一 exit 2，`relative_to` 已捕获 |
| 「退役」形成绕过 §3 的第二入口 | 采纳：改三值，退役回 §3 |
| `budget_cap` 缺失，G4 无法判齐套 | 采纳：模板 / 检查器 / 记录三处补齐 |
| P2 `falsification` 与 RFC §2.2 的 ≥10 会话口径不一致 | 采纳：已对齐 |
| `insurance_exemption=是` 语义模糊 | 采纳：SKILL 写明「只缩小可摘面」，记录写明两文件永不进清单 |
| 建议加「保险型=是 ⇒ 禁止立项」硬互斥 | 不采纳：保险豁免约束「可摘范围」，不约束「值不值得做」；硬互斥混淆两类判断。改为 SKILL 明文 + 记录写清豁免范围 |
| delta 复审：`reopen_condition` 未拒占位符 | 采纳：纳入 `_is_placeholder`，补用例 |
| delta 复审：README 指针仍写四值 | 采纳：同步三值 |

## 6. 非目标

不改 `ablate_all.py`、不改任何门 / 校验器判据、不做 LLM 分类、不自动拍板；
`research/decisions/` 不随装配进入采纳仓。
