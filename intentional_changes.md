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
- 再登记（2026-12-18 返修轮 3）：R0 返修码（布位反馈 legacy 口径 +
  构造期联合腾位 + reseat 质量触发阶梯）改变交付几何；新哈希以
  manifest --record 重录为准（23 图双腿 sweep，零漂移），
  证书 best / axial-web / 0 交叉 / geo fail 0 不变。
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
## bullwhip-10

- 日期：2026-12-16（弦通道 chord lane 落地，卡级分支 feat/chord-lane，基 f9f4d5d）
- 命中规则行：R2 flow-grid（L_main=10，k_core=7；基线交付为 layered 回落——flow-grid trial 因跳链弦互穿 4 对视觉交叉拒纳）
- 交付变化：uncertified / layered / crossings 2 / geo fail 1 → best / flow-grid / crossings 0 / visual 0 / geo fail 0（弦通道 4 轨：below 3 + above 1，removed=[2,3,11]，轨距 20，线型 line 9 / poly 4 / arc 3）
- 旧哈希：558abb766c104f9728a29d9eb1eae7608cd1bd96794cefd40db98da678b6e43f（uncertified / layered，基线 f9f4d5d）
- 新哈希：3a12464b0a574c6154adb2d98c32f206bac56f49f461a6fc431b6c09e96652c2（best / flow-grid + chord-lane，本分支）；manifest 资产 = tests/data/v4_rule_state_manifest.json（23 图双腿 sweep 重录，tools/rule_state_manifest.py check = PASS）
- 几何四项不变量：0 交叉 ✓（证书 crossings 0 + visual 0 + fan 0，router=geometric=0 双记账一致）；锚位约束 ✓（锚点=16 锚集标准点，anchors_smooth 过，通道腿计入 frozen 会计）；节点在框内 ✓（check7 过，geo fail=0）；无重叠盒 ✓（check5 过，卡距 36）
- 三关验收：数字关见上；读图关 + 一眼秩序关 → default V-lane 预检（本卡收尾评论附对比图 cmp-bullwhip10-chordlane.png），owner 亲判为最终验收门
- 依据：v4 计划 T1（owner 2026-12-16 裁决「规则覆盖到谁，谁就按规则重排」；round-3 定位跳链弦互穿为全链单行弦缺陷，修复需弦通道特性）；口径正本 docs/chord-lane-v1.md（唯一一张表）
## random-n10-i00

- 日期：2026-12-16（弦通道 chord lane 落地，卡级分支 feat/chord-lane，基 f9f4d5d；批量登记=同一规则变化的语料面）
- 命中规则行：R2 flow-grid（语料 random-n10，命中规则表 R2；基线交付为 layered 回落——flow-grid trial 因跳链弦互穿拒纳）
- 交付变化：uncertified / layered / crossings 2 → best / flow-grid / crossings 0 / visual 0 / geo fail 0（全对为改善：交叉只降不升）
- 旧哈希：5c398cc424aac3e4719400b3c6528d15d579465fb56912915dba07eb63f80fbe（uncertified / layered，基线 f9f4d5d）
- 新哈希：b7939a760688f1266fc3d996e4d667cb0be8140031150e8a06bb8054c852cd6a（best / flow-grid + chord-lane）
- 几何四项不变量：0 交叉 ✓（证书 crossings 0 + visual 0，门含 visual_crossings_zero）；锚位约束 ✓（anchors_standard/anchors_smooth 过）；节点在框内 ✓；无重叠盒 ✓（geometry_report fail=0）
- 三关验收：数字关=manifest 三态 + CROSSING GUARD PASS（仅降不升）；读图关/秩序关随 bullwhip-10 对比图一并呈 default V-lane 预检
- 依据：v4 计划 T1（owner 2026-12-16「规则覆盖到谁，谁就按规则重排」；无例外清单——语料命中 R2 且 trial 过门即按规则重排）；口径正本 docs/chord-lane-v1.md

## random-n10-i01

- 日期：2026-12-16（弦通道 chord lane 落地，卡级分支 feat/chord-lane，基 f9f4d5d；批量登记=同一规则变化的语料面）
- 命中规则行：R2 flow-grid（语料 random-n10，命中规则表 R2；基线交付为 layered 回落——flow-grid trial 因跳链弦互穿拒纳）
- 交付变化：uncertified / layered / crossings 2 → best / flow-grid / crossings 0 / visual 0 / geo fail 0（全对为改善：交叉只降不升）
- 旧哈希：1459c615f6ee58cce0951dcc886271abf6e50615d12a5904f787e0ef10c7476d（uncertified / layered，基线 f9f4d5d）
- 新哈希：fcbb0fe4d1a93d0e07d4201efdd82ffa01703467b304d33541fb089892125e52（best / flow-grid + chord-lane）
- 几何四项不变量：0 交叉 ✓（证书 crossings 0 + visual 0，门含 visual_crossings_zero）；锚位约束 ✓（anchors_standard/anchors_smooth 过）；节点在框内 ✓；无重叠盒 ✓（geometry_report fail=0）
- 三关验收：数字关=manifest 三态 + CROSSING GUARD PASS（仅降不升）；读图关/秩序关随 bullwhip-10 对比图一并呈 default V-lane 预检
- 依据：v4 计划 T1（owner 2026-12-16「规则覆盖到谁，谁就按规则重排」；无例外清单——语料命中 R2 且 trial 过门即按规则重排）；口径正本 docs/chord-lane-v1.md

## random-n10-i02

- 日期：2026-12-16（弦通道 chord lane 落地，卡级分支 feat/chord-lane，基 f9f4d5d；批量登记=同一规则变化的语料面）
- 命中规则行：R2 flow-grid（语料 random-n10，命中规则表 R2；基线交付为 ring-cycle 回落——flow-grid trial 因跳链弦互穿拒纳）
- 交付变化：uncertified / ring-cycle / crossings 1 → best / flow-grid / crossings 0 / visual 0 / geo fail 0（全对为改善：交叉只降不升）
- 旧哈希：ef2c85dc36551f2eba1dd78bb07c181875691b77aebd1f547c232f5b33cbb1a7（uncertified / ring-cycle，基线 f9f4d5d）
- 新哈希：b47c1ad41e32029c27c9e77c160bd9a6958a0812602b6e3f58d87817eaad8f6f（best / flow-grid + chord-lane）
- 几何四项不变量：0 交叉 ✓（证书 crossings 0 + visual 0，门含 visual_crossings_zero）；锚位约束 ✓（anchors_standard/anchors_smooth 过）；节点在框内 ✓；无重叠盒 ✓（geometry_report fail=0）
- 三关验收：数字关=manifest 三态 + CROSSING GUARD PASS（仅降不升）；读图关/秩序关随 bullwhip-10 对比图一并呈 default V-lane 预检
- 依据：v4 计划 T1（owner 2026-12-16「规则覆盖到谁，谁就按规则重排」；无例外清单——语料命中 R2 且 trial 过门即按规则重排）；口径正本 docs/chord-lane-v1.md

## random-n10-i04

- 日期：2026-12-16（弦通道 chord lane 落地，卡级分支 feat/chord-lane，基 f9f4d5d；批量登记=同一规则变化的语料面）
- 命中规则行：R2 flow-grid（语料 random-n10，命中规则表 R2；基线交付为 layered 回落——flow-grid trial 因跳链弦互穿拒纳）
- 交付变化：uncertified / layered / crossings 2 → best / flow-grid / crossings 0 / visual 0 / geo fail 0（全对为改善：交叉只降不升）
- 旧哈希：a084bd6f569a4d9bcd408bda7612aebb6d5d66942f7484c2329d090d91419a25（uncertified / layered，基线 f9f4d5d）
- 新哈希：31c2f9f6e037457cc16cff580940315d99a3f8c72927d3615a6f97015fdfecf4（best / flow-grid + chord-lane）
- 几何四项不变量：0 交叉 ✓（证书 crossings 0 + visual 0，门含 visual_crossings_zero）；锚位约束 ✓（anchors_standard/anchors_smooth 过）；节点在框内 ✓；无重叠盒 ✓（geometry_report fail=0）
- 三关验收：数字关=manifest 三态 + CROSSING GUARD PASS（仅降不升）；读图关/秩序关随 bullwhip-10 对比图一并呈 default V-lane 预检
- 依据：v4 计划 T1（owner 2026-12-16「规则覆盖到谁，谁就按规则重排」；无例外清单——语料命中 R2 且 trial 过门即按规则重排）；口径正本 docs/chord-lane-v1.md

## random-n10-i05

- 日期：2026-12-16（弦通道 chord lane 落地，卡级分支 feat/chord-lane，基 f9f4d5d；批量登记=同一规则变化的语料面）
- 命中规则行：R2 flow-grid（语料 random-n10，命中规则表 R2；基线交付为 ring-cycle 回落——flow-grid trial 因跳链弦互穿拒纳）
- 交付变化：uncertified / ring-cycle / crossings 1 → best / flow-grid / crossings 0 / visual 0 / geo fail 0（全对为改善：交叉只降不升）
- 旧哈希：cc561f6b76dd35052d1880523d6979a41c3ca7b35d4f71d65a5a3d14b05d72f9（uncertified / ring-cycle，基线 f9f4d5d）
- 新哈希：51a072d94af71568423461a9351be664c9f8a6251227b8661a8e6bfdb7c9bb4a（best / flow-grid + chord-lane）
- 几何四项不变量：0 交叉 ✓（证书 crossings 0 + visual 0，门含 visual_crossings_zero）；锚位约束 ✓（anchors_standard/anchors_smooth 过）；节点在框内 ✓；无重叠盒 ✓（geometry_report fail=0）
- 三关验收：数字关=manifest 三态 + CROSSING GUARD PASS（仅降不升）；读图关/秩序关随 bullwhip-10 对比图一并呈 default V-lane 预检
- 依据：v4 计划 T1（owner 2026-12-16「规则覆盖到谁，谁就按规则重排」；无例外清单——语料命中 R2 且 trial 过门即按规则重排）；口径正本 docs/chord-lane-v1.md

## random-n10-i07

- 日期：2026-12-16（弦通道 chord lane 落地，卡级分支 feat/chord-lane，基 f9f4d5d；批量登记=同一规则变化的语料面）
- 命中规则行：R2 flow-grid（语料 random-n10，命中规则表 R2；基线交付为 layered 回落——flow-grid trial 因跳链弦互穿拒纳）
- 交付变化：uncertified / layered / crossings 1 → best / flow-grid / crossings 0 / visual 0 / geo fail 0（全对为改善：交叉只降不升）
- 旧哈希：b226721f986262e6a085e2ce5ef275e2a078d7cafaf9d53ce79cf42a2d360de8（uncertified / layered，基线 f9f4d5d）
- 新哈希：113a858302d160d8f0c4df55a7a5d511fa549deeac5f05bca3c8ddca9a254f51（best / flow-grid + chord-lane）
- 几何四项不变量：0 交叉 ✓（证书 crossings 0 + visual 0，门含 visual_crossings_zero）；锚位约束 ✓（anchors_standard/anchors_smooth 过）；节点在框内 ✓；无重叠盒 ✓（geometry_report fail=0）
- 三关验收：数字关=manifest 三态 + CROSSING GUARD PASS（仅降不升）；读图关/秩序关随 bullwhip-10 对比图一并呈 default V-lane 预检
- 依据：v4 计划 T1（owner 2026-12-16「规则覆盖到谁，谁就按规则重排」；无例外清单——语料命中 R2 且 trial 过门即按规则重排）；口径正本 docs/chord-lane-v1.md

## random-n10-i08

- 日期：2026-12-16（弦通道 chord lane 落地，卡级分支 feat/chord-lane，基 f9f4d5d；批量登记=同一规则变化的语料面）
- 命中规则行：R2 flow-grid（语料 random-n10，命中规则表 R2；基线交付为 ring-cycle 回落——flow-grid trial 因跳链弦互穿拒纳）
- 交付变化：uncertified / ring-cycle / crossings 1 → best / flow-grid / crossings 0 / visual 0 / geo fail 0（全对为改善：交叉只降不升）
- 旧哈希：2de6169cf51dfde66f41e5fd690ac541aae3a20ce50ce8c08cb91e9dd467c1b6（uncertified / ring-cycle，基线 f9f4d5d）
- 新哈希：47b31c2f4dad9f349e5b54a9fe89015dd20229f179c4ddafc9ef4ad1282b8b54（best / flow-grid + chord-lane）
- 几何四项不变量：0 交叉 ✓（证书 crossings 0 + visual 0，门含 visual_crossings_zero）；锚位约束 ✓（anchors_standard/anchors_smooth 过）；节点在框内 ✓；无重叠盒 ✓（geometry_report fail=0）
- 三关验收：数字关=manifest 三态 + CROSSING GUARD PASS（仅降不升）；读图关/秩序关随 bullwhip-10 对比图一并呈 default V-lane 预检
- 依据：v4 计划 T1（owner 2026-12-16「规则覆盖到谁，谁就按规则重排」；无例外清单——语料命中 R2 且 trial 过门即按规则重排）；口径正本 docs/chord-lane-v1.md

## random-n10-i13

- 日期：2026-12-16（弦通道 chord lane 落地，卡级分支 feat/chord-lane，基 f9f4d5d；批量登记=同一规则变化的语料面）
- 命中规则行：R2 flow-grid（语料 random-n10，命中规则表 R2；基线交付为 ring-cycle 回落——flow-grid trial 因跳链弦互穿拒纳）
- 交付变化：uncertified / ring-cycle / crossings 1 → best / flow-grid / crossings 0 / visual 0 / geo fail 0（全对为改善：交叉只降不升）
- 旧哈希：5fd4f5e39be2eba8f53fb7c30756e4cc6f8f06bb2e453d7a8e6456980328da0f（uncertified / ring-cycle，基线 f9f4d5d）
- 新哈希：bd585df94ad021b8ce5db65ef7b2f20ce392c3ae45f5760f523fd34e6cc613fc（best / flow-grid + chord-lane）
- 几何四项不变量：0 交叉 ✓（证书 crossings 0 + visual 0，门含 visual_crossings_zero）；锚位约束 ✓（anchors_standard/anchors_smooth 过）；节点在框内 ✓；无重叠盒 ✓（geometry_report fail=0）
- 三关验收：数字关=manifest 三态 + CROSSING GUARD PASS（仅降不升）；读图关/秩序关随 bullwhip-10 对比图一并呈 default V-lane 预检
- 依据：v4 计划 T1（owner 2026-12-16「规则覆盖到谁，谁就按规则重排」；无例外清单——语料命中 R2 且 trial 过门即按规则重排）；口径正本 docs/chord-lane-v1.md

## random-n10-i14

- 日期：2026-12-16（弦通道 chord lane 落地，卡级分支 feat/chord-lane，基 f9f4d5d；批量登记=同一规则变化的语料面）
- 命中规则行：R2 flow-grid（语料 random-n10，命中规则表 R2；基线交付为 layered 回落——flow-grid trial 因跳链弦互穿拒纳）
- 交付变化：uncertified / layered / crossings 2 → best / flow-grid / crossings 0 / visual 0 / geo fail 0（全对为改善：交叉只降不升）
- 旧哈希：6cd8a210587f2576d9801aeda71d6e4d5818735257338f9e40acca29398b2a0b（uncertified / layered，基线 f9f4d5d）
- 新哈希：22db43e42db8971cf488fcb930e820bf30e3c7bba5357b66960c2d4b0bd1ef30（best / flow-grid + chord-lane）
- 几何四项不变量：0 交叉 ✓（证书 crossings 0 + visual 0，门含 visual_crossings_zero）；锚位约束 ✓（anchors_standard/anchors_smooth 过）；节点在框内 ✓；无重叠盒 ✓（geometry_report fail=0）
- 三关验收：数字关=manifest 三态 + CROSSING GUARD PASS（仅降不升）；读图关/秩序关随 bullwhip-10 对比图一并呈 default V-lane 预检
- 依据：v4 计划 T1（owner 2026-12-16「规则覆盖到谁，谁就按规则重排」；无例外清单——语料命中 R2 且 trial 过门即按规则重排）；口径正本 docs/chord-lane-v1.md

## random-n10-i17

- 日期：2026-12-16（弦通道 chord lane 落地，卡级分支 feat/chord-lane，基 f9f4d5d；批量登记=同一规则变化的语料面）
- 命中规则行：R2 flow-grid（语料 random-n10，命中规则表 R2；基线交付为 ring-cycle 回落——flow-grid trial 因跳链弦互穿拒纳）
- 交付变化：uncertified / ring-cycle / crossings 2 → best / flow-grid / crossings 0 / visual 0 / geo fail 0（全对为改善：交叉只降不升）
- 旧哈希：2dcd3d062c3bae0b2dcdc3a86d3d4750660be42f92e026f1f80ec0ba7930bdb2（uncertified / ring-cycle，基线 f9f4d5d）
- 新哈希：228e18645391656263476197135016d5310f5231a15a685f7983bc1358ef4ad2（best / flow-grid + chord-lane）
- 几何四项不变量：0 交叉 ✓（证书 crossings 0 + visual 0，门含 visual_crossings_zero）；锚位约束 ✓（anchors_standard/anchors_smooth 过）；节点在框内 ✓；无重叠盒 ✓（geometry_report fail=0）
- 三关验收：数字关=manifest 三态 + CROSSING GUARD PASS（仅降不升）；读图关/秩序关随 bullwhip-10 对比图一并呈 default V-lane 预检
- 依据：v4 计划 T1（owner 2026-12-16「规则覆盖到谁，谁就按规则重排」；无例外清单——语料命中 R2 且 trial 过门即按规则重排）；口径正本 docs/chord-lane-v1.md

## random-n10-i18

- 日期：2026-12-16（弦通道 chord lane 落地，卡级分支 feat/chord-lane，基 f9f4d5d；批量登记=同一规则变化的语料面）
- 命中规则行：R2 flow-grid（语料 random-n10，命中规则表 R2；基线交付为 ring-cycle 回落——flow-grid trial 因跳链弦互穿拒纳）
- 交付变化：uncertified / ring-cycle / crossings 2 → best / flow-grid / crossings 0 / visual 0 / geo fail 0（全对为改善：交叉只降不升）
- 旧哈希：1868a469a617cc80596dfcd6275272006b0056171f9aac970f469d7de8ec9bbd（uncertified / ring-cycle，基线 f9f4d5d）
- 新哈希：d8ff284751b79d9a126a5b1ac1a37d6928b69b357ac6f7c8257e1ef68eb66d7c（best / flow-grid + chord-lane）
- 几何四项不变量：0 交叉 ✓（证书 crossings 0 + visual 0，门含 visual_crossings_zero）；锚位约束 ✓（anchors_standard/anchors_smooth 过）；节点在框内 ✓；无重叠盒 ✓（geometry_report fail=0）
- 三关验收：数字关=manifest 三态 + CROSSING GUARD PASS（仅降不升）；读图关/秩序关随 bullwhip-10 对比图一并呈 default V-lane 预检
- 依据：v4 计划 T1（owner 2026-12-16「规则覆盖到谁，谁就按规则重排」；无例外清单——语料命中 R2 且 trial 过门即按规则重排）；口径正本 docs/chord-lane-v1.md
## bullwhip-10

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：558abb766c104f9728a29d9eb1eae7608cd1bd96794cefd40db98da678b6e43f（基线 = main 158c504）
  （交叉 2 / 视觉叉 2 / geo fail 1 / anchor_alloc 8 项违反）
- 新哈希：95009c854541ca80f372c14dcf99a02ae7283b858bd67c0695d5a73cadaa473d（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 2 / 视觉叉 2 / geo fail 0 / anchor_alloc 0（无报告行））
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）
- 再登记（2026-12-18 main 合流终态重录，登记收口卡）：本节上方「本分支最终码」哈希系 R0 分支 tip 实测（该 tip 未含 chord-lane）；anchor-alloc R0 与 chord-lane 合流入 main 后交付变化，此前登记与 main 现行产物漂移。对 main HEAD 全语料 23 图复测后本图重录：现行交付 flow-grid / uncertified / 交叉 0 / 视觉叉 0 / geo fail 0（main HEAD 全量证书实测）；新哈希 1702cc546c63cc59f0c24b6ec19e5a32adb3dae00e51f6857303cf24cb60cc5d。manifest new 行已同步重录；random-n10-i12 行按其修复卡约定期另行重录，不在本卡范围内。


## growth-burden-10

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：c45b32877abdbefc0099139729dc3abc86e720b2dbcc0e8b052cd6e63a6b020d（基线 = main 158c504）
  （交叉 1 / 视觉叉 4 / geo fail 0 / anchor_alloc 7 项违反）
- 新哈希：b5a87039b05cab5488e13077c8b7f5f892df8493c3a19c7d28db5f33902724f4（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 0 / 视觉叉 0 / geo fail 0 / anchor_alloc 0（无报告行）））
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）

## random-n10-i00

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：5c398cc424aac3e4719400b3c6528d15d579465fb56912915dba07eb63f80fbe（基线 = main 158c504）
  （交叉 2 / 视觉叉 2 / geo fail 0 / anchor_alloc 3 项违反）
- 新哈希：a0b65cf97ab593c698045c5946a508695c7804a12849b64d9168a806b03eb9e5（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 2 / 视觉叉 2 / geo fail 0 / anchor_alloc 0（无报告行）））
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）
- 再登记（2026-12-18 main 合流终态重录，登记收口卡）：本节上方「本分支最终码」哈希系 R0 分支 tip 实测（该 tip 未含 chord-lane）；anchor-alloc R0 与 chord-lane 合流入 main 后交付变化，此前登记与 main 现行产物漂移。对 main HEAD 全语料 23 图复测后本图重录：现行交付 flow-grid / best / 交叉 0 / 视觉叉 0 / geo fail 0（main HEAD 全量证书实测）；新哈希 4a02e797a2a8eca8a6a4c9eb024094d989399f564324112a551b40712b85e1d2。manifest new 行已同步重录；random-n10-i12 行按其修复卡约定期另行重录，不在本卡范围内。


## random-n10-i01

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：1459c615f6ee58cce0951dcc886271abf6e50615d12a5904f787e0ef10c7476d（基线 = main 158c504）
  （交叉 2 / 视觉叉 3 / geo fail 0 / anchor_alloc 4 项违反）
- 新哈希：3e4236c1b133a59145dfef3f11ccd9354e95a5c0a6baaf1ae5029cc88f6e1a1e（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 2 / 视觉叉 2 / geo fail 0 / anchor_alloc 1 项违反））
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）
- 再登记（2026-12-18 main 合流终态重录，登记收口卡）：本节上方「本分支最终码」哈希系 R0 分支 tip 实测（该 tip 未含 chord-lane）；anchor-alloc R0 与 chord-lane 合流入 main 后交付变化，此前登记与 main 现行产物漂移。对 main HEAD 全语料 23 图复测后本图重录：现行交付 flow-grid / best / 交叉 0 / 视觉叉 0 / geo fail 0（main HEAD 全量证书实测）；新哈希 58f55ce486ba68e585a31fa18d9f39343d95f35470a005d183eb6910599c849e。manifest new 行已同步重录；random-n10-i12 行按其修复卡约定期另行重录，不在本卡范围内。


## random-n10-i02

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：ef2c85dc36551f2eba1dd78bb07c181875691b77aebd1f547c232f5b33cbb1a7（基线 = main 158c504）
  （交叉 1 / 视觉叉 2 / geo fail 0 / anchor_alloc 8 项违反）
- 新哈希：91bc7ac8e454267ef3e15cd66a858a6442252966516c8b372fce2b6edf35d35b（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 1 / 视觉叉 2 / geo fail 0 / anchor_alloc 0（无报告行）））
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）
- 再登记（2026-12-18 main 合流终态重录，登记收口卡）：本节上方「本分支最终码」哈希系 R0 分支 tip 实测（该 tip 未含 chord-lane）；anchor-alloc R0 与 chord-lane 合流入 main 后交付变化，此前登记与 main 现行产物漂移。对 main HEAD 全语料 23 图复测后本图重录：现行交付 flow-grid / best / 交叉 0 / 视觉叉 0 / geo fail 0（main HEAD 全量证书实测）；新哈希 95512992ce5141858967e259934ceb0a1ee0d80fc5c75e2afbb7595adbd5e884。manifest new 行已同步重录；random-n10-i12 行按其修复卡约定期另行重录，不在本卡范围内。


## random-n10-i03

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：b1ab820a94051498fbd4deabb9ecbb2ab832dc6a57b22f92f2280e03fb9624f6（基线 = main 158c504）
  （交叉 0 / 视觉叉 2 / geo fail 0 / anchor_alloc 7 项违反）
- 新哈希：a3a2ca09e419978062549f35baa3f5ccfdc9e60a409e1950e412dd6c5bb621f6（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 0 / 视觉叉 3 / geo fail 0 / anchor_alloc 0（无报告行）））
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 修订（2026-12-18，i03 弧向修复 · owner 亲判）：N05→N06 弧由向上改为**向下穿 N02/N04/N05/N06/N09 五边形内部**
  （标准锚点 e→s-g2，N05/N06 同侧邻锚最小让位 1/2/6px 保 R0 合规；节点布位逐值不变）
- 新哈希（本次）：02c6da8e383c41e95636bfc86a4416f45e176be5a447d884f564acca3461c069
  （uncertified / ring-cycle / crossings 0 / **visual_crossings 0** / gates 12/13 / geo fail 0 / anchor_alloc 0 / anchor_standard 违例 4 = 与基线同数）
- 旧哈希：a3a2ca09e419978062549f35baa3f5ccfdc9e60a409e1950e412dd6c5bb621f6（vc3，见上）
- 几何四项不变量复测通过：0 交叉 ✓ / 锚位约束 ✓（anchor_alloc 无报告行）/ 节点在框内 ✓ / 无重叠盒 ✓；
  确定性双跑逐字节一致；23 图 sweep：除 i03 外 22 图逐字节不变，三态 sweep 0 UNEXPECTED-DRIFT；
  金标准 8/8 ALL GREEN
- 依据：owner 2026-12-18 亲判（「BEFORE 布局更好，只是 N05↔N06 弧线方向选择出了问题——弧度向下走五边形内部即可实现 0 交叉」）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）

## random-n10-i04

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：a084bd6f569a4d9bcd408bda7612aebb6d5d66942f7484c2329d090d91419a25（基线 = main 158c504）
  （交叉 2 / 视觉叉 3 / geo fail 0 / anchor_alloc 1 项违反）
- 新哈希：f228be9c1e30d36ff14cfc3f6719183e261340b4aebe3892d5c5ac29102717f7（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 2 / 视觉叉 3 / geo fail 0 / anchor_alloc 0（无报告行）））
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）
- 再登记（2026-12-18 main 合流终态重录，登记收口卡）：本节上方「本分支最终码」哈希系 R0 分支 tip 实测（该 tip 未含 chord-lane）；anchor-alloc R0 与 chord-lane 合流入 main 后交付变化，此前登记与 main 现行产物漂移。对 main HEAD 全语料 23 图复测后本图重录：现行交付 flow-grid / best / 交叉 0 / 视觉叉 0 / geo fail 0（main HEAD 全量证书实测）；新哈希 fa89b1013793c0ab6a67c9d84b3988b541bf6a334a86a8cac476d98e61061c3c。manifest new 行已同步重录；random-n10-i12 行按其修复卡约定期另行重录，不在本卡范围内。


## random-n10-i05

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：cc561f6b76dd35052d1880523d6979a41c3ca7b35d4f71d65a5a3d14b05d72f9（基线 = main 158c504）
  （交叉 1 / 视觉叉 3 / geo fail 0 / anchor_alloc 3 项违反）
- 新哈希：588d0447e26d521d66500e2309ddb1498d91357cf60a255a54e3cd9d77e1b269（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 2 / 视觉叉 4 / geo fail 0 / anchor_alloc 0（无报告行）））
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）
- 再登记（2026-12-18 main 合流终态重录，登记收口卡）：本节上方「本分支最终码」哈希系 R0 分支 tip 实测（该 tip 未含 chord-lane）；anchor-alloc R0 与 chord-lane 合流入 main 后交付变化，此前登记与 main 现行产物漂移。对 main HEAD 全语料 23 图复测后本图重录：现行交付 flow-grid / best / 交叉 0 / 视觉叉 0 / geo fail 0（main HEAD 全量证书实测）；新哈希 e6cdf4a1f23cffb1e9834ae5604499077b00ff6680c0a33dfeafa981fcb6d9e8。manifest new 行已同步重录；random-n10-i12 行按其修复卡约定期另行重录，不在本卡范围内。


## random-n10-i06

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：88c0f40706108b395459e42692b66876c971ce45307236be72425100398cf72e（基线 = main 158c504）
  （交叉 1 / 视觉叉 2 / geo fail 0 / anchor_alloc 8 项违反）
- 新哈希：6f88ef51f530dec59a79907b2badf9c374ded5f6f6e660461700aaaab98db476（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 1 / 视觉叉 2 / geo fail 0 / anchor_alloc 0（无报告行））
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）

## random-n10-i07

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：b226721f986262e6a085e2ce5ef275e2a078d7cafaf9d53ce79cf42a2d360de8（基线 = main 158c504）
  （交叉 1 / 视觉叉 2 / geo fail 0 / anchor_alloc 10 项违反）
- 新哈希：66ddf4aea3caa50e56681ae9f2f1417741b726d09add0febd0f02a725e5366d6（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 1 / 视觉叉 1 / geo fail 0 / anchor_alloc 0（无报告行）））
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）
- 再登记（2026-12-18 main 合流终态重录，登记收口卡）：本节上方「本分支最终码」哈希系 R0 分支 tip 实测（该 tip 未含 chord-lane）；anchor-alloc R0 与 chord-lane 合流入 main 后交付变化，此前登记与 main 现行产物漂移。对 main HEAD 全语料 23 图复测后本图重录：现行交付 flow-grid / best / 交叉 0 / 视觉叉 0 / geo fail 0（main HEAD 全量证书实测）；新哈希 cd91d55c3f71eecfcb1efe763cd99776da8ac580439afcad725172dd460db5bd。manifest new 行已同步重录；random-n10-i12 行按其修复卡约定期另行重录，不在本卡范围内。


## random-n10-i08

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：2de6169cf51dfde66f41e5fd690ac541aae3a20ce50ce8c08cb91e9dd467c1b6（基线 = main 158c504）
  （交叉 1 / 视觉叉 2 / geo fail 0 / anchor_alloc 4 项违反）
- 新哈希：b1d8481dc7c7f386cfb28a6ebc898eed794275d835c2139389e723cafc6e5564（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 1 / 视觉叉 2 / geo fail 0 / anchor_alloc 2 项违反）
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）
- 再登记（2026-12-18 main 合流终态重录，登记收口卡）：本节上方「本分支最终码」哈希系 R0 分支 tip 实测（该 tip 未含 chord-lane）；anchor-alloc R0 与 chord-lane 合流入 main 后交付变化，此前登记与 main 现行产物漂移。对 main HEAD 全语料 23 图复测后本图重录：现行交付 flow-grid / best / 交叉 0 / 视觉叉 0 / geo fail 0（main HEAD 全量证书实测）；新哈希 3154ffb3f1571b889e0c60fa4f9e0d04b7f8d394c42e9b376cebb1de2f1374a8。manifest new 行已同步重录；random-n10-i12 行按其修复卡约定期另行重录，不在本卡范围内。


## random-n10-i09

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：926fbd3ed88d68f3d1149d12c1c0e975272f776a4fca47bce63e56265ed89b92（基线 = main 158c504）
  （交叉 1 / 视觉叉 1 / geo fail 0 / anchor_alloc 8 项违反）
- 新哈希：f2fca07910b9c545d7b675b44b787e0527a0c523399b57e661c29da370187e4d（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 1 / 视觉叉 1 / geo fail 0 / anchor_alloc 5 项违反）
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）

## random-n10-i11

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：e5b92310f257b2da2dbc3d3402724e7ff03dca9b7c9ce8d7df635e225614f50a（基线 = main 158c504）
  （交叉 0 / 视觉叉 0 / geo fail 0 / anchor_alloc 10 项违反）
- 新哈希：0b10f68fc5454b3081312cfe4c732e872186ff5febee3bce3496974a2adb451f（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 0 / 视觉叉 0 / geo fail 0 / anchor_alloc 2 项违反））
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）

## random-n10-i12

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：5aa045ea56ab33b0920e7609ee29495f852f163ad15e4fd744a40f7597079959（基线 = main 158c504）
  （交叉 0 / 视觉叉 0 / geo fail 0 / anchor_alloc 9 项违反）
- 新哈希：51fab52aa37168dce8bcff58edf23ea316863318fb7d5a94980fca786768ab4f（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 1 / 视觉叉 1 / geo fail 0 / anchor_alloc 0（无报告行）））
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）

## random-n10-i13

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：5fd4f5e39be2eba8f53fb7c30756e4cc6f8f06bb2e453d7a8e6456980328da0f（基线 = main 158c504）
  （交叉 1 / 视觉叉 3 / geo fail 0 / anchor_alloc 2 项违反）
- 新哈希：af12796bf16ba7f96a52c3dc43d1b7e4ce7da34c6db8a4aa7a51946e1c40e223（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 1 / 视觉叉 2 / geo fail 0 / anchor_alloc 0（无报告行）））
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）
- 再登记（2026-12-18 main 合流终态重录，登记收口卡）：本节上方「本分支最终码」哈希系 R0 分支 tip 实测（该 tip 未含 chord-lane）；anchor-alloc R0 与 chord-lane 合流入 main 后交付变化，此前登记与 main 现行产物漂移。对 main HEAD 全语料 23 图复测后本图重录：现行交付 flow-grid / best / 交叉 0 / 视觉叉 0 / geo fail 0（main HEAD 全量证书实测）；新哈希 5fcf28d24d9d9a9dd37c2be7af8bcbc796796256e7bde7f5dc14e68caf5654a5。manifest new 行已同步重录；random-n10-i12 行按其修复卡约定期另行重录，不在本卡范围内。


## random-n10-i14

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：6cd8a210587f2576d9801aeda71d6e4d5818735257338f9e40acca29398b2a0b（基线 = main 158c504）
  （交叉 2 / 视觉叉 2 / geo fail 0 / anchor_alloc 6 项违反）
- 新哈希：92b14d6ed155c44b4b400bd8d44ba6020e726fc05893a2fdd0fe4295513cfe76（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 2 / 视觉叉 2 / geo fail 0 / anchor_alloc 1 项违反））
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）
- 再登记（2026-12-18 main 合流终态重录，登记收口卡）：本节上方「本分支最终码」哈希系 R0 分支 tip 实测（该 tip 未含 chord-lane）；anchor-alloc R0 与 chord-lane 合流入 main 后交付变化，此前登记与 main 现行产物漂移。对 main HEAD 全语料 23 图复测后本图重录：现行交付 flow-grid / best / 交叉 0 / 视觉叉 0 / geo fail 0（main HEAD 全量证书实测）；新哈希 13a5361702ff3bf3be38ba01c17d69366b5e4555e6a59ca54c4d03f2b7f2b948。manifest new 行已同步重录；random-n10-i12 行按其修复卡约定期另行重录，不在本卡范围内。


## random-n10-i15

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：3b370561fc858b7cc496b2e733d729336b42b2a58e5e738123faad703793bf86（基线 = main 158c504）
  （交叉 0 / 视觉叉 0 / geo fail 0 / anchor_alloc 10 项违反）
- 新哈希：4d325ccd76f8915ba30c1edaa2dbec29902e9b754d9d421787da24ad17f3a129（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 0 / 视觉叉 1 / geo fail 0 / anchor_alloc 0（无报告行）））
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）

## random-n10-i16

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：1151a9819868525935b62b2cdc617b5e54afaa0601edf9847c06025efd526106（基线 = main 158c504）
  （交叉 1 / 视觉叉 1 / geo fail 0 / anchor_alloc 2 项违反）
- 新哈希：76ebf58177dc8a3754165287188c537ad8ee8342c0049fa78f6d9c587239ba32（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 1 / 视觉叉 1 / geo fail 0 / anchor_alloc 1 项违反）
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）

## random-n10-i17

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：2dcd3d062c3bae0b2dcdc3a86d3d4750660be42f92e026f1f80ec0ba7930bdb2（基线 = main 158c504）
  （交叉 2 / 视觉叉 2 / geo fail 0 / anchor_alloc 9 项违反）
- 新哈希：ee1382a749295bf23d85399095df0eb88c5727b89148d7dfb426af2bbc1c36c7（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 2 / 视觉叉 2 / geo fail 0 / anchor_alloc 0（无报告行）））
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）
- 再登记（2026-12-18 main 合流终态重录，登记收口卡）：本节上方「本分支最终码」哈希系 R0 分支 tip 实测（该 tip 未含 chord-lane）；anchor-alloc R0 与 chord-lane 合流入 main 后交付变化，此前登记与 main 现行产物漂移。对 main HEAD 全语料 23 图复测后本图重录：现行交付 flow-grid / best / 交叉 0 / 视觉叉 0 / geo fail 0（main HEAD 全量证书实测）；新哈希 e4a64c9f428b3ff726af6d8c75491b4497b1165d1e3d7dcd21b8d1c23be8fcf1。manifest new 行已同步重录；random-n10-i12 行按其修复卡约定期另行重录，不在本卡范围内。


## random-n10-i18

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：1868a469a617cc80596dfcd6275272006b0056171f9aac970f469d7de8ec9bbd（基线 = main 158c504）
  （交叉 2 / 视觉叉 2 / geo fail 0 / anchor_alloc 10 项违反）
- 新哈希：7f1187dfca3226a64ba554d4c772b940d15f995d6797fcf9e82c8241edf2bfda（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 2 / 视觉叉 2 / geo fail 0 / anchor_alloc 0（无报告行）））
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）
- 再登记（2026-12-18 main 合流终态重录，登记收口卡）：本节上方「本分支最终码」哈希系 R0 分支 tip 实测（该 tip 未含 chord-lane）；anchor-alloc R0 与 chord-lane 合流入 main 后交付变化，此前登记与 main 现行产物漂移。对 main HEAD 全语料 23 图复测后本图重录：现行交付 flow-grid / best / 交叉 0 / 视觉叉 0 / geo fail 0（main HEAD 全量证书实测）；新哈希 b34f87ec0fbf582565f0eb730b45d117d8eddd9057fa94c49d44adfc86fc574a。manifest new 行已同步重录；random-n10-i12 行按其修复卡约定期另行重录，不在本卡范围内。


## random-n10-i19

- 日期：2026-12-17（R0 锚位构造期约束落地，owner 2026-12-16/17 裁决）
- 命中规则行：R0 锚位分配构造期约束（单侧 ≤4 / 同侧 ≥12px，scope n≥10；mutual 对 rail = 单元口径豁免，dense 家族豁免）
- 交付变化：R0 约束 + 锚侧重坐/联合重排改变交付几何（见证书）
- 旧哈希：4efc93d0f5e102bb4d3c6a2267236cccf8695de6f2caf05039c0bf2ae68f5915（基线 = main 158c504）
  （交叉 1 / 视觉叉 1 / geo fail 0 / anchor_alloc 5 项违反）
- 新哈希：be0df41e2c2c26c65311e745bca5f3e6dba047ed26aa82bc66ef4c8e209fed85（本分支最终码，2026-12-18 返修轮 3 再登记）
  （交叉 1 / 视觉叉 1 / geo fail 0 / anchor_alloc 4 项违反）
- 几何四项不变量：以两份证书实测数字如实并列（见上），锚位违反清零为本次登记的目的达成项；交叉/视觉叉变化为 R0 质量代价，owner 真渲染图亲判为最终验收门
- 再登记（2026-12-18 返修轮 3）：布位反馈 legacy 口径 + 构造期联合腾位 + reseat 质量触发阶梯改变交付几何，全量三态 sweep 后重录；同规则行，依据追加 owner 评审裁定 C（R0 出口硬约束，
  rescue 候选按交付 parity 搜索）
- 依据：owner 2026-12-16 T3 拍板（构造期约束）+ 2026-12-17 三裁决（mutual 单元豁免 / dense 豁免 / 整侧联合重排）
