---
layout: home
description: Atlas 把需求、验收标准、测试和审查记录放进 Git 仓库。了解如何接入已有项目、建立新项目基线，以及验证第一条需求。

hero:
  name: Atlas
  text: AI 编程的 Project Harness
  tagline: 从一条需求追到改动、测试和审查记录。换个 Agent，团队仍然知道为什么改、怎样才算交付。
  image:
    src: /images/e2e-console.png
    alt: Atlas E2E 用例评审控制台
  actions:
    - theme: brand
      text: 快速开始
      link: /guide/quick-start
    - theme: alt
      text: 接入已有项目
      link: /guide/legacy-adoption
    - theme: alt
      text: 什么是 Project Harness？
      link: /concepts/project-harness

features:
  - title: 写代码之前，先说清验收标准
    details: 把需求拆成可以核对的条目，标出要改变的业务规则。已有功能沿用项目记录，减少每次换会话都要重讲的背景。
    link: /guide/quick-start#first-task
    linkText: 跟一条需求走一遍
  - title: 写完之后，让独立审查者核对
    details: 把需求原文、确认稿和实际改动放在一起。声明了任务路径时，审查者还能看到哪些文件改出了范围。
    link: /concepts/review
    linkText: 看审查如何进行
  - title: 交付之前，看真实应用怎么跑
    details: 在本地浏览器里看脚本操作，检查页面交互。脚本通过后再记录人工评审，相关内容变化时能识别过期记录。
    link: /innovations/e2e-console
    linkText: 了解评审控制台
---

<div class="vp-doc" style="max-width: 960px; margin: 40px auto; padding: 0 24px;">

## 「保存成功」之后，刷新页面试试

假设用户改了昵称，页面弹出「保存成功」，刷新后却又变回旧名字。要发现这个问题，团队需要事先约定**哪一步才算成功**，并能查到这一步有没有执行。

| 你想知道 | 在 Atlas 里查什么 |
|---|---|
| 需求怎么定的？ | [产品事实与验收标准](/concepts/rings)：保存后重新打开个人资料页，仍显示新昵称。 |
| 测试验证了什么？ | [结果断言](/innovations/assertions)：重新读取资料，比较实际昵称和期望值，不能只看提示。 |
| 这次真的跑了吗？ | [检查结果](/gates/iron-gates)：看关联用例的执行记录。快速检查没报错，不代表浏览器跑过。 |

## 从你的项目开始

在目标 Git 仓库根目录打开终端，准备好 Node.js 18+ 和 Python 3.10+：

```bash
npm install -g atlas-project-harness
atlas init
```

然后在 **Coding Agent 对话里**选择首次接入方式：已有代码用 `/atlas-apply adopt`，全新项目用 `/atlas-apply all`。和 Agent 核对应用路径和配置，建立项目基线，再回到终端运行 `atlas check --fast`。

- **多个独立 Git 仓库**：先看[多仓接入](/guide/solution)，由父仓管理清单和版本锁。
- **纯后端项目**：看[测试与验收标准对账](/guide/backend-test)，不需要为接口搭一个页面。
- **正在评估工具**：看[框架横评与选型](/guide/comparison)和[架构分工](/concepts/architecture)。

## 社区交流

[加入钉钉交流群](/guide/community) · [在 GitHub 反馈问题](https://github.com/sunwenzhe-git/atlas/issues) · [参与贡献](/guide/contributing) · [English overview](/en/)

</div>
