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
