# home 页面用例

## E2E-HOME-001 点击后标题就绪

```atlas-case
id: E2E-HOME-001
intent: 点击主按钮后首页标题变为期望文案且核心内容可见（跨平台核心演示用例）
pages:
  - home
precondition:
  - 已打开首页
step:
  - goto /
expected:
  - visible home-title
testid:
  - home-title
```
