# stdraw20 · 43 图 plain-auto 漂移登记册（A 档双腿机制，stdraw20 版）

> 开册：2026-12-19（承接会话）。机制来源：Hermes `docs/a-tier-drift-registry.md`
> （移交包 `docs-hermes/`），按 stdraw20 实况改写。

## 0. 用途与边界

- 本册登记 **plain-auto 管线**（默认 `--recipe auto`，无旗标）在 43 图语料
  （`_handover-from-hermes/fixtures/sweep-43figs/new/`，Hermes 考卷）上的
  逐字节漂移。工具 = `w0/tools/sweep43_doublerun.py`（双腿同树字节一致 =
  确定性证明；`--baseline` 逐图比对 = 漂移面 + 质量非回归）。
- **管线口径纪律（12-19 归因卡判例）**：auto 输出永不与 replay 记录比 grade。
  本册只管 plain-auto；手排保真基准（corpus-100，`redeliver_corpus_100.py`
  回放 `positions-*.json`）是另一道验收题，其记录存 `w0/dbg4/corpus-100/`
  与 `closure-truth-2026-12-09.json`，不在本册比对面内。
- 登记 = 承认字节变了 + 用逐图质量对比证明没有变差；**不存在「刷基线」**
  这个动作。每条登记写明：批准来源 / 变更内容 / 两腿口径 / 汇总数字 /
  漂移归因 / 逐图表。一条登记对应一次合入 table-veto 的默认行为变更。
- manifest 存**原始特征**（grade/gates/交叉三口径/placement/n/m/min_clear/
  六件套 sha256/引擎 HEAD/秒表），不存定价分——换权重可离线重算。

## 登记 #0 · 继承基线（2026-12-19，sweep43 首跑，双腿字节一致）

- **确定性**：43 图 × 2 腿六件套 sha256 **全部一致**（DETERMINISM OK）；
  每腿墙钟 14.1 分钟（同机）。
- 引擎 HEAD：45aeb25（卡 A λ tie-break 收官提交）。产物位：
  `w0/dbg4/takeover-1219/sweep43-baseline/`（manifest-leg1/2.json +
  leg1|leg2/<fig>/ 六件套）。仓内考卷源 = `tests/fixtures/sweep43/`。
- **覆盖 42/43**：`tragedycloud-10` 的考卷 DSL 含 `@anchors src=…,dst=…`
  行内锚指派（Hermes 线方言；stdraw20 语法 = 仅 `@loops` 尾注，
  `dsl.py:32`），解析拒绝、无证书——**票**：从 Hermes main（`stdraw-archived`
  仓）移植该语法或按 stdraw20 方言重导该板；移植前本册按 42 图口径运行。
- **grade 面（plain-auto 基线，诚实记录）**：
  - classic 22 可解析板：**19 best**（全部 n≤6 模板族：ring-cycle ×8 /
    column-chain ×7 / bowtie-vertex ×3 / symmetric ×2 / spine-wing ×1，
    全部 c0/v0/press0）；**3 uncertified** = 恰为三张 n=10 板
    （bullwhip-10 / growth-burden-10 / success-to-the-successful，
    layered 或 ring 兜底，各 c1/v1）。
  - random-n10 ×20：**全 uncertified**（基线既知状态；i04/i12/i16 另有
    rc=1 = 几何报告 fail>0 约定口径，证书照常落盘）。
  - **结构性规律**：n≤6 模板板全 best；n=10 板无一 best——引擎自排的
    n=10 质量缺口与本册起点基线一并诚实入账（v2.1 S1 质量档的改进空间）。
- 本册后续用途：任何 table-veto 默认行为变更 = 43 图重跑（`--baseline`
  本基线）→ 漂移表 → 登记。CI 快相位 = `checks-determinism`（10 小图
  抽样双跑字节门，已入 `.github/workflows/ci.yml`）。

## 附 · 12-19 plain-auto 四板参考件

经典 w2 语料四板的 plain-auto 参考件（`w0/dbg4/replan-1215/`）：
`lambdacheck-real-*` = λ 版腿、`lambdabase-real-*` = pre-cardA 基线腿，
两腿六件套 sha256 全同（卡 A 零字节影响）。参考值：
credit uncertified c2/v4 · climate uncertified c3/v3 · beer certified_b ·
antibiotic best。后续 plain-auto 演化以此链比对。
