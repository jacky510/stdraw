# intentional_changes.md（v4 规则表状态锚定登记册）

> 口径正本：`docs/family-rule-table-v4.md` §4。每图一条登记 = 标题行
> `## <图名>`，正文含：命中规则行、旧/新哈希（由
> `tools/rule_state_manifest.py` 出）、几何四项不变量核对（0 交叉 /
> 锚位约束 / 节点在框内 / 无重叠盒）、三关验收链接。缺登记的漂移 =
> 回归失败（CI 三态第三态阻断）。

## tragedycloud-10

- 日期：2026-12-16（v4-1 规则表首轮落地）
- 命中规则行：R1 axial-web（L_main=9，k_core=4，Ax=0.0px，Sym=0.154）
- 交付变化：ring-cycle best → axial-web best（placement 变化；grade 不变）
- 旧哈希：a6ed0db6cb9a0efda2105019b4b5ba6d7fa3359f98997c54699ba8ba812cf57f
  （best / ring-cycle，基线 7a4c692）
- 新哈希：1e6dce43616f4233b3e7e91078d80f85d3980c55a4df781a0d6ada1cb789e80f
  （best / axial-web / portfolio 臂 = family-rule-skip，本分支最终码）；
  manifest 资产 =
  tests/data/v4_rule_state_manifest.json（23 图双腿 sweep，
  22 图 unchanged-pass + 本条 intentional-registered-pass，
  `tools/rule_state_manifest.py check` = PASS）
- 几何四项不变量：0 交叉 ✓（证书 crossings 0 + visual_crossings 0）；
  锚位约束 ✓（anchors_smooth / anchors_standard 过）；节点在框内 ✓
  （geometry_report check7 过，geo fail=0）；无重叠盒 ✓（check5 过）
- 三关验收：数字关见上；读图关 + 一眼秩序关 → default V-lane 预检
  （本卡收尾评论附对比图），owner 亲判为最终验收门
- 依据：v3-C（owner 2026-12-15「tragedycloud 形态的引擎模式与回归门从
  本 fixture 推导（axial-web family）」）+ v4 裁决（2026-12-16）
- 修订 2026-12-17（锚点对称返修轮，owner 亲判打回后唯一项修复）：
  - 交付变化：仅「资源价格」蓝线（price→demand）锚点——src 由引擎选位
    e-g1(553.0,273.5)（右缘）改为顶边黄金点 n-g2(518.62,259.0)，dst 钉定
    原位 s-g2(629.38,191.0)；与「资源开采」红线（demand→extraction）锚点
    n-g1(761.38,259.0) 轴对称（镜像距轴各 121.38px，同在顶边 y=259，
    黄金 0.382/0.618 互为镜像分数）。其余 12 边与全部节点逐字节不变。
  - 手段：corpus 源 tragedycloud-10.cld 单行加 `@anchors src=n-g2,dst=s-g2`
    （端点用户权威通道，证书 anchor_designations applied 1 / fallback 0；
    非引擎例外清单，规则表 v4-1 未动）。源文件 md5：
    改前 4ecbfc4e315235a94c9eb0c188f2942f → 改后
    9525e2c758cac57b3da4e82f59c9b462（差异仅该单行）。
  - 现哈希：d16ea21a070e6df02b71c6f0bcc7077536f06d187c806ce4d52a6e5948662b83
    （best / axial-web；round-3 哈希 1e6dce43… 见上，链条完整）；
    确定性双跑逐字节一致（layout/certificate/loops_audit 三文件）。
  - 几何四项不变量：复测全过（crossings 0 / visual 0 / geo fail 0 /
    anchors_standard 0 viol / check5 过）；anchor_alloc 违例集与基线逐字
    相同（仅存量 stock N 10.6px 一条，owner round-3 已接受面）。
  - 回归：金标准 8/8 ALL GREEN；23 图 manifest check = PASS
    （22 unchanged-pass + 本图 intentional-registered-pass）。
  - 依据：owner 亲判（2026-12-16 原话：「资源价格的蓝线，锚点应该跟资源
    开采上红线的锚点对称，都在方框上边的黄金分割点上」）。
