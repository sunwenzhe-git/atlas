# REVIEW-20261216-01-b：独立评审 B（RFC-20261216-01 v1）

> 对象：`proposals/RFC-20261216-01-scoring-surface-eight-defect-fixes.md`（v1 冻结稿）
> 评审方式：独立评审，先只读提案写复述，再核对 HEAD `b421ab9` 代码与只读实验
> 结论：**不通过（建议重构思路后重提）**

## 独立复述

### 这份方案提议做什么
修 8 个判分面/上手面缺陷：verify 白名单、发布闸必需检查、预检选测、AC 精确匹配、结构刷新语义列迁移、指针行折叠、装配判据、golden 版本噪声。分 A/B/C/D 四批，每处一条变异钉，目标是让主流程能收口、机器判分不误放/误杀、新用户不被 check 后的 init 拒绝。

### 按这份文档，现有系统如何工作
verify 与 finish 共用封口函数但传参不同；origin 生成另有一套暂存摘要校验。发布脚本只看 check-runs 的完成与结论。预检对 validators 命中固定窄集后短路。finish/plan 都用子串匹配 AC。结构刷新按文件合并旧行；models shared 分支传空字典。install 用 `.atlas` 目录判断装配态；JS 入口用同一判据决定是否询问资产根。golden 逐文件哈希整棵装配树。

## Critical

### C1 #1 修法只覆盖封口门三个消费面中的一个
- 位置：`_support/workflow_receipt.py:129-148,176-200`；`scripts/atlas_workflow.py:796-800`；`_support/workflow_finish.py:1164-1167`
- 证据：`_review_summary` 用当前暂存面重算摘要并与 `review_scope.sha256` 比对；回推产物在暂存面 ⇒ 即使封口门放行，`create_workflow_origin` 仍抛 `ReceiptError("review_scope 与当前暂存内容不符")`，verify 以 rc=2 失败。finish 的 `validate_workflow_origin` 同路。
- 修法：`_review_summary` / `create_workflow_origin` / `validate_workflow_origin` 增 `allowed_extra`，重算摘要时剔除；改动面补 `workflow_receipt.py`。空产物集必须传 `None`，否则 `_scope_matches` 会误当“要求 v4”收紧。

### C2 #8 取证结论与仓库事实不符
- 位置：`harness.py:24`；`proposals/RFC-20261103-04-installer-golden/*.json`
- 证据：8 次重录逐提交分类，全部含真实载荷变化（1–12 文件）；另实测只掩 `digest` 时两份 MANIFEST 仍不相等，需同时掩 `files["package.json"]`；stdout 的 16 位摘要也未归一化。
- 修法：改写取证为“发版类才是噪声”；归一化四处（VERSION 首行、MANIFEST digest+package.json 哈希、package.json version、stdout 摘要）；不承诺停止重录。

## Major

- **M1 #5 兜底语义写错**：`{**shared, **domain}` 在域文件已有同键空语义行时仍丢；应按列合并（域非空优先、shared 兜底）。
- **M2 #6 键形态错配**：三列去重键喂给 `record_drift` 会与两列旧键永不相等 ⇒ 常驻假漂移；需投影回两列。
- **M3 #7 副作用**：打断 `ablation-active` golden；`bin/atlas.js:230` 的 `hasAtlas` 不同源，debris 会跳过资产根提问。
- **M4 #7 替代方案**：可只让未装配目录不写 check 事件（`atlas_check.py:1419`），install 一行不改；但会丢未装配目录观测面。
- **M5 #8 归一化清单不完整**：见 C2。

## Minor

- #2 缺“三个必需 job 全绿 + 额外 build/Deploy 绿”正向对照；缺 job 时静默等 900s，应首轮打印；必需 job `neutral` 语义未定。
- #3 既有 `test_preflight.py:96-102` 精确等值断言会被打破，必须同批改；`atlas_check.py` 建议定向 `test_atlas_check*.py` + `test_gate_registry.py`，而非 28 个反查命中。
- #4 零填充差异会让历史卡从 PASS 翻 SKIP，需升级须知。
- #5/#6 缺“刷新后 `_drift.json` 不产生假漂移”断言。
- 变异钉 docstring 首段必须以 `M###` 开头（`ledger_snapshot.PIN_DECL_RE`）；M327–M333 无现存占用，M326 是 D225 悬空预留。

## 落地可行性与可逆性

- #1 若穿到 receipt，回滚需按“先 finish、后 verify”的顺序。
- #7 改判据后 `bin/atlas.js` 不同源，回滚会让 JS 与 Python 再次分叉。
- #8 重录后旧基线不可再作对照，回滚到 git 版本可逆。
- 批次 A/B/C 无文件级依赖，D 在 C 之后成立；A 的“可停”在 C1 修法下需额外两个文件。

## 建设性替代

1. #7 最小替代：未装配目录不写 check 事件（保留 install 判据）。
2. #2 常量 + 解析 `tests.yml` 的交叉校验测试。
3. #3 只对 `validators/**` 取并集，`atlas_check.py` 定向专测。
4. #8 用“归一化后的 MANIFEST 重算哈希”，不要整树排除三件。

## 裁决

**不通过。** 理由：#1 修法只覆盖三分之一消费面；#8 取证与事实不符且目标与手段不匹配。其余六条定位准确、方向正确，按 M1–M5 与 Minor 补齐后可进入下一轮。
