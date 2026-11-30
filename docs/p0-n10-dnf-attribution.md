# n10 族 5/20 DNF 深层归因：ring-construct 模式链的邻域扫描（口径变化，非既有链路回归）

> Engineering doc, maintained in Chinese — English overview: README.md

## 1. 结论（先行）

**这是口径变化，不是既有链路的复杂度回归；未受控的邻域扫描是一个可修的复杂度热点。**

- 触发 350s 墙钟预算的 5 张图（`random-n10-i08/i11/i13/i15/i18`）走的是 **ring-construct 模式链**（`mode-detection` / `ring-construct` / `_ring_reposition` 于 2026-11-13 引入，晚于产出 §4 sweep 的引擎代际）。这 5 张图的阶段表里**没有任何 `polish_gated_reorder` 段**——它们根本不会进入 layered 路径的 gated-reorder 优化。
- 难点图的墙钟几乎全部落在 **ring 回位邻域扫描**（`_ring_reposition`）：每个降级候选 × 11 档旋转各跑一次**完整 delivery 链探针**（`route_all` + 全修复链 + `anchor_snap` 回归复核）。无合格候选时，一张图烧 1 初始探针 + k 候选 × 11 旋转；i08/i15/i18 各 9 个候选 = **100 次探针**，i13 有 10 个候选 = **111 次探针**。
- **计时口径缺口**：`ring_reposition` 这个计时标记只在扫描**采纳**候选时打（i11 走了这条分支）。扫描失败时整段成本没有标记，落进 `route_final` 桶——所以 `benchmarks/REPORT.md` §10.3 的 `route_final` 占比在 ring 路径图上被高估。
- 同一批图在**历史引擎态**（产出 §4 sweep 的那棵树，无模式链）复跑全部 ok，53.7–95.5 s。图本身没变（语料逐字节同源），变的是引擎走的路。
- **预算边缘性**：DNF 与 ok 的界线是墙钟预算边缘现象，落在 REPORT §10.3 声明的 ±2× 同机方差带内；同一批图在较安静的负载下能在预算内完成（本页 §5 的实测即如此）。所以「5/20 DNF」不是一个稳定的复杂度指标，它是「这条新链的最坏情况成本压在预算线上」的表现。
- 质量侧收益是真的（扫描成功时交付了零交叉候选），但最坏情况的成本没有被预算管理。修法方案见 §8——**仅登记待决，本页不实现**。

## 2. 问题与口径

- **v082 现引擎 sweep**（350s/图 外部墙钟预算）：random-n10 族 5/20 DNF（i08/i11/i13/i15/i18）。该轮 DNF 行记 `status=dnf`，且**无计时捕获**——阶段表只在进程正常结束时打印，被预算砍掉的图没有表。
- **历史 WS4/WS5 口径**：n10 族 20/20 ok，0% DNF（REPORT §4）。产出该轮的引擎树无模式链、无计时层。
- 本页的归因方法（四段，见 §3–§6）：①图同源核对；②历史引擎态独立工作树复跑同 5 图；③现引擎加长预算（1200s）+ `STDRAW_TIMING=1` 复跑拿阶段表；④进程内计数探针（monkeypatch 计数包装，不改仓内任何字节）定位函数级热点。

## 3. 证据一：图同源核对

v082 sweep 与历史 raw 的 random-n10 全部 20 图**逐字节一致**（`git rev-parse` 对同一语料路径在两个引擎提交上的 blob id 全等）。DNF 行里 `n=None, m=None` 只是 DNF 记录格式没填字段，不是图不同。

⇒ 两轮的差异只能来自引擎/口径，不能来自语料。

## 4. 证据二：历史引擎态复跑（引擎代际 + 同图对照）

### 4.1 引擎代际（git 证据）

| 提交 | 时间 | 内容 | 与本题关系 |
|---|---|---|---|
| 63f5962 | 2026-11-06 01:19 | 产出 §4 sweep 的引擎树（其后的提交只落 raw 数据） | 该树 `grep STDRAW_TIMING stdraw/layout_auto.py` = 0 处（无计时层）；`grep "ring-construct"` / `grep "_ring_reposition"` = 0 处（**无模式链引擎**），只有 layered + polish 路径 |
| 6f9d2b6 | 2026-11-13 22:27 | single-node zero-crossing neighborhood reposition (ring-cycle) | **引入 `_ring_reposition` + `_delivery_chain_probe`——本次 DNF 的成本本体；历史 sweep 时不存在** |

### 4.2 历史引擎复跑同 5 图（同机、同预算 350s）

| 图 | 历史 raw runtime_s（2026-11-06） | 本次复跑 wall_s | 本次状态 |
|---|---|---|---|
| random-n10-i08 | 58.8 | 78.9 | ok |
| random-n10-i11 | 46.7 | 63.1 | ok |
| random-n10-i13 | 69.7 | 95.5 | ok |
| random-n10-i15 | 42.9 | 55.5 | ok |
| random-n10-i18 | 47.5 | 53.7 | ok |

同一台机器、同一批图：旧引擎 53.7–95.5 s 全过；新引擎在 v082 sweep 的 350s 预算下 5 张全部超时。差异不在机器负载，在引擎走的模式链。

## 5. 证据三：现引擎加长预算 + 阶段表复跑

预算加大到 1200s、`STDRAW_TIMING=1`，5 张图全部完成（rc=0）。阶段表（`ring_reposition` 标记只在扫描**采纳**候选时打；扫描失败时该段成本不落标记、计入 `route_final` 桶）：

| 图 | 复跑 wall | 主导段 | 占墙钟 | 判定 |
|---|---|---|---|---|
| i08 | 166.1s | `route_final`（= 无标记的扫描失败段） | 99.2%（164.2s） | 9 个降级候选扫完，无合格者，原布点保留 |
| i11 | 215.6s | **`ring_reposition`**（有标记） | 97.1%（208.6s） | 扫描到后期采纳候选，标记打在采纳时 |
| i13 | 147.4s | `route_final`（同 i08 形态） | 98.3%（144.3s） | 10 个降级候选扫完，无合格者 |
| i15 | 214.6s | `route_final`（同 i08 形态） | 99.2%（212.2s） | 9 个降级候选扫完，无合格者 |
| i18 | 114.8s | `route_final`（同 i08 形态） | 98.9%（112.9s） | 9 个降级候选扫完，无合格者 |

复跑 stderr 的原话（每张扫空的图都会打印一行）：

```
[stdraw] ring reposition: no fully-qualified zero-crossing candidate (9 demotion candidates scanned) -- original placement kept
```

**关键否证**：5 张图的阶段表里 `polish_gated_reorder` 段**全部缺席**。REPORT §10.4 原先把墙钟归到「gated-reorder path 在慢图上的墙」——与阶段表直接冲突：这些图进不了那条路径。

**预算边缘注**：本轮 5 张图全部在 114.8–215.6 s 完成（同一批图在 v082 sweep 时 >350s DNF）。这正是 ±2× 同机墙钟方差带内的预算边缘现象（REPORT §10.3 方差声明适用）——DNF 判定不是「这条链一定超预算」，而是「它压在预算线上，负载稍高就掉出去」。

### 5.1 计时口径缺口（`route_final` 误读风险）

`route_final` 桶在 ring-construct 图上**不代表布线本身**：ring 路径在 `mode_detection_trials` 标记之后没有任何标记（`ring_reposition` 标记仅在采纳时打），因此「ring 构造 + 回位扫描 + 最终 route_all」整段无标记成本全部记进 `route_final`。推论：

- REPORT §10.3 聚合表里 `route_final` 的份额中，ring 图的份额是「回位扫描失败段」，不是 `route_all` 本身。
- 仓内现存的旁证：`benchmarks/raw/v082/timing-summary.md` 里 `ring_reposition` 聚合占 13.8%，而在 `success-to-the-successful` 单图上占 **95.7%**（该图扫描到并采纳了候选）；5 张 DNF 图在该文件中是 `status=dnf` 且 `no timing capture`，与「被预算砍掉、没跑到出计时」一致。

## 6. 证据四：进程内计数探针

monkeypatch 计数包装（进程内执行，不改仓内任何字节），在当前引擎（`main` @ `436c1ad`）上跑 i08，总墙钟 177.2 s：

| 包装函数 | 调用次数 | 累计耗时 | 占墙钟 |
|---|---|---|---|
| `_delivery_chain_probe` | **100** | **163.5 s** | **92.2%** |
| `Router.route_all` | 103 | 40.9 s | 23.1% |
| `Router.coincide_reroute` | 101 | 7.3 s | 4.1% |
| `ringlayout.place_ring` | 100 | **0.32 s** | **0.2%** |

`100 = 1 初始探针 + 9 降级候选 × 11 档旋转`（`REPOSITION_ROT_DEG` 共 11 档），与代码路径逐项吻合；i13 的 10 个候选对应 111 次。每次探针 = Router 构造 + `route_all` + coincide/midband/fan/arrival_flip + `anchor_snap` + 回归复核；而 `place_ring`（纯几何重排）100 次合计 0.32 s——**成本在「每候选每旋转跑一次全链探针」，不在构造**。`route_all` 的 23.1% 与 `coincide_reroute` 的 4.1% 是探针内部的组成部分（同一次调用被两层计数覆盖，不能相加）。

## 7. 回归 vs 口径变化：判定与根因

**判定：口径变化（新引擎模式链），叠加新功能的可修成本热点。**

1. **不是旧链路劣化**：旧引擎树上根本没有这条链（§4.1）；同图旧引擎 53.7–95.5 s 全过（§4.2）。
2. **新链每一步单价正常**：`place_ring` 几乎不耗时，`route_all` 单次也在秒级内；爆炸来自**组合**——无合格候选时全候选 × 全旋转 × 全链探针，最坏约 100–111 次。
3. **机器负载敏感**：同一批图在较安静的负载下 114.8–215.6 s 完成（§5），落在 ±2× 方差带内——DNF 判定是预算边缘现象。
4. **质量侧收益真实**：扫描成功时（如 i11）采纳了零交叉候选、交付质量提升。这不是「纯浪费」，是「深度换时间」的新口径——但最坏情况的代价没有被预算管理。

## 8. 修法方案（已登记待决；本页不实现）

| # | 方案 | 改动面 | 预期效果 | 风险 |
|---|---|---|---|---|
| A | **chord 代理预筛**：先以纯几何交叉计数（候选排序里已在用的量）预筛，只对交叉更小的前 k 个候选跑全链探针（k=3~5），其余跳过 | `_ring_reposition` 局部 | 最坏探针数约减半；失败路径有界 | 采纳率可能下降（跳过的候选可能合格）——需 sweep 验证交付质量零漂移 |
| B | **旋转阶梯早停**：失败路径上同一候选的前 2–3 档旋转探针全失败后跳过剩余旋转（旋转只影响碰撞地形，连续失败是强信号） | `_ring_reposition` 循环控制 | 失败路径探针数大减 | 可能漏掉深旋转档的合格候选；同样需字节级 sweep 验证 |
| C | **探针预算上限**：`_ring_reposition` 带确定性探针计数上限，超限放弃扫描（维持现有「不采纳则字节不动」语义） | `_ring_reposition` 签名 + 循环 | 失败路径上界固定，n10 全族回到预算内 | 上限内没扫到的合格候选丢失；确定性保持（计数是确定性口径） |
| D | **计时标记补齐**（正交、低风险，建议与 A/B/C 任一并行）：扫描开始/结束各打一个标记，失败路径不再污染 `route_final` 桶 | 计时层两处 `mark` | 计时聚合恢复诚实；不改变任何交付字节 | 无（纯计时层，零漂移已在 REPORT §9 验证） |

推荐组合：**D 先行（零风险）+ C（上界治理）**；A/B 需要全量字节零漂移 sweep 佐证后再议。落地时遵守：扫描后采纳候选的图（如 i11）交付字节必须零漂移或如实登记（byte-pinned 消费方纪律）。

## 9. 证据与复跑命令

- v082 sweep 原始数据：`benchmarks/raw/v082/`（`timing-summary.md` / `timing/*.txt` / DNF `auto.json`）。
- 历史 raw：`benchmarks/raw/random-n10-i*.auto.json`（2026-11-06 的 runtime 记录）。
- 复跑命令（任一图，现引擎）：

```
STDRAW_TIMING=1 python benchmarks/tools/run_stdraw.py \
  benchmarks/corpus/random/random-n10-i08.cld <outdir> auto
```

- 历史引擎态复跑：对产出 §4 sweep 的引擎树（63f5962）建独立 detached 工作树，在同一语料上重复上一条命令。
- 引擎代际核对：

```
git grep -c "STDRAW_TIMING" 63f5962 -- stdraw/layout_auto.py     # 0（无计时层）
git grep -c "ring-construct" 63f5962 -- stdraw/                 # 0（无模式链）
git log --format="%h %ci %s" -S "_ring_reposition" -- stdraw/layout_auto.py
```

## 10. 复验记录

- **复验日期**：2026-11-30（当前引擎 `main` @ `436c1ad`）。
- **结果**：§5 的 5 张图全部 rc=0，阶段表无一含 `polish_gated_reorder` 段；`ring_reposition` 邻域扫描占墙钟 97.1–99.2%；stderr 逐图打印「9/10 demotion candidates scanned」；历史引擎态（63f5962）同 5 图 350s 内全部 ok（53.7–95.5 s）。
- **与 2026-11-20 原归因的差异**：机制结论一致（ring-construct 链 + 邻域扫描）；绝对墙钟数字不同（本轮更安静，5 图 114.8–215.6 s vs 原轮 204.9–675.1 s）——这正是 §10.3 声明的 ±2× 同机方差，机制结论不依赖绝对秒数。
- **交付侧对照（旁证，非本页判据）**：同一批图两代引擎的 `crossings` 分别为现引擎 1/0/1/0/2、历史引擎 2/0/0/2/4（顺序 i08/i11/i13/i15/i18）——交付本身也变了，与「口径变化」一致，不是同一交付物变慢。

## 11. 验收对照

- [x] 5 张 DNF 图逐张有阶段级归因（§5 表 + 逐图 stderr）
- [x] 「回归 vs 口径变化」有数据支撑（§3 图同源 + §4.1 引擎代际 + §4.2 同图双引擎对照 + §6 函数级计数）
- [x] 可修热点给出修法方案（§8，登记待决，不实现）
- [x] REPORT §10.4 补注更正段（指向本页）
