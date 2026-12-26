# 独立审查：四类实例

> 任务卡用 `atlas workflow verify` 审暂存区，整个分支用 `atlas review` 审分支差异。两者的范围不同，审查者都只读代码，不替作者修复。

审查者在独立上下文中对照需求和实际改动，把结论写成报告。没有足够证据，或只生成了派工包，都不等于通过。

---

## 1. 四类实例

四类实例共用同一套骨架条款（正文只在 `shared/independent-review.md` 一份，各实例**不复制**），各自只声明自己的四项：**审查维度 / 回退环取值 / 权威输入 / fan-out 单位与阈值**。

| # | 实例 | fan-out 单位 | 权威输入（缺则**不得**给「通过」） | 门禁挂点 |
|---|---|---|---|---|
| ① |产品事实| **不扇出**（单审查者：本实例的维度本身就是跨域一致性判据） | 结构事实 + 范围冻结结论 | 交付用户 review 前的自检 |
| ② | E2E 用例 | 页面分片（复用 testid 双向校验的同一分区键）+ 超阈值（**20 条或 500 行**）按用例 ID 区间再切 + 一个全局审查者 | 域级产品事实的 AC + 该页用例分片的 testid 清单 | **阻断脚本生成** |
| ④ | 设计决策 | 按 **frontier 轮次**（一轮问答一次） | 设计树 + 前沿问题 + 该轮推荐 | 低风险一致 ⇒ 自动通过；高风险四条一律人工 |
| ⑤ | 实现代码（CLI / 会话子代理独立审查） | **不扇出**（diff 即范围） | 需求确认稿 / 任务卡 + 受影响域级产品事实的 AC + 受影响用例分片 | 阻断性 `Critical` 会阻止收口；报告 `PASS` 是正常收口的必要条件，不代表所有检查都已通过 |

编号取自契约本身（`shared/independent-review.md` §1）。

---

## 2. 骨架条款（硬）

1. **只审不改**：审查者不落笔改动被审对象；发现的问题映射回生成阶段，改完**必须重跑全部维度**（改动即作废旧结论）。
2. **先独立得出结论，再与推荐比对**：审查者在不看生成者自评 / 推荐答案的前提下给出结论，之后才与推荐比对。禁止「你同意吗」式提问 —— 同源推荐 + 同框评审会让「一致」失去证据力。
3. **分级只有三档**（取值写死）：
   * **`Critical`** —— 会让**下游产出建立在错误事实上**的缺陷，或**断言通过而行为不存在**的假绿通道 ⇒ 门禁阻断；
   * **`Major`** —— 不影响下游可执行性，但让产出与依据脱节：覆盖缺口、维度冲突、术语漂移、回退环指错；
   * **`Minor`** —— 一致性、措辞、可读性。
4. **每条 finding 必带「回退环」**，取值从该实例的闭集里选；跨环时另标**首改环**（必须最先动的那一环）。
5. **维度封闭 + 兜底出口**：审查者只按该实例的固定维度填结论表；另有可选字段 `other`，契约要求它**默认留空**，且 `other` 报出的问题**不计入门禁**（只作人工参考）。完全封闭会把荒谬但真实的问题挡在维度外，全开放则退化为无界探索。
6. **缺权威输入 ⇒ 不得给「通过」**：必须明确说明「无法判定完整性」，且**不得以「文档内部自洽」代替完整性结论**。

---

## 3. 防「静默少审」：应审 N / 实审 M

实测过的问题：模型在审查数十个文件的大 diff 时会**悄悄跳过文件**。所以实例 ⑤ 的报告必须带两个对账字段：

* **应审 N** = CLI 执行器用 `--preview` 给出的 Will review 数（按扩展名过滤后的真实范围，**不**用 `git diff` 全量计数）；会话执行器无 preview，取 `cli.json` 的 `manifest.coverage.selected[]` 去重数（缺则须显式 `--expected-files`，否则拒绝产出）；
* **实审 M** = `manifest.coverage.completed[]` 的去重文件数（coverage 存在时；无 coverage 才回退 `summary.files_reviewed`）；`reused` / `waived` / `failed` 不计入 M；
* `reviewed ≠ expected`、预算击穿、`cli_status=partial|failed` 或 `failed_files` 非空 ⇒ 报告级状态**至少 `WARN`**；coverage 缺 `completed[]` / CLI 不报实审数 ⇒ 转换器**拒绝产出**（缺权威输入不得给「通过」）。
* **delta v3**：`head_sha` + 非空 `reviewed_files`（coverage completed / 显式 `--reviewed-files`）+ `selected_files` 对账；数量/成员/selected 不一致只 **WARN**；v2 delta 缺 `head_sha` 只 WARN（兼容）。`reused` 不计入 M（2 completed + 1 reused ⇒ 如实 M<N WARN）。
* **内容封口 v4 / scope 契约 v2（2026-11-03，`RFC-20261103-01`；多树 2026-12-23，`RFC-20261223-04`）**：`review_scope` 只覆盖实审集（delta 取 `reviewed_files`，非 delta 取 `coverage.completed` 或显式 `--reviewed-files`），**不覆盖全工作区**；每项 `{path, sha256, tree?}` + `trees[]`（逐树钉 40 位 `base`/`head` OID，index 的 `head="INDEX"`）与根 `scope_sha256`（摘要含 `review_round`，删除条带 `base_sha256`）。round ≥ 2 的未变化前轮实审路径可按同内容摘要继承，继承条目标 `review_round` 来源轮且不计入本轮 M。`validate_review_report --scope-manifest` 只对本轮新产出报告复算，评审后改一字节 ⇒ `FAIL`，只改 mtime / 原样 commit ⇒ 不误伤；旧轮不带该参数 ⇒ `WARN`。用户显式放行走 `--accept-scope-drift … --user-confirmed`，报告标 `reviewed=false`；`review_closure` 对跨轮未复审变化出 `scope_drift` WARN。
* **会话执行器三问（2026-12-25，`RFC-20261225-01`）**：`session` 执行器须在 `cli.json` 输出极简 3 键 `focus_questions`（`impact_radius` / `responsibility` / `special_cases_legacy` ∈ `{"none","finding"}`）；缺字段或形态非法 exit 2 拒产，任一题标 `finding` 时 `checks[]` 须有条目。`validate_review_report.py` 独立于 `schema_version` 校验该字段。
* **跨轮闭环（D5，2026-10-31，`RFC-20261031-02`；持久化 2026-11-01，`RFC-20261101-02`）**：`.atlas/scripts/review_closure.py --dir` 读多轮 `findings/`；prior open Critical/Major（`pre_existing` 除外）必须在最新轮 carried 或被关闭，否则 WARN；是否算关闭按**上一轮级别**从严（Critical 降级后挂 `intentional` 不算关闭，降级本身也 WARN），并按**该指纹最后一次证据**判——中间轮正式关过就算关（`via` 记 `resolves@rN`），不必每轮重贴历史声明，更晚一轮又 open 则作废；`findings/` 有非本 unit 的孤儿文件同样 WARN；<2 轮 SKIP；非门、不进 `atlas_check`。声明入口 = 转换器 `--resolves`，待填入口 = `--emit-skeleton` 义务骨架。

报告落盘当轮必跑形态 + 对账门：`python3 .atlas/scripts/validate_review_report.py --dir <报告目录> --scope-manifest <报告目录>/scope-manifest.json`（`--scope-manifest` 只对本轮新产出报告带；旧轮复验不带）。

### 审查与检查结果怎么读 {#verification-results}

`atlas workflow verify --unit PROFILE-01` 审查整个暂存区，默认不跑项目测试。`atlas review --unit PROFILE-01 --from main --to HEAD` 审查分支上已提交的改动，看不到未提交的实现。选择命令前，先确认要审的代码在哪里。

| 看到的现象 | 应该怎么处理 |
|---|---|
| 产生了 `review-request.md`，提示「待审」 | 这是会话审查的派工包。让独立子 Agent 按包内要求生成 `cli.json`，再复跑原命令。没有回执就没有审查结论。 |
| 外部审查工具启动失败，或本轮没有生成 `cli.json` | 检查工具配置和错误日志。不要引用上一轮回执，也不要把执行故障当成代码缺陷。 |
| `review.json` 是 `PASS`，但 `--check-cmd` 指定的测试失败 | 审查意见和测试结果是两份证据。修复问题、核对暂存区，再带原检查命令核验。仅凭报告中的 `PASS` 不能判定任务完成。 |
| 已审内容发生变化，或 v4 报告缺少 `review_scope` | 确认当前文件清单，重新审查实际交付的内容并生成完整报告。 |

若输出包含 `verify_command_failed`，说明显式检查未通过或未完成。`review_executor_error` 则指向审查工具执行故障。具体错误标识取决于项目装配的版本。

---

## 4. 留痕与落点

* **双份留痕**：人读 `README.md`（审查总结 / 问题清单 / 被审对象与轮次）+ 机读 `review.json`；
* **落点**：实例 ①② 落 `<资产根>/facts/reviews/<日期>-<范围>/` 与 `<资产根>/e2e/reviews/<日期>-<范围>/`；实例 ④⑤ 落 `<资产根>/reviews/<日期>-design-review-<主题>/` 与 `<资产根>/reviews/<日期>-impl-review-<范围>/`（默认资产根 `product/`，由 `atlas.config.yaml` 的 `layout.assets_root` 解析）；
* **被审对象的正文不得写入审查意见**：审查报告是**记录类**，被审对象是**交付面**，只写被接受的最终状态。这也正是「不许偷改产品事实把门刷绿」的落地方式；
* **校准是收敛的控制环，不是固定比例**：跟踪一致率 / 漏报率 / 分歧率；分歧率连续为 0 **不**直接回退全人工，而是触发一轮**加强抽样复核** —— 抽样漏报 > 0，才算「橡皮图章」坐实。

> 几类 `reviews/` 的角色不要混用，见[产物落点与生命周期](/concepts/layout)。
