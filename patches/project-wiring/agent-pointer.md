# atlas — 全流程工作流

本项目已接入 **atlas**（需求 → 应然资产 → 实现 → 验收 → 收口）。工作知识主要在 `.atlas/`（技术栈画像在 `product/`）：

- `.atlas/shared/` — 契约（`global-rules` / `single-source` / `layout` / `stack-profile`）
- `product/stack-profile.yaml` — 技术栈画像（`apps` / `role` / `adapters`；资产根按 `atlas.config.yaml` 解析）
- `.atlas/rings/*/reference.md` — 各环产出契约
- `.atlas/spec/` — 按包/层划分的规范（`paths:` 索引；写某层代码前先读命中的部分）
- `.atlas/tasks/` — 需求级任务账本（产品事实/ 派工单 / 审查报告）

平台暴露 atlas 命令时优先用命令，不要手工模拟步骤：

- **装配 ≠ 开户**：`atlas init` 只装线束；`product/facts/` 与 `.atlas/spec/structure/` 为空即未开户，走 `atlas-apply adopt` 断点续跑，不得回「已接入」。
- **改动边界（§18）**：需求未明确要求时，不改共享模型、公共查询语义、持久化结构或对外接口契约，也不把外部/自动评审建议直接当需求落码（分拣协议见 `atlas-onegate` §3）。

- 需求落点（requirement 模式唯一入口）：先 `atlas workflow requirement --slug <slug> --text <需求正文>`（或 `--from-file`）建落点，补全确认稿并把 `**状态**` 置 `已确认`；再 `atlas workflow plan --unit <ID> --requirement <需求落点> [--paths <glob...>]` → `atlas workflow dispatch [--paths <file...>]`
  - `--requirement` 必填且只收需求落点（普通文本/普通文件 exit 2）；旧活跃无根卡用 `atlas workflow migrate-legacy --unit <ID> --apply` 一次性迁移。
  - 大的需求里如果有**能独立验证**的部分，拆开并行做（子 agent / 多会话都行），别串行硬扛；小需求别硬拆。
  - 多卡收口次序固定：全部写完 → 统一暂存 → 逐卡交错 `verify A → finish A → verify B → finish B`；别先全量 verify 再逐个 finish——变更/缺陷节点 verify / finish 会自动暂存产物，早先的 verify 会撞 `scope_stale` 判红扣预算。其它卡的产品代码也要一并暂存，留一半在工作树会被 finish 的新鲜度门拦。
  - 每张卡 verify 审的是**整个暂存区**：`review_scope.files` 含其他卡的改动，门不拦，全绿 ≠ 只审过本卡；卡自带 `paths` / 覆盖矩阵，独立审查才能把改动对到本卡（拆卡与验收全口径见 `.atlas/rings/facts/reference.md` §12.3）。
  - 需要**真并行**多张卡时：一张卡一个 worktree——主树跑 `atlas workflow worktree init <name>`（建分支 `wt-<name>` + 拷 `.atlas` 装配件 + refresh baseline）；在新 worktree 内照常 `requirement → plan → dispatch → 实现+git add → verify → finish → git commit`；回主树 `atlas workflow worktree merge <name>`（自动并集 `requirements/_index.md`）；**合完自动快检**（`merge` 自带 `atlas_check --fast`，红 ⇒ 退出 1 并给撤销提示；`--no-check` 可跳过；`finish` 放行 ≠ check 绿）；`verify` 幂等（PASS 后复跑直接复用，不再开新轮；显式 `--round` 才开新轮）。
- 口头报缺陷：先判有无父级需求落点——有 ⇒ 新建缺陷节点 `atlas bug --unit <BUG-YYYYMMDD-NN> --requirement <base#R-NN> --report <报告.md> --stage prod|integration|test`（`--unit` 传**新节点编号**，父落点由 `--requirement` 推导；需求变更用 `atlas change --unit <CHG-YYYYMMDD-NN> …`；回推既有变更/缺陷节点则传其节点编号或路径）；无 ⇒ 自建初始需求落点当父级：`atlas workflow requirement --slug <slug> --text <缺陷应有行为；报告原文可进正文>` → 置 `已确认` → `atlas workflow plan --unit <任务卡ID> --requirement <落点>`（不建缺陷节点、不建 record.json，报告原文只进 requirement.md 正文或 work/ 其它文件名）
- 提交前：`atlas workflow verify --unit <ID>`（未通过不得提交或收口）
- 收口：`atlas workflow finish --unit <ID>`（读独立审查 PASS + 本任务 AC 关联的 E2E 结论：`red` 阻断，缺数据显式 `SKIP`；完成后任务移入 `.atlas/tasks/archive/<YYYY-MM>/`）
- **平台口径（Windows）**：契约里的 `python3` 用 `python` 替代（需 Python 3.10+）。

撞到「规则本身不合业务」不许静默绕过：按 `.atlas/shared/global-rules.md` §15 提炼设计问题后 `atlas report` 上报。

> 本段由 `atlas/install.py` 幂等维护（区块可重放）。请勿手改；改契约请改 atlas 源包后重跑 `atlas init`。
