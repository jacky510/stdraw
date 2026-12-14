# A 档双腿 sweep 漂移登记册

> Engineering doc, maintained in Chinese — English overview: README.md

## 0. 用途与边界

- A 档逐字节门（`docs/validation-tiers.md` §1 / §2.1）是「改前基线腿 vs 改后腿双跑 + 逐图比对 + 报漂移」的**流程门**：它没有可重祝福的存储基线，漂移只能被**逐项登记并经批准放行**，不存在「刷基线」这个动作。本册是登记落点。登记 = 承认字节变了 + 用逐图质量对比证明没有变差；登记不改任何门。
- 存储型冻结基线与本册分开处理、各自按再生协议：`tests/baselines/`（ortho-v1 冻结，改动须卡面明令 re-baselining）、`tests/golden/baseline.json`（金标准集，重祝福须经批准，命令 `python tests/golden_gate.py --update-baseline`）。
- 每条登记的前提：auto 配方硬门阈值与 grade 语义**零放宽**。发现需要放宽即停手回报，不得登记。
- 每条登记写明：批准来源 / 变更内容 / 两腿口径 / 汇总数字 / 漂移归因 / 逐图表 / 冻结基线处置 / byte-pinned 消费方影响。一条登记对应一次合入主干的默认行为变更。

## 1. 登记 #1：回路读图层 + lens-chain 布点 + 路由提速（2026-11-25）

### 1.1 批准来源与变更内容

- **批准**：owner 2026-11-25 对「A 档漂移按合法漂移逐项登记放行 → 合入主干」的显式批准（三个选项取「登记放行」）。金标准集基线的重祝福另有 operator 同日的裁决（收口时统一重祝福一次），见 §1.8。
- **变更内容**（`CHANGELOG.md` Unreleased）：① 回路中心标签默认显示（id + 名称 + 方向符号；极性仍只用颜色区分，不加 +/- 符号）；② 回路成员边默认顺回路方向弧线，直线 / 折线只在弧不可交付时按评分回退，证书 `loop_arcs.fallbacks` 逐边记实测原因；③ `@delay` 边标记（DSL 往返一致）与边中点双短线；④ lens-chain 布点（纯双环图）；⑤ 路由候选剪枝提速（精确下界剪枝 / 互指对分离 memo / bbox 间隙预检，输出逐字节不变）。
- **新增硬门**：`loop_labels_clear`（标签不压卡不压线不与他标签重叠）、`delay_marks_clear`、`lens_pairs_closed`、`lens_pair_min_sep_ge_12`——只加不减；既有门阈值与 grade 语义零改动。

### 1.2 两腿口径

- 基线腿 = 主干 `39830f9`（改前，2026-11-24 23:18 → 11-25 03:02）；改后腿 = 分支 `d96a2ce`（2026-11-25 04:23 → 07:40）。改后腿与最终树 `5fb5643` 引擎等价：`d96a2ce..5fb5643` 无引擎文件变更（只动测试 / 金标准基线 / 文档），另抽样 13 图 / 7 类引擎 / 91 个产物逐文件重渲比对 0 差异。
- 工具与口径：`benchmarks/tools/sweep_tiers.py --tier A`，`cp-sat-layered`（Python 3.12 + ortools），同机双腿；rc 语义同 `docs/validation-tiers.md` §0.1（rc=1 = `geometry_report.json` fail>0，交付物照常落盘；质量结论看证书 grade）。
- 比对面：layout.json / certificate.json / geometry_report.json / demo-2d.html（按 index 记录的 sha256）。

### 1.3 汇总

| 项 | 数 |
|---|---|
| 两腿 rc=0（进入逐字节比对） | 44 图 |
| 字节漂移 / 一致 | **44 / 15** |
| classic 20 图 | 4 个产物全漂 |
| random n10×19 + n20×5（24 图） | **只有 `demo-2d.html` 变**（layout / 证书 / 几何报告逐字节不变） |
| 双腿 rc=1（既有失败，两腿相同） | 15 图 |
| 基线腿 TIMEOUT → 改后腿 rc=1 | 1 图（random-n20-i18） |
| 丢门 / 删除门行 / 交叉增加 / 视觉交叉增加 | **0 / 0 / 0 / 0** |
| 新增门行 | 20 图（均为 `loop_labels_clear`） |
| grade 迁移 | best→best ×20、crossed-certified→同 ×8、uncertified→同 ×16（**0 图升降**） |
| 布点模式 / 卡间距 | 44 图全部不变 |
| 44 图 sweep 墙钟合计（含并发负载噪声，仅参考） | 4874.4s → 3677.7s（−24.6%） |
| `loops_audit.json` | 44 图逐字节一致 |

### 1.4 漂移归因

- **classic 20 图**：新增回路标签 1–6 个（变更①）、直线→弧线（变更②）、证书多 1 道硬门行（`loop_labels_clear`）。线型分布不变的 5 图：eroding-goals / shifting-the-burden / wage-price-spiral（bowtie-vertex 模板出图，回路边按布点模板交付直线，证书 `loop_arcs.fallbacks` 逐边记「mode template」）、fixes-that-fail / learning-flywheel（symmetric，基线腿已是弧线为主）。
- **random 24 图**：无声明回路，①②不触发；只有 `demo-2d.html` 内嵌脚本 / 样式常量（标签层 + Loops 开关）变。
- **净距变化 6 图**（边-盒最小净距 px，硬门 ≥16）：arms-race 147.0→171.4、soil-erosion 32.5→55.3、debt-spiral 55.7→67.6（升）；brand-flywheel 33.0→18.6、induced-demand 43.0→34.7、burnout-attrition 25.5→26.2（降但全部门内）。

### 1.5 逐图质量对比（44 图，两腿 rc=0）

表头：engine=布点引擎；gates=硬门通过数/总数；crossings / visual=图论交叉与视觉交叉；line kinds=交付线型分布；loop labels=回路标签数；min clear=边-盒最小净距 px；card gap=最小卡间距 px；placement=布点模式。b→n = 基线腿 → 改后腿。

| graph | engine | grade b->n | gates b->n | crossings b->n | visual b->n | line kinds b -> n | loop labels b->n | min clear b->n | card gap b->n | placement b->n |
|---|---|---|---|---|---|---|---|---|---|---|
| classic/arms-race | ring-construct | best->best | 11/11 -> 12/12 | 0 -> 0 | 0 -> 0 | {"line": 4} -> {"arc": 4} | 0 -> 1 | 147.0 -> 171.4 | 113.3 -> 113.3 | ring-cycle -> ring-cycle |
| classic/brand-flywheel | ring-construct | best->best | 11/11 -> 12/12 | 0 -> 0 | 0 -> 0 | {"arc": 2, "line": 6} -> {"arc": 8} | 0 -> 3 | 33.0 -> 18.6 | 56.6 -> 56.6 | ring-cycle -> ring-cycle |
| classic/bullwhip | column-construct | best->best | 12/12 -> 13/13 | 0 -> 0 | 0 -> 0 | {"arc": 2, "line": 4} -> {"arc": 5, "line": 1} | 0 -> 2 | 21.8 -> 21.8 | 36.0 -> 36.0 | column-chain -> column-chain |
| classic/burnout-attrition | column-construct | best->best | 12/12 -> 13/13 | 0 -> 0 | 0 -> 0 | {"arc": 1, "line": 5} -> {"arc": 6} | 0 -> 2 | 25.5 -> 26.2 | 36.0 -> 36.0 | column-chain -> column-chain |
| classic/classic-cld-growth-and-burden | spine-construct | best->best | 13/13 -> 14/14 | 0 -> 0 | 0 -> 0 | {"arc": 2, "line": 11} -> {"arc": 8, "line": 5} | 0 -> 6 | 20.0 -> 20.0 | 35.0 -> 35.0 | spine-wing -> spine-wing |
| classic/debt-spiral | ring-construct | best->best | 11/11 -> 12/12 | 0 -> 0 | 0 -> 0 | {"line": 6} -> {"arc": 6} | 0 -> 2 | 55.7 -> 67.6 | 75.6 -> 75.6 | ring-cycle -> ring-cycle |
| classic/eroding-goals | bowtie-construct | best->best | 11/11 -> 12/12 | 0 -> 0 | 0 -> 0 | {"line": 6} -> {"line": 6} | 0 -> 2 | 124.0 -> 124.0 | 108.2 -> 108.2 | bowtie-vertex -> bowtie-vertex |
| classic/fishing-collapse | ring-construct | best->best | 11/11 -> 12/12 | 0 -> 0 | 0 -> 0 | {"arc": 2, "line": 7} -> {"arc": 7, "line": 2} | 0 -> 5 | 18.4 -> 18.4 | 22.0 -> 22.0 | ring-cycle -> ring-cycle |
| classic/fixes-that-fail | sym-construct | best->best | 11/11 -> 12/12 | 0 -> 0 | 0 -> 0 | {"arc": 4, "line": 1} -> {"arc": 4, "line": 1} | 0 -> 2 | 44.2 -> 44.2 | 36.0 -> 36.0 | symmetric -> symmetric |
| classic/induced-demand | ring-construct | best->best | 11/11 -> 12/12 | 0 -> 0 | 0 -> 0 | {"arc": 2, "line": 5} -> {"arc": 7} | 0 -> 4 | 43.0 -> 34.7 | 68.0 -> 68.0 | ring-cycle -> ring-cycle |
| classic/learning-flywheel | sym-construct | best->best | 11/11 -> 12/12 | 0 -> 0 | 0 -> 0 | {"arc": 4, "line": 1} -> {"arc": 4, "line": 1} | 0 -> 2 | 44.3 -> 44.3 | 36.0 -> 36.0 | symmetric -> symmetric |
| classic/limits-to-growth | column-construct | best->best | 12/12 -> 13/13 | 0 -> 0 | 0 -> 0 | {"arc": 2, "line": 5} -> {"arc": 6, "vg": 1} | 0 -> 3 | 17.7 -> 17.7 | 36.0 -> 36.0 | column-chain -> column-chain |
| classic/population-logistic | column-construct | best->best | 12/12 -> 13/13 | 0 -> 0 | 0 -> 0 | {"arc": 3, "line": 2, "poly": 1} -> {"arc": 5, "poly": 1} | 0 -> 3 | 16.7 -> 16.7 | 36.0 -> 36.0 | column-chain -> column-chain |
| classic/renewable-resource | column-construct | best->best | 12/12 -> 13/13 | 0 -> 0 | 0 -> 0 | {"arc": 3, "line": 3, "poly": 1} -> {"arc": 5, "line": 1, "poly": 1} | 0 -> 3 | 23.5 -> 23.5 | 36.0 -> 36.0 | column-chain -> column-chain |
| classic/shifting-the-burden | bowtie-construct | best->best | 11/11 -> 12/12 | 0 -> 0 | 0 -> 0 | {"line": 8} -> {"line": 8} | 0 -> 4 | 110.0 -> 110.0 | 95.1 -> 95.1 | bowtie-vertex -> bowtie-vertex |
| classic/soil-erosion | ring-construct | best->best | 11/11 -> 12/12 | 0 -> 0 | 0 -> 0 | {"arc": 2, "line": 6} -> {"arc": 8} | 0 -> 3 | 32.5 -> 55.3 | 66.0 -> 66.0 | ring-cycle -> ring-cycle |
| classic/success-to-the-successful | ring-construct | best->best | 11/11 -> 12/12 | 0 -> 0 | 0 -> 0 | {"arc": 3, "line": 5, "poly": 2} -> {"arc": 4, "line": 4, "poly": 2} | 0 -> 3 | 23.5 -> 23.5 | 32.0 -> 32.0 | ring-cycle -> ring-cycle |
| classic/tragedy-of-the-commons | column-construct | best->best | 12/12 -> 13/13 | 0 -> 0 | 0 -> 0 | {"arc": 2, "line": 4} -> {"arc": 5, "line": 1} | 0 -> 2 | 18.1 -> 18.1 | 35.0 -> 35.0 | column-chain -> column-chain |
| classic/urban-migration | column-construct | best->best | 12/12 -> 13/13 | 0 -> 0 | 0 -> 0 | {"arc": 1, "line": 7} -> {"arc": 8} | 0 -> 3 | 17.7 -> 17.7 | 36.0 -> 36.0 | column-chain -> column-chain |
| classic/wage-price-spiral | bowtie-construct | best->best | 11/11 -> 12/12 | 0 -> 0 | 0 -> 0 | {"line": 6} -> {"line": 6} | 0 -> 2 | 116.0 -> 116.0 | 100.7 -> 100.7 | bowtie-vertex -> bowtie-vertex |
| random/random-n10-i00 | cp-sat | uncertified->uncertified | 11/12 -> 11/12 | 2 -> 2 | 2 -> 2 | {"arc": 3, "line": 10, "vg": 3} -> {"arc": 3, "line": 10, "vg": 3} | 0 -> 0 | 16.7 -> 16.7 | 24.0 -> 24.0 | layered -> layered |
| random/random-n10-i01 | cp-sat | uncertified->uncertified | 10/12 -> 10/12 | 2 -> 2 | 3 -> 3 | {"arc": 1, "line": 11, "poly": 2, "vg": 2} -> {"arc": 1, "line": 11, "poly": 2, "vg": 2} | 0 -> 0 | 17.4 -> 17.4 | 36.0 -> 36.0 | layered -> layered |
| random/random-n10-i02 | ring-construct | uncertified->uncertified | 10/11 -> 10/11 | 1 -> 1 | 2 -> 2 | {"arc": 2, "line": 14} -> {"arc": 2, "line": 14} | 0 -> 0 | 20.1 -> 20.1 | 53.0 -> 53.0 | ring-cycle -> ring-cycle |
| random/random-n10-i03 | ring-construct | uncertified->uncertified | 8/11 -> 8/11 | 0 -> 0 | 3 -> 3 | {"arc": 2, "line": 14} -> {"arc": 2, "line": 14} | 0 -> 0 | 18.7 -> 18.7 | 50.0 -> 50.0 | ring-cycle -> ring-cycle |
| random/random-n10-i04 | cp-sat | uncertified->uncertified | 11/12 -> 11/12 | 2 -> 2 | 2 -> 2 | {"arc": 2, "line": 11, "poly": 1, "vg": 2} -> {"arc": 2, "line": 11, "poly": 1, "vg": 2} | 0 -> 0 | 16.8 -> 16.8 | 24.0 -> 24.0 | layered -> layered |
| random/random-n10-i05 | cp-sat | uncertified->uncertified | 11/12 -> 11/12 | 1 -> 1 | 1 -> 1 | {"arc": 2, "line": 12, "vg": 2} -> {"arc": 2, "line": 12, "vg": 2} | 0 -> 0 | 16.6 -> 16.6 | 36.0 -> 36.0 | layered -> layered |
| random/random-n10-i06 | cp-sat | uncertified->uncertified | 10/12 -> 10/12 | 1 -> 1 | 2 -> 2 | {"arc": 3, "line": 11, "poly": 2} -> {"arc": 3, "line": 11, "poly": 2} | 0 -> 0 | 18.0 -> 18.0 | 20.0 -> 20.0 | layered -> layered |
| random/random-n10-i07 | cp-sat | uncertified->uncertified | 11/12 -> 11/12 | 1 -> 1 | 2 -> 2 | {"arc": 6, "line": 9, "vg": 1} -> {"arc": 6, "line": 9, "vg": 1} | 0 -> 0 | 17.9 -> 17.9 | 20.0 -> 20.0 | layered -> layered |
| random/random-n10-i08 | ring-construct | uncertified->uncertified | 10/11 -> 10/11 | 1 -> 1 | 2 -> 2 | {"arc": 1, "line": 14, "vg": 1} -> {"arc": 1, "line": 14, "vg": 1} | 0 -> 0 | 20.7 -> 20.7 | 31.2 -> 31.2 | ring-cycle -> ring-cycle |
| random/random-n10-i09 | planarized | crossed-certified->crossed-certified | 8/8 -> 8/8 | 1 -> 1 | 1 -> 1 | {"polyline": 16} -> {"polyline": 16} | 0 -> 0 | 40.0 -> 40.0 | 98.0 -> 98.0 | layered -> layered |
| random/random-n10-i10 | planarized | crossed-certified->crossed-certified | 8/8 -> 8/8 | 1 -> 1 | 1 -> 1 | {"polyline": 16} -> {"polyline": 16} | 0 -> 0 | 46.3 -> 46.3 | 94.0 -> 94.0 | layered -> layered |
| random/random-n10-i11 | ring-construct | uncertified->uncertified | 11/11 -> 11/11 | 0 -> 0 | 0 -> 0 | {"arc": 3, "line": 12, "vg": 1} -> {"arc": 3, "line": 12, "vg": 1} | 0 -> 0 | 18.5 -> 18.5 | 24.0 -> 24.0 | ring-cycle -> ring-cycle |
| random/random-n10-i13 | ring-construct | uncertified->uncertified | 9/11 -> 9/11 | 1 -> 1 | 3 -> 3 | {"arc": 1, "line": 13, "poly": 2} -> {"arc": 1, "line": 13, "poly": 2} | 0 -> 0 | 18.5 -> 18.5 | 54.1 -> 54.1 | ring-cycle -> ring-cycle |
| random/random-n10-i14 | cp-sat | uncertified->uncertified | 11/12 -> 11/12 | 2 -> 2 | 2 -> 2 | {"arc": 2, "line": 12, "vg": 2} -> {"arc": 2, "line": 12, "vg": 2} | 0 -> 0 | 17.4 -> 17.4 | 20.0 -> 20.0 | layered -> layered |
| random/random-n10-i15 | ring-construct | uncertified->uncertified | 9/11 -> 9/11 | 0 -> 0 | 1 -> 1 | {"arc": 3, "line": 12, "poly": 1} -> {"arc": 3, "line": 12, "poly": 1} | 0 -> 0 | 17.8 -> 17.8 | 34.0 -> 34.0 | ring-cycle -> ring-cycle |
| random/random-n10-i16 | planarized | crossed-certified->crossed-certified | 8/8 -> 8/8 | 1 -> 1 | 1 -> 1 | {"polyline": 16} -> {"polyline": 16} | 0 -> 0 | 49.1 -> 49.1 | 96.0 -> 96.0 | layered -> layered |
| random/random-n10-i17 | ring-construct | uncertified->uncertified | 10/11 -> 10/11 | 2 -> 2 | 2 -> 2 | {"line": 14, "vg": 2} -> {"line": 14, "vg": 2} | 0 -> 0 | 23.6 -> 23.6 | 54.1 -> 54.1 | ring-cycle -> ring-cycle |
| random/random-n10-i18 | ring-construct | uncertified->uncertified | 10/11 -> 10/11 | 2 -> 2 | 2 -> 2 | {"arc": 1, "line": 15} -> {"arc": 1, "line": 15} | 0 -> 0 | 23.4 -> 23.4 | 53.0 -> 53.0 | ring-cycle -> ring-cycle |
| random/random-n10-i19 | planarized | crossed-certified->crossed-certified | 8/8 -> 8/8 | 1 -> 1 | 1 -> 1 | {"polyline": 16} -> {"polyline": 16} | 0 -> 0 | 70.2 -> 70.2 | 529.6 -> 529.6 | layered -> layered |
| random/random-n20-i10 | planarized | uncertified->uncertified | 7/8 -> 7/8 | 7 -> 7 | 7 -> 7 | {"polyline": 32} -> {"polyline": 32} | 0 -> 0 | 35.6 -> 35.6 | 14.0 -> 14.0 | layered -> layered |
| random/random-n20-i11 | planarized | crossed-certified->crossed-certified | 8/8 -> 8/8 | 2 -> 2 | 2 -> 2 | {"polyline": 32} -> {"polyline": 32} | 0 -> 0 | 26.5 -> 26.5 | 96.0 -> 96.0 | layered -> layered |
| random/random-n20-i12 | planarized | crossed-certified->crossed-certified | 8/8 -> 8/8 | 3 -> 3 | 3 -> 3 | {"polyline": 32} -> {"polyline": 32} | 0 -> 0 | 27.7 -> 27.7 | 565.7 -> 565.7 | layered -> layered |
| random/random-n20-i13 | planarized | crossed-certified->crossed-certified | 8/8 -> 8/8 | 6 -> 6 | 6 -> 6 | {"polyline": 32} -> {"polyline": 32} | 0 -> 0 | 36.1 -> 36.1 | 330.8 -> 330.8 | layered -> layered |
| random/random-n20-i17 | planarized | crossed-certified->crossed-certified | 8/8 -> 8/8 | 2 -> 2 | 2 -> 2 | {"polyline": 32} -> {"polyline": 32} | 0 -> 0 | 17.2 -> 17.2 | 47.1 -> 47.1 | layered -> layered |

### 1.6 逐图门变化（仅有变化的图）

- classic/arms-race: gained ['loop_labels_clear']; removed []; lost []
- classic/brand-flywheel: gained ['loop_labels_clear']; removed []; lost []
- classic/bullwhip: gained ['loop_labels_clear']; removed []; lost []
- classic/burnout-attrition: gained ['loop_labels_clear']; removed []; lost []
- classic/classic-cld-growth-and-burden: gained ['loop_labels_clear']; removed []; lost []
- classic/debt-spiral: gained ['loop_labels_clear']; removed []; lost []
- classic/eroding-goals: gained ['loop_labels_clear']; removed []; lost []
- classic/fishing-collapse: gained ['loop_labels_clear']; removed []; lost []
- classic/fixes-that-fail: gained ['loop_labels_clear']; removed []; lost []
- classic/induced-demand: gained ['loop_labels_clear']; removed []; lost []
- classic/learning-flywheel: gained ['loop_labels_clear']; removed []; lost []
- classic/limits-to-growth: gained ['loop_labels_clear']; removed []; lost []
- classic/population-logistic: gained ['loop_labels_clear']; removed []; lost []
- classic/renewable-resource: gained ['loop_labels_clear']; removed []; lost []
- classic/shifting-the-burden: gained ['loop_labels_clear']; removed []; lost []
- classic/soil-erosion: gained ['loop_labels_clear']; removed []; lost []
- classic/success-to-the-successful: gained ['loop_labels_clear']; removed []; lost []
- classic/tragedy-of-the-commons: gained ['loop_labels_clear']; removed []; lost []
- classic/urban-migration: gained ['loop_labels_clear']; removed []; lost []
- classic/wage-price-spiral: gained ['loop_labels_clear']; removed []; lost []

### 1.7 双腿未交付图（rc 差异；不进入逐字节比对，两腿一致）

- random/random-n10-i12: rc base=1 new=1 (engine None)
- random/random-n20-i00: rc base=1 new=1 (engine None)
- random/random-n20-i01: rc base=1 new=1 (engine None)
- random/random-n20-i02: rc base=1 new=1 (engine None)
- random/random-n20-i03: rc base=1 new=1 (engine None)
- random/random-n20-i04: rc base=1 new=1 (engine None)
- random/random-n20-i05: rc base=1 new=1 (engine None)
- random/random-n20-i06: rc base=1 new=1 (engine None)
- random/random-n20-i07: rc base=1 new=1 (engine None)
- random/random-n20-i08: rc base=1 new=1 (engine None)
- random/random-n20-i09: rc base=1 new=1 (engine None)
- random/random-n20-i14: rc base=1 new=1 (engine None)
- random/random-n20-i15: rc base=1 new=1 (engine None)
- random/random-n20-i16: rc base=1 new=1 (engine None)
- random/random-n20-i18: rc base=TIMEOUT new=1 (engine None)
- random/random-n20-i19: rc base=1 new=1 (engine None)

`random-n20-i18`：基线腿在 sweep 的 900s 上限处超时（rc=TIMEOUT），改后腿 844.2s 落盘、rc=1（fail>0）；两腿都不是 rc=0，rc 分布两腿一致（44 / 15 / 1 → 44 / 16）。

### 1.8 冻结基线处置（与流程门分开报）

- `tests/baselines/`（ortho-v1 冻结 layout.json ×2）：ortho 配方未动，**逐字节零漂移、无需重祝福**（CI 相位 A 两例 fail=0）。
- `tests/golden/baseline.json`（金标准集 8 图）：按批准**统一重祝福一次**（提交 `5fb5643`）。语义零改动：8 图 `.cld` 与 `loops_audit` 三阶段 sha 全不变、8 图全 `best`、crossings 0、geo fail 0；「首次 → 最终」再变的 4 图 = 回路标签放置策略升级（门限未动）。三阶段 sha（前 8 位）：

| 图 | certificate（原始 → 首次 → 最终） | layout（原始 → 首次 → 最终） | 最终 门/模式 |
|---|---|---|---|
| eroding-goals | 7d9247af → f2a51ba3 → f2a51ba3 | ccf7c34c → bc79bfd9 → bc79bfd9 | 12/12 best bowtie-vertex（原 11/11 bowtie-vertex） |
| escalation | 3f3e8d49 → 85bf22ce → 85bf22ce | 7ebca7dd → 62f4d9f7 → 62f4d9f7 | 12/12 best ring-cycle（原 11/11 ring-cycle） |
| fixes-that-fail | 0a0a3d58 → 35111491 → 782b3f02 | d9e2824e → 66b67260 → 06d8d85b | 12/12 best ring-cycle（原 11/11 ring-cycle） |
| growth-and-underinvestment | 71cd636b → d66862ab → 3fed3a92 | 04289143 → 607c7125 → 9ed56e99 | 13/13 best column-chain（原 12/12 column-chain） |
| limits-to-growth | aad86759 → 8086fa7e → 40f1a1b1 | 4f3cbfc8 → 26b85c57 → 471faf6d | 12/12 best ring-cycle（原 11/11 ring-cycle） |
| shifting-the-burden | 26e3d37d → 7b965f47 → 7b965f47 | 9e23a836 → 9697587b → 9697587b | 12/12 best ring-cycle（原 11/11 ring-cycle） |
| success-to-the-successful | 8adc486a → 1d456cae → 1d456cae | 4708bb8d → 60986c80 → 60986c80 | 15/15 best lens-chain（原 12/12 layered） |
| tragedy-of-the-commons | 8e921bf6 → 1d1b841d → 0140239e | a2b7dff1 → 45cd6fd3 → 74da7074 | 12/12 best ring-cycle（原 11/11 ring-cycle） |

- **二次重祝福（回路标签药丸宽度改为解析式；主干 CI 红后的修复）**：批准 = owner 2026-11-25 对「修复前进」的显式批准，范围只限 8 图 layout 指纹。起因 = 回路 id（`R1` / `B1` 粗体拉丁）的药丸宽度原取「字体实测与解析式二者取大」，装了量宽字体的机器与无字体机器交付字节不同（主干 CI 的 demo 新鲜度门 + 金标准 layout 指纹 ×8 红；grade 与门 0 变化）；现改为只按解析式宽度（`textmetrics.analytic_width`，新增回归测试）。结果 = 8 图只有 layout 指纹变（下表，程序取自基线 JSON 新旧对照），certificate / loops_audit / `.cld` 指纹不变，grade / 门数 / 模式 / crossings 全不变：

| 图 | layout（原 → 现） | certificate | 门 / grade / 模式 |
|---|---|---|---|
| eroding-goals | bc79bfd9 → aaee6321 | f2a51ba3（不变） | 12/12 best bowtie-vertex |
| escalation | 62f4d9f7 → 6c86a2f1 | 85bf22ce（不变） | 12/12 best ring-cycle |
| fixes-that-fail | 06d8d85b → 1636f01c | 782b3f02（不变） | 12/12 best ring-cycle |
| growth-and-underinvestment | 9ed56e99 → 92e383e3 | 3fed3a92（不变） | 13/13 best column-chain |
| limits-to-growth | 471faf6d → 791991be | 40f1a1b1（不变） | 12/12 best ring-cycle |
| shifting-the-burden | 9697587b → d556fd37 | 7b965f47（不变） | 12/12 best ring-cycle |
| success-to-the-successful | 60986c80 → cf52211a | 1d456cae（不变） | 15/15 best lens-chain |
| tragedy-of-the-commons | 74da7074 → 09f848ef | 0140239e（不变） | 12/12 best ring-cycle |

  重祝福后的 8 个 layout 指纹与无字体机重渲结果逐张相同；`--update-baseline` 同时刷新计时参考（avg 1.02s / max 2.14s，WARN-only，不作门）。`demos/` 三个页面与 `docs/gallery/` 三张截图同引擎重渲（药丸窄 2–3px，证书面板截图不变）。

### 1.9 byte-pinned 消费方（STDRAW_PIN）

- 消费方现网 pin = `0.8.1`（提交 `4c3cfb4`），**未随本次合入移动**（pin 升级另有流程）；推主干不影响其现网产物。消费方按 `docs/consumer-repro.md` 用 pin 归档 + 独立环境复现。
- 代理对拍（无声明回路图 ×2：`hdd-wide-tickers`、`comb-supply-demand`）：layout / certificate / geometry_report / graph.cld 两树逐字节相同，仅 `demo-2d.html` 外壳变。
- **升级 pin 时的预期变化**：消费方真图声明 8 条回路，三件产物会变（回路标签 + 弧线 + 新门行），届时须走消费侧复现重验；A 档语料没有「comb-bilateral × 声明回路」组合（消费方图正是这个形态），建议 pin 升级时把它纳入回归夹具。

### 1.10 计时（同机、机器安静、5 轮中位，`python -m stdraw layout` 子进程墙钟，秒）

| 图 | 主干（改前） | 仅路由提速 | 最终树 | 最终树·无 OR-Tools |
|---|---|---|---|---|
| eroding-goals | 0.920 | 0.776 | 0.785 | 0.407 |
| escalation | 0.838 | 0.740 | 0.749 | 0.380 |
| fixes-that-fail | 0.972 | 0.770 | 0.795 | 0.402 |
| growth-and-underinvestment | 1.213 | 0.876 | 0.953 | 0.559 |
| limits-to-growth | 1.899 | 1.733 | 2.106 | 1.701 |
| shifting-the-burden | 1.285 | 0.827 | 0.863 | 0.467 |
| success-to-the-successful | 4.785 | 2.045 | 0.791 | 0.381 |
| tragedy-of-the-commons | 1.138 | 0.819 | 0.865 | 0.465 |
| **均值 / 最大** | **1.631 / 4.785** | **1.073 / 2.045** | **0.988 / 2.106** | **0.595 / 1.701** |

「仅路由提速」列 = 只含变更⑤ 的提交（精确等价剪枝，输出逐字节不变）；其后四项变更合计再降约 8%，但不是每图都降：success-to-the-successful 2.045 → 0.791（lens-chain 布点替代分层），limits-to-growth 1.733 → 2.106（弧线候选评分的代价）。金标准集（3–8 节点）全部 <2.1s。边界如实：「≤10 节点 2s 内」只在金标准集成立——10 节点随机稠密图仍有 12–450s 的既有慢例（非本次引入，另有卡跟进）。金标准门的耗时基线 `timing_ref` 只作 WARN 参考（>2 倍才告），不作门。

### 1.11 既有口径备注（非本登记引入，未改）

- `docs/validation-tiers.md` 写「A 档 61 图（classic 21）」，而 `sweep_tiers.graph_list("A")` 实际返回 62 个条目（classic 20 + examples 2 个同名条目 + random 40），同名条目在 index 里不单独留记录（两腿 index 各 60 条）。文档计数与工具不一致属既有问题，另卡对齐。

- **字体独立性只覆盖 CI 逐字节门的产物，不是全量**：回路标签药丸宽度已是解析式；节点卡片宽度仍走 `card_size()` → `text_width()`（字体实测与解析式取大），拉丁字母标签的卡片在装了量宽字体的机器上更宽 —— `examples/hdd-supply-chain`、`examples/longtail-coupled-loops` 有 / 无字体渲染字节不同。这是本登记之前的既有行为（改前主干同样如此），这两张不在 CI 逐字节门覆盖内，本次未改。

## 2. 登记 #2：demo 页 / CLI 摘要改为交付线型事实口径 + `--no-loop-labels`（2026-11-25）

### 2.1 批准来源与变更内容

- **来源**：登记 #1 收口时发现的「请求值 ≠ 交付事实」错位——demo 页 H1 与 CLI 摘要取 `meta.line_style`（CLI `--linestyle` 的请求值，默认 straight）印成「line style straight」，而 T10 之后回路成员边默认交付 loop-side 弧线（classic-cld 9 条边全弧线、页面标题却写 straight）。owner 实现卡跟进，卡面明令：改口径 + 新增 `--no-loop-labels` + 抽样证明页面文案漂移。属文案事实化修正，不是渲染行为变更。
- **变更内容**：① H1 与 CLI 摘要改按证书 `metrics.line_kind_counts` 印交付线型分布（如 `line kinds arc 8 / line 5`，确定性排序：计数降序、键名升序）；透镜链 H1 的「(lens arcs constructed)」特判随之退役——交付事实口径下 H1 不再可能误述线型；② 新增 CLI `--no-loop-labels`（整个标识层一个开关：回路标签 + `@delay` 延迟标记），关闭时证书 `loop_labels_clear` / `delay_marks_clear` 如实记 `N/A`（排出门计数、永不阻断、grade 语义不变，口径同 §3.1 manual N/A）；`honest_notes` 追加一条如实说明。
- **不放宽**：门阈值与 grade 语义零改动；默认腿全部产物（layout / certificate / loops_audit / graph / geometry_report）逐字节不变；`tests/baselines/`（ortho）与金标准集零漂移。

### 2.2 两腿口径与抽样证明

- 本次未跑全量 sweep：改动面只有 demo-2d.html 的 H1 一行与 CLI 控制台文案，按引擎类型抽样证明。两腿 = 主干 `9b33fde`（改前）vs 分支树（改后），同机同解释器（Python 3.12 + OR-Tools），每图逐文件比对 7 个产物（graph.json / graph.cld / layout.json / geometry_report.json / certificate.json / loops_audit.json / demo-2d.html）。
- 抽样 7 图覆盖登记 #1 逐图表出现过的全部 7 类引擎；结果（程序取自两腿比对输出）：

| 引擎类型 | 图 | rc 前/后 | 漂移产物 | 其余 6 产物 |
|---|---|---|---|---|
| ring-construct | classic-cld-growth-and-burden | 0/0 | `demo-2d.html`（仅 H1 一行） | 逐字节一致 |
| column-construct | bullwhip | 0/0 | `demo-2d.html`（仅 H1 一行） | 逐字节一致 |
| bowtie-construct | wage-price-spiral | 0/0 | `demo-2d.html`（仅 H1 一行） | 逐字节一致 |
| sym-construct | fixes-that-fail | 0/0 | `demo-2d.html`（仅 H1 一行） | 逐字节一致 |
| ring-construct（第 2 图） | arms-race | 0/0 | `demo-2d.html`（仅 H1 一行） | 逐字节一致 |
| cp-sat-layered | random-n10-i00 | 0/0 | `demo-2d.html`（仅 H1 一行） | 逐字节一致 |
| planarized-L1 | random-n10-i09 | 0/0 | `demo-2d.html`（仅 H1 一行） | 逐字节一致 |

- **7/7 图：唯一漂移产物 = `demo-2d.html`，且 diff 恰好只有 H1 一行**（请求值 → 交付计数）；其余 6 个产物逐字节一致，rc 两腿相同。据此外推：全量 sweep 影响面 = A 档 60 图各自的 `demo-2d.html` H1 一行（纯页面文案），下次全量 sweep 后腿自然覆盖复核。

### 2.3 冻结基线处置

- `tests/baselines/`（ortho-v1 冻结 layout.json ×2）：ortho 分支未动，零漂移。
- `tests/golden/baseline.json`（金标准集 8 图）：金标准钉的是 certificate / loops_audit（原始字节）与 layout 指纹，不钉 demo 页——引擎几何零改动，指纹不变（CI 金标准门实测复核）。

### 2.4 byte-pinned 消费方（STDRAW_PIN）

- 现网 pin 仍为 `0.8.1`，未随本登记移动。默认腿全部非 demo 产物逐字节不变；唯一漂移 = `demo-2d.html` 的 H1 一行。消费方若逐字节 pin demo-2d.html 需重对齐（现 pin 代际产物本就不含回路标签层）。

### 2.5 publishing face 同步

- `demos/` 三页同配方重渲（配方先在改前主干逐字节复现已提交产物 5/5，再换新引擎渲）：每页唯一 diff = H1 一行；`demos/classic-certificate.json` / `demos/classic-loops-audit.json` 逐字节不变。
- `docs/gallery/` 三张截图按既有配方重截（1280×860 / 1280×920）；`certificate.png` 不涉及本次改动面，未动。
- README.md / README_zh-CN.md / skills/stdraw/SKILL.md 补 `--no-loop-labels` 与交付线型口径说明；docs/grading-contract.md 附录 B 新增两节（`--no-loop-labels` N/A 口径、`line_style` 请求 vs 交付语义）；CHANGELOG Unreleased 两则。

## 3. 登记 #3：回路方向符号随绘制环流 + 药丸文字居中 + 透镜收窄 + 互指对记账（2026-11-26）

### 3.1 批准来源与变更内容

- **来源**：P1 画图质量视觉验收（2026-11-25 终审）的 A1（MAJOR）/ A2 / A3（MINOR）/ B6。owner 拍板四项一卡、同批重祝福；金标准 8 图指纹重祝福为预先批准（本卡交付时一次登记，无须再批）。
- **变更内容**：
  - ① 方向符号（A1）：原按回路种类写死（R = 顺时针、B = 逆时针）。现读绘制环流：≥3 成员按成员顺序的有向面积（成员中心多边形）；2 成员、或成员中心共线时按交付环（成员路由按回路序拼接）的有向面积；交付环保留每条路由的全部点，两条平行直线（互指对按直线交付）读作细环；判不出如实记录并退回种类默认。每枚标签记 `dir` / `dir_source`，证书 `metrics.loop_labels[].dir` 同步。
  - ② 药丸文字居中（A2）：`text-anchor: middle`，锚点取图标墨迹右缘与药丸右内缘的中点；药丸宽度解析式不变，布局指纹不因居中而动。
  - ③ 透镜收窄（A3）：`LENS_K` 0.6 → 0.32（每弧鼓出 0.30 → 0.16 × 弦长）。
  - ④ 记账（B6）：互指对里的非弧线成员记入 `loop_arcs.fallbacks`，单列 `mutual_pair_non_arc`，不评分、不动 `loop_edges_arced` 与 grade。
- **不放宽**：门阈值、grade 语义、模式链、锚点口径零改动；`lens_pair_min_sep_ge_12` 未动（靶图实测 28.4，成功致成功 38.0）；`LENS_BULGE_MIN` 0.15 未动。
- **提交**：`a948e89`（方向符号）`d429d8b`（居中）`63a31d8`（记账）`a845af3`（透镜）`0013928`（金标准重祝福）`31f0b27`（demos + gallery）`a1b0e61`（docs）`484be8d`（两成员回路的成员为直线时的环读数）；基线 = 主干 `78d75fe`。

### 3.2 验收数字（改前主干 vs 改后，同机同解释器，程序现读）

| 项 | 口径 | 改前 | 改后 |
|---|---|---|---|
| A1 反向回路：金标准 8 图 + 四节点靶图 + 延迟变体 | 符号扫掠标志 vs 绘制环流（验收报告算法） | 10 / 22（判不出 1） | 0 / 22（判不出 1） |
| A1 反向回路：去延迟变体 | 同上 | 9 / 20（判不出 1） | 0 / 20（判不出 1） |
| A2 药丸左右留白差 | 每枚 \|左留白 − 右留白\| 的最大值（22 枚） | 13.86 px | 0.52 px |
| A3 透镜宽 / 宽弦比：四节点靶图 eff~perf | 两弧同向重采样的最大间距 / 两锚点弦长 159.0 px | 133.4 px / 0.84 | 88.8 px / 0.56 |
| A3 透镜宽 / 宽弦比：四节点靶图 perf~lim | 同上（弦长 156.1 px） | 126.0 px / 0.81 | 82.2 px / 0.53 |
| A3 透镜宽 / 宽弦比：成功致成功（两个透镜同值） | 同上（弦长 150.0 px） | 128.0 px / 0.85 | 86.0 px / 0.57 |
| A3 鼓度 / 两弧最小间距（靶图） | lens_pair_min_bulge / lens_pair_min_sep | 0.3 / 28.4 | 0.16 / 28.4 |
| A3 画布（靶图 viewBox） | 宽 × 高 | 720 × 424 | 720 × 384 |

- **A3 未达验收值 ≤ 0.4，如实登记**：`LENS_K` 0.32 是现约束下的可达最优（靶图 0.56 / 0.53）。约束链（`LENS_K` × `LENS_GAP` 实测扫描，各 8 档）：
  - 鼓度下限门 `lens_pairs_closed`（`LENS_BULGE_MIN` 0.15）要求 `LENS_K` ≥ 约 0.32——`LENS_K` 0.30 时靶图落在门界上，14/15、grade 降为 uncertified。
  - 宽/弦 ≈ `LENS_K` + 两端锚点间距 / 弦长；44px 卡的对称角锚两端间距固定 38px，弦长 159.0 px 时下限即 0.56。要 ≤ 0.40 需弦长 ≥ 约 475px（`LENS_GAP` ≥ 约 470），而 `LENS_GAP` ≥ 360 时靶图退出 lens-chain（placement 为空、12/13）。
  - 验收报告给的配方（锚点间距 24 + 每弧鼓出 20）鼓度 = 20 / 159.0 = 0.126，低于 0.15 门界，同样过不了门。
  - 再窄只能动门、改锚点口径或放宽模式链——均不在本登记授权内，留 owner 决策。折中选项（未采纳，供决策）：`LENS_GAP` 330 时靶图宽/弦 0.44 / 0.42、门仍 15/15，但画布 888 × 608（现 720 × 384）、透镜绝对宽约 147px（现 89px）。

- **B6**：成功致增长的「绩效 ↔ 极限」互指对有 2 条非弧线成员（折线 1 + 直线 1）。改前 `loop_arcs.fallbacks = []`（与 `line_kind_counts` 的 `line 1 / poly 1` 对不上）；改后 `fallbacks` 列出这 2 条（`delivered` = poly / line，`preferred_arc` = not scored: mutual pair），`mutual_pair_non_arc = 2`，note 追加一句单列说明；`line_kind_counts`、`loop_edges_arced`、grade、13/13 全不变。

### 3.3 A 档两腿口径

- 本次改的是默认渲染（标签层 + 透镜几何），故跑**A 档两腿**：基线腿 = 主干 `78d75fe`（改前），新腿 = 分支（改后）。两腿都跑完 classic 20 图 + random-n10 20 图后停；random-n20 20 图未比对（单图 670–780 s：基线腿跑完前 2 张后停，两张 rc=1、引擎未记录；新腿该族无产出；该族无回路标签、无透镜）。同机同解释器，每图逐文件比对 7 个产物。
- 新腿起跑于 `a845af3`；其后引擎还有 1 个提交（`484be8d`，两成员回路的成员为直线时的环读数）。classic 20 图已在最终树重渲并覆盖腿内产物：17 图 7 产物逐字节全等，3 图有变且均在预期内（classic-cld / shifting-the-burden 只变 `layout.json` 的 `dir_source`；fishing-collapse 另变 `certificate.json` 与 `demo-2d.html`，B1 符号改向）。random 族无回路标签，抽 8 图（ring-construct 2 / cp-sat 2 / planarized 4）在最终树重渲，7 产物全等。
- 基线腿记录于 2026-11-26 01:54:56，新腿记录于 2026-11-26 02:24:09；引擎口径两腿同为 `cp-sat-layered`。
- **汇总**：条目 基线 42 / 新 40；逐字节 SAME 20 / DRIFT 20 / rc 差异 0 / 缺腿 2；丢门 0、门行被移除 0；crossings 变多 0、visual crossings 变多 0；placement 变 0；min clear 变小 0；回路标签数变 0；改后未放置标签的图 0；grade best 改前 20 → 改后 20；best 丢失 0。
- grade 迁移：{best->best × 20, crossed-certified->crossed-certified × 4, uncertified->None × 2, uncertified->uncertified × 16}。
- 漂移产物（图数）：{<leg missing> × 2, certificate.json × 20, demo-2d.html × 20, layout.json × 20}。
- 引擎类型（新腿）：{None × 3, bowtie-construct × 3, column-construct × 7, cp-sat × 7, planarized × 4, ring-construct × 15, spine-construct × 1, sym-construct × 2}。

### 3.4 逐图表（rc 两腿一致的已交付图）

| graph | engine | grade 前→后 | 门 前→后 | crossings | visual | 线型 前→后 | 回路标签 | 反向符号 前→后 | min clear | 卡间距 | placement |
|---|---|---|---|---|---|---|---|---|---|---|---|
| classic/arms-race | ring-construct | `best` | `12/12` | `0` | `0` | `arc 4` | `1` | 1/1 → 0/1 | `171.4` | `113.3` | `ring-cycle` |
| classic/brand-flywheel | ring-construct | `best` | `12/12` | `0` | `0` | `arc 8` | `3` | 1/3 → 0/3 | `18.6` | `56.6` | `ring-cycle` |
| classic/bullwhip | column-construct | `best` | `13/13` | `0` | `0` | `arc 5 / line 1` | `2` | 2/2 → 0/2 | `21.8` | `36.0` | `column-chain` |
| classic/burnout-attrition | column-construct | `best` | `13/13` | `0` | `0` | `arc 6` | `2` | 1/2 → 0/2 | `26.2` | `36.0` | `column-chain` |
| classic/classic-cld-growth-and-burden | spine-construct | `best` | `14/14` | `0` | `0` | `arc 8 / line 5` | `6` | 3/6 → 0/6 | `20.0` | `35.0` | `spine-wing` |
| classic/debt-spiral | ring-construct | `best` | `12/12` | `0` | `0` | `arc 6` | `2` | 0/2 → 0/2 | `67.6` | `75.6` | `ring-cycle` |
| classic/eroding-goals | bowtie-construct | `best` | `12/12` | `0` | `0` | `line 6` | `2` | 1/2 → 0/2 | `124.0` | `108.2` | `bowtie-vertex` |
| classic/fishing-collapse | ring-construct | `best` | `12/12` | `0` | `0` | `arc 7 / line 2` | `5` | 2/5 → 0/5 | `18.4` | `22.0` | `ring-cycle` |
| classic/fixes-that-fail | sym-construct | `best` | `12/12` | `0` | `0` | `arc 4 / line 1` | `2` | 2/2 → 0/2 | `44.2` | `36.0` | `symmetric` |
| classic/induced-demand | ring-construct | `best` | `12/12` | `0` | `0` | `arc 7` | `4` | 1/4 → 0/4 | `34.7` | `68.0` | `ring-cycle` |
| classic/learning-flywheel | sym-construct | `best` | `12/12` | `0` | `0` | `arc 4 / line 1` | `2` | 1/2 → 0/2 | `44.3` | `36.0` | `symmetric` |
| classic/limits-to-growth | column-construct | `best` | `13/13` | `0` | `0` | `arc 6 / vg 1` | `3` | 2/3 → 0/3 | `17.7` | `36.0` | `column-chain` |
| classic/population-logistic | column-construct | `best` | `13/13` | `0` | `0` | `arc 5 / poly 1` | `3` | 0/3 → 0/3 | `16.7` | `36.0` | `column-chain` |
| classic/renewable-resource | column-construct | `best` | `13/13` | `0` | `0` | `arc 5 / line 1 / poly 1` | `3` | 1/3 → 0/3 | `23.5` | `36.0` | `column-chain` |
| classic/shifting-the-burden | bowtie-construct | `best` | `12/12` | `0` | `0` | `line 8` | `4` | 0/4 → 0/4 | `110.0` | `95.1` | `bowtie-vertex` |
| classic/soil-erosion | ring-construct | `best` | `12/12` | `0` | `0` | `arc 8` | `3` | 2/3 → 0/3 | `55.3` | `66.0` | `ring-cycle` |
| classic/success-to-the-successful | ring-construct | `best` | `12/12` | `0` | `0` | `arc 4 / line 4 / poly 2` | `3` | 2/3 → 0/3 | `23.5` | `32.0` | `ring-cycle` |
| classic/tragedy-of-the-commons | column-construct | `best` | `13/13` | `0` | `0` | `arc 5 / line 1` | `2` | 0/2 → 0/2 | `18.1` | `35.0` | `column-chain` |
| classic/urban-migration | column-construct | `best` | `13/13` | `0` | `0` | `arc 8` | `3` | 1/3 → 0/3 | `17.7` | `36.0` | `column-chain` |
| classic/wage-price-spiral | bowtie-construct | `best` | `12/12` | `0` | `0` | `line 6` | `2` | 0/2 → 0/2 | `116.0` | `100.7` | `bowtie-vertex` |
| random/random-n10-i00 | cp-sat | `uncertified` | `11/12` | `2` | `2` | `arc 3 / line 10 / vg 3` | `0` | 0/0 → 0/0 | `16.7` | `24.0` | `layered` |
| random/random-n10-i01 | cp-sat | `uncertified` | `10/12` | `2` | `3` | `arc 1 / line 11 / poly 2 / vg 2` | `0` | 0/0 → 0/0 | `17.4` | `36.0` | `layered` |
| random/random-n10-i02 | ring-construct | `uncertified` | `10/11` | `1` | `2` | `arc 2 / line 14` | `0` | 0/0 → 0/0 | `20.1` | `53.0` | `ring-cycle` |
| random/random-n10-i03 | ring-construct | `uncertified` | `8/11` | `0` | `3` | `arc 2 / line 14` | `0` | 0/0 → 0/0 | `18.7` | `50.0` | `ring-cycle` |
| random/random-n10-i04 | cp-sat | `uncertified` | `11/12` | `2` | `2` | `arc 2 / line 11 / poly 1 / vg 2` | `0` | 0/0 → 0/0 | `16.8` | `24.0` | `layered` |
| random/random-n10-i05 | cp-sat | `uncertified` | `11/12` | `1` | `1` | `arc 2 / line 12 / vg 2` | `0` | 0/0 → 0/0 | `16.6` | `36.0` | `layered` |
| random/random-n10-i06 | cp-sat | `uncertified` | `10/12` | `1` | `2` | `arc 3 / line 11 / poly 2` | `0` | 0/0 → 0/0 | `18.0` | `20.0` | `layered` |
| random/random-n10-i07 | cp-sat | `uncertified` | `11/12` | `1` | `2` | `arc 6 / line 9 / vg 1` | `0` | 0/0 → 0/0 | `17.9` | `20.0` | `layered` |
| random/random-n10-i08 | ring-construct | `uncertified` | `10/11` | `1` | `2` | `arc 1 / line 14 / vg 1` | `0` | 0/0 → 0/0 | `20.7` | `31.2` | `ring-cycle` |
| random/random-n10-i09 | planarized | `crossed-certified` | `8/8` | `1` | `1` | `polyline 16` | `0` | 0/0 → 0/0 | `40.0` | `98.0` | `layered` |
| random/random-n10-i10 | planarized | `crossed-certified` | `8/8` | `1` | `1` | `polyline 16` | `0` | 0/0 → 0/0 | `46.3` | `94.0` | `layered` |
| random/random-n10-i11 | ring-construct | `uncertified` | `11/11` | `0` | `0` | `arc 3 / line 12 / vg 1` | `0` | 0/0 → 0/0 | `18.5` | `24.0` | `ring-cycle` |
| random/random-n10-i12 | None | `uncertified` | `9/12` | `3` | `6` | `arc 4 / line 10 / poly 1 / vg 1` | `0` | 0/0 → 0/0 | `17.4` | `24.0` | `layered` |
| random/random-n10-i13 | ring-construct | `uncertified` | `9/11` | `1` | `3` | `arc 1 / line 13 / poly 2` | `0` | 0/0 → 0/0 | `18.5` | `54.1` | `ring-cycle` |
| random/random-n10-i14 | cp-sat | `uncertified` | `11/12` | `2` | `2` | `arc 2 / line 12 / vg 2` | `0` | 0/0 → 0/0 | `17.4` | `20.0` | `layered` |
| random/random-n10-i15 | ring-construct | `uncertified` | `9/11` | `0` | `1` | `arc 3 / line 12 / poly 1` | `0` | 0/0 → 0/0 | `17.8` | `34.0` | `ring-cycle` |
| random/random-n10-i16 | planarized | `crossed-certified` | `8/8` | `1` | `1` | `polyline 16` | `0` | 0/0 → 0/0 | `49.1` | `96.0` | `layered` |
| random/random-n10-i17 | ring-construct | `uncertified` | `10/11` | `2` | `2` | `line 14 / vg 2` | `0` | 0/0 → 0/0 | `23.6` | `54.1` | `ring-cycle` |
| random/random-n10-i18 | ring-construct | `uncertified` | `10/11` | `2` | `2` | `arc 1 / line 15` | `0` | 0/0 → 0/0 | `23.4` | `53.0` | `ring-cycle` |
| random/random-n10-i19 | planarized | `crossed-certified` | `8/8` | `1` | `1` | `polyline 16` | `0` | 0/0 → 0/0 | `70.2` | `529.6` | `layered` |
| random/random-n20-i00 | None | `uncertified` → `None` | `7/12` → `n/a` | `30` → `None` | `39` → `None` | `arc 10 / line 16 / poly 3 / vg 3` → `-` | `0` | - → - | `0.0` → `None` | `16.0` → `None` | `layered` → `None` |
| random/random-n20-i01 | None | `uncertified` → `None` | `8/12` → `n/a` | `38` → `None` | `46` → `None` | `arc 9 / line 13 / poly 5 / vg 5` → `-` | `0` | - → - | `15.9` → `None` | `20.0` → `None` | `layered` → `None` |

### 3.5 A1 全语料读数（两腿全部带回路标签的图）

- 带回路标签的图 基线 20 / 新 20，回路标签 基线 57 / 新 57 枚。反向（验收报告口径：成员中心多边形，退化时读交付环）：基线 **23 / 57** → 新 **0 / 57**；两读数（中心多边形 vs 交付环）相反：基线 1 / 新 1 条。
- 逐图反向数（基线 → 新）：arms-race 1→0；brand-flywheel 1→0；bullwhip 2→0；burnout-attrition 1→0；classic-cld-growth-and-burden 3→0；debt-spiral 0→0；eroding-goals 1→0；fishing-collapse 2→0；fixes-that-fail 2→0；induced-demand 1→0；learning-flywheel 1→0；limits-to-growth 2→0；population-logistic 0→0；renewable-resource 1→0；shifting-the-burden 0→0；soil-erosion 2→0；success-to-the-successful 2→0；tragedy-of-the-commons 0→0；urban-migration 1→0；wage-price-spiral 0→0。
- 新腿另有 4 枚两成员标签（classic-cld B3、fishing-collapse B1、shifting-the-burden B1 / B3）的成员路由是直线：改前交付环按「去掉每条路由末点」拼接后只剩两点、读不出，退回种类默认；`484be8d` 起保留直线两端点后读出。其中 fishing-collapse B1 的符号随读数改向（改前与绘制环流相反），另 3 枚读数与默认一致、符号不变。
- **已知边界（留 owner 决策）**：`classic/limits-to-growth` 的 B1 有 1 条成员弧鼓出到第三节点之外——按成员中心多边形读是顺时针、按绘制的环读是逆时针，两种读数相反；符号按卡面规则取中心多边形读数。金标准 8 图 + 靶图 22 枚标签里两种读数全部一致，验收数字不受影响。要不要改成「绘制环优先」，是口径选择，另议。

### 3.6 门变化与质量字段变化（两腿逐图对照）

- 门：无逐图增删。

- 质量字段（placement / crossings / min clear / 回路标签数）：无变化。

### 3.7 rc 差异与未交付图

- random/random-n20-i00: rc base=1 new=None (engine None)
- random/random-n20-i01: rc base=1 new=None (engine None)

### 3.8 冻结基线处置（与流程门分开报）

- `tests/baselines/`（ortho-v1 冻结 layout.json ×2）：ortho 配方未动，逐字节零漂移、无需重祝福。
- `tests/golden/baseline.json`（金标准集 8 图）：按预先批准**重祝福一次**（提交 `0013928`，`python tests/golden_gate.py --update-baseline`）。语义零改动：8 图 `.cld` 与 `loops_audit` 指纹不变、8 图全 `best`、门数与模式不变；变的是 certificate（`loop_labels[].dir`、互指对记账）与 layout（符号方向 / 文字锚点 / 透镜几何）。三阶段 sha（前 8 位）：
- 引擎其后的提交 `484be8d`（直线成员的环读数）不改这 8 图输出：门读回 8/8，与重祝福后的基线逐字节相等。

| 图 | certificate（原 → 现） | layout（原 → 现） | 门 / grade / 模式 |
|---|---|---|---|
| eroding-goals | f2a51ba3 → e79b63b1 | aaee6321 → abf5b3ff | 12/12 best bowtie-vertex |
| escalation | 85bf22ce → dbaef1fc | 6c86a2f1 → 917cb555 | 12/12 best ring-cycle |
| fixes-that-fail | 782b3f02 → 66502b25 | 1636f01c → 77427b67 | 12/12 best ring-cycle |
| growth-and-underinvestment | 3fed3a92 → d9593eb3 | 92e383e3 → eadb2b94 | 13/13 best column-chain |
| limits-to-growth | 40f1a1b1 → c587cdd4 | 791991be → 5ce2285a | 12/12 best ring-cycle |
| shifting-the-burden | 7b965f47 → a27f251e | d556fd37 → 158129ae | 12/12 best ring-cycle |
| success-to-the-successful | 1d456cae → 9424e375 | cf52211a → 90cfa3f1 | 15/15 best lens-chain |
| tragedy-of-the-commons | 0140239e → fd7628b5 | 09f848ef → 75210041 | 12/12 best ring-cycle |

重祝福后门读回 8/8 ALL GREEN；`--update-baseline` 同时刷新计时参考（只作 WARN 参考，不作门）。

### 3.9 byte-pinned 消费方（STDRAW_PIN）

- 消费方现网 pin 仍为 `0.8.1`，未随本登记移动。
- **升级 pin 时的预期变化**：带回路标签的图，回路标签（符号方向 / 文字位置）与证书 `loop_labels[].dir`、`loop_arcs.fallbacks` 记账会变；带互指对且走 lens-chain 的图，透镜宽度与画布高度会变（靶图 424 → 384）；两成员回路按直线交付的图，`loop_labels[].dir_source` 由 `kind:no-ring` 变为 `ring`，个别符号随读数改向。届时须走消费侧复现重验，不静默。

### 3.10 publishing face 同步

- `demos/` 三页同配方重渲，并逐格与新鲜渲染比对：页面、`demos/classic-certificate.json`、`demos/classic-loops-audit.json` 共 5 个文件 sha256 全等；每页唯一 diff = SVG 行（证书面板与页尾逐字节不变）。classic-cld 6 枚药丸里 3 枚符号改向（R1、B2、B4），药丸位置不动；debt-spiral（中 / 英）只有文字居中。
- `docs/gallery/` 三张截图按既有配方重截（1280×860 / 1280×920），重截 sha256 与已提交文件全等；`certificate.png` 的面板未变，未动。引擎其后的提交 `484be8d` 不改演示产物：demos / 证书 freshness 门复跑通过，逐字节不变。
- 逐格验收 14 / 14 通过；publishing face 文本文件 9 个，卡号 / 本机路径 / worktree 路径 / 内部审批用语 0 命中。
- README.md / README_zh-CN.md / skills/stdraw/SKILL.md / CHANGELOG.md 本登记未动（版本收尾另有流程）。`docs/grading-contract.md` 附录 B 与 `docs/layout-modes.md`（中 / 英）已按新口径写明。


## 4. 登记 #4：药丸「图标 + 文字」整块居中（2026-11-26）

### 4.1 批准来源与变更内容

- **来源**：P1 返修视觉终审（2026-11-26）A2 复验——药丸「内容」= 图标 + 文字整块，左留白（药丸左内缘 → 图标最左墨迹）与右留白（文字最右墨迹 → 药丸右内缘）逐枚差 ≤ 2 px（目标 ≤ 1）。登记 #3 的 ② 只把**文字槽**居中（图标 → 文字间隙 = 文字 → 右内缘），整块内容仍偏右。
- **变更内容**：`label_svg` 改三等分构造——左留白 = 图标 → 文字间隙 = 右留白 = (药丸宽 − 图标墨迹宽 − 文字渲染墨迹宽) / 3；图标按箭头尖（墨迹左缘）定位；文字改 `text-anchor: start`，起点 = 图标墨迹右缘 + 留白；奇数宽药丸以 rect 实际左缘（`%.0f` 取整值）为基准（此前取整使内容整体偏 0.5 单位）；坐标精度 0.1 → 0.01。文字渲染墨迹宽由冻结标定表估算（`stdraw/textmetrics.py`：Microsoft YaHei 400 / 700、ASCII 32–126，每字 advance + 单字墨迹右缘 + 左墨迹；非表内 CJK 取 1 em、墨迹中值 ± 0.5），生成时不读字体文件。
- **不动**：`label_size` 药丸宽度解析式、布局、落位、方向符号、透镜、门阈值、grade 语义；金标准 8 图指纹未变，**未重祝福**。
- **不取的两个方案**（预演后否决）：按字面把文字平移「余量的一半」会让文字槽留白差劣化到 2–3.4 px；`textLength` 拉字距约 1.5–2 px / 字距且字体回退不可控。

### 4.2 验收数字（改前主干 vs 改后，同机同浏览器，程序现读）

浏览器真实几何（Edge headless，图标 path 的 bbox、文字 canvas 逐字墨迹），每枚 \|左留白 − 右留白\|（B）与文字槽留白差（S），单位 = SVG 用户单位：

| 组 | 枚数 | B 改前 | B 改后（验收方量具） | B 改后（Range 矩形） | S 改前 | S 改后 |
|---|---|---|---|---|---|---|
| 金标准 8 图 + 四节点靶图 + 延迟变体 | 22 | 4.03–6.76（0 / 22 ≤ 2） | 0.00–0.50（22 / 22 ≤ 1） | 0.00–0.50 | 0.03–0.94 | 0.03–0.52 |
| 语料（classic 20 图） | 57 | 4.03–8.66（0 / 57） | 0.04–1.14（57 / 57 ≤ 2） | 0.49–0.51 | 0.03–1.31 | 0.03–1.16 |
| examples（4 图） | 12 | 4.68–11.80（0 / 12） | 0.01–1.14（12 / 12 ≤ 2） | 0.01–0.51 | 0.19–1.31 | 0.01–1.16 |

- **两套量具的差别只在文字盒**：验收方量具把 canvas 墨迹锚在 tspan **元素矩形**，Chromium 对 SVG tspan 的 `getBoundingClientRect()` 按 CSS 像素外扩取整（91 枚里 25 枚左缘早 0.36–0.67 单位、右缘晚至 0.9）；Range 矩形（卡面口径）91 / 91 与字形前进宽度零偏差。两套读法 91 枚全部 ≤ 2。
- **独立复核**：DSF 4 像素列扫描（无 canvas、无 DOM 墨迹模型，按亮度找墨迹）B 改前 5.05–12.26 CSS px（0 / 91 ≤ 2）→ 改后 0.36–1.14 CSS px（91 / 91 ≤ 2，折合 ≤ 0.73 单位）。
- 残差来源：非表内 CJK 的墨迹中值假设（真值 10 / 11 / 12 取中值 11.5）→ 末字为 CJK 的药丸 B = 0.50；ASCII 文字 B ≤ 0.17。

### 4.3 指纹与产物

- 两腿（基线 = 主干 `49cf73e`）各渲 34 图（金标准 8 + 靶图 2 + 语料 20 + examples 4）：`graph.json` / `graph.cld` / `layout.json` / `geometry_report.json` / `certificate.json` / `loops_audit.json` 逐字节全等；`demo-2d.html` 33 图只变药丸行（图标 translate、文字 x 与锚点），无回路标签的 1 图不变。
- `python tests/golden_gate.py`：8 / 8 ALL GREEN，8 图 baseline identical，未重祝福。
- `tests/baselines/`（ortho-v1 冻结）：未动。

### 4.4 byte-pinned 消费方（STDRAW_PIN）

- 消费方现网 pin 仍为 `0.8.1`，未随本登记移动。
- **升级 pin 时的预期变化**：带回路标签的图，`demo-2d.html` 药丸内图标与文字位置变（rect、药丸宽、落位不变）；其余 6 个产物逐字节不变。届时须走消费侧复现重验，不静默。

### 4.5 publishing face 同步

- `demos/` 三页同配方重渲：`demos/classic-certificate.json`、`demos/classic-loops-audit.json` 逐字节不变（未动）；三页 HTML 唯一 diff = 药丸行。
- `docs/gallery/` 三张截图重截。配方：Playwright 自带 Chromium 153、保留滚动条、视口 = PNG 尺寸、缩放 1；该配方在主干上对已提交三张 PNG 100% 复现。重截图与已提交图的差异像素 100% 落在药丸框内（classic 7640 / debt-spiral 6190 / debt-spiral-en 4388 px，框外 0）。`certificate.png` 为证书面板裁剪、不含药丸，未动。
- README.md / README_zh-CN.md / skills/stdraw/SKILL.md / CHANGELOG.md 本登记未动（版本收尾另有流程）。
## 5. 登记 #5：互指对闭环透镜（非 lens 引擎）+ 圆角箭尖贴边 + column-chain 成员序（2026-11-26）

### 5.1 批准来源与变更内容

- **批准**：owner 的既有缺陷批卡（P1 验收报告 §7 既有问题段 B1–B4）；重祝福**未预授权**——金标准 8 图指纹变化在收口前单独回报 owner 批（本登记写明变化面，批后才 `--update-baseline`）。A 档漂移按登记放行的既有批准同 #1。
- **变更内容**：① `Router.mutual_lens_construct`（交付层最后一道修复，非 lens 引擎全跑）：互指对按 lens-chain 同一配方重建成双弧透镜，锚变体按序试、逐边过 `LENS_CONSTRUCT` + 相距 ≥12，被门拒掉的对原样保留并逐变体记原因；② 新硬门 `mutual_pairs_closed`（非 lens 门表只加不减，lens-chain 排除）：证书从交付几何重读闭环 / 细透镜 / 可复现的豁免，修复道跑过被拒的对如实记入 `mutual_pairs_exempt`；③ 角锚上的箭尖沿末段方向投影到 r=14 圆角轮廓（只改 `arrow` 字段 + JS 镜像 + payload `cardRadius`）；④ column-chain 残余组成员序：有 spine 邻的成员优先占锚点行。
- **grade 语义与既有门阈值零改动**；`mutual_pairs_separated`（≥4）保留不动，新门是加严方向。

### 5.2 验收数字（改前主干 `49cf73e` vs 改后 `a9f71fc`，同机同解释器，程序现读）
- 勘误补注（2026-11-26）：本节「改后 `a9f71fc`」经 rebase 实际落地 = main `3b8e21d..55d0344`；表中数字经终审复量卡在 main `6485774` 复量逐数相同。

| 项 | 改前 | 改后 | 判 |
|---|---|---|---|
| B1 growth-and-underinvestment performance→limit 绕行（弧长 / 端点弦） | 1.681 | 1.065 | ≤1.2 达标 |
| B1 同线箭尖 vs capacity→limit 箭尖距 | 4.5 px | 90.4 px | ≥8 达标 |
| B2 fixes-that-fail problem↔fix 两线相隔 / 宽÷弦 | 4.5 px / 0.046 | 38.0 px / 0.544 | 宽/弦 ≥0.2 达标 |
| B4 limits-to-growth action↔state 两线相隔 / 宽÷弦 | 17.8 px / 0.107 | 21.2 px / 0.394 | 宽/弦 ≥0.2 达标 |
| B3 箭尖落在 r=14 圆角轮廓外（有符号距离 >0.05）金标准 8 图 | 14 枚（1.56 px） | 0 枚 | 悬空 0 达标 |
| B3 同口径全语料 52 图 | 94 | 0 | — |
| 金标准 8 图 grade / crossings | 8 best / 0 | 8 best / 0 | 全绿 |

- B4 的 GaU R1（efforts↔performance）：改前已是 21px 相距的金锚透镜（本册量法宽/弦 0.529；验收报告的 0.10 口径未复现——0.10 是 **LtG R1（action↔state）的改前值，不是 GaU R1**，对账见目检报告 §2.5），本轮未动（performance 的上角锚被 B2 透镜占用，角锚变体不可用；弦 42px 由 80px 行距决定）——如实记录，不宣称改善。
- A4（GaU 三枚标签归属）：改后三枚仍不在各自环内（R1/B2 偏心距 80 / 95.9，B3 64）；药丸 18px 高 + 两侧 4px 门隙需要透镜宽 ≥88 → 弦 ≥209，现节距 80 下不可达，B1 布点修复不改变该结论——按卡面「随 B1 复核」如实记录。
- B3 实现口径与卡面措辞不同：箭尖沿**末段方向**投影到圆角轮廓（无交点时径向），不是沿框边法线；位移 ≤2.34px。

### 5.3 A 档两腿口径

- 基线腿 = 主干 `49cf73e`（改前，52 图：classic 20 + longtail 12 + random-n10 20）；改后腿 = 分支 `a9f71fc`（同机，4 并行子进程，`python -m stdraw layout` 子进程）。比对面同 #1（layout.json / certificate.json / geometry_report.json / demo-2d.html 的 sha256）。
- 无字体渲染字节一致快门：8 金标准图 `textmetrics._load_font=None` 子进程与正常渲染 5 产物逐个 sha256 相同（0 差异）。

### 5.4 汇总

| 项 | 数 |
|---|---|
| 两腿 rc=0（进入逐字节比对） | 52 图 |
| rc 差异 | 无 |
| 逐字节相同 | 0 图 |
| 漂移（预期：B3 改 `arrow` 字段 → certificate / demo 全量漂移） | 52 图（certificate 52 / demo 52 / layout 41 / geometry_report 3） |
| grade best 两腿 | 29 → 29 |
| 丢失的 best | [] |
| 丢失的门 | 无 |
| crossings 变差 | 无 |
| 视觉指标变差 | 无 |
| 布点变化 | 无 |
| 引擎变化 | 无 |
| 箭尖悬空 两腿 | 94 → 0 |
| 互指对：改后闭环 / 如实豁免 / 未闭环 | 5 / 10 / 0 |

### 5.5 逐图表（rc 两腿一致的已交付图）

| 图 | 引擎 | grade 前→后 | 门 前→后 | 交叉 | 线型 | 互指对（线型，顶点最小距） | 轮廓外箭尖 前→后 | 相同文件/总文件 | 改后 mutual_lens |
|---|---|---|---|---|---|---|---|---|---|
| classic__arms-race | ring-construct | best -> best | 12 -> 13  | 0 -> 0 | {"arc": 4} -> {"arc": 4} |  | 2 -> 0 | 4/7 |  |
| classic__brand-flywheel | ring-construct | best -> best | 12 -> 13  | 0 -> 0 | {"arc": 8} -> {"arc": 8} | ad_effect<->awareness arc/arc 20.9 | 1 -> 0 | 4/7 | ad_effect<->awareness tilt closed=None sep=None w/c=None |
| classic__bullwhip | column-construct | best -> best | 13 -> 14  | 0 -> 0 | {"arc": 5, "line": 1} -> {"arc": 5, "line": 1} |  | 0 -> 0 | 5/7 |  |
| classic__burnout-attrition | column-construct | best -> best | 13 -> 14  | 0 -> 0 | {"arc": 6} -> {"arc": 6} |  | 1 -> 0 | 4/7 |  |
| classic__classic-cld-growth-and-burden | spine-construct | best -> best | 14 -> 15  | 0 -> 0 | {"arc": 8, "line": 5} -> {"arc": 8, "line": 5} | crowding<->quickfix line/line 19.0; crowding<->fundamental arc/arc 16.5 | 4 -> 0 | 4/7 | crowding<->fundamental slim closed=True sep=16.5 w/c=None; crowding<->quickfix tilt closed=None sep=None w/c=None |
| classic__debt-spiral | ring-construct | best -> best | 12 -> 13  | 0 -> 0 | {"arc": 6} -> {"arc": 6} |  | 2 -> 0 | 4/7 |  |
| classic__eroding-goals | bowtie-construct | best -> best | 12 -> 13  | 0 -> 0 | {"line": 6} -> {"line": 6} |  | 2 -> 0 | 4/7 |  |
| classic__fishing-collapse | ring-construct | best -> best | 12 -> 13  | 0 -> 0 | {"arc": 7, "line": 2} -> {"arc": 7, "line": 2} | catch_amount<->fish_stock arc/arc 23.5; catch_amount<->quota line/line 9.0 | 2 -> 0 | 4/7 | catch_amount<->fish_stock tilt closed=None sep=None w/c=None; catch_amount<->quota blocked closed=None sep=None w/c=None |
| classic__fixes-that-fail | sym-construct | best -> best | 12 -> 13  | 0 -> 0 | {"arc": 4, "line": 1} -> {"arc": 4, "line": 1} |  | 0 -> 0 | 5/7 |  |
| classic__induced-demand | ring-construct | best -> best | 12 -> 13  | 0 -> 0 | {"arc": 7} -> {"arc": 7} | car_trips<->congestion arc/arc 10.6 | 2 -> 0 | 4/7 | car_trips<->congestion claimed closed=None sep=None w/c=None |
| classic__learning-flywheel | sym-construct | best -> best | 12 -> 13  | 0 -> 0 | {"arc": 4, "line": 1} -> {"arc": 4, "line": 1} |  | 0 -> 0 | 5/7 |  |
| classic__limits-to-growth | column-construct | best -> best | 13 -> 14  | 0 -> 0 | {"arc": 6, "vg": 1} -> {"arc": 6, "vg": 1} |  | 0 -> 0 | 5/7 |  |
| classic__population-logistic | column-construct | best -> best | 13 -> 14  | 0 -> 0 | {"arc": 5, "poly": 1} -> {"arc": 5, "poly": 1} | births<->population poly/arc 58.8; deaths<->population arc/arc 38.0 | 0 -> 0 | 3/7 | births<->population frozen closed=None sep=None w/c=None; deaths<->population built closed=True sep=38.0 w/c=1.225 |
| classic__renewable-resource | column-construct | best -> best | 13 -> 14  | 0 -> 0 | {"arc": 5, "line": 1, "poly": 1} -> {"arc": 7} | harvest<->stock arc/arc 38.0; regeneration<->stock arc/arc 21.2 | 1 -> 0 | 3/7 | harvest<->stock built closed=True sep=38.0 w/c=1.112; regeneration<->stock slim closed=True sep=21.2 w/c=None |
| classic__shifting-the-burden | bowtie-construct | best -> best | 12 -> 13  | 0 -> 0 | {"line": 8} -> {"line": 8} | problem<->symptom_fix line/line 10.6; fundamental<->problem line/line 10.6 | 3 -> 0 | 4/7 | fundamental<->problem frozen closed=None sep=None w/c=None; problem<->symptom_fix frozen closed=None sep=None w/c=None |
| classic__soil-erosion | ring-construct | best -> best | 12 -> 13  | 0 -> 0 | {"arc": 8} -> {"arc": 8} | crop_yield<->farming arc/arc 21.2 | 2 -> 0 | 3/7 | crop_yield<->farming built closed=True sep=21.2 w/c=0.434 |
| classic__success-to-the-successful | ring-construct | best -> best | 12 -> 13  | 0 -> 0 | {"arc": 4, "line": 4, "poly": 2} -> {"arc": 4, "line": 4, "poly": 2} | a_alloc<->a_perf arc/poly 19.0; b_alloc<->b_perf arc/arc 13.6 | 1 -> 0 | 4/7 | a_alloc<->a_perf blocked closed=None sep=None w/c=None; b_alloc<->b_perf tilt closed=None sep=None w/c=None |
| classic__tragedy-of-the-commons | column-construct | best -> best | 13 -> 14  | 0 -> 0 | {"arc": 5, "line": 1} -> {"arc": 5, "line": 1} |  | 0 -> 0 | 5/7 |  |
| classic__urban-migration | column-construct | best -> best | 13 -> 14  | 0 -> 0 | {"arc": 8} -> {"arc": 8} |  | 1 -> 0 | 4/7 |  |
| classic__wage-price-spiral | bowtie-construct | best -> best | 12 -> 13  | 0 -> 0 | {"line": 6} -> {"line": 6} |  | 2 -> 0 | 4/7 |  |
| longtail__longtail-chain-03 | cp-sat | best -> best | 12 -> 13  | 0 -> 0 | {"line": 2} -> {"line": 2} |  | 0 -> 0 | 5/7 |  |
| longtail__longtail-chain-06 | cp-sat | best -> best | 12 -> 13  | 0 -> 0 | {"line": 5} -> {"line": 5} |  | 0 -> 0 | 5/7 |  |
| longtail__longtail-chain-09 | cp-sat | best -> best | 12 -> 13  | 0 -> 0 | {"line": 8} -> {"line": 8} |  | 0 -> 0 | 5/7 |  |
| longtail__longtail-mixed-chain-cycle | column-construct | best -> best | 12 -> 13  | 0 -> 0 | {"arc": 1, "line": 5} -> {"arc": 1, "line": 5} |  | 0 -> 0 | 5/7 |  |
| longtail__longtail-mixed-chain-star | cp-sat | best -> best | 12 -> 13  | 0 -> 0 | {"arc": 2, "line": 4} -> {"arc": 2, "line": 4} |  | 1 -> 0 | 4/7 |  |
| longtail__longtail-mixed-star-cycle | cp-sat | best -> best | 12 -> 13  | 0 -> 0 | {"arc": 2, "line": 4} -> {"arc": 2, "line": 4} |  | 1 -> 0 | 4/7 |  |
| longtail__longtail-nonplanar-k33 | planarized | crossed-certified -> crossed-certified | 8 -> 8  | 1 -> 1 | {"polyline": 9} -> {"polyline": 9} |  | 2 -> 0 | 4/7 |  |
| longtail__longtail-nonplanar-k5 | planarized | crossed-certified -> crossed-certified | 8 -> 8  | 1 -> 1 | {"polyline": 10} -> {"polyline": 10} |  | 3 -> 0 | 4/7 |  |
| longtail__longtail-nonplanar-petersen | planarized | crossed-certified -> crossed-certified | 8 -> 8  | 2 -> 2 | {"polyline": 15} -> {"polyline": 15} |  | 2 -> 0 | 4/7 |  |
| longtail__longtail-star-05 | cp-sat | best -> best | 12 -> 13  | 0 -> 0 | {"arc": 2, "line": 2} -> {"arc": 2, "line": 2} |  | 1 -> 0 | 4/7 |  |
| longtail__longtail-star-07 | radial-construct | best -> best | 15 -> 16  | 0 -> 0 | {"line": 6} -> {"line": 6} |  | 4 -> 0 | 4/7 |  |
| longtail__longtail-star-09 | radial-construct | best -> best | 15 -> 16  | 0 -> 0 | {"line": 8} -> {"line": 8} |  | 0 -> 0 | 5/7 |  |
| random__random-n10-i00 | cp-sat | uncertified -> uncertified | 11 -> 12 FAIL topology_form_fallback,visual_crossings_zero | 2 -> 2 | {"arc": 3, "line": 10, "vg": 3} -> {"arc": 3, "line": 10, "vg": 3} |  | 3 -> 0 | 4/7 |  |
| random__random-n10-i01 | cp-sat | uncertified -> uncertified | 10 -> 11 FAIL anchors_standard,topology_form_fallback,visual_crossings_zero | 3 -> 3 | {"arc": 1, "line": 11, "poly": 2, "vg": 2} -> {"arc": 1, "line": 11, "poly": 2, "vg": 2} |  | 1 -> 0 | 4/7 |  |
| random__random-n10-i02 | ring-construct | uncertified -> uncertified | 10 -> 11 FAIL visual_crossings_zero | 2 -> 2 | {"arc": 2, "line": 14} -> {"arc": 2, "line": 14} |  | 1 -> 0 | 4/7 |  |
| random__random-n10-i03 | ring-construct | uncertified -> uncertified | 8 -> 9 FAIL anchors_standard,lines_no_coincidence,topology_form_fallback,visual_crossings_zero | 3 -> 3 | {"arc": 2, "line": 14} -> {"arc": 2, "line": 14} |  | 5 -> 0 | 4/7 |  |
| random__random-n10-i04 | cp-sat | uncertified -> uncertified | 11 -> 12 FAIL topology_form_fallback,visual_crossings_zero | 2 -> 2 | {"arc": 2, "line": 11, "poly": 1, "vg": 2} -> {"arc": 2, "line": 11, "poly": 1, "vg": 2} |  | 1 -> 0 | 4/7 |  |
| random__random-n10-i05 | cp-sat | uncertified -> uncertified | 11 -> 12 FAIL topology_form_fallback,visual_crossings_zero | 1 -> 1 | {"arc": 2, "line": 12, "vg": 2} -> {"arc": 2, "line": 12, "vg": 2} |  | 3 -> 0 | 4/7 |  |
| random__random-n10-i06 | cp-sat | uncertified -> uncertified | 10 -> 11 FAIL anchors_standard,topology_form_fallback,visual_crossings_zero | 2 -> 2 | {"arc": 3, "line": 11, "poly": 2} -> {"arc": 3, "line": 11, "poly": 2} |  | 2 -> 0 | 4/7 |  |
| random__random-n10-i07 | cp-sat | uncertified -> uncertified | 11 -> 12 FAIL topology_form_fallback,visual_crossings_zero | 2 -> 2 | {"arc": 6, "line": 9, "vg": 1} -> {"arc": 6, "line": 9, "vg": 1} |  | 4 -> 0 | 4/7 |  |
| random__random-n10-i08 | ring-construct | uncertified -> uncertified | 10 -> 11 FAIL topology_form_fallback,visual_crossings_zero | 2 -> 2 | {"arc": 1, "line": 14, "vg": 1} -> {"arc": 1, "line": 14, "vg": 1} |  | 3 -> 0 | 4/7 |  |
| random__random-n10-i09 | planarized | crossed-certified -> crossed-certified | 8 -> 8  | 1 -> 1 | {"polyline": 16} -> {"polyline": 16} |  | 4 -> 0 | 4/7 |  |
| random__random-n10-i10 | planarized | crossed-certified -> crossed-certified | 8 -> 8  | 1 -> 1 | {"polyline": 16} -> {"polyline": 16} |  | 3 -> 0 | 4/7 |  |
| random__random-n10-i11 | ring-construct | uncertified -> uncertified | 11 -> 12 FAIL topology_form_fallback | 0 -> 0 | {"arc": 3, "line": 12, "vg": 1} -> {"arc": 3, "line": 12, "vg": 1} |  | 3 -> 0 | 4/7 |  |
| random__random-n10-i12 | cp-sat | uncertified -> uncertified | 9 -> 10 FAIL anchors_standard,lines_no_coincidence,topology_form_fallback,visual_crossings_zero | 6 -> 6 | {"arc": 4, "line": 10, "poly": 1, "vg": 1} -> {"arc": 4, "line": 10, "poly": 1, "vg": 1} |  | 2 -> 0 | 4/7 |  |
| random__random-n10-i13 | ring-construct | uncertified -> uncertified | 9 -> 10 FAIL anchors_standard,visual_crossings_zero | 3 -> 3 | {"arc": 1, "line": 13, "poly": 2} -> {"arc": 1, "line": 13, "poly": 2} |  | 5 -> 0 | 4/7 |  |
| random__random-n10-i14 | cp-sat | uncertified -> uncertified | 11 -> 12 FAIL topology_form_fallback,visual_crossings_zero | 2 -> 2 | {"arc": 2, "line": 12, "vg": 2} -> {"arc": 2, "line": 12, "vg": 2} |  | 2 -> 0 | 4/7 |  |
| random__random-n10-i15 | ring-construct | uncertified -> uncertified | 9 -> 10 FAIL anchors_standard,visual_crossings_zero | 1 -> 1 | {"arc": 3, "line": 12, "poly": 1} -> {"arc": 3, "line": 12, "poly": 1} |  | 4 -> 0 | 4/7 |  |
| random__random-n10-i16 | planarized | crossed-certified -> crossed-certified | 8 -> 8  | 1 -> 1 | {"polyline": 16} -> {"polyline": 16} |  | 4 -> 0 | 4/7 |  |
| random__random-n10-i17 | ring-construct | uncertified -> uncertified | 10 -> 11 FAIL visual_crossings_zero | 2 -> 2 | {"line": 14, "vg": 2} -> {"line": 14, "vg": 2} |  | 1 -> 0 | 4/7 |  |
| random__random-n10-i18 | ring-construct | uncertified -> uncertified | 10 -> 11 FAIL topology_form_fallback,visual_crossings_zero | 2 -> 2 | {"arc": 1, "line": 15} -> {"arc": 1, "line": 15} |  | 0 -> 0 | 5/7 |  |
| random__random-n10-i19 | planarized | crossed-certified -> crossed-certified | 8 -> 8  | 1 -> 1 | {"polyline": 16} -> {"polyline": 16} |  | 3 -> 0 | 4/7 |  |

### 5.6 金标准 8 图如实豁免的互指对（`mutual_pairs_exempt`）

- 金标准 8 图改后的互指对：闭环 4 对（growth-and-underinvestment efforts↔performance 0.529、growth-and-underinvestment limit↔performance 1.193、fixes-that-fail fix↔problem 0.544、limits-to-growth action↔state 0.394；宽÷弦）；success-to-the-successful 走 lens-construct 引擎（既有 `lens_pairs_closed` 门，不在本门）；如实豁免 3 对：
| 图 | 对 | 状态 | 原因 / 倾角 |
|---|---|---|---|
| shifting-the-burden | fundamental<->problem | tilt | 68.2 |
| shifting-the-burden | problem<->symptomatic | tilt | 68.2 |
| tragedy-of-the-commons | gain<->usage | tilt | 68.2 |

### 5.7 全语料 52 图的互指对处置（改后腿 `meta.mutual_lens`；lens-construct 图本语料集没有）

| 图 | 对 | 状态 | 相距 / 宽÷弦 |
|---|---|---|---|
| classic__classic-cld-growth-and-burden | crowding<->fundamental | slim | sep=16.5 w/c=None |
| classic__population-logistic | deaths<->population | built | sep=38.0 w/c=1.225 |
| classic__renewable-resource | harvest<->stock | built | sep=38.0 w/c=1.112 |
| classic__renewable-resource | regeneration<->stock | slim | sep=21.2 w/c=None |
| classic__soil-erosion | crop_yield<->farming | built | sep=21.2 w/c=0.434 |

| 图 | 对 | 状态 | 原因 / 倾角 |
|---|---|---|---|
| classic__brand-flywheel | ad_effect<->awareness | tilt | corner:tilt:62.9,golden:tilt:62.9 |
| classic__classic-cld-growth-and-burden | crowding<->quickfix | tilt | corner:tilt:62.9,golden:tilt:62.9 |
| classic__fishing-collapse | catch_amount<->fish_stock | tilt | corner:tilt:55.7,golden:tilt:55.7 |
| classic__fishing-collapse | catch_amount<->quota | blocked | corner:claimed,golden:sep:9.0 |
| classic__induced-demand | car_trips<->congestion | claimed | golden:claimed,corner:claimed |
| classic__population-logistic | births<->population | frozen |  |
| classic__shifting-the-burden | fundamental<->problem | frozen |  |
| classic__shifting-the-burden | problem<->symptom_fix | frozen |  |
| classic__success-to-the-successful | a_alloc<->a_perf | blocked | corner:angle:2:2.4,angle:3:2.4,golden:ownbox:2,ownbox:3,sep:9.0 |
| classic__success-to-the-successful | b_alloc<->b_perf | tilt | golden:tilt:53.9,corner:tilt:55.5 |


### 5.8 rc 差异与未交付图

- rc 差异：无。未交付图：无。

### 5.9 冻结基线处置（与流程门分开报）

- `tests/baselines/`（ortho-v1）：`--recipe ortho` 冻结路径未改，字节钉不变（`test_delivery_contract` 全量通过）。
- `tests/golden/baseline.json`：8 图 certificate / layout 指纹变化（B3 改 `arrow` 字段与渲染字节；GaU / FtF / LtG 另有布线 / 布点变化；`gates_passed` 12→13 或 13→14 = 新门），`golden_gate.py` 不更新基线时 0/8 通过、23 条 DRIFT 行全为 sha256 / gates_passed，硬门零失败。**重祝福已获 owner 批准**（2026-11-26 10:43 飞书，default 12:23 回填批准出处），rebase 到 `60786c4` 后复跑只读门确认 23 条 DRIFT 与首跑逐条相同（无药丸相互作用），随后 `--update-baseline` 执行、复跑 **8/8 ALL GREEN**。新指纹（rebase 后基线）：

| 图 | certificate | layout | gates |
|---|---|---|---|
| eroding-goals | 3c8d3ab97bfd | 15adef85bde2 | 13/13 |
| escalation | 021476a208f4 | da023f20b7d4 | 13/13 |
| fixes-that-fail | 1d9cafd87483 | 0d4b2223cf4c | 13/13 |
| growth-and-underinvestment | e038bbbca07e | 6454e86611db | 14/14 |
| limits-to-growth | 27312bae0ad0 | bdac4270a51f | 13/13 |
| shifting-the-burden | 6e81c58755bd | f8bbf041b491 | 13/13 |
| success-to-the-successful | e952667bedb7 | d75351bae6fe | 15/15 |
| tragedy-of-the-commons | 5cd1fe86b897 | e87ee61b2dd8 | 13/13 |

### 5.10 byte-pinned 消费方（STDRAW_PIN）

- 8777 STDRAW_PIN 0.8.1 不动；本轮字节漂移登记于此，消费方升级另行裁决。

### 5.11 publishing face 同步

- `README*` / `demos/` / `docs/gallery/` / `skills/stdraw/SKILL.md` 本轮未动；demos 重渲随重祝福一并做（须过 freshness gate + 发布面验收）。

## 6. 登记 #6：GaU 版面档1（行距 96）——金标准渲染调用点带参（2026-11-26）

### 6.1 批准来源与变更内容

- **批准**：owner 2026-11-26 19:35 桌面对话回复「按你推荐做吧」（default 同日 19:30 落卡评论代记、引原话与出处）——批准 ① growth-and-underinvestment（GaU）版面采用方案档1（行距 96）；② 金标准 8 图指纹中该图 1/8 重祝福（re-bless），其余 7 张逐字节不变。
- **变更内容**：`tests/golden_gate.py` 新增 `PER_GRAPH_CLI_ARGS`，GaU 项渲染命令带 `--pitch 96`（渲染调用点带参，方案①，侵入最小）；**引擎 `stdraw/*.py` 零改动**，门表 / 阈值 / grade 语义零改动。金标准基线 `tests/golden/baseline.json` 重祝福 1/8。
- **T14 deprecated 衔接（过渡用法）**：`--pitch` 已标 deprecated（T14 落地后 CLI 对使用处输出 `[deprecated]` warning 至 stderr）。golden_gate 的渲染走 subprocess capture_output，warning 被捕获、仅在渲染出 problems 时随 stderr tail 透出——实测门输出零污染（改后 8/8 输出无 deprecated 行）；warning 同时如实记入 GaU 证书 notes（deprecated pixel parameter(s) used: --pitch），进 certificate 指纹。**过渡依赖 `--pitch`：迁移到配方级参数须另卡，且须早于 P3 减法卡物理删除 `--pitch`。**

### 6.2 验收数字（改前 = main `d9330b4` 默认渲染 vs 改后 = `--pitch 96`，同机同解释器，程序现读）

| 项 | 口径 | 改前 | 改后 |
|---|---|---|---|
| 画布（viewBox） | 宽 × 高 | 416 × 456 | 416 × 520（+64，≤584 一屏档） |
| R1（efforts↔performance）弦 | 两锚点距离 | 42.0 | 58.0 |
| R1 宽 / 弦 | 两弧最大间距（采样）÷ 弦 | 22.2 / 42.0 = 0.529 | 22.2 / 58.0 = 0.383（进入人画跨度 0.36–0.97） |
| R1 药丸距自身环线 | 药丸矩形到两弧最小距 | 50.0 | 16.9 |
| B2 药丸距自身环线 | 同上 | 22.3 | 9.3 |
| B2 药丸偏心 | 药丸中心到透镜中心距离 | 95.9 | 44.0 |
| B3 药丸距自身环线 | 同上 | 14.0 | 15.2（基本持平） |
| B2 本体（弦 / 宽÷弦） | 水平透镜 | 42.0 / 1.176 | 42.0 / 1.176（不变） |
| 门 / grade / placement | certificate | 14/14 best column-chain | 14/14 best column-chain |
| 标签硬口径 | 压框 / 压线 / 重叠 | 0 违例 | 0 违例（gate 14: 3/3 placed, all clear） |

- **明写不解决项**（行距是纵向参数，四项均不触）：R1 鼓量仍 0.5+0.5（近直线读感不变）；B2 眼形比率仍 1.176（弦 42 由列间门隙 36px 决定）；三枚标签入环几何不可达（药丸 104×18 + 两侧 4px 门隙需透镜内宽 ≥88 ⇒ 弦 ≥209，行距档最大 74）；左留白 144px 不变。四项归引擎卡（slim 通道例外化 + 透镜宽度下限 + 列间距档），前置 = owner 对 ruling A 修订的拍板。
- 数字与方案卡两档实测（`6485774` 之上的 throwaway 树）逐数相同；本登记在 `d9330b4` 复量同值。

### 6.3 重祝福与指纹

- 只读门先跑：改后首跑 = 7 张 baseline identical + GaU 两条 DRIFT（`sha256.certificate` / `sha256.layout`），`loops_audit` / `.cld` 指纹不变；随后 `--update-baseline`、复跑 **8/8 ALL GREEN**。
- 指纹（程序取自基线 JSON 新旧对照）：
  - certificate：`e038bbbca07e` → `c7752750ac94`（notes 记 deprecated 用法；`edge_box_min_clear` 记录字段 26.2 → 28.1）
  - layout：`6454e86611db` → `ec810337ce3d`
- `--update-baseline` 连带刷新 `timing_ref` 与逐图 `seconds`（全 8 图，WARN-only 不作门）——授权口径是整图重录制，计时刷新如实披露。
- A 档流程门：本变更不动引擎代码与默认 CLI 行为（非 GaU 图的渲染字节不变——金标准 7/8 baseline identical + demos 新鲜度门 I 腿绿 + debt 中英两页配方对拍逐字节相同为证），无引擎变更可比对面，不跑 A 档两腿。

### 6.4 demos / gallery

- 引擎输出字节不变（见 6.3），demos 三页 + 两 JSON 重渲对拍逐字节相同（classic-cld 三件走 I 腿；debt 中英走配方对拍）；`docs/gallery/` 截图的内容基（页面字节）未变，未重截。GaU 不在 demos / gallery 发布面内。

### 6.5 byte-pinned 消费方（STDRAW_PIN）

- 8777 STDRAW_PIN 不动：引擎默认渲染零变化。**登记提醒**：消费方若渲染 GaU，须同样带 `--pitch 96` 才得到本登记口径的版面；不带参仍输出旧版面（416×456），届时走消费侧复现重验。

### 6.6 验收（另卡）

- 数字验收门（uidesignerbot 真渲染另卡）：golden_gate 8/8 ALL GREEN、GaU 画布高 520、R1 宽/弦 0.383±0.02 / 弦 58、标签硬口径 0 违例、其余 7 图逐字节相同、GaU 四维评分目标 ≥14/20（现 11.00）。

## 7. 登记 #7：T18 代码卫生——个人裁决注释迁 `docs/adr/`（2026-11-27）

### 7.1 批准来源与变更内容

- **批准**：owner 2026-11-27 桌面对话回复「继续跑」＝按 default 推荐执行，**选项 A 获批**——批准金标准 **3/8 重祝福**（仅更新 `tests/golden/baseline.json` 里 eroding-goals / growth-and-underinvestment / tragedy-of-the-commons 三个 `certificate` sha256，变更依据＝ADR-0016 note 去人名）；其余 5 张金标准图指纹须逐字节不变。批准出处＝本卡评论（default 于 2026-11-27 22:20 转录，原话「继续跑」/「按你推荐」）。选项 B（保留人名 + grep 留例外）**不执行**。
- **变更内容**：把 `stdraw/*.py` 里 68 处「owner + 日期」个人裁决注释迁到 `docs/adr/`——每个裁决一个 ADR 文件（编号 + 拍板日期 + 决策内容 + 背景 + **原文逐字保留段**），代码注释只留规则本身（what/why of the rule）加一个 `docs/adr/ADR-XXXX` 指针。共 18 个 ADR + 索引（`docs/adr/README.md`）。另出 `docs/env-vars.md`：`STDRAW_*` 环境变量集中参考（引擎侧 5 个 + 测试/基准侧 6 个，逐个标注源码读点与影响面，全部按源码核实而非凭印象）。
- **门与阈值**：零放宽。硬门阈值、grade 语义、门集合、门注册表（`when` 生效策略槽）全部未动；本卡只改注释文字与三条证书**说明性**输出串。

### 7.2 字节影响面（改前 = main `302ecfd`，改后 = 本卡树，同机同解释器 Python 3.12.10 + ortools 9.15.6755，程序现读）

逐图渲染两树，逐文件 sha256 比对（每图 7 件产物：`layout.json` / `certificate.json` / `geometry_report.json` / `loops_audit.json` / `graph.json` / `graph.cld` / `demo-2d.html`）：

| 图 | rc 改前/改后 | 件数 | 差异产物 |
|---|---|---|---|
| `golden/eroding-goals` | 0 / 0 | 7 / 7 | `certificate.json` |
| `golden/growth-and-underinvestment`（`--pitch 96`） | 0 / 0 | 7 / 7 | `certificate.json` |
| `golden/tragedy-of-the-commons` | 0 / 0 | 7 / 7 | `certificate.json` |
| `golden/escalation` | 0 / 0 | 7 / 7 | 无 |
| `golden/fixes-that-fail` | 0 / 0 | 7 / 7 | 无 |
| `golden/limits-to-growth` | 0 / 0 | 7 / 7 | 无 |
| `golden/shifting-the-burden` | 0 / 0 | 7 / 7 | 无 |
| `golden/success-to-the-successful` | 0 / 0 | 7 / 7 | 无 |
| `examples/classic-cld-growth-and-burden` | 0 / 0 | 7 / 7 | `certificate.json` |
| `corpus/random/random-n20-i00` | 3 / 3 | 0 / 0 | 无（两腿同样 rc=3，本就不出证书，见 §7.5） |
| `corpus/random/random-n10-i03` | 0 / 0 | 7 / 7 | `certificate.json` |
| `corpus/classic/debt-spiral` | 0 / 0 | 7 / 7 | `certificate.json` |

- **布局面零漂移**：`layout.json` / `geometry_report.json` / `loops_audit.json` / `graph.json` / `graph.cld` 在上述 12 图全部逐字节相同——本卡不动任何布点、布线、门判定或渲染字节。`demo-2d.html` 在 n≤10 图上也逐字节相同；**n>10 图的页面会把证书 `notes[]` 渲进 `<p class="note">`，因此该页随之漂那一行**（实测 `examples/longtail-coupled-loops.cld`：`demo-2d.html` 仅 `n>10 caliber: ... per jacky 2026-11-26 ruling` → `per owner ruling 2026-11-26` 一处 HTML 转义文本，样式/几何/脚本零变化）。
- **证书面差异全部是说明性 note 字符串**，逐条归因（程序 diff 取证）：
  1. `ring_candidates.note`（ADR-0016）：`(D3 pending jacky's ruling)` → `(D3 ring-selection ruling pending; docs/adr/ADR-0016)`。出现在**有环候选**的图上（3 张金标准 + classic-cld + debt-spiral + n10-i03）。
  2. `reports.regularity_demoted_note`（ADR-0018）：`(n>10, jacky 2026-11-26 ruling)` → `(n>10, owner ruling 2026-11-26)`。**仅 n>10 图**出现（实测 `examples/longtail-coupled-loops.cld`，14 节点）。
  3. `notes[]` 里的 `n>10 caliber: ...` 条目（ADR-0018）：同上去人名，**仅 n>10 图**出现（并如上所述连带该图的 `demo-2d.html` 一行）。
- n≤10 图不漂降级 note、n>10 图不漂 ring note 以外的东西——两族漂移互斥，与实现口径一致。

### 7.2b A 档扩面双树对拍（43 图，程序现读）

在 §7.2 的 12 图之外，另跑 A 档可交付族全量双树对拍：**classic 19 + examples 2 + random-n10 20 + longtail 1 = 43 图**，两腿同机同解释器（Python 3.12.10 + ortools 9.15.6755 / cp-sat-layered），逐图 7 件产物 sha256 对比：

| 项 | 数 |
|---|---|
| 图数 | 43 |
| 两腿 rc 相同 | 43 / 43（**rc 不一致 0**） |
| 两腿 rc=0 | 42（1 图 `random-n10-i12` 两腿同样 rc=1 硬门 FAIL，产物照常落盘且逐字节可比） |
| 逐字节完全一致 | 2 图（`arms-race`、`random-n10-i00`——无环候选、n≤10，两条 note 都不触发） |
| 仅 `certificate.json` 漂 | 40 图 |
| `certificate.json` + `demo-2d.html` 漂 | 1 图（`longtail-coupled-loops`，n=14，页面内嵌 `notes[]` 一行） |
| 其它产物漂（layout / geometry / loops_audit / graph） | **0** |
| 落盘产物总数逐字节比较 | 43 图 × 7 件 = **301 件**，其中 261 件逐字节相同、40 件证书面 + 1 件页面面 = 41 件差异全部落在 §7.2 的三条 note 上 |

- 逐图差异行全部由脚本分类到三条 note（未归因差异 **0**），没有出现第四条 note 或任何结构字段变化。
- 随机 n20 族**不在本对拍内**：本机该族多数 rc=3（结构化拒绝，两腿一致）且单图上百秒到数分钟；n>10 的两条 note 取证改用 `longtail-coupled-loops`（14 节点，正常出证书），见 §7.5 不解决项第 1、2 条。

### 7.2c 「只改注释」的代码等价证明（AST 去字符串化对拍）

注释不进 AST，因此把两版模块的每个字符串常量都替换成占位符后对拍 `ast.dump`，即可证明**控制流 / 数值 / 名字零变化**：

- 20 个改动模块 **20/20 CODE-EQUIVALENT**（`__main__` / `_interactive_js` / `anchor_prior` / `anchors` / `bowtielayout` / `cert_gates` / `check` / `columnlayout` / `comblayout` / `edgerules` / `gates` / `layout_auto` / `metrics` / `planarized_layout` / `radellayout` / `render` / `routing` / `spinewinglayout` / `symlayout` / `themes`）。
- 变化的字符串常量共 **58 处**，全部为 docstring / CLI help 文本 / 三条证书 note；三者中只有第三条进产物字节——与 §7.2 / §7.2b 的产物对拍结论互相印证。

### 7.3 冻结基线处置（与流程门分开报）

- `tests/baselines/`（ortho-v1）：**已随 2026-11-24 裁决退役**，仓内无此目录，本卡无基线可动。
- `tests/golden/baseline.json`：**重祝福 3/8 已获批**（§7.1）。只读门首跑 = **5/8 pass + 3 DRIFT**（DRIFT 行全部且仅为 `sha256.certificate`：`eroding-goals 077af414e901 → d64342891080`、`growth-and-underinvestment 10d6a97c3d0b → 56b01fb21101`、`tragedy-of-the-commons 545031a2afb1 → 514be7cd4790`；`cld` / `loops_audit` / `layout` 三类指纹**全部不变**，硬门零失败）；随后 `--update-baseline` 执行、复跑 **8/8 ALL GREEN**。
- `--update-baseline` 连带刷新 `recorded`（2026-11-26 → 2026-11-27）、`timing_ref`（avg 1.08 → 1.06 s，max 2.22 → 2.18 s）与逐图 `seconds`（全 8 图）——计时刷新为 WARN-only 非门，此处如实披露。

| 图 | certificate 改前 | certificate 改后 | layout | gates |
|---|---|---|---|---|
| eroding-goals | `077af414e901` | `d64342891080` | 不变 | 13/13 best |
| growth-and-underinvestment | `10d6a97c3d0b` | `56b01fb21101` | 不变 | 14/14 best |
| tragedy-of-the-commons | `545031a2afb1` | `514be7cd4790` | 不变 | 13/13 best |
| 其余 5 图 | 不变 | 不变 | 不变 | 不变 |

- **A 档流程门（双腿 sweep）**：本卡只改注释与三条说明性 note 字符串，不动任何布点/布线/门判定；§7.2b 的 **43 图双树逐字节对拍**（301 件产物）已把影响面界定到「三条 note、布局面零漂移」，逐图差异行经脚本分类后未归因差异 = 0。形式上的 A 档 61 图全量双腿仍未跑，见 §7.5 第 1 条。

### 7.4 demos / gallery / publishing face

- `demos/classic-certificate.json` 同步重渲（改后引擎实渲与仓内文件逐字节相同：环探针 note 一行差异）；`demos/classic-cld-2d.html` **逐字节未变**（HTML 不内嵌证书 note）；`demos/classic-loops-audit.json` 未变。I 相新鲜度门（demo + certificate + loops-audit 三件逐字节对拍）绿。
- `docs/gallery/` 截图的内容基（页面字节）未变，未重截。
- **README / README_zh-CN 本卡未改**：核查确认两文件已是现行口径（3D 层已删、`layout-diff` / `--compare-auto` 已在 `tools/`、交互层 `--interactive` 显式 opt-in、`--from-layout` 与人工校准闭环写为现役资产），无陈旧引用可修——故不触碰 publishing face，避免无谓字节漂移。`AGENTS.md` 按卡面硬限**未碰**。

### 7.5 明写不解决项

1. **A 档 61 图形式门未按 `sweep_tiers.py` 全量双腿跑**：本卡以自建双树对拍覆盖 **43 图**（classic 19 + examples 2 + random-n10 20 + longtail 1，见 §7.2b），逐图 7 件产物逐字节比较、差异全部归因到三条 note；但**随机 n20 族（20 图）未纳入**，因此与「A 档 61 图双腿形式门」不完全等价。若 owner 要求形式齐备，须另跑 `benchmarks/tools/sweep_tiers.py --tier A` 两腿并把结果回填本册（注意该工具的 `--compare` 只记 rc=0 图的哈希，rc=1 图需另行目录树比对）。
2. **随机语料 n20 族在本机多数 rc=3（两腿同样 rc=3，本就不出证书），且单图上百秒到数分钟**：这是既有语料状态，非本卡造成；该族既给不了证书面漂移样本、性价比也极低，故 n>10 的漂移取证改用 `examples/longtail-coupled-loops.cld`（14 节点，正常出证书，且实测页面与证书两面漂移都只落在降级 note）。
3. **`docs/` 之外的散文仍保留「jacky」称谓**：本卡只清 `stdraw/*.py`（卡面验收口径），`docs/*.md`、`tests/*.py`、`benchmarks/**` 中的历史称谓未动——它们是历史记录与测试夹具，卡面明确「ADR/测试 fixtures 里如实保留历史的不算」。ADR 原文段内的人名属**逐字保留的裁决原文**，同样保留。
4. **ADR 原文段的行号指向迁移前的 `main` 树**：`docs/adr/*` 的「Source: `stdraw/xxx.py:N`」标注的是**迁移前**的坐标（原文即出自该处），迁移后行号会漂——这是刻意的（原文可回溯到它被写下时的位置），不是笔误。
5. **本卡不动 `AGENTS.md`**：卡面硬限；其「Version」段与 CLI 表中的历史段落仍可能与现状有出入，属另卡范围。
6. **`--pitch` 仍标 deprecated**：T14 过渡用法未动，迁移到配方级参数须另卡，且须早于 P3 减法卡物理删除 `--pitch`。

### 7.6 byte-pinned 消费方（STDRAW_PIN）

- 8777 STDRAW_PIN 0.8.1 不动。本卡布局面零漂移（`layout.json` 逐字节相同），消费方若只消费坐标则**零影响**；若消费方连证书 note 一起比对，环探针 note 一行会不同（仅说明文字，判定字段不变）。消费方升级另行裁决。

## 8. 登记 #8：0.10.0 版本收尾——金标准证书哈希随引擎版本号重录（2026-11-28）

### 8.1 批准来源与变更内容

- **批准**：owner 2026-11-28 桌面会话对 0.10.0 发版回「B」（= 现在全套发；版本收尾须 owner 在场批，本条即该批准的执行记录）。
- **变更内容**：`tests/golden/baseline.json` 的 **8 条 `sha256.certificate`** 随版本号 0.9.0 → 0.10.0 重录；同批更新 `_meta.engine_version` 与 `_meta.recorded`。**其余字段零改动**（grade / placement / gates_passed / crossings / visual_crossings / nodes / edges / loops_declared / `sha256.cld` / `sha256.layout` / `sha256.loops_audit` 全部逐字段相同）。
- **触发原因（非行为回归）**：`stdraw/metrics.py` 的 `certificate_auto` 头部写死 `"version": _PKG_VERSION`，而 `_PKG_VERSION` 跟随 `stdraw.__version__`。版本收尾 bump 版本号 → 证书字节变 → 金标准门的证书哈希必然漂移。**这是金标准门建立（2026-11-24）以来的第一次版本收尾相撞**（此前 v0.8.2 → v0.9.0 发版时金标准基线尚不存在），因此这条口径此前未被触发过。

### 8.2 字节影响面与「只有版本号变了」的证明

**证明方法（双树渲染 + 逐字段 diff + 按基线自身哈希口径复算）**：在 bump 前的引擎树（`cc0c19a`，version 0.9.0）与 bump 后的引擎树（`218efcd`，version 0.10.0）分别渲染全部 8 张金标准图，然后：

1. **逐字段证书 diff**：8/8 图的 `certificate.json` 差异字段集合 **恰好 = `[".version"]`**（`"0.9.0"` → `"0.10.0"`），其余字段（grade / gates / metrics / loops / geometry）全部逐值相同。
2. **按基线自身口径复算**（`tests/golden_gate.py` 的 `hash_caliber`：`cld` = fixture 字节 CRLF→LF；`certificate` / `loops_audit` = 文件字节 CRLF→LF；`layout` = 规范化 JSON 且**剔除 `engine_version`**）：
   - 证书哈希：变化（8/8），但**去掉 `version` 字段后两侧哈希完全相同** → 版本号是唯一成因；
   - 布局哈希：**8/8 相同**（口径本就剔除 `engine_version`）；
   - `loops_audit` 哈希：**8/8 相同**；
   - `cld` 哈希：未触碰 fixture，**8/8 相同**。
3. **CI 侧独立佐证**：失败 run 的漂移清单只有 `sha256.certificate drift` 一类共 8 条，**没有一条** grade / gate / crossings / geometry 漂移行——语义门全部逐值通过。

**结论**：漂移是版本号进入证书字节所致，**不是行为回归**。正确动作是按门自身的机制显式重录（`--update-baseline`，仅批准卡可做），而非回退版本或放水门。

### 8.3 与 `demos/` 的同步

- `demos/classic-certificate.json` 同批重渲（同样只差 `"version"` 一行：13005 → 13006 字节）；demo 新鲜度门（ci_checks 相位 I）在 bump 后本地复跑 **双绿**（demo HTML 逐字节相同 + 证书逐字节相同）。
- `demos/classic-cld-2d.html` 与 `demos/classic-loops-audit.json`：**逐字节未变**（HTML 不嵌版本号）。

### 8.4 明写不解决项

1. **口径本身未修**：`certificate` 哈希口径仍含 `version` 字段（`layout` 口径已剔除 `engine_version`）。即**下一次版本收尾仍会触发同一条 8/8 漂移**，需再次显式重录。是否把证书口径改为「剔除 `version` 字段」属**口径变更**（放宽漂移检测面），须 owner 单独拍板，本卡不擅自改。
2. **`_meta.python` 未更新**：基线记录的解释器版本仍为 `3.12.10`（本次重录用的是同一解释器 `Python312`，字节口径一致）；平台字串 `Windows-11-10.0.26300-SP0` 同步保持。
3. **计时参考值随之刷新**（`seconds` / `timing_ref`）：本机 8 图 avg 1.06s → 1.30s、max 2.18s → 2.63s。计时**从不参与门判定**（runner 速度不是仓库属性），门只在慢于参考 2 倍时大声告警。
4. **其余 7 张金标准图的语义字段零改动**：`grade` 全为 `best`，门数 13/13 ~ 15/15，交叉 0，loops 问题 0，几何 fail 0。

### 8.5 与历史口径订正的关系

本条同时订正一条**已过时的记载**：AGENTS.md 历史版本段曾声称「版本号永不进入输出字节、`demos/classic-certificate.json` 在 bump 前后逐字节相同」。该说法自 `3b0e55a`（证书版本号改为跟随 `stdraw.__version__`）起已不成立——现由 `stdraw/delivery.py` 的 `engine_version` 与 `stdraw/metrics.py` 的 `version` 字段共同使版本号进入交付字节。本次 0.10.0 收尾的证书重渲与金标准重录都是该事实的直接后果。

## 9. 登记 #9：证书哈希口径改为「剔除 version 值」——版本收尾不再漂基线（2026-11-28，owner 裁定 B）

### 9.1 批准与动机

- **批准**：owner 2026-11-28 桌面会话对「证书哈希口径要不要改」回「**B**」= 改口径，一次到位。
- **动机**：登记 #8 暴露的口径不对称——`layout` 口径早已剔除 `engine_version`（理由：该字段每次版本收尾都会动），而 `certificate` 口径把跟随 `stdraw.__version__` 的 `version` 值算进哈希 → **每次版本收尾都要重录 8 张图**，且重录时用「整体换 8 条哈希」的方式掩盖同批真实回归的风险更高。改成剔除后，版本收尾与基线解耦。

### 9.2 变更内容（实现面）

- `tests/golden_gate.py` 新增 `sha256_file_certificate()`：先按既有规则把 CRLF 折成 LF，再只把**顶层 `version` 字段的值**替换为占位串 `"<version>"`，然后取 sha256。
- **fail-closed 三判**：证书不可解析、`version` 不是非空字符串、或该值在文件里出现次数 ≠ 1，一律 `SystemExit` 拒跑——**绝不静默回落到「哈希原始字节」**，否则口径失效却不报警。
- `_meta.hash_caliber["certificate"]` 与模块 docstring 的口径清单同步改写：证书字节按 LF 归一后，把顶层 `version` 字段的值中和为占位串 `"<version>"`。
- **仍是字节级钉死**：字段名、字段位置、缩进、分隔符、以及其余所有值都在哈希内（比 `layout` 的 canonical-JSON 路线更严——那条会抹掉格式差异）。

### 9.3 证明（三层，全部实测）

1. **重录后 changed 列表恰 8 条**：`sha256.certificate` × 8，**无一条** grade / gate / crossings / geometry / `sha256.layout` / `sha256.loops_audit` / `sha256.cld` 变化。
   ```
   eroding-goals 92a842ec629c -> 45908ca41f82      limits-to-growth 34e458e6acef -> 825a22b272f7
   escalation e87c74148b5f -> 73579831a66e         shifting-the-burden 0862bd68ef2f -> d232d41a6092
   fixes-that-fail 30fcba32facc -> c7d2ceb2cc5b    success-to-the-successful d05100c005dc -> c50599628945
   growth-and-underinvestment 94582644c058 -> 23ab9a10a02c   tragedy-of-the-commons 7d58fa282968 -> 3f3612bfaacb
   ```
2. **真实数据不变量（8/8）**：取 8 张图的真实 0.10.0 渲染证书（GaU 用其 `--pitch 96` 渲染），把 `version` 原文改写成 `0.9.0` 后再算指纹——**8/8 指纹不变，且等于新基线值**。这就是「版本号不再影响基线」的直接证据。
3. **新增 3 条单测**（`tests/test_golden_set.py`，随 pytest 道常跑）：
   - `test_certificate_caliber_ignores_the_version_value`：0.9.0 与 0.10.0 两份证书指纹相同；
   - `test_certificate_caliber_still_pins_everything_else`：`grade` 变值必漂、缩进变必漂（格式仍在钉内）；
   - `test_certificate_caliber_fails_closed`：缺 `version` 拒跑；`{"version":"0.10.0"}` 这种无空格写法（命中 0 次）也拒跑。

### 9.4 明写不解决项

1. **`demos/` 新鲜度门（ci_checks 相位 I）仍逐字节比 `certificate.json`**——版本 bump 后 demo 证书仍必须重渲。这是**交付面事实**（仓库里那份 demo 证书确实写着旧版本号），不是基线口径问题，故**不**豁免。
2. **AGENTS.md L25「golden archetype baselines, byte-pinned」是概括表述**，未改：受保护文件（每次写入需 owner 当场批准），且该句非事实错误（证书除 `version` 值外仍字节级钉死）。口径正文以本登记 + `tests/golden_gate.py` docstring + `tests/golden/baseline.json` 的 `_meta.hash_caliber` 为准。
3. **登记 #8 的处置不是白做**：那次重录是当时的正确动作（口径未改前，基线必须反映当时的字节）；本条是在其证明结论（version-only）基础上做的一次性口径升级。
4. **不追溯历史**：`v0.9.0` 及更早的 tag 内 `baseline.json` 口径保持原样，不改写历史提交。

## 10. 登记 #10：证书 `grade_semantics` 残留 3D 口径 → 历史读回口径（2026-11-28，并入 0.10.1）

### 10.1 批准来源与变更内容

- **批准**：owner 2026-11-28 对 WorkBuddy P4 评审的处置（处置卡由主 session 拆出，卡面明令本条走批准后的 re-bless）。本卡另含两处文档口径（`AGENTS.md` 受保护，另走 owner 当场批准；`CHANGELOG.md` 本卡自改）。
- **变更内容（唯一产物面改动）**：`stdraw/metrics.py` 的证书 `grade_semantics` 逐字替换一句——
  - 旧口径：`3d` 被描述成「文档里那个 3D 交付层级」所在（原文为一句英文，见改动前的 `git show 803a958:stdraw/metrics.py`）。
  - 新口径：`3d` 仅为历史读回令牌——旧（0.10.0 之前）证书仍可据此校验，而它所描述的 3D 交付路径已于 0.10.0 移除。
  - 字符串 511 → 600 字符（+89 B/图）。同串其余字面（grade 定义 / 软目标段 / `second` 段 / single-source 指针）与代码其余部分**零改动**。
- **语义**：`3d` 由「文档里描述的 3D 交付路径」改为「仅旧证书读回令牌」，与 `docs/grading-contract.md` §1 现行口径一致（3D 已于 0.10.0 物理删除）。
- **同批交付面**：`demos/classic-certificate.json` 重渲（唯一 diff 为同一行）。

### 10.2 证明（双树渲染 + 逐叶子 diff，程序现读，2026-11-28）

- **方法**：改前树 = main `803a958`；改后树 = 本卡工作树。两侧各渲染 8 张金标准图 + classic demo（GaU 用 `--pitch 96`，与 `tests/golden_gate.py` 同口径；Python 3.12.10 + ortools 9.15.6755），对 7 类产物做递归叶子 diff（对比脚本与本条原始输出随处置卡留档，不入库）。
- **结果 9/9**：`certificate.json` 差异叶子集合 **恰好 = `["grade_semantics"]`**；其余 6 类产物（`layout.json` / `loops_audit.json` / `geometry_report.json` / `demo-2d.html` / `graph.json` / `graph.cld`）**逐字节相同**。
- **证书字节**：9 份全部 **+89 B**。
- **门侧独立佐证**：re-bless 前 `python tests/golden_gate.py` 报 **8 条、且只有 `sha256.certificate drift`**，无 grade / gate / crossings / geometry / `sha256.layout` / `sha256.loops_audit` / `sha256.cld` 漂移行。
- **解释器无关**：同一改后树用 Python 3.14.7 与 3.12.10 渲染，8/8 证书逐字节相同（重录用 3.12.10，故 `_meta.python` 保持 `3.12.10`）。

| 图 | 证书哈希（前 12 位 → 后 12 位） | 证书字节 |
|---|---|---|
| eroding-goals | 45908ca41f82 → c9f29257a7b5 | 10179 → 10268 |
| escalation | 73579831a66e → 3dd34481d9d4 | 7749 → 7838 |
| fixes-that-fail | c7d2ceb2cc5b → 0875f9f7b42a | 8068 → 8157 |
| growth-and-underinvestment | 23ab9a10a02c → e2edcaf42783 | 9778 → 9867 |
| limits-to-growth | 825a22b272f7 → 189e50d6387c | 8069 → 8158 |
| shifting-the-burden | d232d41a6092 → e4c0f4e46ac6 | 8623 → 8712 |
| success-to-the-successful | c50599628945 → 50881c0ccdcd | 8127 → 8216 |
| tragedy-of-the-commons | 3f3612bfaacb → fef605f9f169 | 10056 → 10145 |
| classic demo（`demos/classic-certificate.json`） | —（交付面重渲） | 13006 → 13095 |

### 10.3 冻结基线处置（与流程门分开报）

- `python tests/golden_gate.py --update-baseline`（批准卡通道；重录前已按 §10.2 证明差异集合恰 `[".grade_semantics"]`）：**changed 列表恰 8 条 `sha256.certificate`**，无其它键。
- 基线文件 diff 另含 `seconds` / `timing_ref`（计时参考值，从不参与判定）；**无** grade / placement / gates_passed / crossings / visual_crossings / nodes / edges / loops_declared / `sha256.cld` / `sha256.layout` / `sha256.loops_audit` 变化；`_meta.python` / `_meta.platform` / `_meta.engine_version` 不变。
- 重录后 `tests/golden_gate.py` **8/8 ALL GREEN**；`tests/ci_checks.py` 相位 I（demo / certificate / loops-audit 新鲜度）、K（语言分区）、M（金标准集）本地复跑全绿。

### 10.4 byte-pinned 消费方（STDRAW_PIN）

- 任何 pin 了 0.10.0 证书字节的消费方需重取一次：**字段语义零变**（grade / 门集 / 度量逐值相同），只有 `grade_semantics` 文本澄清；新 pin 值见 §10.2 表。
- **明写不解决项**：本条不扩大口径——证书哈希仍按登记 #9 剔除 `version` 值、其余字节钉死；`grade_semantics` 属真实内容，故按真实变更重新钉基线，而不是把它加入剔除清单。

## 11. 登记 #11：`repair_hints.edge` 从死代码变为真实字段（2026-11-28）

### 11.1 批准来源与变更内容

- **批准**：operator 2026-11-28 立卡（来源：对 0.10.0 的真实使用评审 P2「`repair_hints` 的 `edge` 字段是死代码」，operator 独立复核确认）。
- **变更内容**：`repair.certificate_repair_hints` 的两个缺陷修复——① 明细宿主取错（读 scene 顶层，而扫描结果住在 metrics 字典）；② 明细字段名取错（读 `a`/`b`，实际 shape 是 `edges: ["u->v", …]` / `pair: ["u->v", …]`）。修复后 `visual_crossings_zero` / `lines_no_coincidence` 两条 FAIL 提示带 `"edge": "u<->v"`（取舍见 `docs/adr/ADR-0020-repair-hint-edge-source.md`）。**不改门阈值、不改评分语义、不动 `hints` 块**；只有 FAIL 门产生提示块的既有纪律不变，全 PASS 证书字节不变。
- **可预期后果**：任何**证书里带 FAIL 几何门的图**，其 `certificate.json` 必然多出一个 `repair_hints[i].edge` 键 —— 本条登记的就是这批图的逐字节漂移。

### 11.2 两腿口径

- 基线腿 = `origin/main`（`803a958`）的 `git archive` 纯净快照（该提交与引擎前序 `b10ef86` 的引擎文件逐字节相同，只动 `CHANGELOG.md`）；改后腿 = 分支 `stdraw/repair-hint-edge`（基于 `803a958`）。
- **归因不受主干后续前进影响**：本条两腿只相差本卡的提交，故 14 条漂移可完全归因于本卡。主干其后并入 `20272f1`（证书 `grade_semantics` 文本口径，已单独登记为 #10）使**绝对基线**前进一代，但那是一次与本卡无交集的文本改动——本条的差分结论（唯一差异 = `repair_hints[].edge` 新增键）在结构差分层面成立，与基线停在哪个提交无关。
- 工具与口径：`benchmarks/tools/sweep_tiers.py --tier A` 的图列、逐图命令（`stdraw layout <cld> --outdir <leg>/<family>/<stem> --allow-oversize`）与记录字段（7 个产物的 sha256）照用；剩余图按 4 分片并行渲染后按 key 合并 `sweep_index.json`，逐字节比对调用工具自带的 `compare()`（未被改写）。同机、同解释器（Python 3.12 + ortools）、耗时口径 `cp-sat-layered`。
- 比对面：`layout.json` / `certificate.json` / `geometry_report.json` / `loops_audit.json` / `demo-2d.html` / `graph.json` / `graph.cld`。

### 11.3 汇总

| 项 | 数 |
|---|---|
| A 档图列 | 60 图 |
| 两腿 rc 相同 | 60 / 60（rc=0 44；rc=1 15；TIMEOUT 1） |
| 进入逐字节比对（rc=0） | 44 图 |
| 字节漂移条目 | **14 条，全部为 `certificate.json`** |
| 其余 6 类产物漂移 | **0**（layout / geometry_report / loops_audit / demo-2d / graph.json / graph.cld） |
| 新增/删除门行、交叉数变化、视觉交叉数变化 | 0 / 0 / 0 |
| grade 迁移 | 0 图升降（14 图前后均 `uncertified`） |
| 两腿 rc=1（既存失败，逐图相同） | 15 图 |
| 两腿 TIMEOUT（同图同腿） | 1 图（`random-n20-i18`，与前次登记的慢图一致） |

### 11.4 漂移归因

对 14 张漂移图的 `certificate.json` 做结构差分（逐键递归）：**唯一差异是 `repair_hints[i].edge` 这一新增键**（14/14 图如此，无其它增删改）。`gates` / `gates_passed` / `metrics` / `grade` / `honest_notes` / 序列化格式全部不变。差分样例：

```
leg1: {"gate": "visual_crossings_zero", "hint": "...", "retry": true}
leg2: {"gate": "visual_crossings_zero", "hint": "...", "retry": true, "edge": "N00<->N05"}
```

`random-n10-i03` 同时命中两条几何门，是该修复的一次完整现场：`lines_no_coincidence` 拿到 `N05<->N06`、`visual_crossings_zero` 拿到 `N00<->N05`，同图的非几何门 `topology_form_fallback` 仍无 `edge`（口径：只有测线段对的门才带标签）。

### 11.5 逐图表（14 张漂移图，全部 `random` 家族 n10）

| 图 | 基线腿 FAIL 门 | 漂移产物 |
|---|---|---|
| random-n10-i00 | visual_crossings_zero, topology_form_fallback | certificate.json |
| random-n10-i01 | visual_crossings_zero, topology_form_fallback | certificate.json |
| random-n10-i02 | visual_crossings_zero | certificate.json |
| random-n10-i03 | lines_no_coincidence, visual_crossings_zero, topology_form_fallback | certificate.json |
| random-n10-i04 | visual_crossings_zero, topology_form_fallback | certificate.json |
| random-n10-i05 | visual_crossings_zero, topology_form_fallback | certificate.json |
| random-n10-i06 | visual_crossings_zero, topology_form_fallback | certificate.json |
| random-n10-i07 | visual_crossings_zero, topology_form_fallback | certificate.json |
| random-n10-i08 | visual_crossings_zero, topology_form_fallback | certificate.json |
| random-n10-i13 | visual_crossings_zero | certificate.json |
| random-n10-i14 | visual_crossings_zero, topology_form_fallback | certificate.json |
| random-n10-i15 | visual_crossings_zero | certificate.json |
| random-n10-i17 | visual_crossings_zero | certificate.json |
| random-n10-i18 | visual_crossings_zero, topology_form_fallback | certificate.json |

未漂移的 30 张 rc=0 图证明纪律面：其中含只有非几何门 FAIL 的图（提示块照旧输出、无 `edge`）与全 PASS 图（无提示块），两类都逐字节不变。

### 11.6 冻结基线处置

- `tests/golden/baseline.json`（金标准 8/8）：**不重祝福**，本卡跑 `tests/golden_gate.py` 必须 8/8 `baseline identical`（`edge` 只出现在 FAIL 证书上，金标准全 `best`）。
- `tests/baselines/`（ortho-v1 冻结）：已随产品退役，不涉及。

### 11.7 byte-pinned 消费方影响

- `layout.json` 与 `geometry_report.json` 逐字节不变（14 图皆然）——消费方若 pin 的是布局/几何产物，本变更**零影响**。
- 消费方若把 `certificate.json` 整文件做字节 pin 且样本落在上述 14 图的族里，需按本条登记重取（差分为新增 `edge` 键，语义上只增信息、不减任何字段）。0.10.1 补丁版发布说明须与此口径一致：`edge` 在两条几何门上是**必出**字段。

## 12. 登记 #12：回路编号药丸 → 画布角落图例（2026-11-28 定稿，2026-11-29 文案改 A1；并入 0.10.1）

### 12.1 批准来源与变更内容

- **批准（2026-11-28，当面定稿）**：owner 定稿（口径冻结）：「去掉回路编号标注，改为角落『色线 + 名称』图例（中英随图，不得遮挡）」，并要求金标准按已批准流程 re-bless、本册新增条目、附逐字段 diff。
- **文案口径改判（2026-11-29，owner 拍板）**：图例两项文案定为 **A1（如实表达线的符号语义）**——中文图写「正向因果（+） / 负向因果（−）」，英文图写 `Positive link (+)` / `Negative link (−)`。**理由（实测，现读复核可复现）**：原口径「红线＝增强回路」在语料上不成立——28 张有声明回路的语料图里 **22 张**至少有一条红线同时参与调节回路；红线总数 128，其中 **56 条参与调节回路 = 43.8%**。即颜色表达的是**每条边自身的正负号**（ADR-0005 口径），不是回路类型；图内无逐回路编号，回路类型靠回路弧线与负号边数判断。`loop_r` / `loop_b` 两个 token 名是**历史别名**，与极性边的 `edge_pos` / `edge_neg` 同 hex，文档不得写成「回路色」。
- **变更内容**：① 逐回路药丸标签层（`annotations.loop_labels`，含方向 glyph 与四圈候选位搜索）整体退役，改为**画布角落图例**：两项固定文案（正向因果（+） / 负向因果（−）；英文 `Positive link (+)` / `Negative link (−)`），每项 22px × 2.6px 带箭头线样，墨色取主题 `loop_r` / `loop_b`（历史别名，与 `edge_pos` / `edge_neg` 同 hex）；② 图例落位由几何计算确定（左上→右上→左下→右下固定顺序，取第一个与所有卡片 / 连线折线 / 其它标注 ≥8px、距 viewBox ≥12px 的角；四角均不满足时取实测间隙最大者并记录实测值），记录写入 `layout.json` `annotations.legend`（corner/x/y/w/h/lang），`--from-layout` 与交互页原样回放；③ 证书门 `loop_labels_clear` → 显式 `"N/A"`（note：`annotation layer replaced by legend`），新增 live 门 `legend_clear`，`delay_marks_clear` 改为恒实测；④ geometry report check 14 转 N/A、新增 14b；若画布小到装不下图例（12px 内缩放不下），画布按缺口在右/下精确加宽并在 `annotations.legend` 写 `canvas_grown`（内容坐标不动、不重路由；金标准 8 图均不触发，故重 bless 后的哈希不受影响——本条为小图兜底，用例 `tests/test_anchor_slots.py::test_dsl_designation_gate_clean_is_honored` 的 2 节点图实测触发：viewBox 192→262，间隙 40.0px，`legend_clear` true、geometry fail 0）；⑤ `--no-loop-labels` 保留接受但变 no-op（帮助标 Deprecated，0.11.0 移除）；⑥ demos / gallery / README 双语 / grading-contract / layout-modes 双语 / SKILL 同步重渲重写。
- **阈值**：无放宽。`legend_clear` 是新门（≥8px 障碍间隙、≥12px viewBox 内缩），旧门阈值一个没动；`gates_passed` 分母语义不变（N/A 字符串不进分母）。

### 12.2 两腿口径

- 基线腿 = 基点 `6a8c30e`（`git archive` 解包后按同参数渲染）；改后腿 = 分支 `stdraw/legend-order-carrier`（同一 worktree）。同一解释器（Python 3.12 + ortools 9.15.6755）、同机、逐图单飞。
- 比对面：`layout.json` / `certificate.json` / `geometry_report.json` / `loops_audit.json`（JSON 叶子级 diff）+ `demo-2d.html`（字节）。金标准 8 图逐图跑完。
- **文案改 A1 的独立一腿**（本次改动自身的两腿）：基线腿 = 本分支改前提交（`git archive` 解包，旧文案「增强回路 / 调节回路」）；改后腿 = 本分支新文案。跨 **8 金标准 + 20 classic 语料** 逐图对拍：**布局与路由零漂移，漂移只落在图例自身的宽 / 间隙字段**（详见 §12.3）。

### 12.3 逐字段 diff（8 金标准，叶子级，程序现读 2026-11-29）

变化集合**只**落在这 5 组路径（合计叶子数，跨 8 图）：

| 路径组 | 叶子数 | 变化形态 |
|---|---|---|
| `layout.json:/annotations/legend/*` | +56（8×7） | 新增全量键（corner/x/y/w/h/lang + min_gap） |
| `layout.json:/annotations/loop_labels/*` | −247 | 药丸层整体消失（位置 / 名称 / dir / dir_source / placed） |
| `certificate.json:/gates/legend_clear` | 8 | 新增，8/8 = `true` |
| `certificate.json:/gates/loop_labels_clear` | 8 | `true` → `"N/A"` |
| `certificate.json:/metrics/legend/*` + `/metrics/legend_min_gap` | +48 +8 | 新增（角落与实测间隙） |
| `certificate.json:/metrics/loop_labels/*` + `/metrics/loop_labels_unplaced` | −126 / −8 | 药丸层 metrics 消失 |
| `certificate.json:/honest_notes/[0..6]` | 8×7 | 仅**索引整体后移一位**（新 note `annotation layer replaced by legend` 插到首位；字符串集合不变，7 条原文逐字一致） |
| `geometry_report.json:/checks/[14]` | 16 | 旧 check 14 文案转 `(N/A: annotation layer replaced by legend)`（pass 字段同步） |
| `geometry_report.json:/checks/[15]` | 24 | 新增 14b（legend 间隙检查） |
| `loops_audit.json` | **0** | 逐字节不变（8/8）——回路语义审计与图例无关 |

**零变化的证据**（同一脚本输出，未出现在任何 diff 组里）：`nodes` / `edges` / `viewBox` / `meta` / `crossings` / `visual_crossings` / `component_crossings` / `min_gap` / `CV` / 其余全部门与 metrics 全部逐叶一致；`demo-2d.html` 之外无产物受影响。即**布局与路由零漂移**，漂移纯在标注面与证书表征。

**文案改 A1 的增量 diff**（旧文案腿 → 新文案腿，28 图跨 8 金标准 + 20 classic 语料逐图叶子级对拍）：

| 路径 | 变化形态 |
|---|---|
| `layout.json:/annotations/legend/w` | 唯一布局面变化：中文面 162 → **221**，英文面 238 → **241**（文案变长，线样 + 文字整体变宽） |
| `layout.json:/annotations/legend/min_gap` | 图例变宽后实测间隙变化（见 §12.4 逐图表），**仍全部 ≥8px 合同** |
| `certificate.json:/metrics/legend/w` | 与布局面同值同步 |
| `certificate.json:/metrics/legend_min_gap` | 与布局面同值同步 |
| 其余全部叶子 | **零变化**：`nodes` / `edges` / `viewBox` / `meta` / 全部 crossings / 其余门与 metrics / `loops_audit.json` 逐字节 |

即**文案改 A1 是纯标注面变更**：布局、布点、布线、门判定、审计字节全部不动；只有图例自身的宽与实测间隙随文案长度变化。

**A 档广度对拍（两腿）**：

| 腿 | 图数 | 实际出图 | 图例面漂移 | **非图例漂移** | CLI 双腿同码（未出图） |
|---|---|---|---|---|---|
| 8 金标准 + 20 classic 语料 | 28 | 28 | 28（仅 `legend/w` + `legend/min_gap`） | **0** | — |
| A 档随机 / 长尾（n10 + n20 + longtail） | 52 | 31 | 31（同上） | **0** | 21（n20×20 = 引擎 15 节点上限的**结构化拒绝** rc=3，两腿 `refusal.json` 逐字节相同；`random-n10-i12` rc=1 = 既有几何门失败，两腿同样 rc=1） |

即 **59 张实际出图的语料图，非图例漂移 0**；A 档 n30 / n50 样本**未跑**（项目硬限：n>20 不跑）。


### 12.4 汇总（8 图）

| 图 | 旧 gates | 新 gates | grade | 图例角落 | 图例宽 | 实测最小间隙 px（改前 → 改后） |
|---|---|---|---|---|---|---|
| eroding-goals | 13/13 | 13/13 | best → best | tl | 162 → 221 | 16.0 → 16.0 |
| escalation | 13/13 | 13/13 | best → best | tl | 162 → 221 | 51.3 → 18.0 |
| fixes-that-fail | 13/13 | 13/13 | best → best | tl | 162 → 221 | 18.0 → 18.0 |
| growth-and-underinvestment | 14/14 | 14/14 | best → best | tl | 162 → 221 | 103.2 → 45.9 |
| limits-to-growth | 13/13 | 13/13 | best → best | tl | 162 → 221 | 18.0 → 18.0 |
| shifting-the-burden | 13/13 | 13/13 | best → best | tl | 162 → 221 | 30.0 → 18.0 |
| success-to-the-successful | 15/15 | 15/15 | best → best | tl | 162 → 221 | 44.5 → 39.0 |
| tragedy-of-the-commons | 13/13 | 13/13 | best → best | tl | 162 → 221 | 30.0 → 18.0 |

- 门计数：8/8 **完全不变**（一换一：`loop_labels_clear` 退出分母、`legend_clear` 进入分母）；grade 0 升降；丢门 / 删除门行 **0**（旧门以 N/A 行保留，`repair.GATE_HINTS` 由 `loop_labels_clear` 改键为 `legend_clear`，旧键对应门已无 live 语义）。
- 图例 8/8 落在左上角（12,12；h=18，中文面），**改 A1 后图例宽 162 → 221**，实测最小间隙 16.0–45.9px（改前 16.0–103.2px），全部 ≥8px 合同、全部 ≥12px viewBox 内缩，`legend_clear` 8/8 = `true`。
- **口径说明（与本册 2026-11-28 原表的一处差异）**：`growth-and-underinvestment` 的改前间隙原表记 96.0px，本表记 103.2px——差异来自**配方口径**：金标准门对该图额外传 `--pitch 96`（`tests/golden_gate.py::PER_GRAPH_CLI_ARGS`），原表那次实测未带该参数（实测：不带 = 96.0px，带 = 103.2px）。本表统一按**金标准门配方**（带 `--pitch 96`）取数，与重 bless 用的产物同一条链；其余 7 图两口径一致。
- 英文面实测（`demos/debt-spiral-en.cld`）：图例宽 238 → **241**，角位 tl 不变，实测最小间隙 18.0 → 18.0 不变，`legend_clear` true、grade best。
- **A1 口径的实测依据（现读复核，2026-11-29）**：28 张有声明回路的语料图里 **22 张**至少有一条红线同时参与调节回路；红线总数 **128**，其中 **56 条参与调节回路 = 43.8%** —— 「红线＝增强回路」不成立，图例必须表述边的正负号而非回路类型。

### 12.5 冻结基线处置

- `tests/golden/baseline.json`（金标准 8/8）：**按本卡批准重 bless 一次**，命令 `python tests/golden_gate.py --update-baseline`；重 bless 后 `python tests/golden_gate.py` = **8/8 ALL GREEN（baseline identical）**。重 bless 前的漂移只含 `sha256.layout` 与 `sha256.certificate` 两类（16 条失败行 = 8×2），`sha256.loops_audit` 一条都没有 —— 即哈希面漂移同样是「仅 layout + certificate」。
- **文案改 A1 后第二次重 bless**（同一条已批准流程）：漂移同为 16 行（8×2，仍只有 layout + certificate），重 bless 后复跑 = **8/8 ALL GREEN**。改后的 8 图指纹：

| 图 | layout sha256 | certificate sha256 | loops_audit sha256 |
|---|---|---|---|
| eroding-goals | `0d36b9e16fbe94b0…` | `1908facd3eaabc50…` | `ed451a10da2d72d2…` |
| escalation | `4329ec6f0de0e331…` | `ba02516d91e7ae0d…` | `7cbb9c104143a095…` |
| fixes-that-fail | `645fc48fdbe3a26d…` | `5b5af8be748354e2…` | `a2ebafb9b0c0856b…` |
| growth-and-underinvestment | `a08b266634748153…` | `3da19942853baa5e…` | `971651dc619ed422…` |
| limits-to-growth | `3553a2f257d15303…` | `f2b3e2fa91696c68…` | `1d3a446146801b2c…` |
| shifting-the-burden | `f7c665a9dfb96592…` | `ac983252532762d3…` | `2ed57eb657c5a44b…` |
| success-to-the-successful | `e0b4727529c0f70e…` | `c45be91566679946…` | `132463ee14dc9e24…` |
| tragedy-of-the-commons | `200f2861f38fe823…` | `13d1e94c220be2fb…` | `d04319aea4a3cf93…` |

- `tests/baselines/`（ortho-v1 冻结）：`docs/dsl-spec` 与 `tests/baselines/` 均未触碰；ortho-v1 冻结行为不在本卡范围（本卡只动 auto 标注面），`tests/test_frozen_baselines*` 全绿。

### 12.6 byte-pinned 消费方（STDRAW_PIN）

- 8777 消费方若 pin 了 `layout.json` / `certificate.json` / `demo-2d.html` 的 sha256：**需重生成**（本次三面都变）。提示：`loop_labels` 键消失、`legend` 键新增、`gates.loop_labels_clear` 变 `"N/A"`、`gates.legend_clear` 新增；**文案改 A1 后这三面再次变化**（图例宽度与实测间隙字段 + HTML 里的图例文案）。
- 本卡不改 8777，也不推任何远端。

### 12.7 发布面（demos / gallery）逐项处置

- **demos 三页**：由引擎同源重渲（`classic-cld-2d` / `debt-spiral-2d` / `debt-spiral-2d-en`），实测三页 `#stdraw-legend` 文本分别为「正向因果（+）负向因果（−）」×2 与 `Positive link (+)` / `Negative link (−)`，中英不串。
- **`docs/gallery/` 三张页面截图重截**（配方：视口 = PNG 尺寸 1280×860 / 1280×920、缩放 1、滚动置顶、截视口）。
  同浏览器两腿对拍（旧页面字节 vs 新页面字节，1280 宽、DSF 1）：内容差异 **classic 0.63% / debt-spiral-en 0.44%**，行带**只落在图例带（y≈95–122）与药丸退役留下的行**，其余区域 0；与已发布旧图相比另有 **1.68% 字体栅格化差异**（换渲染环境所致，非内容）。
- **`certificate.png` 不动**（本卡第二次判定仍然成立）：证书面板只列**门名**（`legend_clear ✓`）与报告项，**不显示图例宽度/间隙数值**（现读 DOM：面板全文无 `221` / `162`），因此 A1 改文案不改变面板像素；重截只会白换一帧。
- 「8777 消费方若 pin 了截图」不在本册范围；`§12.6` 只管 JSON / HTML 三面。

### 12.8 明写不解决项

- 图例文案判定用「可见文本是否含 CJK」这一条规则（`stdraw/legend.py::figure_lang`），**仓库原本没有运行时语言字段**（`Graph` 无 lang、DSL 无语言声明），因此不是「复用既有判定」而是「把语言门的 CJK 类接过来当唯一判据」——CJK 类与 `tests/check_language_policy.py` 的 `CJK` 正则**同一集合**（`tests/test_legend.py::test_cjk_class_matches_the_language_gate` 逐样本对拍）。若将来引入显式语言字段，应改为优先读字段。
- 四角全失败时的降级路径只有单测覆盖（构造全阻塞画布），真实语料未触发；降级语义是「如实判假 + 记录实测间隙」，不做「缩字号 / 换行」等次级策略（避免图例形态漂移）。
- **文案改 A1 不改回路类型的可读性**：图例不再声明回路家族后，图内**没有逐回路编号**（药丸层已退役），读者要判断某条回路是增强还是调节，只能靠回路弧线走向与其中的负号边数。本条**不改**这一事实，也不新增回路编号（那会重新引入退役的标注层）；文案只做到「不说错」——不再暗示颜色等于回路类型。

## 13. 登记 #13：退化弧回落直线——金标准 1 图重录（2026-11-29）

### 13.1 批准来源与变更内容

- **批准**：owner 2026-11-29 当面拍板两件事：① 线型要「按条件触发」，临近方框在不需要绕行 / 无对称需求 / 无锚点冲突 / 不与他线重合时**选直线**；② 授权「直接动手做」。口径正本落在 `docs/edge-placement-rules-v1.md` §20.1（含「语义 × 形态 × 上下文」二维判定表与 owner 四条判据 ↔ 机械测试映射）。
- **变更内容**：路由定型后新增退化弧回落 pass（`routing.Router.straighten_degenerate_arcs` + `gates.STRAIGHTEN` 接受策略）。三支：直连过硬门 ⇒ 直线（`straightened_from`/`straightened_sag`）；直连不过而抬高鼓包（`DEGENERATE_ARC_RAISE_FACTORS` 阶梯，同一锚点同一侧，sag 抬到 `DEGENERATE_ARC_SAG`=6px 以上）过硬门 ⇒ 抬高弧（`arc_raised_from`/`arc_raised_sag`）；两支都不过 ⇒ 保留压缩弧并在证书 `loop_arcs.fallbacks[]` 记 `degenerate-arc blocked (sag=… < 6px)`。互指对（透镜契约）与用户指定路径豁免。
- **阈值**：**一个都没放宽**。`gates.STRAIGHTEN` 是新增的**接受条件**（压框 0 / 净距 / 锚角 ≥ `ANCHOR_MIN_DEG` / 交叉不增 / 重合不增 / 不侵入自身框），不是豁免；原门阈值零改动。

### 13.2 字节影响面（两腿对拍，逐叶子）

金标准 `growth-and-underinvestment`（`--pitch 96`，column-chain）**唯一**变化的边：

| 边 | 改前 | 改后 |
|---|---|---|
| `limit->need` | `arc`，sag 3.65 | `line` |
| `need->invest` | `arc`，sag 3.65 | `line` |
| `invest->capacity` | `arc`，sag 3.65 | `line` |

其余：`nodes` / 其余 5 条边（含两条互指对 `efforts<->performance`、`performance<->limit`，sag 0.50 透镜不动）/ `viewBox` / `meta` 除 `loop_arcs` 外的全部键 —— **0 叶子变化**；`loops_audit.json` **0 叶子**；`geometry_report.json` **0 叶子**（16 项 check 全部逐字段相同）。`certificate.json` 仅 `loop_arcs.*`（fallbacks/arced）、`metrics.line_kind_counts`、`metrics.avg_edge_length`、`reports.loop_edges_arced`、`reports.loop_arcs_note` 变化；**门与 grade 一个没变**（8/8 仍 `best`，`gates_passed` 不变）。

### 13.3 冻结基线处置

- `tests/golden/baseline.json`：按批准流程 `python tests/golden_gate.py --update-baseline` 重录，**changed 列表恰 2 条**：`sha256.layout` `a08b26663474… → c95b7ccd9304…`、`sha256.certificate` `3da19942853b… → a26b71257a1e…`；其余 7 图指纹**逐条不变**。重录后复跑 = **8/8 ALL GREEN（baseline identical）**。
- `tests/baselines/`（ortho-v1 冻结）未触碰。

### 13.4 明写不解决项

1. **构造模板几何不经此 pass**：`candidate_sources` 的模板 wrapper 只回位置、丢弃模板几何（边随后由 Router 重布），因此对称/环/梳等构造模式的弧仍由 Router 交付——本 pass 对它们生效的是 Router 那一段。若某图的两条镜像边一条可直一条不可直，pass 会**各自独立判定**，可能出现镜像不对称的线型组合；实测 WorkBuddy 4 图中未出现（`fixes-that-fail` 两条镜像边同时变直，轴 x=240 逐坐标镜像）。**建议后续加一条「对称轨道」约束**（同一镜像对共享线型判定），本卡不做。
2. **`arc_raised_from` 分支在现有语料上未被触发**（8 金标准 + WorkBuddy 4 图 + classic 19 图 + examples / demos 全部落在「直连可行」或「两支都不过」两侧）。该分支由合成用例覆盖：`tests/test_degenerate_arc_straighten.py::test_degenerate_arc_raise_branch`（障碍贴弦 12px ⇒ 直连不过、抬高到 sag 6.3 过硬门，锚点与弧侧不变；交付弓高按 `gates.arc_bulge` 同源口径复核 ≥ 6px）。注意 `test_straight_blocked_keeps_arc` 覆盖的是**第三支（两支都不过 ⇒ 保留压缩弧）**，不是抬高支——本条早先的措辞把两者混为一谈，已按实测改正（`grep -rn "arc_raised_from\|arc_raised_sag" tests/` 现有 1 处，即上述新用例）。
3. `docs/edge-placement-rules-v1.en.md` 为摘要版，本条的完整推演只在中文正本 §20.1。
4. **本登记的影响面登记不全（勘误，2026-11-30）**：原文只记金标准 1 图（3 条边）+ WorkBuddy 4 图（8 条边），漏记其余 12 图 / 28 条边。两腿（`56fc00e` v0.10.1 vs `436c1ad` main）全语料实测为 **16 图 / 39 条边**变化，逐图补登记见 **登记 #14**。

## 14. 登记 #14：退化弧回落 pass 的全语料影响面补登记（2026-11-30）

### 14.1 来源、性质与两腿口径

- **来源**：2026-11-30 验收（stdraw 0.10.2 §21 真渲染逐项复核）缺陷 D2——登记 #13 只登记金标准 1 图（3 条边）+ WorkBuddy 4 图（8 条边），漏记其余 12 图 / 28 条边。
- **性质**：**纯补登记**，不改代码、不改门阈值、不重祝福基线；变更本体仍是登记 #13 的 `routing.Router.straighten_degenerate_arcs` + `gates.STRAIGHTEN`，批准口径沿用 #13（同一次默认行为变更）。
- **两腿**：基线腿 = v0.10.1 `56fc00e`（`git archive` 解包到临时树）vs 改后腿 = 主干 `436c1ad`（0.10.2）。同机同解释器（Python 3.12.10 + ortools 9.15.6755），逐图 `python -m stdraw layout <cld> --outdir <leg>`，金标准 GaU 带 `--pitch 96`（与 `tests/golden_gate.py` 同配方）。
- **比对面**：`layout.json` 逐边 `(kind, ctrl, npts, straightened_from, arc_raised_sag, lens_form, rail)`；`certificate.json` 的 `grade` / `gates_passed` / 失败门集合。本条的边清单与验收方 `ab_full.json` 逐图比对 **0 处不一致**。

### 14.2 汇总（程序现读，2026-11-30）

| 项 | 数 |
|---|---|
| 语料 | 33 个 `.cld`（金标准 8 + classic 20 + examples 4 + demos 1） |
| 两腿均出图（rc=0） | 33 / 33 |
| 边变化的图 / 边数 | **16 图 / 39 条边**（#13 已登记 4 图 11 条；本条补 12 图 28 条） |
| 节点移动 / viewBox 变化 | **0 图 / 0 图** |
| grade 变化 | **0 图**（两腿均 32 `best` + 1 `uncertified`） |
| `gates_passed` 变化 | **0 图** |
| 失败门集合变化 | **0 图** |
| 产物字节漂移（同两腿） | `demo-2d.html` 16 图；`geometry_report.json` **2 图**（`fixes-that-fail` / `learning-flywheel`，只变第 3 条 check 的实测最小净距明细：44.2 → 41.3 / 44.3 → 41.3，门仍 ≥16 通过）；`loops_audit.json` / `graph.json` / `graph.cld` **0 图** |
| `layout.json` / `certificate.json` 全文件 | 33 图全变，**与几何无关**：`layout.engine_version` 与 `certificate.version` 随版本号 0.10.1 → 0.10.2 变（口径见登记 #8 / #9），故本条按逐边指纹比对，不按整文件字节 |

变化形态单一：`kind: arc → line`、`npts 25 → 2`、新增 `straightened_from="degenerate-arc"` + `straightened_sag`；**无一条边由直线变弧**，`arc_raised_*` 分支全语料 0 触发。

### 14.3 补登记逐图（12 图 28 条）

| 图 | 引擎 | 变化边 | grade 前 → 后 | 门 前 → 后 |
|---|---|---|---|---|
| `benchmarks/corpus/classic/burnout-attrition.cld` | column-construct | 3 条：`workload->overtime`, `burnout->attrition`, `attrition->workload` | best → best | 14/14 → 14/14 |
| `benchmarks/corpus/classic/debt-spiral.cld` | ring-construct | 1 条：`rate->interest` | best → best | 13/13 → 13/13 |
| `benchmarks/corpus/classic/induced-demand.cld` | ring-construct | 1 条：`car_trips->expansion` | best → best | 13/13 → 13/13 |
| `benchmarks/corpus/classic/learning-flywheel.cld` | sym-construct | 3 条：`skill->confidence`, `confidence->practice`, `challenge->practice` | best → best | 13/13 → 13/13 |
| `benchmarks/corpus/classic/population-logistic.cld` | column-construct | 2 条：`population->rpc`, `rpc->births` | best → best | 14/14 → 14/14 |
| `benchmarks/corpus/classic/renewable-resource.cld` | column-construct | 2 条：`harvest->profit`, `profit->economy` | best → best | 14/14 → 14/14 |
| `benchmarks/corpus/classic/soil-erosion.cld` | ring-construct | 2 条：`farming->vegetation`, `vegetation->erosion` | best → best | 13/13 → 13/13 |
| `benchmarks/corpus/classic/tragedy-of-the-commons.cld` | column-construct | 3 条：`usage->total_usage`, `total_usage->resource`, `individual_gain->usage` | best → best | 14/14 → 14/14 |
| `benchmarks/corpus/classic/urban-migration.cld` | column-construct | 3 条：`amenity->in_migration`, `in_migration->population`, `population->jobs` | best → best | 14/14 → 14/14 |
| `examples/limits-to-growth.cld` | column-construct | 3 条：`word->rate`, `adopters->crowding`, `crowding->rate` | best → best | 14/14 → 14/14 |
| `examples/longtail-coupled-loops.cld` | cp-sat | 4 条：`b2->b3`, `b4->b1`, `a2->b2`, `b3->a3` | uncertified → uncertified | 10/11 → 10/11 |
| `demos/debt-spiral-en.cld` | ring-construct | 1 条：`rate->interest` | best → best | 13/13 → 13/13 |

### 14.4 #13 已登记的 4 图（合计 16 图 39 条）

| 图 | 变化边 | grade | 门 |
|---|---|---|---|
| `tests/golden/growth-and-underinvestment.cld`（`--pitch 96`） | 3 条：`limit->need`, `need->invest`, `invest->capacity` | best → best | 14/14 → 14/14 |
| `benchmarks/corpus/classic/limits-to-growth.cld` | 3 条：`word->rate`, `adopters->crowding`, `crowding->rate` | best → best | 14/14 → 14/14 |
| `benchmarks/corpus/classic/bullwhip.cld` | 3 条：`forecast->orders`, `orders->factory`, `inventory->forecast` | best → best | 14/14 → 14/14 |
| `benchmarks/corpus/classic/fixes-that-fail.cld` | 2 条：`relief->problem`, `consequence->problem` | best → best | 13/13 → 13/13 |

### 14.5 冻结基线与消费方

- 金标准 8 图：只有 `growth-and-underinvestment` 的 3 条边变化，已在 #13.3 重录（`sha256.layout` / `sha256.certificate` 各 1 条）；其余 7 图逐字节不变。**本条未动 `tests/golden/baseline.json`**。
- `tests/baselines/`（ortho-v1）：已退役，无基线可动。
- **byte-pinned 消费方（STDRAW_PIN 0.8.1 未动）**：若消费方整文件 pin `layout.json` / `certificate.json` / `demo-2d.html`，上述 16 图会不同（边型由弧变直线 + `metrics.line_kind_counts` + `loop_arcs.fallbacks`）；`loops_audit.json` / `graph.json` / `graph.cld` 逐字节不变，若只消费这三类则零影响。

## 15. 登记 #15：退化弧 `sag` 口径统一为垂距（验收 D5，2026-11-30）

### 15.1 来源、性质与两腿口径

- **来源**：2026-11-30 验收（stdraw 0.10.2 §21 真渲染逐项复核）缺陷 D5——`Router.straighten_degenerate_arcs` 用欧氏 `|ctrl − 弦中点| / 2`（含沿弦分量），`gates.arc_bulge` 用「顶点到弦的垂距 / 弦长」：同一根弧两个量器。`classic-cld-growth-and-burden` 的 `crowding->rate` routing sag **6.72px**（≥6 门 ⇒ 跳过回落）而实绘弓高仅 **3.16px**，读者看到的是带 3px 抖动的直线。
- **批准**：operator（default）2026-11-30 15:2x 裁决取 **A**（合入 D5 + 重渲 classic 交付面 + 登记本条）。依据：① 口径内部矛盾消除（不是放宽门：`gates.arc_bulge` 阈值零改动）；② 金标准 8/8 零字节漂移（不触发重祝福）；③ owner 同日对同图 `sideeffect->crowding` 的当面裁定「明显的弧应为直线」。
- **变更本体**：`stdraw/routing.py` 的 `arc_sag()` = 弧顶到弦的**垂距**（与 `gates.arc_bulge` 同源），读判与抬高支共用；抬高支沿**弦法线**移动 `2 × 目标 sag`，故 `arc_raised_sag` 记录的就是画出来的弓高。`docs/edge-placement-rules-v1.md` §20.1 写明该口径。
- **两腿**：基线腿 = 0.10.2 主干 `436c1ad` vs 改后腿 = 分支 `stdraw/deg-arc-sag-perp`（合入前 `eae64fe`，已 rebase 到当前主干之上）。同机同解释器（Python 3.12 + ortools 9.15.6755），逐图 `python -m stdraw layout <cld> --outdir <leg>`，金标准 GaU 带 `--pitch 96`（与 `tests/golden_gate.py` 同配方）。
- **比对面**：`layout.json` 逐边 `(kind, ctrl, npts, straightened_from, arc_raised_sag, lens_form, rail)` + `straightened_sag` 溯源值；`certificate.json` 的 grade / gates_passed / 失败门集合；另记 `graph.json` / `graph.cld` / `geometry_report.json` / `loops_audit.json` / `demo-2d.html` 的整文件字节是否变化。

### 15.2 汇总（程序现读 `d5_ab.json`，2026-11-30）

| 项 | 数 |
|---|---|
| 语料 | 85 个 `.cld` |
| 两腿均出图（可比） | **65 图**（另 20 个 n20 随机图两腿同 rc=3 结构化拒绝；`refusal.json` 两腿逐字节相同） |
| 边变化 | **6 图 / 11 条边** |
| 其中几何变化 | **2 条**（同一图 2 份拷贝，`arc → line`） |
| 其中只变溯源数值 | **9 条**（线型不变，只 `straightened_sag` 数值变） |
| 节点移动 / viewBox 变化 | **0 图 / 0 图** |
| grade 变化 | **0 图**（41 `best` / 17 `uncertified` / 7 `crossed-certified`，两腿相同） |
| `gates_passed` / 失败门集合变化 | **0 图 / 0 图** |
| 整文件字节 | `graph.json` / `graph.cld` / `geometry_report.json` / `loops_audit.json` **0 图**；`layout.json` **6 图**；`certificate.json` **5 图**；`demo-2d.html` **2 图** |
| 反向变化（line → arc） | **0 条** |

### 15.3 几何变化逐图（2 条 = 同一图两份拷贝）

| 图 | 变化边 | 前 → 后 | 说明 |
|---|---|---|---|
| `benchmarks/corpus/classic/classic-cld-growth-and-burden.cld` | `crowding->rate` | `arc`（npts 25，ctrl `431.9,325.4`）→ `line`（npts 2）+ `straightened_from=degenerate-arc` / `straightened_sag=3.15` | 正是 D5 靶点：旧口径读 sag 6.72 ≥ 6 ⇒ 跳过回落 |
| `examples/classic-cld-growth-and-burden.cld` | `crowding->rate` | 同上 | 同一张图的另一份拷贝 |

### 15.4 只变溯源数值（9 条，线型 / 几何不变）

| 图 | 边 | `straightened_sag` 前 → 后 |
|---|---|---|
| `benchmarks/corpus/classic/fixes-that-fail.cld` | `relief->problem` | 4.5 → 3.98 |
| `benchmarks/corpus/classic/fixes-that-fail.cld` | `consequence->problem` | 4.5 → 3.98 |
| `benchmarks/corpus/classic/learning-flywheel.cld` | `skill->confidence` | 5.55 → 5.39 |
| `benchmarks/corpus/classic/learning-flywheel.cld` | `confidence->practice` | 5.55 → 5.39 |
| `benchmarks/corpus/classic/learning-flywheel.cld` | `challenge->practice` | 4.64 → 4.11 |
| `benchmarks/corpus/random/random-n10-i05.cld` | `N03->N04` | 5.0 → 4.92 |
| `examples/longtail-coupled-loops.cld` | `b4->b1` | 2.53 → 2.52 |
| `examples/longtail-coupled-loops.cld` | `a2->b2` | 2.53 → 2.52 |
| `examples/longtail-coupled-loops.cld` | `b3->a3` | 2.53 → 2.52 |

### 15.5 交付面、冻结基线与消费方

- **金标准 8 图**：`python tests/golden_gate.py` **8/8 ALL GREEN（baseline identical）**——`tests/golden/baseline.json` 未动、未重祝福。
- **同批交付面重渲**：`demos/classic-cld-2d.html`（h1 `line kinds arc 8 / line 5` → `arc 7 / line 6`）与 `demos/classic-certificate.json`（`line_kind_counts` 5/8 → 6/7、`loop_arcs.arced` 5 → 4、新增 `crowding->rate` 回落条目）；`demos/classic-loops-audit.json` 逐字节不变。`docs/gallery/classic-cld-2d.png` 与 `certificate.png` 同源重拍并更新 `docs/gallery/manifest.json`（成对哈希），发布面门 `scripts/check_publishing_face.py` 绿。
- `tests/baselines/`（ortho-v1）：已退役，无基线可动。
- **byte-pinned 消费方**：整文件 pin 的消费方在 `layout.json` 6 图 / `certificate.json` 5 图 / `demo-2d.html` 2 图上会看到差异（只与线型分布和 `straightened_sag` 溯源值相关）；`graph.json` / `graph.cld` / `geometry_report.json` / `loops_audit.json` 逐字节不变，只消费这四类则零影响。

## 16. 登记 #16：反侧弧排在干净直线之后（`ARC_NEAR_PENALTY` 25 → 35，2026-11-30）

### 16.1 来源、性质与两腿口径

- **来源**：2026-11-30 operator 当面看 `demos/classic-cld-2d.html`（源图 `examples/classic-cld-growth-and-burden.cld`），指着 `sideeffect->crowding` 问「这个明显的弧有必要吗？应该是直线更好啊」。实测该边（基线腿现读）：交付 `arc`，弧两端跨距 101.9px / 鼓包 32.5px（31.9%）；鼓包朝**所属 R2 回路质心一侧**（质心在弦法线正向 +41.6px，弧顶同侧），与「弧背背离质心」的回路方向默认相反；同一对锚点直连全程干净（0 压框 / 0 交叉 / 16px 净距不侵），弧线走位比直连多绕约 23%。
- **根因**：`ARC_NEAR_PENALTY`（反侧弧）25 低于 `STRAIGHT_FALLBACK_PENALTY`（直线）30 ⇒ 顺向弧压框出局后，评分永远挑便宜 5 分的反侧弧，干净直线从未进入最优解。
- **变更本体**：`stdraw/routing.py` 的 `ARC_NEAR_PENALTY` 由 25.0 抬到 35.0（排在直线之后），常量注释写明排序理由（向内鼓的弧破坏回路可读性，比直线更差）。**未动**：顺向弧的 0 罚分、回路成员画弧这一默认本身、`stdraw/edgestyle.py`、`docs/edge-placement-rules-v1.md` §21 判决表本体（那条更大的决定另开卡等 operator 拍板）。
- **两腿**：基线腿 = 主干 `3a13224`（= `origin/main`）vs 改后腿 = 分支 `stdraw/opposite-arc-penalty`（挂在 `3a13224` 之上）。同机同解释器（Python 3.12 + ortools 9.15.6755），逐图 `python -m stdraw layout <cld> --outdir <leg>`；金标准 GaU 带 `--pitch 96`（与 `tests/golden_gate.py` 同配方）。
- **比对面**：`layout.json` 逐边 `(kind, ctrl, npts, straightened_from, arc_raised_sag, lens_form, rail)` + 节点坐标 + viewBox；`certificate.json` 的 grade / `gates_passed` / 失败门集合；七个产物的整文件字节（`graph.json` / `graph.cld` / `geometry_report.json` / `loops_audit.json` / `layout.json` / `certificate.json` / `demo-2d.html`）。

### 16.2 汇总（程序现读，2026-11-30）

| 项 | 数 |
|---|---|
| 卡面口径语料（`benchmarks/corpus/classic` 20 + `examples` 4 + `tests/golden` 8） | **32 图** |
| 变化 | **3 图 / 3 条边**（2 张不同图：`classic-cld-growth-and-burden` 的两份拷贝 + `fishing-collapse`） |
| 反向变化（`line` → `arc`） | **0 条** |
| 节点移动 / viewBox 变化 | **0 图 / 0 图** |
| grade 变化 | **0 图**（全部 `best` → `best`） |
| `gates_passed` / 失败门集合变化 | **0 图 / 0 图** |
| 扩面复核（`benchmarks/corpus/longtail` 11 图 + `random-n10` i00–i07 + `demos/debt-spiral-en`） | 20 图**逐字节不变** |
| n30 / n50 | 按硬限不跑 |

### 16.3 逐图变化（3 条全部 `arc` → `line`）

| 图 | 变化边 | 前 → 后 | `loop_arcs.opposite_side_arcs` | `line_kind_counts` | grade / 门 |
|---|---|---|---|---|---|
| `benchmarks/corpus/classic/classic-cld-growth-and-burden.cld` | `sideeffect->crowding` | `arc`（npts 25，ctrl `642.7,216.6`，弧两端 101.9px / 鼓包 32.5px）→ `line`（npts 2） | 1 → 0 | `line 6 / arc 7` → `line 7 / arc 6` | `best` → `best`，15/15 → 15/15 |
| `examples/classic-cld-growth-and-burden.cld`（同一张图的另一份拷贝，也是 demo 源图） | `sideeffect->crowding` | 同上 | 1 → 0 | `line 6 / arc 7` → `line 7 / arc 6` | `best` → `best`，15/15 → 15/15 |
| `benchmarks/corpus/classic/fishing-collapse.cld` | `catch_amount->profit` | `arc`（npts 25，ctrl `200.2,335.5`，弧两端 293.5px / 鼓包 21.4px，同样向内鼓）→ `line`（npts 2） | 1 → 0 | `arc 7 / line 2` → `arc 6 / line 3` | `best` → `best`，13/13 → 13/13 |

### 16.4 交付面、冻结基线、消费方与口径备注

- **金标准 8 图**：`python tests/golden_gate.py` **8/8 ALL GREEN（baseline identical）**——`tests/golden/baseline.json` 未动、未重祝福；两腿 A/B 里这 8 图同样逐字节相同（两道关互相印证）。
- **同批交付面重渲**：`demos/classic-cld-2d.html`（h1 `line kinds arc 7 / line 6` → `line 7 / arc 6`）、`demos/classic-certificate.json`（`loop_arcs.arced` 4 不变、`loop_arcs.opposite_side_arcs` 1 → 0、`sideeffect->crowding` 的兜底条目由「反向弧」改为「直线」）；`demos/classic-loops-audit.json` 逐字节不变；`demos/debt-spiral-2d*.html` 与两张债务螺旋 gallery PNG 逐字节不变（未重渲，不是陈旧）。`docs/gallery/classic-cld-2d.png` 与 `certificate.png` 同源重拍并更新 `docs/gallery/manifest.json`（成对哈希），发布面门 `scripts/check_publishing_face.py` 7/7 绿。
- **截图配方自证**：用本卡配方拍**未改动页面**（基线腿渲染的 demo），与仓库已发布的 `classic-cld-2d.png` / `certificate.png` 逐像素差 **0.000%**（完全一致）；再拍改后页面，两张图的差异仅 0.156%（demo，bbox 落在图形区）与 0.009%（证书行），即内容级差异而非配方漂移。
- `tests/baselines/`（ortho-v1）：已退役，无基线可动。
- **byte-pinned 消费方**：整文件 pin 的消费方会在 `layout.json`（3 图）、`certificate.json`（3 图）、`demo-2d.html`（3 图）上看到差异（只与这一条边的线型和 `loop_arcs` 计数相关）；`graph.json` / `graph.cld` / `geometry_report.json` / `loops_audit.json` 逐字节不变，只消费这四类则零影响。
- **口径备注**：`docs/routing-gates.md` §8 的候选序（含 25 / 30 这两个数）已同步为「顺向弧 0 → 直线 30 → 反侧弧 35」并补排序理由；`docs/edge-placement-rules-v1.md` §20 已被 §21.8 列为删除项，本卡**未改**该文件，§21 判决表本体留给「回路成员一律画弧」整条废除的另卡决定。

## 17. 登记 #17：回路成员不再默认画弧（owner 2026-11-30 裁定「直线是对的」，§21.8 第 2 条生效）

### 17.1 来源、性质与两腿口径

- **来源**：2026-11-30 operator 当面裁定「推。直线是对的」——对线型口径的直接裁定，执行 `docs/edge-placement-rules-v1.md` §21.8 删除项第 2 条：回路成员一律画弧 + 质心在弦上的 0 分支作废，回路成员**默认交付直线**，只有「直连压框 / 交叉绕行 / 互指对透镜 / 回路和弦」四类读者能从图上验证出理由的场合才画弧。上一条登记（#16）只修了反侧弧的排序，本条把整条被废除的默认从评分层退成兜底。
- **变更本体**：`stdraw/routing.py` `_candidates_linearc` 候选序反转为「直线 0 罚 → 外弧 35 → 折线 40 → 内弧 55」（新常量 `ARC_LOOP_OPPOSITE_PENALTY` = 55）；`loop_arc_audit` 记账反转（直线 = 合规不计条目，被迫弧对最终坐标重评直线候选记实测原因，`rule` 文案更新，新增 `straight_delivered` 计数）；`stdraw/edgerules.py` 成员边不再 preset 弧（`style = line`，B 线保留金点弧 = §21.8 第 1 条不动，透镜不动）；`stdraw/metrics.py` 报告项 `loop_edges_arced`/`loop_arcs_note` 改为 `loop_lines_straight`/`loop_lines_note`；`stdraw/repair.py` 软目标清单同步。判决表显式化：`docs/edge-placement-rules-v1.md` §21.4 新增行 3.0（回路成员 ⇒ 直线），§3 规则 3 表 / §3 鼓出方向段 / §20 动机段（作废横幅，历史保留）/ §20 二维默认表 / 英文版 4 处旧表述全部清矛盾；H8 / 行 1.1 / 行 1.2 / §21.5 四处漂移按裁定口径改写。`stdraw/edgestyle.py` 未动（规格 + 单测，产品路径不调用）。
- **未动**：§21.8 删除项第 1 条（B 平衡线）与第 3 条（6px 绝对 sag 阈值）；轴上边 / 铁轨 / 退化弧三支判据；互指对透镜契约；`--linestyle` 请求回显；版本号（不 bump，0.11.0 级观感变更的收尾由 owner 另行决定）。
- **两腿**：基线腿 = 主干 `bee10f5ee3eb`（= `origin/main`，detached 工作树钉死）；改后腿 = 分支 `stdraw/loop-member-straight`（挂同一主干之上）。同机同解释器（Python 3.12 + ortools 9.15.6755），逐图 `python -m stdraw layout <cld> --outdir <leg>`，4 worker 并行、单图 240s 超时。
- **语料**：`benchmarks/corpus/classic` 20 + `examples` 4 + `tests/golden` 8 + `benchmarks/corpus/longtail` 12 = **44 图**（含同名拷贝 2 组，按文件计）。
- **比对面**：逐边 `route.kind` + 节点坐标 + viewBox + grade + `gates_passed` + 失败门集合 + `line_kind_counts` + `loop_arcs` 记账块。

### 17.2 汇总（程序现读）

| 项 | 数 |
|---|---|
| 语料 | 44 图 |
| 变化 | **19 图 / 64 条边**（60 条成员弧 `arc` → `line` + 4 条阶梯溢出，见 17.4） |
| 反向变化（`line` → `arc`） | **0 条** |
| 逐字节不变 | 25 图 |
| rc 问题（超时 / 崩溃 / 两腿不一致） | **0** |
| grade 变化 | **0 图**（19 图前后 grade 全部相同，含 `uncertified` 的 longtail 例图） |
| `gates_passed` / 失败门集合变化 | **0 图 / 0 图** |
| 节点 / viewBox 变化 | **1 图**（`examples/longtail-coupled-loops.cld`，见 17.4；其余 18 图 0 移动） |
| n30 / n50 | 按硬限不跑 |

### 17.3 逐图逐边变化（19 图 / 64 边，全部程序现读）

| 图 | 变化边（前 → 后） | `line_kind_counts` 前 → 后 | grade / 门 |
|---|---|---|---|
| `benchmarks/corpus/classic/arms-race.cld` | `our_arms->their_fear` arc → line；`our_fear->our_arms` arc → line；`their_arms->our_fear` arc → line；`their_fear->their_arms` arc → line | arc 4 → line 4 | best → best，13/13 → 13/13（同） |
| `benchmarks/corpus/classic/brand-flywheel.cld` | `ad_spend->ad_effect` arc → line；`awareness->sales` arc → line；`budget->ad_spend` arc → line；`sales->budget` arc → line；`sales->wom` arc → line；`wom->awareness` arc → line | arc 8 → line 6 / arc 2 | best → best，13/13 → 13/13（同） |
| `benchmarks/corpus/classic/burnout-attrition.cld` | `burnout->productivity` arc → line；`productivity->workload` arc → line | line 3 / arc 3 → line 5 / arc 1 | best → best，14/14 → 14/14（同） |
| `benchmarks/corpus/classic/classic-cld-growth-and-burden.cld` | `adopters->crowding` arc → line；`adopters->word` arc → line；`quickfix->sideeffect` arc → line；`word->rate` arc → line | line 7 / arc 6 → line 11 / arc 2 | best → best，15/15 → 15/15（同） |
| `benchmarks/corpus/classic/debt-spiral.cld` | `credit->rate` arc → line；`debt->credit` arc → line；`debt->interest` arc → line；`deficit->debt` arc → line；`interest->deficit` arc → line | arc 5 / line 1 → line 6 | best → best，13/13 → 13/13（同） |
| `benchmarks/corpus/classic/fishing-collapse.cld` | `fish_stock->price` arc → line；`fleet->catch_amount` arc → line；`price->profit` arc → line；`profit->fleet` arc → line | arc 6 / line 3 → line 7 / arc 2 | best → best，13/13 → 13/13（同） |
| `benchmarks/corpus/classic/induced-demand.cld` | `congestion->driving_cost` arc → line；`driving_cost->car_trips` arc → line；`expansion->road_capacity` arc → line；`road_capacity->congestion` arc → line | arc 6 / line 1 → line 5 / arc 2 | best → best，13/13 → 13/13（同） |
| `benchmarks/corpus/classic/limits-to-growth.cld` | `adopters->potential` vg → line；`potential->rate` arc → line | arc 3 / line 3 / vg 1 → line 5 / arc 2 | best → best，14/14 → 14/14（同） |
| `benchmarks/corpus/classic/soil-erosion.cld` | `abandonment->farming` arc → line；`erosion->abandonment` arc → line；`erosion->soil_quality` arc → line；`soil_quality->crop_yield` arc → line | arc 6 / line 2 → line 6 / arc 2 | best → best，13/13 → 13/13（同） |
| `benchmarks/corpus/classic/success-to-the-successful.cld` | `b_perf->a_alloc` arc → line | line 4 / arc 4 / poly 2 → line 5 / arc 3 / poly 2 | best → best，13/13 → 13/13（同） |
| `benchmarks/corpus/classic/urban-migration.cld` | `congestion->amenity` arc → line；`housing_cost->amenity` arc → line；`population->congestion` arc → line；`population->housing_cost` arc → line | arc 5 / line 3 → line 7 / arc 1 | best → best，14/14 → 14/14（同） |
| `examples/classic-cld-growth-and-burden.cld` | `adopters->crowding` arc → line；`adopters->word` arc → line；`quickfix->sideeffect` arc → line；`word->rate` arc → line | line 7 / arc 6 → line 11 / arc 2 | best → best，15/15 → 15/15（同） |
| `examples/limits-to-growth.cld` | `adopters->potential` vg → line；`potential->rate` arc → line | arc 3 / line 3 / vg 1 → line 5 / arc 2 | best → best，14/14 → 14/14（同） |
| `examples/longtail-coupled-loops.cld` | `a1->a2` arc → line；`a3->a4` vg → line；`a4->a1` arc → line；`p2->a4` poly → vg | line 7 / vg 4 / poly 3 / arc 2 → line 10 / vg 4 / poly 2 | uncertified → uncertified，10/11 → 10/11（节点/viewBox 移动（17.4）） |
| `tests/golden/escalation.cld` | `a_activity->b_threat` arc → line；`a_threat->a_activity` arc → line；`b_activity->a_threat` arc → line；`b_threat->b_activity` arc → line | arc 4 → line 4 | best → best，13/13 → 13/13（同） |
| `tests/golden/fixes-that-fail.cld` | `consequence->problem` arc → line；`fix->consequence` arc → line | arc 4 → arc 2 / line 2 | best → best，13/13 → 13/13（同） |
| `tests/golden/limits-to-growth.cld` | `limit->action` arc → line；`state->limit` arc → line | arc 4 → arc 2 / line 2 | best → best，13/13 → 13/13（同） |
| `tests/golden/shifting-the-burden.cld` | `side_effect->fundamental` arc → line；`symptomatic->side_effect` arc → line | arc 6 → arc 4 / line 2 | best → best，13/13 → 13/13（同） |
| `tests/golden/tragedy-of-the-commons.cld` | `resource->gain` arc → line；`total->gain` arc → line；`total->resource` arc → line；`usage->total` arc → line | arc 6 → line 4 / arc 2 | best → best，13/13 → 13/13（同） |

改后腿 `loop_arcs` 记账（19 图中带成员线的图，程序现读）：

| 图 | `straight_delivered`/`preferred` | `arced`（被迫） | `templated` |
|---|---|---|---|
| `benchmarks/corpus/classic/arms-race.cld` | 4/4 | 0 | 0 |
| `benchmarks/corpus/classic/brand-flywheel.cld` | 6/6 | 0 | 0 |
| `benchmarks/corpus/classic/burnout-attrition.cld` | 5/6 | 0 | 1 |
| `benchmarks/corpus/classic/classic-cld-growth-and-burden.cld` | 9/9 | 0 | 0 |
| `benchmarks/corpus/classic/debt-spiral.cld` | 6/6 | 0 | 0 |
| `benchmarks/corpus/classic/fishing-collapse.cld` | 5/5 | 0 | 0 |
| `benchmarks/corpus/classic/induced-demand.cld` | 5/5 | 0 | 0 |
| `benchmarks/corpus/classic/limits-to-growth.cld` | 5/7 | 1 | 1 |
| `benchmarks/corpus/classic/soil-erosion.cld` | 6/6 | 0 | 0 |
| `benchmarks/corpus/classic/success-to-the-successful.cld` | 1/2 | 0 | 0 |
| `benchmarks/corpus/classic/urban-migration.cld` | 7/8 | 0 | 1 |
| `examples/classic-cld-growth-and-burden.cld` | 9/9 | 0 | 0 |
| `examples/limits-to-growth.cld` | 5/7 | 1 | 1 |
| `examples/longtail-coupled-loops.cld` | 8/10 | 0 | 0 |
| `tests/golden/escalation.cld` | 4/4 | 0 | 0 |
| `tests/golden/fixes-that-fail.cld` | 2/2 | 0 | 0 |
| `tests/golden/limits-to-growth.cld` | 2/2 | 0 | 0 |
| `tests/golden/shifting-the-burden.cld` | 2/2 | 0 | 0 |
| `tests/golden/tragedy-of-the-commons.cld` | 4/4 | 0 | 0 |

### 17.4 四条阶梯溢出（非本卡目标行为，逐条交代）

| 图 | 边 | 前 → 后 | 改前为什么不是直线 / 改后为什么赢（对最终坐标重评候选族） | 读者视角 |
|---|---|---|---|---|
| `benchmarks/corpus/classic/limits-to-growth.cld` | `adopters->potential` | `vg` → `line` | 改前直线干净但要背被废除默认的直线罚 30（复评 31.16 分），决策时被评分逼进 vg 绕行；改后直线 0 罚（1.16 分）直接赢，成员线线型变化让出的走廊让决策时直线即可行 | vg 直角绕行消失，改直线，**变好** |
| `examples/limits-to-growth.cld` | `adopters->potential` | `vg` → `line` | 同上（同一张图的另一份拷贝） | 同上 |
| `examples/longtail-coupled-loops.cld` | `a3->a4` | `vg` → `line` | 改前直线 31.19 分（含罚 30）、决策时走 vg；改后直线 1.19 分胜出 | 绕行消失，**变好** |
| `examples/longtail-coupled-loops.cld` | `p2->a4` | `poly` → `vg` | 改前折线交叉 2 条已布线（复评 133.46 分）；改后 vg 通道只交叉 1 条（165.19 分），该边交叉 2 → 1 | 交叉减少，**变好**（全图 visual_crossings 4 → 3） |

**渲染对比（`examples/longtail-coupled-loops.cld`，两腿各渲一张 PNG 目检）**：改前`line 7 / vg 4 / poly 3 / arc 2`，改后 `line 10 / vg 4 / poly 2`——直角折线少一条、可见交叉少一处、更多直线弦，loopA / loopB 两条链读起来更干净；**结论：读者视角变好，不触发「明显变差即停手」**。该图是唯一节点 / viewBox 移动的图（viewBox 1080×640 → 1104×648；引擎因线型偏好变化选了不同布局候选），grade / 失败门集合前后相同（本就 `uncertified`：`visual_crossings_zero` + `loop_labels_clear`）。

### 17.5 直线不干净而保留的弧（逐条原因，程序现读改后腿记账）

- **被迫弧 1 类（真兜底）**：`limits-to-growth`（classic 与 examples 两份拷贝）的 `adopters->word`——直线候选对最终坐标复评「压 2 框 + 净距亏 13.0px」，外弧兜底，证书记 `forced` 实测原因。
- **模板合同弧 12 条（14 文件次）**：`bullwhip` 2、`burnout-attrition` 1、`fixes-that-fail`（classic）2、`learning-flywheel` 1、`limits-to-growth` `rate->adopters`（2 份拷贝）、`renewable-resource` 1、`tragedy-of-the-commons` 2、`urban-migration` 1、`growth-and-underinvestment`（golden）1——全部 `arc (mode template)`，模板几何不走候选评分（规则 v1 §14 豁免），记账标 `not scored`。
- **互指对透镜**：全部原样保留（`line_kind_counts` 里剩下的 `arc` 即透镜双弧；改动未触碰 lens 契约）。
- 未出现「为了变直线而放宽硬门」：压框 / 交叉 / 净距 / 锚角判据零改动，新增的只有评分层的兜底排序。

### 17.6 金标准重录（本卡授权范围内）

- **重录前存档**：基线腿主干 `bee10f5ee3eb`（= `origin/main`）。
- **只读门首跑**：**7/8 图漂移**（`eroding-goals` / `escalation` / `fixes-that-fail` / `growth-and-underinvestment` / `limits-to-growth` / `shifting-the-burden` / `tragedy-of-the-commons`，各 2 行：`sha256.certificate` + `sha256.layout`；`success-to-the-successful` 无回路、逐字节不变）。其中 `eroding-goals` 与 `growth-and-underinvestment` 边形态未变、仅锚位 / 路由几何与证书记账变化——漂移图数与派卡前的预估（6/8）差 1，以本条实测为准。
- **grade / 门集合 / 交叉零变化**：8 图逐图核对 `grade`（全部 best）/ `gates_passed`（13/13、14/14、15/15）/`crossings` / `visual_crossings` / `box_press_1px` / `geometry_fail` 前后**逐项相同，MISMATCH = 0**——满足「任何 grade 或门集合变化即停手」的前置条件。
- **重录**：`python tests/golden_gate.py --update-baseline`，14 行 sha 变更（7 图 × certificate+layout），`timing_ref` 与逐图 `seconds` 连带刷新（工具既有行为，如实披露，未手改 JSON）。
- **重录后**：`python tests/golden_gate.py` **8/8 ALL GREEN（baseline identical）**。
- **漂移 sha 明细（14 行，程序摘自重录输出）**：

  - `eroding-goals: sha256.certificate 1908facd3eaa -> 74240ff93f51`
  - `eroding-goals: sha256.layout 0d36b9e16fbe -> ed955d94a786`
  - `escalation: sha256.certificate ba02516d91e7 -> 9d0c6856ad38`
  - `escalation: sha256.layout 4329ec6f0de0 -> 3b9feac0c645`
  - `fixes-that-fail: sha256.certificate 5b5af8be7483 -> 345bcd202a31`
  - `fixes-that-fail: sha256.layout 645fc48fdbe3 -> a95dee51d96f`
  - `growth-and-underinvestment: sha256.certificate a26b71257a1e -> 08bc324c227b`
  - `growth-and-underinvestment: sha256.layout c95b7ccd9304 -> aa2365d90824`
  - `limits-to-growth: sha256.certificate f2b3e2fa9169 -> 456a5c47e026`
  - `limits-to-growth: sha256.layout 3553a2f257d1 -> 2c580c4504f3`
  - `shifting-the-burden: sha256.certificate ac9832525327 -> 7ccd4ccd89a4`
  - `shifting-the-burden: sha256.layout f7c665a9dfb9 -> 61c89daa423d`
  - `tragedy-of-the-commons: sha256.certificate 13d1e94c220b -> 9c8a850f4810`
  - `tragedy-of-the-commons: sha256.layout 200f2861f38f -> d90609cf9061`

### 17.7 交付面

- **重渲**：`demos/classic-cld-2d.html` + `demos/classic-certificate.json` + `demos/classic-loops-audit.json`（源 `examples/classic-cld-growth-and-burden.cld --name classic-cld`）、`demos/debt-spiral-2d.html`（corpus classic 源，5 条成员弧变直线）、`demos/debt-spiral-2d-en.html`——三页全部与现行引擎重渲逐字节一致。
- **重拍**：`docs/gallery/` 四张 PNG（classic-cld-2d / debt-spiral-2d / debt-spiral-2d-en / certificate）同源重拍，`docs/gallery/manifest.json` 成对哈希重钉。
- **发布面门**：`scripts/check_publishing_face.py` **7/7 OK**（3 demo pin + 4 gallery pin）；负控（翻转 `classic-cld-2d.png` 一个字节）红 1 项 FAIL，还原后复绿。
- **金标准**：见 17.6。

### 17.8 口径统一判据与剩余项

- **判据（程序核过）**：中英双份 `edge-placement-rules-v1*.md` 里「回路成员 / loop member」每一处，要么落在 §21.4 表作为**直线**行（行 3.0 / §20 二维表 / §3 规则 3 表），要么带作废标注指向 §21.4（§20 动机段作废横幅、英文版规则 3 段历史标注）——不存在一处「回路成员 ⇒ 弧」而没有作废标记的表述。「回路和弦 / loop chord」每一处仍指向**弧**（行 3.1 / 二维表 / §3 鼓出方向段 / 英文版行 3.0 段），未被本卡顺手改成直线。
- **J2 溢出机制**：轴上互指对「黄金点间距不足 → 溢出到相邻边（Y5）」**未实现**（现状回滚保留原状），登记为 G8 剩余项，由主 session 另拆小卡；本卡未为实现改表。
- **A4 待 owner 补理由**：v4 判决表行 3「轴上允许折线却禁弧」缺读者可验证的几何理由——本卡不自行降级为报告项，留 owner 补。
- **A2 真空格未触发**：行 1 列②「直连可行 + 透镜弧 sag<6px」的空格在本卡语料上未成为交付路径（互指对透镜按既有契约闭合），未需 owner 拍板。
- **byte-pinned 消费方**：8777 STDRAW_PIN 类整文件 pin 的消费方会在 19 图的 `layout.json` / `certificate.json` / `demo-2d.html` 及 5 图 `loops_audit.json` 上看到差异（线型 + 记账块 + 证书报告项改名）；`graph.json` / `graph.cld` / `geometry_report.json` 字节不变的图占多数但含 `loop_arcs` 键的图 `layout.json` 会变——消费方升级时按本条逐类核对，不做静默假设。
## 18. 登记 #18：§21 conformance 基线——交付形态 vs `edgestyle.decide()` 判决一致率（B 否决层决策输入，2026-12-02）

### 18.1 来源、性质与口径

- **来源**：交接单待办 2（`<user-home>/Documents/hermes-reports/stdraw/handoff-2026-11-30.md`）——owner 定「生成器归生成器，路由表归路由表」，B = 表禁止的形态在出口被否决；本登记先测基线，是 owner 拍板 B 做不做的决策输入。
- **性质**：**纯测量登记**——不改引擎行为（`stdraw/routing.py` / `stdraw/edgestyle.py` / `stdraw/gates.py` 一字未动），只新增测量脚本 `scripts/conformance_baseline.py` + 本登记；不 bump 版本、不碰 `tests/golden/baseline.json`、不重渲 demos/gallery。渲染产物落 `--outdir`（仓外），仓内零产物字节变化。
- **语料（14 图，全部 rc=0，无分母剔除）**：金标准 8（GaU 带 `--pitch 96`，与 golden_gate 同配方）+ WorkBuddy 4（`benchmarks/corpus/classic/` 的 limits-to-growth / bullwhip / fixes-that-fail / shifting-the-burden——名单唯一权威出处 = `docs/edge-placement-rules-v1.md` §20.1 与登记 #13/#14）+ 同一验收批次 6 legend fixture 中补齐 2（zh-dense = `benchmarks/corpus/classic/classic-cld-growth-and-burden.cld`、en-dense = `examples/hdd-supply-chain.cld`；排除与金标准重叠的 zh-gau96 / en-golden，出处 = 验收方 `probe_visual.py` FIXTURES）。
- **测量口径**（全写进脚本 docstring 与输出 JSON `caliber` 块，已对齐 probe_table2 口径）：
  - **一致** = 交付形态规范映射 == `Decision.style`：`line→line`；弧且非轴互指对→`lens`；`rail`/`lens_form=offset-pair`→`rail`；`vg/poly/lane/detour`→`poly`；其余弧→`arc`。**lens vs arc、rail vs line 不算一致**（§21 不同行）。
  - **axis**：只认 `routing.AXIS_ENGINES` 引擎 + 最多节点 x 列 + 端点 ±0.5px；**mutual** = a<->b 双向；**loop_member/loop_chord** 从 graph.json 声明回路推；**dense_hub** = `routing.DENSE_MIN_DEG` 拓扑判据。
  - **可行性（引擎仪器）**：`gates.edge_gate_check(STRAIGHTEN)` 对交付态 `GateBaseline`（= `straighten_degenerate_arcs` 分支 1 同一验收判据）；弧候选 = `adaptive_arc_k`+`ARC_KS` 阶梯 ∪ **交付弧本身**；poly = `Router._candidates` 非 line/arc 池；rail = `edgestyle.rail_paths` 双偏移线；带/长预算 = `edgestyle.sag_ok`/`length_ok`，鼓包用 `gates.arc_bulge`。
  - **Y8 读法**：不一致边判 Y8-only 当且仅当 yield 恰为 `[honest-fallback]`；空 yield（表行无让步被交付推翻）或任何其他码 = 非 Y8 背离边，单列。
- **可复算**：`<repo>/.venv/Scripts/python.exe scripts/conformance_baseline.py --outdir <任意目录>`（实测约 4 分钟，14 图全渲染 + 逐边判决比对）；产物 `conformance_baseline.json` / `.md`存档于本卡任务附件。

### 18.2 汇总（程序现读，2026-12-02，引擎 = main `5b984e5`）

| 项 | 数 |
|---|---|
| 语料 / 渲染 | 14 图，rc=0 全交付，无剔除 |
| 总边数 | 93 |
| 一致 | **87** |
| 一致率 | **93.55%**（门 ≥99% 未达） |
| 不一致边 yield 分布 | **clean（空）6 条**；`honest-fallback`（Y8）**0 条**；其他码 0 条 |
| 非 Y8 背离边 | **6/6 全部**（逐条见 18.4，交付证据进任务附件 JSON） |

### 18.3 逐图一致率（程序现读）

| 图 | 引擎 | grade | 边 | 一致 | 一致率 |
|---|---|---|---|---|---|
| golden eroding-goals | bowtie-construct | best | 6 | 6 | 100% |
| golden escalation | ring-construct | best | 4 | 4 | 100% |
| golden fixes-that-fail | ring-construct | best | 4 | 4 | 100% |
| golden growth-and-underinvestment（pitch 96） | column-construct | best | 8 | 8 | 100% |
| golden limits-to-growth | ring-construct | best | 4 | 4 | 100% |
| golden shifting-the-burden | ring-construct | best | 6 | 6 | 100% |
| golden success-to-the-successful | lens-construct | best | 5 | 5 | 100% |
| golden tragedy-of-the-commons | ring-construct | best | 6 | 5 | 83.3% |
| workbuddy limits-to-growth | column-construct | best | 7 | 7 | 100% |
| workbuddy bullwhip | column-construct | best | 6 | 6 | 100% |
| workbuddy fixes-that-fail | sym-construct | best | 5 | 3 | 60.0% |
| workbuddy shifting-the-burden | bowtie-construct | best | 8 | 6 | 75.0% |
| probe classic-cld-growth-and-burden | spine-construct | best | 13 | 12 | 92.3% |
| probe hdd-supply-chain | comb-construct | best | 11 | 11 | 100% |

### 18.4 六条背离边逐条（含交付侧实测）

| 图 | 边 | 交付 | 判决（yield） | 交付实测 | 族 |
|---|---|---|---|---|---|
| golden tragedy-of-the-commons | `total->gain` | `line` | `arc`（§3.1 回路和弦，空） | press 0 / 净距 127.0 / 角 90° / 交叉 0——干净直线 | F1 和弦 |
| workbuddy fixes-that-fail | `fix->relief` | `arc` | `line`（§F default，空） | 弧鼓包 7.78px（14.9%）可读；**终态弦 gate-clean**（press 0 / 净距 43.7 / 角 29.2） | F2 成员弧残留 |
| workbuddy fixes-that-fail | `fix->consequence` | `arc` | `line`（§F default，空） | 同上（镜像边） | F2 |
| workbuddy shifting-the-burden | `symptom_fix->problem` | `line` | `lens`（§1.1 互指对，空） | 平行直线对 msep 8.41px（< `LENS_PAIR_MIN_SEP` 12）；透镜弧候选实测可行（sag 14.34px 过带） | F3 互指对直线化 |
| workbuddy shifting-the-burden | `problem->fundamental` | `line` | `lens`（§1.1，空） | 同上（对偶边） | F3 |
| probe classic-cld-growth-and-burden | `quickfix->crowding` | `line` | `lens`（§1.1，空） | 平行直线对 msep 15.54px；经 `mutual_straight_reroute` 通道交付（其 docstring 本例即量测样本） | F3 |

**量器修正记录（诚实记账）**：首轮弧可行性只测 `ARC_KS` 阶梯，漏掉引擎 preset/金点弧曲率（实测交付弧鼓包 49%–131%，阶梯上限 ~37%），把 workbuddy limits-to-growth 2 条 + bullwhip 1 条误报为「判决 poly vs 交付 arc」背离（首轮总体 84/93 = 90.32%）；把**交付弧本身**并入候选集后 3 条转一致（弧可行性 = 真），终值 87/93。该修正只影响量器、不动引擎。

### 18.5 若要达到 ≥99%，需要动哪里（owner 拍板 B 的直接输入）

93 边 ≥99% ⇒ ≥92 一致 ⇒ 至少修 4/6 条。三族分解：

1. **F3 互指对透镜化（3 条）——路由出口可修**：引擎已有 F1 透镜双弧候选与 `mutual_straight_reroute` 通道；B 做成出口否决时，把「直线可胜的互指对」按 §1.1 重布为透镜（或表侧给 §1.1 加「平行直线例外」行——是表改动不是路由改动，须 owner 裁）。注意其中 1 条交付 msep 8.41px 已低于 `LENS_PAIR_MIN_SEP` 12。
2. **F2 成员弧残留（2 条）——路由出口可修**：两条弧在**终态**弦 gate-clean（管道中段不净），出口相位再跑一次 straighten 类 pass 即转直；与 #17「成员直线」方向一致。
3. **F1 回路和弦（1 条）——表侧先裁**：§3.1 仍规定和弦画弧（#17.8 明确保留），但交付政策已全面走直线（#17 方向）。B 若按表否决，会把 tragedy 一条 90° 干净直线改成弧——与 owner #17 裁定方向相反；**建议 owner 先裁 §3.1 行去留，再决定 B 是否覆盖该族**。

量化：F3+F2 = 5 条 → 92/93 = 98.92%（仍差 1 条）；F1+F2+F3 = 100%；若 F1 走表侧废除 → 路由只修两族即 93/93。**结论：B 做成「出口改交付」要在路由上同时动两处（互指对透镜化 + 终态直线化复检），外加一处表侧先裁（§3.1 和弦行）；单修一族到不了 99%。**

### 18.6 边界与不解决项

- `decide()` / `apply_consistency()` 在产品代码里仍是 0 调用方（本登记未改变该事实）；B 是否把判决层接入出口 = owner 另卡。
- 量器可行性候选集 ≠ 生产评分全集（无 preset 弧枚举、无 cost 排序、无 I1/I2 一致性相位）——量的是「可行性 + 表判决」，非复刻生产选择过程；这正是 6 条背离存在的结构性原因，也是 B 的动机本身。
- `template_style` / `user_style` 本语料恒 None（模板 wrapper 丢弃线型几何，#13.4 注 1；夹具无用户线型）；`group_key` / `mirror_key` / `reference_chord` 未构造（`decide()` 不消费，属 `apply_consistency` 输入）。
- n30 / n50 不跑（硬限）；金标准基线未碰。

## 19. 登记 #19：§21.4 行 3.0 英文伴本补行（双语不同步）+ F2 成员弧终态直线复检（路由出口相位，2026-12-02）

### 19.1 来源、性质与变更本体

- **来源**：#18 验收时两处收口——①英文判决表 `docs/edge-placement-rules-v1.en.md` §21.4 缺行 3.0（中文正本有、英文伴本无；正文 prose 引用「row 3.0」在表内查不到，英文读者按表查会落到 F）；②#18.4 F2 两条成员弧（`fixes-that-fail` 的 `fix->relief` / `fix->consequence`）在终态弦 gate-clean（press 0 / 净距 43.7 / 出框角 29.2° / 交叉 0）时仍交付弧——弧是管道中段/放置模板选出的，路由定稿后没有再跑直线复检，与 owner 2026-11-30 裁定「回路成员不再默认画弧」冲突。
- **变更本体**：
  1. 英文伴本 §21.4 表补行 **3.0**（措辞逐条对应中文：回路成员 = 直线默认，硬门兜底外弧→折线→改布局→Y8）；同批补齐同一缺陷类的另外两处双语不同步：缺行 **3.2**（回路内弧向一致，中文镜像、不加条件）与首行标号 `P0`→`0.1`（对齐中文行号）。补行后中英两表行号序列逐行相等（17 = 17：0.1, 1.1–1.6, I1–I3, 3.0, 3.1, 3.2, 3.3, 3.4, F, T）。§1.1 / §3.1 两行一字未动（等 owner 裁定）。
  2. `stdraw/routing.py` `straighten_degenerate_arcs` 新增 `loop_members` 参数：行 3.0 成员（声明回路相邻边；非互指对、非轴上）在**路由出口相位**对终态弦再跑一次 branch-1 硬门复检（复用同一 `gates.edge_gate_check(STRAIGHTEN)` 判据，零新几何、零门放宽）；净则转直线，记账 `straightened_from="loop-member-recheck"` + `straightened_sag`；弦不净则交付弧原样保留（无 raise、无 blocked 条目——`loop_arc_audit` 本就对被迫弧实测直线缺陷）。构造放置引擎的模板弧**在位**（与既有退化弧分支同口径）。`loop_arc_audit` 对 recheck 转直的条目按原因记「loop-member terminal recheck (sag=…px; the terminal chord is gate-clean…)」，不再误标 degenerate-arc 口径。`stdraw/layout_auto.py` 出口相位以 `router.arc_pref`（互指对天然排除）+ `axis_column`（轴上边归 §1.3）圈定复检范围。
- **未动**：`stdraw/edgestyle.py`（规格层，产品路径仍 0 调用方）、§1.1 透镜与 §3.1 和弦两行规格、评分层候选序、全部硬门阈值、版本号、`AGENTS.md`。

### 19.2 全库 A/B（44 图两腿，程序现读）

- **口径**：#17 同款——基线腿 = 改前主干，改后腿 = 本分支；逐图 `python -m stdraw layout <cld> --outdir <腿>`（同机同解释器，4 worker 并行、单图 240s 超时）；比对逐边 `route.kind` / anchors / `straightened_from`、节点坐标、viewBox、grade、`gates_passed`、crossings、visual_crossings、box_press_1px、`line_kind_counts`、`loop_arcs` 记账块。语料 = `benchmarks/corpus/classic` 20 + `examples` 4 + `tests/golden` 8 + `benchmarks/corpus/longtail` 12 = 44 图。
- **汇总**：变化 **2 图 / 3 条边**（下表）；**反向变化（line→arc）0 条**；其余 42 图逐字节同字段（节点 / viewBox / grade / 门集合 / 交叉 / 压框全零变化）；rc 问题 0（两腿各 44/44 ok）。

### 19.3 逐图逐边变化（2 图 / 3 边，全部 `arc → line`）

| 图 | 边 | 前 → 后 | 出框角 / 记账 | 图级字段 |
|---|---|---|---|---|
| `benchmarks/corpus/classic/fixes-that-fail.cld` | `fix->relief` | `arc`（鼓包 7.78px / 14.9%）→ `line` | 终态弦 gate-clean（press 0 / 净距 43.7 / 角 29.2° / 交叉 0），`straightened_from=loop-member-recheck` | `line_kind_counts` line 3 / arc 2 → line 5；grade best / 13/13 不变 |
| `benchmarks/corpus/classic/fixes-that-fail.cld` | `fix->consequence` | `arc`（镜像边）→ `line` | 同上 | 同上 |
| `benchmarks/corpus/classic/learning-flywheel.cld` | `skill->challenge` | `arc`（鼓包 6.77px）→ `line` | 终态弦 gate-clean，同口径记账 | `line_kind_counts` line 4 / arc 1 → line 5；grade best / 13/13 不变 |

- `learning-flywheel` 的 `skill->challenge` 是 A/B 发现的**同类第三条**（不在 #18 语料内，#18 未测该图）：同一缺陷族（终态弦净而保留弧），由同一出口复检一并修复，逐字段可追溯如上。
- 改后腿 `loop_arcs` 记账：`fixes-that-fail` `straight_delivered 5 / templated 0 / arced 0`（改前 3/2/0）；`learning-flywheel` `straight_delivered 5 / templated 0 / arced 0`（改前 4/0/1）。fallbacks 信息条目按原因记 `loop-member terminal recheck (sag=7.78px/6.77px; the terminal chord is gate-clean, so the straight chord is delivered)`，退化弧条目口径不变。

### 19.4 conformance 复测（#18 量器原样复跑）

| 项 | #18（改前） | 本登记（改后） |
|---|---|---|
| 一致 | 87/93 = 93.55% | **89/93 = 95.70%** |
| F2 成员弧残留 | 2 条 | **0 条**（本卡修复） |
| 余下背离 | 6 条 | 4 条：F1 回路和弦 1（golden tragedy `total->gain`，§3.1 等 owner 裁）+ F3 互指对直线化 3（§1.1 等 owner 裁 / F3a 出本卡范围） |

`workbuddy__fixes-that-fail` 单图：3/5（60%）→ **5/5（100%）**。

### 19.5 金标准 / 交付面 / 门

- **金标准**：`tests/golden` 8 图在两腿 A/B 中逐字段零变化（不在 19.3 变化清单内），基线无需重录；`tests/golden_gate.py` 只读跑 8/8 ALL GREEN（结果见本卡验收报告）。
- **交付面**：demo 源图（`classic-cld-growth-and-burden` 两份拷贝、`debt-spiral`）不在变化清单内，demos / gallery 字节不变，发布面 pin 无需重钉。
- **门**：internal-leaks clean（1587 文件）、language policy OK、docs-consistency OK、publishing-face 7/7（负控见验收报告）。
- **既有措辞遗留（未修，非本卡引入）**：`metrics.loop_lines_note` 把 `loop_arcs.fallbacks` 里已转直的信息条目数进「other non-straight delivery(ies）」（#17 引入的计数文案），读数偏大；只影响报告文案、不影响任何门与交付字节，留 owner 另裁。

### 19.6 边界与不解决项

- §1.1（F3b 窄缝互指对）与 §3.1（F1 和弦弧/直线）两处规格**一字未动**，仍等 owner 裁定；余下 4 条 conformance 背离全部落在这两族，本卡不追。
- F3a（跨边界互指对补透镜候选）不做：`mutual_straight_reroute` 通道既有，扩候选池影响面未评估。
- 复检只对 `arc` 形态的成员边生效；折线 / vg / lane 兜底形态不在行 3.0 的「直线默认」语义内，不动。
- n30 / n50 不跑（硬限）。

## 20. 登记 #20：§21.4 两处 owner 裁定落表——回路和弦改直线 + 互指对平行直线为合格形态（conformance 89/93 → 93/93，交付零变化，2026-12-02 裁定 / 本卡落地）

### 20.1 裁定原文与实测依据

- **owner 2026-12-02 当面裁定（附例图）**：「第一套选直线。第二套平行直线是合格的。」对应 §21.4 行 3.1（回路和弦）与行 1.1（互指对）两处。与 #17（回路成员直线默认）同方向：**弧只在有读者能看见的理由时才用，不够就直**。
- **裁定一（和弦 → 直线）实测**：`golden tragedy-of-the-commons` 的 `total->gain`（弦长 210px）同布局仅改该边线型渲染对比——直线 sag 0；弧 sag **18.20px** = 弦长的 **8.7%**。两条都过硬门，owner 仍选直线。**8.7% < 10%**：即使按旧规则画弧也过不了旧的 10% 带宽——「`sag/chord ≥ 10%` 带宽从来不是真门」的又一直接证据；带宽本体处置（G1）另卡，本登记只在行 3.1 内随弧一并作废该支，§3.3 行不动。
- **裁定二（互指对平行直线合格）实测**：窄缝组（workbuddy shifting-the-burden，两框朝向面间距 8.41px）强行画弧每条只能鼓 **2.97 / 3.01px**，低于引擎可读下限 `MIN_READ_SAG` = 6px——几何上给不出合规透镜；`probe classic-cld-growth-and-burden` 的 `quickfix->crowding`（间距 15.54px，经 `mutual_straight_reroute` 从 298px 交叉折线救回直线）强行画弧实测也只有 **3.00 / 3.01px**。
- **候选虚高实例（`arc_ok` 量器必须改的证据）**：conformance 旧量器对 `quickfix->crowding` 报弧候选 sag **14.34px「可行」**（`ARC_KS` 阶梯理想值），交付可达仅 3.00–3.01px，**虚高 4.7 倍**。互指对的弧可行性自此只允许用交付可达几何测（交付弧本身 ∪ `Router.mutual_lens_construct` 构造产物），禁用理想阶梯。
- **名义透镜存量**：全库 14 图 25 条交付弧中 **10 条 sag < 6px**（引擎自己的可读下限），全部落 `straighten_degenerate_arcs` docstring 明写「Mutual pairs are exempt」的豁免面——「弧只在有理由时用」在互指对上从未执行。10 条清单：golden growth-and-underinvestment `efforts->performance`/反向（0.50px）；probe classic-cld `crowding->fundamental`/反向（0.55 / 0.57px）；golden tragedy-of-the-commons `gain->usage`/反向（3.00px）；golden shifting-the-burden `problem->symptomatic`/反向（3.00px）、`problem->fundamental`/反向（3.01px）。

### 20.2 变更本体（改「表 + 判决 + 归类 + 门地板」，不改交付）

1. **`stdraw/edgestyle.py` `decide()`**（规格层，交付 0 调用方，故零漂移）：
   - 行 3.1：`loop_chord and straight_ok → LINE`（note `loop chord straight`）；直线过不了硬门时由行 1.4 被迫梯（弧→折线→兜底）接管，弧分支不再常驻 3.1。
   - 行 1.1：`arc_ok → LENS` 不变（**透镜可行仍判透镜**，防止把可行透镜误降直线）；`arc_ok=False and rail_ok → RAIL`，记 `lens-offset-pair`，无 `honest-fallback`（合格形态、非降级、不记 Y8）；rail 判据机械化为「无可达 6px 的交付弧」。
   - `_ok(RAIL)` 前置从「轴上互指对」放宽为「互指对且 rail_ok」（承载 1.1 兜底；1.2 语义不变）。
2. **`scripts/conformance_baseline.py` 判定 + 归类同阈值**：互指弧 `arc_ok` 用交付可达几何（交付弧 ∪ mutual_lens_construct 构造）测，阈 `MIN_ABS_SAG` = 6px（= `routing.MIN_READ_SAG`，单一来源）；归类同步——off-axis 互指的交付弧 `sag ≥ 6px` 才算 `lens`，`< 6px` 与交付直线一律归 `rail`（合格形态）。判定与归类同一阈值、同一量器（`gates.arc_bulge`），消除「判定说 rail、归类说 lens」的错配面。
3. **CI 地板**：`tests/ci_checks.py` 相位 N 的 conformance 判据 `--min-match` 89 → **93**（达到多少钉多少，不留余量），门注释同步改写（89 时代的「4 条残差属 owner 待裁两族」已不存在）。
4. **文档**：`docs/edge-placement-rules-v1.md` 行 3.1 改直线默认（黄金点锚位随弧退役，改中点；10% 带宽支作废并记 G1）、行 1.1 补兜底句（机械判据，无「视情况而定」）、弧线鼓出方向段与二维默认表的「互指对禁退化」「回路和弦大弧」旧口径清除、`lens-offset-pair` 让位码释义扩为「1.2 + 1.1 兜底」；英文伴本 prose 与行 1.1/3.1 逐条镜像。中英 §21.4 行号序列程序比对 **17 = 17**（0.1, 1.1–1.6, I1–I3, 3.0, 3.1, 3.2, 3.3, 3.4, F, T）。
5. **测试**：`tests/test_edgestyle_table.py` 行 3.1 改钉直线 + 新增「和弦直线不可行退被迫弧」「互指无可读透镜退合格 rail（无 Y8）」「互指无透镜无 rail 落被迫梯」三例，29/29 绿。

### 20.3 汇总（程序现读，本卡分支树，基线 main `cd33190`）

| 项 | 改前 | 改后 |
|---|---|---|
| conformance（14 图 93 边） | **89/93 = 95.70%**（#18/#19 量器） | **93/93 = 100.00%**（新量器，逐图 100%） |
| 非 Y8 背离边 | 4 条（F1 和弦 1 + F3 互指 3） | **0** |
| 金标准 baseline | 8/8 identical | **8/8 identical（逐行原文 `baseline identical`，ALL GREEN；未跑 `--update-baseline`）** |
| demos / gallery / PNG | —— | **零重渲、零字节变化**（本卡不改路由 / 锚位 / `straighten_degenerate_arcs` 作用范围；金标准逐字节 identical 即零几何变化的门证据） |
| 中英 §21.4 | 17 = 17 | **17 = 17** |

### 20.4 quickfix->crowding 单列（候选虚高实证，非「未达标」）

该边在 #18 被列为 F3 残差、在旧量器下「弧候选 14.34px 合规、交付却走 `mutual_straight_reroute` 直线」。新量器下：交付可达弧实测 **3.00 / 3.01px < 6px** → 归 `rail`，与交付平行直线一致。它是「`arc_ok` 必须用交付可达弧测」的直接实证——候选阶梯的理想值在互指对上系统性虚高（本例 4.7 倍）。表侧已按裁定二覆盖（兜底合格），owner 无需再裁。

### 20.5 边界与不解决项

- `decide()` / `apply_consistency()` 仍是 0 交付调用方（本登记未改变该事实）；把判决层接入出口 = A 路线后续卡，本卡不接线。
- `sag/chord ≥ 10%` 相对带宽（§3.3）本体未动；「10% 带宽从来不是真门」的处置 = G1 另卡。
- 10 条 < 6px 的存量「名义透镜」弧的**交付形态**未动（裁定二已把它们归为合格的平行直线形态语义，交付字节零变化；若 owner 未来要求几何上也改成真直线 / 抬高弧，属交付变更须另卡 + 重录授权）。
- n30 / n50 不跑（硬限）；金标准基线未碰。


## 21. 互指对铁轨兜底（C 案）落地为默认形态 + 去开关（2026-12-04）

### 21.1 批准来源与裁定链

- owner 2026-11-29 当面裁定（原文）：「开发一个按钮，选了以后才能···这不是一个好的设计，这个按钮要删掉」——开关删除令；同纪律在 §1.2 轴内铁轨上已执行（`--axis-rail` CLI 开关 0.10.2 删，`436c1ad`）。
- owner 2026-12-03（tragedy / classic-cld 两栏对比图）：「tragedy 的线是直线，很好。但线上的箭头歪掉了，这个要修复。其他的按你推荐做。」——C 案默认化授权；箭头缺陷另卡修复（`rail_tip` 落框，`d23ed6b`）。
- owner 2026-12-04 当面过目箭头修前后裁图（tragedy / classic-cld 特写 + 整图 4 张）：「可以了」——落地放行。

### 21.2 变更本体（分支 feat/mutual-rail-default，基于 p0/mutual-rail-candidate `d23ed6b`）

1. `stdraw/routing.py` `apply_axis_rail`：删 `mutual_rail` 参数与 `STDRAW_MUTUAL_RAIL` 环境变量（全库 3 处 → 0 残留；无 CLI flag；`mode="always"` 内部测试缝保持原语义）；轴限放开（§1.1 兜底对下轴同样落铁轨）；off-axis 画出的两条线须 ≥ `LENS_PAIR_MIN_SEP`（12px，§1.1 正文的口径一字未改）；axis §1.2 ±sep/2 形态自保证、不重复卡；lens/built 环仍守环（仅 H 压框 / 交叉才降级）。
2. **rail 验收新增 canonical own-press 复检门**（本卡实测补）：证书 gate 2 量的是 canonical 折线——rail 化把对的弧变成直中心弦，直弦体可能擦进自己框的 1px 外扩框（实测 brand-flywheel `awareness->ad_effect`）。验收路径在装 rail 后用证书同款量器（`_own_press`，同 6px 端点桩豁免、同 1px 外扩框）复检，压框即整对逐字节回退。同时 drawn rail 本体过同一 own-press 门（渲染线自保）。
3. `stdraw/layout_auto.py`：调用点去 env、`if True:` 壳清除。
4. 证书记账：railed 对走 offset-pair 分支计 closed（variant offset-pair）——tilt 对从 exempt 记账改为 closed 记账。
5. `scripts/conformance_baseline.py` 分类器：交付冻结对（`meta.mutual_lens` status=frozen，交付自身记账同源）归 **§1.6**（`*-construct` 引擎 → facts.template_style）/ **§0.1**（其余引擎 → facts.user_style）行，**不吃 §1.1 的 12px**；§1.1 兜底对补间距判定——同阈值（12px）、同量器（画出的两条线 `min_pair_dist`），与交付门一致。规则文档 `edge-placement-rules-v1.md` 一个字未改：落地后交付行为与 §1.1 正文首次一致。

### 21.3 线型变更表（4 图 8 边 + A 档新增 1 对；OFF = `d23ed6b` 默认关腿，NEW = 落地腿；交付字节实测）

| 图 | 边 | 改前（kind + 实测交付 sag / 间距） | 改后（rail + 间距） | grade 前后 |
|---|---|---|---|---|
| golden tragedy-of-the-commons | gain↔usage | 窄梭弧 sag 3.01px，sep 27.42px | rail，sep 32.32px | best→best |
| golden shifting-the-burden | problem↔symptomatic | 弧 sag 3.01px，sep 27.70px | rail，sep 32.32px | best→best |
| golden shifting-the-burden | problem↔fundamental | 弧 sag 3.00px，sep 27.21px | rail，sep 32.32px | best→best |
| golden growth-and-underinvestment | efforts↔performance | 弧 sag 0.50px，sep 21.20px | rail，sep 27.20px | best→best |
| probe classic-cld-growth-and-burden | crowding↔quickfix | 两条近交汇直线 sep 15.54px | rail，sep 21.43px | best→best |
| A 档 classic/renewable-resource | regeneration↔stock | 弧 sag 0.50px，sep 21.20px | rail，sep 27.20px | best→best（14/14→14/14） |

（每对两条边；golden 四图 gates 13/13、14/14、15/15 前后不变。）

**透镜不可达的几何证据**：`lens_tilt_max_deg` = 37.38°；实测弦倾 tragedy `gain↔usage` **68.2°**、classic-cld `crowding↔quickfix` **62.9°**、golden shifting 两对 **68.2°**（mutual_lens_construct 逐锚位变体全数 tilt，透镜构造无解）；growth `efforts↔performance`、classic-cld `crowding↔fundamental`、renewable `regeneration↔stock` 为 sub-floor slim 对（< 6px 可读弧下限）。

**不动对（冻结归 §1.6）**：workbuddy shifting-the-burden 两对（sep 8.41px）逐字节不动——bowtie-construct 模板 / 冻结边（交付记账 status=frozen），归 §1.6 模板行，非 §1.1 兜底产物，8.41px 不吃 12px。

### 21.4 A 档双腿 sweep（60 图，budget 1800，同 caliber cp-sat-layered，同解释器 Py3.12+ortools 9.15）

- 基线腿 = `d23ed6b` 默认关（旧候选分支工作树），落地腿 = 本分支；双腿各 60/60 图。
- **rc≠0 集合逐图相同**（16 图，rc 逐图一致——已知 n20 慢/拒解家族，非本卡引入）。
- **字节漂移 2/60**：`classic/classic-cld-growth-and-burden`（= §21.3 已知 pin）+ `classic/renewable-resource`（= §21.3 新增行，best 14/14 前后不变）。**其余 58 图逐字节不变**——含全部 7 张其余互指图（fishing-collapse / induced-demand / population-logistic / soil-erosion / success-to-the-successful / shifting-the-burden(classic，冻结对) / brand-flywheel）与全部 40 张无互指 random 图（rail 改动只触互指对，无互指 → no-op，实证零漂移）。
- **过程中抓到并修复一处回归（登记在案）**：brand-flywheel 初版落地把 tilt 对 rail 化后，canonical 直中心弦体擦进 `ad_effect` 1px 外扩框 → 证书 gate 2 own-box FAIL → grade uncertified（rc 0→1）。按 §21.2-2 复检门修复后回 best 13/13、与 OFF 腿逐字节一致。教训：rail 门此前只量 drawn 线，证书量 canonical——两条都要量。

### 21.5 金标准与发布面（新鲜度门全真跑）

- 金标准 8 图重录：仅 3 图漂移（tragedy / shifting-the-burden / growth-and-underinvestment，各 certificate+layout 2 哈希，DRIFT 原文在 golden_gate 输出），其余 5 图 baseline identical；`golden_gate --update-baseline` 重祝福（本卡明令 re-baselining，同文件先例 #18/#20）后 **8/8 ALL GREEN**。
- 发布面重钉（相位 I / I2 全 OK）：

| 文件 | 旧哈希（source=LF 折叠 / PNG=原始字节） | 新哈希 | 为什么必须变 |
|---|---|---|---|
| demos/classic-cld-2d.html | 175763b808a2… | 32f5b4804e90… | 相位 I 新鲜度门：交付物须 = 当前引擎重渲（crowding↔quickfix → 21.43px 铁轨） |
| demos/classic-certificate.json | 8c0960e22d24… | 89532682fb04… | 同上（line kinds 10/3 → 11/2；offset-pair 记账） |
| demos/classic-loops-audit.json | —（逐字节不变） | — | loops 审计与线型无关 |
| docs/gallery/classic-cld-2d.png | eed735acd208… | ffd9364d0d62… | 相位 I2 配对门：源变图重拍 |
| docs/gallery/certificate.png | 475be01f3f3e… | dd8255b939e7… | 同上 |
| docs/gallery/manifest.json | 4 条哈希 | classic-cld-2d.png + certificate.png 两条重钉 | 配对门本体 |
| tests/golden/baseline.json | 6 哈希 | tragedy/shifting/growth 各 2 哈希重钉 | 金标准重录（本卡授权） |

- 两张重拍 PNG 目检：铁轨形态正确、箭头贴框、证书面板完整；`check_publishing_face.py` 重钉后全 OK（3 demo pin + 4 gallery pin 配对）。

### 21.6 收口实测汇总

| 项 | 改前 | 改后 |
|---|---|---|
| conformance（14 图 93 边） | 93/93 = 100%（#20 量器，rail_ok 不看间距） | **93/93 = 100%**（新量器：§1.1 对补 12px 间距判定 + 冻结对归 §1.6/§0.1；CI 相位 N `CONFORMANCE GATE PASS: 93/93 match >= floor 93` 真跑） |
| 非 Y8 背离边 | 0 | **0** |
| 金标准 | 8/8 best | **8/8 ALL GREEN（3 图重录重钉）** |
| pytest 全量 | 700 passed（#19 口径） | **710 passed, 1 skipped, 36 subtests（1:08:31，含新 rail 箭头/侵入单测 68 个三文件组）** |
| ci_checks 全相位 | — | **All CI checks passed（含 I 新鲜度 / I2 发布面 / M 金标准 / N conformance+字 shutter / K 语言 / L D0）** |
| A 档双腿 sweep | —— | 60/60 图；rc 集合逐图相同；**字节漂移 2 图（§21.4），58 图逐字节不变** |
| 14 图 corpus 双字节证据 | —— | 落地腿 vs 候选 ON 腿 **98 文件 0 diff**（去开关 = 候选行为逐字节等价）；vs OFF 腿 **恰 4 图 14 文件变、其余 10 图 84 文件 0 diff** |
| 泄漏门 | —— | clean（1590 tracked files） |

### 21.7 冻结基线处置与 byte-pinned 消费方

- `tests/golden/baseline.json`：重祝福（§21.5，本卡明令授权）。
- `STDRAW_PIN`（8777 消费 classic-cld 产物）：pin 升级须与引擎发版对齐；本卡不 bump 不发版（版本收尾须 jacky 在场批），8777 侧字节漂移以本登记为准如实回报，禁静默更新。
- 去开关不可逆：`STDRAW_MUTUAL_RAIL` 不再存在（不重开）；如需回退形态 = revert 本分支，非开关动作。

---

## 22. 登记 #22：呈现质量门盲区 caliber + 均一方框 + 残差收口四机制（presentation-gates ∪ residual-closeout 合入主干，2026-12-07）

### 22.1 批准来源与变更内容

- **批准**：呈现质量姊妹卡二次裁决 A'（jacky 2026-12-05，原批准评论在案）（jacky 2026-12-05，分支不并 main、根因修复与并 main 门移交收口卡）+ 收口门修订（owner 2026-12-06「通过」，default 转达：全量 pytest 0 红 + A/B sweep 无 grade 回退 + 金标准 8/8 重祝福 + demos/publishing 重渲 + 分支并 main；CV≤0.15 与靶图角弧两项 xfail 移交布位引擎均衡卡，验收带不放宽）。
- **变更内容**（CHANGELOG Unreleased）：① 呈现质量六机制（角弧门 / 端点框净距 / 布位 CV 惩罚与绕行反馈 / 均一方框 uniform_card_widths / viewBox 居中 / 残差 refine opt-in `STDRAW_REFINE=1`）；② 透镜几何恢复（corner 变体对互指透镜电池复-admit + Router._lens_claim_steal 确定性 claim 收复）；③ final-delivery 修复族（走廊 nudge + 角弧终修后置一次 + 证书级验收 fail-set 不增才保留）；④ corner-hit 量器同源 + 豁免逐条记账（`metrics.anchor_exemptions`：user-designated / closed-lens-pair / lens-chain，不再静默豁免）；⑤ claim-steal holder 终态弦复检（straighten 扩展，`straightened_from="steal-holder-recheck"`）；⑥ anchor_snap 探针量器与交付采样同源（parity 具备，refine 保持 opt-in——默认开实测 burden 两测试文件 12 分钟未完，成本数字留档代码注释）。

### 22.2 两腿口径

- 基线腿 = 主干 `9b564d0`（合空树检出）；改后腿 = `feat/residual-closeout`（81136ad..f3b1414；sweep 腿与最终树引擎等价——f3b1414 仅动 demos/gallery 资产）。同机双腿串行，`benchmarks/tools/sweep_tiers.py --tier full`，`cp-sat-layered`（Python 3.12 + ortools 9.15）。
- 对比口径：**grade 逐图**（收口门 = 无 grade 回退）；字节漂移按授权放行不逐图判劣；n30 抽样 5 图双腿均 rc=3 秒拒（n≤20 能力上限硬限，未跑任何 n30 计算，两腿同拒无回退可能）。

### 22.3 汇总（实测）

| 项 | 数 |
|---|---|
| A 档比对图（双腿均出交付物） | 60（classic 20 + random n10×20 + n20×20） |
| **grade 回退** | **0** |
| grade 升级 | 1（random-n10-i15 uncertified→best） |
| classic 20 图 | **20/20 best→best**（呈现质量卡期间的 fishing-collapse / population-logistic / success-to-the-successful 经走廊 nudge 全部回 best） |
| random 40 图 grade | 逐图持平（uncertified / crossed-certified 分布不变） |
| rc=0 图字节漂移 | 45/45 全漂移（授权行为变更，本登记即放行载体） |
| rc 类变化 | 1 图：random-n10-i03 基线腿 rc=0 → 改后腿 rc=1（见 22.4） |
| 双腿 rc=1（既有失败） | 14 图分布一致（§0.1 已知边界：交叉软目标未达等） |
| 全量 pytest | **730 passed, 1 skipped, 4 xfailed, 0 failed**（1:09:42；4 xfail = burden CV 带 ×2 + hdd-wide-tickers ×2，strict，均移交布位引擎均衡卡） |
| 金标准 | **8/8 ALL GREEN 重祝福**（全部 best，e9570e1） |
| 发布面 | check_publishing_face OK（3 demo pin + 4 gallery pin，f3b1414） |
| 语言门 K / D0 / 泄漏门 | 绿 / 出图 --skip-3d 遵守 / clean |

### 22.4 逐图质量对比与漂移归因

- **n10-i03（唯一 rc 类变化，诚实降级）**：基线腿 geo summary 0（仅 `topology_form_fallback` 门红）；改后腿 +4 门红（`anchors_standard` / `lines_no_coincidence` / `visual_crossings_zero` / 交叉 check 1），grade 持平 uncertified。归因：presentation 分支布位几何（均匀方框改变 ring-construct 交付）；较 dceea8a 中间态门红 **5→4**（`edge_box_clear_ge_16` 已被走廊 nudge 治愈 −1）。残余 4 红属布位引擎级（与 CV 带、靶图角弧同类），移交布位引擎均衡卡，本卡不代修。
- **classic 20 图**：线型/标签/净距逐图有漂移（直线默认 + 透镜恢复 + 均一方框），grade 全 best、交叉 0；净距经走廊 nudge 修复后无 §0.1 类塌陷（min_clear 不再 2.7–8.0px 级）。
- **random 40 图**：grade 逐图持平；1 图升级（n10-i15）；字节全漂移。
- **hdd-wide-tickers（tests/data 夹具，非语料图）**：comb tier-1 fan 5 源 × 44px 盒竖边只有 ~3 个角弧安全槽位（角弧区占边长 ±8px）→ anchors_standard + hub_edges_straight 门红 → uncertified；head→stx/wdc 被 snap tier-2 joint detour 改走底边 vg。strict xfail 2 项 + 全部证据（槽位 287.3/292.0/296.7 安全、304.0 角弧命中 dist 14.0）随卡移交布位引擎均衡卡。

### 22.5 冻结基线处置与 byte-pinned 消费方

- `tests/golden/baseline.json`：8/8 重祝福（e9570e1，授权保留至届时全绿兑现）；`tests/baselines/` ortho-v1 未动。
- `STDRAW_PIN`（8777 消费 classic-cld 产物）：本轮引擎字节漂移以本登记如实回报，禁静默更新；pin 升级须与引擎发版对齐（版本收尾须 jacky 在场批）。
- 残差 refine 保持 opt-in（`STDRAW_REFINE=1`）：默认开实测会让全量与 sweep 膨胀数倍（burden 两测试文件 12 分钟未完，每触发图最多 25 组合 × 全链探针）；parity 量器同源已具备。

---

## 23. 登记 #23：布位引擎均衡——环形间距均衡 + 箭头中点 + 内部线全直线 + 16 锚位弦搜索（feat/placement-balance-midarrow，2026-12-07）

### 23.1 批准来源与变更内容

- **批准**：布位引擎均衡卡（default 派单 2026-12-07；承接 #22 移交的 burden CV 带 xfail 与靶图 quick→dependence 角弧死结）+ owner 规则 2026-12-06 两项（内部线缺省直线 §21.11 zh/en 双表；箭头一律线段中点）。
- **变更内容**：① `place_ring` 联合残差均衡相位（declared-loop + greedy CV>0.15 触发，8×8≤64 组合，(交叉,CV) 严格更优采纳，`meta.ring.balance` 记录 + 内容键 memo + trial 门回退）；② 箭头一律线段中点（单一源 `annotations.edge_arrow_pose`；弧=贝塞尔 t=0.5、折线=弧长中点+切线；静态渲染/交互 viewer/图例三处同源；证书报告项 `arrows_at_midpoint` 同源复测）；③ 内部线全直线：`straighten_degenerate_arcs` 终检扩展到声明环成员的 vg/poly/lane/detour 族（§21.11），梯子弦收窄到 **16 标准锚位集**（owner 11-09 默认附着口径）+ 16 锚位全集对弦搜索（方向贴近优先、锚 id 序确定枚举）；④ 陈旧 arrow 根修：`_layout_pipeline` 末尾按最终 route 重导全部 arrow；⑤ 使能件：claim-steal 接受弧持有者、joint pass 侧面不一致不跳过、楔形计入证书度量 `mutual_wedge_pairs` + `_cert_guard` 元组、hint-ring 降级豁免；⑥ 规则文档 zh §21.11 + en 同名节。

### 23.2 两腿口径

- 基线腿 = main `faf5836`（**纯净性双证**：main 检出渲靶图与 base 腿逐字节一致；burnout 等 5 图 base 保留 vg 族 = 真 faf5836 行为；5 张 n20 TIMEOUT 补测图曾从工作树误渲（卡码态），已用 main 检出重渲替换并核对 index）。
- 改后腿 = `feat/placement-balance-midarrow` 最终码（`f51b00f`）全量重渲 60 图（classic 族在 16 锚位弦搜索落地后单独刷新）。
- 同机双腿，`sweep_tiers.py --tier A --budget 1500`（600s 预算曾掐断 5 张 n20 图；父卡先例 i18=763s，1500s 下全部自然完成）。

### 23.3 汇总（实测）

| 项 | 数 |
|---|---|
| 靶图（转嫁负担）auto | grade best、门 13/13、全局 CV **0.0**（≤0.15 达标；均衡前 0.252）、角弧 0、交叉 0、绕行 **1.0002**（≤1.1）、8/8 边直线、箭头全部线段中点 |
| **grade 回退** | **0**（grade 升级 0；classic **20/20 best→best**） |
| 全量 pytest | 735 passed, 2 skipped, 3 xfailed, 0 failed (1:15:26; 3 xfail = wide-comb strict x2 + burden auto wedge residual x1, all registered) |
| ci_checks | 全相位绿，唯 wide-comb 既存缺口除外（B 层 hub_edges_straight + anchors_standard，在 main faf5836 上实证逐字节相同 = 既存缺口、非本卡引入；金标准 8/8 / conformance 93/93 / 语言门 K / 发布面 / D0 / t15 拒绝腿全绿） |
| 金标准 | 8/8 ALL GREEN（baseline identical） |
| conformance | **93/93 = 100%、非 Y8 = 0**（16 锚位弦搜索后终测） |
| 发布面 | check_publishing_face OK（3 demo pin + 4 gallery pin，最终码重渲 + manifest 重钉） |
| 泄漏门 | clean（无卡号/绝对路径入 tracked 文件与 commit message） |

### 23.4 残差与逐图归因

- **靶图楔形残留（诚实降级）**：2 对互指楔形（fundamental↔problem、problem↔symptom_fix，各 **10.96°** > 1° 带）。几何与 faf5836 基线**逐字节一致**（8 边 anchors diff=0）——基线即有，非本卡回退；本卡新增度量在最终交付锚上量出真实值（旧计 1 为管线中途陈旧计数，与陈旧 arrow 同病）。lens 电池全拒 / joint mirror 拒 / claim-steal 不能腾双锚 → 缺多边协同重锚机制。
- **wide-comb 夹具死结（既存缺口实证）**：hdd-wide-tickers 在 **faf5836 main 上即 uncertified**（hub_edges_straight + anchors_standard 2 门红，main 检出复现实测）——#22「ci_checks 全绿」口径与 main 实态不符，本卡如实登记；strict xfail ×2 维持。
- **classic 直化**：burnout/classic-cld/induced-demand/limits-to-growth/urban-migration 等 vg 族成员经终检转直线（`straightened_from=loop-member-recheck`）；随机语料无声明环，字节零漂移。
- **16 锚位弦搜索的来历**：直化梯子的 ±10/20/30 偏移变体曾交付 8 个脱锚端点（4 classic 图，撞 16 锚位口径）→ 弦收窄 + 全集对搜索后，conformance 93/93 与 16 锚位成员测试同时满足，mirror/degenerate 断言按最终几何重录（3 条，理由在案）。
- n10-i03：#22.4 已登记，本卡未动。

### 23.5 冻结基线处置与 byte-pinned 消费方

- `tests/golden/baseline.json`：8/8 baseline identical（16 锚位弦搜索未触金标准图字节）；无需再祝福。
- `STDRAW_PIN`（8777 消费 classic-cld 产物）：classic-cld 几何经本卡变更（均衡 + 直化 + 锚位弦），8777 侧字节漂移以本登记如实回报，禁静默更新；pin 升级须与引擎发版对齐。
- refine 保持 opt-in（`STDRAW_REFINE=1`）：均衡后布位不依赖 refine 达标（靶图全绿为默认路径实测）。

### 23.6 移交

- follow-up 卡：**多边协同重锚机制**（靶图互指楔形 2 对 + wide-comb 角弧槽位死结），证据与验收带在卡面。


## 24. 登记 #24：多边协同重锚/槽位分配——互指楔形联合平行弦重锚 + comb 角弧安全槽位联合分配（#23 移交残差收口，2026-12-08）

### 24.1 批准来源与变更内容

- **批准**：布位残差卡（default 派单 2026-12-07，承接 #23.6 移交的两类同族死结）。
- **变更内容**：
  ① **互指楔形联合平行弦重锚**（`routing.py`）：lens 电池全拒的倾角对（|t1−t2|>1°）进入 4 锚组合空间全枚举（倾角带 ≤1°、off-normal ≤tilt_max、无交叉、弦压净、对距 ≥12px 预筛，候选按 (角锚数, 位移, 带宽, 倾角, 弦长) 确定序）；被占锚经 **certificate 口径 claim-steal**（press=0、clearance≥cl−1、own=0、sib=0 的绝对门，替代旧 −0.5px 非退化比较门——双锚必须一次重配置同时腾出）联合腾挪；脂肪透镜构建撞 cert_angle/sibling 时降 **保形重锚**（弧 ctrl 锁步平移 + 缩放梯 6 档 + 直线 rung 优先），按绝对门逐边腿（press/cross/clearance/angle/own/sib/corner-hit）验收 + 联合 sep 腿，per-edge 腿无关 sibling rung 先查先剪（~6×）。对保持 blocked+reasons（accounted 豁免），楔形量器读新锚=0。
  ② **comb 角弧安全槽位联合分配**（`comblayout.py`）：安全区宽 = 2×(hh−R)，R 与渲染/证书同源（themes DEFAULT_STATIC_THEME 经 themes.get）；安全带容量 (2×(hh−R))//FAN_SEP_MIN+1 槽 sitting on facing 竖边，极端行溢出顶/底**真边线平面**（y=cy±hh、x 在角弧安全跨内）；镜像对称按 2px 网格族容差。
  ③ **anchor_snap 尊重构造冻结**（`layout_auto.py`）：comb-construct 引擎传 frozen 集，snap 不再把 constructed 扇端点重排成 vg（joint-detour 正是 wide-comb 死结另一半）；其他引擎不传（字节零漂移）。
  ④ 证书门 13→14：楔形带（mutual_wedge ≤1°）升格为硬门。

### 24.2 两腿口径

- 基线腿 = main `abba92b`（.worktrees/base-leg detached 检出，2026-12-07 22:34 完成）；改后腿 = 本卡分支最终码，**独占机单腿净重跑**（2026-12-08 03:21 完成），双腿同预算 `sweep_tiers.py --tier A` 默认 900s。
- **卡腿首跑作废记录**：崩溃 worker 遗留的自动接力链（--budget 1500）与新挂链（默认 900）并发写同一 outdir（n20-i18 双记录实证），index 混预算混并发 → 全进程清场、删腿、单腿净重跑；最终比对证据只用净跑腿。
- 比对 = grade 门（best>certified>uncertified，0 回退 = PASS）+ rc 类变化逐图归因；本卡为授权行为变更，不做字节逐图判劣。

### 24.3 汇总（实测）

| 项 | 数 |
|---|---|
| 靶图（转嫁负担）auto | grade best、门 **14/14**、blocking []、**mutual_wedge_pairs = 0**（#23 残留 2 对 @10.96° → 0）、crossings 0、spacing_cv 0.115 |
| wide-comb（hdd-wide-tickers） | grade **best**、门 **15/15**、comb-bilateral、line_kind_counts {line: 11}（hub 全直线） |
| 全量 pytest | **739 passed, 1 skipped, 36 subtests, 0 failed**（1:46:07；#23 的 3 条 xfail 全部转正通过：burden auto wedge ×1 + wide-comb strict ×2） |
| 目标 3 测试定向复跑 | 3 passed in 333s（逐条 PASSED） |
| 金标准 | 8/8 baseline identical（机制只对楔形对触发，金标准图零触发、零漂移）；无需再祝福 |
| A 档双腿 sweep | **NO-GRADE-REGRESSION（PASS）**：60 图比对、**grade 回退 0**、升级 0、classic **20/20 best→best**、**rc 类变化 0**（净重跑双腿同预算 900s、独占机串行） |
| ci_checks | **全绿（CI_EXIT=0，"All CI checks passed"）**：金标准 8/8 ALL GREEN、发布面门 OK、FONT-INDEPENDENCE 8/8、conformance 地板、D0、语言门 K 全绿。首跑两红均非引擎问题并已修复：① demo pin 过期（classic-cld 授权漂移的预期结果，发布面重渲治愈）；② #23 登记表内一段英文长句触语言门（改中文） |
| 发布面 | **check_publishing_face OK**（3 demo pin + 4 gallery pin，最终码重渲 + manifest 重钉 + gallery 4 PNG 重拍） |
| 泄漏门 | clean（改动源码 7 文件 + commit message 无卡号/本机绝对路径，实测 grep 零命中） |

### 24.4 残差与逐图归因

- **sweep 漂移归因（4 classic 图，全部 grade/门持平或改善，rc 零变化）**：
  - brand-flywheel：楔形 1→**0**（ad_effect↔awareness 治愈）；
  - fishing-collapse：楔形 1→**0**（catch_amount↔quota 治愈）；
  - classic-cld-growth-and-burden：楔形 2→1（crowding↔quickfix 治愈）；**残差 crowding↔fundamental**：联合搜索全候选未过绝对门，对保持 blocked+reasons（accounted 豁免），grade best / 15/15 不变；
  - induced-demand：布局逐边零变化，漂移仅在证书记账（car_trips↔congestion 的 joint 尝试拒绝原因列表更详尽）；楔形 1→1（该对几何上无可行平行弦，如实登记）。
- random 族字节零漂移（除上表 rc 集合外无任何布局变化）；n20 rc=1 图为基线即有的独立失败（基线腿同图同 rc，非预算超时——TIMEOUT 会记 "TIMEOUT" 而非 rc=1）。
- **靶图（burden-shift）楔形 2→0**（fundamental↔problem、problem↔symptom_fix 全治愈，wedge==0）；**wide-comb（hdd-wide-tickers）uncertified→best**（grade best、15/15 门、hub 11 线全直线）。

### 24.5 冻结基线处置与 byte-pinned 消费方

- `tests/golden/baseline.json`：8/8 baseline identical，无需再祝福。
- `STDRAW_PIN`（8777 classic-cld）：classic-cld-growth-and-burden 产物 4 文件字节漂移（layout/certificate/demo/geometry_report，楔形 2→1 的联合重锚所致，grade 与门不变）——以本登记如实回报，禁静默更新；pin 升级须与引擎发版对齐。

### 24.6 移交

- **无移交**：两类死结均收口（互指楔形机制化、wide-comb 转正）。残余如实登记：classic-cld 的 crowding↔fundamental、induced-demand 的 car_trips↔congestion 两对楔形无可行平行弦（blocked+reasons 在案，grade/门不受影响）；n20 rc=1 图为基线即有的独立失败。

## 25. 登记 #25：归一口径——亚可读名义弧废止，互指对直线优先 + 布位 H/V 对齐（owner 2026-12-07 裁决，2026-12-08 落地，2026-12-09 收口验证）

### 25.1 批准来源与变更内容

- **批准**：owner 裁决（jacky 2026-12-07，附截图裁决；布位层追加规则同日随卡下达）。
- **变更内容**：
  ① **互指对交付形态归一**（`routing.py` `Router.mutual_form_normalize`，交付链末端终检）：直线可达一律交付直线（rail / 平行偏移既有口径）；只有直线不可达（压框/楔形/净距门）才允许 lens 双弧或强制弧，弓高必须 ≥ 可读带下限 `max(MIN_ABS_SAG 6px, MIN_REL_SAG×chord)`——`0 < sag < 下限` 的名义弧废止。**可读透镜同样先试直线**（2026-12-02 透镜优先口径被本裁决取代）：直线弦过门即转平行直线并记账原因，直线被门挡才保留真双弧。逐对分类 `straight-rail / lens-double-arc / forced-arc`（冻结成员 `sub-readable-arc-kept`，§0.1 用户权威）+ 实测 sag/reason 入证书 mutual 行（`metrics.mutual_pairs_closed/_exempt`，与门同源）。
  ② **布位 H/V 对齐硬规则**（`layout_auto.py` `align_rows_columns`，ALIGN_SNAP_TOL=8px）：近对齐行/列簇 snap 到共享坐标（中心线对齐），约束护栏（min-gap 非重叠预检）+ **交付安全回退**（对齐交付出现 visual crossing 时回退未对齐布位重交付），记 `meta.placement_alignment` / `align_reverted`。
  ③ **统一方框尺寸**（2026-12-05 规则规格化，`textmetrics.uniform_card_widths`：中位宽统一、超长标签例外、card_h=44 已统一）——与走廊协调联动（final-delivery corridor nudge 既有），无解图按净距门降级宽度并记账，不硬挤。
  ④ **判决表同步**（`stdraw/edgestyle.py` §1.1）：直线可达 ⇒ RAIL（先直后弧），透镜仅在无可达直线且 arc_ok 时判 LENS；conformance 判据（`scripts/conformance_baseline.py`）off-轴 rail_ok 改为**真直线弦对尝试**（双成员弦过门 + 无自压 + §1.1 分隔地板，与引擎同一量具）。
  ⑤ **§21 判决表文档**：行 1.1/1.2 归一口径入表（zh/en 双表同步）；§21.11.2「内部线优先直线」与本裁决合并为单一表述（勿留两处口径）；新增 §21.11.4（H/V 对齐 + 统一宽度）。ADR-0023 立。

### 25.2 负控（改断言前先证旧行为红）

- 新测试族 `tests/test_mutual_form_normalize.py`（11 例）+ `test_edgestyle_table.py` 直线优先断言：对旧实现（main aa59a4b 引擎）红（负控日志存档：**12 failed**，含 `test_normalize_never_ships_a_sub_readable_arc` 抓到旧交付 sag=0.55 亚可读弧）。
- 旧引擎金标准负控：aa59a4b 旧树跑新 golden 断言 → **golden gate 3/8，5 图红**（limits-to-growth / shifting-the-burden / tragedy-of-the-commons 等证书+layout sha256 全漂移）——旧行为在新口径下必红，实证。
- 判决表单测负控：`test_mutual_pair_off_axis_is_a_lens`（旧断言「双可达⇒lens」）对新 decide 红 → 重录为 `test_mutual_pair_off_axis_straight_first_when_both_reachable` + `test_mutual_pair_lens_only_without_a_reachable_straight`。
- 旧引擎 + 新 conformance 判据：**91/93，2 条非 Y8 不符**（golden__limits-to-growth action↔state：直线可达（rail_ok True）却交付可读透镜）。
- **重录断言负控（2026-12-09 收口补证）**：4 个旧口径测试文件按新口径重录后拷入 aa59a4b 旧引擎树 → **3 failed / 6 passed**（ring 账本断言、rebuild rail 参数、offset-pair rail 断言在旧引擎红，"not a straight delivery"；透镜参数与未改断言照旧过）——新断言非空洞，钉住的是新行为。

### 25.2.1 上次 run 的 59 红定性修正（2026-12-09）

上次 run 全量 59 红（retry 未收口即崩溃）**不是 main 既有雷**：2026-12-09 满载复跑同失败子集于干净 main（aa59a4b）= **仅 1 红（playwright 浏览器缺失，环境问题）**；本卡 worktree 全量复跑 = **6 红 / 745 过**——5 个为本卡行为变化的旧口径断言（已负控后重录，见 25.2）+ 1 个 test_placement_balance 的 pose 重算缺 rail 分支（测试侧同源补齐，非引擎缺陷）+ playwright 环境（hermes/tools 的 chromium_headless_shell-1243 被升级覆盖为 1248，从 ms-playwright 回填 1243 后转绿，1 passed）。59 红的直接成因 = 上次 run 边改边测（全量跑期间代码仍在改）+ 深度 CPU 争用，非引擎回归。

### 25.3 汇总（实测）

| 项 | 数 |
|---|---|
| 靶图（转嫁负担 burden-shift）auto | grade **best**、门 14/15（唯一非 True = loop_labels_clear N/A）、geo fail 0、互指对 = fundamental↔symptom **lens-double-arc**（sag 22.55/22.55，直线弦被门挡、透镜合法保留）+ quick↔symptom **straight-rail**（axis-parallel rail）；**无亚可读弧**；12-09 收口在满载 CPU 下重渲，终态证书与 12-08 实测一致（确定性复证） |
| conformance | **93/93 match，non-Y8 0**（判据与引擎同源后） |
| 金标准 | 8/8 重祝福（--update-baseline，卡面授权，终态复测）：8 图全 grade best、门 13–15 满、crossings 0、geo fail 0；漂移 = **8 图 layout sha256**（12-08 中途实现态祝福与最终引擎的差，含部分图回齐 aa59a4b 字节）、**certificate sha256 零漂移**（新账本行已在先前祝福中入基） |
| 全量 pytest | 首跑（收口前态）**745 passed / 6 failed / 1 skipped / 36 subtests**（1:43:54）：5 红 = 旧口径断言（负控后重录）+ 1 红 = pose 重算缺 rail 分支（测试侧同源补齐）+ playwright 环境（1243 回填后 1 passed）；重录后 4 文件定向 **47 passed**；收口终态全量复跑 **751 passed / 0 failed / 1 skipped / 36 subtests passed（PYTEST_EXIT=0，1:24:38，空载）** |
| A 档双腿 sweep | **NO-GRADE-REGRESSION（PASS）**：60 图比对（aa59a4b 基线腿 vs 本卡腿，双腿独占重跑、并行满载）、**grade 回退 0**、升级 0、**rc 全对齐 0**；字节漂移 **15 图**（9 classic + 6 n10；互指对归一的授权行为变化面：证书账本行 + layout 归一改写，grade/门全持平，抽验 brand-flywheel 双腿 grade best 全直线）；n20 random 全族 rc=1 为基线既有（aa59a4b 腿同败，12-08 首轮 sweep 同象） |
| ci_checks | **全绿（CI_EXIT=0，77 OK）**：金标准 **8/8 ALL GREEN**（重祝福后）、发布面门 OK（3 demo pin + gallery pairing）、FONT-INDEPENDENCE、conformance 地板、D0、语言门、internal-leak clean（1605 文件）。首跑 1 红 = 金标准基线为 12-08 中途实现态祝福（崩溃前最后一轮修复回退了部分布位改动），从最终引擎重祝福后转绿 |
| 发布面 | **publishing-face gate OK**（ci_checks I2：每张 demo 页均为重渲产物、每张 gallery 截图均与源字节配对）；demos（classic-certificate.json + classic-cld-2d.html）与 gallery（4 PNG + manifest）随本卡重渲重钉 |
| 泄漏门 | **clean（1605 tracked files 扫描，两道独立层）** |

### 25.4 残差与逐图归因

- **sweep 漂移归因（15 图，全部 grade/门持平或改善、rc 零变化）**：
  - **classic 9 图**（brand-flywheel / classic-cld-growth-and-burden / fishing-collapse / induced-demand / population-logistic / renewable-resource / shifting-the-burden / soil-erosion / success-to-the-successful）：互指对交付形态归一的授权变化——证书新增 mutual_pairs_closed 账本行（delivered_form + sag + measured reason）、部分图互指对由弧改写为 offset-pair rail（如 brand-flywheel ad_effect↔awareness straight-rail sag 0.0）、H/V 对齐 snap 触发图布局微移；抽验双腿 grade best、line_kind_counts 全直线；
  - **random n10 6 图**（i02/i04/i08/i12/i14/i18）：同上，证书账本行 + 布位 snap 细节；i02/i08/i18 仅 layout.json 字节；
  - **n20 random 全族 rc=1（双腿一致）**：基线既有独立失败（aa59a4b 基线腿同图同 rc，12-08 首轮 sweep-base 同象 20/20），非本卡引入；无 grade 可比（rc=1 无产物）。
- 金标准 8 图最终 layout 与中途实现态的差异：崩溃前最后一轮修复回退了部分布位改动（对齐 snap 收敛），重祝福即为此差。

### 25.5 冻结基线处置与 byte-pinned 消费方

- `tests/golden/baseline.json`：已重祝福（本登记 25.3 记录漂移清单）。
- `STDRAW_PIN`（8777 classic-cld）：**classic-cld-growth-and-burden 产物在 #24 之上再次漂移**——`demos/classic-certificate.json` 实测 `line_kind_counts` line:11/arc:2 → **line:13（arc 消）**、`loop_arcs.mutual_pair_non_arc` 2→4、新增 `mutual_pairs_closed`（crowding↔fundamental `straight-rail`，sep 12.0，sag 0.0）；互指对弧→直线的授权行为变更所致，grade 与门不变。如实登记，禁静默更新；pin 升级仍须与引擎发版对齐。

### 25.6 移交

- **无功能移交**：归一口径收口完成（亚可读弧废止机制化、H/V 对齐 + 统一宽度规格化、判决表单一口径）。
- **byte-pinned 消费方提示**：8777 STDRAW_PIN（classic-cld）在本登记 25.5 的再漂移之上（#24 漂移 → 本卡再漂移），pin 升级须与引擎发版对齐，不静默更新。
- **残差如实登记**：n20 random 全族 rc=1 为基线既有（双腿一致），后续卡如需 n20 语义质量再单独立项（本卡不动引擎能力上限口径 n≤20）。
- **发布**：本卡并 main 为本地合并；GitHub 开源线推送由 owner 按发版节奏决定（默认不推，见仓 AGENTS.md push 纪律）。

## 26. 登记 #26：generic-ring plain-key 救援梯（n≤10 stdraw20 对齐，2026-12-10）

### 26.1 批准来源与变更内容

- **批准**：owner 2026-12-10 拍板（真渲染对比裁定 n=10 上 stdraw20 优于本仓，
  拆卡对齐 stdraw20 在 n≤10 赢的三样机制；原「n≤10 逐字节零漂移」验收口径在该卡
  范围内被明示取代，改为逐图证书对比 + 不得整体回归）。
- **变更内容**：① `ringlayout.place_ring` 新增 `plain_key` 参数——generic
  （topology-detected）ring 的残差候选按 stdraw20 plain key
  `(cross, |d|, |f-0.42|, px, py)` 排序、内区零交叉候选直接采纳（不经
  corridor-block / isolation-CV 布位代理惩罚，也不要求 corridor-clean）；
  ② `layout_auto._ring_trial` 救援梯——**仅当** generic ring 的 trial 门失败时
  用 `plain_key=True` 重试一次，过同一硬门才采纳，成功记 ring meta
  `plain_key_rescue`，双失败按原 gate reason 如实回退（trace 字节不变）。
  declared-loop 图两处均不触及（路径冻结）。
- **设计依据**（同卡三轮实测）：ADR-0022 惩罚在部分 generic ring 上承重
  （全量换 plain key 会翻掉 i11/i12/i15：两条 best→uncertified、一条 ring 降
  layered），故 stdraw20 口径只在「main 行为已失败」处生效。

### 26.2 两腿口径

- 基线腿 = main `b011b5e`（逐图独立 CLI 渲染，random-n10 i00-i18 全 19 张 +
  classic 全 20 张）；改后腿 = 本卡分支同语料。另加 stdraw20 侧（z.code 线）
  30 张对照腿。逐图比 layout.json / certificate.json / demo-2d.html 三件
  sha256。
- 非全量 A 档 61 图双腿 sweep：本卡只跑 n10 全切片 + classic（n20 5 张不受
  影响——结构模式链 n≤12 门控，place_ring 在 n>12 不进入；golden 8 图 3-8 节点
  declared-loop，字节门实测通过）。

### 26.3 汇总

| 项 | 数 |
|---|---|
| 字节漂移 / 一致 | **2 / 37**（唯二漂移 = 救援目标 random-n10-i03 / i05） |
| grade 回退 / 升级 | **0 / 0**（i03：uncertified→uncertified，x 14→2；i05：uncertified→uncertified，x 4→3；placement layered→ring-cycle） |
| 门变化 | 丢门 0；i03 lines_no_coincidence 修复（✗→✓）；i05 无门变化；两图 form_fallback 记录消失（ring 采纳 = 不再弃用） |
| 线型收敛 | i03：line10+vg2+poly2+arc2 → line14+arc2（vs stdraw20 line14+arc1+vg1）；i05：→line14+poly2（vs stdraw20 arc1+line12+vg2+poly1）——救援图线型种类均少于 stdraw20 |
| 墙钟 | random-n10 i00-i09 P50 25.2s → 18.6s；单张披露 i05 24.3→69.1s（ring 管线代价）、i03 30.3→5.0s |
| 受影响单测 | 98 passed / 0 failed（golden 门 + 模式链 + ring + burden 基线 + 手动带校准；i05 参数按新前提移至 i01，依据注释在测试内） |

### 26.4 漂移归因

- i03/i05：main 的 generic-ring 残差选点把残差推上贴弦档（i03 N00 inner f=0.18，
  trial 净距 5.5<16）→ ring trial 失败 → layered 兜底（cp-sat）→ 线型混用 +
  绕行折线 + form_fallback 拒证。救援梯换 stdraw20 plain key 后 ring trial 通过，
  字节随 ring-construct 交付改变。
- 其余 37 张：默认选点路径未触发（trial 本就通过），字节不变——本登记的
  「零回归」由构造 + 实测双重保证。

### 26.5 冻结基线处置与 byte-pinned 消费方

- `tests/golden/baseline.json`：零触碰（8 图 declared-loop，实测门通过、字节不变）。
- `STDRAW_PIN`（8777）：classic-cld-growth-and-burden 为 declared-loop，字节不变，
  pin 不受影响；random 语料无 pin 消费方。
- 残差如实登记：i03 救援后仍 anchors_standard ✗（dense snap 回退，stdraw20 靠
  W9 锚点换交叉预算通过——见收敛表 §3 W9 条，待拍板单独立卡）+ visual_crossings
  x2 vs stdraw20 x1 + topology_form_fallback ✗（本仓刻意机制）；i05 仍有 2 条 poly。

### 26.6 移交

- 收敛唯一表：`docs/stdraw20-n10-convergence.md`（逐模式判定差异 + 不收敛项 +
  v1/v2/v3 选型实测）。
- 后继卡：n>10 candidate portfolio 移植（子卡已建）；W9 dense-snap 口径、
  topology_form_fallback 门语义须 owner 在场拍板。


## 27. 登记 #27：12-14 三线合并 + R0 门修复（语言门改写 + 回放量器正式化，2026-12-14）

### 27.1 合并内容（#26 后续，三线并 main `b3cfc46`，本地合并未推远端）

- n≤10 对齐 stdraw20（#26 救援梯落地，classic 20 零漂移，i03/i05 获救）。
- 交互锚位词表 16→36（ADR-0018 方案 B，fan 端点合法化，golden 8/8 重祝福逐字节一致）。
- `--from-layout` manual fallback 报告改走 stderr 并回显 user_anchors（几何零回归）。
- 金标准快门（phase M）48 passed。

### 27.2 R0 门修复

- 语言门红修复：#25.3 汇总表「发布面」行内的英文长句改写为中文为主
  （每张 demo 页均为重渲产物、每张 gallery 截图均与源字节配对），语言门
  phase K 实测 rc=0。
- 回放保真量器正式化：`tests/replay_fidelity.py`。契约：锚位侧键唯一口径 =
  `src/dst`，读到其它键名（含 a/b）显式报错退出（rc=2），绝不静默计 0；
  节点保真去平移（取全图中位偏移后算最大残差，偏移量另行报告，默认容差
  2.0px——引擎对个别节点有约 1px 级 snap 微移）；线型 straight≡line 同义；
  manual 声明锚位而回放 layout 全无 `anchor_ids` 时按 schema drift 显式报错。
  **废止 scratch 旧量器**：旧 `fidelity-report.json` 按 a/b 侧键取
  `anchor_ids`（实际键 src/dst）+ 绝对坐标未去平移，产出 anchors_kept:0 /
  nodes_preserved:0/10 的失效数字，不得再引用；正确数字以 27.3 为准。
- 「A 档 61 图」勘误：现行 A 档逐字节全量实数 = **60 图**（两腿 index 各
  60 条：classic 20 + examples 2 条同名 + random 40；#25.3 已按 60 图比对）。
  本册此前登记中的「61 图」为当时档位口径原文，按原样保留不改写；硬限页与
  `docs/validation-tiers.md` 的计数差异系既有登记问题，另卡对齐。

### 27.3 手动布局回放保真（正式量器在 main `b3cfc46` 实测）

owner 三份手动布局（random-n10 i10/i12/i15）经 `--from-layout` 回放后量器对账：

| 图 | 锚位 | 线型 | 整体平移 (px) | 去平移残差 (px) | grade | 交叉 |
|---|---|---|---|---|---|---|
| i10 | 15/15 | 0/0（未指定） | (-1.0, 0.0) | 1.00 | uncertified | 真交叉 1 处（N00→N08 × N02→N03，min_clear 49.4） |
| i12 | 12/12 | 3/3 | (24.0, 0.0) | 1.41 | best | 0（净距 16.0px 边界，双量器口径差已在案） |
| i15 | 13/13 | 4/4 | (-0.5, 16.0) | 1.12 | best | 0（min_clear 35.8） |

合计锚位 40/40、线型 7/7；量器三份 PASS（rc=0），连续两轮回放数字逐字一致
（确定性复证）。回放 rc：i10/i12=1（既有门如实拒证）、i15=0。i10 的 1 处
交叉为手动布局自带，uncertified 如实交付，是否接受为样本待 owner 表态。
键名错证伪腿：anchors 侧键改写为 `a` 后量器显式报错 rc=2（非静默 0）。

### 27.4 移交

- 复跑：`STDRAW_CI_PHASES=K env -u PYTHONPATH .venv/Scripts/python.exe
  tests/ci_checks.py`（语言门）；`python tests/replay_fidelity.py --case
  <名>=<manual.json>=<回放目录>`。
- 后续手动布局保真一律以本量器口径出数；scratch 旧量器产物作废。
