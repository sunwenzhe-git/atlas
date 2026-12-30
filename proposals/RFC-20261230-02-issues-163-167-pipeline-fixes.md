# RFC-20261230-02 · 自感知上报五案：change 回推弱 token 与哈希漂移 / staged 豁免集与自报分母 / plan 参照 AC 窗口收窄（#163–#167，r2）

> 提案编号：`RFC-20261230-02`
> 提案作者：@sunwenzhe（起草：agent）
> 关联状态：**已双评（A/B r2 均通过）· 已拍板（2026-12-30 原话「全按推荐」）· 已落刀（待提交与收口）**
> 维护者拍板原话（2026-12-30 会话）：「全按推荐」（五子案全落；B 保守 `allow_obsolete`；A 复用 `no_text`；E 采用 E-1；D 免建 `research/decisions/`）
> 关联 issue：`sunwenzhe-git/atlas#163`（bug）、`#164`（design-conflict）、`#165`（design-conflict）、`#166`（tool-semantic）、`#167`（bug），均 §15 类别 4（用户显式要求上报）
> 分诊：路径=慢车道方案｜改动面=慢车道（`_support/bug_backflow.py`、`scripts/atlas_bug.py`、`scripts/atlas_review.py`、`_support/workflow_plan.py`、`shared/independent-review.md`、`rings/facts/reference.md`、`shared/closeout.md`、`shared/gates.md`）｜依据=各 issue 原文及下 §1 源码核验
> 演进车道：**慢车道**（五子案均触 `_support/` 或 `scripts/` 或 `shared/` 或 `rings/`）
> 决议记录：**待拍板确认**——子案 A/B/C/E 均属非门类（无新增 `atlas_check` 门、无 WARN→FAIL 升格、无 `0/1/2` 外退出码）；子案 D 将 `session` 执行器漏审 `cli.json` 从「产 PASS 后由封口门 `scope_stale` 兜底」前移为转换前 exit 2 `review_artifact_incomplete` 阻断，请维护者在 §5.5 确认按「非新 `atlas_check` 门」豁免 `research/decisions/` 还是补一份轻版决议记录
> 评审留痕：`proposals/REVIEW-20261230-02-a-issues-163-167-pipeline-fixes.md` / `proposals/REVIEW-20261230-02-b-issues-163-167-pipeline-fixes.md`（r1 完整记录与处置表已落盘）
> 基线：`d19e317`（`v0.7.0-beta.11`，`origin/main` HEAD）

---

## 0. 一句话

五个 issue 都是 `v0.7.0-beta.11` 实测暴露的真问题，且均在慢车道面；r2 已吸收 A/B 双评全部 Critical 与 Major（修正 4 处会打红既有测试的硬冲突与多处行号/契约漏列），按最小根因拆成五个独立可单拍的子案，守住既有裁决与变异钉（D240、M394、M427、M431、M434）：

- **子案 A（#163）**：`bug_backflow.py` 弱 token（`field`/`field_value`）误提取 + removed 分支漏按 `HARD_IDENTIFIER_KINDS` 区分强弱 + 检测用词边界正则而闭合校验用子串 `text.count` / `old in text` 自相矛盾。修法 = ① 抽取 `_token_pattern`，**仅对 `conflict["old"]` 非空（标识符删除冲突）与 `conflict["new"]` 非空**统一词边界校验（自由 Markdown 锚文本保留逐字替换）；② `_identifiers` 改 `finditer` 按匹配 span 过滤反引号 tag 形态、收紧 `field_value` 同引号配对并排除纯数字/单字符/无字母数字/`{` 或 `[` 起头截断片段；③ removed 分支弱 token 在 `not executable_files` 时按文档聚合成 1 条 `no_text` 语义确认，`executable_files` 非空时直接复用 `adapter-proof`（强锚五类零变化）。
- **子案 B（#164）**：`atlas_bug.py` 在 `--decision-file` 跑里因 `analysis_artifacts |= decision_paths` 藏掉被签字文档上的 `confirmed` 影响，导致 `decision_baseline` 与纯分析 `record["source"]["sha256"]` 失配。修法 = **显式拆开「签字校验基线」与「落盘 `record["source"]`」两个职责**：① 用不排除 `decision_paths` 的分析得到 `confirmed_all`，`decision_baseline` 基于 `existing_artifacts | set(confirmed_all)` 计算（与纯分析恒等）；② 落盘供 `validate_backflow` 对账的 `record["source"]` **继续排除** `decision_paths | set(confirmed_all)`（因为即便 `no_text` 决策也会执行 `_bump_version_and_change` 改写文档，**完全守住 M394**）；③ `allow_obsolete` 统一维持保守口径 `allow_obsolete=not args.decision_file`（**完全守住 M427/M431**）。
- **子案 C（#165）**：`atlas_review.py::_staged_candidates` 只剔除 `review_artifact_prefixes` 与 `.atlas/tasks/`，漏掉了 `workflow_finish.py` 封口门豁免的 `declared_review_extras`（回推产物 ∪ attempt 写回物），导致回推 `record.json` 等「必须暂存」文件同时成为派工单必审候选。修法 = `_staged_candidates` / `_inherit_prior_scope`（含 `L1597`）/ `_incremental_breakdown` / `write_review_request` 全链路透传 `active_task` 并接入零 git 子进程的 `declared_review_extras(root, active_task)`；同步 `shared/independent-review.md` §10.1 单源与 `_STAGED_SCOPE_RULE_FALLBACK`。
- **子案 D（#166）**：`atlas_review.py` 在 `session` 执行器消费 `cli.json` 分支仍用 `len(selected)` 自报分母（`L1532`），漏审候选能先盖出 `review.json: PASS` 消耗一轮 round，到封口门才 `scope_stale`。修法 = `_run_review` 单次计算 `_incremental_breakdown` 并把 `required_files` / `required_kind` 写入 `review-dispatch.json`（保留 `schema_version: 1` 可选兼容）；消费 `cli.json` 时**先保留 `selected[]` 非空必填校验**（守 `test_session_resume_same_round_same_candidate`），再校 `required_files ⊆ completed`，缺失 fail-fast 返回 exit 2 + `review_artifact_incomplete` 并列出缺失路径，不生成 PASS 报告、不归档 `cli.json`、不耗 round；同步 `shared/independent-review.md` §10.1/§10.2、`shared/closeout.md:159`，并显式迁移 `tests/test_atlas_review.py:467`。
- **子案 E（#167）**：`workflow_plan.py::_ac_claim_skips` 在 `v0.7.0-beta.11` 仍有三处误认领残留：① 切句丢弃分隔符致窗口跨 `。`/`；`/`\n` 吞并后续新句子；② 括号说明里的 `不切换` 等否定动词未剥离；③ `不受…影响` 的 `{0,8}` 间隙容不下较长定语。修法 = ① 保留分隔符流（空白分句的分隔符并入前一条保留分句），窗口向后延伸遇 `。`/`；`/`;`/`\n` 即停；② 增加仅作用于**剥离层**（trigger 正则优先于否定动词正则）的否定剥离——**关于 `tests/test_atlas_workflow.py:1340`（`仅作参考，不新增任何处理逻辑` → `[]`）的二选一取舍见 §2.5 与 §5.4**；③ `不受…影响` 上限从 `{0,8}` 放宽到 `{0,24}`。同步 `rings/facts/reference.md:541`。

---

## 1. 现象与取证 (The Problem & Evidence)

核验基线：源仓 `main` `d19e317`（`v0.7.0-beta.11`），行号已对照 r1 双评逐条复核。

### 1.1 子案 A（#163）· `bug_backflow` 弱 token 误提取与词边界/子串口径矛盾

- **提取器误伤**（`_support/bug_backflow.py:37-48`）：
  ```python
  ("field", re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)\s*:\s*[\"'`]")),
  ("field_value", re.compile(r"\b[A-Za-z_][A-Za-z0-9_]*\s*:\s*[\"'`]([^\"'`]+)[\"'`]")),
  HARD_IDENTIFIER_KINDS = frozenset(("testid", "ac", "e2e", "api", "error"))
  ```
  - weak token 会从 struct tag（如 `` `json:"region"` ``）、纯数字字面量（如 `CPULimit: "1"`）及反引号 JSON 字符串（如 ``Params: `{"k":"v"}` `` 误配对截断出 `"{"`，``Params: `{k:"v"}` `` 截断出 `"{k:"`）中提取出噪音值。
- **removed 循环漏掉强弱过滤**（`_support/bug_backflow.py:806-822`）：
  - 对所有 `token_kind` 一视同仁生成 `old` 非空的逐字替换冲突；`HARD_IDENTIFIER_KINDS` 只在 `added` 循环 `L836` 过滤。
- **检测与闭合口径自相矛盾**：
  - `_occurrences`（`_support/bug_backflow.py:677-683`）用词边界正则 `(?<![A-Za-z0-9_-]){re.escape(token)}(?![A-Za-z0-9_-])`；
  - `scripts/atlas_bug.py:165` 强制 `conflict.get("old") and item["old"] != conflict["old"]`；
  - `_apply_transaction`（`_support/bug_backflow.py:1029` `text.count(decision["old"]) != 1`、`L1031` `text.replace(..., 1)`、`L1069` `conflict["old"] in text`、`L1071` `conflict["new"] not in text`）全用裸子串匹配。
  - 当 `old = "1"` 且目标文档含 `1001` / `2026-12-29` 时，`text.count("1") > 1` 且替换后 `"1" in text` 仍为 `True`，数学上不可闭合；同时 `L1071` 的 `conflict["new"] not in text` 也不对称（`E_FOO` 可靠 `E_FOO_BAR` 子串绕过）。

### 1.2 子案 B（#164）· `source_sha256` 随 `decision_paths` / `confirmed` 漂移

- **源码核验**（`scripts/atlas_bug.py:541-555, 569-574`、`_support/bug_backflow.py:424-449, 1020-1053, 1335-1356`）：
  - `atlas_bug.py:541`：`analysis_artifacts = existing_artifacts | decision_paths`；
  - `atlas_bug.py:547-552`：`confirmed = _confirmed_documents(record)`；`final_artifacts = analysis_artifacts | set(confirmed)`；写入 `record["source"]`；
  - `atlas_bug.py:569-574`：`baseline_artifacts = existing_artifacts | set(confirmed)`；算 `decision_baseline` 校验 `payload["source_sha256"]`。
- **精确根因**：当目标文档 `doc` 在 pure analysis 中**同时**产生 `confirmed` 影响与 `pending` 冲突时：
  1. pure analysis（`decision_paths=∅`）：`confirmed` 含 `doc` ⇒ `record["source"]["sha256"]` **排除** `doc`；
  2. decision run（`decision_paths={doc}`）：`analysis_artifacts` 排除 `doc` ⇒ `analyze_impact` 跳过 `doc` ⇒ `confirmed` **不含** `doc` ⇒ `baseline_artifacts` **包含** `doc` ⇒ `decision_baseline["sha256"]` 含 `doc`；
  3. 同一暂存区零改动，必抛「决策文件 source_sha256 与当前实现 diff 不一致」。
- **事实核错订正（r1 A-M2 / B-C1）**：
  - `no_text` 决策在 `_apply_transaction` `L1020-1026` 只是跳过 `simulated[rel]` 文本替换；`L1038-1053` 仍对 `replacement_paths = {item["path"] for item in replacements}` 的**全部**路径执行 `_bump_version_and_change`（写入 `## 变更记录` 并递增 semver/date），M394（`tests/test_bug_backflow.py:882-883`）对此有显式断言！
  - 因此 `record["source"]` **必须继续排除所有 `decision_paths`（含 `no_text` 目标路径）**——否则 `validate_backflow`（`_support/bug_backflow.py:1335-1348`）会把已改写 oid 的文档纳入 `legacy_implementation_artifacts` 重算快照，`source_equivalent`（`L424-449`）必返 `False` ⇒ `bug_backflow_stale`，**直接打红 M394**。
- **既有不变式**：
  - M394（`tests/test_bug_backflow.py:812-892`）：代码变更后旧决策零写入；`no_text` 落盘变更记录；`validate_backflow` 通过；
  - M427（`tests/test_bug_backflow.py:1210`）：合并层 `allow_obsolete=False` 不清旧 `open`；
  - M431（`tests/test_bug_backflow.py:1229`）：签字目标文档双 `open` 只签一条必须拒绝。

### 1.3 子案 C（#165）· `_staged_candidates` 豁免集漏掉 `declared_review_extras`

- `scripts/atlas_review.py:1041-1044` 只剔 `review_artifact_prefixes(root)` 与 `TASK_CARD_PREFIX`；
- `_support/workflow_finish.py:336-342` 封口门额外豁免 `allowed_extra`（`review_allowed_extras` `L404-410`）；`L501-506` 已有零 git 子进程的同源函数 `declared_review_extras(root, task)`（`= declared_artifacts | _attempt_written_extras`）；
- `_support/bug_backflow.py:1361-1367`：`validate_backflow` 强制 `required_staged_paths` 必须已暂存（否则 `bug_backflow_unstaged`）；
- r1 遗漏调用点补齐：`scripts/atlas_review.py:1597`（`_inherit_prior_scope`）也调用 `_staged_candidates`，必须一并透传 `active_task`；`L1580` 兜底目前调用 `_staged_paths`（若 `reviewed` 为空时也应留意）。
- 已核实 `_support/workflow_finish.py` 不导入 `atlas_review`，零循环导入风险。

### 1.4 子案 D（#166）· 会话执行器 `expected = len(selected)` 自报分母

- `scripts/atlas_review.py:1531-1539`（`session` 分支）：`expected = args.expected_files if args.expected_files is not None else len(selected)`；对比 CLI 分支 `L1431` 来自外部 `preview` 计数 `n`。
- `scripts/cli_review_convert.py:358` 仅校验 `len(scope_paths) != reviewed`（`scope_paths` 与 `completed` 自洽），`expected` vs `reviewed` 对账在 `L405`（`review_policy.count_floor(reviewed, expected)`）。
- `scripts/atlas_review.py:899-906` `write_dispatch` 未落盘应审清单快照。
- **既有测试冲突核实（r1 A-C3 / B-M3）**：
  - `tests/test_atlas_review.py:333-345`（`test_session_resume_same_round_same_candidate`）：暂存 `src/a.ts`，给 `completed=["src/a.ts"]` 但缺 `selected`，断言 **exit 2**；
  - `tests/test_atlas_review.py:467-490`（`test_round2_changed_unreviewed_staged_file_still_stale`）：round 2 同时改 `src/a.ts` 与 `src/b.ts`、故意只审 `src/a.ts`，断言 **`returncode == 0`** 后再由 `check_task_review_passed` 判 `scope_stale`。子案 D 会改变此契约为转换前 exit 2 + `review_artifact_incomplete` + 无 `review.json`。

### 1.5 子案 E（#167）· `_ac_claim_skips` 三处误认领残留

- `_support/workflow_plan.py:553-635`：`AC_CLAIM_VERBS` 结束在 `L585`（72 个多字 + 7 个单字）；`_AC_CLAUSE_RE` 在 `L596`（切分丢弃分隔符）；`_ac_claim_skips` 为 `L599-635`，窗口延伸循环在 `L622-623`（遇 `。`/`；`/`\n` 不停）；`AC_INVARIANT_EXTRA_PATTERNS`（`L565-570`）`不受…影响` 上限 `{0,8}`。
- **既有测试冲突核实（r1 A-C2 / B-M1）**：
  - `tests/test_atlas_workflow.py:1340` 明确断言：
    ```python
    ("AC-ITEM-001 仅作参考，不新增任何处理逻辑", []),
    ```
  - 若把动态 `不(?:verb1|verb2|...)` 全量无条件用于剥离阶段，`仅作参考` 命中触发正则后 `不新增` 被剥离，剩余文本无肯定动词 ⇒ 该测试从 `[]`（认领）翻转为 `["AC-ITEM-001"]`（跳过），**必红**。

---

## 2. 决策与取舍 (Decision & Trade-offs)

### 2.1 子案 A（#163）：词边界口径统一 + span 级弱 token 去噪 + 聚合 `no_text`

1. **统一词边界校验（修正 r1 A-M1：区分标识符冲突与自由锚文本）**：
   - 抽取 `_token_pattern(token: str) -> re.Pattern[str]`（`rf"(?<![A-Za-z0-9_-]){re.escape(token)}(?![A-Za-z0-9_-])"`），供 `_occurrences` 与 `_apply_transaction` 共用。
   - `_apply_transaction`（`_support/bug_backflow.py:1029-1031, 1069-1071`）：
     - **当 `conflict.get("old")` 非空**（确属标识符删除冲突，且 `scripts/atlas_bug.py:165` 已锁 `decision["old"] == conflict["old"]`）：替换前唯一性改为 `len(pat.findall(text)) != 1`、替换改为 `pat.sub(lambda _: decision["new"], text, count=1)`（lambda 防反斜杠反向引用）、替换后残留检查 `L1069` 改为 `bool(pat.search(text))`；
     - **当 `conflict.get("old") == ""`**（代码新增冲突，审查者手选自由 Markdown 锚文本）：保持逐字 `text.count` / `text.replace(..., 1)`（不误拒相邻 `[A-Za-z0-9_-]` 的合法锚）；
     - **对 `conflict.get("new")` 非空**（`L1071`）：同步改用 `_token_pattern(conflict["new"]).search(text)`（防 `E_FOO` 靠 `E_FOO_BAR` 子串绕过）。
2. **弱 token 提取去噪（修正 r1 A-M4 / B-m3；严守 `global-rules.md` §1 无框架/语言名）**：
   - `_identifiers` 改用 `regex.finditer(line)` 保留匹配 span `(m.start(), m.end())`；
   - 收紧 `field_value` 为**首尾引号同类型反向引用**（`r"\b[A-Za-z_][A-Za-z0-9_]*\s*:\s*([\"'`])([^\n]*?)\1"` 并确保不含未配对嵌套——更准确：匹配 `"`…`"` / `'`…`'` / `` ` ``…`` ` `` 且内部不含同种引号），根除反引号起点配对 JSON 内部 `"` 截断出 `"{"` / `"{k:"` 的缺陷；
   - span 级反引号 tag 过滤：仅当匹配 span **完全落在**反引号包裹的纯语法 tag 片段 `` `...` `` 内（其中存在 `\b[a-z_][a-z0-9_]*:"[^"]*"` 形态）时跳过该 `field`/`field_value`（**不误伤**同一行反引号外的正常字段，且不写任何框架/ORM/语言名）；
   - 值过滤：对 `field_value` 排除纯数字（`r"\d+"`）、`len(value) < 2`、无字母数字字符、以及以 `{` 或 `[` 起头的复合字面量片段。
3. **removed 分支对齐 `HARD_IDENTIFIER_KINDS`（修正 r1 A-M4）**：
   - 强锚五类（`testid`/`ac`/`e2e`/`api`/`error`）：维持现状，文档有词边界命中即产出 `old` 非空的逐字替换冲突；
   - 弱 token（`field`/`field_value`）：不再产出 `old` 非空逐字替换冲突；
     - 若 `executable_files` 非空：直接复用该节点既有的 `adapter-proof` `no_text` 冲突（把命中的弱 token 名追加进其 `evidence` 供人工知情，不放大冲突条数）；
     - 若 `executable_files` 为空（纯非可执行改动却触发权威文档引用弱 token）：按**目标文档聚合为最多 1 条** `no_text` 语义确认冲突（`old=""`, `new=""`, `conflict_id = _stable_id("conflict", "weak-removed", rel)`，reason 列明涉及的弱 token 名）。
   - 复用既有 `no_text` 签字通道，**不新增** `action="confirmed"` 决策字段（零 schema 破坏）。

### 2.2 子案 B（#164）：拆分「签字校验基线」与「落盘 `record["source"]`」双职责

1. **修正 r1 A-C1 / A-M2 / B-C1 / B-m4 的核心设计**（`scripts/atlas_bug.py:541-574`）：
   - **① 分析与签字校验基线（与 `decision_paths` 完全无关）**：
     - 先跑 `analysis_source, _ = owned_source_snapshot(root, req_root, mode, base, existing_artifacts, exclude_prefixes=excludes, head=head_override)`（不排除 `decision_paths`）；
     - `impacts, conflicts = analyze_impact(root, req_root, analysis_source, existing_artifacts)`；
     - `confirmed_all = _confirmed_documents(record)`；
     - `baseline_artifacts = existing_artifacts | set(confirmed_all)`；
     - `decision_baseline, _ = owned_source_snapshot(root, req_root, mode, base, baseline_artifacts, exclude_prefixes=excludes, head=head_override)`；
     - 用 `decision_baseline["sha256"]` 调 `_decision_replacements(...)`——**保证纯分析跑、dry-run、`--decision-file` 跑三处只要 git 暂存区不变，签字校验 `source_sha256` 恒等！**
   - **② 落盘 `record["source"]`（继续排除 `decision_paths`，守住 M394）**：
     - 因为即便 `no_text` 决策也会在 `_apply_transaction` `L1038-1053` 执行 `_bump_version_and_change` 改写目标文档并更新其 index oid，落盘到 `record["source"]` 的快照**必须**继续排除 `final_artifacts = existing_artifacts | set(confirmed_all) | decision_paths`，与 `validate_backflow`（`_support/bug_backflow.py:1335-1348`）保持严格一致。
     - **说明**：`decision_paths` 仅在落盘时从 `record["source"]` 排除，不再进入 `analysis_source` / `decision_baseline`，也不再影响 `confirmed_all` 计算。
   - **③ `allow_obsolete` 统一保守口径（守住 M427 / M431）**：
     - 全文统一维持 `allow_obsolete=not args.decision_file`（消除 r1 自相矛盾），并在 `_decision_replacements` 报错提示保留「先不带 `--decision-file` 重跑一次分析」指引。
     - 补充边界核查：因分析跑未排除 `decision_paths`，签字目标文档自身引发的多条 `open` 会完整进入 `conflicts`，部分签字依然会被 `_decision_replacements` 拒绝（M431 依然绿；且不再依靠排除文档防自指）。

### 2.3 子案 C（#165）：全链路透传 `active_task` 接入 `declared_review_extras`

- `scripts/atlas_review.py`：
  - `_staged_candidates(root, trees=None, *, active_task=None)`：当 `active_task is not None` 时调用 `_support.workflow_finish.declared_review_extras(root, active_task)`（零 git 子进程；非变更/缺陷卡或台账缺失/损坏均返回空集），与 `(*review_artifact_prefixes(root), TASK_CARD_PREFIX)` 并集豁免（`extra_exempt` 用精确路径集合成员判，与 `_scope_matches` `L336` 同形）。
  - **补齐全部调用点**（含 r1 漏掉的 `L1597`）：
    - `L1449`（CLI 分支 `_staged_candidates`）
    - `L1511`（session 分支 `_staged_candidates`）
    - `L1057`（`_inherit_prior_scope` 增加可选 `active_task=None` 并透传）
    - `L1105`（`_incremental_breakdown` 增加可选 `active_task=None` 并透传）
    - `L621`（`write_review_request` 增加可选 `active_task=None` / `incremental_plan=None`）
    - `L1597`（`_inherit_prior_scope` 调用处补传 `active_task=active_task`）
  - **边界说明（r1 A-m2）**：`declared_artifacts`（`_support/bug_backflow.py:1385-1408`）只做 `read_record` + `artifact_paths`，不跑 `validate_record`；篡改 `record.json` 最多临时把某路径排除出派工单，但 `finish` 的 `validate_backflow` 仍独立 fail-closed 拦截，不会绕过收口门。
- 契约单源同步：`shared/independent-review.md` §10.1 `--staged 应审口径` + `scripts/atlas_review.py` 的 `_STAGED_SCOPE_RULE_FALLBACK` 同步补齐「回推登记豁免产物（`declared_review_extras`）」。

### 2.4 子案 D（#166）：单次计算派工快照 + 保留 `selected[]` 必填 + 转换前 fail-fast

1. **派工单与登记同源（修正 r1 A-m3 / B-M4）**：
   - 在 `_run_review` 的 session 派工分支只调用**一次** `_incremental_breakdown(...)`（`round >= 2`），同时传给 `write_review_request(..., incremental_plan=plan)` 与 `write_dispatch(..., required_files=..., required_kind=...)`，零重复 git、文案与快照逐字节一致。
   - `review-dispatch.json` 保持 `schema_version: 1` 增加可选字段：
     - `"required_files": sorted(p.replace("\\", "/") for p in required_files)`（仅 `--staged` 写入；round 1 = 豁免后 `scope_candidates`，round ≥ 2 = `plan["must_review"]`）；
     - `"required_kind": "staged_all" | "incremental_must"`。
   - `load_dispatch` 显式校验：若存在 `required_files` 键，必须是 `list[str]` 且元素非空（否则视为畸形登记，按未绑定处理，防 `TypeError` 或把字符串按字符迭代）；读取时统一做 `\` → `/` 归一。
2. **消费 `cli.json` 前置校验（修正 r1 A-C3）**：
   - 当 `stale is None`：
     - **先保留 `selected[]` 非空必填校验**（完全守住 `tests/test_atlas_review.py:333-345` 与 `shared/independent-review.md` §10.2）：
       ```python
       selected = receipt_paths("selected")
       if not selected and args.expected_files is None:
           return typed_failure(
               "review_artifact_incomplete",
               die("会话审查缺 manifest.coverage.selected[]（应审 N 不可得）；"
                   "请按派工包补全或显式传 --expected-files"))
       ```
     - 若 `args.staged` 且 `binding` 含 `required_files`（`list[str]`）：
       - `completed = receipt_paths("completed")`；
       - 若 `binding["required_files"]` 非空：`missing = sorted(set(binding["required_files"]) - set(completed))`；
       - 若 `missing` 非空：在调用 `cli_review_convert` 之前返回 `typed_failure("review_artifact_incomplete", 2)`，点名缺失路径，提示原地补审并更新 `cli.json` 后同 round 复跑（**不写 `review.json` / `findings/`、不归档 `cli.json`、不耗 round**）。
       - `expected = args.expected_files if args.expected_files is not None else max(len(selected), len(binding["required_files"]))`。
     - 若旧派工登记缺 `required_files`：平滑退回现有 `expected = args.expected_files if args.expected_files is not None else len(selected)` + INFO 说明「旧派工登记缺 required_files 快照，仍由封口门 scope_stale 兜底」。
   - **澄清（r1 A-m3）**：`required_files == []`（round ≥ 2 全可继承）时子案 D 本身不报 `missing` 错误；既有 `selected=[]` / `completed=[]` 拒绝规则不变。
3. **契约与测试同步（修正 r1 B-M2 / B-M3）**：
   - `shared/independent-review.md` §10.1（派工绑定 / 增量复审覆盖 / `--staged 应审口径`）与 §10.2（`session` 应审 N 描述）同步；
   - `shared/closeout.md:159` 同步；
   - **既有测试迁移**：`tests/test_atlas_review.py:467`（`test_round2_changed_unreviewed_staged_file_still_stale`）更新为断言新契约（exit 2 + `review_artifact_incomplete` + 无 `review.json` + 点名 `src/b.ts`）；**新增** `test_legacy_dispatch_without_required_files_falls_back_to_scope_stale` 继续守住旧派工登记下 `scope_stale` 兜底！

### 2.5 子案 E（#167）：句界收敛（保分隔符）+ 分层否定剥离 + `不受…影响` 放宽

1. **保留分隔符流并限制窗口跨句界（修正 r1 A-M3）**：
   - 使用 `re.finditer(r"([^。；;，,\n]+)([。；;，,\n]*)", text)`；若某段 `group(1).strip()` 为空但 `group(2)` 非空，**把 `group(2)` 拼接到上一条保留分句的 `trailing_sep`**（决不丢弃 `。`/`；`/`;`/`\n`）；
   - 窗口向后延伸仅当 `clauses[end - 1]` 的 `trailing_sep` **不含句界符**（`not any(ch in sep for ch in "。；;\n")`）且 `not tokens_in[end]` 时才继续。
2. **触发/剥离分层与 `tests/test_atlas_workflow.py:1340` 取舍（修正 r1 A-C2 / B-M1 / A-m4）**：
   - 触发门槛 `_AC_INVARIANT_TRIGGER_RE` = 原有 `AC_INVARIANT_PHRASES` + `不受…{0,24}?影响` + `不[做作](?:任何)?(?:修改|改动|变更)` + `不在…范围` + `非…范围` + 裸 `不变`（不含通用 `不(?:...)`）；
   - **剥离正则 `_AC_STRIP_RE` 必须把 `trigger_pat` 放在 `neg_verb_pat` 之前**（防 `不受本次不修改影响` 被拆段）；
   - **针对 `tests/test_atlas_workflow.py:1340`（`("AC-ITEM-001 仅作参考，不新增任何处理逻辑", [])`）给出两套方案供维护者拍板（§5.4）**：
     - **方案 E-1（推荐，零既有测试破坏）**：仅在**括号限定语内**（`（...）` / `(...)`）允许用多字 `不(?:verb1|verb2|...)` 剥离补充说明里的否定动词（例如 #167 原句 `回归基准为既有 AC-1（菜单展开不切换会话）。`、`...（按钮显隐、菜单展开不切换会话，均不受本次焦点调整影响）。`）；括号外的 `仅作参考，不新增任何处理逻辑` 保持认领，`tests/test_atlas_workflow.py:1340` 逐字绿！
     - **方案 E-2（激进，需 DR1 改断言）**：全局窗口剥离均启用多字 `不(?:verb1|verb2|...)`，同步把 `tests/test_atlas_workflow.py:1340` 断言从 `[]` 改为 `["AC-ITEM-001"]`。
   - 单字动词（`调/改/换/删/补/加/拆`）**不进**动态 `不(?:...)`。
3. **放宽 `不受…影响` 间隙上限**：
   - `r"不受[^。；;，,、\n]{0,8}?影响"` → `r"不受[^。；;，,、\n]{0,24}?影响"`。
4. **契约同步**：更新 `rings/facts/reference.md:541` 的分句窗口说明（补充「遇 `。`/`；`/`\n` 即停」及方案 E-1/E-2 的单源指针）。

---

## 3. 改动面清单

| 子案 | 文件 | 改动内容 | 风险 |
|---|---|---|---|
| A (#163) | `_support/bug_backflow.py` | 抽取 `_token_pattern`（仅用于 `conflict["old"]` 非空与 `conflict["new"]` 非空）；`_identifiers` 改 `finditer` span 级纯语法 tag 过滤 + 同引号 `field_value` + 值去噪；removed 弱 token 在 `not executable_files` 按文档聚合 `no_text`、有 `executable_files` 并入 `adapter-proof` evidence | 中 |
| B (#164) | `scripts/atlas_bug.py` | 拆分 `analysis_source`/`decision_baseline`（不含 `decision_paths`）与落盘 `record["source"]`（含 `decision_paths`）；统一 `allow_obsolete=not args.decision_file` | 中 |
| C (#165) | `scripts/atlas_review.py` | `_staged_candidates` / `_inherit_prior_scope`（含 `L1597`）/ `_incremental_breakdown` / `write_review_request` 透传 `active_task` 并接入 `declared_review_extras`；同步 `_STAGED_SCOPE_RULE_FALLBACK` | 低-中 |
| C (#165) | `shared/independent-review.md` | §10.1 `--staged 应审口径` 单源补齐 `declared_review_extras` | 低 |
| D (#166) | `scripts/atlas_review.py` | `_run_review` 单次计算 `_incremental_breakdown`；`write_dispatch` 落盘 `required_files`/`required_kind`；`load_dispatch` 校验类型；消费前保留空 `selected` 拒绝再校 `required_files ⊆ completed` fail-fast exit 2 | 中 |
| D (#166) | `shared/independent-review.md`、`shared/closeout.md` | 同步 §10.1（派工绑定/增量复审/`--staged 应审口径`）、§10.2（`session` N 描述）与 `closeout.md:159` | 低 |
| E (#167) | `_support/workflow_plan.py` | 保留分隔符流（空白分句分隔符回并）、窗口止于句界；触发/剥离分层（按 E-1 括号内或 E-2 全局）；`不受…影响` `{0,8}` → `{0,24}` | 低 |
| E (#167) | `rings/facts/reference.md` | `L541` 分句窗口说明同步 | 低 |
| 台账与测试 | `tests/test_bug_backflow.py`、`tests/test_atlas_review.py`、`tests/test_atlas_workflow.py`、`shared/gates.md`、`DESIGN.md`（预分配 `D245`）、`docs/map/*`、`CHANGELOG.md`、installer golden（**必重录**，独立提交） | 单测 + 变异钉 **`M439–M443`**（当前上限 `M438`，`DESIGN.md` 已至 `D244`）+ `sync_artifacts.py` 三层联动 + `CHANGELOG.md` `[Unreleased]` | 低 |

**明确不碰**：`shared/global-rules.md`、`DESIGN.md` D240/D214/D228/D241、`tests/test_bug_backflow.py` 现有 M394/M427/M431 断言、`scripts/cli_review_convert.py`。

---

## 4. 验收断言与预分配变异钉（`M439–M443`）

当前上限核实：`〔数:变异编号上限=M438〕`，`DESIGN.md` 末条 `D244`。

1. **M439（子案 A / #163，`tests/test_bug_backflow.py`）**：
   - 测试断言：removed 行含 `CPULimit: "1"`、``Params: `{"k":"v"}` ``、`` `json:"region"` `` 不产逐字替换冲突；同行含 ``mode: "strict" `json:"mode"` `` 不误伤 `mode`；`conflict["old"]` 非空时词边界唯一替换与闭合（独立构造 `old="1"` + 文档含 `1001` 与独立 `1`，避免被弱 token 过滤掩盖），`conflict["old"]=""` 自由锚保持逐字匹配，`conflict["new"]="E_FOO"` 不被 `E_FOO_BAR` 蒙混；2 次独立 `E_OLD` 仍拒绝。
   - 变异注入：`_apply_transaction` `L1029`/`L1069` 退回 `text.count` / `in text` ⇒ 红。
2. **M440（子案 B / #164，`tests/test_bug_backflow.py`）**：
   - 测试断言：暂存文档 `doc` 同时命中 `confirmed` 标识符与 `pending` 移除冲突 → 纯分析 `source_sha256` = S1 → 带 `--decision-file`（基于 S1）跑通过并落 `applied` + `validate_backflow` 通过；M394/M427/M431 保持全绿。
   - 变异注入：`atlas_bug.py` 恢复 `analysis_artifacts = existing_artifacts | decision_paths` ⇒ 双影响文档用例红。
3. **M441（子案 C / #165，`tests/test_atlas_review.py`）**：
   - 测试断言：变更/缺陷卡暂存 1 个代码文件 + 4 个 `declared_review_extras` 文件 → `_staged_candidates(..., active_task=task)` 与 round ≥ 2 `_inherit_prior_scope` 均剔除 4 个豁免产物；`active_task=None` 与损坏 `record.json` 安全回落。
   - 变异注入：`_staged_candidates` 摘掉 `declared_review_extras` 过滤 ⇒ 派工候选含 `record.json` 红。
4. **M442（子案 D / #166，`tests/test_atlas_review.py`）**：
   - 测试断言：round 1 `session` 派工 `review-dispatch.json` 含 `required_files`；`cli.json` 缺 `selected[]` 仍 exit 2（守 `test_session_resume_same_round_same_candidate`）；`selected`/`completed` 漏 1 个 `required_files` 成员 → exit 2 + `review_artifact_incomplete` + 点名缺失 + 无 `review.json` + 未归档 `cli.json`；原地补齐后同 round exit 0；`tests/test_atlas_review.py:467` 更新为新契约并补旧派工回落 `scope_stale` 用例。
   - 变异注入：摘除 `missing` 前置拦截 ⇒ 漏审 `cli.json` 假 PASS 红。
5. **M443（子案 E / #167，`tests/test_atlas_workflow.py`）**：
   - 测试断言：`"回归基准为既有 AC-1。本次修改菜单样式。"`、`"回归基准为既有 AC-1， ；本次修改菜单样式。"`、`"回归基准为既有 AC-1（菜单展开不切换会话）。"`、`"无新增或修改产品事实层 Rule/AC；回归基准为既有 AC-1（按钮显隐、菜单展开不切换会话，均不受本次焦点调整影响）。"` → `skipped`；`"AC-1 不支持旧格式"`、`"回归基准为既有 AC-1（不切换会话，而是修改超时上限）。"`、`"本次修改 AC-1 的超时上限为 5s。"`、`"AC-1 行为不变，但新增可选字段。"` → 仍认领；方案 E-1 下 `tests/test_atlas_workflow.py:1340` 原样绿。
   - 变异注入：去掉句界停止条件 ⇒ 跨句吞并用例红。
6. **总验证与收口**：
   - 快检：`pytest tests/test_platform_skips.py tests/test_map_anchors.py tests/test_canonical_consistency.py -q`
   - 全量：`ATLAS_TEST_ENV=macos uv run --offline --no-project --python 3.12 --with pytest python3 -m pytest tests/ -q`
   - 门自检：`python3 scripts/atlas_check.py --fast`
   - 装配核对：`python3 tests/test_install_selfcheck.py` + 空目录探针
   - 三层联动：`uv run --offline --no-project --python 3.12 --with pytest python3 scripts/sync_artifacts.py`
   - `CHANGELOG.md` `[Unreleased]` 补行 + 干净临时 worktree 重录 **installer golden**（单独 `chore(installer)` 提交）。

---

## 5. 待维护者拍板点

1. **五子案是否全部落刀**（推荐：**全落**，可单拍剔除任意子案）。
2. **子案 B 的 `allow_obsolete` 策略**（推荐：**维持保守 `allow_obsolete=not args.decision_file`**，守 M427/M431；备选：放开纯 `no_text` 决策收敛非目标 `obsolete`）。
3. **子案 A 的弱 token 处置**（推荐：**复用既有 `no_text` 语义确认签字，不新增 `action="confirmed"` 字段**；备选：新增字段并同步 schema/校验器）。
4. **子案 E 对 `tests/test_atlas_workflow.py:1340`（`仅作参考，不新增任何处理逻辑` → 现判认领）的取舍**：
   - **（推荐）E-1：仅在括号限定语内剥离多字 `不(?:verb)`**——完全修复 #167 原句，同时零破坏 `tests/test_atlas_workflow.py:1340`；
   - 备选 E-2：全局窗口剥离多字 `不(?:verb)`，并同步将 `L1340` 断言改为跳过（`["AC-ITEM-001"]`）。
5. **子案 D 决议记录豁免**：确认子案 D（`session` 漏审由转换后 `scope_stale` 前移为转换前 exit 2 `review_artifact_incomplete`）按「非新增 `atlas_check` 门」豁免 `research/decisions/`，或要求补一份轻版决议记录。
