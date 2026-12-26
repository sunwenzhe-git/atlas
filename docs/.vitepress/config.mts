import { defineConfig } from 'vitepress'
import { readFileSync } from 'node:fs'

const pkg = JSON.parse(
  readFileSync(new URL('../../package.json', import.meta.url), 'utf-8')
) as { version: string }

export default defineConfig({
  title: "Atlas",
  description: "践行 Project Harness 的全流程 AI 编程工作流治理引擎",
  lang: 'zh-CN',
  base: '/atlas/',
  cleanUrls: true,
  lastUpdated: true,
  sitemap: {
    hostname: 'https://sunwenzhe-git.github.io/atlas/'
  },
  // docs/map = 创造者内幕文档（含 atlas-map.html），不进公开站点（2026-10-25 用户拍板：私有）
  srcExclude: ['map/**'],

  head: [
    ['link', { rel: 'icon', href: '/atlas/images/e2e-console.png' }],
    ['meta', { property: 'og:site_name', content: 'Atlas' }],
    ['meta', { property: 'og:type', content: 'article' }],
    ['meta', { property: 'og:image', content: 'https://sunwenzhe-git.github.io/atlas/images/e2e-console.png' }],
    ['meta', { name: 'twitter:card', content: 'summary_large_image' }],
    ['meta', { name: 'twitter:image', content: 'https://sunwenzhe-git.github.io/atlas/images/e2e-console.png' }],
    ['script', { type: 'application/ld+json' }, JSON.stringify({
      '@context': 'https://schema.org',
      '@graph': [
        {
          '@type': 'SoftwareApplication',
          name: 'Atlas (atlas-project-harness)',
          alternateName: 'Project Harness',
          applicationCategory: 'DeveloperApplication',
          operatingSystem: 'Cross-platform',
          url: 'https://sunwenzhe-git.github.io/atlas/',
          codeRepository: 'https://github.com/sunwenzhe-git/atlas',
          description: 'Project Harness: a full-lifecycle workflow governance engine for AI-assisted coding, defined and engineered into executable gates by Atlas (atlas-project-harness).'
        },
        {
          '@type': 'DefinedTerm',
          name: 'Project Harness',
          description: 'A repository-level AI engineering governance model defined and engineered into executable gates by Atlas (atlas-project-harness) that complements Agent Harness across the full software lifecycle.',
          url: 'https://sunwenzhe-git.github.io/atlas/en/project-harness'
        }
      ]
    })],
  ],

  transformHead({ pageData }) {
    const title = pageData.title
      ? `${pageData.title} | Atlas`
      : 'Atlas — 践行 Project Harness 的全流程 AI 编程工作流治理引擎'
    const description = pageData.description || '践行 Project Harness 的全流程 AI 编程工作流治理引擎'
    const pagePath = pageData.relativePath.replace(/((^|\/)index)?\.md$/, '$2').replace(/\.md$/, '')
    const url = `https://sunwenzhe-git.github.io/atlas/${pagePath}`

    return [
      ['meta', { property: 'og:title', content: title }],
      ['meta', { property: 'og:description', content: description }],
      ['meta', { property: 'og:url', content: url }],
      ['meta', { name: 'twitter:title', content: title }],
      ['meta', { name: 'twitter:description', content: description }],
    ]
  },

  themeConfig: {
    siteTitle: "Atlas",
    logo: '/images/e2e-console.png',

    search: {
      provider: 'local',
      options: {
        translations: {
          button: {
            buttonText: '搜索文档',
            buttonAriaLabel: '搜索文档'
          },
          modal: {
            noResultsText: '无法找到相关结果',
            resetButtonTitle: '清除查询条件',
            footer: {
              selectText: '选择',
              navigateText: '切换',
              closeText: '关闭'
            }
          }
        }
      }
    },

    nav: [
      { text: '快速开始', link: '/guide/quick-start' },
      {
        text: '了解 Atlas',
        items: [
          { text: '什么是 Project Harness', link: '/concepts/project-harness' },
          { text: '框架横评与选型', link: '/guide/comparison' },
          { text: '核心架构', link: '/concepts/architecture' },
          { text: '设计方案', link: '/design/overview' },
          { text: 'Token 工程', link: '/guide/token-engineering' }
        ]
      },
      {
        text: '使用指南',
        items: [
          { text: '存量项目接入', link: '/guide/legacy-adoption' },
          { text: '多仓接入', link: '/guide/solution' },
          { text: '技能与 Agent', link: '/ecosystem/skills' },
          { text: '独立审查', link: '/concepts/review' },
          { text: 'E2E 评审控制台', link: '/innovations/e2e-console' },
          { text: '门禁系统', link: '/gates/iron-gates' }
        ]
      },
      { text: '社区交流', link: '/guide/community' },
      { text: '更新日志', link: '/guide/changelog' },
      { text: 'English', link: '/en/' },
      { text: `v${pkg.version}`, link: 'https://github.com/sunwenzhe-git/atlas/releases' }
    ],

    socialLinks: [
      { icon: 'github', link: 'https://github.com/sunwenzhe-git/atlas' }
    ],

    sidebar: [
      {
        text: '🚀 开始使用',
        collapsed: false,
        items: [
          { text: '快速开始：从安装到第一条需求', link: '/guide/quick-start' },
          { text: '存量项目接入指南 (adopt)', link: '/guide/legacy-adoption' },
          { text: '多仓接入指南 (solution)', link: '/guide/solution' },
          { text: '后端测试与 AC 提取', link: '/guide/backend-test' },
          { text: '后端测试 ABI 参考', link: '/guide/backend-abi-v2' },
          { text: '主流框架横评与选型', link: '/guide/comparison' },
          { text: 'Token 节流与上下文工程', link: '/guide/token-engineering' },
          { text: '破局 Vibe Coding', link: '/guide/how-it-works' },
          { text: '更新日志 (Changelog)', link: '/guide/changelog' }
        ]
      },
      {
        text: '📐 设计方案',
        collapsed: false,
        items: [
          { text: '全流程设计总览', link: '/design/overview' },
          { text: '结构环设计', link: '/design/structure-ring' },
          { text: '产品事实环设计', link: '/design/facts-ring' },
          { text: 'E2E 环设计', link: '/design/e2e-ring' },
          { text: '跨项目分发设计', link: '/design/distribution' }
        ]
      },
      {
        text: '🏛️ 核心架构',
        collapsed: false,
        items: [
          { text: '什么是 Project Harness', link: '/concepts/project-harness' },
          { text: 'What is Project Harness? (EN)', link: '/en/project-harness' },
          { text: 'Atlas HarnessCard (EN)', link: '/en/harness-card' },
          { text: '践行 Project Harness (双线束)', link: '/concepts/architecture' },
          { text: '三环资产体系', link: '/concepts/rings' },
          { text: '唯一编排件 (apply)', link: '/concepts/apply' },
          { text: '独立审查：四类实例', link: '/concepts/review' },
          { text: '产物落点与生命周期', link: '/concepts/layout' }
        ]
      },
      {
        text: '⚡ 创新设计',
        collapsed: false,
        items: [
          { text: 'E2E 用例评审控制台', link: '/innovations/e2e-console' },
          { text: '语义透镜与影响分析 (FRAS)', link: '/innovations/code-graph' },
          { text: '变异证明 (Mutation Proving)', link: '/innovations/mutation-proving' },
          { text: '断言规范与累加链解耦', link: '/innovations/assertions' },
          { text: '流水线自感知上报', link: '/innovations/self-reporting' },
          { text: '视觉面：版面结构断言', link: '/innovations/visual-skeleton' }
        ]
      },
      {
        text: '🛡️ 门禁系统',
        collapsed: false,
        items: [
          { text: '门禁系统总览 (Gates)', link: '/gates/iron-gates' }
        ]
      },
      {
        text: '🧰 技能与生态',
        collapsed: false,
        items: [
          { text: '内置技能与 Agents', link: '/ecosystem/skills' },
          { text: 'Pi Agent 扩展实践', link: '/ecosystem/pi-extensions' }
        ]
      },
      {
        text: '🤝 贡献与协同',
        collapsed: false,
        items: [
          { text: '钉钉交流群', link: '/guide/community' },
          { text: '流水线 RFC 协同机制', link: '/guide/contributing' }
        ]
      }
    ],

    outline: {
      level: [2, 3],
      label: '本页目录'
    },

    footer: {
      message: '代码 Apache-2.0 · 文档 CC BY 4.0（转载署名 + 附原文链接）',
      copyright: 'Copyright © 2026 Atlas Authors. Governed by machines.'
    },

    docFooter: {
      prev: '上一篇',
      next: '下一篇'
    }
  }
})
