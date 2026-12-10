# stdraw20 全盘计划 v4（定稿，2026-12-10）

> v3（2026-11-25）执行两周后的重排版。输入：12-03 上游同步盘点、12-08 全语料
> 30/30 收官 + 1.0.0 重交付复验零回归、12-09 i1–i4 裁定收口 + Card B P1 落地、
> 12-10 Card B P2 实测判决 + n20 cProfile 画像 + arc_rule viewBox 结案。
> **本文取代 v3 的 §3 执行序与 §8/§9 优先级；§0/§2/§4/§5/§6/§7 的承诺继续
> 有效（正文存档于下方）。** jacky 2026-12-10「按你推荐做」勾选定稿。

## v4 状态总览（定稿时点）

| 板块 | 状态 |
|---|---|
| 交付主线（30 图语料） | ✅ 收官（BEST 23 + certified_b 6 + uncertified 1）；1.0.0 重交付复验 30/30 零回归 |
| 1.0.0 发布面 | ✅ 独立版本线 + CHANGELOG + 徽章；打包按 R5 触发 |
| 方法基建 | ~45%：M2-A DeliveredGeometry、M4-3D 删除、上游同步卡 A（表驱动判决 + veto + S1 manual 门降级）、零交叉准入 + free 态不保直、Card B P1 剪枝；P2 实测 wash 不落地（计半张学费） |
| 套件终态 | **0 failed / 374 passed / 1 skipped（2026-12-10 W1 后项目首次全绿；26m47s）** |

## v4 卡表

| # | 卡 | 状态/触发 | 处置 |
|---|---|---|---|
| R1 | manual 回放回归修复（11 失败 + 阶段 F 同根因簇）| ✅ 完结 = R1a（fcf7714，裸节点解析一行根因，9 失败 + 阶段 F）+ arc_rule viewBox 结案（2a93688，12-05 居中特性 vs 11-08 旧期望，测试契约对齐、零引擎改动） | 已关 |
| R2 | Card B P2 最小 EvalCache | ✅ 结案：字节恒等 210/210 双向过、真相表零错配，但 n20 墙钟 +6.6%、语料 -5.5%（噪声带）→ **实测 wash 不落地**（de2a11e；diff 存档 `w0/tmp_cardB_p2_attempt.diff`） | 已关（不落地） |
| W1 | **n20 墙钟新卡：交付侧精确等价 memo**（coincide-span 世界 + press/msep memo + pair-cross memo） | ✅ **Slice 1 已落地（12-10 晚）**：`_poly_cross` / `_pair_coincide_span` / `_edge_stats` press+msep 三刀内容键 memo（`_edge_world` 户型）；210/210 双向字节恒等、**n20 同窗回背 512.9s → 213.2s（-58.4%）**、**全量套件首次全绿 374 passed**（test_scalability 翻绿，213.2s < 300s 预算） | 已关（Slice 2 备用片按实测暂无必要） |
| R3 | 「自动化复现手工风格」基座（rail 默认 + 绕行弧原则 + i4 行为化） | 挂起 | 触发再启（新图上线 / 自动化需求） |
| R4 | 上游同步轻量化（月度盘点 + golden 指纹门随同步引入） | 低频维护 | 月度节奏 |
| R5 | 发布打包（wheel/sdist + 公开准则文档） | 等意图 | 触发再启 |
| 挂起 | 真曲线外沿界（§13 80px 顶带根治） | **降级为机制风险**：12-10 corpus-100 全查 ctrl 计界膨胀 0/30、留白不对称 0/30；历史个例已被换图 #20 手工重排消除（05ce370） | 真触发再动（字节冻结面 + 全语料重验证义务） |
| 不做 | M1-A 平面化生成器 / M3-B LNS / M5 Preference Lab / M6 证书 UX / 3D | — | 维持 v3 negative decisions（动机消解 / 产品化阶段） |

## v4 执行序

**W1（进行中）** → R4 月度节奏 → R3/R5 触发再启。会话切点与执行档案以
`docs/stdraw20-handoff-dense-levers.md` 顶部会话切换点为准。

---

# 【存档】stdraw20 全盘计划 v3（最终执行版，2026-11-25）

> 三方输入：ChatGPT 评审 + Claude Code 评审 + 本引擎实测（Stage 1 判决表
> 与 polish 盆地天花板实验）。两份外部评审的修订全部采纳后的重写版；
> 取代此前所有增量补丁。基线：22/30 = 73%（sparse 10/10、typical 11/12、
> dense 1/8），244 tests 全绿。

---

## 0. 战略判断

**从"布局规则工程"转向"受约束的组合优化系统"。**

保留全部既有资产——确定性纪律、J0-J4 词典序、诚实证书、手工回放契约、
构造引擎；补齐三块短板：

1. **布局解空间表达能力**（生成器多样性——dense 缺口的主因）
2. **repair-in-the-loop 真评估**（阶段指标与最终交付脱节的根治）
3. **可测量性**（交叉下界、代理指标校准、口径统一）

方法论升级（ChatGPT 概括，我方确认）：从"发现问题 → 加修复规则 → 看结果"
升级为"发现问题 → 判定属于拓扑/placement/routing/评价口径哪一层 → 选择
对应手段 → 最终证书验证"。

## 1. 立足点：实测判决（含措辞修正）

七张 dense uncertified 的骨架交叉测量（骨架 = 互惠折叠 + 度剪枝 +
串联消减 + 无向化；skew 为 CP-SAT 精确下界，upper 为平面化启发式上界）：

| 图 | 骨架 m | skew 下界 | upper 上界 | 交付 vis/fan |
|---|---|---|---|---|
| water-energy-food | 23 | 0 | **0** | 11/2 |
| burnout-quality | 23 | 2 | 6 | 7/0 |
| platform-ecosystem | 22 | 1 | **1** | 4/2 |
| world-mini | 21 | 0 | **0** | 7/0 |
| emergency-dept | 22 | 1 | **1** | 5/0 |
| credit-cycle | 22 | 0 | **0** | 3/1 |
| climate-policy | 21 | 0 | **0** | 3/0 |

**审慎表述**（修正过满结论）：
- 六图有 ≤1 交叉的**构造性拓扑上界**（强可行性证据）；burnout 区间
  [2,6]，拓扑最优未定但下界不超目标边界
- 七图均无已证明的拓扑不可达障碍
- **骨架下界是诊断指标，不是原图的数学下界**：互惠折叠（几何上画两条
  弧）、度剪枝（被剪的边仍在原图）的等价性未证明；判决表需补
  reduction_validity / original_graph_gap 字段
- 口径警示：拓扑可达 ≠ 几何可达（框尺寸/16 锚点/行列/J2 形态均劣化）；
  vis − 骨架交叉 = 路由层可压缩部分，骨架部分才是 placement 决定的

polish 盆地天花板实验（A/B/C 三臂）：6/7 图三臂完全一致、无臂翻 ≤2——
**现有生成器词汇表内搜索已证死，唯一未试的杠杆是生成器本身**。

## 2. 三层评价契约（架构级，先于一切卡）

| 层 | 频率 | 职责 | 权限 |
|---|---|---|---|
| L0 廉价筛选 | 高频 | 阶段指标排序、明显不合格候选剔除 | 只排序不淘汰 |
| L1 全管线预评估 | 中频 | 完整修复链后重测 | 判断"是否值得进 L2" |
| L2 最终证书评估 | 低频 | 交付舍入几何 + 双口径对账 + 正式证书 | **唯一接受/拒绝权限** |

铁律：**任何代理指标都没有最终交付权限**；比较采用词典序（floor →
交叉带 → J2 → J3 → J4），不做加权求和。

## 3. 执行序 v3（最终，六阶段）

### M2-A DeliveredGeometry（地基，第一张卡）
- 定义交付态几何对象：**单一舍入函数**供 layout.json / SVG / 证书三个
  消费方，精度与实际写入完全一致（否则它自己成为第四口径面）
- 先把两类历史事故写成失败测试再转绿：tourism 双口径拒发（浮点边缘
  交叉交付舍入下消失）、0.04px 舍入差翻转锚角门
- 测试清单：半数舍入边界、负零、浮点格式化、极小曲率、ctrl 量化、
  节点尺寸量化、序列化后重解析
- 验收：量化前后差异全部可解释；事故测试转绿

### M1-A Planarization 生成器原型（EmbeddingArtifact 从第一天在）
- **生成器输出嵌入信息而非裸坐标**：
  `EmbeddingArtifact = placement + rotation_system + face_structure +
  skeleton_edges/inserted_edges + crossing_points + edge_corridors +
  generator_id + embedding_hash`
- 两阶段分验：①拓扑嵌入恢复（骨架保面结构、剩余边保插入顺序、记录
  不可避免的交叉）②几何适配（框尺寸、间距扩张、锚点、边通道几何化、
  原生路由+修复、最终重测）
- 平面直绘用**保嵌入方法**（Tutte 嵌入 + 拉伸 / OGDF planar
  straight-line），不用力导向近似
- 行列吸附是最大拓扑破坏点：**吸附后立刻重测骨架交叉**，不一致退回
  未吸附坐标只做最小间距缩放；吸附力度按图可放松（J1>J2 授权）
- **误差链三指标**：C_embedding → C_normalized → C_delivered（损失
  发生在转换/路由/锚点一目了然）
- 候选评价直接用 M2-A 的 DeliveredGeometry（新生成器不接旧口径再迁移）
- 转换链为**保交叉数等价性**积累 reduction_validity 数据
- **验收**：≥1 张 dense uncertified → certified_b；22 张非 dense +
  1 张已认证 dense 全部保持几何与认证；244 全绿；漏斗表 + 合成双语料
  同时报告；单图时限与超时降级（跳过该候选非整图失败）

### M2-B Crossing Registry（单一交叉清单）
- `crossings(geom) -> list[Crossing]`；Crossing = 带稳定 event_id 的
  几何事件（edge_a/edge_b/point/kind/multiplicity）
- 类型：PROPER / SHARED_ENDPOINT_FAN / SHARED_ENDPOINT_TOUCH / TANGENT
  （**固定容差带 0.5px 内一律 TANGENT 单独计数**，不赌落在哪侧）/
  OVERLAP（重合线段单独建模，不塞四类）
- 三个口径面 = 同一清单上的过滤器（路由理论 = 去 SHARED_ENDPOINT_*；
  证书 visual = PROPER+FAN；自检 = 自有规则）→ "理论 + fan = visual"
  成为恒等式，对账退化为断言
- 前置核对已完成：30/30 现有交付恒等式成立（零隐藏缺陷）
- 性质测试：分类互斥、完备、event_id 稳定、口径过滤符合契约、重复
  计算一致、量化前后差异可解释
- Kendall τ 埋点：记录 τ + 样本数 + bootstrap CI + floor 误杀率 +
  最佳候选被提前淘汰比例；τ 门分两种——硬约束门（数学确定的 floor
  破坏可安全淘汰）与质量代理门（需历史校准才可淘汰）；0.5 非永久
  固定门槛

### M3-A 增量路由缓存（先证等价，再扩预算）
- **两级缓存**：RouteCandidateCache（局部失效合法）+
  PairwiseCrossingCache（未变化边对复用，最终重新聚合完整清单——
  路径没变但邻居路径变了，交叉数也会变）
- 缓存键含版本号：metric_version / router_version /
  quantization_version / obstacle geometry hash
- **只覆盖候选生成与单边评分**；fan_spread / coincide 跨边耦合工序
  （读兄弟边状态）每次重跑
- **验收铁律**：full_eval_equivalence——增量结果与全量重算逐事件一致
  （不为速度牺牲确定性）；实测 invalidated_edge_count / cache_hit_rate /
  crossing_recompute_ratio / runtime_speedup（5-10/40 的失效比是假设
  不是承诺）

### M3-B Repair-in-the-loop LNS（placement 杠杆全集）
- 搜索目标 = **快速修复链后的交叉数**（根治 9→4/最终 6→8 类事故）
- 邻域五种轮换：交叉对中心（4 端点+一阶邻居 ≤7 自由节点）/ 行窗口 /
  环簇 / 固定种子随机子集 / **边通道邻域**（反复冲突的边组重新分配
  通道——区分"节点位置问题"与"通道分配问题"）
- 子问题：槽位交叉表预计算，二次分配型，CP-SAT 毫秒级，输出 top-3
  多样解（彼此移动不同节点）
- 接受准则：截断链后交叉数严格改善——**τ 硬规则**：截断链与完整管线
  τ < 0.5 时接受步骤只用完整管线（预算砍 1/3 也执行）；最终仍过
  完整管线入库
- 防循环：禁忌表（近移动节点+槽位组合 N 步内不重复）；预算 60-100
  邻域评估/图
- **FAS 变体**（cycle-first 的实现形态）：反馈环是 CLD 核心语义不是
  要消除的结构——FAS 只做行分配工具（回边集合为枚举变量，含最小
  FAS 与 +1/+2 次优），回边经外侧通道/弧线/环骨架恢复为有意义的
  因果关系；目标非最小 FAS 规模（考虑被切断主环数、环共享关系、
  回边中心拥堵、恢复后的环形态）
- **验收**：dense ≥3/8 certified（规模依 M1 漏斗调整——M1 若翻 2+
  张则 M3 缩为"缓存+LNS 只补剩余图"）；非 dense 零回归

### M4 架构切片（strangler，每片语料字节不变；穿插执行）
切片顺序（DeliveredGeometry 独立成片，内部计算态 ≠ 交付态分离）：
1. LayoutState 数据类（内部计算状态）
2. DeliveredGeometry（交付态，即 M2-A 正式化）
3. evaluate(state) -> Metrics（三视图合一：证书/路由器/自检调用同一
   实现 + 性质测试钉死——单一实现多视图，不三份并行）
4. PlacementGenerator / EmbeddingGenerator 接口（M1 按 dot 挑战者模式
   先接入，此处正式化）
5. 修复链 Stage 化：每工序声明 frozen / reads / writes / 保证四级
   （must_preserve 违反回滚；should_improve 交最终接受协议；
   may_change；requires_revalidation）+ floor 不恶化不变量
6. Portfolio 编排（最后）
前置：render3d / layout3d 彻底删除（在第①片之前——休眠代码是重构
噪声）
**长期验收指标**（每阶段记录）：Generator Diversity（生成器间最终
节点序的 Kendall tau 距离——名称不同而排列相似 = 假多样性）/
Final Evaluation Cost（缓存后全管线评估是否可承受）/ Regression Cost
（每加一项能力的语料验证成本）

### M5 Preference Lab（独立研究卡，不进主线）
- 同图 4 候选 → floor 预筛 → 并排两两比较（A/B/平手/都差 + 固定原因
  词表 + 一句自由文本）→ JSONL → Bradley-Terry（特征差 logistic +
  L2）→ 留一图验证（按图 ID 划分，不按候选对随机划分）
- **两类比较分开统计**：同生成器不同参数（学参数效果）vs 跨生成器
  （学结构偏好）——不混
- 第一版限 6-8 核心特征（crossing / alignment / symmetry / cycle
  regularity / spacing / arc complexity / fan symmetry /
  compactness），其余经主动学习逐步加入（10-20 有过拟合风险）
- 主动选对：评分器不确定或 J2-J4 指标冲突的对优先问；每次 ≤10 对
- **反向利用**：反复出现但现有特征解释不了的原因标签 = 缺失特征 →
  新增并由所有者确认——交互式校准的正式产出机制
- 定位：偏好模型只是 J0-J4 合格候选间的排序器（打破平局），不是裁判；
  历史判定记录（五连修、对称展开等带原因的裁定）回填为种子数据

### M6 证书 UX（低成本）
- 证书四内部状态：VALID_CERTIFIED（显示质量等级）/ VALID_UNCERTIFIED
  （显示实测指标与原因）/ INVALID_GEOMETRY（显示具体错误）/
  EVALUATION_INCONSISTENT（引擎内部口径不一致——tourism 类，提示重新
  计算，不给未经验证的等级；用户可继续查看/导出）
- 证书面板先实测后等级：交叉数量、交叉位置、压框、锚点、J2、最终
  评级、未达标原因 + "3 处交叉，拖动节点 X 可消除"类改进提示
- 等级永不卡交付；手工调整后回放管线实时重评
- 公开 "certified" 准则文档；证书带版本号/口径版本/几何哈希（未来
  评级变化可解释是布局变了还是标准变了）

## 4. 三语料制（Golden / Challenge / Synthetic，非互斥）

- **Golden**：已认证结果 + 字节锚保护集合
- **Challenge**：dense 与复杂结构压力集（可与 Golden 重叠）
- **Synthetic** 四类（M1 验收即用，10-15 张起步）：已知平面图 / 已知
  非平面图 / 已知反馈环结构的图 / 不同 fan-互惠-度分布组合图——
  顺带校准下界算法与平面化恢复

## 5. 明确不做（negative decisions）

| 不做 | 理由 |
|---|---|
| neato/circo 作为主要生成器 | 力导向优化应力/排斥不优化交叉；降为可选实验 |
| 巨型 ILP（位置+顺序+路径+锚点+曲率+全部交叉变量一把梭） | 模型膨胀、几何约束难线性化；分层组合优化替代 |
| 贝叶斯优化/学习型代理 | 30 图规模不支持；保守筛选+最终复核替代 |
| 偏好模型深度神经网络 | 18 张图数据规模不足；线性模型权重可读可核对 |
| 继续给 polish 加参数 | A/B/C 实验证死 polish 盆地天花板 = 0 |
| 3D 复活 | 已退役裁定不变 |
| 为认证率放宽认证标准 | 22/30 是有真实质量约束的 73%；扩搜索空间，不降裁判尺 |

## 6. 风险与护栏

| 风险 | 护栏 |
|---|---|
| 拓扑零交叉 ≠ 几何可行（框/锚点破坏嵌入） | EmbeddingArtifact 两阶段分验 + 吸附后拓扑回验 + 误差链三指标定位损失层 |
| 新生成器扰动已认证图 | 触发门 + 零扰动自动门（几何哈希比对 + 通道命中日志，"门未触发"显式记录）+ 合成留出集防过拟合 |
| 阶段指标误导采纳 | 三层评价契约（代理无交付权限）+ repair-in-the-loop + τ 硬规则 |
| LNS/SA 计算爆炸 | 增量缓存先证等价 + 每图预算 60-100 + 禁忌表 + 单图时限超时降级 |
| 重构行为漂移 | strangler 逐片 + 每片字节不变 + 244 测试 + 长期指标监控 |
| dense 目标定错 | 更新规则先于数字："实测 certified_b 率向下取整到 x/8，再留一张余量" |

## 7. 验收总标准（全计划的不变承诺）

**至少一张 dense uncertified → certified_b，22 张非 dense + 1 张已认证
dense 全部保持几何与认证，244 tests 全绿，经典语料字节锚不破。**
不以 finalist 数量、代码量或阶段指标改善作为成功标准。

## 8. 待拍板（最终清单）

1. **dense 北极星更新规则**：已采"实测率取整到 x/8 − 1 余量"方案；
   M1/M3 实测后按规则出数，你确认即可
2. **发布面解冻**：M1 稳定后独立做（不与算法变更同版本）；四处旧口径
   表述 + 版本号/CHANGELOG
3. **render3d/layout3d 删除**：已定 M4 片①之前执行（无需再拍板，除非
   你反对）
4. **阈值调参**（锚角 20°、贴靠 12/16、CV 0.35 等）：看过渲染随时说
5. **preference_lab 判定会话形式**：查看器内置 vs 独立页面（M5 开工时问）

## 9. 当前进行中

- 零扰动自动门：23 张非靶图真跑重比（后台），恒等式核对已 30/30 过
- 全部完成后即开工 M2-A DeliveredGeometry
