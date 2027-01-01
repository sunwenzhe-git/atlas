# RFC-20270101-01 · B 路独立评审：最小性、契约一致性与可落地性

2027-01-01｜对象：[写回门前移、确认稿骨架、结构基线锚与单卡领取预填](RFC-20270101-01-issues-186-189-writeback-prefill-and-baseline-anchor.md)（r3，122 行）｜基线 `4403de6c`｜角色：独立技术方案评审 B，只读。范围为设计，不是实现验收或维护者授权。文件路径均相对仓库根目录。

## r1：修后通过

取证质量高：行号抽验 10+ 处（`_support/workflow_plan.py:2755`、`scripts/atlas_workflow.py:615`、`tests/test_atlas_workflow.py:1869-1882` 与 `:3879`、`_support/workflow_finish.py:1771`、`_support/fact_writeback.py:2079`、`shared/global-rules.md:39`、`shared/gates.md:51/:63`、`DESIGN.md:680`）全部命中。程序门三绿：出生证机器判据 PASS（`decision_record_check.py --path …` 1 份 0 违规）、`atlas_defer.py report --unregistered` 对本 RFC 计 0（未踩后置词表）、M471 起分配与现状一致（`shared/gates.md:159` 现最高 M470）。A 的最小性、C1 非门类先例、B1 §5「无」合规、D1+D3 备选描述均核验成立（见「核验通过项」）。必修四处集中在：D 案既有钉预期失实、B1 碰撞未规格化、文档同步清单漏、`baseline.commit` 第三消费方未核对——均为设计补丁级，不动方案骨架。

| 编号 | 分级 | 观察与证据（file:line） | 建议 |
|---|---|---|---|
| F1 | P1 | D-钉自证矛盾：RFC:97 称主钉「:3879 不动仍绿」，但 D3（RFC:75）把 commit 落后记 `structure_baseline_stale`（uncharged，exit 2）⇒ `tests/test_atlas_workflow.py:3893`（`rc==1`）与 `:3894`（`--advance-baseline` 文案断言）必红；`tests/test_guarded_continuation_p2.py:214-219`（陈旧 baseline ⇒ `cause=="freshness_fail"`）必红 | 两处列入「既有钉预期改写」集（与 A 案对 `:1869-1882` 同待遇）；复核 gates.md:63 族全部 FAIL stale 文案钉 |
| F2 | P1 | B1 模板缺省行与 `extra_fields` 碰撞未规格化：`tests/test_atlas_workflow.py:6571-6578` 断言 `count("**fact_snapshot**：")==1`；RFC:45 若无条件追加缺省行、extra_fields 同键并存 ⇒ count==2 红 | 写明「extra_fields 同键覆盖缺省行」（三键皆然），`:6571-6586` 入对拍集 |
| F3 | P1 | 文档同步清单漏 4 处：`docs/map/cli.md:19` 逐字写死「baseline≡HEAD ∧ 无非豁免未暂存/未跟踪改动」判据 + `atlas_workflow.py | 2851` 行数锚（本 RFC 改该脚本必推锚）；`docs/design/structure-ring.md:61` 四前置叙述；`docs/map/adapters.md:55` 前置④「产品侧工作树干净」；`docs/guide/quick-start.md:103` 手填领取表指引在 A 预填后误导 | 四文件入 §3 必改清单（行数锚走 `sync_artifacts.py`，判据文案手工改述） |
| F4 | P1 | `baseline.commit` 第三消费方未核对：`_support/solution.py:842-849` `_atlas_baseline` 读成员仓 `baseline.commit`，`:1060` 入成员状态聚合 `state["atlas_baseline"]`；D1（RFC:67）把 commit 降为「记录用」后，该观测面若被下游判「成员结构落后」即与新判据分叉——正是 RFC:30 自引的「自感知上报」病根族 | §3 改动面补 `_support/solution.py` 核对结论：同暴露 `index_digest`，或明示该面仅展示不判断 |
| F5 | P2 | DR1 旧行号欠齐：RFC:26 已引 `workflow_finish.py:1099` / `refresh_structure.py:957-979` / `gates.md:63` / `DESIGN.md:680`；但 D2 另重新解释 `gates.md:51` 登记的 F26 自进前置④，D3 拆走 D214 ④「freshness_fail 充值」的 stale 一支 | DR1 声明点名补 `gates.md:51` 与 D214 ④ 改述，免巡检 DR1 比对漏认 |
| F6 | P2 | C1/B2 预检两模式并存：`run_closeout_gate`（`_support/fact_writeback.py:2079`）`dry_report=True` 已只读单源（写盘点 `:2141/:2395/:2466/:2514/:2562` 全守卫），B2 直调；C1 却另抽 `precheck_writeback` 并重构 `_run_closeout_gate_locked`（RFC:56） | 二选一统一：C1 直调 `dry_report=True` + 与 B2 共享 skipped_reason 判别常量（更小，零 fact_writeback 改动），或 B2 也走 `precheck_writeback` |
| F7 | P2 | #188 方案 B 否定理由半实：「B-① 与 B-③ 封口豁免耦合」成立（RFC:23 R5/R6，`_support/workflow_finish.py:401-409` 三分类不含 `.atlas/spec/`）；「仍不解 R7」仅在方案 B 保留 commit 锚时成立——若「读 INDEX 的 meta」= 锚暂存树，则与 D1 同构亦解 R7 | 定性改为「与 D1 同功效，但把 `_meta.json` 拖进暂存/封口面、代价更高」，论据更稳 |
| F8 | P2 | 装配 golden 未点名：D210（`DESIGN.md:676`）纯文档批亦「installer golden 重录」；本 RFC 改 `_support/`、`scripts/` 内容 ⇒ 装配内容漂 | §3 装配面一句改点名「installer golden 重录」 |
| F9 | P2 | 钉面小缺口：A 的 `_node_items_map(strict=False)` 解析失败回退（RFC:36）无钉（§3 只钉缺省回退）；B1 候选态 `requirement_change_package_findings` 零输出（RFC:47）无钉 | 各补一条负断言 |
| F10 | P2 | C2 撞 ROUND_CAP：`shared/gates.md:53` `ROUND_CAP=4` 为转换收敛上限；归档 blocked 卡若已耗满 4 轮，指引命令 `atlas review --round N+1`（RFC:61）即第 5 轮撞 cap，RFC 未给出口 | C2 写明 N==ROUND_CAP 时的出口（escalation/人工通道） |

## 核验通过项（对应评审问题，非 finding）

1. **A 最小性成立**：`write_task_card` 增量写 `task.json`（`_support/workflow_plan.py:2760-2763`），「cmd_plan 侧塞 task」要么泄漏 meta 新键（违 RFC:39「task.json 不新增键」）要么复用 `split_entries` 毒化 split 卡语义（archived_skipped/孤儿扫描按该键分流）；kwarg + 两传参是全集代价（生产调用方全集实测 = `scripts/atlas_workflow.py:615` + `_support/solution_task.py:70`，经 `:65` 包装 `:851` 调用），无更小方案。
2. **D 只做 D1+D3 残留 R3**：暂存实现期 `--chain` 仍永不自进 ⇒ 每卡一次人工 `--advance-baseline` 背书 + loud log；D214 可达性保留、自动化目标落空——RFC:115 Q1 备选描述准确。
3. **C1 非门类站得住**：先例 `precheck_change_merge`（`_support/workflow_finish.py:1771-1772`）无出生证（`research/decisions/` 无对应记录，grep 实证）；C1 判据单源、cause/rc 不变、只移失败时点；B2 是 WARN→exit 2 升格故附证——区分有原则。
4. **§5 合规**：`shared/global-rules.md:39` 可无项必须显式；B1 三处「无」合规；`affected_domains` 值空是必要设计（写「无」会被 `_parse_domain_list` 误当域 slug）。
5. **`single-source.md` 无需登 `index_digest`**：先例 `baseline.commit` 本就未登（该文件仅 `:16/:18` 涉 `_meta.json` 且皆非 baseline 条目）；需同步的是 `_meta_note` + F3 所列文档。
6. **测试联动税可收口**：RFC §4 已列 `sync_artifacts.py` → 三件套 → `ATLAS_TEST_ENV=macos` 全量流程；除 `:1869-1882` 外会红的既有用例即 F1/F2 所列；`tests/test_requirement_only_mode.py:708-809` 直调 `write_task_card` 四处走缺省参数不红。
7. **程序门**：出生证材料齐套 PASS；后置措辞 0 命中；M471 起与 `shared/gates.md:159`（M470）衔接一致。

## 处置（r4）

| 编号 | 处置 | 落点 |
|---|---|---|
| F1 | 采纳 | 既有钉改写集补 `tests/test_atlas_workflow.py:3893`（rc 1→2）与 `tests/test_guarded_continuation_p2.py:214-219`（cause 改 `structure_baseline_stale`）；§1 DR1 声明同步改述 |
| F2 | 采纳 | B1 写明 `extra_fields` 同键覆盖缺省行（三键皆然）；`:6571-6586` 入对拍集 |
| F3 | 采纳 | §3 文档同步补 `docs/map/cli.md:19`、`docs/design/structure-ring.md:61`、`docs/map/adapters.md:55`、`docs/guide/quick-start.md:103` |
| F4 | 采纳并扩为 D4 | `_atlas_baseline`（`_support/solution.py:842-849`）改为优先返回 `index_digest`、存量回退 `commit`，使 `:4701-4704` 漂移检测不漏报 |
| F5 | 采纳 | DR1 声明补 `gates.md:51` 与 D214 ④ 改述 |
| F6 | 采纳 | C1 改直调 `run_closeout_gate(dry_report=True, _lock_held=True)`，与 B2 共用 `WRITEBACK_PRECHECK_BLOCKING` 常量；不抽函数、不重构 |
| F7 | 采纳 | 方案 B 定性改为「与 D1 同功效，但把 `_meta.json` 拖进暂存/封口面、代价更高」 |
| F8 | 采纳 | §3 版本装配点名 installer golden 重录 |
| F9 | 采纳 | A 补「解析失败回退空骨架」钉；B1 补「候选态零输出」钉 |
| F10 | 采纳 | C2 写明 N 达 `ROUND_CAP` 时文案改指升级通道 |

## r2 增量复核（针对 r4）：修后通过

F1–F10 全部落实，其中 7 条无残留；新增 3 处 P1 残留。管道结论成立——`_lock_held` 本就在签名内，`:2414` 洞属实。`tests/test_solution_*` 无 0 行断言，三级回退与成员仓缺省回退零联动税。

| 编号 | 落实情况 | 残留 |
|---|---|---|
| F2 | 部分落实 | **P1**：规则未覆盖 body 自带键与 delta 节。`tests/test_atlas_workflow.py:6579-6586` 钉「未传 extra_fields 时保留草稿原样」——缺省行无条件追加 ⇒ `count == 2` 红；body 已含 `## 按域变更 delta` 时再追加 ⇒ 两节 ⇒ `delta_parse_failed`。`_migrate_one_card` 与 `--from-file` 稿最易中 |
| F4 | 已扩成 D4 | **P1**：同键换类型。`_support/solution.py:1730` 把该值原样写进锁，`:4594` strict 下 FAIL。旧版读者读新版权写的锁（摘要）⇒ 恒报漂移，违背「不比现状差」。建议保留 `atlas_baseline`=commit，另加 `atlas_baseline_digest`；两侧皆有摘要键才比摘要。另：D1+D2 下零漂移重锚更频繁，strict 漂移 FAIL 会变多，须如实声明 |
| N1 | 三级回退无既有钉冲突 | **P1 钉不够**：孤儿扫描「只删纯机器骨架」（`docs/guide/changelog.md:238`）。A 之后每张新建单卡矩阵都有 `UNRESOLVED` 数据行；若保护判据按「有数据行」算，`--prune-orphans` 对单卡失效 |
| F6 | 已落实 | gate 体内其余写原语未逐条看完；B-1 钉建议加台账字节不变；dry 是否触发差分校验子进程；`:2085` docstring 补调用方 |

### r2 处置（r5）

F2 残留采纳：缺省行改为「body 与 `extra_fields` 均无该键 / 该节才追加」，`:6579-6586` 与「body 自带 delta 节 ⇒ 恰一节」入钉。F4 残留采纳：D4 改双键（`atlas_baseline` 保留 commit + `atlas_baseline_digest`），`:4701` 两侧皆有摘要才比，补反向两条钉，strict FAIL 变多如实声明。N1 经核实成立且更宽：`scripts/atlas_workflow.py:207` 的 `expected` 取自 `split_entries`、单卡为空 ⇒ 领取表直接判「人工行」；`:175/:217` 矩阵「任何数据行」保护。两处骨架判据同批改，补「纯预填孤儿可清」钉。F6 残留：写原语已由协调者逐条列出（`:2412`/`:2501` 在守卫内，`:2416` 与 `:2545-2560` 在外），与 A 路 N-1 合并处置；dry 触发差分校验属实，出生证 `budget_cap` 已改；`:2085` docstring 入改动面。

## r3 最终确认（针对 r5）：通过

四处 r2 残留全部正确落实，三处新改法未引入新 P0/P1：D4 双键在新旧锁 × 新旧读者的组合下都不比现状差；B1 缺省行条件覆盖 body、extra_fields、delta 节三处且有钉；孤儿判据的正反钉能接住领取来源归一口径不一致。§3 改动面没有确定漏掉的文件。

| 编号 | 分级 | 观察 | r6 处置 |
|---|---|---|---|
| P2-1 | P2 | 解析失败回退空骨架 = 机器代写「不承接」而不点名；三步出口的人工结果与机器骨架同形，新判据下皆可清 | 采纳：回退时 stderr WARN 点名 + 钉；孤儿判据随 A 路 r3 改「整文件等于生成器输出」，marker 行天然保护 |
| P2-2 | P2 | 锁 schema 核对留在落刀时；`:4703-4704` 文案在摘要不等时会显示两个相同 commit | 采纳并前移：已核实成员未知键为 WARN（`_support/solution.py:4848`）；文案打印实际比较的键名；补回环钉 |
| P2-3 | P2 | 孤儿钉未点名落点；`solution_task.py` 调用点应为 `:851` | 采纳：落点 `tests/test_atlas_workflow.py`，split 钉列 Red First 驱动；调用点改 `:851`（`grep` 核实） |
| P2-4 | P2 | 出生证 `budget_cap` 与依据 2 需随 RFC 同步 | 已改：`budget_cap` 写明每域两次差分校验；依据 2 改「六处写盘点」 |
| P2-5 | P2 | `shared/gates.md` §2.1 cause 词表行需随 D3 同步 | 采纳：§3 补行号 |


## 实施对照

锁兼容性以 `_support/solution.py::read_lock` 为准：校验 schema 与成员对象形态，允许新增成员字段。r3 引用的「成员未知键」属于清单，不是锁校验。正式实现保留提交号并单独记录格式合法的摘要，旧锁回退提交号；`test_m480_lock_with_digest_key_roundtrips_without_unknown_key_fail` 覆盖实际写锁再读。B2 的触发范围按维护者追加选择收窄，未声明域键的旧稿保留 WARN。
