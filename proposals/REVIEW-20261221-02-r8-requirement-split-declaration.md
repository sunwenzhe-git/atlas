# REVIEW-20261221-02-r8 · RFC-20261221-02 独立复核（r8）

> 轮次：**r8** · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（fresh context，只读）
> 冻结输入：`proposals/RFC-20261221-02-requirement-split-declaration.md`（r8，262 行）+ r1 双评 + `-r2-`..`-r7-` + 仓内参考文件 + 用户六条拍板
> 事实基线：`HEAD = 04a347c` + 当前工作树（8 个未提交改动 + 9 个未跟踪 proposals 文件）

---

## 0. 结论摘要

r7 的 1 条 Major **未闭环**（§3 已修，规范性正文 §2.1.2 仍写死把否决词写进 CHANGELOG ⇒ 发版后判据⑦仍必红）；16 条 Minor 中 10 实质修复、5 部分修复、1 仅头部/处置表声明未进规范性正文。r8 另引入 1 条新 Major（split.md 入口提示可达性口径与 §4.5 相互矛盾，且与 issue #110 原始病灶同源）。**结论：需修订（R8-M1、R8-M2；建议 R7-m1/m3/m4/m5、R8-m1 同批）。**

---

## 1. r7 findings 核对

| r7 编号 | 判定 | 说明 |
|---|---|---|
| R7-M1 | 部分修 → R8-M1 | §3 已写扫面禁词声明，但 §2.1.2 迁移条仍写「旧清单通道归档的…」；发版后 `docs/guide/changelog.md` 镜像进判据⑦扫面必红 |
| R7-m1 | 部分修 | §3 文案已对齐，但 §2.1.2 仍写「清晰文案提示可用 dispatch --unit」（实测 --unit 同样受归档坏账影响） |
| R7-m2 | 已修 | 跨需求孤儿归一/无落点/无 root 口径写明 |
| R7-m3 | 部分修 | 归档损坏第三分支已写；`status --all` 复现不了「缺 task.json」形态；归档目录定位口径（月/扁平）缺 |
| R7-m4 | 部分修 | 0 卡判定位置表述矛盾：「created 收集完即判」在现结构下晚于写卡；应写「先由 tasks 减归档跳过集算产出 id 集，为空即 exit2」 |
| R7-m5 | 未实质修 | 组优先仅同落点的约束只在头部/表/测试清单，§2.1.2 与 §3 仍无条件表述 |
| R7-m6 | 已修 | 漏领 WARN 排除非法 token；补调用次序 |
| R7-m7/m8/m9/m10/m11/m12/m14/m15/m16 | 已修 | 方案层 token、AC_RE 边界、条目 ID 校验、rows[1:]、archive_task 源 symlink、tier WARN、读取保真、逃生口、两步成本 |
| R7-m13 | 部分修 | map 三处锚 + index 最大件已写；漏 `atlas-map.html:541 finish N 行`（改 workflow_finish.py 会漂） |
| 其它 收口 | 已修 | §6 补 closeout 1→13 |

---

## 2. r8 新增缺陷

### Major

#### R8-M1 · §2.1.2 仍把否决词写进 CHANGELOG 升级须知（R7-M1 未闭环）

- **现象**：§2.1.2 迁移条写「旧清单通道归档的 `<ID>-NN` 卡…」；与 §3「CHANGELOG 不得出现连续串『旧清单通道』」冲突。发版后镜像进判据⑦扫面必红（`tests/test_canonical_consistency.py:356-373`、`:821-827`；`scripts/release.py:433-462` + `changelog_guard.py:62-83`）。
- **建议**：§2.1.2 改「已废清单通道归档的」；§2.1.2 开头加扫面禁词声明。

#### R8-M2 · split.md 入口「无条件提示」只覆盖落点模式，与 §4.5 指针段可达性缓解声明矛盾

- **现象**：§2.1.2 无条件提示限定落点模式；直填/无 `--requirement` 只有含排版标记时才有提示。指针段 `agent-pointer.md:15` 开工行无 `--requirement`，最常见入口 `plan --unit <ID>` 走 `req_text = 需求工作单元 <ID>`、无排版标记 ⇒ 两提示都不触发，split.md 完全不可发现（与 issue #110 原始病灶同源）。
- **建议**：无条件提示扩到**全部未消费 split.md 的模式**：落点→本节点写 split.md；直填/无 `--requirement`→改用 `--requirement <需求落点>` 并写 split.md；统一 stderr 覆盖 --json；§2.1.2/§3 统一口径。

### Minor

| # | 问题 | 证据 | 建议 |
|---|---|---|---|
| R8-m1 | map 漏 `atlas-map.html:541 finish 1521 行`（改 workflow_finish.py 断言会漂） | html:541；test_map_anchors.py:307,337-377 | §3/§4 补该锚；写明 --fix 不改行数声明 |
| R8-m2 | split 模式下 requirement.md 行首「档位：」处置未写 | workflow_plan.py:97-127,331 | 写死忽略（含非法值静默；登记行为变更）或仍校验但丢弃 |
| R8-m3 | split 首次创建 requirement-items.md 是否带骨架 hint 块未写死 | workflow_plan.py:1314-1341；workflow_verify.py:51,110-112 | 写死保留 hint 块 + 计数优先级可覆盖 |
| R8-m4 | sweep 命令漏未跟踪文件；QUEUE:107/agent-pointer 非命中被列命中 | git grep 不含 untracked；QUEUE:107 无 --tasks | 用 `git grep --untracked`；订正清单 |
| R8-m5 | 同落点其他活跃卡 WARN 的 requirement_root 比较未写归一 | workflow_plan.py:1107 | 统一 normalize_requirement_ref 归一后比较 |
| R8-m6 | 双源 WARN 与漏领 WARN 调用次序未写死 | RFC:71 | 写死双源探测先跑、标记集传入 _warn_unclaimed_acs |
| R8-m7 | 归档卡目录定位口径未写（扁平 archive/<ID>/） | atlas_workflow.py:305-314 | 写死 archive/**/<ID>/ 唯一解析，多命中显式报错 |
| R8-m8 | DEF dropped 条目创建路径未写（add 无 --status/--reason） | atlas_defer.py:253-278 | 写明 add 后 drop 两步 |

---

## 3. 事实断言核验

r8 锚值逐条实测无虚报（详见原评审：workflow_plan/finish/verify/dispatch/atlas_workflow/validate_task_card/reference/single-source/DESIGN/QUEUE/map/gates/tests/golden/deferred/solution_task 等全部命中；`split.md` 新增不撞既有目录校验）。

---

## 4. 与用户六条拍板 / 单源符合性

六条拍板全部符合；单源方向成立；`acs` 过滤已明写为输出集合收窄。`shared/**` 扫面实际是 `shared/*.md` 顶层 glob（RFC 写宽保守无误）。

---

## 5. 可行性 / 可逆性 / 验收

- 可逆性：in_progress 卡 requirement-items 重写已登记；解析失败不覆盖+逐行保真；0 卡 exit2 前置避免 prune 误删；base 卡处置+索引跟迁齐备。
- 验收：证伪条件 5 条 + 测试清单覆盖好；缺 R8-M2 可达性判据、0 卡先于写卡负断言、map finish N 锚。
- 收口 1→13 已补。

---

## 6. 最终结论

**需修订（不可直接落刀）**。必须修 R8-M1、R8-M2；建议同批 R7-m1/m3/m4/m5、R8-m1。方向、主体设计、六条拍板成立，锚值无虚报。
