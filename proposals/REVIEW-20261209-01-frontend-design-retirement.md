# REVIEW-20261209-01 · frontend-design 全退役方案评审记录

- **日期**：2026-12-09
- **评审对象**：frontend-design skill 全退役（C 案）拆除清单（12 项）——用户 2026-12-09 拍板，tech-proposal-reviewer 单评审人一轮（只读、全仓实核 44 次工具调用）
- **总判**：**修后通过**（1 Critical + 7 Major + 6 Minor，全部为清单增补/成对修改，不动方案方向）
- **关联**：`DEF-20261209-01`（本批当日清偿：原登记「收缩并档 2027-01-31」，用户改拍全退役当日落刀）；决策史 `DESIGN.md` D76（已退役注记）/ D185（追记）

## 一、方案核心判断（评审原文摘要）

拆除方向成立：源包无 `product/design.md` 产出者、门恒 SKIP（零现役消费者）、夹具与测试对 skill 名零按名消费。skill（304KB / 53 references）为「能力面内容非治理面」，上游 fork 无同步机制，按本仓退役判据「已过退役点、零现役消费者」正中退役点。

## 二、意见与采纳（全部采纳，已落刀）

| # | 级 | 意见 | 采纳落点 |
|---|---|---|---|
| C1 | Critical | `install.py:848` 硬编码装配自检行，不删则全新装配 exit 1、golden 重录固化 FAIL（同 `tests/test_install_selfcheck.py` 文件头所记批 1 删原型环事故形态） | 已删该行；空目录探针 `install.sh --target /tmp/probe --force` exit=0 复验 |
| M1 | Major | `scripts/atlas_check.py` 有两个独立删点：VALIDATORS 元组（:62）与三态前置（:93-96），只删后者 ⇒ 幽灵门 `SKIP 校验器不存在` 永久存活（判据⑥单向、派生键可分写，测试面兜不住） | 两处同批删；元组行尾注释补退役记录 |
| M2 | Major | `docs/map/gates.md` 6 处派生占位 + 门行不在原清单（check_ledger_tokens 扫 docs/map/*.md 全部） | 门行手删；占位 `ledger_snapshot.py --write`（显式传 DESIGN.md，其 DEFAULT_PATHS 不含它）再生 17 处（校验器 22→21 / 自检声明 129→128 / 出厂测试文件 127→126） |
| M3 | Major | installer golden 是 8 份不是 3 份（guard-untracked / guard-dirty / ablation-active / invalid-config / missing-layout 同含指纹） | `harness.py --record` 全 8 场景重录 + `--check --installer install.py` 全部一致 |
| M4 | Major | `DESIGN.md:422` 实现状态名单与 `validators/validate_*.py` 实际文件集合双向对账（判据④），删文件不删名单必红；`:123` 目录树属活语境复述；§10 门表行、`.impeccable` 树行同类 | 名单去 design_exemptions、§10 门行删、树行删、`.impeccable` 行剪对账括注 |
| M5 | Major | 消融面必须成对改：`test_ablation_guard_corpus.py` VALIDATORS 词表 ⇔ `tests/ablation_corpus/cases.json`（zero_trigger 清单 + 用例条目），单侧删必红（双向断言） | 两侧同批删 |
| M6 | Major | docs 消费面四处遗漏：iron-gates §5 整节、design/distribution 与 design/overview 校验器清单、RUNBOOK 手跑命令；README 三处（瘦桩清单 / 门盘点条目 / §九技能节） | 全部清理 + 两处清单重排号（README 门盘点 6-9→5-8、iron-gates 6-9→5-8、ecosystem/skills 5-6→4-5、README §九 5→4） |
| M7 | Major | research/ 七份消融报告含门名——后置三态无「第四态」，须显式登记豁免 | 见 §三 豁免面 |
| m1 | Minor | playground-36 夹具 ledger ×2 的 skill 名全在历史取证字段、零按名消费；eval-manifest/tasks.json 被 sha/oracle 钉死 | **明确不动**（改史 = 伪造证据） |
| m2 | Minor | 拆除顺序无崩溃风险（元组在册文件缺 ⇒ SKIP 不 crash），单批原子落刀即可 | 采纳：单批 |
| m3 | Minor | `close --ref` 语义：用落刀 commit sha 最简；文件 ref 须含字面 `DEF-20261209-01`（本文件即含，双满足） | 采纳 |
| m4 | Minor | `_support/layout.py` design 路径助手与 `shared/layout.md:32` 提法可留（采纳仓存量 design.md 路径派生无害），删除属可选洁癖 | **明确不动**（不扩面） |
| m5 | Minor | 判据⑧ glob 遍历 `skills/*/SKILL.md` 非硬编码清单，删后剩 9 skills 罩得住 | 无需改动 |
| m6 | Minor | `docs/map/index.md:114` 括注「(含 frontend-design)」须随 `〔数:skills〕` 一起删 | 已删括注、数改 9 |

## 三、豁免面登记（后置三态之「明确不做」）

以下含 `frontend-design` / `validate_design_exemptions` 字样的位置**明确不改**，收口 sweep 命中属预期：

1. `tests/fixtures/rfc-20261127-03/playground-36/{ledger.json,clean-campaign/ledger.json}`——历史战役取证，零按名消费（m1 实证）；
2. `research/` 七份消融报告——历史实测记录，改写 = 伪造证据（M7）；
3. `archive/`（含 `2026-11-21/retro-halfmonth/work/` 的 git-log 转储）——留档冻结不改；
4. `proposals/` 历史 RFC / REVIEW / golden——决策史与已录基线；
5. `DESIGN.md` D76/D185、`scripts/atlas_check.py:77` 元组注释、`shared/layout.md:40`、`duty-review/QUEUE.md:13`——墓碑/退役注记本身；
6. `.atlas/deferred.json` DEF-20261209-01 条目——账面保留 status=done（close 不删条目）；
7. `.atlas/runs/`、pytest cache、`docs/.vitepress/dist`——运行态 / 本地产物，不入库。

## 四、传播义务（closeout 步骤 8③）

- 回灌：本批为源包→外向批，源包无 `ATLAS-UPSTREAM.md`（该登记面住采纳仓），传播记录以本节为准；
- 副本重装：采纳仓下次 `install.sh --update` 后 skill 与门文件随之消失（install 装配为整目录拷贝 + 自检清单同步）；存量 `product/design.md`（如有）为无害孤儿；
- 防复活：`skills/frontend-design/` 复现 ⇒ `test_install_selfcheck` 与装配摘要漂移双红。

## 五、验证记录

- `python3 -m pytest tests/ -q` 全量：见落刀提交信息（当日实跑）；
- `python3 scripts/atlas_check.py --fast`：OK；
- 空目录探针 `install.sh --target /tmp/probe --force`：exit=0；
- golden `--check --installer install.py`：8 场景全部一致；
- 残留 sweep `grep -rn "validate_design_exemptions\|frontend-design"`（排除 §三 豁免面）：零活面命中。
