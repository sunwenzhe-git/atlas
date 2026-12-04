# 决策记录：`atlas-dogfood` 新仓暂不立项（RFC-20261204-05 Phase 1）

> 日期：2026-12-04　状态：已定案（双评 FAIL 后改判）　性质：投入面暂缓
> 影响面：不建新仓；先按 Phase 0 扩 `atlas-playground` 的确定性验证面。

## 1. 触发

源仓无完整 `.atlas/`，`atlas_check --fast` 实测 27 SKIP / 2 N/A / 1 OK；该盲区已在
`RFC-20261122-05` 评审 m4 登记。现有采纳面验证集中在 `atlas-playground`，但
`eval-cases.json` 只有 5 条（check-fast / skills-stub / plan / plan-cleanup / metrics），
没有 dispatch / verify / finish 的确定性 case，也没有 requirements 变更/缺陷节点。
外部无可复用的全链 dogfood 仓（SDD 样例与治理单点工具均不覆盖本链）。

## 2. 决策

**不新建 `atlas-dogfood` 仓（暂不立项）**；先在 `atlas-playground` 就地补 3 条确定性
eval case 与 requirements 种子（Phase 0）。只有 Phase 0 证明「单仓装不下」时才重开。

## 3. 机器可读块

```yaml
decision: 暂不立项
consumer: Atlas 维护者与 CI（改装配/执行器时的采纳面回归）
evidence_problem: 源仓 27 SKIP/2 N/A/1 OK；playground eval-cases 仅 5 条，无 dispatch/verify/finish 与 requirements 变更/缺陷节点
evidence_benefit: 暂无——Phase 0 未跑，未证明新仓能抓到源包测试漏掉的采纳面缺陷
sample_n: 1
cost_share_pct: 0
budget_cap: 新仓维护 <=1 人日/代、CI <=5 分钟；Tier B <=1M tokens/代（对齐 R5 实测 590k-880k）
falsification: Phase 0 连续 3 代未发现源包测试漏掉的采纳面缺陷 => 停止加 case；3 代窗口内不启动 Phase 1
deadline: 2027-03-31
stop_loss: 3 代无收益证据即关闭 Phase 1，保留 Phase 0 的 case
insurance_exemption: 否
rollback: 不建仓即无回滚面；若已建仓则归档任务并删仓
min_generations: 2
reopen_condition: Phase 0 出现 >=2 代「playground 单仓无法隔离」证据，或 eval-cases 与消融实验互相污染
owner: maintainer
```

## 4. 依据

| # | 依据 | 取证 |
|---|---|---|
| 1 | playground 已覆盖 §12 / E2E / finish，r1 的「覆盖不完整」不成立 | `EXPERIMENTS.md` R5 |
| 2 | 真实缺口是确定性 case 与 requirements 节点 | `eval-cases.json`；`shared/single-source.md` §1 需求节点行 |
| 3 | 外部无现成全链 dogfood 仓 | `RFC-20261204-05` §1.2 |
| 4 | 新仓收益证据 n=1，按 §3.5 G1 不通过 | `skills/atlas-ablate/SKILL.md` §3.5 |

## 5. 非目标

不建 `atlas-dogfood` 仓、不改源包代码与门、不新增遥测。

## 6. 复评（2026-12-04，维护者拍板）

T7 Tier B 首代抓到 4 个采纳面缺陷，触发 RFC-05 §2.5「扩语料并复评 Phase 1」。复评结论：
**维持「暂不立项」**。

- §2.3 重开条件均未命中：① 资产仍在 `dogfood` 分支/worktree 隔离，未与 ablate 抢任务；
  ② 4 个缺陷均为源包采纳面（参数透传 / 门判据 / teardown 路径 / 索引残留），不是
  「playground 单仓无法隔离」，且已全部在源包修复并补单测。
- G1 双证据仍为 `sample_n=1`（仅 T7 一代），不满足 n≥3 或成本份额 >5%。
- 行动：扩语料——3 条零 LLM 的 Tier A case（verify-escalate / finish-unchanged /
  archive-reindex），把本轮 LLM 发现转为确定性回归；teardown 归源包生成器行为钉。
- 3 代证伪窗口继续计时，本代记为第 1 代；窗口内不启动 Phase 1。
