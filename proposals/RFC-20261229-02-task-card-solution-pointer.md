# RFC-20261229-02 · 任务卡 `solution.md` 落盘与校验契约对齐（`card_pointer_missing` 收窄到跨仓卡）

> 提案编号：`RFC-20261229-02`
> 提案作者：@sunwenzhe-git（起草：agent）
> 关联状态：**已拍板落刀**（2026-12-29 维护者拍板「收窄版方案 B」+「单键 meta.solution」+ 基线欠账独立提交清偿 + 本地提交回 issue；拍板原话与落刀记录见 `duty-review/QUEUE.md` 与 §7）——r1 双评「修后通过」（A 0C/5M/5m、B 0C/7M/5m，22 条全采纳）→ r2 两路复评均「修后通过」且确认 **r1 未闭合 = 0**、D156 不触发与 golden/eval 方案获两路专项认可，残余仅字面量小修（A 1M/4m、B 0M/3m + 4 可选）并明确声明「**改完即通过、无需再开全档复审**」；上述字面修正与可选建议已全部逐字落实（§6.3），双评正式收敛
> 关联 issue：`sunwenzhe-git/atlas#156`（`design-conflict`，§15 类别 4 上报）
> 演进车道：**慢车道**（`validators/validate_task_card.py`、`shared/gates.md`）
> 决议记录：不适用（非门类：无新增门、无 WARN 升 FAIL；仅收窄既有 FAIL `card_pointer_missing` 的触发面，按 `shared/global-rules.md` §6 四段变异 + M 钉登记）
> 评审留痕：r1 `proposals/REVIEW-20261229-02-a-task-card-solution-pointer.md` / `proposals/REVIEW-20261229-02-b-task-card-solution-pointer.md`（r1 冻结哈希 `69f6407d68e252a0`；r2 复评在同一对文件追加 r2 复评小节，原 r1 记录保留）
> 并行会话隔离声明：主 checkout `/Users/sunwenzhe/Desktop/atlas` 当前停在分支 `fix/issues-152-155-multi-card-ownership`，有另一会话 `RFC-20261229-01`（issue #152–#155）的未提交在飞改动（触及 `_support/workflow_plan.py`、`_support/workflow_finish.py`、`scripts/atlas_workflow.py`、`tests/test_atlas_workflow.py`、`duty-review/QUEUE.md` 等）。本批全程在独立 worktree `/tmp/atlas-issue-156-wt`（基线 = `origin/main` `f0dd0e7`）起草、评审与落刀，**不读在飞改动为终态、不改、不 `git add` 任何并行批文件**。编号取 `RFC-20261229-02` / `REVIEW-20261229-02-*` 避让并行批 `01`；M 号与 D 号在落刀时按届时 `tests/` / `DESIGN.md` 实收最大号顺延，不预铸。

---

## 0. 一句话

`atlas workflow plan` 自始不生成 `solution.md`（它是跨仓任务指针），但 `validate_task_card.py` 自 2026-11 C 批起对**所有**本地与归档任务卡一律要求 `solution.md` 存在（存在时还要求被 git 跟踪），导致按官方链路产出的本地卡必报 `card_pointer_missing`，并在 `worktree merge` 合并后快检中把合规合并误判为建议 `git revert` 的红合并。本批取**收窄版方案 B**：只在 `task.json` 的 `meta.solution` 非空（跨仓成员卡）且 `solution.md` 缺席时报 `card_pointer_missing`；其余卡无指针免查，有指针则维持现行 `acs:` 右集与 `card_untracked` 判据逐字不变。

---

## 1. 现象与取证 (The Problem & Evidence)

### 1.1 触发形态（抽象）

- **规则 / 环节**：任务卡建卡入口（`_support/workflow_plan.py::write_task_card`）与任务卡门（`validators/validate_task_card.py`，经 `scripts/atlas_check.py` 调度）之间的落盘文件契约。
- **触发时机**：成员仓对本地需求落点执行 `atlas workflow plan --requirement <落点>` 建卡 → 补齐确认证据 → `verify` / `finish`（归档）→ 提交任务产物 → 跑 `atlas check` / `atlas check --fast`，或执行 `atlas workflow worktree merge` 触发合并后快检。
- **具体行为**：建卡入口不写 `solution.md`、归档也不补写，校验器却对每张 `prd.md` 强制要同目录 `solution.md` 在磁盘（存在时还要求在 `git ls-files` 索引里）：
  1. 官方 `requirement → plan → dispatch/verify → finish → commit` 产出的卡默认带 `card_pointer_missing`；
  2. `worktree merge` 已把分支合进主干，随后自动跑 `atlas_check --fast --json` 因 `validate_task_card` 报 `card_pointer_missing` 判 `FAIL`，退出码 1 并打印 `撤销本次合并：git revert …`（不回滚合并）；
  3. 手工补 `solution.md` 但未 `git add` 时，多报一条 `card_untracked: 指针未被 git 跟踪`。

### 1.2 代码取证（行号经 A/B 评审实测核对，= 源仓 `f0dd0e7` 实况）

| 环节 | 文件与行号 | 事实 |
|---|---|---|
| `plan` 写卡 | `_support/workflow_plan.py:2140-2247`（`write_task_card`）、`:558-594`（`render_prd_markdown`）；本地 `plan` 调用点 `scripts/atlas_workflow.py:573` | 只写 `prd.md`（`:2242` `prd_path.write_bytes`）、`task.json`（`:2243` `atomic_write_json`）、`requirement-items.md`（`:2244-2245` `write_claim_items`）、`coverage-matrix.md`（`:2246` `write_coverage_matrix`）；**全函数无 `solution.md` 写入**。`task.json` 写 `requirement_root`（`:2183` 与 `:2217`）与 `acs`（域级 AC 列表）；本地 `plan` 不传 `extra_meta`（`atlas_workflow.py:573`） |
| 需求指针 | `_support/workflow_plan.py:1886-1904`（`requirement_pointer_text`） | 本地卡 `prd.md` §1 正文与 `task.json.requirement_root` 已指向需求落点确认稿 |
| `finish` 归档 | `_support/workflow_finish.py:1153-1230`（`archive_task` / `_reindex_archived_card`）、`:1043-1150`（`_archive_index_edits`） | `shutil.move` 移动整个目录（`:1192`）；`_archive_index_edits` docstring 明写「绝不扫入目录中新文件」（`:1045`），只把已在索引的条目迁到 `archive/<YYYY-MM>/<ID>/`。`solution.md` 仅在 `_archive_pointer`（`:1022-1029`，判 `meta.solution` 且 `meta.member`）用于改写 `implement.jsonl`/`check.jsonl` 的上下文指针路径（`:1109-1111`），**不创建、不新增暂存** `solution.md` |
| 校验器扫描面 | `validators/validate_task_card.py:234-256` | 扫 `.atlas/tasks/*/prd.md`（active）与 `.atlas/tasks/archive/*/*/prd.md`（`YYYY-MM` 归档），扁平/坏月份报 `archive_layout_invalid`。函数体内 `:258` 循环变量 `status` 与 `:36` `ARCHIVE_SKIP_FRESH` 均未被读取，active 与合法 archive 走完全相同的判据体 |
| 校验器 `solution.md` 判据 | `validators/validate_task_card.py:262-274` | `prd.md` 不在 `tracked`（`_tracked_files` = `git ls-files -z`，`:44-55`）⇒ `card_untracked`；`solution.md` 不存在 ⇒ **无条件** `card_pointer_missing`（`:266-268`）且 `expected=[]`（`:269`）；存在但不在 `tracked` ⇒ `card_untracked`（`:271-273`）；存在 ⇒ `expected = pointer_acs(path.parent)`（`:274`） |
| `pointer_acs` 用途 | `validators/validate_task_card.py:59-67,279-314` | `solution.md` 的 `acs:` 只用于两处：① `none` 且 `expected` 非空 ⇒ `card_none_illegal`（`:285-287`）；② 方案层 token（`AC_TOKEN_RE` = `AC-(SOLUTION\|CONTRACT)-\d{3}`，`:29`）不在 `expected` ⇒ `card_acceptance_out_of_scope`（`:301-304,311-314`）。**域级 AC**（`DOMAIN_AC_TOKEN_RE`，`:33`）只查 `_prd_ac_tokens(root)`（`load_layout(root).facts_dir` rglob 定义集，`:70-93,305-310`），**完全不读 `solution.md`**。`none` 三字段（`reason/owner/due`）与 `due` 过期判据独立在 `:281-291` |
| 门调度 | `scripts/atlas_check.py:69,100-102,377-392` | `validate_task_card` 在 `VALIDATORS` 内；前置条件仅为 `.atlas/tasks` 目录存在（缺失 ⇒ SKIP；validator 内 `.atlas/tasks` 非目录 ⇒ `[N/A]` 退出 0，`:329-331`）。`atlas_check --json` 行状态取值 `ok`/`FAIL`/`WARN`/`N/A`/`SKIP`——校验器 `rc==0` 且零 WARN 时写 **`"ok"`**（不是 `"PASS"`） |
| 合并后快检 | `scripts/atlas_workflow.py:2413-2431`、`_support/post_merge_check.py:87-156` | `worktree merge` 成功后自动跑 `<root>/.atlas/scripts/atlas_check.py --root <root> --fast --json`；只要有任一 FAIL 行或 `atlas_check` 非零退出 ⇒ `status="FAIL"` ⇒ 退出 1 并渲染中文 `撤销本次合并：<git revert …>`（`post_merge_check.py:119-154`；**只提示、不自动回滚**）。成功时文本首行是 `合并后快检：ok`（`:143` `f"合并后快检：{result.get('status')}"`）。**注意两个坑**：① 文本输出里从不出现标识符 `revert_hint`；② JSON 模式 `atlas_workflow.py:2417` 无条件给 `post_merge_check["revert_hint"]` 赋值（即使 `status == "ok"`，`hint` 也非空）——所以判成功只能判 `status == "ok"` 或文本含 `合并后快检：ok` 且不含 `撤销本次合并`，不能断言 `revert_hint` 缺席/为空 |
| 门册登记 | `shared/gates.md:80`（`test_task_card.py` 行，全文件 220 行） | 第 2 列写「任务卡 `atlas-acceptance:` ⇔ `solution.md` 指针 `acs:` / Confirmed 证据状态」；第 3 列写「`none` 三字段齐全且仅当指针 `acs` 为空；AC 集合 ⊆ 指针集合；卡与指针必须被 git 跟踪（`card_untracked`，无 `signed_at` 宽限）」；第 6 列手抄散文 `**27 条**`（非 `〔数:〕` 占位；AST 实收现为 35 条） |

### 1.3 `solution.md` 的真实消费者盘点（全仓 grep 实证，含评审补充的两处只读点）

| 消费方 | 代码位置 | 对 `solution.md` 的真实依赖 |
|---|---|---|
| 生成者（唯一写卡内指针者） | `_support/solution_task.py:356-383`（`_pointer`）、`:675`（`_migrate_legacy_card`）、`:823`（repair/update）、`:869`（`create_tasks`） | 只在跨仓链路 `atlas solution task create` 写入。内容为 `# 跨仓任务指针` + `parent_solution` / `parent_manifest` / `parent_prd` / `requirement`（父 REQ-id）/ `requirement_root`（成员落点）/ `acs`（**D233 后 = 成员域级 AC**，`:367,376`）/ `member` / `contracts` |
| 跨仓卡 `task.json.meta` | `_support/solution_task.py:861-862`（现行 `extra_meta={"solution","requirement","member"}`）；历史版 `git show e63cd21^:_support/solution_task.py`（`:412-413`）与最早 `.trellis` 时代 `6d968b0` | **跨仓卡自引入起 `task.json.meta.solution`（及 `requirement`/`member`）恒写入**。`meta.solution` 也是源仓既有的跨仓卡判别标志：`workflow_plan.py:1838`（`requirement_card_gate` 区分旧跨仓卡与旧本地直填卡，`:1837` 取 `meta`）与 `scripts/atlas_workflow.py:966`（`_migrate_one_card`，`:965` 取 `meta`）均用 `bool(meta.get("solution"))` truthiness 判别 |
| 跨仓 curated context | `_support/solution_task.py:133-186`（`updated_context_bytes` / `_context_ok` / `context_updates` / `ensure_context`） | 在 `implement.jsonl` / `check.jsonl` 写 `{"file": ".atlas/tasks/<ID>/solution.md", "reason": "跨仓任务父级指针"}`；`solution.md` 是 agent 上下文注入的真实目标文件 |
| 父仓 `solution check` 对账 | `_support/solution_task.py:100-109`（`find_task`）、`:317-353`（`task_findings`，判据段 `:332-350`），由 `_support/solution.py:4649` 汇入 | `find_task` 要求 `meta.solution == solution` **且** `meta.requirement == requirement` **且** `meta.member == member` 三者同时成立。命中卡后 `solution.md` 缺席报 `pointer_missing`（WARN）、context 缺报 `context_missing`（WARN）；**找不到卡（`found is None`）报的是 `task_missing` WARN** |
| `task status` / `task create --resume` 只读判据 | `_support/solution_task.py:774-778,901-902,931` | `task_status` 写 `rows[].pointer`/`rows[].context`（同样基于 `find_task` 命中的跨仓卡）；`--resume` 用 `pointer_ok`（`solution.md` 在且含匹配 `requirement_root` 行）决定 `skip` 还是 `repair`（修指针与 context） |
| `task acceptance --backfill` | `scripts/atlas_solution.py:124-150` | 先 `find_task`（`found is None` 只记 WARN「未找到任务卡（跳过）」，`rc=0`）；命中卡后读 `solution.md` 的 `requirement_root:` 行（缺该行且未 `refused` 时记 error 指向迁移）；成员 AC 主源 = `member_acs_for_requirement`，指针 `acs` 只是 fallback |
| 父仓跟踪命令提示 | `_support/solution.py:2597`（`card_tracking_commands`） | `if (card / n).is_file()` 存在才拼进 `git add -f`——不强依赖存在 |
| 封条 / `validate_apply_record` | `_support/solution_seal.py:909-1004,931-941` | **从不检查 `solution.md`**（全文 grep `solution.md` 0 命中）；只查 `card_absent`、`prd.md` 的 `card_untracked` 与 `projection.acceptance_acs`；`card_acs` 归属判断写 `meta.get("solution", data["solution"])`（`solution` 键**缺席**时默认值恰好放行） |
| 任务卡校验器 | `validators/validate_task_card.py:265-274` | 唯一对「非跨仓卡也必须有 `solution.md`」提出要求的地方 |

**关键事实小结**：
1. 本地卡（`task.json` 无 `meta.solution`）从建卡到归档没有任何环节消费 `solution.md`；它是 `solution_task` 跨仓指针体系的文件，不是本地需求模式卡的一部分。
2. `D233`（`RFC-20261222-02`，`DESIGN.md:700`）已拍板成员卡 `acs` 取成员域级 AC、父 `AC-SOLUTION-*` 不写入成员卡，因此 D233 后新建卡 `prd.md` 的 `atlas-acceptance:` 只有域级 AC（或 `none`），`solution.md` 的 `acs:` 也只是同一份成员域级 AC——`validate_task_card` 拿它去对 `AC-SOLUTION-*` 右集，对现行新卡而言是空转（只余「文件必须在、必须在索引」的纯文件闸在咬本地卡）。
3. 但 **pre-D233 的旧归档跨仓卡**（`meta.solution` 非空，`prd.md` 写 `AC-SOLUTION-*`、`solution.md` `acs:` 写 `AC-SOLUTION-*`）仍存在，故「`solution.md` 存在时按其 `acs:` 判右集」与「跨仓卡缺 `solution.md` 必报」必须保留。
4. 旁证：`research/2026-12-24-parallel-worktree-pilot.md:28`（F4）已记录「finish 放行的卡，合并后 `atlas_check --fast` 会红（3 类）：缺 `solution.md`、`atlas-acceptance: none` 缺 reason/owner/due、Confirmed 状态 `pending`」，`:50` 记「F2/F4 仍指提示面」未修。本批只收口其中的**文件落盘契约项（缺 `solution.md`）**；`none` 三字段与 Confirmed 证据状态是 `RFC-20261111-03` / D228 拍板的**证据质量判据**（要求真实确认证据而非文件补齐），属有意设计，**明确不改**。

### 1.4 最小复现与终端输出（本批在隔离临时目录实测，`origin/main` `f0dd0e7`）

方法：空目录 `git init` → `bash <源包>/install.sh --target <目录> --force`（真实装配 `.atlas/`）→ 写 `product/facts/home-facts.md` 定义 `AC-HOME-001` → `atlas_workflow.py requirement --slug req-one --text "- 实现 AC-HOME-001"` 并将状态置 `已确认` → 提交 → `atlas_workflow.py plan --unit 01-demo --requirement req-one`。

```text
=== plan 产出卡目录文件列表（无 solution.md） ===
coverage-matrix.md
prd.md
requirement-items.md
task.json

=== git add + commit 后，把 Confirmed 证据状态填为 verified 并提交，跑 validate_task_card ===
[FAIL] card_pointer_missing: 缺 solution.md 指针: .atlas/tasks/01-demo/solution.md
1 error(s), 0 warning(s)        # exit 1；atlas_check --fast --json 中 validate_task_card 行同为 status="FAIL"

=== 手工补一份不含 acs: 的 solution.md，未 git add 先跑校验器 ===
[FAIL] card_untracked: 指针未被 git 跟踪: .atlas/tasks/01-demo/solution.md
1 error(s), 0 warning(s)        # git add 后 0 error(s)
```

A/B 两路评审另在把主干配到 `atlas_check --fast` **真零 FAIL**（`fails=[]`、`rc=0`）的干净装配仓里独立重跑了 `worktree merge` 链路（主干先有一个提交或快进均可）：
- **未修复版**：`worktree merge` `rc=1`，stdout 为 `已合并 wt-b` → `合并后快检：FAIL` → 唯一 FAIL 行 `FAIL validate_task_card [FAIL] card_pointer_missing: 缺 solution.md 指针: .atlas/tasks/02-new/solution.md` → `撤销本次合并：git revert …`（主干未前进时为快进区间形式 `git revert <pre>..<tip>`）。
- **注入按 §2.1 实现的修复版校验器后**：同一流程 `worktree merge` `rc=0`，stdout 全文为 `已合并 wt-c\n合并后快检：ok\n`。

现有测试盲区已核实：`grep -rn "card_pointer_missing" tests/` **零命中**——现有 `tests/test_task_card.py` 的 `new_repo` 夹具手工预置了 `POINTER = ".atlas/tasks/01-x/solution.md"`（`:35,59`），从未测过「无 `solution.md` 的卡」，也从未把 `workflow plan` 真实产物交给 `validate_task_card` 跑绿（与 D208 当年「1894 测试全绿未覆盖该集成面」同一接缝形态）。

---

## 2. 决策与权衡 (The Decision & Trade-offs)

### 2.1 核心定案 (The Decision)：收窄版方案 B（单源对齐到校验器，建卡与归档零新增文件、零新增暂存）

1. **判别谓词（唯一一处新 helper）**——在 `validators/validate_task_card.py` 加（docstring 以中文开头，**不以 `M` 号开头**，避免被 `PIN_DECL_RE` 误收为变异钉声明）：

   ```python
   def _is_cross_repo_card(task_dir: Path) -> bool:
       """跨仓成员卡判据：task.json 的 meta.solution 非空（与 requirement_card_gate 同源）。"""
       try:
           data = json.loads((task_dir / "task.json").read_text(encoding="utf-8"))
       except (OSError, UnicodeError, json.JSONDecodeError):
           return False
       meta = data.get("meta") if isinstance(data, dict) else None
       return isinstance(meta, dict) and bool(meta.get("solution"))
   ```

   - `except (OSError, UnicodeError, json.JSONDecodeError)` 同时兜住文件缺失/读取错、`UnicodeDecodeError`（非 UTF-8 字节，它不继承 `json.JSONDecodeError`）与坏 JSON——与 `scripts/atlas_workflow.py:1147` 的捕获闭集一致，不抛裸 traceback。
   - `meta.solution` 取 truthiness（`"s1"`/`True`/`123` 等真值 ⇒ True，从严要指针；`""`/`None`/`[]` ⇒ False），与 `workflow_plan.py:1838`、`atlas_workflow.py:966` 的既有判别完全同源。不要求 `meta.member`：缺 `member` 但自称 `meta.solution` 的卡仍从严要求指针（fail-closed）。
2. **`card_pointer_missing` 收窄分支**（`:265-274` 的目标代码块**精确如下**——**嵌套 `if`，绝不在外层 `if` 条件上加 `and`**，否则无指针本地卡会落进 `else` 的 `not in tracked` 误报 `card_untracked`；外层 `not is_file()` 为 False 时短路，不读 `task.json`）：

   ```python
           pointer_rel = str((path.parent / "solution.md").relative_to(root))
           if not (path.parent / "solution.md").is_file():
               if _is_cross_repo_card(path.parent):
                   errors.append({"code": "card_pointer_missing",
                                  "message": f"缺 solution.md 指针: {pointer_rel}"})
               expected: list[str] = []
           else:
               if Path(pointer_rel).as_posix() not in tracked:
                   errors.append({"code": "card_untracked",
                                  "message": f"指针未被 git 跟踪: {pointer_rel}"})
               expected = pointer_acs(path.parent)
   ```

   同时 `main()` 内 `:338` 的局部 `import json` 随顶部新增 `import json` 一并去重（只留顶部一处）。
3. **由此保持的不变量（全部有测试钉）**：
   - 域级 AC 仍查 `_prd_ac_tokens` 存在性（杜撰 ⇒ `card_acceptance_absent`），与指针无关；
   - 无指针时右集 `expected=[]`，卡 `atlas-acceptance:` 若写方案层 `AC-SOLUTION-*`/`AC-CONTRACT-*` ⇒ 照旧 `token not in expected` 报 `card_acceptance_out_of_scope`（**fail-closed，不放开方案层 AC 自声明**；畸形词形如小写、空格分隔、位数不符则报 `card_acceptance_invalid`，同样 FAIL）。本地卡若确需声明方案层 AC 投影，可显式放一份含 `- acs: …` 的 `solution.md` 并 `git add`，即走「存在」分支——这正是 `_support/workflow_plan.py:500-501` 现有 WARN「需 `solution.md acs:` 投影声明」所指的通道；
   - `none` 仍独立判 `reason`/`owner`/`due` 三字段齐全（缺则 `card_none_fields_missing`）与 `due` 未过期（`card_none_due_expired`），右集非空时另报 `card_none_illegal`（两码可同时报，无先后依赖）；无指针时 `expected=[]`，不报 `card_none_illegal`；
   - `prd.md` 的 `card_untracked` 不动；Confirmed 表四列与 `verified/assumed/unverified` 证据状态判据不动；
   - `pointer_acs(card_dir)` 函数签名与 `ACS_POINTER_RE` 不动；`_gate_preconditions` 与 `scripts/atlas_check.py` 零改动（不新增前置）。
4. **模块 docstring 与门册同步**：
   - `validators/validate_task_card.py:4-6` docstring 中「与同目录 `solution.md` 指针的 `acs:` 集合比较」改为「与同目录 `solution.md` 指针（跨仓卡必有，本地卡可选）的 `acs:` 集合比较」；
   - `shared/gates.md:80` 一行（只改本行内容、不增删 `gates.md` 行数，保持 220 行，免动 `docs/map/gates.md:18` 与 `atlas-map.html:614` 的行数锚；文案不含未转义半角 `|`、不含 `VETO_WORDS`、不含 `BARE_NUM_RE` 裸计数）：
     - 第 2 列把「任务卡 `atlas-acceptance:` ⇔ `solution.md` 指针 `acs:`」写为「任务卡 `atlas-acceptance:` ⇔ `solution.md` 指针 `acs:`（指针仅跨仓成员卡必有，本地卡可选；有指针才按 `acs:` 右集比对）」，该格其余域级 AC 描述保留；
     - 第 3 列把「`none` 三字段齐全且仅当指针 `acs` 为空；AC 集合 ⊆ 指针集合；卡与指针必须被 git 跟踪（`card_untracked`，无 `signed_at` 宽限）」精确替换为：「`none` 缺 `reason/owner/due` 三字段报 `card_none_fields_missing`（`due` 过期另报 `card_none_due_expired`），右集非空时另报 `card_none_illegal`（无指针右集为空）；方案层 AC（`AC-SOLUTION-*`/`AC-CONTRACT-*`）⊆ 指针 `acs`（无指针右集为空 ⇒ 报 `card_acceptance_out_of_scope`）；域级 AC 仍查域级产品事实存在性；`prd.md` 必须被 git 跟踪，`solution.md` 存在时亦须被 git 跟踪（`card_untracked`，无 `signed_at` 宽限）；`solution.md` 缺失时仅当 `task.json` 的 `meta.solution` 非空才报 `card_pointer_missing`（`task.json` 缺失/不可解析或 `meta.solution` 为空的卡免查）」，其余判据句（`archive` 命中参与投影、Confirmed 各句）原样保留；
     - 第 6 列手抄 `**27 条**` 改为 `**〔数:用例数.test_task_card.py=0〕 条**`（落刀由 `scripts/sync_artifacts.py` 自动写实，本批 35+8=43 条），并写明本批新增测试覆盖要点与两枚数字 `M` 钉号（落刀顺延实号，禁写 `M-a`/`M-b` 字样进 `gates.md`）。

**单调放松证明（任何修改前 PASS 的卡，修改后不可能变红）**：
修改前能 PASS（`errors` 为空且进程 `rc=0`）的卡必有 `solution.md` 存在（否则 `:266-268` 必产 `card_pointer_missing`）。新逻辑对「`solution.md` 存在」分支**逐字不动**且短路不读 `task.json`，故所有修改前 PASS 的卡输出与退出码逐字节不变；修改只在「`solution.md` 缺席 ∧ `_is_cross_repo_card` 为 False」这一原先必 FAIL 的分支上减去一条 FAIL。零新增 FAIL 码、零新增强制字段、零新增强制前置 ⇒ 存量已绿卡零翻绿为红风险。

**对 issue 第 (3) 点（未 `git add` 先跑报 `card_untracked`）的回应**：本地卡不再生成 `solution.md` ⇒ 不再产生 `solution.md` 的 `card_untracked`；`prd.md` 自身的 `card_untracked` 是 `RFC-20261111-03` P4/R4 与 `gates.md:80` 拍板的「成员卡必须入 git 索引」门（成员 CI 按 checkout 判，故 `atlas_check` 只看索引不看未暂存工作树），属既定设计，**保留不改**。

### 2.2 最强反方与证伪条件 (Strongest Counterargument & Falsification)

- **最强反方论证**：
  「收窄 `card_pointer_missing` 等于把跨仓指针文件门押在 `task.json.meta.solution` 这个自声明字段上：如果跨仓成员卡的 `meta.solution` 被删空或 `task.json` 损坏，成员侧就不再查 `solution.md`；且本地卡免指针后，agent 可能绕过方案层 AC 投影约束。」
  - **回应①（诚实呈现实测兜底边界，不夸大兜底——本段按 A-M3 实测修正）**：
    - 正规跨仓建卡/迁移链路确实都保证 `meta.solution` 写入（`solution_task.py:861`、`_migrate_legacy_card` 从 `find_task` 命中的 `existing` 拷贝嵌套 `meta`，`migrate-legacy` 在 `atlas_workflow.py:966` 拒迁带 `meta.solution` 的卡指向 `task create`）。
    - 但若有人**同时**删掉 `solution.md` 且把 `task.json` 的 `meta.solution` 删空（或损坏 `task.json` 为不可解析/非 UTF-8），A 路评审已实测真实后果：
      - 成员侧 `validate_task_card` 在本批收窄后**不再报 `card_pointer_missing`**（只要 `prd.md` 已跟踪、域级 AC 合法或 `none` 三字段合规、Confirmed 合规，成员侧 `atlas_check` 该项转绿）；
      - 父仓 `find_task`（`solution_task.py:100-109`）恰恰强依赖 `meta.solution` 等值匹配 ⇒ 返回 `None` ⇒ `task_findings` 只发 **`task_missing` WARN**（不是 `pointer_missing`），`--strict` 也不把 WARN 升 FAIL（`solution.py:4649-4654`），`solution check` 仅 WARN 时 **exit 0**（`atlas_solution.py:566`）且 `solution check` **不进 `atlas_check`**；`task acceptance --backfill` 同样 `find_task` 落空 ⇒ WARN 跳过 **`rc=0`**；封条侧不查 `solution.md` 且 `solution` 键缺席时 `.get` 默认值放行归属。
      - **唯一仍然守住的门**：方案层 `AC-SOLUTION-*`/`AC-CONTRACT-*` 仍被右集空拦截（`card_acceptance_out_of_scope`），杜撰域级 AC 仍被 `card_acceptance_absent` 拦截。
    - 因此这是**一个真实的残余风险敞口（伪造/损坏 `meta.solution` 且删指针文件可逃成员侧指针文件存在性检查）**，RFC 不拿「父仓 `pointer_missing` WARN 兜底」来粉饰它，而是把它列为**维护者拍板时必须显式知悉并接受的事项**（备选加固判别式 = `meta.solution` 非空或 `meta.member`/`meta.requirement` 非空即算跨仓，可把「只删 `solution` 一键」挡住、只剩三键全删/整文件损坏才降级，代价是与 `requirement_card_gate` 的 `meta.solution` 单键判据不再完全同源——默认推荐维持单键最小口径，加固备选交维护者一并拍板）。
  - **回应②（方案层 AC 并未放开）**：无指针 ⇒ 右集 `=[]` ⇒ `AC-SOLUTION-*` 仍 100% 报 `card_acceptance_out_of_scope`，域级 AC 仍须真实存在于 `facts_dir`。「免指针」只免掉了无意义的文件存在性检查，没有给任何 AC 免检通道。
  - **该反方真正否决的备选**：彻底删除 `card_pointer_missing`（连正常 `meta.solution` 跨仓卡缺指针也不查）不可取——跨仓卡 `implement.jsonl`/`check.jsonl` 引用 `solution.md` 作为 curated context，删了它会让上下文指针悬空。本方案保留正常跨仓卡必查（M-b 钉把守）。
- **证伪条件**（`shared/independent-review.md` §11 `discriminating_check` 形态；均要求卡夹具为已 `git add`、带合法 `verified` + 非空指针 Confirmed 表的单卡）：
  1. {command: 临时 git 仓放本地卡 `prd.md`（`atlas-acceptance: AC-HOME-001`，`product/facts/home-facts.md` 已定义该 AC，合法 Confirmed）+ 无 `meta.solution` 的 `task.json`，已 `git add`，无 `solution.md`；运行 `python3 validators/validate_task_card.py --root <仓>`；expected_if_false: 退出码 0 且 0 error} ⇒ 若非如此，本地卡豁免未生效。
  2. {command: 同上但 `task.json` 的 `meta.solution` 设为 `"s1"`（仍无 `solution.md`）；expected_if_false: 退出码 1 且输出含 `card_pointer_missing`} ⇒ 若跨仓卡也不报，跨仓指针守卫被误删（对应 M-b 钉）。
  3. {command: 复用条件 1 的已跟踪单卡与合法 Confirmed 表夹具，仅把 `atlas-acceptance` 行替换为 `atlas-acceptance: AC-SOLUTION-001`，无 `solution.md`；expected_if_false: 退出码 1，且输出错误码集合精确等于仅含 `card_acceptance_out_of_scope`（无 `card_pointer_missing`、无 `confirmed_*`）} ⇒ 若方案层 AC 被放行或仍混报 `card_pointer_missing`，右集/豁免分支错。
  4. {command: 复用条件 1 夹具无 `solution.md`，分别单卡把 AC 改为未在 facts 定义的 `AC-HOME-987`、或删掉 Confirmed 表；expected_if_false: 前者仍报 `card_acceptance_absent`（且无 `card_pointer_missing`）、后者仍报 `confirmed_columns_missing`} ⇒ 若顺带放水 AC 存在性或证据门，改动越界。

### 2.3 必须警惕的刺痛代价与兼容性影响 (Trade-offs)

- **兼容性**：单调放松，存量绿 100% 保持绿；存量无指针本地卡（含已归档卡、手工补过 `solution.md` 的卡）无需任何迁移：已手工补 `solution.md` 的卡继续按「存在」分支原样通过，未补的直接免查。
- **生效方式**：`validators/validate_task_card.py` 与 `shared/gates.md` 属 `.atlas/` 装配载荷，采纳仓升级 Atlas 版本并重装/更新 `.atlas`（`install.sh --update` 或 `atlas init --update`）后生效；无需刷新产品事实或结构基线。
- **本地卡在 `validate_task_card` 下仍会红的真实原因（如实告知维护者与 issue 报告人）**：`prd.md` 未 `git add`（`card_untracked`）、缺 `atlas-acceptance:` 专用行 / AC 词形非法 / 域级 AC 未在域级 facts 定义 / 方案层 AC 不在右集、`none` 缺三字段或过期、Confirmed 表列或证据状态不合规。`plan` 刚生成尚未补确认证据的骨架卡仍会因 `Confirmed` 初始状态为 `pending`（或 `acs=[]` 时裸 `none` 缺三字段）报红——这是证据门本职，不是 `solution.md` 落盘契约问题，本批**明确不改**（对应 pilot F4 另外两类）。
- **边界降级与风险敞口说明**：`task.json` 缺失、非 dict、非 UTF-8 或 JSON 损坏且 `solution.md` 缺席时按非跨仓处理（`_is_cross_repo_card` 返回 False，不报 `card_pointer_missing`，也不抛异常栈）。由此带来的 `meta.solution` 篡改/损坏敞口已按 A-M3 实测写清（§2.2 回应①、§4.5 残留风险），交维护者拍板知悉。`task.json` 可读性本身由执行层 `load_tasks` / verify / finish 链路负责，本门不越界新增 `task.json` 解析 FAIL。`solution.md` 为符号链接时 `is_file()` 语义与现行完全一致（未改）。
- **新增必填前置的旧资产兼容（`RFC-20261204-02` §6，T3）**：不适用——未在 `validators/` 或 `_gate_preconditions` 新增任何必填字段 / 必填前置，反而减少了本地卡的一项文件存在性要求。
- **执行耗时**：`solution.md` 存在时短路、零新增 I/O；缺席时多读一个小 `task.json`（每卡亚毫秒级），无子进程新增（`_tracked_files` 仍只跑一次 `git ls-files`）。
- **长期维护成本**：不新增卡面文件、不新增 schema 键、不新增词表或正则常量；`solution.md` 语义回归纯粹（跨仓上下文指针，存在即校验）。生命周期随跨仓卡 `solution.md` 指针机制共存亡（若未来跨仓指针整体迁入 `task.json.meta` 并退役 `solution.md`，`_is_cross_repo_card` 分支随之删除）。

### 2.4 备选方案对照（为什么不用 issue 方案 A 与「全删指针判据」）

- **issue 方案 A（`plan` 同步落 `solution.md` 模板 + `finish` 归档移动后把 `solution.md` 与归档账本纳入暂存）——不取**：
  1. **语义错位 + 双源**：卡内 `solution.md` 的既有格式与上下文用途是「跨仓任务指针」（`# 跨仓任务指针`、`parent_solution`/`parent_manifest`/`parent_prd`）。本地卡没有父方案，硬写只能造一个无父级的同名文件，与 `task.json.requirement_root`、需求落点 `requirement.md` 并存成第二指针文件（`global-rules.md` §2 单一真相源）。
  2. **消不掉 issue 自己列的第 (3) 个后果**：方案 A 让 `solution.md` 成为每张本地卡的新增文件，文件只要由 `plan`/`finish` 写盘而未入 `git ls-files` 索引，`validate_task_card` 的 `card_untracked` 照样报——比现状只是从「缺文件红」换成「未跟踪红」。要彻底消只能让 `plan`/`finish` 自动 `git add` 新文件，而这正面撞上 `_archive_index_edits`「绝不扫入目录中新文件」与暂存面纪律。
  3. **与并行批及未落裁决耦合**：改 `write_task_card` 必改 `_support/workflow_plan.py`（并行 `RFC-20261229-01` 正在改的同一文件）；`finish` 自动暂存卡面还会增加暂存区 `.atlas/tasks/**` 条目，依赖并行批子案 A 的封口门放行（`origin/main` 尚未落）。
  4. **成本预算**：给每张本地卡永久增加一个无消费者的账本文件（`global-rules.md` §12：无实测收益的产物义务不增）。
- **彻底删除 `pointer_acs` / `solution.md` 全部判据——不取**：会破坏 pre-D233 归档旧卡（`meta.solution` 非空、`prd.md` 含 `AC-SOLUTION-*`、靠 `solution.md` `acs:` 作右集）的现行判据，也废掉本地卡显式声明方案层 AC 投影的可选通道，且动 `pointer_acs` 相关存量测试。最小 diff 下没有理由碰它们。

---

## 3. 改动面清单 (Affected Surface)

**第一批功能提交（commit B）的完整文件闭集**（除下述 commit A 基线 golden、commit C 本批增量 golden、commit D QUEUE 核销账本、commit E RFC §7 落刀记录单独回填外，全部改动只在这 12 个路径内，全部显式 `git add` 这些路径、绝不 `git add -A`）：
`validators/validate_task_card.py`、`shared/gates.md`、`CHANGELOG.md`、`DESIGN.md`、`tests/test_task_card.py`、`tests/platform_skips.json`、`tests/fixtures/platform_collected/common.json`、`docs/map/gates.md`、`proposals/RFC-20261229-02-task-card-solution-pointer.md`、`proposals/REVIEW-20261229-02-a-task-card-solution-pointer.md`、`proposals/REVIEW-20261229-02-b-task-card-solution-pointer.md`、`duty-review/QUEUE.md`（仅拍板后已 append 归位的 `待落` 工单行）。

分项说明：

- [x] **代码逻辑**：仅 `validators/validate_task_card.py`——顶部 `import json`（移除 `main()` 内局部 `import json`）、docstring 第 5 行一处、新增 `_is_cross_repo_card`（§2.1 精确代码块，docstring 首字符非 `M`）、`:266-269` 内嵌 `if _is_cross_repo_card(path.parent):`（§2.1 精确代码块，`else:` 逐字不动）。**不改 `_support/`、不改 `scripts/`、不改 `atlas_check.py`、不改模板**。
- [x] **契约 / 门册 / 文档 / 联动派生件**：
  - `shared/gates.md:80`（只改本行内容，`gates.md` 总行数保持 220 行）：第 2/3/6 列按 §2.1 第 4 点更新，第 6 列用 `〔数:用例数.test_task_card.py=…〕` 占位与纯数字 `M` 钉号登记；
  - `CHANGELOG.md` `[Unreleased]` 增 1 行 `fix(task-card)`（触装配面的 `fix` 批，`closeout.md` 步骤 5 要求；只写交付面事实，不反刍被否过程，`global-rules.md` §14）；
  - `DESIGN.md` §12 表尾**紧插在原 `:707` `| D239 | … |` 行之后、`:708` 空行之前**（`:709` 为 `---` 表格结束分隔线，插到 `---` 后会掉出表格！B-m1 已实测此插法 `test_canonical_consistency` / `test_map_anchors` / `test_gate_registry` 39 条全绿）：D 号按落刀时表内最大号顺延（不预铸），四段写「病灶 / 定案 / 明确不做 / 钉」；不写 `〔数:…〕` 占位、不引用不存在的 `rings/`/`shared/` 路径、不改写任何存量 D 行；`global-rules.md:109`「不许加减行」仅约束作废存量决策行（D239 在 `d376660` 即净增 1 行表尾追加）；
  - **`docs/map/gates.md`**（A-M1 / B-M3 补列）：`:64` 与 `:89` 两处 `〔数:变异编号上限=M425〕` 会被 `derive()` 扫测试 docstring 新 `M` 号后经 `sync_artifacts.py` 机械改写为新上限（行数不变）。**必须包含在改动清单与 `git add` 中**，不能只改代码而漏交该文件；`docs/map` 其余正文叙述经 A/B grep 确认无本地卡指针判据描述，手工不改；
  - **`tests/platform_skips.json` 与 `tests/fixtures/platform_collected/common.json`**：由 `scripts/sync_artifacts.py` 自动同步（`common.json` `nodes` 增加新测试节点、四轨 `baselines.*.collected` 由 3442 改为新值），一并入 `git add`；`product_path_modules`/`non_product_modules` 分区不变（不新建测试文件）。
- [x] **账本（写新行一律先走 `python3 scripts/atlas_ledger.py append` O_APPEND，再按协议单写者整理归位）**：
  - **D154 / `bugs.md` 与 D156 挂行契约（按 A-M4 / B-M4 最小合规口径修正，删除 r1 的临时行方案）**：
    - **不往 `duty-review/bugs.md` 写任何临时工作条目、不加 `- 留出验证` 指针行、不动段首归纳行**。依据：① 本批修复与验证在同一轮内完成，按 `duty-review/README.md:83`「出库 = 完全确认修复后当场删除；库是工作面不是台账，正式记录永远在 `DESIGN.md` §12 / `shared/gates.md` / CHANGELOG」，即便写入再修后出库，最终提交态在 `bugs.md` 也不留该行——直接不写可避免「先写再 Edit 删行」的无谓文件往返与 D154 冲突；② 若写 D154 合规当日尾缀 `〔日期 2026-12-29｜…〕`，会撞 `tests/test_duty_bug_families.py:51` 冻结的 `TODAY=2026-11-14` 未来关 WARN（`:450` `warns == []` 必红）与 `FROZEN_BASELINE` / `:453` `exact is None`；若为绕测试故意省略日期尾缀，又直接违反 D154「新条目行尾必带当日尾缀」硬制式。不写临时行 + 本批非在库子族（D156 `:115` 指针行仅限「子族仍在 `bugs.md` 工作库中」）⇒ **完全不写 `bugs.md`**，`FROZEN_BASELINE`、D154、指针行规则三方同时满足（落刀跑 `pytest tests/test_duty_bug_families.py -q` 实证 22 绿）。
    - **D156 三态不启用（判定依据见 §4.5）** ⇒ **不在 QUEUE 观察室挂 D156 案号指针行或 `未闭族` 观察行**（`RFC-20261026-03:117` 与 `README.md:64` 明写 QUEUE 只为「单案修复（无留出集）」留行；A-M4/B-M4 均指出「未闭族留观察室」已被 `RFC-20261026-03:289` 否决）。§2.2/§4.5 残余风险改由维护者拍板记录显式知悉承载，不伪装成 D156 工单行。
  - **`duty-review/QUEUE.md` 仅写「已拍待落刀」工单行**（行格式严格按 `duty-review/README.md:53` 单源：`- RFC-20261229-02｜已拍 2026-12-29（原话「…」）｜落刀状态：待落`，主键 = RFC 号，无 `M`/`#NN` 混写）：
    1. **拍板当刻（落刀前，随 commit B 一起提交）**：在 `/tmp/atlas-issue-156-wt` 运行 `python3 scripts/atlas_ledger.py append --file duty-review/QUEUE.md --line "- RFC-20261229-02｜已拍 2026-12-29（原话「<维护者原话>」；golden 基线欠账处置与提交授权原话「…」）｜落刀状态：待落"`（原话过长时取方案与授权核心原句）；因 `append` 落在文件尾（`<!-- 机器状态行 -->` 之后），随即按 `README.md:53` 核销操作化**只把本次 append 的这条本 RFC 行**移入 `## 已拍待落刀` 段（`## 观察室` 与 `## 归档与废案` 之间，`README.md:53` 明示「移动 = 单写者整理，不动 append-only 语义；移动行带归位注记」——行尾加 `〔YYYY-MM-DD 经 atlas_ledger append 后按 README §3 归位移入本区〕`）。**既有行一律原样不动**：`origin/main` 已提交的 `QUEUE.md` 尾置 `<!-- 机器状态行（勿读）… -->` 之后本就存在 #150/#151 的历史业务行（状态为历史写法 `执行中`），为保持最小 diff、不碰他人账本行，不移动也不删除它们；我们的目标只是「本批新增行物理落在正确 `##` 分区内、既有内容与机器状态行原样保留」。
    2. **落刀核销（commit C golden 之后，独立账本提交 commit D）**：`已落` 核销行必须含 commit B/C 的真实 `<sha>`，只能在 commit B、commit C 产生 sha 之后 append——经 `atlas_ledger.py append` 写 `- RFC-20261229-02｜落刀状态：已落｜落刀提交 <commitB_sha>（实现+契约+测试+RFC/评审）＋ <commitC_sha>（golden 增量；基线欠账重录另在 <commitA_sha>）`，随即按同一规则移入 `## 已拍待落刀` 段（末行生效，`README.md:53`「核销 = 追加行、末行生效」，旧 `待落` 行按区例保留或按维护惯例留痕不定点改写），commit D 只 `git add duty-review/QUEUE.md`，不与 golden 哈希审核混笔、不 amend commit B/C（避免 sha 自指）。落账后跑 `python3 scripts/atlas_defer.py report` 与 `pytest tests/test_duty_bug_families.py -q` 验证无扰动。
- [x] **测试防线**：全部加在既有 `tests/test_task_card.py` 内（**不新建测试文件**；不加任何 `skipif`、不裸用 `sys.platform`，故 `platform_skips.json` 分区与 `entries` 不动）。夹具公共要求：单卡 `prd.md` 带合法 Confirmed（如复用 `MINIMAL_CONFIRMED` 或写 `| 范围 | 本卡 | verified | <证据路径> |`）且已 `git add`（`git ls-files` 索引含 `prd.md`），除非该用例专门测 `card_untracked`。
  - **Red First 必红断言**（修复前必须以 `AssertionError` 失败，A/B 两路已实跑模拟确认）：
    1. `test_local_card_without_solution_pointer_passes`（**M-a 钉号唯一声明位**：docstring 首词写 `M<num_a>：…`）：本地卡（`task.json` 无 `meta.solution`、域级 `AC-HOME-001` 在 `product/facts/home-facts.md` 定义、`MINIMAL_CONFIRMED` 合法）已 `git add`、无 `solution.md` ⇒ `card.validate(root)` 的 `errors == []`（改前红：`['card_pointer_missing']`）；
    2. `test_local_archived_card_without_solution_pointer_passes`（docstring 不以任何 `M` 号开头）：同上但位于 `.atlas/tasks/archive/2026-12/01-old/` 且 `git add -A` ⇒ `errors == []`（改前红：`['card_pointer_missing']`）；
    3. `test_local_card_without_pointer_rejects_solution_ac`（docstring 不以 `M` 号开头）：**复用条目 1 的合法 Confirmed 表与已 `git add` 单卡夹具，仅把 `atlas-acceptance` 行替换为 `atlas-acceptance: AC-SOLUTION-001`**，无 `solution.md` ⇒ `[e["code"] for e in errors] == ["card_acceptance_out_of_scope"]`（精确列表等式；改前红：`['card_pointer_missing', 'card_acceptance_out_of_scope']`）；
    4. `test_plan_generated_card_passes_validator_without_pointer`（**跨组件接缝钉**，docstring 不以 `M` 号开头）：临时 git 仓建 `product/facts/home-facts.md` 定义 `AC-HOME-001` 与落点 `product/requirements/req-one/`（`requirement.md` 含**行首顶格** `**状态**：已确认` 与 `**类型**：初始需求`——B 实测正则 `^\*\*状态\*\*[：:]` 在 `:720` 不认 `- **状态**` 前缀；`items.md` 写标准四列行 + `条目总数：1`），`git add` 提交 → 子进程真跑 `scripts/atlas_workflow.py plan --root <仓> --unit 01-plan --requirement product/requirements/req-one`（断言 `returncode == 0`；缺 `affected_domains`/`fact_snapshot` 只是 stderr WARN 不影响 rc）→ 断言生成目录文件集合 == `{coverage-matrix.md, prd.md, requirement-items.md, task.json}`（防测试空转）→ 把生成 `prd.md` 里的精确子串 `pending | N/A` 替换为 `verified | src/a.py`（原行首尾 `| ` 保留，4 列完好）并写入 `src/a.py` → `git add -A` → `card.validate(root)` ⇒ `errors == []`（改前在 `errors == []` 处纯 `AssertionError` 红）。
  - **守恒 / 反面包断言**（改前已绿、改后必须继续绿）：
    5. `test_cross_repo_card_missing_pointer_still_fails`（**M-b 钉号唯一声明位**：docstring 首词写 `M<num_b>：…`）：同一测试内先后验证两种位置——`task.json` 含 `meta={"solution":"s1","requirement":"R1","member":"web"}`、其余合法已 `git add`、无 `solution.md` 的活跃卡与 `archive/2026-12/<ID>/` 归档卡 ⇒ `codes` 均含 `card_pointer_missing`（改前即绿）；
    6. `test_local_card_present_pointer_must_be_tracked`：本地卡（无 `meta.solution`）有 `solution.md` 但未 `git add`（`prd.md` 已 `git add`）⇒ `[e["code"] for e in errors] == ["card_untracked"]` 且 `any(e["code"] == "card_untracked" and "指针未被 git 跟踪" in e["message"] for e in errors)`（唯一 `card_untracked` 来自指针；中文消息只查 `e["message"]`，绝不在 `code` 列表里找中文串；改前即绿）；
    7. `test_local_card_with_pointer_keeps_acs_rules`：本地卡有已跟踪 `solution.md`（`- acs: AC-SOLUTION-001`）时，写 `AC-SOLUTION-002` 报 `card_acceptance_out_of_scope`，写 `none（reason=重构；owner=@a；due=2027-12-31）` 报 `card_none_illegal`；
    8. `test_local_card_without_pointer_keeps_domain_and_confirmed_gates`：本地卡无 `solution.md` 但分别把 AC 写成未定义 `AC-HOME-987` / 删掉 Confirmed 表 ⇒ `codes` 分别含 `card_acceptance_absent` / `confirmed_columns_missing` 且均不含 `card_pointer_missing`（后一子句改前会红，故本条整体作为「豁免后守恒」断言放 Red First 批次一起先红后绿或标注改前 `card_acceptance_*` 子断言已绿、`card_pointer_missing not in` 改前红——**为保持 4 红 4 守恒的干净分类，本条写成只断言含 `card_acceptance_absent` / `confirmed_columns_missing` 的纯守恒断言（`in` 检查），`card_pointer_missing` 缺席已由钉 1/2/4 专门承担**，A 已实测此纯 `in` 形态改前改后均绿）。
  - **M 变异钉（2 枚；编号落刀按届时 `tests/` docstring `PIN_DECL_RE` / `derive` 实收最大号顺延——`origin/main` 基准上限 `M425`，预期顺延 `M426`/`M427`，若届时 `sync_artifacts.py --check` 或并行批已占更高号则取更大值；下记 `<num_a>`/`<num_b>` 为占位符号，落刀全部替换为纯数字）**：
    - **声明位置铁律（A-M1 / B-M3 实证）**：`ledger_snapshot.py:29` `PIN_DECL_RE = ^\s*(M\d+[a-z]?)` 只收 **docstring 第一个非空白字符起**的 `M<数字>`；`check_pin_registration` 对 `declared_pin_sites` 同号 ≥2 处判「同号多声明」红。因此 `<num_a>` **只**写在测试 1 docstring 首词（`"""M<num_a>：跨仓判别恒真退化变异钉——…"""`），`<num_b>` **只**写在测试 5 docstring 首词；其余测试 docstring **一律不以 `M` 出现**；`gates.md:80` 第 6 列写纯数字 `M<num_a>`、`M<num_b>`（`gates.md` 提取正则只认 `M\d+`）。`check_pin_implementation` 扫 `.py` 全文，测试 1/5 docstring 已含两号 ⇒ 双向满足。
    - **M-a（昵称，对应 `<num_a>`；跨仓判别恒真 ⇒ 退化为旧一刀切）**：用 `scripts/mutation_proof.py` 的 `proof()` 函数（**Python API**，`:72-128`；CLI 入口 `main()` 只是自检、**不接命令行参数**，禁止写 `python3 scripts/mutation_proof.py proof ...`）注入 `_is_cross_repo_card` 函数体首行 `return True` ⇒ 预期红集 = **测试 1、2、3、4 共 4 个测试节点红**（钉 3 因精确列表等式排除多余 `card_pointer_missing` 同样红，B-m2 实测 `4 failed, 39 passed`），存量 35 钉与测试 5–8 全绿。
    - **M-b（昵称，对应 `<num_b>`；跨仓判别恒假）**：同法注入 `_is_cross_repo_card` 首行 `return False` ⇒ 预期红集 = **测试 5 唯一 1 个测试节点红**（B 实测 `1 failed, 42 passed`），其余 42 测试全绿。
    - **四段协议与红质核验**：`proof()` 的 `run` 回调必须用 `mutation_proof.run_with_clean_pycache`（自动清 `__pycache__` + `PYTHONDONTWRITEBYTECODE=1`）跑**锁定的测试节点 id 集合**（避免全文件无关测试干扰）。`proof()` 返回 `ok` 只检查 `rc_red != 0 and rc_green == 0 and same`（不区分断言红与崩栈红）——落刀脚本必须额外断言 ① `out_red` 含 `AssertionError`、不含 `ERROR collecting` / `Traceback`（崩溃栈），② 红的测试 nodeid 集合 == 上述预期红集（M-a 恰 `{1,2,3,4}`、M-b 恰 `{5}`），③ 注入 diff（`injected_diff`）恰为那一行、锚点命中 1 次、还原 sha256 与基线逐字节一致。证据（含注入 diff、四段退出码、sha256、红集 nodeid）写 `/tmp/atlas-issue-156-proof/*.txt` 并在 RFC §4 落刀记录贴摘要。
  - **三层联动与门自检**（严格按源仓 `AGENTS.md`）：
    - `uv run --offline --no-project --python 3.12 --with pytest python3 scripts/sync_artifacts.py`（带 `--with pytest` 防解释器落到 3.9；跑完核对 `git status` 改动只落在声明文件闭集内）；
    - `ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/test_platform_skips.py tests/test_map_anchors.py tests/test_canonical_consistency.py tests/test_gate_registry.py tests/test_duty_bug_families.py tests/test_task_card.py -q`；
    - `ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q`；
    - `python3 scripts/atlas_check.py --fast`（源仓无 `.atlas/tasks`，`validate_task_card` 预期 SKIP 并如实记录 SKIP 原因，不冒充跑过校验器）。
- [x] **装配核对（步骤 2）**：`python3 tests/test_install_selfcheck.py`；`rm -rf /tmp/probe && mkdir -p /tmp/probe && bash install.sh --target /tmp/probe --force`（exit 0）。
- [x] **消融语料核对（B-m5 修正）**：目标键路径是 `tests/ablation_corpus/cases.json` 的 **`cases["cases"][7]`**（`gate: "validate_task_card"`，`expect: "FAIL"`）。`cases.json` 不改（`test_ablation_guard_corpus.py` 默认只跑清单形状钉 `test_corpus_manifest_is_complete`，宿主矩阵用例 `test_corpus_runs_against_host` 未设 `ATLAS_CORPUS_HOST` 时按已登记 `runtime_guard` SKIP——不拿形状钉绿冒充运行实证）。运行实证按 A 路已验证可行的方式做：在本批装好的独立装配仓（非最小未开户仓，避免全矩阵门槛）上跑单门语料 `python3 tests/ablation_corpus/run.py --host <装配仓根> --only validate_task_card --json`（或直接把 `cases["cases"][7]` 的 `mutations[0]` 写入已装配宿主后调 `.atlas/validators/validate_task_card.py` CLI 断言 `exit 1` 且错误码含 `card_acceptance_missing` 与 `card_untracked`，标明单 case 直调实证）——落刀采用 `run.py --host <已跑通的 H1/H3 装配仓根> --only validate_task_card --json` 并贴 JSON 中 `target_status`/`hit`/`verdict` 字段。
- [x] **installer golden（A-M5 / B-M1 修正：基线欠账与本批增量分离为三笔提交链中的独立提交，作者已亲测核实全部数字）**：
  - **作者亲测基线事实（2026-12-29 在干净 `git archive f0dd0e7` 副本 `/tmp/atlas-golden-base` 实测）**：
    - `origin/main`（`f0dd0e7`）上仓内已提交 golden **本来就是红的**：`harness.py --check --installer install.py` **exit 1**，`fresh` / `update` / `guard-dirty` / `guard-untracked` **4 个场景 FAIL**，`dry-run-fresh` / `ablation-active` / `invalid-config` / `missing-layout` 4 个 PASS。欠账来源：最后录 golden 的提交是 `4130c4b`，其后已合入 `origin/main` 的 `54a2d25`（#150/#151）改了大量装配载荷未重录 golden（`test_installer_golden.py` 只测纯函数不跑场景，故 CI 未报）。
    - 干净 `f0dd0e7` 重录（`--record --installer install.py`）与 HEAD 已提交 golden 相比：恰上述 4 个 JSON 变化，每个 `tree.files` 差 **32 个键**（其中 **29 个纯非本批欠账键**、**3 个** `shared/gates.md` 根副本 / `.atlas/shared/gates.md` / `.atlas/MANIFEST.json` 同时也会被本批改动）；`guard-untracked` 另有 `runs` diff（`runs[0].output` 里 `本副本（fixture-stamp）与当前源包（<16hex>）不一致——覆盖自负。` 的 16 位包摘要串）；`dry-run-fresh` 与其余 3 个 JSON **0 变化**。
    - 叠加本批 `validate_task_card.py`（+`.atlas/` 与根目录共 2 键）后的总差异 = **34 个 `tree.files` 键**（29 纯欠账 + 5 本批相关）+ 同一条 `guard-untracked` `runs` 摘要行。本批纯增量（相对干净 `f0dd0e7` 重录结果）= **4 个 JSON、各恰 5 个 `tree.files` 键**：`.atlas/MANIFEST.json`、`.atlas/shared/gates.md`、`.atlas/validators/validate_task_card.py`、`shared/gates.md`、`validators/validate_task_card.py`；`guard-untracked` 另有 1 行 `runs` 包摘要 hex 变化（`pkg_digest.ASSEMBLY_COVER_DIRS` 含 `shared`/`validators`，而 `harness.py:125-137` `normalize_text` 只归一 `装配版本戳`、未归一 `当前源包` hex——属 golden 归一化器已知盲区，非安装器逻辑行为回归，提交说明里如实注明该行差异）。
    - `harness.py` `--record` / `--check` **不依赖源仓 HEAD commit sha**（B 实测改 HEAD 后 `--check` 仍 8/8 PASS）；两批/多批提交**无 HEAD 自指**。
  - **录制参数铁律（错一个参数就会污染全部 8 个 JSON）**：
    - 解释器必须是**持久 `venv` 内 basename 恰为 `python`** 的 Python 3.12（系统 `python3` 是 3.9.6 会被拒；裸 `uv run --python 3.12 python3` 实测可能落到 `/usr/bin/python3` 3.9.6；而 `uv` 缓存里的解释器名是 `python3` 会把 `installer` 写成 `["python3", ...]` 而非基线的 `["python", "<PKG>/install.py"]`）。统一用本批已建好验证过的 `/tmp/atlas-py312-venv/bin/python`（实测 `sys.executable` 名 = `python`、版本 `3.12.16`）；
    - **必须带 `--installer install.py`**（默认不传会解析成 `bash install.sh`，把 8 个 JSON 的 `installer` 与 `runs` 行为面全改掉，且 `install.sh` 在消毒 PATH 下 `ATLAS_PYTHON` 指向失败）。
  - **提交序列（G2 基线欠账分离方案，默认推荐；同步列入维护者拍板确认项）**：
    1. **commit A（独立基线欠账清偿提交，`chore(installer-golden)`，在落刀功能代码前先做）**：把已从干净 `f0dd0e7` 归档副本录好并核验过的 `/tmp/atlas-golden-recorded/{fresh,update,guard-dirty,guard-untracked}.json`（4 个文件）复制到 worktree 对应目录，提交前核对 `git diff --stat` **只动这 4 个 JSON**、`installer` 字段保持 `["python", "<PKG>/install.py"]`、`dry-run-fresh` 未动，提交说明写明「清偿 `54a2d25` 等合入后未重录的 29 个纯欠账键 + 3 个重叠键 + 包摘要行，与 issue #156 功能改动无关」。提交后在此 worktree 跑 `/tmp/atlas-py312-venv/bin/python proposals/RFC-20261103-04-installer-golden/harness.py --check --installer install.py` ⇒ **必须 8/8 PASS、exit 0**（证明基线已先清干净，绿锚成立）。
    2. **commit B（本批功能提交，`fix(task-card)`）**：落 §3 第一批 12 文件闭集。提交后确认工作树无未提交载荷改动。
    3. **commit C（本批增量 golden 提交，`test(installer-golden)`）**：按 skill §4 建 commit B 的临时干净 worktree（`git worktree add --detach /tmp/atlas-156-golden-c <commitB_sha>`），在其中用 `/tmp/atlas-py312-venv/bin/python proposals/RFC-20261103-04-installer-golden/harness.py --record --installer install.py` 录制，把变化的 **4 个 JSON**（`fresh`/`update`/`guard-dirty`/`guard-untracked`）拷回 `/tmp/atlas-issue-156-wt`，确认拷回后执行 `git worktree remove --force /tmp/atlas-156-golden-c`（录制后临时 worktree 内 4 个 JSON 为未提交脏状态，不带 `--force` 实测 git 报 `rc=128` 拒绝删除）。**逐键 diff commit A vs commit C 的审核判据**：4 个 JSON 每个的 `tree.files` 差异键集合**严格等于上述 5 个键**（多 1 个或少 1 个立即停下查因，绝不放行）；`guard-untracked` 的 `runs` diff **严格只有 1 行**且 diff 文本仅 `当前源包（16hex）` 内 hex 变化（用正则替换 hex 后两版 `runs` 对象深度相等才放行）；其余 4 个 JSON 零变化。核验通过后只 `git add` 这 4 个 JSON 提交 commit C，随即在主 worktree 跑 `harness.py --check --installer install.py` ⇒ **8/8 PASS、exit 0**。
    4. **commit D（QUEUE 核销账本提交）**：见 §3 账本第 2 点，只含 `duty-review/QUEUE.md`（非载荷文件，提交后再跑一次 `--check` 仍 8/8 PASS）。
    5. **commit E（RFC §7 落刀记录回填，`docs(rfc)`）**：在 commit D 完成、fresh-context 独立代码审查（含 H1–H3/R1–R3 重放）与步骤 13 全部跑完后，一次性回填 RFC §7 的 commit A/B/C/D 全部 sha 与各收口实测输出，**只 `git add` RFC 一个文件**单独提交 commit E（不写进 D 以免 D 自指自己的 sha、不 amend B/C/D，符合「RFC 状态/落刀记录回填放单独后一笔提交」纪律；§7 不预写 E 自身 sha，E 的 sha 在最终 issue 回执给出）。commit E 只改非载荷 `proposals/` 文件，提交后跑 `harness.py --check --installer install.py` 仍 8/8 PASS，确认 `git status --short` 本批零残留。
  - 若维护者在拍板时另选「把基线欠账并入本批 golden 一次重录」（单 golden 提交，diff 为 4 文件各 34 键 + `guard-untracked` 1 行），则须按维护者拍板在提交说明逐段列明「29 键基线欠账归因清单」与「5 键本批增量」，并在 RFC §4 回填两套对比（commit B vs commit C 的纯增量仍核 5 键）。本批不碰并行会话工作树 ⇒ 任何「并行 WIP 烤入 golden」在本隔离 worktree 结构上不可能发生（并行 WIP 物理上在另一个目录的未提交文件里）。
- [x] **慢车道准入 `atlas eval host` Tier A（B-M5 修正：给全参数、判绿用 `gate`、全 `/tmp` 隔离宿主与 harness 克隆、不自降「须附」）**：
  - `proposals/README.md:58` 要求涉及校验的慢车道改动「**须附** `atlas eval host` Tier A 装配绿灯」，本批**按计划实跑，不把 SKIP 当达标**。
  - **隔离与真实参数**（已读 `scripts/atlas_eval.py:91-115,165-193,731-840,1023-1065` 核实）：
    - `host` 会对 `harness_root` 与 `host_root` 执行 `git worktree prune` 并在 `host_root` 临时建/删 `host-base`/`host-cand` worktree（`:750-778,802`）⇒ 为保护维护者真实工作树与并行会话，**两个根都复制/克隆到 `/tmp` 专用仓**：
      - `harness_root` = 在 commit B 后从 `/tmp/atlas-issue-156-wt` 本地 `git clone` 到 `/tmp/atlas-156-eval-harness` 的干净 git 仓（含 `install.py` 与 `.git`，`:733` 前置满足）；
      - `host_root` = 从 `/Users/sunwenzhe/Desktop/atlas-playground` 本地 `git clone --no-local`（或普通 `git clone`）到 `/tmp/atlas-156-eval-host` 的独立仓，`git rev-parse HEAD` 记为 `<host_ref>`（不用维护者正在使用的目录）。
    - 候选 harness 用 commit B 提交号 `<commitB_sha>`（或 `--harness-cand WORKTREE` 配干净 `/tmp` harness 克隆工作树——落刀用提交号 `<commitB_sha>` 更确定；注意 `:747` 若 base 与 cand 同 commit 会拒空跑，本批 base `f0dd0e7` ≠ commit B sha，且 `:766` M257 装配摘要因改了 `validators/`/`shared/gates.md` 必不同，不会触发空跑拒绝）。
    - **`host_root` 克隆硬前置（B 复评实测）**：`_assemble_host`（`atlas_eval.py:558-578`）内部跑 `install.py --target <host_wt> --update --force`，`install.py` 对未装配 `.atlas/` 的目标拒绝 `--update` 并 exit 1 ⇒ 宿主克隆源必须**在基线提交里已含已提交的 `.atlas/`**。维护者自养宿主 `/Users/sunwenzhe/Desktop/atlas-playground`（`HEAD = fe6973da0c8f39ae1f2fdbee9d6621856527af2d`，工作树干净）满足；从其 `--no-local` 克隆到 `/tmp/atlas-156-eval-host` 后用 `git rev-parse HEAD` 取 `<host_ref>`。
    - **harness 克隆可达性前置核验**：在 commit B 落盘后执行 `git clone --no-local /tmp/atlas-issue-156-wt /tmp/atlas-156-eval-harness`，随后先跑两条 `git -C /tmp/atlas-156-eval-harness rev-parse --verify <commitB_sha>^{commit}` 与 `... rev-parse --verify f0dd0e73719729295054a1a05a4192a10b08ce0f^{commit}`（退出码均为 0 才继续；缺对象则 `git -C ... fetch /tmp/atlas-issue-156-wt fix/issue-156-task-card-pointer` 补齐）。全程不 rebase/reset 改写 commit B。
    - **case 注册表与 `gate_command`**（两路复评均已在 `/tmp` 真跑通至 `gate` PASS；写符合 `load_registry` 的 `/tmp/atlas-156-eval/cases.json`，`schema_version: 1`；`ID_RE = ^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$`，下面两个 id 实测合法）：
      - **`gate_command` 非空且产出 `PASS` 行**（`measure_gate:291-325` 在 `cwd=宿主臂目录` 用 `split_command`+`shell=False` 跑，统计 stdout 每行首 token ∈ `{ok, PASS}` 的行数；全 0 才会退化为 `None` 并跳防跌判据）：`gate_command` 写 `"/tmp/atlas-py312-venv/bin/python /tmp/atlas-156-eval/gate_lines.py"`。脚本先存 `host = Path.cwd()` 再 `tempfile.mkdtemp()` 在 `/tmp` 建临时探针（子进程用 `sys.executable` 调 `host / ".atlas" / "validators" / "validate_task_card.py"`，跑完 `finally` 清理，不在宿主 cwd 落文件）：探针 ① 本地无 `solution.md` 合法卡断言 `rc==0`（修复后目标行为），通过则 `print("PASS local-card")`；探针 ② 跨仓 `meta.solution` 卡缺指针断言 `rc==1` 且含 `card_pointer_missing`，通过则 `print("PASS cross-pointer")`。⇒ base 臂只过探针 ②（`base=1`）、cand 臂两探针都过（`candidate=2`），`gate_green = {'base': 1, 'candidate': 2, 'warn': None}`（A 复评已实测得到此精确值，无 WARN，防跌判据激活）。
      - `eval-156-local-card`（预期 `fail → pass`）：`anchor` = `".atlas/validators/validate_task_card.py#card_pointer_missing"`；`command` = `"/tmp/atlas-py312-venv/bin/python /tmp/atlas-156-eval/smoke_156.py local"`（用绝对 3.12 venv 解释器避免 PATH 落到 3.9.6）。脚本固定断言**统一的修复后目标行为**（本地无指针合法卡 `validate_task_card.py` exit 0），故 base 臂断言失败 exit 1（`base_status="fail"`）、cand 臂 exit 0（`candidate_status="pass"`）——**绝不按各臂自身期望分别断言**（那样会变 `pass2pass`）。脚本内部子进程用 `sys.executable`、临时目录建在 `/tmp` 并 `finally` 清理。
      - `eval-156-cross-repo-pointer`（守恒 `pass → pass`）：`anchor` 同上；`command` = `"/tmp/atlas-py312-venv/bin/python /tmp/atlas-156-eval/smoke_156.py cross"`，固定断言跨仓卡缺指针 `exit 1` 且含 `card_pointer_missing`（两版目标行为一致 ⇒ 两臂均 exit 0）。
    - **完整执行命令序列**（Python 统一用 `/tmp/atlas-py312-venv/bin/python`，cwd = `/tmp/atlas-156-eval-harness`）：
      ```bash
      /tmp/atlas-py312-venv/bin/python scripts/atlas_eval.py host \
        --cases /tmp/atlas-156-eval/cases.json \
        --harness-base f0dd0e73719729295054a1a05a4192a10b08ce0f \
        --harness-root /tmp/atlas-156-eval-harness \
        --harness-cand <commitB_sha> \
        --host-root /tmp/atlas-156-eval-host \
        --host-ref <host_sha> \
        --worktree-root /tmp/atlas-156-eval/wt \
        --out /tmp/atlas-156-eval/out
      /tmp/atlas-py312-venv/bin/python scripts/atlas_eval.py gate \
        --ledger /tmp/atlas-156-eval/out/ledger.json \
        --out /tmp/atlas-156-eval/gate-result.json
      ```
    - **判绿铁律**：`cmd_host` 结尾 `:840` **恒 `return 0`**，所以 `host` 退出码 0 **绝不代表绿灯**。Tier A 绿灯判据 = 第二条 `gate` **退出码 == 0**，且 stdout 首行匹配 `re.search(r"atlas eval gate\s+PASS\b", stdout)`（真实 stdout 字面是 `atlas eval gate   PASS   cases 2 ...`，**不含** `status PASS` 字样；`"status": "PASS"` 在上条命令 `--out` 写出的 `gate-result.json` 里，可用其复核 `status == "PASS"`；`--out` 显式传绝对路径避免相对 `ledger["root"]` 解析），输出计数 `regressions 0 / anchor_missing 0 / new_red 0`。同时核对 `/tmp/atlas-156-eval/out/ledger.json`：case 条目无 `"fail→pass"` 字面值字段，须读各 case 的 `base_status` / `candidate_status`——`eval-156-local-card` 满足 `base_status == "fail"` 且 `candidate_status == "pass"`、`eval-156-cross-repo-pointer` 满足 `base_status == candidate_status == "pass"`，且 `summary["fail2pass"] == 1`、`summary["pass2pass"] == 1`、`gate_green` 为 `{'base': 1, 'candidate': 2, 'warn': None}`。原始输出贴进 RFC §7 与 issue 回执。
  - 若环境前置导致 `host`/`gate` 确实无法跑出 PASS，属 `proposals/README.md:58`「须附」项**未满足**，必须停下如实报告原始报错并请维护者显式拍板豁免（留原话），不得自行以「尝试/SKIP」宣布慢车道准入完成。
- [x] **步骤 3 风险定档与人工确认**：改动触及 `shared/gates.md` ⇒ 命中 `closeout.md` 步骤 3「永远人工路径」第 5 条（`shared/*.md`）与「高风险（流水线核心规则变更）」；单人维护团队降级路径 = 1 位人工确认 + ≥1 位 fresh-context 独立代码审查者复核（落刀 commit B 后、commit C 前派只读子代理审 `git diff` 代码与测试，并复跑留出集——见 §4.5）。可逆性：**可一步 revert**（`git revert` 纯校验判据改动、无数据迁移、不改写任何用户产物）。落刀批粘贴 `git diff --name-only` 与 `python3 scripts/closeout_derive.py --diff-base origin/main` **原始命令输出**（非函数自造），按 B-m3 实测预期派生步骤 = **`[1, 2, 3, 5, 7, 13]`**：
  - 步骤 13 清账：`python3 scripts/atlas_defer.py report` 与 `python3 scripts/atlas_defer.py list --open`（`到期 > 0` 不得宣称收口完成；当前基线实测 `总计 28｜open 10｜到期 0｜临期 0`，落刀复跑记录实际输出）。
  - 步骤 4 A 档（缺陷修复 7 检查点，语义触发不自动派生，收口记录逐条一句留痕）：① 复现路径（§1.4 装配态命令）② Red First 红测试日志（4 条改前 `AssertionError`）③ 最小 diff（只改 1 个校验器函数分支 + docstring + `gates.md` 1 行）④ 边界核对（空 `meta`/`task.json` 缺/坏 JSON/非 UTF-8/`meta.solution` 非字符串真值/符号链接）⑤ 状态转换完整（不改任务状态机、不动 `finish`/`archive`）⑥ 回归范围（上下游 35 存量 `test_task_card` 全绿、`test_task_acceptance_backfill` / `test_solution_requirement_create` / `solution_task` / 消融 `cases["cases"][7]` 核对）⑦ 闭环证据（红转绿日志 + M 四段 + 独立留出重放 + 装配态实测锚）。
  - 步骤 1 含「宣称 sweep」（因新增 `DESIGN.md` §12 决策行触发 `closeout.md:21`）：全仓 grep `card_pointer_missing` 与 `solution.md 指针`，逐命中判「现行契约宣称 or 历史锚」，确认现行宣称仅 `gates.md:80` 与 `validate_task_card.py` docstring（均已同步），历史提案/changelog/D 行不改，并记录「本批收窄误报 FAIL、不撤回对外能力宣称，故 `VETO_WORDS` 不新增词」的 grep 证据。

---

## 4.5 留出验证 / 加强回归与 D156 触发核对

### D156 触发核对结论：**不适用（不触发）**（按 `proposals/TEMPLATE.md:91` 原生格式书写；已经 A、B 两路 r2 复评一致专项裁决认可）

核对依据只引 Phase 1 正式触发面 `(a)/(b)`（`shared/gates.md:142`、`duty-review/README.md:35`、`shared/closeout.md:91`、`shared/independent-review.md:189`、`proposals/README.md:47`），**不拿「一次性 bug 修复」当单独豁免理由**；实质核对结果 `(a)` 与 `(b)` 均不命中：

- **(a) 不命中**：
  - RFC §1 未引用 `bugs.md` 任何 `同根归纳` 作引子族锚（引子锚是 D232/D233 后的建卡分工事实与 #156 复现）；
  - 无「同一根因子族在实现/运行中 ≥3 次独立审查重复复发 finding」（`RFC-20261026-03:19` 口径）：r1 双评出现的重复 Major 全部是**针对本提案文稿/流程规格的审查意见**（M 钉声明格式、留出判据字符串、golden 参数、D154 尾缀写法），不是同一流水线弱点在运行中的复发。
- **(b) 不命中（逐段同根子族路径族映射，与段当前活跃度无关——段级锚 = `- 同根归纳` 行，`RFC-20261026-03:20` 明写段活跃度 ≠ 子族复发）**：
  `bugs.md` 现存含 `- 同根归纳` 的段共 5 个，逐一映射其子族根因路径族与本批 diff 文件（`validators/validate_task_card.py`、`shared/gates.md`、`tests/test_task_card.py`、`docs/map/gates.md`、`tests/platform_skips.json`、`tests/fixtures/platform_collected/common.json`、`CHANGELOG.md`、`DESIGN.md` 等）：

  | `bugs.md` 段 | 同根归纳锚（行） | 该子族对应路径族 | 是否覆盖本批 diff（映射/误报判定） |
  |---|---|---|---|
  | `structure 事实抽取` | `:9-10`（形态缺口骗过既有闸 / 测试替身掩盖真实形态） | `adapters/`、结构事实抽取与 `refresh_structure` / 结构事实区渲染 | 否（本批不触适配器与结构环） |
  | `E2E（契约用例 / 生成器 / 校验器）` | `:16-19`（契约字段/守卫面与生成器不同步；节拍/默认值判据等） | `rings/e2e/`、`gen_e2e_scripts.py`、`validate_e2e_*`、E2E 执行器 | 否（`validate_task_card.py` 是任务卡 AC/Confirmed 门，非 E2E 校验器） |
  | `执行层回收` | `:30`（裸 `subprocess.run(timeout=)` 孤儿孙进程） | `proc_group`、子进程生命周期/超时回收调用点 | 否（本批零子进程改动） |
  | `安装与装配` | `:37`（装配态残留物与守卫语义未分层 / 发版口径族） | `install.sh`、`install.py`、`adopt` 守卫、发版脚本 | 否（本批不改安装器/守卫/发版；`gates.md` 只是任务卡门登记行判据文案同步） |
  | `自感知上报（§15 缺陷族）` | `:46`（判据可被形态/措辞/配置满足——**门假绿**「看着绿、东西用不了」，首批与复见案已全部出库） | 门假绿 / 可执行性判据形态被满足的校验器子族（比对锚 = `gates.md` 2.5 可执行性判据） | **跨段误报**：仅因 issue 来源走 §15 通道可能被字面误映射到此段；其子族根因是「门假绿」，而本病是「门假红（判据未随 D232/D233 收窄误咬合规产物）」，根因方向相反、非同根子族，且该批案已出库（`RFC-03:116` 已出库/归档族不追溯，重开走 DR1） |

  落刀时仍严格按 `shared/closeout.md:91` 粘贴 `git diff --name-only` 与 `python3 scripts/closeout_derive.py --diff-base origin/main` 的**命令 + 原始输出**（以及上表映射与误报判定）供 fresh-context 独立代码审查者自行重跑复核（`closeout_derive.py` 只解析 `closeout.md` 触发表给出步骤与前缀提示，不含内置 DR4 子族路径族表，上表为人工同根映射、如实标注）。本批属单点契约对齐、不声称消除在库子族（与 `RFC-03:21,102` 及 `DESIGN.md:621` D156 被否「每份 RFC 强制留出（一次性修复无族可闭，过宽）」精神一致），但最终判定锚定在上述正式 (a)/(b) 均不命中。
- **对应账本处置（两路复评认可合规）**：D156 不适用（不触发），且非「子族仍在 `bugs.md` 工作库中」⇒ 按 `RFC-20261026-03:115-117` 与 `duty-review/README.md:64`：**三态结论按模板写「不适用（不触发）」、不填 `闭族/未闭族/单案修复` 三标签**（避免把预期通过的验证错标成「未闭族 = 留出失败」或伪造「确无可行留出集」）；不写 `bugs.md`（含不写指针行）；不在 QUEUE 观察室挂 D156 行。若落刀后的独立代码审查者或维护者裁定应改判触发，本批 H1–H3/R1–R3 实跑数据已齐，按届时裁定归属如实补齐对应三态与账本行。
- **加强回归验证承诺（虽非 D156 触发，仍完整执行、独立重放、现在做完）**：H1–H3 与 R1–R3 全部在落刀批实跑 pre-fix 与 post-fix，并由落刀后派的 **fresh-context 独立代码审查子代理当场独立重放**（不引作者自报数字，审查者自己跑命令、自己粘贴原始 stdout/stderr 到复核记录），同时满足 D131 步骤 4 A 档第 7 检查点的闭环证据要求。

### 加强回归集（H1–H3）与反面包（R1–R3）精确规格（已按 A-M2 / B-M2 / B-m4 / B-M6 实测修正）

公共夹具要求（全部在 `/tmp/atlas-issue-156-holdout/` 下新建独立目录，用 `.atlas/scripts/...` 真实装配副本 CLI）：
1. 用 `bash <worktree>/install.sh --target <dir> --force` 真实装配；
2. **先写 `.gitignore` 再初始提交**（B-M2 实证：`install.sh` 在此路径不生成 `.gitignore`，不忽略运行目录会让 `worktree init` 产生的未跟踪 `.atlas/runs/continuations/locks/write.lock` 在 worktree `git add -A` 后被提交进分支，导致 merge 阶段报 `untracked working tree files would be overwritten` 直接 abort、根本走不到合并后快检）——`.gitignore` 至少含 `.atlas/runs/`、`.adapter-out/`、`__pycache__/`、`*.pyc`；
3. **主干基线配到 `atlas_check --fast` 真零 FAIL**（`--json` `rows` 中无任何 `status == "FAIL"` 且进程 `rc == 0`，A/B 均已实测最小可达）：把 `product/stack-profile.yaml` 的 5 处占位改成合法值（产品名 `demo`、app 名 `web`、`path` `.`、`kind` `frontend`、`role` `landing`——落刀按 `validate_stack_profile` 报错逐项核对到零 FAIL），并写合法的 `product/facts/facts.md` 与 `product/facts/home-facts.md`（frontmatter `prd_schema: 2`、非空 AC 表含 `AC-HOME-001`，且**全仓 facts 均不含 `AC-HOME-987`**；落刀先跑 `--fast` 确认 `validate_facts` 也是 ok 而非 FAIL）。

各样本定义与判据：
- **H1（活跃本地卡，`plan` 直出）**：`requirement` 建落点（`--slug req-one --text "- 实现 AC-HOME-001"`）→ 把 `requirement.md` 行首 `**状态**：候选` 改为 `**状态**：已确认` → `plan --unit 01-demo --requirement req-one` → 卡目录确认无 `solution.md` → 把 `prd.md` 的 `pending | N/A` 替换为 `verified | product/facts/home-facts.md`（或 `verified | product/facts/facts.md`，指针非空合法）→ `git add -A && git commit` → 跑 `python3 .atlas/scripts/atlas_check.py --root . --fast --json` 与 `python3 .atlas/validators/validate_task_card.py --root .`：
  - **pre-fix 判据**：`validate_task_card` 行 `status == "FAIL"`、`detail` 含 `card_pointer_missing`，单跑校验器 `rc == 1`；
  - **post-fix 判据**：`validate_task_card` 行 **`status == "ok"`**（不是 `"PASS"`！）且单跑校验器 `rc == 0`（stdout `0 error(s)`），同时主干 `atlas_check --fast` 整体 `rc == 0`。
- **H2（归档本地卡）**：H1 post/pre 对应仓内把 `01-demo` 用 `git mv .atlas/tasks/01-demo .atlas/tasks/archive/<当月YYYY-MM>/01-demo`（先 `mkdir -p` 月份目录）迁入归档并 commit（全程无 `solution.md`）→ 单跑 `.atlas/validators/validate_task_card.py --root .`：
  - **pre-fix**：`rc == 1` 且含 `.atlas/tasks/archive/<YYYY-MM>/01-demo/solution.md` 的 `card_pointer_missing`；
  - **post-fix**：`rc == 0`、0 error。注明此处用 `git mv` 归档构造扫描路径（与 `finish` 的 `shutil.move` 在 `validate_task_card` 扫描面上等价——门只看路径形态与 `git ls-files`）；另由 H3 的真实 `worktree` 链路补足端到端覆盖。
- **H3（`worktree init` → worktree 内 `plan` 新卡 → `worktree merge` 合并后快检，复刻 issue 连锁后果 (2) 原现场）**：在已配到 `atlas_check --fast` 零 FAIL 的主干上 `worktree init --name b`（或 `--path` 指定 `/tmp` 下路径，以 `--help` 为准）→ 在 worktree 内 `requirement` 建 `req-two`（置 `已确认`）→ `plan --unit 02-new --requirement req-two` → 补 `verified` 证据 → `git add -A && git commit`（`.gitignore` 已挡住 `.atlas/runs/`，断言 `git ls-files` 不含 `.atlas/runs`）→ 主干执行 `python3 .atlas/scripts/atlas_workflow.py worktree merge --name b`（文本模式；若需 JSON 对照另跑 `--json`，但判据只用下述不含 `revert_hint` 的稳定字段）：
  - **pre-fix**：合并本身发生（stdout 含 `已合并`），`rc == 1`，stdout 含 `合并后快检：FAIL`、`card_pointer_missing` 与 `撤销本次合并：git revert`（主干未前进时为快进区间 revert，前进时为 `-m 1`，两种都符合预期）；
  - **post-fix**：合并发生，`rc == 0`，stdout 含 `合并后快检：ok`，且**不含** `card_pointer_missing`、**不含** `撤销本次合并`、**不含** `git revert`（**不断言** `revert_hint` 标识符——文本模式恒不含会假绿、JSON 模式恒有键会假红）。若主干在 merge 前未前进属快进合并，同样接受并在记录注明。
- **反面包 R1 / R2 / R3（每条各自在独立子仓/独立 `.atlas/tasks` 里单独跑 CLI，防同场别的卡把总 exit 1 撑红掩盖本卡失效；每条断言该卡 CLI `rc == 1` 且错误码集合精确等于下表「本版」的期望集合——pre 与 post 的期望集合分开写，A 复评 R2-M1 实测修正：pre-fix 对所有缺 `solution.md` 卡都额外报 `card_pointer_missing`，不能在 pre 下要求精确单码）**：

  | 样本 | 夹具要点 | pre-fix 精确 `set(codes)` | post-fix 精确 `set(codes)` |
  |---|---|---|---|
  | **R1**（跨仓缺指针守恒） | `task.json` `meta={"solution":"s1","requirement":"R1","member":"web"}` 非空、无 `solution.md`、`prd.md` 写已定义 `AC-HOME-001` + 合法 Confirmed 已 `git add` | `{"card_pointer_missing"}` | `{"card_pointer_missing"}` |
  | **R2**（杜撰域级 AC 仍拒） | 本地卡（无 `meta.solution`）无 `solution.md`，`atlas-acceptance: AC-HOME-987`（前置断言 `AC-HOME-987` 不在 facts 定义集、不碰 `PRD_DEMO` 的 `AC-HOME-999`）+ 合法 Confirmed 已 `git add` | `{"card_acceptance_absent", "card_pointer_missing"}` | `{"card_acceptance_absent"}` |
  | **R3**（方案层 AC 无右集仍拒） | 本地卡无 `solution.md`，`atlas-acceptance: AC-SOLUTION-001` + 合法 Confirmed 已 `git add` | `{"card_acceptance_out_of_scope", "card_pointer_missing"}` | `{"card_acceptance_out_of_scope"}` |

  说明：R2/R3 在 post-fix 下转为精确单码，是因为 pre 多出的那一条恰好就是本批删除的目标误报 `card_pointer_missing`——反面包的守恒核心是 **`card_acceptance_absent` / `card_acceptance_out_of_scope` 两版都不丢且各自 `rc==1`**（pre 多出的 `card_pointer_missing` 属被消除误报，不削弱反面包含义）。

### 关于 D156「留出独立性三条」的诚实自核（B-M6 修正，供独立审查者判断参考）

- **不再冒称 H1/H2 在判据输入层面「结构不可达」**：B 路实测证明，既有 `_domain_repo` 夹具只 `unlink` `solution.md`（连 `task.json` 都不用加）就能让 `validate_task_card` 得到 pre `['card_pointer_missing']` → post `[]`——因为 `_is_cross_repo_card` 对缺 `task.json` 的卡返回 False。单就门函数输入向量而言，H1/H2 与该夹具变体等价，按 D156 ③ 严格字面属于「输入同构 + 调用通道/文件集差异」。r1 用「`new_repo` 无 `task.json`」论证不可达已被证伪，特此更正撤回该论据。
- **H3 的真实增量在外层跨进程封装链**：`worktree init`（含 `_copy_worktree_assembly`）→ 分支提交与 git 索引状态 → `git merge` → `post_merge_check.run_check` 子进程跑装配副本 `atlas_check.py --fast --json` → `EXIT_GATE_FAIL` 与 `revert_hint` 文本渲染（`撤销本次合并：git revert …`），这条外层链在 `tests/test_task_card.py` 中**零覆盖**（grep `worktree merge` / `post_merge_check` 零命中）。它与本批判据叠加后会产生端到端可观测差异（pre 合并后给用户错误的 `git revert` 建议，post 正确放行 `合并后快检：ok`）。
- **M-a 与 pre-fix 的关系不夸大**：M-a（恒 True）在判据效果上等价于退回 `origin/main` 基线分支，「M-a 下存量 35 测试全绿而新测试红」证明的是「新豁免分支没有顺带改坏旧判据、红确由新分支引起」，不把它包装成比 pre-fix 红更强的独立增量证据。
- 以上如实呈现，不自行宣称 D156 `闭族`；H1–H3 + R1–R3 作为本批**加强端到端回归证据**由独立审查者当场重放确认结果真伪。

### 残留风险（如实登记，交维护者拍板知悉）

1. **跨仓 `meta.solution` 篡改/损坏敞口**（A-M3 实测口径）：若跨仓卡 `solution.md` 被删且 `task.json` 的 `meta.solution` 同时被删空（或 `task.json` 损坏/非 UTF-8 不可解析），成员侧 `validate_task_card` 在本批收窄后不再报 `card_pointer_missing`；此时父仓 `find_task` 因缺 `meta.solution` 匹配不到卡，`solution check` 只报 `task_missing` WARN（默认与 `--strict` 均 exit 0，且不进 `atlas_check`），backfill 仅 WARN 跳过 `rc=0`，封条不查 `solution.md` 且 `solution` 键缺席默认放行归属——即**成员侧指针文件存在性在这一复合场景下无自动门兜底**。仍守住的门：方案层 `AC-SOLUTION-*` 无右集仍报 `card_acceptance_out_of_scope`，杜撰域级 AC 仍报 `card_acceptance_absent`，`prd.md` 未跟踪仍报 `card_untracked`。维护者拍板选项中含「维持单键 `meta.solution`（接受此敞口）」与「加固为三键任一非空即算跨仓（收窄敞口到只剩三键全删/文件损坏）」两选，默认推荐前者（与 `requirement_card_gate` 同源最小 diff），由维护者拍定。
2. **未收口 pilot F4 另外两类**：骨架 `none` 缺三字段、`Confirmed` 初始 `pending` 仍会在 `plan` 后未补证据时使 `atlas_check` 红——属证据门既定语义，issue 回执中明确写出，避免误以为所有 `plan` 即刻全绿。
3. **golden 归一化盲区（非本批引入）**：`guard-untracked` 的 `runs[0]` 输出含未归一化的 `当前源包（16hex）` 包摘要，任何改 `shared/`、`validators/` 的批次重录 golden 都会在 `guard-untracked` 产生 1 行 `runs` diff（`harness.py` `compare_split` 把它标为 behavior 面，实为摘要字符串未归一）。本批如实单列并在 commit C 审核规则中锁死「仅此一行 hex 变化」，不借机改 `harness.py` 扩大本批 diff（归一化器补归一属另一独立改进，本批明确不做）。

---

## 5. 与既有裁决的关系（不推翻，补 D232/D233 后未对齐的缝隙）

| 既有裁决 / 契约 | 本 RFC 的处置与依据 |
|---|---|
| `RFC-20261111-03`（C 批）与 `shared/gates.md:80` | **部分收窄（DR1 旧行号 + 新证据已备）**：旧行 = `shared/gates.md:80` 第 2/3 列与 `validators/validate_task_card.py:266`；新证据 = ① D232/D233 在 2026-12-22 已把执行层唯一模式改为本地 `requirement_root` 落点卡（`write_task_card` 不写 `solution.md`）、跨仓成员卡 `acs` 改为成员域级 AC，晚于 C 批且未同步改 `card_pointer_missing` 适用面；② 本批与 A/B 两路评审在 `f0dd0e7` 真实装配态独立复现官方链路必红及 `worktree merge` 误给 `git revert` 提示（§1.4）。同批更新 `gates.md:80` 文本防门册与实现脱节。`card_untracked`（git 索引跟踪）与「有指针时右集/`none` 判据」**逐字保留** |
| `DESIGN.md:674` D208（plan 产物应过任务卡门；域级 AC 走 PRD 存在性、方案层投影不变） | **延续并补齐**：D208 修了 AC 词形与域级存在性，漏了 `solution.md` 存在性前置；本批让「域级 AC + 合法 Confirmed + 已跟踪」的本地卡真正过门，方案层 AC 无右集仍拒（守住右集） |
| `DESIGN.md:699` D232（requirement 模式唯一，`write_task_card` 必填 `requirement_root`）与 `DESIGN.md:700` D233（成员 `acs` 取域级成员 AC；`solution.md` 由 `task create` 写新格式） | **对齐，零改动 `_support/` 与建卡入口**：尊重 `write_task_card` 不写 `solution.md` 的事实与 `solution_task` 写跨仓指针的分工；不重启 D233 已否的「本地落点作父 AC 投影」 |
| `RFC-20261222-02:160` 被否项「成员卡 `meta.solution` 豁免」 | **不冲突**：该被否项指豁免 `requirement_root` 落点必填门；本批豁免的是本地卡（`meta.solution` 空）对跨仓指针文件 `solution.md` 的存在性要求，跨仓卡自身的 `requirement_root` 门与 `solution.md` 门双双保留 |
| 并行在飞 `RFC-20261229-01`（#152–#155，未提交）——B-M7 修正 | **代码与 `gates.md:80` 行级解耦；共享生成夹具、地图占位与账本存在合并面，须按协调协议处理（不再宣称「完全解耦」）**：① `tests/platform_skips.json` 的 4 行 `baselines.*.collected`（相邻同块，本批改 3442→3450；`test_platform_skips.py:491-495` 对 `collected == 节点数` 的对账**不设 `ATLAS_TEST_ENV` 每次必跑**，选错数字裸 pytest 也红）与 `tests/fixtures/platform_collected/common.json`：两分支先后合入主干时，后合者解冲突**绝不手选一侧数字**，一律在合并树上重跑 `scripts/sync_artifacts.py` 再跑三件套（含本地 `ATLAS_TEST_ENV=macos`）；② `docs/map/gates.md:64,89` `〔数:变异编号上限〕` 或测试 M 号撞号：按合并树实收最大号顺延重分配 M 号并重跑 `sync_artifacts.py`；`DESIGN.md` D 号若撞号同理顺延重铸；③ `shared/gates.md`：并行批改回推/封口门行、本批改 `:80`，相距超 3 行通常自动合并；若冲突按各自判据句保留并跑 `sync_artifacts.py` 核对行数占位与 `gates.md` 行数锚；④ `duty-review/QUEUE.md`（双方都会写）：冲突时保留双方全部有效新增行、各自归位到对应 `##` 分区（既有历史行原样保留）、不删他人行，合后跑 `python3 scripts/atlas_defer.py report --queue`（`queue_observations` 需带 `--queue` 旗标才输出）与 `pytest tests/test_duty_bug_families.py -q`。 |

---

## 6. 双评合流单（r1 → r2 处置）

- r1 冻结哈希 `69f6407d68e252a0`（A、B 两路评审前后实测一致，r1 原文未被改动）。
- 两路均按 `KICKOFF-requirement-protocol.md` §4.1 先落盘 `## 独立复述` 再读背景材料（留痕在各 REVIEW 文件）。作者对照意图：两路复述与作者意图一致（核心收窄语义、不变量、非目标均复述准确），复述本身不产生 finding。
- 统计与合流：A 路 0 Critical / 5 Major / 5 Minor；B 路 0 Critical / 7 Major / 5 Minor。跨路双命中（取同题合并）4 组 Major（A-M1/B-M3、A-M2/B-M2、A-M5/B-M1、A-M4/B-M4）与 2 组 Minor（A-m1/B-m1、A-m3/B-m2），合并后 Major 8 行、Minor 8 行（覆盖全部 22 条原始 findings）。**22 条全部采纳修订（0 驳回）**，其中涉及基线 golden 欠账分离与 `meta.solution` 残余风险接受的部分列入维护者拍板确认项。

### 6.1 Major 合流处置（12 条原始 → 8 组）

| 合并编号（原始编号） | 双命中 | 处置与 r2 落点 |
|---|---|---|
| M-1（A-M1 / B-M3） | ✓ | 采纳：① 明确 `PIN_DECL_RE` 只收 docstring 首词 `M\d+`、同号多声明判 `dup`，`<num_a>` 只写测试 1 首词、`<num_b>` 只写测试 5 首词，其余测试 docstring 不写 `M` 号，禁用 `M-a`/`M-b` 进 `gates.md`/docstring，helper docstring 以中文开头；② `docs/map/gates.md`（`:64,89` 占位）与 `platform_skips.json`、`common.json` 列入集中文件闭集与 `git add` 清单；③ 注明 `proof()` 是函数 API、须配 `run_with_clean_pycache` 并额外核 `AssertionError` 与精确红集 nodeid | §2.1、§3 代码/文档闭集/测试防线 M 钉段 |
| M-2（A-M2 / B-M2） | ✓ | 采纳：H1 改判 `status == "ok"` + 单跑校验器 `rc=0`；H3 基线必须先配到真零 FAIL（`fails=[]`、`rc=0`），文本判据改为 `rc=0`、含 `合并后快检：ok`、不含 `card_pointer_missing`/`撤销本次合并`/`git revert`，删除恒真或恒假的 `revert_hint` 子断言；H3 前置写明先提交 `.gitignore`（忽略 `.atlas/runs/` 等）防 `write.lock` 致 merge 前 abort，并说明快进区间 revert 与 `-m 1` 两形态均接受 | §1.2、§4.5 公共夹具/H1/H3 |
| M-3（A-M5 / B-M1） | ✓ | 采纳：作者亲测复核确认 `f0dd0e7` 基线 golden 已红（4 场景 FAIL、32 键差含 29 纯欠账键 + 3 重叠键，本批叠加后 34 键；本批纯增量恰 5 个 `tree.files` 键 + `guard-untracked` 1 行包摘要 hex）。修正录制命令用持久 `python` 名 3.12 venv `/tmp/atlas-py312-venv/bin/python` + `--installer install.py`；改用 **commit A 纯基线欠账重录（先证 `--check` 8/8 绿锚）→ commit B 功能 → commit C 本批 5 键纯增量 golden → commit D QUEUE 核销** 的四笔分离序列（G2），并保留维护者拍板确认 | §3 installer golden 段、§3 账本时序 |
| M-4（A-M4 / B-M4） | ✓ | 采纳最小合规法：① 完全不写 `bugs.md`（不写无日期违规行、不写撞冻结 `TODAY` 尾缀行、不加非在库指针行），消除 D154 vs `FROZEN_BASELINE` 两难；② 不再误用 `未闭族`（其定义是「留出失败」）与 `单案修复`（留出有且实跑）标签——按 `RFC-20261026-03:100-102`「一次性 bug 修复 / 非在库子族不触发」判 D156 不触发，加强回归 H1–H3/R1–R3 照常现在实跑并由独立审查者重放；若审查者/维护者判应触发再按裁定补齐；③ QUEUE 只写 `已拍待落刀` 区固定格式工单行（无观察行），append 后按 `README.md:53` 移入 `## 已拍待落刀` 带归位注记、机器状态行唯一留尾；④ 写明 `已落` 核销行含 commit B/C sha，置于 commit C 之后独立 commit D | §3 账本段、§4.5 D156 触发判定 |
| M-5（A-M3 单命中） | — | 采纳（更正取证失真，保留设计并升级拍板知悉）：按 A 实测重写兜底描述——`find_task` 强依赖 `meta.solution` 三键匹配，删 `meta.solution` 后为 `task_missing` WARN（`solution check` WARN exit 0 且不进 `atlas_check`）、backfill `rc=0` WARN 跳过、封条不查 `solution.md` 且缺键默认放行；明确「删 `solution.md` + 删空 `meta.solution`（或坏 `task.json`）」场景成员侧指针存在性无自动门兜底、仅 `AC-SOLUTION-*` 右集与域级存在性仍守住；列入维护者拍板选项（单键默认 vs 三键加固备选） | §1.3、§2.2 回应①、§2.3、§4.5 残留风险 1 |
| M-6（B-M5 单命中） | — | 采纳：`atlas eval host` 补全必参 `--cases`/`--harness-base`，候选传 `<commitB_sha>`（配专用 `--harness-root` 干净克隆）；判绿改跑 `atlas_eval.py gate --ledger ...` 并以 `gate` 退出码与 `status PASS` 判 Tier A（指出 `host` 恒 `return 0`）；为避让 `worktree prune` 副作用，`harness_root` 与 `host_root` 都用 `/tmp` 专用本地克隆；给出 `anchor`（宿主内 `.atlas/validators/validate_task_card.py#card_pointer_missing`）与 `/tmp` 脚本不污染宿主 worktree 的 case 注册表设计；撤回「自行 SKIP 即满足」表述，跑不通须维护者显式豁免拍板 | §3 慢车道准入段 |
| M-7（B-M6 单命中） | — | 采纳：撤回「`new_repo` 无 `task.json` 故 H1/H2 结构不可达」的错误论据（实测 `_domain_repo` 只删 `POINTER` 即同判据输入翻转）；如实分层说明 H1/H2 判据输入与既有夹具同构、H3 真实增量在外层 `worktree merge`→`post_merge_check` 跨进程封装链；结合 M-4 的「D156 不触发」判定，不冒称 D156 `闭族`，把 H1–H3/R1–R3 作为加强端到端回归证据由 fresh-context 独立代码审查者当场重放 | §4.5 独立性三条自核 |
| M-8（B-M7 单命中） | — | 采纳：§5 改「完全解耦」为「代码与 `gates.md:80` 行级解耦 + 共享面合并协调协议」，写明 `platform_skips.json` `collected`（无 `ATLAS_TEST_ENV` 也校验）与 `common.json` 冲突不选边、合并后重跑 `sync_artifacts.py` 与三件套，M/D 号顺延重铸，`QUEUE.md` 双行保留归位与唯一机器状态行，`atlas_defer.py report` 与账本测试复验 | §5 末行 |

### 6.2 Minor 合流处置（10 条原始 → 8 组）

| 合并编号（原始编号） | 处置与 r2 落点 |
|---|---|
| m-1（A-m1 / B-m1） | 采纳：更正全部行号——`write_task_card` `:2140-2247`、写盘点 `:2242/:2243/:2244-2245/:2246`、`requirement_root` `:2183/:2217`、`requirement_pointer_text` `:1886-1904`、`meta.get("solution")` `workflow_plan.py:1838`（`:1837` 取 meta）与 `atlas_workflow.py:966`（`:965` 取 meta）、本地 `plan` 调用点 `atlas_workflow.py:573`；`DESIGN.md` 插入点精确写为紧插原 `:707` D239 行之后、`:708` 空行之前（`:709` 是 `---`），并注明不引未知 `〔数:〕` 键与非存在契约路径。其余行号（`:500-501`、validator `:265-274` 等）经 B 复核吻合保留 |
| m-2（A-m2 单命中） | 采纳：`_is_cross_repo_card` 捕获 `(OSError, UnicodeError, json.JSONDecodeError)`，非 UTF-8 字节不再抛 `UnicodeDecodeError` 裸栈（同时保持门 fail-closed 不抛崩） | 
| m-3（A-m3 / B-m2） | 采纳：§3 删去「条件加（1 行）」误导简写，§2.1 与 §3 直接贴精确嵌套 `if` 代码块（内层只包 `errors.append`，`expected=[]` 在外层 `if` 体内，`else` 不动），说明 `and` 直改会误落 `else` 报 `card_untracked`；M-a 预期红集更正为测试 1–4 共 4 个节点红（含钉 3），M-b 为测试 5 单节点红。`gates.md` 文案改准：`none` 三字段缺失码与 `card_none_illegal` 独立关系写清、免查全集写「`meta.solution` 为空或 `task.json` 不可解析」 |
| m-4（A-m4 单命中） | 采纳：§3 测试 3 与 §2.2 证伪条件 3 显式写明「复用测试 1 的合法 Confirmed 表与已 `git add` 单卡夹具，仅替换 `atlas-acceptance` 行」，消除 `confirmed_columns_missing` 干扰精确列表等式 |
| m-5（A-m5 单命中） | 采纳：§1.3 补列 `task_status`（`solution_task.py:901-902,931`）与 `--resume` `pointer_ok`（`:774-778`）两处只读消费点，注明均只作用于 `find_task` 命中的跨仓卡 |
| m-6（B-m3 单命中） | 采纳：收口清单补全派生预期 `[1, 2, 3, 5, 7, 13]`（落刀跑真实 CLI `closeout_derive.py --diff-base` 贴原始输出）、步骤 13 `atlas_defer.py report` / `list --open`、步骤 4 A 档七检查点逐条留痕、步骤 1 宣称 sweep（grep 结论留痕、不新增 `VETO_WORDS`） | §3 步骤 3 段 |
| m-7（B-m4 单命中） | 采纳：R2、测试 8 与证伪条件 4 的未定义 AC 统一改用 `AC-HOME-987`，避开 `PRD_DEMO` 夹具里已定义的 `AC-HOME-999`；留出前置断言 `AC-HOME-987` 不在 facts 定义集；R1/R2/R3 各自独立子环境单卡跑 CLI，断言各自 `rc=1` 且错误码集合等于该版期望集合（pre/post 各自精确表见 §4.5 R2 复评修订，防同场他卡撑红掩盖且避免 pre 单码假败） | §2.2、§3 测试 8、§4.5 R1–R3 |
| m-8（B-m5 单命中） | 采纳：键路径更正为 `cases["cases"][7]`；明确默认 `pytest test_ablation_guard_corpus.py` 只跑清单形状钉（宿主矩阵按登记 `runtime_guard` SKIP），行为实证改用 `run.py --only validate_task_card --json`（在已装配宿主上跑）或单 case mutation 后直调 `validate_task_card.py` CLI 的退出码与错误码实证 | §3 消融语料核对段 |

### 6.3 r2 复评 → 定稿处置（双评正式收敛依据）

- r2 冻结哈希：`c1db8de8e1216ac2`（两路复评开始与结束实测一致）。两路在各自 REVIEW 末尾以 Edit 追加 `## r2 聚焦复评` 小节，r1 原文逐字节保留（A 实测前 68,527 字节 sha256 不变，B 复核前缀完整）。
- **r2 复评结论**：A 路「修后通过」、B 路「修后通过」；两路均给出 r1 findings 闭合核对表确认 **r1 未闭合 = 0/0**，均「**认可 D156 不触发**」，均独立实测确认 golden 32/34/5 算术与四笔链 `A` 后 `--check` 8/8 PASS、commit A→B→C→D 模拟各阶段 `--check` 符合预期，且**各自独立真跑了 `atlas eval host` + `gate` 至 `PASS`、exit 0**（`fail2pass=1`、`pass2pass=1`、两臂 `anchor ok`）。
- **两路对定稿的明确放行承诺**：A 复评写明「改完这几处字面量即收敛，无需再推翻或重开全档设计评审」；B 复评写明「修完这 3 处即可视为通过，无需再开全档复审」。因此本稿按下列清单逐字落实后即为**双评正式收敛定稿**，不再空转一轮只改字面量的评审。

| 来源 | 级别 | 处置（已全部落进本稿上文） |
|---|---|---|
| A R2-M1 | Major | 采纳：§4.5 R1/R2/R3 改为 pre/post 各自精确 `set(codes)` 表格（R1 两版均 `{card_pointer_missing}`；R2 pre `{absent, pointer_missing}`→post `{absent}`；R3 pre `{out_of_scope, pointer_missing}`→post `{out_of_scope}`），同步改 §6.2 m-7 措辞 | 
| A R2-m1 / B r2-m1（双命中） | Minor | 采纳：测试 6 改为 `[e["code"] for e in errors] == ["card_untracked"]` + `any(e["code"]=="card_untracked" and "指针未被 git 跟踪" in e["message"] for e in errors)`，不再在 `code` 列表里找中文消息 |
| A R2-m2 | Minor | 采纳：commit C 删临时 worktree 命令改为 `git worktree remove --force` 并写明拷回后执行 |
| A R2-m3 / B 可选 1（重叠） | Minor / 建议 | 采纳：§4.5 改按 `TEMPLATE.md:91` 写「**不适用（不触发）**」+ 纯 (a)/(b) 正式触发面依据（删掉「一次性 bug 豁免为主因」与「族已静默故非锚」措辞，改列 5 个 `- 同根归纳` 段同根子族路径族逐一映射表与误报排除；引 `DESIGN.md:621` D156 被否项佐证精神但不作触发条款替代；删去误引的 `closeout.md:103`） |
| A R2-m4 | Minor | 采纳：公共夹具第三个 facts 文件统一命名 `product/facts/home-facts.md`，与 H1 证据指针 `verified \| product/facts/home-facts.md` 一致 |
| B r2-m2 | Minor | 采纳：`atlas eval` 判绿改为 `gate` `rc == 0` 且 stdout 匹配 `r"atlas eval gate\s+PASS\b"`（去掉不存在的 `status PASS` 字样），`gate` 加 `--out /tmp/atlas-156-eval/gate-result.json` 供读 JSON `"status": "PASS"`；smoke `local` 明确两臂统一断言修复后目标行为（base `fail`、cand `pass`），ledger 核对 `base_status`/`candidate_status` 与 `summary` 计数；`gate_command` 采用 A 实测通过的 `gate_lines.py`（打印行首 `PASS` 行，`gate_green` 1→2、`warn=None`），`command` 统一写绝对 `/tmp/atlas-py312-venv/bin/python`（并采纳 B 可选 2） |
| B r2-m3 | Minor | 采纳：补 commit E（`docs(rfc)`，只含 RFC 一个文件）单独承载 §7 全部回填（含 commit A/B/C/D sha 与审查/收口输出），不写进 commit D、不 amend、不在 §7 预写 E 自身 sha；§3 开头提交说明同步列 commit A–E 归属 |
| B 可选 3 / B 可选 4 | 建议 | 采纳：§5 抽查命令补 `--queue`（`atlas_defer.py report --queue`）；归位注记改用段内先例的 `〔…〕` 方头括号 |
| 两路现场提醒（A §D156 段注 / B host 前置） | 提醒 | 采纳：QUEUE 归位只移动本次 append 的本 RFC 行、不动 `origin/main` 既有的尾置 #150/#151 历史行；`atlas eval` 补 `host_root` 必须已含已提交 `.atlas/` 的硬前置（用 `atlas-playground` `HEAD fe6973d` 的 `/tmp` `--no-local` 克隆）与 harness 克隆后两行 `rev-parse --verify` 前置核验 |

---

## 7. 落刀批记录（拍板后落刀过程中填写，于 commit E 单独提交）

### 7.1 维护者拍板原话与工单行位置

- **维护者拍板原话**（2026-12-29，会话内四问拍板选择 + 原始指令）：
  - 原始指令：「Use Skill: atlas-issue-fix https://github.com/sunwenzhe-git/atlas/issues/156」；
  - 四问选择（原样入档）：「收窄版方案 B（推荐）」（含 §7 跨项目校验器 `validators/validate_task_card.py` 与契约 `shared/gates.md` 变更确认）、「单键 meta.solution（推荐）」（已知情接受 §4.5 残留风险 1 披露的单键残余敞口）、「独立基线提交先清欠账（推荐）」（commit A→B→C→D→E 提交链）、「本地提交 + 回 issue（推荐）」（只在本地分支提交、不 push、不开 PR、不合 main；收口全绿后在 issue #156 回执证据，issue 保持 OPEN 由维护者合并后关闭）。
- **`QUEUE.md` 行锚**：
  - `duty-review/QUEUE.md:117`：拍板工单行 `- RFC-20261229-02｜已拍 2026-12-29（原话…）｜落刀状态：待落〔2026-12-29 经 atlas_ledger append 后按 README §3 归位移入本区〕`（随 commit B 提交）；
  - `duty-review/QUEUE.md:118`：落刀核销行 `- RFC-20261229-02｜落刀状态：已落｜落刀提交 …`（commit D 经 `atlas_ledger.py append` 后单写者归位插入同一 RFC 的 `待落` 行正后方，末行生效；旧 `待落` 行与其他既有行零定点改写）。
- 全部提交位于本地分支 `fix/issue-156-task-card-pointer`（隔离 worktree `/tmp/atlas-issue-156-wt`），基线 `origin/main` = `f0dd0e73719729295054a1a05a4192a10b08ce0f`。**未 push、未开 PR、未合 main**。

### 7.2 commit A / B / C / D sha 与 golden 两阶段逐键 diff 审核

| 提交 | 完整 sha | 类型与标题 | 文件闭集核对 |
|---|---|---|---|
| commit A | `1e3ad7c656f4f1c22e3cd695b8b05c01ed96fd28` | `chore(installer-golden): 清偿 54a2d25 后基线未录 golden 欠账` | 严格 4 个 golden JSON（`fresh`/`update`/`guard-dirty`/`guard-untracked`） |
| commit B | `a90dd16cf03afe0cc17c774e76113f37a9cf1ace` | `fix(task-card): solution.md 指针门收窄至跨仓成员卡（#156）` | 严格 §3 声明的 12 文件闭集（12 files changed） |
| commit C | `c477d53dfdd2b002149517fdf934401aa98616c8` | `test(installer-golden): 重录 #156 本批装配载荷基线` | 严格 4 个 golden JSON |
| commit D | `6c07f171004aa717666ed6f69f4be4f48cecf9bd` | `chore(duty-review): 核销 RFC-20261229-02 落刀工单` | 严格仅 `duty-review/QUEUE.md`，diff 恰 `+1` 行 |

commit E（本节回填）只改 `proposals/RFC-20261229-02-task-card-solution-pointer.md` 的 §7，不回填 E 自身 sha（E 的 sha 在 issue 回执给出）。

**golden 两阶段审核与 `--check` 实测**（录制/核对统一用 `/tmp/atlas-py312-venv/bin/python`，Python `3.12.16`、`sys.executable` basename 为 `python`，均带 `--installer install.py`；日志存 `/tmp/atlas-issue-156-proof/`）：

1. **commit A（基线欠账清偿）**：4 个文件取自干净 `f0dd0e7` 重录结果，每文件相对 HEAD 恰 32 个 `tree.files` 键差异（29 个 `54a2d25` 纯欠账键 + 3 个重叠键 `shared/gates.md`、`.atlas/shared/gates.md`、`.atlas/MANIFEST.json`）+ `guard-untracked` 1 行包摘要 hex；`dry-run-fresh` 与其余 3 个 JSON 零变化，8 个 JSON `installer` 字段均为 `["python", "<PKG>/install.py"]`。提交后 `harness.py --check --installer install.py` 输出 8 行 `PASS` 与 `全部场景与基线一致（8 个）`，`rc=0`（`golden-check-after-A.txt`）。
2. **commit C（本批增量）**：在 `git worktree add --detach /tmp/atlas-156-golden-c a90dd16cf03afe0cc17c774e76113f37a9cf1ace` 内 `--record --installer install.py`（exit 0），拷出到暂存目录后执行 `git worktree remove --force /tmp/atlas-156-golden-c`（`rc=0`）。对 commit A 与 commit C 做**全 JSON 递归叶子 diff 审核**（脚本断言见 `/tmp/atlas-issue-156-proof/golden-audit-C.txt`）：
   - `fresh` / `update` / `guard-dirty`：`tree.files` 差异键集合**严格等于** `{.atlas/MANIFEST.json, .atlas/shared/gates.md, .atlas/validators/validate_task_card.py, shared/gates.md, validators/validate_task_card.py}`（恰 5 键），全 JSON 其余叶子**零差异**；
   - `guard-untracked`：同样严格 5 个 `tree.files` 键 + **全 JSON 仅 1 处叶子行差异**（路径 `runs.0.output.6`）：`本副本（fixture-stamp）与当前源包（e113bddf5dd0dfe3）不一致——覆盖自负。` → `当前源包（44ed61b66b4d0c05）`，正则剥去 16hex 后字符串深度相等（仅摘要 hex 变）；
   - 其余 4 个 JSON（`dry-run-fresh`/`ablation-active`/`invalid-config`/`missing-layout`）逐字节一致；8 个 `installer` 字段不变。
   - commit C 后 `harness.py --check --installer install.py` ⇒ 8 行 `PASS`、`全部场景与基线一致（8 个）`、`rc=0`（`golden-check-after-C.txt`）；commit D 后同命令复跑 ⇒ 同样 8/8 `PASS`、`rc=0`（`golden-check-after-D.txt`）。

### 7.3 Red First、四段变异、三层联动、全量测试、装配核对与消融运行实证

- **Red First（实现前实跑）**：只写 8 条新测试、不改 `validate_task_card.py` 时跑 `pytest tests/test_task_card.py -q` ⇒ **`4 failed, 39 passed`**（`AssertionError` 纯断言红，非导入/收集/夹具错），失败精确为测试 1（`['card_pointer_missing'] == []` 不等）、测试 2（同）、测试 3（左 `['card_pointer_missing', 'card_acceptance_out_of_scope']` vs 右 `['card_acceptance_out_of_scope']`）、测试 4（真跑 `plan` 成功且文件集合与无 `solution.md` 断言均通过后，`card.validate` `errors` 含 `card_pointer_missing`）；测试 5–8 与存量 35 全绿。原始日志 `/tmp/atlas-issue-156-proof/red-first.txt`。最小实现后 `43 passed`。
- **四段变异（`scripts/mutation_proof.py` Python `proof()` + `run_with_clean_pycache`，锁 43 节点 id 集合）**：
  - **M426（M-a，`_is_cross_repo_card` docstring 后首行注入 `    return True`）**：注入 diff 仅 1 行（锚点命中 1 次）；基线 `rc=0`（43 passed）→ 注入后 `rc=1`（**`4 failed, 39 passed`**）→ sha256 `af78e4af02e2cd49990382bb0b538b1859bcb0109dc12410f662a950e01ebe61` 逐字节一致还原 → 复绿 `rc=0`（43 passed）。红集精确等于测试 1/2/3/4 四个 nodeid；`out_red` 含 `AssertionError`、不含 `Traceback` 崩栈与 `ERROR collecting`。`proof()` 返回 `ok=True`。证据：`/tmp/atlas-issue-156-proof/M426-M-a-always-true-summary.txt` 与 `raw/M426-M-a-always-true.txt`。
  - **M427（M-b，注入 `    return False`）**：注入 diff 仅 1 行；基线 `43 passed` → 注入后 **`1 failed, 42 passed`** → sha256 同一值逐字节还原 → 复绿 `43 passed`。红集精确等于测试 5（`test_cross_repo_card_missing_pointer_still_fails`）唯一 nodeid；同样含 `AssertionError` 无崩栈，`ok=True`。证据：`M427-M-b-always-false-summary.txt` 与 `raw/M427-M-b-always-false.txt`。
- **三层联动与自检切片**：`scripts/sync_artifacts.py` 自动同步 `common.json` `nodes` `3442 → 3450`、四轨 `baselines.*.collected` `3442 → 3450`、`shared/gates.md` 用例数占位写为 `43`（保持 220 行）、`docs/map/gates.md` 两处变异编号上限 `M425 → M427`；改动只落在 §3 闭集文件内。门自检切片（`test_platform_skips` / `test_map_anchors` / `test_canonical_consistency` / `test_gate_registry` / `test_duty_bug_families` / `test_task_card` / `test_ablation_guard_corpus` / `test_sync_automation`）结果 **`140 passed, 1 skipped`**（`slice-gates.txt`；skip 为消融宿主矩阵未设 `ATLAS_CORPUS_HOST` 的既有 `runtime_guard` 跳过）。`tests/test_duty_bug_families.py` 在 commit D 后单跑 `22 passed`。
- **全量测试（带 `ATLAS_TEST_ENV=macos`）**：命令 `ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q -p no:cacheprovider` ⇒ **`3440 passed, 10 skipped, 14 subtests passed in 832.20s (0:13:52)`**，`rc=0`（含 `test_platform_skips` 实时 collected 漂移校验，`full-pytest.txt`）。10 条 skip 均为既有登记条件跳过，本批零新增 `skipif`。
- **源仓 `atlas_check.py --fast` 逐行状态**（commit D 工作树，命令 `python3 scripts/atlas_check.py --fast`，`rc=0`，总判定 `OK`；原文存 `atlas-check-fast-headD.txt`）：

```text
atlas check @ /private/tmp/atlas-issue-156-wt
  SKIP validate_stack_profile     校验器不存在
  SKIP validate_structure         校验器不存在
  SKIP validate_e2e_index         校验器不存在
  SKIP validate_testids           校验器不存在
  SKIP validate_backend_abi_v2    校验器不存在
  SKIP validate_facts             校验器不存在
  SKIP validate_adr               校验器不存在
  SKIP validate_walkthrough       校验器不存在
  SKIP validate_task_card         校验器不存在
  SKIP validate_apply_record      校验器不存在
  SKIP validate_adopt_facts       校验器不存在
  SKIP validate_bug_ledger        校验器不存在
  SKIP validate_increment_lineage 校验器不存在
  SKIP validate_deferred          校验器不存在
  N/A  证据列（被引用域）                  evidence_columns_parent_only：成员侧无 crosswalk 概念；被引用成员产品事实的证据列由父仓 atlas solution check 判（E-02）
  SKIP 审查报告形态                     无 product/e2e/reviews 目录
  SKIP 执行串行                       无 product/e2e/scripts/playwright.config.ts（E2E 资产未建）
  SKIP 结构漂移                       结构环未跑（未找到 /private/tmp/atlas-issue-156-wt/.adapter-out）
  SKIP 装配版本                       无 .atlas/VERSION（旧装配；install.sh ≥ 2026-10-05 起落戳）
  ok   写面残留                       无未释放的写面 claim
  N/A  消融残留                       无 active 消融（未做实验）
  ok   仓库面治理                      顶层白名单与重复正文均无未登记项
  ok   后置登记                       新增文本无未登记后置措辞（base=HEAD）；后置账本 open 10｜到期 0｜临期 0
OK
```

  **SKIP 原因如实说明**：源仓当前阶段为「Atlas 源包开发态（未在当前仓装配 `.atlas/`）」，`atlas_check` 在源仓按装配前置跳过各校验器行（`validate_task_card` 行的 SKIP 原因为「校验器不存在」，而非跑过校验器）。`validate_task_card` 的真实执行验证由 43 条单测、装配态 H1–H3/R1–R3 CLI、`atlas eval host` 与零 FAIL 装配宿主 `atlas_check` 承担。
- **装配核对（步骤 2）**：`/tmp/atlas-py312-venv/bin/python tests/test_install_selfcheck.py` ⇒ 6 项 `[ok]` 全过、末行 `PASS`（exit 0，`install-selfcheck.txt`）；`rm -rf /tmp/probe && mkdir -p /tmp/probe && bash install.sh --target /tmp/probe --force` ⇒ `exit 0`（`install exit=0`，安装后自检 `[OK]` 全过），且 `cmp` 证实 `/tmp/probe/.atlas/validators/validate_task_card.py` 与 `/tmp/probe/.atlas/shared/gates.md` 同 worktree 源文件逐字节一致。
- **消融语料运行实证（不改 `cases.json`）**：在独立装配宿主 `/tmp/atlas-156-ablation-host`（含 1 张无 `solution.md` 的已提交合法本地卡，实测主干 `atlas_check --fast --json` `rc=0`、零 `FAIL` 行，`validate_task_card` 行 `status="ok"` `0 error(s), 0 warning(s)`，`validate_facts` 亦 `ok`）上跑 `tests/ablation_corpus/run.py --host /tmp/atlas-156-ablation-host --only validate_task_card --json` ⇒ `run.py` `rc=0`，输出 JSON 中 `baseline.validate_task_card == "ok"`、baseline 零 `FAIL` 行；case 条目 `target_status="FAIL"`、`hit=True`、`exclusive=True`、`orthogonal=True`、`changed=["validate_task_card"]`、`verdict="guard_needed"`，`summary` 中 `guard_needed=1`、`miss=0`（`ablation-single-case.json` 与 `ablation-single-case-summary.txt`）。这同时证明：本地卡豁免后，「未跟踪且无 `atlas-acceptance` 行」坏卡仍被该门单独打红，且宿主中原有的无指针绿卡基线为绿。

### 7.4 慢车道准入 `atlas eval host` + `atlas eval gate`（Tier A）原始结果

- 隔离克隆：`harness_root` = `/tmp/atlas-156-eval-harness`（`git clone --no-local /tmp/atlas-issue-156-wt`；`rev-parse --verify` 核验 `<commitB_sha>^{commit}` 与 `f0dd0e7...^{commit}` 均可达、exit 0）；`host_root` = `/tmp/atlas-156-eval-host`（`git clone --no-local /Users/sunwenzhe/Desktop/atlas-playground`，`<host_ref>` = `fe6973da0c8f39ae1f2fdbee9d6621856527af2d`，基线提交含 241 个已提交 `.atlas/` 文件）。**未对维护者现场 playground 做任何写操作。**
- `host` 运行输出原文（`/tmp/atlas-issue-156-proof/eval-host.txt`；`host` 退出码 0 本身不作判绿依据）：

```text
  eval-156-local-card    fail → pass    anchor cand=ok base=ok
  eval-156-cross-repo-pointer    pass → pass    anchor cand=ok base=ok
atlas eval host @ /tmp/atlas-156-eval/out/ledger.json   cases 2   pass2pass=1 pass2fail=0 fail2pass=1 fail2fail=0 anchor_missing=0 new_red=0 new_ok=0   gate_green 1→2
```

- `gate` 运行输出原文（`/tmp/atlas-issue-156-proof/eval-gate.txt`）：命令 `atlas_eval.py gate --ledger /tmp/atlas-156-eval/out/ledger.json --out /tmp/atlas-156-eval/gate-result.json` ⇒ **退出码 `0`**：

```text
atlas eval gate   PASS   cases 2   regressions 0   anchor_missing 0   new_red 0   fail2fail 0
```

- 脚本断言复核全过：stdout 匹配 `re.search(r"atlas eval gate\s+PASS\b", stdout)`；`gate-result.json` `status == "PASS"` 且 `regressions` / `anchor_missing` / `new_red` 均为空列表；`ledger.json` 中 `eval-156-local-card` 满足 `base_status == "fail"` 且 `candidate_status == "pass"`，`eval-156-cross-repo-pointer` 满足 `base_status == candidate_status == "pass"`，`summary["fail2pass"] == 1`、`summary["pass2pass"] == 1`、`gate_green == {"base": 1, "candidate": 2, "warn": None}`。

### 7.5 步骤 3 人工审批、fresh-context 独立代码审查与 H1–H3/R1–R3 独立重放

- **人工审批与高风险可逆性**：本批改 `shared/gates.md` 命中 `closeout.md` 步骤 3「永远人工路径」（`shared/*.md`）且属高风险（门判据变更）。已获维护者 1 位人工确认（拍板原话见 §7.1）+ 1 位 fresh-context 独立代码审查者复核。可逆性：**可一步 `git revert` 撤销**（纯校验判据收窄、无数据迁移、不改写用户产物），该说明已落盘在 commit B 提交说明末尾。
- **独立审查结论**（完整报告 `/tmp/atlas-issue-156-review/impl-review.md`，含每条原始命令、rc、stdout/stderr 摘录；重放脚本与原始日志在同目录 `logs/` 下）：
  - 总结论 **通过**；**Critical = 0、Major = 0、Minor = 0**。
  - 独立确认 `_is_cross_repo_card` 与 §2.1 代码块逐字符一致、嵌套 `if` 正确、`solution.md` 存在分支逐字未动且短路不读 `task.json`、单调放松不变量成立（审查者自构 3 张改前 PASS 卡在两版校验器 CLI 下 `stdout`/`stderr`/`rc` **逐字节一致**：`MONO_BYTE_IDENTICAL= True`）、14 组边界输入全过（`ALL_EDGE_OK= True`）。
  - 独立核对 M426/M427 各仅在 1 个测试 docstring 首词声明一次，`declared_pin_sites` 实测单点；`shared/gates.md` 220 行不变、门册与 CHANGELOG 无夸大宣称。
  - 审查者在 `/tmp` 干净 `git archive` 沙盒**独立重跑**：`sync_artifacts.py --check` `rc=0`（全绿，实时收集 3450）；6 个测试文件 `109 passed`；独立 Red First（把 commit B 测试覆盖到 `f0dd0e7` 跑新增 8 条）⇒ `4 failed, 4 passed, 35 deselected`（恰测试 1–4 且全为 `AssertionError`）；独立 M-a/M-b 四段变异 ⇒ `4 failed, 39 passed` / `1 failed, 42 passed`，红 nodeid 集精确、含 `AssertionError` 无 `Traceback`、sha256 逐字节还原一致（`full-mutation.out`）。
  - **D156 独立裁决：不适用（不触发）**（独立核对 Phase 1 canonical `(a)/(b)` 条款层级、重跑 `git diff --name-only` 与 `closeout_derive.py`、逐段手工映射 `bugs.md` 5 个 `- 同根归纳` 锚后同意 RFC §4.5；认可「不适用」三态写法与不在 `bugs.md`/观察室挂行的处置）。
  - 范围核对：`git diff f0dd0e7..1e3ad7c --stat` 确认 commit A 只动 4 个 golden JSON；`git show a90dd16 --stat` 确认 commit B 恰 12 个声明文件。审查报告同时核实：主会话在其审查期间并行追加的 commit C/D 未改写 commit A/B 对象及其 sha，commit B 的代码/测试/契约/夹具文件在 `HEAD` 上与 commit B 零 diff（`QUEUE.md` 仅多出 commit D 那 1 行 `已落` 核销行）。
- **H1–H3 / R1–R3 审查者独立重放结果（12 组判据全部 `match=true` / `*_expected_match=true`）**：

| 样本 | pre-fix（`f0dd0e7` 装配）实测 | post-fix（commit B 装配）实测 | 判据核对 |
|---|---|---|---|
| H1（`plan` 活跃本地卡） | 基线 `atlas_check --fast` `rc=0` 零 FAIL；加卡后 `atlas_check` `rc=1`，`validate_task_card` 行 `status="FAIL"`、`detail` 含 `card_pointer_missing`；单跑校验器 `rc=1`，`[FAIL] card_pointer_missing: 缺 solution.md 指针: .atlas/tasks/01-demo/solution.md` | `atlas_check --fast` 整体 `rc=0`；`validate_task_card` 行 **`status="ok"`**（`0 error(s), 0 warning(s)`）；单跑校验器 `rc=0`（`0 error(s), 0 warning(s)`） | 符合（pre 红 post 绿，`status` 精确为 `"ok"`） |
| H2（`git mv` 迁入 `archive/2026-12/01-demo` 的归档本地卡） | 单跑校验器 `rc=1`：`[FAIL] card_pointer_missing: 缺 solution.md 指针: .atlas/tasks/archive/2026-12/01-demo/solution.md` | 单跑校验器 `rc=0`：`0 error(s), 0 warning(s)` | 符合 |
| H3（`worktree init` → worktree 内 `plan` 新卡 → 主干 `worktree merge`） | 合并前主干 `atlas_check --fast` `rc=0` 零 FAIL；worktree `git ls-files` 不含 `.atlas/runs` 与 `solution.md`；`merge` `rc=1`，stdout 含 `已合并 wt-b`、`合并后快检：FAIL`、`card_pointer_missing`、`撤销本次合并：git revert 1991963b694771d6b23f9d031b5831a20647244a..994eaac7d8b00d2e79ac896f036748e294edd034` | `merge` `rc=0`，stdout 原文为 `已合并 wt-b\n合并后快检：ok\n`；不含 `card_pointer_missing`、不含 `撤销本次合并`、不含 `git revert` | 符合（H3 两个合并均真实完成未 abort，未用 `revert_hint` 文本误判） |
| R1（跨仓卡 `meta.solution="s1"` 无指针） | CLI `rc=1`，`set(codes) == {"card_pointer_missing"}`（精确 1 码） | CLI `rc=1`，`set(codes) == {"card_pointer_missing"}` | 符合（两版均精确单码守恒） |
| R2（本地卡无指针写未定义 `AC-HOME-987`，前置断言该 AC 不在 facts） | CLI `rc=1`，`set(codes) == {"card_acceptance_absent", "card_pointer_missing"}` | CLI `rc=1`，`set(codes) == {"card_acceptance_absent"}`（精确单码） | 符合 |
| R3（本地卡无指针写 `AC-SOLUTION-001`） | CLI `rc=1`，`set(codes) == {"card_acceptance_out_of_scope", "card_pointer_missing"}` | CLI `rc=1`，`set(codes) == {"card_acceptance_out_of_scope"}`（精确单码） | 符合 |

### 7.6 `git diff --name-only` 与 `closeout_derive.py` 原始输出及 D156 (b) 交叉核对

在提交链 A/B/C/D 完成后（工作树干净）执行以下字面命令，原始输出如下（亦存 `/tmp/atlas-issue-156-proof/cmd-git-diff-name-only.txt` 与 `cmd-closeout-derive.txt`；commit E 只改已在本 diff 内的本 RFC 文件，文件名集合不变）：

```text
$ git diff --name-only origin/main
CHANGELOG.md
DESIGN.md
docs/map/gates.md
duty-review/QUEUE.md
proposals/REVIEW-20261229-02-a-task-card-solution-pointer.md
proposals/REVIEW-20261229-02-b-task-card-solution-pointer.md
proposals/RFC-20261103-04-installer-golden/fresh.json
proposals/RFC-20261103-04-installer-golden/guard-dirty.json
proposals/RFC-20261103-04-installer-golden/guard-untracked.json
proposals/RFC-20261103-04-installer-golden/update.json
proposals/RFC-20261229-02-task-card-solution-pointer.md
shared/gates.md
tests/fixtures/platform_collected/common.json
tests/platform_skips.json
tests/test_task_card.py
validators/validate_task_card.py
```

```text
$ python3 scripts/closeout_derive.py --diff-base origin/main
本清单不含语义触发行，正文自查
本轮改动 16 个文件（atlas 自有对账面 6 个；业务面 10 个，只计条数）
[自动] 步骤 1 —— 触发：任一工作单元收尾；改 `DESIGN.md` §12 决策（尤其含「被否：」的行）/ 撤回或收窄某项能力宣称；改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩；改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 1）
[自动] 步骤 2 —— 触发：改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 2）
[人工] 步骤 3 —— 触发：改动触及核心业务链路 / 权限 / CI / 依赖 / 契约（判据指针：closeout.md §2 步骤 3）
[人工] 步骤 5 —— 触发：改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 5）
[人工] 步骤 7 —— 触发：改契约 / 模板 / 校验器 / 脚本 / skill 瘦桩（判据指针：closeout.md §2 步骤 7）
[人工] 步骤 13 —— 触发：任一工作单元收尾（判据指针：closeout.md §2 步骤 13）
```

- 派生步骤集合 = **`[1, 2, 3, 5, 7, 13]`**，与 RFC §3 预测一致（其中步骤 4 为语义触发的 A 档 7 检查点，见 §7.7）。
- **D156 交叉核对说明**：`closeout_derive.py` 只按 `closeout.md` 触发表派生步骤与前缀提示，不含内置 DR4 子族路径族表；独立审查者亦指出 `event_path_tokens()` 的「脚本族 = `tests/`」不是 DR4 路径族，若误套会让任何改测试的门修假命中。故 (b) 按 `bugs.md` 5 个 `- 同根归纳` 段级锚手工映射（§4.5 表）：
  1. `structure 事实抽取`（`adapters/` / 结构抽取 / 结构事实区渲染）⇒ 本 diff 无这些文件，**不覆盖**；
  2. `E2E（契约用例 / 生成器 / 校验器）`（`rings/e2e/` / `gen_e2e_scripts.py` / `validate_e2e_*` / E2E 执行器）⇒ `validate_task_card.py` 是任务卡 AC/Confirmed 门而非 E2E 校验器，其余 diff 亦不在该族路径，**不覆盖**；
  3. `执行层回收`（`proc_group` / 子进程超时回收调用点）⇒ 本 diff 零子进程生命周期/超时改动，**不覆盖**；
  4. `安装与装配`（`install.sh` / `install.py` / `adopt` 守卫 / 发版脚本）⇒ 本 diff 不改安装器/守卫/发版脚本（golden JSON 只是安装结果基线快照，非安装器逻辑），**不覆盖**；
  5. `自感知上报（§15 缺陷族）`（门假绿「看着绿、东西用不了」的可执行性判据形态子族）⇒ 本病是「门假红（判据未随 D232/D233 收窄误咬合规产物）」，根因方向相反、非同根子族，且该批案已出库，**属跨段误报、不命中**。
  (a) 亦不命中（未引 `bugs.md` 同根归纳作引子族锚；评审 finding 为本提案文稿规格意见而非同一运行弱点复发，且独立审查 0 findings）。最终维持 D156「不适用（不触发）」，`duty-review/bugs.md` 零改动，QUEUE 观察室不挂 D156 行（独立审查者裁决一致）。

### 7.7 步骤 4 A 档七检查点（缺陷修复逐条留痕）

1. **复现路径**：§1.4 真实 `install.sh` 装配仓 `requirement → plan →` 补 `verified` → `atlas_check` 复现 `card_pointer_missing` 及手补未 `git add` 指针报 `card_untracked`；独立审查者 H1-pre / H2-pre / H3-pre 在干净 `f0dd0e7` 装配宿主再次复现 pre 红与 `worktree merge` 后的 `撤销本次合并：git revert` 提示。
2. **Red First 红测试日志**：作者 `/tmp/atlas-issue-156-proof/red-first.txt`（`4 failed, 39 passed`，4 条改前全为 `AssertionError`）；独立审查者沙盒独立复现（`redfirst.out`：`4 failed, 4 passed, 35 deselected`，全 `AssertionError`）。
3. **最小 diff**：逻辑改动只在 `validators/validate_task_card.py` 一个函数分支 + 一个 8 行 helper（含 docstring）+ 顶部 `import json` 去重 + docstring 1 行；契约文案只改 `shared/gates.md:80` 单行内容（220 行不变）；建卡（`workflow_plan`）、归档（`workflow_finish`）、`atlas_check.py`、`_gate_preconditions`、`pointer_acs` 零改动。
4. **边界核对**：空 `meta`（`{}`）、`task.json` 缺失、`meta.solution` 为 `""`/`None`/`[]`（falsy）、JSON 非 dict（如数组）、坏 JSON、非 UTF-8 字节均返回 `False` 免查 `card_pointer_missing` 且不抛异常栈；`meta.solution` 为 `"s1"`/`True`/`123` 非空真值从严返回 `True` 报 `card_pointer_missing`；`solution.md` 为符号链接时走 `is_file()` 原语义（指向真实文件且已跟踪 ⇒ 走存在分支 `errors==[]`；悬空链接 ⇒ 按缺席处理，跨仓卡仍报 `card_pointer_missing`）。作者边界探针（`boundary-probe.txt`）与独立审查者 14 组边界实测（`edge-and-mutation.out`）均通过。
5. **状态转换完整**：本批不改任务状态机，不动 `plan`/`finish`/`archive`/`worktree` 流程与状态推进，不新增卡面文件、不新增 `task.json` 字段、不改变任何归档与索引行为。
6. **回归范围**：上游 `plan` 接缝由测试 4（真跑 `atlas_workflow.py plan`）与 H1/H3 覆盖；下游 `test_task_card.py` 存量 35 条全绿（合 43 绿）；`test_task_acceptance_backfill.py`、solution 链路、`solution_task` 相关测试在 `ATLAS_TEST_ENV=macos` 全量 `3440 passed, 10 skipped, 14 subtests passed` 中全绿；`test_duty_bug_families.py` `22 passed`（`bugs.md` 未动）；消融清单形状钉绿且 `cases["cases"][7]` 在零 FAIL 宿主单门运行实证 `guard_needed`。
7. **闭环证据**：Red First 4 红 → 实现后 43 绿；M426/M427 四段变异作者与独立审查者双份通过（精确红集、`AssertionError`、sha256 还原一致）；fresh-context 独立审查 0C/0M/0m 并独立重放 H1–H3/R1–R3 共 12 组全符合；`atlas eval host` + `gate` Tier A PASS；零 FAIL 装配宿主上 H1-post 的 `atlas_check --fast` 整体 `rc=0`、`validate_task_card` `status="ok"`。

### 7.8 步骤 1 宣称 sweep

因新增 `DESIGN.md` §12 D240 决策行触发 `closeout.md` 步骤 1 宣称 sweep：全仓 `git grep -n -F` 扫 `card_pointer_missing` 与 `solution.md 指针`（限定 `*.py`/`*.md`/`*.json`），按首冒号前精确文件路径分类（原始清单 `/tmp/atlas-issue-156-proof/claim-sweep-classified.txt`）：

- **现行契约 / 代码 / CLI 面（5 处）逐行核对一致**：
  - `shared/gates.md:80`：已同步为「指针仅跨仓成员卡必有，本地卡可选…`solution.md` 缺失时仅当 `task.json` 的 `meta.solution` 非空才报 `card_pointer_missing`」，与实现一致；
  - `validators/validate_task_card.py:279-280`：保留的 `card_pointer_missing` 码与消息文案 `缺 solution.md 指针: …` 只在跨仓成员卡缺指针分支输出，文案语义准确；
  - `scripts/atlas_solution.py:343,351`：跨仓任务 `task create --update`（`只更新 solution.md 指针`）与 `task acceptance --backfill`（`从 solution.md 指针的 acs 生成专用行`）帮助文案——二者本就服务跨仓指针 `solution.md`，不受本地卡免查影响，属正确现行宣称；
  - `DESIGN.md:708`（本批新增 D240）：明确写「`card_pointer_missing` 收窄至跨仓成员卡」与单键判据，与实现一致。
- **测试/语料 2 文件 4 处**（`tests/test_task_card.py` 断言与 `tests/ablation_corpus/cases.json` 的 `construction` 投放说明）：`cases.json` 描述的是「无 `atlas-acceptance` 行 + 无指针 + 未 `git add`」坏卡，投放后仍因 `card_acceptance_missing`/`card_untracked` 判 FAIL（已实证 `guard_needed`），非过时契约宣称，不改。
- **历史锚（116 处，`proposals/` 既有 RFC/REVIEW、`CHANGELOG.md` 已发版段）**：历史快照按纪律不改。无遗漏的其他目录现行宣称。
- **对外能力宣称结论**：本批只收窄误报 FAIL，不撤回任何对外已交付能力宣称，故 `VETO_WORDS` 不新增词（`test_canonical_consistency.py` 全量通过）。

### 7.9 步骤 13 清账（后置账本与账本措辞报告）

执行 `python3 scripts/atlas_defer.py report` 与 `python3 scripts/atlas_defer.py list --open`（均 `exit 0`，原始输出 `/tmp/atlas-issue-156-proof/cmd-defer-report.txt` 与 `cmd-defer-list-open.txt`）：

```text
$ python3 scripts/atlas_defer.py report
总计 28｜open 10｜到期 0｜临期 0｜done 10｜dropped 8
```

```text
$ python3 scripts/atlas_defer.py list --open
DEF-20261207-01  open      2027-03-31  @sunwenzhe    启用 version / task_count 触发器
DEF-20261209-02  open      -           @维护者          对抗档批次 2：utterance 通道落地、轨迹事实入判据、评测 runner 自动比对
DEF-20261209-03  open      2027-03-09  @维护者          对抗档 token 账机读升级（首轮沿用 runbook §5 手工转录 + usage JSONL 兜底）
DEF-20261209-04  open      -           @维护者          Gauntlet 考官 LLM 判官候选（无人值守盲评假设消费位）
DEF-20261214-01  open      2027-06-30  @维护者          旧形态全局 PRD 骨架识别兼容臂（RFC-20261214-02 R2/R3）
DEF-20261215-02  open      2027-03-31  @维护者          Go 路由组前缀：包级组变量 / 辅助函数造组 / 函数体外注册仍以空 base 合成半截路径
DEF-20261220-01  open      2027-06-20  @sunwenzhe    RFC-20261114-03 摩擦账落刀（真跑日人工成本记账）
DEF-20261220-03  open      2027-06-30  @sunwenzhe    收窄 validate_review_report 的 schema_version 回落默认值（RFC-20261220-03 (c)）
DEF-20261220-04  open      2027-06-30  @sunwenzhe    删 v1 防绕过语义（review_policy.py:118 is_blocking_critical 的 schema_version<2 分支）
DEF-20261221-01  open      2027-06-30  @sunwenzhe    B 档：plan 显式声明卡内子步骤 + 依赖图，dispatch 按图发可并行派工单（issue #110）
```

- **到期 open 项 = 0**（临期 0，最早到期日 `2027-03-09`），不存在到期 open 项，满足「清账后可宣称收口完成」硬条件；`atlas_check --fast` 的「后置登记」门同步实测 `ok`（源仓账本自查 `open 10｜到期 0｜临期 0`）。
- 本批所有事项均已当场做完（无推迟实施项），`.atlas/deferred.json` 零新增条目；`bugs.md` 零改动。

### 7.10 提交链收口态

- 本地分支 `fix/issue-156-task-card-pointer`（worktree `/tmp/atlas-issue-156-wt`）提交顺序固定为：`f0dd0e7`（`origin/main`）→ A `1e3ad7c`（基线 golden 欠账清偿）→ B `a90dd16`（功能 + 契约 + 测试 + RFC/双评 + `待落` 工单）→ C `c477d53`（本批 5 键 golden 增量）→ D `6c07f17`（QUEUE `已落` 核销）→ E（本 §7 回填，只改本 RFC 一个文件；sha 在 issue #156 回执给出）。
- 全程在隔离 worktree 完成，未改动并行会话工作区文件；未 push、未开 PR、未合 main；issue #156 回执后保持 OPEN 交维护者合并处置。
