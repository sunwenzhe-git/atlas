# REVIEW-20261221-02-r4 · RFC-20261221-02 独立复核（r4）

> 轮次：**r4** · scope_mode：`proposal` · 审查者：tech-proposal-reviewer（fresh context，只读，未改任何文件）
> 冻结输入：`proposals/RFC-20261221-02-requirement-split-declaration.md`（r4，218 行）+ r1 双评 + `-r2-` + `-r3-` + 仓内参考文件 + 用户六条拍板
> 事实基线：`HEAD = 04a347c` + 当前工作树（8 个未提交改动）

---

## 0. 结论摘要

r4 把 r3 三条 Major 落到可执行文本并修齐 9 条 Minor；取证与连带面锚值逐条实测无虚报。但新引入/未闭合三处 Major：① `<ID>-NN` 子卡删除面未收口（守卫集不含 requirement-items.md/coverage-matrix.md）；② split 组卡一旦有子卡归档，plan/run 重跑全部 exit 2，RFC 未给可执行推进路径；③ 契约改动面漏 reference §12.3④/§12.4①，base 卡只报告不删 ⇒ 落点收口与 dispatch --unit 双死结。**结论：需修订**（必须修 R4-M1/M2/M3；建议 R4-m1..m9）。

---

## 1. r3 findings 核对

| r3 编号 | 判定 | 说明 |
|---|---|---|
| R3-M1 | 已修（实质），残留 R4-m3/m4/m8 | 作者路径收窄组标题、确认稿 AC 列不参与、AC-less 不可用与 prd.md 重写覆盖已写；残留 AC 词形/存在性、候选集来源、校验器适用面 |
| R3-M2 | 部分修 → R4-M1 | base 卡只报告不删成立；但 `<ID>-NN` 子卡仍按既有守卫（不含 requirement-items/coverage-matrix），可被 rmtree 删除含人工内容 todo 卡 |
| R3-M3 | 已修（实质），残留 R4-m2 | 逐卡交错 verify→finish 写死，后果表补跨卡扣本卡预算；次序负判据未进测试/落刀清单 |
| R3-m1 | 已修 | DEF 字段过 schema、ID 空闲、CLI 路径成立 |
| R3-m2 | 已修 | QUEUE 不改有理有据 |
| R3-m3 | 已修，残留 R4-m7 | 偏离 closeout 同批登记声明；替代 sweep 命中清单未落盘 |
| R3-m4 | 已修 | 跨卡污染扣本卡预算与 mech-declares 整卡有效 |
| R3-m5 | 已修 | 组序漂移后果与纪律 |
| R3-m6 | 已修 | 机器行按 2 列+来源逐字判 |
| R3-m7 | 已修，措辞见 R4-m6 | 计数行优先级与 hint 副作用 |
| R3-m8 | 已修 | 护栏不对称理由 + dry-run |
| R3-m9 | 已修 | 无条件 split 提示 |

**统计**：r3 3 Major 中 2 实质修复、1 部分修复；9 Minor 全修（3 带残留）。

---

## 2. r4 新增缺陷与风险

### Major

#### R4-M1 · `<ID>-NN` 子卡删除面未收口：守卫集不含 requirement-items.md / coverage-matrix.md

- **现象**：`_ORPHAN_GUARD_NAMES = ("dispatch.md","deferred.md","attempts.jsonl")` + `work/` + 坏 task.json（`scripts/atlas_workflow.py:118-126`）；`--prune-orphans` 对 todo 无守卫直接 `shutil.rmtree`（`:166-171`）。落点模式每张卡 plan 必写 `requirement-items.md` + `coverage-matrix.md` 骨架（`workflow_plan.py:1462-1466`），且 plan/dispatch 提示要求开工前填领取行与四列覆盖 ⇒ 存在已填人工内容、未 dispatch、todo 子卡。r4 明写组序漂移/多→单会让人工领取行/覆盖矩阵变孤儿且 `--prune-orphans` 可删。
- **设计张力**：若直接把两文件加进守卫，因落点模式每卡必有骨架 ⇒ 所有落点子卡恒被守卫、`--prune-orphans` 对落点卡永久失效。需二选一：① 守卫按形态判（有数据行/非骨架内容才保护，纯骨架不保护）；② 宣告落点模式子卡一律不删并把事实写进 §2.3/升级须知/help。
- **建议**：① 守卫按形态判；② 或宣告 prune 对落点卡失效。

#### R4-M2 · split 组卡一旦有子卡归档，plan / run 重跑全部 exit 2，未给可执行推进路径

- **现象**：`cmd_plan` 对产出卡 id 检查 `reserved_archive_ids`，命中即 die exit 2（`scripts/atlas_workflow.py:298-317`）；split 每轮产出全部 N 组 ⇒ 首卡 finish 归档后任何 `plan/run --requirement <落点>` 都 exit 2；无 `--requirement` 又被新护栏拦 exit 2；`cmd_run` 重跑提示仍指向 `run --unit X --requirement`（`:1308-1316`）⇒ 死路。
- **影响**：第 2..N 张卡只能靠 `dispatch --unit X` + `verify/finish --unit X-0N`；RFC 未写该唯一可行路径，反而写「重跑必须带 --requirement」——照做即 exit 2。
- **建议**：① 契约 + 升级须知写明「split 组卡逐卡推进只用 dispatch/verify/finish；子卡归档后不得再跑 plan/run」；② 或 plan 在 split 模式跳过已归档 id（只写未归档卡，已归档组报告）；③ run 检测到组内已有归档卡时改重跑提示。

#### R4-M3 · 契约改动面漏 §12.3④ / §12.4①；base 卡只报告不删 ⇒ 收口与 dispatch 双死结

- **现象**：
  1. `rings/facts/reference.md:537` §12.3④「未显式传 `--requirement` 重跑 plan 时沿用 requirement_root 指针化」与 r4 新护栏（无 `--requirement` 且活跃 `<ID>-NN` ⇒ exit 2）冲突，r4 §3 未列 §12.3④。
  2. `rings/facts/reference.md:540` §12.4① + `_support/workflow_verify.py:360-364` all_done 要求节点全部卡 archived+completed；base 卡只报告不删 ⇒ 单→多转换后旧 `<ID>` 卡永久阻塞落点收口。
  3. `atlas workflow archive` 只归档 completed（`atlas_workflow.py:1128-1140`）⇒ 人工处置只能 `finish --force` 或手改 task.json（纪律例外）；r4 只 WARN。
  4. `cmd_dispatch --unit <ID>` 先精确命中 base 卡（`:379`），组前缀解析不进；`cmd_run` active 取组时把 base 算入 ⇒ 派工错靶。
- **建议**：① §3 补 reference §12.3④/§12.4①；② 契约+升级须知给 base 卡可执行处置路径（`finish --force` 代价 / 人工归档纪律例外）；③ `dispatch --unit <ID>` 存在活跃 `<ID>-NN` 时优先组解析、base 只报告不派发。

### Minor

| # | 问题 | 证据 | 建议 |
|---|---|---|---|
| R4-m1 | N==1 split 卡（id=<ID>）无 `-NN`，不被护栏拦：无 `--requirement` 重跑覆写 title/acs/影响域，组标题 AC 被清空 | `RFC:76,78`；`atlas_workflow.py:264`；`workflow_plan.py:262-263,344-345,382,1426` | 护栏扩到 prev task.json 有 split_group（含 N==1），或非 split 重跑继承 acs/title/affected_domains 并 WARN |
| R4-m2 | 逐卡交错次序负判据未进 §3 测试/§4 落刀清单 | `RFC:105,138,150-158` | 加用例「先全量 verify 再逐个 finish ⇒ scope_stale；逐卡交错 ⇒ 无」或 §4 落刀轮真实两卡交错实跑并贴输出 |
| R4-m3 | 组标题 AC 缺词形/存在性约束：plan AC_RE 收 2–3 位；validator 只收 `AC-<DOMAIN>-\d{3}` 且须存在于域级 PRD/facts（否则 card_acceptance_absent/out_of_scope）；scan_known_acs rglob 与 validator 根集不一致 | `workflow_plan.py:33,48-73`；`validate_task_card.py:28-33,116-131,330-347` | 写明组标题 AC 须 `AC-<DOMAIN>-NNN` 三位且已在域级 PRD/facts；plan 可选校验或 WARN |
| R4-m4 | acs 候选集来源不完整：known_acs 来自 facts/prd 目录（scan_known_acs），非 requirement.md；确认稿新 AC 未沉淀前写组标题也不命中 | `RFC:68,70,164`；`workflow_plan.py:48-73,350-358` | §2.1.2/§4.5 补候选集说明 |
| R4-m5 | write_task_card 第二调用方 `_support/solution_task.py:46-60,402-410` 未进改动面 | `RFC:127` | §3 补声明：solution 路径无 requirement_root_rel/with_requirement_items 且 prev 无 split_group ⇒ 不受影响；加回归断言 |
| R4-m6 | `tests/test_map_anchors.py --fix` 不改写 § 节锚与行数声明（只改可解析 symbol_drift 行号）；`领取条目数` 无机器消费者（verify 只判全文含标记） | `test_map_anchors.py:153,519-520`；`workflow_verify.py:51,109-112` | §3 改为「行数声明与 § 锚手工更新 + 测试核对」；§2.1.2 注明计数行人读项 |
| R4-m7 | 否决词偏离替代 sweep 命中清单未落盘 | `RFC:132`；`test_canonical_consistency.py:337-372` | 把 sweep 命中清单（逐条宣称/历史锚判定）贴 RFC §3 或 D229 |
| R4-m8 | validate_task_card 适用范围表述过宽（只成员仓；每卡需 solution.md 指针；atlas_check 前置 .atlas/tasks） | `RFC:70,164`；`validate_task_card.py:3,296-310`；`atlas_check.py:107-109` | 限定表述，普适后果 = E2E SKIP + 域退化 |
| R4-m9 | 测试迁移清单仍列 `test_plan_rejects_out_of_range_index`（split 无越界序号概念）且与新增未知组用例重叠 | `RFC:137,138`；`tests/test_atlas_workflow.py:179` | 改为删除或断言改为「未知组 id ⇒ PlanError」，避免重复 |

---

## 3. r4 事实断言核验

r4 取证与连带面锚值逐条实测成立（26=4删+22迁、gates 236、四轨 3486/12·12·27·32、map 1461/1528、golden 8 场景 4 载荷夹具、D229 空闲、DEF-05/06 空闲且字段过 schema、后置门 0 命中、§4 命令存在）。不精确项已列 R4-m3/m4/m6/m8；`eval-cases.json` 在仓外未核。

---

## 4. 与用户六条拍板 / 单源符合性

六条拍板均符合；单源方向成立；弱点 = R4-M2（组卡推进路径）与 R4-M3（契约漏项 + base 卡死结）。

---

## 5. 可行性、可逆性、验收

- 核心机制可复用；主要成本 = split 专用解析器 + write_claim_items 重写分支 + 护栏/孤儿扩面。
- 不可逆面未如实登记：`<ID>-NN` 子卡 `--prune-orphans` 仍可删含人工领取行/覆盖矩阵的 todo 卡（R4-M1）；另 R4-M2/M3 产生无自愈路径的状态。
- 缺三组测试：交错次序负判据、已归档子卡后 plan/run 期望、base 卡残留对 all_done/dispatch 的期望。

---

## 6. 最终结论

**需修订（不可直接落刀）。** 必须修 R4-M1、R4-M2、R4-M3；建议同批 R4-m1..m9。方向与主体设计成立。
