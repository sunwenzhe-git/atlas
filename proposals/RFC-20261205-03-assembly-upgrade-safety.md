# RFC-20261205-03：装配升级安全——副本漂移前置清单 + 自检全平台

> **状态：已落刀（2026-12-05）**（拍板原话与处置见 §6；落刀批实现与测试见 §7）
> 来源：`proposals/ANALYSIS-20261205-07-kubernetes-architecture-transferables.md`（已双评修后通过）
> 关联裁决：`DESIGN.md:553`（D92 ③「副本内容抽检留待独立 RFC」）、`DESIGN.md:554`（D93 未跟踪放行）、`duty-review/QUEUE.md:79`（副本侧篡改复算缺口）
> 决策编号：落刀批内铸造（D 号按 proposals 号位规则）

## 1. 问题一句话

`atlas update` 在刷新 `.atlas/` 前会 `rm -rf` 十个包面目录（`install.py:545-558`），但**从不拿 `.atlas/MANIFEST.json` 的逐文件基线与副本现状比对**；默认接线又把 `.atlas/*` 写进 `.gitignore`（`patches/project-wiring/apply-wiring.py:148-150`），于是副本手改既不出现在 `git status`，也不被任何门指名，升级时被无痕覆盖。

## 2. 方案

### P1（主案）：升级前副本漂移前置清单

在 `scripts/pkg_digest.py` 增加单源函数 `copy_drift(atlas_dest, manifest_path, expected_dirs)`：

1. **比对面严格限定为实际装配集**：
   - `actual = manifest(atlas_dest)["files"]`（复用现有 `_assembly_files` 遍历器，不写第三份遍历）；
   - `baseline = MANIFEST.json["files"]`；
   - 两侧都只保留：键的顶层段 ∈ `expected_dirs`（由 `install.py` 传入其 `pkg_dirs`，单一来源）或键 ∈ `ASSEMBLY_COVER_FILES`（`LICENSE` / `NOTICE`）。
   - **必须排除** `skills/*`（`ASSEMBLY_COVER_DIRS` 含 skills，但 `.atlas` 从不装）与旧 MANIFEST 的 `tests/*` 键——否则健康副本每次升级都被判 `deleted`（双评 Critical）。
   - **旧基线兼容（`added` 判定）**：仅当新文件所属顶层目录在基线中**已有键**时才报 `added`；基线完全没有该顶层键（如旧基线的 `package.json`、历史上从未覆盖的顶层文件）⇒ 视为「旧基线未覆盖」，跳过，不误报。
2. **输出**：`{"state": "ok"|"unverifiable", "reason": str, "modified": [...], "added": [...], "deleted": [...]}`，路径为根相对 POSIX。
3. **半态与旧装配**（复用 `scripts/atlas_check.py:792-808` 的配对口径）：
   - `MANIFEST.digest` ≠ `VERSION` 首行 ⇒ `unverifiable`；
   - 无 MANIFEST / 坏 JSON / `manifest()` 抛 `EmptyAssembly` ⇒ `unverifiable`；
   - `unverifiable` 只 WARN 放行，不阻断存量。
4. **`install.py` 调用点**：`[1/4]` 的 `rm -rf` 之前。
   - 有漂移且无 `--force` ⇒ 逐文件列出 + `die(2)`（内容安全类，同出厂残留清理闸的码值）；
   - `--force` ⇒ WARN 列出后放行；
   - `--dry-run` ⇒ 报告并同样 `die(2)`（预测真跑，口径同 `install.py:363-367` 的 v1 清单守卫）；
   - 零漂移 ⇒ 静默通过（不新增噪声）。

**关键不变式**：比的是「副本现状 vs 副本自带基线」，不是「副本 vs 源包」。未手改的旧副本基线自洽 ⇒ 零漂移 ⇒ 照常升级，D93 的「每次升级被逼 `--force`」不复现。

### P2（顺手件）：安装自检遍历全部平台

`install.py:922-934` 的 `first_platform = platform_dirs[0]` 改为遍历全部 `platform_dirs`，每个平台都验 `SKILL.md` 存在与 frontmatter name。

配套一条测试：临时目标预建 `.agents/skills`、`.claude/skills`、`.codex/skills`，真跑 `install.py --target <tmp> --no-wiring`，断言三个平台各自含全部 `atlas-*` skill（守平台探测表完整性；**不**做字节一致性 suite——同源 `cp_r` 使字节一致由构造保证）。

### P3（登记件）：D93 前提收窄

`DESIGN.md` D93 行 / `QUEUE.md:79` 增补：本 RFC 引入**非 git 基线**（MANIFEST）用于副本漂移判定；D93 的行为裁决（已跟踪脏树拒、未跟踪 WARN）**不翻转**，只是「未跟踪 ⇒ git 无基线可护」的前提在装配子集上不再成立。

## 3. 明确不做

1. 不做三路合并 / 字段级 merge——漂移是人的决定，机器只负责在覆盖前可见。
2. 不把 `atlas check` 的副本侧复算并进本批（`QUEUE.md:79` 另一半，另批：`scripts/atlas_check.py` + `tests/test_atlas_check.py`）。
3. 不把 `.atlas/package.json` 纳入摘要白名单（本批：`scripts/pkg_digest.py` 常量 + `tests/test_assembly_surface.py`，另批）。
4. 不改 `README.md:200`——该句主语是业务配置/产品资产，与 `.atlas` 装配副本不同层。
5. 不动 `.atlas/config.yaml`、`runs/`、`tasks/`、`spec/` 的既有保护语义（它们本就不在装配集）。

## 4. 改动面清单（落刀批）

| # | 文件 | 改动 |
|---|---|---|
| 1 | `scripts/pkg_digest.py` | 新增 `copy_drift()`（复用 `manifest()`；装配子集过滤；半态判据） |
| 2 | `install.py` | `[1/4]` 前置漂移门；自检 `platform_dirs` 全遍历 |
| 3 | `tests/test_install_selfcheck.py`（或同族新文件） | 漂移七态 + 平台完整性测试 |
| 4 | `docs/map/cli.md:32` | `install.py:544` / `:785` 行号锚随插行刷新（`tests/test_map_anchors.py --fix`） |
| 5 | `DESIGN.md` / `duty-review/QUEUE.md:79` | D93 前提收窄备注 + 观察行处置 |
| 6 | `CHANGELOG.md` | `[Unreleased]` 条目（`docs/guide/changelog.md` 发版时由 `release.py` 生成，不手改） |

## 5. 判收

1. 健康装配（刚装完、未手改）⇒ 零漂移，`--update` 不加 `--force` 直接放行；
2. 手改 `.atlas/scripts/*.py` ⇒ exit 2，输出含该相对路径（`modified`）；
3. 手删 `.atlas/shared/*.md` ⇒ exit 2（`deleted` 指名）；
4. 手加非基线文件（如 `.atlas/validators/extra.py`）⇒ exit 2（`added` 指名）；
5. 同一手改 + `--force` ⇒ 放行并 WARN；
6. 无 MANIFEST / 半态 ⇒ WARN 放行；
7. `--dry-run` 报告漂移且零落盘；
8. 三平台预建后真装 ⇒ 每个平台含全部 `atlas-*` skill；
9. 变异钉：摘掉漂移调用 ⇒ 测试 2 红；比对面改回 `ASSEMBLY_COVER_DIRS` 全量 ⇒ 测试 1 红；
10. 全量 `pytest tests/ -q` 绿 + `tests/test_map_anchors.py` 绿；
11. beta 发版后真实链路复验：临时改一个 `.atlas/scripts` 文件 → `atlas update` 见拒绝与指名。

## 6. 拍板记录

- **拍板（2026-12-05，维护者原话）**：「12按你推荐的来，34你要想另批的话，你给我提示词，我并行去做，5的话按你推荐的来」
- **处置**：
  1. P1 默认反应 = **拒 + `--force` 越过**（采纳推荐）；
  2. P2 **并入同批**（采纳推荐）；
  3. `atlas check` 副本侧复算 = **另批**（主会话已给出并行提示词，范围见 §3-2）；
  4. `.atlas/package.json` 摘要白名单 = **另批**（范围见 §3-3）；
  5. 旧装配无 MANIFEST / 半态 = **WARN 放行**（采纳推荐）。
- 本 RFC 据此冻结为「已拍板·待落刀」，同日按本方案落刀（见 §7）；实施偏差按四分法回写。

## 7. 落刀记录（2026-12-05）

- **实现**：`scripts/pkg_digest.py` 新增 `copy_drift()`（复用 `manifest()`；`expected_dirs` 由 `install.py` 的 `pkg_dirs` 单源传入；半态/旧基线兼容）；`install.py` 在 `[1/4]` 前调用漂移门，自检改为遍历全部 `platform_dirs`。
- **测试**：新增 `tests/test_copy_drift.py` 8 条（健康零漂移 / 改 / 删 / 增 / 旧基线顶层文件不误报 / 无 MANIFEST / 半态 / 三平台完整性）；含改、删、增的 `--update` 拒绝与 `--force` / `--dry-run` 集成用例。
- **同步**：`docs/map` 行号锚与计数经 `test_map_anchors.py --fix` + `ledger_snapshot.py --write` + `refresh_count_anchors.py --write` 刷新；D93 行与 `QUEUE.md:79` 已登记前提收窄/处置；CHANGELOG `[Unreleased]` 已写。
- **验证**：`pytest tests/ -q` = **2908 passed, 10 skipped, 14 subtests passed**（874.89s）；`tests/test_map_anchors.py` 11 passed。

## 8. 另批落刀记录（2026-12-05）

- **check 侧（`QUEUE.md:79` 另一半）**：`scripts/atlas_check.py` 的 `check_version` 在 manifest/VERSION 配对成立后调用 `copy_drift`（`expected_dirs` 复用 `backflow.BACKFLOW_DIRS`）——源包健康但副本手改 ⇒ WARN 逐文件指名；源包已漂移 ⇒ 既有 WARN 尾追加「副本侧另有漂移」；`--fast` 不做副本全量复算；不改退出码。`tests/test_atlas_check.py` 新增 7 条（健康 / 改 / 删增 / cap / 旧装配 / 半态 / 源包漂移追加）。
- **package.json 入基线**：`scripts/pkg_digest.py` 的 `ASSEMBLY_COVER_FILES` 增加 `package.json`；`copy_drift` 的顶层 added 兼容规则保证旧基线缺键不误报。`tests/test_copy_drift.py` 增加 1 条（手改 `.atlas/package.json` ⇒ `modified` 指名）。
- **观察行关闭**：`QUEUE.md:79` 的 install 侧与 check 侧均已机器承载，观察行可归档。
