# ANALYSIS-20261130-01：EGM 设计文档盲审机制

> 来源：《EGM：Google 的 Spec 开发的新方法，离谱但有用》
> 原文：https://mp.weixin.qq.com/s/86zNHYvJvnGW26rbUBXCHw
> 官方仓库：https://github.com/google/elephant-goldfish-model
> 取证基线：官方仓库 `46933754e63c0424daa9c270d7e0734245d79560`（2026-11-30 API 实读）；Atlas `880ec394578662a52d8bee8af5340f78b50f4f58`
> 底稿：`archive/2026-11-30/wx-86zNHYvJvnGW26rbUBXCHw/work/`

## 1. 病灶与 Atlas 对应面对照

文章真正的靶点不是“缺少计划”，而是**写计划的人与审计划的人共享了同一段对话历史**：作者记得自己没写进文档的前提，评审也继承这段记忆，于是双方都能“看懂”，外部实现者却不能独立执行。

Atlas 已正面回答这一层：

- `shared/independent-review.md:25` 要求审查者先独立得出、再比对，不看生成者自评或推荐答案。
- `shared/independent-review.md:105` 明确 fresh context，不得继承生成上下文；`atlas-onegate/SKILL.md:67` 进一步要求全档提案同一冻结输入、互不可见双评。
- `shared/independent-review.md:183-187` 用输入清单和 sha256 冻结权威材料，避免审查依据漂移。

但文章露出一处 Atlas 尚未显式承载的**理解偏差证据**：EGM 的 comprehension 评审者必须先用两段话复述“这份方案提议什么”和“文档所说的现有系统如何工作”，作者再与自己的意图对照；复述本身即使没有 finding 也要保留（官方 `agents/comprehension.md:35-37,56-57`，`skills/egm-review/SKILL.md:72`）。Atlas 当前输出契约只要求总结、问题清单和优化建议（`shared/independent-review.md:35-41`），没有“审查者独立复述”这一必备产物。因此“零问题”可能只是审查者与作者共享了未写下来的假设，报告无法区分“真读懂且无问题”和“没读懂却未报”。

第二处差异是**方案段与实施段混审**：EGM 把文档拆成 `FeatureRange` 与 `DetailedRange`，早期方案明确不跑 implementation readiness（官方 `skills/egm-review/SKILL.md:55-61,69-75`）。Atlas 的不同审查实例已有分工（PRD / E2E / 设计决策 / 实现代码），但单个设计提案内部没有声明“本次只审方案，不审实施细节”的范围字段，容易在方案尚未定时用实施细节淹没方向问题。

## 2. 机制拆解（文件与行为证据）

### 2.1 可迁移：独立复述作为审查产物

- 官方 `agents/comprehension.md:35-37`：先复述；写不出复述的段落直接报 Blocker。
- 官方 `agents/comprehension.md:56-57`：固定两个标题，各 2–5 句；作者对照意图，**复述错误本身就是 finding**。
- 官方 `skills/egm-review/SKILL.md:72`：该阶段不传额外上下文，避免用代码背景掩盖文档自包含问题；无 finding 也保留复述。
- 官方 `skills/egm-review/test_scenarios.yaml:129-141`：确定性测试专门钉住“无 finding 也保留 paraphrase”。

迁移形态：仅在 Atlas 仓内完整设计文档的全档双评中，要求每位审查者先只读目标文档、在 findings 之前交独立复述，再读背景材料；作者在 REVIEW 既有 findings 中记录对照处置，不另建状态台账。这不是让模型给文档打分，而是留下一个可对照的理解偏差证据。

### 2.2 可迁移：方案范围与实施范围分审

- 官方 `skills/egm-review/SKILL.md:55-61`：先定位实施计划边界；找不到实施计划时只跑方案阶段。
- 官方 `skills/egm-review/SKILL.md:69-75`：Stage 6 只验自包含；Stage 9 才验文件、API、测试等实施就绪度。
- 官方 `agents/implementation_readiness.md:35-43`：实施审查专查“到底改哪里、怎么改、如何验证”，不替代方向审查。

迁移形态：EGM 原机制支持 `proposal | implementation | both`；Atlas v1 只迁移 `proposal`，固定不因缺实施细节判红，也不重新争论已确认产品方向。这是审查范围声明，不是新的自动门。

### 2.3 可迁移：争议必须落在审查者可见证据内

- 官方 `skills/egm-resolve/SKILL.md:58-63`：CONTEST 必须引用审查者能读到的文件/符号/文档决策；只有评审包外知识才能反驳时升级给用户。
- 官方 `skills/egm-resolve/SKILL.md:71-82`：禁止“这是故意的”式无证据反驳；不允许作者自行降严重度；理解缺口不能靠作者脑内上下文驳回。

迁移形态：Atlas 仓内全档设计提案的否决/申诉必须绑定本轮冻结输入清单中的证据；包外信息标“升级”，补证必须进入新轮次、新哈希，不得偷偷补进同一轮再把原审查结论当作未受污染。现有 fresh-context 与冻结输入规则提供底座，只需补这条处置纪律。

### 2.4 不迁移：五轮固定流水线

官方 `skills/egm-review/SKILL.md:69-75` 固定 Stage 5–9，包含 zoom-out、comprehension、critic、intermediate zoom-out、implementation readiness。它适合高风险软件规格，但 Atlas 已有分档、并行双评、增量复用和跨轮闭环（`shared/independent-review.md:110-121,246-260`）。再叠五轮会重复调用、把“审查轮数”当质量，且与 Atlas 的零口令/一次对齐门目标相反。

### 2.5 不迁移：全仓 README bootstrap 与全量 drift 扫描

- Bootstrap 为每个代码目录生成 README（文章自报 28 个），解决的是项目知识入口；Atlas 已有 structure 事实抽取、采纳开户与手写区填实（`RFC-20261129-02`），不应再生成一层可能过时的平行文档。
- Drift report 的官方实现是逐个文档读代码、列差异（`skills/egm-drift-report/SKILL.md:21-67`），没有机器判据、测试或置信度；其“抓到 7 个 bug”是文章自报案例，未独立复核。Atlas 已有实现代码独立审查、事实快照漂移检测与按域写回，不需要复制一个提示词扫描器。

## 3. 可抄件清单

| 可抄件 | 迁移形态 | 落点 | 预期收益 |
|---|---|---|---|
| 独立复述 | 审查者先只读目标文档，交“方案是什么 / 文档所说现状是什么”，再读背景材料；无问题也保留；作者对照意图 | `proposals/KICKOFF-requirement-protocol.md` §4 + `proposals/TEMPLATE.md` 指针 | 让“没读懂却给 PASS”留下可见证据 |
| 方案范围与实施范围分审 | v1 固定 `proposal`，明确不因缺实施细节判红；实施就绪度仍归既有实施审查 | 同上，仓内全档设计提案专属 | 避免方向未定就被实施细节带偏 |
| 可见证据边界 | 反驳审查意见只能引用本轮冻结输入清单内的证据；包外知识升级；补证必须新轮次新哈希 | 同上，轮次限定 | 防止作者用隐藏上下文压掉有效 finding |

> 首轮双评后的范围收窄：以上三项仅用于 **Atlas 仓内、完整设计文档、全档双评**；不改 shared 契约、装配 skill、采纳者设计审查或报告 schema。

## 4. 不抄件清单及理由

1. **五轮固定评审**：与 Atlas 分档、双评、增量复用和成本约束重复；不抄。
2. **所有文档都 bootstrap 成 README**：制造第二份易漂移知识；Atlas 已有对应资产与新鲜度门；不抄。
3. **全仓 drift 提示词扫描**：官方只有顺序读文件与报告，无语义判据、无基准；文章案例未独立复核；不抄。
4. **一次性问一个问题、每节都批准**：与 Atlas「一次对齐门、三类才问人」明确冲突；不抄。
5. **自动接受修复**：EGM 支持 auto accept，但 Atlas 高风险设计决策必须人工签字（`shared/independent-review.md:155-157`）；不抄。
6. **把多视角当成质量证明**：官方 `test_scenarios.yaml` 主要钉提示词行为与关键词，不是设计质量基准；只借产物形状，不借“多 agent 更可靠”的未证结论。

## 5. RFC 起案建议

**建议立小 RFC：Atlas 仓内设计提案的独立复述审查（proposal-blind-comprehension）。**

- 改动面：`proposals/KICKOFF-requirement-protocol.md` §4（唯一正本）、`proposals/TEMPLATE.md`（评审留痕指针）、对应一致性测试。
- 不改：`shared/independent-review.md`、装配 skill、`review.json` schema、校验器、门册、PRD/E2E/实现审查实例、采纳者行为。
- 不新增 FAIL：这是仓内评审软产物；缺复述在 REVIEW 记流程优化建议，语义对错仍由审查者与维护者判断。
- 前置问题：无。需要维护者拍板的唯一真取舍是——是否接受“仓内全档设计提案多一段固定复述”的阅读成本。
- 首轮双评处置：收窄到完整设计文档 + 全档双评 + proposal；先只读文档复述再读背景；并入既有 findings；按轮次补证。详见 RFC §6 与 REVIEW-20261130-01。

### 事实核错与证据限制

- 原文正文完整读取；微信 WebFetch 通道返回验证页，curl HTML 通道成功。页面同时出现 `meta author=老丁888` 与昵称“钉子之家”，按“页面元数据作者 / 公众号昵称”分别记录，不强行合并。
- 官方仓库当前为 Apache-2.0，README 明示“不是受支持的 Google 官方产品”（`repo/README.md:158-160`）；可引用机制，不应宣传为 Google 官方成熟方法论。
- 文章所述“常规评审漏掉真 bug”“28 个 README”“7 条 drift”均为案例自报，未独立复核，不作为立项定量依据。
- 官方 star 数仅记录 API 快照（24,079），不代表质量；无独立 benchmark。仓库测试主要是提示词/适配器确定性测试，不能证明设计审查更准确。
- 官方仓库与文章今日版本已对照：技能 8 个、插件安装、`/egm-resolve` 与 `egm-review-loop` 均已存在；文章正文后的 2026-11-30 补注与仓库一致。
