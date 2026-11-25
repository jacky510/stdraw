# stdraw20 · dense 前沿交接文档（2026-11-25）

> 目的：任何会话（含新会话）接手 dense 12%→25% 缺口时，从这里开始。
> 三杠杆优先级已由 jacky 授权自排（"三杠杆这件事不用再等我拍板"）；
> 其余需要 jacky 拍板的事项照旧标出（见 §6）。

## 1. 当前状态（2026-11-25）

- 分支 `stdraw20`，本地开发（不上 GitHub，发布面冻结——README/AGENTS/SKILL/
  版本号/CHANGELOG 不动）
- 最近提交：`2201c54`（§13 文档）← `e0c6fd2`（dense 卡）← `b2ff67c`（§12 基线）
  ← `ed65f4b`（分级卡）← `bf3bc41`+`cb81584`（3D 退役）
- 244 tests 全绿（`python -m pytest tests/ -q -k "not scalability"`）
- 3D 层已退役（CLI 不产 demo-3d.html / positions3d.json；`--skip-3d` 为兼容
  no-op；render3d.py / layout3d.py 休眠）

## 2. 基线数字（W2 协议，30 图一次确定性渲染）

| 层 | J 阶梯基线（11-24） | dense 卡后（11-25，`w0/dbg4/w2-hotspot2`） | 北极星 |
|---|---|---|---|
| sparse | 10/10 | 10/10（100%） | ≥90% ✓ |
| typical | 11/12 | 11/12（92%） | ≥60% ✓ |
| dense | 1/8 | 1/8（12%） | ≥25% ✗ |

dense 卡（fan 联合重路由 + 热点重路由）把五张 cp-sat dense 的交叉大幅压下
（platform 8→4、water-energy 14→11、burnout 9→7、credit 5→3、emergency 6→5），
但认证数没动——全部还差 1-2 步过带 2 边界（≥3 交叉 = floor 破 = uncertified）。

**残余定性（探针实证）**：credit/climate 的 polish+退火+热点三层收敛在同一
vis=3；water-energy-food 的 pop->enerdem 无免压框候选。**dense 残余是
placement 决定的，路由层已到极限。**

## 3. 管线地形（改哪里在哪个阶段）

```
layering/positions (_solve_positions / _detect_mode)
  → gated reorder (_reorder_rows + repack，pairs>2 触发)
  → _crossing_polish（Phase 2：端点节点行内交换/±96/±160 位移，
     目标 (gate, fan, visual) 字典序；fan 用 _fan_x_between）
  → Phase B 退火（行移动 + Metropolis）
  → route_all → ⑤ 修复链（coincide/midband/fan_spread/arrival/
     anchor_snap/lens；冻结集 = constructed/wps/styles/anchors）
  → joint_reroute（11-25 起 fan 对参与；门控 pairs>2 等触发）
  → 手工通道（弧修复/弧推广/回退；auto 不走）
  → _visual_hotspot_reroute（11-25 新增；证书口径 worst-edge 全画布
     重选；严格降交叉 + floor 门全保才接受；*"-construct" 引擎与
     constructed 字典边一律跳过——tourism 教训见 §5）
  → router_pairs 对账 → v4 组装
```

关键常量：`POLISH_PAIRS_CAP = 8`（defects>8 跳过 polish，"绝望帽"）、
`POLISH_FAN_NEAR_MISS = 64`（defects≤3 近失图加倍预算）、polish 基础预算
24 次 route_all 试验。polish 的 _count 每次 = 一次完整 route_all（dense
30-240s）。measure_w2 子进程超时 1800s。

## 4. 三杠杆成本收益排序（自授权，jacky 可随时改序）

### Rank 1：加宽 polish 帽（L2）← 先做这个

- **做什么**：`POLISH_PAIRS_CAP` 8 → 16，仅对 gate_ok（压框/净距干净）的
  图放宽；gate 破且 defects>4 的既有放弃逻辑不动。新入围图：platform
  (13)、burnout (9)（credit 8 恰在旧帽边界）。
- **收益理由**：polish 的目标序是 (gate, fan, visual)——fan 降权第一。
  platform 的缺陷一半是 fan（5 个），fan X 对行内节点位置敏感（buyers 一动
  全簇 fan 几何重排）。defects>8 的图从未被 polish 摸过——不是证明无效，
  是从未测量（"绝望帽"更像成本帽）。
- **成本**：每次试验 = 一次 dense route_all（30-240s）；预算 24 试验 =
  单图最多 +12-96 分钟。**必须先在 3 张图上实测耗时再全语料**；超
  1800s 就把预算按层缩（dense 12 试验）。
- **风险**：语料墙钟膨胀；polish 找到的位移可能被热点卡重复改善（顺序：
  polish 在路由前、热点在最后，二者见到的画布不同，不算重复）。

### Rank 2：placement 搜索宽度（L3）

- **做什么**：finalist 组合从 4 个（layered/challenger × arc/noarc）加宽
  （行序变体 / 列序变体 / 旋转起点），visual 缺陷评分择优。
- **收益理由**：portfolio 机制的存在就是证据——graphviz-dot 候选在部分图上
  赢过 cp-sat。placement-forced 残余对结构多样性响应最直接。
- **成本**：每个新 finalist = 完整管线（route_all+链）×4 候选评分，dense
  单图 +50-100% 墙钟。实现面比 L2 大（动 finalist 枚举与评分）。
- **何时启用**：L2 实测收益薄（dense 认证数不动）或 L2 引入超时。

### Rank 3：组合热点（L1）

- **做什么**：热点卡扩到 2 边组合。
- **为什么最后**：joint_reroute 已经做了对级组合（双方候选池 top_k 全组合，
  11-25 起 fan 对也进来），在这些图上已收敛无改善——组合热点大概率是
  同一轮搜索的重复。仅在 L2/L3 都落地后若仍有"单边无解但对级有解"的
  实证时再考虑。

## 5. 冻结教训（新会话必读）

- **构造引擎（`*-construct`）一律跳过热点/重排通道**：ring-construct
  tourism 曾被热点卡 vis 1→0 反丢认证——浮点边缘交叉在交付舍入下消失，
  双口径对账诚实拒发（理论 1 vs 几何 0）+ anchors_standard 破。
- **零漂移三口径面**：metrics（证书）/ Router._own_press / check.py——改
  压框/锚点口径必须三处同步（check 4 用交付锚点坐标非舍入路由点）。
- **热点/重排的接受门**：严格降交叉 + 压框 0 + 净距 ≥16 + 锚角 ≥20 +
  互惠间距 ≥4px；少一项都会把 c/uncertified 之间的图推错方向。
- **W9 coincidence 换锚点交易已退役**（预算 0）：J1 永不被 J4 补偿。

## 6. 待 jacky 拍板（照旧标出）

1. **发布面解冻**：四处旧口径表述（README×2/AGENTS/SKILL 写
   "v2-hardgates 只产 best/uncertified"）+ 版本号/CHANGELOG——解冻时与
   grading-contract.md 对齐。
2. **证书门的具体阈值**：CV ≤0.35、列吸附 ≥0.60、best 形制集的其余阈值
   沿用旧值；你看过渲染后想调哪项随时说。
3. **dense 目标本身**：25% 是 11-14 定的；若 dense 的 placement-forced
   残余被证实普遍（本轮 7 张里 5 张），目标是否调整由你定。
4. **render3d.py / layout3d.py 彻底删除**（现在是休眠）：等你点头再删。

## 7. 测量命令（新会话直接用）

```bash
# 全语料基线（W2 协议；约 40-70 分钟）
cd C:/Users/jacky/Projects/stdraw20
python -I w0/w2-corpus/measure_w2.py "C:/.../w0/w2-corpus/out" "C:/.../w0/dbg4/<tag>"
# 注意：两个路径参数必须绝对路径（子进程 cwd=REPO，相对路径会写错位置）

# 全量回归
cd stdraw && python -m pytest tests/ -q -k "not scalability" -p no:cacheprovider

# 单图诊断
python -m stdraw layout <cld> --outdir <out> --skip-3d
python -I w0/tools/dense_xdiag.py     # 8 图逐对交叉分类
python -I w0/tools/hotspot_probe.py   # worst-edge 候选可行性
```
