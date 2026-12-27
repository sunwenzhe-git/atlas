# REVIEW-20261227-01-b — RFC-20261227-01 评审闭环三小件（r1 · B 路）

- **评审对象**：`proposals/RFC-20261227-01-review-loop-merge-check-conventions-rollback.md` r1 冻结正文
  （`archive/2026-12-27/claude-code-team-code-review/work/frozen-v1.md`，SHA-256 前缀 `91958e4c9286`）
- **基线**：HEAD `ac36e77`
- **评审者**：`tech-proposal-reviewer` 子代理（B 路 = 反方：为什么不该做 / 是否已被覆盖 / 是否翻案）；只读；64 次工具调用
- **日期**：2026-12-27
- **总裁决**：**修后通过**（0 Blocker / 11 Major / Minor 若干）

> 以下为评审者原文照录；处置见 RFC §7。

## 1. 总裁决

**修后通过**。件 1、件 3 改形态后可落；件 2 建议缩成「机器生成指针 + 一句判级封顶」，不愿加封顶则降观察。三件可单拍。

## 2. 清单

**Blocker**：无（未发现资损、不可逆变更或数据污染）。

**Major**

- **M1 件 1**｜退出码建议 `3` 撞封闭分配，`3` 刚随预算门退役。建议用 1，区分靠 JSON `status` + `post_merge_check`。
- **M2 件 1**｜「只认装配副本、不回落」使件 1 在源仓恒跳过。建议取运行脚本同目录的 `atlas_check.py`，装配态与源仓态通吃。
- **M3 件 1**｜外部源时序译反：merge queue 是落主干前的闸，件 1 是落主干后的探测器。后置可辩护，但须写明偏离理由，红时打印 `git revert -m 1 <sha>`；并披露 `--fast` 不含项目测试。
- **M4 件 2**｜隐形阻断：义务①未定级，而任一 Major 即 WARN，`finish` 对非 PASS 一律阻断，「零新机器门」在效果上不成立。建议写明「约定是证据源不是判级器，判级仍走 §10.4」。
- **M5 件 2**｜义务②落点会丢：RFC 写成字符串，转换器只收 dict。建议派工单写明 `{file,type,message}`。
- **M6 件 2**｜选法与真实数据冲突：正文写平铺 `conventions/*.md`，与「复用 load_specs」自相矛盾；「按命中数降序」偏好宽 paths，与既有 specificity-first 相反。建议递归并复用既有排序键。
- **M7 件 2**｜「想表达就写一份 `conventions/review.md`」撞 §4.1 触发条件。建议声明同受 §4.1 约束，或删去。
- **M8 件 3**｜「收口报告」无指名载体，而本仓有「硬条款必须指名载体」纪律。建议指名落在步骤 3 审批留痕旁。
- **M9 件 3**｜不是 L76(b) 升室：原缺口是「审查维度未单列」，件 3 不加审查维度，落刀后原句仍为真。建议记「部分承接」，勿核销。
- **M10 件 3**｜信息密度：无 flag 的仓里中风险恒为「revert 即可」。建议改条件式，仅当不能一步 revert（迁移、依赖、对外契约）才写撤销步骤。
- **M11 三处失实**（该节自称逐条实核）：
  - `RFC-20261123-01` 申报判决面已随 `558026e` 整删，不能作现状。
  - `workflow_dispatch.py:141` 是沉淀提示，注入在 `:131`；且结构规范命中满 3 时实现者拿到 0 份约定。
  - 件 3 改 `shared/` 属慢车道，却标快车道。

**Minor**

- 头部缺「分诊」「决议记录：不适用」；§4 漏列 `atlas_verify.py`；证伪条件无 owner 与期限。
- 外部源三处：「一切可逆」不在第 7 层，「分钟级」依赖 flag 与灰度；PR 模板适用全部 PR，本件收窄未注明；「单独核查审查者是否遵守」被省略未注明。
- 件 3「写不出按高风险」对高风险档是空话；件 1 测试应补「良性合并后应绿」，防恒红噪声。

## 3. 逐件反方结论

**件 1**：最强反方是「功能仅 3 天、零修复提交、观察室自记合并对账未真跑验证，治的是想象中的病」。前半属实，但不构成否决：§3.5 已改判「合理即可立案」，且它自动执行的是命令自己已要求的一步，只报告不决策。**建议：改形态做。**

**件 2**：最强反方是「最近同形物『路径命中后提示去看』四天前刚以自证型整删」。不构成翻案（本件不设门），真实采纳仓也证明命中面存在，反方撤回。但 M4 到 M7 表明现形态会给收口门加一条未设计的阻断面。**建议：改形态做。**

**件 3**：最强反方是「与流程减负相反、属模型自写申报」。两条都撤回：`RFC-20261224-02` 砍的是同一判据的第二次执行，D234 的判据是「当成门」。真问题是 M8 到 M10。**建议：改形态做。**

## 4. 已撤回的反方

- **翻案**：D100（否的是 git 级 pre-commit 钩）、`RFC-20261220-02`、D234、防复读机裁决（仅自动重试与云沙盒），三件均不翻。
- **件 1 属自动化替人做决定**：只报告，不触 `global-rules.md:158`。
- **已被覆盖**：无 post-merge 钩子，closeout 无回滚条款，三问无可逆性，缺口属实。
- **约定存量为零**：初查两仓为 0，复查 7 仓后撤回。
- **件 2 撞「不介入代码规范」边界**（`independent-review.md:240`）：通用风格已被逐出约定，只需一句点明。
- **件 1 与件 2 争改 `agent-pointer.md:21`**：件 2 不碰该文件，文件级零交集，仅共享联动税。

**未核到**：

- 合并后 `--fast` 的真实通过率与耗时（未运行，避免写事件日志）。
- 7 个采纳仓是否用过 worktree 合并。
- `百炼/v3` 的约定内容是否含风格条款（只数了文件与 `paths:` 头；M4 中的风格判断依据文件名）。

## 证据行

- **E1**（M1）
  - `_support/workflow_causes.py:10-12,27-31`：「退出码封闭分配 0/1/2/130…4–129 与 131+ 不分配」
  - `tests/test_atlas_workflow.py:3333,3336`：「封闭分配 0/1/2/130（3 随预算门退役）」
  - `docs/guide/changelog.md:106`：「不再以 rc3 拦停」
- **E2**（M2）
  - 源仓 `.atlas/` 仅 `runs/ tasks/ deferred.json`，无 `scripts/`；7 个采纳仓均有装配副本
  - `scripts/atlas_workflow.py:47`：`HERE = Path(__file__).resolve().parent`
  - 同文件 `:2306-2344`：merge 分支；`:2337-2344` 失败路径在 `--json` 下无输出
- **E3**（M3）
  - 原文 L113："The merge queue re-runs every check against main with the change applied, so two PRs that pass separately can't combine into a broken main."
  - 原文 L48："Then the merge queue, and after the merge a feature flag…"
  - `scripts/atlas_check.py:17`：「`--fast`：跳过出厂测试与真跑」
  - `shared/independent-review.md:228`：「verify 不跑项目测试」
- **E4**（M4）
  - `_support/review_policy.py:374-377`：`has_major` 即 WARN
  - `_support/workflow_finish.py:394,423`：`status != "PASS"` 即 `review_not_passed`
  - `scripts/atlas_review.py:437`：`"warnings": []`，无形态说明
- **E5**（M5）`scripts/cli_review_convert.py:166`：`warnings = [w for w in (payload.get("warnings") or []) if isinstance(w, dict)]`
- **E6**（M6、M11）
  - `_support/workflow_context.py:150`：`base.rglob("*.md")`；`:319-327`：specificity 排序与「约定至多补 1 份」
  - `/Users/sunwenzhe/Desktop/百炼/v3/.atlas/spec/conventions/`：非派生约定 18 份，平铺 1 份、子目录 17 份，全部带 `paths:`（兄弟仓只读旁证）
- **E7**（M7）`shared/layout.md:105`：「复现 ≥ 2 次…禁止为单次偶然实现写规则」；`:108`：禁通用编码风格
- **E8**（M8）
  - `shared/closeout.md:103`：「收口报告」全文唯一出现，未定义
  - `DESIGN.md:559`：D100 ③「硬条款必须指名载体」
- **E9**（M9、件 1 反方）
  - `duty-review/QUEUE.md:76`：「Atlas 审查维度没有把…单列…升室判据 = …审查维度增列讨论时」
  - 同文件 `:47` ③：「多分支下任务账本 / 门册棘轮计数的合并对账未真跑验证」
- **E10**（M11、D234）
  - `DESIGN.md:702`：D234「整删机制文档机器面（判决门 + WARN 族 + 申报面）…把『模型自写申报/设计级担心』当成门」
  - `mechanism_undeclared` 在 `shared/ scripts/ _support/` 零命中
- **E11**（M11）
  - `_support/workflow_dispatch.py:21,131,141`
  - `skills/atlas-issue-fix/SKILL.md:34-35`：「快车道：仅 skills/、提示面…慢车道：shared/…」
- **E12**（件 3 反方、件 1 反方）
  - `proposals/RFC-20261224-02-process-lean-three-cuts.md:43-44,84`
  - `skills/atlas-ablate/SKILL.md:253-254`：「合理即可立案——不等真实病案」
- **E13**（Minor 外部源）
  - 原文 L181："Everything is reversible. Flags, reverts and staged releases undo most mistakes in minutes."（位于 "You land it, you own it" 节）
  - 原文 L69："We check separately whether the reviewer actually follows it."
  - 原文 L135："Noise costs more when the author is an agent."
- **E14**（无病案）`duty-review/bugs.md`：worktree 合并、约定、回滚均无相关条目

## 评审对象

- `proposals/RFC-20261227-01-review-loop-merge-check-conventions-rollback.md`
- `proposals/ANALYSIS-20261227-02-claude-code-team-code-review-mechanism.md`
- `archive/2026-12-27/claude-code-team-code-review/work/article.md`
