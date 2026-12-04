# 吸收三条提示词技巧进 onegate，并为 skill 行为面立证据边界

> 提案编号：`RFC-20261204-03`
> 提案作者：@sunwenzhe
> 关联状态：已合并 (Merged)（实现提交 `283788b` / `5308580`；评审两轮，结论 go-with-changes）
> 影响范围：核心契约 (shared) | 脚本工具 (scripts) | 测试 (tests) | 技能正本 (skills)
> 决策行：**D218**

---

## 1. 现象与取证 (The Problem & Evidence)

### 1.1 触发形态（抽象）

* **规则 / 环节**：`skills/atlas-onegate/SKILL.md` §1 需求起手、§2 三类才问人；`proposals/README.md` §2 强测试约束。
* **触发时机**：需求刚开聊、AI 面对「能自证却来问人」的问题、目标只有野心没有兜底时。
* **具体行为**：
  1. 术语对齐只存在于 PRD 写作阶段（消费端），需求起手没有词表（生产端缺失），理解偏差要到写文档才暴露；
  2. §2 的自证手段只列「grep / 读码 / 查料」，未含跑校验器 / 探针 / 最小实验，导致可实验回答的问题仍被抛给用户；
  3. 需求目标只有单一档位，「大幅提升」类目标做完无法判定是否达成；
  4. 改了 `skills/` 之后，只有字符预算与装配引用两类形态测试，没有任何证据证明行为是否按新纪律执行。

### 1.2 客观证据与日志

```text
$ grep -n "缺信息" skills/atlas-onegate/SKILL.md
45:- **缺信息**：答案改变方案形态，且 grep / 读码 / 查料不可自证；
# 未含校验器 / 探针 / 实验

$ grep -rn "术语表" templates/prd/domain.md
# 域级模板仅一至八节，无术语表 ⇒ 域内术语落点原本悬空

$ python3 -m pytest tests/ -q
2824 passed, 10 skipped in 899.22s
# 全量绿，但对 skills/ 只有形态覆盖

$ atlas eval host --cases eval-cases.json --harness-base 3136c44 \
    --harness-cand 5308580 --strict
cases 5  pass2pass=5 pass2fail=0 ... gate_green 14→14
```

调研取证（同类开源项目）：BMAD-METHOD 用 `validate_skills.py` + `evals/`（cases/rubric/triggers）；Superpowers 用 `tests/`（非 LLM 代码）+ `evals/`（Quorum 驱动真实 CLI，明示只有静态门能进公共 CI）；OpenSpec 用 vitest 含 `vocabulary-sweep` 与 `startup-modules` 静态断言；GitHub Spec Kit 的 slash 命令只能人工验证。

---

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)

* **方案总结**：只吸收 3 条能落成纪律或判据的，其余不吸收。
  - **术语前置**：onegate §1 起手先列 8–12 个领域候选词（不确定标〔待证〕），术语唯一落点 = 全局 PRD §九（仅跨域共享）；域内术语随域级 PRD 正文，不另立词表节。
  - **实验优先**：§2 缺信息的自证清单补「可逆零成本先跑（校验器·探针·最小实验）」。
  - **目标两档**：§1 结构化回读的目标改为「野心目标 + 兜底线」，兜底线须可落为 AC 或上线验收边界。
  - **不吸收**：妄想（无判据绑定的夸张目标，与可验证应然冲突）、变深（专家视角泛问，与 `atlas-grill` 反形式主义冲突）、裸跑入库前置（与 `atlas-ablate` 只出证据的硬边界冲突，且「裸跑两次」不可稳定判定）。
  - **立证据边界**：新增 `tests/test_skill_onegate.py` 为**措辞钉**（只证纪律文本在、位置对、不会被悄悄改回），不证模型遵守；行为面证据落 `research/2026-12-04-onegate-skill-eval.md`（Tier B，未跑行标「未纳入」）。
  - **不合并**：仓库三套 case schema（eval registry / playground 任务集 / 消融守卫语料）语义分属 2 类，台账 §4 只登记不统一。
* **为何这是正解**：三者都指向「需求起手时的信息质量」，且都能用现有载体承载——不需要新校验器、不需要新 runner、不需要新 CLI 子命令。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)

* **最强反方论证**：BMAD-METHOD 的 `AGENTS.md` 明确写「Do not write automated tests for LLM output or for static source text」——本方案的 `test_skill_onegate.py` 正是在断言静态源文本，属于该规则禁止的类别；它只能证明文案未变，无法证明改动有效，反而会奖励「为过测试保留措辞」的形式主义。此论证否决了「只靠测试集就宣称改动完成」的备选。
* **证伪条件**：若出现下列任一观测，即判本方案错——
  - `python3 -m pytest tests/test_skill_onegate.py -q` 在正本未改动时出现红（误报），或在删除 §1 术语段后仍全绿（漏报）；
  - `atlas eval host ... --strict` 出现 `pass2fail>0` 或 `gate_green` 下降（Tier A 回归）；
  - 台账 5 条 case 真跑后多数为 fail（说明纪律文本没能改变行为，改动只有装饰作用）。
* **其他备选**（已否决）：把「裸跑两次」做成 ablate 的准入闸（越权且证据主观）；新建 `evals/` 目录 + 第四套 schema（`atlas eval host` 强制 `id/anchor/command`，rubric 型 case 进不去，会成数据孤儿）；新增语料结构 lint（只验形状不验行为，属零信号门）。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)

* **每次起手多一步**：术语播报会增加约 50–150 字输出；只在命中「≥3 领域名词或模糊词」时触发，避免全量加税。
* **SKILL 常驻成本**：`skills/atlas-onegate/SKILL.md` +约 300 字符（2452 / 预算 20000），每次会话都要读。
* **行为面仍未验收**：Tier B 台账目前全部「未纳入」，本方案**不能宣称收益为正**，只能宣称「纪律已落位、Tier A 无回归」。
* **兼容性**：不改校验器、不改门禁判据、不动 `validators/`，存量采纳仓无迁移成本；`install.py` 整目录 `cp -R`，无需改装配清单；用户级副本需重装才生效。
* **长期维护成本**：措辞钉需随正本措辞同步维护，已在 `proposals/README.md` §2 登记；台账若不真跑会退化成文档负债，首代只进观察名单。

---

## 3. 改动面清单 (Affected Surface)

- [x] **契约/文档**：`skills/atlas-onegate/SKILL.md`（§1 术语前置 + 目标两档；§2 自证清单）、`proposals/README.md` §2（skill 契约测试规则 + 生效证明收窄）
- [x] **测试防线**：`tests/test_skill_onegate.py`（1 条正断言 + 15 条定向变异，含移动变异；违反码精确匹配）
- [x] **证据台账**：`research/2026-12-04-onegate-skill-eval.md`（5 cases / 20 triggers / 未跑记录 / schema 登记表）
- [x] **文档口径**：`docs/ecosystem/skills.md`（判据纠正为「缺信息 / 缺权限 / 真取舍」）
- [x] **术语落点纠错（2026-12-04 补记，`04d4bf1`）**：`skills/atlas-e2e/SKILL.md` §先读 3、`skills/atlas-apply/SKILL.md` §先读 4 原写「域级 PRD §九『禁用别名』」，但域级模板只有一至八节、无术语表 ⇒ 改为全局 PRD §九（域内术语以域级正文显式声明为准）。
  **流程补记**：此项由作者直接提交推送，未按 `SKILL.md` §1 判全档，属档位误判与零评审；事后并行双评审结论 = 方向正确、流程违规；已补 `tests/test_skill_e2e.py` / `tests/test_skill_apply.py` 契约测试与全量测试。
- [x] **派生数字**：`shared/gates.md`、`docs/map/gates.md`、`docs/map/index.md`、`docs/map/atlas-map.html`（出厂测试文件计数）
- [ ] **留出验证（§4.5）**：不适用（非改门 / 校验器 / 契约判据）；触发面核对见下
- [ ] **版本装配**：不涉及

---

## 4. 验证与测试结果 (Verification)

```bash
pytest tests/test_skill_onegate.py -q            # 16 passed
pytest tests/ -q                                 # 2824 passed, 10 skipped
python3 scripts/atlas_check.py --fast            # OK
```

* **测试结果**：`2824 passed, 10 skipped, 14 subtests passed`
* **自检结论**：`OK`

### 4.5 留出验证（系统性修复必填；`RFC-20261026-03`）

* **触发面核对**：不适用。
  - (a) RFC §1 引子族锚 / ≥3 条独立审查重复 finding：本轮为新增纪律，不是缺陷族归纳；
  - (b) 路径交叉检查：`git diff --name-only 3136c44..5308580` 仅含 `skills/`、`tests/`、`proposals/`、`research/`、`docs/`、`shared/gates.md`（派生数字），不含 `validators/`、`rings/`、`apply/` 等 DR4 段级锚路径族 ⇒ 不触发。
* **Tier A（§2.1 触及 skills 必跑）**：`atlas eval host --cases eval-cases.json --harness-base 3136c44 --harness-cand 5308580 --strict` ⇒ `cases 5 pass2pass=5 pass2fail=0 fail2pass=0 anchor_missing=0 new_red=0 flaky_fail=0 gate_green 14→14`，绿灯。
* **纠错批复验（2026-12-04，候选 `808aaaf`）**：同一命令复跑 ⇒ `cases 5 pass2pass=5 pass2fail=0 fail2pass=0 fail2fail=0 anchor_missing=0 new_red=0 flaky_fail=0 gate_green 14→14`；全量 `pytest tests/` 在 `b79fceb` ⇒ `2886 passed, 10 skipped, 14 subtests passed`；`atlas_check --fast` ⇒ `OK`。术语纠错批的三条契约测试 = `test_skill_onegate/e2e/apply` 共 28 passed。
