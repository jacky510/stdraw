# stdraw20 · 上游同步盘点（2026-12-11，R4）

> 触发：例行 fetch 发现 4 条新分支 + 上游 main 前进（12-10 mutual 口径收口合并），
> 拉早于月度节奏。性质 = 轻量盘点（R4 纪律），无吸收动作；任何吸收先立卡、
> 照旧字节恒等 + 全语料重验证义务，且先落 golden 指纹门（v4 R4 约定）。

## 上游现状

- **发布线**：0.10.2 发布提交在 `docs/n10-dnf-attribution-correction` 分支
  （11-30），**未打 tag**（tag 止于 v0.9.0）。
- **main（b011b5e，12-10 01:56）已并**：
  1. **mutual 形态口径收口（registry 25）**：可读性差的 nominal 弧废除，
     straight-first + H/V 对齐；60 图双腿扫 NO-GRADE-REGRESSION、drift 15 归因；
     golden 从最终引擎重祝福（8/8 best）；**上游套件 751 测试全绿**。
  2. 12-04 已并 `feat/mutual-rail-default`：**mutual-pair rail fallback 成为
     默认交付形态**（与本仓 12-08 表判 rail-first 同向收敛）。
- **排队中**：`feat/n10-stdraw20-align` 尖端 972f6ed（12-10 16:40）=
  generic-ring plain-key rescue ladder（n≤10，提交信息自称 stdraw20 口径对齐）。

## 四条新分支速览

| 分支 | 尖端 | 内容 | 与本仓关系 |
|---|---|---|---|
| `feat/n10-stdraw20-align` | 12-10 16:40 | n≤10 generic-ring rescue ladder（自称 stdraw20 口径对齐）+ main 的 mutual 收口 | **口径趋同信号**（上游主动对齐 stdraw20） |
| `feat/edge-bow-param` | 12-05 | **@bow 用户覆盖层**（`edges[].bow` 按请求 sag/chord 精确交付弧）+ 交互弧拖拽调弓（ctrl 垂直弦向跟随指针）+ §21.4 zh/en 结构对齐门 | **R3 直接素材**（手工弧控制语义上游已产品化） |
| `feat/placement-balance-midarrow` | 12-07 | registry 23 placement-balance：环平衡 + mid-arrow + 内线直线 + 16 锚弦搜索 | 布局质量特性，可选 |
| `docs/n10-dnf-attribution-correction` | 11-30 | 0.10.2 发布提交 + rail 定位重构（删 `--axis-rail`，"rail 是回退不是风格"）+ §21 联合 anchor+style 表 | 发布线参照 |

## 收敛判断

上游 mutual rail-first 默认（12-04）与本仓 12-08 表判裁定同向；n10 分支直接以
stdraw20 命名。**两条线在主动趋同**——上游在吸收 stdraw20 口径，反向贡献通道存在。

## 吸收候选（挂 jacky 勾选；每张吸收卡照旧字节恒等 + 全语料重验证）

- **A. @bow 用户覆盖层（推荐优先详读）**：直接喂 R3「自动化复现手工风格」——
  手工弧控制语义上游已产品化，本仓 interactive/manual 管线可对表。行为面
  （是否默认关闭、manual 输入新增字段的解析口径）待详读后判。
- **B. mutual 形态口径收口（registry 25）**：本仓 1.0.0 交付面已冻结
  （BEST 23 证书口径）；吸收 = 行为变更 = 全语料重验证义务。除非要跟上游
  统一口径，建议**挂起观察**。
- **C. placement-balance（registry 23）**：质量特性，非必需，挂起。
- **D. n10 rescue ladder**：影响面 = n≤10 环图；本仓语料 sparse 10/10 已收官；
  详读后判。
- **E. 反向输出（挂 jacky 意图）**：本仓 W1 交付侧 memo 族 / Card B P1 剪枝 /
  表驱动判决 veto 是否上游已有对应物未知；若投递，按上游口径重适配。

## 结论

无紧急吸收项。**A 值得详读**（R3 素材，与本仓手工管线直接相关）；B/C/D 挂起；
E 等 jacky 意图。golden 指纹门在任何吸收动引擎之前先落（R4 约定）。
