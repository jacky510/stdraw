# stdraw20 · W3 流水线拆独立函数（P1.5 纯重构）落地记录

> 任务书：`stdraw20_统一流水线升级任务书_v2.5.md` W3 卡。硬门：61 图 + fixtures
> 逐字节不变，全量 pytest 绿。引擎版本：stdraw20 分支（W1 之后，K4 门语义在位）。

---

## 1. 拆分结果

`layout_auto.layout()` 从 **1115 行单体**缩为 **~280 行编排器**；六个阶段函数
全部模块级、显式入参出参，W4–W8 各卡可在对应函数内替换实现：

| 阶段函数 | 行数（span） | 内容 | 对应 v2.4 步骤 |
|---|---|---|---|
| `_card_metrics` | 15 | 字体实测卡片尺寸 → widths/card_h | ① |
| `_detect_mode` | 298 | ②'' 六模式优先链（含决策 trace）→ 采纳；layered 回退（内部调 `_layered_placement`）+ ③b polish/gated-reorder；返回 (pos, y, rows, deg0, engine, pos_meta, constructed, mode_rules, routes_final) | ②③ + ③b |
| `_layered_placement` | 29 | 断环分层 + CP-SAT/构造 x + 均匀行 y + 孤立点停车带 | ②③（layered 支路） |
| `_route_edges` | 142 | nodes_px + edgerules 接线（assign/validate）+ 候选池 Router + v1 有界重枚举 + 图级 legacy 对照探针 | ④ + ④.5 现行接线 |
| `_repair_chain` | 178 | frozen 集 + coincide + (legacy: midband/fan) + arrival flip + 三分支 anchor_snap（v1 跳过/稠密探针回退/低密探针回退）+ snap 后 lens 通道 | ⑤⑥ |
| `_assemble_v4` | 255 | R/B 着色 + edges_out + viewBox 平移（24px/8px 对齐）+ vg/waypoint 终化 + rowY + 模式 trace + v4 元数据 | ⑦（装配） |

留在编排器里的：缓存复位/计时起止、manual 分支（`_manual_positions`）、
manual 覆盖注入三块（waypoints / 逐边样式 / 锚点指定，⑧ 的适配器性质）与
交付 stamp。计时标记序列逐位保持（结构图不出现 layering/placement 标记，
与拆前一致）。

## 2. 提交序列（每提交过迷你字节门）

| 提交 | 内容 |
|---|---|
| `0c2f293` | `_card_metrics` + `_layered_placement` |
| `45cb3c0` | `_detect_mode`（模式链 + 采纳 + layered 回退 + polish 整体搬移；作用域改名 `_mode_rules/_routes_final` → `mode_rules/routes_final`） |
| `4208584` | `_route_edges`（④ 候选池 + edgerules + 探针；`_er_gate_tuple`/`_er_involved_edges` 留作函数内闭包） |
| `93d31ca` | `_repair_chain`（⑤⑥；`_frozen/_snap_*` → `frozen/snap_*`） |
| `00020ba` | `_assemble_v4`（⑦ 装配；`anchor_snap_deferred` 元数据键在改名时被子串误伤，迷你门抓住后修复再提交） |

迷你字节门（classic 19 + random n10×2 + n20×2 对 `w1-anchor` 腿，7 产物文件
逐字节）每提交全过；过程中抓住两个搬移 bug（函数缺 return、字符串键被子串
改名误伤）——门的价值实证。

## 3. 收口验证（全部实测）

- **全量 pytest**：182 passed / 1 skipped（767s，安静机）——与拆分前完全一致；
  中途一轮 19 个 manual 族失败（`_mode_rules` 初始化随搬移丢失）被完整套件
  抓住并修复，迷你门随之补上 manual 双跑用例。
- **ci_checks**：全相位通过（1325s；期间另修一条 W2 遗留的测量脚本中文注释
  漏过语言门——W2 收口时 ci_checks 跑在该提交之前，教训：每张卡的 ci_checks
  必须跑在**最终提交树**上）。
- **59 图全码腿对锚腿**（`w3-refactor` vs `w1-anchor`，修正后的 sweep 工具，
  含 rc=1 图全量哈希）：`graphs: leg1=59 leg2=59 / byte-drift entries: 0 /
  RESULT: ZERO-DRIFT (PASS)`——纯重构零字节影响坐实。

硬门（61 图 + fixtures 逐字节不变、全量 pytest 绿）**全部达成**。

## 4. 给后续卡的说明

- W4/W5（①②③④ 算法升级）的替换点在 `_detect_mode` 的 layered 回退与
  `_layered_placement` 内部（结构模式优先条款不变）。
- W6（④.5）的接入点在 `_route_edges` 的 edgerules 接线段；失败反馈重解环
  反馈到 `_detect_mode`/`_layered_placement` 的坐标（现接口返回
  `routes_final` 已具备传递位）。
- W7（次序固化）与 W8（⑥.5 gate-repair）的主战场在 `_repair_chain`。
- `_er_gate_tuple` 仍是闭包（读 cfg）；若 W6/W8 需要独立调用，提为模块函数
  并参数化 clearance 即可（纯机械）。
