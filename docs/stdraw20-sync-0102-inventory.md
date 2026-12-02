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
| **线型阶梯 + §21 联合锚位+线型判决表**（环成员直线默认 + 可读弧地板 + 退化弧→弦/抬升 + 反侧弧罚 + STRAIGHTEN 门 + 三桶审计 + **纯决策层 edgestyle.py + conformance 探针**） | `1121b4d`/`8cf9bd7`/`eae64fe`/`cd9a537`/`fe1f4b4`/`12e5646` | 环弧偏好武装仍在（`_loop_arc_sides`，jacky 11-21 本地裁定——**被上游 11-30 新裁定取代**）；无退化弧处理；**纯决策层已移植（stdraw/edgestyle.py，零行为）、conformance 探针已建并出基线**（624 边：79% 匹配 / 133 分歧 / 55 clean-row contradiction，见 §二.1） | **卡 A 重定义（合并原 A+C）：表驱动联合判决**，三阶段——①探针基线（✅ 本轮已出）②**decide() 前置于锚位选择**（弧感知锚位：金点槽位随线型出；最小切口实验已证伪"单纯去偏好"，education 金丝雀 cb→uncert，见 §二.1）③路由出口 veto 层（行为卡，全语料重祝福）。分歧 population 见 §二.1 |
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

**本轮落地**：
- `stdraw/edgestyle.py`：纯决策层移植（312 行自足、零引擎依赖、
  零默认路径 import；本仓路由原语 ARC_KS/adaptive_arc_k/quad_points/
  _candidates/_edge_stats 与上游同名同源，fact 面匹配）
- `w0/tools/conformance_baseline.py`：探针（本仓原语适配版）+ 全语料基线：

| 指标 | 值 |
|---|---|
| 图 / 边 | 30 / 624 |
| 表判 = 交付 | **491（79%）** |
| 分歧 | 133（21%），其中 Y8-only 34、**clean-row contradiction 55** |
| 最大分歧对 | 交付弧 vs 表判直线 **61**（环弧偏好存量 = 卡 A 主目标）；交付弧 vs 表判绕行 36（曲率带违例 = 弧度问题量化）；交付绕行 vs 表判直线 **20**（绕远类量化）；交付弧 vs 表判 lens 7 |

clean-row contradiction（表行无豁免理由却被交付违反）= veto 层的真正
目标群，55 条的逐边清单在 `w0/tools/conformance_baseline.json`。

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

- **A. 线型阶梯移植**（行为卡）：环成员直线默认（取代 11-21 环弧偏好
  裁定——上游 11-30 新裁定，与校准总结 §一"链直弯弧"同源）+ 可读弧
  地板/抬升阶梯 + 反侧弧罚 + STRAIGHTEN 门 + loop_arcs 审计。验收 =
  全语料重祝福 + 交通图对照（jacky 人工稿的 9/13 弧线分布应被阶梯
  逼近）。上游参考实现：`1121b4d` + `8cf9bd7` + `eae64fe` + `cd9a537`。
- **B. 路由提速包**（性能卡，byte-identical）：EvalCache 架构 +
  `_cand_lb` 剪枝 + pairsep memo + bbox 预检。验收 = 全码腿字节恒等
  + 墙钟对比（上游 golden 均值 1.63→0.99s）。参考 `a0e2b55`。
- **C. §21 判决表 + conformance 探针**（架构卡）：与本仓 §11b 走廊
  感知路由合并评估——两者都在"锚位+线型决策"域。
- **D. 治理轻量化**：漂移登记册轻量版 + golden 原型指纹门。
- **维持缓期**：loop-reading/lens-chain、agent 接口、图例、
  --interactive、packaging（理由见 §一 表）。

## 四、同源收敛注记

上游 11-30 的"环成员直线默认"裁定与本仓 11-21 的"环弧外弓"裁定是
**同一所有者的两次相反裁定**——时间序 = 后者胜（与校准总结 §一
"链直弯弧"一致：弧是给必须折返的长边用的，不是环路装饰）。本卡 A
落地时在代码注释里同时引用两个裁定并标注取代关系。
