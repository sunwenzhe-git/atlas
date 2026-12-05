# REVIEW-20261205-01：任务状态词表单源化（RFC-20261205-02）双评留痕

> 审查对象（冻结）：`proposals/RFC-20261205-02-task-status-vocabulary-single-source.md`
> 派工：`skills/atlas-onegate` §4 全档并行双评——同一文件、逐字相同指令、两名互不可见审查者。
> 合流规则：严重度沿用闭集、定级不一致取高、真分歧不做假合流、原始意见按轮次留痕。

## 1. 轮次与结论

| 轮次 | 审查者 A | 审查者 B | 合流处置 |
| :--- | :--- | :--- | :--- |
| R1（候选方案，非 RFC） | 需修改 | 需修改（件 2 判删除） | 件 1 保留改范围；件 2 删除；状态词表方向反转由作者按证据裁定 |
| R2（RFC v1） | 需修改 | 需修改 | 方向双评一致成立；漏 `gates.md:69`、留出集不独立、T3 未答、计数锚未处理 ⇒ 修 |
| R3（RFC v2） | 需修改 | 需修改 | 上轮七点全闭；余计量锚复验点错、M 钉未登记、QUEUE 未列 ⇒ 修 |
| R4（RFC v3） | 通过 | 需修改（门册口径自相矛盾） | 该点修正后经 A 复审确认关闭 ⇒ **双评通过** |

## 2. 被采纳的实质意见（判断面留痕）

1. **方向**：以 `todo` 为权威、`planning` 降遗留态。双评一致成立；证据 = `DESIGN.md:672`（D204）、`RFC-20261122-07:103`（N1）、`_support/workflow_plan.py:1137`。
2. **门册必须同改**：`shared/gates.md:69` 仍写 `{planning,in_progress}`，只改校验器会二次分叉；`gates.md:69/:136` 同时登记 M293/M294。
3. **留出集不得伪造**：`/tmp` 探针与既有夹具同构，判 `单案修复（无留出集）` + QUEUE 补验义务，不宣称闭族。
4. **T3**：不新增必填字段/前置，静态触发不命中；但行为收紧要正面承认，不立 P2 升级臂（会重放未确认走查），登记 QUEUE 观察。
5. **计量锚**：唯一写者 `scripts/ledger_snapshot.py --write`；复验点是 `test_ledger_tokens_match_source`，不是 `check_registry_counts`。
6. **历史行不改写**：`DESIGN.md:519`（D64）/ `:599`（D138）保留原文，由本 RFC 新增 D 行取代，`DESIGN.md:295` 加旧名注。
7. **门册判定顺序**：`planning` 必须先走遗留分支（仍扫 + WARN），不能落在「不在 `{todo,in_progress,completed}` ⇒ SKIP」的字面里。

## 3. 未采纳 / 被否

1. 「以 `planning` 为权威、改 runtime」——双评均未支持；推翻 D204 + N1，改动面跨 `scripts/_support/tests`，零行为收益。
2. 「评审结论强度分级」——候选方案件 2，双评一票降级、一票删除，取严删除；与 `shared/independent-review.md:227` 重复且落点会造成第二真相源。
3. 「宣称闭族」——R2/R3 均判不成立，已改为 `单案修复（无留出集）`。

## 4. 落刀前置（须全部满足）

- [x] `shared/gates.md:69,136` 同格改写 + 登记 M293/M294 + `ledger_snapshot.py --write`
- [x] `tests/test_validate_walkthrough.py` 夹具与新增两钉；`tests/test_workflow_state_matrix.py`
- [x] `tests/test_skill_apply.py` 同步 `skills/atlas-apply/SKILL.md:35`
- [x] `duty-review/QUEUE.md` 观察行（owner / 期限）
- [x] `python3 scripts/atlas_check.py --fast` 返回 `OK`；全量 `pytest tests/` 见 RFC §4 回填
- [x] `atlas eval host` Tier A（`atlas-playground`，`pass2pass=5 / pass2fail=0 / gate_green 14→14`）
- [x] M293/M294 四段协议（注入 → 红 → 逐字节还原 → 复绿）
- [x] §4.5 落刀后原始输出（`todo` 卡 FAIL、`planning` 卡 WARN + FAIL）
