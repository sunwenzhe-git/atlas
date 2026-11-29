# 调研备忘 v2：装配副本新鲜度机制吸收分析（agent-browser 模式 → Atlas 装配面）

> 类型：外部机制调研备忘（非 RFC；结论见 §5 RFC 起案建议）
> 来源仓：[vercel-labs/agent-browser](https://github.com/vercel-labs/agent-browser)（Rust CLI，Apache-2.0，54.2k★ @ 2026-11-27 榜单；11-29 批 54,513★/+1,290/周仍稳）
> 快照：README @ 2026-11-27 WebFetch 实读；引用面以 README 明文为限。
> 关联：QUEUE.md 观察室 agent-browser 行（2026-11-27 Trending 收录，参考点 ③）；`duty-review/bugs.md` 安装与装配段（v3 副本漂移行）；`bin/atlas.js` / `install.py` / `scripts/atlas_check.py` / `scripts/atlas_verify.py` / `scripts/pkg_digest.py` / `shared/single-source.md` / `shared/gates.md`。
> 版本史：v1（2026-11-29）双评 **A 路修后通过 / B 路退回重写**（详见 §6 评审记录）——v1 两处核心错误被双评一致咬出：①调用拓扑建模反了（`bin/atlas.js:431-433` check 子命令副本优先，A1 原规格在主路径是无操作）；②契约面不抄理由引用了相反方向的仓内语义（`shared/single-source.md` 机制文档正本随装配分发）。v2 为按四分法处置后的重写版，主案从「atlas_check 文件内改锚」重构为「CLI 分发层握手」。

---

## 1. 病灶与 Atlas 对应面（带出处，v2 拓扑已按双评修正）

### 1.1 已实证的病（bugs.md 在案）

`duty-review/bugs.md` 安装与装配段「v3 靶场安装副本版本漂移」行：`.atlas/scripts/gen_e2e_scripts.py` 副本停在旧版（无 beta.21 D96 的 `native` 开关）⇒ 用例里写 `native` **被静默吸收（不生效也不报错）**。通病教训原话：「契约新语法落到旧副本 = 静默失效」。

### 1.2 调用拓扑实况（v1 错误已修正，双评实测核实）

1. **`.atlas/` 是十目录整拷贝**：`install.py:545-557`——`shared / rings / apply / scripts / templates / adapters / validators / patches / _support / extensions` 逐目录 `cp -R`。skill 面也是整拷贝（`install.py:628`），SKILL.md 是自包含正本（`skills/atlas-onegate/SKILL.md:16-19` 自述）；`install.py` 头注释 :18/:27/:35/:611/:614/:975 六处「瘦桩」与实现**不符**（失真注释，§3.4 顺手件）。
2. **门册本身住副本——双评 Critical（两路一致）**：`bin/atlas.js:431-433` `atlas check` **优先执行** `<cwd>/.atlas/scripts/atlas_check.py`，包内 `PKG_ROOT/scripts/atlas_check.py` 仅在副本不存在时 fallback（装配后 fallback 不可达）；且 check case **不注入** `ATLAS_PKG_ROOT`（对比 :451 migrate case 有注入先例）。同样跑副本的还有 `scripts/atlas_verify.py:113`（`check = root/".atlas"/"scripts"/"atlas_check.py"`）与 `atlas_check.py:13` 自述运行形态 `python3 .atlas/scripts/atlas_check.py`。**推论**：npm 升级后、重装配前，采纳仓跑的是**旧副本门册 + 旧副本生成器**——两者同一次 `cp -R` 落地（install.py:545-546），同代自洽地旧、恒绿。唯一保证随 npm 升级为新的组件 = `bin/atlas.js`（CLI 前端）。
3. **对账门已存在，但有三处缺口**：`scripts/atlas_check.py:720-840`「装配版本」门（gates.md §2.2，P3，2026-10-05 登记；算法单点 `scripts/pkg_digest.py`「两侧同文件防双端漂移」）——.atlas/VERSION 三行戳 + MANIFEST.json 逐文件基线 vs 源包当前重算摘要，不一致 ⇒ WARN 逐文件指名。缺口：
   - **a（锚易变 ⇒ 静默 SKIP）**：`:754-756` 源包路径不可达 ⇒ SKIP（无声）；`:775` 摘要计算失败 ⇒ SKIP。注意：这两个 SKIP 是**有过设计意图的既定裁决**——`tests/test_atlas_check.py:923-937` 现钉「源包搬家/不可达 ⇒ SKIP 不误报」（:936 注释原文）；本备忘主张翻转该裁决（理由见 §3.2 与 §6 翻案登记），不是修无人认领的疏忽。
   - **b（出声时机错位）**：对账只在门册跑时执行；E2E 用例直接跑运行器/生成器不经过门册。且门的修复指引在版本错位场景会误导（Major 风险见 §3.2 文案三件套）。
   - **c（只对源包复算，副本侧篡改无声）**：check_version 全程只重算**源包**摘要（`:767 manifest(source_dir)`），`.atlas/MANIFEST.json` 基线从不与 .atlas 副本现状比对——v3 案「当日手工移植 step_force_arg」正是副本手改形态：源包未动时门报 ok 而副本已非装配态。双评 B 路定性「第五种静默态」，本备忘登记为观察项（§3.5），不落刀。同族次要面：`.atlas/package.json` 被 install.py:603-609 拷贝作 reader_version 来源但不在摘要白名单（`pkg_digest.py` ASSEMBLY_COVER_FILES 仅 LICENSE/NOTICE）。

### 1.3 与 agent-browser 行为面的对应

agent-browser 病同构（装出去的 skill 文档与二进制版本脱钩 ⇒ agent 学到旧用法），治法哲学不同：**一致性由构造保证**（skill 是薄 stub，正文 `agent-browser skills get core` 由 CLI 运行时输出，README 原文 "so its instructions always match the installed CLI"——正文没有独立生命周期，不存在「文档落后于二进制」状态）。Atlas 现行哲学是事后检测（对账 + WARN + 人工 `atlas update`/`install.sh --update`）。本备忘吸收的是前者哲学中「把新鲜度出声放在唯一保证现行的层」这一条，不是 stub 文件形态。

## 2. agent-browser 机制拆解（README 口径）

1. skill 薄 stub：「The installed skill is a thin stub that tells the agent to load `agent-browser skills get core`」。
2. 正文运行时取同版，npm 升级二进制 ⇒ 同命令输出新文档 ⇒ 零重装配动作。
3. 可借鉴抽象：**文档/工具版本一致性由构造保证，正本与消费方在同一可达路径内**。Atlas 中满足「同一可达路径」的位置 = `bin/atlas.js`（CLI 入口与 npm 包内代码恒同版）。

## 3. 可抄件清单（v2 重设计，逐件给迁移形态）

### 3.1 主案 P1：CLI 分发层新鲜度握手（v1 的 A1 否决后重构，落 bin/atlas.js）

- **形态**：`bin/atlas.js` check case（:428-440）两件：
  1. 注入 `ATLAS_PKG_ROOT: PKG_ROOT`（仿 :451 migrate case 既有先例，一行）——为二期 atlas_check 内消费包内锚预留通路（二期须配采纳态守卫，防 C-2 误伤，见 §3.3）；
  2. **JS 层轻握手 banner**：`fs` 比对 `<cwd>/.atlas/package.json` 的 version（install.py:605-609 拷贝的工具版本来源）与 CLI 包自身 package.json version——不一致 ⇒ stdout 一行显著提示「源包已前进于装配态（CLI vX vs 装配 vY），判分面可能过时：atlas update」。O(1) 纯 JS，无摘要重算。
- **效果**：新鲜度出声从副本代码挪到 npm 入口——**未重装配仓立即可见**（旧副本门册里没有新逻辑的悖论被绕开）；不动任何门行输出 ⇒ golden 零重录、门语义零翻转（双评 A 路建设性替代方案原样采纳）。
- **已知边界（如实登记）**：banner 用 version 对比，纯注释级批次（version 不变）不触发——该面由 P2 对账门与既有「装配版本」门覆盖；.atlas/package.json 不在摘要白名单的次要面同此口径（§1.2 缺口 c）。
- **与 v3 案例的咬合**：v3 案发生时若此机制在场，npm 升级后第一次跑 `atlas check` 即见 banner——病从「静默吸收」变「第一次使用即出声」。

### 3.2 主案 P2（原 A2 保留）：check_version 两个静默 SKIP 升 WARN + 翻案登记 + 文案三件套

- **形态**：`atlas_check.py:756`「源包路径不可达——搬家后未更新 VERSION」与 `:775`「源包摘要计算失败」从 SKIP 升 WARN（同文案加「对账面失效」定性）；SKIP 仅保留 :742 无 VERSION（旧装配，install.sh ≥ 2026-10-05 前形态）与 :762 无 pkg_digest（副本过旧）——两者是「门尚未武装」而非「武装了但瞎」。
- **翻案登记（必修，双评一致）**：`:923-937` `test_check_version_skips_legacy_or_lost_source` 是「SKIP 不误报」的既定裁决钉，本方案显式翻转——RFC 中引用旧钉并声明取代理由（「武装了但瞎不该无声」），旧钉同步重写为 WARN 断言。
- **文案三件套（双评 A 路 Major-2 修正）**：① 枚举成因（npx 缓存清理 / nvm 切 prefix / 源仓移动）而非只说「搬家」；② 单一修复动词 **`atlas update`**（已核闭环：`bin/atlas.js:257-323` 经 `runInstaller(['--update', ...])` → `install.py:958` 重落戳）；③ 对 npx 形态**预告复发**（缓存再 GC 会再 WARN）并引导到稳定安装形态（npm 全局 / 本地源仓）——防结构性复发的「狼来了」。
- **已知边界**：升 WARN 的新逻辑同样住在 atlas_check.py，主病窗口（升级后未重装配）内跑的是旧副本门——新 WARN 只覆盖「重装配后锚又失效」一类场景；主病窗口的出声由 P1 banner 承担（双评两路一致指出的拓扑约束，两案互补而非重复）。
- **根治方向（登记后续，不落本刀）**：VERSION 第三行由裸绝对路径改记**包身份**（name@version + 摘要）或经 `npm root -g` 解析，锚随升级自持。

### 3.3 二期登记（不落本刀）：atlas_check 内消费 ATLAS_PKG_ROOT 锚包内生成器

- P1 ①注入的 env 为二期预留：check_generated 改锚包内正本生成器须**同时**加采纳态守卫（`.atlas/VERSION` 在场才启用，否则维持 SKIP）——否则 fallback 路径上非采纳目录跑 `atlas check` 会把「生成器不存在 SKIP」变 FAIL 误伤非管辖域（双评 A 路 Critical-2 实测：裸目录跑包内生成器干净返回 exit 2/3，误伤面真实）。「门跑正本」的新钉也须用**故意分叉的假副本**夹具（现 symlink 夹具下 `__file__` 锚天然指包内，恒绿假验——双评 B 路 Critical-2）。
- **判分者同树自洽面不动**：`atlas_check.py:624` 注入的是运行者自身目录（自相对），:626 import 的是**运行中门册的同树**生成器——现行「判分者与生成器同树」设计自洽，本批不碰（双评 A 路 Minor-1：v1 把它算进改动面会造成两门版本口径分裂，否决）。

### 3.4 顺手件：install.py 注释失真与编辑残留

1. 「瘦桩」失真注释六处（:18/:27/:35/:611/:614/:975——双评 B 路全量 grep，v1 只列 :18 漏五）改为实际形态（整目录拷贝 + 自包含正本）。
2. **:582-592 编辑残留重复块**（双评 B 路发现，本会话复核属实）：`if _factory_tests_residual is not None:` 块（:569-581）已做清理+守护，:582-592 无条件重复；且清理工具导入失败路径（:567 置 None）下 :582 `if _foreign:` 引用未绑定变量 ⇒ **NameError 崩溃风险**。修复 = 删除重复块（:582-592），保留 :569-581 原块。

### 3.5 观察行登记（不落刀）：副本侧篡改复算缺口

- `.atlas/MANIFEST.json` 基线 vs .atlas 副本现状的逐文件比对（治 §1.2 缺口 c「副本手改无声」）+ `.atlas/package.json` 入摘要白名单面——登记 QUEUE 观察行，触发条件 = 出现「副本手改导致行为错位且对账门报 ok」实证后按 DR2 立案。修法便宜（对白名单子目录 rglob+sha256 对照基线，cheap 口径同档）。

## 4. 不抄件及理由（v2 论据重写）

1. **全量 stub 化（.atlas/scripts、validators、_support 改 stub + 运行时解析 npm 包路径）**：结论维持、论据重写。真实论据：① 二期形态（env 注入 + 采纳态守卫 + 假副本钉）成本已列（§3.3），全量 stub 是其 ×10 面（三种安装形态路径解析、golden 全量重录、装配完整性门判据重写）；② P1 用 ~10 行已拿到「升级后第一次使用即出声」的主要收益，全量 stub 的边际收益是「零重装配自动生效」——那要等二期判分面改造成熟再议；③ 论据剔除：v1 引用的「92 行 Windows 钩子启动器」已于 2026-11-19 随 trellis 退役（`archive/specs/2026-11-19-retire-trellis/spec.md:67`），双评 A 路 Minor-2 更正。
2. **契约面（shared/rings/apply）stub 化**：结论维持、**理由重写（v1 引用反了，双评 B 路 Major-4 成立，本会话实读 `shared/single-source.md` 裁决）**。v1 错误：「契约属于项目而非工具」——实况是 .atlas 契约正本**随包分发**（`shared/single-source.md`「机制叙事文档写法纪律（正本，随装配分发）」明文：正本住本装配面随 install/upgrade/update 分发；采纳仓手写区是可选可见性强化、可漂、非正本；项目资产在资产根 product/，install.py:20-21 已有内容永不覆盖——.atlas 手改受 dirty_touch 守卫管控、回灌走 backflow.py）。真实论据三条：① 契约消费方是 agent/人（读文档判行为），无「运行时取同版」的自然挂点（agent-browser 模式的适用前提不满足）；② 契约升级是治理决策，现行「对账门 WARN + atlas update + backflow 回灌 + 手写区迁移」把升级做成了**显式可见动作**，stub 化会把它变成 npm 升级的隐式副作用，削弱治理决策可见性；③ 契约面变更频率低、漂移害处已被守卫+回灌覆盖，stub 收益薄。
3. **skill 面（atlas-* skills）瘦桩化**：缓（结论与触发条件不变）。副本漂移害处=提示过时（轻），upgrade 重装即覆盖，atlas-onegate 自述漂移以 RFC 与正本为准；触发条件 = 出现「skill 副本旧提示导致采纳仓操作错误」实证。
4. **agent-browser 的 daemon/sandbox/云引擎执行面**：防复读机裁决「托管云沙盒不采」（QUEUE.md 归档区 2026-10-18 行）同族，不采。

## 5. RFC 起案建议

**RFC-20261129-01「装配副本新鲜度出声：CLI 分发层握手 + 对账门 SKIP 升档」**：

- **改动面预估**（双评修正后全列）：
  1. `bin/atlas.js` check case：ATLAS_PKG_ROOT 注入 + version 握手 banner（~10 行）；
  2. `scripts/atlas_check.py`：:756/:775 两 SKIP 升 WARN + 文案三件套；
  3. `tests/test_atlas_check.py`：旧钉 :923-937 重写为 WARN 断言（翻案登记随钉）+ 新钉（banner 出声 / 不出声双态；假副本夹具形态留二期，本刀不钉正本复算）；
  4. `install.py`：瘦桩注释六处修正 + :582-592 重复块删除（NameError 顺手修）；
  5. 行号锚：`docs/map/gates.md:36/:40` 钉着 `scripts/atlas_check.py:540/:719` 行号锚——改动移行后跑 `tests/test_map_anchors.py --fix`（唯一写者机制，`tests/refresh_count_anchors.py` 头注）；
  6. `shared/gates.md` 登记表：「生成物最新」行不动、「装配版本」行 SKIP 清单改判据格；
  7. CHANGELOG.md `[Unreleased]` 手写条目（guide 镜像由 release.py 生成，发版规范既有口径）。
- **判收（双评 A 路修正：预检前置）**：
  1. **落刀前预检**：v3 靶场手工模拟「npm 升级后未重装配」态，验证 P1 banner 真出声——不出声即方案失效，先停手；
  2. 全量 pytest + 新旧钉绿 + `tests/test_map_anchors.py` 绿；
  3. beta 发版后采纳仓复验：升级 npm 不重装配，跑 `atlas check` 看 banner + 手删源包路径跑对账门看 WARN。
- **前置问题（拍板点，四件）**：
  1. P1 banner 形态确认（version 对比粒度是否够；要不要加 .atlas/VERSION 摘要行的 O(1) 对比）；
  2. A2 翻案确认（:923-937 旧裁决翻转）；
  3. `atlas check` 副本优先拓扑（:431-433）是否有意拍板——若是「装配态自治」设计意图请明示，P1 banner 与其共存不翻转优先级；
  4. §3.5 观察行登记确认。
- **编号**：RFC-20261129-01（无同日号已核）；判收口径点名到文件（v1「六门/golden 8/8」无对应口径，双评 Minor 更正，不再引用）。

## §6 评审记录（双评，2026-11-29）

**轮次**：tech-proposal-reviewer 双路对抗评审（A/B 同一冻结输入 ANALYSIS v1，2026-11-29）。

**A 路结论：修后通过**（意见：Critical-1 拓扑 no-op、Critical-2 非采纳目录 FAIL 误伤、Major-1 版本错位 WARN 死循环、Major-2 A2 翻案未登记、Major-3 改动面漏项清单〔atlas.js/map 行号锚/旧钉/夹具〕、Minor-1 :626 归因、Minor-2 钩子启动器已退役、Minor-3 golden 口径；建设性替代 = JS 层握手 banner）。

**B 路结论：退回重写**（意见：Critical-1 同拓扑发现 + 「装配态自治」需查证、Critical-2 假副本钉设计、Major-1 两门文案零交叉引用死循环、Major-2 同 A、Major-3 第五静默态（副本篡改复算缺口 + package.json 白名单）+ 过度承诺「无盲区」、Major-4 契约面理由引反（single-source.md:63）、Minor 瘦桩六处/计数棘轮四面口径/判收口径/CHANGELOG/行号偏移/install.py:582-592 重复块 NameError）。

**四分法处置**：
- **必修（全采纳）**：拓扑叙述重写（§1.2(2)）；A1 原规格否决、重构为 P1 分发层握手（§3.1，采 A 路建设性替代）；C-2 采纳态守卫（§3.3 二期）；A2 翻案登记 + 旧钉重写 + 文案三件套（§3.2）；契约面理由重写（§4.2，实读 single-source.md 裁决 B 路对）；判收改预检前置（§5）；改动面补全（bin/atlas.js、docs/map 行号锚 --fix、旧钉、CHANGELOG、口径点名）。
- **采纳**：两门文案交叉引用（P2 文案含「判分面可能过时」定性 + atlas update 单一修复动词，代际差死循环防住）；第五静默态观察行（§3.5）；瘦桩六处 + install.py 重复块顺手件（§3.4）；:626 不动（§3.3）；钩子启动器论据剔除（§4.1）。
- **否决**：v1 A1 文件内改锚规格整体（双评一致证伪）；v1「对账门不再存在盲区」表述（B 路：副本侧篡改面仍在，改为观察行如实登记）。
- **存疑→裁决**：契约面语义（A 路「站得住」vs B 路「引反」）——本会话实读 `shared/single-source.md` 机制叙事文档段，**裁决 B 路对**：.atlas 正本随装配分发、手写区为可选强化；A 路该题结论看走眼（其对 gates.md/bugs.md 语义的引用属实但范围不覆盖此点）。结论不变、理由换真。

**修后结论**：v2 主案 = P1（分发层握手，~10 行，未重装配仓立即可见）+ P2（对账 SKIP 升档，翻案登记随行）+ 顺手件两件；两路全部 Critical/Major 已处置闭环。**双评合并判定：修后通过，可立 RFC-20261129-01 草案（已双评·待拍板）。**
