# 通用后置项账本（投入面判定）

## 1. 触发

多轮方案与收口中反复出现同一形态：作者用「后续再 / 暂时不 / 阶段 2 / 等条件成熟」把事项推后，但没有统一宿主。仓内既有零件都不能覆盖通用后置：

| 既有零件 | 覆盖范围 | 缺口 |
|---|---|---|
| `.atlas/tasks/<id>/deferred.md` | 单任务工作流缺陷 | 不管跨版本的架构 / 迁移 / 退役后置 |
| `shared/global-rules.md` §11 退役三件套 | 退役**发生时**的声明与传播 | 不负责「什么时候开始退役」 |
| `templates/prd/domain.md` 的 `prd_schema: 1` | 单字段一次性日期门 | 硬编码，无法复用 |
| `proposals/BACKLOG-execution-layer.md` | 能力级长期待办 | 无触发器、无到期门 |
| `duty-review/QUEUE.md` 观察室 | 观察项 owner / 期限 | 散文行，无机器到期门 |

机制设计、双轮评审与实施留痕见 `proposals/RFC-20261207-04-deferred-item-ledger.md`。

## 2. 决策

**立项**：落地通用后置项账本（`.atlas/deferred.json`）+ `atlas defer` CLI + `validate_deferred` 到期门 + `atlas_check` 的「后置登记」门 + closeout 步骤 13 清账 + 源包 `tests/test_deferred_ledger.py`。

明确**不做**：不替代 `.atlas/tasks/<id>/deferred.md` 与 `duty-review/QUEUE.md`；不强制所有项目启用（账本缺失 ⇒ N/A/SKIP）。`version` / `task_count` 触发器与 QUEUE 互通记 `DEF-20261207-01/02`，状态 `open`（owner `@sunwenzhe`，2027-03-31 到期；到期未落地即 `drop`）。

## 3. 机器可读块

```yaml
decision: 立项
consumer: 项目侧 atlas_check 的「后置登记」门与 validate_deferred 到期门；atlas defer CLI 使用者；shared/closeout.md 步骤 13 清账；源包 pytest tests/test_deferred_ledger.py
evidence_problem: 后置事项无统一宿主：BACKLOG 无触发器、QUEUE 观察室无到期门、prd_schema 日期门一次性硬编码、global-rules §11 只管退役时的传播（4 条独立证据见 RFC §2.4）
evidence_benefit: 把「现在不做、以后再做」变成带触发器/到期/owner/清偿判据的机器可判债务；到期与未登记措辞在 atlas_check 与 pytest 中变红，不依赖人记得
sample_n: 4
cost_share_pct: 0
budget_cap: 单次检查 < 100ms；零第三方依赖；新增一个 schema、一个 CLI、一个校验器、一个测试文件
falsification: 连续两个发布版本后，账本存在触发已满足的 open 项但 atlas_check 与 pytest 仍为绿；或账本全是到期一年以后的僵尸登记、零条被门处理；或 report --unregistered 长期列出未登记项却被习惯性忽略
deadline: 2027-03-31
stop_loss: 到期零清偿或门长期假绿即停：回滚 CLI / 校验器 / 账本接入，只保留规则文本并登记退役
insurance_exemption: 否
rollback: 删除 scripts/atlas_defer.py、validators/validate_deferred.py、shared/schemas/deferred.json 与 atlas_check 接线，移除 closeout 步骤 13；账本条目迁回 BACKLOG / QUEUE；git 历史保留
min_generations: 2
reopen_condition: N/A
owner: sunwenzhe
```

## 4. 依据

| # | 依据 | 取证 |
|---|---|---|
| 1 | 能力级待办无触发器 | `proposals/BACKLOG-execution-layer.md` |
| 2 | 观察室无机器到期门 | `duty-review/QUEUE.md` 观察室行 |
| 3 | 一次性硬编码日期门 | `templates/prd/domain.md` 的 `prd_schema: 1` |
| 4 | 退役有流程、后置无流程 | `shared/global-rules.md` §11 |
| 5 | 实施与矩阵 | `proposals/RFC-20261207-04-deferred-item-ledger.md` §2–§4 |
| 6 | 出厂测试 | `tests/test_deferred_ledger.py`、`tests/test_closeout_derive.py` |

## 5. 非目标

- 不新增 `version` / `task_count` 触发器，不与 `duty-review/QUEUE.md` 做单入口互通（`DEF-20261207-01/02`，`open`，2027-03-31 到期）。
- 不替代既有 `.atlas/tasks/<id>/deferred.md` 与退役三件套。
- 不改变 `backend_test` / `stack-profile` 契约，不强制旧项目启用账本。

## 6. 拍板

- 2026-12-07 维护者拍「按最小闭环实现」，并要求后置项走通用标准流程而非单案例。
- 2026-12-07 维护者拍 B：`DEF-20261207-01/02` 由 `dropped` 转 `open`，owner `@sunwenzhe`，2027-03-31 到期；到期未落地即 `drop`，不另挂新期限。
- 同批完成子 agent 评审与 findings 修复；RFC 状态同步为已实施。
