# REVIEW-20261223-05-a-r3 · 回推冲突降噪与稳定锚（终复核，Step-5）

- **对象**：`proposals/RFC-20261223-05-backflow-conflict-stability.md`（r3）
- **结论**：**修后通过**（无 Critical；2 个 Major 已在 r4 定稿前补齐）
- **方式**：只读独立复核（fresh context）

## Major（已在 r4 处置）

1. **`record.decisions` 全局确定性排序未钉死**：正文只写“同一 path 按 id 排序”，跨 path 的 decisions 数组顺序仍可能随 payload 变化。r4 改为“全部决策统一按 `(path, id)` 排序后模拟与追加”，并在 `test_executable_change...` 中覆盖跨 path 重排。
2. **观察室两行只是字段占位**：r4 补成完整可执行行（owner @sunwenzhe、固定补验期限 2027-01-31、升室/出室判据、慢车道），并改为“落刀时 append 登记”，不预称已登记。

## 其余核验

- decision baseline（不含 `decision_paths` 的 existing_artifacts ∪ confirmed 快照）、新增强锚走文本冲突（非空唯一 old + new 含 token）、非 semver 双口径、M387a–M394 一钉一注入与门册登记、前缀段边界/兄弟节点/旧顶层 base、`same_source` 元数据早退/merged 保留 resolved、47 回放限制、强/弱锚/legacy/schema/围栏/零写入测试计划、非门类决议、最强反方与证伪条件均通过。
- 与 RFC-20261223-04 的 `trees` + `exclude_prefixes` 叠加：文本层未发现冲突。

## 最终判定

修上述 2 个 Major 后可通过；r4 已按此修订，M387a–M394 四段变异证明已跑绿。
