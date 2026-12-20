# ANALYSIS-20261220-01：hermes-agent-self-evolution 技能进化护栏套件——机制备忘

> **来源批次**：2026-12-20 Trending 周扫；对应观察行 = `atlas:duty-review/QUEUE.md:137`（深度分析注记在 `:141`）。
> **仓库**：[NousResearch/hermes-agent-self-evolution](https://github.com/NousResearch/hermes-agent-self-evolution)。
> **取证**：GitHub API 403 限流，**HEAD 未钉**；树清单经 jsdelivr（`data.jsdelivr.com/v1/packages/gh/...@main?structure=flat`，29 个 blob）取得，据此定位并只读抓取 `evolution/core/constraints.py`（323 行全文）、`evolution/core/config.py`（110 行全文）、`evolution/core/stats.py`（`paired_permutation_pvalue` 段）、`evolution/skills/evolve_skill.py`（757 行，重点段）、`README.md`（14,945 B 全文）。取证日期 2026-12-20；未克隆仓库、未运行任何脚本。
> **许可证**：README 尾行「MIT — © 2026 Nous Research」；LICENSE 文件未逐字读。README 另声明 `Darwinian Evolver` 引擎为 AGPL v3 **且只作外部 CLI 调用**（Phase 4，未实现）。
> **外部数字口径**：榜单星数**未记**；README 内所有效果/成本数字（`~$2-10 per optimization run`、48 条响应统计、2→6 JSON 等）均外部自报，**未独立复核，勿直引**。README 自述其中一处（Qwen 2.5 3B 的 2→6）「is historical, not an estimate for current agents」。
> **读法**：只用 curl 只读抓取原文；外部仓库一行未运行。
> **引用约定**：不带前缀的路径指外部仓库 @main；Atlas 仓内引用写成 `atlas:路径:行号`。
> **评审状态**：**已双评（2026-12-20 tech-proposal-reviewer 单评审人一轮对抗评审，MiniMax-M4）：需重大调整（0 Critical / 15 Major / 8 Minor，全部处置）**。评审推翻了本备忘的病案基线与落点判断，并抓出一件被漏掉的、**Atlas 侧有真实偏差登记**的可抄件（顺序随机化）。明细见 §7。

## 0. 一句话结论

**判不立项（G1 不满足），但本备忘的推荐方向经评审后已修正。**

该仓的机制价值不在「用 LLM 进化 skill」（撞 `atlas:skills/atlas-ablate/SKILL.md:257` 不建分类器），而在它给进化产物套的**确定性硬约束**与**实验卫生**。经评审逐条实核后：

- **初稿列的三件「真缺口」中，两件要降级**：① 内容保留率——落点指错了文件（应在 `atlas:scripts/text_surface_usage.py`，不是 `ablate_all.py`，见 §7 M4），且与 `atlas:DESIGN.md:651` D185 的**在案否决**（明确否决 manifest/hash/指针校验）和 `atlas:research/decisions/2026-12-04-RFC-20261204-01-p2-p3.md` 的 **P2 暂不立项**直接相关（见 M2/M3）；② 配对显著性检验——Atlas 侧 `atlas:proposals/RFC-20261127-03-merged-recall-and-sandbox-evaluation.md:414-422` §8.5 **已有完整统计口径**（二元走 McNemar、连续走 paired bootstrap/Wilcoxon、独立样本单元 = 任务×臂×轮次），缺口只是「层 3 未接线」；且 hermes 的符号翻转检验**选型与层 3 的二元主判不匹配**（见 M5/M7）。
- **真正值得抄的是初稿漏掉的那件**：**每任务一次独立顺序抽取**（`_score_pairs` 注释「One independent order draw per inference unit, not per turn」）。理由不是「外部有实现」，而是 **Atlas 侧有真实偏差登记 ×2**：`atlas:research/2026-11-21-ablation-outcome-campaign-runbook.md:198` 的预登记五件套**明确要求「顺序随机」**，而两批层 3 **都违反了**——`atlas:research/2026-12-08-layer3-ab-report.md:33` 白纸黑字写着「偏差 1：臂序未随机。按 T1 A→B、T2 A→B、T3 A→B 执行」。这是**有判据、有违规、有外部现成实现、代价极低**的四角齐全缺口（见 §7 M8）。

**故本备忘的最终建议不是「加保留率」，而是「把顺序随机化补进 runbook 执行细则」**——零新代码、零新门。

## 1. 核错表

| 外部口径 | 核验结果 | 处置 |
|---|---|---|
| 榜单星数 | 抓取页未解析出；未独立复核 | 不引数字 |
| README「~$2-10 per optimization run」 | README 自报，无成本表支撑 | 标自报 |
| README 48 条响应统计 | README 自报，未复跑 | 标自报；只作「demo 不一定提升」的形态引 |
| README「2 → 6 JSON result on Qwen 2.5 3B」 | README **自认**「is historical, not an estimate for current agents」 | 不引 |
| `judge` 校准结果（16/16 满分给到错答案） | README 自报（32 次判断、本地 Ollama、cache off） | 标自报；作「判官分不是 ground truth」的自认证据引 |
| 许可证 MIT | README 尾行；LICENSE 未逐字读 | 标「README 口径」 |
| Darwinian Evolver AGPL v3 | README 表格明示「external CLI only」；Phase 4 未实现 | 只记边界 |
| 配置默认值 | **已回读 `evolution/core/config.py:31,34,35,49` 核实**：`max_skill_size=15_000` / `max_prompt_growth=0.2` / `min_content_retention=0.8` / `test_timeout_seconds=300` | 已核 |
| HEAD 版本 | **未钉**（API 403） | 升室须重抓并钉 HEAD |

## 2. ① 病灶与 Atlas 对应面对照

| hermes 做法（外部锚） | Atlas 对应面（仓内锚） | 关系 |
|---|---|---|
| **每 inference unit 一次独立顺序抽取**（`_score_pairs`：`rng = random.Random(f"holdout-order:{seed}")`，`first = {unit: rng.getrandbits(1) for unit in dict.fromkeys(units)}`，注释「One independent order draw per inference unit, not per turn」） | `atlas:research/2026-11-21-ablation-outcome-campaign-runbook.md:198` 预登记五件套**明确含「顺序随机」**；但两批层 3 **均违反**——`atlas:research/2026-12-08-layer3-ab-report.md:33`「**偏差 1：臂序未随机。** 按 T1 A→B、T2 A→B、T3 A→B 执行」；`atlas:research/2026-11-21-ablation-outcome-campaign-runbook.md:448`、`:496`（人工例外证据缺口同样记「臂序未随机」） | **本轮唯一四角齐全的真缺口**（评审 M8）：有判据（runbook:198）、有违规登记（×2）、有外部现成实现、代价极低。**建议优先于初稿那三件** |
| **内容保留率约束**：基线代码片段（fenced 逐行 + inline，空白规范化、长度 ≥3）要求 ≥80% 仍在候选里 | `atlas:scripts/text_surface_usage.py`（`RFC-20261204-01` P0/P1 已落刀）**已有半个原语**：`:39` `CODE_RATIO_THRESHOLD = 0.4`、`:114-124` 解析代码块行占比、`:138` 输出 `code_ratio`；`--inventory` 出 `路径/字节/注入方式/分类/修改时间`（`:127-135`、`:307-308`）。另有 `atlas:tests/test_canonical_consistency.py:35` `SKILL_BUDGET_CHARS=20000`（绝对上限） | **缺口成立但落点错、且撞在案否决**（评审 M2/M3/M4）：① 落点应是 `text_surface_usage.py --inventory` 派生列，**不是** `ablate_all.py`（后者 `:12` 自述只出 `catalog/baseline/runs/matrix/summary`，无 B 臂产物侧）；② `atlas:DESIGN.md:651` D185 **明确否决过机器化保留校验**（③ 被否：`_manifest.json` 四条件「维护面远超收益，属 D131 拒绝的脆弱机器强制形态」）；③ `atlas:research/decisions/2026-12-04-RFC-20261204-01-p2-p3.md` 已判 **P2 暂不立项**（`sample_n: 1` / `cost_share_pct: 0` / `deadline: 2027-03-31` / `reopen_condition: 攒满 ≥10 个真实会话且两文件读取率均 <80%`） |
| **相对基线增长上限**（≤+20%） | 同上（绝对上限 20000 字符）；`atlas:DESIGN.md:651` D185 的**病灶本身就是文本体积失控**（`frontend-design/SKILL.md` 实测 22,590 字符 / 41,453 字节，「全仓唯一重 skill 且无上限」） | **有真实病案与已定案前案**（评审 M2）：D185 已处理过这个病，且定案里含**人工保留核对**（批 1 外移 ≥2,590 字符并附「外移前后 section 清单」）+ 明示保留清单（`SKILL.md:21` §4.7/4.11 摘要不得外移）。A2 若不接 D185 = 绕过在案定案重提 |
| **醒目告警行字面守卫**：`Warning|Important|Caution|Incident|Never` 开头的行不得删改 | `atlas:tests/test_canonical_consistency.py:343-349` `VETO_WORDS`（**16 词条**）+ `:353` `VETO_EXEMPT_ANCHORS`；`atlas:skills/atlas-ablate/SKILL.md:308`「永不」清单 | **不可迁移**（评审 M14）：hermes 正则在 `skills/ shared/ research/` 的 `.md` 面**命中 0 条**（全中文），该守卫在 Atlas 恒真空转。迁移前置 = 中文关键词表 |
| **显著性检验作为改进必要条件**：配对符号翻转，p<0.05 且增益正才 `improved` | `atlas:proposals/RFC-20261127-03-merged-recall-and-sandbox-evaluation.md:414-422` §8.5 **已有完整统计口径**：二值配对「报 discordant pairs；样本足够时用 McNemar/精确检验」/ 连续「paired bootstrap 或 Wilcoxon，报效应量与 CI，不只报 p 值」/「独立样本单元 = 任务×臂×轮次」/「N=20–30 只作方向筛查」/「D207 的 L0 每代 ≤6 跑预算不扩大」；`atlas:skills/atlas-ablate/SKILL.md:291` 层 1 已在算「配对差值」、`:124` 已有「预登记最小可判差异」；另有 `atlas:research/2026-10-23-ablation-differential.md:450` 非目标明写「**不做统计显著性**」 | **不是缺口，是未接线 + 选型不匹配**（评审 M5/M7）：① §8.5 已把该做的事写全了，缺的只是 ablate 层 3 未接线；② hermes 的符号翻转是**连续差值**检验（等幅差值才走精确二项尾），而层 3 主判是**二元**臂盲 AC 判定 + 返工轮次（`atlas:skills/atlas-ablate/SKILL.md:118-120`，rubric v1 是 V1–V5 五格二元合取）——非零差极少、空集直接返回 1.0 ⇒ **几乎恒「无证据」**；③ 与 `atlas:research/2026-10-23-ablation-differential.md:450`「不做统计显著性」的口径冲突须先解 |
| **小样本诚实出口**：3 例 holdout 最小可达 p = 2⁻³，「这是正确答案不是 bug」 | `atlas:skills/atlas-ablate/SKILL.md:119` 「不可判」值（`:120` 不折算逃逸率） | **部分等价**：Atlas 有「不可判」但无「最小可达 p」量化提示。**且样本单位口径须先定**（评审 M6）：配对检验单位是**任务**（n=3，补题后最多 4），不是跑；层 3 实际是「3 任务 × 2 臂 + 种子探针 1 跑 = 基数 7 跑」（`atlas:skills/atlas-ablate/SKILL.md:93-94`），另有 A 臂同配置复跑、B 臂复跑上限 2 跑、L0 `2 配置 × 3 任务 = 6 跑`（`:97`）——聚合口径未定就谈 p 值无意义 |
| **holdout 卫生三项拒收**：同 task 跨 split 重复 / 同 conversation group 跨 split / 不完整 holdout 不给结论 | `atlas:shared/gates.md:144` 留出独立性三条（判据输出翻转 / 变异增量杀伤 / 结构不可达，缺一按「同夹具变体」驳回） | **已有等价且更严**：Atlas 三条由独立评审当场重放 |
| **每 conversation 一票（组内均值）** | `atlas:skills/atlas-ablate/SKILL.md:119` 主判按任务计 | **已有等价** |
| **关键词增益不算改进**：`--metric heuristic` 只记 `proxy_gain` + exit 3 + 禁 `--apply` | `atlas:skills/atlas-ablate/SKILL.md:291`「零命中不删门」、`atlas:duty-review/bugs.md:67`「判据可被形态满足」族 | **同向** |
| **测试在一次性 clone 跑 + 断言产物未被改动 + 源文件必须 tracked 且 == HEAD** | `atlas:skills/atlas-ablate/SKILL.md:291-292`「隔离副本 + sha256 逐字节还原」；`atlas:shared/gates.md:136` 变异证明「还原须逐字节一致」 | **已有等价且更严** |
| **exact/json 字面答案禁 LLM 判官** | `atlas:research/2026-11-21-ablation-outcome-campaign-runbook.md:90`「考官 LLM 判官不引入」 | **已有等价**；**但实绩有张力**（评审 minor 6）：`atlas:research/2026-12-08-layer3-ab-report.md:34`「偏差 2：盲评者不是人」——两批盲评都是 fresh-context AI，runbook 禁的是「考官 LLM 判官」不是盲评者，措辞不同但需在引用时说明边界 |
| **`--apply` 从不自动提交** | `atlas:skills/atlas-ablate/SKILL.md:39` 退役执行一律维护者拍板 | **已有等价且更严** |
| **结构完整 / 非空**（`_check_skill_structure` / `_check_non_empty`） | `atlas:tests/test_skill_frontmatter.py:219-221`（`RFC-20261210-02` 小件 3）：`name` 等于目录名、`description` 非空；装配侧 `atlas:install.py` 同判据 | **已有等价**（评审 M9，初稿漏映射） |

**病案判断（重大修订）**：初稿写「G1 零病案、层 3 只有首代 campaign（playground T1–T5 五任务）」——**事实基础错**（评审 M1）：
- 层 3 实际有**两批**、每批 7 跑；任务集是 `L3-T1/T2/T3`（`atlas:research/2026-12-02-layer3-task-set.md:1-5`），不是 playground 的 T1–T5（那是 runbook `:362` 的「任务集首版」来源）。
- 第一批已按**人工例外**退役候选组 G1：成本占比 **≈25%**、两批 14 跑全 0 FAIL、证据缺口含「臂序未随机 / B 臂单样本且未盲化 / 人盲评未达」（`atlas:research/2026-11-21-ablation-outcome-campaign-runbook.md:485-497`）。
- 且方向在两批间翻转（首批 T2「A 差于 B」→ 定案 indistinguishable `:457`/`:493` → 第二批 T1/T2「B 差于 A」）。

⇒ 准确的表述是「**有真实实验记录，但样本量 3、盲评非人、臂序未随机，不构成退役证据**」（`atlas:research/2026-12-08-layer3-ab-report.md:17`），不是「零病案」。

**G0 也须改**（评审 M13）：初稿说「消费者弱（消费方是 ablate 工具而非采纳仓）」。但 `atlas:scripts/text_surface_usage.py` P0/P1 正是在 `consumer: 维护者（消融 campaign / 文本面审计）；P0 脚本与人工评审` 下**已落刀**的——用同一标准判 G0 弱，与该先例不一致。准确表述 =「消费者存在但弱（维护者 + 源仓脚本），与 P0/P1 同级；真正不满足的是 G1」。

## 3. ② 机制拆解

### 3.1 约束校验器（`evolution/core/constraints.py`，323 行全文已读）

`ConstraintValidator.validate_all()` 按序跑五项，**任一项不过即弃**（文件头：「Every candidate variant must pass ALL constraints before it can be considered valid. Failed constraints = immediate rejection.」）：

1. `_check_size`：`len(text) <= config.max_skill_size`（默认 `15_000`，`config.py:31`）。
2. `_check_growth`：`(len(text) - len(baseline)) / max(1, len(baseline)) <= config.max_prompt_growth`（默认 `0.2`，`config.py:34`）。
3. `_check_content_retention`（仅 skill）：
   - 字面告警守卫：基线 body 中匹配 `^[ >*#_!\-]*(?:warning|important|caution|incident|never)\b` 的行须仍存在。
   - 半身守卫：`len(body) * 2 < len(original)` ⇒ 判错。
   - 代码片段保留率：`code_span_retention(body, original)`，阈值 `min_content_retention`（默认 `0.8`，`config.py:35`）。
   - 注释明写设计意图：「The growth limit only bounds additions, and an LLM judge can't see why a paragraph exists, so an optimizer can score *higher* by dropping hard-won specifics.」
4. `_check_non_empty`。
5. `_check_skill_structure`：YAML frontmatter 可解析为 mapping、有非空 `name` 与 `description`、body 非空、**无嵌套 frontmatter**。

`_code_spans(text)` 抽取口径：fenced code 去 ```lang 行后逐行收（规范化空白、长度 ≥3）；inline code 在**先剥掉 fenced 块之后**再匹配（注释解释了原因：否则闭合反引号会开出一个含中间散文的伪 span——真实的解析 bug 修复痕迹）。`code_span_retention` 判定「保留」= 仍是 code span **或**仍逐字出现在扁平文本里（允许片段从 fenced 挪到 inline）。

### 3.2 显著性检验（`evolution/core/stats.py`）

`paired_permutation_pvalue(baseline, evolved, *, exact_max_n=16, samples=20_000, seed=0)`：**单侧**、配对符号翻转随机化检验。等幅差值且 n ≤ 8192 ⇒ 精确二项尾；否则枚举前 16 个非零差 + 种子化 Monte Carlo。docstring 写死诚实边界：「With tiny holdout sets the smallest attainable p-value is 2**-n, so a 3-example holdout can never reach p < 0.05 — that is the honest answer, not a bug.」

**注意（评审 M7）**：这是**连续差值**的检验。Atlas 层 3 主判是二元，套上去几乎恒「无证据」。

### 3.3 顺序随机化（`evolution/skills/evolve_skill.py` `_score_pairs`）——本备忘最有价值的一段

```python
rng = random.Random(f"holdout-order:{seed}")
first = {unit: rng.getrandbits(1) for unit in dict.fromkeys(units)}
modules = (baseline, candidate)
for ex, unit in zip(examples, units, strict=True):
    start = first[unit]
    for arm in (start, 1 - start):
        scores[arm].extend(_score_holdout(modules[arm], [ex], metric))
```

注释：「One independent order draw per inference unit, not per turn.」

即：**每个推理单元抽一次先手，该单元内所有 turn 沿用同一顺序**。这治的是「固定 A→B 顺序」带来的系统性偏差（缓存、上下文残留、时间漂移都会单向累积）。

### 3.4 其他调用面

- `_holdout_units(dataset)` 评分前做三项拒收（task 跨 split 重复 / conversation group 跨 split / 不完整 holdout），holdout 单元 = group key。
- 退出码闭集：`0` improved / `1` error / `3` 无可部署改进 / `4` 样本太少——「没改进」与「样本不够」是两个不同的非零码。
- `--apply` 只在 `improved` 时允许；`--metric heuristic`、`exact:`/`json:` 模式一律禁 `--apply`。

### 3.5 README 自认的能力边界（诚实度本身是机制）

- 「A judge score is also not ground truth.」
- 「Tests may not exercise skill semantics.」
- 「evolved skills are written to `output/` for review; nothing is committed upstream automatically.」
- 判官校准实测（32 次判断、Qwen 2.5 3B）自报「both the correct sum and an off-by-one answer received maximum correctness on all 16 inputs」——**判官本身可能完全不校准**，而作者处置是「补 exact 模式、禁 apply」，不是「换更好的判官」。

## 4. ③ 可抄件清单

### D1 每任务一次独立顺序抽取（**唯一推荐件**，观察级，零代码）

- **迁什么**：runbook 预登记五件套里「顺序随机」的**执行细则**——每任务抽一次先手，该任务内所有轮次沿用；抽签结果揭盲前登记。
- **落点**：`atlas:research/2026-11-21-ablation-outcome-campaign-runbook.md` §2b/§4 的执行细则（纯文本，不进 `scripts/`）。
- **为什么是它**：四角齐全——判据在案（`:198`）、违规登记在案（`atlas:research/2026-12-08-layer3-ab-report.md:33` 偏差 1 + runbook `:448`/`:496`）、外部有现成实现、代价为零。
- **代价**：改 runbook 一段文字。无新代码、无新门、无新字段。
- **与在案观察行的关系**：与 `atlas:duty-review/QUEUE.md:110`（消融 v3.2 口径修正观察）观察项 ④「B 臂复跑：有没有翻转过单样本判负」同属层 3 实验卫生面，但两者治的病不同（顺序偏差 vs 单样本噪声），不重复。

### D2 内容保留率（**降级为观察，且须先解三个前置**）

- **落点已更正**：`atlas:scripts/text_surface_usage.py --inventory` 派生列（该脚本已有 `code_ratio` 解析，`CODE_RATIO_THRESHOLD=0.4`，`:39`/`:114-124`/`:138`），**不是** `ablate_all.py`。
- **三个前置未解**：① 与 `atlas:DESIGN.md:651` D185 ③「不建 manifest / hash / 指针校验」的在案否决如何共存（若只做报告派生列、不做校验，可兼容，但须明写）；② 与 `atlas:research/decisions/2026-12-04-RFC-20261204-01-p2-p3.md` P2 暂不立项的 `reopen_condition`（攒满 ≥10 个真实会话且两文件读取率均 <80%）是共用触发器还是新开一面；③ 保险型豁免范围（`atlas:skills/atlas-ablate/SKILL.md:187-189`：`shared/gates.md` / `shared/independent-review.md` 属保险面、永不进清单）。
- **口径修正（评审 M12）**：初稿自批评说「Atlas 正文里大量 `file:line` 锚不是 inline code ⇒ 保留率虚高」——**方向反了**。实测 `skills/` 目录 `file:line` 锚 **0 条**；`atlas:skills/atlas-ablate/SKILL.md` 有 19 条反引号路径锚、0 条 `file:line`；裸 `file:line` 锚集中在 `research/`（71）与 `proposals/`（626）——**不是 D2 的落点面**。真实风险是反过来的：**阈值会在合法锚漂移上误报**（Atlas 的锚 routinely 漂移/退役，本轮自查就抓出 5 处）。
- **与在案观察行的关系**：与 `atlas:duty-review/QUEUE.md:112`（gstack）参考点 ③「skill 契约产物级核对」相邻——都属「skill 文本完整性」面，但 gstack 判「声明的产物有没有产出」，本件判「既有文本有没有被删」，不重复。

### D3 增长上限（**不推荐**）

- 撞 `atlas:DESIGN.md:651` D185 已定案（病灶同为文本体积失控，已有绝对上限 + 人工保留核对清单）。再加相对增长上限 = 双实现。

### D4 配对显著性检验（**不推荐**）

- `atlas:proposals/RFC-20261127-03:414-422` §8.5 已写全（McNemar / Wilcoxon / 任务×臂×轮次 / N 分档 / 预算不扩大）；hermes 的连续差值符号翻转与层 3 二元主判**选型不匹配**；且与 `atlas:research/2026-10-23-ablation-differential.md:450`「不做统计显著性」的口径冲突未解。
- **与在案观察行的关系**：与 `atlas:duty-review/QUEUE.md:101`（尝试次数分档复活观察）相邻——该行已记「medium/low 返工不扣账，现行 charged 记账接不住审查轮次」；若用返工轮次做配对差，**指标本身有已知缺口**。

### D5（不建议抄）holdout 卫生 / 一次性 clone / exact 模式禁判官 / `--apply` 人审 / 结构完整

五件 Atlas 均已有等价且更严（见 §2 表），抄了就是双实现。

## 5. ④ 不抄件及理由

| 不抄件 | 理由 |
|---|---|
| DSPy + GEPA 进化优化器本体 | 撞 `atlas:skills/atlas-ablate/SKILL.md:257`「不建分类器（永不做 LLM 分类）」与 `:39`「退役执行一律维护者拍板」；Atlas 的减法引擎是确定性漏斗 + 人盲评，不是「让模型改模型」 |
| Darwinian Evolver（代码进化，AGPL v3） | 许可证 AGPL v3 + Phase 4 未实现；Atlas 无「自动改代码」需求 |
| `--eval-source sessiondb`（会话转录做训练集） | 与 `atlas:skills/atlas-ablate/SKILL.md:259-264` §5「禁 Atlas 侧遥测」正面冲突；README 自己写「Secret filtering is NOT anonymization」 |
| 判官校准脚本 | Atlas 明示不引 LLM 判官（`atlas:research/2026-11-21-ablation-outcome-campaign-runbook.md:90`），校准一个不引的东西无消费面 |
| Lean 4 形式化验证段 | 与 Atlas 无交集；README 自认「The proof is about Lean, not Python, token counts, formatting, redaction or end-user quality」 |
| 五阶段路线图（Phase 2–5） | 未实现，无可抄实物 |

## 6. ⑤ RFC 起案建议

**不起 RFC。** 唯一推荐件 D1 是 runbook 文本细则（快车道提示面），不需要 RFC；其余四件或降级为观察、或撞在案定案、或已有等价。**三值取「观察（带触发条件）」**，触发条件见 `atlas:duty-review/QUEUE.md:137` 的升室判据。

**若维护者要做 D1**：改 `atlas:research/2026-11-21-ablation-outcome-campaign-runbook.md` 的 §2b/§4，把「顺序随机」从预登记五件套里的一句扩展为执行细则（每任务一次抽签 + 揭盲前登记）。零代码、零门。**建议在下一代际层 3 开跑前落**——否则又会在新一批里重复「臂序未随机」。

**D2 若将来升室**，须先答的三个前置见 §4 D2。

## 7. 评审记录

**已双评（2026-12-20 tech-proposal-reviewer 单评审人一轮对抗评审，模型 MiniMax-M4，thoughtLevel xhigh）：需重大调整（0 Critical / 15 Major / 8 Minor，全部处置）。**

> 第一轮派工用 GLM-5.4 因服务端「Start Plan 余额不足」失败、无任何意见；第二轮改用 MiniMax-M4（异族，与主会话的 deepseek-v4.1-flash 不同源）后完成。第二路独立评审未跑，如实标注（可另会话「补评 ANALYSIS-20261220-01」）。

### Major 处置（15 条全采纳，逐条实核过）

| # | 意见 | 实核结果 | 处置 |
|---|---|---|---|
| M1 | G1 病案基线错：层 3 有两批 14 跑、任务集是 L3-T1/T2/T3、G1 已按人工例外退役（成本 ≈25%） | **成立**：`research/2026-12-08-layer3-ab-report.md:13` 确认「3 任务 × 2 臂 + 1 次复跑 = 7 跑」；runbook `:485-497` 确认人工例外 | §2 病案判断重写 |
| M2 | A2 增长上限在 Atlas 有真实病案与已定案前案（D185） | **成立**：`DESIGN.md:651` D185 病灶 = 22,590 字符无上限，且 ③ 被否 manifest/hash/指针校验 | §2 该行重写；D3 判不推荐 |
| M3 | A1/A2 落点有在案「暂不立项」判定未引（P2） | **成立**：`research/decisions/2026-12-04-…p2-p3.md` `reopen_condition` 与 deadline 齐全 | D2 三个前置第 ② 条 |
| M4 | A1 落点错：`ablate_all.py` 无 B 臂产物侧；`text_surface_usage.py` 才是（且已有 `code_ratio`） | **成立**：`ablate_all.py:12` 输出清单无产物侧；`text_surface_usage.py:39/114-124/138` 确认 | D2 落点更正 |
| M5 | A3 漏两处在案口径（`RFC-20261127-03` §8.5 已写全；`differential:450` 非目标「不做统计显著性」） | **成立**：`:414-422` 逐条实读 | D4 判不推荐 |
| M6 | A3 样本单位与跑数混了（跑 ≠ 任务），扩样本撞在案预算 | **成立**：初稿写「6 跑」，`SKILL.md:93-94` 是「基数 7 跑」；`SKILL.md:55` 例外通道 ≤4 跑 | §2 该行补样本单位口径 |
| M7 | A3 检验选型与层 3 二元主判不匹配 | **成立**：`stats.py` 是连续差值检验；`SKILL.md:118-120` 主判二元 | D4 判不推荐，注明选型问题 |
| M8 | **漏掉 hermes 最贴合 Atlas 的可抄件：顺序随机化**（有真实偏差登记 ×2） | **成立**：`runbook:198` 要求顺序随机；`2026-12-08-layer3-ab-report.md:33` 登记「偏差 1：臂序未随机」 | **升为 D1 唯一推荐件** |
| M9 | §2 表漏两项约束（非空 / 结构完整）而 Atlas 已有等价 | **成立**：`tests/test_skill_frontmatter.py:219-221` | §2 补一行 |
| M10 | 「产物集合完整性已机器化」不成立（实由 rubric 盲评格承载） | **成立**：`ablation-rubric-v1.md:28` V3 | §2 该行措辞已改 |
| M11 | §7 自标两处不诚实（`:213→:217` 无对应引用；未核面清单不全） | **成立**：全文确无 `:217` 引用 | 本节重写；该条删除 |
| M12 | §7 自批评「保留率虚高」方向反了（`skills/` 无 `file:line` 锚） | **成立**：实测 `skills/` `file:line` 锚 0 条；`atlas-ablate/SKILL.md` 19 条反引号路径锚 | D2 口径修正 |
| M13 | G0「消费者弱」与 P0/P1 已落刀先例冲突 | **成立**：P0/P1 的 consumer 同为「维护者 + 源仓脚本」 | §2 病案判断改 G0 表述 |
| M14 | 告警行守卫在中文语料恒真空转 | **成立**：正则命中 0 条 | §2 该行标「不可迁移」 |
| M15 | 三方结论不一致（QUEUE:137 / 备忘 / QUEUE:141） | **成立** | 本备忘为准确口径，QUEUE 两行已同步订正 |

### Minor 处置（8 条全采纳）

1. §0 措辞改「上限在 `tests/test_canonical_consistency.py:35` 判据⑧，不在 ablate 工具面」，补 D185 阈值来源；2. VETO_WORDS 行号改 `:343-349`；3. 三处错锚（`SKILL.md:143` / `gates.md:144` 变异钉 / `QUEUE:165`）已改，`QUEUE:165`→`:174`；4. A1 落点第二条（跨代账本加列）语义错配已删——retention 是文本对、账本行是跑；5. A1 补保险型豁免声明；6. §2「不引 LLM 判官」行补实绩边界（两批盲评是 fresh-context AI，`2026-12-08-layer3-ab-report.md:34`）；7. §6 框法改「三值取观察」；8. §4 三件各加「与在案观察行 X 的关系」。

### 评审指出的取证纪律问题（已改）

初稿 §7 声称「已扫过行号漂移」，但评审又抓出 3 处错锚（`SKILL.md:143` / `gates.md:144` / `QUEUE:165`），其中 `SKILL.md:143` 是**从旧提案抄来的漂移锚**（`ANALYSIS-20261208-01:33` 与 `QUEUE.md:14` 同源）。教训：**引用旧备忘的锚时必须重新实核，不能继承**。
