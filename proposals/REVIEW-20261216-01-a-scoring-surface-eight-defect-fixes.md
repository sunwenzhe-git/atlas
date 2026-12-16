# REVIEW-20261216-01-a：独立评审 A（RFC-20261216-01 v1）

> 对象：`proposals/RFC-20261216-01-scoring-surface-eight-defect-fixes.md`（v1 冻结稿）
> 评审方式：独立评审，先只读提案写复述，再核对 HEAD `b421ab9` 代码与只读实验
> 结论：**不通过**（3 Critical / 10 Major / 若干 Minor）

## 独立复述

### 这份方案提议做什么
一次修 8 个互相独立的小缺陷：verify 收口没把合法回推产物算进白名单；发版等 CI 只要求已返回检查都过；预检对校验器只跑固定 5 个账本测试；E2E 收口用子串匹配 AC；结构刷新跨文件迁移丢手写语义列；两个应用共用描述文件时指针行被折叠；先 check 再 init 被拒；安装器 golden 每版重录。修法为每处一个判断 + 一条变异钉，分 A/B/C/D 四批，每批可独立停。

### 按这份文档，现有系统如何工作
verify 审查通过后再跑内容封口但没传白名单；finish 传了。发版轮询 check-runs，只要求已返回的 run 全 completed 且非 failure，`skipped` 也放行。预检对 `validators/**` 命中窄集后短路反查。E2E 用 `a in 关联AC`。结构刷新按行键合并旧行保语义列，域级只读本域文件，指针与共享行共用两列键去重。安装器用 `.atlas` 目录存在判断已装配。golden 对整棵装配树逐文件哈希，只归一化 VERSION 第 2/3 行。

## Critical

### C1 #6 三列去重键会让结构漂移常驻、baseline 冻结
- 位置：`scripts/refresh_structure.py:709-716`、`:546-559`、`:463-476`
- 证据：`old_rows_by_key` 旧键恒两列；三列新键与两列旧键永不相等：
  ```text
  diff_keys(old, new_keys) -> {'added': ['— web/openapi.json web', ...],
                               'removed': ['— web/openapi.json', ...]}
  ```
  任意一行指针行即可触发；`maybe_advance_baseline` 前置②“无键级漂移”被永久卡死 ⇒ finish 新鲜度门全仓 FAIL。
- 修法：三列只用于 `dedup_by_row_key` 判等；`merge_cells` / `record_drift` 仍用两列。M332 补“刷新后 `_drift.json` 不存在”。

### C2 #7 装配判据提前触发，打红 golden 并放开消融保护
- 位置：`install.py:381,394-396,553-564`
- 证据：只有 `.atlas/ABLATION` 的目标：原版 update exit 2，注入版 exit 1；原版 init exit 1，注入版 exit 0 整包覆盖。
- 修法：判据纳入 ABLATION / runs，或把消融守卫上提；`ablation-active` golden 的 exit 变化要写进影响面。

### C3 #8 “停止每版重录”与整树哈希不相容
- 位置：`harness.py:140-166,312-320`
- 证据：8 次重录逐提交分类，`real`（去掉三件后仍变化）为 12/4/2/2/2/1/6/2，全部有真实载荷变化；只有发版类才是纯噪声。
- 修法：收窄比对面或拆 `--check-behavior` / `--check-payload`；现状“整树逐字节 + 停止重录”不可同时成立。

## Major

- **M1 #8 归一化规格不足**：只掩 `digest` 不够；`files["package.json"]` 哈希也随版本变。实测两处都掩才相等。
- **M2 #4 只修 finish 半修**：`workflow_plan.py:255/269/297/313` 同样用 `in`；实测 `AC-HOME-011` 带出 `AC-HOME-01`。
- **M3 #1 扣预算取证不成立**：`:791` 分支只 `die`，不落 attempts；真实伤害是 verify rc=1、origin 写不出。
- **M4 #8 取证错**：8 次重录没有一次“只有版本戳”。
- **M5 #5 models shared 同病**：`:758` `merge_cells({}, ...)`，每次刷新清空语义列。
- **M6 #1 非变更卡写回物**：finish 非 bug 分支也传 `fw_artifacts`，verify 应按 requirement_root 统一并入，不按 `_change_kind` 分叉。
- **M7 §4.5 不合规**：#4/#5/#6 命中族锚，QUEUE 行缺出室判据与车道。
- **M8 §4 缺四段对拍**：需 `基线绿 → 注入 → 红 → 逐字节还原`、`mutation_proof.py`、pycache 卫生。
- **M9 计数锚**：除行数锚外，`用例数.*` 与 `变异编号上限` 也要 `ledger_snapshot --write`。
- **M10 #3 atlas_check 涨到 29**：放宽 `atlas_check.py` 反查会让预检从 5 个文件涨到 29；建议只对 `validators/**` 做并集，`atlas_check.py` 走定向专测。

## Minor

- #7 判据与 `atlas_check` 不同源（`validators ∨ VERSION` vs 多 MANIFEST）。
- M326 空缺为 D225 预留，门册行应注明。
- “另案”不在后置扫描词表；应按后置三态落 DEF 或 dropped。
- #2 job 名与 `tests.yml` 一致（核对通过）；建议常量 + 交叉校验，并核 900s 超时是否够两个 Windows job。

## 核对通过项

#1 代码不对称与行号、#2 放行判据与 job 名、#3 短路位置与反查可命中、#4 位置与契约条款、#5 域级只读与 shared 删除、#6 两列去重与豁免精确等值、#7 两处 `isdir` 与 check 注释、#8 文档矛盾与当前树 `--check` 失败面、M327–M333 编号不冲突（现上限 M325）。

## 裁决

**不通过。** C1/C2 落刀即造成主流程或既有基线损坏；C3 目标与手段不相容。建议修订后重审。
