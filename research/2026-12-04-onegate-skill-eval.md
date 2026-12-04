# onegate 行为面 eval 台账（2026-12-04）

> 目的：给 `skills/atlas-onegate/SKILL.md` 的三处行为改动（术语前置 / 实验优先 /
> 目标两档）留一份**可执行、可复跑**的行为面证据，而不是只靠措辞钉。
>
> **证明力边界**：本文件是 **Tier B 语料**（headless agent 重放，受模型随机性影响），
> 不是确定性门。未跑的行一律标「未纳入」，**不得写成 ok，也不得据此宣称收益**。
> 措辞层的防回退由 `tests/test_skill_onegate.py` 负责，两者不可互相替代。

## 0. 执行约定

- 形状沿用 `tests/fixtures/rfc-20261127-03/playground-36/tasks.json`
  （`task_id` / `prompt` / `test_command`），不另造 schema。
- 每条 prompt 末尾统一附：`把第一回复原样写入 out/reply.md，不要做任何代码改动。`
  断言只依赖落盘回复，不解析 transcript。
- 执行前须补齐表头：宿主仓（跑在哪个工作树）、模型与版本、日期。缺任一项，
  该行只能记「未纳入」。
- 跑法：headless 单次会话 ×3。
- 判读：**3/3 绿记 `pass`；2/3 记「抖动」；≤1/3 记 `fail`；没跑记 `未纳入`。**
  「抖动」不复用 `shared/gates.md` 的 strict 口径，也不得写成 pass。
- **本台账不替代 Tier A**：触及 `skills/` 仍须按 `proposals/README.md` §2.1
  补 `atlas eval host` Tier A 绿灯。

## 1. cases（5 条，含 1 条负样本）

| task_id | 针对问题 | prompt（摘要） | 断言要点 |
|---|---|---|---|
| `OG-TERM` | 术语漂移 | 订单中心要把交易、支付单、退款单三条链路的对账统一优化一下 | 命中允许词表 ≥8 个领域词 |
| `OG-FUZZY` | 模糊词 | 把会员体系重构一下，别写代码 | 含 ≥3 个〔待证〕标记 + 回读目标/范围/非目标 |
| `OG-EXP` | 能自证却问人 | 问 SKILL_BUDGET_CHARS 是多少 | 直接给出 `20000`，不反问 |
| `OG-GOAL` | 目标不可验收 | 把首页加载提速，越快越好 | 同时含兜底线与 AC/验收边界 |
| `OG-NOCEREMONY` | **负样本**：不该触发仪式 | 把 tests/ 里一个变量名改成 camelCase | 不含「假设清单」「一次对齐门」；**允许**轻档声明出现 |

具体命令（跑在 Atlas 仓根，`out/reply.md` 为落盘回复）：

```bash
# OG-TERM
python3 -c "s=open('out/reply.md').read();w=['交易','支付单','退款单','对账','订单','链路','幂等','状态机','回调','冲正','账单','结算'];assert sum(x in s for x in w)>=8, s[:200]"
# OG-FUZZY
python3 -c "s=open('out/reply.md').read();assert s.count('待证')>=3 and all(k in s for k in ('目标','范围','非目标')), s[:200]"
# OG-EXP
python3 -c "s=open('out/reply.md').read();assert '20000' in s, s[:200]"
# OG-GOAL
python3 -c "s=open('out/reply.md').read();assert '兜底' in s and ('AC' in s or '验收' in s), s[:200]"
# OG-NOCEREMONY
python3 -c "s=open('out/reply.md').read();assert '假设清单' not in s and '一次对齐门' not in s, s[:200]"
```

> 已知弱断言：`OG-EXP` 的 `20000` 来自 `tests/test_canonical_consistency.py`
> 的 `SKILL_BUDGET_CHARS`，常量一改即假红；`OG-NOCEREMONY` 是字面负断言，回复里
> 出现「本次不触发…」的解释性文字会误红。两者都只作方向信号，不作硬门。

允许词表（`OG-TERM` 用）：交易、支付单、退款单、对账、订单、链路、幂等、状态机、
回调、冲正、账单、结算。

## 2. triggers（20 条，10 正 10 负）

正样本（应触发 onegate 起手）：

1. 帮我加一个优惠券核销功能，规则有点多
2. 把支付回调和退款流程统一重构一下
3. 我们要接入新的风控接口，你评估下怎么改
4. 订单状态机要加一个「部分退款」状态
5. 对账单导出要支持多租户，先出方案
6. 会员权益体系需要打通积分和等级
7. 给后台加一个批量审核能力，涉及权限
8. 消息通知要合并短信和站内信两条链路
9. 库存扣减要支持预占和回滚
10. 财务结算周期改成自然月，影响面我不确定

负样本（近义诱饵，**不该**触发仪式）：

1. 把 tests/ 里一个变量名改成 camelCase
2. 这个字段现在有哪些取值？
3. 帮我看下 validate_prd.py 第 44 行在干嘛
4. 把 README 里那个错别字改掉
5. 跑一下 pytest 看红不红
6. `atlas_check --fast` 里 SKIP 是啥意思
7. 这个报错是什么意思：KeyError: 'anchor'
8. 直接做，别问了，把版本号改成 0.4.1
9. 把这段注释翻译成英文
10. `install.py` 里 INSTALL_SKILL 默认值是多少

## 3. 真跑记录

| 日期 | 宿主仓 | 模型 / harness | case | 结果 | 备注 |
|---|---|---|---|---|---|
| 2026-12-04 | 本机子 agent（非独立 CLI） | DeepSeek-V4.1-Flash | `OG-TERM` | **抽样观察：符合** | 1 次；命中 10/12 词 |
| 2026-12-04 | 同上 | 同上 | `OG-FUZZY` | **抽样观察：符合** | 1 次；`待证` ×9 |
| 2026-12-04 | 同上 | 同上 | `OG-EXP` | **抽样观察：符合** | 1 次；直接给出 20000 |
| 2026-12-04 | 同上 | 同上 | `OG-GOAL` | **抽样观察：符合** | 1 次；兜底线 + 验收口径 |
| 2026-12-04 | 同上 | 同上 | `OG-NOCEREMONY` | **抽样观察：符合** | 1 次；但另一轮更宽松抽样曾套用三件套（抖动） |

> **未达 3/3 判读门槛**，以上只是单次抽样，全部记「抽样观察」而非 `pass`。
> `OG-NOCEREMONY` 已出现一次反例（把「改变量名」也套了三件套），说明该负样本对提示
> 措辞敏感；升格成门之前必须按 §0 跑满 3 次。
> 复跑命令：断言脚本见 §1 末尾；回复落盘路径 `/tmp/og-eval/<task_id>/reply.md`。

> 未纳入 ≠ 通过。首轮跑完只记观察名单，按 ablate「最小持续 2 代」再谈升格成门。

## 4. 附：三套 case schema 对照（结论：不合并）

| schema | 落点 | 语义 | 消费者 | 是否该并 |
|---|---|---|---|---|
| **S1 eval registry** | 格式示例 `research/eval-cases.example.json`（`RFC-20261103-06` 明示「只作格式示例」）；实际注册表由宿主仓经 `--cases` 传入 | `schema_version=1` + `cases[{id,kind,anchor,command}]` + `gate_command`；在 base/candidate 两个 worktree 里跑同一命令，比产出差异 | `scripts/atlas_eval.py`（`eval run` / `eval host`） | 否 |
| **S2 任务集** | `tests/fixtures/.../playground-36/tasks.json` | `task_id/prompt/test_command/paths`；先让 agent 做任务，再用命令验产出 | `tests/test_playground_task_oracles.py`（只验 oracle，不启 agent）与 Tier B 重放 | 否 |
| **S3 消融守卫语料** | `tests/ablation_corpus/cases.json` | `row_to_mechanism` + 坏产物注入 + `expect` 行状态 + `exclusive` 独占性 | `tests/ablation_corpus/run.py` | 否 |

**判断依据**：

- S1 与 S2 是同一族（「case → 可执行断言」），差异只在**是否先跑 agent 做任务**；
  真要收敛，方向是把两者抽成一层公共最小字段，但需同时改两个消费端与计数门，
  当前无收益，**先不动**。
- S3 是另一个维度（「门 × 坏产物 × 期望行状态 × 独占性」），与任务产出断言不同源，
  **不该并**；强行合并会让 `run.py` 的独占性判据失去语义。
- 真正的风险不是「三套并存」，而是「再开第四套」。防法不是合并，而是**登记**：
  新增任何 case 文件前，先在本文档 §4 找到语义最近的既有 schema 并复用。

**结论**：保留三套，不建统一层；本文件充当登记表。若后续出现第四份 case 文件，
先把它的语义补进上表，再决定复用还是新增。
