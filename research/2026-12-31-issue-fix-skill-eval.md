# 源仓 issue 修复 Skill · 复验记录（RFC-20261231-03）

## 变更与证据边界

把「查同环历史 → 核对修法理由和同一规则的其他入口 → 独立复放反例」放入原有环节。没有新增固定评审轮次。`tests/test_skill_atlas_issue_fix.py` 检查十个关键句的内容与位置，逐项删除和移出原节均须命中对应违规码；这些测试证明文字不会无声丢失，不证明模型执行率。

## 可复核的回放

独立审查者用本地历史版本和临时任务卡复放，不改采纳仓，不投递新单。

| 输入和目标 | 执行结果 | 结论与局限 |
|---|---|---|
| #165 与 #170：同一卡暂存 `server/app.py` 和已声明回推产物；派工文件与摘要范围应一致 | `92dc42f` 的 `_staged_candidates` 只选代码，但 `staged_candidate` 仍含 record 和 requirement；`abc1c53` 两者均只选代码 | 有效的续报。只验派工会漏掉摘要，两个入口都要用同一输入对拍 |
| #174：`abc1c53` 的未暂存 base 稿与暂存后重跑 | 首次 `bug_backflow_unstaged`，卡活跃且为 in_progress；暂存后归档一次 | 预检和恢复均需验证。此例直调 `finish_task`，沿 M449 替换上游回推校验，不能单独证明 CLI 退出码 |
| 离线补传：非空标题、非法 trigger 的旧文件 | 修前读凭据并可进入发送；修后非法来源退出 2、零凭据调用、不改文件；无来源字段的旧文件仍可读 | 假 sender 与临时文件验证，未投递 GitHub |

`atlas-playground@fe6973d`，Atlas `e454ab6a` 与本批隔离工作树：`atlas eval host --strict` 四案（fast、技能装配、plan、清理）全部 pass→pass，`gate_green 12→12`；`atlas eval gate --strict` PASS，新增红、回归、缺锚、抖动和环境警告均为 0。只证明 Tier A 运行与装配未回归。Tier B 模型对照未纳入；没有把报告来源比例或收集数量当作节省成本的证明。
