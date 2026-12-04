# 决策记录模板（投入面 / `atlas-ablate` §3.5）

> 复制到 `research/decisions/<YYYY-MM-DD>-<主题>.md`。机器只判材料齐套与阈值
> （`scripts/decision_record_check.py`），不代拍板；G3 / G4 人工，维护者签字。

## 1. 触发

<什么问题、什么证据触发了这次判定；引用可复核的路径 / 日志 / 台账。>

## 2. 决策

<一段话说清做了什么决定，以及明确不做什么。>

## 3. 机器可读块

```yaml
decision: 暂不立项        # 立项 | 观察 | 暂不立项（退役走 atlas-ablate §3）
consumer: <谁读 / 谁跑；无消费者直接不立项>
evidence_problem: <问题证据（可复现症状 / 日志 / 案例）>
evidence_benefit: <收益证据（质量 / 速度 / token 至少一项）>
sample_n: 0              # 真实任务样本数；立项需 >=3
cost_share_pct: 0        # 成本份额；与 sample_n 二者其一超阈（>5）可立项
budget_cap: <质量 / 速度 / token 的上限与计量口径>
falsification: <阈值可判真假的证伪条件>
deadline: 2026-12-31     # 复评期限
stop_loss: <触发即停的动作>
insurance_exemption: 否  # 是/否：命中保险型豁免时只缩小可摘面，不改判定
rollback: <回滚方式>
min_generations: 2       # 最小持续代际（立项 >=2）
reopen_condition: <观察 / 暂不立项 的重开条件；立项可写 N/A>
owner: <维护者>
```

## 4. 依据

| # | 依据 | 取证 |
|---|---|---|
| 1 | | |

## 5. 非目标

<本记录明确不改哪些东西。>
