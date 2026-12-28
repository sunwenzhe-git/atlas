# atlas 共享契约 — 目录布局与 role 语义

> atlas 产物在目标项目中的落点约定。各环按路径引用 `.atlas/shared/layout.md`。
>
> **资产根（2026-10-26，`RFC-20261026-01`）**：下文示例中的 `product/` 均为**默认资产根**。
> 项目可在根 `atlas.config.yaml` 声明 `layout.assets_root`（默认 `product`）与可选
> `layout.adr`（默认 `<assets_root>/adr`）；所有机器门、脚本、skill 契约一律经
> `_support/layout.py` 解析，不得各自写死。

## 1. 四个落点

| 落点 | 归属 | 是否被 `install.sh` 覆盖 |
|---|---|---|
| `<项目根>/.atlas/` | atlas **包产物**（共享契约、环契约、模板、适配器、刷新脚本） | 会刷新（属包，非用户数据） |
| `<项目根>/<资产根>/`（默认 `product/`） | atlas **项目产物**（产品事实、E2E、设计档案、ADR） | **永不覆盖** |
| `<项目根>/.atlas/spec/structure/` | **结构事实**（抽取产物；结构环事实层（`paths:` 索引）） | 由结构环 / 刷新脚本维护 |
| `<项目根>/.atlas/spec/conventions/` | **约定类注入薄桩**（`testid.md` 为 E2E 环派生视图；`<topic>.md` 可在开户或日常开发增量沉淀） | `testid.md` 由 E2E 环维护；`<topic>.md` 按 §4.1 增量维护 |

### 1.1 资产根配置（`atlas.config.yaml`）

项目根新增（`install.sh` 首装写入，git 跟踪）：

```yaml
version: 1
layout:
  assets_root: product   # 文件存在时必填；项目相对 POSIX 路径；文件缺失时整体默认 product
  adr: docs/adr          # 可选；项目相对 POSIX 路径；缺省 <assets_root>/adr
```

- **解析顺序**：`atlas.config.yaml` 是唯一锚点；文件缺失 ⇒ 整体默认 `assets_root=product`、`adr=product/adr`（存量项目零变化）。
- **路径规则**：`assets_root` / `adr` 必须是项目根内相对 POSIX 路径；拒绝绝对路径、`..`、`.`、空段、`.atlas` / 项目根本身、引号 / `#` / 换行；symlink 解析后仍须落在项目根内。
- **v1 范围**：只开放 `assets_root` 与 `adr`；`stack-profile.yaml`、`facts/`（旧仓 `prd/`）、`e2e/`、`design.md`、`reviews/`、`atlas-reports/` 由 `assets_root` 派生。e2e 三路径仍可在 `stack-profile.yaml` 显式覆盖（既有机制）。
- **装配**：`atlas init` 首次安装可交互选择或 `--assets-root` / `--adr-dir`；`atlas update` 只读配置、绝不重新提示或换根。首装所选根不是 `product` 且默认 `product/` 已有 Atlas 资产 ⇒ 拒绝（双根风险）。
- **门禁**：配置缺失 ⇒ 默认值；非法配置 ⇒ `atlas_check` 单行 `项目布局配置` FAIL；目标目录缺失 / 为空 ⇒ 沿用三态 `SKIP`；配置根与默认 `product/` 同时有资产、或 `stack-profile.yaml` 的 e2e 三路径仍指向 `product/` 而配置根已存在 e2e ⇒ 首版 WARN。
- **模板**：`templates/stack-profile.yaml` 的 e2e 三路径用 `{{ASSETS_ROOT}}` 占位，由 `install.sh` 首装渲染，避免自定义根回落 `product/`。

- `.atlas/` 是包在本项目的唯一副本；平台 skill 目录里只放瘦桩 `SKILL.md`，指回 `.atlas/`。
- **`<assets_root>/requirements/`（需求条目，2026-11-22 登记 `RFC-20261122-03`；2026-11-24 扩三类 `RFC-20261124-01`；2026-12-02 增量节点归位 `RFC-20261202-01`）**：需求增量分两层——**base 节点是该需求的唯一最新事实**（初始需求，落 `<slug>/`）；**需求变更**落 `<base>/changes/<CHG-id>/`，**缺陷**落 `<base>/bugs/<BUG-id>/`，两类增量节点与 base 同构，各自有 `requirement.md`（确认稿 + 类型 + 关联需求 + 状态行）+ `items.md`（base 的 `items.md` 是该需求条目唯一最新事实；需求变更收口须将变更内容语义重写并入 base `requirement.md`（不自动追加 `## 变更 <CHG-id>` 节）并带来源 marker，新增条目并入 `items.md` 并同步 `条目总数`，变更节点自己的 `items.md` 为历史/在途 delta）+ `work/`（可选：初始需求 `需求PDF-全文.md` / 变更 `变更请求.md` / 缺陷 `缺陷报告.md`；变更/缺陷报告也可平放节点根，等价、并存判歧义）+ `record.json`（变更/缺陷节点必有）；状态机 候选→已确认→已拆→已收口，**状态行只表达单节点生命周期**，谱系收口是派生量（base + 全部变更节点 + 全部缺陷节点都收口才算），不写回状态行；**需求变更收口须将变更内容语义重写并入 base `requirement.md`（带来源 marker，不追加 delta 节）并把新增条目并入 `items.md`**；候选态 base 不允许挂变更或缺陷，基线状态须为已确认/已拆/已收口。`requirements/archive/<YYYY-MM>/` 为可选归档镜像 + 可选派生件 `work/目标态预览.md`（preview --out，派生投影非真相源，B3）（不强制，任务归档以 `.atlas/tasks/archive/` 为准）。**机器台账只允许三种节点根位置**：`<base>/record.json`（仅当 base 自身是旧顶层变更/缺陷）、`<base>/changes/<CHG-id>/record.json`、`<base>/bugs/<BUG-id>/record.json`；其它更深位置的 `record.json` 一律 FAIL。`changes/`、`bugs/` 已保留给节点，**不再作来源材料子目录**；旧来源材料一律 WARN 存量，新来源材料写 `work/`。`changes/<项>/requirement.md` 且类型=需求变更才是变更节点；`bugs/<项>/requirement.md` 且类型=缺陷才是缺陷节点；有目录无节点 `requirement.md` ⇒ 旧来源材料 WARN；symlink / 类型与容器交叉 ⇒ FAIL。关联用稳定 `<slug>#R-NN`（含 `/changes/<CHG>`、`/bugs/<BUG>` 节点路径），slug / CHG-id / BUG-id 均不复用。登记 = `requirements/_index.md`（派生导航视图，非真相源、不作判据输入；新增「父需求」列，变更节点与缺陷节点各占一行）。**base 落点保持扁平（2026-11-28，`RFC-20261128-01`）**：一个 base 恰一个 `<slug>/`，多域与单域需求同构（区别只在 `affected_domains` 数量），**不按域物理嵌套**进 `facts/` 域产品事实目录——需求影响域产品事实但不属于；变更/缺陷是 base 内部节点，不是第二份 base。执行层 `plan --requirement` 落点模式从这里领取（卡持引用、正文不复制）；域级/全局产品事实（原称域级/项目 PRD）是长期应然登记，与需求增量分层。细则见 `rings/facts/reference.md` §12（多域影响与事实快照 = §12.6–§12.9；增量节点谱系 = §12.10）。
- **`product/adr/`（架构决策记录，2026-10-13 登记）**：项目级长效架构裁决，默认落点为 `product/adr/NNNN-<slug>.md`；可由 `layout.adr` 覆盖。按需落笔，永不覆盖。跨需求长效架构决策归此；需求内微观取舍归域级产品事实。
- **`product/design.md`（已退役，2026-12-09，`REVIEW-20261209-01`）**：原视觉设计档案（2026-10-08 登记 `#182`，写者 = frontend-design skill），随 frontend-design skill 全退役连带移除——零现役消费者（试跑仓从未产出该档案，对账门恒 SKIP）。atlas 不再生产、不再消费；原只读触点两个（走查单确认门前对照视觉方向 + detect 豁免 ⇔ `.impeccable/config.json` 双向对账门）随之失效。存量副本中的 design.md 为无害孤儿文件。
- **结构事实落 `.atlas/spec/structure/`**：既是项目级事实，又能被 执行层 任务**原生注入**消费。仅 `tour.md`（`paths: ['**']`）与 `domains/<domain>.md`（域 globs）带 `paths:`；其余事实文档无 `paths`、按需 Read。
- **testid 薄桩落 `.atlas/spec/conventions/`**：`testid.md` 带 `paths:`（前端 app globs），供实现任务注入；它是**派生视图**（祈使句 + 指针 + 由**用例分片应然清单**派生的清单），命名规则正文归 E2E 环契约。
- **`product/prototype/`（已退役，E1 = 2026-09-27 `3508 §92`；2026-09-30 目录删除）**：atlas 不再消费。页面标识（slug）与「页 ↔ 真实路由」映射的真相源 = `product/e2e/e2e-index.md` 页面表（`rings/e2e/reference.md` §3.1）。
- **两套 `reviews/` 不同角色（2026-09-26 补，不要混用）**：
  - `product/reviews/<日期>-<主题>/` = **人机协同收集的「缺口清单 / 修订批次」**（无需求卡的应然资产修订，`3507 P2`）；`calibration.jsonl` 也在此。
  - `product/<环>/reviews/<日期>-<范围>/` = **独立审查报告**（机器/审查者产出：`README.md` + `review.json` + `inputs/`），落点归该环自己的产物目录。
  - `product/e2e/reviews/console/` = **人工评审账本**（append-only；语义 = 人复核**执行结果**符合业务预期）。与机器审查（**设计期**语义门）分开，以免「谁判的」模糊。
- **E2E 用例评审控制台是随包工具**（`.atlas/scripts/e2e_console.py` + `.atlas/templates/e2e/console/`）：项目侧只落它的运行时产物（账本 `product/e2e/reviews/console/`，append-only），**本体不进 `product/`**（`rings/e2e/reference.md` §10.1）。
- **根级运行证据归档 `.atlas-evidence/`（运行产物，2026-11-04 登记 `RFC-20261104-01` S1）**：E2E 证据面（`trace.zip` / `test-failed-*.png` / `*.webm`）在 pre-run / fail / post-run 三点复制到 `<项目根>/.atlas-evidence/<run-id>/`，每份带 `manifest.json`；**只复制、不判定**，永不覆盖、不进 `scripts_hash`。写者 = `atlas_verify` / `e2e_console` / 生成物 `globalTeardown`（共用 `_support/evidence_archive.py`）；忽略行由生成器写根 `.gitignore`（`DESIGN.md` D183）。

## 2. 布局

> 下图以默认资产根 `product/` 为例；自定义时按 `atlas.config.yaml` 的 `layout.assets_root` 替换该层目录。

```
<项目根>/
├── README.md                       # A（技术栈/启动，可选）+ H（测试/运行，条件）
├── .atlas/                         # atlas 包（install.sh 装配）+ 执行层状态
│   ├── shared/ rings/ apply/ scripts/ validators/ ...   # 包产物
│   ├── tasks/<NN-slug>/            # 需求级：prd.md = 需求卡；atlas-apply.md / dispatch.md
│   ├── spec/structure/             # ★ 结构事实（抽取产物）
│   │   ├── _meta.json              #   机器：product / baseline / apps[] / domains[] / categories
│   │   ├── tour.md                 #   L1：paths ['**']
│   │   ├── domains/<domain>.md     #   L2：paths = 该域 globs
│   │   ├── global/{directory-map,routes}.md
│   │   └── {current,legacy}/<domain>/{apis,data-models}.md
│   └── spec/conventions/           # 约定类薄桩（出厂仅 testid.md；开户及日常可增量新增 <topic>.md）
│       └── testid.md               #   paths = 前端 app globs；正文归 E2E 环契约
├── .atlas-evidence/                # 运行证据归档（manifest + trace/png/webm；只复制不判定，已忽略）
├── .impeccable/                    # impeccable detect 配置（可选外部工具，atlas 不消费）
└── product/                        # atlas 项目级文档
    ├── adr/                        # NNNN-<slug>.md（项目级长效架构决策记录，按需落笔，永不覆盖）
    ├── requirements/               # 需求增量（base 扁平 <slug>/；变更下沉 changes/<CHG-id>/，缺陷下沉 bugs/<BUG-id>/；RFC-20261122-03/20261124-01/20261128-01/20261202-01）：<slug>/（requirement.md + items.md + 可选 work/；旧顶层变更/缺陷另有根级 record.json）+ <slug>/changes/<CHG-id>/（四件套）+ <slug>/bugs/<BUG-id>/（四件套）+ 可选 archive/<YYYY-MM>/
    ├── stack-profile.yaml          # 技术栈画像（字段契约见 stack-profile.md）
    ├── reviews/                    # <日期>-<主题>/（人工缺口清单 + plans/）+ calibration.jsonl（审查校准账本，append-only）
    ├── facts/                      # README.md（追溯总表）+ facts.md + <domain>-facts.md（旧仓 prd/ 兼容）
    │   └── reviews/                # <日期>-<范围>/ 独立审查报告（README.md + review.json + inputs/）
    # （prototype/ 已退役 E1 且于 2026-09-30 删除——新项目与存量均不再有此目录）
    └── e2e/                        # e2e-index.md + cases/<page>.md + scripts/<page>.<ext>
        └── reviews/                # 同上 + console/（人工评审账本）+ <日期>-acceptance-<域>/ / <日期>-first-run/ / <日期>-verify/（留痕，非审查报告）
```

## 3. role 语义

| role | 结构事实去向 | 说明 |
|---|---|---|
| `landing` | `.atlas/spec/structure/current/<domain>/` | 落地实现的事实 |
| `legacy` | `.atlas/spec/structure/legacy/<domain>/` | 事实来源（重构/存量项目才有） |

- 域清单见 `.atlas/spec/structure/_meta.json.domains`（机器）+ `tour.md` 域速查（人读）；structure 提议 →产品事实定稿回写。
- 同一 role 下有多个 app 时共用域级结构，域级文件内按 app 加小节 /「应用」列。
- 无 `role: legacy` 的 app 时，`legacy/` 整目录缺席。
- 绿地项目：可只有 `tour.md` + `_meta.json` 起步，域级随代码增长补齐。

## 4. 约定类分流（G / I 已移出）

- 编码规范（原 I 类）与 testid 约定（原 G 类）**不在 structure 环**；testid 约定**正文归 E2E 环契约**（`.atlas/rings/e2e/reference.md` §4），通用代码风格/编码规范仍归项目 linter/typecheck（D35）不由 atlas 收口。Atlas 管实现期纪律与可追溯性；项目特有的工程技术约定可按 §4.1 增量沉淀至 `.atlas/spec/conventions/<topic>.md`。
- testid 在 `<项目根>/.atlas/spec/conventions/testid.md` 落一份**派生薄桩**（祈使句 + 指针 + 由**用例分片应然清单**派生的 testid 清单），供 `atlas workflow dispatch` 注入到实现任务；它是派生视图，不复制命名规则词表。
- A（技术栈 + 启动，可选）与 H（测试 / 运行，条件）的真相源均为**项目根 `README.md`**，**不入 spec**（受控例外，见 §1；仅对应两节，过确认门）。

### 4.1 日常增量沉淀 `conventions/`（唯一真相源）

除开户全量补齐外，Agent 在日常开发或审查中允许直接向 `.atlas/spec/conventions/<topic>.md` 补充项目级技术约定（由 `validators/validate_structure.py` 守形态底线，不审语义）：

1. **何时触发**：同类踩坑/人类纠偏在实现或审查中复现 ≥ 2 次，或明确发现盲区且写不出来就会让后续 Agent 重复犯错；禁止为单次偶然实现写规则。
2. **三条禁区**：
   - **严禁写/改 `.atlas/spec/conventions/testid.md`**（归 E2E 环 `gen_testid_stub.py` 生成）；
   - **严禁写通用编码风格**（eslint / ruff / mypy / typecheck 能管的一律不入规范，守 D35）；
   - **严禁写业务需求或 AC**（业务规则走 `product/facts/` 与 `product/e2e/`）。
3. **写法与机器形态底线**：
   - `paths:` **必须写多行 YAML 块列表**（`- <glob>`），严禁流式数组与 `**` / `**/*` / `*` 通配逃逸；
   - 同主题优先合并进已有 `<topic>.md`，剥头正文控制在 **80 行以内**（超限会触发注入截断与 `WARN`）；
   - **反引号路径纪律**：正文反引号内只写真实存在的仓内源码/测试/同级文档路径（缺失会被 `来源可定位` 判 `FAIL`）；虚构反例或伪代码请放进 fenced 代码块。
4. **时机与覆盖确认**（本条为单源；`shared/closeout.md` 步骤 12 与 `rings/structure/reference.md` 只引本条，不复述）：
   - **必须在核验（`atlas workflow verify` 内含的独立审查）之前**完成落盘并随代码一并 `git add` 送审，禁止审查后、收口前补写暂存（审查后、`finish` 前补写会触发 `_scope_matches` `extra_other` 阻断收口）；
   - 新增 `<topic>.md` 可直接随本轮代码送审；**修改/覆盖已有 `<topic>.md`** 时须在会话中展示 diff 并获用户确认后落盘（`global-rules.md` §7）。
   - **约定同时是独立审查的输入**：`atlas review` 的派工单 / 自动 background 按范围文件路径列出命中的 `conventions/*.md` **指针**（`shared/independent-review.md` §10.1「约定对照」：审查者发现偏离约定可写 finding，但约定只是证据源、不是判级器；约定被改动弄过时 ⇒ 写 `warnings` 点名、不改约定文件）。

## 5. solution 根（多仓方案层，Phase 1）

当产品由多个独立 git 仓组成时，父目录可作为 **solution 根**：

```text
<solution 根>/
├── atlas.config.yaml
├── atlas.solution.yaml          # members / mode / assets / contracts
├── atlas.solution.lock.json
├── .atlas/                      # solution 层检查与任务编排（父级只读整合 + 窄写成员 .atlas/tasks 与成员 requirements/<task_slug>/）
├── <assets_root>/               # 父级产品事实/ E2E / stack-profile / 完整需求落点 requirements/<REQ-id>/（含可选 changes/<CHG-id>/ 与 bugs/<BUG-id>/）
└── <member>/                    # 成员仓：untracked、不 ignore、保留自己的 .git
```

- solution 根是独立 git 仓，只跟踪 Atlas 资产、清单、锁与父级产品事实；成员目录 **untracked 且不被任何 ignore 规则覆盖**。
- 禁止在 solution 根 `.gitignore` / `.ignore` / `.rgignore` / `.git/info/exclude` 命中成员；禁止 `status.showUntrackedFiles=no`；消费者统一 `--untracked-files=all` 并逐成员根过滤。
- 字段与命令契约见 `shared/solution.md`；Phase 1 只支持 `federated`；`unified` 与成员代码提交属 Phase 2，`import`/`export` 属 Phase 3，多 host / 跨仓图谱等增强属 Phase 4（可选）。
