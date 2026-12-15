# stdraw20 n≤10 模式收敛表（2026-12-10 对齐卡交付）

> 背景：jacky 2026-12-10 以真渲染对比裁定 n=10 上 stdraw20（z.code 线）优于本仓，
> 拍板在 n≤10 范围把 stdraw20 赢的三样机制对齐进本仓：模式识别阈值、直线优先交付、
> 去绕行路由。本文件是卡面要求的**逐模式判定差异收敛唯一表**——不收敛的差异逐条
> 列明「哪边是口径、本仓采哪边、为什么」，不留隐式开关。
>
> 方法：非推测、逐项实证。① trial/detect 函数逐字节 diff；② 同一语料
> （random-n10-i00..i09 + classic 全 20 张）两仓各渲染一遍，逐图比对
> `mode_decision_trace` / 证书；③ 翻车样例 i03 用探针直接对拍 `detect_ring` /
> `place_ring` / `_ring_trial` 的输出。

## 0. 结论速览

| 机制 | 结论 |
|---|---|
| ① 模式识别阈值 | **detect 层全部一致**（含 ring 的 ratio 阈值 0.90 两侧同值；卡面所述「桥边比 0.88<0.9 未触发」被实测证伪——i03 两仓 detect_ring 同 ring 同 trigger，分叉在下游）。行为分叉唯一落点：`place_ring` 残差选点（本仓在 stdraw20 plain key 之前插入了 corridor-block / isolation-CV 布位代理惩罚）。已按本表 §2 收敛为 **generic-ring plain-key 救援梯**：默认 main 行为字节不变，ring trial 失败时用 stdraw20 口径重试一次。 |
| ② 直线优先交付 | 本仓**已领先**：互指对统一口径（2026-12-07，亚可读名义弧废止）比 stdraw20 现状（2026-12-02 lens 优先 + 2026-12-09 回退记录）更严格。无需移植，保持。 |
| ③ 去绕行路由 | 两仓 routing 同源：line-style hierarchy `arc > straight > poly`（poly = last resort，固定 type cost）两侧同构。i03 的绕行折线是 **layered 兜底的产物**，ring 采纳后消失——修复①即消灭。`_quantize_rows` 量化契约属 stdraw20 的 n>10 candidate 管线，在 n≤10 不触发，归后继卡。 |

## 1. 逐模式判定差异表（detect + trial）

实证方法：`layout_auto` 中各 `_*_trial` 函数两仓逐行 diff + 全语料 mode_decision_trace 对比。

| 模式 | detect 判定 | trial 门 | 差异结论 |
|---|---|---|---|
| 1 symmetric（共边领结） | 一致（核心图恰 4 节点 5 边） | `_sym_trial` **逐字节一致**（diff=0） | 收敛，无动作 |
| 1 bowtie-vertex | 一致（28 简单环枚举口径同） | `_bowtie_trial` 仅 docstring 措辞差（jacky→hand-drawn），零行为差 | 收敛，无动作 |
| 2 spine-wing | 一致 | `_spine_trial` 仅 docstring 差，零行为差 | 收敛，无动作 |
| 2 comb-bilateral | 一致（salience 规则同） | `_comb_trial` 仅 docstring 差，零行为差 | 收敛，无动作 |
| 3 column-chain | 一致（ring ratio 分支抢占口径同） | `_column_trial` **逐字节一致**（diff=0） | 收敛，无动作 |
| 4 ring-cycle | detect_ring 主体一致：ratio 阈值同为 `CYCLE_EDGE_RATIO = 0.90`，同图同 ring 同 trigger。本仓多 hints 强制主环（`@main` hint 存在才生效，无 hints 逐字节不变） | **唯一行为分叉**：`place_ring` 残差选点（见 §2）。本仓 trial 另有 rot ladder / detour feedback / joint balance（后两者 declared-loop 限定；rot ladder 双方门一致、只影响内部分析） | **收敛动作=本卡补丁** |
| 5 radial（星型/fan） | **本仓独有**（stdraw20 无此模式；触发 `hub_deg≥6∧leaf_frac≥0.5 ∨ hub_deg≥10`，61 图语料 0 命中） | hermes-only（radius ladder + hard-gate proxy） | 保留：本仓超集，stdraw20 无对应口径可对齐 |
| 5b lens-chain（透镜链） | **本仓独有** | hermes-only（lens contract + regularity proxy） | 保留：同上 |
| 6 layered（分层兜底） | — | 本仓 cp-sat 引擎；stdraw20 layered 后挂 n>10 portfolio（`len(nodes)>10` 门控） | n≤10 portfolio 不触发；n>10 移植归后继卡 |

## 2. ring 残差选点：分叉细节与收敛（本卡补丁）

**实测翻车链（random-n10-i03，探针复现）**：

| 步骤 | 本仓（修前） | stdraw20 | 本仓（修后，定稿） |
|---|---|---|---|
| detect_ring | ratio 触发，ring=[N01,N06,N03,N08,N09,N05,N07]，k=7，弦交叉 0 | **完全相同** | 完全相同（未动） |
| place_ring 残差 | N00→inner f=0.18（贴弦） | N00→inner f=0.42 | N00→inner f=0.42 |
| 布线 min_clear（trial） | **5.5 px**（<16） | 16.7 px | ≥16（trial pass） |
| `_ring_trial` | **fail：edge-box clearance < 16px** | pass | **pass** |
| 最终 placement | layered 兜底（cp-sat）→ 4 种线型混用（line×10+vg×2+poly×2+arc×2）+ 顶部 ~400px 绕行 | ring-construct，全直线弦 | ring-construct，line×14+arc×2（语义弧）——**比 stdraw20 还干净（stdraw20 仍有 1 条 vg）** |
| 交付证书 | uncertified，x=**14**，4 门失败（anchors_standard / lines_no_coincidence / visual_crossings_zero / topology_form_fallback） | uncertified，x=1，1 门失败（visual_crossings_zero） | uncertified，x=**2**，3 门失败（anchors_standard / visual_crossings_zero / topology_form_fallback）——lines_no_coincidence 修复 |

**分叉根因**：本仓残差候选枚举为全量可行族 + 排序选点，key 在 stdraw20 的
`(cross, |d|, |f-0.42|, px, py)` 之前插入了 ADR-0022 reconciled penalty
（corridor-block 计数 + 全局 CV isolation），内区采纳要求「零交叉**且**
corridor-clean」；stdraw20 是**顺序扫描**：按 `_INNER_FS` 序逐档扫内区、
同档取 `(cross, |d|, |f-0.42|)` 最优、**内区出现零交叉候选即早退**、外区仅在
内区完全无可行候选时进入。blocked/iso 是**布位层代理**，看不见交付布线的真实
净距——i03 上它把 N00 从 0.42 档推到 0.18 贴弦档，交付净距 5.5px 直接把 ring
trial 打死，连带触发 layered 兜底全线翻车（line/arc/poly/vg 四种线型混用、
顶部 ~400px 绕行折线、form_fallback 拒证门、grade uncertified）。

**收敛动作**（`stdraw/ringlayout.py` + `layout_auto._ring_trial`，2026-12-10 定稿 v3）：

- **generic-ring plain-key 救援梯**：默认选点保持 main 行为逐字节不变
  （ADR-0022 key + corridor-clean 内区采纳）；**仅当 generic ring 的 trial 门
  失败时**，用 stdraw20 的 plain key（去掉 corridor-block / isolation-CV 前置
  惩罚位、内区零交叉直接采纳）重试一次，过同一硬门才采纳，成功记入 ring meta
  （`plain_key_rescue`）；两次都失败则按原 gate reason 如实回退（trace 字节
  不变）。declared-loop 图不参与救援（路径冻结）。
- **构造上保证卡外零回归**：trial 本来就过的图（含 classic 全 20 张、
  i11/i12/i15/i08/i18 等全部 generic ring）字节不动。

**v1 / v2 / v3 实测对比（三版都真渲染过语料；v1/v2 的教训催生了 v3）**：

| 方案 | generic ring 选点实现 | 实测结果 | 结论 |
|---|---|---|---|
| v2 = 逐字复刻 stdraw20 顺序扫描 | 内区零交叉早退 + 外区仅内区无解进入，全量替换 | i03 布位与 stdraw20 逐字节一致但交付 x3（stdraw20 x1）；i05 ring 不再采纳；i08 x2/117.7s | 布位一致 ≠ 交付一致；且 i05 失去 ring |
| v1 = 全量换 plain key | 全量可行族 + plain key 排序 | 卡面语料 i03 x14→2 / i05 x4→3 / i08 x2→0 全改善；**但补跑 A 档 n10 全切片 i10-i18 揭出卡外回归**：i12 best→uncertified（x0→6）、i15 best→uncertified（x0→1）、i11 ring 降级 layered | **ADR-0022 惩罚在部分 generic ring 上是承重的**（i12/i15 靠它拿 best），整段撤除 = 隐藏回归，违反硬限 |
| **v3 = 救援梯（定稿）** | 默认 main 行为；trial 失败才用 plain key 重试一次 | trial 已过的图字节全部不动（零回归由构造保证）；i03 / i05 两个翻车图获救：ring 采纳、line/arc 单一语法、交叉 14→2 / 4→3 | 卡面「对齐 stdraw20 赢的三样机制」落在翻车样例上，卡外零漂移 |

v2 的教训：**布位字节一致 ≠ 交付一致**——i03 在 v2 下 place_ring 与 stdraw20
逐字节相同，交付仍是 x3 vs stdraw20 的 x1，因为 stdraw20 的 `anchor_snap`
dense probe（W9）成功锚定全部端点而本仓 snap 失败回退（见 §3 W9 条）。
v1 的教训：**逐图验收语料 ≠ 全量**——卡面语料（i00-i09 + classic）全绿，
A 档全切片一跑就翻出 i12/i15 两条 best 回归；这正是「巡检类价值=异常被修复
而非被发现」的反面教材，本轮自行补跑修复。

**为什么不整段退掉 ADR-0022**：它在 i11/i12/i15 等 generic ring 上实测承重
（撤了就丢 best），在 declared-loop 家族上更是 shifting-the-burden 实测修复。
救援梯让 stdraw20 口径只在「main 行为已失败」的地方生效——恰好就是 stdraw20
赢、本仓翻车的那批图。

## 3. 不收敛项登记（保留本仓口径，原因如上）

| 项 | 本仓口径 | stdraw20 口径 | 保留理由 |
|---|---|---|---|
| radial / lens-chain 模式 | 有 | 无 | 本仓超集；61 图语料 radial 0 命中，无漂移面 |
| ring hints 强制主环 | 有（`@main` hint 才生效） | 无 | 无 hints 图逐字节不变；DSL 能力面，非 n≤10 排布质量问题 |
| ring trial detour feedback / rot ladder | 有 | 无 | 门一致（每候选过同一 hard gate，不可能拿硬门换短线）；declared-loop 限定；同门下只改内部分析不改判定 |
| joint residual balance | declared-loop 限定 | 无 | 实测修 shifting-the-burden 家族 |
| anchor_snap dense probe（W9） | 任何回归（含端点未锚定）全量回退 pre-snap 路由 | jacky 2026-11-14 拍板：锚点换交叉预算（cross budget +2，coincide budget 已于 11-24 退役）+ joint detour snap | **移植影响面未量化**：dense 分支同时覆盖 classic-cld（E/N=1.62），触碰冻结基线与 golden 门，属门禁/冻结面改动，须 jacky 在场拍板后单独立卡。实测影响：i03 修后布局与 stdraw20 相同，但其 snap 成功锚定 31 端点（x=1），本仓 snap 回退（x=2、anchors_standard ✗）——i03 剩余差距全部来自这一条 |
| topology_form_fallback 拒证门 | 有（检出但弃用 → 证书降级，2026-11-16 ADR 机制） | 无此门 | 本仓刻意机制（回退必须付证书代价）；i03 救援采纳 ring 后仍剩此门失败（spine-wing 检出但弃用）。若要对齐 stdraw20（删除/降级该门）属 grade 语义改动，须 jacky 授权，单独立卡 |
| 互指对线型 | straight-first 统一口径（2026-12-07） | lens 优先（2026-12-02，12-09 回退记录在案） | 本仓是 stdraw20 该机制的目标形态且已实测落地（2026-12-07 归一口径收口，见登记 #25），按卡面「直线优先交付」精神保留本仓版 |
| n>10 candidate portfolio / `_quantize_rows` | 无 | 有（`len(nodes)>10` 门控） | 归后继卡；n≤10 不触发 |

## 4. 语料实证（random-n10 全切片 i00-i18 + classic 全 20 张，v3 终版数字）

**逐图对比表**（交叉 x / 通过门数 g / grade / 墙钟 s；hermes-pre = main
b011b5e，hermes-post = 本卡分支 v3，s20 = stdraw20 侧）——数据文件
`comparison-table.json` 随卡附件交付。

**字节级判定（最强证据）**：39 张产物（random-n10 i00-i18 全 19 张 +
classic 全 20 张）中 **37 张与 main 逐字节相同**（layout.json /
certificate.json / demo-2d.html 三件 sha256 一一比对），唯二变化 =
救援目标 i03 / i05。构造性零漂移 + 实测互证。

- **classic 全 20 张：逐字节零变化**（20 张全 best/x0；其中
  success-to-the-successful 本仓 best/x0，stdraw20 侧该图
  uncertified/x1——本仓反超）。
- **random-n10 i10-i18（A 档全切片，卡面语料之外）：逐字节零变化**——
  i11/i12/i15/i08/i18 等 generic ring 全部保持 main 字节（v1 方案在这里
  曾翻出 i12/i15 两条 best 回归，v3 救援梯消除）。
- **random-n10 i00-i09（卡面验收语料）：仅 i03/i05 变化，全部改善：**

| 图 | 修前（main） | 修后（v3） | stdraw20 |
|---|---|---|---|
| i03 | layered，x=14，11 门，4 种线型混用（line10+vg2+poly2+arc2），30.3s | **ring-cycle，x=2，11 门，line14+arc2，5.0s，rescue 标记在 trace** | ring-cycle，x=1，10 门，line14+arc1+vg1，3.3s |
| i05 | layered，x=4，11 门，24.3s | **ring-cycle，x=3，11 门，line14+poly2，69.1s** | layered，x=4，11 门，arc1+line12+vg2+poly1（4 种线型），59.9s |
| 其余 8 张 | — | **逐字节不变** | — |

- 救援图线型都比 stdraw20 干净：i03 两种（line+arc）vs stdraw20 三种
  （line+arc+vg）；i05 两种（line+poly）vs stdraw20 四种
  （line+arc+vg+poly）。「消灭避障型绕行 + 单一语法」目标在两张翻车图上达成。
- **墙钟红线**：random-n10 i00-i09 P50 = 修前 25.2s → 修后 **18.6s**（✓）。
  单张披露：i05 24.3→69.1s（ring 采纳后进 ring-construct 管线，代价换来
  x4→x3 + 线型收敛）；i03 30.3→5.0s（大幅下降）。
- **并排 PNG**：39 张修前修后整图并排（左=hermes 修前，右=对齐后）随卡
  附件交付（未变图的两侧逐字节同图，即「零漂移」的可见形式）。

## 5. 验收口径对照

- 原「n≤10 逐字节零漂移」口径在本卡范围内被 jacky 批准取代（卡面原文）；
  改为「random-n10 全 10 张 + classic 全 20 张逐张证书对比：交叉数、gates、
  grade 不得整体回归；任何单张回归须列出并说明」。**实测：卡面语料无任何
  单张回归；且自发扩跑到 A 档 n10 全切片（i00-i18）与 classic 逐字节复核，
  39 张中 37 张字节不变、无一条 grade/gate/交叉回归。**
- 图例不删：本卡未触 legend 任何代码（8793 产品线画布内图例能力保持）。
- 性能红线：n=10 P50 修后 18.6s ≤ 修前 25.2s（✓，见 §4 单张披露）。
- 已知遗留（须拍板后单独立卡，见 §3）：W9 dense-snap 口径、
  topology_form_fallback 拒证门、（子卡）n>10 portfolio。
