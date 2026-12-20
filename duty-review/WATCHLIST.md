# 外部项目追踪清单（WATCHLIST）

> 用途：对**已评估过、值得长期盯**的外部项目做版本追踪。不承载决策（决策走 QUEUE 观察室）；
> 本表只承载「上次看到哪、下次什么时候再看」。
> 维护：只由**交互会话与每周 Trending 周扫会话**维护（评审 M1 口径）；巡检只读、只报告。
> 复查：**每周一次**，随每周六 Trending 周扫执行（用户 2026-12-10 拍板，独立于每日巡检）。
> 产出：无可吸收点只回写「已核查版本」；有可吸收点按 `duty-review/README.md:52` 完整格式
> 落「外部情报·<项目> vY 版本变化」行进 QUEUE 观察室（每轮 ≤5 条）。
> 出处依据：`proposals/ANALYSIS-20261210-02-external-watchlist-mechanism.md`（已过评审修后通过）。

| 项目 | 网址 | 已核查版本 | 日期 | 关注点（为何盯） | 触发器 | 触发次数 |
|---|---|---|---|---|---|---|
| nop-chaos-flux | https://github.com/entropy-cloud/nop-chaos-flux | `61828dbc`（主干；无 release） | 2026-12-20 | flux 测试后端/视觉基线演进（版面骨架探针） | 无 release ⇒ commit Atom | 1 |
| nop-entropy（Nop 平台） | https://github.com/entropy-cloud/nop-entropy | release `20251210` / 主干 `ce2b1c0f` | 2026-12-20 | 差量理论本体已读（reversible-computation-for-programmers.md）：**ANALYSIS-20261129-03 已判机制无新增**（差量=Atlas 装配正副本/手写区/行级锚定已承载）；后续盯=有无新形态（如 autotest 转 UI 层） | 稀疏 release（最新 2025-12-10） | 2 |
| superpowers | https://github.com/obra/superpowers | `v7.1.0`（`522986d`，无变化） | 2026-12-20 | 三大件（多 Agent/长周期/回归守护）是否转机器门禁 | release（17 个，中频） | 1 |
| superpowers-evals | https://github.com/prime-radiant-inc/superpowers-evals | `f993ea55`（主干；无 release；末笔 2026-09-16） | 2026-12-20 | 行为验收方法论（Quorum 场景四件套/轨迹断言演进） | 无 release ⇒ commit Atom | 1 |
| harness² | https://github.com/google-research/harness2 | `6868817`（无变化） | 2026-12-20 | 三小件可抄落地后是否仍有新形态（12-Factor 镜片已评） | 无 release ⇒ commit Atom | 0 |
| BMad / bmad-loop | https://github.com/bmad-code-org/bmad-loop | release `v0.13.2` / 主干 `1bb0c431`（无变化，末笔 2026-12-15） | 2026-12-20 | 执行层回收面/派工面先例演进（RFC-20261122-07 已吸收）；12-14/15 主干七笔均为 Codex trust layout / worktree trust 修复（宿主特有不涉 Atlas 机制面） | release（≥8 个，中频；演进在 commit 侧） | 1 |
| OpenSpec | https://github.com/Fission-AI/OpenSpec | `v2.4.1`（release 无变化）/ 主干 `b63cc4fb`（2026-12-19，测试去 `process.env` 替换 + 社区 schema） | 2026-12-20 | spec 框架竞争/协作演进（并存 vs 全用 Atlas 生态判断）；v2.4.1 改手编辑保护 + dry-run 预览 = 与 Atlas install 侧前置漂移门（RFC-20261205-03）等价，无可吸收点 | release（高频 90 天 15 版——按周聚合看） | 3 |
| spec-kit | https://github.com/github/spec-kit | `v1.5.1`（release 无变化）/ 主干 `ef49c038`（2026-12-17，社区目录扩件 + BOM/PowerShell 小修） | 2026-12-20 | 目录化扩展/逐版本条目演进（QUEUE 观察室「外部情报·目录化扩展与逐版本条目」行评过）；1.5.1 为社区目录/preset 更新与小修，规模错位判断不变 | release（高频） | 3 |

> 取数：Atom 订阅源优先（`releases.atom` / `commits.atom` / `tags.atom`，不占 API 额度），GitHub API 兜底
> （匿名 60 次/时，实测 403）。无 release 仓「已核查版本」填 commit 短哈希。
> 去重：与 QUEUE 观察室既有行的关系 = WATCHLIST 承接「版本盯防」，观察行承载「决策」；
> 两处留痕不重复（对应观察行尾注「版本盯防见 WATCHLIST」）。
