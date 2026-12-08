# REVIEW-20261208-01-ablate-extensions-a（评审人 A）

> 评审对象：`proposals/RFC-20261208-01-ablate-source-deadweight-and-chain-profile.md`（v1 草案）
> 评审人：tech-proposal-reviewer 实例 A（fresh context，未参与起草，只读评审，2026-12-08）
> 输入冻结：RFC v1 + `skills/atlas-ablate/SKILL.md` 正本 + `shared/global-rules.md` §11/§12 + `shared/closeout.md` 步骤 3/4.5 + `proposals/RFC-20261207-03/05`（差异化对照物）+ `proposals/README.md` §2.1
> **总评：修后通过（PASS_WITH_CHANGES）——2 Critical / 5 Major / 5 Minor，全部处置完毕（处置见 RFC §6 处置表）**

## 独立复述（KICKOFF §4.1）

给 `skills/atlas-ablate/SKILL.md` 加两个纯文本扩展——A「源码面死重清单」：对源包 `scripts/`、`adapters/` 的零引用死代码，以「全仓引用扫描零命中 ∧ 消费面四查零命中 ∧ 试摘后全量测试绿」双证据立案，进减法报告由维护者拍板后按 §11 退役语义以普通工程批执行（不进 ablation.py 事务，tests/ 与契约文本不在对象内）；B「链路成本画像」：每代 ablate 报告固定加一张四链路成本表，供性能攻击选题，攻击立项只走 §3.5 五道闸。零门零代码零定时器，不执行任何具体删除。

## 意见清单（原文要点）与处置

| # | 级别 | 意见要点 | 处置 |
|---|---|---|---|
| C1 | Critical | 消费面四查不闭集且「零引用扫描」域未定义：CI 调用串（`tests.yml:50/53` 调 `atlas_defer.py scan`/`preflight.py`）、shell 互调（`duty_signals.sh`→`promotion_readiness.py`）、skills 文本面（`decision_record_check.py` 唯一运行时消费者是 SKILL.md 文字）、动态 import（`install.py:134`、`backflow.py:54`、`atlas_solution.py:31/41/156` 经 `importlib.util.spec_from_file_location`）；对无测试仅被 CI/shell 调用的脚本会产出假死重 | **采纳**：证据①升级为全文件类型双键扫描（符号名+文件名，命中清单贴报告）+ 五查（新增调用串面、入口面补动态加载边与 CLI 注册、文档面扩 skills/duty-review/AGENTS/RUNBOOK）+ 人工运行型工具标记不立案 |
| C2 | Critical | 快车道准入缺件：README §2.1（2026-12-04 规则）要求改 SKILL.md 行为面必须同步 `tests/test_skill_<name>.py`（正断言+删句必红变异命中预期违规码）+ 触及 skills/ 须附 `atlas eval host` Tier A 绿灯 + 车道声明行；RFC 现文「测试防线：无新增」不成立（混淆「机器门判据」与「SKILL 行为面判据」）；先例 `tests/test_skill_atlas_ablate.py`（§3.5 措辞钉）已存在 | **采纳**：§3 改动面 + §4 命令 + 头部车道行；契约测试增 17 针 |
| M1 | Major | 四链路互相包含且跨环境混排撞 §1「绝对 ms 不跨环境」：①⊂②（`atlas_workflow.py:527` `build_verify_review_cmd`）、④⊂③（`release.py:363/372`）；「触发频次/代」采集口径未定义 | **采纳**：§2.6 环境列、同环境内排序、嵌套子链只记增量、频次注明来源、非闭集声明、扩链路走五道闸 |
| M2 | Major | token 列链路粒度不可操作：§5 放弃逐机制归因的论据（同会话交织物理不可分）逐字适用于链路粒度，①永远嵌在②会话内 | **采纳（推荐项 b）**：砍 token 列，§2.6 记理由与加列重议条件 |
| M3 | Major | 证伪条件不齐 G2 形态：A 无观察期限且取证面过窄（步骤 11 按需触发，`grep "复活评估"` 大概率永不命中）；B 报告文件占位符不可机械解析、「零刷新」无命令、代际不定时导致判据休眠 | **采纳**：§2.2 重写——期限 2 代际或 6 个月；A 取证面扩五信号（复盘∨CI红∨pytest红∨bugs.md∨revert）；B 戳机制 + 报告锚定跨代账本登记行 + 两段式降级 |
| M4 | Major | 试摘载体与 §1/§9 边界未切割且基线未定义：「临时工作树」措辞含混（`git worktree add` 与 §1 字面禁令擦边）；在飞未提交改动时 HEAD 基线与工作树基线结果不同 | **采纳**：§2.5 载体钉死 /tmp 全树副本（§9 协议）或 `worktree add --detach`；验证性动作声明；基线 = 当前工作树（含在飞改动）须声明 |
| M5 | Major | §4 验证序列不完备：改完正本必须先再装配否则 diff 必红；空目录探针未提处置；未用 `tests/run_parallel.py` 标准入口（RFC-20261207-03 起） | **采纳**：§4 重排为干净 worktree 协议 + 标准入口 + 探针照跑留证 |
| m1 | Minor | §2.5/§2.6 落位歧义（仿 `## 3.5` 顶层同级先例）；「§0 目的段」指名失准（目的是无编号前言） | **采纳**：RFC 措辞修正 |
| m2 | Minor | 证据② 输出「……」省略未标节选 | **采纳** |
| m3 | Minor | 摘要「golden 逐字节」在 §2.5 判据无对应物 | **采纳**：改「§2.5 双证据」 |
| m4 | Minor | 删除对象命中 `pkg_digest.NON_ASSEMBLED_SCRIPTS` 13 件时须同批同步清单与测试 | **采纳**：写入 §2.5 执行纪律 |
| m5 | Minor | `~/.agents` 硬编码——install 实际探测 `.agents/.claude/.codex` 三平台目录 | **采纳**：§3 副本行拆两层 |

## 拷问维度回应（原文要点）

a. 第五类漏网消费面——有（见 C1），装配 golden 夹具面核过无问题（试摘全量 pytest 兜住）；b. 试摘与硬边界——字面擦边、实质可切割（`worktree add` 不在 §1 字面禁令清单且不动主树，RFC-20261207-03 §4 有 /tmp 隔离 worktree 先例）；c. 四链路——重叠确凿（①⊂②、④⊂③），E2E 真跑/装配链路未入 v1 属可接受取舍；d. token——不可操作，砍列（推荐 b）；e. 证伪——A 可判、B 半可判（修后齐套）；f. 过度设计——A 已薄（双证据+五查+试摘为必要最小集），B 可砍 token 列，「近一次结构性改进」列有实值保留；g. 大白话——§0 合格（改什么/为什么/谁感觉到/不变什么都答了），执行成本口径偏乐观已补。

## 总评理由

方向正确、差异化边界经查证成立（对 RFC-20261207-05 是「采纳仓装配面减负 vs 源仓死重清点」，对 RFC-20261207-03 是「执行先例 vs 选题面」）、最强反方回应站得住；两个 Critical（立案判据不闭集会产假证据、快车道准入缺件）不修不能落刀，M1/M3 关乎机制自身可信度与可证伪性，须同批修——均已同批处置。
