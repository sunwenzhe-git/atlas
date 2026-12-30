# B 路独立评审报告 — RFC-20261230-01（issues #157–#160 流水线修复）r1

> - 评审对象：`proposals/RFC-20261230-01-issues-157-160-pipeline-fixes.md`（r1，全文 474 行）
> - r1 冻结哈希核对：`shasum -a 256` 实测全值 `b8a52b2a2376d975596d79f6b25368a698828576e3df5c037d3c71f5d62de0e0`，前 16 位 `b8a52b2a2376d975` **与派工单一致（匹配）**
> - 基线：`95f7e1a`（实测 `git rev-parse HEAD` = `95f7e1abe0d692664db5431ef51fdc4187607c8d`，匹配）
> - 角色：**B 路独立评审者（最小性 / 契约一致性 / 可落地 / 测试与门覆盖；兼反方视角）**，fresh context，与 A 路互不可见
> - 日期：2026-12-30
> - 只读纪律：全程未修改仓内任何文件、未在仓内落任何缓存或临时文件；代码/契约/测试联动模拟与变异探针全部在 `/tmp` 独立 `git archive` 沙箱与临时目录进行（带 `PYTHONDONTWRITEBYTECODE=1` / `-p no:cacheprovider`），临时沙箱已清理。评审前后仓内 `git status --short` 逐字一致，均为开工前预存的 `M .gitignore`、`M duty-review/QUEUE.md` 与未跟踪 RFC 本体。

---

## 1. 独立复述

四个 issue（#157 多卡同树收口指引断点、#158 AC 参照句误认领、#159 归档账本未跟踪与合并后快检误给 revert、#160 `atlas report` 凭据探测与离线出口歧义）维护者已分别拍板选定四个推荐方向，方向本身不在本轮推翻范围内。本 RFC 的总路线是在既有裁决框架内做根因对齐：A 不动新鲜度门与封口门，改派工单候选口径、实审提示与指针段；B 在 D-2 窗口判定框架内扩参照短语与有界否定正则、守 D-1 域口径；C 只做归档 `git add` 显式提醒不自动暂存，并按合并前快检基线差集收窄合并后快检的 FAIL/撤销提示触发面；D 保留默认凭据链并补 `GIT_TERMINAL_PROMPT=0`、四个开关与 0/1/2 三态出口和离线补传闭环。经逐文件实读、运行时代码推演与 `/tmp` 隔离沙箱实测，四案的主逻辑均可落地：A 剔 `.atlas/tasks/` 是必要配套、B 正则组合在全部探针上仿真结果正确、D meta 头转义与补传机制可跑通、离线 `uv` + Python 3.12 + pytest 联动链可用。但 RFC 内有多处会导致既有测试必红、Red First 假绿/错红或测试污染源仓的具体缺陷，以及若干门册派生行、`VETO_WORDS` 宣称 sweep、`closeout.md` 步骤 3 人工审批与 §4.5 触发核对的遗漏或自相矛盾。这些问题均可在不改变维护者已拍板四方向的前提下于 RFC 文本内精确修正。

## 2. 裁决结论

**修后通过**

理由：四个已拍板方向本身自洽且能闭环（不动 D240/D214/D241/D228 与默认凭据链成立），但 RFC 的 B 文案改动必红既有测试且证据失实、B 测试夹具 AC 编号错配使 Red First 失效，以及 D 测试隔离、契约单源字面、`VETO_WORDS`、步骤 3 人工审批与 §4.5 核对等 Major 缺口必须先按下列清单修进 RFC 并经 r2 复核确认后再落刀。

---

## 3. Findings 清单

### Critical / Blocker

#### B-C1 · B 把 WARN 文案改为「不变/参照声明」必红既有测试 `:1242`，且 RFC 声称「无单测断言」失实

- **问题**：RFC §2.1 B.2（`:215`）将 `_warn_skipped_acs` 文案从「被判为不变声明」改为「被判为不变/参照声明」；§2.3（`:352`）声称「`_warn_skipped_acs` 的 `不变/参照声明` 文案变化已全仓 grep 确认无单测断言该子串」。该 grep 查的是**新词**而非**旧词**，漏掉了既有断言旧子串 `"不变声明"` 的测试。
- **证据**：
  - `tests/test_atlas_workflow.py:1242`：`assert "AC-AAA-001" in proc.stderr and "不变声明" in proc.stderr`（属既有 `test_plan_skips_invariant_declaration_ac`，`:1233`）。新串 `不变/参照声明` 不含连续子串 `不变声明`。
  - `/tmp` 沙箱实测：仅将 `_support/workflow_plan.py` 该处改为 `不变/参照声明` 后跑 `pytest tests/test_atlas_workflow.py -k "test_plan_skips_invariant_declaration_ac or test_plan_ac_claim_window_rule"`，输出 `1 failed, 28 passed`（红在 `test_atlas_workflow.py:1242` 的 AssertionError）；改回含连续子串的 `不变声明/参照声明` 后 `1 passed`。
- **影响**：按 RFC 字面落刀必使既有绿测试变红；且基于错误的「无断言」核查结论做了未授权文案改动。
- **具体修法建议**（直接替换 RFC `:215` 与 `:352` 相关句）：
  - `_warn_skipped_acs` 中段子串改为 `被判为不变声明/参照声明，未计入本卡 acs`（保留 `"WARN（AC 认领）"` 前缀、连续子串 `"不变声明"`、`"未计入本卡 acs"` 与「若本卡确需认领，请把认领单独写一行」指引）⇒ 既有 `:1242`（正断言）与 `:1405`（`"不变声明" not in proc.stderr` 负断言）均零改动保持绿，无需修改既有测试。RFC `:352` 改为「保留 `不变声明` 连续子串，既有 `test_atlas_workflow.py:1242` / `:1405` 措辞钉零改动守恒（沙箱实测绿）」。

#### B-C2 · B 测试探针用 `AC-ITEM-001/002` 配 `_plan_with_body` 致 Red First 假绿/错因红，且引用了不存在的测试名

- **问题**：
  1. RFC §3 B.1（`:397`）新增参数化测试用 `AC-ITEM-001`（及多 AC 句里的 `AC-ITEM-002`）并紧邻 `test_plan_ac_claim_window_rule` 组织；§3 B.2（`:398`）写「及 issue #158 原句（含真实已知 `AC`）」但未把原句/上表的 `AC-ITEM-001` 映射到夹具里真实存在的 AC。若与 `:1284` 一样把这些句喂给 `_plan_with_body`，AC token 根本不在 `plan` 的候选集里。
  2. RFC `:396` 写的既有测试名 `test_plan_ac_claim_phrase_constants` **不存在**。
  3. RFC `:398` 断言「stderr 不含针对该 AC 的『未被任何组认领』矛盾 WARN」在单卡 `_plan_with_body` 路径恒真（无区分力）。
- **证据**：
  - `tests/test_atlas_workflow.py:1221-1230` `_plan_with_body` 真实存在，签名 `(tmp_path: Path, body: str, *, metadata: dict[str, str] | None = None) -> tuple[subprocess.CompletedProcess, dict, dict]`，内部先 `make_clean_project(tmp_path)`（`:44-50` 只写 `home-facts.md` 的 `AC-HOME-001`），再写 `aaa-bbb-facts.md`（`AAA_FACTS` = 只有 `AC-AAA-001`，`:1217-1218`），返回 `(proc, task, payload)` 三元组（`payload = json.loads(proc.stdout)`）。
  - `_support/workflow_plan.py:459-461` 单卡路径候选 `known_acs = scan_known_acs(root)` 后传 `_mentioned_acs(text, known_acs)`；`_ac_claim_skips`（`:593-595`）`present` 为空即直接返回 `[]`。因此 `AC-ITEM-001`/`AC-ITEM-002` 在这些探针句里既不产生 `task["acs"]` 也不产生 `skipped_acs`：SKIP 例改前即 `[] == []` **假绿**（拿不到红），CLAIM 例改后仍因 AC 未知而 `[]` 而假红/漏认领测试失效。
  - 真实常量测试名 = `test_ac_claim_closed_sets_are_code_constants`（`tests/test_atlas_workflow.py:1289-1317`；含 `:1307` `AC_INVARIANT_PHRASES` 唯一性断言与 `:1316` 否定短语剥离后无动词断言——已核新增 9 短语无重复、该测试守恒可过）。
  - `_warn_unclaimed_acs`（`workflow_plan.py:651-665`）仅在 split 分支 `:540` 被调用，单卡分支 `:458-465` 不调用。
- **影响**：本批 B 的核心 Red First 断言在红阶段根本不触发被判缺陷（纯假绿或错因红），违反 `closeout.md` 步骤 4 A 档第 2 条与 `atlas-issue-fix` §3.2「红必须是真实断言失败且证明缺陷」的硬纪律。
- **具体修法建议**（替换 RFC `:396-399`）：
  - 把 `:396` 的 `test_plan_ac_claim_phrase_constants` 改为 `test_ac_claim_closed_sets_are_code_constants`（`tests/test_atlas_workflow.py:1289`）。
  - B.1 拆成两层写死，不混用：
    - **纯函数参数表**（新增 `test_plan_ac_reference_and_negation_skips`，直接调既有 `_support.workflow_plan._ac_claim_skips(body, ["AC-ITEM-001", "AC-ITEM-002"])`，断言 `[i["ac"] for i in got]` 等于期望 skipped 列表）：此处可用 `AC-ITEM-001/002`，因为 `candidates` 显式传入。全部 16 条探针（§1.2 表 SKIP/CLAIM + `:397` 额外边界）我已用 RFC 提议的正则与既有 `_AC_CLAUSE_RE`/`_AC_CLAIM_VERB_RE` 在 Python 中实际仿真：**16/16 全部符合预期，多 AC 句 `修改 AC-ITEM-002，回归基准为既有 AC-ITEM-001` 实得 skipped `["AC-ITEM-001"]`、认领 `AC-ITEM-002`**。
    - **端到端落卡参数表**（走 `_plan_with_body` 的新测试，或并入 B.2）：必须把探针中的 `AC-ITEM-001` 替换为夹具已知 AC `AC-AAA-001`、多 AC 句第二个替换为 `AC-HOME-001`，并明确断言 `task["acs"] == expected_claimed` 与 `[x["ac"] for x in payload["skipped_acs"]] == expected_skipped` 双向非空对照（纯函数层已测多 AC 时，端到端多 AC 可只保留一条双已知 AC 样例）。
  - B.2 替换为精确可执行规格：
    ```python
    body = ("无新增或修改产品事实层 Rule/AC；验收以 items.md R-01 与本稿 §三 为准，"
            "回归基准为既有 AC-AAA-001（列表项既有行为均不受本次修改影响）。")
    proc, task, payload = _plan_with_body(
        tmp_path, body,
        metadata={"affected_domains": "", "affects_global_fact": "否",
                  "fact_snapshot": "无"})
    assert task["acs"] == []
    assert task["affected_domains"] == []
    assert [x["ac"] for x in payload["skipped_acs"]] == ["AC-AAA-001"]
    assert "WARN（AC 认领）" in proc.stderr and "AC-AAA-001" in proc.stderr
    ```
    （`metadata` 渲染规则见 `make_requirement_root` `:1923-1924`：`f"**{key}**：{value}"`；补 `fact_snapshot: 无` 可同时消掉变更包元数据缺项噪声 WARN，不消也不影响上述断言。）删去单卡恒真的「不含未被任何组认领 WARN」断言，或把它标注为附带冗余检查而非主要判据。

---

### Major

#### B-M1 · D 调用 `mod.main()` 的测试未规定 `--root <tmp_path>` 隔离：会在源仓根新建未登记顶层 `product/` 触发仓库面门红，并有同秒文件计数坑

- **问题**：RFC §3 D.1–D.4（`:407-410`）设计 `mod.main()` 进程内测试（monkeypatch `sys.argv` 与模块属性），全程只写「`main()` 在 `--offline` 下运行…目标文件生成…目录无文件生成」，**从未写 `--root <tmp_path>` 参数或 `monkeypatch.chdir(tmp_path)`**。
- **证据**：
  - `scripts/atlas_report.py:151` `--root` 缺省 `"."`；`:101` `save_offline` 写 `load_layout(root).reports_dir`（`_support/layout.py:287-288` = `<root>/product/atlas-reports`）。
  - 源仓根当前**无** `product/` 目录；`docs/governance/repo-surface.json` 的 `top_level` **不含** `product`（实测 `'product' in d['top_level']` 为 `False`），`.gitignore` 也不忽略 `product/` 或 `atlas-reports`。`repo_surface.py:70-82,154` 把未登记顶层目录判为违规，`atlas_check` 以 strict 接线。
  - `save_offline`（`:106-115`）在同秒同名时用 `-2`、`-3` 后缀排他新建。M438 测试在同秒连续跑「无 token」「网络异常」「显式 `--offline`」三次会产生 3 个文件；`--dry-run` 断言「目录无文件生成」若前面测试未隔离 `--root` 会读到别的用例留下的文件。
- **影响**：任一漏传 `--root` 的用例都会在源仓根落 `product/atlas-reports/*.md`，直接污染工作树并可能把 `repo_surface`（进而 `atlas_check --fast`）判红；不按目录增量或 JSON `path` 断言会误红。
- **具体修法建议**（补进 RFC §3 D 测试总约束，置于 `:407` 前）：
  - 统一测试 helper（本文件内小函数，非共享抽象）：`_run_main(mod, monkeypatch, capsys, tmp_path, *argv) -> tuple[int, str, str]`，内部构造 `["prog", "--root", str(tmp_path), *argv]` 经 `monkeypatch.setattr(sys, "argv", ...)` 调 `mod.main()`，外层按 RFC 已写规则把 `SystemExit` 包装为 `AssertionError`，返回 `(rc, out, err)`。所有模式（含 `--dry-run` 与 `--sync-offline`）一律走该 helper 或显式带 `--root str(tmp_path)`。
  - 离线落盘文件定位：优先用 `--json` 解析返回的 `payload["path"]`（或 `tmp_path / "product" / "atlas-reports"` 下 `glob("*.md")` 的前后集合差），禁止假设目录里只有 1 个文件；`--dry-run` 断言 `not (tmp_path / "product" / "atlas-reports").exists()`。

#### B-M2 · D 离线补传契约有三处规格缺口：`kind` 漏必填校验与退出方式冲突、模式前预构造 body、回写失败被误称「可安全重试」

- **问题**：
  1. RFC `:311` `read_offline_file` 只要求 meta 含非空字符串 `title`、`delivery_status`，漏了 `kind`；但 `:324` 与 `:326` 直接用 `meta["kind"]` 并校验 `kind ∈ KINDS`。同时 `:409` 规定坏 meta 文件测试直接断言 `main(...) == 2`（整数返回），而 `:298` 互斥参数用 `parser.error`（抛 `SystemExit(2)`）——若实现者把 `kind` 非法也写成 `parser.error`，`main() == 2` 断言会因 `SystemExit` 逃逸而 Error。
  2. `scripts/atlas_report.py:154-155` 现版在模式分支前无条件调 `format_markdown(args.title, ...)`。若保留这一顺序，`--sync-offline` 下 `args.title`/`args.conflict` 已是 `None`（`:296` 改 `default=None`），会白组一份标题为 `"None"` 的 `body`；若 `--offline`/默认分支调 `save_offline` 不传 `kind`/`trigger`，新加的默认参数 `kind="design-conflict", trigger="auto"` 会让 `--kind bug --trigger user` 落盘文件的 meta 与正文里的类别/来源不一致（补传后标签错用 meta 的类别）。
  3. `:324` 表格称 `--sync-offline`「发送异常或无 token `1`（文件保持 `offline_pending` 可安全重试）」：未区分「POST 未成功」与「POST 已成功但 `mark_offline_synced` 写盘失败」。后者文件仍是 `offline_pending`，照文案重试会**再建一个 GitHub issue**。
- **证据**：`scripts/atlas_report.py:100-136`（`save_offline` 签名与 `send_github_issue` 内部拼 `f"[{kind}] {title}"`、`labels`）、`:139-174`（`main` 结构）；RFC `:310-314`、`:324`、`:326`、`:409`。
- **影响**：边界 meta 缺 `kind` 时 `KeyError` 裸崩（或错误类型与测试断言不符）；非默认 `kind`/`trigger` 的离线补传标签错配；极低概率但真实存在的重复公开投递窗口被文案误导。
- **具体修法建议**（补进 RFC §2.1 D.3/D.4）：
  - `read_offline_file` 的 meta 校验写全：必须是 dict、`title`/`delivery_status`/`kind` 均为非空字符串、`kind in KINDS`（不在闭集直接抛 `ValueError`，不在纯函数层调 `parser.error`）。`--sync-offline` 分支在 `main()` 内统一 `try ... except (OSError, UnicodeError, ValueError, KeyError)` 打印原因（stderr）并 `return 2`；`delivery_status == "synced"` 分支直接 `return 2`（输出里用 `meta.get("issue_url", "")`），不用 `parser.error`。只有 `--offline`/`--dry-run`/`--sync-offline` 互斥与非 sync 模式缺 `--title`/`--conflict` 走 `parser.error`（`SystemExit(2)`，与 RFC `:409` 末句一致）。
  - `body = format_markdown(...)` 移入 `--dry-run`、`--offline`、默认三个分支内计算（`--sync-offline` 不调用 `format_markdown`，直接用文件正文）。这三处调 `save_offline(root, title, body, kind=args.kind, trigger=args.trigger)` 显式传齐 `kind`/`trigger`。
  - `--sync-offline` 里把 `send_github_issue` 与 `mark_offline_synced` 分开 try：`send_github_issue` 异常 ⇒ stderr 报错 `return 1`（meta 未动，确实可安全重试）；POST 成功后 `mark_offline_synced` 若 `OSError` ⇒ stderr/文本打印「已上云 `<issue_url>`，但本地离线文件状态回写失败，请勿重投，请人工核对后在 meta 标记或按 `issue_url` 处理」并返回 `1`（`--json` 时输出单行 `{"delivery": "remote", "issue_url": ..., "synced_from": ..., "state_written": false}`）。测试补一条 monkeypatch `mark_offline_synced` 抛 `OSError` 的断言（rc=1、发送仅 1 次、输出带已上云警示），放批末补强即可。

#### B-M3 · `reference.md:541` 改法只改前半句，留下「两个闭集」与「两常量」自相矛盾的字面分叉

- **问题**：RFC `:216` 写把「窗口命中精确不变短语」更新为「窗口命中不变 / 非范围 / 参照否定短语（闭集与有界正则见代码 `AC_INVARIANT_PHRASES` / `AC_INVARIANT_EXTRA_PATTERNS` 两常量，本表不抄词表）」，其余保留。
- **证据**：`rings/facts/reference.md:541` 原文紧跟其后的括号是：`（两个闭集以 _support/workflow_plan.py 的 AC_INVARIANT_PHRASES / AC_CLAIM_VERBS 常量为唯一真相源，本表不抄词表；含动词的不变声明仍认领——…）`。原文已有「两个闭集」「`AC_INVARIANT_PHRASES` / `AC_CLAIM_VERBS`」「本表不抄词表」，若只替换前半句并另加「两常量」，同一括号内会出现两套常量清单与两种计数（外加漏掉 `AC_CLAIM_VERBS` 的正文动词闭集）。另原文「含动词的不变声明仍认领」在扩了参照语义后宜同步为「含肯定动词的不变/参照声明仍认领」。已 grep 确认无测试断言 `:541` 该句。
- **影响**：契约正文内部字面矛盾（同一来源两套常量），且把代码里 3 个判据常量缩成「两常量」漏掉动词表。
- **具体修法建议**（整段精确替换 `:541` 中 `**AC 认领按分句窗口判定**` 之后那一括号片段）：
  - 将原文「窗口命中精确不变短语 ∧ 剥离不变短语后不命中肯定认领动词 ⇒ **不认领**（两个闭集以 `_support/workflow_plan.py` 的 `AC_INVARIANT_PHRASES` / `AC_CLAIM_VERBS` 常量为唯一真相源，本表不抄词表；含动词的不变声明仍认领——宁多认不漏认」替换为：
    `窗口命中不变 / 非范围 / 参照否定词表或有界正则 ∧ 剥离命中段后不命中肯定认领动词 ⇒ **不认领**（词表、有界正则与动词表分别以 `_support/workflow_plan.py` 的 `AC_INVARIANT_PHRASES`、`AC_INVARIANT_EXTRA_PATTERNS`、`AC_CLAIM_VERBS` 三个代码常量为唯一真相源，本契约不抄词表；含肯定动词的不变/参照声明仍认领——宁多认不漏认`
  - 其余（窗口边界、`**残余如实**：未收进动词表的修改措辞…`、`skipped_acs` + WARN、不写 `task.json` 等）原样保留；全文件行数不变（630 行）。RFC B.2 的「闭集与有界正则见代码…两常量」重复插入句删除，合并到上面唯一一处括号内。

#### B-M4 · 收口步骤 3 人工审批被漏写/误写成「步骤 3 独立代码审查」，且缺步骤 4 A 档与判据类审查报告两必填字段

- **问题**：RFC `:474` §7 计划只写「步骤 3 独立代码审查」，全文未提 `closeout.md` 步骤 3 的人工审批档位与「永远人工路径」，也未列步骤 4 A 档七检查点自查与 `independent-review.md` §10.4 的判据类改动报告两必填字段。
- **证据**：
  - `shared/closeout.md:28`（改契约触发步骤 3）、`:73-91` 步骤 3 正文：定档按改动路径与语义非自述；**高风险** = 「流水线核心规则变更」，须 ≥2 位人工复核（单人维护团队降级 = **1 位人工 + 独立 fresh-context 审查者复核**）+ 负责人确认可逆性（不能一步 revert 的起草撤销步骤随落主干提交说明落盘）；`:83-90` **永远人工路径**第 5 条明列 `shared/*.md / rings/*/reference.md`：「无论任务类型为何，严禁 Agent 自动代勾放行，必须由人工在有头真实浏览器或真实终端亲测复核」，且「Agent 生成的审查通过（即使带 `status=PASS`）永远不算人工审批名额」。
  - `skills/atlas-issue-fix/SKILL.md:121-123` 亦明写「契约/CI/依赖改动会派生步骤 3（人工审批，agent 不得代签）；缺陷修复语义行 4（A 档七检查点）不进派生输出…收口人读表自查」。
  - 我在 `/tmp` 沙箱用本批 §3 全部计划改动文件实测 `python3 scripts/closeout_derive.py --diff-base HEAD`，机器派生输出确实包含 `[人工] 步骤 3 —— 触发：改动触及核心业务链路 / 权限 / CI / 依赖 / 契约`（原文见 §4.12）。
  - 本批计划改 `_support/workflow_plan.py::_ac_claim_skips`（认领判据函数）、`_support/post_merge_check.py`（合并后快检归因判据函数）与 `shared/gates.md:166`（门册判据登记），命中 `shared/independent-review.md:239-242`「判据 / 门 / 校验器类改动」：审查报告必须附 **`真实样本@commit`**（真实仓/既有归档样本路径 + hash，不得实现者现造）与 **`应判不中的反例`**（必须放过且预期通过的输入），缺一按契约不得给 PASS（至多 WARN）。全仓 grep 确认这两个字段在 `scripts/`/`validators/` 无机器检查，`:242` 自标属评审报告面纪律。
  - 区分提示：维护者本次拍板与「四案修本 issue」授权已满足 `global-rules.md` §7 用户确认门（`atlas-issue-fix` §2.4），不需要再就方向重复问人；但 §7 授权**不替代** `closeout.md` 步骤 3 的人工亲测复核与人工名额。
- **影响**：落刀后若拿 fresh-context agent 审查报告当「步骤 3 完成」即收口提交，直接违反 `closeout.md` 硬纪律与 `atlas-issue-fix` §5；判据类实现审查报告漏两必填字段按契约只能给 WARN，卡 `finish`（`finish` 只认 PASS）。
- **具体修法建议**（替换 RFC `:474` 中「步骤 3 独立代码审查」并补进 §4.5 或 §7 收口清单）：
  - **步骤 3（人工审批，不可 agent 代签）**：本批触及 `shared/*.md` 与 `rings/facts/reference.md` 命中「永远人工路径」第 5 条，且属流水线规则/门判据变更按**高风险**定档。落刀后必须由负责人在真实终端亲测复核（提供本批可复跑验证清单）并由负责人确认放行（单人维护团队 = 1 位负责人人工复核 + 1 位独立 fresh-context 代码审查者复核，后者满足高风险复核席要求但**不**替代永远人工路径的负责人亲测——即负责人亲测确认 + 独立代码审查缺一不可）；负责人确认可逆性（本批无 schema/数据迁移，代码与契约可 `git revert` 撤销，在落主干提交说明里写明对应 revert 提交与行为回退注意）。上述亲测与可逆性确认结论记 §7（记录人 + 方式 + 可逆性说明）。
  - **步骤 4 A 档**：收口记录逐条对照七检查点（复现路径、Red First AssertionError 红证、最小 diff、边界值——含 D 的 meta 特殊字符/`kind` 缺失与 C 的空 `fails`/基线超时、状态转换、回归范围——§5 与调用方清单、红转绿日志与关闭依据）。
  - **落刀后实例 ⑤ 审查报告**：因 diff 含判据函数与门册判据改动，派工提示明确要求审查者附 `真实样本@commit`（可用仓内真实提交 `95f7e1a` 上的既有真实样本/已落盘真实复现路径，按契约 hash 复跑）与 `应判不中的反例`（如 B 的「修改既有 AC」正认领例、C 的「pre 绿 post 新增红」例、D 的 `--offline` 正常退出 0 例）。

#### B-M5 · `VETO_WORDS` 与宣称 sweep 偏离 `closeout.md:21` 字面且漏列 `self-reporting.md:34` 与 `atlas_workflow.py:24`；D242 锚不豁免否决词

- **问题**：
  1. `closeout.md:21` 触发表明确要求：「改 `DESIGN.md` §12 决策（尤其含「被否：」的行）/ 撤回或收窄某项能力宣称 ⇒ 1（含宣称 sweep）…**否决词同批登记进 `tests/test_canonical_consistency.py` 判据⑦黑名单**」。RFC `:384` 写「非 VETO_WORDS 新词不入黑名单除非确属能力否决词」，未给任何具体否决词，实质回避了表规。本批既改 §12 含「被否」行（D242），又明确收窄两项既有能力宣称（`worktree merge`「红即给撤销/退 1」、`atlas report` 默认降级「0 + 已沉淀」），机器派生步骤 1 也已点名该触发行。
  2. RFC `:379` 只计划改 `self-reporting.md` 参数表（`:64-70`）与 `:74`，漏了同文件 `:34` 与 §15 `:145` 同义的旧宣称「向用户说明已沉淀现场」。
  3. RFC `:287` 只提改 `worktree --no-check` help（`:2604`），漏了同文件 `:23-24` 模块 docstring 用法行「merge 合完自动跑 atlas_check --fast（RFC-20261227-01）：红 ⇒ 退出 1 并给撤销命令」。
  4. 机制陷阱：`tests/test_canonical_consistency.py:355` `VETO_EXEMPT_ANCHORS = ("D77", "D78", "D138", "D139", "D140")`——**D242 不在豁免锚里**，写了 `D242` 的行若含 `VETO_WORDS` 词照样判红；且 `_veto_scan_files`（`:358-375`）扫 `docs/**.md`（含禁手改的生成镜像 `docs/guide/changelog.md`）+ `shared/*.md` + `README.md`。
- **证据**（用仓内真实 `_veto_scan_files()` 逐词实跑，并对拟选词在 `/tmp` 沙箱改完对应行后实测 `pytest tests/test_canonical_consistency.py -k veto`）：
  - `"红时当场出声并给出撤销提示"`：veto 扫面现仅 `docs/guide/quick-start.md:149` 1 处命中（RFC 已计划改该行）；
  - `"静默上报"`：veto 扫面现仅 `shared/global-rules.md:144` 1 处命中（RFC 已计划改该行）；
  - `"已沉淀现场"`：veto 扫面有 **2** 处命中 = `shared/global-rules.md:145` 与 **`docs/innovations/self-reporting.md:34`**——只改 `:145` 不改 `:34` 加此词必红；
  - `"红 ⇒ 退出 1 并给撤销提示"`：veto 扫面 **0** 处命中（旧句在 `patches/project-wiring/agent-pointer.md:21`，不在机器扫面内，靠人工 sweep 与测试守）；
  - 反例词 `"红 ⇒ 退出 1、打印 FAIL 行并给分档撤销提示"` 会命中 `docs/guide/changelog.md:32`（生成镜像，手改即破 `test_guide_changelog_is_generated_mirror`）——**不可**选作 `VETO_WORDS`。
  - 沙箱实测：将上述 4 个可用词加入 `VETO_WORDS` 并同步改写 `global-rules.md:144,145`、`quick-start.md:149`、`self-reporting.md:34`（删去「已沉淀现场」字面）后，`pytest tests/test_canonical_consistency.py -k veto -q` 结果 **`2 passed`**。
- **影响**：按 RFC 现方案收口，要么违反 `closeout.md:21` 黑名单登记义务，要么落刀时凭感觉选词撞上 `changelog.md` 镜像或 `self-reporting.md:34` 导致三件套门红；`self-reporting.md:34` 与 `atlas_workflow.py:24` 还会残留与新规则相反的活口径宣称。
- **具体修法建议**（替换 RFC `:384` 尾段「注意 `closeout.md` 触发表…」整段，并补 `:379`/`:287` 改动行）：
  - 在 `tests/test_canonical_consistency.py` 的 `VETO_WORDS` 末尾追加 4 个精确词（各带一行 `# D242（issue #157/#159/#160）：合并后快检归因与 §15 投递状态宣称收窄` 注释，D 号落刀顺延则同步改）：
    `"红时当场出声并给出撤销提示"`、`"静默上报"`、`"已沉淀现场"`、`"红 ⇒ 退出 1 并给撤销提示"`。
  - 同步把旧宣称改成不含上述词的正向表述：`global-rules.md:144`（去掉「静默上报」，按 RFC `:329` 已拟文即可）、`global-rules.md:145`（已拟文去掉「已沉淀现场」）、`quick-start.md:149`（用 RFC `:194` 新句去掉「红时当场出声并给出撤销提示」）、**新增 `docs/innovations/self-reporting.md:34` 原地改行**（不增删该行数）为「3. **向用户说明**实际投递结果（已上云，或仅落本地未上云及补传方式），并给出当前阶段的最优临时推进方案 —— 既不停工，也不假装没有冲突。」
  - `scripts/atlas_workflow.py:25` 模块 docstring 原地改（主会话核实原句在 `:25` 非 `:24`，保持行数不变）为「merge 前采基线快检，合完按差集归因：本次合并新引入/加重失败 ⇒ 退出 1 并给撤销命令；纯存量未变失败 ⇒ 退出 0 不给撤销建议；JSON 模式输出为对象即『已合上』」，`:2604` `--no-check` help 同步口径（去掉旧「红则退出 1 并给撤销命令」绝对化句）。
  - 收口宣称 sweep 表逐条列出非扫描面命中（`patches/project-wiring/agent-pointer.md:21`、上述两个 py docstring/help）与历史锚（`CHANGELOG.md:30`、`docs/guide/changelog.md:32`（镜像由根 CHANGELOG 剥 `[Unreleased]` 派生，实测新增 `[Unreleased]` 后镜像仍逐字节相等，`docs/guide/changelog.md` 不手改））的「宣称已改 / 历史保留」判定。

#### B-M6 · §4.5 触发核对未按模板给出结论与计划面原始输出、漏分析 D、错写同根归纳段/条数，`bugs.md` 处置段自相矛盾

- **问题**：RFC §4.5 触发核对原稿未给结论与映射表、漏 D、写「6 个段首归纳」及 `bugs.md` 摇摆段（详见原审记录）。本评按 `RFC-20261229-02` 口径独立核对结论与映射表见本文件 §4.12 与 RFC §4.5（r2 已按此替换），要点为：
  - `duty-review/bugs.md` 现有 5 个含 `- 同根归纳` 的段、共 **8 条** `- 同根归纳` 行（行号 `9, 10, 16, 17, 19, 30, 37, 46`）；`## 图谱通道`（`:40`）为退役标题段、无 `- 同根归纳` 行。
  - D155 校的是日期不晚于**当日**（`README.md:33`），无「冻结基准日」说法（`RFC-20261227-01` 当时说的基准日指该次函数测试内冻结常量口径，通用规则以 README 为准）；本批不往 `bugs.md` 写任何新条目。
  - 三种行格式区分：新 bug 条目（带 `〔日期…｜状态…｜族…｜证…〕`）、`- 留出验证：RFC-… / REVIEW-…` 指针行（无状态/无日期/无 `#NN`）、修复散文行，不混写。

#### B-M7 · C-1 `git_add_reminder` 的 JSON 路径与 stderr WARN 规格前后矛盾；`cmd_finish` 须传相对 `archive_dir`

- **问题**：
  1. RFC `:234` 规定 `cmd_finish --json` 有提醒时往 `stderr` 打一行 `WARN: ...`，`:238` 对 `cmd_archive` **没有**规定 stderr WARN；但 `:405` C.5 测试写「`cmd_finish --json`（或 `archive --json`）有提醒时 stdout 仍能 `json.loads` 且 stderr 含 WARN」——若实现者选括号里的 `archive --json`，stderr WARN 断言必败。
  2. `:405` 写「断言 `res.get("archive_index_reminder")` / `archived.get("git_add_reminder")` 非 None」两个键路径都错：函数名是 `archive_index_reminder` 但 `res` 里**没有** `archive_index_reminder` 键；`cmd_finish --json` 是 `payload["archived"]["git_add_reminder"]`（`archived` 是 dict）；`cmd_archive --json`（`atlas_workflow.py:2160`）输出 `{"archived": moved}` 其中 **`archived` 是 list**，提醒在各元素 `item.get("git_add_reminder")`。
  3. `:234` 写 `archive_index_reminder(root, str(archive_dir))`：`cmd_finish:1884` 的局部变量 `archive_dir = (res.get("archived") or {}).get("path")` 是**仓相对 posix 字符串**（`archive_task:1211` 产生），而紧随的 `archive_path = root / str(archive_dir)`（`:1886`）是绝对 Path 且只在 `if archive_path.is_dir():` 内保证使用。若实现者误传 `archive_path`（或 `root / archive_dir`），`rem["path"]` 与 `command` 会变成绝对路径，与「可粘贴的仓相对命令」口径不符。
- **证据**：`scripts/atlas_workflow.py:1884-1896`、`:2141-2165`；`_support/workflow_finish.py:1211`（`"path": str(dest.relative_to(root))`）、`:1219-1236`（`_reindex_archived_card` 原位修改 `archived`/`info` dict）、`:1239-1241`（`record_delivery` 写 `delivery.json`）。C-1 计算点放在 `record_delivery`（`:1889`）之后、`if args.json:`（`:1895`）之前是正确的，届时 `delivery.json` 已落盘会被 `ls-files --others` 查到；`cmd_finish` 之后 `:1898-1988` 只 print 不再写归档目录文件，提醒不会漏项。
- **影响**：按任一括号分支或字面键名写测试都会假红；绝对路径泄进 `command` 降低可移植性。
- **具体修法建议**（精确替换 RFC `:234` 与 `:405` 相关句）：
  - `:234` 写清：在 `if archive_dir:` 块内 `record_delivery` 之后（与 `if archive_path.is_dir():` 同级，确保 `rem` 块外预置 `None`），调用 `archive_index_reminder(root, archive_dir)`（`archive_dir` 本身就是 `.atlas/tasks/archive/<YYYY-MM>/<ID>` 相对字符串；函数入口统一 `rel_posix = str(rel_path).replace("\\", "/").strip()` 归一 `/`），非 None 时 `res["archived"]["git_add_reminder"] = rem`；文本模式在 `:1919` `归档：` 行之后加打提醒行，`--json` 模式 stderr 打 `WARN` 且 stdout 保持 `json.dumps(res, ...)` 纯 JSON。
  - `cmd_archive`：在 `:2153` `_reindex_archived_card(...)` 后、`:2155` `moved.append(...)` 前写 `rem = archive_index_reminder(root, info.get("path") or "")` 且 `if rem is not None: info["git_add_reminder"] = rem`（这样 `:2155` `{**info}` 自动带入 `moved`）；文本分支 `:2164` 行后按 `item.get("git_add_reminder")` 打印提醒。最小做法：`cmd_archive --json` 不打 stderr WARN（JSON 字段已承载），文本模式打提醒行。
  - `:405` 测试断言精确化（分两条写，不混括号）：
    - `cmd_archive --json`（低成本主选，见 §4.8 末段）：`payload = json.loads(p.stdout)` ⇒ `items = [i for i in payload["archived"] if i["id"] == uid]`，`rem = items[0].get("git_add_reminder")`，断言 `rem["command"] == f'git add -- "{rel_dir}"'` 且 `rel_dir` 为仓相对路径；文本模式 `run(root, "archive", ...)` 断言含 `git add --` 提醒行；全量 `git add -- <rel_dir>` 后再次直调返回 `None`。
    - `cmd_finish --json`（若要覆盖 stderr WARN）：断言 `json.loads(p.stdout)["archived"].get("git_add_reminder")` 非 None 且 `p.stderr` 含 `WARN` 前缀提醒；不在 `cmd_archive` 上断言 stderr WARN。

---

### Minor

#### B-m1 · `post_merge_check` 与 `archive_index_reminder` 新键最小性：删 `suppressed_revert`（及可选 `count`），保留 `introduced_fails`/`pre_existing_fails`/`rows_parsed`

- **问题**：RFC 在 `pmc` 上新增 `introduced_fails` / `pre_existing_fails` / `suppressed_revert` 并在 `run_check` 新增 `rows_parsed`，另给 reminder 加 `{path, count, files, command}` 四键。其中存在纯派生冗余键。
- **证据**：按 RFC 真值表，「纯存量红被抑制」分支 ⟺ `status == "ok" and bool(pre_existing_fails)`（因为 `status="ok"` 正常绿分支 `pre_existing_fails=[]`，只有抑制分支在 `status="ok"` 时 `pre_ex` 非空）。另外 `post.get("rows_parsed") is True` 在 `post_fails` 非空下逻辑冗余，但 `pre.get("rows_parsed") is True` **不可省**——`run_check` 在 `rows is None` 且 `returncode==0` 时返回 `status="ok"`（`:110-114`），没有 `rows_parsed` 会把非 JSON 输出误判为可信全绿基线！`count` 恒等于 `len(files)`。
- **修改建议**（r2 已采纳）：
  - 删 `suppressed_revert` 键：`cmd_worktree` 分支写为 `if pmc["status"] == "FAIL": ... elif pmc.get("status") == "ok" and pmc.get("pre_existing_fails"): pmc["revert_hint"] = {"case": "pre_existing_only", ...} else: ...`；测试断言同步改为 `status == "ok" and pre_existing_fails == [...]`。保留 `introduced_fails`、`pre_existing_fails`、`rows_parsed`。
  - `archive_index_reminder` 返回 `{path, files, command}`（打印处用 `len(rem["files"])`），`git diff` 子命令加 `--no-ext-diff`（`["git", "-c", "core.quotePath=false", "diff", "--no-ext-diff", "--name-only", "-z", "--", rel_posix]`）防外部 diff 驱动挂住。

#### B-m2 · 门册「只改两行」与实际派生重写 5 行不符；`:166` 手抄 `13 条` 与 M 钉 docstring 挂载位置需写死

- **问题**：手工编辑只原地改 `:161` 与 `:166` 两行，`sync_artifacts.py` 另自动重写既有派生占位行 `:59`（`test_atlas_review.py` 用例数）、`:64`、`:65`（两行均有 `test_atlas_workflow.py` 用例数），实际 `git diff` 共 5 行属预期（沙箱实测 hunk `@@ -59`、`@@ -64,2`、`@@ -161`、`@@ -166`）。`:166` 右列手抄 `post_merge 族 13 条` 非 `〔数:〕` 占位，改为 `post_merge / worktree merge 族` 去数字化。
- 5 枚 M 钉每枚只在**独立一个** `test_` 函数 docstring 首字符起以 `M43x：` 声明一次（`parametrize` 展开多节点同属一个 AST `FunctionDef` 不重复计；不另在其它函数首段重复写同号），门册右列写各号变异点（详见 RFC r2 §3 变异定义表）。

#### B-m3 · 既有 `post_merge` / `worktree` 测试桩改法与调用计数断言细节

- `_write_check` 只收静态 `fail`；动态桩写法：在 `_wt_project` 后覆盖 `root / ".atlas" / "scripts" / "atlas_check.py"` 为条件桩并 commit，桩内 `fail = (Path(sys.argv[sys.argv.index("--root") + 1]) / "new.txt").exists()` 且每次被调往 `root` 外的 `calls.log` 追加一行（`run_check` 子进程 `cwd=root`，直接 `Path("new.txt").exists()` 亦可）；桩输出 JSON 与 `_CHECK_STUB` 同构并 `sys.exit(1 if fail else 0)`。
- 保留原测试函数名与 `:5807` 开头 `M419（...）` docstring 前缀不动。`test_worktree_merge_post_check_red_exits_gate_fail_with_revert_hint`（主干前进 `main.txt` ⇒ 真合并 `case="merge"`，提示 `git revert -m 1`）与 `test_worktree_merge_json_reports_post_check`（主干未前进 ⇒ 快进 `case="ff"`）改动态桩后原断言全保留。
- 调用次数断言一律用增量 `after - before`（普通 merge `== 2`、`--no-check` `== 0`）。既有 14 个相关测试逐一判定：除上述 2 条需改动态桩外，其余 12 条（含 `test_worktree_merge_post_check_ok_and_no_check_skip` 与 `test_worktree_init_and_merge_smoke`）全部不受影响；其它测试文件不走 `atlas workflow worktree merge`。
- `cmd_finish`/`cmd_archive` 提醒测试夹具：`cmd_archive` 在 git 仓只要 `task.json` `status == "completed"`（最小字段参照 `:943-945`），无需 review/freshness 夹具，是**最便宜**入口；`cmd_archive --unit <已完成ID>` 避开 `:2144` 对非 completed 卡向 stdout 打 `跳过` 行。`cmd_finish` 轻量路径：`_git_repo` + `make_clean_project` + `_plan_and_dispatch`（`:3712`）+ `_write_pass_review`（`:698` 写 `schema_version: 3, status: "PASS"`，非缺陷回推 `_scope_matches` `:263-266` 兼容放行）+ 提交使工作区干净（无 `_meta.json` 时 freshness SKIP）即可非 `--force` 通过；另非 git 仓既有 finish 测试（`:352,777`）因无 `.git` reminder 返回 `None` 不受影响。全仓无 `stderr == ""` 类 finish/archive 断言。

#### B-m4 · `scripts/mutation_proof.py` 无参数化 CLI，且 `proof()` 不查「锚点唯一命中」与「AssertionError 红」，无 `try/finally` 保护

- 实读 `scripts/mutation_proof.py`：`main()` 不接参数只跑自检；`proof()` 只查 `mutated != before`、不查 `old` 命中唯一、只判 `rc_red != 0` 不查 `AssertionError`、写变异到还原之间无 `try/finally` 兜底，且 `run_with_clean_pycache` 会删 `root` 下全部 `__pycache__`。
- 采纳修法：四段对拍用带完整守卫的 `/tmp` 驱动脚本执行（不在库内留脚本）：每个变异先 `assert before.count(old) == 1` 再替换 1 处，外层 `try/finally` 保证逐字节还原并核对 sha256 一致，跑前清目标 `__pycache__` 且子进程 `PYTHONDONTWRITEBYTECODE=1`；`run` 在 `/tmp` 临时副本执行（不污染并行会话缓存），断言 `rc_red != 0` 且合并输出含 `AssertionError` 且不含 `ImportError` / `SyntaxError` / `ERROR collecting`，红集节点与预期精确一致；记录每段命令与输出摘要到 RFC §7.2。

#### B-m5 · A 子案抽取与派工细节校准（已实测解析安全性，给出最稳写法）

1. `_staged_candidates` 剔 `.atlas/tasks/` 对 `_conventions_pointers` 的影响范围：仅在 `task_paths` 缺省/不可得分支变化（`task_paths` 正常时原本只取 `inside`）。
2. `_scope_check_lines` 的 `not globs`（`:418`）、`unavailable`/`empty`（`:422-425`）三个早退分支保持在前不动（`tests/test_atlas_review.py:928` 断言无 `paths` 时含 `` 未声明 `paths` ``），`staged=True` 只替换其后 `outside` 非空与 `outside` 为空两段文案。
3. `write_review_request` 在 `args.staged` 时保留现有 `- 模式：...` 与 `- 应审文件：在产物 manifest.coverage.selected[] ...` 两行不动，再按 round 分支追加 `- 应审口径：<纯正文>` 与对应清单/指引（与 A-M1 合流，见 RFC r2）；非 staged 两行原样不动。
4. `_load_staged_scope_rule_text` 先 `m = re.search(r"^###\s+10\.1\b.*$", text, re.M)` 取切片到其后第一个 `^###\s+`（无则到文末）之间文本再匹配 bullet，清洗 `- `/标签后取正文（与 A-m2 合流）。
5. A 测试 4 可用更便宜现成的 `tests/test_atlas_review.py` helper 链（`:801-831` 先例）：`make_project(tmp_path, impl_review=False)` → `init_git(root)` → `stage(root, ...)` 暂存文件 → `run(root, "--unit", "U", "--staged")`（注意若写 `.atlas/tasks/U/task.json` 必须带合法 `requirement_root` 过 `requirement_card_gate`，否则照 `:801-831` 不放 `task.json` 而用无 task.json 路径）→ 读 `_review_request_text(root)` → 按清单写 `cli.json` 复跑 `run(...)` → 断言 `review.json` `review_scope.files` 覆盖两代码文件且封口通过。直调 `write_review_request` 单测需先 `agent_dir.mkdir(parents=True, exist_ok=True)`（`:622` 不自建目录）。`_load_convention_rules_text` 哨兵实测结论：单行 `- **--staged 应审口径**` bullet 放在「约定对照」之前（推荐 `:203` 之后、`:204` 之前）完全安全，不影响 `1./2.` 抽取（四种位置均实测抽出原两条）。

#### B-m6 · `agent-pointer.md:21` 原 worktree 命令写法本身是错的（与 A-m1 同根，已采纳 `--name` 修正，保持 `agent-pointer.md` 29 行不变）

#### B-m7 · installer golden 核对命令与基线欠账清偿顺序（与 A-m6 合流）

- `--record` 与 `--check` 必须同带 `--installer install.py`（`harness.py --record` 跑完整重录，比对时核对只限预期文件哈希/摘要戳增量）。
- 主会话与 A 路实核 HEAD `95f7e1a` 用 `--installer install.py --check` 为 **7 PASS / 1 FAIL**：唯一 `guard-untracked` `run[0]` 第 7 行包摘要戳 `330cf38ee7258668`（基线）vs `2f872bf8bb8bb865`（现包），属前批 `f422d83` 漏重录的**基线摘要戳欠账**（其余 7 场景全 PASS，无行为面差异）。
- 采纳 `RFC-20261229-02` `1e3ad7c` 先例：**先落独立的基线欠账清偿 `chore(installer)` 提交**（在干净 `95f7e1a` 临时 worktree 里 `harness.py --record --installer install.py` 录制，核对只有 `guard-untracked.json` 的该摘要戳行变化后单独提交到 `main`），使基线 `--check --installer install.py` 达 8/8 PASS；随后再做本批实现提交与本批 golden 增量提交（本批 golden 在实现提交后的干净临时 worktree 里 `--record --installer install.py` 录制，diff 只含本批装配载荷哈希与派生 MANIFEST 摘要戳变化，跑 `--check --installer install.py` 8/8 PASS，`behavior` 除预期文案行外无差异）。注：裸 `python3` 跑 `harness.py` 时解释器须 ≥3.12（用 `uv run --offline --no-project --python 3.12 python3 ...`），主会话实测系统 `python3`（3.9）直接跑会在 `sc_fresh` 报 Python <3.10 断言错；用 `uv run --python 3.12` 跑基线 `--check` 复核确认。

#### B-m8 · 基线工作树描述漏记未提交的 `QUEUE.md` 拍板行；D 漏写采纳仓旧副本生效条件与「升级注意」；漏列回 GitHub issue 收尾

- RFC `:13` 更正为「工作树预存 `M .gitignore`（`.trae/mcp.json` 无关本地改动，本批不碰不 add）与 `M duty-review/QUEUE.md`（本批已拍待落刀工单行，属本批，随本批提交入库）」；`git add` 逐路径、永不 `git add -A`。
- `CHANGELOG.md` 现状无 `[Unreleased]` 段（从 `## [v0.7.0-beta.10]` 开始，`---` 在 `:5`）：在 `:5` `---` 后插入 `## [Unreleased]` 与 1 条 `fix` 条目（`---` 保留在该段前），本评沙箱实测 `changelog_guard.guide_mirror_text` 与 `docs/guide/changelog.md` 逐字节相等（`test_guide_changelog_is_generated_mirror` 绿），不手改镜像。
- `CHANGELOG.md` 条目与 D.5 补升级注意：采纳仓须先 `install.sh --update` / `atlas update`（或 `atlas init --update`）刷新 `.atlas` 载荷，并重跑接线（`atlas init` / `apply-wiring`）刷新 AGENTS.md 指针块后新 flags、派工口径与 §15 新文案才生效；`bin/atlas.js:683` 优先调 `<cwd>/.atlas/scripts/atlas_report.py` 旧脚本，未刷新时新 flag 会报 `unrecognized arguments` exit 2。
- §7 收尾补：回 GitHub #157–#160 逐条评论修复摘要、落地提交 sha、测试/变异证据锚与升级注意；推送 / 发版 / 关闭 issue 按维护者明确指令执行（本批先本地提交至 `main`，不把未推送锚写成远端已生效）。

#### B-m9 · 两处文本表述准确性与 §14 正向落笔提醒

- 退出码措辞统一为：「不新增门、无 WARN→FAIL 升格、不引入 `0/1/2` 之外的退出码数字（不采 issue #160 的 `10`）；`atlas report` 为独立 CLI（不受 `workflow_causes` cause 表约束），其默认降级路径首次使用退出码 `1`（原仅用 `0`/`2`）；`worktree merge` 仍只用 `0`/`1`。」
- 代码注释、docstring、`gates.md` 与提交信息只写当前正向判据与不变式，不写纠偏史流水（§13/§14）。
- 计划命令 `--diff-base` 写具体 sha（如 `95f7e1a`），不写 `<base>` 防 shell 重定向误读。

---

## 4. 已核实无误与工具链验证记录（实测确认事实）

（以下为本评在 r1 期间亲自实跑验证的事实摘要，全部在 `/tmp` 沙箱或只读模式下完成；完整原始记录中的关键结论如下，r2 复核结果见文末追加节。）

### 4.1 哈希、基线、工具链与只读性核验

- `git rev-parse HEAD` = `95f7e1abe0d692664db5431ef51fdc4187607c8d`；RFC r1 sha256 `b8a52b2a2376d975…` 匹配。
- 工具链可用：`uv 0.13.15`（`/opt/homebrew/bin/uv`），`uv run --offline --no-project --python 3.12 --with pytest` 离线可用（Python `3.12.16`、pytest `9.2.0`）。系统 `python3` 为 3.9，直接跑 `sync_artifacts.py` / `harness.py` 不满足要求，统一用上述 `uv run` 前缀。
- 在 `/tmp` `git archive HEAD` 干净沙箱跑 `sync_artifacts.py --check` 基线输出 `检查结果：全绿`（实时收集 `3528` 节点）。
- 沙箱模拟本批改动（含 `independent-review.md`/`single-source.md`/`DESIGN.md` 各加行、`gates.md` 原地改 161/166、3 个测试文件加带 M434–M438 docstring 的测试、代码行数增长）后跑 `sync_artifacts.py`：自动更新 `common.json`（3528→3533）、`platform_skips.json` 四轨 `baselines.*.collected`、`gates.md` 用例数与 `docs/map/gates.md:64,89` 的 `〔数:变异编号上限=…〕`、地图行数声明（`docs/map/cli.md:19` `atlas_workflow.py`、`docs/map/atlas-map.html:525,567` `workflow_plan.py` 与 `:537` `workflow_finish.py`）；随后 `test_platform_skips` + `test_map_anchors` + `test_canonical_consistency` + `test_gate_registry` + `test_atlas_report` + `test_project_wiring` 共 **`63 passed`**。`python3 scripts/repo_surface.py --strict` 在源仓与沙箱均 rc=0。

### 4.2 `DESIGN.md` 新增 D242 行合规性

`global-rules.md:109`「不许加减行」限定于「作废某条决策时」；`318b553` 之后惯例为新 D 行追加在 §12 表尾（`a90dd16`、`f422d83` 的 `--numstat` 均 `1 0 DESIGN.md`）。无测试冻结 `DESIGN.md` 总行数；全仓 `DESIGN.md:<N>`（`N ≥ 700`）引用最大只到 `:709`，无 `:710+` 行号引用（§13/§14 均按节号引用）。在 D241（`:709`）后插入 D242 合规，`:708`/`:709` 行号不变。

### 4.3 `independent-review.md` §10.1 插入与地图锚

- 哨兵实测（`S1`/`S2` 标记区分真实抽取与 fallback）证明单行 `- **--staged 应审口径**` bullet 放在「约定对照」前/后均不影响 `_load_convention_rules_text` 抽取原两条 `1./2.`；推荐放 `:203` 之后、`:204`「约定对照」之前。无测试快照 §10.1 bullet 数。
- 地图对 `independent-review.md`/`single-source.md`/`global-rules.md`/`reference.md`/`agent-pointer.md`/`DESIGN.md` 无 `path:line` 行锚也无行数声明；`gates.md` 相关行锚只指 `:3-9` 与 `:57`（本批改 161/166 与 59/64/65 不受影响）；`gates.md` 220 行保持不变则 `docs/map/gates.md:18` 与 `atlas-map.html:614` 的 220 行声明不破。地图行数增长锚（`cli.md:19`、`atlas-map.html:525,537,567`）均由 `sync_artifacts.py` 自动同步。

### 4.4 M 钉与门册格式

当前 `用例数.test_atlas_report.py = 4`、`test_atlas_review.py = 59`、`test_atlas_workflow.py = 286`，`变异编号上限 = M433`（docstring 首段声明 `declared_pin_sites` 最大 `M433`，`M429` 因写在 `M428 / M429` 同段首位非其首段而只记 `M428`）。`M434–M438` 全部空闲。docstring 写 `M43x：` 符合 `PIN_DECL_RE`；门册 6 格竖线规则（`test_gate_registry.py`）要求文案无未转义半角 `|`；`check_pin_implementation` 排除 `gates.md`/`docs/`/`proposals/`，故 M 号须在 `tests/` docstring 真实声明。普通 docstring 散文勿举例写超大假 M 号以免推高 `变异编号上限`。

### 4.5 基线差集与四子案消费者核对（要点）

- `attribute_baseline` 三条件抑制与 `pre.rows_parsed is True` 判据经推演正确；`post` 原生 `ok` 时 `pre_existing_fails=[]`，故「`status=="ok"` 且 `pre_existing_fails` 非空」严格等价于纯存量抑制，删 `suppressed_revert` 无歧义。`render_text` 取 `fail_rows` 必须用 `"introduced_fails" in result`（或 `is not None`）判断、不用 `or` 回退，防 `introduced_fails=[]` 时误遍历含存量的 `fails`。
- 既有 `post_merge` / `worktree` 14 条测试除 `test_worktree_merge_post_check_red_exits_gate_fail_with_revert_hint`、`test_worktree_merge_json_reports_post_check` 外均不受基线差集或 `hint=None` 影响；全仓无「非 FAIL 时 `hint` 非空」断言；`revert_hint.case` 无闭集校验。
- `cmd_finish`/`cmd_archive` 无 `stderr == ""` 断言；非 git 仓 finish 用例 reminder 返回 `None` 零影响。
- `send_github_issue` 内拼 `f"[{kind}] {title}"` 与 `labels`（传未加前缀的原 `title` 不会双前缀）；`get_token` 传 `env` 保留环境键；`fake_run` 替身签名须写 `(*args, **kwargs)` 防 `TypeError` 被 `get_token` 内 `except Exception` 吞掉。`load_mod()` 每次新建未入 `sys.modules` 的模块对象，在其上 monkeypatch 直接生效；`--help` 测试只禁 `--context` 字面（新 flag 的 help 文案不得含 `--context`）。
- 非门类与 DR1 核对：C-2 循 `RFC-20261229-01` 子案 A「收窄既有 FAIL 触发面 = 非门类」先例，无需 `research/decisions/`；对 `RFC-20261227-01` 件 1 的收窄有旧行号 + 新证据 + 维护者本次拍板三要素，且不复权 `worktree merge` 以外的退出码数字。
- 对照 GitHub #157–#160 原文（经 `HTTPS_PROXY=http://127.0.0.1:7897 gh issue view` 实读全文）查漏：拍板方向内无遗漏子问题；A 的 `_verify_drift` 与新鲜度差属拍板保留的门判据面（由指针前提①对齐暂存面）；#158 `atlas-acceptance` 随 `task.json.acs` 变空自然不再误派；#159 第一层被拍板整体替换、C-1+C-2 两层闭环；#160 重跑重复 issue 由 `--sync-offline` + `synced` 状态拒绝重投闭环（回写失败窗口按与 A 路合流后的规则收口）。
- `closeout_derive` 在按计划改动面（22 文件）沙箱运行原始输出为：命中 `[自动]` 步骤 `1, 2` 与 `[人工]` 步骤 `3, 5, 7, 13`，并带 `[WARN] atlas 自有面文件未命中任何触发行：patches/project-wiring/agent-pointer.md`（既定告警宇宙已知形态，不为此改触发表）。

---

---

## 5. r2 复评记录（B 路）

### r2 元信息与裁决

- 评审对象：`proposals/RFC-20261230-01-issues-157-160-pipeline-fixes.md`（r2，实测 610 行）
- r2 冻结哈希核对：**开始与结束两次实测均一致**。`shasum -a 256` 两次均为 `b124820f46c53b313e4f7643760217ed462cbdfdc722a18c219f2cfd9c16bc72`，前 16 位 `b124820f46c53b31` 与派工单给定值一致。
- HEAD：`5d5d412`（评审开始与结束一致）。
- 复评日期：2026-12-30。
- 只读纪律确认：全程未修改仓库内任何文件；评审前后 `git status --short` 逐字一致（`M .gitignore`、`M duty-review/QUEUE.md`、三个未跟踪 RFC/REVIEW 文件）。所有探针与 golden 副本均在 `/tmp` 运行并已清理；未在仓库内运行生成器。
- **r2 裁决结论：修后通过**。
- 一句话理由：r1 的 18 条 findings 中 17 条已在 r2 正文真闭环，两个交叉确认点均认可，19 项探针与既有 28 例 AC 窗口规则仿真无翻案；但 r2 新增 2 条 Major（D4 指令用裸 `os.name` 必撞平台卫生门；`atlas_workflow.py:25` 行号事实错误使 B-M5 未闭环）及 3 条测试规格 Minor，须按下列文本更正后再落刀，不推翻四案方向。

---

### r1 findings 闭环核对表

| Finding | 状态 | 核实证据（Read r2 正文 + 仓内实测） |
|---|---|---|
| B-C1 | 已闭环 | §2.1 B.2（`:221`）统一为 `不变声明/参照声明`，保留连续子串 `不变声明` 与 `未计入本卡 acs`；`tests/test_atlas_workflow.py:1242` 正断言、`:1405` 负断言无需改；§2.3（`:382`）已更正原「无断言」误述。 |
| B-C2 | 已闭环 | §3 B1（`:431`）改为纯函数参数表（显式传 `candidates=["AC-ITEM-001","AC-ITEM-002"]`）；B2（`:432-434`）端到端改用 `_plan_with_body` 夹具真实 `AC-AAA-001`/`AC-HOME-001`，并删单卡恒真 WARN 断言；测试名改为实际存在的 `test_ac_claim_closed_sets_are_code_constants`。本评在仓内源码上 monkeypatch 仿真：16 条新探针 16/16 符合预期，既有 `test_plan_ac_claim_window_rule` 28 例 28/28 无翻案。 |
| B-M1 | 已闭环 | §3 D 总约束（`:453`）固定 helper `_run_main(mod, monkeypatch, capsys, tmp_path, ...)`，内部固定 `["prog","--root",str(tmp_path),*argv]`；每次返回前 `capsys.readouterr()` 清缓冲；文件定位用 JSON `path` 或目录前后差集；`--dry-run` 断言改为净目录/差集要求（其与 D1 共用 tmp_path 的小瑕疵列为 B2-m1）。 |
| B-M2 | 已闭环 | `read_offline_file`（`:319-324`）校验 meta 为 dict、`title`/`kind`/`delivery_status` 非空字符串、`kind ∈ KINDS`、状态闭集；参数错误（模式互斥/非 sync 缺参）唯一走 `parser.error`，文件错误一律 `return 2`；两处 `save_offline` 均传 `kind=args.kind, trigger=args.trigger`（`:339-340`）；`format_markdown` 只在 dry-run/offline/默认三分支算（`:334`）；`--sync-offline` 发送段与回写段分开独立 `try`（`:346-350`）。 |
| B-M3 | 已闭环 | r2 `:223-227` 给出唯一旧串整段替换 + `count == 1` 断言 + 新串写全三个常量。本评实测 `rings/facts/reference.md` 旧串 `count == 1`、文件 630 行；新串含 `AC_INVARIANT_PHRASES`、`AC_INVARIANT_EXTRA_PATTERNS`、`AC_CLAIM_VERBS`，无第二处括号。 |
| B-M4 | 已闭环 | §4.6（`:530-539`）覆盖 `closeout.md:89` 永远人工路径第 5 条、`:90` 审批主体纪律、高风险单人团队双轨、步骤 4 A 档七检查点、c 路判据类报告两必填字段（`真实样本@commit` / `应判不中的反例`）；明确负责人亲测确认与可逆性确认在实现 `git commit` 之前，c 路不替代人工；撤销步骤写 `git revert <golden提交sha> <实现sha>`（逆序两笔）并在实现提交说明落盘。核对 `closeout.md:89-90` 引用准确。备注：触发表字面为 `3 → 1`，§4.6 实际把步骤 1 门自检作为步骤 3 审批包输入放在亲测确认前，建议 §7 记录实际顺序时写明「3 定档 → 1 → 3 亲测 → 2 → 5 → 7」，避免与引用的字面顺序冲突；委托复核分支已如实标「非人工亲测」，未伪装成人工。 |
| B-M5 | **未闭环** | 4 个 VETO 词登记与其余改写行均已闭环：真实 `_veto_scan_files` 实测旧命中为 `quick-start.md:149`（1）、`global-rules.md:144`（1）、`global-rules.md:145` + `self-reporting.md:34`（2）、第 4 词 0；r2 拟改新句（global-rules 144/145、self-reporting 34、agent-pointer 21/27、workflow 25 新句与 2604 help、gates 161/166 描述）用真实 `VETO_WORDS` + `BARE_NUM_RE` 扫描均零命中；`test_canonical_consistency.py` 只扩 `VETO_WORDS` 不加 `def test_`。**残留**：r2 `:296`/`:400` 把模块 docstring 目标写成 `:25` 并称「已核实原句在 `:25`、`:24` 是 init|merge 行」——实测 `scripts/atlas_workflow.py:23` 是 `worktree init|merge ...` 行、**`:24`** 才是「merge 合完自动跑…红 ⇒ 退出 1 并给撤销命令…」、`:25` 是空行；按字面改会改空行并留下旧宣称。详见 B2-M2。`quick-start.md:149` 只给禁用词与内容约束未给逐字新句，落刀写定后须跑 `pytest tests/test_canonical_consistency.py -k veto` 复核。 |
| B-M6 | 已闭环 | §4.5（`:510-528`）给出明确「不适用（不触发）」结论、`bugs.md` 5 个含同根归纳段/8 条行号（实测精确为 `9,10,16,17,19,30,37,46`，5 段与 `## 图谱通道` 无归纳行一致）、D 子案分析、D155 无「冻结基准日」误述、三种行格式区分；`bugs.md` 保持不动符合 `tests/test_duty_bug_families.py::test_current_real_file_baseline_frozen`；落刀后真实 diff/`closeout_derive` 原始输出与独立复核条款在 §4.5/§7 写明。 |
| B-M7 | 已闭环 | C-1.1（`:236-242`）写死返回 `{path, files, command}`、`rel_posix` 归一、`capture_output=True`、`timeout=15`、`except (OSError, subprocess.SubprocessError)`、非零 rc 返回 None、`--no-ext-diff`、无 `count`；C-1.2（`:244-251`）唯一键路径 `archived.git_add_reminder` 与 `archived[i].git_add_reminder`，`cmd_finish` 传仓相对 `archive_dir`，`cmd_archive` 在 `_reindex_archived_card`（实测 `:2153`）后、`if`（`:2154`）前写 `info` 随 `:2155` `{**info}` 入 `moved`；`finish --json` stderr WARN、`archive --json` 不打 stderr WARN；文本输出点正确。 |
| B-m1 | 已闭环 | §2.1 C-2（`:259-295`）无 `suppressed_revert`、无 reminder `count`；保留 `rows_parsed` 并规定 `pre.get("rows_parsed") is True`；`git diff` 加 `--no-ext-diff`（`:240`）；分档判 `elif pmc.get("pre_existing_fails")` 与 `status=="ok"` 等价性成立。 |
| B-m2 | 已闭环 | §3（`:410-412`）写明手改 `:161`/`:166`、`sync_artifacts.py` 派生重写 `:59/:64/:65` 约 5 行；`:166` 去掉手抄 `13 条` 改为 `post_merge / worktree merge 族`；门册每行 6 竖线、220 行保持。 |
| B-m3 | 已闭环 | §3 C 组（`:438-447`）写死覆盖写条件桩并 commit、`calls_file` 位于 `root` 外、调用次数用 `after-before` 增量（普通 merge `==2`、`--no-check`/`--dry-run` `==0`），保留原测试名与 `:5807` `M419` 声明；核对其余既有测试均只断言键子集，加 `rows_parsed` 不破。C3/C4 的写法小坑另列 B2-m2/B2-m3。 |
| B-m4 | 已闭环 | §3（`:479`）弃用不完整 `mutation_proof.py` CLI，改为 `/tmp` 自写驱动：唯一命中断言、`try/finally` 字节还原 + sha256 核对、清 `.pyc` + `PYTHONDONTWRITEBYTECODE=1`、红输出须含 `AssertionError` 且禁止导入/收集/语法错、红集节点精确核对。 |
| B-m5 | 已闭环 | §2.1 A.3（`:173`）三个早退分支保留最前；§2.3（`:381`）更正 `_conventions_pointers` 影响面为 `task_paths` 缺省/不可得分支；A5（`:428`）复用 `test_atlas_review.py:801-831` 型现成夹具、无 `task.json`、候选解析安全。同 A2-m1 的 A 组三处夹具参数坑经本评复核属实，不重复编号。 |
| B-m6 | 已闭环 | §2.1 A.6（`:197`）`agent-pointer.md:21` 已改为 `atlas workflow worktree init --name <name>` / `merge --name <name>`，保持 29 行及 `逐卡交错`/`整个暂存区` 措辞钉。 |
| B-m7 | 已闭环 | 按 §6.3 纠正我 r1 的 `--installer install.py` 误判（见交叉确认点 2）；基线 `5d5d412` 已独立清偿，正式命令与 `--with pytest` 解释器要求写准。 |
| B-m8 | 已闭环 | `:13` 更正 `M duty-review/QUEUE.md` 属本批并随本批入库（实测工作树确有该拍板行）；`CHANGELOG.md`/`self-reporting.md` 写升级注意（`:360`、`:416`）；§7（`:610`）补回 #157–#160 评论、推送/发版/关单按维护者指令。 |
| B-m9 | 已闭环 | `:11` 退出码口径改为「不引入 0/1/2 外数字；`atlas report` 首次使用 1；merge 仍 0/1」；§3 落笔纪律（`:395`）补正向陈述；§4（`:505`）`--diff-base 5d5d412` 为实参非占位。 |

---

### 交叉确认点答复

1. **`--sync-offline` 回写失败退出码合流：认可（撤回 r1 的 `return 1` 建议）。**
   - 证据：§2.1 D.4 第 4–5 步（`:345-351`）把发送段与回写段分开；POST 已成功产生 `issue_url` 时，返回码 `0` 与 `delivery="remote"`、`local_mark_synced=False`、`error=mark_err` 以及 stderr/stdout 双侧「请勿重发」+ 手工标 synced 指引一致，符合「`0` = 已上云（或显式本地动作达成），`1` = 未上云仅落本地」不变式。若返回 `1`，只看退出码的自动调用方会把已创建 issue 的重试视为未上云重发，反而制造重复公开 issue；现方案以退出码从机器层阻断重发，残留的「人工忽略警示再次 `--sync-offline`」由文件仍 `offline_pending` + 双侧警示覆盖，可接受。D3 已专门钉 `send` 恰调 1 次、`rc == 0`、`local_mark_synced is False` 与文件仍 `pending`。

2. **§6.3 golden 录制口径纠偏：认可，正式撤回 r1 B-m7 中 `--installer install.py` 建议。**
   - 独立核查证据：
     - 8 个 `proposals/RFC-20261103-04-installer-golden/*.json` 的 `"installer"` 实测全部为 `["bash", "<PKG>/install.sh"]`。
     - `git show cf01e57` 的 `fresh.json` diff 明确为 `["python","<PKG>/install.py"]` → `["bash","<PKG>/install.sh"]`；该提交说明写明临时 worktree 里裸 `harness.py --record`、重录后 `--check` 8/8 PASS。历史细节补充：真正把 installer 写成 `python` 的落盘提交是 `c477d53`（提交说明明确 `--installer install.py`，基于 `a90dd16` worktree）；`git show --stat a90dd16` 本身未改 golden 文件，RFC §6.3 把误录归于 `a90dd16` 略欠精确，不影响「应回到默认 bash 口径」的结论。
     - `git show 5d5d412`：仅 `guard-untracked.json` 一个文件、1 增 1 删，唯一变化 `330cf38ee7258668` → `2f872bf8bb8bb865`，`installer` 保持 `bash`，零实现/契约改动。
     - 在 `/tmp` 复制当前 HEAD `5d5d412` 的 golden 目录，用 `uv run --offline --no-project --python 3.12 --with pytest python3 proposals/RFC-20261103-04-installer-golden/harness.py --check --golden-dir <tmp>` 实跑：**8 个场景全 PASS，`全部场景与基线一致（8 个）`，rc=0**；`/tmp` 副本已清理。`--with pytest` 与裸 `--check` 口径与 §6.3 一致。

---

### 新发现 findings

发现 2 条 Major、3 条 Minor；无新增 Critical。

#### B2-M1（Major）§3 D4 用裸 `os.name` 做权限断言，必撞 `tests/test_platform_skips.py` AST 卫生禁令

- **证据**：
  - r2 `:465` 明写「非 POSIX 跳过权限断言但不裸写 `skipif`？——用 `os.name == "posix"` 条件断言 `if os.name == "posix": assert ...`」。
  - `tests/test_platform_skips.py:142-150` 的 AST 扫描（`inspect_test_file_ast`）对整个 `tests/test_*.py` 明确禁止裸用 `os.name` / `sys.platform` / `platform.system`，报错文案为 `禁止裸用 os.name，请改用 tests/_platform.py helper`；`:438-439` 在 `test_real_repo_platform_skips_and_partition`（`:544`）里把任一 `hygiene_errors` 直接抛 `AssertionError`。
  - 因而按 r2 字面把 `os.name == "posix"` 写进 `tests/test_atlas_report.py`，`python3 -m pytest tests/test_platform_skips.py -q` 与三件套必红；r2 `:420` 只提了「不裸用 `sys.platform`」，漏了 `os.name` 同属禁面。
- **修改文本**（替换 r2 `:465` 相关句，并补 `:420`）：
  - `:465` 改为：「非 POSIX 跳过权限断言：**不**裸写 `os.name` / `sys.platform` / `pytest.mark.skipif`（`tests/test_platform_skips.py:142-150` AST 禁用裸平台条件），改为从 `tests/_platform.py` 引入 `from _platform import is_posix`，写 `if is_posix(): assert stat.S_IMODE(path.stat().st_mode) == expected_mode`；不产生 skip 声明，`platform_skips.json` `entries` 零改动。」
  - `:420` 改为：「…不加任何 `skipif`、不裸用 `sys.platform` / `os.name` / `platform.system`（跨平台条件用 `tests/_platform.py` 的 `is_posix()` / `is_windows()`）」。

#### B2-M2（Major，B-M5 残留）`atlas_workflow.py` docstring 目标行号写错：原句在 `:24` 不是 `:25`，按字面改空行且旧宣称残留

- **证据**：
  - r2 `:296` 称「模块 docstring 用法行 `:25`（主会话已核实原句在 **`:25`**，`:24` 是 `atlas workflow worktree init|merge --name ...` 行，原地改 `:25` 不动行数）」，`:400` 又写「模块 docstring **`:25`** 与 `--no-check` help **`:2604`**」。
  - 实测 `grep -n '红 ⇒ 退出 1 并给撤销命令\|merge 合完自动跑' scripts/atlas_workflow.py` 仅命中 **`:24`**；`nl -ba scripts/atlas_workflow.py | sed -n '18,26p'` 实测：`:23` 为 `atlas workflow worktree init|merge --name <name> [--path DIR] [--no-check]  # 并行 worktree 辅助（2026-12-24）`，`:24` 为 `merge 合完自动跑 atlas_check --fast（RFC-20261227-01）：红 ⇒ 退出 1 并给撤销命令；JSON 模式输出为对象即「已合上」`，`:25` 为**空行**。`:2604` 的 help 行实测正确。
  - 按 r2 字面把新句写到 `:25` 会保留 `:24` 旧绝对宣称，且 r2 自称的「已核实」失实；旧句字面是 `撤销命令`，恰好不在新增的 VETO 词 `红 ⇒ 退出 1 并给撤销提示` 里、也不在 `_veto_scan_files` 扫描面，机器不会兜住。
- **修改文本**：
  - `:296` 改为：「模块 docstring 用法行 **`:24`**（实测 `:23` 是 `atlas workflow worktree init|merge ...` 行、`:24` 是待替换的 `merge 合完自动跑...` 句、`:25` 为空行；原地改写 `:24` 不动行数）改为：`    merge 前采基线快检、合完按差集归因（RFC-20261230-01）：本次合并新引入/加重失败 ⇒ 退出 1 并给撤销命令；纯存量未变失败 ⇒ 退出 0 不给撤销建议；JSON 输出为对象即「已合上」`」。
  - `:400` 同步把「模块 docstring `:25`」改为「模块 docstring `:24`」。

#### B2-m1（Minor）D1 在 `--offline` 之后复用同一 `tmp_path` 再断言「`--dry-run` 后 `not q.exists()`」会假红

- **证据**：r2 `:453` 一般约束写「`--dry-run` 断言 `not q.exists()`」（`q = tmp_path / "product" / "atlas-reports"`），但 `:454` D1 ① 先在同一 `tmp_path` 跑 `--offline --json` 成功落盘（目录 `q` 已创建），② 再跑 `--dry-run` 并称「无新离线文件生成」。若按 `:453` 字面实现 `assert not (tmp_path / "product" / "atlas-reports").exists()`，正确实现也会假红。
- **修改文本**：
  - `:453` 把 `--dry-run` 句改为：「`--dry-run` 断言用独立净目录（如 `dry_root = tmp_path / "dry"`，`_run_main(..., dry_root, "--dry-run", ...)` 后 `not (dry_root / "product" / "atlas-reports").exists()`）；若与 `--offline` 共用 `tmp_path`，则断言运行前后 `set(q.glob("*.md"))` 差集为空，不断言目录不存在」。
  - `:454` D1 ② 改为：「用新净目录 `dry_root = tmp_path / "dry"` 跑 `--dry-run`，断言 `rc == 0`、两个 spy 仍空且 `not (dry_root / "product" / "atlas-reports").exists()`」。

#### B2-m2（Minor）C3 的类 `--json`「另跑一次」若指同一仓对已合并分支重跑 `worktree merge`，第二次是 no-op 必假红

- **证据**：r2 `:441-443` 要求同一场景先跑文本 merge 断言 `rc=1`/`FAIL`/存量行，再「`--json` 模式另跑一次或本测试用 `--json` 解析…`.get("introduced_fails") == [{"name": "new-door", ...}]`」。实测 `cmd_worktree` merge 路径（`scripts/atlas_workflow.py:2416-2442`）：第一次合并后分支已并入，第二次 `git merge wt-a` 返回 `Already up to date`（rc=0），主树此时已同时有 `old-marker` 与 `new.txt`，于是 pre 与 post 桩都产出 `old-door`+`new-door`，`attribute_baseline` 算得 `introduced_fails == []`、`pre_existing_fails` 含两条、`status=="ok"`，断言 `introduced_fails == [new-door]` 必红；且 `old-marker` 本身已在主树与分支提交中，不会造成合并冲突（此点无碍），假红点在重复 merge 的 no-op 状态。
- **修改文本**（替换 `:441-443` 相关句）：
  - 「`--json` 断言必须新建独立 `tmp_path`/独立夹具重演同一 `old-marker` + `new.txt` 两场景后跑一次 `worktree merge --name a --json`（不得在同一已合并分支上重跑：第二次 `git merge` 为 `Already up to date`，pre/post 均含 old+new，`introduced_fails` 必为空集）；文本断言与 JSON 断言分成两套夹具或同一测试内两套独立临时仓。」

#### B2-m3（Minor）C4 用 `monkeypatch` patch `post_merge_check.run_check` 只对进程内调用有效；若按本文件惯例走 `run()` 子进程则 patch 失效

- **证据**：r2 `:446` C4 ② 写「可用 `monkeypatch` 在测试内 patch `post_merge_check.run_check` 模拟 pre 超时/`unavailable`、post FAIL」。`tests/test_atlas_workflow.py:37-41` 的 `run()` 是 `subprocess.run([sys.executable, str(SCRIPT), ...])`，测试进程内 monkeypatch 不会进入子进程；仓内既有可用先例是进入进程内 `_wf_mod()` 后调 `cmd_finish`/`cmd_verify`（`test_finish_keeps_archive_but_signals_failed_writeback` `:777-794`、`test_verify_json_success_line_requirement_key` `:4547-4555`），而 `worktree` 组既有测试全走 `run()` 子进程。若 C4 ② 用 `run(root, "worktree", "merge", ...)` 配 monkeypatch，patch 不生效，会出现实现后假红或未真测到 `attribute_baseline` 基线不可信分支。
- **修改文本**（替换 `:446` ② 括号内建议）：
  - 「改为进程内调用：`mod = _wf_mod()`；按 pre/post 顺序 `monkeypatch.setattr(pmc_mod, "run_check", fake_seq)` 后以 `argparse.Namespace(action="merge", name="a", path=None, json=True, dry_run=False, no_check=False)` 调 `mod.cmd_worktree(ns, root)` 并读 `capsys`（参照 `:777-794` 进程内调用式样）；或改走 `run()` 子进程时在桩脚本里读环境标记文件（pre/post 不同标记）实现，不用 monkeypatch。」

---

**补充核查（无新 findings）**：§4.5 与 `duty-review/README.md` / `tests/test_duty_bug_families.py` 核对一致（`bugs.md` 冻结基线要求不改，r2 明确不动）；§4.6 的 `closeout.md:89`/`:90` 行号、永远人工路径第 5 条、高风险双轨、逆序 revert 两笔写法均与现行契约对得上；`shared/single-source.md:32`、`shared/independent-review.md:203-204`、`rings/facts/reference.md:541/568`、`docs/innovations/self-reporting.md:64-70/74`、`shared/gates.md:161/166`、`scripts/atlas_workflow.py:2604` 行号均实测准确，仅 `atlas_workflow.py:24/25` 一处见 B2-M2。

---

### r3 增量确认（B 路）

- 评审对象：`proposals/RFC-20261230-01-issues-157-160-pipeline-fixes.md`（r3，实测 627 行；委托称 627 行，一致）。
- 哈希核对：**开始与结束两次实测一致**：`shasum -a 256` 两次均 `562816e1e77f79cfe8766813f60ec3f43745cee05eec91e5c403cc523e9b58d3`（前 16 位 `562816e1e77f79cf`）；HEAD `5d5d412`。
- 只读纪律确认：全程未修改仓库任何文件；`git status --short` 前后逐字一致（`M .gitignore`、`M duty-review/QUEUE.md`、三个未跟踪 RFC/REVIEW 文件）；本轮未在 `/tmp` 落新探针。
- 逐条核 1–7 落文（Read 正文实测）：
  1. B2-M1：`:420` 文件范围已补「不裸用 `sys.platform` / `os.name` / `platform.system`（跨平台条件用 `tests/_platform.py` 的 `is_posix()` / `is_windows()`）」；`:465` D4 已改为 `from _platform import is_posix` + `if is_posix(): assert stat.S_IMODE(...) == expected_mode`，不再出现裸 `os.name`。**已闭环**。
  2. B2-M2：`:296` 与 `:400` 均已把目标行改为 `:24`，并写明 `:23` 为 `worktree init|merge` 行、`:24` 为待替换旧句、`:25` 为空行；与实测 `nl -ba scripts/atlas_workflow.py` 一致。**已闭环**。
  3. B2-m1：`:453` 与 `:454` 已写 `dry_root = tmp_path / "dry"` 独立净目录断言不存在，共用 `tmp_path` 时改断言 `glob` 前后差集为空。**已闭环**。
  4. B2-m2：`:443` 明确「新建独立 `tmp_path` / 独立夹具重演，只跑一次 merge；不得在同已合并分支重跑（第二次 `git merge` 为 `Already up to date`…`introduced_fails` 必为空集而假红）」。**已闭环**。
  5. B2-m3：`:446` C4 ② 已改进程内 `_wf_mod().cmd_worktree(ns, root)` + `monkeypatch.setattr(pmc_mod, "run_check", fake_seq)`（参照 `:777-794`），并注明 `run()` 是子进程、进程内 patch 不生效，子进程走桩脚本环境标记文件。**已闭环**。
  6. §6.3 与 `:482` 已把误录提交更正为 `c477d53`（明写提交说明 `--installer install.py`、基于 `a90dd16` worktree、`a90dd16` 本身未改 golden），与 `git show --stat a90dd16` / `git show c477d53` 实测一致。**已闭环**。
  7. A2-m1：`:427` A4 已写 `argparse.Namespace(staged=True, background=None, prd=None, cases=None, requirement=None)`；`:426`/`:428` A3、A5 已写 `server/` 等父目录 `mkdir(parents=True, exist_ok=True)`；`:428` A5 ③ 已写 `copy.deepcopy(_two_file_session_review())` 填 `manifest.coverage.selected/completed` 与 `summary.files_reviewed`。**已闭环**。
- **r3 裁决：通过**。r1 全部 18 条 findings 与 r2 全部 5 条 findings + A2-m1 均已真闭环，四案方向与实名实现规格无新冲突，可进入落刀。

#### 新发现 findings（无 Major / Critical；1 条 Minor 文本事实错）

**B3-m1（Minor）两份「冻结哈希/口径」标注与实际不符（不影响设计，落刀前顺手改）**
- 证据：
  - `:623` 写「**r3 冻结 SHA-256 前 16 位**：`eb49cc880a6d36f1`」；本评实测当前 r3 文件 SHA-256 为 `562816e1e77f79cfe8766813f60ec3f43745cee05eec91e5c403cc523e9b58d3`（前 16 `562816e1e77f79cf`），委托给的冻结前缀亦为 `562816e1e77f79cf`——`eb49cc880a6d36f1` 是陈旧/错值。
  - `:610` 把交叉确认点写成「§6.3 golden 裸 `--default` 口径」；`harness.py` 无 `--default` 参数，实际是**裸 `--check`/`--record`（默认 `bash install.sh`）**，属笔误。
- 可直接替换文本：
  - `:623` 改为指向评审留痕的冻结哈希声明（正文不含自指哈希）。
  - `:610` 中「§6.3 golden 裸 `--default` 口径」改为「§6.3 golden 裸 `--check`/`--record`（默认 `bash install.sh`）口径」。

> **主会话处置与最终冻结哈希**：B3-m1 两处已按上述改正：① §6.4 的 r3 自指哈希行改为指向本对 REVIEW 与 §7 的冻结哈希记录（自指哈希无法等于改正后的文件哈希）；② `--default` 改为 `--check`/`--record`（默认 `bash install.sh`）。改正后 **r3 最终正文 SHA-256 全值 `216a3f81809522365e14e32a87239ee37062f45e126c57753c0c0981b1b62837`（前 16 位 `216a3f8180952236`），627 行**；两处修改均属 B3-m1 文本更正，零设计改动，B 路 r3「通过」结论继续有效。
