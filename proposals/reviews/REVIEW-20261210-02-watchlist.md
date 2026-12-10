# REVIEW-20261210-02 外部项目追踪清单（WATCHLIST）评审留痕

> 评审对象：`proposals/ANALYSIS-20261210-02-external-watchlist-mechanism.md`
> 评审人 = tech-proposal-reviewer 子 agent，**修后通过 0C·7M·4m**，意见全采纳已修入原文。

## 评审抓到的事实性问题（全信，已修）

| # | 发现 | 处置 |
|---|---|---|
| M4 | 来源表 4 处与仓内记录不符（nop-chaos-flux 探针 archive 不入库、nop-entropy 无评估记录、BMad 实为 RFC-20261122-07 已吸收、AOCI 措辞相反） | 全部按仓内真实记录校正；清单收窄到 7 个出处可查的项目 |
| M3 | **实测 8 仓 releases API：约半数无 release**（flux/evals/harness² 均为 0），「新 release 即看」对这些无效；OpenSpec 90 天 15 版（高频） | 触发器分类型：有 release 盯 release / 无 release 盯 commit Atom / 稀疏盯 release.atom；高频仓批次看；已核查列无 release 填 commit 短哈希 |
| M2 | 方案 :37「后续可挂脚本」撞后置登记门（atlas_defer.py scan 实测报 1 处） | 改措辞为「取数方式 = Atom 优先、API 兜底」 |
| M1 | 回写路径未定义（谁维护、谁只读） | 写死：WATCHLIST 只由交互会话与周扫会话维护，巡检只读只报告 |
| M5 | 入选标准未定义（为什么挑这 10 个） | 定三条规则 + 开放观察行项目不重复入表 + 观察行尾注「版本盯防见 WATCHLIST」 |
| M6 | 产出格式与既有「外部情报·」口径不一致 | 产出三分：无更新只回写 / 有可吸收点按 README.md:52 完整格式落行 / 每轮 ≤5 条 |
| M7 | 报告节律冲突（每发版落行违背「大多数时候是静的」） | 发版只回写状态，可吸收点才落 QUEUE 行 |
| m8 | 与周扫边界不准确（周扫已会回看老项目） | WATCHLIST = 周扫对已入列老项目的去重来源 |
| m9 | 证伪条件不可度量 | 加「触发次数」列 |
| m10 | 决策请求第 3 项伪选项 | 按仓库实测分类定触发器，不二选一 |

## 用户拍板并入

- 频率：**每周一次、独立于每日巡检**（用户原话「每日巡检没必要，一周来一回就行」；「3 个月太长，更新迭代很快」）
- 触发：不设固定 3 个月上限，事件驱动 + 每周对比

## 结论

修后通过。最小实现：WATCHLIST 只由交互/周扫会话维护；巡检只读；取数 Atom 优先；首批 8 个项目（出处已核；nop-entropy 自 QUEUE.md:72 并注、Trellis/AOCI 按用户拍板去掉、OpenSpec/spec-kit 按用户加回）；证伪 = 3 个月后按触发次数 + 产出行数统计。
