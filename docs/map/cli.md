# L1 · CLI 与装配子系统

> 子系统 #1 / 上级地图:[index.md](index.md) / 锚定版本:见 index.md 数字快照(2026-10-25 复核)
> 一句话:**把 atlas 装进目标仓 `.atlas/` 并保持副本与源包对账**——命令面薄、装配器厚,一切「副本漂移」在这个子系统的三个对账面(版本戳 / manifest / 回灌)里现形。

## 它不是什么

- 不做升级链:`npm install -g` 升级后用 `--force` 常规化不被支持(B-1 强口径否决)——升级走显式 `install.sh --update`。
- 不碰业务代码:只写 `.atlas/`、skill 瘦桩、wiring 触点;目标仓产品侧零落笔。
- 不是包管理器:没有依赖解析;`bin/atlas.js` 是命令路由,不是运行时。

## 文件清单

| 文件 | 行数 | 角色 |
|---|---|---|
| `bin/atlas.js` | 703 | CLI 入口:命令面总表见 `printHelp`(`bin/atlas.js:18`)= init / update / upgrade / check / migrate / incident / docs / topology / contracts / receipt / classify / calibrate / metrics / trace / workflow / change / bug / solution / review / eval / e2e / console / report / apply / version,分派在同文件 `switch (command)`;平台探测拆到 `bin/platform.js`(bash 只认 Git Bash、Python 按平台探测 3.10+)；change/bug 共用新版脚本，workflow 本地旧脚本按 `ATLAS_CHANGE_AUTO_V1` 能力门回落包内新版 |
| `install.py` | 1023 | 装配单源:白名单拷贝 + 版本戳 + manifest + 129 条 `c()` 自检;叶子脚本(layout / apply-patches / apply-wiring / pkg_digest / ablation / evidence_archive)复用不重写 |
| `install.sh` | 80 | 薄 wrapper:头部用法说明 + 解释器探测 + `exec install.py`(装配逻辑零残留,自检门守) |
| `scripts/atlas_workflow.py` | 2146 | 执行层调度:requirement / plan / migrate-legacy / dispatch / context / verify / finish / status / progress / archive / run;任务账本 `.atlas/tasks`(收口后归档到 `tasks/archive/<YYYY-MM>/`,`status --all` 可查),`--paths`(最小注入) / `--round` / `--resolves` 透传;`context` 为只读查询(不写盘、不改状态);`progress` 为只读进度探针(RFC-20261122-02,聚合派工/暂存/审查轮次/覆盖矩阵四格;命中=路径级存在性非内容级证据,AC 结论只认 verify);verify 末尾跑需求条目覆盖对账(逐卡 WARN,`_support/workflow_verify.py`)+需求条目跨卡对账(漏领/引用不存在的要求/状态机 WARN,RFC-20261122-03)+机制文档提示族残部(疑似死 paths/词表点名/死测试锚/申报死行 WARN,RFC-20261122-04)+**机制文档触及申报判决门**(前置判定带,触及未跟改未申报⇒FAIL rc1 扣预算 `mechanism_undeclared`/词表两档非法⇒`mechanism_paths_invalid`,申报面=卡目录 `mech-declares.md`,触及提示 WARN 同日退役,RFC-20261123-01);plan 默认一需求=一卡、多卡走需求节点 split.md 拆分声明（4 列表：组/条目/依赖/标题；条目只引用同节点 items.md 的 ID，≥2 组建 <ID>-01..NN 平级卡，RFC-20261221-02；孤儿子卡默认只报告、`--prune-orphans` 只清理纯机器骨架 todo 卡，在途/含人工产物/跨需求卡始终保留）;plan 唯一 requirement 模式(`--requirement` 必填且只收需求落点,普通文本/普通文件退役 exit2;状态门 A:plan 放行已确认/已拆,候选/缺/非法/已收口 exit2,归档回落同样过门 A;verify/finish 硬拒候选/缺/非法,放行已收口与归档回落;活跃无根卡硬拒 uncharged;新增 `workflow requirement` 建落点与 `migrate-legacy` 一次性迁移;RFC-20261222-01);verify 对需求变更/缺陷在评审前自动回推并暂存 exact 产物，finish 缺失/过期自动补跑且变化后强制 reverify；finish 硬校验结构事实新鲜度(baseline≡HEAD ∧ 无非豁免未暂存/未跟踪改动,跳过刷新⇒FAIL 带修复命令,空转态经 --advance-baseline 重锚,RFC-20261122-05),关联卡全归档且 completed 后按类型返回/提醒产品说明回写(D211);回收面(RFC-20261122-07):失败双轨记账(attempts.jsonl,cause 封闭词表单源 _support/workflow_causes.py)+verify 尝试预算门(charged≥上限⇒rc3 拒绝+budget_exceeded 留痕)+退出码封闭(0/1/2/3/130,:332 按 cause 分流)+deferred 存量缺陷台账(门判定前提取,fingerprint 幂等)+status 聚合(attempts/坏行/deferred 开放,含归档卡);变更包机器面(RFC-20261128-01-B2):plan/verify 需求变更包字段/值面 WARN(状态门控:plan{已确认,已拆}/verify{已确认,已拆}本卡落点,候选/已收口/归档回落零 WARN,缺陷豁免仅键缺两条)+--json 透传 requirement 摘要(成功路径必有 requirement 键)+plan 落点模式幂等刷新 requirements/_index.md 按域派生索引(标记对三态/原子写/失败 WARN 不阻断)+finish 只输出键级待写回计划(判定输入零变化);变更包收口门(B3 宽车道):finish 过收口写回门(元数据齐全走机器——漂移逐行 before 匹配+自动 rebase/按域行编辑+四联动/attempt 台账落点根/差分校验/全部 applied 才推进已收口,不齐走人工提示 skipped_reason)+fact-snapshot/preview 两子命令+allowed_extra 并入 attempt written_files(重试过「没刷新就退回」) |
| `scripts/atlas_change.py` | 21 | 需求变更/缺陷统一入口；`atlas_bug.py` 保留实现与缺陷别名 |
| `_support/bug_backflow.py` | 1065 | 变更/缺陷回推内核：OID 指纹、影响面分析、精确写入集、claim+rollback 事务、校验器编排、v2 review/finish 锚 |
| `_support/bug_record.py` | 613 | 变更/缺陷台账 schema 运行时校验、typed/legacy dedupe、canonical JSON 哈希、append-only history 与原子存储 |
| `validators/validate_bug_ledger.py` | 324 | canonical 变更/缺陷根/record schema/dedupe/history 与 legacy 双落点守卫 |
| `scripts/pkg_digest.py` | — | 内容摘要算法单点(`ASSEMBLY_COVER_DIRS`,`scripts/pkg_digest.py:59`):装配版本门两侧共用,防双端漂移 |
| `scripts/backflow.py` | — | 副本 ⇄ 源包三态回灌(`diff_trees`,`scripts/backflow.py:84`;`apply`,`scripts/backflow.py:84`) |
| `patches/`(1 族) | — | 项目接线补丁:project-wiring(AGENTS.md 指针 / 测试配置 / pi 扩展 / .gitignore) |

## 核心机制

### 1. 装配四步(`install.py`;`install.sh` 薄 wrapper)

`[1/4]` 整包 → `.atlas/`(`atlas_dest`,`install.py:587`,白名单目录拷贝,不整目录删,保住 `.atlas/runs/` 运行态)→ `[2/4]` skill 瘦桩(引用契约不复制正文)→ `[3/4]` 骨架 → `[4/4]` 项目接线(AGENTS.md 指针 / 测试配置 / `.gitignore` / pi 扩展)→ 自检段(`say("自检")`,`install.py:587`,121 条 `c()` 声明)→ 首次开户二选一引导。`--dry-run`(F54)零落盘、双摘要可见化;`--update` 刷新已装配副本。

### 2. 装配基线三件(D145/D146/D147)

`.atlas/VERSION` 内容摘要戳(落点 `install.py:42` `stamp_file`)与 `.atlas/MANIFEST.json` 逐文件基线(同点落),摘要算法单源在 `pkg_digest.py`——atlas_check 装配版本门按「配对校验先行」重算对账:戳在而 manifest 缺 = 显式「旧装配」半态,不是失败。写序先 manifest 后 VERSION。

### 3. 三态回灌(`backflow.py`)

副本侧改动相对源包分 NEW / DIFF / SOURCE_ONLY;SOURCE_ONLY 拒绝护栏防方向搞反(源包不存在的文件不回灌),并发写入有哨兵;回灌前 drift_check 比对 mtime/size。

### 4. 接线五触点(project-wiring 补丁)

AGENTS.md 指针 / after_finish hook / pytest 兜底 / `.gitignore` 追加 `.adapter-out/` / pi 扩展——单向接线,无退役对称(装机时写入,不承诺反向摘除)。

### 5. 补丁幂等

锚点式版本化补丁按块指纹(片段正文 sha256 前 8 位)判定:指纹同 ⇒ skipped,异 ⇒ 整块替换——可重放,不整体覆盖用户的 `workflow.md`。

## 对外接口(谁咬它)

| 消费方 | 触点 |
|---|---|
| atlas_check 装配版本门 | VERSION 戳 + MANIFEST 基线 ⇔ 源包重算 |
| test_install_selfcheck | 自检引用必须存在:121 条 `c()` 声明指向的文件必须真落下 |
| test_backflow | 三态语义 + SOURCE_ONLY 护栏钉 |
| 执行层 | `atlas workflow` 把 apply / 工作流步骤写进 `.atlas/tasks` 任务卡与派工单 |

### 6. 需求变更/缺陷自动回推链（issues #75/#76）

实现暂存 → `atlas workflow verify` 在评审前自动回推并暂存 exact 产物 → `atlas review` 封存 v2 `change_backflow` 独立锚 → `atlas workflow finish` 复算实现 OID、canonical 产物哈希与 history/delete 锚。finish 自动补跑后必须 reverify；语义冲突必须签字；legacy 双落点由 `validate_bug_ledger` 拒绝。

## 显式盲区

- 旧副本的新语法吸收问题不归装配器治(归生成器值域封闭 D98);`install.sh --update` 是咬合点,存量副本不自动升级。
- wiring 五触点装机即写,无对称退役。
- npm 升级链显式不支持(用 `--force` 的风险自负,提示但不拦)。

## 演化锚

| 决策 | 内容 |
|---|---|
| D92 / F54 / F55(2026-10-16) | dry-run 挂闸 + 未跟踪 WARN 放行 + 双摘要;守卫两语义 |
| D121(#37,2026-10-20) | prepare 注入 ATLAS_CASE_ID |
| D124(#38,2026-10-20) | 就绪门浏览器判据 probe_browser |
| D145/D146/D147(2026-10-23) | 装配基线 manifest + 产品事实变更记录 5 列 + 显式无 |

## 讲述时的三个抓手

1. **副本是资产就有对账面**:版本戳 / manifest / 回灌三态——「装配 ≠ 开户,装完还要对得上」。
2. **白名单 + 不整删**:装配器知道自己的边界(哪些目录归它),也知道别人的运行态(`.atlas/runs/`)不能碰。
3. **自检是装配的一部分**:声称落下的每个文件必须真落下——120 条声明本身就是契约。
