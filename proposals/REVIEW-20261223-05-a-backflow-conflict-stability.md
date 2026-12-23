# REVIEW-20261223-05-a · 回推冲突降噪与稳定锚（A 路独立评审 r1）

- **对象**：`proposals/RFC-20261223-05-backflow-conflict-stability.md`（r1）
- **结论**：**修后通过**（C1 及 M1–M6 必处；M3/M4/M5 建议同批补，否则核心承诺只兑现一半）
- **评审方式**：只读独立评审，不改文件

---

## Critical

- **C1 · adapter 冲突 ID 由分析期 source sha 派生，而决策文件按最终 source sha 校验（自指依赖）**：若 PRD 等目标文档已在暂存面，用户先改文档再签 adapter，带 `--decision-file` 重跑时目标文档进入 `analysis_artifacts` 被排除，source sha 改变 ⇒ adapter 冲突 ID 改变 ⇒ 决策里的 conflict_id 不存在/未覆盖 ⇒ 永远签不上。**建议改为与 sha 无关的节点常量 ID**（`_stable_id("conflict","adapter-proof", req_rel)`），陈旧性由 `payload.source_sha256` 与 `record.source.sha256` 比对承担；同时决策 source 校验需接受签署时记录源（record.source）或当前快照。

## Major

- **M1 · 契约回退未登记**：§2.1 实质把 `RFC-20261125-03` §4(2)「改接口字段未改 PRD」收窄为「文档已字面描述旧字段」；未在旧 RFC 标注收窄，也无声称升级登记。需在旧 RFC 该条加指针并考虑 `DESIGN.md` §12 决策行。
- **M2 · 后置措辞违反三态**：§5「若未来出现漏单再升格」是第四态；`proposals/` 落盘即被「后置登记」门扫。要么同行 `DEF-`，要么落 `duty-review/QUEUE.md` 观察室。
- **M3 · 基线哈希放宽使结果依赖 decisions 数组顺序**：同文档多条决策全用开始哈希时，重排数组可产出不同文档且全部哈希合法。需钉死顺序（同 path 按 id 字典序）或仅首条用开始哈希。
- **M4 · 无文本冲突生产者不止 adapter**：fallback「改动未命中 spec paths 或文档标识符」同样 old/new 为空；需纳入并补测试，否则空 old/new 放行面无覆盖。
- **M5 · `.atlas/tasks/**` 只解 ID 漂移，未解 finish 封口**：staged 任务卡仍会被 `_scope_matches` 判 `extra_other` ⇒ `scope_stale` 阻断 finish；需要么加入 `review_allowed_extras`/豁免，要么把收益表述收窄并明确边界。
- **M6 · 变异证明覆盖不足与 M 号落点**：§2.3（adapter 稳定 ID）与 §2.4（基线哈希）没有变异钉；M389 一号两注入；M387–M389 字面落 tests 会把 `ledger_snapshot` 派生上限推到 M389，`docs/map/gates.md:64/:89` 两处 `〔数:变异编号上限=M364〕` 漂红，§3 未列。

## Minor

- m1 `unsupported` 判定在 `exclude_prefixes` 排除之前（`bug_backflow.py:308-313`）：被排除路径里的 symlink 仍会硬失败；应先过滤再判。
- m2 排除前缀必须为节点前缀，不能写成整棵 `product/requirements/`，否则吞 base 元数据。
- m3 升级代价表述过轻：不只是重跑，可能同时是重跑+重签+重审；需写清窗口。
- m4 schema 去 `minLength` 与 runtime 条件收紧之间缺守恒断言（`test_bug_record_schema.py` 不查 minLength）。
- m5 文本冲突写空 old 依赖事后冲突检查，应前置在 `_decision_replacements` 拒绝。
- m6 非 semver 但存在 frontmatter version 的文档自动写 `—` 行可能触发 `validate_facts` 版本口径 WARN；应保留原版本字面量。
- m7 `## 变更记录` 标题搜索未剥围栏；无 frontmatter 扩面后会误认代码块示例标题。

## 逐问结论

- 弱/强分级会让「改接口字段未改 PRD」仅在删除/文档已描述旧值方向成立；必须显式登记收窄（M1）。
- 排除流程产物/落点子树语义可接受；旧记录需等价换算以免降级；finish 侧 `_scope_matches` 未变需明确边界（M5）。
- adapter ID 存在自指依赖（C1），改常量 ID。
- 基线哈希本身校验真，但顺序不确定是真洞（M3）；空 old/new 生产者有两条（M4）；文本冲突空 old 需前置拒绝（m5）。
- 无 frontmatter 自动追加可满足 `change_ref` 检查；需处理非 semver 版本列（m6）与围栏（m7）。
- 失败路径覆盖较好，但缺新放宽面负向、finish 端到端、M 变异的独立可复现性。
