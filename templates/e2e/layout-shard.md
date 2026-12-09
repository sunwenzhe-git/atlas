# <页slug> 骨架声明（版面模板）

> 契约：`.atlas/rings/e2e/reference.md` §13。词表封闭（陌生即中止）；锚点只用**既有** `data-testid`，
> 不新增源码锚点（补锚点必配行为用例）。区块名用语义名，禁止样式名/位置名/序号名。

```
layout: <页slug>
  区块: <语义名> = <页slug>-<语义锚>
  区块: <语义名> = <页slug>-<语义锚>
  <区块A> 在 <区块B> 上方
  <区块B> 在 <区块C> 左边
```

- 关系词闭集：`上方 / 下方 / 左边 / 右边 / 内`；页面关系仅声明版式未覆盖的摆放。
- 量测口径：真跑时读真实 `boundingBox`（连续两次采样一致才算稳定）；水平溢出隐式检查。
- 判分：随真跑执行（`layout.spec.ts` 由 `python3 .atlas/scripts/gen_layout_spec.py --apply` 再生成，勿手改）。
