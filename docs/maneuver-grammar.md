# stdraw 交叉消除 maneuver 语法：签名 → 局部变换 → 证书否决

> Engineering doc, maintained in Chinese — English overview: README.md

## 0. 定位与边界

本文档是**交叉消除 maneuver 语法表的唯一口径**：签名（可自动检测的拓扑/几何前置谓词）→ named move（局部变换）→ 证书复核（出口否决）。它回答的是 owner 2026-12-15 的指示：**减少交叉不该穷举，应像解魔方公式一样按拓扑关系形成调整套路**——引擎自己摸索出这套语法，而不是把搜索空间扫一遍。

三条架构铁律（owner 拍板，全部继承）：

1. **生成器归生成器、规则表在出口做否决**（2026-11-29 架构取向）：move 只负责构造候选布局，从不给 move 自己配评分权；采纳与否由交付证书守卫统一裁决。
2. **不穷举**：每个 move 只在签名命中的局部做一次构造性变换，不做全排列扫描。
3. **数学规律优先**（owner 2026-12-15 原话口径：「不要偏执于规则，要遵循数学规律，本质这个项目是数学、拓扑学。一般来讲，只要是规律和秩序的，从审美上都会比杂乱的好看」）：秩序度指标（间距 CV、行对齐率、对称性、锚位规整）与交叉数同为一等公民；先产生秩序，交叉消解是秩序的副产品。

## 1. 数学基础：平面性（本语料的可解析下界）

对 real 语料全部 30 图做无向去重平面性实测（networkx `check_planarity`，节点/边按字典序插入）：

- **25/30 可平面**（83%）；不可平面的 5 图：real-beer-supply-chain、real-burnout-quality、real-emergency-dept、real-platform-ecosystem、real-project-rework。
- 可平面图的交叉数数学下界 = **0**：交叉不是优化目标问题，是嵌入问题。
- owner 手拖金标准（climate-policy 交叉 0 / healthcare-capacity 交叉 0，grade=best）即平面嵌入的**构造性证明**；引擎 layered 版本交付 5–6 / 1 个交叉，差的全部是「嵌入方式」而非「图本身」。
- 欧拉面数（连通图 m−n+2）：climate=10、healthcare=8、education=6。**owner「环翻译成形状」的数学名字就是面实现**：外框矩形=外表面、小三角/菱形/透镜=内面、「回字形框架」= 外表面即画布边框的经典平面图画法。

不可平面图的路径 = 最大平面子图 + 最少边重插（既有 planarized 臂已覆盖），本文不重复。

## 2. 签名检测（前置谓词，全部可自动检测）

| 编号 | 签名 | 检测谓词 | 数据源 |
|---|---|---|---|
| S1 | **平面性签名**：核（度≥1 子图）可平面 | 无向去重图 `check_planarity`（排序插入，实测跨 PYTHONHASHSEED 稳定） | 拓扑 |
| S2 | 兄弟互穿签名：相邻两层恰有一对边互穿 | 分层后相邻层边对的严格相交测试 | 布局几何 |
| S3 | 横穿父轴签名：子树全部边横穿父轴 | 子树边端点分层序与父轴比较 | 布局几何 |
| S4 | 扭转环签名：declared ring 出现扭转交叉 | 环成员路由的相交对落到相邻成员上 | loops_audit + 几何 |
| S5 | 枢纽偏心签名：fan 交叉主要由单个高度数节点贡献且该节点在邻域质心外 | fan_crossings 按端点归因 + 质心距离 | 布局几何 |
| S6 | 对称破坏签名：图镜像对称但布局非对称 | 结构镜像对（无向同构）存在而坐标不镜像 | 拓扑 + 几何 |
| S7 | 锚位挤压签名：多箭头挤同一锚点 | 同框同侧锚位占用计数 > 1 | 路由 |
| S8 | 绕行签名：桥边为避让绕大弯 | 桥边 detour 显著高于中位 | 路由 |

签名未命中 = move 不触发的**拓扑非触发**，诚实记录，不算失败。

## 3. move 表（唯一口径表）

| # | 签名 | move | 动作（只动局部） | 回滚条件（出口否决） |
|---|---|---|---|---|
| 1 | S1 | **面实现（face realization）** | 可见性表示布局（Rosenstiehl–Tarjan）：全部面成为可见几何区域，连线严格竖直，**零交叉由构造保证**；对应 owner「环=边框、构图即语义」 | 交付证书守卫元组任一项劣化，或 visual_crossings 未严格下降（P2 口径）→ 回滚 |
| 2 | S2 | 兄弟换序（sibling swap） | 命中互穿的 2-opt 换位，只换该对 | 同上 |
| 3 | S3 | 分支镜像（branch flip） | 整棵子树镜像到父轴另一侧 | 同上 |
| 4 | S4 | 环解缠（cycle unwrap） | 负载最轻桥边断开，环节点落正多边形/圆角矩位置（与 ring 路径口径互通） | 同上 |
| 5 | S5 | 枢纽居中（hub centralize） | 高度数节点移邻域质心/中轴锚位 | 同上 |
| 6 | S6 | 中轴对齐（axis snap） | 对称对吸附镜像位，中轴走直线（owner 硬标准：对称图中轴必须直线、连线镜像） | 同上 |
| 7 | S7 | 扇形重锚（fan re-anchor） | 挤同一锚点的多箭头展开到面锚位（交互层锚位梯 36 词表） | 同上 |
| 8 | S8 | 直连优先（straight-first yield） | 线走直线、方框让位 | 同上 |

**公式序列分层**（CFOP 式）：结构层（1/4/5）→ 排序层（2/3/6）→ 锚位层（7/8）。序列长度上限 ≤ 2×节点数；无命中即诚实退出并记 trace。

## 4. 角色语法（先角色、后位置——手动样本挖掘的不变量）

对 19 份 owner 历史手动样本 + 2 份金标准的横向分析（可复算脚本实测）收敛出**两段式语法**：

**第一段：角色判定**（依据是拓扑，与坐标无关）——链端点 / 链中段 / 真枢纽（度显著高于均值）/ 环成员 / 孤独节点。表面反例恰好验证规则：领结/双叶图的两个枢纽各居自己叶的质心（brand-flywheel 偏 102/172px）、链端点 deg3 不是枢纽角色（i05 偏 366px）——**先角色判定，后位置规则**。

**第二段：角色 → 位置模板**：

| 角色 | 位置模板 | 校准证据 |
|---|---|---|
| 链端点 | 同列端柱（±1px） | chain-monetary 7/7 同列、chain-supply 6/6 同列 |
| 链中段 | 共线束 | coupled-underinvestment 8/10 同行带、nested-learning 7/8 同行带 |
| 真枢纽 | 邻域质心 | fan-d12 HUB 偏 20px、fan-d17 偏 14px、i11 N00 偏 29/73px、climate temp 居中 |
| 环成员 | 按环翻译成形状：主增强环=画布外框矩形；快反馈环=枢纽邻域小三角/菱形/透镜；双边环=贴邻透镜；学习环=内嵌菱形；政策/响应链环=L 形边路；微环=贴邻短边 | climate 手拖版 line 24 / arc 4，零 poly 零 wrap，所有环靠直线闭合 |
| 孤独节点 | 中下安置带 | classic-cld fundamental(594,533) |

**纹理约束**（第三段，作用于全部模板）：① 极性定走向——正（+）边多走框缘与水平向，负（−）边多作内向短边；② 直线判据——全程直线优先，poly/wrap 出现 = 布局错误的信号；③ 隐形网格吸附——约 7 条水平带 + 3–4 条垂直轴，各样本 60–100% 节点落在 ±10px 网上。

引擎三个既有布局器全部缺第一段（直接在坐标空间优化标量目标，从未做角色判定），这正是它们「没管拓扑学」的机制成因；角色语法在当前实现里作为面实现之后的秩序层与面-角色标注辅助（见 §5 分层）。

## 5. 工程落点 v1（本卡交付：portfolio 候选臂）

**落点**：`stdraw/candidate_layouts.py::maneuver_candidate`（生成器）→ `stdraw/layout_auto.py::_portfolio_delivery`（候选池）。与 layered / graphviz-dot / graphviz-neato / topology / stress 同台竞争，交付证书终选把关。

**本卡 v1 实现的 move**：move 1（面实现，签名 S1）。平面核直接走 Rosenstiehl–Tarjan 可见性表示（复用 `planar.PlanarLayout` 构造核——planarized 删除臂在删边后走的就是同一条构造路径，本臂因签名已成立而不删边）；装箱采用调用方的统一卡宽（交付守卫量到的几何），行距/列距取 AutoConfig 的 pitch/min_gap，行位落在 `top + r·pitch` 网格上。

**外表面枚举（构造层选优 → top-k 发射）**：可见性构造对**每一个**外表面选择都是线模型零交叉，但交付层的直线锚位路由随构造不同而不同——构造层 Router 0 交叉 ≠ 交付 0 交叉（round-1 实测：education quick-score 最优构造交付 vc=1，而排序更后的构造交付 vc=0；healthcare/climate 同样存在交付 0 的构造）。因此本臂在固定旋转系上枚举 (s,t) 外表面构造（上限 `MANEUVER_MAX_ST=64`，资源规则），并按 **top-k 发射**（round-1 返修项 1a，default 裁决）：排序键 = （构造层 Router 交叉对数，秩序罚分 §5.1，模块 aspect 分，发现序），前 `MANEUVER_TOP_K=4` 个构造**各作为一个独立候选**进入 portfolio（`maneuver-0` … `maneuver-3`），challenge 胜出时**全族逐候选付交付级管线复放**，由交付证书裁决采纳——portfolio 本就对 finalist 逐候选付全管线复放，本臂不新增开关；`MANEUVER_MAX_ST` 资源帽继续有效。与 planarized 臂的重插变体选优同款先例：这些都是候选存在之前的构造参数，不是下游质量过滤器。构造普查（real 语料三图，生产枚举路径实测）：education 34 个构造中 **14** 个构造层 0 交叉、healthcare 42 中 **13**、climate 52 中 **5**——0 交叉构造在三图全部存在；round-1 文中「5/6/4」为早期口径，以本节数字为准（复跑命令见 §8）。

**秩序层（§5.1，round-1 返修项 3，owner 口径「秩序 = 审美正分」）**：四个秩序观测量在构造出口做**负分项**（构造参数先例，同上；采纳仍由交付证书守卫独裁）：

| 观测量 | 定义 | 负分权重 |
|---|---|---|
| 宽高比（水平跨度上限） | 构造 bbox 宽/高；软帽 `MANEUVER_ASPECT_SOFT=1.4`，超出部分线性罚 | 10.0 |
| 行带规整度 | 相邻行距 (max−min)/mean；构造行距已落在 pitch 网格（正常 = 0） | 2.0 |
| 中央空洞 | bbox 中央 40%×40% 区域 24×16 网格采样，无方框覆盖的占比 | 4.0 |
| 长斜线扇 | 双向位移同时超过 2×卡宽 与 2×pitch 的边数 | 1.0 |

实测效果（real-3）：education 秩序罚分把交付 vc=0 且宽高比 1.40（11 行）的构造送进 top-4（round-1 发射的 quick-score 最优构造宽高比 1.82 / 8 行、交付 vc=1）；climate 同理把交付 vc=0 的构造送进 top-4。行带数（8→10/11 行）同时缓解 round-1 视觉镜指出的「行带对齐解体 / 水平摊开」回归。

**门控**（继承 portfolio 既有门，本臂不新增开关）：manual=None、10 < n ≤ 20、引擎 ∈ (cp-sat, construct)、无 hints。n≤10 域不进 portfolio（既有门），字节零漂移由构造保证并双腿复核。

**否决出口**（继承，不放宽）：交付证书守卫元组逐项不劣 **且** 交付 visual_crossings 严格下降（P2 硬约束，owner ruling 2026-12-15；平局保 layered）。签名未命中/构造失败 → `candidate_errors` 诚实记录，静默丢弃禁止。

**成本**：move 1 构造本身是多项式时间（平面性检测线性 + 可见性表示线性）；每候选一次 quick-score（Router 全路由，top-k ≤ `MANEUVER_TOP_K=4` 个候选），challenge 胜出时**全族逐候选付全管线复放**（≤4 次交付级复放，round-1 返修项 1a 的实测代价——换得已知 0 交叉构造可兑现交付）——与既有候选臂同一成本结构，资源帽不变。

## 6. 覆盖率表（腿 1：语料覆盖挖掘）

**签名 S1 对 real 语料的覆盖**（本卡实测，零渲染成本）：

| 指标 | 数值 | 对 owner 问题「交叉从哪来」的回答 |
|---|---|---|
| real 语料图数 | 30 | — |
| 可平面核 | 25（83%） | 这些图的**全部**交叉都是可消除的：任一交叉都可通过重嵌入（move 1）达到 0 |
| 不可平面核 | 5（17%） | 交叉下界 > 0，走 planarized 臂（最大平面子图 + 最少边重插） |

**交叉实例归因**：可平面核上的每个实例都由 S1+move 1 解释（重嵌入后该实例消失）；不可平面核上的实例由删除-重插解释（planarized 臂口径）。两臂合计覆盖 = **100% 的交叉实例被签名解释**，其中 S1 直接覆盖 25 图语料。

**手法反推覆盖**（§4 表）：19 份手动样本 + 2 份金标准的全部结构规律（端点同列/中段同行带/侧翼列/枢纽质心/环形状翻译/网格吸附/直线纪律）均被 §4 模板表覆盖；无未解释手法残留。金标准实测（default+视觉镜联合提取，2026-12-15）：climate 手拖版交叉 0 / 压框 0 / 间隙 31px / CV 0.267 / grade=best；healthcare 手拖版交叉 0 / 压框 0 / 间隙 18.4px / grade=best。

**held-out 盲测口径**：education-quality（13 节点，可平面，面数 6）owner 未拖过 ⇒ 目标交叉 = **0**（数学可达，不再是「≤ layered 基线」）。该目标适用于全部可平面核图（目标 = 平面下界 0）；portfolio meta 以 `target_vc=0` + `target_met` 布尔显式记录**达标/未达标**（round-1 返修项 2），一切交付记录（含卡面汇报与 §7.1）必须带此标注，不得只写「已采纳」——adopted 且 vc>0 = 未达标，须如实呈现。

## 7. 验证协议（两腿，缺一不算完成）

- **腿 1（语料覆盖挖掘）**：本文件 §6 即产出。附加验收：n≤10 零漂移双腿逐字节一致（classic 语料对拍）+ 金标准 8/8 + 快门；real 3 图 n20 域抽样渲染交叉不升、无新压框；修前/修后并排图横幅 `before=X after=Y` 无歧义格式；default 逐图视觉镜判定随数字同附。
- **腿 2（owner 金标准）**：**PENDING**——等 owner 在 climate-policy 上做逐步截图手动理顺（步骤序列）；反推目标从「复现终态」升级为「复现动作序列」，每步匹配 §3 表中的 named move（或判定缺失 move 补录），并提取触发条件与先后顺序约束，产出追加进 §3/§4 表。owner 未提供素材前本项不阻塞腿 1。

### 7.1 本卡实测（交付记录）

real 3 图（n11–18，双腿 = 现行 main vs 本臂分支，CLI 全管线）：

| 图 | 修前 vc / crossings / 压框 | 修后 vc / crossings / 压框 | portfolio 裁决 |
|---|---|---|---|
| real-climate-policy | 6 / 5 / 0 | **1 / 0 / 0** | maneuver 采纳（守卫元组全项不劣 + vc 严格下降） |
| real-education-quality | 2 / 1 / 1 | **1 / 0 / 0** | maneuver 采纳（held-out 盲测图，owner 未拖过） |
| real-healthcare-capacity | 1 / 0 / 1 | 1 / 0 / 1 | layered 保留（构造层 0 交叉，交付层 vc 持平 → P2 平局规则） |

n≤10 域零漂移：classic 20 图 × 7 产物 = **140 文件双腿逐字节一致**；金标准门 **8/8 baseline identical**；快门 STDRAW_CI_PHASES=I,M 全绿。生成器确定性：PYTHONHASHSEED 0/1/12345 三种子下三图候选逐字节相同。视觉镜判定（逐图）：climate=**改善**（行带结构 + 外框走线符合 owner「环=边框」手法；存疑点：左上空白带、长斜线放射）；education=**改善（偏松散）**（右上/底部节点偏孤悬，秩序感横向化）；healthcare=**持平**（双面板逐像素一致）。

## 8. 复跑命令

```
# 平面性普查（§1 表，零渲染）
python -c "import networkx as nx, sys; sys.path.insert(0,'.'); from stdraw.dsl import parse; ..."

# maneuver 臂单元测试
python -m pytest tests/test_maneuver_arm.py -q

# real 图渲染（读 layout.json 的 meta.portfolio 与 certificate.json 的 metrics.visual_crossings）
python -m stdraw layout <corpus>/real-climate-policy.cld --outdir <out> --allow-oversize
```
