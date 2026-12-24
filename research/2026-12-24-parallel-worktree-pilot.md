# 并行 worktree 试点实录（2026-12-24 · `ANALYSIS-20261224-03` §8 落项）

> 目的：验证「一张卡一个 git worktree」能不能让多张 Atlas 卡真并行——观察四类面：账本（`.atlas/tasks` / 归档）· 门册计数 · `docs/map` 锚 · merge 回主树冲突。
> 靶场：`/Users/sunwenzhe/Desktop/atlas-playground`（自养宿主，main `a814c39`）；两个 worktree `/tmp/atlas-pw-wt-a`（pw-a）/ `/tmp/atlas-pw-wt-b`（pw-b）同起于 `a814c39`。
> 结论：**可行（顺）**——隔离成立、两边各自 finish 成功、merge 仅 2 处窄冲突（几行文本），收口 4 步机械手续。

## 1. 实跑路径（两 worktree 同构）

1. `git worktree add -b pw-a /tmp/atlas-pw-wt-a main`（pw-b 同）
2. `bash <源包>/install.sh --target /tmp/atlas-pw-wt-a --update --no-skill --no-wiring` ← **必须**（见 F1）
3. `atlas workflow requirement --slug pw-a --text "..."` → requirement.md 状态 候选→已确认
4. `atlas workflow plan --unit PW-A --requirement product/requirements/pw-a --paths docs/architecture/pw-card-a.md`
5. `atlas workflow dispatch --unit PW-A`
6. 写 `docs/architecture/pw-card-a.md`；`git add` 该文件
7. `atlas workflow verify --unit PW-A` → PENDING（会话执行器）；写 `product/reviews/<日期>-impl-review-PW-A/cli.json` → 再 verify → PASS（round 1）
8. `atlas workflow finish --unit PW-A` → ⛔ baseline 落后 HEAD → `refresh_structure.py --root . --chain --advance-baseline` → 再 finish → rc 0（completed，归档 `.atlas/tasks/archive/2026-12/PW-A`）
9. 分支提交（A `deb8f8c`；B `96c99c5`）→ main `git merge pw-a`（ff）→ `git merge pw-b` → **2 冲突**
10. 解冲突（`_meta.json` branch → `main`；`_index.md` 两行并集）→ merge commit `30110b6`
11. `atlas_check --fast` → 🔴 6 条卡形态 FAIL → 补 `solution.md` / `none` 的 reason-owner-due / Confirmed 改 `verified` → `fe6973d` → **OK**

## 2. 摩擦清单

| # | 摩擦 | 证据 | 严重度 / 解 |
|---|---|---|---|
| F1 | **新 worktree 是未装配态**：`.atlas/*` 被 `.gitignore` 排除（仅 `.atlas/tasks`、`.atlas/spec` 入库）⇒ worktree 里没有 `.atlas/scripts/atlas_workflow.py` 等，命令直接 `Errno 2` | worktree 初始 `.atlas` 只有 spec/tasks | 已解：`worktree init` 自动拷 `.atlas` 装配件（见 §5）；旧法 = `install.sh --target <wt> --update --no-skill --no-wiring` |
| F2 | **finish 要求 baseline ≡ HEAD**：靶场 HEAD 已到 `a814c39` 而 baseline 还停 `7f36d018dcd0` ⇒ 两边 finish 都被挡，各自要 `refresh_structure.py --chain --advance-baseline`；该命令把**当前分支名**写进 baseline（`"branch": "pw-a"`）⇒ 必冲突（F3） | finish ERROR 文案 + `_meta.json` 改动 | 已解：`worktree init` 自动 `refresh_structure --chain --advance-baseline`（见 §5） |
| F3 | **merge 冲突 2 处**：① `.atlas/spec/structure/_meta.json` 仅 `"branch"` 行不同；② `product/requirements/_index.md` add/add（各加一行） | 冲突块各 3 行 / 2 行 | 窄、可手工合（branch→main；两行并集）；~2 分钟。归档目录 / 审查目录无冲突（不同子目录）。**同日已修①**：`scripts/refresh_structure.py` 的 `branch` 改为只在首建缺省时填、不再覆写当前分支名（该字段无判据消费方）→ `_meta.json` 冲突消除；② 仍存（并集行手合） |
| F4 | **finish 放行的卡，合并后 `atlas_check --fast` 会红**（3 类 ×2 卡）：缺 `solution.md`、`atlas-acceptance: none` 缺 reason/owner/due、Confirmed 第 1 行状态 `pending`（合法 = verified/assumed/unverified） | `fe6973d` 前后 check 输出 | 中：**finish 后还要跑 `atlas_check --fast`**；或开工就用完整卡形态 |
| F5 | **verify 不幂等**：round 1 PASS 后再跑 verify ⇒ 自动开 round 2，把上一份 `cli.json` 归档 `cli.stale/` ⇒ 回 PENDING（要重审） | 「不消费旧 cli.json——轮次不符（派工 round 1）；已归档 cli.stale/…」 | 已解：verify 幂等（同候选已 PASS 直接复用，不再开新轮；显式 `--round` 才开新轮） |

**不构成摩擦的**：账本（`.atlas/tasks/archive/2026-12/PW-A|B` 各自独立目录，merge 无冲突，`workflow status` 正常可见）；门册计数（`.atlas/shared/gates.md` 有 34 个 `〔数:` token，merge 后 fast check 未见漂移）；地图锚（采纳仓无 `docs/map` 面，N/A）；审查目录（各自 `product/reviews/<日期>-impl-review-<ID>/`，无冲突）。

## 3. 结论

- **隔离成立**：两 worktree 各自需求落点 / 卡 / 审查 / 归档，互不可见、互不污染；各自 finish 成功。
- **成本**：额外 4 步（装配、refresh baseline、解 2 处窄冲突、merge 后补卡形态 + check）——全机械。
- **判定**：并行 worktree 可行（顺）；若产品化，把 F1/F2/F3 做成一条命令或一段 README 即可（本次只作试点记录，不改代码）。
- **如实记**：两卡是在同一会话里**先后**跑的（同机切目录），非两进程并发；「真并发」的竞态（同步写 `.git` 等）未考到。
- 附注：`fe6973d` 用 `git add -A` 无意间带上了此前留在 playground 的 `EXPERIMENTS.md` 口径注记（与试点无关，同一工作树所致）。

## 5. 后续产品化（2026-12-24 续）

- **F3a 已修**：`scripts/refresh_structure.py` — `baseline.branch` 只在首建缺省时填（不再每次覆写当前分支名）→ 多 worktree 不再因 `branch` 行冲突；`_meta.json` 的 branch 冲突消除。
- **F5 已修（幂等）**：`scripts/atlas_workflow.py::cmd_verify` — 当前候选已有合规 PASS 审查 ⇒ 直接返回 0（打印幂等复用），不再开新 round；显式 `--round` 仍走新轮。
- **一条命令打包（`atlas workflow worktree init|merge --name <name>`）**：
  - `init`：`git worktree add -b wt-<name> <path> HEAD` → 拷当前树 `.atlas` 装配件（排除 tasks/spec/runs）→ 新树 `refresh_structure --chain --advance-baseline`；
  - `merge`：`git merge wt-<name>`；若冲突只在派生索引 `product/requirements/_index.md` ⇒ 取 ours + `write_requirements_index` 重生成并集 → `git add` + commit；其它冲突留人工；合完提示跑 `atlas_check --fast`。
  - 测试：`tests/test_atlas_workflow.py::test_worktree_init_and_merge_smoke`（init 拷未入库装配件 + refresh；merge 合回）。
- **指针段已更新**：`patches/project-wiring/agent-pointer.md` 的并行 worktree 条改为 `worktree init/merge` 用法（verify 幂等注记）。
- 仍未做：`_index.md` 并集冲突只在 `worktree merge` 的自动路径里解（裸 `git merge` 仍要手合两行）；F2/F4 仍指提示面（refresh 已并入 init）。

## 4. 一页用法（2026-12-24 产品化后）

```sh
# 1) 建 worktree（分支 wt-<name>；自动拷 .atlas 装配件 + refresh baseline）
atlas workflow worktree init <name> [--path ../wt-<name>]

# 2) 在该 worktree 内照常走卡
cd ../wt-<name>
atlas workflow requirement --slug pw-<name> --text "…"    # 改状态 已确认
atlas workflow plan --unit <ID> --requirement product/requirements/pw-<name> [--paths …]
atlas workflow dispatch --unit <ID>
#   写实现 → git add → verify（PENDING → 写 cli.json → 再 verify；PASS 后复跑幂等）
atlas workflow verify --unit <ID>
atlas workflow finish --unit <ID>
git add -A && git commit -m "…"

# 3) 回主树：合回（自动并集 requirements/_index.md）→ check
atlas workflow worktree merge <name>
python3 .atlas/scripts/atlas_check.py --fast
```
