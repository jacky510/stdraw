# stdraw20 · W0 首日核实报告（读码 + 实测）

> 任务书：`stdraw20_统一流水线升级任务书_v2.5.md` W0 卡（2026-11-11 批准开工）。
> 基座：stdraw v0.8.0，main @ `4cd7d38`（tag v0.8.0 + 5 提交），克隆于
> `<user-home>/Projects/stdraw20/stdraw`，分支 `stdraw20`（本地仓，按 jacky 指示
> 在本地全部完成前不建远端仓）。
> 解释器口径：仓库独立 venv（Python 3.12.10 + ortools 9.15.6755 + networkx 3.7），
> 与历史 sweep 口径一致；本文所有实测均出自该解释器。
> 基线健康：`pytest tests/ -q` = 171 passed / 1 skipped（893s）；
> 泄漏门先行失败（基座既有问题，§5.1），全相位实测另跑（§5.2，**全绿**）。

---

## 0. 摘要

| 核实项 | 结论 |
|---|---|
| ① edgerules §8 接管是否已生效 | **机制已落地、全量未生效（v1 采纳 0/59）**：v1 采纳路径修补链确为 3 道，但 A 档全量 59 图上 preset 交付无一胜出——分层图 32 张全部 `edge_rules.exempt=true`（输给 legacy 修补链的硬门元组比较），构造图 27 张作用域豁免；且**图级 legacy 对照探针每个分层图都完整复刻一遍 legacy 链（含 anchor_snap）**——T3 计时的 anchor_snap 71% 热点没有消除，而是**拆成 `route_final` 47–51%（探针在内）+ `anchor_snap.snap` 17–37%（主链重跑）**。详见 §1、§4.3 |
| ② second 引用面 | 代码 5 处 + 消费面 3 文件 + **发布面 4 文件**（README 双语 grade 表、layout-modes 文档）；全仓产物（json）零命中 second。**注意：v1 `certificate()` 的 second 是活分支不是死分支**（1–2 交叉可达），删除有真实行为面。详见 §2 |
| ③ Router preset 候选池接口 | 五件套签名已一手核实并存档（§3）：`assign` / `validate_presets` / `alternate_presets` / `audit_delivery` / `Router(presets=…)`。W6/W8 候选通道复用现成接口，无需新建 |
| ④ 61 图基线腿 | 腿1+腿2 双跑 **ZERO-DRIFT (PASS)**（59 键 × 7 文件全同）；`engine_caliber = cp-sat-layered`；随机族 grade 全 uncertified、v1 采纳 0；elapsed P95：n10 112.7s（目标 ≤120s，贴线）/ n20 175.8s（≤240s）。详见 §4 |
| 附带发现 | 泄漏门在基座 `4cd7d38` 上即 FAIL（4 处，tag 后 5 提交带入）；W1 字节门口径问题（sweep sha 集含 certificate.json + demo-2d.html，schema_version 变更必然触发 drift）；**jacky 现场指令「禁止全竖直正交图」= ortho-v1 配方，3/3 复现卡片穿线**（§5.4）→ **三项需 jacky 拍板**，见 §5、§6 |

---

## 1. W0-① edgerules 接管现状实测

### 1.1 机制读码（v0.8.0 与 docs/edge-placement-rules-v1.md §15 逐条对上）

- 接入条件：`layout_auto.py:1530` —— 仅 `manual is None and engine in ("cp-sat","construct")`
  时运行 `edgerules.assign()`；构造类引擎（ring/column/comb/spine/symmetric/bowtie）豁免。
- v1 采纳路径的修补链（`layout_auto.py:1853-2014`）：`coincide_reroute` +
  `mutual_arrival_flip`(pre) + 有界重枚举通道（≤3 轮，内嵌 `joint_reroute`，:1592-1607）
  = **3 道 ≤4** ✓，midband/fan_spread/anchor_snap 主链块在 v1 路径显式跳过
  （计时标记 `anchor_snap.edgerules_by_construction`，:1914）。
- **图级 legacy 对照探针**（:1614-1642）：每个 v1 路径图都完整复刻 legacy 交付
  （`route_all + coincide + midband + fan_spread + arrival_flip + anchor_snap + lens_joint +
  arrival_flip(enh)`），以 `_er_gate_tuple`（press/clear/angle/cross 四类硬门违约，
  :1546-1566）与 v1 交付诚实比较；legacy 更优 → `edge_rules.exempt=true`，
  `er_presets=None`，主修补段从头重跑真实 legacy 链（探针结果弃用，字节与
  pre-merge 一致）。
- 计时埋点结构：`anchor_snap.snap` 标记只存在于主链非 v1 分支（:1939/:1977）；
  **探针内那次 anchor_snap 的耗时被计入 `route_final` 标记**（:1645）。

### 1.2 实测计时（STDRAW_TIMING=1，本机 2026-11-11 晚，机器空闲独占）

| 图 | wall | placement_cp_sat | route_final | anchor_snap.snap | grade | exempt |
|---|---|---|---|---|---|---|
| random-n20-i00 | 139s (T3 121.6s) | 11.5% | **46.9%**（64.7s） | **36.7%**（50.6s） | uncertified (rc=1) | **true** |
| random-n20-i07 | 119s | 12.6% | **51.0%**（59.2s） | 16.7%（19.4s） | uncertified (rc=1) | **true** |
| random-n20-i12 | 166s | 9.0% | **49.4%**（81.7s） | **36.5%**（60.3s） | uncertified (rc=1) | **true** |
| random-n10-i00 | 84s (T3 134.5s) | 0.5% | 2.7% | 0.2% | uncertified (rc=0) | **true** |
| random-n10-i05 | 93s (T3 116.5s) | 0.5% | 2.7% | 0.5% | uncertified (rc=0) | **true** |
| random-n10-i19 | 175s (T3 208.2s) | 0.3% | 4.5% | 1.5% | uncertified (rc=0) | **true** |

（n10 三图仍是 `polish_gated_reorder` 92.5–95.7% 主导，与 T3 结论 1 一致——n10
热点在 polish/`_route_total`，不在路由修补链。n10 绝对值较 T3 快 20–37%，跨机/
跨机况不可归因，按段占比对照。）

### 1.3 结论（对任务书 §1 第 1 条的正面回答）

1. **接管「已实现、全量未生效（0/59 采纳）」**：文档 §15 的「3 道 ≤4」只在 v1
   采纳的图上成立；A 档全量 59 图上 v1 采纳率为 **0**——分层图 32 张全部图级
   豁免（preset 交付输给 legacy 修补链的硬门元组，violations 6–24 条/图，以
   rule 2 press/切角为主），构造图 27 张作用域豁免。实际执行的是完整 legacy
   修补链（§4.3）。
2. **anchor_snap 71% 热点没有消失，是搬了家并翻倍付账**：探针在 `route_final`
   内付一遍（n20 上 47–51%），豁免回退后主链在 `anchor_snap.snap` 再付一遍
   （16.7–36.7%）。n20-i00 墙钟 139s vs T3 121.6s（+14%），与双付一致。
3. **对 W6/W8 的直接含义**：
   - W6（④.5 锚位决策走 preset 层）的前提——preset 交付质量 ≥ legacy 修补链——
     在 random 族当前**不成立**。W6 设计时须二选一或组合：提升 preset 交付质量
     （评分权重/候选几何），或把图级豁免回退当作 random 族的常态路径并把探针
     成本显式记账；
   - 探针是 v1 路径的**每图恒定税**（≈ 全套 legacy 链成本），无论采纳与否都付。
     若 W6 后 random 族仍大量豁免，探针+主链双付是 n20 耗时的第一优化对象
     （W7/W8 卡内或单列卡，届时按 61 图采用率数据定）；
   - 61 图全量的 v1 采纳率表见 §4（腿1 证书批量提取），classic 族（构造引擎
     豁免 + 少量 layered）与 random 族分开统计。

---

## 2. W0-② `second` 引用面清单（K4 删除前的完整盘点）

### 2.1 代码与消费面（grep 全仓，`-w second`，排除 .venv/.git/产物噪声）

| 位置 | 性质 |
|---|---|
| `stdraw/metrics.py:211-225`（赋值在 :217） | **v1 `certificate()` 的活分支**：1–2 交叉 + arrangement_ok 即触发。K4「删死分支」实际删的是这段活代码——删除后 v1 ortho 的 1–2 交叉图从 second 降为 uncertified（行为面变化，见 2.2） |
| `stdraw/metrics.py:12` | 模块 docstring 分级说明 |
| `stdraw/metrics.py:846-849` | auto 侧删除注释（v0.7.15+ tier 已删、逻辑不可达的自证）——W1 删 v1 分支后此注释应一并改写 |
| `tests/ci_checks.py:14`、`:293` | docstring + auto 硬门白名单 `grade not in ("best","second")`（永真死断言，删） |
| `tests/compare_solver.py:117`、`:133` | `grade_ok = grade in ("best","second")` 汇总口径（删或改） |
| `tests/test_visual_crossings.py:92` | `assertNotIn(cert["grade"], ("best","second"))`（永真断言，删或收紧） |

### 2.2 发布面（实现卡不碰，W9 收口对账清单）

`README.md:282`、`README_zh-CN.md:267`（grade 表 second 行）、
`docs/layout-modes.md:380`、`docs/layout-modes.en.md:377/:514`（分级语义叙述）、
`AGENTS.md:332-333/472/641`（历史记载，收口时核对口径即可）。
AGENTS.md 把 README*/docs 变更划入发布面验收——W1 只动代码与 CI 白名单，
发布面文档统一在 W9 与版本收口同批处理。

### 2.3 现存产物零命中证明

全仓 `*.json`（含 demos/、benchmarks/、tests/baselines/）grep `second`：0 命中。
即：**没有任何被冻结/发布的证书携带 grade=second**，删除分支不会改变任何现存
字节 pin（tests/baselines/ 两 ortho pin、demos 新鲜度门 I 的 cert/html）。
W1 仍须以相位 A + 门 I 实跑证明。

---

## 3. W0-③ Router preset 候选池接口存档（W6/W8 对接面）

| 接口 | 签名 | 说明 |
|---|---|---|
| 决策层入口 | `edgerules.assign(nodes_px, edges, kinds, skip=())`（edgerules.py:231） | 返回 `(presets, report)`；preset 每边 `{pa, pb, a_anchor, b_anchor, a_side, b_side, style∈{line,arc,lens_a,lens_b}, arc_side}`；report 含 `version/violations/overflow_to_adjacent_side/lens_pairs` |
| 硬门先行淘汰 | `validate_presets(nodes_px, edges, presets, clearance)`（:585） | 返回须豁免的边集：切角出口（< ANCHOR_MIN_DEG）或无 vg 绕行的压框弦；被淘汰边回落 legacy 池并记 rule 0 violation |
| 有界重枚举 | `alternate_presets(nodes_px, edges, kinds, presets, involved, round_no)`（:654） | round 1=黄金点镜像翻弧向 / 2=邻侧黄金点搬移（规则 6 溢出几何）/ 3=对面中点直线；返回更新后的 presets 或 None |
| 交付审计 | `audit_delivery(presets, routes, edges)`（:540） | 只记违例不参与评级（rule 2/3/4） |
| 路由候选池 | `Router(nodes, edges, clearance, pitch, quality=False, presets=None)`（routing.py:303） | preset 存在时 `_preset_candidates`（:604）只在预设锚端点间生成候选（规则几何直线/弧 → 弯折 fallback（固定罚 25/60）→ vg 绕行 → 水平车道），honest 评分；`presets=None` 逐字节 legacy |

W6 的「④ 定坐标后调用 preset 决策层」= 复用 `assign + validate_presets`；
W8 的「候选走 preset 池」= `alternate_presets` 的膨胀阶梯变体。两者都有现成
调用样例（layout_auto.py:1530-1544 接线、:1592-1607 重枚举轮）。

---

## 4. W0-④ 61 图基线腿（字节基线快照）

腿目录：`<user-home>/Projects/stdraw20/w0/legs/base-A-leg1`、`base-A-leg2`
（仓外存放，不进版本库；本报告只登记结论与哈希对拍摘要）。

### 4.1 口径更正：「61 图」= 61 条目 / **59 唯一键**

`sweep_tiers.py` 的 tier A 列表 = corpus/classic 19 + examples 2 + random n10×20 +
n20×20 = 61 条目；但 examples 的两张（limits-to-growth、classic-cld-growth-and-burden）
与 corpus/classic 同名文件**逐字节相同**（sha256 实测一致），index 以
`<family>/<basename>` 为键去重 → **实际渲染并对拍的是 59 张**（日志
`skip classic/… (recorded)`）。无盲区（重复条目内容相同），但任务书/档位表的
「61 图」在对拍输出里显示为 `graphs: 59`，后续卡验收以 59 键全同为准，勿误判为
缺图。（docs/edge-placement-rules-v1.md §17 的「59 图」与此一致。）

### 4.2 classic 族 v1 作用域（腿1 证书提取）

classic 19 张**全部构造类引擎胜出**（ring 6 / column 7 / bowtie 3 / sym 2 /
spine 1），证书无 `edge_rules` 块 —— v1 决策层对 classic 族**零触达**（按 §14/§15
作用域裁定豁免），19/19 grade=best。

### 4.3 random 族腿数据（腿1，2026-11-11 晚，机器独占）

**v1 采纳率：0/59**。分层图 32 张（n10×12 + n20×20）全部 `edge_rules.exempt=true`
（violations 6–24 条/图）；构造图 27 张（classic 19 + random n10×8 ring）按作用域
豁免。preset 决策层在 A 档全量语料上**零采纳**——唯一可观察效果是 32 张分层图
的探针成本（§1）。

**grade 分布（random 40 张）**：best = 0，uncertified = 40。含 8 张 ring-construct
胜出的 n10（2–6s 出图）也全部 uncertified（构造模板在 random 图上过 trial gate
但证书硬门不过——与 classic 19 张全 best 形成对照）。

**rc 分布**：n20 全部 rc=1；n10 rc=1 仅 2 张（i12/i16）——rc 跟随几何报告，与
grade 不同步（§5.5）。

**elapsed（腿1 逐图记录）**：

| 族 | min | 中位 | P95 | max | 档位目标 | 余量 |
|---|---|---|---|---|---|---|
| random-n10（20） | 2.1s | 52.3s | **112.7s** | 164.9s | ≤120s | 6%（贴线） |
| random-n20（20） | 48.7s | 118.8s | **175.8s** | 210.0s | ≤240s | 27% |

注意：这是**含探针税**的现状树（§1.3-2）。n10 P95 贴线意味着后续任何卡若再
给 n10 加成本（如 W6 反馈重解），先量探针减免的抵消。

**对 W2 的直接预告**：现行引擎在 random 族的 certified-B 率基线 = **0%**（40/40
uncertified）。北极星「相对 W2 基线的提升」在 random 族上从零起跳；真实 CLD
语料（结构模式可胜出，classic 先例全 best）可能是另一番分布——**W2 的真实
11–20 CLD 采集是 go/no-go 的关键输入**，任务书 §3 W2 卡的预判成立。

### 4.4 双腿对拍（确定性）—— **ZERO-DRIFT (PASS)**

```
$ sweep_tiers.py --tier A --outdir …/base-A-leg2 --compare …/base-A-leg1/sweep_index.json
leg1 caliber: cp-sat-layered   leg2 caliber: cp-sat-layered（同一 venv 解释器）
graphs: leg1=59 leg2=59
byte-drift entries: 0
RESULT: ZERO-DRIFT (PASS)
```

- 腿1：2026-11-11 20:40:03 → 21:38:13（58 分 10 秒，机器独占；含随机段 P95
  记录，见 §4.3 表）；腿2：21:38:18 → 22:25:31（47 分 13 秒，与 ci_checks 并行，
  elapsed 有争抢、字节不受影响）。
- 每图 7 个产物文件全量 sha256 对拍，两腿 413 个哈希全同。基线快照可用：
  后续任何卡的「改后腿」对 `base-A-leg1` 对拍即可（改前腿已锚定于基座
  `4cd7d38` 纯净树）。

---

## 5. 附带发现

### 5.1 泄漏门在基座上即 FAIL（既有问题，非本卡引入）

`scripts/check_internal_leaks.py` 于 main @ `4cd7d38` 扫出 4 处（首命中）：

- `benchmarks/tools/sweep_tiers.py:78`（docstring 含内部卡号；同文件 :79 等处另有）
- `docs/validation-tiers.md:156`（返修卡小节标题含内部卡号）
- `docs/validation-tiers.md:159`（`<user-home>` 绝对路径原文）
- `tests/ci_checks.py:197`（注释含内部卡号；:203 附近另有）

成因：tag v0.8.0（`2e9584d`）之后的 5 个提交（engine-caliber 注记、validation-tiers
返修等）带入；GitHub 侧 `origin/main` 停在 `4d124d6`（0.8.0 版次闭包），违规提交
未出远端。影响：`ci_checks.py` 第 0 步无条件先跑泄漏门 → 相位 A–K 被拦；
将来任何 push 的 pre-push 钩子与 CI 首步也会拦。处置：本卡以「临时改注释跑相位、
跑完恢复、`git diff` 验空」取得基线相位结果（见下）；**正式清理需单开一张卫生卡**
（把上述文件中的内部卡号改写为 `ref-scrubbed`、绝对路径改 `<user-home>`），
在任何推送之前完成。jacky 已指示：stdraw20 本地全部完成前不建远端仓。

### 5.2 ci_checks 相位结果（临时绕过泄漏门后实测，2026-11-12 凌晨）

方法：把 3 个文件里的内部卡号/绝对路径临时替换 → `check_internal_leaks.py`
clean（991 tracked files）→ 跑完 `git checkout --` 恢复 → `git status` 只剩本
报告（未 track），泄漏门回到「既有 4 处违规」的基线原状。**相位全绿**：

```
All CI checks passed.  engine caliber: cp-sat-layered
   1.6s  A: ortho byte-regression (2 ex x2 runs)   OK
  15.6s  B: auto hard gates (4 ex x2 runs)          OK
 468.5s  B2: random dense sampling (4 ex x2 runs)   OK
 265.1s  B3: crash regression (5 ex)                OK
   0.3s  C: DOM rendercheck                         SKIP（本机无 playwright，CI 侧兜底）
   1.0s  D: test_visibility                         OK
 535.6s  E: ortools exact tests                     OK
   5.2s  F/F2: manual-layout round-trip+waypoints   OK
   7.8s  G: ring placement                          OK
  27.6s  H: test_layout_modes                       OK
  24.7s  H2: classic corpus 19 graphs               OK（19/19 best，含锚点 16 标准集全过）
   0.4s  J / 1.1s  H3 / 2.5s  I / 0.3s  K           OK（I = demos 新鲜度字节门过）
 1357.5s TOTAL
```

即：基座 `4cd7d38` 除泄漏门外**全部既有铁门在位且通过**（相位 A 的 ortho 基线
也仍逐字节成立——ortho 退役时的 re-baselining 以此为对照）。

### 5.3 W1 字节门口径问题（需 jacky 拍板）

sweep 对每图**全部 7 个产物文件**记 sha256（layout.json / certificate.json /
demo-2d.html / geometry_report.json / graph.json / graph.cld / loops_audit.json），
双腿对拍逐文件比。K4 要求证书顶层加 `"schema_version": 2`、11–20 grade 枚举扩展
——**certificate.json（及内嵌证书内容的 demo-2d.html）必然字节漂移**，W1 的
「61 图零漂移」不可能按字面全文件成立。候选口径（建议 a）：

- a. W1 硬门 = layout.json / graph.json / graph.cld / loops_audit.json /
  geometry_report.json 零漂移；certificate.json 按「预期差异清单」逐图人工对账
  （≤10 仅多 schema_version 一行；n20 族另有 grade/note 变化）；demos 新鲜度门
  （门 I）与 CI grade 基线在 W1 内单独提交重锚；
- b. 维持全文件零漂移 → schema_version 推迟到 W9 切换时一并上（违背 K4 时序）。

### 5.4 现场指令：禁止「全竖直正交图」（jacky 2026-11-11 开工后追加）

**现象认定**：jacky 指出的「全竖直正交图、方框把线都压住、改过几次都改不好」=
**ortho-v1 冻结配方（`--recipe ortho`）**。AGENTS.md 对它的描述是「planar embedding +
st-numbering + visibility representation, all wires strictly vertical」，其
Limitations 段明文登记：「ortho-v1 allows unrelated wires occluded under cards
(cards opaque, the v0.1 design caliber)」——可见性表示只保证**线与线**零交叉，
不约束真实文本卡片对无关竖线的遮挡。

**实测**（本卡，3/3 复现）：

| 图 | crossings | true card piercings | grade |
|---|---|---|---|
| limits-to-growth | 0 | **1** | uncertified |
| classic-cld-growth-and-burden | 0 | **4** | uncertified |
| bullwhip | 0 | **4** | uncertified |

同三图走默认 auto 配方均为 best、box press = 0（腿1 证书）。即：ortho 的输出
证书如实降级，但图照常交付，用户看到的就是「框压线」。

**为什么改不好**：缺陷出在配方的设计口径（理想化的水平杆 → 真实卡片），而该
配方行为被字节冻结（`tests/baselines/` 两 pin + CI 相位 A，AGENTS.md 把改动它
列为禁区），任何实质修复都等于破 pin。

**影响面（退役 ortho 配方的工程范围）**：

- 代码：`stdraw/__main__.py`（`--recipe` 选项 :85、ortho 分支 :172-213）、
  `stdraw/recipes.py`（ortho 入口）、`stdraw/metrics.py` v1 `certificate()`
  （:108-247，ortho 路径是其唯一调用方）、`render.py` ortho 模板分支、
  `delivery.py` ortho 合同分支；`planar.py` 需先核是否被 `--exact` 精确层共用
  （共用则保留）。
- 测试/CI：`tests/ci_checks.py` 相位 A（ortho 字节回归 + 双跑）、
  `tests/baselines/*.layout.json` 两 pin、`test_delivery_contract.py`、
  `test_render_bugs.py` 中的 ortho 用例。
- 发布面（W9 与版本收口同批，需 jacky 在场）：README 功能表与 CLI 参数表、
  AGENTS.md Part Two 第 4 项与 Limitations、skill 文档；`benchmarks/REPORT.md`
  的 stdraw·ortho 行是已发布数字，按仓规不改，收口时加历史注记。

**与 K4 的协同**：`second` 分支的唯一活体就在 v1 `certificate()`（§2.1）。
ortho 退役 = v1 `certificate()` 整体删除，K4 的「删 second」随之自动完成，
比单删分支更干净。

**建议方案**：并入 W1（门语义卡）作为扩项「ortho 配方退役」——CLI 对
`--recipe ortho` 明确拒绝并提示改用 auto，同一提交退役相位 A 与两 pin（按仓规
在卡内写明 re-baselining 依据 = 本指令），auto 路径 59 图零漂移照常为硬门
（sweep 本就只跑 auto，ortho 不在腿内）。**待 jacky 确认一点**：AGENTS.md
称 ortho「safe for production callers to pin」——是否还有下游调用方（脚本、
其他 agent 的 skill）在传 `--recipe ortho`？有则需同步改调用方，或先做一版
「拒绝 + 报错信息」的软着陆。

### 5.5 其他

- rc 与 grade 是两套口径：rc 出自几何报告（`__main__.py:255/282`），grade 出自
  证书；存在 rc=0 且 uncertified 的组合（random n10 三图实测）。W2 基线统计
  certified-B 率时用 grade，不要用 rc。
- pytest 在仓根遗留 `t_col_r1/`、`t_col_r2/` 测试产物目录（本卡已清；测试脚本
  写 CWD 的小瑕疵，留给卫生卡评估是否改为 tmp 目录）。
- n10 实测 84–175s、n20 119–166s（本机）。档位表目标 n10 ≤2min / n20 ≤4min（P95）
  「维持现状」——n10-i19 类长尾（175s > 120s）在 T3 时即存在（208s），非本次
  回归；W2 基线测量时把 P95 口径钉进协议。

---

## 6. 结论与提交 jacky 的三个拍板项

1. **W1 字节门口径**：§5.3 建议 a（分文件硬门 + 证书预期差异清单）或 b，二选一。
2. **W6 设计前提**：preset 交付当前全输 legacy（A 档采纳 0/59，分层 32/32 豁免）。
   W6 开卡前需拍板方向：先做 preset 交付质量提升（评分/候选几何改造，进 W6 卡内），
   还是接受豁免回退常态 + 把探针双付成本列 W7/W8 的显式优化对象。
3. **ortho 配方退役**（§5.4，jacky 现场指令）：建议并入 W1；需确认有无下游
   调用方仍在 pin `--recipe ortho`，以及是硬退役还是先软着陆。

W0 四项核实完毕后本报告收口；W1 在拍板项落地后开卡。
