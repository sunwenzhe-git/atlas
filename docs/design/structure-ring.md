---
title: 结构环设计
description: 第一环：读代码产出实然结构事实，落 .atlas/spec/structure/，既是项目级事实又能被 `atlas workflow dispatch` 注入；适配器 regex 抽取 + 多信号投票候选域；外部 AST 图谱已 D202 退役，语义透镜（FRAS）为可选影响面基准（atlas 只读不产，未维护即 not_ready），基线新鲜度由收口显式刷新承担。
---

# 结构环设计

> **第一环。**读代码产出**结构事实**，直接落 `.atlas/spec/structure/`——同一份既是项目级事实（产品事实/ E2E 按需读取），又能被 执行层任务**原生注入**消费。
>
> 口号：**只做足够支撑下游（产品事实/ E2E）的上下文**，绝不重做一套文档工厂。契约正文位于 `.atlas/rings/structure/reference.md`，本页是设计依据。

---

## 一、边界

**本环只产结构事实**；产品事实、测试用例、需求都不在本环产出，越界即失败。

**与产品事实环解耦但有序**：本环先跑、**提议候选域**；产品事实读本环产物并**定稿域**。两者**不自动互相触发**。

---

## 二、结构事实：全局层 + 域级层

| # | 类别 | 层 | 落点 |
|---|---|---|---|
| A（可选） | 技术栈 + 启动方式 | — | 项目根 `README.md`（不入 spec） |
| B | 目录与模块地图（含域 → 模块映射） | 全局 | `global/directory-map.md` |
| C | 路由与页面清单（全站总表，带「域」列） | 全局 | `global/routes.md` |
| D（条件） | 接口清单；有机器可读描述时只记真相源入口 | 域级 | `{role}/<domain>/apis.md` |
| E | 数据模型清单 | 域级 | `{role}/<domain>/data-models.md` |
| H（条件） | 测试现状与运行方式 | — | 项目根 `README.md`（不入 spec） |

**约定 / 事实二分**是本环的地基：

- **约定 / 决策类**（A 的选型、B 的语义部分）：人 / Agent 撰写；
- **事实类**（B / C / D / E 里可枚举的部分）：**适配器脚本从代码抽取**，可重复运行、不漂；
- **绿地友好**：没代码就没有事实——事实随代码由适配器补齐，不是「没建完」。

---

## 三、语义透镜（FRAS）与影响面基准

结构适配器负责枚举源码中的事实，候选域由多种信号共同决定。项目维护的 `cognition.fras` 用于识别潜在影响面和结构召回，不参与事实枚举或域划分。

### 3.1 事实抽取与影响分析的分工

- **痛点**：传统适配器靠 `os.walk` + 正则遍历源码。在现代工程（文件式路由、AST 别名导入、动态路由）里经常**抽 0 条**，抽取只好靠 Agent 肉眼通读，浪费大量上下文 Token。
- **历史**（2026-10-05 图谱批 → 2026-11-19 D202 退役）：外部 AST 图谱双通道（`--backend graph|regex`）曾作为抽取增强；前后端双场实测证明调用边对现代工程全线失效后退役。`--backend` 旗标与 cgc 兼容 shim 已移除（2026-12-08 退役收尾），适配器统一走 regex 枚举，输出 `backend: regex` 恒定。
- **语义透镜**：代码定位改走两级 cognition.fras 业务说明的反向 1-hop 反查（`adapters/_graph.py`，接触面见 `shared/stack-profile.md` §3.6）——给影响面推导供候选，不给抽取供枚举；透镜行由采纳仓 AOCI 管线 / 人工维护，atlas 只读不产。
- **确定性铁律**：枚举排序固定、输出无时间戳，同一代码态重跑**字节级一致**（对账门的存在前提）。

### 3.2 候选域提议：从人工猜测 → 多信号投票聚类

- **痛点**：结构抽取第一步要从散乱代码里「提议候选域」供产品事实定稿。靠目录名启发式人工猜测，面对扁平目录或跨目录调用时主观且易误判。
- **多信号投票**（实现口径，`rings/structure/reference.md` §2.1）：信号 = 路由 / 页面目录簇 · 模块 / 目录簇 · 数据表 / 模型命名簇 · 接口路径前缀簇；跨域或信号冲突的域标「信号冲突」，由产品事实定稿。**不走调用拓扑聚类**——`DESIGN.md` D77 ① 明文否掉；外部图谱时代实测 JSX 渲染引用不产生调用边，调用拓扑对组件世界也不成图。

### 3.3 事实新鲜度：显式刷新 + 收口新鲜度门

- **痛点**：结构文档生成后极易随代码演进腐化；若起常驻后台 watcher，watcher 又容易静默挂掉或漏事件。
- **显式刷新**：实现完成后、收口前运行 `python3 .atlas/scripts/refresh_structure.py --root . --chain`。检查输出并处理漂移，`finish` 会核对结构事实的新鲜度。
- **基线冻结**：`_meta.json.baseline.index_digest` 记录根仓暂存代码摘要，排除 Atlas 产物和资产目录。只提交结构账本不要求重刷；旧版没有摘要时仍核对 `baseline.commit` 和 HEAD。纯暂存不阻止刷新，半暂存仍阻止收口。`--chain` 无漂移且四前置满足时自动推进，有漂移冻结待终审；显式 `--apply` 零变化承诺不推进，`--advance-baseline` 显式越过。

### 3.4 结构事实向下游贯通：影响面推导 + 对账门

- **影响面推导**：`scripts/impact_report.py` 基于两级 `cognition.fras` 的 R 边做反向 1-hop 单跳反查（path 级、排序去重），产出 `impact.json` 候选面（advisory 基准；未维护透镜 ⇒ 退出码 3 `not_ready`，预测集退化需求卡声明集）。多跳传递面归 agent 语义判断，机器只给候选。
- **对账闭环**：在 apply / 收口阶段，由 `impact_reconcile.py` 执行双向对账门（预测影响面 vs 实际 `git diff`），漏改或基准漂移显式报警，完成「结构基准 ↔ 代码实现 ↔ 变更收口」的闭环。

> 语义透镜的更多工程设计见 [语义透镜 (FRAS)](/innovations/code-graph)。

---

## 四、legacy / current 分层

- `current/`：`role: landing` 的 app 的事实（落地实现）；
- `legacy/`：`role: legacy` 的 app（事实来源，重构 / 存量项目才有——没有 legacy app 时整个目录缺席）；
- 域级按 `<domain>/` 分目录，每域两份（apis / data-models）；同域多 app 共用，按 app 加小节。

---

## 五、落点与注入

| 内容 | 落点 |
|---|---|
| B / C（全局事实） | `global/`（pull-only，无 `paths`，由 `tour.md` 链接） |
| D / E（域级事实） | `{current,legacy}/<domain>/`（pull-only，由 `domains/<d>.md` 链接） |
| 注入指针 | `tour.md`（L1，`paths ['**']`）+ `domains/<domain>.md`（L2，域 globs） |
| 域清单 | `_meta.json.domains`（机器）+ `tour.md` 域速查表（人读）；产品事实定稿后回写 |
| A / H | 项目根 `README.md`（受控例外） |

```text
<项目根>/
├── README.md                       # A（技术栈/启动，可选）+ H（测试/运行，条件）
├── .atlas/spec/structure/
│   ├── _meta.json                  # 机器：product / baseline / apps[] / domains[] / categories
│   ├── tour.md                     # L1：paths ['**']
│   ├── domains/<domain>.md         # L2：paths = 域 globs
│   ├── global/                     # directory-map / routes
│   └── {current,legacy}/<domain>/  # apis / data-models
├── .adapter-out/                   # 适配器提取中间件（.gitignore，不入库）
├── .atlas/                         # atlas 包（含 adapters/_graph.py、scripts/impact_report.py）
└── product/                        # prd / e2e
```

**为什么落 `.atlas/spec/structure/`**：这是 执行层的任务上下文注入层——`tour.md` 与 `domains/<d>.md` 带 `paths:`，执行层任务会**原生注入**对应片段；其余文件按需 Read。

---

## 六、适配器与接线

- 适配器**只产 JSON、不写文档**；契约正文唯一落 `.atlas/shared/stack-profile.md`。适配器按事实类别命名（`routes` / `api` / `models` / `tests`），**框架识别收在适配器内部**——核心代码不认识任何具体框架。
- **接线判据**——满足其一才接：① **聚合价值**（事实散落多处、源难以直接读）；② **第三方对账方**（存在需要与该事实对账的另一工件）。两者皆无 ⇒ 源即真相，不接（抽取即拷贝，拷贝即漂移面）。
- **现况（三接）**：`routes` / `api` / `models` 已接线——适配器输出 = 确定性集合，`structure ↔ 代码` 对账从「缺口」转为「配门」（重跑适配器 → 刷新 → 差集 = 待更新面）；`tests` 不接（源即真相）。
- **事实区自动渲染**：`refresh_structure.py --apply` 读 `.adapter-out/*.json` 自动重写事实区表——行键级单元格合并（适配器填可枚举列、既有行语义列保留、消失行移除），无 `.adapter-out/` 时跳过。

---

## 七、维护：事实区与语义区两条通道

| 通道 | 谁跑 | 何时 | 覆盖 |
|---|---|---|---|
| **语义** | 结构环语义区（AI / 人工） | 收口后按需 | 经验 / 规范 / 坑（`atlas:facts` 标记**外**） |
| **事实** | `refresh_structure.py`（读适配器 → 填 `atlas:facts` 区 → 推进基线） | 显式 `--chain`（收口前或在 CI 中）或手动 | 表 / 字段 / 路由 / 接口（标记**内**） |

事实区由脚本刷新，语义区由 Agent 维护。任务归档不会自动触发刷新。
