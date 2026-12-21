# REVIEW-20261221-02-r7 · RFC-20261221-02 独立复核（r7）

> 轮次：**r7** · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（fresh context，只读）
> 冻结输入：`proposals/RFC-20261221-02-requirement-split-declaration.md`（r7，250 行）+ r1 双评 + `-r2-`..`-r6-` + 仓内参考文件 + 用户六条拍板
> 事实基线：`HEAD = 04a347c` + 当前工作树（8 个未提交改动）

---

## 0. 结论摘要

r6 三条 Major 全部实质修复（R6-M1/M2/M3），15 条 Minor 14 实质修复、1 部分修复（R6-m14）。r7 锚值实测无虚报。但 r7 采纳 R6-m14 引入新 Major（R7-M1）：登记否决词「旧清单通道」同时要求 CHANGELOG 升级须知使用该词；发版后 `docs/guide/changelog.md` 镜像进入判据⑦扫面 ⇒ 必红。另有 16 条 Minor。**结论：需修订（必须修 R7-M1；建议 R7-m1..m6）**。

---

## 1. r6 findings 核对

| r6 编号 | 判定 | 依据 |
|---|---|---|
| R6-M1 | 已修（实质），残留 R7-m11/m3 | `cmd_archive` 补调 `_reindex_archived_card`；保护清单措辞「symlink」不准（archive_task 只拒目标链 symlink，源目录未断言） |
| R6-M2 | 已修（实质），残留 R7-m6/m7/m8/m15 | 双源 WARN + 过滤出 acs；残留双 WARN 建议冲突、方案层 token、截断 token、逃生口 |
| R6-M3 | 已修（实质），残留 R7-m12 | tier prev 继承定案；继承/改写无 WARN |
| R6-m1..m13、m15 | 已修 | 详见证据 |
| R6-m14 | 部分修 → R7-M1 | 登记否决词但 CHANGELOG 用同一词，发版后镜像必红 |

---

## 2. 新增缺陷与风险

### Major

#### R7-M1 · 登记否决词「旧清单通道」与本批 CHANGELOG 升级须知用词矛盾 ⇒ 发版后判据⑦ 必红

- **现象**：RFC:135 把「旧清单通道」登记进 `VETO_WORDS`，同时 RFC:90/136 要求 CHANGELOG `[Unreleased]` 升级须知写「旧清单通道归档的...」。判据⑦扫面 = `docs/**.md` + `shared/*.md` + `README.md`；根 `CHANGELOG.md` 不在扫面，但 `docs/guide/changelog.md` 在。发版时 `release.py:434-444` 把 `## [Unreleased]` 收拢为版本段，`:446-462` 用 `changelog_guard.guide_mirror_text` 重生成镜像 ⇒ 该词进入扫面，`test_veto_word_pins_clean_over_real_canonical` 必红；`VETO_EXEMPT_ANCHORS` 只认 D77/D78/D138/D139/D140。
- **建议**：① 推荐：否决词「旧清单通道」仅限 DESIGN D229（不在扫面）；CHANGELOG/docs/shared/README 改用不含该连续串的措辞（如「已废清单通道」「旧自由勾选清单」），§3 连带面补「扫面内不得出现该词」；② 或扩 `VETO_EXEMPT_ANCHORS`（钉力下降，不推荐）；③ 或换只可能出现在 DESIGN 的词。落刀轮必跑补：发版后复跑 `pytest tests/test_canonical_consistency.py -q`。

### Minor

| # | 问题 | 证据 | 建议 |
|---|---|---|---|
| R7-m1 | 坏归档时脱困口 `dispatch --unit` 不可用（cmd_dispatch --unit 走 load_tasks include_archived=True 同样 PlanError） | RFC:131；`atlas_workflow.py:373,405`；`workflow_plan.py:1499-1509` | WARN 文案改为「自动派发仅按活跃集；`dispatch --unit` 同样受归档坏账影响，请先修归档区（status --all 可复现）」或给 --unit 分支同款回落 |
| R7-m2 | 跨需求孤儿保护口径欠定：无落点轮怎么判、孤儿无 requirement_root、逻辑/归档路径归一 | RFC:81,130；`workflow_plan.py:1107-1130` | ① 归一后比较；② 本轮无落点 ⇒ 只按 id+形态守卫；③ 孤儿无 requirement_root ⇒ 不算跨需求 |
| R7-m3 | 缺 split_group 报错把归档目录损坏/缺 task.json 与旧清单通道产物混同 | RFC:80；`atlas_workflow.py:311-329` | 分第三支：归档卡 task.json 缺失/不可读 ⇒ 归档账本损坏（status --all）；JSON 可读但缺 split_group ⇒ 旧清单通道分支 |
| R7-m4 | 0 卡 exit 2 判定位置未写死：若在写卡/prune 后，keep=∅ 会删活跃纯骨架卡 | RFC:80,81；`atlas_workflow.py:340-343` | 写死：created 收集完即判 0 卡 exit 2，先于写卡与 prune |
| R7-m5 | `dispatch --unit` 组优先在跨需求同 unit id 时使 base 卡无法派发（A 子卡 + B base） | RFC:79,81,130；`atlas_workflow.py:377-390` | 组优先仅当组卡与 base 卡 requirement_root 归一后相同；不同则 die 点名两落点 |
| R7-m6 | 双源 WARN 与漏领 WARN 对同一非法 token 建议冲突 | RFC:71；`workflow_plan.py:348-357` | 漏领 WARN 排除已被双源标记的非法/未知 token，或文案分族 |
| R7-m7 | 方案层 token AC-SOLUTION/CONTRACT-NNN 过过滤但可能 out_of_scope | RFC:71；`validate_task_card.py:26,337-352` | 过滤只保留域级 token（DOMAIN_AC_TOKEN_RE），方案层 token 走 WARN + solution.md 声明或写进升级须知 |
| R7-m8 | 截断 token 风险：scan_known_acs AC_RE 无边界，AC-HOME-0012 截成 AC-HOME-001 通过过滤但校验器看不到 | RFC:71；`workflow_plan.py:33,69-72`；`validate_task_card.py:129` | scan_known_acs 加 token 边界（或排除被更长 token 覆盖项）；双源 WARN 点名截断项 |
| R7-m9 | 预填来源只校验逻辑路径不含空白/#，未校验条目 ID | RFC:53；`workflow_verify.py:54,99-106` | 条目 ID 含 # 或空白 ⇒ PlanError |
| R7-m10 | items.md ID 集合未写跳表头（rows[1:]） | RFC:53；`workflow_verify.py:405-412` | 写死 first_table(items,("原文",)) + rows[1:] |
| R7-m11 | archive_task 保护清单「symlink」不准：只拒目标链 symlink，源目录未断言 | RFC:81；`workflow_finish.py:832-833,849` | 措辞改准（目标链拒 symlink；源目录未断言）或本轮给 archive_task 补 t_dir.is_symlink 断言 |
| R7-m12 | tier 继承/改写无可见性 | RFC:88；`workflow_plan.py:1439-1440,1453-1458` | 非 todo 卡 prev tier ≠ 本轮 tier 打 stderr WARN |
| R7-m13 | map 连带面精度：html 两处 plan N 行（527/572）+ dispatch N 行（529）+ cli.md:19；index 最大单件确认 | RFC:136,143 | 写明具体三处；落刀轮复核 index 最大单件不受影响 |
| R7-m14 | 破坏性写保真未写：解析失败/表结构不符不覆盖 + WARN；其余字节逐行保真 | RFC:72-76,112 | 写死 |
| R7-m15 | 逃生口清单不全：漏「不写 split.md 退回单卡」与深层 facts 处置 | RFC:71,169；`validate_task_card.py:120-124` | 补两条并写进升级须知 |
| R7-m16 | 首次 plan 恒单卡两步成本未显式列出 | RFC:84,123,169 | §4.5 写明「首跑单卡 → 写 split.md → 带 --requirement 重跑」 |
| 其它 | 收口步骤未列 1→13 | 评审 §5 | §6 补「按 shared/closeout.md 走完 1→13」 |

---

## 3. 事实断言核验

r7 锚值逐条实测无虚报（详见评审原文；关键锚：workflow_plan.py:33/69/192/265/272/336-339/344/348/777-789/1314-1339/1420-1452/1480-1530、workflow_finish.py:148-239/646-648/703-801/813-889/1473-1474、workflow_verify.py:51/54/57-75/79-113/301-321/399-423、workflow_dispatch.py:30-46/94-102、validate_task_card.py:26/30/88/105/116-131/305/321/334/346/350、atlas_workflow.py:5/8/183/293/326/333/360-366/443-450/1286-1288/1346/1402/1445-1453、reference.md:514/530/536/537/538、DESIGN.md:448/450/688/692、26 测试、gates 236、map 1461/1528/199、golden 4 夹具、DEF-05/06 空闲、新增 split.md 不撞机器门）。

---

## 4. 与用户六条拍板 / 单源符合性

六条拍板符合；单源方向成立；R6-M2 过滤是对拍板⑥输出集合的收窄（提取源不变），建议 RFC 明写。

---

## 5. 可行性、可逆性、验收

- 可逆性：in_progress 卡 requirement-items 重写破坏性已登记，缺解析失败不覆盖+逐行保真（R7-m14）；0 卡 exit2 判定位置（R7-m4）；cmd_archive:1116 既有重复 ID 会先 die，§12.4① 应写先清重复。
- 验收：测试清单覆盖度好；缺发版后判据⑦复绿、坏归档 dispatch --unit、方案层/截断 token 断言；两卡交错实跑与 git grep 输出要求保持。
- 收口：§6 补 closeout 1→13。

---

## 6. 最终结论

**需修订（不可直接落刀）**。必须修 R7-M1；建议同批 R7-m1..m6；R7-m7..m16 可随落刀轮处理。方向、主体设计与六条拍板成立。
