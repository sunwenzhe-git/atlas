# REVIEW-20261230-01-a · A 路独立评审报告（RFC-20261230-01 r1）

- 评审对象：`proposals/RFC-20261230-01-issues-157-160-pipeline-fixes.md`（r1）
- 冻结哈希核对：**一致**。实测 `shasum -a 256` 为 `b8a52b2a2376d975596d79f6b25368a698828576e3df5c037d3c71f5d62de0e0`，前 16 位 `b8a52b2a2376d975` 与委托给定冻结前缀完全相同（评审开始与结束两次核对一致，全程未改 RFC）。
- 基线：`main` HEAD `95f7e1abe0d692664db5431ef51fdc4187607c8d`（`95f7e1a`）。评审前工作树已有 `M .gitignore`、`M duty-review/QUEUE.md`（拍板行写入）与未跟踪的本 RFC；评审结束时 `git status --short` 与之完全相同。
- 评审者角色：A 路（正确性 / 不变式 / 边界 / 安全性，fresh-context 只读；与 B 路互不可见）
- 评审日期：2026-12-30
- 裁决结论：**修后通过**
- 统计：Critical/Blocker: 0 / Major: 6 / Minor: 7（合计 13）

## 独立复述

本批按维护者已拍板的四个方向修 issue #157–#160，四案互不依赖、同批慢车道落刀。子案 A（#157「修派工单+指针，不动门」）不改新鲜度门与封口门判据（守 D240/D214），只把 `--staged` 派工单与背景明确为「应审整个暂存非豁免候选集（剔审查产物与根相对 `.atlas/tasks/`）」、规定 round 1 全进 `selected[]` 并给 paths 外暂存文件改正提示、写准 `agent-pointer.md` 同树交错前提。子案 B（#158「补参照短语与否定正则」）在 D-2 既有「分句窗口 + 先剥离否定短语再查肯定动词」框架内扩 9 个字面短语与 4 个有界正则，消除「回归基准」「不受本次修改影响」误认领，域口径守 D-1 不动。子案 C（#159「提示 git add + 基线差集」）在 `finish`/`archive` 归档后只提示不自动 `git add`（守 D241/D228），并把 `worktree merge` 合并后快检改为按合并前 `atlas_check --fast` 基线归因：仅存量未变失败退出 0、不给 revert，新引入/加重或基线不可信才退出 1 并给原五档 `revert_hint`。子案 D（#160「加 --offline 与三态出口」）保留默认 `git credential` 探测但加 `GIT_TERMINAL_PROMPT=0`，新增 `--offline`/`--dry-run`/`--json`/`--sync-offline` 与 0/1/2 三态退出码，离线文件首行写自描述 meta 供显式补传。我的复核只检验这四条既定方向内部的正确性、不变式、边界、安全与测试钉有效性，不把 issue 原文里已被维护者否掉的方案当意见重提。

## 裁决结论

**修后通过**。四条拍板方向的核心机制均经实读源码与实跑探针证明成立（B 拟议词表正则让既有 28 个窗口案例零翻案且新探针全部达标，D meta 转义对任意含 `-->`/换行标题可无损往返且 HTML 注释不提前闭合，C 基线差集与封口豁免方向对得上），无需推翻任一方向；但 RFC 当前文本有 6 处会导致实现后逻辑自相矛盾、既有测试必红、云端重复投递风险或 §3 测试按字面写必假红/假绿的明确缺陷，须按下列 Findings 修订正文并闭环后再落刀。

## 审查范围与取证方式

- scope_mode: proposal（只读评审）
- 取证环境：源仓工作树只读；所有临时探针、`/tmp` git 小仓、golden 对比副本（复制到 `/tmp` 后跑 `--check`）均用完即删，`PYTHONDONTWRITEBYTECODE=1` 跑 pytest，仓库文件零改动。
- 实跑探针类型：Python `re` 匹配/回溯耗时探针、真实 `pytest` 内存打桩跑 B 族测试、`attribute_baseline` 按 RFC 公式逐行翻译的真值表模拟、macOS 本地 git 小仓特殊文件名 `-z` 实测、离线 meta 序列化往返测试、golden harness 只读 `--check` 实测。

## Findings 汇总

| 编号 | 级别 | 核心问题 | 回退环 |
|---|---|---|---|
| A-M1 | Major | 子案 A `## 审查范围` 在 round ≥ 2 也全列候选集并写「继承条目无需重列」「下文「本轮必审」」，与 `selected`/`completed` 对账机制冲突且方位指反 | RFC |
| A-M2 | Major | 子案 B `_warn_skipped_acs` 改成「不变/参照声明」丢「不变声明」子串，既有测试 `:1242` 必红，与 §2.3 grep 结论相反 | RFC |
| A-M3 | Major | 子案 C `attribute_baseline` 在 `detail` 变化分支把存量行进 `introduced_fails` 并与 `pre_existing_fails` 重叠；`render_text` 循环对象不明会重复打存量行 | RFC |
| A-M4 | Major | 子案 D `--sync-offline` 远端 POST 成功后 `mark_offline_synced` 遇 `OSError` 无分支处理：裸 traceback 或误报发送异常返回 1，诱导重试造重复 issue | RFC |
| A-M5 | Major | 子案 D 两处 `save_offline` 未显式传 `kind`/`trigger`，测试只验默认 kind，`--kind bug --offline` 补传上云会贴错标题前缀与 label | RFC |
| A-M6 | Major | §3 多条 Red First/测试断言按字面写会在改前非 AssertionError 红（`task.json` 缺 `requirement_root` 撞门 exit 2、动态抽契约 `.group(0)` 空指针）或正确实现后假红（键名/ stderr WARN/`capsys` 混串） | RFC |
| A-m1 | Minor | `agent-pointer.md:21` 重写推荐 worktree 时保留缺 `--name` 的 `worktree init <name>` 与 `merge <name>`（实跑均 exit 2） | RFC |
| A-m2 | Minor | 契约 bullet 称「自动背景须列出候选集」但 `build_background` 只追加规则句；正则整行提取带 `- `/前导空白致 `- 应审口径：` 拼接叠字/断行 | RFC |
| A-m3 | Minor | `archive_index_reminder` 未写死 `cmd_archive` 传目标 `info["path"]`、`rel_posix` 斜杠归一、`OSError`/`SubprocessError` 捕获与 `capture_output=True` | RFC |
| A-m4 | Minor | B 的 `reference.md:541` 替换漏列 `AC_CLAIM_VERBS` 单源指针；`AC_INVARIANT_PHRASES` 实为 19 项非 20 项 | RFC |
| A-m5 | Minor | M434–M438 未指定固定变异锚点/替换串；多子测试拆函数时同 M 号首段重复声明会撞门册同号查重门 | RFC |
| A-m6 | Minor | Golden `--check` 漏 `--installer install.py` 实测崩 `AssertionError`；HEAD 基线在 `install.py` 下已是 7/8（摘要戳行存量滞后）需写明 | RFC |
| A-m7 | Minor | D 离线读写边界：`read_offline_file` CRLF/单行解包、`mark_offline_synced` mkstemp 0600 权限与临时文件清理、共用 meta 序列化转义、`save_offline` 落盘 `OSError` 退出码、`--json` 错误输出约定 | RFC |

## 逐条详述

### Critical / Blocker

无。

### Major

#### A-M1（子案 A）round ≥ 2 `## 审查范围` 全列候选与增量继承 / `selected` 对账冲突，且「下文」方位指错

**问题陈述**
RFC §2.1 A.4（RFC `:171-182`）规定「当 `args.staged` 为 True」（未限定 round 1）时在 `## 审查范围` 输出全部暂存候选列表，列表头写「round 1 全部列入 manifest.coverage.selected[]；round ≥ 2 与下文「本轮必审」清单核对、继承条目无需重列」，并称与 round ≥ 2 既有 `incremental` 节「口径天然一致」。两点不实：
1. 「下文」方位反了：`write_review_request` 里 `*incremental` 在 `scripts/atlas_review.py:605`，`## 审查范围` 在 `:606`——「本轮必审」清单位于 `## 审查范围` 的**上文**而非下文。
2. round ≥ 2 把含继承条目在内的全集逐条列在「审查范围」节，再写「继承条目无需重列」，语义自相矛盾（列表里已经重列了继承条目，又说无需重列），会让 fresh-context 子代理把继承文件写进 `coverage.selected[]` 却不在 `coverage.completed[]` 里重列（因为 `incremental` 节 `:580` 明确说继承条目「无需重审」）。而 `selected` 与 `completed` 在转换器里承担的是 N/M 对账，继承不靠 `selected[]` 进封口。

**代码 / 实跑证据**
- `scripts/atlas_review.py:1442-1443`：`selected = receipt_paths("selected")`，`expected = ... else len(selected)`；`:1535` 把 `expected` 传给 `cli_review_convert.py --expected-files`。
- `scripts/cli_review_convert.py:175`：`reviewed = len(cov["completed"])`；`:405`：`warn_floor = review_policy.count_floor(reviewed, expected) or ...`；`:407-408` 算 `status`。
- `_support/review_policy.py:315-317`：`count_floor` 是 `reviewed != expected`（docstring 明写 M<N 与 M>N 都抬 WARN）；`:402-403`：`warn_floor` 为 True ⇒ `WARN`。
- `_support/workflow_finish.py:494-495` 与 `:560-562`：`finish`/`verify` 封口核对要求 `status == "PASS"`，`WARN` 直接判 `review_not_passed`（错误信息为「收口需 PASS，WARN/FAIL 均阻断」，而不是 RFC `:186` 预期的「纳入实审需重新审查」`scope_stale` 指引）。
- `tests/test_atlas_review.py:451-460`（M357 既有钉）与 `:959-966`：round ≥ 2 正确写法是 `selected == completed == 本轮必审文件`（继承的 `b.ts`/`a.ts` 不进 `selected`/`completed`），由 `atlas_review.py:1508-1514` `_inherit_prior_scope` 并入 `scope-manifest.json` 的 `files`（`reviewed ∪ inherited`）完成全暂存封口；`cli_review_convert.py:333-335` 只要求 manifest 中 `review_round == 本轮` 的文件集等于 `completed` 集。

**后果**
round ≥ 2 的 `--staged` 会话派工中，子代理按新加的「审查范围」全候选清单把继承文件放进 `selected[]` 即造成 `M != N`，`review.json` 必为 `WARN`，`finish`/`verify` 以 `review_not_passed` 阻断并消耗 charged 预算；子代理看到报错再盲改，容易走入「重审全集 vs 只审增量」的反复拉扯。方位词错误进一步增加误判概率。

**修改建议（可直接替换 RFC `:171-183` A.4）**
把「`## 审查范围` 在 `args.staged` 时」的分支明确拆成 round 1 与 round ≥ 2 两种输出（节位置保持 `*incremental` 之后不变）：
- round 1（`getattr(args, "round", 1) < 2`）：保留 RFC 现拟的「模式 / 应审口径 / 本次暂存候选文件（共 N 个，全部列入 `coverage.selected[]` 与 `coverage.completed[]`）+ 候选逐条列表」，删除「继承条目无需重列」及「下文」字样；`scope_candidates` 为空列表写 `- （本次暂存候选为空）`，为 `None` 写 `- （候选不可得）`。
- round ≥ 2：本节只输出 `- 模式：{mode}`、`- 应审口径：{rule}`，以及一行：`- 应审文件：以**上文「增量复审覆盖」节的「本轮必审」清单为准**，把其中每个文件同时列入 coverage.selected[] 与 coverage.completed[]；自动继承条目**不要写入 selected[] 或 completed[]**，由 atlas review 自动并入 scope-manifest 完成全暂存封口。`
- 同步把 A.1 契约 bullet 中 `（round ≥ 2 以「本轮必审」未继承清单为准，自动继承条目由转换器并入封口）` 后补半句 `，继承条目不进本轮 selected[]/completed[]`，消除「全候选进 selected」的误读空间；`_STAGED_SCOPE_RULE_FALLBACK` 与契约同句。
- §3 A.1 / A.4 测试各补一条 round ≥ 2 断言：`write_review_request` 在 `round=2` 且 `must_review=["server/a.py"]`、`inheritable={"server/b.py":1}` 时，`## 审查范围` 段的候选清单**不含** `server/b.py`，且明确写「以…本轮必审…为准」（该断言在现有 RFC 方案下会红、在修正后转绿）。

#### A-M2（子案 B）WARN 文案改「不变/参照声明」打断既有 `test_plan_skips_invariant_declaration_ac`，§2.3 自称 grep 已核失实

**问题陈述**
RFC `:215` 把 `_warn_skipped_acs` 的 `被判为不变声明，未计入本卡 acs` 改为 `被判为不变/参照声明，未计入本卡 acs`；新串含 `不变` 与 `声明` 但中间隔了 `/参照`，**不再含连续子串 `不变声明`**。RFC §2.3（`:352`）却写「文案变化已全仓 grep 确认无单测断言该子串（保留前缀与 `未计入本卡 acs`）」——该结论只对「新串本身无测试断言」成立，对「被删掉的旧子串 `不变声明` 是否有测试断言」漏查，直接导致既有测试变红。

**代码 / 实跑证据**
- `tests/test_atlas_workflow.py:1233-1242` `test_plan_skips_invariant_declaration_ac` 第 1242 行：`assert "AC-AAA-001" in proc.stderr and "不变声明" in proc.stderr`。
- `tests/test_atlas_workflow.py:1405`（skip 模式下组已认领路径）：`assert "不变声明" not in proc.stderr`。
- 本评 `grep -rn "不变声明" tests/` 实跑命中上述两处断言（及两处注释），其余命中在源码注释与 docstring。
- 字符串包含性：`"不变声明" in "WARN（AC 认领）: AC-X 的提及被判为不变/参照声明，未计入本卡 acs：…"` 为 `False`；而 `test_plan_skips_invariant_declaration_ac` 用的句是 `AC-AAA-001 语义不变，本卡不改`（在拟议词表下仍走跳过，必打这条 WARN），故改文案后该用例第 1242 行必抛 `AssertionError`。

**后果**
按 RFC 落刀后全量 pytest 在 `tests/test_atlas_workflow.py` 必红一条既有守恒用例，触发收口返工；RFC 的「已 grep 核实」结论失真也会误导评审以为无传播税。

**修改建议**
将 RFC `:215` 与 `:352` 统一改为下面这句（最省改动且两个既有断言都不用动）：
- `_warn_skipped_acs` 第 635 行改为 `print(f"WARN（AC 认领）: {item['ac']} 的提及被判为不变声明/参照否定，未计入本卡 acs："...`（后半行号、片段、来源与「若本卡确需认领…」指引不变）。
- 新文案同时包含连续子串 `不变声明`（`:1242` 正向断言继续绿）且非跳过路径完全不打该 WARN（`:1405` 负向断言继续绿）。
- 把 §2.3 那句改为「WARN 改为 `不变声明/参照否定` 保留既有 `不变声明` 子串与 `未计入本卡 acs` 前缀锚，已核 `tests/test_atlas_workflow.py:1242,1405` 两处断言无需改动」。

#### A-M3（子案 C）`attribute_baseline` 的 `introduced_fails` 在 `detail` 变化分支自塞存量行，`render_text` 循环列表未写死

**问题陈述**
1. RFC `:259-265` 先定义 `introduced` 为 `post_fails` 中 `(name, detail)` 不在 `pre_sigs` 的子集，纯存量抑制要求三条件（含 ③ `post.detail == pre.detail`）全满足。进入「否则」分支时写的是 `introduced_fails = introduced if introduced else list(post_fails)`，并在括号里解释「当 `post_fails` 为空而状态 FAIL 时，`introduced_fails` 为空列表」「定义固定为 post_fails 中不在 pre_sigs 的子集」。但 `introduced` 为空而 `post_fails` **非空**是可达的：当 pre 与 post 的 FAIL 行完全相同、仅外层退出码变化（如 `detail` 从 `exit=1` 变为 `exit=2`）时，条件 ③ 不满足走 else，此时 `introduced` 为 `[]`（假值），三元式回退成 `list(post_fails)`，把存量行原样塞进 `introduced_fails`——恰与同行后一句「不塞假行」的声明相反。
2. `render_text`（RFC `:268`）写「若有 `introduced_fails`（或非空 `fails`）逐条打 `  FAIL <name> <detail>`」，只写了进入条件没写遍历哪个列表；现代码 `post_merge_check.py:145` 遍历的是 `result.get("fails") or []`。若实现者保留遍历 `fails`、只在非空判断加 `introduced_fails`，则 `old`（存量）既出现在首段 `FAIL` 列表又出现在后面 `存量 FAIL` 对照段（重复打印），而 `introduced_fails` 字段形同虚设。

**代码 / 实跑证据**
- `_support/post_merge_check.py:115-116`：当 `rows` 成功解析时 `detail = f"exit={pr.returncode}"`、`status = "FAIL" if (fails or pr.returncode != 0) else "ok"`。因此同一组 FAIL 行在 `atlas_check` 退出码由 1 变 2 时，`post_fails` 不变而 `post.detail != pre.detail` 完全可达。
- 本评按 RFC `:250-265` 原文逐句翻译执行 6 组真值表，实测输出（截取关键两组）：
  - Case ③（pre/post 同为 `doorA` FAIL，`detail` pre=`exit=1`、post=`exit=2`，均 `rows_parsed=True`）：
    `status='FAIL', suppressed_revert=False, introduced=[{'name':'doorA','detail':'err old'}], pre_ex=[{'name':'doorA','detail':'err old'}], overlap={('doorA', 'err old')}` —— `introduced_fails` 与 `pre_existing_fails` 相交非空。
  - Case ②b（post 为非 JSON 或 `rows_parsed=True` 但 `fails=[]` 的 `exit=2`）：`introduced_fails=[]`、`fails=[]`、`status='FAIL'`。
- 若按上述字段跑现 `render_text` 结构：Case ③ 或 Case ④（pre 有 `old`、post 有 `old`+`new`）在遍历 `fails` 时输出 `  FAIL doorA ...` 与 `  存量 FAIL doorA ...` 两行重复内容；Case ②b 一条失败行都不打且因 `detail` 不含 `timeout`（`post_merge_check.py:148`）不输出任何原因行，只剩 `合并后快检：FAIL` 和 `git revert` 建议。

**后果**
`post_merge_check.introduced_fails` 的 JSON 语义失真（不再等于新引入集合），且同一行在两个集合重叠时文本输出重复、分组矛盾；空 `fails` 但退出非零/详情变化时用户看不出判 FAIL 的具体原因。

**修改建议**
替换 RFC `:265` 与 `:268` 相应表述为以下精确规则：
1. `attribute_baseline` else 分支固定写：
   `introduced_fails = list(introduced)`（恒等于 `post_fails` 中不在 `pre_sigs` 的子集，不做 `or post_fails` 回退）；
   `pre_existing_fails = pre_ex`；`suppressed_revert = False`；`status = "FAIL"`。保证任意输入下 `introduced_fails` 与 `pre_existing_fails` 按签名不相交。
2. `render_text` 明确写出列表取值表达式（兼容只传旧键的 dict）：
   `if result.get("status") == "FAIL":`
   `    fail_rows = result["introduced_fails"] if "introduced_fails" in result else (result.get("fails") or [])`
   - 首段只遍历 `fail_rows` 打 `  FAIL <name> <detail>`（不再遍历 `fails`）；
   - `pre_existing_fails` 非空时另起一行 `  以下为合并前已存在的存量失败（非本次合并新增/加重，供对照）：` 再逐条打 `  存量 FAIL <name> <detail>`；
   - 保留 `  注：--fast 不含项目测试（verify 亦不跑项目测试）。`；并把输出 `detail` 的条件写为 `if result.get("detail") and (not fail_rows or "timeout" in str(result.get("detail"))):` 输出 `  快检退出/异常详情：{result["detail"]}`（保证 `fail_rows` 为空时必显示 `exit=N` 或 timeout 原因）；
   - 末尾 `revert_hint` 渲染保持 RFC 原句（`hint` 非空打 `  撤销本次合并：<hint>`，否则 `message` 非空打之）。
3. §3 C.2 补两条改前/改后纯函数断言（实现后补入 `attribute_baseline` 直调测试，纳入 `M436` 同一测试节点的断言体）：
   - `pre` 与 `post` 同为 `[F_old]` 且 `pre.detail="exit=1"`、`post.detail="exit=2"` ⇒ `r["status"] == "FAIL"`、`r["introduced_fails"] == []`、`r["pre_existing_fails"] == [F_old]`（用 `.get` 取键前先判 `isinstance(r.get("introduced_fails"), list)` 或只在实现后直调纯函数）。
   - `render_text` 对上述 dict（附非空 `revert_hint`）输出行里含 `F_old` 的 `FAIL` 行恰好 1 条（带 `存量` 前缀），不重复出现。

#### A-M4（子案 D）`--sync-offline` 远端已投递成功后 `mark_offline_synced` 失败：裸 traceback 或误导重试造重复 issue

**问题陈述**
RFC D.4 表格（`:324`）把 `--sync-offline` 成功路径写成「`send_github_issue` → 成功后 `mark_offline_synced` 回写状态」，退出码只列「成功 `0`；发送异常或无 token `1`（文件保持 `offline_pending` 可安全重试）；用法/文件格式/重复同步 `2`」。但 `mark_offline_synced` 的 `OSError`（读写权限、磁盘满、临时文件创建失败、`os.replace` 被占用）没有任何捕获与输出规定。这正是状态机里「远端状态已变、本地状态未变」的非原子缝隙，处置不当会直接造成重复云端投递。

**代码 / 实跑证据**
- `scripts/atlas_report.py:118-136` `send_github_issue` 内部 `urllib.request.urlopen` 是真 HTTP POST；RFC `:314` `mark_offline_synced` 描述为「写同目录临时文件后 `os.replace` 原子替换」，其错误类型为 `OSError`。
- RFC `:310` 只为 `read_offline_file` 规定 CLI 层 `try/except (OSError, UnicodeError, ValueError, KeyError)` 转 `exit 2`，未覆盖 `mark_offline_synced`。
- 两种直译实现的后果推演：
  - 实现把 `send` 与 `mark` 合在同一个 `try/except Exception` 里并 `return 1`：POST 实际已成功，用户/模型收到「发送异常返回 1」；按提示重跑 `--sync-offline` 时 `read_offline_file` 读到的仍是 `offline_pending`（回写失败），`send_github_issue` 再次执行 ⇒ **云端多出一条重复 issue**。
  - 实现完全不包 `mark_offline_synced`：未捕获 `OSError` 打裸 traceback 到 stderr，解释器进程退出码同样是 **1**，效果同上。
- RFC `:347`（§2.2 D 反方回应）自己把「返回码歧义导致模型重跑造重复 issue」列为核心风险并承诺「不要再重跑整条长文本命令，改用 `--sync-offline`」，本缝隙恰好抵消这一承诺。

**后果**
远端已创建 issue 却报告失败（返回码 1 + 崩栈或「发送异常」文案），本地去重标记仍为 `offline_pending`，任何一次自动或手动重试都会再发一条重复云端 issue；`--json` 模式下 stdout 为空或解析失败。

**修改建议（可直接补进 RFC `:314` 与 `:324` 表格下方，作为 D.4 子条 6）**
把 `--sync-offline` 的发送与标记回写拆成两段独立 `try`：
1. 发送段 `try/except Exception as e:` 只包 `send_github_issue`：失败时不动本地文件（保持 `offline_pending`），stderr 打 `ERROR: 离线补传未成功（未上云，可安全重试）: {type(e).__name__}: {e}`，`return 1`。
2. 发送返回 `issue_url` 后单独执行：
   `try: mark_offline_synced(path, issue_url); mark_ok = True` / `except OSError as e: mark_ok = False; print(f"WARN: 云端已投递成功（{issue_url}），但回写本地离线状态失败：{e}；文件仍为 offline_pending，请勿再用 --sync-offline 重发该文件（请先手工把首行 delivery_status 改为 synced 或移出队列目录）", file=sys.stderr)`。
   - `mark_ok` 为 True：`--json` 输出 `{"delivery": "remote", "issue_url": issue_url, "synced_from": str(path), "local_mark_synced": True}`，文本打印原成功行 `✅ 离线记录已补传至云端中心池: <issue_url>`，`return 0`。
   - `mark_ok` 为 False（云端确已上云）：`--json` 输出 `{"delivery": "remote", "issue_url": issue_url, "synced_from": str(path), "local_mark_synced": False, "error": str(e)}`（用 try 块保存的局部变量携带错误文本），文本打印 `✅ 离线记录已补传至云端中心池: {issue_url}` 加一行 `WARN（本地状态回写失败，勿重发）：{path}`，`return 0`（守 RFC 自定 `0 = 已上云/调用意图达成` 语义，杜绝重发）。
3. 在 §3 D.3 补一条测试（改后补强）：monkeypatch `mod.mark_offline_synced` 抛 `OSError("disk full")`，断言 `send_github_issue` 恰调 1 次、`main()` 无异常逃逸返回 `0`、文件 meta 仍为 `offline_pending`、stderr 含「勿」与「不要/勿重发」提示，`--json` 下 `json.loads(capsys.readouterr().out)` 得 `delivery == "remote"` 且 `issue_url` 正确。

#### A-M5（子案 D）`save_offline` 调用速写省略 `kind`/`trigger` 传参，测试只验默认类别导致 `--kind bug` 补传错标

**问题陈述**
`save_offline` 新签名默认 `kind="design-conflict", trigger="auto"`（RFC `:307`），但 D.4 表格 `--offline` 动作只写 `save_offline(...)`（`:322`）、默认路径降级落盘动作也只写「降级落盘」（`:323`），均未写明把 `args.kind`、`args.trigger` 传进去。而 §3 D 的测试（`:407-409`）只用默认参数跑 `--offline`，断言 meta 的 `delivery_status` 与 `title`，不查 `kind`/`trigger`。

**代码 / 实跑证据**
- `scripts/atlas_report.py:126-130` `send_github_issue`：POST JSON 的 `"title": f"[{kind}] {title}"` 与 `"labels": ["pipeline-rfc", f"kind:{kind}"]` 都由传入的 `kind` 决定。
- RFC `:324` 规定 `--sync-offline` 用 meta 里的 `kind` 调 `send_github_issue`（`:326` 还要求 `kind` 必须在 `KINDS` 内，默认回落的 `design-conflict` 恰好合法，校验不会拦住）。
- 因此实现若按表格速写 `save_offline(Path(args.root), args.title, body)`，运行 `atlas report --kind bug --trigger user --offline ...` 时：`body` 是用 `format_markdown` 现算的（正文里写 `bug` 与「用户显式要求上报」），但 meta 头却落成 `kind="design-conflict", trigger="auto"`；经 `--sync-offline` 上云后 GitHub issue 标题变成 `[design-conflict] ...`、标签变成 `kind:design-conflict`，与正文类别自相矛盾。现有拟议测试全部照常绿，抓不到这个错。

**后果**
非默认 `--kind`（如 `bug` / `tool-semantic` / `rule-friction`）的报告一旦走离线落盘再补传，云端 issue 标题前缀和 `kind:*` 标签被静默改错，直接污染设计池分类检索；`meta.trigger` 也与真实触发来源不符。

**修改建议**
1. 把 RFC `:322` 与 `:323` 中的落盘调用统一明写为：
   `save_offline(Path(args.root), args.title, body, kind=args.kind, trigger=args.trigger)`。
2. 在 §3 D.3 测试开头改用非默认参数落盘（如 `argv` 里加 `"--kind", "bug", "--trigger", "user"`），并在断言链补三句（纯新增断言，不破坏原红绿顺序）：
   - 首次 `--offline` 落盘后 `meta.get("kind") == "bug"`、`meta.get("trigger") == "user"`；
   - 随后 `--sync-offline` 时记录的 `send_github_issue` 调用参数里 `kind == "bug"`；
   - 生成的正文里含「用户显式要求上报」（来源不被改写为自动感知）。

#### A-M6（跨案 §3 测试设计）多条测试规格按字面实现会产生非 AssertionError 红或绿跑期假红

**问题陈述**
RFC `:388` 确立了正确的 Red First 总则（改前红必须是 `AssertionError`，不能是 `ImportError`/`KeyError`/`SystemExit` 或夹具早退），并且 A.1、B.3、C.2、D.1 等条已自觉采用 `getattr` / `.get` / 包 `SystemExit` 转成 `AssertionError`，方向正确。但同节还有五处具体写法与该总则冲突或自相矛盾，按字面实现会出现「改前红错了类型」或「正确实现后测试仍红」：

1. **A.3（`:394`）「断言背景文本含从 `shared/independent-review.md` 抽出的该行核心句（改前红）」**：改前契约 §10.1 里根本没有这条新 bullet（RFC A.1 才新增它）。测试若用 `re.search(pattern, text).group(0)` 抽期望句，改前 `re.search` 返回 `None`，报 `AttributeError` 而非 `AssertionError`；若测试直接调用实现里的 `_load_staged_scope_rule_text` 算期望值，又会变成同函数对同函数的同义反复。
2. **A.4（`:395`）「临时 git 仓造 `task.json`（`paths: ["server/a.py"]`）…走 `atlas_review` 会话派工生成真实 `review-request.md`」**：只带 `paths` 的裸 `task.json` 过不了活跃卡 `requirement_card_gate`（`requirement_mode_required`），在 `atlas_review` 进 `_run_review` 后、派工写盘前就被 `die(..., code=2)` 拦下，`review-request.md` 根本不会生成，读文件变成 `FileNotFoundError`（非 AssertionError 红）。另外从 `review-request.md` 解析候选清单若用 `packet.split(...)[1]`，改前无该格式时抛 `IndexError` 而非 `AssertionError`；直调 `write_review_request` 时其内部 `:622` 直接 `target.write_text` 不建目录，未先 `mkdir` 会抛 `FileNotFoundError`。
3. **C.5（`:405`）与 C-1.2 键名/输出通道不一致**：
   - C.5 写断言 `res.get("archive_index_reminder")` / `archived.get("git_add_reminder")` 非 None：前一个是函数名被当成了 `res` 顶层键，而 C-1.2（`:234,238`）真正定义的键是 `res["archived"]["git_add_reminder"]` 和 `cmd_archive` 各项 `info["git_add_reminder"]`（`cmd_archive` JSON 顶层键是 `archived` 列表，`atlas_workflow.py:2160`）。按 C-1.2 实现后，`res.get("archive_index_reminder")` 恒为 None，测试恒红。
   - C.5 写「`cmd_finish --json`（或 `archive --json`）有提醒时 stdout 仍能 `json.loads` 且 stderr 含 WARN」：但 C-1.2（`:238`）只为 `cmd_archive` 规定了 JSON 携带字段与文本行，**没有规定 stderr WARN**；选 `archive --json` 分支时 stderr WARN 断言无实现依据。此外 `cmd_archive` 不带 `--unit` 时，循环里遇到非 `completed` 卡在 `atlas_workflow.py:2144` 无条件 `print("跳过 ...")` 到 **stdout**，即便实现完全正确也会污染 `json.loads(p.stdout)`。
   - C.5 把「`archive_index_reminder` 纯函数直调断言」与 Red First 行为测试写在同一句里：改前 `wf` 模块没有 `archive_index_reminder` 属性，直调即 `AttributeError`，违反 `:388` 自己定的「先走已存在公开入口」规则。
4. **D.2（`:408`）`capsys.readouterr().out` 用法**：该条在同一测试里连续跑「默认路径①无 token」「默认路径②异常」「显式 `--offline`」「`--json`」多次 `main()`，却在末尾用 `json.loads(capsys.readouterr().out)` 解析。`capsys.readouterr()` 只返回自上次调用以来累积的捕获内容——如果中途没逐次清缓冲，前面非 `--json` 文本和多条 JSON 会拼在一个字符串里，`json.loads` 抛 `JSONDecodeError: Extra data`（正确实现也红）。

**代码 / 实跑证据**
- `scripts/atlas_review.py:1175-1188`：`task_file` 无论 `check_task_dir` 是否为 None 都指向 `root/.atlas/tasks/<unit>/task.json`，存在即跑 `requirement_card_gate(root, active_task, phase="verify")`，`not gate["ok"]` 直接 `return die(gate["message"], code=2)`，位置在 `write_review_request`（`:1464`）之前。
- `_support/workflow_plan.py:2038-2048`：`task.get("requirement_root")` 非非空字符串即返回 `ok=False`、`cause="requirement_mode_required"`。对照 `tests/test_atlas_review.py:425-443` 既有夹具能跑通，是因为 `make_project` 下根本没放 `task.json`（`task_file.is_file()` 为 False 跳过门）；RFC A.4 特意写了放 `task.json` 就会触发这道门。
- `scripts/atlas_review.py:621-622`：`target = agent_dir / "review-request.md"` 后直接 `target.write_text(...)`，无 `agent_dir.mkdir`（调用方靠 `build_background` 的 `outdir.mkdir` 兜住，单测直调绕过了它）。
- `scripts/atlas_workflow.py:2143-2145`：`for t in (targets if args.unit else pending):` 中 `if t.get("status") != "completed": print(f"跳过 {t['id']}...")` 无 `if not args.json` 保护；`:2156-2158` `if not moved:` 也无条件 `print("无待归档项...")` 并返回 `0`（JSON 模式下 stdout 不是 JSON 是既有行为，本批不改它，但测试必须避开）。

**后果**
按 RFC §3 字面写测试，Red First 记录里混入 `AttributeError`/`FileNotFoundError`/`IndexError` 假红，或实现修好后测试套件仍因测试自身 bug 全红，迫使实现者篡改正确代码去凑测试。

**修改建议（逐条替换进 RFC §3 对应条目）**
- **A.3**：测试内**硬编码**两个来自契约 bullet 的字面子串 `'全部候选文件'` 与 `'manifest.coverage.selected[]'` 及行首锚 `'- 应审口径：'`，断言 `assert '- 应审口径：' in bg_text and '全部候选文件' in bg_text`（改前 `build_background` 输出既无 `- 应审口径：` 也无 `全部候选文件`，纯 `AssertionError` 红；两个子串都在 RFC `:153` 契约 bullet 里逐字出现）。实现后在该测试内再补一条单源一致性断言：`assert _load_staged_scope_rule_text(root) in bg_text`（用 `from scripts import atlas_review` 模块属性访问，不在顶部 import 新名字，避免任何收集期风险）。
- **A.4**：夹具改为「用既有 `make_requirement_root(root, status="已确认")`（或 `run(root, "requirement", ...)` 官方链）生成确认落点，并写 `task.json` 含 `'id': 'TA'`、`'paths': ['server/a.py']`、`'requirement_root': <落点相对路径>`（`task_paths` 有效）」；直调 `write_review_request` 前写 `agent_dir.mkdir(parents=True, exist_ok=True)`。从派工单提取候选条目写成纯 Python 安全解析（如取 `## 审查范围` 到下一 `## ` 之间以 `  - \`` 开头的行，无匹配则 `[]`），断言 `sorted(found) == ["server/a.py", "server/b.py"]`（改前 `found` 为 `[]` 或 `server/b.py` 不在清单段 ⇒ 纯 `AssertionError` 红）。
- **C.5**：拆清 Red First 与实现后纯函数单测——
  - Red First 主钉走已存在公开命令入口：`finish --unit <ID> --json`（公开 `main`/`run` 入口），断言 `arch = payload.get("archived") or {}; rem = arch.get("git_add_reminder"); assert isinstance(rem, dict) and "git add --" in str(rem.get("command"))`（改前 `rem` 为 None ⇒ `AssertionError` 红）。文本模式另跑一条断言 stdout 含 `git add --`。
  - 实现后再补 `archive_index_reminder` 纯函数细测（untracked+unstaged 检出、全 `git add` 后返回 `None`、非 git 目录返回 `None`）。
  - `--json` 解析测试**只用 `finish --json`** 验证「stdout `json.loads` 且 stderr 含 `WARN`」；`archive` 改用带 `--unit <已完成ID>` 的 `archive --unit <ID> --json`，断言 `json.loads(p.stdout)["archived"][0]["git_add_reminder"]["command"]` 正确（不断言 stderr WARN，避开 `:2144` 无 `--unit` 时其它未完成卡向 stdout 打 `跳过` 行的既有行为）。
- **D.2**：改成 `@pytest.mark.parametrize` 拆成独立用例（① `get_token`→`None`，② `get_token`→`"tok"` 且 `send_github_issue` 抛 `RuntimeError("net down")`），或每次 `rc = mod.main()` 后**立即**调用 `out, err = capsys.readouterr()` 取本次 stdout 做断言（`--json` 断言只对单独一次 `main()` 的 `out` 跑 `json.loads`）。

### Minor

#### A-m1（子案 A）`agent-pointer.md:21` 保留的 worktree 示例命令缺 `--name`，复制执行 exit 2

**问题陈述与证据**
`patches/project-wiring/agent-pointer.md:21` 原文是 `atlas workflow worktree init <name>` 与 `atlas workflow worktree merge <name>`（位置参数形态），RFC `:191` 改写该条推荐 worktree 时写「保留原 worktree 操作句」。但 `scripts/atlas_workflow.py:2596-2603` 的 `worktree` 子命令只接受 `--name`（`required=True`），`action` 是 `{init,merge}` 位置参数，不接受 `<name>` 位置参数。本评实跑：
- `python3 scripts/atlas_workflow.py worktree init foo --dry-run` → `atlas_workflow.py worktree: error: the following arguments are required: --name`，rc=`2`。
- `python3 scripts/atlas_workflow.py worktree init --name foo --dry-run` → 正常打印 dry-run，rc=`0`。
对照 `docs/guide/quick-start.md:149` 写的就是正确的 `worktree init --name profile` / `worktree merge --name profile`。

**后果与修改建议**
本子案 A.6 把「一张卡一个 worktree」提为多卡隔离的主推荐路径，却把紧跟在后面的复制即跑命令写错，子代理/用户照抄第一步就 exit 2。把 RFC `:191` 中保留的操作句明确写成 `atlas workflow worktree init --name <name>` 与 `atlas workflow worktree merge --name <name>`（`worktree merge <name>` 一并补上 `--name`）。已核 `tests/test_project_wiring.py:55-63` 只钉 `逐卡交错`/`整个暂存区`/`atlas report` 等子串，改命令形态不影响既有措辞钉。

#### A-m2（子案 A）契约 bullet「自动背景须列出候选集」与 `build_background` 规格不符；规则抽取串拼接叠字

**问题陈述与证据**
1. RFC `:153` 拟入 `independent-review.md` 的契约 bullet 写「派工单与自动背景须列出该候选集并要求 round 1 全部列入 manifest.coverage.selected[]」，但 RFC `:184` 对 `build_background` 只规定「在『范围边界（机器核对）』小节后追加一行规则原文」——`build_background`（`atlas_review.py:459-489`）不会输出完整候选集清单（`_scope_check_lines` 在 `outside` 为空时只写个数，在 `staged` 为 True 且 `outside` 为空时也不会列出全部 `inside` 文件）。契约义务与 `build_background` 实现规格差一层。注：CLI 执行器本身按 git diff 自算 `Will review N`（`atlas_review.py:1328-1349`），不依赖 `background.md` 文本清单选文件。
2. 抽取正则本身**能命中**（本评实测见下「已核实无误」第 2 条），但 `^\s*-\s+\*\*--staged 应审口径\*\*[^\n]*` 的 `m.group(0)` 会保留行首空白（`  - **--staged 应审口径**…`），且 `\s*` 在 `re.MULTILINE` 下可跨空行吞入换行符。把它直接塞进 RFC `:176` 的 `- 应审口径：{_load_staged_scope_rule_text(root)}` 和 `:184` 的 `f"- 应审口径：..."`，产物会变成 `- 应审口径：  - **--staged 应审口径**（...）...`（多余 `- ` 前缀与加粗标签重复），甚至因首字符是 `\n` 把 bullet 断成空行。

**修改建议**
1. 把契约 bullet 中「派工单与自动背景须列出该候选集并要求 round 1 全部列入 manifest.coverage.selected[]」原地替换为「派工单（session）须列出该候选集并要求 round 1 全部列入 manifest.coverage.selected[]；自动背景（cli）须附本口径原文并在「范围边界」节列出 `paths` 外暂存候选（CLI 实审面仍以其 `--staged` diff 全集为准）」。这正好等于 `_scope_check_lines(staged=True)` 在 `staged` 时的既有输出职责与 `:184` 追加规则行的组合，`build_background` 无需再加候选列表代码，契约义务与实现规格完全一致。
2. 在 RFC `:155` 明确 `_load_staged_scope_rule_text` 返回值清洗规则（本评已实测通过）：`line = m.group(0).strip()`，再取 `text = re.sub(r"^-\s+\*\*--staged 应审口径\*\*[^：\n]*：\s*", "", line)`；若 `text` 非空则返回 `text`，为空则继续查下一个候选文件路径（三个路径全查不到再回落 `_STAGED_SCOPE_RULE_FALLBACK`）。这样返回值是纯正文句（`` `--staged` 审查的应审集 = ... ``），`write_review_request` 与 `build_background` 调用处统一写 `f"- 应审口径：{rule}"` 即干净无叠字、无多余 `- `、无跨空行断行。

#### A-m3（子案 C）`archive_index_reminder` 的入参、编码与 fail-soft 异常面需写死

**问题陈述与证据**
- RFC C-1.2（`:238`）对 `cmd_archive` 只写「计算 `rem`」，未写第二参传什么。`cmd_archive` 循环里 `t["_dir"]` 是**归档前源目录**（`archive_task` 已把文件移走），目标目录相对路径在 `info["path"]`（`_support/workflow_finish.py:1211` `str(dest.relative_to(root))`）。若实现传 `t["_dir"]`（或绝对路径），`git ls-files -- <源路径>` 查的是已搬空的旧路径，提醒静默失效。
- Windows 下 `str(dest.relative_to(root))` 含 `\`，RFC 只写 `files`「统一 `/` 分隔符」，未定义 `rel_posix` 的归一表达式；`"path": rel_posix` 与 `"command"` 会混入反斜杠。
- RFC `:226` fail-soft 只列了「超时（15s）或返回非零」；`git` 不在 PATH 时 `subprocess.run` 抛 `FileNotFoundError`（属 `OSError`），其它子进程异常属 `subprocess.SubprocessError` 不在 timeout 内，按字面写 `except subprocess.TimeoutExpired` 会漏捕并在 `finish` 已归档成功后崩栈。同时必须显式 `capture_output=True`，防止 git 报错输出直接打到 `cmd_finish --json` 的 stdout。

**修改建议**
把 RFC C-1.1/C-1.2 相关行改写为可直接照抄的实现规格：
- 入口：`rel_posix = str(rel_path).replace("\\", "/").strip()`；`if not rel_posix or not (root / ".git").exists(): return None`。
- 两次 git 调用统一 `subprocess.run(["git", "-c", "core.quotePath=false", ...], cwd=str(root.resolve()), capture_output=True, timeout=15)`；外层包 `try ... except (OSError, subprocess.SubprocessError): return None`，任一命令 `returncode != 0` 也 `return None`（`TimeoutExpired` 是 `SubprocessError` 子类，已自动覆盖）。
- `cmd_archive` 调用点明确写 `rem = archive_index_reminder(root, str(info.get("path") or ""))`（在 `_reindex_archived_card` 后、`moved.append` 前）。

#### A-m4（子案 B）`reference.md:541` 替换漏列 `AC_CLAIM_VERBS`；既有短语数是 19 不是 20

**问题陈述与证据**
- 本评实测 `len(workflow_plan.AC_INVARIANT_PHRASES) == 19`（`:553-558` 每行分别 5、6、5、3 项），与 `tests/test_atlas_workflow.py:1296-1300` 列出的 19 个断言短语一致。RFC `:72` 写「20 个字面短语」、`:199` 写「保留全部既有 20 项」均为计数笔误（追加 9 项后是 28 项而非 29 项；`:1307` 只查无重复，新 9 项与旧 19 项交集为空，本评 `len(set(ph)) == len(ph)` 实测通过，故不会炸测试）。
- `rings/facts/reference.md:541` 现句写「两个闭集以 `_support/workflow_plan.py` 的 `AC_INVARIANT_PHRASES` / `AC_CLAIM_VERBS` 常量为唯一真相源」。RFC `:216` 拟替换括号只写 `AC_INVARIANT_PHRASES` / `AC_INVARIANT_EXTRA_PATTERNS` 两常量，把仍然承担「剥离后查肯定动词」职责的 `AC_CLAIM_VERBS` 从契约指针里删掉了，与本条「`AC_CLAIM_VERBS` 不动、动词安全网不动」的设计自相矛盾。

**修改建议**
把 RFC `:72`、`:199` 的 `20` 改为 `19`（或写「既有全部项」）；把 `:216` 括号替换句改为「（否定短语与有界正则、肯定动词闭集分别见代码 `AC_INVARIANT_PHRASES`、`AC_INVARIANT_EXTRA_PATTERNS`、`AC_CLAIM_VERBS` 三常量，本表不抄词表）」，并把该句「剥离不变短语后不命中肯定认领动词」同步改为「剥离上述否定短语/正则命中段后不命中肯定认领动词」。

#### A-m5（M 钉登记与四段对拍）M434–M438 未指定固定变异锚点；同号多函数首段声明会撞门

**问题陈述与证据**
- RFC `:415` 要求 M434–M438 逐枚做四段变异对拍，`:381-382` 要求写进门册，但 §3 只描述了测试行为，**没有给每枚 M 钉指定唯一变异锚点与替换串**。门册既有条目（如 `shared/gates.md:166` 的 `M419`–`M425`）都是「具体变异动作 ⇒ 具体测试红」格式；不先写定锚点，四段对拍容易临时挑一个顺手变异充数，评审也无法核对「变异—测试」的对应关系。
- 对 M436（§3 C.2 混排了守恒①与新红②），若变异是「`introduced` 不过滤 `pre_sigs`（直接把全部 `post_fails` 当 introduced）」，测试只有断言 `introduced_fails == [new]`（**精确等值**）才会红；若只断言 `new in introduced_fails` 则是假绿。同理 M434 若只断言背景含「应审口径」四字，变异删掉候选列表时不会红。
- `tests/test_canonical_consistency.py:468-477` 的 `check_pin_registration` 调 `declared_pin_sites`（`scripts/ledger_snapshot.py:193-211` 用 `PIN_DECL_RE` 匹配 docstring 开头，本评实测正则为 `^\s*(M\d+[a-z]?)`）：同一 M 号若在两个 `def test_` 的 docstring **首段开头**声明，且未列入 `LEGACY_DUP_PINS`，直接报「同号多声明」门红。RFC C.2①/②、C.3、D.1（`--offline` 与 `--dry-run`）、D.3 都可能拆成多个测试函数，存在顺手都写 `M436：`/`M437：` 前缀的风险。
- 本评实测当前 `declared_pin_sites` 最大编号确为 `M433`（`M429` 未见、`M430–M433` 在 `tests/test_bug_backflow.py` 与 `tests/test_task_card.py`），`M434–M438` 当前均空闲；`PIN_DECL_RE.match("M434：…")` 为 True。

**修改建议**
在 RFC §3 测试防线末尾补一张固定变异定义小表（五枚编号若落刀顺延则整体换号，映射不变），并把 M436 的断言明确写成精确等值：
1. **M434**（声明在 A.1 唯一一个 `def test_` docstring 首段 `M434：…`）：锚点 `scripts/atlas_review.py` `write_review_request` 中控制 `## 审查范围` staged 候选清单输出的那一行 `if args.staged:`（连下一行列表头代码拼成多行锚字符串，注入前断言锚点恰好命中 1 次）改为 `if False:`。预期红：M434 测试断言 `## 审查范围` 段含 `` `server/b.py` `` 抛 `AssertionError`。门册短语：「M434 `write_review_request` staged 审查范围候选清单分支恒假 ⇒ M434 测试红」。
2. **M435**（声明在 C.1 唯一测试 docstring）：锚点 `_support/post_merge_check.py` `attribute_baseline` 纯存量抑制三条件 `if post_fails and not introduced and post.get("detail") == pre.get("detail"):` 前加 `False and `。预期红：M435 端到端断言 `returncode == 0` 与纯函数 `status == "ok"` 同时红（`AssertionError`）。门册短语：「M435 去掉存量抑制判据 ⇒ `worktree merge` 存量恒红桩测试退 1 红」。
3. **M436**（只声明在 C.2② 那一个测试 docstring；C.2① 标「守恒钉」且 docstring 不以 `M436` 开头）：锚点 `attribute_baseline` 中 `introduced = [f for f in post_fails if (str(f.get("name") or ""), str(f.get("detail") or "")) not in pre_sigs]` 替换为 `introduced = list(post_fails)`。测试断言固定写 `assert payload["post_merge_check"].get("introduced_fails") == [{"name": "new-door", "detail": "new err"}]`（精确相等）与 `assert ...get("pre_existing_fails") == [{"name": "old-door", "detail": "old err"}]`。变异后 `introduced_fails` 多出 `old-door` ⇒ `AssertionError` 红。门册短语：「M436 差集退化为全量 post FAIL（不扣基线）⇒ 只列新引入测试红」。
4. **M437**（只声明在 D.1 `--offline` 那个测试 docstring；`--dry-run` 若拆函数则 docstring 不以 `M437` 开头）：锚点 `scripts/atlas_report.py` `main()` 的 `if args.offline:` 独立分支条件改为 `if False:`（与 `--dry-run`/`--sync-offline` 联合判断处若共用一个 `if`，则锚定为 `--offline` 专属提前 return 块）。预期红：落入默认分支调用 `get_token` 间谍，无论间谍抛错还是被 `try` 吞后返回非 0，都触发测试的 `AssertionError`（建议间谍改成「记录调用次数 `spy.append(1)` 并返回 `None`」配合 `assert spy == []` 断言，报错原因最直观且不会被 `except Exception` 改变失败位置）。门册短语：「M437 `--offline` 短路失效走默认取 token 分支 ⇒ 凭据间谍断言红」。
5. **M438**（只声明在 D.2 参数化基函数一个测试 docstring 上——注意：`pytest.mark.parametrize` 展开的多节点同属**一个** `FunctionDef`，`declared_pin_sites` 只记一次，不撞同号查重）：锚点默认路径降级落盘后的 `return 1` 改为 `return 0`。预期红：`assert mod.main() == 1` 抛 `AssertionError`。门册短语：「M438 默认路径降级退出码退回 0 ⇒ 三态退出码测试红」。

#### A-m6（Golden 录制）`--check` 漏 `--installer install.py` 会崩；HEAD 基线已有摘要戳欠账须写明

**问题陈述与证据**
RFC `:416` 写「先落本批实现提交 → 在该提交的干净临时 worktree 里 `harness.py --record --installer install.py` → … → 并跑 `harness.py --check` 确认 8/8 PASS 且 `behavior` 面无未预期差异」。后半句 `--check` 没带 `--installer install.py`。本评把 golden JSON 复制到 `/tmp`（不碰仓内文件）实测：
- 省略 `--installer` 跑 `harness.py --check`：`harness.py` `resolve_installer(None)` 默认选 `bash install.sh`；其 `BASE_PATH` 固定系统路径使 `install.sh` 的 `ATLAS_PYTHON` 解析到低于 3.10 的解释器，在 `sc_fresh` 直接抛 `AssertionError: proj: expected exit 0, got 2`（输出 `错误：ATLAS_PYTHON 指向的解释器不可用或低于 Python 3.10：<PYTHON>`），进程退出码 1，根本跑不出 8/8。
- 带 `--installer install.py` 在 HEAD `95f7e1a` 跑 `--check`：结果 `7 PASS / 1 FAIL` —— `guard-untracked` 报 `run[0] output 第 7 行` 差一行：
  - 基线：`本副本（fixture-stamp）与当前源包（330cf38ee7258668）不一致——覆盖自负。`
  - 实际：`本副本（fixture-stamp）与当前源包（2f872bf8bb8bb865）不一致——覆盖自负。`
  - `git log` 核实 `guard-untracked.json` 最后录制于 `d358852`（RFC-20261229-02 合入），之后 `f422d83` 等改包装配集的提交未重录该戳行（当前工作树未跟踪 RFC 与 `.gitignore`/`QUEUE.md` 均不在 `pkg_digest` 装配集白名单内，不影响该摘要）。

**后果**
落刀者按 RFC 字面跑 `--check` 直接撞 `AssertionError`；或在 `--record` 后核对 diff 时看到 `guard-untracked` 的 `runs[0].output` 多了非文件哈希行差异，误判为行为回归或漏审的异常差异。

**修改建议**
替换 RFC `:416` 中两条命令与 diff 核对描述为：
```bash
uv run --offline --no-project --python 3.12 python3 proposals/RFC-20261103-04-installer-golden/harness.py --record --installer install.py
uv run --offline --no-project --python 3.12 python3 proposals/RFC-20261103-04-installer-golden/harness.py --check --installer install.py
```
并在文字里写明：① `--record` 与 `--check` 必须同带 `--installer install.py`（缺省 `install.sh` 在 harness 固定 `BASE_PATH` 下会因 `ATLAS_PYTHON` <3.10 exit 2 崩断言）；② 已实测基线 HEAD 用 `install.py` 跑 `--check` 为 7/8，`guard-untracked` `run[0]` output 第 7 行包摘要戳滞后（`330cf38e…` → `2f872bf8…`），本批又改了 `patches/`、`scripts/`、`_support/` 装配集文件，重录后该行更新为新的包摘要属预期差异（连同 `tree` 中 `.atlas` 文件哈希与 `MANIFEST` 相关增量一起核对），重录后 `--check --installer install.py` 应 8/8 PASS，且 `compare_split(... )["behavior"]` 中除该包摘要戳行外无其它行为差异。

#### A-m7（子案 D）离线文件读写与 `--json` 错误输出的边界细节

**问题陈述与证据**
以下都是小改动即可消除的边界隐患，分别附实测或源码依据：

1. **`read_offline_file` CRLF 与首行无尾换行处理**：RFC `:311` 要求首行以 `META_SUFFIX` 结尾并返回「去掉首行与其后一个换行后的剩余正文」。本评实测：若离线文件被 Windows 编辑器存成 CRLF 且读取时未做换行归一（如 `read_bytes().decode()` 或 `open(..., newline="")`），首行末尾带 `\r`，`line.endswith(" -->")` 为 **`False`**，会把合法文件误判为「缺元数据头」拒绝补传；用 `Path.read_text(encoding="utf-8")`（默认 universal newlines）读则无此问题。另外只有 meta 行、无尾换行的截断文件用 `first, rest = text.split("\n", 1)` 会抛 `ValueError: not enough values to unpack (expected 2, got 1)`（虽然 CLI 捕 `ValueError` 可转 2，但报错文案会变成英文解包错而非清晰的格式错误）。
2. **`mark_offline_synced` 原子替换改文件权限与 meta 转义重复实现**：本评实测 `open("x", encoding="utf-8")` 新建文件 mode 为 `0o644`，`tempfile.mkstemp(dir=...)` 建临时文件 mode 为 `0o600`；`os.replace` 替换后文件权限会从 `0644` 变 `0600`。此外若 `mark_offline_synced` 另写一遍 `json.dumps` 而漏掉 `.replace("<", "\\u003c").replace(">", "\\u003e")`，或直接在原文本上做字符串替换改 `delivery_status`（假定无空格格式），前者在 `issue_url` 异常时失去注释防闭合保护，后者在序列化格式稍变时不命中。写失败时还可能留下半截临时文件在 `atlas-reports/`。
3. **`save_offline` 落盘 `OSError` 裸 traceback 且退出码撞 1 的语义**：RFC `:322`/`:323` 只规定 `save_offline` 捕获 `LayoutError` 返回 `2`。若磁盘满或 `atlas-reports` 目录权限不足，`save_offline`（`scripts/atlas_report.py:102,111` 的 `mkdir`/`open("x")`）抛 `PermissionError`/`OSError` 未被捕获 ⇒ 解释器裸 traceback 且进程退出码恰好是 **1**。对 `--offline` 而言 `1` 不在契约表里（契约规定显式 `--offline` 成功落盘返回 `0`），且用户/模型无法区分「文件已落盘但云端失败」与「根本没落盘」。
4. **`--json` 非零退出分支的 stdout 形态不一致**：RFC `:317` 统一约定「JSON 输出单行 `json.dumps(...)` 到 stdout…绝不污染 `--json` 的 stdout」，但 `:324` `--sync-offline` 无 token/发送异常/格式错/重复同步写的是「stderr 报错返回 `1`/`2`」——未说明此时 `--json` 是否也往 stdout 输出错误 JSON。机器调用方若对所有 `--json` 调用无条件 `json.loads(stdout)`，遇到 stderr-only 失败会拿到空串崩解析。

**修改建议**
1. 在 RFC `:310-311` 写明：`text = path.read_text(encoding="utf-8")`（借 universal newlines 消除 `\r`；若不用 `read_text` 则先对首行 `.rstrip("\r")` 再判 `startswith`/`endswith`）；切分用 `first, sep, body = text.partition("\n")`，若 `not sep` 则 `raise ValueError("离线文件元数据头后缺正文换行")`；再 `first[len(META_PREFIX):-len(META_SUFFIX)]` 交给 `json.loads`。`body` 不做额外 strip（保留原四段正文逐字）。
2. 在 RFC `:306-314` 抽一个模块私有单源 `_format_offline_meta(meta: dict) -> str`（内容就是 `META_PREFIX + json.dumps(..., ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace(">", "\\u003e") + META_SUFFIX`），`save_offline` 与 `mark_offline_synced` 都调它。`mark_offline_synced` 用 `fd, tmp = tempfile.mkstemp(prefix=".atlas-report-", dir=str(path.parent))` 后 `os.close(fd)`（或 `os.fdopen` 写 UTF-8），写前/写后 `os.chmod(tmp, stat.S_IMODE(path.stat().st_mode))` 保留原权限再 `os.replace(tmp, path)`，并用 `try ... finally` 在 `os.path.exists(tmp)` 时 `os.unlink(tmp)` 清理异常残留。
3. `save_offline` 在两处调用点的捕获从 `except LayoutError` 改为 `except (LayoutError, OSError) as exc:`：打 stderr `ERROR: 离线队列落盘失败（未生成离线文件）: {exc}`，`--json` 下按第 4 点约定输出错误对象，统一 `return 2`（环境/落盘失败，绝不让它退成「已落本地待重传」的 1）。
4. 在 RFC `:317` 统一约定后补一句定死错误形态：「凡 `--json` 模式非零退出（1 或 2）的分支，除 `argparse` `parser.error` 用法错误（退出 2，argparse 固定写 stderr）外，stdout 统一输出单行 `{"delivery": "error", "error": "<原因>"}`（`--sync-offline` 无 token/发送失败退出 1 时同样输出该对象，并附 `"path": str(path)`），stderr 仍打人读原因；成功类 JSON 的 `delivery` 取值仍闭集于 `remote` / `local_offline` / `dry_run`」。并在 §3 D.3 为 `--json` 下 `--sync-offline` 无 token 失败补一条断言：`rc == 1` 且 `json.loads(capsys.readouterr().out)["delivery"] == "error"`（逐次清 `capsys` 缓冲）。

## 已独立核实无误的关键点

以下关键点均由本评亲自读源码并实跑验证成立（非引用 RFC 自述）：

1. **冻结哈希与基线一致**：开始与结束 `shasum -a 256` 均为 `b8a52b2a2376d975596d79f6b25368a698828576e3df5c037d3c71f5d62de0e0`，前缀匹配；HEAD 确为 `95f7e1a`；评审全程未改仓内任何文件，临时探针均已清理。
2. **A 的契约抽取正则确实命中，但需注意 `\s*` 前导空白**：本评把 RFC `:153` 的 bullet 原文（带 `**--staged 应审口径**`、反引号、全角括号）插入真实 `shared/independent-review.md` §10.1 后，按 `_load_convention_rules_text` 同款 `re.search(r"^###\s+10\.1\b.*$", text, re.MULTILINE)` 切片再跑 `re.search(r"^\s*-\s+\*\*--staged 应审口径\*\*[^\n]*", seg, re.MULTILINE)`：缩进 2 空格与不缩进两种放置均 `match=True`（`--` 在正则里无特殊含义，反引号无影响），仅返回串含前导空白与 `- `（见 A-m2 清洗建议）。插入 `independent-review.md` 的 bullet 无具体框架名，不触 `global-rules.md` §1。
3. **A 的 `review`/`verify` 断点取证与封口判据属实**：
   - `write_review_request`（`atlas_review.py:414-433, 590, 606-608`）现版只输出「疑似超出任务卡 `paths`」且 `selected[]` 无应审定义；`workflow verify` 确实固定向 `atlas_review.py` 传 `--staged`（`scripts/atlas_workflow.py:1496-1500`）。
   - `atlas_review.py:1442-1448` 的 `expected` 取自 `selected` 长度，`:1486` `reviewed` 取自 `completed`，`review.json.review_scope.files` 来自 `scope-manifest.json` 的 `files`（`:1511-1514` `reviewed ∪ inherited`，经 `cli_review_convert.py:311-314,428-435` 落盘）；`_scope_matches`（`workflow_finish.py:318-342`）比对的是暂存全集与该 `recorded` 的差集，`extra_card`（根相对 `TASK_CARD_PREFIX`）在 `:340` 豁免、`extra_review`（`:364-367`）与 `extra_other`（`:368-370`）判 `scope_stale`。RFC `:60` 行号与机制描述属实。
4. **A 的 `_staged_candidates` 剔 `.atlas/tasks/` 在单树与多树下都与 `_scope_matches` 路径形态一致、无意外副作用**：
   - `TASK_CARD_PREFIX` 确在 `_support/layout.py:69` 定义为 `.atlas/tasks/`。
   - `_staged_paths`（`atlas_review.py:900-915`）多树分支调 `change_set.staged_files(root, trees)`，`_scope_matches`（`workflow_finish.py:114-115, 270`）多树也调同一个 `change_set.staged_files`；单树均为 `git diff --cached --name-only --no-renames` 根相对路径（`change_set.py:69-71` `_map_tree_path` 对非 `.` 树返回 `f"{tr}/{rel}"`）。因此成员子树的 `<member>/.atlas/tasks/...` 在两侧都**不**命中根前缀 `.atlas/tasks/`、都保守按非豁免处理，两侧判定严格一致（RFC `:59,160,351` 自述属实）。
   - 全仓 grep `_staged_candidates` 调用点只有 `_run_review` 的 `scope_candidates`（`:1360,1422`）、`_inherit_prior_scope`（`:983`，且在 `:1508` 被调时不传 `staged`）与 `_incremental_breakdown`（`:1029`），不进 `candidate_fingerprint`。剔除 `.atlas/tasks/` 后：不继承卡面文件无碍（`_scope_matches` 对 `extra_card` 放行）；`allowed_extra`（回推/写回产物）仍在候选里属「宁多审不漏审」超集方向，封口门只罚漏审 `extra` 不罚多审（`:345-386`），安全。
   - `_conventions_pointers`（`:267-272`）在 `task_paths` 非空时本就只取 `cls["inside"]`，剔除 `.atlas/tasks/` 只影响未声明 `paths` 的边角，方向合理。
5. **A 的 `agent-pointer.md` 其余前提与真实门判据相符，既有措辞钉可守**：
   - `freshness_fail` 真实存在（`workflow_finish.py:1488`）：未暂存未跟踪非豁免文件走 `undeclared` FAIL（`:999-1005`），已暂存文件审后再改工作树走 `half` 半暂存 FAIL（`:993-998`）与 `review_worktree_stale`（`:578-585`）。
   - 「受审实现 finish 前先 commit 会撞 `scope_stale`」与 `independent-review.md:223` 逐字一致；`tests/test_project_wiring.py:60` 只钉 `逐卡交错` 与 `整个暂存区`，RFC 保留这两个子串即可。
6. **B 的拟议词表与有界正则组合实测通过全部既有 28 例与 RFC 全部目标探针，且无回溯灾难**：
   - 本评把 4 个 `AC_INVARIANT_EXTRA_PATTERNS` 放最前、9 个新短语追加到 `AC_INVARIANT_PHRASES` 末尾、其后接按长度降序的短语与裸 `不变(?=$|[)）\]】])` 拼成新 `_AC_INVARIANT_RE`，在内存打桩 `workflow_plan` 后用真实 `pytest` 跑 `tests/test_atlas_workflow.py` 的 `test_plan_ac_claim_window_rule`（AST 实测参数恰为 **28** 组）+ `test_ac_claim_closed_sets_are_code_constants` + `test_plan_skips_invariant_declaration_ac`，结果 **`30 passed, 319 deselected in 1.80s`**，零翻案（含「`AC-X 不变量` / `不变式` 不算不变短语」「`把…保持不变改成已更新`」「`保持不变，但本卡移除了…`」等全部守住）。
   - RFC §1.2 表的 8 个独立 SKIP 句（含 issue #158 原句、`回归基准为…` / `以…为回归基准`、`保持现状（不重验）` / `保持现状`、`仅作对照，不承接…`、`不在本次修改范围`、`不做任何修改`）在新正则下全部判 `SKIP`，且改前旧正则下 8 句 `_ac_claim_skips` 全部返回 `[]`（逐句实测），证明这 8 条改前全是**纯 `AssertionError` 红**。
   - RFC §1.2 的 5 个 CLAIM 句与 §3 B.1 的 4 个额外边界句（`不受本次卡改动影响，但增加重试`→CLAIM、`| AC-ITEM-001 | 回归基准，非本次范围 |`→SKIP、`把回归基准改为 AC-ITEM-001`→CLAIM、`修改 AC-ITEM-002，回归基准为既有 AC-ITEM-001`（`candidates` 含两 AC 时）→只认领 `AC-ITEM-002` 跳过 `AC-ITEM-001`）全部实测符合目标。
   - 回溯安全性：`不受[^。；;，,、\n]{0,8}?影响` 排除了全部切句符与 `window` 连接符 `，`（即排除了 `，` 边界），不会跨分句吞动词；`{0,8}?` 有界非贪婪，本评跑三条万字符病理输入（`不受`+`a`*10000+`影响`、`不受`+`，`*5000`、 `(不做)*5000+修改`）耗时分别约 `0.020ms / 0.010ms / 0.620ms`，无 ReDoS。
   - 边角方向安全：`不在本次调整范围` 等正则未覆盖变体落回 `CLAIM`（宁多认不漏认）；`仅作参考，不新增任何处理逻辑` 实测判 `CLAIM`（`新增` 在剥离段外仍命中 `_AC_CLAIM_VERB_RE`）。
   - 域归属 B 不动 `_card_affected_domains` / `resolve_ac_domains` 正确：本评实测机器行 `**affected_domains**：`（值空）经 `_requirement_fields_from_text` 解析为 `{"affected_domains": ""}`，`raw is not None` 走 `_parse_domain_list("")` 返回 `[]`（`_support/workflow_plan.py:717-724`）。另外注意 B.2 端到端测试若用 `_plan_with_body`（`AAA_FACTS` 只有 `AC-AAA-001`），须把 issue #158 原句里的 `AC-ITEM-001` 换成真实已知 `AC-AAA-001`（或另加含 `AC-ITEM-001` 的 facts 文件）——RFC `:398` 已写「含真实已知 AC」，照此执行时 `task["acs"]` 改前为 `["AC-AAA-001"]`，断言 `== []` 为纯 `AssertionError` 红。
7. **C 的 `run_check` 返回键、`rows_parsed` 覆盖与基线差集主路径自洽（除 A-M3 那一分支）**：
   - `run_check`（`post_merge_check.py:94-116`）四个 return 点与 RFC C-2.1 的四类 `rows_parsed` 映射一一对应（`unavailable` False、timeout `status=FAIL, fails=[]` False、非 JSON `rows=None` False（此时若 rc≠0 则 `status=FAIL, detail=exit=N（输出不是 JSON，按退出码判）`）、`rows` 解析成功 True）。本评模拟验证：非 JSON 非零退出与 timeout 因 `rows_parsed=False` 走 `baseline_ok=False` 分支 fail-closed 保 `status=FAIL`、`suppressed_revert=False`，不会误抑制；`rows_parsed=True` 但 `fails=[]` 的非零退出（Case ②b）因条件① `post_fails` 非空不满足也保 `FAIL`（RFC 文字与公式在此一致）。
   - Case ①（post FAIL 且 `fails` 非空与 pre 完全一致、`detail` 也相同）正确判 `status="ok"`、`suppressed_revert=True`、`fails` 保留审计、`pre_existing_fails` 齐全；Case ⑤（pre 红 post 绿）保持 `status="ok"`、`pre_existing_fails=[]`；Case ④（pre `old`、post `old+new`）在 `introduced_fails` 无重叠的正确公式下输出 `introduced=[new]`、`pre_ex=[old]`。
   - `cmd_worktree`（`atlas_workflow.py:2412-2461`）：`--dry-run` 在 `:2413-2415` 提前返回不跑基线；`--no-check` 用 `getattr(args, "no_check", False)` 判时 `pre_check=None` 且 `_merged` 走 `skipped` 分支，桩调用 0 次；两条成功路径（`:2445` 普通 merge 与 `:2461` 自动并集 `_index.md` 后 commit）都汇聚到 `_merged()`，`pre_check` 闭包共用正确。原退出码行 `return EXIT_GATE_FAIL if pmc["status"] == "FAIL" else 0` 不改即可让纯存量归因后的 `status="ok"` 退 0、引入红退 `EXIT_GATE_FAIL`(1)，退出码闭集仍 `{0,1}`。
   - 锁与副作用安全：`worktree` 外层 `WriteLock`（`atlas_workflow.py:2645-2651`）内跑两次 `atlas_check --fast` 与现状单次调用同位置；`atlas_check.py` 不写 `WriteLock`，`--fast` 跳过真跑与出厂测试，只写 `.atlas/runs/check-events.jsonl`（`atlas_check.py:1544-1583` 捕获所有写异常，且 `.gitignore:9` 已忽略 `.atlas/runs/`），不会污染 merge 工作树或索引。
   - 既有 2 条恒红桩测试改桩方案可行：`tests/test_atlas_workflow.py:5806-5832` 两条测试用「合入 `new.txt` 后才 FAIL」的桩后，pre 快检绿、post 快检红，M419 测试仍验 `rc=1`/`合并后快检：FAIL`/`git revert -m 1`（main 有 `main.txt` 前进所以是真合并 `case="merge"`），JSON 测试 main 未额外前进所以是快进 `case="ff"`，原断言全部保留可过；其它 `run_check` 单测（`:5782-5803`）只断言既有键子集，加 `rows_parsed` 不破。全仓无「非 FAIL 时 `revert_hint.hint` 非空」断言，`revert_hint` 五档函数本身不动故 M420–M422（`tests/test_atlas_workflow.py:5685-5723`）不受影响。`gates.md:166` 的「post_merge 族 13 条」当前实测确为 13 个函数，新增测试后顺手把该数改成新实收值或去数字化即可。
8. **C 的 `archive_index_reminder` git 参数与 `cmd_finish --json` 输出安全性（按修正后规格）**：
   - 本评在 `/tmp` git 小仓实测 `git -c core.quotePath=false ls-files --others --exclude-standard -z -- <rel>` 与 `git -c core.quotePath=false diff --name-only -z -- <rel>`：含空格、中文、双引号、`'`、换行的文件名在 `-z` 下原样以 `\0` 分隔返回（无 C 风格转义引号），且输出路径为相对 cwd（项目根）的 `/` 分隔路径。`git diff` 不带 `--exit-code` 时有差异返回码也是 0，与 RFC 判非零返回 None 不冲突。
   - 归档目录相对路径形态为 `.atlas/tasks/archive/YYYY-MM/<unit>`，`unit` 受 `UNIT_RE = ^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$`（`workflow_plan.py:47`）约束，目录名本身绝不含空格/引号，`f'git add -- "{rel_posix}"'` 的 shell 双引号形式对目录路径本身安全；`git add -- "<dir>"` 一条命令同时收 untracked 与 unstaged tracked（含 `record_delivery` 在 `_reindex_archived_card` 之后重写的 `delivery.json`），而 `card_untracked` 只看 `git ls-files` 索引，执行后确实可消。
   - `cmd_finish` 成功路径 `res` JSON 在 `atlas_workflow.py:1895-1896` 一次性 `print(json.dumps(res...))`（`extract_deferred_findings` 在 `:777` 的 stdout 打印仅在登记了存量 Critical/Major 时触发，那种卡 `review.json` 为 WARN/FAIL 走不到 finish 成功 JSON 分支），按 C-1.2 把提醒 WARN 打到 `stderr` 且 git 子进程 `capture_output=True` 即可保证 stdout 纯净可 `json.loads`（失败分支 `:1861` 的 paused JSON 到 `:1863` `die` 也只往 stderr 写错误，`json.loads(p.stdout)` 仍成立）。
9. **D 的 meta 转义/还原、凭据链安全、`bin/atlas.js` 透传与消费者盘点全部站得住**：
   - meta 序列化 `.replace("<", "\\u003c").replace(">", "\\u003e")` 实测对 5 类恶意/极端标题（含 `-->`、`<script>alert(1)</script>`、字面 `\u003c`、双反斜杠、英文双引号、`\n`、`\r\n`、中文 emoji 超 40 字长标题、完整伪造 `<!-- atlas-report: ... -->` 标题）往返全部 `json.loads` 后逐字等于原 dict：JSON 转义了字符串内换行与反斜杠，物理行绝无内嵌换行；转义 `<`/`>` 后整行只有 `META_PREFIX` 的一个 `<` 与 `META_SUFFIX` 的一个 `-->`，HTML 注释不可能被标题内容提前闭合；Python `json.loads` 原生把 `\u003c` 还原为 `<`。
   - `get_token` 传 `env={**os.environ, "GIT_TERMINAL_PROMPT": "0"}` 保留全部既有环境键（`PATH`/`PATHEXT`/`SystemRoot`/`USERPROFILE` 原样复制），git credential helper 仍可用且禁止终端交互询问；`--offline` 与 `--dry-run` 在物理分支上不调用 `get_token()` 的设计（RFC `:303`）可彻底保证零凭据零联网。
   - `bin/atlas.js:680-692` 确实把 `args.slice(1)` 原样追加在 `--root <cwd>` 后，`spawnSync` 不改 cwd，故相对路径 `--sync-offline <file>` 在 Python 侧按同一 cwd 解析正确；`exitWithResult`（`:154-160`）原样以 `res.status` 退出，透传 `0/1/2` 无需改 JS。位置子命令 `atlas report sync` 不支持、用 `--sync-offline` 命名参数透传可行的判断属实。
   - 消费者盘点：全仓 `reports_dir` 代码引用只有 `_support/layout.py`、`refresh_structure.py:71`（仅取 `reports_dir` 目录前缀做新鲜度脏面豁免，不读文件内容）、`atlas_report.py` 自身；`gen_e2e_scripts.py` 里的 `reports_dir` 形参接收的是 `reviews_dir`（审查报告目录，与 `atlas-reports` 无关）。`tests/test_facts_migration.py:353` 只在自建 `atlas-reports/.../README.md` 上验证不改写，不解析首行 meta。故 `save_offline` 加首行 meta 不会打坏 `test_facts_migration.py` 或任何扫描 `atlas-reports/` 的逻辑。
   - `LayoutError` 是 `ValueError` 子类（`_support/layout.py:36`），`json.JSONDecodeError` 也是 `ValueError` 子类，RFC 的 `except (OSError, UnicodeError, ValueError, KeyError)` 能兜住编码错、JSON 解析错、`LayoutError` 与键缺失；`_support/workflow_causes.py:31` 确有「4–129 与 131+ 不分配」注释，复用 `0/1/2` 符合仓规；D.4 `kind` 不在 `KINDS` 报格式错退 2 与 `send_github_issue` 的签名（5 位置参 `(repo, token, title, kind, body)`）匹配，RFC 对「用 meta 的 `title`/`kind`/`body` 调」的描述与 POST 载荷 `f"[{kind}] {title}"` 一致。
10. **Red First 改前红机制整体框架可靠（除 A-M6 列出的五处具体写法）**：A 用公开函数/入口断言新行为、B 8 个 SKIP 句改前全返回 `[]`（实测）、C M435 恒红桩改前必 rc=1 且含 `git revert`（断言 rc==0 为纯 `AssertionError`）、C 桩调用次数 `==2` 改前只调 1 次必 `AssertionError` 红且 `--no-check ==0` 标为守恒、C.2/C.5 对新增 dict 键统一用 `.get()` 避免 `KeyError`、D 用 `try: rc = mod.main() except SystemExit as e: raise AssertionError(...)` 把改前 argparse `SystemExit(2)` 转成 `AssertionError`、D.2 改前默认降级返回 0 断言 `==1` 纯 `AssertionError` 红、D.5 `get_token` 用 `(kwargs.get("env") or {}).get("GIT_TERMINAL_PROMPT") == "0"` 避免 `NoneType` 下标报错——这些写法经核对在对应改前代码路径上都会以 `AssertionError` 失败，而不是导入错或 fixture 崩。
11. **联动税与门册行锚计划可行**：`shared/gates.md` 当前确为 220 行，`:161` 确为 `test_atlas_report.py` 行、`:166` 确为评审闭环/post_merge/atlas_review 行；`shared/single-source.md:32` 确为「独立审查的约定对照义务」行；`rings/facts/reference.md:541` 与 `:568`、`docs/guide/quick-start.md:149`、`docs/innovations/self-reporting.md:64-74`、`DESIGN.md:709`（D241，下一最大号为 D242）行号本评逐一核对全部准确。按 RFC 计划跑 `sync_artifacts.py` + `test_platform_skips.py`/`test_map_anchors.py`/`test_canonical_consistency.py` 三件套与 `ATLAS_TEST_ENV=macos` 全量可覆盖三层联动；本批只在 3 个既有测试文件加测试、不新建测试文件不加 `skipif` 的约束能避开 `platform_skips.json` 分区改动。另注意 `shared/gates.md:166` 门册写死的「post_merge 族 13 条」在加测试后记得同步。

---

## r2 复评

### r2 元信息与裁决

- 评审对象：`proposals/RFC-20261230-01-issues-157-160-pipeline-fixes.md`（r2，实测 610 行）
- r2 冻结哈希核对：**开始与结束两次实测均一致**。`shasum -a 256` 两次均为 `b124820f46c53b313e4f7643760217ed462cbdfdc722a18c219f2cfd9c16bc72`，前 16 位 `b124820f46c53b31` 与派工单给定值完全匹配。
- HEAD：`5d5d412e834af6d480208e60f3634811d85147d9`（`5d5d412`）。
- 复评日期：2026-12-30
- 只读纪律确认：全程未修改仓库内任何文件；`git status --short` 评审前后逐字一致（`M .gitignore`、`M duty-review/QUEUE.md`、三个未跟踪的 RFC/REVIEW 文件）。所有实跑探针均在 `/tmp` 临时目录或 `uv run` 内存内执行，golden `--check` 通过复制到 `/tmp` 的 golden 目录运行，临时目录均已删除。
- **r2 裁决结论**：**通过**
- 一句话理由：r1 的 13 条 findings（6 Major + 7 Minor）经逐条 Read r2 §2.1/§3 实际规格核对全部真闭环，两个交叉确认点均认可，r2 未引入新的 Major/Critical 缺陷；仅 §3 A 组三条测试的夹具速写参数尚有三处可实跑复现的小坑（A4 的 Namespace 字段、A3/A5 未建 `server/` 目录的 `stage`、A5 `cli.json` 嵌套模板），作为一条 Minor（A2-m1）给出精确替换文本，落刀写测试时一并吸收即可，无需再来一轮 RFC 冻结复评。

### r1 findings 闭环核对表

| Finding | 状态 | 核实摘要（r2 正文落点与实跑证据） |
|---|---|---|
| A-M1 | 已闭环 | §2.1 A.4 的 round 1 与 round ≥ 2 分开：round 1 列全部候选并写「须全部同时列入 `coverage.selected[]` 与 `coverage.completed[]`」；round ≥ 2 不重列候选全集，只追加 `- 本轮实审清单：以上文「增量复审覆盖」节...` 并明写继承条目「不要写入 selected[] 或 completed[]」。节位置仍在 `*incremental` 之后，「上文」指代正确。保留的基础第二行 `- 应审文件：在产物 manifest.coverage.selected[] 中逐项列出本次实审范围` 与 round ≥ 2「`selected[]` 只装本轮必审、不装继承条目」完全同义，不构成冲突；契约 bullet 也写明两轮差异，不会诱导 `M != N`。契约 bullet 与 `_STAGED_SCOPE_RULE_FALLBACK`、派工单口径三者一致；`_staged_candidates` 剔根相对 `.atlas/tasks/` 并保住三个早退分支。 |
| A-M2 | 已闭环 | §2.1 B.2 改为 `被判为不变声明/参照声明，未计入本卡 acs`，保留连续子串 `不变声明`、`未计入本卡 acs`、`WARN（AC 认领）` 前缀与「若本卡确需认领，请把认领单独写一行」指引；§2.3 更正了原「已 grep 无断言」误述，明确引用 `:1242`、`:1405` 守恒。 |
| A-M3 | 已闭环 | `attribute_baseline` else 分支固定 `introduced_fails = list(introduced)`，不写 `or post_fails`；删除 `suppressed_revert` 后逐分支核对了「`status == "ok"` 且 `pre_existing_fails` 非空」的等价性：非 FAIL 分支显式 `pre_existing_fails=[]`；`not baseline_ok` 分支 `status="FAIL"`；`baseline_ok` else 分支 `status="FAIL"`；唯一能让 `status=="ok"` 的是纯存量三条件分支，而此时 `not introduced` 且 `post_fails` 非空 ⇒ `pre_ex` 与 `post_fails` 等长非空，严格等价成立。`cmd_worktree` `revert_hint` 分档先判 `status=="FAIL"` 再判 `pre_existing_fails`，混合新引入（`status=FAIL` 且 `pre_ex` 非空）正确落入第一档拿原五档 revert。`render_text` 用 `"introduced_fails" in result` 判键不用 `or`，只遍历 `fail_rows`，存量只进 `存量 FAIL` 段，`not fail_rows` 时输出 `快检详情：{detail}`。C3 测试精确覆盖了这四种情况。 |
| A-M4 | 已闭环 | §2.1 D.4 `--sync-offline` 5 步精确顺序：读/状态错 `return 2`；无 token `return 1` 不改文件；发送单独 `try/except Exception` 失败 `return 1` 且文件保持 `offline_pending`（可安全重试）；回写 `mark_offline_synced` 单独 `try/except OSError`；回写失败时云端已上云故 `return 0` 且 `delivery="remote"`、`local_mark_synced=False`、`error=mark_err`，并给 stderr 与文本双侧「请勿重发」+ 手工标 `synced` 指引。D3 测试专门钉住 `send` 恰调 1 次、`rc == 0`、`local_mark_synced is False` 与文件仍 `offline_pending`。 |
| A-M5 | 已闭环 | 两处落盘均明写 `save_offline(Path(args.root), args.title, body, kind=args.kind, trigger=args.trigger)`；规定 `format_markdown` 只在 `--dry-run`/`--offline`/默认三分支内计算，`--sync-offline` 直接用文件 `offline_body`；D1/D3 测试以 `--kind bug --trigger user` 断言 meta 与补传 `kind`。 |
| A-M6 | 已闭环 | r1 指出的 4 组问题逐一核过：① A4 改为硬编码子串 `- 应审口径：`/`全部候选文件`/`selected[]` 断言（三者都在 bullet 正文里），新函数调用放在其后且先 `callable` 断言，改前第一处失败必为 AssertionError；② A5 复用现成 `:801-831` 型无 `task.json` 夹具避开 `requirement_card_gate`，候选解析无匹配给 `[]` 不抛 `IndexError`，A1 显式 `agent_dir.mkdir` 且用其原 Namespace 实跑改前确为纯 AssertionError；③ C6 统一 `arch.get("git_add_reminder")` / `items[0].get("git_add_reminder")`，archive 带 `--unit` 且 JSON 只查字段、只有 `finish --json` 查 stderr WARN，新函数直调放行为断言后——本评在 `/tmp` 对 C6 两条夹具链真跑改前代码，`archive --json` 与 `finish --json` 均 `rc=0`、`json.loads(stdout)` 成功、`git_add_reminder` 为 `None`（改前必为 AssertionError 红）；④ D 统一 `_run_main` helper 强制 `--root str(tmp_path)` 且每次返回前 `capsys.readouterr()` 清缓冲，`SystemExit` 默认转 AssertionError，既隔离源仓根目录又防混串。（A3/A4/A5 另有三处夹具小参数缺口另列 A2-m1，不影响 A-M6 原四组缺陷的闭环判定。） |
| A-m1 | 已闭环 | `agent-pointer.md:21` 明写 `atlas workflow worktree init --name <name>` 与 `atlas workflow worktree merge --name <name>`，保持 29 行、`逐卡交错`（`:19`）与 `整个暂存区`（`:20`）措辞钉子串。 |
| A-m2 | 已闭环 | 契约 bullet 末尾分写 session（列候选/清单指引）与 cli 自动背景（附本口径原文并在「范围边界」列 `paths` 外暂存候选，CLI 实审以其 diff 全集为准），与 `build_background` + `_scope_check_lines(staged=True)` 实际输出一一对应。抽取正则截 `### 10.1` 到下一 `^###\s+`，用 `^[ \t]*-[ \t]+\*\*--staged 应审口径\*\*[^\n]*$` 不跨空行，`re.sub(r"^-\s+\*\*--staged 应审口径\*\*[^：\n]*：\s*", "", line, count=1).strip()` 剥前缀返回纯正文 `body_text`；调用处统一 `f"- 应审口径：{rule}"` 无叠字。 |
| A-m3 | 已闭环 | C-1.1 写死 `rel_posix` `\`→`/` 归一、`capture_output=True`、`timeout=15`、`except (OSError, subprocess.SubprocessError): return None` 与非零 rc 返回 None、无冗余 `count` 键；C-1.2 写死 `cmd_finish` 传仓相对 `archive_dir`、`cmd_archive` 传 `str(info.get("path") or "")` 且在 `moved.append` 前写 `info`，并给 `git diff` 加了 `--no-ext-diff` 防外部 diff 驱动挂起。 |
| A-m4 | 已闭环 | `:72`、`:205` 均改为 19 项（19+9=28）；`reference.md:541` 用整段唯一旧串（`count == 1` 断言）替换为同时列明 `AC_INVARIANT_PHRASES`、`AC_INVARIANT_EXTRA_PATTERNS`、`AC_CLAIM_VERBS` 三个常量的新句，无第二处残留括号，保持 630 行。本评另核了该旧串确实逐字存在于当前 `reference.md:541`。 |
| A-m5 | 已闭环 | §3「M 钉固定变异定义表」给出 5 枚钉的唯一测试函数名、变异行与预期红断言；M436 为精确列表等值断言；M437 间谍用 `tok_spy.append(1)` 计数列表不被 `except` 吞；M438 `parametrize` 同属一个 `FunctionDef`（`declared_pin_sites` 只记一次，且已写明红集为该函数全部参数节点，与驱动按节点集核对一致）；普通测试 A2/A3/A4/A5、B1–B3、C2/C4/C5/C6、D3–D5 均显式标注普通/守恒且统一规定 docstring 不以任何 M 号开头。M434 只把 round 1 候选循环置空后，M434 函数断言 `## 审查范围` 段含 `` `server/b.py` `` 必红（`server/b.py` 不会出现在该段，驱动 `-k` 只选该 1 节点故红集恰为该 1 节点）。 |
| A-m6 | 已闭环 | 本 finding 实质关切（基线 golden 欠账先独立清偿不混入本批增量、正式录制命令可跑通且基线 `--check` 干净）已完整落实，只是正式录制器参数经核实应为默认 `bash install.sh` 而非 r1 误荐的 `install.py`（见交叉确认点 2）：`5d5d412` 已独立清偿摘要戳欠账，r2 §3 规定用带 `--with pytest` 的 uv Python 3.12 跑裸 `--record`/`--check`，本评亲测当前 HEAD 裸 `--check` 为 8/8 PASS。 |

### 交叉确认点答复

1. **WARN 文案取 `被判为不变声明/参照声明，未计入本卡 acs`：认可。**
   - 理由：`不变声明/参照声明` 是并列名词短语（不变声明 / 参照声明），语义比 r1 建议的 `不变声明/参照否定` 更对称齐整，贴近原 `不变声明` 全称。
   - 门钉核对：`"不变声明" in "被判为不变声明/参照声明，未计入本卡 acs"` 为 True ⇒ `tests/test_atlas_workflow.py:1242` 的正向断言通过；非跳过路径根本不进 `_warn_skipped_acs`，`:1405` 的 `"不变声明" not in proc.stderr` 负向断言同样通过。B-C1 的沙箱实测也印证了改回 `不变声明/参照声明` 后相关测试通过。`global-rules.md` §13/§14 与 `reference.md:541` 的「不变 / 非范围 / 参照否定」机制描述不依赖 WARN 具体中段的词序，无冲突。

2. **§6.3 golden 录制口径纠偏（裸 `harness.py`，默认 `bash install.sh`，uv 带 `--with pytest`）：认可，并正式撤回 r1 在 A-m6 中给的 `--installer install.py` 建议。**
   - 独立核查的证据：
     - `proposals/RFC-20261103-04-installer-golden/` 下 8 个 JSON 的 `"installer"` 字段实测全部等于 `['bash', '<PKG>/install.sh']`。
     - `git show cf01e57` 的 `fresh.json` diff 明确为 `- "python", - "<PKG>/install.py"` → `+ "bash", + "<PKG>/install.sh"`（其余场景同批纠正），证实 `a90dd16` 曾误用 `install.py` 录制、`cf01e57` 专门改回 bash 默认口径。r1 跑 `--check --installer install.py` 看到 7/8 PASS，恰好是因为拿 `install.py` 场景比 bash 录的基线（另 7 个不因 `installer` 字段差异判失败，只有 `guard-untracked` 摘要戳行差异冒出来），误把 `install.py` 当成基线录制器。
     - `harness.py` `Ctx.__init__` 把 `self.env["ATLAS_PYTHON"]` 钉为 `sys.executable`，`normalize_text` 又把 `sys.executable` 替换为 `<PYTHON>`，因此裸 `harness.py` 时录制结果与 uv 临时目录随机后缀无关，前提是外层解释器本身是 ≥3.10 的真 Python 3.12。本评实跑 `uv run --offline --no-project --python 3.12 --with pytest python3` 打印 `sys.executable` 为 uv 的 `3.12.16`（而非 `/usr/bin/python3` 3.9.6），与 §6.3 第 3 点解释一致。
     - `git show 5d5d412` diff 核实：只改 `guard-untracked.json` 一个文件，`1 insertion(+), 1 deletion(-)`，唯一变化就是摘要戳 `330cf38ee7258668` → `2f872bf8bb8bb865`，`installer` 字段保持 `bash` 未动，零实现/契约改动。
     - 本评在 `/tmp` 复制当前 HEAD `5d5d412` 的 8 个 golden JSON，用 `uv run --offline --no-project --python 3.12 --with pytest python3 proposals/RFC-20261103-04-installer-golden/harness.py --check --golden-dir <tmp>`（不带 `--installer`）实跑：**8 个场景全部 `PASS`，`全部场景与基线一致（8 个）`，进程 `rc=0`**（跑完已删除 `/tmp` 目录）。
   - 补充小确认：r2 要求在干净临时 worktree 里裸 `--record` 之前先跑 `--check-behavior` 留基线行为对照，这个顺序（先对录制前旧 golden 留行为对照，再 `--record`）能准确区分「行为面文案/帮助差异」与「payload 哈希差异」，写法可落地。

### 新发现 findings

**无新增 Major / Critical；新增 Minor 1 条（A2-m1）。**

#### A2-m1（Minor）§3 A 组 A3/A4/A5 夹具速写参数有三处实跑可复现的坑：改前会抛 `AttributeError`/`FileNotFoundError` 而非 `AssertionError`，或改后因 `cli.json` 缺嵌套层假红

- **问题陈述**：r2 已把 r1 A-M6 的四组问题改对，但新拆出的 A3/A4/A5 在测试夹具参数细节上仍是自然语言速写；实现者按相邻条目惯例速写时，会在夹具准备阶段或 `cli.json` 消费阶段触发非断言异常/退出 2。
  1. **A4 的 `args` Namespace 字段未写全**：若实现者把 A1 的 Namespace 直接传给 `build_background`（或写 `Namespace(staged=True)`），会在 `build_background` 首行读取 `args.background` 时抛 `AttributeError`，而不是走到字符串断言。
  2. **A3/A5 用 `server/...` 路径但 `stage()` 不建父目录**：`tests/test_atlas_review.py` 的 `make_project` 只创建 `src/`，且 `stage()` 直接 `(root / rel).write_text(text)` 不 `mkdir`。照 A3/A5 的 `server/a.py`、`server/b.py`（A3 还有 `.atlas/tasks/TA/prd.md`）直接调 `stage()` 会在测试断言前就抛 `FileNotFoundError`。
  3. **A5 的 `cli.json` 写法未点明 `manifest.coverage` 嵌套**：若写成顶层 `"selected"`/`"completed"`，`atlas_review._coverage_paths` 只读 `manifest.coverage` 会返回空列表，在 `atlas_review.py:1444-1448` 以「会话审查缺 `manifest.coverage.selected[]`」`die` 退出 2，导致实现正确后测试仍红。
- **证据（本评在 `/tmp` 实跑复现）**：
  - `ar.build_background(d, outdir, "U", Namespace(staged=True, ref_from="main", ref_to="HEAD", round=1), None, ...)` → 实测抛 `AttributeError: 'Namespace' object has no attribute 'background'`（对应 `scripts/atlas_review.py:444`）；补上 `background=None, prd=None, cases=None, requirement=None` 后再跑 A4 断言 → 改前为纯 `AssertionError`。
  - `tr.make_project(d, impl_review=False)` 顶层条目实测为 `['fake_cli.py', 'product', 'src']`（无 `server/`）；`tests/test_atlas_review.py:274-277` 的 `stage` 函数体仅两行 `(root / rel).write_text(...)` 与 `git add`。直接 `tr.stage(root, "server/a.py", "a = 1\n")` → 实测抛 `FileNotFoundError: .../server/a.py`。
  - `scripts/atlas_review.py:514-521` `_coverage_paths` 只从 `data["manifest"]["coverage"][key]` 取值；`:1442-1448` `selected` 为空即返回 `review_artifact_incomplete`（exit 2）。
  - 按下面建议模板实测 A5 全链：先 `(root / "server").mkdir(parents=True, exist_ok=True)` 再 `stage` 两个文件 → `run` 首次 `rc=2` PENDING，改前 `## 审查范围` 解析 `listed == []`（纯 AssertionError 红）；再用 `copy.deepcopy(_two_file_session_review())` 填入两路径写 `cli.json` 复跑 → `rc=0`、`review.json` `status=="PASS"`、`review_scope.files` 含两文件、`_scope_matches` 实测返回 `(True, "")`。
- **修改建议（落刀写测试时直接按此替换 RFC §3 A3/A5 的夹具句与 A4 的 `args` 描述，不动其它设计）**：
  - **A4** 把开头 `build_background` 调用参数写明为：`args = argparse.Namespace(staged=True, background=None, prd=None, cases=None, requirement=None)`（不需要 `ref_from`/`ref_to`，`build_background` 不读这两个字段；硬编码断言放最前不变）。
  - **A3 与 A5** 在调用 `stage` 前统一加建目录行：`for rel in ("server/a.py", "server/b.py", ".atlas/tasks/TA/prd.md"): (root / rel).parent.mkdir(parents=True, exist_ok=True)`（各测试按其用到的 `rel` 子集建目录；或统一改成对每次 `stage` 先建父目录）。也可把测试路径改用已存在的 `src/a.py`、`src/b.py` 并同步替换断言字符串——任选一种写死即可，推荐保留 `server/...` 并写死 `mkdir` 行。
  - **A5 ③** 的 `cli.json` 生成明确替换为：`import copy; payload = copy.deepcopy(_two_file_session_review()); payload["manifest"]["coverage"]["selected"] = [{"path": p} for p in listed]; payload["manifest"]["coverage"]["completed"] = [{"path": p} for p in listed]; payload["summary"]["files_reviewed"] = len(listed)`（`status: "completed"`、`focus_questions` 三键 `"none"`、`comments=[]` 均由现成 `_two_file_session_review()`（`tests/test_atlas_review.py:405-422`）自带，无需手敲骨架）。

> **主会话处置**：A2-m1 为 Minor 且只涉测试夹具写法，不改 RFC 冻结正文（r2 哈希 `b124820f46c53b31` 保持冻结）；落刀实现测试时直接采用上述三处精确写法，并在 RFC §7 落刀记录登记「A2-m1 已按建议吸收」。

---

### r3 增量确认（A 路）

**哈希核对**：开始与结束时，`proposals/RFC-20261230-01-issues-157-160-pipeline-fixes.md` 的 SHA-256 均为全值 `216a3f81809522365e14e32a87239ee37062f45e126c57753c0c0981b1b62837`（前 16 位 `216a3f8180952236`），HEAD 均为 `5d5d412`；前后 `git status` 一致，过程中未写仓库任何文件，只读确认通过。

**抽查落点**（逐条与源码核实）：
1. A2-m1 三处已写死。A4（RFC §3 A4 行）的 `Namespace(staged=True, background=None, prd=None, cases=None, requirement=None)` 与 `scripts/atlas_review.py:444-458` 读取的字段吻合；A3/A5 在 `stage` 前建父目录（`stage` 位于 `tests/test_atlas_review.py:274-277`，确实不执行 `mkdir`）；A5 ③ 用 `copy.deepcopy(_two_file_session_review())` 填 `manifest.coverage.selected/completed` 与 `summary.files_reviewed`，该夹具在 `tests/test_atlas_review.py:405-422` 确有这些嵌套字段，`_scope_matches` 来自 `_support.workflow_finish`（同文件 `:1052` 已导入）。
2. B 路 5 条已落入正文。§3 文件范围行补了「不裸用 `sys.platform` / `os.name` / `platform.system`」；D4 改为 `from _platform import is_posix` + `if is_posix(): assert ...`；D helper 与 D1 ② 用独立 `dry_root = tmp_path / "dry"`；C3 的第二组 JSON 断言写明独立 `tmp_path` 重演；C4 ② 改为进程内调 `_wf_mod().cmd_worktree(ns, root)` 配 monkeypatch（`scripts/atlas_workflow.py:2426` 经模块属性 `post_merge_check.run_check` 调用，monkeypatch 生效）。
3. 历史归因已更正为 `c477d53`（§6.3 与 §3 golden 段一致；`git show --stat a90dd16` 无 golden 文件，`c477d53` 确有），`:24` 两处已改（`scripts/atlas_workflow.py:24` 为待改句、`:25` 空行），§6.4 无自指哈希、无 `--default` 残留。

**A 路闭环未破坏**：§2.1 A 的 1–6 条实质未改，A1/A2 与 A3 文案断言原样保留，A3/A4/A5 只补夹具写法，不动行为判据。

**r3 裁决：通过**（纯机械更正、零新设计，A 路 r2 闭环完整）。

**无新增 findings。**
