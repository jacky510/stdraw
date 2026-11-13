# stdraw20 · 统一流水线全局步骤次序（R5 固化，W7）

> v2.4 §3.3（R5）+ 任务书 K 系列裁定。本文件是次序的**单一真源**：任何卡
> 不得重排下述次序；变更次序 = 行为变更，须按休眠/切换纪律走卡并过字节门。

## 1. 固化次序（大图路径，n > joint_threshold）

```
①  card metrics              _card_metrics            （字号实测 → widths/card_h）
②  mode chain + adoption     _detect_mode             （结构模式优先链，D7：n≤12 模板先试，
                                                            trial gate 全过即采，模板输出不经
                                                            流水线二次加工；不过才入分层）
③  layering + ordering       pipeline.stage_123       （休眠层：精确断环 → 限高分层 →
                                                            虚拟节点+扫掠+层对 CP-SAT）
④  x-assignment              pipeline.assign_x        （休眠层：BK 起点 → 8px 网格 →
                                                            CP-SAT 定 x（长边压卡软惩罚））
④.5 anchor decision          pipeline.assign_anchors_45（休眠层：preset 决策层定锚位；
                                                            失败反馈 ④ 局部重解 ≤1 轮；
                                                            仍失败 → legacy 池诚实回退）
⑤  routing                   _route_edges             （候选池 Router；preset 存在时仅在
                                                            预设锚端点间生成候选 + 有界重枚举
                                                            ≤3 轮；图级 legacy 对照探针裁决）
⑥  repair chain + snap       _repair_chain            （coincide → [legacy: midband+fan] →
                                                            arrival pre → anchor_snap 三分支 →
                                                            lens post；v1 采纳时 3 道修补）
⑦  delivery assembly         _assemble_v4             （R/B 着色、viewBox 平移、vg/wp 终化）
⑧  manual micro-adjust       layout() manual 注入三块  （T1/T2 口径：端点必落标准锚、
                                                            折点冻结；⑧ 只做局部重算+重新验证）
```

**禁改规则**：
- ④ 定坐标 → ④.5 锚位 → ⑤ 走线的次序是 dense 冲突的根因修复（先定锚再走线），
  任何阶段不得重排；
- ⑥ polish/修补只允许作用于 ⑤ 之后的布局；试探评估必须包含 ⑤ 全局步骤，
  终局一次全图兜底 + 劣化即整体回滚（v2.3 回滚规则）；
- ② 的模式优先条款（D7）对 joint_threshold 8/10/12 全部成立（W9 对比不改优先级）。

## 2. 休眠与切换纪律（W4–W8 卡口径）

- ③④④.5 在 `stdraw/pipeline.py` 休眠构建：默认路径零字节漂移（60 图全码腿
  对 `w081-sync` 锚为收口硬门）；能力以探针 + 离线实验证明。
- W9 阶段 B/C 按「等级不降 / 交叉不多 / 硬门不破 / 耗时不慢 20% + 门元组与
  RED 探针不变」四项验收表统一切换，joint_threshold 8/10/12 对比。
- ⑥ 的现状语义（v1 三道 / legacy 全链 + 三分支 snap）在 W7/W8 只做局部化与
  gate-repair 增项，不重排。

## 3. 计时锚点（STDRAW_TIMING 观察层，不参与决策）

card_metrics → mode_detection_trials → [layering → placement_cp_sat →
polish_gated_reorder]（分层路径）→ route_final → manual_injection →
repair:* / anchor_snap.* → delivery。次序变更若移动标记，须保持同名同序。
