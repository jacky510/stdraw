# Chord lane v1（flow-grid 家族的跳链弦通道）

状态：v4 计划 T1 遗留项落地（ref-scrubbed，分支 feat/chord-lane，基 f9f4d5d）。
正本实现：`stdraw/chordlane.py`；接线：`stdraw/flowgridlayout.py`（band 下移）、
`stdraw/layout_auto.py`（trial 注入 + 交付 stage 2c/2d/snap skip）。

## 缺陷闭合（round-3 实测）

bullwhip-10 激活 flow-grid 后交付 3 处视觉交叉，定位为**全链单行跳链弦互穿**
（orders→backlog / orders→production / inventory→orders / backlog→production，
实测 4 对视觉交叉含 1 对非扇形）。根因：跳链弦（同排跨度 ≥2 的边）各自自由
绕行（透镜弧 + vg 贴行），无共享通道纪律，互锁弦必穿。

## 规则表（唯一一张，无隐式开关）

| # | 规则 | 判据 / 取值 | 读者可见理由 |
|---|---|---|---|
| 1 | 弦定义 | 两端点都在主链排、链索引距离 ≥2 | 中间卡挡住直连路径 |
| 2 | 侧别分配 | 互锁弦（a1<a2<b1<b2 且无共享端点）必须异侧：互锁图 2 着色（BFS，确定序）；非二部 = 无通道，诚实回落 | 同侧互锁弦在一行图上必穿（平面性事实） |
| 3 | 互惠对整对入道 | 互惠对两方向同为弦时**一起**入道（双轨平行线，间距 = 轨距）；单边入道会把另一半留成同侧弧重现缺陷 | 互惠反馈回路 = 平行双线（既有 straight-rail 口径） |
| 4 | 槽位容量 | 每卡每水平侧锚池 = 中点 + 2 黄金点（**3 槽**，角点被 mid-band 门禁用）；(卡，侧) 组 >3 腿 → 淘汰组内最短弦；有活跃互惠伴者**成对淘汰**；迭代到不动点 | 锚位词表容量上限（ADR-0001 16 锚集） |
| 5 | 轨道堆叠 | 一弦一轨，同侧轨距 TRACK_STEP=20px 等距；按跨度升序排（最短弦贴排、最长弦最深处）；**通道宽度按弦数动态分配**（below_tracks/above_tracks 进证书 meta.chord_lane） | 跨度越长绕行越深 |
| 6 | 带基净空 | 带基 = max(28, 同侧 x 区间重叠的路由弧极值 + 16px)——通道永不擦到同侧伴弧 | 直连/浅绕会压弧或压卡 |
| 7 | 槽位次序（嵌套规则） | 同 (卡，侧) 内：深弦的腿沿边界轴落在浅弦腿部**背向其延伸方向**的一侧：(pos_深 − pos_浅) · sign(dir_浅) < 0；≤3 槽用字典序置换搜索求解，无解 = 无通道（诚实回落） | 深弦腿必须绕开所有浅弦横向段 |
| 8 | 几何形状 | U 形折线：边框锚 → 垂直腿 → 水平轨 → 垂直腿 → 对端边框锚；端点=16 锚集标准点（含 3px inset）；交付前 2px 网格吸附 | 中间卡挡直连 = 可见图上验证的绕行 |
| 9 | 冻结与豁免 | 弦通道 = constructed 路由：trial 注入 + 交付 stage 2c 重注入；stage 2d 修复链（coincide/midband/fan_spread）冻结；anchor_snap 跳过（与 comb 引擎 registry-24 同口径） | — |
| 10 | 回落 | 任一步无解（非二部互锁 / 置换无解 / 结构异常）→ constructed 空，flow-grid trial 按既有门照常裁决（不放宽任何门） | — |

## 与既有口径不互斥（验收 4 的回归面）

- **锚位**：通道腿只占每侧 3 标准锚；`anchor_alloc` 报告项照常发射（侧占数、
  间距），冻结腿计入 fan_spread 的 occupied-slot 会计（frozen_side 既有机制）。
- **密集通道**：coincide_reroute 的 frozen 集合含全部 constructed 腿（交付
  stage 2d 自动），通道折线不参与重排；trial 侧以同参 frozen 复刻（parity）。
- **行距/网格**：通道带使支行整体下移 `TRACK_BASE + below_tracks*20`（T=0
  时位移 0 = 逐字节等于无通道构造）；flow-grid 的行距门按排内口径计算不受影响。

## 交付证据（bullwhip-10，本卡实测）

- 修复前（f9f4d5d 交付 = 回落 layered）：crossings 2 / 视觉交叉 3-4（trial 侧
  4 对）/ grade uncertified，flow-grid trial 因视觉交叉拒纳。
- 修复后：flow-grid 采纳，弦通道 4 轨（below 3 + above 1，removed=[2,3,11]，
  base 59.2/59.2，轨距 20）：crossings **0** / visual **0** / fan **0** /
  geometry fail **0** / 门 16/16 / **grade best**；线型 line 9 / poly 4 / arc 3；
  确定性双跑 5 文件逐字节一致；金标准 8/8 baseline identical。
