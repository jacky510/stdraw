# 布局家族规则表 v4（唯一表，无例外清单）

> 正本依据：owner 裁决 2026-12-16（n=10 全面纳入规则表、禁止任何例外/
> 豁免清单、n=11~20 仅作安全边际）；规划全文
> 规划正本：仓库外 `~/Documents/hermes-reports/stdraw-plan-v4-glm54.md`（本机私人路径，不入开源库）。
> 本文件是引擎内实现的口径正本：`stdraw/family_rules.py`（判据与匹配器）、
> `stdraw/cert_gates.py`（家族门集）、`stdraw/mode_registry.py`（tier-0 槽位）。
> 规则表版本号：`RULE_TABLE_VERSION = "v4-1"`。

## 1. 规则表（按优先级从上到下匹配，命中即停）

| # | 触发条件（全部满足） | 家族 | 质量门（必须过） | 不适用门（明示豁免，非例外清单） | 阈值校准依据（实测） |
|---|---|---|---|---|---|
| R1 | L_main ≥ 9 ∧ k_core ≥ 4 ∧ Ax ≤ 4px ∧ Sym ≤ 0.16 | axial-web（线先家族） | 轴 adherence ≤ 4px（1024 归一化）；线镜像未配对边比 ≤ 0.16；0 视觉交叉（含扇形对）；0 路由交叉（采纳门）；共用硬门全过 | pitch_uniform、column_snap24、cv_le_035（机械均匀度门；owner v3-B4：CV/间距均匀度不作为线先形态审美否决项；ADR-0018/0019 同理） | tragedycloud 正本实测：Ax=0.0、Sym=2/13=0.154（v 带两条闭环弦无镜像孪生，环方向单侧固有不对称——草案 0.15 为测量前数字，按「以 fixture 为准回改判据」校准至 0.16） |
| R2 | L_main ≥ 9 ∧ k_core ≥ 4（Ax > 4px 或 Sym > 0.16 或轴向构造不可用） | flow-grid（行带秩序家族） | 主链单行等距（行内间距 CV ≤ 0.10）；支节点同列（列偏差 ≤ 2px）；扇形 0 视觉交叉（fan-X=0 硬门）；0 路由交叉（采纳门）；锚位共用硬门 | 轴类门（无轴概念）；同上机械均匀度门 | bullwhip-10 / growth-burden-10（L=10/9，k=7/8）；random-n10 全部 20 张实测命中本行（L=9-10，k=7-8） |
| R3 | L_main ≤ 8 ∧ k_core ≥ 2 ∧ ChainDom ≤ 0.5 | ring | 环槽位弧长等距 + 环内 0 交叉（既有环口径） | 主链等距门 | 传统环图口径；**草案判据与 fixture 对拍存在错位**（brand-flywheel ChainDom=0.75、classic-cld-growth-and-burden k=6 但 fixture 家族为 spine-wing），见 §3 |
| R4 | Br ≥ 0.4 ∧ k_core ≤ 1 | spine-wing | 主链等距 + 翼镜像（既有刺猬口径） | 轴 adherence | 叶多的星形图 |
| R5 | 兜底 | spine-wing 单翼（既有链兜底） | 主链等距 + 0 交叉 | — | n≤10 短链图全部落入 R4/R5 |

R0（前置通用锚位约束，全家族生效）：单侧锚点数上限、同侧相邻锚间距
下限——**落地方式 = T3 构造期约束（本卡未含，见 §4 轮次状态）**；现行
证书面已带 `anchor_alloc` 报告项（`stdraw/order_reports.py`，违反才发射）。

## 2. 判据定义（全部可计算，单源 `stdraw/family_rules.py`）

| 符号 | 含义 | 计算方式 |
|---|---|---|
| L_main | 主链长（节点数） | 核心子图最长简单路径（n≤14 精确 DP Held-Karp，n>14 有界 DFS 步数上限 40000，确定性） |
| k_core | 环数 | 环秩 E − V + C（核心子图连通分量数 C） |
| Ax | 轴 adherence（可达值） | **轴向构造的达成值**（非预言值）：对 axial-web 构造几何测轴节点组 x 离散（order_reports 口径），按 1024 画布归一化。对 GLM 草案「p90 分位」的偏离：owner 批准的 v3-B 校准口径（axis 节点组离散 ≤4px）优先——「以 fixture 为准回改判据」 |
| Sym | 线镜像误差 | 镜像配对边账本：每条边映射到端点镜像边，未配对数/E；**线上取位节点的关联边豁免**（它们是闭合线内容而非网线；founder：regulation 骑 scarcity–extraction 对角线） |
| Br | 支节点比 | 度=1 节点数 / 核心节点数 |
| ChainDom | 主链支配度 | L_main / 核心节点数 |

## 3. R3/R4/R5 的机器行口径（fixture 对拍结论，default 修正 #1 执行记录）

对拍工具：`tools/rule_table_crosscheck.py`（51 图快照
`tools/rule_rows_snapshot.json`）。实测结论：

- **golden 8 图 + classic 19 图全部落 R5**（L_main=3-7）——它们不命中
  R1/R2，tier-0 槽位不抢占，既有结构链照常交付，**字节零漂移**
  （golden gate 8/8 ALL GREEN、baseline identical 实测）。
- **全部 20 张 random-n10 命中 R2**（L=9-10，k=7-8）——远超 v4 草案预估
  的 3 张（i00/i01/i04）。这些图的交付是否变化由 R2 质量门决定：
  flow-grid 构造过不了「0 交叉」采纳门的图回落既有链、字节不变。
- GLM 草案的 R3/R4/R5 拓扑判据（ChainDom ≤ 0.5 / Br ≥ 0.4）与 8 份
  fixture 的家族归属**没有完全对齐**（环家族 fixture 的 ChainDom 到
  0.75；spine-wing fixture 的 k_core 到 6）。按 default 修正「以 fixture
  为准回改判据」，本轮落地口径为：
  - R1/R2 = 规则表驱动的新家族（本文件 §1 判据 + 质量门 + 采纳门）；
  - R3/R4/R5 = **由既有结构链的检测器决定交付家族**（检测器就是
    fixture 校准的：ring-column/spine-wing/layered 的分工与 8 份
    fixture 逐张一致）；机器回归行 = 交付证书的 `placement` 字段。
  - 草案的 ChainDom/Br 判据保留在上表作校准备忘，标注「未达 fixture
    对齐，细化待后续卡」——不作为本轮交付判据。

## 4. 回归底线（v4 §2：规则表状态锚定零漂移）

- 每图回归行 = `(命中规则行, RULE_TABLE_VERSION) → 输出哈希`。
- 规则行与版本均未变 → 输出逐字节不变；变化 → `intentional_changes.md`
  登记（旧/新哈希、命中规则、几何不变量核对、三关验收）。
- 采纳失败（质量门/采纳门拒绝）的候选图：规则行未变、交付逐字节不变、
  **不落 trace 行**（同一张规则表状态锚定要求字节相同）；拒绝决策可由
  `tools/rule_table_crosscheck.py` 确定性复算。
- 家族采纳图跳过 portfolio 竞选（`meta.portfolio.arm =
  "family-rule-skip"`，如实记录）——规则表状态锚定键在交付家族上。

## 5. 轮次状态（2026-12-16 本卡实测后）

| 轮 | 状态 | 实测 |
|---|---|---|
| T1 fan-X | **部分完成**：根因修复（trial 的交付 parity 视觉扫描自 round-2 起嵌在 `return None` 之后为死代码——实测 trial 0 交叉而交付 3 扇叉的直接原因，已修复并带 repair-chain parity）。**遗留**：bullwhip-10 的 3 处视觉叉实测为全链单行的跳链弦互穿（orders→backlog/production、inventory→orders、backlog→production），非草案预估的支节点扇形——弦通道（chord lane）属路由引擎新特性，需专门卡；采纳门下 bullwhip/growth-burden 回落既有链（字节与基线一致，零回归） |
| T2 tragedycloud 认证 | **完成**：R1 接管，grade best、0 交叉、Ax=0.0、Sym=0.154、机械门三键 N/A（报告项保留实测值） |
| T3 锚位构造期约束 | **机制已落地并全家族验证（分支 anchor-alloc-construction-r0 @ 79303bb，2026-12-17 收口）**：R0 = 单侧 ≤4 / 同侧 ≥12px（单一真源 `routing.ANCHOR_SIDE_MAX` / `ANCHOR_SIDE_MIN_PX`），owner 2026-12-17 三裁决落地：① mutual 对 rail/offset-pair = **单边双线样式**，一对同侧端点计 1 个锚位单元、对内轨距豁免（表 1.2 / ADR-0007 定义段已同步）；② dense 家族整体豁免 R0（6px 槽网格 = fan-d17 fixture 校准下限）；③ **整侧联合重排**三层 = `anchor_alloc_joint_recovery`（构造改写边 + 质量触发边的候选池重评/换入/邻锚腾位，全边 G-SNAP 门，失败逐字节回滚）+ final-delivery repair family 3（v4 级违反触发重坐）+ family 2 corner-hit 选锚 R0 兼容过滤。执行面六层（构造占用+锚侧分裂 / anchor_snap R0 门 / reseat / joint / 交付末端 family 3 / 证书报告项）。**报告仪器修正**：anchor_alloc 同侧间距度量从 |dx+dy|（符号抵消产生幻影违反，实测谎报 10.5 vs 真实 13.5）改为与 routing 同源纯切向口径。**实测（23 图三态 sweep，base=main 158c504）**：anchor_alloc 违反 140→19（−86%）；growth-burden-10 x1 vc4 aa7 gf0 → **x0 vc1 aa0 gf0**（验收对照达标）；金标准 8/8 逐字节 ALL GREEN；确定性双跑 23/23 零漂移；规则表三态 = PASS（23 图，22 registered in intentional_changes.md）。**残余（owner 真渲染亲判项）**：19 条 aa 违反集中 snap-deferred/arc 密集图；7 图真实质量代价（i04 x2→4 vc3→5 gf+1、i07 gf+1、i12/i15 best→uncertified、bullwhip vc+1 gf+1、i03 vc+1、i05 交叉+1）——joint 全部尝试换入，均被全边门拒绝（无更优合规候选），按裁决属 R0 约束的真实代价，对比图随卡交付 |
| T4 规则表硬化 + n 门移除 | **完成**：判据计算器 + 匹配器（family_rules.py）、tier-0 槽位、interim n>10 门已移除；证书 `family_rule` 行只在采纳时落（金标准/未采纳图字节零变化） |
| T5 有意变更登记 | 工具就绪（`tools/rule_table_crosscheck.py` + `tools/rule_state_manifest.py` + `intentional_changes.md`）；登记范围以 sweep 实测变化集为准 |
| T6 n=11-20 安全边际压测 | 未开始（语料生成 + 30 张标注 = 独立卡；引擎能力上限 n≤20 硬限不变） |
