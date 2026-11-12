# stdraw20 · W2 真实语料 + certified-B 基线测量（协议钉死 + 结果）

> 任务书：`stdraw20_统一流水线升级任务书_v2.5.md` W2 卡（K5）。本卡末为
> **go/no-go 点**：北极星阈值与硬门取舍由 jacky 基线数据出来后拍板。
> 引擎版本：stdraw20 分支 `2ff7238`（W1 之后，K4 门语义已生效）。

---

## 1. 测量协议（先于任何测量钉死；2026-11-12）

1. **一次出图口径**：`python -m stdraw layout <cld> --skip-3d`，默认配方、默认
   参数、零调优、单次运行（引擎确定性已由 59 图双腿对拍证明，单次即总体）。
2. **分档先于数据**：密度三档按 E/N 预先划定并登记在
   `benchmarks/manifest.json`：sparse ≤ 1.25 < typical < 1.60 ≤ dense
   （1.60 = 引擎自身的稠密边界 `ANCHOR_SNAP_DENSE_E_OVER_N` 的口径）。分档不因
   输出分布调整。
3. **分子/分母**（v2.4 §5.2 口径）：分母 = 档内全部图；分子 = grade ∈
   {`best`, `certified_b`}（"certified_b 及以上"）。分级用证书 grade，不用 rc
   （两套口径，W0 §5.5）。
4. **诊断列**（不进北极星，进决策材料）：核心几何门通过率、
   「可视交叉 ≤2 且无扇形 X」率（结构性可达 B 率）、`c` 率、best 率、
   elapsed 中位。
5. **对照组**：random n20（同 11–20 窗口、同协议）作性质对照——随机稠密图
   的交叉数是语料性质，与真实结构 CLD 分开陈述，不混算（任务书 K5）。
6. **阈值纪律**：北极星目标值**不在本卡内定**，由 jacky 拍板；禁止从本基线
   的输出分布反推阈值（v0.7.2 BASELINE_BAND 前科，v2.4 §5.2 明文）。
7. **语料真实性边界（诚实声明）**：30 张为**依广为讲授的系统动力学反馈结构
   编写**的结构真实 CLD（具名变量、极性边、全简单回路声明、叶子驱动变量），
   非特定出版图的转录。jacky 手头的真实项目 CLD 可随时增补/替换——增补后
   本基线按同协议重测。
8. **复现**：`python benchmarks/tools/measure_real_corpus.py
   benchmarks/corpus/real <outdir>`（测量脚本随卡入仓；逐图明细在
   `benchmarks/raw/w2-real-corpus-baseline.json`）。

## 2. 语料（2ff7238 入仓）

30 张，n∈[11,20]，loops_audit 全部 0 problems；三档 10/12/8；
n 分布：sparse 11–19、typical 12–17、dense 15–20。清单与出处声明见
`benchmarks/manifest.json` 的 `real_corpus` 节。

## 3. 基线测量结果（2026-11-12，本机独占，引擎 @ `2ff7238`）

### 3.1 三档汇总（北极星基线）

| 档 | 图数 | best | certified_b | c | uncertified | **B 及以上率** | 核心门过 | 可视交叉 ≤2 且无扇 X | elapsed 中位 |
|---|---|---|---|---|---|---|---|---|---|
| sparse | 10 | 5 | 2 | 0 | 3 | **70%** | 2 | 9 | 4.4s |
| typical | 12 | 1 | 0 | 0 | 11 | **8%** | 1 | 2 | 29.1s |
| dense | 8 | 0 | 0 | 1 | 7 | **0%** | 1 | 0 | 99.8s |
| random n20（对照） | 20 | 0 | 0 | 1 | 19 | **0%** | 1 | 0 | ~120s |

elapsed 全部在档位目标内（n20 ≤240s；实测最大 116s）。

### 3.2 结构性发现（决策的关键输入）

1. **真实 CLD 的交叉数远低于随机图**：typical 档可视交叉多数 1–4 处/图（个别
   14–15；random n20 是 18–52）。B 档的「交叉 ≤2」预算对多数真实语料不是主要
   约束。
2. **真正卡点是几何核心门**（`hard_ok_core`：压框/清距≥16/16 锚成员/正则性）：
   typical 档 11 张 uncertified 里，可视交叉 ≤3 的有 7 张——图已经很"干净"，
   是布局/走线几何细节不过门。**这正是 W4–W8 统一流水线（布位+走线+gate-repair）
   要解决的问题**，北极星的提升路径与工程内容对得上。
   - 近失样本（W6/W8 的直接靶子）：healthcare-capacity（vis=1、fan=1）、
     startup-engine（vis=2、fan=0）、education-quality（vis=2、fan=1）、
     product-adoption（vis=3、fan=0）、supply-disruption（**vis=0、fan=0**、
     n=19——零交叉仍 uncertified，纯几何门问题）。
3. **结构模板在 sparse 档半壁江山**：4 张 ring-construct 全 best/ B（1.5–2.3s
   出图）；layered 里 2 张 best（epidemic-response、microfinance）。
4. **v1（edgerules）首次出现采纳**：27 张分层图中 2 张 adopted
   （housing-market、river-pollution-governance，均 uncertified 但硬门元组胜出
   legacy）——preset 决策层在真实结构图上有胜面，W6 前提问题（W0 拍板项 2）
   有了比 random 族乐观的数据点。
5. climate-policy（dense）：核心门全过 + 6 处可视交叉 → **c**——新等级通道在
   真实图上按设计工作。

### 3.3 逐图明细

`benchmarks/raw/w2-real-corpus-baseline.json`（30 行逐图记录：grade / placement /
engine / er 状态 / 可视交叉 / 扇 X / 核心门 / rc / elapsed / loops 问题数）。

## 4. go/no-go 决策材料（呈 jacky，2026-11-12）

**基线（自动层北极星的起点）**：sparse 70% / typical 8% / dense 0%
（random n20 对照 0%）。基线未达任何合意目标 → **停止条件不触发，W3–W8
按计划推进**（此为我的建议，正式判定权在 jacky）。

**待 jacky 拍板（任务书 §5-2）**：

1. **北极星目标值**：按档设绝对目标（例如 sparse ≥90% / typical ≥60% /
     dense ≥25%——数字由你定，上表只是基线，不构成建议锚点），或按相对提升
     （每档较基线的 pp 增量）。代理层（扰动→polish 收敛率 ≥90%）与人工层
     （拖 ≤3 节点 ~1 秒）按任务书口径不变。
2. **是否设为硬门**：北极星进 CI 硬门还是只作看板指标（任务书留待基线后定）。
3. **语料真实性**：30 张为依广为讲授的反馈结构编写（manifest 有出处声明）。
     若你手头有真实项目 CLD（hermes 工作流里的实际图），增补后按同一协议重测
     基线——建议在 W3 期间补入，避免后续卡的基线漂移。
4. **W6 前提**（W0 拍板项 2 的数据更新）：random 族 v1 采纳 0/32，但真实结构
     图 2/27 adopted。建议 W6 仍按「preset 决策层 + 失败反馈重解」设计，探针
     双付成本的优化随 W7/W8 处理。

**W3 开卡条件**：上述 1–4 项中仅 1、2 阻塞北极星口径，不阻塞 W3（纯重构，
字节门独立）；我建议拍板项落地前 W3 可先行。
