# REVIEW-20261224-02-a · 流程减负三刀（A 路 r1）

- **对象**：`proposals/RFC-20261224-02-process-lean-three-cuts.md`（r1，声称基线 `f9ecf59`）
- **结论**：**修后通过**（0 Critical；6 Major + 9 Minor）
- **方式**：只读独立评审（fresh context）。实跑只读操作：Read RFC / `skills/atlas-issue-fix/SKILL.md` / `~/.agents/skills/project-release/SKILL.md` / `scripts/release.py` / `scripts/preflight.py` / `scripts/ledger_snapshot.py` / `tests/test_map_anchors.py` / `tests/test_platform_skips.py` / `REVIEW-20261224-01-*-r2` / RFC-03 与 `scripts/sync_artifacts.py`；`git status` / `git log` / `git show --stat 607a439` / `git show f9ecf59:<file>` / `git diff --stat 3531889..607a439` / `git tag --points-at` / `git describe --tags --abbrev=0` / `git merge-base`；`python3 scripts/preflight.py --list --base v0.7.0-beta.4`（只映射未跑测试）；`python3 scripts/atlas_defer.py report --unregistered`；python3 只读统计夹具与 `platform_skips.json`。未写仓内文件、未跑测试。
- **留痕说明**：本文件由主会话按 A 路评审人返回文本落盘，结论与分级未改。

## Critical

无。

## Major

**A-M1｜刀 3 与同日已落刀的 RFC-03 工具重复，RFC 基线陈述失真**
位置：RFC §2.3 / §3 / §4.1（`:77-97,134-137,149-155`）。证据：评审时工作树已有 `scripts/sync_artifacts.py` 与 `tests/test_sync_artifacts.py`；`git status` 另有 19 个 `M` + 3 个未跟踪件；RFC-03 §1 的四步与刀 3 同构（四轨夹具重录 + `baselines.collected` / `〔数:〕` / `fix_drifts` / 新增 `fix_linecounts`），`scripts/pkg_digest.py:80` 已把 `sync_artifacts.py` 加进 `NON_ASSEMBLED_SCRIPTS`；RFC-02 自称「工作树干净」已不成立（`preflight --list` 实测批次 39 文件含并行在飞件）。后果：批准即产生两套同义工具、两套测试、两处 `AGENTS.md` 指针。建议：刀 3 改为「对已落刀的 `sync_artifacts.py` 做验收/扩展」或二选一废弃；基线行按评审时工作树改写。

**A-M2｜刀 3 护栏判据自相矛盾，按字面实现会让工具在源仓永远 exit 2**
位置：RFC:90。原文「缺 `tests/fixtures/platform_collected`、`tests/platform_skips.json`、或存在 `.atlas/VERSION`… 三者缺一即拒」：源仓实测无 `.atlas/VERSION` ⇒ 按「缺一即拒」必拒；按「存在即拒」才对。建议改「缺夹具/manifest ⇒ 拒；**存在** `.atlas/VERSION` ⇒ 拒（采纳仓）」并补用例。

**A-M3｜「`accepted_skips` 不动」是错误不变式，工具产出会让平台门直接红**
位置：RFC:84、:104、:153。`tests/test_platform_skips.py:490-521` 要求 `collected == len(fixture.nodes)` 且 `accepted_skips == |fixed_expanded ∪ triggered_runtime_guards|`；`_expand_fixed_entries`（`pytest_dispatch.py:353-381`）对模块级 entry 展开为该模块全部 collected 节点；现有 9 个模块级 entry。向这些模块加 `def test_` ⇒ 相应轨 `accepted_skips` 必须 +1，工具不改则「工具刚跑完、平台门就红」。建议：步骤 2 用 `audit_check` / `validate_manifest_and_repo` 重算后同步；或 §2.4 明写「不保证 `test_platform_skips` 全绿，跑后仍需手核」。

**A-M4｜「地图锚一键」不覆盖行数/计数声明；基线 `--fix` 改不了 RFC 自己点名的锚**
位置：RFC:86、:97、§1.3。基线 `tests/test_map_anchors.py:307-324` 的 `fix_drifts` 只处理 `symbol_drift`，`__main__` 的 `--fix` 只调它；`linecount_stale` / `snapshot_drift` / html 计数串无 fixer（`fix_linecounts` 只在并行未提交工作树）。`ledger_snapshot.py` `DEFAULT_PATHS` 不含 `docs/map/atlas-map.html`。`shared/gates.md` 215→216 ⇒ `docs/map/gates.md:18` 的 `(215 行)` 与 `docs/map/atlas-map.html:614` 的「门册总账 215 行」都红且工具修不了；RFC §3 没列后者。建议：把 `fix_linecounts` 作刀 3 前置或如实降级并修 §1.3/§2.3 口径；§3 补 `atlas-map.html:614`。

**A-M5｜刀 1「批基线取更早者」与自带示例矛盾，且未定义「复核时 RFC 仍未提交」**
位置：RFC:57。最近 tag = `v0.7.0-beta.4` = `006b7ef`；r1 开工 HEAD = `3531889`（晚于 tag）⇒ 按「取更早者」应 `006b7ef..607a439`（24 文件 +1386/−48），与示例 `3531889..607a439`（21 文件 +1153/−42）差 3 文件；且规则只定义「复核时 HEAD」，纯设计 RFC 未提交时 diff 为空。建议：批基线 = r1 派工单记录的 HEAD sha；补「RFC 未提交时对照 = 工作树文件 / 逐条比 r1 留痕」。

**A-M6｜`--dry-run` 零写盘与四步实现冲突，用例 2 只覆盖一半目标**
位置：RFC:83、:92、:152。步骤 3/4 直调 `--write` / `--fix` 子进程；用例 2 只断言四轨文件与 `platform_skips.json` 不变，未断言 `shared/gates.md` / `docs/map/*.md` / `atlas-map.html` 不变。建议：dry-run 改调带只读语义（`ledger_snapshot` 不带 `--write`）或只跑计划计算，用例补目标。

## Minor

**A-m1｜刀 2 依赖的 preflight「全部无覆盖 ⇒ exit 0」**（`scripts/preflight.py:239-241` 打印「未验证，不要当成通过」却 return 0；`release.py:510-516` 只在 rc==2 退全量）。纯 proposals 批会被当「预检通过」；顺带纠正 §2.2 对价：`_last_release_tag()` 与 HEAD 同点（刚发版、树净）时 preflight rc=2 自动退全量，「省 9 分钟」在该退化情形不成立。建议：release 识别「无运行测试」按无法界定（或 preflight 改 rc=2），刀 2 文案写明缺口。

**A-m2｜步骤半写无原子/回滚/提示**：步骤 1/2 写盘后 3 若 `SnapshotError` exit 2，仓库半态；建议先算全部计划再统一写或失败打印已写清单。
**A-m3｜自写 collect 解析未复用单源**：`.github/scripts/pytest_dispatch.py:195-210` 已有 `count_collected` + `_norm_rel`（cwd/PYTHONDONTWRITEBYTECODE/warnings 行/参数化 `\u` 193 处保留）——复用。
**A-m4｜未接 `NON_ASSEMBLED_SCRIPTS`**：`pkg_digest.py:65-81` + `install.py`；RFC §3 不触清单未含 `pkg_digest.py`；`atlas_trace` 才是非装配先例（`ablate_all` 是装配）。
**A-m5｜重录会静默丢 `source_commit`**（现有夹具含该键，无读者）；「json 样式」未定义到字节（键序/缩进/尾换行）。建议「保留全部既有键、只改 `nodes`」。
**A-m6｜CLI 缺 `--root`，`--json` 形状未定义**（建议对齐 `ledger_snapshot.py:243` / `preflight.py:209`）。
**A-m7｜「再按处置逐条看 hunk」可被读成只看有处置映射的 hunk**；无处置映射的新增 hunk 正是「r1 没看见、r2 才看见」的高发面——补「无对应处置的新增 hunk 单列复核」。
**A-m8｜五项输入只定义「读什么」，未定义「做什么验证」**：今天 N1/M-j1 都是探针/直喂发现；补复核须跑相关测试与最小探针。
**A-m9｜条文落点与 §2.2 B 路职责字面冲突**：「不做全仓复读探索」与 B 路「契约一致性」字面冲突——写「以五项为界；需要时按 finding 定向取证，不扩为全仓复读」，落 §2.2/§2.3。

## 核验通过的点

1. N1 确在 `607a439` 实现 diff 内（21 文件 +1153/−42）；「窄复核仍覆盖 N1」在位置上成立（前提是按 hunk 读实现并允许定向探针）。r2 B 的 Minor 5（`single-source.md:59` 锚）在 diff 外，印证「范围外只报不查」边界。
2. 刀 2 对 `release.py` 现行逐条属实（canonical 必跑 / `_last_release_tag` / rc==2 退全量 / `--full-tests`）；CI 四轨 = `REQUIRED_CI_JOBS` 与 `run_release_full_ci_and_wait` 真实存在。
3. 刀 2 只触用户级 skill 的 atlas 节第 3 步；hpe 节无耦合；`~/.zcode/skills/project-release` 是软链单源。
4. 今天改动的 preflight 映射覆盖成立（只读 `--list`；未覆盖仅 7 个 `proposals/`，见 A-m1）。
5. 刀 3 的 live-collect 重录与 `pytest_dispatch.count_collected` 同型；四轨差集=0、`collection_skipped_modules` 全空「同构假设」今日成立。
6. 夹具 213 处 `\u` 是 pytest 转义（JSON 存 `\\u`），整体重录是正确修复法。
7. `baselines.collected = len(nodes)` 口径正确；schema 只要求 `env`/`nodes`/`collection_skipped_modules`。
8. 刀 1 边界声明与事实吻合（r1 只审文本，r2 才读实现；范围外可单列提示）。
9. 刀 3「不写 `tests/test_*.py`、不改契约文案」方向正确（前提：补 `NON_ASSEMBLED` 清单）。
10. 门面联动点真实存在：`docs/map/gates.md:18` `(215 行)` 与 `docs/map/atlas-map.html:614`「215 行」双副本（RFC 漏后者）。
11. `atlas_defer.py report --unregistered` 对 RFC-02 全文零命中。

## 结论理由

三刀与病根对应准确：刀 2 事实最稳、改动最小；刀 1 覆盖论证在 N1 位置上成立，问题在基线定义自相矛盾（A-M5）与验证动作未定义（A-m8）；刀 3 与同日已落刀 RFC-03 工具重叠（A-M1）、护栏矛盾（A-M2）、`accepted_skips` 错不变式（A-M3）、`--fix` 覆盖不足（A-M4）、dry-run 冲突（A-M6）。这些问题可收敛为「并入 `sync_artifacts.py` 并补齐 `accepted_skips`/行数锚/dry-run 约束」或撤回刀 3；不推翻方向，故判修后通过。
