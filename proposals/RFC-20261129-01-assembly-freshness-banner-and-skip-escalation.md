# RFC-20261129-01：装配副本新鲜度出声——CLI 分发层握手 + 对账门 SKIP 升档

> **状态：已双评·待拍板**（tech-proposal-reviewer 双路对抗评审修后通过，评审记录见 §7；拍板后按「落刀 RFC-20261129-01」交接落刀，本草案只含提案正文与评审记录，不含代码改动）
> 来源：`proposals/ANALYSIS-20261129-01-assembly-copies-freshness-mechanism.md`（agent-browser「skill 与 CLI 同版分发」机制吸收，v2）
> 关联病案：`duty-review/bugs.md` 安装与装配段「v3 靶场安装副本版本漂移」（契约新语法落旧副本 = 静默吸收）
> 决策编号：本 RFC 落刀批内铸造（D 号按 proposals 号位规则）

## 1. 问题一句话

Atlas 的 npm 包升级后，采纳仓 `.atlas/` 副本（门册、生成器、契约、skill 全是整目录拷贝）只有重装配才会新；在「升级后、重装配前」的窗口里，采纳仓跑的是**旧副本门册 + 旧副本生成器**（`bin/atlas.js:431-433` check 子命令优先执行 `<cwd>/.atlas/scripts/atlas_check.py`，包内仅 fallback），同代自洽地旧、**恒绿且无声**——历史上已造成 v3 靶场「契约新语法 `native` 落旧副本静默吸收」实际病案。唯一保证随 npm 升级为新的组件是 `bin/atlas.js`（CLI 前端）本身，但它在副本存在时对新旧一无所知。

## 2. 方案（两件主案 + 两件顺手件）

### P1（主案一）：CLI 分发层新鲜度握手——落 bin/atlas.js

`bin/atlas.js` check case（:428-440）两件改动：

1. 注入 `ATLAS_PKG_ROOT: PKG_ROOT`（仿 :451 migrate case 既有先例）——为二期 atlas_check 内消费包内锚预留通路（二期须配采纳态守卫，见 §4）；
2. JS 层轻握手 banner：`fs` 比对 `<cwd>/.atlas/package.json` 的 version 与 CLI 包自身 package.json version，不一致 ⇒ stdout 一行显著提示：

```
[提示] 源包已前进于装配态（CLI v<新> vs 装配 v<旧>），判分面可能过时——跑 atlas update 后再用；
       npx 缓存形态每次升级都会重新提示。
```

- 效果：新鲜度出声放在唯一保证现行的层，**未重装配仓第一次跑 `atlas check` 即出声**；不动任何门行输出 ⇒ golden 零重录、门语义零翻转。
- 已知边界（如实）：version 对比粒度，纯注释级批次（version 不变）不触发——该面由 P2 对账门覆盖。

### P2（主案二）：check_version 静默 SKIP 升档 + 翻案登记 + 文案三件套

`scripts/atlas_check.py` 两分支从 SKIP 升 WARN：

- `:756`「源包路径不可达——搬家后未更新 VERSION」
- `:775`「源包摘要计算失败」

SKIP 仅保留 :742（无 VERSION，旧装配）与 :762（无 pkg_digest，副本过旧）——「门尚未武装」而非「武装了但瞎」。**翻案登记**：`tests/test_atlas_check.py:923-937` `test_check_version_skips_legacy_or_lost_source` 是「SKIP 不误报」的既定裁决钉，本方案显式翻转并随批重写为 WARN 断言（取代理由：「武装了但瞎不该无声」——对账面失效是「判据可被形态满足」族直接补口）。

**文案三件套**：① 成因枚举（npx 缓存清理 / nvm 切 prefix / 源仓移动）；② 单一修复动词 `atlas update`（闭环已核：bin/atlas.js:257-323 → runInstaller --update → install.py:958 重落戳）；③ 对 npx 形态预告复发并引导稳定安装形态（npm 全局 / 本地源仓）——防结构性复发的「狼来了」。文案同时带「判分面可能过时」定性，与生成物最新门的「待重跑」指引互指，防「按错误指引用旧生成器重跑 ⇒ WARN 永驻」死循环（双评两路一致点名的代际差面）。

### 顺手件（随批携带）

1. `install.py`「瘦桩」失真注释六处修正（:18/:27/:35/:611/:614/:975——实际形态 = 整目录拷贝 + 自包含正本）；
2. `install.py:582-592` 编辑残留重复块删除——现 :569-581 已做清理+守护，重复块不仅冗余，且清理工具导入失败路径下 `if _foreign:` 引用未绑定变量 ⇒ **NameError 崩溃风险**（真实缺陷，非纯清理）。

### 二期登记（不落本刀，观察行承载）

1. atlas_check 内消费 `ATLAS_PKG_ROOT` 锚包内生成器（同版复算二期）：须配采纳态守卫（`.atlas/VERSION` 在场才启用，否则维持 SKIP——防 fallback 路径非采纳目录误伤）+「故意分叉假副本」夹具（现 symlink 夹具下 `__file__` 锚天然指包内，恒绿假验）；`atlas_check.py:624-626` 现行「判分者与生成器同树」自洽设计**不动**；
2. 副本侧篡改复算缺口：MANIFEST 基线从不与 .atlas 副本现状比对（v3 案「手工移植」即此形态，源包未动 ⇒ 门 ok 而副本已非装配态）+ `.atlas/package.json` 不在摘要白名单——观察行承载，出现「副本手改致行为错位且门 ok」实证后按 DR2 立案；
3. VERSION 第三行由裸绝对路径改记包身份（name@version）——锚随升级自持的根治方向。

## 3. 明确不做（及理由）

1. **契约面（shared/rings/apply）stub 化不做**：契约正本随装配分发是仓内已登记语义（`shared/single-source.md`「机制叙事文档写法纪律（正本，随装配分发）」）；但契约消费方是 agent/人（读文档判行为），无「运行时取同版」自然挂点；契约升级 = 治理决策，现行「对账门 WARN + atlas update + backflow 回灌 + 手写区迁移」把它做成显式可见动作，stub 化会降级为 npm 升级的隐式副作用。
2. **skill 面瘦桩化缓议**：触发条件 = 出现「skill 副本旧提示致采纳仓操作错误」实证。
3. **agent-browser daemon/sandbox/云引擎执行面不采**：防复读机裁决（QUEUE.md 归档区 2026-10-18「托管云沙盒不采」）同族。

## 4. 改动面清单（落刀批）

| # | 文件 | 改动 |
|---|---|---|
| 1 | `bin/atlas.js` | check case：ATLAS_PKG_ROOT 注入 + version 握手 banner（~10 行） |
| 2 | `scripts/atlas_check.py` | :756/:775 SKIP→WARN + 文案三件套 |
| 3 | `tests/test_atlas_check.py` | :923-937 旧钉重写为 WARN 断言（翻案随钉）+ banner 出声/不出声双态新钉 |
| 4 | `install.py` | 瘦桩注释六处 + :582-592 重复块删除（NameError 修） |
| 5 | `docs/map/gates.md` :36/:40 | atlas_check.py:540/:719 行号锚随改动 `tests/test_map_anchors.py --fix` 刷新 |
| 6 | `shared/gates.md` | 「装配版本」行 SKIP 清单判据格更新 |
| 7 | `CHANGELOG.md` | `[Unreleased]` 手写条目（guide 镜像由 release.py 生成） |

不含：门行判分等级变更（banner 走 stdout 非 rows.add）、golden 重录（banner 不动门行输出，零重录）、运行器运行时对账（观察行）。

## 5. 判收

1. **落刀前预检**：v3 靶场手工模拟「npm 升级后未重装配」态（临时改 .atlas/package.json version），验证 P1 banner 真出声——不出声即方案失效，先停手；
2. 全量 pytest 绿（含重写旧钉与新钉）+ `tests/test_map_anchors.py` 绿；
3. beta 发版后采纳仓复验：升级 npm 不重装配跑 `atlas check` 见 banner；手删源包路径跑对账门见 WARN。

## 6. 前置问题（拍板点，四件）

1. P1 banner 粒度：version 对比是否够；要不要加 .atlas/VERSION 摘要行的 O(1) 对比（推荐先 version，够用且零摘要计算）；
2. A2 翻案确认：:923-937「SKIP 不误报」旧裁决翻转；
3. `atlas check` 副本优先拓扑（bin/atlas.js:431-433）是否有意拍板——若是「装配态自治」设计意图请明示，P1 与其共存不翻转优先级；
4. 二期观察行（副本侧篡改复算 + package.json 白名单）登记确认。

## 7. 评审记录

**轮次**：tech-proposal-reviewer 双路对抗评审（A/B 同一冻结输入 = ANALYSIS v1，2026-11-29；A 路 42 工具调用 / B 路 35 工具调用，均实读源码核实）。

**A 路：修后通过**。核心意见：Critical-1 调用拓扑 no-op（bin/atlas.js:431-433 副本优先）；Critical-2 非采纳目录 FAIL 误伤；Major-1 版本错位 WARN 死循环（修复指引误导）；Major-2 A2 翻案未登记；Major-3 改动面漏项（atlas.js / docs/map 行号锚 / 旧钉 / symlink 夹具）；建设性替代 = JS 层握手 banner（已采纳为主案 P1）。

**B 路：退回重写**。核心意见：Critical-1 同拓扑发现（另证 fallback 不可达、判收必败）；Critical-2 假副本钉设计陷阱；Major-3 第五静默态（副本侧篡改复算缺口 + package.json 白名单）+「无盲区」过度承诺；Major-4 契约面理由引反（shared/single-source.md 正本随装配分发语义）；Minor 瘦桩注释实为六处 / install.py:582-592 重复块 NameError / 计数棘轮四面口径 / 判收口径无对应。

**处置**：全部 Critical/Major 采纳闭环（拓扑重写、A1 重构为 P1、C-2 守卫入二期、翻案登记、文案互指、改动面全列、判收改预检前置、契约面理由按实读裁决重写）；两处 v1 表述否决（原 A1 规格、「无盲区」说法）；存疑一处裁决（契约面语义：B 路对，实读 single-source.md 定）。明细见 `proposals/ANALYSIS-20261129-01-assembly-copies-freshness-mechanism.md` §6。

**修后结论**：修后通过，本草案 = 评审完版本。
