# RFC-20261214-02 · 多仓接入（#86）：定义源首填不转红 + 玩法说明 + 适配器错报

- **状态**：草案 v4（两路独立评审后修订；评审记录见 §7）——待维护者拍板，未落刀
- **来源**：issue #86。它的缺陷 1–4 与附一、附二同 #85 逐字相同，新增的是附三「多仓协作清晰度六条」
- **前置事实**：#85 的修复 `6e0f1a4` 已随 v0.5.0-beta.7 发版（2026-12-14）。本提案在 `f623534` 上逐条实跑复现，**只处理 #85 没修干净的残余和 #86 新增的件**，不重做已修部分
- **日期**：2026-12-14 · **owner**：维护者
- **车道**：慢车道（`_support/`、`validators/`、`adapters/`、`bin/`、`shared/`、`rings/`）+ 快车道（`docs/`、`README.md`）
- **需人工确认（`shared/global-rules.md` §7）**：改 `shared/solution.md`、`shared/stack-profile.md`、`shared/gates.md`、`rings/structure/reference.md` ⇒ 评审通过后由维护者拍板才落刀；`shared/*.md` 与 `rings/*/reference.md` 属永远人工路径

## 一页摘要

- **病**：#86 报的东西，大部分 #85 已修；剩下四类——①工具自己写的占位文件在两种路径下仍让门转红，另有三处报错不对题；②**多仓链路的最后一步在真实入口下直接崩**（`task create --apply` 报 `ModuleNotFoundError`，自 v0.4.0-beta.8 起）；③多仓怎么玩没人告诉人和 agent；④两个适配器对 Go 代码产出错的事实（接口路径、数据表）。
- **方**：占位文件填掉之前一律 WARN、填过之后完整校验；入口修好并补子进程级测试；合成不出 / 认不出的不产出、要出声；在 adopt 完、check 时、发需求卡住时三个时点把玩法说清。
- **量**：九项（R1–R9），分三批落刀；测试基线已立（相关 7 个测试文件 442 passed / 3 skipped）。
- **评审**：两路独立评审已拿到（A「不通过（修后通过）」5 必修 / B「修后通过」9 必修），14 条必修全部已复核并并入本版。
- **要你定的**：§5 末尾 A–G 七条，其中 **B、D、E 三项两路评审与作者推荐相反**，属真取舍。

## §0 先把词说清

- **solution / 父仓 / 成员仓**：多个独立 Git 仓协作时，放在上层、只做整合的那个仓叫父仓（solution 根）；各业务仓叫成员仓。
- **federated**：当前唯一支持的多仓形态——每个成员仓自己持有 Atlas 资产（PRD / 结构事实 / E2E），父仓不代持。
- **定义源**：`<资产根>/prd/solution-prd.md`，父仓唯一的跨仓需求 PRD；清单里的 `requirements[].acs` 只认它的 AC。
- **全局 PRD**：`<资产根>/prd/prd.md`，产品级需求文档。
- **骨架**：工具开户时自动写出的占位文件，里面带 `[必填：…]`。骨架 = 「还没写」，不是「写坏了」。
- **首锁**：`atlas solution adopt/init` 自动写出的第一版 `atlas.solution.lock.json`。成员仓没提交或不在分支上时不写。
- **装配 ≠ 开户**：`atlas init` 只装线束；开户的标志是 `<资产根>/prd/prd.md` 与 `.atlas/spec/structure/_meta.json` 都产出。开户不是一条 CLI 命令，是在仓里对 Agent 说「接入 Atlas 工作流」（存量项目 `/atlas-apply adopt`，全新项目走三环全量构建）。口径出处：`docs/guide/legacy-adoption.md` 第 2 步、`extensions/pi.ts` 的 `Onboarding` 三态。
- **交尾**：一条命令成功后打印的「下一步做什么」提示。单仓 `atlas init` 已有一段（「首次开户（二选一）… 下一步…」）。
- **路由组**：Go HTTP 框架里给一批接口挂公共前缀的写法——先建一个组 `g := r.Group("/api/v1")`，再在组上注册 `g.GET("/users")`，真实路径是 `/api/v1/users`。
- **接线前置**：把适配器抽到的代码事实接进结构事实表之前，必须先验「产出非空且逐条自洽」的那道检查（`rings/structure/reference.md` §6.2）。
- **路径约定**：下文写 `.atlas/templates/…` 的都是采纳仓里的装配路径；写 `adapters/…`、`_support/…` 的都是 Atlas 源包路径。

## §1 治什么病

### 1.1 #86 逐条对账（当前 main 实跑）

| #86 条目 | `f623534` 实测 | 处置 |
|---|---|---|
| 缺陷 1 ① 骨架让 PRD 门红 | **已修**：adopt 后 `validate_prd` 报 WARN「仍是开户骨架」，`atlas check --fast` 退出码 0 | — |
| 缺陷 1 ② 删骨架 → `prd_date_missing` | **残余**：文件不存在时报成「front matter 缺 date」，脏检查还让人「先提交」一个已删文件 | R4 |
| 缺陷 1 ③ 首填要评审号 | **已修**：首填 `lock --update` 免 `--anchor-review`。**但首填同一刻 PRD 门转红** | R1、R2 |
| 缺陷 1（无首锁路径） | **残余**：成员仓无提交 ⇒ 不出首锁 ⇒ 骨架按普通 PRD 校验 ⇒ #86 原文那串红原样出现 | R3 |
| 缺陷 2 嵌套 children 假绿 | **已修**：内联 children 展开、缺口逐文件进 `route_coverage.skipped[]`、`skipped` 非空不得接线 | — |
| 缺陷 3 引导缺口 | 文案**已修**；玩法说明**无载体**：adopt 交尾零引导、成员就绪 = 文件存在 | R6 |
| 缺陷 4 版本化 Python | **已修**：`python3.15…python3.10` + 报错文案。**残余**：主 CLI 不认 `ATLAS_PYTHON` | R5 |
| 附一 建议 1 routes children | **已修**（同缺陷 2） | — |
| 附一 建议 2 api 路由组前缀 | **错报**：路由组前缀不合成，不同端点被抽成同一条；无覆盖结构 | R7 |
| 附一 建议 3 models GORM | `TableName()` 识别**已有**；proto 生成件与只带 `json` tag 的 DTO 被当成表 | R8 |
| 附二 迁移路线 | 采纳方自己的迁移建议，不是上游缺陷 | 明确不做上游工具；玩法页写明「父仓统持是合法过渡态」 |
| 附三 1、2、4、5、6 | **仍在**。探路实跑：走第一条跨仓需求要手工备齐五样（见 §2.3 R6c），adopt 不生成也不提示；且这条链的最后一步 `task create --apply` 直接崩（R9） | R6、R9 |
| 附三 3（跨仓域建模 / 跨成员撞号） | 契约是单定义源，本版不改 | 观察室 5 |

### 1.2 残余清单与取证

**R1 · 域级 PRD 首次填写后，PRD 门转红**

按 README 场景 E 填完 `solution-prd.md` 并提交后：

```text
FAIL validate_prd  [FAIL] 参数4 追溯完整 —— 缺必填章节：一/二/三/四/六/七/八/九/十/十一（形态=首建 覆盖度=全量）；
                                  域清单↔域级文件不一致：清单多=[] 磁盘多=['solution']
当前阶段: 治理运行态（1 项门禁未通过）      exit=1
```

原因：`validators/validate_prd.py:441-450` 的豁免入口是 `pending_prd_skeleton()`，它返回的第二个值「全局也是骨架」**只在域级骨架原样时才为真**。域级一填，全局骨架的豁免跟着没了；而工具写的全局骨架只有 §五 一节。WARN 文案说的是「同步全局 §五 与追溯总表」，门实际要的是写全十一章——说的和要的不是一回事。

这个绑定是不是有意为之，查不到决策记录：契约 `shared/solution.md` §4 只写了「配套全局骨架仅免缺章节检查」。两种读法对应两种修法，见 §2.3 R1 与拍板项 B。

**R2 · 工具自己写的 §五 行，校验器不认**

`DOMAIN_SLUG`（`validators/validate_prd.py:158`）只认反引号包裹的 slug，骨架写的是裸的 `| solution |`。实跑核对：现行骨架 §五 被识别出的域是 `[]`，域列改成 `` `solution` `` 之后是 `['solution']`。所以上条里的「磁盘多=['solution']」在骨架自己身上就成立。

**R3 · 没出首锁时，骨架不被认作骨架**

成员仓有目录但没提交 ⇒ `init_solution` 不写首锁 ⇒ `pending_prd_skeleton()` 读不到锁直接返回否 ⇒ `validate_prd` 输出与 #86 缺陷 1 ① 逐字相同的红（参数2 二十余处占位符 + 参数4）。CLI 其实提示了「未生成首锁」，但门上的红不提这件事。

**R4 · 定义源被删时报错码错位**

```text
# 未提交删除：
[FAIL] 定义源工作树不干净（D product/prd/solution-prd.md）；先提交 product/prd/solution-prd.md 再执行 atlas solution lock --update
# 提交删除之后：
[FAIL] prd_date_missing: product/prd/solution-prd.md 的 front matter 缺 date（YYYY-MM-DD）
```

两步都没说出真问题：文件没了。

**R5 · 主 CLI 不认 `ATLAS_PYTHON`**

`ATLAS_PYTHON` 是安装脚本（`install.sh:50-55`）、pi 扩展（`extensions/pi.ts:527`）、E2E 载体共同认的解释器覆盖变量，唯独 `bin/platform.js` 的 `resolvePython` 不读它。结果：`ATLAS_PYTHON=/opt/x/bin/python3.12 bash install.sh` 装成功，装完每条 `atlas` 命令仍报「未找到可用的 Python 3.10+」。#86 缺陷 4 建议 2 的「直接提供解释器路径」只落了一半。

**R6 · 多仓「玩法」没有载体**

- a. `solution adopt` 成功后只有两行输出（清单路径 + 成员名），不告诉人和 agent 父仓持什么、成员持什么、哪些 WARN 是预期的、下一步敲什么。
- b. `solution check` 判成员就绪只看文件在不在。实跑核对：成员仓 `atlas init` 之后就有 `atlas.config.yaml` 和模板版 `stack-profile.yaml`，但没有 PRD 也没有结构事实——「未检测到 Atlas 资产」的 WARN 在没开户时就消失了（#86 附三 #2「init 被误当成就绪」）。
- c. 全仓没有「第一条跨仓需求怎么走」的 walkthrough、需求路由判断、父仓/成员职责矩阵（全仓 grep 零命中）。
- d. 四处 FAIL 不给起点：`多成员需求必须声明 case_ids`、`crosswalk_unresolvable`、`contract_ac_table_missing`、`有多行携带 case_ids（选择器歧义）`。

**R7 · api 适配器抽 Go 路由时不合成路由组前缀**

`extract_go_routes`（`adapters/api.py:348-404`）对任何接收者都只取注册调用里写的那段字面量。最小夹具实跑：

```go
g := r.Group("/api/v1");  g.GET("/users", listUsers)
v2 := g.Group("/v2");     v2.GET("/users", listUsersV2)
dyn := r.Group(base);     dyn.GET("/things", listThings)   // base 是变量
r.GET("/health", health)
```

```text
GET   /things      ← 前缀不可知，却当完整路径产出
GET   /health      ← 只有这条是对的
GET   /users       ← 应为 /api/v1/users
POST  /users
GET   /users       ← 应为 /api/v1/v2/users；与上一条同名，渲染层按行键折叠会丢一条
输出键：adapter_version / category / items / scan_scope / source_files（没有覆盖结构）
```

Python 的 `APIRouter(prefix=)`、Spring 的类级 `@RequestMapping`、Nest 的 `@Controller` 类级前缀，同一个适配器都做了合成；只有 Go 没做。这与缺陷 2 同族——「产出非空且每条都像真的」混过接线前置——而且是错报加丢报，比少报更糟。

**R8 · models 适配器把生成代码和请求 DTO 当成表**

`parse_go_models`（`adapters/models.py:589-639`）的纳入规则是「任一字段带任意 tag，或有 `TableName()`」。最小夹具实跑：

```text
table=CreateUserRequest   field=state / name / unknownFields   file=user.pb.go      ← proto 生成件
table=UpdateUserRequest   field=name / email                  file=dto.go           ← 只带 json tag 的请求 DTO
table=Order               field=ID / title                    file=order.go         ← 真实模型（gorm tag）
```

另一组对照：带 `db:` tag 的 sqlc 风格模型 ✓ 收；只靠 `TableName()` 的模型 ✓ 收；**不带任何 tag 的 GORM 模型 ✗ 今天就不收**（存量缺口，不是本批引入）。#86 附一 建议 3 提的三件事里，「`TableName()` 识别」已经有了；「生成代码排除」确实缺；「SQLite 建表语句解析」确实没有。

**R9 · 多仓链路的最后一步在真实入口下直接崩**

在隔离沙箱里把「第一条跨仓需求」整条链走了一遍（adopt → 填定义源 → 成员域 PRD → crosswalk → 跨仓用例 → 登记需求），前面各步都通，最后一步崩了：

```text
$ node bin/atlas.js solution task create --requirement REQ-001 --apply
[ERROR] ModuleNotFoundError: No module named '_support'        exit=1
```

父仓里装配好的副本（`.atlas/scripts/atlas_solution.py task create --apply`）一模一样。成员任务卡没有落盘。进程内直调同一个函数则成功——建卡之后，`solution check` 与 `task status` 经命令行都正常，所以整条链**只卡在这一步**。

原因两层：

1. `scripts/atlas_solution.py` 没有把包根放进模块搜索路径。同一目录下的 `scripts/atlas_check.py:40` 与 `scripts/atlas_workflow.py:44` 都有这一行，只有它没有。
2. `_support/solution_task.py` 的 `_write_task_card()` 按文件路径加载 `_support/workflow_plan.py`，而后者第 23–24 行是裸的 `from _support.layout import …` / `from _support.workflow_causes import …`。按路径加载不会自动把包根加进去，于是崩。

为什么测试没拦住：`tests/test_solution_task.py` 全部是进程内直调 `create_tasks()`（这时包根恰好在搜索路径上）；三个相关测试文件里没有一条从命令行入口跑 `--apply`。

影响版本：v0.4.0-beta.8 起（`1477ca1` 于 2026-11-25 引入裸导入，叠加 `e9423c3` 于 2026-11-19 的按路径加载），到当前 beta.7 仍在。也就是说 #86 附三说的「第一条跨仓需求怎么走」，最后一步在已发版版本里是走不通的。

### 1.3 触发形态（抽象）

- R1–R6：对「已有 Atlas 资产、首次接入 solution 层」的目录执行 `atlas solution adopt`，到第一条跨仓需求建出成员任务卡为止的全过程。
- R7–R8：Go 后端仓用路由组挂载接口、或仓内有 proto 生成件 / 带 `json` tag 的传输结构体。
- R9：任何父仓执行 `atlas solution task create --apply`（含装配副本）。
- 均与具体产品、语言版本、框架无关。

## §2 设计

### 2.1 一句话

**工具自己写出来的占位文件，在它被真人填掉之前一律算「还没写」（WARN），填过之后一律按完整规则校验；适配器合成不出的路径和认不出的结构体不产出、要出声；同时把「多仓怎么玩」在三个时点说给人听——adopt 完、check 时、第一次发需求卡住时。**

### 2.2 以前 → 以后（谁感觉到什么）

| 谁 | 以前（beta.7） | 以后 |
|---|---|---|
| 第一次填 `solution-prd.md` 的人 | 填完 `atlas check` 转红，报全局 PRD 缺十一章，提示没说过要写 | 仍是 WARN，一行说清「全局 prd.md 还是骨架，按模板写全」 |
| 成员仓刚建、还没提交的团队 | `atlas check` 报占位符红（#86 原文） | WARN + 「尚无首锁；成员有提交后运行 lock --update」 |
| 误删定义源的人 | 报「front matter 缺 date」 | 报「定义源不存在」+ 恢复命令 |
| 用 `ATLAS_PYTHON` 安装的用户 | 装得上，装完 `atlas` 命令找不到 Python | CLI 认同一个变量 |
| 第一次接多仓的团队 / agent | adopt 完只看到两行 | adopt 完打印玩法摘要 + 三条下一步；成员 WARN 分「没装线束 / 装了没开户」；有一页 walkthrough |
| 发第一条跨仓需求的人 | 最后一步 `task create --apply` 报 `ModuleNotFoundError` 崩掉，任务卡建不出来 | 入口修好；同一函数已有测试，补一条从命令行入口真跑的 |
| Go 后端仓做结构对账的人 | 路由组下的接口路径全是组内相对路径，不同端点撞成一条 | 能确定的合成出完整路径；定不了的不产出、逐文件出声 |
| 仓里有 proto 生成件的 Go 项目 | 生成件和请求 DTO 被列成数据表 | 只收有持久化证据的结构体，被挡掉的逐文件点名 |

### 2.3 逐项设计

**R1 · 全局骨架独立判定，不再绑域级骨架的状态**

- `pending_prd_skeleton()` 的第二个返回值改为独立判定：全局 `prd.md` 是「无实质内容」即原样——判据 = 不含任何 FN / R / AC 编号，且内容只落在 §五（评审 A-6、B-12：不用「逐字节相等」，那会让改 `status`、去尾空格、CRLF 差异整块失豁免）。`product` / `date` 取自文件自身的 front matter，不依赖锁。
- 原样期间：免「缺必填章节」；`solution` 计入 §五 已列；域级也已填时多输出一行 WARN——「定义源已填写，全局 prd.md 仍是开户骨架（只有 §五）；按 `.atlas/templates/prd/global.md` 写全后按完整形态校验」。
- 文件一旦被编辑（不等于任一骨架形态）⇒ 与今天一样完整校验。

为什么证据不绑锁：合法流程「adopt → 填域级 → 提交 → `lock --update`」可以不经过「提交骨架锁」这一步，锁历史里根本没有骨架记录；绑锁的话这条路仍然红。

**另一种读法（拍板项 B 的备选）**：如果 #85 的绑定是有意的——「填定义源时必须一并写全全局 PRD」——那就不放宽门，只做两件事：把 WARN 文案改成实话（「首次填写时须同时按模板写全全局 PRD 一～十一章」），并让骨架自带这份模板。代价是域级和全局两份文档的首次填写被绑在同一步。

**R2 · 骨架 §五 行写成校验器认的形式**

`_global_prd_skeleton()` 的域列改写 `` `solution` ``。**但这一步单独做会打红参数4**（评审 A-1，已复核）：反引号让 `DOMAIN_SLUG` 识别出 `solution`，而域级骨架此时已被 `pending` 从磁盘域列表移除 ⇒ `extra=['solution']` ⇒ 「域清单↔域级文件不一致」。所以必须与判据同批改：

- `validate_prd.py:665` 附近，`global_skeleton` 为真时把 `solution` 从 `extra` 里减掉；
- **渲染器与判据必须同批落刀**——只改渲染器会同时打红「缺必填章节」（文件与重算骨架不等）；
- golden 测试直接断言「adopt 后未填写 = WARN 或 PASS，不是 FAIL」。

beta.7 及更早生成的旧形态（裸 `| solution |`）仍被认作原样骨架——它是存量父仓的真实内容，不认就等于升级即红。两种形态各留一份 LF 归一后的逐字节 golden 钉。**旧形态识别函数**登记进 `.atlas/deferred.json`（落刀批 1 内登记，到期 2027-06-30，清偿方式 = 删除该函数）。

**R3 · 无首锁时按文件自身证据认骨架**

`pending_prd_skeleton()` 增加无锁分支，五条同时成立才算：

1. 工作树没有锁文件；
2. 锁文件在该仓任何分支的历史里都没出现过（`git log --all --format=%H -- atlas.solution.lock.json` 为空；没有 HEAD 或不是 git 仓视为空）。只看当前分支会漏掉别的分支上的锁；
3. 清单 v2，`definition` 指向默认落点；
4. 文件与 `_domain_prd_skeleton()` 的重算结果逐字节相等——**重算用的 name / date 全部取自文件自身 front matter（`domain_name` / `date`），assets_root 取自成员配置，不得用「今天」**（评审 A-3、B-13，已复核：同参数不同日期生成的骨架内容不同，用「今天」重算去比昨天生成的骨架必失配，次日即转红）。模板取装配副本当前版本，模板升级带来的形态变化另登记一条兼容臂（与 R2 的旧形态识别合并为同一条 deferred 条目）。
5. 不是 shallow clone（`_locked_skeleton` 已有 `--is-shallow-repository` 守卫，无锁分支沿用同一守卫，避免浅克隆下历史判据假阴）。

实跑核对：有首锁的父仓这条命令返回 2 条提交，无首锁的返回 0 条，分得开。这个分支只可能放过「从未有过锁 + 逐字节等于骨架」的文件，遮不住任何一份真实 PRD。WARN 文案带上「尚无首锁」的原因和动作。

**R4 · 缺失就是缺失**

- `_definition_lock_fields()` 开头判文件存在性，不存在 ⇒ `definition_source_missing: {rel} 不存在。定义源不可缺失：git checkout HEAD -- {rel} 恢复，或回填后重试`。
- 脏检查遇状态 `D` ⇒ 「定义源被删除（未提交）；定义源不可缺失，用 git checkout -- {rel} 恢复」。

**R5 · CLI 认 `ATLAS_PYTHON`**

`resolvePython()`：`ATLAS_PYTHON` 非空 ⇒ 只认它（实跑 `--version`、要求 ≥ 3.10）；不可用 ⇒ 不回退到默认候选，报错点名该变量——与 `install.sh` 同口径（显式指定就不替人换）。`requirePython` 的报错文案补「或设 `ATLAS_PYTHON=<解释器路径>`」；README / RUNBOOK 前置说明补同句。

**R6 · 把玩法说清**

- a. **adopt / init 交尾**（非 `--json`）：与单仓 `atlas init` 的交尾同形，固定摘要 ≤ 10 行——父仓持什么、成员持什么、两类预期提醒、三条下一步命令。文案单源落 `shared/solution.md` §3，`scripts/atlas_solution.py` 只渲染。
- b. **`solution check` 成员两档**：`未装线束`（现状 WARN，文案保留）/ `已装线束·未开户`（新增 WARN：有 `atlas.config.yaml` 或 `.atlas/`，但没有 `<该成员自己的资产根>/prd/prd.md`）。**资产根必须读成员自己的 `atlas.config.yaml`，不能写死 `product/`**——沙箱实证：自定义资产根的成员已开户，硬写 `product/` 会误报「未开户」。文案给出动作「在成员仓对 Agent 说『接入 Atlas 工作流』完成开户后回父仓复查」。同时新增一行 WARN：`prd.md 仍是开户骨架`。`--strict` 升级项不变。
- c. **新增 `docs/guide/solution.md`**（一页玩法，约 200 行）：职责矩阵 + 接入完成态目录树 / 成员开户 / 定义源首次填写坑点 / 第一条跨仓需求 walkthrough / 需求路由判断 / 跨仓域建模约定 / 日常锁维护节奏 / 「父仓统持」过渡态说明。**walkthrough 每条命令在沙箱实跑取证**，输出贴进文档。README 场景 E 末尾加链接；`docs/.vitepress/config.mts` 侧栏登记。探路实证：这条链要手工备齐五样——① 成员仓 `.atlas/.developer`（`atlas init` 不生成）或 `requirements[].assignee`；② 父仓 `ac-crosswalk.md`，且成员要有自己的域级 PRD 与 AC；③ 定义源 §五-b 字段契约 AC 表；④ 跨仓 E2E 用例（索引行「状态」列必填、分片块 `precondition` / `testid` 必填）；⑤ `case_ids` 只写在同一需求的一行上。这五样全部写进 walkthrough 的检查清单。
- d. **FAIL 带起点**（只改文案）：`多成员需求必须声明 case_ids` 追加「起点：`atlas solution e2e init` → 写跨仓用例 → 在 `requirements[]` 填 `case_ids`」；`crosswalk_unresolvable` 追加「按 `.atlas/templates/prd/ac-crosswalk.md` 在 `<资产根>/prd/` 创建」；`contract_ac_table_missing` 追加「见 `.atlas/templates/prd/domain.md` 的 §五-b 字段契约 AC 表」；`有多行携带 case_ids（选择器歧义）` 追加「同一需求只在其中一行写 case_ids」。

**R9 · 修好 `task create --apply` 的命令行入口，并补一条子进程级测试**

评审 A-5 指出「同族扫一遍」是人工口径、无产物，扫出零恰恰说明下个新 loader 还会复发。仓里已有现成正解：

- **把这类加载收敛到 `_support/siblings.py`**——该模块注释自称「把 `spec_from_file_location` + `sys.modules` 缓存这一模式收敛为单一实现」。在它的 `load_module` 里 exec 之前自插包根，所有调用方自动受益。
- **加一条结构性测试**：扫描全仓 `spec_from_file_location` 的全部目标，断言每个目标要么不裸导入 `_support`、要么经由 `siblings.load_module` 加载。这比「人工扫一遍」硬。
- 现状取证：全仓 13 处 `spec_from_file_location`；被加载目标里裸导入 `_support` 的有 `workflow_plan.py`（2 处）与 `solution_e2e.py`（1 处）；入口有 `sys.path` 引导的只有 `atlas_check.py`(7)、`atlas_workflow.py`(1)、`refresh_structure.py`(1)，**`atlas_solution.py` = 0**。
- **装配副本过期要出声**：新鲜度 banner 现在只在 `check` 分支（`bin/atlas.js:440-458`），`atlas solution` 没有握手——采纳仓副本是旧的时报同样的 `ModuleNotFoundError` 却不提示 `atlas update`（评审 B-5）。把该握手提到命令分派之前，或给 `solution` 分支补一处。
- 测试：从真实命令行入口跑 `task create --apply`，断言成员任务卡落盘。**这条测试今天必红**（Red First 现成），是 §4.5 的 pre-fix 红证。

**R7 · api 适配器合成 Go 路由组前缀，定不了的不产出**

全部是同一文件内的确定性规则，不跨文件、不猜：

1. **作用域**：别名按函数隔离（遇到顶格的 `func` 换一个作用域）；函数外的赋值归包级。
2. **组前缀**：`x := base.Group("字面量")`（`=` 同理；允许后面跟中间件等更多参数）⇒ `x` 的前缀 = `base` 的前缀（`base` 不是已知组则为空）接上该字面量；嵌套组逐层累加。
3. **唯一才合成**：同一作用域里 `x` 先后对应过多个不同字面量、或有一次是非字面量 ⇒ `x` 记为「不可知」。
3-a. **接收者含 `.` 一律不合成**：`s.g = r.Group("/api")` 不记别名，`s.g.GET(...)` 直接进 skipped（评审 A-2，已复核：原正则把 `s.g` 截成变量 `g`，套上同函数局部 `g := r.Group("/b")` 的前缀 ⇒ 错成 `/b/x`）。
3-b. **参数按括号配对扫描，不按单行正则**：`Group(` 的参数跨行或含复合字面量时，用配对扫描取首参字面量；文件内出现 `.Group(` 但首参不是字面量的变量名，一律记「不可知」，**不得回退成原样产出**（评审 A-2，已复核：跨行参数下原实现退回 `/x`，把组内相对路径当完整路径发出）。
4. **注册** `x.METHOD("字面量")`：前缀已知 ⇒ 合成完整路径；不可知 ⇒ **不产出**，逐文件记入新增的 `api_coverage.skipped[]`（文件 / 原因 / 条数）并在 stderr 出声；`x` 不是任何组（引擎根）⇒ 原样产出，同今天。
5. **内联链** `base.Group("字面量").METHOD("字面量")` ⇒ 直接合成；非字面量 ⇒ 进 skipped。

**优先级**（评审 B-7）：函数内的赋值只对该函数生效；函数内没有赋值时用包级值。夹具 12（包级变量在函数内被改指 ⇒ `/c/x`）与规则 3（同作用域多个前缀 ⇒ 不可知）不冲突——前者是「包级一个值、函数内改指一次」，后者是「同一作用域里出现两个不同值」。

第 3 条是原型实跑逼出来的。最初设想的是「整份文件一张别名表」，在 12 个边角夹具上有 3 个会合成出**错误的完整路径**，比不合成更糟：同名组变量出现在两个函数里（后者覆盖前者，两处都被套上 `/b`）、同函数内重新赋值、同函数内块作用域遮蔽。改成按函数隔离 + 唯一才合成之后，12 个夹具的结果：

| 夹具 | 结果 | 定性 |
|---|---|---|
| 1 同名组变量在不同函数、前缀不同 | `/a/x`、`/b/x` | 正确合成 |
| 2 嵌套组 + 非字面量 + 根路由 | `/api/v1/users`、`/api/v1/v2/users`、`/health`；非字面量那条进 skipped | 正确合成 |
| 3 `Group` 带中间件参数 / 链式多行 | `/api/x`、`/v1/y` | 正确合成 |
| 4 同函数内重新赋值 | 两条都进 skipped | 保守：宁可不产，不产错的 |
| 5 同函数内块作用域遮蔽 | 三条都进 skipped | 同上 |
| 6 尾斜杠 / 空串 / 参数段 | `/api/users`、`/ping`、`/api/v1/users/:id/orders/*rest` | 正确合成 |
| 7 内联链（字面量 / 非字面量） | 字面量合成；非字面量进 skipped | 正确 |
| 8 chi 的 `Route("/api", func(r chi.Router) {…})` 回调 | `/users` 照旧产出 | **维持现状**，不在本批 |
| 9 前缀取自同文件常量 | 进 skipped | 定不了就不产 |
| 10 组作函数参数传入（`func Register(g *pkg.RouterGroup)`） | `/x` 照旧产出 | **维持现状**，不在本批 |
| 11 包级组变量 | `/api/x` | 正确合成 |
| 12 包级变量在函数内被改指 | `/c/x` | 正确合成 |

输出多一个键 `api_coverage`（items 形态恒带，指针形态不带）：`{skipped_items, skipped:[{file, reason, items}]}`，与 `route_coverage.skipped` 同形。配套：`shared/stack-profile.md` §3.2 写入合成口径与「定不了不产出」；`rings/structure/reference.md` §6.2 接线前置加一条「`api_coverage.skipped` 非空 ⇒ 不得接线」；`scripts/refresh_structure.py` 的 `render_apis` 加与路由同款的缺口 WARN。

这条与 `shared/stack-profile.md` §3.2 既有的「RPC 形态不合成 URL」不冲突：那条禁的是无中生有地编 URL，这里合成的是同一文件里明写的字面量前缀，和 Python / Spring / Nest 已有的前缀合成同一性质。

**R8 · models 适配器只收有持久化证据的 Go 结构体**

评审 A-4 与 B-1 各指出一半问题，两条都已复核：

- **证据集必须含 `bson:` 与 `xorm:`**（A-4，已复核：今天 `MongoDoc`(bson) 与 `XormUser`(xorm) 是**能**被收进事实表的真模型，只认 `gorm`/`db`/`TableName()` 会把它们弄丢）。证据集 = `gorm:` / `db:` / `bson:` / `xorm:` / `TableName()`。
- **只排除 `*.pb.go`，暂不收紧到「只带 `json` tag 的实体」**（B-1，已复核：`validators/validate_e2e_index.py::seed_models_check` 判「seed 实体不在 data-models 事实 ⇒ FAIL」；把只带 `json` tag 的 ORM 实体移出事实表，会让存量 E2E 的 `seed:` 用例当场翻红）。「只带 `json` tag 的实体算不算表」拆到观察室，等有真实采纳仓样本再定。
- **丢弃必须可见，而且要在链条模式下也可见**（A-4，已复核：`refresh_structure.py:710` 用 `capture_output=True`，成功时丢弃 stderr——`render_routes` 正是为此重印缺口，models 侧没有）。修法：输出增 `models_coverage`（与 `route_coverage` 同形），`render_models` 重印缺口 WARN。

### 2.4 最强反方与证伪条件

**最强反方一**：「R1 / R3 是在放宽门换绿灯——把 FAIL 降成 WARN，等于承认一个没有全局 PRD 的父仓是合格的。」

回应：被豁免的只有「与工具渲染结果逐字节相同的占位文件」。它对应的产品事实是「还没写」，#85 已经裁定这个状态是 WARN 而不是 FAIL；本提案只是让这个裁定在域级 PRD 填写前后保持一致。任何被编辑过的文件都走完整校验。WARN 是每次 `atlas check` 都出声的一等行，不是静默通过。这条反方否决了另一个备选「把全局骨架直接换成十一章模板」——那会把 `[必填` 占位符引进来，需要再开一处占位符豁免，放宽面更大。它同样适用于 R3 的备选「只在报错里加一句提示、门照旧红」——那等于承认工具的开箱状态是红的。

**最强反方二**：「R7 把相对路径合成成完整路径，一旦合成错，比今天更难发现；R8 收紧会让存量采纳仓的数据模型表掉行。」

回应（**评审 A-2 推翻过本段初稿，已改**）：初稿说「12 个夹具里没有一条错误路径」，那是**以偏概全**——评审给的四类表外写法里有两类仍会产出错误路径（接收者字段 `s.g` 被截成局部变量、`Group(` 参数跨行时退回原样产出），已复核并补成规则 3-a / 3-b。改后：接收者含 `.` 一律不合成、参数用括号配对扫描、出现 `.Group(` 但取不出字面量的变量一律不可知且**不回退原样产出**。维持现状的两种形态（chi 回调、函数参数）与今天行为一致，不新增风险。

R8 掉的行：生成件（`*.pb.go`）从来不是表，掉得对。但初稿说「DTO 也不是表、掉得对」并不完整——评审 B-1 指出 `seed_models_check` 会因此让存量 E2E 用例翻红，所以本版**只排除 `*.pb.go`**，「只带 `json` tag 的实体算不算表」拆到观察室。结构事实的既有纪律是「宁缺不产假路径」（`shared/stack-profile.md` §3.2）。

**最强反方三**：「R9 只是少一行 `sys.path` 引导，属于一行的补丁，不该占一个方案条目，更不该排在三批落刀的最前面。」

回应：报错是一行，**失效面不是**。它是这条多仓链路唯一的写动作——任务卡建不出来，父仓到成员仓的派工整条断掉，而版本门、门禁、`solution check` 全都报绿。从 v0.4.0-beta.8 到现在的 beta.7 一直如此，期间没有任何一条测试从命令行入口跑过它。补这一行只是修复的一半，另一半是**补上那条本该存在的子进程级测试**，否则下次同样的写法还会漏。排在最前面是因为它已经发版、且挡住 §2.3 R6c 那条 walkthrough（写出来也跑不通）。这条反方否决了「先写玩法页、R9 另开一个 RFC」的排法。

**最强反方四**（评审 A 补，比前三条更致命）：「**豁免证据由被豁免方自己生成**——工具渲染骨架，工具再判骨架。改渲染器就等于改豁免集，模板漂移或渲染器 bug 都会静默翻转门禁。」

回应：这是真问题，A-1 就是它的活标本（我自己加的 R2 差点因此把门打红）。三条约束收口：① 豁免判据不认「逐字节相等」，改认「无实质内容」（不含 FN/R/AC 编号、只落在 §五），渲染器改排版不影响判定；② 渲染器与判据**必须同批落刀**，且 golden 测试断言「adopt 后未填写 ≠ FAIL」；③ 旧形态识别与模板兼容臂带到期日（2027-06-30），到期即删——不让兼容层变成永久豁免。这条反方否决了「用骨架哈希白名单」的方案：白名单同样是工具自产自用，只是把循环藏得更深。

**证伪条件**（`shared/independent-review.md` §11 形态）：

```text
discriminating_check #1（R1 豁免是否过宽）
  command: 在域级已填、全局为骨架的父仓里，把 prd.md 任意改一个字后执行
           python3 .atlas/validators/validate_prd.py --root .
  expected_if_false: 方案错 ⇒ 仍报 WARN / PASS
                     方案对 ⇒ 缺必填章节 FAIL（退出码 1）

discriminating_check #2（R3 无锁分支是否放过真实草稿）
  command: 无首锁的父仓里，把 solution-prd.md 换成另一份同样含「[必填」的手写草稿，执行同上
  expected_if_false: 方案错 ⇒ 按骨架豁免，只报 WARN
                     方案对 ⇒ 参数2 零占位符 FAIL

discriminating_check #3（R5 显式覆盖是否被静默替换）
  command: 在已装配的父仓里执行 ATLAS_PYTHON=/bin/false node bin/atlas.js solution check
  expected_if_false: 方案错 ⇒ 退出码 0，命令正常跑完（回退到了别的解释器）
                     方案对 ⇒ 退出码 2，报错点名 ATLAS_PYTHON
  注：不能用 `--version`——`bin/atlas.js` 的 version 分支（~705）根本不调 requirePython，
      那条检查永远打不到被测代码（评审 B-4 实测：今天 exit 0）。

discriminating_check #4（R7 是否把定不了的路径照旧产出、或合成出错）
  command: 对 §1.2 R7 的夹具 + §2.3 R7 表里夹具 1、4、8 执行
           python3 adapters/api.py --root <夹具根> --out <临时文件>
  expected_if_false: 方案错 ⇒ 出现 /things、两条 /users、两条 /b/x 之类的路径
                     方案对 ⇒ 夹具 1 得 /a/x 与 /b/x；夹具 4 不产出且 skipped 点名；
                              夹具 8 仍为 /users（与今天一致）

discriminating_check #5（R8 是否放过生成件 / DTO）
  command: 对 §1.2 R8 的夹具执行 python3 adapters/models.py --root <夹具根> --out <临时文件>
  expected_if_false: 方案错 ⇒ items 含 CreateUserRequest / UpdateUserRequest
                     方案对 ⇒ 只剩 Order 两行，stderr 点名被挡掉的两个结构体

discriminating_check #6（R9 是否真的修好命令行入口）
  command: 在一个成员卡已登记、任务卡尚未创建的父仓里执行
           node bin/atlas.js solution task create --requirement REQ-001 --apply
  expected_if_false: 方案错 ⇒ 仍报 ModuleNotFoundError: No module named '_support'
                     方案对 ⇒ 退出码 0，成员仓 .atlas/tasks/<slug>/ 下出现 prd.md / task.json / solution.md
```

### 2.5 代价与兼容

- **存量父仓**：beta.7 及更早的旧形态全局骨架照常识别（R2 兼容臂），升级后不需要重跑 adopt。
- **新增必填前置**：无新增必填字段。但有两处会改变既有判定结果：R6b 多两条 WARN（不进 `--strict`）；R8 改变 `seed × models` 对账结果（见下条）。R7 的 `api_coverage` / R8 的 `models_coverage` 都是输出新增键，旧消费者不读它不受影响。
- **行为变化（写进 CHANGELOG）**：
  - `atlas solution task create --apply` 从「崩溃」变成「能用」（R9）——这是修好，不是收紧；
  - 已 `init` 未开户的成员，`solution check` 从「无提醒」变成「一条 WARN」；
  - `ATLAS_PYTHON` 设错时 CLI 从「静默忽略」变成「报错」；
  - Go 项目的 `apis` 事实表与 `data-models` 事实表会掉行（掉的都是错行，以及 §2.4 反方二承认的那类 ORM 实体），重跑 `refresh_structure --apply` 后按 diff 可见；
  - 用了路由组的 Go 项目，接口路径从组内相对路径变成完整路径——同一张表的行键会变。
- **存量缺口不在本批**：不带任何 tag 的 GORM 模型今天就不被抽取，本批不改（进观察室）。
- **耗时**：R3 的 `git log` 只在「无锁 + 文件含占位符」时跑一次；R7 / R8 只多一遍逐行扫描；R9 零耗时。
- **seed × models 连带面**（评审 B-1）：R8 只排除 `*.pb.go`，但即使这样，存量 E2E 里 `seed:` 引用生成件实体的用例仍会翻红——这是对的（那实体本来就不是表），但必须在 §2.5 明说，并配一条「既有 seed 用例仍对账」的反面包测试。
- **装配咬合**：`shared/` 文案变更 ⇒ 采纳仓需 `install.py --update` 才拿到新提示。**没有「golden 重录」这一步**——`install.py:39-41` 明写历史 golden 是 2026-11-03 的冻结快照、「不再逐字节对齐」（评审 B-9：本方案初稿让人重录一个不存在的基线，是死指令）。真正的装配面核对 = `tests/test_install_selfcheck.py` + 空目录探针 + `docs/map` 锚。R9 的入口修复必须随装配副本一起更新，否则采纳仓里还是旧的坏入口。
- **三年维护成本**：唯一带到期日的新增代码是 R2 的旧形态识别；R7 的五条规则没有状态、不跨文件；R9 是一行引导 + 一条测试；其余是文案与判定收紧。

## §3 改动面清单

- [ ] **共享内核** `_support/solution.py`：`pending_prd_skeleton()` 拆分判定 + 无锁分支；`_global_prd_skeleton()` 新写法 + 旧形态函数；`_definition_lock_fields()` 缺失判定；`write_lock()` 脏检查 `D` 态文案；`check_solution()` 成员两档（资产根读成员自己的 `atlas.config.yaml`）+ 全局骨架 WARN 行；选择器 / crosswalk / 契约 AC 四处 FAIL 文案
- [ ] **校验器** `validators/validate_prd.py`：接入拆分后的判定；全局骨架 WARN 行；`solution` 计入已列
- [ ] **适配器** `adapters/api.py`（R7 五条规则 + `api_coverage`）、`adapters/models.py`（R8）
- [ ] **CLI** `scripts/atlas_solution.py`（**R9 包根引导** + adopt / init 交尾）、`scripts/refresh_structure.py`（`render_apis` 缺口 WARN）、`bin/platform.js`（`ATLAS_PYTHON`）、`bin/atlas.js`（报错文案）
- [ ] **契约** `shared/solution.md` §3 / §4 / **§5**（交尾文案单源、成员两档、全局骨架口径；**§5 定义源锁错误码族补 `definition_source_missing`**——评审 B-10，R4 新增的码必须进契约，不能只活在实现里）、`shared/stack-profile.md` §3.2（`api_coverage` / `models_coverage` 与 Go 路由组合成口径）、`rings/structure/reference.md` §6.2（接口与 models 覆盖接线前置）、`shared/gates.md`（`validate_prd` 行、solution check 行、适配器钉）
- [ ] **文档** `docs/guide/solution.md`（新）、`docs/.vitepress/config.mts`、`README.md` 场景 E、**`docs/guide/quick-start.md` 场景 F**（评审 B-8：场景 F 也讲 solution，只挂场景 E 必然分叉）、`RUNBOOK.md` 前置说明
- [ ] **地图** `docs/map/`（CLI / solution / adapters 章的**行号锚 + 版本串**随改动同步；`docs/map/index.md:4` 的「锚定版本」由 `tests/test_map_anchors.py` 比对 `package.json`，发版不刷即红）
- [ ] **账本** `CHANGELOG.md` `[Unreleased]`；`.atlas/deferred.json`（R2 旧形态识别 + R3 模板兼容臂，合并为一条）；`duty-review/QUEUE.md` 观察室行（§5）；**`duty-review/bugs.md` 逃逸登记**（评审 B-6：R9 与 R7/R8 都是逃逸缺陷，按 `duty-review/README.md` §2 D131 标 `[逃逸: 门/根因]` + 变异钉；R9 的根因 = 「测试只从进程内调用、没有一条走命令行入口」）
- [ ] **发版四件**（三批一次发版，必须齐）：`CHANGELOG.md` 条目 / `release.py` 版本串 / tag / `docs/map` 版本串与行数锚（评审 B-5：`bugs.md` 安装段已有漏刷先例）
- [ ] **CHANGELOG 分段**（拍板项 D 的补偿措施）：批 3 的事实抽取变更（Go 路由组前缀、models 生成件排除）**单独成段**，并写明「采纳仓重跑 `refresh_structure --apply` 后按 diff 核对数据表与接口表」——因为三批合成一次发布，出问题时版本号无法区分类别
- [ ] **测试防线**（Red First，每条先红后绿；变异钉编号落刀时按当时最大号续编）：
  - `tests/test_solution_task.py`：**新增一条子进程级用例**——从命令行入口跑 `task create --apply`，断言任务卡落盘（R9，今天必红）
  - `tests/test_validators.py`：首填后全局骨架仍 WARN / 旧形态骨架识别 / 无首锁认骨架 / 改过一字的全局 PRD 完整校验 / 含占位符的手写草稿不被豁免 / 两种骨架形态的逐字节 golden
  - `tests/test_solution_definition_contract.py`：定义源缺失报 `definition_source_missing`；`D` 态脏检查文案
  - `tests/test_windows_portability.py`：`ATLAS_PYTHON` 可用则采用；不可用则不回退
  - `tests/test_atlas_solution.py`：成员两档 WARN（含自定义资产根的成员不被误判）；全局骨架 WARN 行；adopt 交尾输出
  - `tests/test_adapter_api.py`：§2.3 R7 表的 12 个夹具逐条断言 + 摘掉「不可知不产出」⇒ 红
  - `tests/test_adapter_models.py`：§1.2 R8 夹具 + §1.2 对照组 + 摘掉「持久化证据」⇒ 红
  - 四处 FAIL 文案的措辞钉
- [ ] **留出验证（§4.5）**：见 §4
- [ ] **装配面**：golden 重录 + 空目录探针 + 副本逐字一致

## §4 验证计划

1. 每条残余先写红测试再改代码（`shared/closeout.md` 步骤 4 A 档）；断言「被拒 / 不出声」的用例按负断言消融规则摘守卫实跑确认变红。
2. §2.4 六条 `discriminating_check` 逐条实跑并贴原始输出。
3. walkthrough 沙箱实跑：从空目录到成员任务卡落盘，每条命令的输出贴进 `docs/guide/solution.md`。**必须先落 R9**，否则这条链最后一步跑不通，walkthrough 取证不成立。
4. 全量 `pytest tests/`、`python3 scripts/atlas_check.py --fast`、`python3 tests/test_install_selfcheck.py`、空目录探针、`atlas eval host` Tier A（慢车道要求）。

基线（提案阶段已立）：`tests/test_adapter_api.py`、`test_adapter_models.py`、`test_solution_definition_contract.py` 52 passed；`tests/test_validators.py`、`test_atlas_solution.py`、`test_windows_portability.py`、`test_cli_commands.py` 390 passed / 3 skipped。

### 4.5 留出验证

**触发面核对（原始输出，2026-12-14 提案阶段实跑；评审 B-2 要求现在就贴）**：

```text
$ git status --porcelain=v1
?? proposals/RFC-20261214-02-solution-first-fill-and-playbook.md

$ python3 scripts/closeout_derive.py --diff-base HEAD
本清单不含语义触发行，正文自查
本轮改动 1 个文件（atlas 自有对账面 0 个；业务面 1 个，只计条数）
[自动] 步骤 1 —— 触发：任一工作单元收尾
[人工] 步骤 13 —— 触发：任一工作单元收尾
```

提案阶段只有这一个新文件，所以路径族交叉检查为空；**落刀批必须重跑这两条并贴真输出**。预判分三类：

- **R7 / R8 命中触发 (a)**：`duty-review/bugs.md` structure 段的同根归纳「形态缺口系统性骗过既有闸——后续 structure 类新 bug 先对这三条比」。§4.5 必写留出集。留出夹具由**评审方而非实现者**在修复动代码之前提供并冻结（判据输出翻转 / 变异增量杀伤 / 结构不可达三条独立）；凑不齐三条独立 ⇒ 三态只能落「单案修复」并在 `duty-review/QUEUE.md` 挂观察行。§2.3 R7 表里的 12 个夹具是探针用过的，**不能充当留出集**。
- **R9 命中触发 (a)**：`duty-review/bugs.md` 的同根归纳「判据可被形态 / 措辞 / 配置满足（门看着绿、东西用不了）」。**pre-fix 红证现成**：新增的那条子进程级用例在修之前必红（`ModuleNotFoundError`），修后必绿。反面包 = 进程内直调路径继续绿（`tests/test_solution_task.py` 既有用例不受影响）。三态 = `闭族` 的前提是补一个独立留出案（同族形态：另一处「按路径加载 + 裸导入」组合，若扫描后确无第二处 ⇒ 落「单案修复」并挂观察行）。
- **R1 / R3 不是单案修复**（评审 B-3 纠正，已核实）：它们与 #85 改的是**同一个函数** `_support/solution.py::pending_prd_skeleton`（`6e0f1a4` 即此函数），属 `duty-review/bugs.md` 自感知段「判据可被形态满足」同族。按 D156 必须给留出案。留出集（**由评审方提供并冻结，不用探路夹具**）：
  - 留出案 1：「域级已填 + 全局只填一半」（例如只补了 §五 与 §一，缺 §二～§四）⇒ 期望参数4 FAIL（不能被当成骨架放过）；
  - 留出案 2：全局骨架改成带业务文字的形态（无 FN/R/AC 编号但有一段说明）⇒ 期望按「无实质内容」判原样（WARN），改版前的「逐字节相等」会误判成已填写 ⇒ FAIL。
  三态：凑齐上述两条独立案 ⇒ `闭族`；只拿到一条 ⇒ `未闭族` 并挂观察行。
- **R2 / R4 / R5 / R6 预判单案修复**：各自独立形态，无同族留出集；按三态走「单案修复」并挂观察行（owner + 补验期限）。

## §5 三态分诊与待拍板

**现在做**：R1–R9，分三批落刀——**R9 排批 1 第一个提交**，然后 R1–R5、R6a/b/d；批 2 = 玩法页（R6c）；批 3 = 适配器错报（R7、R8）。

**发版节奏（已拍）**：R1–R9 **三批一次发版，只发一次**（拍板项 D）。R9 排批 1 第一个提交，是因为它挡住整条多仓链的写动作，也挡住 R6c 的 walkthrough 取证。批 3 的事实抽取变更在 CHANGELOG 里单独成段，并在发版说明里点名要采纳仓重跑 `refresh_structure --apply` 核对。

**观察室**（还没决定做不做，挂 `duty-review/QUEUE.md`，带 owner / 补验期限 / 升室 / 出室判据）：

1. 父仓 AGENTS 指针段加「多仓」小节（#86 缺陷 3 建议 3）。solution 根装配走 `--no-wiring`，加指针等于新接线，属 §7 确认门；交尾 + 玩法页已覆盖同一信息。
2. Go 路由组的另外三种形态：chi 的 `Route` 回调、组作函数参数传入（这两种今天仍产出组内相对路径）、前缀取自同文件常量（进 skipped）。`api_coverage.skipped` 已给它们留了落点。
3. models：SQLite 建表语句解析、请求 DTO 的语义识别（#86 附一 建议 3 的另两件）。
4. models：不带任何 tag 的 GORM 模型不被抽取（存量缺口，先于本提案存在）；只带 `json` tag 的 ORM 实体在 R8 之后也不被抽取。升室条件 = 出现这类模型的真实采纳仓实例。
5. 父仓多份跨仓域 PRD + 跨成员域代码撞号检测（#86 附三 #3）。当前契约是单定义源；玩法页先写明划界与命名约定。
6. `solution check --strict` 对「定义源已填、全局仍为骨架」转红。目前没有证据说明需要这道硬门。
7. `_has_atlas_assets` 里写死的 `product/stack-profile.yaml`（`_support/solution.py:835-840`）。今天因为成员必然带 `atlas.config.yaml`，自定义资产根的成员仍能被识别，所以不是活缺陷；但它是同一类「把默认资产根写死」的隐患。R6b 的新判据按成员自己的 `assets_root` 读，不沿用这处写死。**评审 A、B 都建议顺手修（成本极低），列在这里等拍板项 A 一起定。**
8. **「只带 `json` tag 的实体算不算数据表」**（评审 B-1 拆出）。R8 本版只排除 `*.pb.go`，不收紧到「只带 `json` tag」。升室条件 = 出现真实采纳仓样本（ent / 纯 DTO 当表用 / seed 引用它），届时用真实样本定判据并补留出案。

**明确不做**：

1. 路由覆盖阈值判据（`site_level>0 且 mounted==0` 即禁接线）。#85 已定确定性口径：`skipped` 非空不得接线，平铺路由 `mounted == 0` 不代表漏报。
2. 附二的上游迁移工具。`shared/solution.md` §6 已把成员资产迁移划进 Phase 3 的 `import` / `export`。
3. v1 清单（0.3.x 存量）的骨架豁免。v1 没有 `definition` 与锁身份可作证据，正路是 `atlas solution migrate --to 2`。
4. adopt 交互式询问成员资产归属（#86 缺陷 3 建议 2 的后半）。CLI 没有交互通道，且这等于新增声明机制——#86 自己的判断也是「缺的不是新声明机制」。
5. 按 `Code generated … DO NOT EDIT` 文件头整体排除生成件。sqlc、gorm-gen 生成的恰恰是数据模型，整体排除会掉真表。

**待维护者拍板**：

- A. **观察室八条 + 第 7 条**——**已拍（2026-12-14 维护者「按建议」）：八条照挂；第 7 条 `_has_atlas_assets` 写死 `product/` 本批顺手修**。
- B. **R1 口径**——**已拍（2026-12-14 维护者选「没填就只提醒（推荐原案）」）：空模板在被填掉之前一律 WARN，填过之后按完整规则校验**。覆盖 A 路的备选（保持首填即完整校验）。A 路担心的「工具自己生成、工具自己判」的循环，用三条约束收口（见 §2.4 反方四）：判据不认逐字节相等而认「无实质内容」、渲染器与判据同批落刀且 golden 断言 adopt 后 ≠ FAIL、兼容臂带到期日 2027-06-30。
- C. **玩法页落点**——**已拍（2026-12-14 维护者「按建议」）：`docs/guide/solution.md`，约 200 行；同批挂 `quick-start.md` 场景 F**。
- D. **发版次数**——**已拍（2026-12-14 维护者最终原话「就发一次吧，只发一次就行」）：R1–R9 三批全部进同一个版本，只发一次**。
  - 这条**覆盖了两路评审的建议**（A 路要独立一轮、B 路要单独发版，共同底线是「批 3 不与批 1 同一次发布」）。维护者的取舍是流程成本优先。
  - 如实记下被覆盖的风险：批 3 改的是**事实抽取**（Go 接口路径、数据模型表），批 1/批 2 改的是**门禁与文档**；合成一次发布后，若出现「数据表掉行」或「接口路径变化」类问题，无法靠版本号区分是哪一类改动引入的。
  - 因此加一条**补偿措施**（写进 §3 与 §4）：批 3 的改动必须在同一个 CHANGELOG 条目里**单独成段**列出，并在发版说明里点名「本版含事实抽取变更，采纳仓重跑 `refresh_structure --apply` 后按 diff 核对数据表与接口表」。
- E. **R8 收紧程度**——**已拍（2026-12-14 维护者选「接受，只踢自动生成的代码（已收窄）」）：只排除 `*.pb.go`，不动「只带 `json` tag 的实体」**。观察室第 8 条保留，等真实采纳仓样本再定。
- F. **#86 回执与关单时机**——**已拍（2026-12-14 维护者「按建议」）：批 1 发版后回执逐条处置，三批合入后关单；回执文本写明记录落 `bugs.md`**。
- G. **R9 的发版节奏**——**已拍（2026-12-14 维护者原话「都讨论完了一起落呗」）：不单独发版，与整体一起落**。两路评审原建议先单独落，此决定覆盖之。仍保留的连带要求：R9 排批 1 第一个提交；装配副本过期提示与 `docs/map` 版本串随整体发版一并刷新（见 §3）。

## §6 收口

- `shared/closeout.md` 触发表：改共享内核 / 校验器 / 适配器 / 契约 ⇒ 步骤 1 → 2 → 5 → 7；缺陷修复 ⇒ 步骤 4 A 档；触及 `shared/*.md`、`rings/*/reference.md` ⇒ 永远人工路径，维护者亲核。
- 步骤 3 变更风险定档：R1 / R3 改校验器判据、R7 / R8 改事实抽取 ⇒ **高风险档**（流水线核心规则变更），单人维护团队降级为 1 位人工 + 独立 fresh-context 审查者复核。R9 是入口修复 + 补测试，属中风险档，但因为它已发版失效，建议单独发版（拍板项 G）。
- 步骤 13 清账：当前账本到期 0、临期 1（`DEF-20261210-04`）；R2 兼容臂入账后复跑 `atlas_defer.py report`。

## §7 评审记录

**两路独立评审已取得**（台账：`proposals/REVIEW-20261214-01-solution-first-fill-and-playbook.md`）。评审对象 = 冻结版 v3（sha256 `a631201c…b809`，420 行），两路各自先核 sha 再评审。

| 路 | 视角 | 结论 | 必修 |
|---|---|---|---|
| A | 设计漏洞 / 守卫放宽面 / 过度设计 / 边界盲区 | **不通过（修后通过）** | A-1…A-5（A-6 建议同批） |
| B | 落地风险 / 兼容性 / 验证计划 / 流程合规 / 可懂性 | **修后通过** | B-1…B-9（B-10～B-13 落刀时处理） |

**处置（四分法）**：14 条必修全部**作者独立复核后采纳**，已并入本版；没有「回应不修」项；两处真取舍（B、D）升级为拍板项，见 §5。

**评审抓到的、作者原方案里确实错的**（逐条已实跑复核）：

| 编号 | 问题 | 复核证据 |
|---|---|---|
| A-1 | R2 的域列反引号会打红参数4（`extra=['solution']`），复活 #86 缺陷 1 ① | `/tmp/issue86-verify/a1.sh`：今天 PASS，改反引号后 FAIL |
| A-2 | R7 仍有两类错误路径：接收者字段被截成局部变量（`s.g` → `/b/x`）、跨行 `Group(` 参数退回原样产出（`/x`） | `/tmp/issue86-verify/a2*.py` |
| A-3 | R3 条件4 没写日期来源，用「今天」重算必次日失配 | `/tmp/issue86-verify/a34.py` |
| A-4 | R8 证据集漏 `bson`/`xorm`（今天这两类**能**收），且 stderr 在链条模式下被吞 | 同上 + `refresh_structure.py:710` |
| A-5 | 「同族扫描」是人工口径；仓里已有 `_support/siblings.py` 可作唯一加载入口 | 全仓 13 处 `spec_from_file_location` 取证 |
| B-1 | R8 收紧会让存量 E2E 的 `seed:` 用例翻红（`seed_models_check` 判「实体不在 models 事实 ⇒ FAIL」） | `validators/validate_e2e_index.py:420-466` |
| B-4 | 证伪 #3 用 `--version` 根本打不到被测代码（version 分支不调 `requirePython`） | 装配态父仓实测：`ATLAS_PYTHON=/bin/false solution check` 今天 exit 0 |
| B-5 | R9 单独发版缺 docs/map 版本串 + 装配副本过期提示 | `docs/map/index.md:4`、`bin/atlas.js:440-458` |
| B-9 | 方案让人「重录 golden」是死指令——`install.py:39-41` 明写已冻结、不再逐字节对齐 | 原文取证 |

**评审通道故障记录（保留，供后续参考）**：此前共 9 次尝试未取得意见——服务端错误 6 次、模型 5 小时额度上限 2 次、连通性诊断 1 次。换模型后（评审智能体从 `DeepSeek-Flash` 改为 `deepseek-v4.1-flash`、思考档 `xhigh`）两路一次通过。

**作者自查（前一轮，已并入）**：R7 原「文件级别名表」在 3 个夹具上合成错误路径 ⇒ 改按函数作用域；R1/R3 证据口径实跑核对；R8 发现「无 tag GORM 模型今天就不收」是先于本提案的缺口；更正 4 处路径与文案。

**落刀前仍欠**：§4.5 的留出集由评审方提供并冻结（R1/R3 两条案，R7/R8 各一组）；落刀批重跑 §4.5 触发面核对并贴真输出。
