# 产物落点与生命周期

Atlas 的产物**不散落**：每个文件都有唯一归属地、唯一写者、唯一覆盖策略。这一页回答三个每天都在被问到的问题 —— 东西放哪、谁能改、不用了怎么退役。

---

## 1. 四个落点

| 落点 | 归属 | `install.sh` 是否覆盖 |
|---|---|---|
| `<项目根>/.atlas/` | atlas **包产物**（共享契约、环契约、模板、适配器、校验器、刷新脚本） | 会刷新（属包，非用户数据） |
| `<项目根>/<资产根>/`（默认 `product/`） | atlas **项目产物**（需求落点、产品事实、E2E、ADR） | **永不覆盖** |
| `<项目根>/.atlas/spec/structure/` | **结构事实**（抽取产物；结构环事实层（`paths:` 索引）） | 由结构环 / 刷新脚本维护 |
| `<项目根>/.atlas/spec/conventions/` | **约定类注入薄桩**（`testid.md` 为 E2E 环派生视图；`<topic>.md` 可增量沉淀） | `testid.md` 由 E2E 环维护；`<topic>.md` 按 `shared/layout.md` §4.1 维护 |

默认资产根为 `product/`；项目可在根 `atlas.config.yaml` 的 `layout.assets_root` / `layout.adr` 声明自定义根（见 `.atlas/shared/layout.md` §1.1），下文示例均以默认根书写。

契约、校验器和脚本放在 `.atlas/`。项目技能按目录复制到宿主的技能目录（如 `.agents/skills/`），其中的 `SKILL.md` 引用 `.atlas/` 里的契约。

---

## 2. `product/` 布局（默认资产根）

```text
product/
├── stack-profile.yaml          # 技术栈画像（atlas 认识这个项目的唯一入口）
├── adr/                        # NNNN-<slug>.md 项目级长效架构决策（layout.adr 可覆盖）
├── requirements/               # 需求落点：base <slug>/（requirement.md + items.md + 可选 work/）；变更/缺陷节点下沉 changes/<CHG-id>/、bugs/<BUG-id>/
├── reviews/                    # <日期>-<主题>/ 缺口清单 + calibration.jsonl + <日期>-impl-review-<范围>/ / <日期>-design-review-<主题>/ 审查报告
├── facts/                      # README.md 追溯总表 + facts.md + <domain>-facts.md（旧仓 prd/ 兼容，atlas migrate facts 显式迁移）
│   └── reviews/                # 产品事实独立审查报告（README.md + review.json + inputs/）
└── e2e/                        # e2e-index.md + cases/<page>.md + scripts/<page>.<ext>
    └── reviews/                # E2E 独立审查报告 + console/ 人工评审账本（append-only）+ <日期>-acceptance-<域>/ / <日期>-first-run/ / <日期>-verify/ 留痕（非报告）
```

结构事实落 `.atlas/spec/structure/` —— 它既是项目级事实，又能被 执行层任务**原生注入**消费：

```text
.atlas/spec/structure/
├── _meta.json                  # 机器：product / baseline / apps[] / domains[] / categories
├── tour.md                     # L1：paths ['**']
├── domains/<domain>.md         # L2：paths = 该域 globs
├── global/{directory-map,routes}.md
└── {current,legacy}/<domain>/{apis,data-models}.md
```

`role` 决定事实去向：`landing` → `current/`（落地实现的事实）；`legacy` → `legacy/`（事实来源，重构 / 存量项目才有 —— 没有 `legacy` app 时整个目录缺席）。同一 role 下有多个 app 时共用域级结构，域级文件内按 app 加小节。

---

## 3. `reviews/` 的几种角色不要混用

| 目录 | 语义 | 产出者 |
|---|---|---|
| `<资产根>/reviews/<日期>-<主题>/` | 人机协同收集的**缺口清单 / 修订批次**（无需求卡的应然资产修订）；`calibration.jsonl` 也在此 | 人 + agent |
| `<资产根>/facts/reviews/<日期>-<范围>/`、`<资产根>/e2e/reviews/<日期>-<范围>/` | 产品事实 / E2E 用例的**独立审查报告**（`README.md` + `review.json` + `inputs/`） | 审查者 |
| `<资产根>/reviews/<日期>-impl-review-<范围>/`、`<资产根>/reviews/<日期>-design-review-<主题>/` | 实现代码 / 设计决策的**独立审查报告**（实例 ⑤ / ④） | 审查者 / `atlas review` |
| `<资产根>/e2e/reviews/console/` | **人工评审账本**（append-only；语义 = 人复核**执行结果**符合业务预期） | 人（控制台提交） |

`<日期>-acceptance-<域>/`、`<日期>-first-run/`、`<日期>-verify/` 是留痕目录，不是审查报告。分开只有一个理由：**「谁判的」不能模糊**。

---

## 4. 产物生命周期：生 / 变 / 迁 / 死

| 态 | 纪律 |
|---|---|
| **生** | 先定应然再实现（`apply` 前置），不写空壳占位 |
| **变** | 单一真相源：同一信息只保留一处正文，其余全是指针 |
| **迁** | 真相源迁移是**一等事件**：登记迁移史 + 迁移仪式 = **完备性对账**（新源 ⊇ 旧源迁移基线集），过了才算迁完 |
| **死** | 退役三件套 + 传播义务（下节） |

### 退役三件套（硬）

1. **声明两档**：每个受影响项明确归入**删除** / **失义**（产物或规则失去宿主但要求仍在）。**无冻结档** —— 退役即删、历史归 git；工作树里留档等于留一个漂移面。
2. **迁移与失义清单**：逐项覆盖七类面 —— **状态标签 / 输入链 / 门 / 校验器 / 模板 / 装配项 / 规则**。其中「规则」最容易漏：一个环被删掉后，它承载的规则会失去宿主，而**没有任何检查会发现** ⇒ 失义项只有两种处置：**归位**（写进新宿主的契约）或**明确作废**（写明理由）。
3. **传播义务**：**回灌完成前，退役不算结束** —— 防复活属退役本体，不是后续事项。

### 状态标签带纪元

流水线级变更定义**纪元**；旧标签按映射表转义为**历史终态**，存量合法、不再产生。当前纪元 **E1**。

---

## 5. 装配版本戳

`install.sh` 装配完成时对源包算内容摘要，落 `<项目根>/.atlas/VERSION`；副本侧 `atlas_check` 周期重算并比对，不一致即 `WARN`（源包已前进 / 落后于装配态，重装前先回灌对账）。

**不依赖 git**：摘要直接探测内容漂移 —— 比版本号更贴「对账」的本意。
