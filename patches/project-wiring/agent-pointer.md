# atlas — 全流程工作流

本项目已接入 **atlas**（需求 → 应然资产 → 实现 → 验收 → 收口）。工作知识主要在 `.atlas/`（技术栈画像在 `product/`）：

- `.atlas/shared/` — 契约（`global-rules` / `single-source` / `layout` / `stack-profile`）
- `product/stack-profile.yaml` — 技术栈画像（`apps` / `role` / `adapters`；资产根按 `atlas.config.yaml` 解析）
- `.atlas/rings/*/reference.md` — 各环产出契约
- `.atlas/spec/` — 按包/层划分的规范（`paths:` 索引；写某层代码前先读命中的部分）
- `.atlas/tasks/` — 需求级任务账本（产品事实/ 派工单 / 审查报告）

平台暴露 atlas 命令时优先用命令，不要手工模拟步骤：

- **装配 ≠ 开户**：`atlas init` 只装线束；`product/facts/` 与 `.atlas/spec/structure/` 为空即未开户，走 `atlas-apply adopt` 断点续跑，不得回「已接入」。

- 开工：`atlas workflow plan --unit <ID> [--requirement <需求落点>] [--tasks <清单文件>] [--paths <glob...>]` → `atlas workflow dispatch [--paths <file...>]`
  - **多卡** = 清单里每条 `- [ ]` 一张 `<ID>-NN` 平级卡（`--requirement` 恒单卡，单卡模式写「依赖：」会直接报错）；卡间先后用条目正文「依赖：NN」声明。
  - **同一工作树一次只推进一张卡**——verify 审整个暂存区、finish 要求全仓无未暂存改动；两张卡都暂存后再 verify，本卡的独立审查会审到另一张的改动，且门不拦、全绿收口。Atlas 当前没有已验证的并行单位。
  - 清单定稿后再 `plan`：在途不插条目、不重排；重跑 `plan` / `run` 带上同一份 `--tasks`（丢了会把整组塌成单卡，工具会点名变成孤儿的卡）。
  - 小需求不硬拆：拆 N 卡 = N 份独立审查预算 + N 次 finish。
  - `plan --paths` 对全组每张卡生效；按卡给范围在 dispatch 侧传 `--paths`（它只影响派工最小注入，不影响 verify / finish 的暂存面）。
  - 卡内确需并行子步骤时，把子步骤与依赖记进任务卡 `work/`（或卡内 `deferred.md`）——不要写进 `prd.md` / `dispatch.md`，那两个文件每次 plan / dispatch 都会整份重写。
- 拿不准下一步跑什么：`atlas workflow status` 逐卡给下一步命令；只读进度用 `atlas workflow progress --unit <卡ID>`。
- 口头报缺陷：先判有无父级需求落点——有 ⇒ `atlas change --unit <落点slug> --requirement <base#R-NN> --report <报告.md> --stage prod|integration|test`；无 ⇒ `atlas workflow plan --unit <任务卡ID>` 直填建卡（不建变更/缺陷落点，证据写任务卡 产品事实）
- 提交前：`atlas workflow verify --unit <ID>`（未通过不得提交或收口）
- 收口：`atlas workflow finish --unit <ID>`（读独立审查 PASS + 本任务 AC 关联的 E2E 结论：`red` 阻断，缺数据显式 `SKIP`；完成后任务移入 `.atlas/tasks/archive/<YYYY-MM>/`）
- **平台口径（Windows）**：契约里的 `python3` 用 `python` 替代（需 Python 3.10+）。

撞到「规则本身不合业务」不许静默绕过：按 `.atlas/shared/global-rules.md` §15 提炼设计问题后 `atlas report` 上报。

> 本段由 `atlas/install.py` 幂等维护（区块可重放）。请勿手改；改契约请改 atlas 源包后重跑 `atlas init`。
