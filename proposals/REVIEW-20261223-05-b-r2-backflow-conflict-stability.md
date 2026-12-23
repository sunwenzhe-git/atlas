# REVIEW-20261223-05-b-r2 · 回推冲突降噪与稳定锚（B 路独立评审 r2，Qwen4-Max）

- **对象**：`proposals/RFC-20261223-05-backflow-conflict-stability.md`（r2）
- **评审方式**：只读独立评审（fresh context）；结论 **修后通过**
- **取证基线**：HEAD `ae9f6ed` + 工作树在飞件

## Critical

- **C1 · `source` 二选一绑定语义不成立 / 可能放行陈旧签字**：`scripts/atlas_bug.py:505-510` 在调用 `_decision_replacements` 之前已把 `record["source"] = source` 覆盖，所谓“当前 sha 或 record.source.sha256”会坍缩；若改用覆盖前 `previous_source`，实现变更后旧决策文件因 adapter ID 常量且 conflict_id 覆盖齐全可被错误应用。**建议**：校验 sha 固定为“去掉 `decision_paths` 后重算的基线快照”（即冲突产生那一跑的 `existing_artifacts ∪ confirmed` 快照），不接受 record.source 或含 decision_paths 的当前快照；补负向钉：实现变化 + 旧决策文件 ⇒ 零写入拒绝。

## Major

- **M1 · error 正则收窄静默丢掉 `E<WORD>` 真实错误码（`ECONNREFUSED`/`ENOENT`）**：新正则强制 `E_`/`ERR_` 下划线；RFC 需显式登记此收窄（在 §2.1/§5 写明接受损失并在 QUEUE 观察，或保留有界形态）。47 回放表需加入 `MAX_RETRY` 类常量（打红旧正则）与 `ENOENT` 类 token（钉住选定口径）。
- **M2 · 变异钉仍一号多注入 + 登记面缺口**：M387/M388/M391 仍是多个注入合写；47 回放表缺 `MAX_RETRY` 使“恢复旧 error 正则”无法打红；§3 未写 M387–M392 登记进 `shared/gates.md` 右列；M392 唯一红靶 `test_legacy_source_fingerprint...` 首段已被 M256 占用（`declared_pin_ids` 只取首段第一个 M），需放第二段或改挂其它既有节点。**建议**：拆 M387a/b、M388a/b、M390a/b、M391a/b/c，各一注入；门册右列明确登记；M392 放第二段。 
- **M3 · `exclude_prefixes` 匹配边界未钉死**：必须段边界匹配（`path == prefix or path.startswith(prefix + "/")`），防 `bug-login` 吞掉 `bug-login-2`；旧顶层 base 即落点时“整 base 前缀排除”需显式声明为有意；补同前缀兄弟节点文件不被排除的反断言。
- **M4 · `merged` 的 `same_source` 未定义为等价**：旧 applied 记录仅改元数据会按新口径落新 sha；若 `same_source` 以 sha 相等判定会重开已 resolved adapter 冲突，把 applied 降 needs_decision。需定义 `same_source := sha 相等 ∨ source_equivalent`，并覆盖 metadata-only 路径；扩 `test_reanalysis_preserves_resolved_conflicts_and_decisions` 的旧 applied + root-cause 断言。

## Minor

- m1 旧 RFC 收窄指针还应覆盖 `RFC-20261125-03` §3.1（只排除本次事务精确路径的表述）。
- m2 “三处手建指纹走 legacy 等价”表述不准：`:133`、`:315` 新口径 sha 直接相等；只有 `:750` 走等价豁免。
- m3 adapter-only applied 记录仅改元数据重跑会因 `open_conflicts` 空且无 replacements 撞 `没有可确认的回推文档` 硬错；§2.2 需定义该路径为 unchanged/元数据更新。
- m4 链式哈希 × id 排序兼容边界：链式 payload 的 id 字典序必须与链序一致；多条同文档推荐基线哈希。
- m5 47 回放是合成表（issue 原文仅 3 个样例），需说明限制；且纯弱 token（0 conflict）与强锚新增（必冲突）应拆成两个子场景。
- m6 行文案固定「缺陷回推」对需求变更不准确，按类型取词或显式接受现状。
- m7 收窄宣称需按 closeout 触发表做宣称 sweep 并评估 `VETO_WORDS` 黑名单。
- m8 `docs/map/gates.md:18` 的 `shared/gates.md` 行数锚（214 行）随行内补写可能漂；写明原位补写不变或连 :18 刷新。
- m9 RFC-04 与 RFC-05 对 `exclude_prefixes` 默认值/“内置”措辞需单源：RFC-05 明定默认 `()`、调用方传；RFC-04 不得假设内置。
- m10 显式写明空 `old/new` 只限 `conflict.old == "" 且 conflict.new == ""` 双空；新增标识符冲突 `old="", new≠""` 不是无文本冲突，old 仍需非空唯一锚。

## 结论

**修后通过**：C1 必修，M1–M4 必处，m1–m10 同批处置或显式接受后，可按 §3 落地顺序进维护者拍板与落刀。
