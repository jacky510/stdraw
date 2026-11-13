# stdraw20 · 上游 0.8.1 同步记录（2026-11-13）

> 背景：源项目 stdraw 在我们 fork 点（`4cd7d38`，v0.8.0+5）之后于 main 上合入
> 0.8.1（tag `v0.8.1`，11 个提交）。jacky 指示核对 stdraw20 是否存在同类 bug。
> 结论：**fork 使 stdraw20 继承了全部 8 张修复单所针对的 bug**——本轮全部吸收。

## 1. 修复清单逐项核对（stdraw20 同类 bug 均存在 → 已同步）

| 清单项 | stdraw20 状态 | 处置 |
|---|---|---|
| 一.1-3 manual 硬门回退（压框 6px 附加区/净距 16/双向对 ≥4px + lens 偏移） | 存在（fork 点无此机制） | `57dbf04` 整体落地 |
| 二.1 端点命中（nearest-wins + 屏幕像素半径） | 存在 | `5ff1e6a` 落地 |
| 二.2 弧线拖拽瞬移（ctrl 逐帧增量 + freezeArcBase 重冻结） | 存在 | `5ff1e6a` 落地 |
| 三.1 svg 高度定标（max-height 单屏） | 存在 | `05cddf6` 落地 |
| 三.2 浮动把手伪 mouseleave（elementFromPoint 仲裁 + 120ms 兜底） | 存在 | `3b81c1f` 落地 |
| 三.3 drag-follow 探针期望模型过期 | 存在 | `f804461` 落地 |
| 三.4 消费端复现配方（PIN 环境） | 缺文档 | `88fcbe5`+`951fc40` 落地 |
| 三.5 ci_checks 直 import 缺 sys.path | 存在（潜伏） | 随 `57dbf04` 落地 |
| 三.6/261a34e 泄漏清理 | 已等价完成（我的 `4459108`） | 上游提交跳过 |
| f412b89 D0 ortho 交付禁令 + 评分契约自白 + ring 候选观测 | 部分（D0 已被更彻底的退役覆盖） | 取 auto 侧全部增量；v1 侧丢弃（见 §2） |
| 4c3cfb4 chrome（hint 参数/暗色对比度）+ 0.8.1 版本号 | chrome 修复有用；版本号属版本收尾 | cherry-pick 后回退版本面 6 文件 |

## 2. 三处 stdraw20 适配（与上游语义的差异点）

1. **证书契约测试**（`tests/test_certificate_contract.py`）：上游版引用 v1
   `certificate()`；按退役 + K4 改写——枚举 `best|certified_b|c|uncertified`、
   `caliber="v2-hardgates+graded"`、断言 `schema_version/joint_threshold`、
   库默认不声明 deliverable、v1 符号已删除。
2. **门 L**：上游保留 ortho 配方做 D0 对照渲染；stdraw20 已退役——对照反转
   为「`--recipe ortho` 必须被 CLI 拒绝（退役 = 被禁产物根本无法产生）」。
3. **manual 快照落点**：`_manual_base` 定义被 pick 放进 `_route_edges`（W3
   重构后的作用域错位，NameError 20 败）；重新安放在 layout() 编排器
   `_route_edges` 调用之后（manual 路径中间无重枚举/探针改写，语义等价），
   删除死副本。
4. **grade_semantics 文本**：按 K4 改写（分级窗口、certified_b/c 条件、
   joint_threshold 自描述），替代上游的两值文本。

## 3. 顺带入仓的上游内容

- `docs/grading-contract.md`（评分单一真源）+ `check_docs_consistency` 的
  grade-token 门 + `check_no_ortho_delivery.py` + ring 候选观测块（证书
  `mode_decision_trace.ring_candidates`，D3 观测不动选择键）+ ring 候选
  全量扫描报告与工具 + `success-to-the-successful.cld` 新经典语料
  （**tier A 唯一键 59 → 60**）+ AGENTS.md 两节（上游已获批）。

## 4. 验证

- 全量 pytest：**209 passed / 1 skipped**（193 本分支 + 上游新增
  manual-fallback/ep-hit/certificate-contract 等用例）。
- ci_checks：**全相位通过**（1751.6s；H2 现为 20 经典图；门 I 重渲后过；
  门 L 按退役语义过）。
- demos 重渲（证书新增自白字段；html 字节不变——加性字段不进渲染面）。
- 新锚腿与对 w1-anchor 的预期差异（`w081-sync` 60 键 vs `w1-anchor` 59 键，
  磁盘全码核验）：**layout.json / graph.json / graph.cld / loops_audit.json /
  geometry_report.json 全部逐字节相同**（上游「auto 零漂移」声明在本分支
  复核成立）；grade/grade_note 全部不变；certificate.json 全部恰好多自白
  四字段 + ring 图的 `mode_decision_trace.ring_candidates`（37 张）；
  demo-2d.html 全量变化 = 上游三类渲染面变更（svg 高度定标 CSS、hint 文案、
  内嵌交互 JS）；新图 `classic/success-to-the-successful`（第 60 键）。
  **结论：SYNC EXPECTED-DIFF ONLY (PASS)**。`w081-sync` 腿即 W6+ 各卡新锚。

## 5. 待办与口径

- **字节锚换锚**：证书因自白字段全量变字节 → `w081-sync` 腿成为 W6+ 各卡
  的对拍基线；tier A 唯一键 59→60（docs 各处「59」口径按此更新）。
- cherry-pick 保留的上游提交信息含内部卡号（`-x` 原样）——推送前需按泄漏
  门禁改写信息（W9/推送时处理，本地无碍）。
- 版本号仍 0.8.0（按 AGENTS 版本收尾纪律留给 jacky 在场批）。
- 上游「待你拍板」T1（端点落锚口径 A/B）：上游按 A 落地；stdraw20 随之
  继承 A，B 若改主意需返修卡。
