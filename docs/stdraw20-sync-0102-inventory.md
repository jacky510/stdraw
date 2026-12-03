# 上游 stdraw 0.9.0 → 0.10.2 吸收盘点（2026-12-02）

> 同步范围：上游 `50971c8..3951a51`（122 提交，0.9.0 → 0.10.2 + 未发版
> 收口；30 天 369 提交的版本线 0.8.0→0.10.2 见上游
> `docs/phase-plan-2026-12.md`）。方法沿用 0.8.1 同步先例：逐主题定性 →
> 同类 bug 核查 → 语义移植（cherry-pick 因两侧管线各自拆分而不可直接
> apply）→ 全门验证。
>
> **重要背景**：stdraw20 的校准经验总结
> （`docs/stdraw20-manual-calibration-lessons-for-stdraw.md`）已被上游
> 吸收并走得更远——正则门降级（`0d1a41b`/`3469512`）、环成员直线默认
> （owner 2026-11-30 裁定，评分序反转）、退化弧垂距判定、§21 联合
> 锚位+线型判决表全部是该校准方向的工程化。本轮吸收 = 把上游**已测试
> 的实现**搬回 stdraw20，不再各自重推。

## 一、主题归类与裁定

| 主题 | 上游提交（代表） | stdraw20 现状 | 裁定 |
|---|---|---|---|
| **线型阶梯 + §21 联合锚位+线型判决表**（环成员直线默认 + 可读弧地板 + 退化弧→弦/抬升 + 反侧弧罚 + STRAIGHTEN 门 + 三桶审计 + **纯决策层 edgestyle.py + conformance 探针**） | `1121b4d`/`8cf9bd7`/`eae64fe`/`cd9a537`/`fe1f4b4`/`12e5646` | 环弧偏好武装仍在（`_loop_arc_sides`，jacky 11-21 本地裁定——**被上游 11-30 新裁定取代**）；无退化弧处理；**纯决策层已移植并刷到上游 264800c（stdraw/edgestyle.py，零行为）、conformance 探针已更正并重出基线**（624 边：83% 匹配 / 108 分歧 / 28 clean-row contradiction，见 §二.1；12-02 记录的 79 / 133 / 55 因探针垂距 bug 作废） | **卡 A 重定义（合并原 A+C）：表驱动联合判决**，三阶段——①探针基线（✅ 12-02 出、12-03 更正）②**decide() 前置于锚位选择**（弧感知锚位：金点槽位随线型出；最小切口实验已证伪"单纯去偏好"，education 金丝雀 cb→uncert，见 §二.1）③路由出口 veto 层（行为卡，全语料重祝福）。分歧 population 见 §二.1 |
| **manual 口径正则门降级**（cv_le_035 manual 永不门控） | `3469512` | manual 回放仍被 cv/pitch/column 拒（manual12 实证：0 交叉/0 压框仍拒证） | **✅ 本轮落地**（metrics.py，语义移植：manual 时三键移 reports + 分级读取 .get 安全；auto 字节不变） |
| **路由提速包**（精确下界候选剪枝 + 互惠间距 memo + bbox 预检，byte-identical） | `a0e2b55` | **整体缺失**（无 EvalCache 类——上游缓存架构为 fork 后演进） | **立卡 B**：移植需连同 EvalCache 架构一起（非小卡），性能卡带墙钟协议 |
| **3D 物理删除** | `81901db` | 仅休眠（layout3d/render3d 在、CLI 已 no-op） | **✅ 本轮落地**（文件删除 + themes 3D 组删除 + --theme-3d 删 + --skip-3d 静默 no-op；roadmap M4 片①前置已预授权） |
| **§21 联合锚位+线型判决表 + conformance 探针** | `fe1f4b4`/`12e5646` | 无（锚位/线型决策散布在 edgerules/_loop_arc_sides/routing） | **立卡 C**：表驱动判决 + conformance 探针思想值得引入本仓的锚位工作（与 §11b 走廊感知路由合并评估）；工程量大需专项 |
| **golden archetype set**（8 原型 + gate 脚本 + CI phase M） | `39830f9` | 无（语料回归用 W2 协议 + 零扰动门） | **立卡 D（治理，低优先）**：原型指纹门是便宜的漂移预警，可与漂移登记册实践一起引入 |
| **漂移登记册 / breadth-freeze / negatives-library**（治理文档） | `bf8b0a1` 等 | 无正式登记册（交接文档承担同职能） | 建议引入轻量版（登记册思想：每条行为漂移一行、可追溯） |
| **loop-reading 层 + lens-chain 模式**（@delay DSL + 环标签/延迟标记注释层 + lens-chain 排布） | `f122377`/`ec0fdaa`/`d96a2ce` | 无 | **维持缓期**（handoff §9.5 先例：产品特性，交付字节面大，研究基线会失效 → 产品合并期） |
| **agent 接口**（语义提示/结构化错误面/规模拒绝/@anchors 指定诚实化/提示消融回填） | `9466a8e`/`960d5e9` 等 | 无 | 缓期（产品面冻结） |
| **角落环图例 + 解析标签宽** | `8669d9b`/`ef9a257` | 无（药丸层两仓同在） | 缓期（产品面）；解析文本宽的思想适用于本仓 textmetrics（记入 §11b 卡） |
| **--interactive opt-in** | `ac01d75` | 交互层默认在 | 评估后缓期（stdraw20 交付面冻结） |
| **packaging**（wheel 数据 + sdist 套件） | `1c60d6e`/`e9fea1d` | 未做（本地仓不发布） | 缓期（发布时一并） |
| **上游 P1-3 已登记未修小缺陷** | phase-plan §4 | a) planarized worker 回退缺参——本仓 planarized.py 为独立移植，无此代码路径（N/A）；b) sweep 计数 62/60——本仓 sweep 同类计数已修（W1）；c) sweep WARN 盲点——**待查本仓 benchmarks/tools/sweep_tiers.py**（下一会话小修批） | 记入清单 |

## 二、本轮已落地

### 2.1 表驱动联合判决：conformance 基线（点子采纳的第一步）

方向（jacky 2026-12-02 指示）：锚位×线型的选择用一个二维判决表约束，
取代散落各处的零散约束（edgerules 预设 / `_loop_arc_sides` / 路由罚项
/ 锚角门的各自为政）。上游实现 = 纯决策层 `edgestyle.py`（EdgeFacts →
有序不重叠行 decide() → I1/I2 一致性 → 曲率带/长度预算 → rail/lens
语义前置）+ conformance 探针（交付形状 vs 同 facts 下表判决，逐边记账）。

**判决表**（`stdraw/edgestyle.py`，引擎无任何模块 import 它 = 零行为）：
- 12-02：纯决策层移植（上游同步点 `3951a51` 版本）。
- 12-03：刷到上游 `264800c`（owner 2026-12-02 裁定）。行 3.1 环路弦线
  改**直线优先**（废止 11-25 的自愿弧默认；直线不过硬门时由 §1.4
  强制阶梯给弧 → 折线 → 诚实回退）；行 1.1 离轴互惠对：可交付弧达到
  6px 可读地板才判 lens，否则平行直线对（lens-offset-pair）是**合格
  形态**（rail，带 yield 记录，不算降级）；`_ok(RAIL)` 去掉 axis 前置。
  上游表测试 `tests/test_edgestyle_table.py` 一并移植（29/29）。

**探针更正**（`w0/tools/conformance_baseline.py`）：12-02 记录的基线
（79% / 133 / 55）**作废**。原因是探针适配版把候选弧的曲线采样中点当
控制点算垂距，垂距被少算一半，一批可行弧被判成不可行，表判随之走偏。
修正时一并对齐上游口径：垂距取候选自带的控制点；强制弧豁免曲率上界；
离轴互惠对只看 6px 地板；交付分类按 12-02 裁定（离轴互惠对的直线或
扁平弧记 rail）；`--min-match` 门齿；缺 layout 的图显式计入，不再静默
缩小分母；`wrap` 归入折线。本仓保留的差异：无 rail 交付（轴上互惠对
rail_ok 恒 False，由表的角色拆分决定）；可行性用生产候选池
`_candidates` + `_edge_stats` 的**绝对**门口径（压框 0 / 无交叉 /
净距 / 锚角 ≥ 20°）——上游用 `edge_gate_check` 相对交付基线，本仓
veto 层采用哪种验收口径留到卡 A ③ 定。

**归因**（同一批 layout：`w0/dbg4/w2-m1a2-final`，30 图 624 边）：

| 测量 | 表判 = 交付 | 分歧 | Y8-only | clean-row |
|---|---|---|---|---|
| 12-02 记录（同步点表 + 有缺陷探针） | 491 | 133 | 34 | 55 |
| 同步点表 + 修正探针 | 516（83%） | 108 | 34 | 31 |
| **新表 + 修正探针（现行基线）** | **516（83%）** | **108** | 34 | **28** |

换表只改了 4 条边的判决（3 条影响分类计数）；其余变化全部来自探针
更正（互惠对透镜 17、强制弯弧 4、交付分类口径 3、`wrap` 1）。旧记录
另存于 `w0/tools/conformance_baseline.2026-12-02.json`。

**修正后的分歧结构**（现行基线；逐边清单含 flags / feasibility，在
`w0/tools/conformance_baseline.json`）：

| 交付 → 表判 | 条数 | 类别 | 说明 |
|---|---|---|---|
| 弧 → 折线（axis-yielded） | 29 | 带 yield | §1.3 轴上单边"永不弧"：脊柱同列上下两节点之间的边直线不可行，表判绕行，引擎给弧 |
| 弧 → 直线（honest-fallback） | 19 | Y8-only | 交叉边：交付几何本身过不了交叉门 |
| 折线 → 直线（honest-fallback） | 15 | Y8-only | 同上 |
| **弧 → 直线（default）** | **10** | **clean** | 环成员装饰性弧（`_loop_arc_sides`，11-21 裁定存量）：直线可行却交付弧 |
| 弧 → 直线（axis-yielded） | 6 | 带 yield | 轴上互惠对的"离轴半边" |
| **直线对 → lens** | **6** | **clean** | 离轴互惠对：表判可交付可读透镜，交付的是平行直线 |
| **折线 → 弧（forced bend）** | **5** | **clean** | 直线不可行且弧可行，却交付折线 |
| **直线 → 折线（forced detour）** | **3** | **clean** | 直线与弧都不可行，却交付直线（education `quality->achieve` 等） |
| 弧 → 折线（forced detour） | 3 | clean | 同上，交付弧 |
| 弧 / 折线 → 直线（axis blind） | 8 | 带 yield | 轴上单边三种形状都不可行 |
| lens → rail、折线 → rail、折线 → lens | 2 / 1 / 1 | 2 带 yield + 1 clean | 互惠对形态 |

Y8-only 34 条**全部**是交叉边（13 条在 certified_b 图、21 条在
uncertified 图）——表的"诚实回退"成立，不是口径问题。

**对主卡的影响**：
1. 12-02 把"交付弧 vs 表判绕行 36"归因为曲率带违例，**不成立**：
   修正后的 32 条里 29 条来自 §1.3 轴上单边行，是被探针缺陷掩盖的。
2. "环弧偏好存量"实际是 10 条环成员装饰弧 + 6 条轴上互惠半弧，远
   小于记录的 61。
3. 最大的一类（29 条脊柱同列节点间的弧）是否按表改成折线绕行，是
   owner 的线型裁定——**待 jacky 拍板**，在此之前不进 veto 层的默认
   范围。实情：29 条全部是环成员边，分布在 17 张图；28 条的同列两端
   之间夹着另一个节点（直线被挡），另 1 条是
   `customer-service-erosion standard->time`；29 条都是弧可行、直线
   不可行、折线可行——若 §1.3 允许轴上的**强制**弯走 §1.4 阶梯
   （弧优先），这 29 条全部判为 forced bend = 吻合。方向上它与校准
   总结 §一 / §二（"弧是平滑的绕行"）及交通图人工稿（`service→transit`
   为弧，正在此类）一致，与表的 §1.3"轴上永不弧"相反。
4. 表不认识环极性：全语料 148 条交付弧里 146 条落在环成员边上
   （B 类 97、R 类 49）。edgerules 规则 3 的"B 类 = 弧"只有在直线
   可行时才构成 clean-row，本语料仅 1 条。
5. clean-row contradiction 的可执行目标 = 10 + 6 + 5 + 3 + 3 + 1 = 28 条。

**最小切口实验（2026-12-02，已回退——金丝雀证据）**：直接停止
`_loop_arc_sides` 的环弧武装（直线默认的最小实现）在全语料上
**净 -1 图**：traffic 维持 cb，但 education-quality cb→uncert
（3 处交叉：`classsize->attention` × `funding->teachers` 的直线弦
互穿——旧外弓弧本可避开）。根因 = §21 表的核心论点本身："弧需要
金点槽位出弓，直线要中点——**两者不可分离决策**"。锚位对按直线就近
选择后，外弓弧候选在这对锚上不存在或压框（press 罚 4000），路由器
只能选交叉直线。**结论：表驱动必须连同弧感知锚位一起落地
（decide() 在锚位选择之前给线型），单纯去掉偏好是欠deliver的**。
education-quality = 该卡的金丝雀。

### 2.2 其余落地

| 卡 | 内容 | 验证 |
|---|---|---|
| **S1 manual 口径正则门降级** | `metrics.py`：manual（--from-layout）回放时 `cv_le_035`/`pitch_uniform`/`column_snap24_ge_060` 三键移入 reports + 降级注；分级读取 `.get(k, True)` 化（5 处）；auto 管线键恒在 = 字节不变 | manual12-traffic 回放 uncertified → **certified_b**（几何事实全优如实放行）；customer-service-erosion layout+certificate 字节恒等 |
| **S2 3D 物理删除** | 删 `layout3d.py`/`render3d.py`/`tests/probe_3d_arrows.py`；themes 3D 组（3178 字符）与文档提及清除；`--theme-3d` 删；`--skip-3d` 静默 no-op | themes 导出面完好；15/15 主题测试绿 |

## 三、立卡清单（按优先级，供后续会话开卡）

- **A. 表驱动联合判决**（合并原 A"线型阶梯移植" + C"判决表 + conformance
  探针"，即 §一 的重定义）：
  ①探针基线 ✅（12-02 出、12-03 更正，§二.1）
  ②**decide() 前置于锚位选择**（弧感知金点槽位：表判弧时从金点出弓，
  表判直线时取中点；education-quality 金丝雀；取代 11-21 环弧偏好裁定
  ——上游 11-30 / 12-02 裁定，与校准总结 §一"链直弯弧"同源）
  ③路由出口 veto 层（行为卡，全语料重祝福；**范围待 jacky 拍板**：
  29 条脊柱同列节点间的弧是否纳入，§二.1）。
  验收 = 全语料重祝福 ≥ 23/30 且 education 保持 certified_b +
  conformance clean-row 下降 + 交通图对照（jacky 人工稿的 9/13 弧线
  分布应被逼近）+ 测试全绿 + 非 dense 零扰动门 23/23。上游参考实现：
  `1121b4d` + `8cf9bd7` + `eae64fe` + `cd9a537` + `e0ead16` + `264800c`。
- **B. 路由提速包**（性能卡，byte-identical）：EvalCache 架构 +
  `_cand_lb` 剪枝 + pairsep memo + bbox 预检。验收 = 全码腿字节恒等
  + 墙钟对比（上游 golden 均值 1.63→0.99s）。参考 `a0e2b55`。
- （原 C"判决表 + conformance 探针"已并入 A。与本仓 §11b 走廊感知
  路由的合并评估仍待做——两者都在"锚位 + 线型决策"域。）
- **D. 治理轻量化**：漂移登记册轻量版 + golden 原型指纹门。
- **维持缓期**：loop-reading/lens-chain、agent 接口、图例、
  --interactive、packaging（理由见 §一 表）。

## 四、同源收敛注记

上游 11-30 的"环成员直线默认"裁定与本仓 11-21 的"环弧外弓"裁定是
**同一所有者的两次相反裁定**——时间序 = 后者胜（与校准总结 §一
"链直弯弧"一致：弧是给必须折返的长边用的，不是环路装饰）。本卡 A
落地时在代码注释里同时引用两个裁定并标注取代关系。

## 五、同步点之后的上游增量（2026-12-03 盘点）

上游 main 在同步点 `3951a51` 之后新增 6 个提交（含 2 个合并提交）和
1 个在途分支，全部落在判决表这个方向上：

| 提交 | 内容 | stdraw20 处置 |
|---|---|---|
| `e0ead16` | 路由出口阶段的环成员直线复核：规则 3.0 成员的终弦在出口阶段再过一次硬门，干净则弧 → 直线（44 图语料 2 图 3 边变化，全部弧 → 直线） | **未吸收**（行为变更，归卡 A） |
| `eef4371` | sweep / planarized 小修：tier-A 列表去重与真实图计数、缺 layout 的 WARN、L1 fallback | **未吸收**（小修批；先核对 `benchmarks/tools/sweep_tiers.py` 是否同病） |
| `cbcd461` | 字体无关性快门 `tools/font_independence.py`；conformance 探针 `--min-match` 门齿 + CI phase N | 探针门齿已按本仓语义移植（缺 layout = 失败）；字体快门与 CI 接线未吸收 |
| `264800c` | owner 12-02 裁定：环路弦线直线优先、互惠对平行直线为合格形态；`edgestyle.decide()` 行 3.1 / 1.1；探针按可交付几何度量互惠弧；drift registry #20 | **判决表 + 表测试已移植**（§二.1）。"可交付几何"的限制在本仓天然成立（无独立 mutual-lens 构造，生产候选池即可交付几何）；文档行文未移植 |
| `83cf43e` / `cd33190` | 合并提交 | — |
| 在途分支 `p0/mutual-rail-candidate`（未合并） | 被拒互惠对的候选 rail 回退，环境变量 flag 默认关 | 观望 |
