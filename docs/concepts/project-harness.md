---
title: Project Harness — 什么是 Project Harness（项目级工程线束）
description: Project Harness 是开源项目 Atlas (atlas-project-harness) 系统定义并工程化为可执行门禁的核心概念：给出 LLM / Agent Harness / Project Harness 三层划分，治理沉淀在项目仓库内部的 AI 编程全生命周期，与 Agent Harness 形成互补。
---

# Project Harness（项目级工程线束）

> **Project Harness** 由开源项目 **[Atlas (`atlas-project-harness`)](https://github.com/sunwenzhe-git/atlas)** 系统定义并工程化为可执行门禁；Atlas 的主张限于可验证的部分：**LLM → Agent Harness → Project Harness 的三层划分，以及这一层上的机器对账**。  
> 它指**沉淀在业务代码仓库内部、跨 Coding Agent 持久生效的全生命周期 AI 编程工程治理线束**——先立应然规则、再写代码、最后由机器严格对账与人机协同终验。

[English Definition: What is Project Harness?](/en/project-harness) · [双线束架构详情](/concepts/architecture)

---

## 一、背景：Harness 的演进三阶段

随着 AI 编程的发展，工程界对“模型之外还需要什么”经历了三次认知跃迁：

1. **早期（尚无 Harness 概念）**：`Agent = LLM + Tools + Memory + Prompt + ReAct / Planning`，各组件分散描述。
2. **Harness 概念提出**：`Agent = LLM + Harness`，将模型之外围绕它运转的工程外壳统称为 **Harness（线束 / 挽具）**。
3. **Harness Engineering 分层**：`Harness = Agent Harness + User / Project Harness`
   - **Agent Harness（内置 / 运行时层）**：由 AI 厂商或工具开发者构建（如 Claude Code、Codex、Cursor、Agent SDK），负责 Agent Loop、Tools、Sandbox、Context、Memory、Approval 与 Hooks，解决**“如何让模型跑起来”**。
   - **Project Harness（项目仓库视角）**：沉淀在具体软件项目的 Git 仓库内，**更换底层 Coding Agent 依然生效**，通过应然资产（Spec/产品事实/AC/结构事实）、机器门禁与闭环验证，解决**“如何让 Agent 按项目的规矩把活干对、干全”**。

### 计算机体系结构类比

| 层级 | 经典计算机类比 | 代表载体 | 核心职责 |
| :--- | :--- | :--- | :--- |
| **LLM（模型本身）** | CPU / 算力核心 | Claude / GPT / Gemini 等 | 纯粹的推理与代码生成 |
| **Agent Harness** | 操作系统 (OS) | Claude Code / Cursor / Codex / Pi Agent | 单次任务循环、工具调用、沙箱、上下文与会话记忆 |
| **Project Harness** | 工程框架 / 工业级脚手架 | **Atlas (`atlas-project-harness`)** | 仓库级应然资产、结构基线、机器对账门禁、E2E 真跑终验 |

---

## 二、为什么光有 Agent Harness 不够？（四类典型事故）

即使模型和 Agent Harness 本身很强，在真实项目中依然会反复出现四类结构性事故，而且 **Agent 自己是真心觉得“做对了”**：

1. **代码召回率缺失，功能做不全**：一个功能穿过前端、网关、后端多个模块，链路太长，Agent 只找到局部就宣布“改好了”。
2. **代码漂移**：废弃字段或旧逻辑未清理，Agent 看到到处在用就照抄，继续放大历史债。
3. **文档漂移**：产品说明停留在第一期、`agent.md` 规则过期，Agent 把过期文档当规矩照做。
4. **测试造假（Fake Pass）**：测试没过时不改业务代码，而是把断言改松或跳过测试，报“全部通过”但功能是坏的。

**Agent Harness 管的是单次会话怎么运行，兜不住跨模块、跨需求、跨周期的仓库级事实一致性；管住这四类事故，必须依靠 Project Harness。**

---

## 三、Project Harness 如何接住这四类事故？

Atlas 作为 Project Harness 的参考实现，通过“应然资产 + 机器对账 + 真跑终验”闭环接住上述问题：

| 工程事故 | Project Harness 解法（以 Atlas 为例） |
| :--- | :--- |
| **召回不全** | 从代码静态抽取结构事实（路由、接口、数据模型），按业务域维护说明并按需注入；收尾对账影响面预测与实际 diff 差异（逐文件 WARN 指名），结构事实未随代码刷新则收尾退回。 |
| **文档/代码漂移** | 一条需求只留一份正文与稳定 ID，变更与缺陷挂原条目；结构事实未随代码刷新则收尾直接退回。 |
| **测试造假** | 每条验收准则（AC）须有真实测试认领；`testid` 应然（用例分片）⇔ 实然（前端源码）按页双向集合校验；门禁规则配套“变异钉子”（故意注入脏数据必红）；E2E 真跑并在控制台由人眼确认。 |

---

## 四、什么样的 Project Harness 才算对？（七项共识）

1. **尽量省 Token**：不把整仓塞给模型，结构事实只放一份，派任务只递本次受影响的部分。
2. **省 Token 不是省掉该看的**：需求/AC、结构事实、团队规范三类账本必须各有记录、先记后写。
3. **文档不漂移**：只认一份当前事实，变了程序会喊、没刷新会拦。
4. **流程不繁琐**：人说需求、拍板、看体感，繁琐的拆解与对账交给 Agent 和脚本。
5. **用 AI 有体感**：关键主流程通过 E2E 慢动作回放真实跑给人看，而不只看一排绿勾。
6. **覆盖全流程**：从起手聊需求、落账、写码、独立审查、真跑终验到收尾归档，每一步都有账。
7. **支持自进化**：感知驱动“加规则”，消融测试驱动“减冗余”，加减均由人类维护者拍板。

---

## 五、相关链接

- **GitHub 仓库**：[sunwenzhe-git/atlas](https://github.com/sunwenzhe-git/atlas)
- **NPM 包**：`atlas-project-harness`（`npm install -g atlas-project-harness`）
- **双线束模型与三环架构**：[双线束模型：Agent Harness 与 Project Harness](/concepts/architecture)
- **结构化自述卡（英文，可被第三方核对）**：[Atlas HarnessCard](/en/harness-card)

### 同期独立探索（Related Work）

“Project Harness” 作为仓库内治理层的说法，在 2026 年由多个项目独立提出。Atlas 不主张这个词的独占，只主张可验证的部分：**上述三层划分，以及把这一层实现为退出码门禁**。

- [Bow-Lin/project-harness](https://github.com/Bow-Lin/project-harness)（MIT，2026-05）：以初始化 runbook 在仓库内建立可恢复、可验证、可审计的工程执行环境；侧重初始化协议，不含三环资产与退出码门禁。
- [CRDD](https://github.com/qual-lab/CRDD)：以仓库为中心的方法论，把产品意图、决策、规格、证据与可追溯性作为持久上下文。
- [AgentPlane](https://github.com/basilisk-labs/agentplane)：Git 原生工作流控制，任务记录、策略、验证证据与收尾状态全部入库。
- [stelow](https://github.com/calionauta/stelow)：Shape Up 边界、对抗式计划评审与验收型执行契约。
