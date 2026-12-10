# ANALYSIS-20261210-02 外部项目版本追踪清单（WATCHLIST）——机制补件

> 评审留痕：`proposals/reviews/REVIEW-20261210-02-watchlist.md`（tech-proposal-reviewer：修后通过 0C·7M·4m，意见全采纳已修入）
> 状态：**已落刀已推（b309df0，2026-12-10）**（用户 2026-12-10 提议：「有一些东西要长期观察，应该有个观察室，有一堆 github 链接，每当有新的版本就看看，改了什么，哪些思想可以用到」）
> 一句话：给已评估过、值得长期盯的外部项目建一张**独立 WATCHLIST**（网址 + 已核查版本/日期 + 下次核查触发），挂到既有巡检链路做**周期复查**，产出进既有 QUEUE 观察室——不是新观察室，是给已有机制补一个「版本变化」触发源。

---

## 1. 现象与动机（Why）

**现状**：QUEUE 观察室已有 68 条观察行、26 条带 github 链接，每条都写了「复核期限」。但这些条目是**事件驱动**的——用户直送 / Trending 周扫 / 巡检发现时才看。没有一条是「**这个项目出了新版本 → 主动去对比上次版本，看改了什么**」。

**要补的**：用户想要的是——一张我认可、值得长期盯的外部项目清单，每当其中某个出新版本，就去看：改了什么 / 有哪些思想 Atlas 能吸收。

**与既有机制的边界**（不重复）：
- **Trending 周扫**（`duty-review/TRENDING-WEEKLY-PROMPT.md`）= 找**新**项目（雷达；对老项目只回看新机制形态）。WATCHLIST = 盯**已认可**项目（哨兵）——周扫对已入 WATCHLIST 的老项目，版本变化交给 WATCHLIST 承接，不重复分析（评审 minor 8）。
- **QUEUE 观察室** = 决策流（要不要立项/吸收）。WATCHLIST = 信息流（版本变化信号）。WATCHLIST 的产出**进**观察室，不替代它。
- **每日巡检** = 仓内决定/悬案流水。WATCHLIST 是仓外信号源，巡检时可顺带核一眼。

## 2. 核心定案（The Decision）

### 2.1 新建 `duty-review/WATCHLIST.md`（独立清单，不进 QUEUE）

```
# 外部项目追踪清单（WATCHLIST）

> 用途：对已评估、值得长期盯的外部项目做**版本追踪**。不承载决策（决策走
> QUEUE 观察室）；本表只承载「上次看到哪、下次什么时候再看」。
> 维护：随每次复查回写「已核查版本/日期」。

| 项目 | 网址 | 已核查版本 | 日期 | 关注点（为何盯） | 下次核查触发 |
|---|---|---|---|---|---|
| nop-chaos-flux | https://github.com/entropy-cloud/nop-chaos-flux | 待补 | 2026-12-09 | flux 测试后端/视觉基线演进 | 新 release 或 3 个月 |
| nop-entropy | https://github.com/entropy-cloud/nop-entropy | 待补 | 2026-12-09 | XDSL/可逆计算；autotest 录制回放 | 新 release 或 3 个月 |
| ... | ... | ... | ... | ... | ... |
```

**行字段**：`项目 | 网址 | 已核查版本 | 日期 | 关注点（为何盯） | 下次核查触发`——6 列，一行一条，机器可读（版本对比取数方式 = Atom 订阅源优先、GitHub API 兜底，见 §2.4）。

### 2.2 入选标准与初始清单（评审第 5 条：入选规则先定义）

**入选标准（规则写死，防随意挑）**：
- ① 仓内有明确评估/吸收记录（ANALYSIS / RFC / QUEUE 观察行），关注点可引用；
- ② 有开放观察行的项目**不重复入表**（观察行已含复核期限，WATCHLIST 只承接「版本盯防」）；
- ③ 入 WATCHLIST 的行，在对应观察行尾注一行「版本盯防见 WATCHLIST」（同一项目两处留痕的漂移由此显式化）。

**初始清单（评审第 4 条已校正出处；第 5 条建议收窄到已评估且关注点明确的）**：

| 项目 | 出处（已核） | 关注点 | 触发器 |
|---|---|---|---|
| nop-chaos-flux | ANALYSIS-20261209-01 + RFC-20261209-02 | flux 测试后端/视觉基线演进 | 无 release ⇒ commit Atom |
| nop-entropy（Nop 平台） | QUEUE.md:72（AGE 行并注，理论正文未核） | XDSL/可逆计算/差量理论演进 | 稀疏（2 release，最新 2025-12-10） |
| superpowers（obra） | QUEUE.md:101 + ANALYSIS-20261209-02 | 三大件是否转机器门禁 | release（17 个，中频） |
| superpowers-evals | 同上（Quorum 行为评测） | 场景资产/判定面演进 | 无 release ⇒ commit Atom |
| harness² | QUEUE.md:104 + ANALYSIS-20261210-01 | 三小件可抄落地后是否仍有新形态 | 无 release ⇒ commit Atom（最近 2026-11-02） |
| BMad / bmad-loop | RFC-20261122-07 已吸收 | 回收面/派工面先例演进 | release（8 个，中频） |
| OpenSpec | 生态定位评估（分享叙事 + 多 RFC 引用） | spec 框架竞争/协作演进（并存 vs 全用 Atlas 生态判断） | release（63 个，高频——按周聚合看） |
| spec-kit | QUEUE.md:34（2026-10-18 评过 v1.1.2→v1.2.1） | 目录化扩展/逐版本条目演进 | release（高频） |

### 2.3 复查机制（挂既有链路，不新起 cron）

1. **维护与回写**：WATCHLIST 只由**交互会话与周扫会话**维护；每日巡检只读、只报告、只往 QUEUE 追加（不直接改表）。每周一次对比版本，有更新则记一行进 QUEUE 观察室（格式见 §2.4）。
2. **产出三分（评审第 6 条：不制造无出室判据的条目）**：
   - **无更新 / 无可吸收点** ⇒ 只回写 WATCHLIST「已核查版本」列，**不落 QUEUE**（无噪音）；
   - **有可吸收思想** ⇒ 按 `duty-review/README.md:52` 完整格式落「外部情报·<项目> vY 版本变化」行（含来源 URL、机制参考点、拟走车道、升室+出室条件），不另起「WATCHLIST-」前缀；
   - **每轮上限 ≤5 条**（参照周扫口径，防高频仓刷屏）。
3. **报告节律（评审第 7 条）**：发版只回写 WATCHLIST 状态；**只有可吸收点才落 QUEUE 行**，且每轮 ≤5 条。巡检机器状态行不因 WATCHLIST 变化而刷（QUEUE 无新行即「今日无事」）。

### 2.4 触发器分类型（评审第 3 条实测）

实测 8 仓的 releases API（2026-12-10）：**约半数仓库无 release（nop-chaos-flux / superpowers-evals / harness² 均为 0），"新 release 即看" 对这些无效**；OpenSpec 90 天 15 版（高频），bmad-loop 2 月 8 版（中频）。

| 仓库形态 | 盯什么 | 取数 | 最短间隔 |
|---|---|---|---|
| 有 release（superpowers / bmad-loop / helixharness / OpenSpec） | release 版本 | GitHub API（`releases/latest`） | 高频仓批次看（OpenSpec 按周聚合） |
| 无 release（flux / harness² / evals） | 最近 commit | Atom 订阅源（`commits.atom` / `tags.atom`，不占匿名额度，实测 200） | 「最近 commit 日期」变化 |
| 发版稀疏（nop-entropy） | release 版本 | Atom `releases.atom` | 版本变化 |

"已核查版本" 列：无 release 仓填 commit 短哈希。**匿名额度限制（60 次/时，实测打到 403）已虑**：Atom 优先、API 兜底。

### 2.4 克制设计（吸取现有教训）

- **不是雷达**：不每周全量扫 10 个项目。只在「触发阈值到」时看。大多数时候 WATCHLIST 是静的。
- **零新门、零新字段**：只加一个 markdown 文件 + 巡检 prompt 一句「顺带核 WATCHLIST」。
- **可回滚**：删文件即回滚，不接任何门禁/契约。

## 3. 最强反方与证伪条件

- **最强反方**：这又是「自动化的重复劳动」——每周看一遍 10 个项目，大部分没更新，全是噪音；真更新了，AI 自己评估又形成新的「无人在环」闭环（QUEUE 机制当初设计要切断的）。已有 Trending 周扫难道不够？重复造。
- **反驳**：Trending 是「找新项目」（雷达），WATCHLIST 是「盯已认可项目」（哨兵）——事件流不同。且克制设计（触发式不看全量）+ 产出走既有观察室 + 吸收仍人拍板，恰好避开「无人在环」。
- **证伪条件**：若执行 3 个月后，WATCHLIST 复查记录显示「大部分行从未触发 / 触发了也无新参考」（按行内「触发次数」累计可查）→ 说明这 8 个项目不值得长期盯 → 缩清单或退役机制。

## 4. 影响范围

| 面 | 影响 |
|---|---|
| 新文件 | `duty-review/WATCHLIST.md`（观测面，零门禁） |
| 巡检 prompt | +一句「顺带核 WATCHLIST 到期行」 |
| QUEUE | 无结构变更（产出走既有观察室格式） |
| 门禁/契约/装配 | 零改动 |

## 5. 决策请求

1. **做不做**这个 WATCHLIST（含首批 10 个清单）
2. 首批清单要不要调整（增删项目）
3. ~~触发间隔选择~~ → **已按用户拍板定案**：每周一次、独立于每日巡检（用户原话「每日巡检没必要，一周来一回就行」）；每仓库的**触发器形态**按 §2.4 实测分类定（release / commit Atom），不二选一。
4. ~~怎么跑~~ → **已按用户拍「1」落定**：挂周六 Trending 周扫同一天（`duty-review/TRENDING-WEEKLY-PROMPT.md` 新增「第 0.5 步：WATCHLIST 版本对比」），复用现有会话链路，不新增 cron（平台一会话一自动化限制）。
5. ~~首批清单~~ → **已按用户三轮调整定稿 8 个**：flux / nop-entropy / superpowers / superpowers-evals / harness² / BMad / OpenSpec / spec-kit（+nop、-Trellis、-AOCI、+OpenSpec、+spec-kit）。
6. **落刀**：`duty-review/WATCHLIST.md` 已建（8 行清单）+ 周扫 prompt 第 0.5 步已插。待拍：提交推送。