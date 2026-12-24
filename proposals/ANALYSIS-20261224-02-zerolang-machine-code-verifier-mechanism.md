# ANALYSIS-20261224-02：zerolang 机器码校验器（确定性门禁极端化）——机制备忘

> **来源批次**：2026-12-24 Trending 周扫；对应观察行 = `atlas:duty-review/QUEUE.md` 观察室标题含「zerolang 机器码校验器」的一行（用标题指代，不用行号）。
> **仓库**：[vercel-labs/zerolang](https://github.com/vercel-labs/zerolang)。Vercel Labs 实验：「The toolchain for agent-written machine code」——agent 直接写 x86-64 / AArch64 / WebAssembly 机器码（hex 字节），`zero` CLI 在运行前做 fail-closed 静态校验。
> **取证**：main 分支 HEAD ≈ `7018bf69`（「Update README opening (#843)」，2026-12-23T21:40:07Z，commits.atom 首条近似锚，非克隆实核）；取证日期 2026-12-24；只读抓取 README 全文、`docs/artifact-contract.md`（前 80 行）；`docs/wasm-contract.md`、`examples/`、源码、`zerolang.ai/docs` **未读**；未克隆。
> **许可证**：Apache-2.0（README badge 口径；LICENSE 文件未逐字核）。
> **外部数字口径**：星数日榜 ★85 / 周榜 ★372（榜单快照，**未独立复核**）；示例产物字节数（352 B / 5,970 B / 6,349 B）与验证条件数（243 B leaf / 40 verification conditions / 26 syscall sites / 15 allowed syscalls）均为 README 自述，未复算，勿直引。
> **读法**：只用 curl 只读抓取原文，外部仓库一行未运行。
> **引用约定**：下文不带前缀的路径/行号指外部仓库 zerolang@main（≈`7018bf69`，文档路径相对仓根）；Atlas 仓内引用写成 `atlas:路径:行号`。
> **评审状态**：已评审（tech-proposal-reviewer 一轮对抗评审，2026-12-24）：修后通过（0 Critical / 3 Major / 8 Minor 全采纳），记录见 §7。

## 0. 一句话结论

**判不立项（G1 无病案 + Atlas 无「agent 产机器码」消费面；零改动）。** zerolang 是「确定性测试门禁」域的**极端化样本**：把 agent 产出物压到机器码层，使确定性校验成为可能（双独立解码器 fail-closed / syscall 白名单静态证值 / HMAC 签名 receipt / 例外字节钉 + 审计）。七件参考点按 §2 表口径 = **两件外部确认**（③「校验器永不解析自然语言意图」⇔ 判分面机器主判；⑥ 白名单值域封闭 ⇔ D98）+ **四件对照件**（② 同提交绑定、④ 双解码器内嵌对拍、⑤〔拆两面：不可变面与钥匙外置面〕、⑦ 例外审计）+ **①「拒收而非修复」为张力对照件单论**（见 §5）——全部挂观察级。升室判据 = E2E 双运行器对拍升档病案 / 证据面「回执自签改」实证 / 意图漂移 / 豁免长期化（后两条本批已补进 QUEUE 行，见 §4/§6）。Atlas 正面张力件 = 「拒收而非修复」（artifact-contract 开头「the evaluator must refuse it rather than repair it」）vs FAIL 修复指引路线（`RFC-20261030-01`）——治的病不同，不构成翻案理由。

## 1. 核错表（先核错再抽取）

| 外部口径 | 核验结果 | 处置 |
|---|---|---|
| 日榜 ★85 / 周榜 ★372 | 2026-12-24 Trending 榜单快照，未独立复核 | 标自报 |
| 「examples/yes is a 352-byte…」等示例字节数 | README 自述，产物未抓取复算 | 标自述 |
| 「`zero --experimental=prove` runs an SMT solver…writes `zerolang-proof-receipt-v2` reports」 | README「Fail-closed checking and experimental proofs」段原文；SMT 求解器实现与证明语义未读（experimental 标记明示） | 机制按 README 口径，实现未读 |
| 「No tool in this repository assembles, synthesizes, relocates, or rewrites instructions」 | artifact-contract.md 开头段原文——即 agent 写的是最终字节、仓库工具只校验不改写 | 已核原文，作为架构立场采信（实现未读） |
| LICENSE Apache-2.0 | README badge 口径 | badge 已核，文件未逐字核 |
| 「two independent in-process decoders」 | README「How it works」段 + 「Static verification」段（`decoder-disagreement` 拒收）；decoder 实现是否真独立（不同代码源/不同作者）未核 | 机制面采信，「独立性程度」标注未核 |

## 2. ① 病灶与 Atlas 对应面对照

| zerolang 做法（外部锚） | Atlas 对应面（仓内锚） | 关系 |
|---|---|---|
| **「拒收而非修复」**：artifact-contract.md 开头原文「A zerolang program that does not satisfy it is not a zerolang program, and **the evaluator must refuse it rather than repair it**」 | Atlas 走的是「FAIL 带修复指引」：`RFC-20261030-01` 给 3 校验器 7 条 FAIL 追加「修复 / 复跑」后缀（观察室挂「FAIL 修复指引试点」行）；`atlas:shared/gates.md:137` 可执行性判据本体行要求「失败时原因不得被吞」 | **对照件非冲突**：Atlas 修复指引治「红了不知道怎么修」的摩擦病（且观察行盯「hint 被误当修复证据」）；zerolang 治「校验器代产修复 ⇒ 修复本身未经校验」的信任病。Atlas 判据本体是「指路不代修」，方向一致；升室判据（hint 被当修复证据）若命中，本件作旁证 |
| **文档-产物同提交绑定**：「Any pull request that changes behavior updates `intent.md` in the same commit so the intent matches the binary at every commit and reviewers read the intent diff first」（README How it works 段） | finish 结构事实新鲜度硬前置（`RFC-20261122-05`）：没刷 spec 拒收——**收口时点**校验；Atlas 每提交粒度无绑定 | 更硬形态对照件：Atlas 是「交付门前刷齐」，zerolang 是「每提交绑定 + 评审先读 intent diff」。Atlas 采纳仓若出现「中间提交意图漂移导致评审读错方向」病案，本件作对照 |
| **「zero never parses intent.md」**：README 原文「Even when an agent drafts `intent.md`, developers review it closely, ask how the implementation and checks compare to it」——机器校验与意图评审**分面** | 判分面定案「机器主判 + 人盲评」（`atlas:docs/concepts/review.md:29` Critical 定义：断言通过而行为不存在 = 假绿 ⇒ 阻断；`atlas:shared/gates.md:137`「判据必须问能不能真的用，不得以东西在不在代替」） | **外部确认 +1**：极端形态下（机器码）「机器查的」与「人评的」彻底分离——与 Atlas「判分半边无产品」叙事（分享叙事记忆）同构 |
| **双独立解码器 fail-closed**：每个字节由同一二进制内两个独立解码器解码，「Any disagreement on instruction boundaries, lengths, opcode classes, or registers rejects the candidate with `decoder-disagreement`」（README Static verification 段） | E2E 双运行器（native/dispatch 变体，D98 词表 + 双运行器渲染分支）与四段对拍纪律（`atlas:shared/global-rules.md` §6；红=断言失败 + 逐字节还原） | 更内聚形态对照件：Atlas 双运行器是**产物级**两实现，zerolang 是**校验器内部**两实现互检；Atlas 若出现「单校验器自身 bug 恒绿」病案（可执行性判据本体行同族 #1「两侧同错 ⇒ 恒等」），本件作解法旁证 |
| **接受态不可变 + HMAC receipt + 钥匙外置**：`revisions/<digest>/` 存不可变已接受镜像；`receipt.json` 由**项目外**密钥签名（`~/.zerolang/key` / `ZEROLANG_KEY_FILE`，artifact-contract §1） | E2E 评审指纹 `scripts_hash`（D128）——`atlas:proposals/RFC-20261103-09-e2e-scripts-hash-run-artifacts.md:1` 标题「修 #31：运行产物**不再进入** `scripts_hash`」= 把 `.atlas-run/` 易变运行产物**排除**出评审指纹防假 stale；S1 证据生命周期归档；副本侧篡改复算缺口行（**已归档**：`RFC-20261205-03` install 侧漂移门 + check 侧副本复算 WARN 已承载） | **方向相反的取舍**：两侧都在回答「被验证过的到底是哪个东西」，Atlas 保**评审指纹**稳定（排除易变产物）、zerolang 保**已接受产物**不可变（锁进镜像域并签名）；**钥匙外置**是已归档行未覆盖的增量语义：副本复算防「无声手改」，钥匙外置防「项目内自签回执」——若未来出现「采纳仓在项目内伪造回执/指纹」实证，本件作对照件 |
| **syscall 白名单静态证值**：`allowed_syscalls` ≤128 canonical 名；「refuses every indirect jump, indirect call, and uncontrolled return that could reach a trusted syscall site」；syscall 号寄存器须静态证为常量（README + artifact-contract §2） | E2E 动词值域封闭（D98：合成事件直发成文、值域封闭治「旧副本陌生第三词静默吸收」） | 同构外部确认：值域封闭 + 间接面全拒（陌生第三词 ⇔ 间接跳转）——机器码层把 Atlas E2E 词表哲学推到极限 |
| **例外字节钉 + 审计**：`exceptions.json` 记录 reviewed byte-pinned verifier exceptions；`zero audit` 对例外与内联 `@unsafe` 标记对照活镜像字节审计（README Whole-project verification 段） | 保险型豁免（`atlas:skills/atlas-ablate/SKILL.md:205` §3 **两护栏**的护栏①「保险型豁免清单先行」）；豁免对账门（frontend-design 退役时拆掉的 `validate_design_exemptions` 是先例形态） | 同域对照件：例外 = 显式登记 + 字节钉 + 定期审计三件套；Atlas 豁免面现无「字节钉 + 审计」双件（豁免靠人工评审）。无病案不立项 |

**病案判断**：Atlas 仓内无「校验器自身 bug 恒绿」「回执自签改」「hint 被当修复证据」实证（FAIL 修复指引行仍在观察期；副本复算行已承载关闭）。E2E 双运行器四段对拍在案无漏检病案。G1 全部不满足，挂观察级。

## 3. ② 机制拆解（文件与行为证据）

（本节细节除注明外均出自 README 已读全文；`docs/artifact-contract.md` 仅读前 80 行〔§1 + §2 开头〕，§2 后半及更远章节未读，涉彼处按 README 口径转述。）

- **项目形态**（artifact-contract §1）：`app`（唯一真源）+ `intent.md` + `project.json`（range 表）+ `tests/public.json`（字面测试：stdin_hex/stdout/exit/limits，**无表达式无测试框架**）+ `receipt.json` + `revisions/`。「no parallel source tree, no build step」「module = named byte range inside `app`」——**产物即唯一真源，无中间构建态**。
- **fail-closed 校验栈**（README Static verification 段）：双解码器 → ISA profile allowlist（x86-64 六档 / AArch64 两档 / wasm 多档，`x18` 平台寄存器恒拒）→ CFG（可归约 + 支配树）→ 有界循环终止 → 常量跳转表 → 对齐检查（2–64B，不可证对齐即拒 `unaligned-memory-access`）→ syscall 策略（间接面全拒 + 号寄存器静态证值 + `rt_sigaction` handler 须 SIG_DFL/SIG_IGN + `rt_sigreturn` 恒拒）。**未列出的检查项 fail closed**（「The verifier fails closed on any fact it cannot check」原文）。
- **测试面**：`tests/public.json` 字面用例（输入/输出/退出码/资源限制四元组）——无框架无表达式，即「预期输出是字节级字面量」；配合 `zero fuzz`（确定性种子化 + fault 缩到最短崩溃输入 + `--source` 映回 hex 行号）。
- **轨迹差分**：`zero trace-leaf --predict`（预测寄存器轨迹 vs 实际轨迹，报第一分歧步与寄存器）+ `--break-offset`/`--watch-addr` 硬件断点（最多 4 槽，stop 报 slot/address/offset/source line）。
- **执行前强制**：`zero run-elf`「verifies the image first…an image it refuses never runs」；`--unverified` 显式逃生口但报告带 `"verified": false`——**逃生口留痕不静默**。
- **MCP 面**：`zero mcp` 把 verify/prove/test/lint/offset propose 暴露为 agent 工具——校验器作为 agent 工具面（Atlas check 门是 CLI 面，同构不同宿主协议）。
- **隔离执行**（README Isolated execution 段）：`guest-exec`（namespaces + Landlock + seccomp-bpf + W^X + guard pages + wall/CPU/RSS 限制 + ptrace 裁决）；无 guest-exec 时退内置 AArch64 模拟器，**同一 JSON 契约**。

## 4. ③ 可抄件清单（逐件给迁移形态）

| 件 | 迁移形态 | 落点 | 判 |
|---|---|---|---|
| Z1 拒收而非修复（旁证） | FAIL 修复指引观察行升室（「hint 被当成已修复证据从而跳过真实复验」实例 ≥1）时，作「指路不代修」边界的外部旁证（Atlas 判据本体 `shared/gates.md:137` 已有「不可修复即红」语义） | 决策行旁证 | 挂既有观察行升室判据 |
| Z2 同提交绑定（对照件） | 若采纳仓出现「中间提交意图漂移致评审读错」病案，对照「收口时点刷新 vs 每提交绑定」取舍（成本侧：Atlas 采纳仓高频提交下每提交刷 spec 是显著摩擦，收口门是有意取舍非欠账） | 决策行对照件 | 挂 QUEUE zerolang 行升室判据（本批已补「意图漂移」条；无独立既有观察行） |
| Z3 双解码器内嵌对拍（旁证） | 若 E2E 出现「单校验器自身 bug 恒绿」病案（判据本体行同族 #1 形态复发），对照「产物级双运行器 vs 校验器内双实现互检」 | 决策行旁证 | 挂 QUEUE zerolang 行升室判据（「生成器与运行器分歧漏检」） |
| Z4 钥匙外置防自签（对照件） | 若证据面出现「回执/指纹被项目内自签改」实证，对照「指纹复算（现行）+ 签名钥匙外置（本件）」增量 | 决策行对照件 | 挂 QUEUE zerolang 行升室判据（「回执 / 指纹自签改」） |
| Z5 例外字节钉 + 审计（对照件） | 若豁免面出现「豁免长期化无人复审」实例，对照「登记 + 字节钉 + 定期审计」三件套（Atlas 现行豁免 = 人工评审，无审计轮） | 决策行对照件 | 挂 QUEUE zerolang 行升室判据（本批已补「豁免长期化」条；无独立既有观察行） |
| Z6 逃生口留痕（语义件） | 「`--unverified` 跳过校验但报告带 `verified:false`」——显式降级必留痕的措辞纪律；Atlas 已有同构（`--force` 越过漂移门，`RFC-20261205-03` 落刀，QUEUE 归档区「副本侧篡改复算缺口」行），无新增 | 无 | 已有等价，不抄 |
| Z7 fail-closed 措辞（弹药） | 「fails closed on any fact it cannot check」= R9 抗假绿（`atlas:rings/e2e/reference.md:372`）的外部同向表述 | 叙事弹药 | 不立项 |

## 5. ④ 不抄件及理由

- **机器码产出路线本体**：Atlas 的 agent 产出物是 E2E 脚本/文档/代码改动，已有校验器面（生成器 + 校验器 + golden + 变异钉）；「压到机器码层换确定性」只在产出物本身是二进制时成立——Atlas 无此消费面。
- **SMT 证明（`--experimental=prove`）**：experimental 标记自认未稳定；Atlas 判分面已定「机器主判 + 人盲评」，引入证明面是重武器无病案。
- **内置模拟器 / guest-exec 沙箱栈**：执行环境面，Atlas E2E 执行器是宿主 Playwright（`atlas:proposals/RFC-20261103-10-execution-layer-delimitation.md` 第①块：生成留 Atlas / 执行迁出）。
- **「No build step」哲学**：Atlas 刻意保留生成器/装配面（装配版本戳 + golden 是治理面），无构建 ≠ 好状态。

## 6. ⑤ RFC 起案建议

**不起 RFC。** 七件参考点无零件有现役消费面病案。挂点分两类：Z1 挂既有 FAIL 修复指引行（QUEUE 观察室「FAIL 修复指引试点」行）；Z3/Z4 挂 QUEUE zerolang 行自身升室判据（「生成器与运行器分歧漏检」/「回执 / 指纹自签改」）；**Z2「意图漂移」与 Z5「豁免长期化」无既有观察行承载**——本批已把这两条补进 QUEUE zerolang 行的升室判据（评审 Major 2 处置），行在则信号在锚。触发任一即以本备忘为对照件起决策行，无需先行立项。

## 7. 评审记录

**轮 1（2026-12-24，tech-proposal-reviewer 一轮对抗评审）：修后通过——0 Critical / 3 Major / 8 Minor，十一条全采纳，零否决零存疑。**

- [Major] 1（必修→已修）：§2 表第 5 行 + §0 把 `RFC-20261103-09` 语义转反——实核该 RFC 标题 = 「修 #31：运行产物**不再进入** `scripts_hash`」（把 `.atlas-run/` 易变产物**排除**出指纹防假 stale），与 zerolang「锁定已接受产物进指纹域并签名」**方向相反**；原稿写成「运行产物指纹」会被读成 Atlas 已有给产物做指纹的机制。已改为方向相反的取舍对照 + 合格出处；**并同步修正 QUEUE zerolang 行同款歧义措辞**（评审要求，防歧义扩散）。
- [Major] 2（必修→已修）：§4/§6 声称「五件对照件全部挂对应既有观察行」不成立——实核 QUEUE 无「新鲜度门病案」/「豁免域」观察行承载 Z2/Z5 升室判据（zerolang 行原升室判据只覆盖 Z3/Z4 两域）。处置 = 采纳方案 a：**已在 QUEUE zerolang 行升室判据中补全两条**（「中间提交意图漂移致评审读错」/「豁免长期化无人复审」实证），§4/§6 改写为如实挂点表。
- [Major] 3（必修→已修）：§4 Z7 行号锚张冠李戴——`rings/e2e/reference.md:365` 实为 R2（持久化写刷新后复断言），R9（空转禁止/无恒真断言）在 `:372`（评审实核；错锚沿自 QUEUE「错题本」行既有引用，该行自身错）。已改 `:372`；**并回灌修正 QUEUE「错题本」行既有错锚 365→372**（顺带清偿）。
- [Minor] 4（采纳→已修）：§2 表第 7 行「§3 四护栏」护栏数错——实核 `skills/atlas-ablate/SKILL.md:205` = 「## 3. 减法判据（**两护栏**，缺一不立案）」（四护栏→两护栏为 2026-12-23 `ba5aa8d` 落刀）。已改「§3 两护栏的护栏①（保险型豁免清单先行）」。
- [Minor] 5（采纳→已修）：§4 Z6 行「HANDOFF 自足件『删除逐条确认』」是用户级仓外引用（`shared/`/`skills/` 零命中）被当 Atlas 等价物。已删该引用、只留可核的 `--force` 越门证据。
- [Minor] 6（采纳→已修）：§5「执行层双轨裁定已划界」无仓内出处。已换成实锚 `proposals/RFC-20261103-10-execution-layer-delimitation.md` 第①块。
- [Minor] 7（采纳→已修）：§3 外部细节超出取证声明范围未逐条标注。已在 §3 头部加统一声明（细节出自 README 已读全文；artifact-contract 仅前 80 行）。
- [Minor] 8（采纳→已修）：§0 七件计数与 §2 表错位。§0 已对齐 §2 表口径（两确认 + 四对照 + ① 张力件单论，⑤ 拆两面）。
- **评审确认通过项**（无意见）：判不立项结论经实核成立（`bugs.md` 零现役病案；`gates.md:137` 同族 #1 是已判已修历史先例不构成现役病案）；`docs/concepts/review.md:29`、`gates.md:137` 三处引用、三个 RFC 文件存在性、QUEUE :19/:183-184/:84、D98（`DESIGN.md:557`）、§6 四段对拍（`shared/global-rules.md` §6）、`validate_design_exemptions` 退役先例、「机器主判 + 人盲评」出处（`RFC-20261204-01:86`）全部转述准确。
- **评审未核面**：zerolang 外部锚全部未核（未克隆无法核验），只审自我标注完备性；「分享叙事记忆」为记忆型引用未核；HANDOFF 仓外（已删）。

**修后结论：判不立项成立（G1 无病案 + 无机器码消费面）；七件全挂观察级（Z2/Z5 挂点本批补进 QUEUE 行），零改动。**
