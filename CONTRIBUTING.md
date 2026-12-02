# 参与 Atlas 贡献

Atlas 欢迎问题反馈、文档修正、适配器扩展和工程治理改进。提交前请先确认改动范围，并保留与问题相关的取证。

## 普通问题与文档修正

- 提 Issue 时请附上最小复现、环境信息、实际结果和期望结果。
- 文档修正可以直接提交 PR；如果涉及行为、契约或门禁口径，请先走下面的 RFC 流程。
- 修改公开文档后，运行 `npm run docs:build` 检查站点构建。

## 流水线、契约与门禁改动

> 凡改流水线，必留取证、必记决策、必带测试。

```text
1. 发现问题并保留最小复现
2. 从 proposals/TEMPLATE.md 创建 RFC，写清取证、方案和取舍
3. 修改代码并补齐测试或变异钉
4. 发起 PR，附上验证结果
```

提案命名：

```text
proposals/RFC-YYYYMMDD-序号-<短横线英文主题>.md
```

详细规范见 [proposals/README.md](proposals/README.md) 与 [proposals/TEMPLATE.md](proposals/TEMPLATE.md)。

## 验证

根据改动范围运行：

```bash
pytest tests/
python3 scripts/atlas_check.py --fast
npm run docs:build
```

涉及门禁、校验器或契约判据时，除正常测试外，还需要能证明“注入脏数据后门会报红”的反向测试或「用坏数据试门」。系统性修复按仓库现有规则补留出验证。
