# order-reports-v1 — 秩序层报告项与锚位分配约束口径表（唯一一张表）

> 正本依据：返修规格 v2（2026-12-15 owner 拍板「派」，default 独立复核后修
> 正）任务 1/2/4/6 + v3 任务 B；founder fixtures =
> `benchmarks/manual/tragedycloud-manual-layout.json`（axial-web / 线先家族）
> 与 `benchmarks/manual/climate-policy-manual-layout.json`、
> `benchmarks/manual/healthcare-capacity-manual-layout.json`（4 行带 × 4 列
> 网格 gold）。本文是唯一口径表，不留隐式开关。

## 1. 实现落点

| 项 | 落点 | 性质 | 发射条件（金标准 8 图零字节变化由此保证） |
|---|---|---|---|
| `anchor_alloc` | `stdraw/order_reports.py::anchor_alloc_report`，证书 `reports` | **报告项**（非门） | n≥10 且违反约束集时发射（§2）；干净分配 = 无行（金标准小图为字节冻结基线，不入统计） |
| `arc_length_cv` | 同文件 `arc_length_cv_report`，证书 `reports` | **报告项**（环口径主指标） | ring 模式且环节点 ≥10；radial 模式且环节点 ≥10 |
| `role_alignment` | 同文件 `role_alignment_report`，证书 `reports` | **报告项** | spine-wing / comb-bilateral 模式且 n≥10 |
| `axial_web_reports`（`axis_adherence` / `line_mirror_error` / `on_line_placement`） | 同文件 `axial_line_reports`，证书 `reports` | **报告项**（先报告、不阻塞 grade，数据积累后再裁定升门） | n≥10 且结构实测命中（≥3 节点轴簇 ≤6px / 镜像边对 / 线上取位 ≤5px） |
| flow-grid 模式 | `stdraw/flowgridlayout.py`（detect/place/trial + `portfolio_candidate`） | **gt10 portfolio 候选源**（P2 严格更优裁决） | n>10 进 portfolio（与 maneuver 臂同门）；n=10 激活为本卡待拍板项（实测：corpus random-n10 链长 9-10/10 与目标图不可分，激活必破 n≤10 字节冻结） |
| axial-web 模式 | `stdraw/axialweblayout.py`（detect/place/trial + `portfolio_candidate`） | **gt10 portfolio 候选源**（P2 严格更优裁决） | 同上；founder fixture 回渲 best/0 交叉为形态对照基线 |

## 2. 锚位分配约束（v2 任务 6 → v4 计划 T3 升级）——构造期约束 + 违反时报告

**裁定（v4 计划 T3，owner 2026-12-16 拍板）：构造期约束**（round-3 论证：
候选过滤会破坏已达标指标产生连锁修复；无解时允许锚侧分裂，仍禁止超限
输出）。约束集（R0，全家族生效，n≥10 scope）：**单侧锚点 ≤4、同侧相邻
间距 ≥12px**，单一真源 = `routing.ANCHOR_SIDE_MAX` / 
`routing.ANCHOR_SIDE_MIN_PX`（报告项阈值与构造约束同源，原「每侧 ≤2」
口径由本表废止）。**豁免口径（owner 2026-12-17 裁决）**：① mutual 对
straight-rail / offset-pair 是**单边双线样式**——一对的同侧两端点计为
**1 个 R0 锚位单元**，对内轨距（`RAIL_SEP_MIN` 6px / offset-pair sep
4~9px）不计违反，R0 的 12px 只约束**不同边**的同侧锚点间距；② dense
家族整体豁免 R0（见下）。执行面（四层）：

- **构造层 1（route_all 占用约束）**：逐边占用记账（{(box,side): 切向
  坐标}），合规最优候选与 legacy 赢家同用 first-minimum 口径——legacy
  赢家已合规时两者必为同一候选（逐字节零漂移）；自然候选全不合规时生成
  **锚侧分裂候选**（其它朝向侧的合规槽位 + line/arc/wrap 通道，槽位阶梯
  确定性 ±12px）；仍无解 = `r0_degrade` 如实记录。
- **构造层 2（anchor_snap R0 门）**：tier-1 候选验收加 R0 检查；已在
  标准锚/dense 槽网格上但 R0 违反的端点重进 sweep 重选。
- **交付层（anchor_alloc_reseat，新通道）**：交付链最末（mutual form
  normalize 之后）的违反触发式重坐——同侧 2px 确定性扫描槽位优先、
  朝向侧分裂槽位兜底，线/弧平移 + vg 整边重排双通道，全量 G-SNAP 门
  纪律，被门拒绝 = 如实失败记录（不硬拧）。
- **质量回收层（anchor_alloc_joint_recovery，owner 2026-12-17 裁决③）**：
  整侧联合重排轮——对被约束改写的边（r0_records）与「交付仍带交叉或
  净距不足」的质量触发边，按当前占用重评完整候选池；合规且严格更优的
  候选经全边 G-SNAP 门换入；只有无约束干净赢家更优时，**联合重排同侧
  冲突邻锚**（最小位移阶梯、逐移动过门、失败逐字节回滚）腾出槽位后再
  评再换。确定性：记录序 + 固定阶梯，无 RNG。
- **交付末端 R0 重坐（final_delivery_repair family 3）**：corridor
  nudge / corner-hit re-anchor（在 reseat 之后运行）可能把端点挪进
  R0 违反位（实测 growth-burden-10 word W 9.5px）；family 3 = v4 级
  违反触发重坐（2px 阶梯 + 逐移动试检 + 族证书验收回滚），family 2
  选锚时同步做 R0 兼容过滤（不制造 family 3 要修的违反）。
  family 3 与 family 2 过滤均带 n≥10 金标准护栏。
- **证书层（违反时报告）**：`anchor_alloc` 报告项只在出现违反时发射，逐条
  给出 `节点 侧: N anchors (max 4)` / `节点 侧: 间距 Xpx (min 12)`——
  构造期约束同数 enforcement 下，出现报告行即意味着 degrade/reseat 拒绝
  路径真实发生（诚实边界）。
- **scope**：n≥10（与报告项发射域一致；金标准 8 图字节冻结基线不动，
  golden gate 8/8 为回归证据）。
- **不做全局硬门**（数据经 `anchor_alloc` + `meta.anchor_alloc_construction`
  积累后由 owner 裁定是否升门）。

原 T3 落地时登记的两处受保护口径冲突已由 owner 2026-12-17 裁决收口：
mutual 对 straight-rail 轨距按**定义澄清**豁免（单边双线样式，不入 R0
锚点计数，见上「豁免口径」①）；dense 槽网格按 **fixture 优先校准**保留
6px（`DENSE_GRID_STEP`，fan-d17 正本实测打包下限），R0 scope 收窄为
**非 dense 家族**（构造层 / anchor_snap 门 / reseat / 报告项四层同步；
edge-placement-rules-v1 §1.2 与 ADR-0007 定义段已同步）。

### 2.1 返修轮 3 口径（2026-12-18，评审打回轮落地）

第一轮实测暴露：R0 约束**不该参与布位目标**，且合规最优是惩罚最小化而
非门洁净——三处补充口径（均为违反触发 / 非违反逐字节零漂移）：

- **布位反馈口径（`routing.ROUTING_LEGACY_CALIBER` 挂起上下文）**：
  layered 管线的 polish 路由成本爬山与 gated-reorder 触发/候选门组，
  量的是**路由硬门**（用于布位），喂入 R0 过滤路由会同时扭曲爬山成本
  面貌与触发判据（实测 i04：布位漂移 + 24px repack、交叉 2→4，而
  r0_records 为**空**——约束从未改写候选，只污染了布位目标）。该块内
  构造过滤挂起，R0 退出合规仍由交付链（交付期 fresh route_all /
  anchor_snap R0 门 / reseat / joint recovery）承担。实测：i04 布位
  逐字节回到 base、交叉 2（与 base 持平）。
- **构造层 1b（route_all 联合腾位，records `mode: "joint"`）**：约束
  即将改写 legacy 赢家且合规候选显著更差时，先尝试**构造期联合腾位**
  ——沿同侧最小位移阶梯挪让冲突邻锚（逐移动过全量 G-SNAP 门 + R0 点
  检查，任一失败逐字节回滚），腾位成功且重评后的 legacy 赢家合规、
  分数不劣于合规候选、且被移动邻锚的**证书口径净距全局不劣**（低于 max(原值, clearance) 即整体回滚——被移动边自己的门看不见第三框，实测 i02 20.1→6.8 由本检查拦下）时采纳之。实测：growth-burden-10 交叉 0（优于
  base 的 1）、`adopters->word` 走 joint 路径。
- **交付层 phase 2（reseat 质量触发端点阶梯）**：合规最优允许「贴框」
  （净距是分数惩罚不是硬过滤），被 R0 改写过的边可能交付净距不足
  （实测 i07 N00->N02 8.9px 贴 N03，其合规子集内无「净距+锚角双洁」
  候选）。reseat 增设第二阶段：对净距 < clearance 的边走同款 2px 槽
  位阶梯，仅接受**严格改善净距**且过全量 G-SNAP 门 + R0 点检查的
  移动（字节快照回滚）。实测：i07 净距 16.9、geo fail 0（base 为
  净距达标 / gf0）。
- **epidemic ring-rescue × R0（owner 评审裁定 C，2026-12-18）**：R0
  为出口硬约束——reposition-rescue 候选按**交付 parity**（探针链跑
  完整交付链含 R0 reseat / joint recovery）搜索，仅当候选保持零交叉
  且全部硬门（含 R0）洁净才可采纳；全部不合格则 rescue 如实失败
  （grade 保持 uncertified，stderr 留 "no fully-qualified
  zero-crossing candidate"，trace 无 post_layout_reposition）。
  `test_epidemic_rescued_to_best` 已按新口径改写并留注。

## 3. 已证伪、禁止回潮的口径（v2 评论 4714/4715 同步）

- ~~canvas_aspect / content_fill 统一门~~（fan-d12/fan-d17/classic-cld 全不达）；
- ~~枢纽相邻出边角差 ≥8°~~（owner 手拉 classic-cld 两条 0.0° 边清晰可读）；
- ~~残节点同心圆内层 / 堆圆心~~（无枢纽不造中心）；
- ~~正多边形 / 双正方形~~（与单环弧长等距 ground truth 冲突）。
- CV / 间距均匀度不作 axial-web 形态的审美否决项（owner 版 CV 0.287 审美
  胜出自动版 0.147——CV 与线对称是独立维度）。

## 4. fixture 家族分派（两族口径，按模式分派）

| 家族 | fixtures | 口径 |
|---|---|---|
| 盒先（box-first） | classic-cld / fan-d12 / fan-d17 / brand-flywheel / random-n10-* / epidemic / climate-policy / healthcare-capacity（网格） | `role_alignment` / 网格行带 / 环弧长等距（`arc_length_cv`） |
| 线先（axial-web，线先逻辑） | tragedycloud | `axis_adherence` / `line_mirror_error` / `on_line_placement`；CV 不否决 |

## 5. 校准数字（founder fixture 实测，逐字来自 README 留证段）

- 轴簇离散 ≤4px（fixture 中轴 x∈430±3）；镜像对残差 2/6/14px；
- 线镜像斜率差 0.4°~2.6°，线长比 ≤1.02；
- 线上取位 offset 3.5px（regulation，校准点；读图目测约 2 倍偏高，判定前
  按 vision-acceptance 校准带 V/2 修正）。

## 6. 口径正本迁移指针（v4 规则表，2026-12-16）

布局家族判据、R1/R2 质量门与机械均匀度豁免的口径正本自 v4 起
迁移至 `docs/family-rule-table-v4.md`（唯一表，无例外清单）；本文的
报告项定义（anchor_alloc / arc_length_cv / role_alignment /
axial_* 测量函数）继续有效，作为该表的测量层。R1/R2 家族的
门语义（硬门 / N/A 槽）以 cert_gates.py 的 FLOWGRID_SET /
AXIALWEB_SET 为实现正本。
