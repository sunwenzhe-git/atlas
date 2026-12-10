---
layout: home

hero:
  name: Atlas
  text: 践行 Project Harness 的全流程工作流
  tagline: “Coding Agent 有 Agent Harness，而项目全生命周期更需要 Project Harness。”——原创项目级治理引擎
  image:
    src: /images/e2e-console.png
    alt: Atlas E2E 控制台
  actions:
    - theme: brand
      text: 🚀 30 秒快速上手
      link: /guide/quick-start
    - theme: alt
      text: 📊 主流框架横评与选型
      link: /guide/comparison
    - theme: alt
      text: ⚡ 查看创新设计
      link: /innovations/e2e-console

features:
  - icon: 🎯
    title: 应然资产先行 (Spec-Driven)
    details: 坚决杜绝“盲写代码、事后补文档”。需求提出后先由 apply 编译进 PRD 与 E2E 资产，先定规则再动手。
  - icon: 🖥️
    title: E2E 用例评审控制台
    details: 纯标准库本地服务，带 500ms 慢动作弹窗回放。执行绿灯才解锁人工 Review，单写者原子提交账本。
  - icon: 🕸️
    title: 语义透镜 (FRAS) 影响面反查
    details: 仓内两级语义行（cognition.fras）反向一跳反查，影响面候选有据可查；无透镜诚实 not_ready，收口对账兜底。
  - icon: 🔨
    title: 变异证明 (Mutation Proving)
    details: 拒绝形同虚设的假门禁。每条机器规则都配一组注入脏数据的变异钉子（M 系列，编号已到 M93）：正常数据 PASS + 脏数据必红，双向核对通过才准入网。
  - icon: 🛡️
    title: 实例 ⑤ 只读独立审查
    details: 独立进程只读 diff 审查，按“应审 N / 实审 M”对账，防止大模型跳过文件、少审漏审。
  - icon: 🔒
    title: 纯 Git 原生单源
    details: 不绑定任何笔记软件或私有平台。契约、门禁、用例与规则全部活在业务 Git 仓库内，开箱即用。
  - icon: 🚦
    title: 门禁四态与退出码纪律
    details: 逐门一行输出 ok / FAIL / WARN / SKIP，FAIL 硬阻断退出码 1；前置未就绪判定为 SKIP 并附原因，永不当绿灯放行。
  - icon: 📡
    title: 流水线自感知上报
    details: 规则与真实业务发生结构性冲突时不许静默绕过；结构化提炼现场后一键直推云端设计池，成熟结论再回填契约。
  - icon: 🧭
    title: 视觉面：版面结构断言
    details: 页面写几行骨架声明（筛选栏在表格上方），真跑量真实位置验关系成立——摆错当场红，精确指名。补上 E2E 对版面失明的空格（v0.5.0 beta）。
---

<div class="vp-doc" style="max-width: 960px; margin: 40px auto; padding: 0 24px;">

## 💡 为什么开发者选择 Atlas？

在纯粹依赖 Agent 自由发挥的 AI 辅助编程（Vibe Coding）中，开发者普遍会遇到难以逾越的工程陷阱：

| 自由放养的传统 Vibe Coding | 🛡️ Atlas 应然资产治理与机器门禁 |
|---|---|
| **上下文失忆**：会话一压缩，模型遗忘历史决策，反复推翻既有架构 | **单一真相源**：项目级 PRD 锁死业务规则，新会话一秒读懂系统边界 |
| **“伪完成”幻觉**：仅凭前端组件和 Toast 自证成功，数据根本没落盘 | **有头慢动作控制台**：慢速真实弹窗回放，刷新复断言，眼见为实 |
| **单源事实坍塌**：接口契约、代码实现与测试用例散落各处，修 A 坏 B | **双向机器对账门**：testid 实然 ⇔ 应然集合严格相等，多写漏写一票否决 |
| **形式主义自审**：同一个 Agent 自写自审，永远是一团和气的“毫无问题” | **独立审查架构**：跨进程隔离、只审不改、N/M 评审文件数强对账 |

---

## ⚡ 极速开始：只需两行

```bash
# 1. 全局安装 CLI
npm install -g atlas-project-harness

# 2. 进入项目目录一键装配
cd your-project && atlas init
```

> **平滑升级与刷新**：
> - 升级全局 CLI：`atlas upgrade`（升级当前正在运行的那份安装，按它所在的 npm prefix 装；不会去改系统目录里的另一份，也不建议 sudo）；
> - 刷新项目工程线束：`atlas update`（安全刷新 `.atlas/` 资产与平台 Skills，业务代码与配置严格保护）。
>
> **日常开发工作流**：通过 `atlas workflow`（或直接在对话中用大白话提需求）即可串联计划、最小上下文派工、独立审查与收口；需求收口前显式刷新结构事实并跑完独立审查，零手动对账负担！

---

## 💬 社区与交流群

加入 Atlas 官方钉钉交流群，探讨 AI 编程与 Project Harness 实践、交流工作流落地经验、反馈真实业务场景：

<div align="center" style="margin: 28px 0;">
  <a href="https://qr.dingtalk.com/action/joingroup?code=v1,k1,wnhPdhM5jGAW/bvbixua4P0eUPQGBoodsrdcpLeOEG1uRVJIwrSsXmL8oFqU5ajJ&_dt_no_comment=1&origin=1" target="_blank" style="text-decoration: none;">
    <img src="/images/atlas-dingtalk-group.png" alt="Atlas 钉钉交流群" width="240" style="border-radius: 8px; box-shadow: 0 4px 16px rgba(0,0,0,0.08); display: inline-block;" />
  </a>
  <p style="margin-top: 12px; color: var(--vp-c-text-2); font-size: 14px;">
    📱 钉钉扫码，或 <a href="https://qr.dingtalk.com/action/joingroup?code=v1,k1,wnhPdhM5jGAW/bvbixua4P0eUPQGBoodsrdcpLeOEG1uRVJIwrSsXmL8oFqU5ajJ&_dt_no_comment=1&origin=1" target="_blank">点击此处直接唤起入群</a>（二维码永久有效）
  </p>
</div>

</div>
