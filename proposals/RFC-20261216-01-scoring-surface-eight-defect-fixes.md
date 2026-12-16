# RFC-20261216-01 判分面八缺陷修复批（verify 封口 / 发布闸 / 预检 / 结构刷新）

> 提案编号：`RFC-20261216-01`  
> 提案作者：@sunwenzhe-git  
> 关联状态：已落刀（2026-12-16；v5 三轮双评后实施，处置见 §7）  
> 影响范围：脚本工具 (scripts) / 共享内核 (_support) / 装配器 (install.py / bin) / 工具 (proposals golden)  
> 评审留痕：`REVIEW-20261216-01-a-*.md`、`REVIEW-20261216-01-b-*.md`

---

## 0. 大白话摘要

**以前**（八件事，均可复现）：

1. 变更/缺陷卡的 `atlas workflow verify` 自己把 PRD/文档回推放进暂存，收尾又把这些合法产物当“多出来的文件”判红；`finish` 有白名单，`verify` 没传。真实伤害不是“扣预算”，而是 **verify 恒 rc=1、origin 写不出、收口链断**。
2. 发版前“等 CI 全绿”只看回来的检查是否都通过；文档构建先跑完、测试还没出现，它就宣布全绿去打 tag。
3. 提交前按改动挑测试：改了校验器，只跑固定 5 个账本测试，不跑这个校验器自己的测试；把校验器退回旧版，预检仍绿。
4. E2E 收口与 `plan` 提取都用“包含”匹配 AC：`AC-HOME-01` 会匹配 `AC-HOME-011`，隔壁 AC 会被写进任务卡、借绿或误杀。
5. 结构刷新把接口行从共享文件搬回域文件时，手写语义列被清空；`data-models-shared.md` 因六列全算事实列，每次刷新都清空。
6. 两个应用共用一个接口描述文件时，指针行被折叠成一行，第二个域拿不到豁免；若修键方式不对，还会让结构漂移常驻。
7. 新项目先跑 `atlas check --fast` 会在目录里建运行记录；接着 `atlas init` 报“已装配过”拒绝。简单改判据又会把全新 clone 的 `atlas update` 主升级路径断掉。
8. 安装器 golden 的“发版重录”里混着纯版本噪声；但历史重录大多伴随真实载荷变化，不能一概停止。

**以后**：verify/finish 共用合法产物白名单；receipt 只校验“审查清单自身一致 + 清单内文件未变”，不再拿当前暂存面硬比；发布闸要求三个测试 job 出现且成功，任何 job 失败仍拦；预检对校验器取“窄集 ∪ 路径/点号导入反查”；AC 在 finish 与 plan 两侧都按 token 边界匹配；结构刷新按列继承语义列，models 收窄事实列；指针行只改判等键、不改漂移键；装配态改为“项目状态”判据（含 spec/tasks/ABLATION），debris 可 init、clone 可 update；golden 只归一化版本噪声，载荷变化仍重录。

**谁感觉到变化**：采纳仓（变更/缺陷卡能正常收口、clone 后能 update）· 维护者（发版不抢跑、预检可信、重录 diff 只反映载荷）· 升级者（手写接口说明不丢）· 新用户（先检查再初始化不再被拒）。

**成本**：8 处小改动 + 7 条变异钉（M327–M333）+ 两轮双评；不新增机器门、不新增必填字段、不改 review 范围策略。

---

## 1. 现象与取证

### 1.1 总表

| # | 位置 | 症状 | 证据 |
|---|---|---|---|
| 1 | `scripts/atlas_workflow.py:791` vs `_support/workflow_finish.py:1046-1047`；`_support/workflow_receipt.py:129-148,428-442,705-706` | verify 封口不传白名单；receipt 拿当前暂存面/树比 `review_scope`，回推产物必红 | 代码不对称 + 隔离仓端到端（verify rc=1，finish completed）；tree 与 scope 摘要实测不等 |
| 2 | `scripts/release.py:453-462` | 只要求“已返回检查全完成且非失败”，不要求必需 job 出现；`skipped` 也算过 | 假响应：仅 `build` / 仅 `POSIX batch preflight` 均打印“✅ CI 全绿” |
| 3 | `scripts/preflight.py:50-51,115-118` | `validators/**` 命中固定窄集后短路反查，专测不入选 | 回退 #98 前校验器：预检 PASS，专测 FAIL |
| 4 | `_support/workflow_finish.py:584`；`_support/workflow_plan.py:255,269,297,335` | 两侧都用 `a in 文本` 子串匹配 | 契约 `rings/e2e/reference.md:180`“逐 token 整串匹配”；plan 实测 `AC-HOME-011` 带出 `AC-HOME-01` |
| 5 | `scripts/refresh_structure.py:700-702,736,753-762` | apis 域级只读本文件旧行；models 六列全算事实列，`merge_cells(sold)` 是空操作 | 与 `CHANGELOG.md:22` 承诺相反；`validate_structure.py:543-551` 只 WARN routes |
| 6 | `scripts/refresh_structure.py:463-476,709-716` | 指针行按两列去重，同 `spec_entry` 跨 app 折叠；只改三列又会污染漂移键 | 控制组：描述路径不同时两行都在；两列 merge 会把 admin 语义抄到 web 行 |
| 7 | `install.py:381,394-396`；`bin/atlas.js:230,310` | 装配判据 = `.atlas` 目录存在；`check` 的 `runs/` 使它误判。若只认四标志件，全新 clone（只有 `spec/`、`tasks/`）又会被判未装配 | 空目录 check rc0 → init rc1；clone 后 update 今日 rc0、改后 rc1 |
| 8 | `harness.py:24` vs `install.py:39-41` | “常规发版后需重录”与“已冻结”矛盾；版本噪声混进重录 diff | 8 次重录 8/8 含载荷变化；当前树相对 e12e289 装配面只差 `package.json` 版本，5 场景 `nonstamp_diff=0` |

### 1.2 逐项复现

**#1 verify 封口恒红（最重）**

`scripts/atlas_workflow.py:791` 不传白名单，`_support/workflow_finish.py:1046-1047` 传 `bug_artifacts | fw_artifacts`；`workflow_finish.py:181-197` 把白名单外的暂存路径判 `extra_other` ⇒ `scope_stale`。该分支 `return die(...)` 不落 `attempts.jsonl`（唯一记账点在 review 子进程非零时），所以真实伤害是 **verify rc=1、`create_workflow_origin` 不执行、workflow origin 缺失**，不是“两次烧预算”。

第二道门：`_review_summary`（`workflow_receipt.py:129-148`）用当前暂存面重算摘要并与 `review_scope.sha256` 比；`verify_receipt` 的 `_tree_scope_digest`（`:428-442`、`:705-706`）用 `git write-tree` 的全路径再比一次。回推产物在暂存面 ⇒ 即便封口门放行，这里仍抛 `ReceiptError`。两种审查集来源都踩：

```text
A 审查集 = 只含代码：        digest(暂存 − extras) == scope_sha256   ✓
B 审查集 = 代码 + PRD（回退口径）：digest(暂存 − extras) == scope_sha256   ✗
                              digest(scope.files)      == scope_sha256   ✓（两种都成立）
```

隔离临时仓（真 git + 真 v4 `review_scope`）：

```text
staged: product/prd/home-prd.md, src/app.py
verify 路径（无 bug_artifacts）: False scope_stale | exit 1
finish 路径（allowed_extra=回推产物）: True
端到端：VERIFY rc=1；同状态 FINISH status=completed
```

测试未咬住的原因：`tests/test_bug_workflow_integration.py:568` 把 `check_task_review_passed` 整体打桩。

**#2 发布闸提前放行**

`release.py:453-462` 只要 `all(status == completed)` 且 `conclusion ∈ {success, neutral, skipped}` 就放行。本地假响应（token/slug 打桩）：

```text
Local fixture: ['build']                      → ✅ CI 全绿
Local fixture: ['Deploy']                     → ✅ CI 全绿
Local fixture: ['POSIX batch preflight']      → ✅ CI 全绿
```

`tests/test_release_gate.py:165` 只覆盖“红会拦、skipped 放行”，没有“必需 job 缺失”与“非必需 job 失败”两面。三个 job 名与 `.github/workflows/tests.yml:14/56/119` 逐字一致；`deploy.yml` 另产 `build`/`Deploy`。

**#3 预检漏专测**

`preflight.py:115-118` 对 `validators/**` 命中 `LEDGER_TESTS` 后不再反查。隔离副本（当前树 + `git show f2609e5^:validators/validate_structure.py`）：

```text
preflight --files validators/validate_structure.py → PASS（5 个文件）
pytest tests/test_structure_validator.py::test_structure_api_paths_validation → FAIL
E AssertionError: ('/api/demo/*', {'check': '域模型 · domains[]', 'ok': True, ...})
```

`test_structure_validator.py` 正文含 `validate_structure.py` 路径字面量；另有 4 个校验器的专测只以 `from validators.validate_receipt import ...` 点号形式出现（`validate_receipt` / `validate_incident` / `validate_contracts` / `validate_increment_lineage`），只看路径会漏。

**#4 AC 子串匹配（两侧）**

`workflow_finish.py:584` 与 `workflow_plan.py:255/269/297/335` 都用 `a in text`（`:313` 是赋值，不是匹配点）。契约 `rings/e2e/reference.md:180`：“多值用 `、` / `,` / `，` 分隔，逐 token 去首尾空白、逐 token 校验”；`:642`“逐 token 整串匹配，不整格 match”。实测：

```text
finish：任务 AC=AC-HOME-01，索引只有 AC-HOME-011 green → PASS（借绿）
       索引只有 AC-HOME-011 red → FAIL / e2e_red（误阻断）
plan： PRD 含 AC-HOME-01 与 AC-HOME-011，文本“落实 AC-HOME-011”
       → 任务卡 acs = ['AC-HOME-01', 'AC-HOME-011']
```

**#5 跨文件迁移清空语义列（apis + models）**

- apis：`refresh_structure.py:700-702` 域级 `old_rows_by_key(path)` 只读目标文件；迁移行在目标文件无键 ⇒ `merge_cells` 的 `prev` 空 ⇒ 语义列空，随后 shared 文件被删。
- models：`enum = set(MODEL_HEADER)`（`:736`）把六列全算事实列，`merge_cells` 对 `enum_cols` 无条件取新值，`prev` 不参与；因此 `render_models` 的 shared 分支即使改成 `merge_cells(sold, ...)` 也是空操作。实测端到端：`BEFORE | Order | id | int | PK | User | Status |` → `AFTER | Order | id | int |  |  |  |`。
- `validate_structure.py:543-551` 只对 routes 语义列留空 WARN，apis/models 无判据。测试缺口：`tests/test_refresh_facts.py:1305` 预置的是域文件里已有的语义列，绕过迁移路径。

**#6 指针行折叠（修复要避开两个坑）**

`refresh_structure.py:709-716` 指针行 `{"方法":"—","路径":spec_entry,"来源模块":app,...}` 与 shared 行一起按两列去重；两个 app 同 `spec_entry` 即塌成一行。`validate_structure.py:412-428` 豁免要求来源模块精确等于 app 名。

两个坑：
1. 若把去重键直接改成三列并喂 `record_drift`，旧键（两列）与新键（三列）永不相等 ⇒ 每次 `--apply` 判“新增+消失” ⇒ 漂移常驻、`baseline.commit` 不前进 ⇒ finish 新鲜度门全仓 FAIL。
2. 若保留两列 `prev`，`old_rows_by_key` 同键后者胜：两个 app 共享同一路径时，web 行会被写入 admin 的手写语义列，且校验器只看 `来源模块`，静默错事实。

**#7 check → init 死路（同时要保住 clone 升级与消融守卫）**

- 空临时目录：`atlas_check --fast` → rc=0，生成 `.atlas/runs/check-events.jsonl`；`install.py --target .` → rc=1“目标已装配过 atlas”。
- 全新 clone：采纳仓 `.gitignore` 白名单只保留 `.atlas/spec`、`.atlas/tasks`；clone 后 `.atlas` 只有这两个目录，四个标志件全无。今日 `install.py --update` rc=0（主升级路径）；若判据只认四标志件，update 会 die 1“尚未装配”。
- 只有 `.atlas/ABLATION` 的目标：update 今日经 P3-b 返回 exit 2；若判据不认 ABLATION，会先 die 1，init 还会绕过消融保护。

`install.py:553-564` 的 P3-b 守卫只在 `IS_UPDATE` 下执行；`bin/atlas.js:230` 的 `hasAtlas` 只看目录，会把 debris 当已装配、跳过 `--assets-root` 提问。`bugs.md:53` 记过 beta.20 修“干跑残留卡首装”，同根因的 check 触发面未修。

**#8 golden 每版重录（取证修正）**

beta.10..beta.17 的 8 次重录，逐份还原 JSON：**8/8 都含非戳载荷变化**（1–12 个文件，`adapters/api.py`、`shared/gates.md`、`scripts/refresh_structure.py` 等），没有一例“只差版本戳”。真正的纯版本噪声是**当前树**：`git diff --name-only e12e289 HEAD` 的装配面只有 `package.json`（版本号）；5 个 golden 场景的非戳哈希与当前源文件全部相等（`nonstamp_diff=0`）。

所以结论是：历史重录大多合理；下次重录当前树时会混进纯版本噪声。归一化要覆盖四处：`.atlas/VERSION` 首行、`.atlas/MANIFEST.json` 的 `digest` **与 `files["package.json"]`**、`.atlas/package.json` 的 `version`、stdout 里“装配版本戳（16 位摘要）”。仅掩 `digest` 不够（实测两份 MANIFEST 仍不相等）。

---

## 2. 决策与权衡

### 2.1 核心定案

| # | 修法 | 最小验证 |
|---|---|---|
| 1 | `workflow_finish` 抽 `review_allowed_extras(root, task)`：`validate_backflow(task)["artifacts"]` ∪ `attempt_written_files(requirement_root)`；verify 与 finish 共用，不按 `_change_kind` 分叉。receipt 改为**逐文件复算**：`_review_summary` 对 `review_scope.files` 每个 path 取暂存 blob 的 sha256 与清单记录比对，清单外路径忽略；无 `files` 的旧报告回退原“暂存面整体摘要”路径。`verify_receipt` 同理：有 `files` 时只比清单内路径与重建 tree，无 `files` 时保留 `_tree_scope_digest`。暂存面“多了/少了/变了”仍由 `check_task_review_passed`（带白名单）负责 | 不打桩 verify 端到端（真 v4 锚）PASS；审查集含/不含回推产物两态都过；篡改清单内文件被检出；任意额外路径仍 `scope_stale`；typechange 旧用例仍红 |
| 2 | `release.py` 增 `REQUIRED_CI_JOBS`（三个 job 名）与纯函数 `ci_gate_verdict(runs)`：缺任一 ⇒ waiting 并立刻打印；必需 job 非 `success` ⇒ bad；**任何** job `failure/cancelled/timed_out/action_required` ⇒ bad；非必需 job 的 `neutral/skipped` 放行 | 四组假响应 + Deploy 红用例 + 解析 `tests.yml` 的交叉校验测试 |
| 3 | `preflight.select()`：`validators/**` 取 `LEDGER_TESTS ∪`（路径/文件名 ∪ `validators.<stem>` 点号 ∪ `from validators import <stem>`）反查；`scripts/atlas_check.py` 取 `LEDGER_TESTS ∪ tests/test_atlas_check.py`（`test_gate_registry.py` 已在窄集）；同步改写既有精确等值断言 | 真实回放：回退校验器时 `test_structure_validator.py` 入选且预检红；点号与 `from validators import` 形态的专测入选（含 `validate_increment_lineage`） |
| 4 | finish：`ac_coverage.split_acs` + token 精确相等；plan：`:255/:269/:297/:335` 改为 AC 边界正则（`(?<![A-Za-z0-9_-])…(?![A-Za-z0-9_-])`），`:313` 不动 | 四态 finish 用例 + plan 两条用例（`AC-HOME-01` vs `AC-HOME-011`） |
| 5 | apis：先读 shared 旧行，按**列**合并成 `prev`（域非空值优先、shared 兜底），再喂 `merge_cells`；models：**保持 `enum = set(MODEL_HEADER)`**（六列都是适配器机器事实），只把 shared 分支的 `merge_cells({})` 改为 `merge_cells(sold, ...)` 并加注释说明“全列机器事实，`sold` 仅表意”；不新增空值回退 | 预置 shared 行+语义列 → 补 `api_paths` → 刷新后域文件保留；`data-models-shared.md` 的机器列随适配器新值更新（不被 `{}` 误导） |
| 6 | 指针行：`old_rows_by_key(..., ["方法","路径","来源模块"])` + `merge_cells(..., keys=["方法","路径","来源模块"])`；去重用三列；**漂移**仍用两列 old + 两列投影键。shared 行保持两列不变 | 两 app 同 `spec_entry` ⇒ 两行、语义列各归各、两域校验绿；刷新后 `_drift.json` 不存在 |
| 7 | 新增 `_atlas_has_project_content(target)` = `.atlas` 中存在 `runs` 之外的任何条目（含 `validators`/`VERSION`/`MANIFEST`/`ABLATION`/`spec`/`tasks`/`scripts`/`shared`/`config.yaml`）。**init 守卫**：存在项目内容 ⇒ 拒（保住副本未回灌改动的保护）；只有 `runs/` ⇒ 放行。**update 前置**：存在项目内容 ⇒ 放行（clone 的 spec/tasks、中断装配的 scripts/shared、ABLATION 都算）；只有 `runs/` 或空 ⇒ 提示先 init。`bin/atlas.js` 的 `hasAtlas` 只用于提问/引导，同样按“runs 之外有条目”判断 | check → init rc0；runs-only update rc1；clone 夹具 update rc0、init rc1；ABLATION update exit 2；中断装配（shared/scripts-only）update rc0、init rc1 |
| 8 | `harness.py` 归一化四处（VERSION 首行、MANIFEST digest+package.json 哈希、package.json version、stdout 的“装配版本戳（16 hex）”）；**不承诺停止重录**：载荷变化仍红、仍重录，只让“纯版本发版”不再触发重录；修正 `install.py` 与 harness 的文档串矛盾 | 两次仅版本不同的树归一化后相等；改一个载荷文件仍不相等；`ATLAS_PYTHON=<3.10+>` 下 `--check` 对当前树 8/8 |

### 2.2 最强反方与证伪条件

**最强反方**：这 8 条大多是边界形态，修它们会扩大判据面；#1 放宽白名单可能让任意回推产物逃过 receipt；#6/#7 的改法会制造漂移或断掉 clone 升级；#8 的归一化可能掩盖真实变化。

**逐条否决的备选**：

- #1 备选“让 review 覆盖回推产物”：PRD/文档进入实现审查范围，扩大审查成本且改变实例⑤语义；否决。备选“只改封口门不改 receipt”：enforce 模式仍会在 tree 摘要处失败；否决。备选“receipt 只剔除白名单”：审查集包含回推产物时反而对不上；否决。
- #2 备选“只要求至少一个 job 绿”：等于现状；否决。备选“非必需 job 失败放行”：会把 Deploy 红从阻断降级为放行；否决。
- #3 备选“validators 一律不跑窄集、只反查”：窄集覆盖派生键，漏掉会让行数锚漂移；否决。备选“全用 stem”：`atlas_check.py` 会涨到 29 个测试文件，成本失控；否决。
- #4 备选“只修 finish”：plan 写进卡里的隔壁 AC 仍在；否决。备选“正则加 `(?![0-9])`”：只解决尾随数字，多值分隔与前后缀仍错；否决。
- #5 备选“新增 apis/models 语义列 WARN 门”：新增义务、撞 T3；本批只修继承，门另案（`DEF-20261216-01`）。
- #6 备选“直接改三列键”：漂移常驻；否决。备选“两列 merge”：语义串行；否决。
- #7 备选“update 也要求四标志件”：断掉 clone 主升级路径；否决。备选“init 只放行 runs”：config/tasks/半装配双向死路；否决。
- #8 备选“整树排除三件”：新增/删除载荷文件仍要红，排除会丢信号；否决。备选“直接退役 golden”：仍有装配行为回归价值；否决。备选“拆 behavior/payload 两档”：本批不做，`DEF-20261216-02`。

**证伪条件**（任一出现即判本方案错）：

1. #1 修后，非变更/缺陷卡因白名单放宽放行本应拦截的暂存物（现有负断言 + 新增任意路径用例）。
2. #2 修后，三个必需 job 全 success 仍被等待/超时；或 Deploy 红被放行。
3. #6 修后，任一指针行刷新后 `_drift.json` 出现，或两 app 语义列互相覆盖。
4. #7 修后，`ablation-active` golden 的 update 不再是 exit 2，或 clone 夹具 update 不是 rc0。
5. #8 修后，摘 `--dry-run` 闸这类真实行为变化仍被归一化放过（harness `--check` 必须红）。

### 2.3 兼容性与代价

- 不改 `review.json` schema、不改 `shared/gates.md` 判据、不新增必填前置（T3 不触发）。
- #1 只改 receipt 的比对口径（清单内逐文件 vs 暂存面整体）；无 `files` 的旧报告保留原路径，避免打红存量。暂存面封口责任仍在 `check_task_review_passed`；finish 的 `validate_backflow` 在 receipt 前兜底。
- #2 硬编码 job 名由测试与 `tests.yml` 交叉校验；缺失首轮打印，不再静默等满 900s；Deploy 红仍拦。check-runs 请求补 `per_page=100`，防 matrix 展开后必需 job 落在第二页。
- #3 `scripts/atlas_check.py` 从 5 个测试涨到 6 个；`validators/**` 路径/点号反查实测 5–11（`validate_structure.py` 为 7）。
- #4 精确 token 会让部分历史卡从“借绿”翻 SKIP；升级须知点名。
- #5 models 的六列是适配器机器事实（`rings/structure/reference.md` §E、`role-data-models.md` 六列必填），不按“手写语义列”处理：保留全列 `enum`，shared 分支传 `sold` 只表意、不改变刷新结果；适配器新值照常落地。apis 的“用途/请求要点/响应要点”仍按既有语义列口径（prev 优先）。
- #6 迁移/刷新是破坏性的（shared 文件被删）；落刀前建议对既有 shared 文件先 `--dry-run` 对照。
- #7 `runs/` 之外的任何条目都算项目内容：init 拒绝以保住副本未回灌改动；update 放行以修复中断装配。ABLATION 仍 P3-b 拒绝。`bin/atlas.js` 只用于提问/引导，不承担覆盖保护；CLI 用例钉住两侧对同一批夹具结论一致。`ablation status` 对“残留 marker 无 active”只回 warn，`_atlas_has_project_content` 会把残留也算项目内容——可接受，已在 §6 注明。
- #8 需要一次最终重录（归一化格式变更），之后“纯版本发版”不再重录；载荷变更仍重录。旧基线重录后不可再比对，回滚用 git 版本。
- 维护成本：新增两个 helper、一个常量、一个纯函数、一段归一化函数；无新门、无新账本。

### 2.4 明确不做

- 不改 `atlas review` 的 reviewed 集合来源与实例⑤范围。
- 不给 `apis.md` / `data-models.md` 语义列新增 WARN/FAIL 门（`DEF-20261216-01`，open，到期 2027-03-31）。
- 不把 golden 拆成 `--check-behavior` / `--check-payload` 两档（`DEF-20261216-02`，open，到期 2027-03-31）。
- 不改 `check-events.jsonl` 观测面本身。
- 不重写 golden 场景集，不把 golden 接进 CI。

---

## 3. 改动面清单

- [ ] **脚本**：`scripts/atlas_workflow.py`、`scripts/release.py`、`scripts/preflight.py`、`scripts/refresh_structure.py`
- [ ] **共享内核**：`_support/workflow_finish.py`（helper + AC 匹配 + 模型合并）、`_support/workflow_receipt.py`（scope 清单比对）、`_support/workflow_plan.py`（AC 边界）
- [ ] **装配器/入口**：`install.py`（项目内容判据 + 文档串）、`bin/atlas.js`（hasAtlas，只用于提问/引导，不承担覆盖保护）
- [ ] **工具**：`proposals/RFC-20261103-04-installer-golden/harness.py`（归一化 + docstring）
- [ ] **测试**：`tests/test_bug_workflow_integration.py`、`tests/test_atlas_workflow.py`、`tests/test_release_gate.py`、`tests/test_preflight.py`、`tests/test_refresh_facts.py`、`tests/test_structure_validator.py`、`tests/test_day0_ux.py`、`tests/test_cli_commands.py`、新增 golden 归一化单测
- [ ] **门册**：`shared/gates.md` 追加一行登记 `M327–M333`（注明 M326 为 D225 悬空预留）；同时把 `validate_receipt` 行的“重算 review_scope”描述改为“重算 `review_scope.files` 自身摘要；清单外路径封口归 `check_task_review_passed` 与 `check_current_tree`”；`python3 scripts/ledger_snapshot.py --root . --write` 重派生 `用例数.*` 与 `变异编号上限`；`tests/test_map_anchors.py --fix` 同步地图
- [ ] **账本**：`DEF-20261216-01/02` 已登记（本次修订已完成）

## 4. 验证与测试

每条先写“必红断言”（断言失败，不是导入/夹具错误），再最小实现到绿；切片内只跑目标子集。**变异钉 docstring 首段必须以 `M###` 开头**（`ledger_snapshot.py` 的 `PIN_DECL_RE`）。每条钉按四段协议：基线绿 → 注入 → 红 → 逐字节还原复绿；跑前清 `__pycache__` / `PYTHONDONTWRITEBYTECODE=1`，用 `scripts/mutation_proof.py` 留证。

| 钉 | 位置 | 注入 | 预期红 |
|---|---|---|---|
| M327 | `tests/test_bug_workflow_integration.py` | verify 不传白名单（还原 #1） | 真 v4 锚的 verify 端到端 FAIL |
| M328 | `tests/test_release_gate.py` | 必需 job 缺失仍放行 / Deploy 红放行 | 仅 build 时误判绿；Deploy 红未被拦 |
| M329 | `tests/test_preflight.py` | `validators/**` 只取窄集 | 专测不入选 |
| M330 | `tests/test_atlas_workflow.py` | AC 子串匹配（finish 与 plan 各一条） | `AC-HOME-011` 借绿/误杀/写进卡 |
| M331 | `tests/test_refresh_facts.py` | 域级不读 shared / models shared 分支仍传 `{}` 或改回空实现 | 迁移语义列空；models 新值未落到 shared 文件 |
| M332 | `tests/test_refresh_facts.py` | 指针去重键回退两列 / prev 用两列 | 两 app 同路径只剩一行或语义互抄 |
| M333 | `tests/test_day0_ux.py` | init/update 判据回退 `isdir(.atlas)` | check→init 被拒；或 runs-only update 放行 |

**批末对拍**（每批）：目标测试 → `python3 scripts/preflight.py --base <批前 HEAD>` → 全量 `python3 -m pytest tests/`（含 `tests/run_parallel.py`）→ `python3 scripts/atlas_check.py --fast` → `python3 tests/test_install_selfcheck.py` → 空目录探针 `bash install.sh --target /tmp/probe --force`（rc0）+ **runs-only 反向探针**（`.atlas/runs/` 存在时 `update` rc1、`init` rc0）。golden 验收须显式 `ATLAS_PYTHON=<3.10+ 解释器>`（本机默认 `python3` 3.9.6 会让 `sc_fresh` exit 2）。

**§4.5 留出验证**：
- **#5 apis 迁移 = 留出集 1 例（纳入本批）**：夹具 = 预置 `global/apis-shared.md` 带手写语义列 + 域文件不存在 + `api_paths` 指向该域；pre-fix 红 = 刷新后域行语义列为空（§1.2 原始输出）；post-fix 绿 = 语义列保留；反面包 = 无迁移的普通刷新不误改。独立性 = 结构不可达（既有钉夹具无法由改日期串/调用通道/增删行得到）。
- **#4/#6 = 单案修复（无留出集）**：同一夹具只能改 AC 号/指针行，无法满足“判据输出翻转 / 变异增量杀伤 / 结构不可达”三条；已由两轮评审确认该判断，按 D156 挂 QUEUE 观察行（owner/期限/升室/出室/车道），残留风险列入本 RFC。**#1/#2/#3/#7/#8 同为单案修复**。
- **QUEUE 两行已先登记**（2026-12-16，`duty-review/QUEUE.md` 观察室）：①structure 族残留（#4/#5/#6，`【慢车道：契约/门禁面】`）；②判分面其余项残留（#1/#2/#3/#7/#8，同车道）。两行均带 owner、补验期限 2027-03-31、升室判据（同形态再发 ≥1）、出室判据（至期零实例归档）。

## 5. 批次与顺序

| 批 | 内容 | 依赖 |
|---|---|---|
| A | #1 verify 白名单 + receipt、#2 发布闸、#3 预检并集 | 无 |
| B | #4 AC 精确匹配（finish+plan）、#5 跨文件语义继承（apis+models） | 无 |
| C | #6 指针判等键（不碰漂移键）、#7 项目状态判据（clone/消融/debris） | 无 |
| D | #8 golden 版本噪声归一化 + 一次重录 + 文档串 | C 之后 |

每批独立可停；A 未完不进入 B；D 的重录只做一次，之后纯版本发版不再重录。

## 6. 风险与回滚

- **#1 口径变化**：receipt 对新报告逐文件比对、对旧报告保留原路径；篡改清单内文件仍被检出。回滚 = 恢复旧的三处比对。
- **#2 job 名漂移**：交叉校验测试提交时红；运行期缺失首轮打印并最终超时（不发坏包）。check-runs 补 `per_page=100`，防分页漏读。
- **#5 models 语义列**：适配器发新值即落地，发空值才回退 prev；不会冻结事实，也不会清空。回滚 = 恢复 `merge_cells` 原实现。
- **#6 键空间**：三列只用于指针判等与合并，漂移键投影回两列；验证含 `_drift.json` 不存在。
- **#7 项目内容**：ABLATION 残留 marker 也算项目内容（`ablation status` 只 warn）；可接受到“需 update/restore”为止。clone 场景若缺 `atlas.config.yaml`，update 仍按默认 `product/` 落（既有行为，本批不改）；换根仍须人工配置。回滚 = 恢复 `isdir(.atlas)`。
- **#8 归一化掩盖**：只归一化版本号与派生摘要，其余逐字节；载荷变化仍红。
- **全局回滚**：按批 `git revert`；golden 基线可用 `--record` 重拍，但只在载荷真变时。

## 7. 两轮双评处置

### 7.1 第一轮（v1 → v2）

| 意见 | 来源 | 处置 |
|---|---|---|
| C1 #6 三列键致漂移常驻 | R1 | 采纳：三列只用于判等，漂移键投影回两列 |
| C2 #7 打红消融 golden / init 绕过 | R1 | 采纳：装配态纳入 ABLATION |
| C3 #8 停止重录与整树哈希不相容 | R1 | 采纳：撤销“停止重录”，只消版本噪声 |
| C1 #1 origin 也校验暂存面 | R2 | 采纳：v2 先加 allowed_extra；v3 改为 receipt 只校验 scope.files（见 7.2） |
| C2 #8 取证不成立 | R2 | 采纳：§1.2 改为逐提交分类 |
| M1 #5 按列兜底 | R2 | 采纳 |
| M2 #4 只修 finish 半修 | R2 | 采纳：plan 同步 |
| M3 #1 扣预算取证错 | R2 | 采纳：改为“rc=1、origin 写不出” |
| M4 #8 取证错 | R1 | 同 C2 |
| M5 #5 models 同病 | R1 | 采纳：v3 进一步收窄 models `enum` |
| M6 #1 非变更卡写回物 | R1 | 采纳：不按 `_change_kind` 分叉 |
| M7 §4.5 QUEUE 四要素/车道 | R1 | 采纳：§4.5 补全 |
| M8 §4 四段对拍/pycache | R1 | 采纳 |
| M9 计数锚 | R1 | 采纳：`ledger_snapshot --write` |
| M10 #3 atlas_check 涨到 29 | R1 | 采纳：定向专测 |
| Minor M326/另案/#2 等待 | R1 | 采纳：门册注明；DEF 真登记；首轮打印 |

### 7.2 第二轮（v2 → v3）

| 意见 | 来源 | 处置 |
|---|---|---|
| C1' #6 合并侧两列 prev 串语义 | R1 | 采纳：指针 `prev` 用三列 old，`merge_cells` 三列；漂移仍两列 |
| M1' #7 init 放行名单太窄 | R1 | 采纳：改为“项目状态”判据（spec/tasks/config/ABLATION/真装配件）；debris 可 init、clone 可 update、半装配可 update |
| M2' #1 receipt 在“审查集包含回推产物”时仍红 | R1 | 采纳：receipt 改为校验 `scope.files` 自身 + 只比清单内文件；不再剔白名单 |
| M3' DEF 幻影引用 | R1 | 已真登记 `DEF-20261216-01/02`（open，2027-03-31） |
| M4' §4.5 假引评审结论 | R1 | 采纳：删“两路确认”，改判 #4/#5/#6 未闭族 + 作者自证 |
| m1 #8 取证措辞 | R1 | 采纳：8/8 含载荷变化；当前树才是纯版本噪声 |
| m2 成本数字 | R1 | 采纳：validators 5–11；atlas_check 6 |
| m3 M330 指向不存在文件 | R1 | 采纳：落 `tests/test_atlas_workflow.py`；plan 行号改 `255/269/297/335` |
| m4 装配判据同源 | R1 | 采纳：明确 check 只认 validators/VERSION（引导），install 认项目状态（覆盖保护），并写差异理由 |
| N1 #7 断掉 clone 升级 | R2 | 同 M1' 处置；M333 加 fresh-clone 夹具 |
| N2 #5 models 空操作 | R2 | 采纳：`enum` 收窄为前三列；M331 注入改为“恢复全列” |
| M1 #1 漏 `_tree_scope_digest` | R2 | 采纳：v3 改为清单内比对，覆盖 `_review_summary` 与 `_tree_scope_digest` 两处 |
| M2 #2 非必需 job 失败语义 | R2 | 采纳：任何 job failure 一律 bad；M328 加 Deploy 红 |
| M3 #8 取证 | R2 | 同 m1 |
| M4 §4.5 虚构 | R2 | 同 M4' |
| M5 DEF 不存在 | R2 | 同 M3' |
| M6 M330 落点/行号 | R2 | 同 m3 |
| m1/m2 成本数字 | R2 | 采纳 |
| m3 4 个校验器点号导入漏 | R2 | 采纳：反查 token 加 `validators.<stem>` |
| m4 ABLATION 残留 marker | R2 | 采纳：§6 注明 |
| m5 ATLAS_PYTHON | R2 | 采纳：§4 写明 |
| m6 stdout 只归一化一行 | R2 | 采纳：§2.1 写明只匹配“装配版本戳（16 hex）” |

### 7.3 第三轮（v3 → v4）

| 意见 | 来源 | 处置 |
|---|---|---|
| C-1 receipt 的 `scope_digest(files)==sha` 是同义反复 | R1 | 采纳：`_review_summary` 改为逐文件从暂存 blob 复算（清单内），旧报告无 `files` 时回退原路径；typechange 用例仍红 |
| C-2 init 守卫会静默覆盖副本手改；半装配 update 不成立 | R1 | 采纳：init 与 update 分开——“`runs/` 之外有条目”才算项目内容；init 拒绝以保回灌保护，update 放行以修中断装配 |
| M-1 models 收窄 `enum` 会冻结适配器事实 | R1 | 采纳：保留全列 `enum`，改“适配器非空优先、空则回退 prev”；M331 注入改为“摘掉空值回退” |
| M-2 §4.5 判未闭族却无留出证据 | R1 | 采纳：#5 apis 迁移作为 1 例留出集（pre-fix 红/post-fix 绿/反面包）；#4/#6 与其余项单案修复；QUEUE 两行落刀前先登记 |
| m-a 点号专测数量 | R1 | 采纳：3 个 |
| m-b 半装配 update 验收 | R1 | 采纳：判据改“`runs/` 之外有条目”，shared-only update rc0 |
| m-c JS 判据漂移 | R1 | 采纳：§2.3/§3 写明 JS 只用于提问/引导，CLI 用例钉一致 |
| m-d check-runs 分页 | R1 | 采纳：`per_page=100` |
| m-e 判据差异理由 | R1 | 采纳：理由移入 §2.3 |

### 7.4 第四轮（v4 → v5，B 路对 v3 的确认）

| 意见 | 来源 | 处置 |
|---|---|---|
| M1' 半装配态仍双向死路 | R2 | 采纳：v4 已改为“`runs/` 之外任何条目即项目内容”；update 放行、init 拒绝；M333 加 shared/scripts-only 夹具 |
| M2' models 收窄把机器事实降级为手写 | R2 | 采纳：撤回“空值回退”，保留全列 `enum`；shared 分支只把 `{}` 改 `sold` 表意；M331 改断言“适配器新值落到 shared” |
| M3' gates.md 描述失真 | R2 | 采纳：§3 补 `shared/gates.md` 描述修改 |
| m1' `from validators import <stem>` 漏 | R2 | 采纳：反查 token 增加该形态（覆盖 `validate_increment_lineage`） |
| m2' 恒真式 | R2 | 已由 v4 逐文件复算替代 |
| m3' clone 缺配置 | R2 | 采纳：§6 注明既有行为 |
| m4' runs-only 反向探针 | R2 | 采纳：§4 批末补 |

**最终裁决**：R1 第三轮、R2 对 v3 均为“修后通过”；v5 已收口全部必须修项，可进入落刀。

## 8. 落刀记录（2026-12-16）

- **状态**：已落刀，未提交（等待维护者提交/发版）。
- **改动面**：`scripts/atlas_workflow.py`、`_support/workflow_finish.py`、`_support/workflow_receipt.py`、`_support/workflow_plan.py`、`scripts/release.py`、`scripts/preflight.py`、`scripts/refresh_structure.py`、`install.py`、`bin/atlas.js`、`proposals/RFC-20261103-04-installer-golden/harness.py` + 9 个测试文件 + `shared/gates.md` / `CHANGELOG.md` / `docs/map/*` / `duty-review/*` / `.atlas/deferred.json`。
- **变异钉**：M327–M333，四段证据落 `.atlas/runs/mutation-proof/M327.txt` … `M333.txt`（基线绿 → 注入红 → 逐字节还原 → 复绿；M330 只注入 finish 侧，plan 侧由专测覆盖）。
- **验证**：
  - 定向 9 文件：414 passed / 2 skipped；
  - 全量 `tests/run_parallel.py`：**3298 passed / 9 skipped / 14 subtests / 0 failed**（wall 130.29s）；
  - `atlas_check --fast`：OK；
  - `tests/test_install_selfcheck.py`：PASS（随全量）；
  - 空目录装配探针：rc0；
  - golden：重录后 `--check` 8/8 PASS（`ATLAS_PYTHON=3.12`）；
  - 门册/计数/地图：62 条元测试全绿，`ledger_snapshot --write` 与 `refresh_count_anchors --write` 已重派生；
  - 账本：`DEF-20261216-01/02` 已登记（open，2027-03-31）；QUEUE 两行观察（structure 族 / 其余项）。
- **偏差**：无。实施中只发现并修正了 1 处方案未覆盖的测试形态（消融激活用“空 `.atlas` + 外部 active.json”，判据改为空目录放行、只有 `runs` 判 debris）。
