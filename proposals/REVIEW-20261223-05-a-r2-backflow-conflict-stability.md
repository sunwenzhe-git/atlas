# REVIEW-20261223-05-a-r2 · 回推冲突降噪与稳定锚（A 路独立评审 r2，Step-5）

- **对象**：`proposals/RFC-20261223-05-backflow-conflict-stability.md`（r2）
- **评审方式**：只读独立评审（fresh context）；结论 **修后通过**
- **取证基线**：HEAD `ae9f6ed` + 工作树在飞件

## 结论摘要

r2 已实质处置 r1 的核心问题，未发现 Critical；但有 5 个 Major 需在落刀前补齐，否则会出现签字协议歧义、确定性承诺落空或门禁直接漂红。

## Major

- **Major 1 · source 绑定口径不闭合**：`scripts/atlas_bug.py:505-511` 在 `_decision_replacements` 之前已 `record["source"] = source`；r2 的“current 或 record.source”坍缩。若保留旧 record.source 又会让旧决策覆盖变更后的实现。**建议**：定义 decision baseline = 不含 `decision_paths` 的当前快照，且必须证明与当前实现文件一致；不接受 history record.source 单凭旧值。
- **Major 2 · 变更记录 `change_ref` 未固定**：`bug_backflow.py:668-670` 的 `decision_by_path.setdefault` 取 payload 数组首条，不是字典序最小；payload 重排会改变文档变更记录行，违反确定性。**建议**：同 path 的 `change_ref` 取排序后首条 ID；`record.decisions` 追加顺序固定。
- **Major 3 · 新增强锚冲突签字语义遗漏**：新增且未文档化的强锚是 `old=""`、`new=token`（`bug_backflow.py:530-533`），既非双空无文本冲突，r2 又写了文本冲突前置拒空 ⇒ 按字面无法签。**建议**：明确新增强锚走文本冲突——决策给非空唯一 `old` 锚、`new` 必须含该 token（应用后 `conflict.new` 存在检查），或补第三种签字语义；补测试。
- **Major 4 · 非 semver 版本两口径未拆分**：`bug_record.py:371-378` 要求 `version.supported=false` ⇒ `before/after` 必为 null；r2 说“保留原 version 字符串”易被实现进 record 对象。**建议**：明确仅文档表格版本列保留原字面量，`record.documents[].version` 仍为 null；
- **Major 5 · 变异钉仍一号多注入**：M387–M391 多个独立注入合写，无法独立复现；需拆 M387a/b、M388a/b、M390a/b、M391a/b/c，一钉一注入。
- **Major 6 · M 编号派生源未落实**：仅 RFC/地图写 M387–M392 不够；需在既有测试 docstring 写入 M 字面、`shared/gates.md` 右列登记，再按 `ledger_snapshot` 实收刷新 `docs/map/gates.md:64/:89`。

## Minor

- 47 条回放是合成样本（issue 原文仅 3 个样例）；需如实标注限制，避免后续只剩“数量 47”弱证明。

## 最终判定

**修后通过**：补齐以上 6 个 Major 并复核后可通过；不按现文直接落代码。
