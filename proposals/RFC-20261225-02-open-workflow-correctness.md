# RFC-20261225-02 · 修复审查、收口与写回的错误成功状态

- 基线 `0.7.0-beta.6`（`d49cb45`）
- 落刀：`fc39b40`（PR #130 squash，2026-12-26）；契约与门册同步 `233d5dc`；#123 命令绑定补口 `1682966`（M405 / M406）；#124 / #127 / #128 剩余部分与 #122 轻版 `8eb3cde`（M407）
- 取证 [#123](https://github.com/sunwenzhe-git/atlas/issues/123)、[#124](https://github.com/sunwenzhe-git/atlas/issues/124)、[#125](https://github.com/sunwenzhe-git/atlas/issues/125)、[#126](https://github.com/sunwenzhe-git/atlas/issues/126)、[#127](https://github.com/sunwenzhe-git/atlas/issues/127)、[#128](https://github.com/sunwenzhe-git/atlas/issues/128)、[#129](https://github.com/sunwenzhe-git/atlas/issues/129)
- 决议记录：不适用（修复现有判据）

## 1. 现象与取证

#123 的检查命令退出 27，第二次核验和直接收口仍成功。#124 中缺少 `review_scope` 的 v4 报告经校验器拒绝后仍能收口。#125 的 Git 索引锁让 `git add` 退出 128，但回写成功记账，重试无法补暂存。#126 以无效状态产生 E2E PASS，也能将无关域走查记作当前任务的留痕。#127 将 `INDEX` 当提交引用读取，已审文件被记作 `absent`。#128 在正文搬移及审查目录解析时丢失路径基准。#129 的核验 stdout 无法直接解析为 JSON，执行故障与真实审查结论混用。

## 2. 决策与权衡

用户显式要求的检查及独立审查各自出结果，工作流核验和活跃任务的直接暂存审查共用候选检查状态。显式检查的通过只在与上一次未通过（失败 / 未完成）的命令相同时清除记录；换一条命令通过提前暂停，不新开审查轮。外部执行器的新轮结果使用本次调用生成的回执。复议批准人 `approved_by` 与 `to` / `reason` 同属必填；受审实现须留在暂存区（`verify → finish → commit`）；确认稿的确认来源与实现方假设由审查者按原文核对。报告范围和 E2E 状态按已有契约判定。写回台账核对变更及实际索引内容，恢复时保护新增编辑。跨轮审查和资产目录各依其配置来源解析。`verify --json` 将过程日志送入 stderr，结构化原因反映实际失败阶段。

主要反例是误用已过时证据，或在故障恢复时暂存人工改动。回归包括同一候选的失败重试、失败后直接收口、锁解除后重试和修改后重试。已声明有效的历史审查 schema、E2E SKIP、合法 blocked 与既有默认资产路径仍需通过。本批 #124 限于 v4 审查范围。复议批准人由 #124 继续跟踪，确认来源由 #122 保留提案。

#127 的提交后收口涉及空暂存区、逐树内容锚及工作树新鲜度，由该 Issue 跟踪。#128 的旧卡证据链接迁移继续跟踪，待 Markdown 边界复验通过。此前错误成功的写回台账可能只有路径，需要人工核对对应文件与索引。

## 3. 改动面

独立审查和工作流入口、收口及写回内核、跨轮证据读取、资产路径解析与相关现有测试集。

## 4. 验证

候选 `764e95d`（落刀树一致）：新增 28 条回归用例在基线 `d49cb45` 上 28/28 红；候选全量 macOS `3256 passed / 10 skipped / 0 failed`、Linux `3252 passed / 14 skipped`；`sync_artifacts --check` 全绿、`atlas_check --fast` OK、`test_install_selfcheck.py` PASS；PR 四项检查通过。合并后补口：命令绑定 `1682966`（两条新用例先红后绿，M405 / M406 四段变异证明）；#124 / #127 / #128 剩余部分与 #122 轻版 `8eb3cde`（M407 四段变异证明；联动税对齐 3273 节点）；最终全量（ATLAS_TEST_ENV=macos）`3262 passed / 10 skipped`，唯一红（`test_scope_still_flags_missing_when_content_differs`，诊断分类误伤）修正后 `test_atlas_workflow.py + test_multi_repo_review_scope.py` `262 passed`。
