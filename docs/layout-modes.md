# 布局模式与美学口径（v0.7.1）

> Engineering doc, maintained in Chinese — English edition (self-contained):
> [layout-modes.en.md](layout-modes.en.md)

> jacky 2026-11-05 全图审查定调（最高优先设计原则）：
> 「如果方框排布能有规律，那么就尽量形成规律，比如纵向对齐一列，比如圆形回路。
> 线尽量配合方框的排布来画。规律让图形更好看，也更好理解。」
> 「所有的回路应该尽量把回路上的方框跟环路的开头靠近，形成一种圆环的感觉。」
> 「部分线相交可以接受，因为排布有规律、秩序和优美更加重要。」

## 模式选择（确定性图论度量，优先级从高到低）

| 优先级 | 模式 | 触发判定 | meta.placement |
|---|---|---|---|
| 1 | 领结对对称（共边） | 核心图恰为两个三角形共享一条边（4 节点 5 边，度序列 {3,3,2,2}，度-3 节点相邻） | `symmetric` |
| 1 | 领结共点对称（美学 v3） | 枚举简单环（长度 ≥3，规范形去重）恰 2 个、两环恰共享 1 个节点、两环并集=全部非孤立节点（与共边领结拓扑互斥：5 节点 6 边） | `bowtie-vertex` |
| 2 | 纵柱+翼位（v0.7.1） | 中枢对（公共邻居 3≤W≤4 的有向边，平局：声明环共现多→规范形小）+ rest 次级簇非空可配对 + 主链长度占比 ≤0.5（详见下节） | `spine-wing` |
| 2 | 双侧梳状（v0.7.7，宽卡 v0.7.8） | 恰两个非相邻 hub，邻居集相同且等于公共源集 S（|S|=m≥3）；其余核心节点为挂在源上的森林（每棵恰含一个源）；comb 源列长 > column 最优 spine 长才抢占纵列；ring ratio 分支在 best k≤4 且 detect_comb 命中时拒绝进入（详见下节） | `comb-bilateral` |
| 3 | 纵列（长链/少环） | 3≤n≤12 ∧ 最长简单回路 3≤k≤4 ∧ k<n（主环小 → 主链感强；k=n 的大环归环形；环形 pure-cycle/ratio 触发者不进纵列） | `column-chain` |
| 4 | 环形 | 纯环 / 主环覆盖 ≥n-2 / 环边占比 ≥0.9 ∧ k≥5 或覆盖全图 | `ring-cycle` |
| 5 | 放射（星型/fan） | `hub_deg≥6 ∧ leaf_frac≥0.5 ∨ hub_deg≥10`（hub=度最大节点，平局取 id 序小者；leaf_frac=deg-1 叶占比；详见下节） | `radial` |
| 5b | 透镜链（纯二环图） | 存在互指对 a<->b ∧ 去重互指对后的简单图为森林（不存在长度 ≥3 的回路）∧ 2≤n≤12 ∧ 每节点至多属于 2 个互指对（详见下节） | `lens-chain` |
| 6 | 分层（既有路径） | 其余（链/树/大图等） | `layered` |

每个新模式带**试验闸门**：构造排布后跑同一布线器复核硬门代理（交叉≤2、
压线=0、净距≥16、锚点平滑、互环分离、卡距≥16），任一不过**静默回退**
下一优先级——回退路径输出与不触发的图完全一致（负例逐字节不变；
例外：命中反向形态门的模式——radial 自 2026-11-15、spine-wing/ring-cycle
自 64fa7db——回退时落 `form_fallback` meta + 拒证门行，字节随 B 面漂移，
见「静默回退审计」与「反向门扩权后的翻转面登记」节）。

### 模式决策链留痕（mode_decision_trace，ref-scrubbed）

上面的确定性优先级链可审计：每次自动布局在 `meta`（layout.json）与证书
（certificate.json，同名字段）记录 `mode_decision_trace`：

- `rules`——按求值顺序逐条记录：规则名、优先级、是否命中、**命中/不命中
  的结构性依据（带实测数字）**、试验闸门结果（pass / fail / 不适用）；
  被更高优先级抢占的规则如实记「detected, but not adopted / trial not run」。
- `fallback`——是否走了分层兜底及原因。
- `legacy_band_exemption`——v0.7.2 基线带外遗留的登记豁免：增强式中带
  重锚与互指直线重布线通道仅 spine-wing 启用，其余引擎按 CI
  `BASELINE_BAND` 锁表保留登记基线带内比例；该豁免逐图披露，不再静默。
- 手动布局（--from-layout）不进链：`manual: true`、`rules: []`——布线
  硬门照常复核，如实评分。

评审报告（2026-11-09）第 5 条「触发决策日志」建议的落地：降低触发式模板
黑盒感，证书读者可直接看到「哪条规则命中、为何命中、豁免是否触发」。

### 放射排布（radial，星型/fan hub 居中辐条，2026-11-15；同日手拉校准修订）

一个节点发出多条线、其余方框基本只有一条线（jacky 2026-11-15 设计指令：
「让其他方框围着多条线的方框」）的星型/fan 图走 hub 居中放射：

- **触发判定（纯拓扑、布局前、无 RNG）**：`hub := 度最大节点（平局取
  id 序小者）`；`radial := hub_deg≥6 ∧ leaf_frac≥0.5 ∨ hub_deg≥10`。
  语料安全边：全语料 max_deg=8；deg≥6 hub 的 worst leaf_frac=0.167
  ——61 图全量 0 命中，非星型图结构性零漂移（detect_radial 0/100 实测）。
- **几何（手拉校准后）**：HUB 居画布中心；全部 hub 邻居按声明序绕方位角
  均分整圆（起始 −90°，2px 网格取整），每叶一条直辐条。单环半径 =
  **盒感知最小半径**（`min_ring_radius_box`）：每个相邻方位角对按矩形
  rect-gap 口径（max(gap_x,gap_y) ≥ PACK_GAP=8px）+ hub 净距闭式求解
  最小均匀半径——不再用旧弦长口径（旧口径无视卡片朝向，fan-d17 给出
  414px，比手拉真值长 46%）。实测：fan-d12 r=192（手拉均值 227）、
  fan-d17 r=303（手拉均值 282，引擎仍比手拉更均匀对称）、fan-d20 r=334
  （无手拉真值，按同口径外推）。整族 n≤20 单环交付，**不再拆双环**；
  双环交错指派代码仅作超界回退保留（现族内休眠）。
- **设计真值（手拉 fixture）**：fan-d17 手拉即 17 卡单环（半径
  239–310px 连续调制，横宽纵窄的弧长均匀椭圆近似）——「k≥17 双环
  数学不可行」的原型结论**作废**（bind 的是弦长口径不是几何）；fan-d12
  手拉为单环 179–272px 半径调制。两份 fixture 原样存
  `benchmarks/manual/`（2026-11-15 手拖导出），正本唯一，测试从文件
  推导期望不抄坐标。fan-d20 未拖（「懒得拖」），按外推口径如实标注。
- **试验闸门**：全部 hub 辐条必须为直线（radial 契约）+ 统一硬门代理，
  卡距腿按手拉打包下限复审（RADIAL_MIN_PAIR_GAP+2=8px，其余模式保持
  cfg.min_gap 原口径）；不过则半径 +2px 阶梯重试（≤30 步，确定性），
  仍不过回退分层——**但回退不再无代价**（见反向门）。
- **证书形态门（metrics/check/ci_checks 三处同口径，radellayout.
  form_metrics 单一来源，阈值全部由两份手拉 fixture 实测反推）**：
  `radial_hub_center_le_2px` + `radial_centroid_dev_le_24px`（HUB vs
  环卡质心，手拉实测 18.9px 上界）+ `radial_azimuth_cv_le_050`（手拉
  实测 0.486——旧 0.05 口径连手拉样本自己都会拒）+
  `radial_radius_cv_le_015`（手拉 0.122）+ `radial_long_edge_rate_zero`
  （>2×中位边长的边占比，手拉=0）+ `radial_min_gap_ge_pack_floor`
  （≥6px，手拉最小卡间隙；径向族替代 min_gap≥16）+
  `radial_total_edge_fit_le_125`（均辐条长 ≤1.25× 闭式最小半径，「保证
  上述条件时所有线加起来最短」的数值化）。对拍验收：两份手拉布局在
  全部新门下 PASS（测试 test_radial_manual_calibration 固化）；留出
  验证 fan-d16/star-mixed/hub-chain 同门不误伤。
- **反向形态门（2026-11-15 追加拍板）**：radial 检测命中但试验闸门
  失败 → 回退分层时 meta 记 `form_fallback`（模式+原因），证书
  **拒证降级**（grade=uncertified + `topology_form_fallback` 门行），
  永不因几何卫生干净而 best——形态错位先于一切卫生指标。

### 透镜链（lens-chain，纯二环图）

**消费方（广度冻结 triage，2026-11-25）**：回路上只有二环（互指对 a<->b）的图——
CLD 经典的「增强回路 + 调节回路共享一个变量」族（limits-to-growth、
success-to-the-successful 等）。除本层外各结构层全部要求存在长度 ≥3 的回路
（完整模式链 symmetric → bowtie-vertex → spine-wing → comb-bilateral →
column-chain → ring-cycle → lens-chain → 分层），本层加入前这类图一律落到
分层路径：44px 卡上互指双方的连接点挤在边框
中点附近，透镜被压成近直线，间距规整度过不了门。实测（文档原图 4 节点
limits-to-growth）：分层路径 `uncertified` 11/12，唯一 FAIL = spacing CV 0.387 >
0.35，~7.3s。调分层 / 构造式摆位满足不了「每个二节点回路自成一圈 + 间距规整」，
故按 triage 新增本结构层。

**判定**（`stdraw/lenslayout.py: detect_lens_chain`）：2≤n≤12；互指对按声明序；
互指对去重后的简单图必须是森林（出现任何长度 ≥3 的简单回路 → 不触发，交给
既有结构层）；每个节点至多属于 2 个互指对（三条透镜共点没有模板）；链从端点
（只属 1 个互指对的节点）出发按声明序走出（B_i == A_{i+1}）；其余节点按 BFS
挂到最近的链节点上（pendant 树，`parents` 记父节点）。

**摆位**（`place_lens_chain`）：每个互指对摆成一个**透镜**——两框沿链方向相对、
边到边 `LENS_GAP`=150px，两条有向边构造为 Q 弧、分别鼓向弦的两侧（弧顶偏移
= `LENS_K`/2 × 弦长 = 0.16 × 弦长），每个二节点回路读作一个闭合「圈」。链在每个
共享节点**右转**（E→S→W→N），相邻透镜互相垂直、不争抢同一段边框。pendant
节点挂在父节点**同一行**的外侧（边到边 `LINK_GAP`=48px，行距保持均匀）；多条
互指链竖向堆叠、左对齐，全部坐标吸附 24px（x）/ 2px（y）栅格。

**锚点口径**（16 标准锚点集，见下文）：水平透镜（弦沿 x）用相对的**角锚**
（ne/nw 对 se/sw；44px 卡上 golden 对的两条弧在框边 7.6px 内挤成一股）；竖直
透镜（弦沿 y）用相对的 **golden 锚**（东弦 s-g1/n-g2、西弦 n-g1/s-g2；角锚会让
透镜比方框还宽，且共点节点处会被水平透镜的下弧同时占用而交叉）。弧侧规则：
由对中先声明节点出发的边走行进方向的左侧（屏幕坐标），反向边走右侧——只取决于
声明序，确定性。

**交付**：`lens-construct` 引擎**全图按构造交付**——透镜对 = 上述弧对；每条非透镜边
= 一段直线（`link_line`：沿主轴相对的两个标准边中点锚，如 cap 的 "w" → lim 的
"e"），所有端点落在 16 标准锚点集上。交付层的 anchor_snap / lens_joint_reassign /
mutual_arrival_flip 通道对本引擎整体跳过：它们把到达角重导到边框法向，会把竖直
透镜压成 5–7° 的近直线（anchors_smooth 失败；探针实测弧顶控制点 469.8→377.2）。
coincide_reroute / midband_reanchor / fan_spread 本就不触碰 constructed 路由。

**试验闸门**（`layout_auto._lens_trial`）：`_constructed_gates(anchor_band=3.75)`
（= 证书 anchors_standard 的容差；其余 trial 仍用 0.75）+ 规整度代理（spacing CV
≤0.35、24px 列吸附 ≥0.6、行距均匀）全部通过才采纳；任一不过静默回退分层路径，
负例逐字节不变（本模式没有反向形态门，不入 `_FORM_FALLBACK_MODES`）。含孤立节点的
图不进本层（证书 spacing CV 计入停车节点、闸门代理不计——口径对齐前保守放行给
分层）。

**证书口径**（placement = `lens-chain`，14 门）= 分层规整集（`cv_le_035` /
`pitch_uniform` / `column_snap24_ge_060`）+ 透镜合同两门 + 通用硬门：

- `lens_pairs_closed`：每个互指对的两条边都是 Q 弧，且**鼓度**（弧顶到弦的距离 /
  弦长，`gates.arc_bulge`）≥ `LENS_BULGE_MIN`=0.15，且两条弧鼓向弦的**异侧**——
  构造透镜 = 0.16（`LENS_K`=0.32，下限 0.15 之上留余量）；被压平的透镜 ≈0.01，不算圈。
- `lens_pair_min_sep_ge_12`：两条弧最小间距 ≥12px。
- 指标：`lens_pair_min_sep`、`lens_pair_min_bulge`。check.py 第 9 门同口径。
- `rowY` = 实际交付行（本引擎不做二次平移）；`pitch` = None（行距由 card_h +
  `LENS_GAP` 决定，不是 cfg.pitch）。

**互指对闭环合同（非 lens 引擎；2026-11-26）**：lens-chain 之外的模式（ring-cycle /
column-chain / radial / spine-wing / comb-bilateral / symmetric / bowtie / 分层兜底）里，互指对
a<->b 原按「两条分离的直线」交付——`mutual_pairs_separated` 只要求两线相距 ≥4px，于是两节点回路的
往返线成了一对平行线（limits-to-growth R1 宽/弦 0.10），甚至相隔 4.5–7.3px 的叠线
（fixes-that-fail）。现由交付层修复道 `Router.mutual_lens_construct` 把每个互指对按 lens-chain
同一配方重建成双弧透镜（两弧鼓度 ≥ `LENS_BULGE_MIN`、异侧、相距 ≥ `LENS_PAIR_MIN_SEP` = 12px；
锚变体按序试：水平对长弦（≥98px）先角锚——44px 卡两端相距 38px，短弦先金锚，金锚两尖端不足
12px 时回角锚；竖直对先 N/S 金锚（尖端 21px）再角锚；某变体的锚被其它边占着或过不了门就试
下一个变体），逐边过 `LENS_CONSTRUCT` 门（压框单调、同胞交叉单调、到达角、两线相距 ≥12），全部
变体被拒才恢复原线（字节不变）并逐变体记原因（`status: blocked` / `claimed`，`reasons`）。证书新增硬门 `mutual_pairs_closed`：从交付几何重读
（不读修复道的自报），两线都是 Q 弧、鼓度 ≥0.15、异侧、相距 ≥12px 才算闭环；弦与轴的倾角 >
`lens_tilt_max_deg()`（≈37.4°：由到达角下限 20° 与每弧鼓度 0.16 推出，再斜的弦构造不出
`LENS_TILT_MAX_DEG`（routing 模块常量，默认 `None` = 上述推导上限）设成数值即收窄重建范围：弦倾角大于它的互指对保持原交付的平行线并记 `tilt` 豁免（如 20.0：只放过近水平的对）；证书侧按同一函数取值复量。
到达角合规的弧）的对按 `tilt` 豁免，证书按节点中心与各锚变体的弦重新量倾角、复现不出即判不过；修复道跑过并被门
拒掉的对（`blocked` / `claimed`，带逐变体原因）与 `frozen` / `designated` 一样记入
`mutual_pairs_exempt`——如实记账的未透镜化，不扣 grade；门只抓「交付了非透镜互指对却没有修复道
记录」与「自报闭环 / 豁免但几何复现不出」；
箭头法线通道（`mutual_arrival_flip`）已交付的**细透镜**（两弧异侧、相距 ≥12、四个箭头都在
法线 10° 内——胖透镜的端切线天然偏离弦 32°，做不到这个合同）记 `slim`、原样保留，证书按
交付 ctrl 复量到达偏差后同样算闭环；
`lens-chain` 模式记 `N/A`（其透镜在路由前构造，由 `lens_pairs_closed` 承担）；无互指对的图
门恒为 true、`layout.json` 不出现 `meta.mutual_lens`。指标：`mutual_pairs_closed_count` /
`mutual_pairs_exempt` / `mutual_pairs_open`；`meta.mutual_lens.pairs[]` 逐对记锚变体、
`status`（`lens` / `slim` / `built` / `tilt` / `claimed` / `blocked` / `frozen` / `designated`）、
`closed`、`sep`、`chord`、`width_over_chord`、`reasons`。
实测（金标准集）：fixes-that-fail problem↔fix 两条平行线（相隔 4.5–7.3）→ 透镜相隔 38px、
宽/弦 0.54；limits-to-growth action↔state 宽/弦 0.10 → 0.41；growth-and-underinvestment
limit↔performance 折线绕行 1.68 → 弦 42px 双弧（绕行 1.07、宽/弦 1.2）；shifting-the-burden
两条环对角线（角锚弦倾角 68°）如实豁免。实现约定见 `docs/routing-gates.md` §9。

**实测**（2026-11-25）：limits-to-growth 4 节点原图 `best` 14/14、spacing_cv 0.132、
净距 76.7、两透镜鼓度 0.30、~0.4s（分层路径 uncertified ~7.3s）；
2026-11-26 视觉验收返修把透镜收窄（`LENS_K` 0.6 → 0.32）：同一图鼓度 0.16、透镜宽/弦
0.84 → 0.56，门 15/15 不变；对称角锚的两端间距（44px 卡 = 38px）决定了宽/弦的下限
≈ 0.30 + 38/弦长，再窄只能拉长弦（`LENS_GAP`）或改锚点口径；
success-to-the-successful 由分层 3 行改为两透镜竖排：`best` 14/14（原 12/12）、
spacing_cv 0.0（原 0.022）、最小卡距 144（原 36）、净距 122（原 44）。金标准其余
7 图逐字节不变。回归测试 `tests/test_lens_chain.py`；CI 把 4 节点原图列入
`AUTO_EXAMPLES`（auto 门集 = `LENS_HARD_GATES`）。

### 静默回退审计（2026-11-15 全形态排查；2026-11-17 按 64fa7db 双腿 sweep 勘误）

「试验闸门失败→静默回退」路径全档排查（跑通全部 100 张语料图实测；命中
清单 2026-11-17 按 64fa7db 的 42 图双腿 sweep 逐文件 sha256 实测勘误——
23 图漂移/18 零漂移，证据 diff_full.json 逐图 `fallback_after` 的
mode_decision_trace）：

| 形态档 | 语料实测命中-失败-回退 | 处置 |
|---|---|---|
| radial（星型/fan） | 0 命中（detect_radial 0/100） | **反向门生效**：命中即封住静默回退（回退=拒证降级），本卡落地 |
| spine-wing（纵柱+翼位） | 检测命中 8 图（random-n10 i00/i01/i03/i06/i08/i11/i14/i18）→trial 失败；**最终 layered 4 张 = i00/i01/i06/i14**（勘误：原载第 4 张 i03 有误——i03 最终交付 ring-cycle 携 spine 弃读，layered 第 4 张实为 i14）。i03/i08/i18 最终交付 ring-cycle；i11 等级翻转见下节 | 原载「维持现状、登记待裁决」→**已裁决落地**：64fa7db 反向门扩权（`_FORM_FALLBACK_MODES` 含 spine-wing），回退不再静默——meta 落 `form_fallback` + 证书 `topology_form_fallback` 门行 |
| ring-cycle（环形） | 检测命中→trial 失败→**最终 layered 实测 7 张**（random-n10 i01/i04/i05/i06/i07/i12/i14；勘误：原载「6 图」却只列 5 id，自相矛盾——漏 i12，实测 7） | 同上，64fa7db 反向门扩权（`_FORM_FALLBACK_MODES` 含 ring-cycle） |
| symmetric/bowtie/column/comb | 0 命中-失败 | 无回退路径 |

裁决依据记录：jacky 2026-11-15 反向门拍板的点名对象是星型/fan
（「一个方框有多条连线……那它就在中间，其他方框围着它」）；spine-wing
与 ring-cycle 的回退在 random 语料上是既有已交付形态，扩权降级与
A 档零漂移硬限抵触，按冲突协议回 jacky，不自行变通。**2026-11-17 手拉真值
形态电池落地（commit 64fa7db）**：实测反推 ring 电池阈值
（jacky 亲手好环 brand-flywheel chord spacing CV=0.0802/模板偏差 0.1197
被旧 0.05 门拒证；自由手拉环上界 random-n10-i05 CV=0.4626/偏差 0.6922），
新门 RING_SPACING_CV_MAX=0.50 / RING_TEMPLATE_FIT_MAX=0.70 单一来源
ringlayout.py（metrics/check/ci_checks/tests 四处同源）；spine 2px 构造带
实测核验不扩带（random-n10-i00 手拉 spine 轴差 115px/中线差 172px，
非构造几何走角色分组等价通道）。

### 反向门扩权后的翻转面登记（2026-11-17，版本收口前置）

**字节面 vs 等级面（勘误原「通用降级会翻转这些图的证书」表述）**：8 张
最终 layered 声明面（i00/i01/i04/i05/i06/i07/i12/i14）在 64fa7db 之前已全
uncertified——反向门翻转的是**字节**（form_fallback meta +
topology_form_fallback 门行；cert/demo/geometry_report 三文件，42 图双腿
实测 23 图漂移），**不翻转等级**。A 面 ring 门行改名 le_005→le_050/le_070
（7 classic best：arms-race/brand-flywheel/debt-spiral/fishing-collapse/
induced-demand/soil-erosion/success-to-the-successful + i02/i13/i15/i17
uncertified ring）同样等级全不变。

**唯一等级翻转 = random-n10-i11：ring-cycle best→uncertified**（spine
检测命中但 trial 弃读，反向门裁定形态错位先于一切卫生指标）——存量证书
再生属版本收口卡，须 jacky 在场批复或改判（改判选项：B 面只记 meta 不
降级），本档与常规改动均不得自动翻转存量等级。

### 单节点零交叉邻域重定位（ring-cycle 后处理，2026-11-13）

ring-cycle 图在**冻结的主环选择 key** 下仍带弦交叉时（选择 key 本身不动，
D3 仍待拍板），生成侧「≤2 即满意」与验收侧 `visual_crossings_zero` 硬门
目标不一致：引擎交出一张「自己认为合格、证书判不合格」的图。后处理在
放置完成后、布线前补一个**单节点邻域搜索**：

- **邻域** = 把恰好一个环节点降级为环内 residual（即用户「把一个框拖进
  中间空位」的动作），剩余 k-1 个环节点经 `place_ring` 重拟合为正
  (k-1) 边形（半径自适应照旧；槽位角旋转偏移 ±8/16/24/32/40° 为第二
  试验维度——规整度门（等距 CV / 模板拟合）旋转不变，只重塑布线几何）。
- **采纳条件（硬约束，零回归保证）**：仅当两条交叉口径（图论 crossings
  与含扇对的 visual crossings）**同时降到 0** 且全部硬门代理（压线、
  净距、锚角、互环分离、卡距、16 锚成员、线-线重合）经完整交付链探针
  复核仍全过才替换坐标；否则原坐标原样返回，逐字节不变。
- **可观测**：采纳时在 `mode_decision_trace` 记
  `post_layout_reposition`（节点 id、位移 Δx/Δy、旋转角、前后环长、
  前后两条交叉口径、位移节点清单、采纳理由）；**未触发/未采纳不落任何
  键**——no-op 永不写字，全语料零漂移是构造性事实。
- 触发（免费、组合量）：选中主环 `chord_crossings > 0` 且 k≥4；健康图
  （交付即 0/0）一次探针即返回，不进搜索。
- 确定性：候选序 =（弦交叉数, 环序），旋转阶梯固定序，同分按
  （净距、卡距、候选序）择优；无 RNG。

### 纵列模式（column-chain）

- **主链（spine）选择**：候选 = 声明环 ∪ 图论枚举回路，按「环长最大 →
  负边数最少（全正增长回路优先当主链）→ WL 结构色签名 → 声明优先 →
  规范形」确定性选优；起点 = 结构最显著节点（WL 色 → 度），方向 = 有向边
  跟随数多者。
- **排布**：主链节点沿中央纵列对齐一列（x=列轴，y=top+i·pitch）；
  支路（残节点）挂主链近邻侧（右列优先，整组放置不拆组）；孤立节点停
  顶部停车带。
- **主链闭合边**（last→first）：构造为**左侧大弧**（二次贝塞尔；控制点按
  「t=0.5 鼓出=|ctrl−弦中点|/2」解算到最左障碍外 clear+4px，逐框验证用
  check3 同口径的 step=4 加密采样——稀疏采样会漏检端部高曲率的弦切效应）。
- **主链跨行弦边**（|行差|≥2）：构造为**右侧大弧**（与闭合弧对侧）；
  不可行（多弦互撞等）回退 Router 候选池。
- 证书规律性门：主链列轴偏差 ≤2px + 主链行距恒等（支路半行/整行偏移
  不计入行距门）；行对齐率/列吸附对纵列不适用（如实 null）。

### 纵柱+翼位（spine-wing，v0.7.1）

> jacky 亲手拉了 classic-cld-growth-and-burden（增长极限×转嫁负担）手动布局：
> 中央纵柱 adopters(顶)/rate(底) 严格垂直压画布中心线（x 差 1px）；左翼
> word/potential 与右簇 crowding 压同一水平中线（y 完全相等）；右上
> quickfix / 右下 sideeffect 近镜像（x 差 6px）；fundamental 右下内侧与
> rate 同行。本模式把该「纵柱+中线翼位」审美基准写死为确定性规则
> （正本 `stdraw/spinewinglayout.py`）。

- **触发判定**（确定性拓扑度量，全部满足才触发）：
  1. **中枢对（spine）**：公共邻居数 W 满足 3≤W≤4 的有向边（平局：声明环
     共现数多者 → 规范形 (u,v) 小者）。经典 CLD 的「rate→adopters」型扩散
     中枢对天然胜出（classic-cld W=3，其余语料最高 2）；
  2. **翼位（wings）**=中枢对公共邻居（各与中枢对构成一条 3-环），**rest
     次级簇**（除 spine∪wings 外的核心节点）非空且 ≤6、全部邻接 ⊆
     spine∪wings∪rest（无外挂——双轴可构性；limits-to-growth 同构 spine
     但 rest=0，属纯增长核不触发）；
  3. **主链长度占比** = |spine 节点| / |核心节点| ≤ 0.5（紧凑中枢对；
     长链形态归 column-chain）；
  4. **rest 可配对**（镜像可构性）：优先配「共享声明环」的 rest 对
     （样本 quickfix/sideeffect 同属 R2），其余按限制邻域键配对，落单 ≤1。
  - 优先级链位次：bowtie-vertex → **spine-wing** → column → ring-cycle
    （本节表格）；**纯简单环仍走 ring-cycle 零漂移**（纯环族 W≤1 天然
    不命中）。
  - 19 图语料 sweep 实测（v0.7.1）：仅 classic-cld-growth-and-burden 命中；
    bowtie 三张 W=1、共边领结两张与纵列族 W≤2、纯环族 W≤1 全部不命中；
    其余 18 张 layout.json 相对 base c4cd7ec 逐字节零漂移。
- **排布**（构造约束——对拍样本相对几何，**非全局目标函数项**）：
  - 纵柱：中枢对沿布局轴 x=0 严格垂直，head 上 y=−Hs、tail 下 y=+Hs，
    Hs=2·(card_h+GAP)=160（样本纵柱半距 160）；head/target 在上是
    「原因向上生长」的样本方向；
  - 中线翼位：翼位全压 y=0 水平带。**rest 簇锚翼**（对 rest 邻接最多者，
    样本=crowding）放右侧最近位；其余翼按（回路 kind R<B<其他 → 规范形）
    排序放左侧、由内到外（样本：word 内 / potential 外）；
  - rest 镜像对：共享声明环对同列上下镜像 ±(card_h+GAP)=±80（样本 ±82 的
    理想化，误差 0px）；落单者右下内侧 y=+160（与 tail 同带，样本
    fundamental y=532 vs rate 534）；全部坐标取偶（2px 网格）。
- **布线**：纵柱边构造竖直直线（顶卡底边中点 → 底卡顶边中点，构造式注入
  不走候选池）；其余边走同一 Router 候选池（直线/弧线一等；互环对
  crowding↔quickfix / crowding↔fundamental 走 Router 互环走廊 ≥4px 分离）。
- **试验闸门**：复用 `_constructed_gates`（压线/净距/锚点/卡距/互环分离/
  交叉≤2），不过静默回退（2026-11-17 起 spine-wing 在 `_FORM_FALLBACK_MODES`
  反向门扩权内：回退不再静默，落 `form_fallback` meta + 拒证门行，见
  「静默回退审计」节；本节切口期的 classic-cld 等存量交付不受影响）。
- **证书规律门（等价门）**：对纵柱+翼位形态，ring 的等距/模板拟合口径
  （2026-11-17 手拉校准后 CV≤0.50 / 模板拟合≤0.70，见 ringlayout.py
  单一来源）的等价口径为——**纵柱 x 对齐 ≤2px + 翼位中线贴靠 ≤2px + 镜像对
  误差 ≤2px**（classic-cld 实测三者全 0px；交叉为软目标报告项；确定性由
  CLI 双跑逐字节一致承载）。本步只对 classic-cld 一张切口径，其余 ring 图
  零漂移可回归验证。
- 同构一致性：与 limits-to-growth 共享 {rate, adopters, word, potential,
  crowding} 子骨架但 rest=0 不触发——「增长核 vs 增长+负担全图」由 rest
  判据天然区分。

### 双侧梳状（comb-bilateral，v0.7.7；宽卡两档 fan v0.7.8）

> ground truth = jacky 手拉的 HDD 供应链图（K_{5,2}+pendant）：源点单列
> 严格同轴、双 hub 镜像槽位（列中行）、全部 hub 边直线扇形、列内边垂直。

- **几何**：源+pendant 单列（x 同轴偏差 0）、hub_y 取列中行、双 hub 关于
  列轴镜像（中心镜像误差 0）；hub_dx 下限 = max(200, (列内最宽卡+hub 卡)/2
  + 16 + 110)。
- **两档 fan 实现（v0.7.8）**：
  - **tier-0（窄卡，v0.7.7 语义不变）**：hub 边走布线器候选池
    border_point 锚点，hub 半跨 24px 步进加宽括号（≤16 步）找可行窗。
  - **tier-1（宽卡，8777 双 ticker 级）**：宽卡（hw≫hh）时中心射线几乎
    总从上/下边出锚，近水平扇线在水平边上的出射角恒 <20°，而加宽只会更
    平——净距要宽与锚角要窄互斥，tier-0 窗恒空。此时 hub 边改为**贴面
    竖边锚点构造直线**：中心连线在两卡贴面竖边的截点（带内钳制
    ±(hh−3)，2px 网格），hub 侧锚点按源行序固定槽序做 1D 展开
    （≥FAN_SEP_MIN=8px，防堆叠且保序=扇线两两不交的充要条件），线整体
    活在列带两侧的空走廊内（净距结构性成立，近水平线⊥竖边≈90° 出射
    角）；走 constructed 注入通道交付（kind=line，冻结于
    coincide/midband/fan_spread），试验闸门对全边集复跑统一硬门；
    meta.comb.fan="facing-border" 标记。两档都耗尽才抛 InfeasibleComb
    静默回退分层。
- **门集（metrics/check/ci_checks 三处同口径）**：column_axis ≤2px +
  column_pitch 恒定 + hub 中心镜像 ≤2px + hub_edges_straight + 通用硬门；
  CV 为结构性报告项不作门。

### 领结共点对称（bowtie-vertex，美学 v3）

> jacky 亲手拉了 wage-price-spiral 手动布局：共享节点居画布正中心、两环其余
> 节点放四对称位，全图上下左右轴对称——v0.6.0 引擎误判成 column-chain，
> 「拓扑该决定布局」。本模式把该审美基准写死为确定性规则。

- **触发判定**：枚举无向简单环（长度 ≥3，规范形去重）——**不用声明
  loops**（声明表混 2 节点伪环、漏派生环：#11 声明 2 实 3、#18 声明 3 实 6）；
  恰 2 个环 ∧ 两环节点集恰共享 1 个节点 ∧ 两环并集 = 全部非孤立节点
  （存在环外悬挂节点时保守不触发）。语料命中：{eroding-goals,
  shifting-the-burden, wage-price-spiral}。**不误伤**：08/10/17 虽也只有
  2 个简单环，但共享 2 个节点（共边型），判据天然排除。
- **排布**：共享节点居画布中心（布局层轴 x=y=0）；两环各占一个半平面
  （第一环上/第二环下，环序按 kind R<B<其他 → canon 序）；环上其余节点
  放同半平面水平行左右镜像位（同 D、同 H → 全图严格镜像，镜像轴误差
  门 ≤2px，实测 0px）。左右指派 = 从共享节点沿「有向边跟随」方向遍历环，
  后继放左、次后放右（对拍样本：wages 左/cost 右、real_income 左/demand 右）。
- **布线**：构造式注入全直线（线型一致性：外边水平直线 + 辐条直连）。
  语料 4 条辐条全为互环对（双向边）——单线构造两方向逐点重合，故互环
  走廊按 ±12px 平行双线（共享侧边中点 ±t 展开、卡端锚沿所属框边切向
  展开，横边按「相交则换位」配对防翻越交叉）；共享节点同侧双辐条在边
  中点两侧对称展开（不堆叠在同一点）。
- **证书规律门**：镜像轴误差 ≤2px（共享节点居轴心 + 镜像对 x 相等 +
  y 对水平轴对称）。
- 同构一致性：{eroding-goals, shifting-the-burden, wage-price-spiral}
  有向同构 → 同一布局模板。

### 领结对对称（symmetric）

- 共享边端点 A（上行）/B（下行）居纵轴；两顶点左（−D）/右（+D）中行
  镜像——显式几何对称（#11 learning-flywheel「可对称却偏左」的修复）。
- **线型一致性硬规则**：轴边直线 + 4 条侧边全部构造为镜像弧（同一对称
  结构内不直/弧/折混杂）；试验闸门额外拒绝任何 vg/poly 折线。
- 证书规律性门：镜像轴误差 ≤2px（顶点 x 对轴等距 + y 同行）。
- 同构一致性：{learning-flywheel, fixes-that-fail} 有向同构 → 同一模板。

### 同构骨架 → 同布局模板

结构相同的图应产出结构相同的布局（读者把同构教科书模型认成「同一张图」）。
机制：主链选择与槽位指派用 **WL 结构色签名**（2 轮 refine，不依赖声明环
id 顺序）驱动；同构图的对应节点同色 → 对应槽位。已验证语料同构组：
- {eroding-goals, shifting-the-burden, wage-price-spiral}（有向同构，全进
  领结共点 bowtie-vertex，自美学 v3 起）；
- {fixes-that-fail, learning-flywheel}（有向同构，全进领结对对称）；
- {bullwhip, tragedy-of-the-commons}（无向同构，全进纵列同构模板）。
自反对称位（automorphic 节点）的平局按 id 序打破——几何上等价（镜像）。

## 边极性双色着色规则（jacky 2026-11-09 定调，替代回路着色方案）

- **数据**：`layout.json` 每条边仍带 `loop_kinds`（所属声明回路的 kind 列表）
  与 `loop_color`（引擎数据层不变，渲染层不再消费 `loop_color`）；
  `certificate.json` / `loops_audit.json` 的极性数据不变。
- **着色（确定性规则）**：线只按**边自身极性**两色——**+ 边=朱红 `#c2410c`、
  − 边=制图蓝 `#1e6fae`**（UI-A 浅色档；深色档 `#ffb454`/`#6ec6ff`；唯一出处
  `stdraw/themes.py`），**全部实线**；
  - 共享边（同属 R/B 两环）按该边自身 +/- 极性着色——**环归属不再用颜色
    表达**；
  - 灰色 shared-edge 专色、虚线=负号、loop-id 药丸等一切超出两色的视觉编码
    均已取消（极简优先，jacky 2026-11-09 拍板「信息过载」）。
- **图例压到最小**：两色块 +「+」/「−」即可（2D 在证书面板下方一行；
  3D 右下角固定小图例；是否完全去图例由 jacky 过目两版小样后拍板）。
- 交互层（拖拽）同口径：着色为静态 stroke 属性，拖拽重布线时保留。

## 线型层级：弧线 > 直线 > 折线

- 候选评估加固定类型代价：`vg`（绕障折角）+120、`poly`（车道折线）+40、
  `wrap`（外围绕行）+200——直线/弧线可行时折线不再抢分，**折线=最后手段**。
- 对称结构内线型一致（对称模式构造式保证：轴边直线 + 侧边全弧）。
- 纵列主链闭合边/跨行弦边构造为大弧（不进折线候选池）。
- **回路成员线默认顺回路方向的弧线（2026-11-25）**：两端是同一 ≥3 节点声明回路相邻节点的线
  （互指对除外），候选序 = 顺向弧 → 反向弧 → 直线；直线/折线兜底时证书 `loop_arcs.fallbacks`
  记实测原因（report item，非硬门）。口径正本 `docs/edge-placement-rules-v1.md` §20。

## 线-框连接点口径（2026-11-06 收紧）

> 「整体要看起来协调，线连在方框上的点也优先选每条边的中点，
> 尽量不要选转角的地方。」

- **锚点口径（`routing.border_point`，Python/JS 双侧同源）**：射线定边
  （与旧口径同边）→ 锚点沿该边切向**钳制到边中点 ±1/4 边长带内**——
  正交方向出边即边中点，斜线出口拉回带内；**转角整体排除**（不作候选、
  不作兜底，命中数恒 0）。交互层（拖拽实时跟随）同口径。
- **构造弧映射**：对称弧先按自然锚点定型，ctrl 经弦坐标变换（α 弦比例
  + β 垂偏）映射到钳制后锚点——弧相对形状/出发切向保持。
- **不堆叠硬规则**：同节点同侧 ≥2 个锚点时，Router.fan_spread 按入射角
  排序、沿框边切向在中点两侧对称展开（步距 18px，钳制在边内）；展开后
  逐边复核硬门（压线/净距/锚角/交叉数不增/互环分离），违例整节点回退。
  互环走廊（bowtie 辐条）锚点 ±12px 平行双线，同侧双辐条 ±7px 收窄。
- **验收口径**：corpus 全语料锚点带内比例（±1/4 边长）、转角命中数（=0）、
  精确中点比例，改前改后统计入证书报告。
- **CI 锚点硬门（v0.7.3 二验返修）**：转角命中数 = 0（全引擎）；
  带内比例逐图 ≥ v0.7.2 基线（tests/ci_checks.py `BASELINE_BAND` 锁表），
  其中 spine-wing（本口径域）须 **100% 带内**。基线带外遗留：ring-cycle
  互环对（brand-flywheel 87.5% / fishing-collapse 83.3%）、bowtie-vertex
  ±12px 辐条走廊（62.5%–66.7%）——修复牵动交付 dx 平移与 18 图零漂移
  硬门，归后续卡。
- **交付层三段式钳制（`Router.midband_reanchor(enhanced=)`）**：
  档 0 基线口径（v0.7.2 原语义：端点钳制、ctrl 不动，成功即交付——其余
  18 图逐字节一致的保证）→ 档 1 增强阶梯（仅 spine-wing 启用）：① 弧线
  ctrl 随动平移 + 贝塞尔重散（弧线出发切向保持）；② 沿框边向边中点阶梯
  步进（4px/档，≤半带封顶）；③ 门集加**自家框内部检查**（`_edge_stats`
  只计他框 press，ctrl 随动后切向可下扎自家框，classic-cld 实测坑）→
  兜底「互环对带内局部重定线」（`_reroute_pair_band`）：带内锚候选
  （`_band_candidates`：变体钳带后按新弦重算 line/arc + 双侧别嵌套弧逃生
  门 + 天然带内走廊族）贪心两遍选优，硬门与交付同口径。
  **构造弧映射勘误**：v0.7.2 的「ctrl 经弦坐标变换映射」只覆盖构造弧；
  路由弧的出发点未经钳制（jacky 二验打回根因：classic-cld 症状解虚线
  出发点距角 3px，带内区间 [635.5,708.5] 实测带外）——本版起交付层三段
  式钳制覆盖一切路由弧。

## 弧线弧度参数化（美学 v3）

- **自适应弯曲系数 `routing.adaptive_arc_k(弦长)`**：鼓出
  = min(6 + 0.06·弦长, 40) px，k = 2·鼓出/弦长 ∈ [0.12, 0.50]——短边小弯、
  长边大弯封顶（典型弦 130px → k≈0.21，衔接 v0.6.0 观感）。
- **候选弧首档**即自适应档（ARC_KS 梯保留作可行性兜底，dedupe 保序）。
- **同环弧度一致**：对称结构构造弧（symmetric 侧弧）统一取 4 条侧弦长
  median 档——同一结构内弧度一致、视觉均匀；纵列闭合弧/弦弧仍按净距
  目标解算（几何必要性优先）。
- JS 拖拽弧线平移跟随交付 ctrl（arcFollow），与 Python 同口径。

## 交叉口径：软目标 + 如实报告（v0.6.0 起）

- `crossings_zero` 从**硬门降为报告项**（`certificate.reports.crossings_zero`）：
  排布规律达标时允许 ≤2 交叉（秩序与优美优先）。
- `row_align_ge_060` 同降报告项（14 张手动样本 row_align delta≈0，用户
  不在乎；排布规律由「行距恒等 + 列吸附 / 模式口径」承载）。
- **分级语义不变**：最优 = 硬门全过 + 0 交叉；其次 = 硬门全过 + ≤2 交叉
  （明细入证书供复核）；未获证书 = 其余。排布规律类（压线/净距/锚点/
  模式规律门）仍为硬门。

## 呼吸感（间距目标）

- 14 张手动样本实测：min_card_gap 平均 +35.8px（最大 +73）→ **卡间净距
  目标 36px**（`layout_auto.GAP_TARGET`）：纵列/对称排布按 36px 放置
  （SIDE_GAP/SYM_GAP）；分层路径 polish 目标函数加 `8×max(0, 36−最小卡距)`
  软惩罚（不设硬门，挤了由既有 ≥16 门兜底）。
- 证书新增报告指标：`loop_cohesion_spread`（每声明回路的节点跨度/全图
  对角线，越小越聚拢）、`center_offset_x`（居中偏移）、`line_kind_counts`
  （线型分布）。

## 证书模式口径（metrics/check 三处同口径）

| 模式 | 规律性门 |
|---|---|
| ring-cycle | 环上等间距 CV ≤0.50 + 正多边形模板拟合 ≤0.70（2026-11-17 手拉校准；单一来源 ringlayout.py 的 RING_SPACING_CV_MAX / RING_TEMPLATE_FIT_MAX） |
| spine-wing | 纵柱 x 对齐 ≤2px + 翼位中线贴靠 ≤2px + 镜像对误差 ≤2px |
| column-chain | 主链列轴偏差 ≤2px + 主链行距恒等 |
| symmetric | 镜像轴误差 ≤2px |
| bowtie-vertex | 镜像轴误差 ≤2px（共享节点居轴心 + 上下环镜像） |
| lens-chain | 行距恒等 + 24px 列吸附 ≥60% + 透镜合同（每个互指对 = 两条 Q 弧、鼓度 ≥0.15、异侧、两弧间距 ≥12px） |
| layered | 行距恒等 + 24px 列吸附 ≥60%（简单图） |

### 标注面（回路图例，2026-11-28）

- 回路身份不再逐回路画药丸标签（`annotations.loop_labels` 已退役），改为**画布角落图例**：只有两项——正向因果（+）与负向因果（−），每项 = 22px 线样（2.6px 粗、带箭头）+ 名称；文字随图（中文图写「正向因果（+） / 负向因果（−）」，英文图写 `Positive link (+)` / `Negative link (−)`，判定口径见 `stdraw/legend.py::figure_lang`，CJK 类与语言门 `tests/check_language_policy.py` 同一定义）。两项墨色取主题 `loop_r` / `loop_b`——**这两个 token 名是历史别名，与极性边的 `edge_pos` / `edge_neg` 同 hex**：颜色表达的是每条边自身的正负号（ADR-0005），**不是回路类型**；图内无逐回路编号，回路类型靠回路弧线与负号边数判断。
- 落位确定性：按左上 → 右上 → 左下 → 右下固定顺序试角，取第一个与所有卡片、连线折线、其它标注保持 ≥8px、且距 viewBox 边 ≥12px 的角落；四角都不满足时取实测间隙最大的角，并在证书记录实测最小间隙（该门判假、阻塞 grade）。画布小到装不下图例时，画布按缺口在右 / 下**精确加宽**（内容坐标不动、不重路由），并在落位记录里写 `canvas_grown`（`[dw, dh]`，没加宽时不出现）。落位记录写进 `layout.json` 的 `annotations.legend`（`corner` / `x` / `y` / `w` / `h` / `lang`），`--from-layout` 与交互页原样回放。
- 证书门：`legend_clear` 取代 `loop_labels_clear`；旧槽位保留为显式 `"N/A"`（note：`annotation layer replaced by legend`），不进 `gates_passed` 分母、不阻塞；geometry report 侧 check 14 转 N/A、新增 14b。`delay_marks_clear` 恒实测（`--no-loop-labels` 已是弃用空操作，0.11.0 移除）。

## 方框标准锚点集（16 点，ref-scrubbed；ref-scrubbed 起为**缺省吸附口径**）

- **口径**：每框 16 个离散标准连接点 = 4 边中点 + 4 角点 + 每边 2 个黄金
  分割点（0.382/0.618）= 16 点对称口径（jacky 2026-11-08 口述「边中点 4 +
  角 4 + 黄金分割点」的对称化落卡；单边 1 个黄金点破坏对称，不采用）。
- **内缩**：全部 16 点落在边框**内缩 3px** 的矩形上（复用 fan 槽位的
  `half − 3` 内缩口径，`stdraw/anchors.py:ANCHOR_INSET`）；角点永远不在
  几何角尖上（渲染圆角 rx=7 之外），黄金点方向按顺时针固定
  （g1 = 0.382，g2 = 0.618；顶边左→右、右边上→下、底边右→左、左边下→上）。
- **正本**：`stdraw/anchors.py`（纯函数库）；交互层
  `_interactive_js.stdAnchors` 镜像同一公式（live 卡片几何），probe 逐点
  对拍 JS vs Python（≤0.02px）。ref-scrubbed 当时只落交互层（「静态管线
  不 import → sweep byte-identical」约束）；**ref-scrubbed（jacky 2026-11-09
  「连接点还不是我定过的 16 个标准连接点」）起该口径升级为缺省吸附口径**，
  交付层新增 `Router.anchor_snap`（见下节），静态管线自此 import 本库。
- **视觉去噪（ref-scrubbed）**：缺省渲染（2D 静态 PNG / demo HTML 初始态 /
  3D）**不显示锚点圆点与端点把手圆圈**；交互层锚点圆点 hover 才显示且
  **缺省关闭**（工具栏开关保留，probe hook `__stdrawSetAnchorToggle`）；
  端点把手圆圈缺省隐藏，边 hover 或端点拖拽中才淡入（`.stdraw-ep.vis`）。
- **交互语义**：hover 方框显示 36 锚位词表（g1–g7 梯 + 四角 + 四中点，
  ADR-0018；工具栏可关）；边端点（起点+箭头端）可单独拖动，松手吸附到
  **端点所属框**的 36 梯最近梯位（≤10 viewBox 单位容差，tie 取
  ANCHOR_IDS 序靠前者）；点击可见锚点 = 显式指派（同 36 梯最近胜）；
  `stdAnchorToward`（waypoint / 未指定兄弟端）仍取旧 16 集保 CLI 回放
  一致。
- **user-anchored 重投影**：显式指派（拖拽吸附/点击/`__stdrawApplyLayout`
  `edge_anchors`）后，节点拖动只把端点**重投影到同一锚位**（按 live 几何
  重算坐标），不漂移；导出 layout 的 `edges[].anchors {src,dst}` 随
  Export layout 语义走（viewer 回放恢复；T1 起 CLI `--from-layout` 亦消费
  该键，见下条）。
- **CLI 读回（T1，2026-11-11）**：`--from-layout` 读回 `edges[].anchors`：指定端
  直接落到对应标准锚点坐标（±0.1px 交付），该边加入冻结集合
  （与手动 waypoints 的 G4 冻结同族；`anchor_snap` tier-1/tier-2、lens
  joint 系列按端豁免，路由 dict 带 `ua_ends` 标记）；直线/弧线/折点三种
  route kind 都遵守指定，弧 ctrl 按端点位移均值平移（viewer `arcEpPts`
  口径）；校验与 `_manual_waypoints` 镜像（边必须在图中、锚点 id ∈
  `ANCHOR_IDS`，否则 exit 2）；证书 `from_layout.user_anchors` 如实记录
  锚点来源（auto vs user）。auto 路径字节不变。回归：
  `tests/test_manual_anchors.py`。
- **手动布局硬门回退（T2，2026-11-12）**：用户样式/锚定的边（waypoint 自由
  拖拽边除外）在注入完成后按交付几何**逐边复核硬门**——自盒/他盒压线
  （1px 膨胀口径，端点 6px 附着区豁免，与几何检查 2 同账）、边-框净距
  （<16px）、mutual 对双向均被用户锚定时的双线分离（<4px，与检查 12 同
  账）。违例边**整条回退到引擎自有路由**（注入前快照），由路由器的
  mutual-pair lens 弧偏移 / 压线回避 / 净距候选机制交付过门几何；mutual
  对原子回退（任一方向违例即整对回退，避免半对共点）。过门的用户样式
  一字不动——良性手动布局字节零漂移；回退在 `from_layout.manual_fallback`
  逐边如实记录（边 + 违例原因），CLI 同步打印回退清单。被拒收的用户锚位
  另在 `meta.from_layout.anchor_rejected` 落逐条机器可读回执（边 / 侧
  src·dst / 指定锚 id / 违例原因短语，与 `manual_fallback` 同词汇；
  按端拆行），调用方读产物即可、不依赖瞬态 stderr。加性字段：无拒收时
  键不出现，既有消费者零影响。auto 路径字节
  不变。回归：`tests/test_manual_fallback_gates.py`（经典「富者愈富」
  fixture：手拖位置 + 3 条用户边，2 条违例回退、1 条过门保留，
  fail=0 / crossings 0 / 双跑逐字节一致）。

## 锚位词汇多槽位 + anchors_standard 判据改「框上 + 角度达标」（jacky 2026-11-26 批）

> 本节为现行口径；下节「交付层默认吸附 16 标准锚点集」的**吸附机制本身仍然
> 现役**（anchor_snap 照常工作），但其**成员制判据已退役**——读下节时凡
> 「端点必须 ∈ 16 锚集」「anchors_standard = 成员判定」均按本节口径替换。

依据 stdraw20 人工校准经验 §四（W9 评估：16 锚集成员制阻塞约 80% 的人工稿，
人工 g1/g2 端点不在 16 锚集）：

1. **多槽位词汇**：每边带序号槽位 `n/s/e/w-g1..g7`（g1/g2 = 既有黄金位
   0.382/0.618 不变，g3 = 边中点，g4/g5 = 1/4、3/4 位，g6/g7 = 近角位）+
   四角 + 四中点；一条边框实际使用的槽位数自适应（随挂线数），**id → 坐标
   映射与 k 无关**——id 在 DSL（`@anchors src=..,dst=..`，规范序
   `@loops → @anchors → @delay`，parse(dumps(g)) == g 保持）、layout.json
   （`edges[].anchor_ids`，仅实际按指定交付的边携带）、交互层 manual-layout
   导出与 `--from-layout` 回放之间无歧义；旧 16 锚集是词汇子集；交互层
   hover 圆点与显式指定面（点击指派 / 端点拖拽释放 / `__stdrawApplyLayout`）
   已同批扩到 36 词表——按 36 梯最近梯位吸附（tie→低 ANCHOR_IDS 序号），
   `stdAnchorToward`（waypoint / 未指定兄弟端）仍留 16 集保 CLI 回放一致。
2. **判据**：`anchors_standard` = 端点在框上（≤0.75px，原容差）+ 出/入角
   ≥ 角度地板（ANCHOR_MIN_DEG；dense hub 保留宽容地板）。成员制与 dense
   槽格豁免退役；无任何阈值放宽（两腿都是既有记账）。DSL/回放指定锚走
   --from-layout 同一用户通道：违背硬门（压框/净距/角度）回退引擎交付。
3. **fan 抢槽 = 交换 + 出发方位角 φ 键**（`Router.fan_slot_reorder`，修复链
   末位）：组员资格与 fan_spread 一致（frozen/非 dense 弧排除、dense hub
   组跳过）；近段（锚→邻点）成对 seg_cross 检测，候选序 = φ 序（出发方向
   在边框切向轴上的投影升序随槽位；远端坐标单调仍会交叉——stdraw20 实测
   fan X 5→3 的方向）+ 每个交叉对的简单交换；接受 = 近段交叉严格减少 +
   全局交叉数不升 + 每边 FAN_SPREAD 门过基线；无交叉组逐字节还原。

## 交付层默认吸附 16 标准锚点集（ref-scrubbed，`Router.anchor_snap`）

jacky 2026-11-09：「连接点还不是我之前定过的 16 个标准连接点」——16 锚点集
从交互层口径升级为**缺省吸附口径**：auto 配方每一引擎（含构造/waypoint 冻结
边）交付前，所有边端点（起点+箭头端）必须落在端点所属方框的 16 标准锚点
之一；证书新增 `anchors_standard` 硬门（成员判定 tol 0.75px，进 grade 合取）。

- **算法路径（门径最近锚分配，非布线后硬吸附）**：① 占用登记——已在锚上的
  端点按 (框, 锚) 占用（同锚不共点，杜绝 V 形共点）；② 逐边（确定性序）
  每端点按**距离最近优先**（并列取 ANCHOR_IDS 序）枚举 16 锚候选，候选仅当
  全套交付硬门成立才落锚：press 不增 / 对任何他边**零新增交叉** / 净距
  （CI raw 口径 ≥16，即 router 膨胀口径 ≥15）/ 出发角 ≥20°（router 与
  **证书双侧分类口径都**须过——角锚点两侧分类可不一致，population-logistic
  nw 实测 router 50.2° vs 证书 0.0°）/ 互环分离 ≥4px / 自家框弧身侵入不增
  （贴附区 6px 内采样豁免，与 metrics/check 同源同口径）。③ 扫描循环至
  不动点（≤4 轮）：先落锚的边更新共享几何，后处理的边对着**已吸附状态**
  复核——顺序联合求解，移动方自己的门已计入其移动造成的交叉。
- **路由器形状联动**：直线端点直移；弧线端点落锚 + ctrl 随端点位移平移后
  按 `ARC_CTRL_SCALE_LADDER`（1.0→0.45/1.6）绕新弦中点缩放重定形（保绕行
  侧，门径复检）——长切向大弧（bullwhip 东绕弧）靠此档满足离切角硬门；
  vg 折线端点+相邻折点同向量平移（首段共线、出发方向保持）+ 对应圆角刚移
  + 按 corners+fillets 重稠密化；poly/wrap 同折点平移；waypoints 只移端点
  （不动用户折点）。
- **与既有口径的关系**：±1/4 带内比（ref-scrubbed/ref-scrubbed 的中点偏好
  代理门）被本口径**有据取代**——ci_checks `BASELINE_BAND` 锁表与
  test_layout_modes 带内比例锁改为 16 锚成员硬门，带内比降为报告项
  （吸附后实测：classic-cld 18/26、brand-flywheel 8/16、urban-migration
  8/16、limits-to-growth 9/14 等，classic 语料转角锚命中恒 0）；fan_spread /
  midband_reanchor / mutual 通道照旧（先跑，anchor_snap 收尾兜底）。
- **验证（21 图 sweep，吸附前 vs 后逐图字节对比见卡）**：21/21 crossings 0、
  grade best、visual_crossings_zero True、anchors_standard True、端点成员
  违例 0；确定性两次运行字节一致（ci_checks 层 B）。

### 密度阈值探针模式（ref-scrubbed 收口，jacky 2026-11-09 拍板通过）

random dense 抽样实测：n10-i05（E/N=1.60）吸附后三门连挂——visual_crossings
2→4（2 fan 对+2 普通对）、1 端点无锚可落（N03→N08 poly）、line-line
coincidence。而 classic 正本 classic-cld（E/N=13/8=1.62）吸附 21 图全绿，
失败样例最大度（4）反而低于 classic-cld（7）——**任何静态标量密度阈值都无法
既放行 classic-cld 又拦住 random n10**。故口径落地为：

- **阈值**：`ANCHOR_SNAP_DENSE_E_OVER_N = 1.6`（E/N ≥ 1.6，即平均度 ≥ 3.2）进入
  **探针模式+整体延后记账**（端点无锚也算回归，回退同时证书记录 deferred）；
  低于阈值同样走**退化撤回探针**（ref-scrubbed T5 卡，Copilot 复核发现的静默
  变差漏洞）：吸附后复算交叉对数与 line-line coincidence，任一变差即回退——
  但**端点无锚既不触发回退也不触发 deferred 记账**（低密度图的诚实无锚端点
  仍由 `anchors_standard` 门如实计数，stderr 打印失败清单）。
- **探针**：在工作副本上执行完整吸附，然后复算三硬门（普通交叉对数
  `final_crossing_pairs` / line-line coincidence 对数 / 端点锚成员——任一
  端点无锚即失败）；**零回归才保留吸附结果，任一回归整体回退到吸附前路由**
  （保留不变式：dense 图要么全端点落锚，要么完全回退，不存在半吸附态）。
- **诚实降级**：回退时证书记录 `gates.anchors_standard_deferred =
  {density_en, reason[], moved_before_revert}`，`anchors_standard` 门**保持
  实测值 False**（不放水、不改 grade 语义——dense 降级图 grade 如实变为
  uncertified/second，jacky 拍板的正是这条降级路径）；布局 meta 恒带
  `anchor_snap_deferred`（null=已吸附）。回退路由不再跑吸附后的
  `mutual_arrival_flip(enhanced_gates=True)`（吸附前翻转已跑过，避免扰动
  诚实的吸附前状态）。
- **vg 双几何回写**：回退路由里 kind=vg 的路由，其 `points`（度量 / `edges[].anchors` /
  check 13 校验折线）由 `vg_corners`+`vg_fillets`（`path_d` 渲染源）重导——「画在哪就量在哪」，
  该路由的 midband 端点位移随之放弃；两套几何本已一致的路由零字节影响。重导条数 >0 时
  deferred 记录多带一个 `vg_resynced` 键（`docs/routing-gates.md` §3 第 7 条）。
- **ci_checks 断言（B2 随机层）**：E/N≥1.6 的图必须「成员门 True（探针保留）
  或带非空 reason 的 deferred 记录」二选一；E/N<1.6 的图不允许出现 deferred
  （低密度图没有降级豁免）；任何 deferred 必须带实测 reason。
- **已知局限（后续卡专项）**：fan 对视觉交叉增量暂未进探针回归判据（实测
  n10-i05 由「端点无锚」触发回退已覆盖；fan-only 回归未观测到）——dense 吸
  附门径专项优化卡（coincidence 门+链式交叉溯源）承接。
### 互环透镜联合重指派（ref-scrubbed，恢复 <=10° 到达角目标）

吸附的镜像 golden 对锚点量化会让部分互环透镜对的弦倾角存在硬下限：
classic-cld crowding<->fundamental 两框中心错位 24px，量化锚偏移
（crowding ±10.6px / fundamental ±16.5px）使镜像对的弦 dx 只能取
24±5.9px，最坏弦倾角 atan(29.9/122) ≈ 13.8°。到达角 <=10°（两端同达）
要求锚点水平错位 |Δx| <= tan(10°)·H（H=弦竖向跨度，本对 ≈122px →
21.4px）——镜像锚弦的 29.9px 超出该锥形约束，ctrl 全域枚举下限
~11.5°、交付 14.4°，目标在该锚指派下数学不可达（ref-scrubbed 如实降级
15° 的依据）。

**解法 = 扩展锚指派空间而非调 ctrl**：允许两弧各自取「非镜像」的
朝向边锚组合（每框有向锚对枚举，他边已占锚排除），逐组合重定形
（lockstep ctrl 平移 + ARC_CTRL_SCALE_LADDER 缩放）并复检全套交付门
（press/交叉/净距/锚角/自家框/共端点兄弟交叉/带内/互环分离 >=12px），
再模拟吸附后 `mutual_arrival_flip(enhanced_gates=True)` 得四端到达角。
`Router.lens_joint_reassign` 只在两处 gate 下触发：pair 由联合吸附
镜像指派过、且模拟 flip 后仍 >`ARRIVAL_TARGET_DEG`；**枚举最优组合
四端全部 <=10° 才应用**（达不到目标的边际改善一律拒绝——soil-erosion
crop_yield<->farming 实测枚举最优 21.69° vs 交付 21.82°，正确保持
原字节）。应用后由调用方的 flip 精确复现模拟终态（本通道只落
flip 前的梯门几何）。

- **classic-cld 实测**：胜出指派 = arc1（crowding→fundamental）取
  (s-g2 +10.6px → n 0px)、arc2（fundamental→crowding）取 (n-g1 −16.5px →
  s-g1 −10.6px)，两弦倾角 6.27°/8.44°，四端到达角 2.8°/6.8°/0.9°/8.9°
  （max 8.93°），互环分离 16.5px，14 checks fail=0、grade best、
  全硬门绿——<=10° 目标恢复（test_mutual_lens_arrow_normal 断言回归
  ARRIVAL_TARGET_DEG，15° 锚点口径上限退役）。
- **字节影响**：21 图 classic sweep 仅 classic-cld 一图漂移
  （layout/certificate/demo-2d，随引擎重渲，demos/ 新鲜度门同步）；
  其余 20 图逐字节零漂移（触发条件构造性排除：flip 已达标的 pair
  在模拟阶段即跳过）。

### dense 吸附门径强化（ref-scrubbed B 项，`Router._snap_joint_detour` + coincidence 门）

探针「任一回归整体回退」的口径下，本卡把 dense 图的吸附**做真**——回归越少，
探针保留吸附的比例越高：

- **coincidence 门**：每个吸附候选 acceptance 新增 `_coincide_no_worse`——候选
  边对他边的最大贴合跨度（`_coincide_max_span`，与证书 line_line_coincident
  同源同口径，bbox 预筛）不得从 <8px（COINCIDE_SPAN）变成 ≥8px（禁止**制造**
  重合对）；已在违例状态的边要求单调不恶化。classic 域零重合基线不受影响
  （候选若会制造重合，21 图 sweep 早已出现违例——字节零漂移实测）。
- **joint-detour tier（tier-2）**：tier-1 全 16 锚被拒的端点，整边按可见图重排
  ——`_vis.plan_route` 从「起点锚×终点锚」标准锚**对**出发（两端各自最近优先
  阶梯 × 两档膨胀 cl+VG_PAD / +PAIR_VG_OFF 车道分离），两端点由构造**保证**
  落在 16 锚集上。互指对与用户 waypoints 边不进 tier-2（镜像对称/用户折点由
  专属通道保持）。验收=与 sweep 同一套全套硬门 + 端点成员 + coincidence 门。
- **端点方向律**：tier-2 输出必须 `points[0]∈a 锚、points[-1]∈b 锚`（边方向序）
  ——check.py 门 4 在 pts[0] 对框 a 量出发角，反向路线会把两端双双判成
  off-border（random-n10-i00 N03→N08 实测教训）。
- **实测效果（B1+B2 后、探针保留吸附路径）**：n10-i05 visual_crossings 4→1、
  astd 1→0、coincidence 1→0；n10-i00 astd 2→0（off-border 双端清零）。classic
  21 图 tier-2 零触发，逐字节零漂移。全量 random 语料探针保留/回退比例见卡
  报告；阈值上限是否上调/取消由 jacky 依数据拍板。

### 互指透镜到达角：放置联合优化探索归档（ref-scrubbed D 项，与 ref-scrubbed 互补）

ref-scrubbed（`Router.lens_joint_reassign`）以**非镜像**锚指派恢复了 ≤10° 目标
（classic-cld 四端 max 8.93°，见上节）。本卡在其落地前完成了放置+路由联合
优化探索（离线工具 `benchmarks/tools/lens_placement_experiment.py`，不复跑），
数据与该解法互补：

- **镜像配对内的不可行性（已证，后被 lens_joint_reassign 精确突破）**：
  镜像 golden 对的弦 dx 只能取 24±5.9px → 最坏倾角 13.8°（= ref-scrubbed 文档
  中的锥形约束推导）；ctrl-only flip 下限 14.4°。
- **放置对齐枚举（±24/±48/±72px × 两框，生产通道链口径）**：12 候选全部被
  硬门拒——对齐位到达角可到 ~2-4° 但透镜分离跌到 4.5px（<12px SEP_FLOOR）；
  +48 位出 2 fan 交叉+1 出发角违例；fundamental -24/-48 卡距跌到 11/0px。
  ⇒「到达角 ≤10° + 分离 ≥12px + 16 锚口径」三角在**镜像配对+既有放置**下
  不可满足——正是 lens_joint_reassign 放弃镜像约束的依据。
- **共享锚受控放宽**：两弧共锚 ⇒ 贴附区分离 0px，撞 mutual_pairs_separated
  （≥4px）与透镜禁并线规则——不可采纳（与 ref-scrubbed 的「带内+分离 ≥12px」
  门共同证实分离约束不可松）。
- 生产管线不引入放置移位通道（枚举从不采纳、纯耗时）；工具与数据留档。

## 模式消费方盘点与冻结基线姿态（2026-11-18 收尾批次）

外部评估要求对布局模式逐个盘点真实消费方、无消费方者照 ortho-v1 先例降档为冻结基线。
盘点结论（证据 = 代码分发路径 + 逐模式测试 + 文档章节；corpus 命中记录见上文各审计表）：

| 模式 | 分发器可达 | 测试 | 文档 | 判定 |
|---|---|---|---|---|
| column-chain（纵列） | 是（线性拓扑） | 有 | 有 | 冻结基线姿态 |
| comb-bilateral（双侧梳状） | 是（宽图） | 有 | 有 | 冻结基线姿态 |
| bowtie-vertex（领结共点） | 是（共点对称） | 有 | 有 | 冻结基线姿态 |
| symmetric（领结对） | 是（镜像对称） | 有 | 有 | 冻结基线姿态 |
| spine-wing（纵柱+翼位） | 是 | 有 | 有 | 冻结基线姿态（反向门已扩权） |
| ring-cycle（环形） | 是 | 有 | 有 | 冻结基线姿态（反向门已扩权） |
| lens-chain（透镜链） | 是（纯二环图） | 有（`tests/test_lens_chain.py`） | 有 | 冻结基线姿态（广度冻结 triage 见「透镜链」节） |

**判定：无任何模式按「无消费方」降档**——每个模式都被确定性分发器可达（未来 corpus 图
可能命中）且有测试覆盖，无一为死代码。模式家族整体进入**冻结基线姿态**（照 ortho-v1 先例）：
放置数学停止演化、只修 bug，由既有字节门（gate A / 冻结基线 / 证书再生成协议）保护；
新增模式或新能力类一律先过广度冻结政策的 triage 评估（`docs/breadth-freeze-policy.md`）。
