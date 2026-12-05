# 自维护事实的时效锚（投入面判定）

## 1. 触发

外部访谈转译稿提到一类失败形态：Agent 依据自己早先维护的文档判断某数据实体「只有两千条量级」，而实际已到百万量级；文档没变、事实已变，导致系统设计取舍错误。原文与摘录存 `archive/20261205/wechat-article/work/`，机制分析见 `proposals/ANALYSIS-20261205-01-agent-evidence-rot-mechanism.md`。

Atlas 侧核查：`duty-review/env-reds.md` 已有「最近复验 / 复验期限」，`docs/map/index.md` 已有「锚定版本 + 复核日期」并由 `tests/test_map_anchors.py` 守锚；`shared/global-rules.md` §16 已禁「旧结论冒充新结论」。缺口只在 `duty-review/QUEUE.md`、`duty-review/bugs.md`、`proposals/ANALYSIS-*` 的运行态数字**引用点**——这些数字有出处、有日期，但没有「最后一次复算」的统一载体。仓内目前没有「旧数字被当现证并导致判断错误」的实例。

两路独立对抗评审（2026-12-05）一致结论：证据不足，按 `atlas-ablate` §3.5 的 G1（真实任务 n≥3 或成本份额 >5%）判「观察」，不立 RFC。

## 2. 决策

判**观察**，不立项、不改任何文件。保留一条最小建议形态备查：引用旧笔记里的运行态数字前回源重跑，引用处写「（YYYY-MM-DD 复核）」，复用 `docs/map` 既有措辞，不新造字段、不新增测试、不改 `shared/`。触发条件满足时再按 G0–G4 重开。

## 3. 机器可读块

```yaml
decision: 观察
consumer: 交互会话中写 ANALYSIS/RFC/QUEUE 的 Agent 与评审者；巡检器只读不写
evidence_problem: 外部访谈案例（Agent 引用自维护旧文档的规模数字导致设计取舍错误）；仓内 env-reds 与 docs/map 已有复核字段，但 QUEUE/bugs/ANALYSIS 的运行态数字无统一复核载体
evidence_benefit: 降低旧数字被当现证的误判率；无实测收益
sample_n: 1
cost_share_pct: 0
budget_cap: 每条事实多 20 到 40 字符；零运行时成本；不新增校验器
falsification: 2027-01-05 前出现至少 1 例因引用旧运行态数字未回源而导致判断翻转或返工，或抽查 10 条数字引用中 0 条带复核日期且纪律未被使用
deadline: 2027-01-05
stop_loss: 到期零实例则维持观察不再提案；若该纪律被证明只增加噪声则撤回并删除观察行
insurance_exemption: 否
rollback: 删除 QUEUE 观察行与该决策记录；git 历史保留
min_generations: 1
reopen_condition: 出现至少 3 条真实任务实例（旧数字导致判断错误或返工）或成本份额超过 5% 时按 G0 到 G4 重开立项
owner: sunwenzhe
```

## 4. 依据

| # | 依据 | 取证 |
|---|---|---|
| 1 | 外部失败形态 | `archive/20261205/wechat-article/work/article.txt`（第 4 节）；受访者自述，未独立复核 |
| 2 | 既有复验机制（环境红） | `duty-review/env-reds.md` §3 与 §4 表头「最近复验 / 复验期限」 |
| 3 | 既有复核机制（实现地图） | `docs/map/index.md` 第 4 行「锚定版本…复核」；`tests/test_map_anchors.py` |
| 4 | 既有旧结论纪律 | `shared/global-rules.md` §16「不得让未受影响的旧结论冒充新结论」 |
| 5 | 仓内零失败实例 | `grep -rn "复核于" shared duty-review proposals skills scripts tests docs` 排除本件 ANALYSIS 与决策记录后零命中；无「旧数字导致判断翻转」记录 |
| 6 | 两路评审结论 | 2026-12-05 两路独立对抗评审均判「需重大调整 / 不立项」，理由 = G1 双证据不足、活体样本不成立、新增字段与 D154 键闭集冲突 |

## 5. 非目标

- 不新增校验器、不新增门、不改 `review.json` schema。
- 不改 `duty-review/README.md`、`proposals/README.md`、`shared/global-rules.md`。
- 不把「复核」写进 `bugs.md` 的 `〔日期｜状态｜族｜证〕` 字段块（D154 键闭集，写入即 WARN）。
- 不覆盖仓外记忆与 `archive/` 面；本轮只登记观察。

## 6. 拍板

- 2026-12-05 维护者拍 A：**维持观察**，不落刀。原话：「按你推荐来」。
- 结论保持 `decision: 观察`；重开条件与复评期限不变（2027-01-05）。

