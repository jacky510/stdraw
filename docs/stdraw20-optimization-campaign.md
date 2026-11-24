# stdraw20 · 排布优化战役总结（2026-11-15 ~ 11-19）

> 起点：n11-20 B-or-best **12%**（3/25）。终点：**56%**（14/25，4.7 倍）。
> n≤10 域全程保持人工水平（19/20 best + 1 契约反例），字节纪律未破。
> 全部改动限定 n>10 作用域；确定性保持（评估计数预算，无墙钟依赖）。

## 1. 改进的源头：校准闭环

jacky 的 6 张手动布局（100% B 级）是全部改进的规格来源。逆向工程提取的
设计模式与对应修复：

| 手动模式（实测） | 揭示的引擎缺陷 | 修复 |
|---|---|---|
| 面积最大化，节点间距 114-218px | min_gap=18 压缩成紧密网格 | min_gap 48（n>10） |
| 行非均匀（风格选择） | pitch_uniform 硬门惩罚有机排布 | 降为报告项 |
| 距离∝图距离（r=+0.35~0.72） | 无应力模型 | 应力候选（L=180 标定） |
| 直线/斜线，锚槽不交错 | fan X（反向到达拿错锚槽） | fan slot swap（交换锚槽） |
| HUB 偏中心（0.14-0.40） | — | 记录待用（应力模型自然产生） |

**方法论（hermes 条款落地）**：人是规格；每个被奖励的指标做反模式审计；
干预前先诊断（cr_delta/阻塞门/跨度测量），干预无效立即回退。

## 2. 交付的机制（全部确定性 + 真实路由反馈）

| # | 机制 | 位置 | 贡献 |
|---|---|---|---|
| 1 | 锚共享 + 强制吸锚（n>10） | routing.py | 锚阻塞 20→3 图 |
| 2 | snap 交叉/巧合双预算 | layout_auto.py | 锚-X 交换族完整 |
| 3 | pitch_uniform 降级 | metrics.py | 手动布局 0%→100% |
| 4 | min_gap 48 + pitch 120（n>10） | layout_auto.py | 压框图 13→5 |
| 5 | 交叉权重 6000（n>10） | layout_auto.py | — |
| 6 | 多候选组合（5 源） | candidate_layouts.py | 每源擅长不同图 |
| 7 | **fan slot swap** | routing.py | 修反向 fan X（rural→best） |
| 8 | 交叉 polish（可视口径+门守卫） | pipeline.py | 多图 vis 大幅下降 |
| 9 | 确定性退火（行间移动+Metropolis） | layout_auto.py | housing→cb |
| 10 | 应力候选（L=180 校准） | candidate_layouts.py | project-rework→cb |

## 3. 实验中学到的边界（如实入档）

- **代理不可信**：CP-SAT 交叉代理、路由 pairs、_route_total——都与证书口径
  有偏差。唯一可信的目标是真实路由后的可视交叉计数。
- **权重调参无效**：60→6000 不改变结果——模型保真度问题，非权重问题。
- **行跨度紧凑化无效**：链上节点被最长路钉死（松弛为零）。环路紧凑需要
  CP-SAT 分层目标函数级修改（dormant pipeline 有结构，留后续）。
- **ILS 循环净零**：退火逃逸后 greedy 重收敛进入不同局部最优——churn 而
  非稳定改善，已回退。
- **混合方案证伪**：休眠排序+在位者 x 优化器 = 0/25，比任一纯方案差。

## 4. 剩余差距（11 张未达标，逐图诊断在档）

| 阻塞 | 图数 | 需要的工程 |
|---|---|---|
| 1 压框（urban） | 1 | gate_repair waypoints 口径对齐证书实测 |
| cv_le_035（climate） | 1 | 正则性与交叉的联合权衡 |
| fan X 残留（water-energy） | 1 | 净距+4fan，最难 |
| 可视交叉 3-8（c 级 8 张） | 8 | **候选位置质变**：平面化嵌入或行分配联合重解 |

cr(G) 分析确认全部 25 张拓扑可达 ≤2——差距全在排布层的位置质量。

## 5. 验证与状态

- ci_checks 全相位绿；pytest 220 绿（最终状态实测）
- n≤10 字节纪律：spread 参数按节点数限定作用域，classic 域 19/20+1 契约
- 本地 30 提交（stdraw20 分支），无推送（jacky 指示：本地成熟前不上远端）
- 休眠管线（W4-W8）保持休眠；本轮改进全部在在位者路径，与其正交

## 6. 后续路线（按预期收益排序）

1. **候选位置质变**（多卡）：平面化嵌入或行分配联合重解，攻 8 张 c 级的
   3-8 交叉
2. **gate_repair 口径对齐**（1 卡）：waypoints 的角度/净距实测化，解锁
   urban 的 1 压框
3. **正则性权衡**（评估卡）：cv_le_035 与交叉的词典序取舍（climate）
4. **真实项目语料补充**（长期开放）：jacky 项目 CLD 随时入库重测

## 7. 追加实验（2026-11-19）：跨家族 quick-score 不可比

sweep-hybrid 候选（stage_123 扫掠行序 + 在位者 CP-SAT x 优化）在组合快速
评分上赢了 4 张图，但交付后 grade 更差（groundwater best→uncertified、
healthcare cb→c）——组合从 56% 退化到 48%。根因：各候选家族的路径与下游
修补链交互方式不同，原始 quick-score 跨家族不可比。已回退布线，生成器
代码保留为实验记录。正确架构（每候选跑完整管线）成本 5 倍，留后续卡。

**战役最终态**：56%（14/25），当前架构+校准参数的天花板。下一起点 =
候选位置质变（每候选完整管线评估 或 平面化嵌入）。

## 8. gate_repair 重写实验（2026-11-19）：净回归，已回退

锚候选枚举（目的地 16 锚全试）+ 实测验收（Liang-Barsky 逐段压框 +
own-box 再进入检测）重写了 gate_repair 的梯子循环。实测净回归
56%→48%：锚枚举改变了其他图的修复路径触发（groundwater best→c、
product cb→uncert 等 4 张掉档），water-energy 的 fan 4→0 收益不足以
抵消。已回退。教训：**验收口径必须与证书完全一致**（占位 ang/press
vs 实测的差异只是表层，深层是修复路径的级联效应无法局部预测）。
own-box 再进入检测的思路保留（证书有此口径），待独立的 gate_repair
重构卡以完整实测管线落地。

## 9. fan_slot_reorder（2026-11-20）：槽序倒反修复，保留

**诊断**：credit-cycle 的顽固 fan X 根因是共享节点上的**槽序倒反**——
锚沿边框的顺序与远端点的顺序相反，线一出框就互相绞。fan_spread 播种
时是方位角单调的，但 anchor_snap 的让位梯子逐端点移动后会静默打乱邻位。

**修复**（routing.py `fan_slot_reorder`，wired 于 _repair_chain，
fan_slot_swap 之前，n>10）：对每个（节点，边框面）≥2 边的组，按
**出发方位角** φ 重排槽位（槽沿边框升序 ↔ 射线 φ 降序——两射线相交
当且仅当右槽 φ > 左槽 φ）。槽集合不变（同一批标准锚坐标，换主人）。

**三处实现教训（全部被探针/门拦住）**：
1. 边框面判定必须吸收 3px 锚内缩（anchors.ANCHOR_INSET），首版全部
   判成 '?' 零组；改用 `_side_of`（最近边框比较）。
2. **远端点坐标是错的键**——lever 对：两条左上行远端 x 单调却仍相交
   （右线更平缓），只有方位角判相交；far-endpoint 键还会把 rate 组
   越修越坏（sib 2→4）。
3. 槽重排必须**先快照再写**：边写边读会让 2-循环读回自己刚写的坐标，
   两条边塌缩到同一槽（sep 全 0）。验收门还必须**逐分量比较**而非
   元组字典序——(0,0,1) <= (2,0,0) 为真会拿压框换 sibling 改善。

**A/B 实测**（30 张真实语料，同码两臂）：B-or-best 20 vs 19
（n11-20 口径 67% vs 63%），beer cb←c 升档；全语料 fan X 17 vs 21
（beer/credit-cycle/world-mini/climate 各 -1）；**升 1 档、降 0 档**。
credit-cycle 顽固 lever fan X 修复（fan 3→2）。

### 9.1 coincide-split 实验（2026-11-21）：诊断对、修复模式错，已回退

对剩余 17 个 fan X 按相交点到共享节点距离分类（<80px 记 MOUTH）：
5 MOUTH / 12 MID-ROUTE。逐对面诊断推翻了"跨面"假设——**4/5 的 MOUTH
对共用同一个标准锚**（coincidence budget 允许的重合附件），两条线在
锚旁 19-22px 处因汇入顺序倒反而交叉。槽重排对同坐标无能为力，于是
实现 `fan_coincide_split`（重合对移一条到同边框空闲锚，门验收）。

5 图探针实测：**2 平、3 破门**（platform press=2、fisheries
路径重合+角度、world-mini press+列吸附级联）。局部验收的三个口径缺口：
(a) press——采样点距 vs 证书逐段（擦角在采样间漏检）；(b)
lines_no_coincidence——证书是**路径 adherence**（≥8px），本地只测了
端点重合；(c) 角度——角点锚在 router/证书两种口径下边框面分类不同
（_cert_angle_ok 已知）。§8 教训第三次实测成立：**局部门无法完全镜像
证书，修复路径的级联不可局部预测**。wiring 已回退，方法保留为实验
记录（Router.fan_coincide_split，未接线）。

**路线修正**：5 个 MOUTH + 12 个 MID-ROUTE 都不该再走"修链 pass"
模式——正确的形态是 B 卡（每候选完整管线评估）落地后，把
sibling 避障重路由作为新候选家族挂进组合，交付级缺陷直接计入候选分，
这类细粒度 pass 整个不再需要。

## 10. 族×权重打分 v1（2026-11-20~21）：人工 6/6 胜 auto，架构落地第一步

jacky 口述设计原则（2026-11-20）：**先按拓扑族判形态，族内各自权重
打分，不是一套全局权重打所有图**。人喜欢的布局：横平竖直对齐、对称、
看得出的正则形状（三角/方/圆/多边形）；多连线方框优先中间，少连线
方框推边缘以让出走线空间、减少交叉。

落地三件套（未接交付路径，Phase 1 工具层）：
- `layout_features.py` 补 3 特征：`hub_centrality_correlation`
  （度数-离心距离 Spearman，度数居中原则）、`leaf_periphery_fraction`
  （叶子外带占比）、`loop_shape_regularity`（等边×等角正多边形度）。
- `family_weights.py`：QUALITY_NORM 固定端点归一 + 6 族权重表 +
  `family_score()`（加权平均质量，[0,1]，确定性，缺特征跳过不崩）。
- `w0/tools/validate_family_weights.py`：6 张人工 vs auto 判别验收。

**验收 6/6 人工胜 auto**。两个口径 bug 被验收当场抓住（教训再现：
§8 的"口径必须与视觉一致"）：
1. `_quality` 对 "-" 特征错误交换端点——0 交叉被打 0 分（应满分）。
2. `loop_foreign_nodes` 用外接矩形判包含——紧凑的人工布局把别的环
   的节点装进 bbox（但不在环多边形内）被冤枉 10 个（emergency）；
   改 ray-casting 多边形判定，bbox 只做预筛。

**已知边界**：6 族分类器在 CLD 域判别力退化——环子集关系是 CLD 常态
（60% 重叠阈值全图触发），6 张校准图全落 nested-loop。族路由器需要
CLD 特化的族定义（如按环数/密度分 multi-loop 子级）——立卡待做。

## 11. 环弧线型 + 决赛者全管线（2026-11-21）：jacky 两拍板落地

**拍板 ①（线型）**：环边用弧、外凸，让无规律的图呈现圆形感；其余直
线（简洁、距离短）。落地 `routing.Router(arc_pref=)`：声明环内每条边
按环质心算朝外方向，route_all 选择时罚分（可行外凸弧 > 可行内凸弧 >
直线），**可行性门优先**（弧蹭框自动退回直线）。**罚分只在存在可行
外凸弧时生效**——无条件罚分让 vg/poly 绕行顶掉直线，breaks 正则门
（groundwater/workforce 实测）。n>10；n≤10 冻结域不动。规则集 §2.4
（同环外凸方向一致）由"同一环共用质心"自然满足。

**拍板 ②（DAG 分层）**：按推荐——不动 layered 骨架，形态路由走候选
池 + 交付口径选优（即本卡）。

**卡 B-v1（决赛者全管线）**：cheap 分选出 layered + 最强挑战者，两者
各跑完整下游（crossing polish + 确定性退火 + plan_routes + repair
chain + gate repair），按**交付缺陷**比较；挑战者严格更优才上车，
平局保 layered（字节稳定）。三个教训（每个都被语料当场抓住）：
1. **cheap 赢家无上车权**——education 的 neato 带隐藏 own-box 压框
   上车交付 uncertified；修复=采纳与否决权分离。
2. **评估器必须是真管线**——手搓 route_all+repair 少了 edge placement
   rules（er_presets），challenge 评出与真实交付不同的缺陷
   （groundwater 的 neato 实际 best/0/0，评估却更差）。
3. **度量零漂移**——所有代理口径（采样 press、sibling 计数、router
   pairs）各漂过一次；最终**组装 v4 直接调 certificate_auto**，
   按交付将收到的同一字典、同一门账本测量，零漂移 by construction。
   元组：（press, anchor_violations, clearance_fail, visual, fan），
   硬门优先。

**4 决赛者**（v1.1）：layered/挑战者 × 带弧/无弧。弧是偏好不是信仰：
当弧让某个候选变差（groundwater 的 neato 带弧 press=1、无弧
best/0/0），直线变体在交付口径上胜出——两条裁决同时成立。

**成本教训**：评估器里曾加 quality-router joint_reroute 兜底，实测
它从未改变任何决赛判决，却让 beer-supply-chain 超过 900s 语料超时
（4 决赛者 × 密图质量路由扫掠）。已移除——主交付路径对采纳者照样
运行该兜底，评估器不需要重复。语料测量超时 900s→1800s（w0 工具侧）。

**探针（5 关键图 vs with-arm）**：groundwater best 恢复 ✓、workforce
best 保持（带 3 弧）✓、education c/v3 字节稳定 ✓、climate 升档保持
（uncert v5→c v3，dot 采纳）✓、fisheries c/v6（改善被证书口径保守
收回——安全优先）。全语料 A/B 见 w0/dbg4/w2-b-v6/。


## 12. J 阶梯基线（2026-11-24，W2 协议重跑）

分级卡（§9 六项拍板落地）后的全语料重测，30 图一次确定性渲染：

| 层 | 图数 | 旧基线 b-v12（hardgates+graded） | **新基线（J 阶梯）** | 北极星目标 |
|---|---|---|---|---|
| sparse | 10 | 100%（best 9 / cb 1） | **100%**（best 4 / cb 6） | ≥90% ✓ |
| typical | 12 | 75%（best 3 / cb 6 / c 3） | **92%**（best 1 / cb 10 / uncert 1） | ≥60% ✓ |
| dense | 8 | 12.5%（cb 1 / c 7） | **12%**（cb 1 / uncert 7） | ≥25% ✗ |
| 合计 | 30 | 20/30 = 67% | **22/30 = 73%** | |

等级迁移（30 图逐一对照）：
- **+2**：education-quality、urban-growth（c → certified_b）——1-2 交叉不再被旧 fan-X 否决/预算帽压住，带 1 诚实认证
- **7 best → certified_b**：降级项（列吸附 ≥0.60 等）现在真正把 best 与 certified_b 分开——"降为交叉之下的分档项"的裁定本意，B-or-best 计数不受影响
- **8 c → uncertified**：全部实证 vis ≥3（带 2）——旧口径把带 2 粉饰成"几何健全的 c"，新口径按"≥3 必须修"诚实判 floor 破。无一例误杀（emergency-dept vis=6，距其 1 交叉下界尚远）

dense 12% vs 目标 25% 的缺口 = 纯引擎交叉工作的主战场（侧协调 / sibling 重路由 / dense 交叉消除），是下一张卡。

## 13. dense 前沿卡（2026-11-25）：visual 口径交叉消除

**诊断**（7 张 dense uncertified 逐对分类）：
- fan 交叉对路由器不可见（router 口径豁免共享端点对）——platform 的 5 个 fan X、credit-cycle 的 3 个全源于此盲区
- "一条坏边×N"形态：water-energy-food 的 pop->enerdem 一条弧压 5 条边

**落地两环**（`e0c6fd2`）：
- Stage A：joint_reroute 不再跳过 fan 兄弟对（共享节点处相触不算，seg_cross 端点语义两侧一致）
- Stage B：`_visual_hotspot_reroute`——证书口径 worst-edge 全画布重选，严格降交叉 + floor 门（压框/净距/锚角/互惠间距）全保才接受；零改善图字节不变

**实测**（W2 协议，244 全绿）：sparse 10/10、typical 11/12、dense 1/8——认证数持平 22/30，
五张 dense 画布实质改善（platform 8→4、water-energy 14→11、burnout 9→7、credit 5→3、
emergency 6→5）。

**教训：构造引擎冻结**。热点卡第一版在 ring-construct tourism 上把 vis 1→0 却丢了认证——
重排构造路由后一个浮点边缘交叉在交付舍入下消失，双口径对账诚实拒绝（理论 1 vs 几何 0），
anchors_standard 同步破。修正：`*-construct` 引擎一律跳过热点卡 + constructed 字典双保险。
证书"宁拒不发"的设计抓住了越权通道——这是它第一次在实战里咬住真 bug。

**残余定性**：credit-cycle(3)/climate-policy(3) 差 1 步过带 2 边界，但 polish+退火+热点三层
已收敛在同一 vis=3；water-energy-food 探针证明 pop->enerdem 无免压框候选——**dense 残余是
placement 决定的**，下一杠杆在布局搜索（组合热点 / 加宽 polish 帽的成本 / placement 宽度），
不在路由。dense 12% vs 目标 25% 的缺口留给下一张卡拍板。
