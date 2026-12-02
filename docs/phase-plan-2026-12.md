# stdraw 阶段整顿与下一阶段计划（2026-12）

> Engineering doc, maintained in Chinese — English overview: README.md

## 0. 目的与边界

- **性质**：阶段规划文档——盘点近 30 天交付、收敛出**唯一一张**下一阶段计划表；本卡不
  改引擎代码、不碰发布面。执行拆卡在 fleet 侧按本表推进，本文档为计划正本。
- **口径基线**：现行版本线 0.10.x；能力上限 n≤20（`docs/breadth-freeze-policy.md`）。

## 1. 现状锚点（实测 2026-12-02）

| 项 | 实测值 |
|---|---|
| main = origin/main | `12e5646`（2026-12-02 09:40，§21 conformance 基线探针，登记 #18） |
| 最新 CI | run `46789210912` 全绿（7 success + 1 skipped） |
| 版本 | `0.10.2`（`stdraw/__init__.py` / `pyproject.toml` 实读；tag `v0.10.2`，2026-11-29） |
| 近 30 天提交 | 369 commits（`git rev-list --count main --since=2026-11-02`） |
| 工作树 | `git status --short` 为空 |
| 在跑收口批次 | 英文判决表补 §21.4 行 3.0（中英不同步，实测缺行）+ F2 成员弧终态弦复检（2 条边 `arc→line`）；该批次完成后 §21 conformance 由 87/93 升至 89/93 |

## 2. 近 30 天阶段回顾（版本线 + 证据）

| 版本 | 日期 | 主题 | 证据（commit / CI run / 文档） |
|---|---|---|---|
| 0.8.0 | 11-11 | UI-A 主题基线（浅/深×2D/3D）+ 线规则 v1（中点/黄金点/直弧分级）+ 验证档位落地 | tag `v0.8.0`；`docs/ui-theme-spec-a.md`；`docs/validation-tiers.md` |
| 0.8.1–0.8.2 | 11-12→11-20 | planarization P3（非平面降级链 L0/L1/L2 + 交叉 marker）+ dense/radial 排布 + 历史 author 重写 + 全语料重测刷新基准（Phase 0-1） | tag `v0.8.2`；`docs/m1b-planarization-ablation.md`；`docs/planarization-degrade-contract.md` |
| 0.9.0 | 11-23 | 85 提交收口（含 3D 层物理删除、金标准集、发布面门禁） | tag `v0.9.0`；AGENTS.md 版本节 |
| 0.10.0 | 11-28 | 回路默认弧线 + 回路中心标识 + 交互层 opt-in + agent 接口（语义提示/结构化错误面/规模拒绝） | tag `v0.10.0`；`docs/agent-interface.md`；`docs/dsl-spec-v0.1.md` |
| 0.10.1 | 11-29 | 角落图例（色线+名称）替代药丸层 + 语义提示交付状态回填 + 证书口径清理 | tag `v0.10.1`；登记 #12 |
| 0.10.2 | 11-29→11-30 | §21 联合锚位+线型判决表 + 退化弧→直线 + 反侧弧降级（`ARC_NEAR_PENALTY` 25→35）+ 发布面门禁（gallery manifest 成对哈希）+ sag 口径统一 | tag `v0.10.2`；CI run `46401650149` 全绿；登记 #13–#16 |
| 0.10.x 未发版收口 | 12-02 | 回路成员直线默认（owner 2026-11-30 裁定，评分序反转 + preset 层 + 记账三件齐改）+ B 否决层 conformance 基线 | `5b984e5`（CI `46783360720` 绿）、`12e5646`（CI `46789210912` 绿）；登记 #17/#18 |

**验收线**（近 30 天全部走完）：金标准 8/8 ALL GREEN 且 baseline identical；发布面
门禁含负控（篡改 1 字节 → FAIL → 还原回绿）；漂移登记册 #1–#18 逐条可追溯
（`docs/a-tier-drift-registry.md`）。

## 3. 模型口径审计（结论：本仓零残留）

`git grep -iE "K3|GLM.?5\.4" -- docs README* AGENTS.md` 全部命中均为**图论参考真值**
（K5=1 / K3,3=1，Kuratowski 图，见 `docs/crossing-exact.md`、登记册表行、
`docs/m1b-planarization-ablation.md`）——与 LLM 模型选型无关。本仓为纯工程仓，
**不含任何模型选型表述，无需标注「历史」**；fleet 治理域的历史模型名口径由治理侧
统一标注，不进本仓。

## 4. 下一阶段唯一计划表

列 = 优先级 / 事项 / 验收门 / 依赖 / 预计规模 / 是否需 owner 拍板。**表外无隐式开关**：
凡影响交付行为的项全部在表内，且各项只按本表执行。

| 优先级 | 事项 | 验收门 | 依赖 | 预计规模 | 需 owner 拍板 |
|---|---|---|---|---|---|
| P0-1 | 收口批次完成（在跑）：英文判决表 §21.4 补行 3.0（中英行号序列逐行对齐）+ F2 成员弧终态弦复检 | conformance 目标图 5/5；全库 A/B 逐边漂移清单 + 登记 #19；金标准 8/8（0 变化才允许重录）；泄漏/语言/docs/publishing 四门全绿含负控；CI 绿（红一次即停） | — | 小（1 张卡，在跑） | 否 |
| P0-2 | §21 判决表 conformance 追齐 ≥99%：修复剩余 4 条背离边（89/93 → ≥92/93），含 2 处待裁规格（§5.1/§5.2） | `scripts/conformance_baseline.py` 一致率 ≥99% 且剩余背离边全部 gate-clean 记账；金标准零回归；全库 A/B 漂移登记；独立复核卡（验收官，DS 通道） | P0-1 | 中（1–2 张卡） | **是**（两处规格，见 §5） |
| P1-3 | 既有缺陷小修批（已登记未修）：a) `planarized_layout._l1_deterministic` worker 失败回退路径少传 `cores`（该路径触发即 TypeError）；b) A 档计数口径统一（`sweep_tiers.graph_list("A")` 62 条目 / 60 唯一 vs `docs/validation-tiers.md` 61 图）；c) `sweep_tiers` WARN 盲点（rc=0 且无 layout.json 时 `engine` 键不赋值、WARN 块不进） | 全语料目录树逐文件 sha256 零漂移（含 rc=1 硬门 FAIL 图的落盘产物）；金标准 8/8；CI 绿 | P0-1 | 小（1 张卡） | 否 |
| P1-4 | 验证资产固化：font-independence 快门（有字体/无字体渲染逐字节比对）与 conformance 脚本从临时工作区固化进 `tools/` + CI 相位 | CI 上实跑全绿 + 负控红一次（关掉判据即绿）证明有牙；新文件过泄漏/语言门 | — | 小（1 张卡） | 否 |
| P1-5 | **0.10.3 版本收尾**：bump + tag + Release + PyPI + AGENTS.md 版本节（受保护文件） | 版本收尾清单：全量 sweep 双跑字节一致、金标准 8/8、CI 绿、发布面门禁、AGENTS.md 版本节 owner 批准后写入 | P0-1、P0-2、P1-3、P1-4 | 小 | **是**（版本收尾须 owner 在场，既有硬限） |
| P2-6 | 消费方换装评估（域外产品线，pin 现停 0.8.0 档）：0.10.x 默认行为变更（回路成员直线默认、图例改版、退化弧→直线）对 pin 产物的影响评估与升级 | 消费方产物逐字节登记 + 消费方域验收；本仓只出影响面清单（登记册既有条目为输入） | 0.10.3 发版 | 中 | **是**（跨域协调，由 fleet 主 session 派卡） |
| P2-7 | 观感登记项（不排期，触发条件明确）：a) 证书面板第二块 ~11px 行距渲染偏移（重截配方已知偏差，仅面板内容变更时重截并披露）；b) 拉丁标签节点卡宽随字体环境变化（既有边界，不在 CI 逐字节门内） | — 触发条件：a) 证书门表变更的版本；b) 若决定收口则单开卡 | — | — | b) 待评估（不阻塞任何行） |
| P3-8 | 广度冻结延续：新能力卡一律先 triage（`docs/breadth-freeze-policy.md`，owner 2026-11-14 拍板）；0.10.x 期间不开新能力、不做 n30/n50 任何形态重测 | — | — | — | 否（既有政策） |

## 5. 待 owner 拍板项（附推荐与理由）

1. **§3.1 回路和弦（F1）**：`tragedy-of-the-commons` 的 `total->gain` 表判决 `arc`，
   终态交付干净直线（press 0 / 净距 127 / 角 90° / 交叉 0）。
   **推荐 A（改表）**：§3.1 行加「和弦 gate-clean 时直线」条件——与 §21.8「回路成员
   直线默认」（owner 2026-11-30 裁定）同一取向，改动面 = 表 1 行 + 1 条边，引擎零改。
   备选 B（改引擎补弧）：影响面大（19 图 69 边级别，登记 #17 先例），不推荐。
2. **§1.1 互指对窄缝对（F3b）**：窄缝互指对当前 lens/rail 双轨之外是否补透镜候选。
   **推荐 A（暂不扩池）**：既有 `mutual_straight_reroute` 已覆盖该形态，扩候选池影响面
   未评估；先按 Y8 记账，攒样本后再评估。备选 B（扩池）：需先出影响面评估卡。
3. **0.10.3 时间窗**：版本收尾须 owner 在场（既有硬限），建议 P0/P1 全绿后约窗口。
4. **消费方换装（P2-6）**：跨域，由 fleet 主 session 拆卡，本仓只出影响面清单。

## 6. 执行纪律（沿用既有口径，不在本表新增开关）

- 分支命名不带内部标识（泄漏门三模式：内部单号 / 本机路径 / 审批短语不进被跟踪文件
  与 commit message，pre-push 物理拦截）；收口提交前 `git log --format=%B` 扫描。
- CI：推送后后台挂看到终态，红一次即停、不二次推送；本地全量 pytest 不作收口门，
  权威判定 = 远端 CI。
- 版本号演进延续 0.10.x；发布面（README* / demos/ / docs/gallery/ / SKILL.md）改动走
  publishing-face acceptance 含负控。
