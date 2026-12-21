# REVIEW-20261221-02-r9 · RFC-20261221-02 独立复核（r9）

> 轮次：**r9** · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（fresh context，只读）
> 冻结输入：`proposals/RFC-20261221-02-requirement-split-declaration.md`（r9，273 行）+ `proposals/REVIEW-20261221-02-{a,b,r2..r8}-…` + 仓内参考文件 + 用户六条拍板
> 事实基线：`HEAD = 04a347c` + 当前工作树（8 个未提交改动）

---

## 0. 结论摘要

r8 两条 Major（R8-M1 否决词扫面、R8-M2 全部模式入口提示）**实质修复**；r8 八条 Minor 7 实质修复、1 部分修复（R8-m7 归档目录多命中「既有 reserved 语义报错」不成立）；r7 五条残留全部实质修复（R7-m3 继承 R8-m7 措辞偏差）。r9 新写入 13 项事实断言 11 成立、2 需订正措辞；另 12 条新 Minor（无 Critical/Major）。**结论：通过（无 Critical / Major，可落刀）。** 建议落刀前把 R9-m2/m4/m5/m7 口径写进 RFC（各 1–2 行，不必再复核）。

---

## 1. r8 findings 核对

| r8 编号 | 判定 | 说明 |
|---|---|---|
| R8-M1 | 已修（实质） | §2.1.2 开头扫面禁词声明 + 迁移条改「已废清单通道」；DESIGN 不在判据⑦扫面；发版后复跑已列 |
| R8-M2 | 已修（实质） | 未消费 split.md 的全部模式无条件入口提示（落点/直填/无 --requirement），stderr 覆盖 --json；补 §2.2 证伪条件与测试 |
| R8-m1 | 已修 | map 四处行数锚（527/529/541/572）+ cli.md:19 + index 最大件复核 |
| R8-m2 | 已修 | split 忽略 requirement.md 档位行（含非法值静默；单卡仍 fail-closed）；残留 R9-m3（行为变更登记落点） |
| R8-m3 | 已修 | 首建含 hint 块；verify 零领取豁免仅 `not ids` 时生效 |
| R8-m4 | 已修（实质） | sweep 用 git grep --untracked；清单与实测一致；QUEUE:107/agent-pointer 非命中认定正确 |
| R8-m5 | 已修 | 同落点比较归一口径 |
| R8-m6 | 已修 | 双源探测先于漏领 WARN 次序写明 |
| R8-m7 | 部分修 → R9-m2 | 归档缺失分支/目录定位已写，但「多命中按既有 reserved 语义报错」不成立（reserved 是并集 set 不报错） |
| R8-m8 | 已修 | DEF add+drop 两步；残留 R9-m1（id 按落账日分配） |

r7 残留：R7-m1/m3/m4/m5/m13 均实质修复（见原评审 §2）。

---

## 2. r9 新发现（全部 Minor，无 Critical/Major）

| # | 问题 | 证据 | 建议 |
|---|---|---|---|
| R9-m1 | DEF id 写死与落账日漂移：add_item 按 date.today() 分配 id/created_at | atlas_defer.py:45-56,117,140；RFC:147 | 写「id 由 add 按落账日自动分配，落刀后回填实际 id」；add/drop 中断留 open 说明 |
| R9-m2 | 「多命中按既有 reserved 语义报错」不成立（reserved 是 set 并集不报错；load_tasks 仅在双 task.json 重复 ID 才抛错，本分支恰缺 task.json） | atlas_workflow.py:299-317；workflow_plan.py:1490,1503-1504；RFC:82 | 写死「归档目录多命中 ⇒ 显式 PlanError 点名全部命中目录」 |
| R9-m3 | split 忽略档位行行为变更未登记到 §2.3/CHANGELOG；建议非空/非法档位行 stderr WARN | RFC:68,114,140；workflow_plan.py:110-121 | §2.3 + CHANGELOG 补一行；非空/非法档位行 WARN |
| R9-m4 | AC_LOOSE_RE 比 AC_RE 窄（缺数字开头域如 AC-2FA-001）⇒ 静默丢 AC | RFC:73；workflow_plan.py:33；validate_task_card.py:30 | AC_LOOSE_RE 首段改 `[A-Za-z0-9]`；补数字开头域测试 |
| R9-m5 | AC_RE 加边界是跨模式行为变更，与 §2.3「无 split.md 单卡行为不变」及逃生口(c)矛盾 | RFC:73,114；workflow_plan.py:49-77,344-345 | §2.3 改「除 AC 词形边界收紧外单卡行为不变」并写进 CHANGELOG |
| R9-m6 | dispatch 组优先边界：base 不存在/单边无 root/两侧空未写死 | RFC:83,133；atlas_workflow.py:377-390 | 三态写死：base 缺失⇒组解析；两侧均空⇒相同；单边空⇒不同 die |
| R9-m7 | 归档跳过集与 reserved 检查先后未写死（现码任何 reserved id 直接 die 会抢先） | atlas_workflow.py:311-313,318-336 | 写死：归档跳过集先算；reserved 检查只对非跳过 id 生效；N==1 与无 split 单卡仍原 guard |
| R9-m8 | 坏归档回落文案在活跃区坏账时误导 | RFC:82,135；workflow_dispatch.py:33-34 | 回落失败按归档区/活跃区分文案，或只对 include_archived=True 异常打归档文案 |
| R9-m9 | 已收口/归档需求节点仍可新建活跃卡（与防复活组卡护栏不对称） | RFC:52,81；workflow_verify.py:364-372 | 落点 status=已收口或位于 archive/** ⇒ plan WARN（或 exit2）；兼容既有归档回落测试选 WARN |
| R9-m10 | 头部拍板清单只列①-④；⑤⑥只在正文 | RFC:6,10,71,73 | 头部补⑤⑥并声明⑥输出集合收窄 |
| R9-m11 | r8 评审报告未落盘 | proposals 无 r8 | 落刀前补 REVIEW-r8 文件 |
| R9-m12 | 逃生口(c)「退回单卡」对非法词形 AC 不是真逃生口（单卡不过滤 acs） | RFC:73；workflow_plan.py:344-345；validate_task_card.py:331-334 | 改写(c)说明只规避 split 过滤不规避校验器词形判据；真逃生口=a/b/d |

---

## 3. 事实断言核验

r9 锚值抽查全部成立（workflow_plan/finish/verify/dispatch/atlas_workflow/validate_task_card/reference/single-source/DESIGN/QUEUE/map/gates/tests/golden/deferred/solution_task）；两处措辞订正见 R9-m2/m1。

---

## 4. 与用户六条拍板 / 单源符合性

六条拍板全部符合；单源方向成立（split.md 只持 ID 引用，verify 跨节点拒绝与 plan 同向）；④验收边界如实声明；⑤撤回改动原样保留。

---

## 5. 可行性 / 可逆性 / 验收

- 可逆性：requirement-items 重写已登记 + 解析失败不覆盖 + 逐行保真；0 卡 exit2 前置避免 prune 误删；base 卡分节点处置 + 索引跟迁；必须 mv 不得 cp。
- 验收闭环：证伪条件 + 测试清单覆盖好；连带面四层齐备；落刀命令参数逐项匹配。
- 落刀易踩点：① 新否决词入 VETO_WORDS 后扫面文档禁连续串（发版后复跑 canonical）；② 后置门扫 proposals+docs，新写 docs 避开禁词或带真实 DEF；③ 先跑 platform_skips/map_anchors/canonical 三层再全量。

---

## 6. 最终结论

**通过（无 Critical / Major，可落刀）。** 建议落刀前把 R9-m2/m4/m5/m7 口径写进 RFC；其余 Minor 可随落刀轮处理。
