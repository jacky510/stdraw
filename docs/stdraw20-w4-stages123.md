# stdraw20 · W4 统一流水线 ①②③（休眠构建）落地记录

> 任务书 W4 卡（①CP-SAT 断环 / ②限高分层 / ③虚拟节点+扫掠）。休眠构建口径
> （rulings 文档）：默认路径字节冻结，能力以探针+离线实验证明，W9 阶段切换。
> 提交：`26f8936`（`stdraw/pipeline.py` + `tests/test_pipeline_stages.py`）。

## 1. 交付

| 接口 | 内容 |
|---|---|
| `pipeline.decycle(nodes, edges)` | CP-SAT 精确最小反馈弧集（拓扑序模型，workers=1/seed=42/确定性预算 5s）；无解/无 solver → 确定性 Eades–Lin–Smyth 回退 |
| `pipeline.layer_capped(nodes, dag, max_layers=8)` | 最长路语义分层 + 硬上限 8；不可行放宽一次到 9；仍不可行 → 最长路回退 + 诚实报告 |
| `pipeline.sweep_order(nodes, dag, layer)` | 跨层边虚拟节点展开 + 中位数下/上扫掠（≤4 轮，声明序 tie-break） |
| `pipeline.polish_adjacent(by_layer, varcs)` | 相邻层对 CP-SAT 交叉最小化（稳定位移 tie-break；层宽 ≤ 个位数 → 实际精确） |
| `pipeline.stage_123(nodes, edges)` | 编排器，返回 reversed/dag/layer(含报告)/rows/by_layer(含虚拟节点)/crossings——W5 ④ 的稳定入口 |

## 2. 探针（11 例，tests/test_pipeline_stages.py）

- 精确断环对暴力 oracle 全电池验证（含正则循环锦标赛 T7）。
- **刻画性发现**（如实记录）：现行 DFS 断环在**全部搜索空间**（电池、4 节点
  全枚举、5/6 节点采样、T7）与最优打平——精确求解器在 CLD 规模的贡献是
  **最优性保证**而非实测反转数节省。测试以「若失败=发现差距实例，须更新本
  结论」的方式钉住该事实。
- 上限三分支（恰好 8 / 放宽 9 / 回退+报告）、边全向下、手工两层 X 归零、
  虚拟链展开计数、端到端确定性（语料图双跑全等）。

## 3. 离线实验（真实语料 30 张，虚拟展开图上的相邻层交叉数）

- **现行（分层+声明序）670 → stage_123 223，降 67%**；4 张归零
  （antibiotic / customer-service / supply-disruption / tech-debt），
  最大单图 world-mini 74→15。与 W2 结论互补：W2 说几何门是主卡点，
  本实验说排序质量也有大存量可挖——两者都喂给 W5 ④ 与 W9 切换。
- **v2.4 待确认 #1 关账（层数上限 8）**：锚腿直方图显示 random 族现行
  分层路径 4–8 行（上限 8 恰好不约束）；真实语料 3/30 长链图现行已到
  11–12 行，走「放宽 9 → 诚实回退」路径（不劣于现状）。**结论：上限 8
  维持**，pitch=80 推算对随机族成立，长链真实图由回退机制兜底。

## 4. 收口验证

- 全量 pytest：**193 passed / 1 skipped**（182 基线 + 11 新探针，783s）。
- 59 图全码腿对锚腿：**ZERO-DRIFT (PASS)**（`w4-dormant` vs `w1-anchor`，
  全 7 产物文件含 rc=1 图）——休眠构建坐实：`pipeline.py` 无任何默认路径
  import（grep 证明），生产字节不动。

## 5. 说明

- `pipeline.py` 未被任何默认路径 import（grep 可证）；W5/W6 在其上续建。
- 层对 CP-SAT 的规模：层宽 ≤ 8 时二元变量 O(m²) 极小；n20 真实图实测
  stage_123 单图 < 1s（实验全程 30 图 < 40s 含求解器）。
