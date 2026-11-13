# stdraw20 · W6–W8 休眠流水线卡记录（2026-11-13/14 夜班）

> 任务书 W6（K2 ④.5）/ W7（R5 + ⑥ 局部化）/ W8（K3 ⑥.5）。三卡同属休眠构建
> 口径（rulings 文档）：默认路径字节冻结，能力以探针+奇偶校验证明，W9 统一
> 切换。全部落在 `stdraw/pipeline.py`（休眠层）+ 探针测试文件。

## 1. 提交与接口

| 卡 | 提交 | 接口 | 探针 |
|---|---|---|---|
| W6 ④.5 | `74fb060` | `assign_anchors_45(nodes, edges, x, y, widths, card_h, graph, ...)` → (x, presets, report)；判决经 `_plan_routes`（`_route_edges` 体内提共享，纯搬移薄委托）——与在位者同一交付机器（候选池+有界重枚举+图级 legacy 探针）；失败（rule-0 落选/图级豁免）反馈 ④ 一轮（违约边端点盒按 2×clearance 加宽 → refine_x 同行重解 → 复判）；仍败 → legacy 池如实回退。`DENSITY_SNAP_THRESHOLD` 参数化（None = T5 全密度退化即撤回口径） | 4：**机制奇偶**（同坐标同宽度下休眠判决与在位者 W2 实测豁免标志 25/25 全一致）、反馈预算 ≤1、legacy 回退无 presets、双跑确定 |
| W7 | `2a8ce2b` + 次序文档 `4ce6a88` | `polish_local(...)` → (x, before, after, moved)：只爬山**违约边端点**节点（同位移集/间距/边界检查，受影响子集上按在位 `_route_total` 口径评分）；终局一次全图复算，恶化即整体回滚（v2.3 规则）。R5 次序单一真源 `docs/stdraw20-pipeline-order.md`（①→⑧ 禁改规则 + 休眠/切换纪律 + 计时锚点） | 3：六图 never-worse+局部性+确定；回滚机制（桩化全图评分器，验证 x 复原）；干净图 no-op。冒烟：healthcare 592.5→446.7 只动 2 节点 |
| W8 ⑥.5 | `0870238` | `gate_repair(nodes_px, edges, routes, graph)` → (routes, ledger)：违约边按 **16→20→24px 膨胀阶梯**逐档重试（标准锚端点 + 可见性绕行，preset 池几何族）；采纳修复冻结为 waypoints 型路由——**端点构造性落 16 标准锚、只冻结中间折点**（K3；waypoints 钉端点通道因 anchors_standard 证伪废除）；阶梯不给力 → 台账如实 give-up；终局门象复算恶化 → 整体回滚（含解冻） | 4：合成压框弦 16 档修复（端点标准锚+折点冻结+press 清零）、planner 失败 give-up 原样恢复（诚实注记：有限矩形世界绕行几乎总存在，give-up 主要经 planner 失败可达）、终局回滚（桩化恶化象，解冻验证）、真实图端到端确定 |

## 2. 收口验证（夜班批量）

- 全量 pytest：**220 passed / 1 skipped**（同步后 209 + 本批 11 探针）。
- 60 图全码腿对 `w081-sync` 锚：**ZERO-DRIFT (PASS)**（`w678-dormant` 腿，
  全 7 产物文件含 rc=1 图）——休眠批次零字节泄漏坐实（唯一引擎文件改动
  `_plan_routes` 拆分已先经迷你门单验）。
- 迷你字节门（对 `w081-sync`）：PASS（`_plan_routes` 拆分后即验）。

## 3. 对 W9 切换的意义

- 休眠栈完整：③ stage_123 + ④ assign_x + ④.5 assign_anchors_45 +
  ⑥ 局部 polish + ⑥.5 gate_repair，全部经同一判决机器与在位者奇偶。
- 切换评估材料就绪：W4 实验（交叉 −67%）、W5 实验（边长 +6%，ANCHOR_W
  可调）、机制奇偶 25/25、W2 基线与北极星目标带。
- W9 开卡前置：jacky 拍板北极星目标值/硬门取舍（临时裁定在档可改）+
  joint_threshold 8/10/12 对比执行 + AGENTS.md/skill 发布面对账（版本收尾
  在场批）。

## 4. 诚实边界（记录在案）

- ④.5 反馈轮的「加宽重解」是保守启发（separation 压力型），真实语料上尚无
  反馈后翻案的成功案例（奇偶校验中的采纳/豁免与在位者一致，反馈轮未触发
  翻转）——W9 切换评估时如实呈现。
- ⑥.5 的 give-up 分支在有限矩形世界主要经 planner 失败可达（几何上绕行
  几乎总存在）——探针按机制口径钉住，未伪装成常见路径。
- W5 的 ANCHOR_W 变体实验仍未收口（参数已开放，变体对比待 W9 调参时一并）。
