# REVIEW-20261224-02-b · 流程减负三刀（B 路 r1）

- **对象**：`proposals/RFC-20261224-02-process-lean-three-cuts.md`（r1）
- **结论**：**不通过**（刀 1、刀 2 可保留并小补；刀 3 须重做——与同日并行批次机制重复，且对基线工具能力的陈述不成立）
- **方式**：只读独立评审（fresh context）。实跑只读命令：`git log/show`、`git status`、`git tag --points-at`、`git describe`、读 `skills/atlas-issue-fix/SKILL.md`、`scripts/release.py`、`scripts/preflight.py`、`scripts/ledger_snapshot.py`、`scripts/pkg_digest.py`、`tests/test_map_anchors.py`、`tests/test_platform_skips.py`、`tests/test_canonical_consistency.py`、`tests/test_assembly_surface.py`、`shared/gates.md`、`shared/closeout.md`、`proposals/TEMPLATE.md`、`proposals/README.md`、`~/.agents/skills/project-release/SKILL.md`；`grep` 全仓检索 `复评`/`--full-tests`/`用例数`/`源仓自用`；python3 只读核对四轨夹具差集与 JSON 往返幂等。未跑测试、未写仓内文件。
- **留痕说明**：本文件由主会话按 B 路评审人返回文本落盘，结论与分级未改。

## Critical

**B-C1 → 刀 3 与同日并行在飞批次 `RFC-20261224-03` 已落刀的 `scripts/sync_artifacts.py` 是同一机制两份实现，改动面正面相撞**
证据：`proposals/RFC-20261224-03-mechanical-sync-and-release-queue-retry.md` 已写「已落刀」；`:16-25` 定案 = 四类机械对齐（四轨夹具 + `baselines.collected` → `〔数:〕` 派生占位（含 `DESIGN.md`）→ `fix_drifts` → `fix_linecounts`），与 RFC-02 §2.3 四步一一对应；`scripts/sync_artifacts.py` 已实现并带 `plan_*` 纯函数；工作树有 `?? scripts/sync_artifacts.py`、`?? RFC-03…md`，`AGENTS.md`/`shared/gates.md`/四轨夹具（3216 节点）/`platform_skips.json`/`docs/map/gates.md` 均有并行改动。两批都落 = 两个功能等价、CLI 不同、名字不同的脚本与两套测试。
建议：**撤回刀 3**（引用既有 `scripts/sync_artifacts.py`），删新脚本/新测试/连带改动面；若坚持保留须二选一并写明取舍。

**B-C2 → 刀 3 对基线工具能力的陈述在 `f9ecf59` 上不成立，步骤 4 照写会漏修行数锚**
证据：`git show f9ecf59:tests/test_map_anchors.py` 的 `__main__` 只有 `fix_drifts`，**没有** `fix_linecounts`（是并行工作树新增的）；RFC §1.2 写「`tests/test_map_anchors.py --fix` 已有：行号/行数锚」并把依据锚到 `:519` 高估；`shared/gates.md` 215→216 会让 `docs/map/gates.md:18` 的 `(215 行)` 变红，工具修不了。
建议：与 B-C1 合并处理（复用 RFC-03 的 `fix_linecounts`），§1.2/§2.3 依据改为「基线无此能力，需先落 RFC-03」。

## Major

**B-M1 → 改动面漏 `scripts/pkg_digest.py` 的 `NON_ASSEMBLED_SCRIPTS`**
`pkg_digest.py:65-82` 是源仓自用脚本白名单；`tests/test_assembly_surface.py:232-250` 断言该元组排序且每项存在；`install.py:92` 整目录拷 `scripts/`。不登记 ⇒ 新脚本被装配进采纳仓并进摘要。建议改动面加一行（`NON_ASSEMBLED_SCRIPTS` 按字典序插入）；若撤回刀 3 本条消失。

**B-M2 → 「无新 M 钉」与 `shared/gates.md` §2.5 同格先例冲突，新行「假绿测试（等级）」列无法落笔**
`shared/gates.md:141`（`atlas_trace` 行含 M325）、`:142`（`ablate_all` 行含 M323/M324）——源仓自用工具行都带 M 钉；RFC §4.2 只写「无新 M 钉」而 §3 又要求新增登记行。建议二选一写死（补钉或写明该行取证等级 + 不设 M 钉理由）。

**B-M3 → §4.3 留出验证「不适用」缺触发面核对原始输出**
`proposals/TEMPLATE.md` §4.5 要求「非触发写不适用 + 触发面核对（a/b）」，且触发面核对**必须附原始命令输出**；RFC §4.3 只有一句结论。建议补两条命令输出粘贴，或在 RFC 内列出本批 diff 文件清单逐条判非 DR4 段级锚。

**B-M4 → 步骤 3 `ledger_snapshot.py --write` 无参调用不覆盖 `DESIGN.md`，一键刷新名不副实**
`DEFAULT_PATHS = ("docs/map/index.md","docs/map/gates.md","shared/gates.md")`；而门判 `check_ledger_tokens` 扫 `shared/gates.md` + `DESIGN.md` + `docs/map/*.md`；`DESIGN.md` 现含 `〔数:校验器文件=…〕`。建议步骤 3 显式传目标路径或复用 `sync_artifacts.py` 写法。

**B-M5 → §4.1 五条用例没有钉住「collect 注入点」与「dry-run 的零写盘面」，规格不足以直接落测试**
§2.3 步骤 1 只写子进程调用，未声明可注入 `collect_nodes()` 或 `--collect-json`；用例 2 未断言 dry-run 时两个子工具不落盘，与 §2.3 护栏「`--dry-run` 零写盘」不对应。建议写明拆 `collect_nodes(root)` 与 `plan_*` 纯函数；用例 2 补「`ledger_snapshot`/`map_anchors` 未被调用或按 `--check` 形态」。

## Minor

**B-m1｜夹具字段保留清单不完整：`source_commit` 未提及**（四轨夹具实含 `"source_commit": "407842b"`；RFC 只写保留 `env`/`collection_skipped_modules`；建议「保留全部既有键、只改 `nodes`」）。
**B-m2｜Windows 节点解析未定义归一化**（Windows 上输出 `tests\…`，按 `/` 前缀过滤得空集；应复用 `pytest_dispatch._norm_rel`）。
**B-m3｜`--json` 形状与 `--dry-run` 组合语义未定义，CLI 命名与兄弟工具不一致**（`sync_artifacts` 用 `--check`，`ledger_snapshot` 用 `--write`，`release.py`/`install.py` 用 `--dry-run`）。
**B-m4｜刀 2 只改用户级 skill，`scripts/release.py:22` docstring 仍把 `--auto --full-tests` 当示例**；建议同步一行注释或 §5 登记不一致。
**B-m5｜批基线示例与 RFC 自定口径不符**：`git tag --points-at 3531889` 为空（3531889 非发版 tag）；按「取更早者」应为 tag `006b7ef` 之类；建议改具体 tag 名或说明为何偏离规则。
**B-m6｜新测试文件的分区归属未指定**（新脚本无 CLI 入口 ⇒ 应落 `non_product_modules`；`test_atlas_trace` 在 `product_path_modules` 有先例）。

## 核验通过的点

1. **刀 2 的代码事实成立且最小**：`release.py:483-516` 默认 canonical + `preflight.py --base <上一 tag>`，仅 `--full-tests` 或退全量；`run_release_full_ci_and_wait` 确实 dispatch 四轨 full 并校验 artifact/junit/push run；skill 一处文案即可，不删旗标是对的；手工发版例外覆盖 token 缺失路径。
2. **刀 2 用户级 skill 路径正确且单源**：`~/.agents/skills/project-release/SKILL.md:38` 真实文件，`~/.zcode/skills/project-release` 为软链；hpe 节不触碰。
3. **刀 1 落点与「不改 `proposals/README.md`」正确**：`skills/atlas-issue-fix/SKILL.md:67` 是唯一活契约；`proposals/README.md` 的独立复述审查是另一套机制；`shared/independent-review.md` §2 与「先独立得出」不冲突。
4. **决议记录「不适用（非门类）」成立**（`RFC-20261223-03` §2.1 触发面）。
5. **不加 `DESIGN.md` §12 决策行有先例**（4f27510 新增 `atlas_trace.py` 未动 `DESIGN.md`；`RFC-20261223-03` 亦无 D 行）。
6. **三层联动里「用例数锚」确实不需要**（源仓自用工具测试不在 35 个 `〔数:用例数…〕` 键中）。
7. **JSON 样式与幂等可达成**（`json.dumps(..., ensure_ascii=False, indent=2) + "\n"` 往返实测一致；四轨差集=0）。
8. **「不触 `docs/map/cli.md`」正确**（该文件不含 scripts 行）。
9. **改 `AGENTS.md` 不推 `docs/map` 行数锚**。
10. **`--dry-run` / exit 2 与仓库惯例相容**（命名差异见 B-m3）。
11. **红先红不适用**（刀 1/2 纯文案；刀 3 新建 helper；既有门/断言无改动）。

## 结论理由

刀 1、刀 2 正确且最小；刀 3 不能按现稿通过：与并行已落刀 `sync_artifacts.py` 重复（B-C1）且「`--fix` 已有行数锚」在基线 `f9ecf59` 不成立（B-C2），照稿落刀要么漏修行数锚、要么撞未登记改动面。建议：刀 1、刀 2 修 B-m4 后通过；刀 3 撤回并改「复用 `sync_artifacts.py`」或与 RFC-03 合并后重提；按此修订本路可转「修后通过」。
