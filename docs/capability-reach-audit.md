# 能力触达审计（capability-reach audit）— 唯一总表

> 建立依据：owner 根因追问 2026-12-18（平面嵌入「有管线没开门」事故的举一反三）。
> 本表是引擎能力触达的**唯一登记面**：此后任何新增能力（新布局家族 / 新旗标 /
> 新候选源 / 新证书门）合入时，必须在本表登记「触达路径 + 实证证据」，
> 未登记视同未交付。
> 口径正本：`stdraw/family_rules.py` / `stdraw/cert_gates.py` /
> `stdraw/mode_registry.py` / `stdraw/recipes.py`；
> 规则表口径与 `docs/family-rule-table-v4.md` 一致——R1/R2 仅在**采纳**
> （质量门+采纳门通过）时算触达，拒绝的候选回落既有链、交付字节不变；
> R3/R4/R5 由既有结构链检测器决定交付家族。
> 审计方法与复现命令见 §6；全部结论以 2026-12-18 实测证书为准，无记忆断言。

## 1. 触达状态定义（四态）

| 状态 | 定义 |
|---|---|
| 活跃 | 默认交付路径（`--recipe auto` 即 auto-v2）内可实际交付，有实测证书 fixture |
| 域门控 | 默认路径内但被域条件门控（如 n>10 组合域、非平面图才走 planarized） |
| 仅候选 | 只能经 `--recipe candidate-v1`（opt-in）触达，默认路径零引用 |
| 排除 | 已实现但默认路径与候选管线均不触达，须显式旗标（opt-in）或属研究工具链 |
| 死代码 | 无任何生产/测试/工具消费方 |

## 2. 布局模块总表（22 个）

默认交付路径 = `stdraw/__main__.py` → `recipes.auto_v2` →
`layout_auto.layout` → `mode_registry.MODE_CHAIN`（tier0 规则表 → sym →
bowtie-vertex → spine-wing → column/comb/ring → radial → lens → layered）
→ `PLACE_CHAIN` → 证书门（`cert_gates.MODE_GATE_SETS`，按 placement 换套）。

| # | 模块 | 能力 | 状态 | 触达证据（实测 fixture → 证书 placement/grade） | 处置 |
|---|---|---|---|---|---|
| 1 | layout_auto | 主引擎管线 | 活跃 | 任意输入；全 audit fixture 交付 | 保持现状 |
| 2 | mode_registry | 模式链（数据化） | 活跃 | 全 audit fixture 的 `mode_decision_trace.rules` 逐条命中 | 保持现状 |
| 3 | family_rules | v4 规则表 R1/R2 判据 | 活跃 | tragedycloud-10 → R1；random-n10-i00 → R2 | 保持现状 |
| 4 | axialweblayout | R1 axial-web | 活跃 | tragedycloud-10 → `axial-web` / best | 保持现状（fixture=WorkBuddy n10 语料） |
| 5 | flowgridlayout | R2 flow-grid | 活跃 | random-n10-i00 → `flow-grid` / best；bullwhip-10 → `flow-grid` / uncertified（诚实降级） | 保持现状 |
| 6 | chordlane | 弦通道路由（flow-grid 内） | 活跃 | bullwhip-10 flow-grid 交付链（合并卡实测 2→0） | 保持现状 |
| 7 | ringlayout | ring-cycle | 活跃 | 5-环最小图 / brand-flywheel → `ring-cycle` / best | 保持现状 |
| 8 | columnlayout | column-chain | 活跃 | limits-to-growth(classic) / tragedy-of-the-commons → `column-chain` / best | 保持现状 |
| 9 | comblayout | comb-bilateral | 活跃 | hdd-wide-tickers → `comb-bilateral` / best | 保持现状 |
| 10 | spinewinglayout | spine-wing | 活跃 | classic-cld-growth-and-burden → `spine-wing` / best | 保持现状 |
| 11 | bowtielayout | bowtie-vertex | 活跃 | 双三角共享点最小图 / eroding-goals → `bowtie-vertex` / best | 保持现状 |
| 12 | symlayout | symmetric（共享边 bowtie） | 活跃（触发极窄） | 最小 4 节点 5 边 deg{3,3,2,2} 图 → `symmetric` / best；**51 图语料快照零命中**（条件=恰好 4 核心节点/5 边）；2026-12-18 已出眼判实图（最小 bowtie 语料 → symmetric/best、0 交叉、中轴直线+两侧镜像弧 4，存登记收口卡评论） | 保持现状 + 建议：登记一枚语料 fixture（是否纳入 golden 待 owner 眼判后另卡） |
| 13 | lenslayout | lens-chain | 活跃 | limits-to-growth-4n → `lens-chain` / best | 保持现状 |
| 14 | radellayout | radial（星形 fan） | 活跃 | fan-12 最小图 / longtail-star-07 → `radial` / best | 保持现状。**澄清历史误判**：radial 并非「sweep 从未见」——classic/random 语料检测器校准为零命中（测试电池明文断言），longtail star 语料实际交付 radial |
| 15 | planarized_layout | planarized L1/L2（非平面退化） | 域门控 | longtail-nonplanar-k33 → `planarized` / crossed-certified（--exact 时 cr=1 proven optimal） | 保持现状 |
| 16 | placement | layered 兜底构造 | 活跃 | longtail-star-05 / burden-shift manual replay → `layered` / best | 保持现状 |
| 17 | topology_layout | 声明环骨架布位 | 域门控（n>10 组合候选） | 唯一消费方 = `candidate_layouts.topology_candidate`（portfolio 生成器）；chain13 实测 portfolio 在跑、topology 生成器对无环图返回 None；healthcare 历史曾采纳 | 保持现状（n>10 组合域内活跃；n≤10 组合域不跑 portfolio） |
| 18 | candidate_layouts | n>10 组合候选生成器（graphviz dot/neato、stress、topology、maneuver） | 域门控 | chain13（n=13 layered 兜底）`meta.portfolio` quick_trace 9 候选实跑 | 保持现状 |
| 19 | candidate_pipeline | candidate-v1 候选池管线 | 仅候选 | `--recipe candidate-v1` opt-in；limits-to-growth-4n 实测管线跑通（`meta.candidate_pool` 分析+编排记录），经 incumbent auto-v2 面交付（not-worse-than 守卫） | 保持现状（opt-in 是 owner 既有拍板；默认路径零引用已核实） |
| 20 | structure_analyzer | 候选池结构分析器 | 仅候选 | candidate-v1 管线内（candidate_pool.analysis 实测产出） | 保持现状 |
| 21 | planar（PlanarLayout 平面嵌入） | 平面嵌入布位 | 排除（接入修中） | 默认路径与证书链**零引用**；唯一消费方 = candidate_planar / candidate_layouts（candidate-v1 线） | 接入修复卡在跑（既有裁决，本卡不改）；接入后须回本表登记新触达路径 |
| 22 | symmetrize | 镜像对称后处理 | 排除（opt-in 旗标） | `--mirror-symmetry` 显式旗标（DEFAULT OFF，关闭时输出字节与历史一致）；brand-flywheel 实测旗标可达、诚实 no-op（无 y 保持对合） | 保持现状（opt-in 研究通道是 v0.9.0 拍板） |

## 3. CLI 旗标面（`python -m stdraw layout --help` 实测 16 项）

| 旗标 | 触达状态 | 说明 |
|---|---|---|
| `--outdir` | 活跃 | 输出目录（I/O 参数） |
| `--name` | 活跃 | 图名覆盖，缺省取 DSL 图名（I/O 参数） |
| `--recipe auto` | 活跃（默认） | auto-v2 |
| `--recipe candidate-v1` | 仅候选（opt-in） | 候选池管线，经 incumbent 交付 |
| `--linestyle {straight,arc}` | 活跃 | 默认 straight |
| `--exact` / `--no-exact` | 域门控（需 solver） | k33 实测 cr=1 proven_optimal；无 ortools 时 computed=false 诚实标记 |
| `--from-layout` | 活跃 | burden-shift manual replay 实测 best |
| `--interactive` | 活跃（opt-in） | 拖拽层；证书 delivery 面自述 interactive/drag_layer |
| `--theme` | 活跃 | |
| `--column-order` / `--hub-side` | 活跃 | comb/family 构造提示（AutoConfig 直通） |
| `--allow-oversize` | 活跃（显式越限） | n>15 唯一入口；HARD_CEILING=20；无旗标时 n>15 结构化拒识（refusal.json，exit 3，实测） |
| `--value-pad` | 活跃 | |
| `--pitch` | 降级过渡（deprecated） | 文档明示移除计划，迁移另立 |
| `--no-loop-labels` | 退役 no-op | loop pills 已于 0.10.1 退役，旗标仍解析但无消费方（兼容壳） |
| `--mirror-symmetry` | 排除（opt-in 研究） | 见 §2 #22 |

尺寸门（`limits.py`）：`MAX_LAYOUT_NODES=15`（agent 服务限，超限结构化拒识）、
`HARD_CEILING_NODES=20`（引擎能力上限，须 `--allow-oversize`）。n≤20 硬限不变。

## 4. 候选管线成员（candidate-v1 线，`stdraw/candidate_sources.py` 实测）

- 模板源 7：symmetric / bowtie-vertex / spine-wing / comb-bilateral /
  column-chain / ring-cycle / radial（全部 wrap 既有 detect_*+place_*——
  候选线与默认线共用构造，无第二份实现）；
- 额外源 1：planarized（candidate_planar，内部调 `planar.PlanarLayout`）；
- 锚位先验源 2（S1/S2，检索命中才武装）：anchor_replay / anchor_seeded
  （anchor_prior / anchor_seed）；
- 兜底源 1：layered incumbent。
- 排名/门：m0_gate + candidate_rank_m0 + candidate_selection +
  candidate_orchestrator + candidate_contract + aesthetic_score（标量层）。

## 5. 其余模块（44/66 = 下列 42 + `__init__.py`/`__main__.py` 2 个入口基建）

- **默认路径活跃（30）**：model、dsl、recipes、check、loops、limits、hints、
  render、themes、delivery、routing、visibility、anchors、
  anchor_designations、annotations、edgerules、edgestyle、cert_gates、gates、
  regularity、metrics、repair、textmetrics、legend、order_reports、features、
  timing、crossing_exact、_datafiles、_interactive_js。
- **仅候选（10）**：candidate_contract、candidate_orchestrator、
  candidate_planar、candidate_rank_m0、candidate_selection、
  candidate_sources、m0_gate、anchor_prior、anchor_seed、aesthetic_score。
- **研究/CI 工具面（2，非死代码，有消费方）**：
  - aesthetic_score_v3 → benchmarks/aesthetic/calibrate_v3.py（偏好研究工具链）；
  - rendercheck → tests/ci_checks.py DOM 渲染门 + `python -m stdraw.rendercheck` 手动量测入口。
- **死代码：0 个**（66 模块逐一有消费方或属上表登记面）。

## 6. 审计方法与复现

1. 静态：AST 全量解析 `stdraw/*.py` import 图 + 逐模块 grep 延迟 import
   （`from .x import` / `importlib` 字符串 `_resolve("stdraw.x…")`），
   区分「默认可达 / 仅候选可达 / 零消费方」。
2. 动态：每家族一个最小触发图 + 语料 fixture 跑完整 CLI
   （`python -m stdraw layout <fixture> --outdir <out>`），读
   `certificate.json` 的 `placement` / `grade` / `mode_decision_trace.rules`
   与 `layout.json` 的 `meta`（portfolio / candidate_pool / mirror_symmetry）。
3. 旗标：四个非默认入口各一跑（--recipe candidate-v1 / --exact /
   --mirror-symmetry / --from-layout）。
4. 规则表快照：`tools/rule_rows_snapshot.json`（51 图）为规则行证据；
   注意快照的 `family` 列是规则行命名，**不等于**交付 `placement`
   （如 eroding-goals 规则行 R5/spine-wing，实际交付 bowtie-vertex）。
5. 本轮实测环境：仓库主干工作树（干净），全 fixture 证书存审计 scratch
   （不入库）；复现只需本表 §2/§3 的 fixture 名与旗标。

## 7. 登记纪律（自本表起生效）

新增布局家族 / 旗标 / 候选源 / 证书门合入时，同批更新本表：
触达路径 + 一枚可复现 fixture（名与命令）+ 状态列。无登记 = 未交付。
「排除/仅候选」项的接入或退役须走专门卡（含 fixture/校准依据或留档说明），
不在能力卡内顺手改道。
