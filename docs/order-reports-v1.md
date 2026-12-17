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

## 2. 锚位分配约束（v2 任务 6）——候选过滤，不是证书门

**裁定：候选过滤 + 违反时报告**。理由：把「每侧 ≤2 锚 / 同侧间距 ≥12px /
近卡平行线净距 ≥12px」升为全引擎硬门会翻转既有 best 图（owner 手拉
classic-cld 的 crowding 自身即有同侧多锚），而 ground truth 不应被门拦下
（与「角度≥8° 门连 ground truth 都拦」同一教训）。执行面：

- **构造层（候选过滤）**：flow-grid / axial-web 两模式按构造保证锚位分散
  （一行/带状分布天然每侧 ≤2）；maneuver 臂（n>10 portfolio）的秩序罚分层
  继续按其卡面口径执行。
- **证书层（违反时报告）**：`anchor_alloc` 报告项只在出现违反时发射，逐条
  给出 `节点 侧: N anchors (max 2)` / `节点 侧: 间距 Xpx (min 12)`。
- **不做全局硬门**（待 owner 裁定是否升门；数据经 `anchor_alloc` 积累）。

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
