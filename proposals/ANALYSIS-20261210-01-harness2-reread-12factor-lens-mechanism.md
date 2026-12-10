# ANALYSIS-20261210-01：harness² 带镜重读——12-Factor「确定性骨架 + 关键节点嵌 LLM」镜片下的机制备忘

- **状态**：已双评（2026-12-10，A / B 两路三轮，第三轮均通过；事实陈述已按评审意见更正）·
  配套提案 `RFC-20261210-02` **已双评·待拍板**
- **来源**：2026-12-10 用户直送（「这个 github 一定要重新好好的看一看」+ HumanLayer《12-Factor Agents》转述段）。
  实物 = [google-research/harness2](https://github.com/google-research/harness2) 主干
  `6868817518876de8fd170c6a8354daca273b6191`（提交于 2026-11-02）。
- **与 2026-11-03 的关系**：同一快照（主干自 11-02 未再推送）。当时两份 RFC 各借它一条语义并落刀——
  `RFC-20261103-02`（证据载体与判分载体必须可区分）、`RFC-20261103-03`（常驻面不得静默膨胀），
  两份都明示「不引入其递归框架 / 自动改写机制」。本次**不是重评那两条结论**，是换镜片重读 + 对账。
- **镜片（原文核对）**：12-Factor Agents README 写的是「多数产品其实就是确定性代码，只在恰当的点撒一点
  LLM 步骤」（`README.md:43`）与「抓框架快跑 → 到 70-80% 质量线 → 发现 80% 对面向客户的功能不够 →
  过 80% 得反过来拆框架、提示词、流程」（`README.md:157-161`）。70-80% 是作者凭聊过的百余位构建者做的
  经验断言，不是测量数据，引用时别当硬数字。
- **许可证**：主体 Apache-2.0（根 `LICENSE` 的 git blob 哈希 = 标准 Apache-2.0 全文那个固定哈希）。
  **`third_party/` 含非宽松件**：WorkBuddy 基准的适配代码与数据是腾讯自定义许可，明文
  「不得在欧盟境内使用」且写明冲突时该条优先（`third_party/wb_runner/LICENSE:3,13-16`）。
  ⇒ 本备忘全部「只借语义、零逐句复制」，`third_party/` 一律不碰。
- **取证**：123 个文件按 git blob sha1 逐一核过；底稿 = `archive/2026-12-10/harness2-reread/work/`。
  读法 = 三路分读（控制环 / 上下文与提示词 / 判分·执行底座·出处）+ 本会话对引用行逐一回原文抽核；
  行号后标「〔路读〕」的来自分读子代理、本会话未逐行回核，其余均已回核。
- **未核面（如实）**：`benchmarks/{lab,workbuddy}.py` 与 `third_party/` 运行器只读了被引用片段；
  `core/prompts.py` 的 TTS 变体提示词（:410-820）未逐段读；仓内自报数字（27.7k star、收益 11.5 / 4.5 / 11.8、
  判官约 9% 调用吐出不可解析判词）均**未独立复核，勿直引**；harness² 的宿主行为口径（如「skill 自述坏了被
  静默丢弃」）只在它钉版的 OpenCode / Codex 上成立，未在 ZCode / Claude Code 复测；harness² 代码一行未运行。

## 0. 一句话结论

**判引，但范围很窄。** harness² 的骨架确实就是 12-Factor 说的那种形状：一条确定性流水线，LLM 只在四个
节点出场（提改法 / 合成 / 盲选 / 反思），其余全是代码。而 Atlas 在这一点上**已经同形且更严**——Atlas 自己的
代码里零 LLM 调用、判分靠确定性门、退役由维护者拍板。所以：

- harness² 的**递归自改进主体不抄**——正撞在案两条：「不建分类器（RFC-20261101-04 永不做 LLM 分类）」
  （`skills/atlas-ablate/SKILL.md:228`）、「退役执行一律维护者拍板」（同文件 `:38`）。
- **可抄的只有三个小件**：盲评出包工具、判词格式与不一致处置、skill 描述非空钉——建议起一份轻量 RFC
  （前两件绑拍、第三件单拍）。
- harness² 另有五处「松」，恰好是 Atlas 存量病族「门看着绿、东西用不了」的外部同形，反证了 Atlas 现有设计，
  不抄、留作对照（§② 末表）。

## 1. 核错表（先核错再抽取）

| 外部口径 | 核验结果 | 处置 |
|---|---|---|
| 12-Factor 转述段（用户引文） | 对得上原文：`README.md:41`（「多数人在自己攒栈，生产级面向客户的 agent 里框架不多」）、`:43`、`:157-161`。70-80% 是经验断言 | 可引，注明非测量数据 |
| README:123-126「判分与报告必须与改进跑用同一 benchmark / executor / subset / k / mode / seed」 | **代码只做到一部分**：改进跑拒绝 14 个身份字段任一不同（`cli/run_sweep.py:209-235`〔路读〕）；判分命令只拒「判官型号变了」（`cli/judge.py:178-179`）；报告命令不核任何身份（`cli/report.py:81-90`） | 标「README 强于代码」，不作立论依据 |
| README:31-33「harnessing 级递归更新一个 persistent improvement harness」 | 经验库根目录按「跑 + 模式」分，每次 sweep 各域从空开始（`core/library.py:22-23`〔路读〕）；「持续」只在一轮 sweep 之内 | 同上 |
| `core/prompts.py:19`「No prompt here names a rubric, a score or a judge」 | 字面不成立——`:41` 就写着「There is no rubric, grading criteria, answer key, reference solution or score」。本意是「不点名那份具体评分标准」 | 不影响隔离结论 |
| 「判分对改进者不可见」 | **结构性隔离成立**：只给文件名不给内容的 `names` 模式（`core/context.py:351-375`）、答案钥匙路径跑前绊线（`:399-416`）、判官密钥从执行器与改进器环境擦除（`config.py:193-217`）。**但网络不限**：文档自曝一次 Codex 试跑没受指示自行下载了该任务的评分标准（`docs/EXPERIMENTS.md:96-100`）；判官用的 ADC 凭据刻意留在执行器环境（`tests/test_subprocess_env.py:90`） | 隔离的真实边界 = 「自家目录管得住，执行器自己上网拿答案管不住」 |
| 11-03 `RFC-20261103-03:8` 所引「常驻面超限必须降级、不得静默膨胀」 | 引用行（`core/tree.py:192-213`、`:336-359`）在当前快照逐行仍成立。精确口径：代码层是「超限即拒」（`:350-354`）+「加触发行会超限就跳过」（`:208-209`）；「降级」靠提示层（`core/prompts.py:145-146`「If you add always-on text, cut something else to pay for it」）；唯一的自动改写 `autotrigger` 是扩写方向 | Atlas 的转述，无证伪；不改旧 RFC |
| 收益数字 11.5 / 4.5 / 11.8 | README 与 arXiv 摘要（2610.14224，2026-10-09）逐项一致 | 作者自报，未独立复核 |
| `RFC-20261103-02:40` 所引事故原文（`core/context.py:351-361`） | 逐字命中，行号未漂 | 对账通过 |

## 2. ① 病灶与 Atlas 对应面对照

### 2.1 Atlas 侧三处真缺口（本次可抄件的落点）

**病灶 A · 臂盲判定已是消融主判，但盲化全靠操作者手工。**
- 协议是硬要求：「B 臂对实现者盲化，做不到则显式记混淆」（`research/2026-11-21-ablation-outcome-campaign-runbook.md:103`）、
  「主判 = 臂盲独立判据 + 返工计数」（`:109`）、「判分者不知哪臂全量」（`:119`）；v3.1 起层 3 主判就是它
  （`skills/atlas-ablate/SKILL.md:93-94`）。
- 实跑是手定的：12-08 层 3 报告的揭盲映射三个任务**全是 P=全量臂 / Q=摘除臂**
  （`research/2026-12-08-layer3-ab-report.md:68-70`）——标签有固定规律，不是随机的；盲评包手工组装，
  首轮漏了未跟踪文件、补包后换判者复判（同文件 `:41`）。
- 仓内零实现：`scripts/ablation.py`、`scripts/ablate_all.py` 无任何盲化 / 洗牌逻辑；三臂 campaign 只把
  「盲化标签」列为**声明式能力**并登记映射摘要（`scripts/recall_campaign.py:56,183`），实现责任写在宿主侧
  adapter（`proposals/RFC-20261127-03:261,282`）。
- 为什么现在要紧：v3.1 把「臂盲 AC 判定」提成了门退役的**主判**，主判仪器的盲化还停在「操作者细心」。

**病灶 B · LLM 判官的判词稳定性没有成文规则。**
- Atlas 的盲评现在是 fresh-context AI 而非人，报告自记「结论按 AI 辅助证据降级」
  （`research/2026-12-08-layer3-ab-report.md:34`）。runbook 有「差异落在噪声带 ⇒ 只许写 indistinguishable」
  与 `不可判` 值（runbook `:109-110`），但**没说判词自相矛盾怎么办**。
- harness² 给上游判官打的补丁：一份回复里出现互相矛盾的结构化判词块 ⇒ 重试；重试后一致就正常写分，
  重试耗尽仍矛盾才抛「Ambiguous judge response」、不写分（`tests/test_lab_judge_patch.py:166-177`）。
  它核对的是机械特征，不是自由文本的前后矛盾。其补丁注释自报 LLM 判官约 9% 的调用吐出不可解析判词
  （`third_party/patches/harvey-labs-judge-vertex-anthropic.diff:49-55`，自报数未复核）。

**病灶 C · 装配到平台 skill 目录的「描述为空」没有钉。**
- Atlas 把每个 `skills/atlas-*/` 整目录装进 `.agents/skills`、`.claude/skills`、`.codex/skills`
  （`install.py:456-458`）。名字与目录名不符在**装配时**已被 `install.py:966-969` 报错拦下；
  **描述为空没有任何检查**，`tests/` 全量检索也无同类钉。九个 skill 目前全部合规
  （`name` = 目录名、`description` 非空，本会话逐个量过）。
- harness² 的校验器报错文案写明：缺 `description:` 时 skill 会在加载时**被静默丢弃**
  （`core/tree.py:272-276`）；名字与目录名不符时分两种——OpenCode 底座是 `must_match`，同样静默丢弃
  （`core/tree.py:277-284`、`substrate/opencode.py:53`）；Codex 底座是 `overrides_dir`，以自述里的名字
  覆盖目录名，点名目录名的触发行随之失效（`substrate/codex.py:48`、`core/tree.py:285-291`）。
  这正是 Atlas 存量病族「判据可被形态满足、门看着绿东西用不了」的同形。

### 2.2 顺带实测（不构成决定，只留数）

- **常驻面没有病。** Atlas 真正常驻的只有九个 skill 的 `description`（合计 2,741 字符）加指针块
  `patches/project-wiring/agent-pointer.md`（1,298 字符 / 23 行），共约 4.0K 字符；harness² 自己的常驻上限是
  OpenCode 24,000 / Codex 8,000 字符（`substrate/opencode.py:50`、`substrate/codex.py:42`）。Atlas 的预算钉挂在
  按需正文上（skill 正文 ≤20,000、门册 E2E 行 ≤1,600、结构事实 ≤9,500），常驻面无钉但也无病，不预立。
- **门册长行 37 天翻倍。** `shared/gates.md` 登记行从 52 行 / 55,604 字符（`RFC-20261103-03:22-26` 基线）
  涨到 85 行 / 86,738 字符（HEAD `8c284e6` 口径）；超 1,200 字符的行从 13 行涨到 28 行；最长行
  `validators/validate_e2e_index.py` 4,805 字符（E2E 真跑行被钉在 1,600 以内，膨胀挪到了别的行）。
  11-03 设计稿已否过「字符快照 + 只降不升棘轮」（`RFC-20261103-03:9`），门册是按需查阅面而非常驻面，
  ⇒ 不借此重开；作为观察项挂 QUEUE 观察室（观察，不是后置）：升室 = 长行继续翻倍或单行超 6,000 字符
  ⇒ 议是否给登记行加全局预算。

### 2.3 Atlas 已有等价面（防误判「全新」）

- **确定性骨架 + LLM 只在评审节点**：`scripts/`、`_support/`、`validators/`、`bin/`、`install.py` 内零 LLM API
  调用（全量检索）；`cmd_run` 明写「Atlas 不写业务实现」（`scripts/atlas_workflow.py:1141-1146`），评审是
  外呼评审 CLI 或产出评审请求后退出。Atlas 比 harness² 更「纯」——harness² 还有四个 LLM 节点。
- **判分与改进分离**：`shared/global-rules.md:154-159` §17 是纪律面，升格条件已写明（出现第一个改进类消费者
  ⇒ 白名单升机器门）。当前无消费者 ⇒ 本次**明确不做**（§17 升格条件原文不改；条件触发时 harness² 的
  `names` 模式 + 绊线是现成参照形态）。
- **退化不得冒充成功**：SKIP / N/A 既非过也非 fail、pending review 退出 2 不算过、严格门零 ok 行判
  inconclusive——与 harness²「松散五处」方向相反，是对的。
- **证据面白名单**：`_support/evidence_archive.py:125-132` 封闭集合，`results.json` / `.last-run.json` 一律不认。
- **落盘副本完整性**：`.atlas/MANIFEST.json` + copy_drift（但只对源包重算摘要；QUEUE「副本侧篡改复算缺口」行在案）。

## 3. ② 机制拆解（文件与行为证据）

### 3.1 确定性骨架（12-Factor 镜片下的「主体是软件」）

| 机制 | 落点 | 行为 |
|---|---|---|
| 证据即文件、提示只是短指针 | `core/context.py:15-27` | 改进器的全部证据落成目录树，不截断塞提示词 |
| 提案先校验后试跑 | `core/tree.py:336-359`、`:270-297` | 可编辑面白名单、常驻字符上限、脚本可编译、hooks schema、引用的脚本必须在包内、skill 自述、每个 skill 必须在常驻文本里被点名；不过 ⇒ 整份作废，错误原文回喂重试一次（`core/recursion.py:36,186-208`） |
| 试跑记账恒等式 | `core/ledger.py:26-33,89-113` | 必须恰为 R=4k 次试跑、P=3k 次改进会话、标签不重复；**重复先于计数检查**（重复标签能让计数「凑对」） |
| 复用标记 | `core/runmark.py:99-122,138-160` | `.adapt_complete` 原子写，带 harness 指纹与输入指纹，不符即拒绝复用 |
| 经验库时序隔离 | `core/schedule.py:766-769`、`core/library.py:101-104,116-123` | 只保留当前任务之前的条目；写入前查判分痕迹；三字段齐才入库 |
| 选择池构造 | `core/selection.py:71-76` | 匿名编号 = 规范排序后按种子洗牌，重跑稳定；判者只见产物 |
| 环境擦洗 | `config.py:193-217` | 21 个密钥变量从子进程环境擦除 |
| 失败即未判 | `core/judge.py:15-19`、`core/spec.py:247-250` | 判官失败 = None，不计零分、不进分母、不缓存；但「交付为空」是真零分（`benchmarks/jobbench.py:1053-1054`） |
| 出处核验 | `scripts/check_provenance.py:23-38`、`preflight.py:58-76,147-160` | 逐件核落盘资产 sha256；checkout 必须等于钉版；预检不过即拒「Setup incomplete; nothing has run yet」 |

### 3.2 LLM 四节点（全部经同一入口、以子进程 agent 方式运行）

| 节点 | 干什么 | 输出形态 | 外围护栏 |
|---|---|---|---|
| 编辑（通用 / 领域两种角色） | 直接改 `context/harness/` 下的文件 | 「你在盘上的改动就是提案」+ 一段 notes | 落盘后回读校验，不过整份作废 |
| 合成 | 合并、采纳或保基线 | 改盘 + notes 行 | 只校验面与形；**不校验终稿确实派生自候选** |
| 盲选 | 在匿名产物里挑一份 | `choice` 代码块 | 编号必须在池内；缺块或越界 ⇒ 回退并记 `ok=False`、永不送判（`core/selection.py:237-252,335-350`） |
| 反思 | 给每条改动记一行判定 + 至多一条经验 | `helped / hurt / no observed effect / confounded` + cue / lesson / evidence / confidence，或 `NO_ENTRY` | 三字段齐才入库（`core/library.py:120-121`）；失败静默 |

盲选的提示词是本次最值得看的一句：「You are choosing between ARTIFACTS. You are not told how any of them was
produced and you cannot see the runs that made them」（`core/prompts.py:1061-1063`）——判者只拿产物、不拿过程，
标签经种子洗牌、与臂序无关。

### 3.3 松散五处（不抄，反证 Atlas 现有设计）

| # | 松在哪 | 证据 | Atlas 的对应做法 |
|---|---|---|---|
| 1 | 提案两次被拒 ⇒ 退回基线，任务仍记 `ok` | `core/recursion.py:72-78,252-262`；`tests/test_proposer_failures.py:174-189` 把这一行为钉成了测试 | 失败双轨记账，charged 才扣预算、门红不消（RFC-20261122-07） |
| 2 | 合成器产物无出处校验 | 〔路读〕`core/recursion.py:220-240` 只抽取 notes、不解析 | 评审输入 sha256 冻结、复算指纹（`shared/independent-review.md:183-187`） |
| 3 | 反思失败静默，无经验条目但任务「成功」 | 〔路读〕`core/selection.py:483-501` | 写回门 + 出声提示 |
| 4 | 旧复用标记无输入指纹 ⇒ 永不失效 | `core/runmark.py:142-144,156-159`（作者自注「改写在飞任务的 identity 是比这个检查更大的决定」） | `case_review_state` 对无运行指纹的记录 fail-closed（`scripts/e2e_console.py:620-622`〔路读〕） |
| 5 | 报告 / 判分命令身份核验弱于 README | 见 §1 核错表 | 「断言无证 = 失职」纪律 |

## 4. ③ 可抄件清单（逐件给迁移形态）

| # | 抄什么 | 外部锚 | Atlas 迁移形态 | 车道 |
|---|---|---|---|---|
| 1 | **盲评出包工具** | `core/selection.py:71-76`（规范排序 + 随机数洗牌，同一随机数重跑稳定）；`:300-305`（判者根目录只有任务、素材、候选） | 新增 `scripts/blind_arms.py`：`order` 按随机数给臂的执行顺序；`pack` 出包——文件由 git 枚举（相对**各臂自己**基线的改动 + 未跟踪文件，操作者挑不了）、两臂基线在 `.atlas/` 外不同即拒、装配体永不入包且逐路径留痕、一次性随机串只存映射文件、映射住包外的项目外留证目录、修改时间归零、臂名与来源目录名的路径/内容绊线且**无带病放行开关**（唯一出路 = 带理由的 `--exclude`，清单进报告） | 慢车道（单测 + 四枚变异钉） |
| 2 | **判词格式与不一致处置** | `tests/test_lab_judge_patch.py:166-177` | rubric v1（v0 保留）：判词固定格式（方向行 + 五维真假 + 总判定四值 + 理由）；`blind_arms.py check` 先规整格式再按 rubric v0 已有的合取表机械核对，四态处置（`ok` / `malformed` 重问不计矛盾 / `inconsistent` 重判后记 `不可判（判词矛盾）` / `unjudgeable`）；多判者统一方向后相反记 `不可判（判者矛盾）`；触发次数进报告。**前提 = 小件 1 已落** | 不属两条车道的 `research/` 文本 + skill 一行（快车道，须同步措辞钉） |
| 3 | **skill 描述非空钉** | `core/tree.py:272-276` | 新增纯测试：逐个 `skills/atlas-*/SKILL.md` 断言 `description` 非空（支持折叠写法）∧ `name` = 目录名（源仓侧提前一步；装配侧 `install.py:966-969` 已有同校验） | 纯测试改动 |
| 4 | 落盘副本核验（只作参照，不改代码） | `scripts/check_provenance.py:23-38`、`preflight.py:58-76` | 并注到既有观察行「副本侧篡改复算缺口」——外部先例是**核落盘的那一份**，不是核源 | 无改动 |

## 5. ④ 不抄件清单及理由

| 不抄什么 | 理由（带在案出处） |
|---|---|
| 递归自改进主体（LLM 提改法 → LLM 合成 → 自动采纳） | 撞 `skills/atlas-ablate/SKILL.md:228`（永不做 LLM 分类）与 `:38`（退役一律维护者拍板）；11-03 已明示不引入其递归框架，本次无新证据翻案。且 harness² 是「无标准答案时怎么选」，Atlas 的判分面本来就是确定性门 + 变异钉——判分形态不同构 |
| LLM 盲选当判官 | 同上；Atlas 的「生成自己验收自己」问题已定案走「路由形确定性门 + 真跑成唯一隔离墙」 |
| 常驻字符硬上限 + `autotrigger` 自动改写 | Atlas 常驻面实测 ≈4.0K 字符无病（§2.2）；自动改写 11-03 已否，且与指针块手写面冲突 |
| 驱动外部 agent CLI 的执行底座、沙箱围栏、超时击杀 | Atlas 宿主无关、不驱动子进程，无消费面 |
| 第三方钉版与补丁管理 | Atlas 装配器零下载，无消费面 |
| 经验库（cue / lesson / evidence 写门） | Atlas 当前没有盲评改进器这个消费者；错题本已判不立项（`ANALYSIS-20261129-02`）。另：其经验库按域无上界累积，是反面教材 |
| `names` 模式 + 七标记绊线 + 答案钥匙路径声明 | 明确不做：§17 升格条件未触发（无改进类消费者）；§17 条件原文不改 |
| `third_party/` 全部内容 | 含地域限制的非宽松许可（见文首许可证条） |
| 观察截断下限（低于 10,000 字符「会捏造缺陷」，`core/spec.py:163-167`） | Atlas 失败留证是全量 trace + 截图，无截断点，无消费面 |

## 6. ⑤ RFC 起案建议

- **建议**：起一份轻量 RFC（`RFC-20261210-02`），装 §4 的 1 / 2 / 3 三小件——**1 与 2 绑拍、3 单拍**
  （第一轮双评抓出：2 的规则要靠 1 的脚本才能机械执行）；第 4 件走 QUEUE 并注，不进 RFC。
- **改动面预估**：新脚本约 200 行 + 单测约 250 行 + 四枚变异钉；rubric v1 一份（v0 保留）；runbook 四处与
  skill 一行（skill 改动须同步其措辞钉 `tests/test_skill_atlas_ablate.py`）；描述非空钉一个测试文件。
  零新门、零契约字段。
- **D156 口径**：慢车道原文强制留出验证（`duty-review/README.md:51`）；本件是新增仪器、无可行留出集 ⇒
  按 `duty-review/README.md:35`「单案修复（无留出集）」口径走（独立评审确认 + QUEUE 观察室行 + 残留风险
  写进 RFC，不宣称闭族）。**请维护者拍板时一并确认**，作者不自行宣布豁免。
- **如实声明的治不了的**：工具只治「标签有规律、出包靠手、判词矛盾没人管」；**治不了**产物内容本身透露
  哪臂是摘除臂，治不了摘除臂对干活的 agent 可辨认（它能看见门缺失 / SKIP，runbook `:103` 已知），
  也治不了有 shell 的判者遍历到映射文件。
- **第一轮双评已定的前置问题**（两路意见全采纳）：洗牌随机串 = 一次性随机值，只存映射文件
  （防从公开的 run 目录名反推映射）；映射文件 = `--mapping` 必填且不得在包内或同父目录，建议落项目外
  留证目录；不强制多名判者；三臂 campaign 的宿主 adapter 不动，本脚本只服务 D207 层 3 的手工盲评包；
  `blind_arms.py` 进 `scripts/pkg_digest.py` 的非装配脚本清单（不下发采纳仓）。
- **不做的替代方案**：不立 RFC，只留观察行。代价是主判仪器的盲化继续停在纪律面。
