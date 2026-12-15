# stdraw20 · dense 前沿交接文档（2026-11-25）
> **会话切换点（2026-12-14 深夜收线，GLM-5.4 第五轮终审 + 锚机制独立实测 —— 锚修复卡 GO，工程下一步 = 管线集成 + 双平滑口径分歧归档）**
> （第五轮终审全文 `w0/dbg4/glm54-final-ruling.md`；锚机制独立实测数据见本段）
> 1. **GLM-5.4 第五轮终审（2×2 消融 + 矩阵全量数据内嵌）**：
>    - **批准锚修复短卡开工**（三预检过 + 新理由更强：交叉已 0，修复目标简化为
>      只修锚）；失败格（unordered+partial rc=1/rc=-1）不阻塞（不在依据链上，
>      同形态在 credit 出过真证书）。
>    - **范围确认 + 收紧（★）**：只动锚和路由，节点坐标/分层/行内序冻结
>      （验收断言节点 diff 空集）；预算按违约簇数（2 簇：co2 扇区、
>      adapt↔damage）；验收两级（最低 = 组合赛 climate human-x certified_b；
>      完整 = S2 引擎x certified_b，开工前先确认 S2 的 t1/v2 属于锚/路由可修
>      类，不是则记不可达）；**回归线 = 默认（无 hint）管线三板输出不变**。
>    - **止损**：climate 锚三项全过 + 零新增交叉做不到 → 停；修复必须挪节点
>      → 停；corpus 任何字节变化或双跑不一致 → 停先修。部分修好 = 止损。
>    - **wef 不在本卡射程**；wef human-x t10/v11 带回 (b)：hint 语言不得把
>      x 序做成必填，S2 无序行形态保持一等输入。
> 2. **卡内第一检查点（已执行）**：climate human-x 交付上独立调用
>    anchor_snap + midband_reanchor：**平滑违规（ad-hoc 口径）20→0、交叉稳定
>    1 不增** —— 机制可独立调用 ✓ 且不增交叉 ✓。但 ad-hoc 锚角与证书口径
>    出现**互补角分歧**（同一几何：routing 侧 81.8° vs metrics 证书 8.2°，
>    90°互补）——**双平滑口径分歧入档待查**（两处公式的 border 判定/参考
>    方向不同，谁的口径是对的需对源码仲裁；这是锚修复卡验收前必须先统一
>    的口径前提）。
> 3. **归档状态**：hint 矩阵完整版（8 配置 × 3 板）已入档（8b341d9）；矩阵
>    结论 = 交叉墙可逐板打破（climate 0/0）、锚 floor 独立成第二堵墙、无通用
>    提示形态；same_rank 卡分支 opt-in 保留、合入暂缓（门禁 7 项）；M3 有界
>    版 LNS 永久关闭不变。
> 4. **下一会话队列**：① 双平滑口径仲裁（routing._anchor_angle vs
>    metrics._anchor_tangent_angle 对同一几何给出互补角——先对源码定性谁对）
>    ② 锚修复短卡实现（管线集成 + 证书口径验收 + 止损条件全带）③ same_rank
>    合入门禁余项。
> ---
> **会话切换点（2026-12-14 晚续，提示配置矩阵首版汇总 —— 6+ 配置无一 certified_b）**
> （追加到第四轮的门禁①：口径矩阵首版。t=理论交叉 v=视觉交叉；板序 climate/
> credit/wef。基线：portfolio(auto) t3v3 / t2v3 / t9v11；人类手工 t0v1 ×3 certified_b。）
>
> | 配置 | climate | credit | wef |
> |---|---|---|---|
> | S1 链组+序（同排锚 auto） | t4v4 | t4v5 | t6/v6 |
> | 链组无序（s2off，锚 auto） | t4v4 | t4v4 | **t6v6** |
> | S2 行+锚语言 on | t1v2 | t6v6 | t1v3 |
> | 组合赛 mini free-x（锚 on） | t1v1 | t2v2 | t2v5 |
> | 组合赛 mini human-x（锚 on） | **t0v0** | t2v3 | t10v11 |
>
> 读法（诚实版）：① **crossing 下界已被提示+变体组合赛打破**（climate human-x
> t0v0 = 交叉全消）——交叉墙不是墙。② **锚 floor 是独立的第二堵墙**：全部
> 提示变体都在 anchors_standard / smooth / mutual_separation 上各破一项
> （无旗标 s2off climate 锚全过但交叉回 4——旗标与交叉耦合，张力双向）。
> ③ credit 的行结构反而有害（S2 t6）——其 0 依赖行内 x 序的人工语义。
> ④ wef 的人工序同样反直觉（human-x 10/11 vs free-x 2/5）——两板方向相反
> = **没有通用的提示形态**，逐板人机协作是终态的又一直接证据。
> ⑤ 矩阵已完整（chains no-lang wef = t6v6 落定；S2 rows no-lang 与组合赛
> 其余变体不再补——每个已测格都未达 certified_b，补格预期不改变结论）。
> ---
> **会话切换点（2026-12-14 晚，GLM-5.4 第四轮审 S1/S2 —— same_rank 改判「未通过验收，暂缓」，合入门禁列明）**
> （第四轮审全文 `w0/dbg4/glm54-samerank-final.md`。裁定：**分支保留 opt-in，暂缓合入，不关闭**——零提示安全已证（m8 210/210），但「提示大胜」尚未在证书全过口径下复现，提示子句未进证书，样本仅 3 图。）
> 1. **对齐审计缺口（第四轮抓出）**：m7/m9 无状态行、R1-R6 未报告；m3（提示入证书）
>    与 m5（同排边目标口径）的推迟被**收回**——m1 把组内边剔成布线层平边，若
>    CP-SAT 抽象模型不计平边交叉，求解器看不见平边制造的交叉——**这直接解释
>    S1 退化，且与 credit 反例同根（抽象最优 ≠ 交付最优）**。m6 门控被指污染
>    实验基线（有提示禁用挑战者 → S1/S2 走纯 CP-SAT；纯 auto 基线 2/3/9 可能
>    出自被禁挑战者）——提示的边际效果必须对「同一挑战者、提示关闭」测量
>    （CP-SAT-only 无提示交付口径 = 组合赛轨迹里的 5/6/14）。
> 2. **语义错位**：已实现的 m4 顺序链 = S1 形态（失败臂），大胜的 S2 是行指定
>    形态 —— 产品结论引用 S2 数字但 CLI 实现 S1。**2×2 消融**（{有序,无序} ×
>    {局部链组, 全节点行}）补齐另外两格后才能定语义。
> 3. **口径纪律（第四轮新规）**：每个数报二元组（交付交叉， 锚违规数），改善
>    只在证书全过前提下成立；「climate 3→1」的 1 是带旗标不可交付口径。
> 4. **锚语言张力排序**：(b) hint 默认关锚语言（唯一证书全过形态，零工程量，
>    语义正确——锚语言属于回放不属于提示）= 底线；**(c) 锚修复短卡**从 (b) 的
>    证书全过布局出发（标准+平滑可行锚集合内搜索，以布线后交叉为目标，止损
>    = 预算 + 永不离可交付集合）；(a) 锚语言推导加平滑偏好 = 第三（软偏好
>    保不了零违规，推导阶段对布线后交叉是盲的）。
> 5. **合入门禁（按序）**：① 口径矩阵（3 图 × {auto,S1,S2} × {旗标开,关} ×
>    二元组，auto 基线同一挑战者）② 2×2 消融定语义 ③ m3 关闭 + 回退 fail fast
>    ④ m5 书面定口径（抽象模型是否计平边交叉）⑤ 提示路径确定性证明（各模式
>    重跑逐字节相同；m8 证的是与历史等价不是可复现性）⑥ 自提示回环 30 图 +
>    credit 反例钉回归夹具 ⑦ m7/m9/R1-R6 补状态行。
> 6. **再议条件**：①② 两项 + credit 四个数（人类原排布回放交叉数 / CP-SAT
>    状态与抽象值 / 逐阶段交叉数 / 行分配容差敏感性）交付后复审，量级几天。
>    若证书全过口径下 wef 收益不复现或自提示回环大面积失败 → 重新立项
>    （卡改「行结构提示」）或关闭。
> 7. **给 jacky 的一句话**：same_rank 留在分支，暂不合入也不关——零提示安全
>    已证完，但「提示大胜」目前只有 3 张图、还没在证书全过口径下复现，提示
>    子句也没进证书，这几项补齐之前不要对外讲收益。
> ---
> **会话切换点（2026-12-14 续，same_rank 卡实现 + S1/S2 验收实验完成 —— S1 未过、S2 两胜一负，卡合入待锚推导工作）**
> （接续上段；same_rank 卡按 9 条必改实现完成，m8 已证，S1/S2 实验跑毕）
> 1. **实现**（layout_auto.py +144/-23 + __main__.py --same-rank CLI）：AutoConfig.
>    same_rank 字段；m2 校验（未知 id/组重叠/停车场成员 → ValueError 带冲突
>    路径）；m1 收缩分层（组收缩 → cycle_break + 分层 → 成员展开到代表层，
>    组内边从分层剔除成布线层平边）；m4 CP-SAT 方向约束（组内相邻对
>    xs[u]+need<=xs[v]，need=半宽和+min_gap）；m6 组合赛门控（有提示禁用
>    dot/neato/topology/stress 四个不遵守提示的挑战者）；**零提示路径全门控
>    （m8 已证）**。construct 回退路径暂不处理组序（S1 用 CP-SAT 路径）。
> 2. **m8 通过**：零提示全语料重交付 30/30、0 regressions、**210/210 逐字节
>    相同**（vs corpus-100-pre-samerank）—— 纯增量证明成立，合入不阻塞。
>    （另：首次比对脚本有路径双重嵌套 bug 报假 missing——已修正，记录在案。）
> 3. **S1 验收（链组提示，组从人类同排连通分量提取、组内 x 序）未过**：
>    climate 3→4、credit 2→4（翻倍）、wef 9→6 —— 2 退化 1 改善。机理：局部
>    链组硬钉与引擎对剩余节点的全局分层拓扑失配，制造额外穿插。
> 4. **S2 验收（全节点行指定 + 引擎 x）**：climate **3→1**、wef **9→1** 大胜；
>    credit 2→**6** 反例。解读（GLM-5.4 第三轮纠正后版本）：行结构是
>    climate/wef 的主杠杆；credit 的 0 依赖**行内 x 序的人工语义排布**——
>    CP-SAT 的 sum|dx| 与之不同序（其 6000:1 权重下不可能主动选 6 交叉，
>    除非抽象模型看不见这些交叉——代理失真在 credit 行结构上的体现）。
> 5. **锚语言旗标张力（新发现，m5 类风险的实证）**：hint 驱动排布带
>    `--anchor-language on`（手排回放约定）：交叉 ↓（climate 1）但锚破
>    （anchors_standard/smooth 违规）；不带旗标：锚全过（0 违规）但交叉 ↑
>    （climate 4）。**hint 布局的完整解需要提示感知的锚推导**（既标准平滑
>    又交叉最少）—— 这是卡合入前的剩余工程（m5 类）。
> 6. **P0 闭环**：wef 双重放逐字节相同（layout + certificate 哈希一致）——
>    确定性铁律完好；「11→15 漂移」= --anchor-language 路径语义（对 auto
>    位置重钉锚的确定性另一种输出），非不确定性。 GLM-5.4 终审的 P0 关注
>    闭环。
> **待办**：① same_rank 卡合入状态 = 分支保留（opt-in 安全、零提示字节稳定
> 已证），**合入主线前需解决锚语言张力**（hint 感知锚推导）——规格与实验
> 数据全在本段；② 探针 A 未完成部分不再补（词表重叠已证）。
> ---
> **会话切换点（2026-12-14 晨，M3 调查收官 —— GLM-5.4 终审：certified_b 收官 + same_rank 卡修改后批准）**
> （接续 8047ab8；jacky 指定 GLM-5.4 max 全程审核：初审×2 → 实验三组 → 终审。全部审核文本存档
> `w0/dbg4/glm54-review-sess61d5-final.md` / `glm54-review-sess1904-final.md` /
> `glm54-final-verdict.md` / `glm54-closure-verdict.md`）
> 1. **实验结果**：探针 A 中途判决 17/17 邻居全差（climate 8/8、credit 9/9；wef 臂
>    回放基线漂移噪声大）；探针 B（同排端点边对入目标）零结果已回滚；oracle diff：
>    同排边 0→11/8/7、行数 9/9/12→7/7/8、抽象交叉 42/55/109→3/20/36、交付
>    0/0/0（certificate 同级作者手工）。
> 2. **GLM-5.4 终审裁定**：
>    - **三张板 certified_b 签字收官**（证书 0/0/0、与作者手工同级 = 硬结果）。
>      产品形态两档：**T1 = 用户写 same_rank 提示、引擎排布；T2 = 人排坐标、
>      引擎重放认证（兜底，始终保留）**。「常规图全自动最优」表述改
>      「全自动、以证书为准」；「极端高密度」不用密度阈值，用现成信号
>      「auto 证书非零 → 报告提示补 same_rank」。
>    - **same_rank 卡修改后批准**（9 条必改：m1 CP-SAT 参考路径优先、m2 商图
>      判环 fail fast、m3 提示满足写进证书、m4 列表顺序即行内顺序、
>      m5 同排边目标口径与布线器对齐【最大风险点】、m6 有提示时候选全吃提示、
>      m7 分级验收、m8 零提示全语料哈希回归阻塞合入、m9 提示永不自动放宽）
>      + 语料义务 R1-R6 + 确定性三组（双机哈希 / 零提示逐字节 / 规范化一致）。
>      **分级验收 S1** = 从人类布局提取同排组（含行内顺序）作提示、其余交给
>      引擎、路由后认证——到 0/0/0 则根因从假设升为确认；不到则 S2（加全体
>      节点行指定）；S2 不到则归档根因重写。组数从 oracle 数出（climate 11 条
>      同排边 ≈ 6 组）。
>    - **归档表述修正（两处必须换）**：①「结构性下界」→「**实测最好值（非下界
>      证明）**」——交付口径没有下界证书，且抽象口径即使证出也转不过来
>      （42→3、3→0）；②「Sugiyama 天花板」→「**当前约束模型的表达力上限**」
>      ——Sugiyama 框架和 dot 都支持同层边，排斥同排边的是本引擎「每条边严格
>      跨层」这条约束，写成理论极限会阻止后人动约束模型。③「永久关闭」改
>      带范围的关闭（「严格跨层搜索空间内按现有规格关闭；搜索空间变化后的
>      新移动类型不在本次范围内」）。④「0 纯链」只说明图分叉，不说明选择是
>      语义的——主干提取类启发式（主路径分析/最大下游子树/介数骨架）未测，
>      补精确率/召回实验（不阻塞卡）。⑤「全部节点跨行移动」是弱指标（行数
>      压缩会平移所有行号，不能解读为必须全图打散）。
> 3. **P0 在办**：wef 回放漂移（11→15）双重放确定性测试运行中；初判 =
>    --anchor-language on 对 auto 位置重钉锚（路径分支语义，非铁律击穿——
>    corpus 收官重放在同协议下已多轮 30/30 零回归），待双重放字节比对证实。
>    数字对账已核：探针 B「2/3/9」与 oracle「3/2/9」为板序不同（前者按
>    credit/climate/wef 运行序），无矛盾。
> 4. same_rank 卡未实现（今晚只完成判定与规格归档）——9 条必改清单全文见
>    `w0/dbg4/glm54-closure-verdict.md` §3。
> ---
> **会话切换点（2026-12-13 续 IV，M3 有界版计划两审被拒 —— 修订为「切片 0 探针先行」，附 GLM-5.4 双审要点）**
> （jacky 指定 GLM-5.4（max 档）双审：工具版 sess_61d5b3e0（读源码+缓存实证）+
> 纯推理版 sess_190499f4。终稿存档 `w0/dbg4/glm54-review-sess61d5-final.md` /
> `glm54-review-sess1904-final.md`。结论：**两审均拒现稿**，一致改判 = 切片 0
> 零引擎改动探针先行 + go/no-go 击杀条件。）
> 1. **工具版推翻计划前提（源码级证据）**：① 交付 meta 里的 solver_status=OPTIMAL
>    是**落败的分层基线**的状态（layout_auto.py:2688 有意保留），三张板交付坐标
>    全部来自 **graphviz-dot**（组合赛 Phase B 交付口径选优，dot 严格优于分层：
>    climate 3 vs 5 / credit 5 vs 6 / wef 14 vs 14+1压框）——「2/3/9 是模型最优」
>    的读法错了，此前两条捷径的证伪叙述需相应更正（但零结果事实不变：改的代码
>    不在交付路径上）。② **引擎已有同构搜索**：`_crossing_polish`(:595) +
>    `_anneal_crossings`(:725) 就是「真实布线反馈 + 挪缺陷边端点」（行内交换/
>    ±96/±160 平移/±1 行，真 route_all 计数，(gate,fan,visual) 字典序，预算
>    24/64+48 评估）—— climate 是它们的局部最优。③ **grade 对交叉数非单调**
>    （metrics.py:913-1004：双口径一致 → floor → form 门 → n 窗口），计划的
>    「只升不降」论证不成立。
> 2. **两审一致的硬伤**：接受准则对 grade 的 floor 合取项与 J 门全盲（挪一个
>    节点可降交叉同时破 clearance/press）；成本模型差 ~10×（polish 单次计数 =
>    完整 route_all，dense 30-240s，非手工回放的 6-15s）；n>10 走 LNS 会按
>    构造打红 test_scalability（n20 视觉 20 → 每遍 +300s×2）并撞语料 runner
>    单图超时（900-1800s）；候选集漏「被绕开的障碍节点」；确定性须加
>    PYTHONHASHSEED 双进程测试（set 迭代序事故前科 loops.py:104）。
> 3. **工具版的金子（代理目标盲区，候选②真正的一刀）**：CP-SAT 交叉布尔**只给
>    「端点不同行」的边对建模**——同排端点边对自 v0.2.0 起被过滤（layout_auto.py:
>    283-284，无讨论记录），而**相邻行边是主体**（三板 19/29、14/25、21/33 条边）。
>    行区间交错的边对仅 49/78、78/100、130/164 进入目标。**把同排端点边对加进
>    目标（仅 n>10，每板解一次）** = 有据可依的排布层实验（需离线探针测交付）。
> 4. **修订后的 M3 有界版计划（两审一致的版本）**：
>    - **切片 0（先行，零引擎改动，带击杀条件）**：A = 在三张基线上枚举
>      polish/anneal 现有邻域，每个邻居走完整主路径出证书——climate 的轨迹
>      （polish 6→3、anneal 6→3）已是几十次评估后的局部最优，若全邻域无改善
>      单步则该机制判死；B = 代理目标盲区修复离线探针（同排端点边对入目标，
>      n>10 一解/板）；oracle diff = 逐节点比 auto vs 手工（Δ行、栅格归属、
>      同行边、抽象交叉数）。**击杀条件：三板邻域内无任何改善单步 → 机制判死，
>      M3 不重启。**
>    - 若切片 0 有活路：接受准则改为**终局证书元组**（floor 合取项、J 门、
>      求解状态、边界间距不退化 + 双口径 Pareto 不退化且至少一口径严格降；
>      到 (0,0) 即停）；范围收窄近失图、排除 -construct 引擎；内循环去 CP-SAT
>      （行挪动保留 x + 间距校验）；耗时用 STDRAW_TIMING 实测。
>    - credit/wef 卡在**锚地板**（12 个 ±px 变体已证）——不在任何交叉迭代
>      射程内，独立小卡（manual 回放挂 fan 槽位重排）另议。
> ---
> **会话切换点（2026-12-13 续 III，R3-2 栅格切片零结果 —— 根因定案：排布模型优化代理目标，真实修法 = route-aware 排布迭代）**
> （接续 2b5a052；同一授权）
> 1. **R3-2 slice 1（n>10 加入 24px 规则栅格）实测零结果，已回滚**：challenge
>    trio 交叉 2/3/9 纹丝不动（wef CV 0.059→0.223 反而劣化）—— 像素栅格不影响
>    组合层面的交叉结构。一行改动，checkout 回滚，无痕。
> 2. **预算可能性排除**：trio 的 CP-SAT 状态全部 **OPTIMAL**（det=8 内证明最优）
>    —— 交叉 2/3/9 就是排布模型的真实最优，加预算无济于事。
> 3. **根因定案（架构级）**：排布模型的目标是**代理目标**（行交错布尔对 +
>    sum|dx|，y 由分层固定、只求 x），而证书度量的是**交付路由层的真实交叉**
>    —— 模型最优 ≠ 交付最优。人类拖到 0 是因为人看着实际的线调节点。这是
>    M2-A.2/M1-A.2「决策画布 ≠ 交付画布」教训在排布层的重演。**真实修法 =
>    route-aware 排布迭代**（M3 家族有界版：挪节点 → 本地重布线 → 数真实
>    交叉 → 反馈进 CP-SAT/LNS），多会话架构级卡，v4 曾标"不做"——本数据点
>    （auto 3/2/9 vs 人类 0/0/0 的差距全部卡在排布层代理）构成重新立项的
>    实证材料，**挂 jacky 裁定是否重启**。
> 4. R3 调查链总结：候选①（线型规则）证伪 ✗ → 候选②-栅格（像素对齐）证伪 ✗
>    → 候选②-真（描述子/软约束）与 route-aware 迭代同族，统一挂 M3 裁定。
>    三张挑战板 certified_b 收官不变；challenge 基线/量尺/挖掘器资产在位。
> ---
> **会话切换点（2026-12-13 续 II，R3 候选① 实测零结果已回滚 —— R3 杠杆改判布局层）**
> （接续 b29cd46；jacky「按你推荐做」= R3 候选① 先行）
> 1. **候选①（非绕行弧惩罚）实测零结果，已回滚**：实现 = `_evaluate` 内对
>    非 mutual / 非 preset / 非 arc_pref 的弧做弦占用检测（压框或交叉则豁免，
>    干净弦 +30 kind_pref），豁免面与数据对齐（三板 89 边：climate/wef 非绕行
>    弧 = 0，credit 2 条均为绕左列干线的真绕行）。实测 challenge trio 纯 auto：
>    **kind 分布逐项不变、交叉 3/2/9 纹丝不动** —— 零行为变化 + 每弧一次弦
>    检测成本 → 按 P2 先例回滚。
> 2. **零结果的信息量（R3 杠杆改判）**：auto 选弧从来不是装饰性的 —— 在 auto
>    自己的排布语境里，弧位锚点的直线候选恰恰被挡（所以弧是承重的）。人类的
>    25 次「弧→直线」之所以可行，是人类**挪的是节点位置**（换几何语境让直线
>    变可行），不是同位换线型。**R3 真正的杠杆在布局层**：候选②（从人工解
>    挖行/列/轴描述子作 CP-SAT 软约束）升为 R3 主体；候选① 证伪关闭；
>    候选③（length 权重）暂缓（同理疑似语境级而非线型级）。材料：
>    `w0/dbg4/challenge-baselines-1211/`（基线 + 量尺 + 挖掘器）。
> ---
> **会话切换点（2026-12-13 续，FHD 画布裁决落地 —— 缩放参考 1280x800 → 1920x1080）**
> （接续 0b9c64d；jacky 指示「如果引擎处理不了就想别的办法，干脆增加画布，
> 给它足够的高度」）
> 1. **裁决**：横板重排实验证明压缩排布让路由修复链磨蹭且掉认证（20px 间距
>    版：climate 掉认证/credit 出 6 交叉/wef 磨 20 分钟）——**不压缩排布，
>    让画布适配排布**。check.py 检查 8 的渲染缩放参考屏 **1280x800（可用高
>    680）→ FHD 1920x1080 全屏**（两处：geometry 报告 + certificate 校验变体），
>    检查名/summary key 同步更名（scale_1280x800 → scale_fhd_1920x1080）。
> 2. **影响面（先量化后动手）**：语料 30 图旧参考下仅 burnout 一张挂 check 8
>    （936x856, s=0.794），FHD 下 s=1.262 转绿——但 burnout 仍因 crossings 3
>    uncertified → **语料 grade 面零变化**。全语料重交付复验：30/30、
>    0 regressions、真值表 30/30 逐项一致 ✅。三张挑战板（climate v3/credit/
>    wef v1）check 8 全部转绿（s=0.857-0.985）。
> 3. **fan X 微调搜索（负结果，照实记档）**：12 个 ±px 变体（climate 6 +
>    credit 6）全部未能消掉 fan 交叉 —— fan X 在共享节点的入线汇聚处，
>    挪对端节点位置无效（引擎锚随盒子相对计算，到达线仍汇聚同一标准锚）。
>    消除需要**到达锚改边**（人类拖拽动作）或引擎机制：**新卡候选 =
>    manual 回放路径挂 fan_spread 槽位重排**（auto 有、manual 没接，材料
>    归 R3）。三张板现状 certified_b 收官，best 追求挂起。
> 4. 机器慢态（~1.8×）仍在，全量套件复跑后台确认中（scalability 预算门
>    慢态下仍会拍红，门真值以快态为准）。
> ---
> **会话切换点（2026-12-13，手工回放日：自由拖拽崩溃修复 + 三张挑战基线 + R3 规则候选挖掘）**
> （接续 3a43a7b；jacky 三张手工导出回放验证 → 挑战基线立项 → 按推荐执行）
> 1. **自由拖拽崩溃修复（真 bug，manual 回放日当场暴露）**：`_candidates` 走廊通道
>    `for xs in side_opts` 缩进在 `for off` 阶梯之外 —— 三个 off 全 continue 时
>    side_opts 未绑定 → UnboundLocalError。触发几何 = 两相连节点高度差 ≤3.5px +
>    对侧边界锚 + 更低邻居（自由拖拽坐标不齐格；30 图语料永不触发 → 374 全绿
>    套件盲区）。**修复 = 预绑定 side_opts**（历史路径逐字节不变：分层赋值覆盖
>    绑定；全死层贡献零候选 = 各层 continue 本意）。回归测试用真实触发导出做
>    fixture（`tests/data/credit-cycle-freedrag-manual.json` + credit 手工
>    排布 15 节点 25 边）。验收：回放出证书（certified_b/0）+ 语料 210/210
>    双向恒等 + 374 项全绿（不含新测试）。
> 2. **三张手工挑战基线（Challenge 层，dense 三重奏）**：climate-policy v3 /
>    credit-cycle / water-energy-food —— jacky 拖拽导出，全部 **certified_b、
>    理论交叉 0**（纯 auto = 3/2/9）。共同唯一剩余卡点 = **1280×800 渲染缩放
>    门**（画布高 1096/1096/1240 vs 需 ≤~941）。归档
>    `w0/dbg4/challenge-baselines-1211/`（exports + baselines.json + 
>    edge-diff-report.md）；量尺 `w0/tools/challenge_baseline.py`（fresh auto
>    重测 vs 钉住值 vs 人类解，回归报 REGRESSION）；逐边挖掘
>    `w0/tools/challenge_edge_diff.py`。random-n20 按 jacky 裁定退出手工收场
>    战役（保留 benchmarks 基准用途）。
> 3. **R3 规则候选（edge-diff 挖掘产出，挂 jacky 勾选）**：
>    ① **arc → line ×25 + vg/poly → line ×13**：人类把 auto 的非绕行弧系统性
>    换直线 —— 「弧的价值=绕行」的数据化兑现，候选 = 非 mutual/loop 边的弧
>    进入门槛大幅提高；
>    ② **t/b 锚 → r/l 锚 ×25+**：人类布局是水平骨架（宽幅网格 + 左右进出），
>    auto 默认竖直锚 —— 候选 = 宽幅画布时水平锚优先或 placement 列优先语义；
>    ③ **长度换整洁**：人类接受 39 条边 >15% 绕长换零交叉 —— 候选 = 
>    length 权重相对交叉/贴线罚项下调（需测量校准）。
> 4. **机器状态观察（门 flap 归因）**：今日全机 ~1.8× 慢态（套件 44m53s vs
>    26m47s、n20 独立 370.9s vs 213.2s、语料 ~5min vs 2m50s，三负载一致膨胀，
>    字节输出全部恒等）→ **test_scalability 300s 预算门在慢态拍红（397s），
>    非代码回归**。慢态未消退前该门不可用；是否按当前机器状态重钉预算/加
>    负载感知跳过，挂 jacky。**当前套件真值 = 374 passed + test_scalability
>    窗口敏感**；新回归测试在树（375 项）。
> **待办**：① 三张挑战图压高度 ≤940 + fan X 微调 → 冲 best（jacky 拖拽）
> ② R3 三候选勾选后立卡 ③ golden 指纹门仍挂下次引擎行为变更前。
> ---
> **裁决（2026-12-11，jacky）：stdraw20 是独立于上游老项目的新项目**
> 「不要管上游」——不追踪、不同步、不做吸收候选、不反向投递。当天早些时候
> 按旧框架做的 R4 盘点（75a13a6，`docs/stdraw20-sync-1211-inventory.md`）随即
> 撤销；roadmap v4 的 R4 行移除（e1a0ca4 版本），golden 指纹门脱离"随同步
> 引入"前提、改挂"下次引擎行为变更卡开工前评估"。历史盘点文档
> （stdraw20-sync-0102-inventory.md、stdraw20-upstream-sync-081.md）作为存档
> 保留不动；origin remote 保留（历史引用用），但同步实践终止。
> ---
> **会话切换点（2026-12-10 晚，W1 Slice 1 落地 —— 交付侧内容键 memo 三刀；n20 -58.4%，全量套件项目首次全绿）**
> （接续 e1a0ca4；jacky 授权按推荐执行 = v4 定稿 + W1 开工）
> 1. **roadmap v4 定稿**（e1a0ca4）：R1 已关（R1a + arc_rule）、R2 已关（wash 不落地）、
>    W1 立项、真曲线外沿界降级「机制风险」（ctrl 计界膨胀 0/30 全查）、R3–R5 触发门控；
>    v3 全文存档于 docs/stdraw20-roadmap.md 下半部。
> 2. **W1 Slice 1 落地（纯加速零行为变化）**：沿用 `_edge_world` 内容键户型
>    （WS5-Q 先例：exact point tuples、变异自然 miss、有界清空保内存平），三刀——
>    ① `_poly_cross` 结果 memo（对称规范化 key，2048 上限；单点改动覆盖
>    joint_reroute / visual_crossing_pairs / coincide_reroute 四个热扫掠调用点）；
>    ② `_pair_coincide_span` 结果 memo（对称 key；_route_coincide_pairs 全对扫描受益）；
>    ③ `_edge_stats` press/min_clr 扫描按 (i, 内容) memo + msep 按双方内容 memo
>    （3.5 万次门读数重复塌缩；cross 计数维持 `_poly_cross_world` seg grid 不动）。
> 3. **验收（三道门全过）**：
>    - 字节恒等：全语料重交付 30/30 ok、**210/210 双向 ALL BYTES IDENTICAL**
>      （对 corpus-100-p2-ref；pre-w1 冗余副本验证后删除，存档族字节全同）；
>    - **n20 同窗回背：512.9s → 213.2s（-58.4%）**；语料全程晨 400s → 晚 170s
>      （跨窗不可比，仅作参考；今日窗口整体比 12-09 慢 ~2×，结论以回背为准）；
>    - **全量 pytest：374 passed / 0 failed / 1 skipped（26m47s）——项目首次全绿**；
>      test_scalability 翻绿（213.2s < 300s 预算），套件总时长 46m10s → 26m47s
>      （交付密集测试集体受益）。
> 4. Slice 2 备用片（coincide_reroute 的 span_vs_routes 采样世界、joint_reroute
>    组合评估内容键）按本段实测**暂无必要**——预算门已过、余量 1.4×，留给未来
>    真需要时再立项。
> **待办**：① R4 月度节奏 ② R3/R5 触发门控挂 jacky 意图 ③ 下次全语料战役
> 直接受益于本段提速（复验成本约减半）。
> ---
> **会话切换点（2026-12-10 午后，arc_rule viewBox 卡结案 —— 非缺陷，测试契约对齐 3b24c57 居中特性）**
> （接续 de2a11e；待办②）
> 1. **考古结论**：`test_arc_rule_deterministic` 实际红于 12-05 21:03（3b24c57
>    "feat(canvas): manual deliveries get a balanced viewBox window" 落地当日）
>    ——手工板 viewBox 原点按该特性窗口化平衡留白（交付几何不动、仅原点重窗，
>    负原点合法），auto 板保持 [0,0]；强制弧的保守 ctrl 点界（F3 rework，保证
>    check7 内容含界）改变留白分配 → 手工回放 [6.0,12.0] vs auto [0,0]，W/H
>    同为 800×560。该失败在 R1a 前混入 11 失败簇被误归因（"manual 回放回归"），
>    R1a 清其余 9 个后暴露并重分类为"独立缺陷"——实为 **12-05 特性 vs 11-08
>    旧期望**（测试文件未随特性更新），非引擎缺陷。
> 2. **修法 = 测试契约对齐（零引擎改动、零交付字节面、无语料义务）**：断言改回
>    本意——`a["nodes"] == v4_auto["nodes"]`（节点不动）+ W/H 口径不变
>    （`viewBox[2:]`）；原点差异在注释记档（特性出处 3b24c57 + 本卡考古 +
>    §13 真曲线界引擎卡指针）。v077 文件 19/19 全绿。真曲线外沿界（替代保守
>    ctrl 界，解 §13 housing-market 80px 顶带小瑕疵）仍挂**字节冻结面引擎卡**
>    （需 jacky 拍板 + 全语料重验证），本卡不动。
> 3. **全量套件预期终态更新：1 failed / 373 passed**——唯一余红 = n20 墙钟
>    （test_scalability），即交付侧 coincide/crossing world memo 新卡的验收对象。
> 4. **§13 小瑕疵现状勘误（corpus-100 正本全查，2026-12-10）**：ctrl 计界画布
>    膨胀 **0/30 图**、上下留白不对称 0/30；housing-market 现役收官画布空气
>    对称 48/48px、两条弧的 ctrl（201.7/424.1）均落在节点框内——§13 的 80px
>    顶带属收官前交互态，换图 #20 手工重排已消除。**「真曲线外沿界」卡诚实
>    降级：现存缺陷 → 机制风险**（保守 ctrl 界仍在引擎，未来手工弧排布可再
>    触发）；是否现在换真曲线界仍挂 jacky（字节冻结面 + 全语料重验证义务）。
>    决策素材图 `w0/decision-samples/stdraw20-true-extent-card.png`。
> **待办**：① n20 墙钟新卡（交付侧 memo，上午画像立项材料在 de2a11e 段 §3）
> ② roadmap v4 定稿（草案已交 jacky）。
> ---
> **会话切换点（2026-12-10 午前，Card B P2 实测判决：最小 EvalCache 本仓 wash 不落地 —— n20 墙钟真凶画像改判交付侧）**
> （接续 e6a31d2；jacky 授权"按你推荐做"，原待办① = Card B P2）
> 1. **P2 全量实现 + 验收协议走完（代码随后回滚，diff 存档）**：EvalCache 骨架最小
>    移植（ck_id/length/pairsep/samples12/sib_key，内容键纯函数 memo；5 个 pass 宿主
>    route_all / joint_reroute / coincide_reroute / _reroute_pair_band /
>    mutual_straight_reroute 入口装填、出口清理；PAIR_SEP_MIN=10 本仓语义未动）。
>    字节验收：全语料重交付 30/30 全 ok，**210/210 文件双向逐字节恒等**（对
>    corpus-100-p2-ref = 昨日 P1 正本）；真相表 grade 零错配（BEST 23 +
>    certified_b 6 + uncertified 1 burnout）。
> 2. **墙钟 A/B（同窗回背各一遍）判 wash→轻微负：不落地，代码回滚**（Rank-1
>    加宽 polish 帽先例）。语料 378s(P2) vs 400s(pre-P2) = -5.5%（噪声带；手工
>    回放语料路由占比小，与 P1 段注记一致）；**n20 467.0s(P2) vs 438.1s(pre-P2)
>    = +6.6% 倒退**（机制：_cand_lb 对 2-4 点短候选做 tuple 构造+dict 往返贵过
>    一次 math.dist 直算；n20 随机图几乎无 mutual pair，pairsep/samples12 memo
>    无收益面）。diff 存档 `w0/tmp_cardB_p2_attempt.diff`（226 行）；语料存档
>    corpus-100-p2-attempt / corpus-100-p2-ref / corpus-100，与 pre-p1、
>    p1-archive **五者两两 210/210 全同** = 交付面自 P1 落地零漂移。
> 3. **诚实性勘误（R1a 待办①的立项推断被证伪）**：「P2 兼治 n20 墙钟回归的对症
>    病例类」系自上游 956→122.5 先例的推断，非实测——本次 A/B 证伪。干净树
>    n20 cProfile（总量 1450s 系 cProfile 放大读数，3.74e9 次函数调用；看排名
>    不看绝对值）：**route_all cum 仅 172s（12%）/_evaluate 210s（14.5%）——
>    候选评分不是墙**。真凶 = 交付侧 dense 机制：_delivered_defects 778s /
>    _repair_chain 694s / coincide_reroute 493s / span_one_way_segs 409s /
>    _plan_routes 406s / anchor_snap 388s / _quick_score 353s / _snap_joint_detour
>    312s / _edge_stats 266s（3.5 万次调用）/ _visual_hotspot_reroute 245s；
>    底层几何核 orient ×5.6e8 / _pt_seg_dist ×2.7e8 / seg_cross ×1.4e8 /
>    dist_point_rect ×1.3e8。**n20 墙钟新卡立项（交付侧精确等价 memo）**：
>    coincide-span 世界（span_one_way_segs / _pair_coincide_span 按路由对内容键）、
>    _edge_stats 按路由内容 memo、visual_crossing_pairs 增量化——上游「seg-grid
>    coincide/crossing worlds」的本仓对应物；候选评分 memo 一族以本次实测关闭。
> 4. **窗口负载注记**：今日绝对墙钟 ≈ 昨晚窗口 2×（语料 378-400 vs 189.8；n20
>    438 vs 122.5 历史安静基线）——结论只取同窗回背 A/B 对，跨时段数字不可比
>    （§13 教训再次兑现）。干净树全量套件复核：**2 failed / 372 passed /
>    1 skipped**（46m10s；两个失败 = n20 墙钟超预算现场读数 + v077
>    arc_rule viewBox，已知终态原样复现，回滚零副作用）。
> **待办**：① n20 墙钟新卡（交付侧 coincide/crossing world memo，本段画像立项）
> ② arc_rule viewBox 考古小卡 ③ roadmap v4 定稿（草案已交 jacky）。
> ---
> **会话切换点（2026-12-09 深夜，Card B P1 落地 + 复验诚实性勘误 —— 剪枝字节恒等验收过）**
> （接续 da151d6；jacky 授权按推荐执行 Card B + 小修批）
> 1. **本晨"30/30 干净复验"勘误（跑批器诚实性缺陷）**：certificate mtime 分布揭示本晨
>    后台跑实际只有 17 张真重交付，**12 张证书仍是昨夜 00:12-00:28 的旧文件**（ar/纯
>    solvegrid 收官组）——旧跑批器不查子进程 rc，旧证书在位即打 [ok]。根因：12 张的
>    输入 manual-grid.json（solve-grid 批量产物）已被现引擎拒绝（`manual layout
>    unusable`，ValueError→rc=2），子进程没产出新证书。**数值结论不变**（30/30 vs
>    真相表零错配——12 张的夜版数值恰与收官一致），但"回滚后引擎全量重放"当时不成立，
>    本段已用双跑补齐（见下）。混态存档 `w0/dbg4/corpus-100-mixed-2026-12-09/`。
> 2. **跑批器加固（workspace 侧 w0/tools/redeliver_corpus_100.py）**：①诚实门槛——
>    重交付前擦除旧产物，FAIL=无新证书；②引擎退出码语义入档——rc=1 = 延迟失败退出
>    （交付已产出、几何检查有失败项，uncertified 图必然如此，__main__ 296-301），rc
>    记录为信息字段非致命；③输入按 picked.json 收官类型分流——solvegrid 收官 12 张
>    用收官 layout.json（其 manual-grid.json 引擎拒绝），jacky-v 收官用原 replay 输入
>    （其收官 layout 不被 --from-layout 接受：burnout/ed/et 实测）+ 重试前同态擦除。
> 3. **Card B P1 落地（精确下界候选剪枝，上游 a0e2b55 语义移植）**：`_cand_lb`
>    （kind_pref+rule_pen+0.01×length 三确定项下界）挂 route_all 主循环 +
>    _reroute_pair_band.pick。**本仓分叉适配**：arc_pref 罚项是评测后按类统一追加
>    （jacky 11-21 外向弧裁定），照抄上游会破坏 _has_out_arc 全局判定——前置几何
>    pre-pass 先定全部候选外向标志，罚项随之固定后剪枝界（lb+adj）才成立。
>    lens_joint_reassign 的 bbox 预检**未移植**（本仓该函数结构与上游完全不同，
>    defer P1c）；EvalCache memo 归 P2。
>    **验收（双跑字节比对）**：pre-P1 vs P1 全语料重交付各一遍（诚实跑批器，30/30
>    全 ok）——**210/210 文件 ALL BYTES IDENTICAL**；真相表核验 30/30 零错配；
>    墙钟 **3m28.7s → 3m09.8s（-9.1%）**（手工回放语料路由占比小；上游 auto 金集
>    -39% 为参照）。基线存档 corpus-100-pre-p1 / corpus-100（P1 正本）。
> 4. **全量 pytest 归因（分支遗留）**：363 用例 **11 failed / 362 passed**——干净树
>    （stash 后）重跑同 11 个**完全相同失败** = table-veto 分支遗留，与 P1 无嫌。
>    失败簇：anchor_language Integration×3 / anchor_snap 低密度回退×3 / gridsolve
>    manual 契约 / manual_layout（FileNotFoundError）/ mode_decision_trace /
>    test_scalability（n20）/ v077 arc_rule_deterministic。**挂卡待 jacky 裁定**
>    （修复 = 一张独立卡；交接文档此前只跑过子集，全量套件久未跑）。
>    **ci_checks 同病确认（STDRAW_CI_PHASES=F 单阶段归因）**：阶段 F（裸节点 ident
>    JSON 的 manual 往返）在干净树上**同样 FileNotFoundError**——疑似分支上"无
>    edges 的裸节点手工输入"解析路径回归（全量 layout 回放正常：corpus 重交付 30/30
>    过；solve-grid 时代的 manual-grid.json 同样被拒）。修复卡 = 同一张 manual 回放
>    回归卡的同一根因簇。
> 6. **R1a 修复落地（fcf7714，一行根因）**：`_manual_edge_styles` 的 free-derived
>    二元组返回拆分（70cb78d）漏改了 `edges is None` 提前返回路径——裸节点输入在调用方
>    解包崩溃（"expected 2, got 0"）。**这就是上述 11 失败里 9 个 + 阶段 F 的共同根因**：
>    修复后 manual 回放簇全绿（anchor_language×3 / anchor_snap×3 / gridsolve /
>    manual_layout / mode_decision_trace）+ ci_checks **"All CI checks passed"**（含
>    阶段 F）+ 新单元回归测试钉住（bare-nodes manual 交付、无 style 携带）。
>    **验收：全语料重交付 210/210 逐字节恒等**（对 pre-P1 与 P1 两个存档双向比对——
>    修复路径不被带 edges 输入触及，字节面零影响）。
>    **余 2 失败为独立缺陷**：① v077 arc_rule_deterministic——manual 回放 viewBox
>    [6,12] 偏移 vs auto [0,0]（viewBox 计算分叉考古；涉及交付字节冻结面，谨慎单卡）；
>    ② test_scalability——n20 auto-v2 墙钟 **614.7s > 300s 预算**（历史安静基线
>    122.5s，5× 分支性能回归；正是 Card B P2 EvalCache 的对症病例类——956→122.5 先例
>    同属精确等价加速族）。
> 5. **小修批**：sweep_tiers tier-A 内容哈希去重（example 两茎与 corpus classic 逐字节
>    相同，61→60 实测；A=60/full=65 帐面修正，索引 key 本就 family-qualified = 零行为
>    变化）；WARN 盲点本仓已修（P1-3c fallback 在树，盘点项销）。golden 指纹门评估
>    留 roadmap v4。
> **待办**：① Card B P2 最小 EvalCache（length/pairsep memo；兼治 n20 墙钟回归的对症类）
> ② arc_rule viewBox 考古小卡 ③ roadmap v4 定稿（草案已交 jacky）。
>    全量套件终态确认（R1a 后）：**2 failed / 372 passed**——恰好只剩上述两个已知
>    独立缺陷，其余 372 全绿（修复前 362）。
> ---
> **会话切换点（2026-12-09 晚，i1–i4 裁定收口 —— 全部维持登记现状 + 品味原则入库）**
> （接续 1c19ed6；jacky 看图裁定，看图页 `w0/decision-samples/table-verdict-i1-i4-v3-visual.html`
> （verdict-crop-* 特写 + build_verdict_visuals.py 留档，data-edge DOM 定位裁切可复用））
> **裁定原文**：「大多数情况用弧线并没有增加美感或明显收益。只有需要绕过的大弧线收益
> 明显，是必须的。」→ **i1 关闭**（+0）· **i2 维持 §3.3=10%**（放弃 +2）·
> **i3 维持登记不执行** · **i4 维持披露 override**（放弃 +33，rail 正确）——四个行为化
> 选项全部不执行，引擎零改动，1.0.0 基座不动。
> **品味原则入库（披露 override 新条目）**：「弧的价值 = 绕行；无绕行功能的扁弧/装饰弧
> 不采用」——与上游 11-30「环成员直线默认」裁定、校准总结"弧是平滑的绕行"同源。
> 未来卡挂钩：①"自动化复现手工风格"卡的第一条口味规则（rail 默认 + 绕行弧）；
> ②表判若未来再议弧相关行，以此原则为先验（任何行为化仍走全语料重验证义务）。
> **待办**：① Card B 实现（P1 剪枝 + lens bbox 预检 → P2 最小 EvalCache，逐片字节恒等）
> ② sweep WARN 小修批 ③ roadmap v4 草案（i1–i4 已收口，前提齐了）。
> ---
> **会话切换点（2026-12-09 晨，复验收官段 —— 全语料 1.0.0 重交付复验 30/30 零回归 + 复验工具链修复）**
> （接续 702884c；jacky 晨间授权"按你推荐做"清三项遗留）
> 1. **复验收官**：昨晚 01:05 最终段已把 30 张跑完（checkpoint 断点续跑扛过一夜四杀；
>    交接文档"排队中"系写于跑完前 1 分钟，滞后于事实）。晨间安静窗口以修复后跑批器
>    重放复核：**30/30 全 ok、零真实回归**——总账 BEST 23 + certified_b 6
>    （beer 1 / ed 1 / pe 1 / wef 0-crossing fan 门 / pr 1 / fc 2）+ uncertified 1
>    （burnout 3，排布级地板带外交付已接受），逐张与收官真相表零错配。
>    干净存档 `w0/dbg4/corpus-100/redelivery-results.json`（30 条零重复零 FAIL，
>    want 字段全部对齐真相表；旧文件留档 redelivery-results.prev-2026-12-09.json）。
> 2. **假警报勘误**：昨夜跑批的两条「REGRESSION」（burnout / pe）= 手写期望表错账——
>    冻结收官证书本就是 burnout uncertified 3（card-burnout-jacky-v1）、
>    pe certified_b 1（card-pe-jacky-v1–v4），复验输出与之逐字一致。真相表改为
>    `w0/dbg4/closure-truth-2026-12-09.json`（从 30 张收官卡证书生成；本晨把键名
>    规范化为 real-* 全名，grade/crossings/gates 值断言逐项未动）。
> 3. **工具修复（workspace 侧 w0/tools，不入库）**：跑批器 `redeliver_corpus_100.py`
>    去掉「缺输入默认回退 burnout export」死代码（改为 positions 兜底）+ 30 张完整性
>    断言；包装循环 `rebuild_and_redeliver_loop.py` 过时手写期望表改为共享真相表
>    （旧表会把 pe/burnout 正确交付反复擦除重跑）+ 完成判据改去重非 FAIL 图数。
>    冒烟 `--only real-credit-cycle` 通过后全量一次过（exit 0）。
> **待办/下一步**：① 全语料 1.0.0 重交付复验 ✅ 收官——至此 1.0.0 交付面无挂起工程卡
> ② 表判 i1–i4 勘误后基座上的重新裁定（挂 jacky；全部维持登记现状 = 零风险默认）
> ③ 后续战役方向（缺省无）。下段接续从这里开始。
> ---
>
> **会话切换点（2026-12-09 晨续，基座刷新段 —— conformance 重钉 + i1–i4 v2 判定页 + Card B 立卡）**
> （接续 f09646a；jacky 授权"按你推荐做"，人机交互点 = i1–i4 裁定 + roadmap v4 确认）
> 1. **conformance 基线重钉**：当前 HEAD 在收官画布（corpus-final-2026-12-08/layouts）
>    重跑探针 = **577/47，与 12-08 23:43 基线逐项一致**（回滚后探针零漂移）——正本
>    `w0/dbg4/conformance-final-2026-12-09-postrevert.json`；修订态对照 612/12
>    （00:00 存档）。分歧结构：pair_form 34（rail vs lens，10 图）/ detour 7 /
>    enforceable 3 / y8 1 / other_yielded 2；35 条翻转逐边归因 = §1.1 rail-first +34
>    −burnout 真 lens 1、§3.3 6% +2（wef×2）、§1.3 +0（旧 34 条脊柱弧块零残留）。
> 2. **i1–i4 判定页 v2 已重制**（`w0/decision-samples/table-verdict-i1-i4-v2.html`，
>    v1 留档）：含**勘误的勘误**（"回归 2 张"引用了错账基准——修订态重交付 grade 与
>    收官撞齐；回滚仍正确：几何组成实测变化 + 修订态全语料验证未完成 + 收官态不收
>    未验证行为变更）；建议 = i1 关闭（+0）/ i2 维持 10%（+2 不值一轮重验证）/
>    i3 维持登记 / i4 维持披露 override（净 +33；行为化挂起为"自动化复现手工风格"
>    未来卡首项，未测组合 = 修订表 + 800a27a）。**挂 jacky 裁定**（含拖拽反馈路径）。
> 3. **Card B / M3-A 路由提速包立卡（scoping 完成，未动代码）**：上游参考 a0e2b55
>    （三精确等价提速，diff 存 `w0/tmp_cardB_ref.diff`）。本仓锚点核查：
>    评分公式 routing.py:836-844 与上游逐项同构（_cand_lb 下界推导成立）✓；
>    sep 块 :811-816 同构 ✓；候选循环 **6 处**调用点（1026/1032/1040/1212/1608/1656）
>    需逐点"严格改进选优"效力分析（上游只挂 1 处）；**EvalCache 骨架缺失**需最小移植
>    （ck_id/length/pairsep/samples12/sib_key，生命周期 = 单次路由 pass）；
>    PAIR_SEP_MIN 本仓 10 ≠ 上游 12、lens_joint_reassign 本仓走 _pair_sep(:3439)
>    ≠ 上游内联 12px 块——**不得照抄，逐处重推导**。分片验收 = 每片独立：
>    pytest 全绿 + 全语料重交付**字节恒等** vs 本晨 corpus-100（before 参照现成）+
>    墙钟对比。规模：一个专注会话。
> **待办**：① i1–i4 v2 等 jacky 一句话 ② Card B 实现（上卡）③ sweep WARN 小修批 +
> golden 指纹门评估 ④ roadmap v4 草案（等 ①② 落定后出）。
> ---

> **会话切换点（2026-12-09 凌晨，夜间工程第二段 —— 表判修订实测回归 + 双回滚 + 零交叉准入落地 + 版本 1.0.0 独立化）**
> （接续 209c994；jacky 睡前授权"按建议打包"表判 i1–i4 + 版本独立制定）
> **表判修订实测回归与双回滚（本轮最重要的教训）**：按打包建议落地 §1.1 rail-first（互惠对
> 直平行优先）+ §3.3 弯曲下限 10%→6% 后，1.0.0 全语料重交付**回归 2 张**——burnout
> certified_b 1 → uncertified 3（透镜被改 rail 后新增交叉）、pe BEST 0 → certified_b 1。
> 隔离验证：只回滚 §1.1 不够（§3.3 仍 6% 时依旧回归）→ **两处全部回滚**后
> burnout/pe/ar 恢复验证通过（ar metrics 零差异、仅 version 字段）。
> **教训入库：表判是承重结构**（routing-exit veto 消费它）——修订表判 = veto 行为变化 =
> 重交付回归风险；conformance 分歧是披露的品味 overrides，不是引擎缺陷。
> i1/i2/i4 落地为披露 overrides + 规范注记（不改表判行为），i3 登记不执行照旧。
> 测试复原：edgestyle 29 + veto 14 + free 8 全过。
> **零交叉准入落地（800a27a，真修复）**：`_manual_gate_fallback` 增加 crossing_free 集——
> free 派生强制直线**不得穿越任何其他交付路线**（严格 seg_cross、metrics 同口径），
> 穿越即回退引擎自有形态。burnout 真几何验证（单元级，`w0/tools/verify_crossing_free_fallback.py`）：
> hours→backlog 正确回退（穿越其 rail 伙伴）、morale→quit / headcount→backlog / corner→errors
> 无碰撞照常直连——free 态不保直卡片至此完整（直线优先 + 零交叉准入 + 回退兜底）。
> **⏳→✅ 全语料 1.0.0 重交付验证（01:05 已跑完，晨间复核收官——见顶部切换点）**（一夜四杀，后台长任务无法完成——机器被
> 多核长跑任务 saturate）。程序一行即跑（跑批器自带 checkpoint 断点续跑 +
> 逐张验级 vs 收官记录，回归自动 FAIL）：
> `python -I w0/tools/redeliver_corpus_100.py`（全 30 张；输出
> `w0/dbg4/corpus-100/redelivery-results.json`）。
> 已知实证：free-fix 在 burnout/pe 上的回归 = 强制直线新增交叉（crossing-free
> 准入修的就是这个）——重交付预期：全 30 张恢复收官 grade/crossings（burnout
> certified_b 1、pe BEST 0、ar metrics 零差异已验）。若仍有回归 = 新发现，
> 逐张隔离。**30 张已定稿交付文件（各 card-* 目录）冻结无损，与重交付无关。**
> **版本 1.0.0 独立化（58f9157 + 23c112e）**：init/pyproject/CHANGELOG/四徽章全更；
> 独立编号不跟随上游（jacky 裁定）；1.0.0 = 30 图语料全交付（BEST 23 + certified_b 6 +
> uncertified 1——burnout 3 排布级地板带外交付、jacky 已接受；~~certified_b 7 零
> uncertified~~ 系错账已勘）；0.8.0 时代存档为独立纪元（证书带 0.8.0 者属旧纪元）。
> 已知行为变化（披露）：veto 采纳新裁定后，未来重放可能重服务更优锚位路线
> （ar 实测：净距 43.9 → 47.7，grade 不变 BEST）；**全语料 1.0.0 重交付已收官**（01:05 + 晨间复核，见顶部切换点）——
> 跑批器 `w0/tools/redeliver_corpus_100.py`（断点续跑 checkpoint 化）+ 包装循环
> `rebuild_and_redeliver_loop.py` 已就位，环境杀进程频繁（一夜三杀），建议低负载时段跑；
> conformance 收官基线 = `w0/dbg4/conformance-final-2026-12-09-revised.json`
> （match 612/624 = 98.1%，分歧 12 全披露）——注：该基线含表判修订态的测量，
> 回滚后重跑预期回到 ~577 + 少量，属预期（测量器纯读不动交付）。
> **待办/下一步**：① ✅ 全语料 1.0.0 重交付复验收官（见顶部切换点）
> ② 表判 i1–i4 勘误后基座上的重新裁定（全部维持登记现状 = 零风险默认）
> ③ 版本 1.0.0 已落地无需再议 ④ 表判 i1–i4 页已带实测勘误块。
> ---

> **会话切换点（2026-12-08 深夜，全语料收官后的夜间工程卡 —— free 态不保直修复 + 交互工具化 + 发布面解冻）**
> （jacky 睡前授权"按你推荐做，全权做主"——按重排提案第一梯队执行；以下全部已提交）
> 1. **free 态不保直修复**（70cb78d）：`_manual_edge_styles` 新语义——**free 无 waypoints →
>    强制 straight**（诚实 manual_fallback 照旧兜底）；free 有 waypoints 保持 waypoint 路径语义。
>    单测 9/9（含端到端 free→line 回放）+ manual 路径回归子集 **23 passed**（负载下 18:33）。
>    **验收：pa/et 原始 free 导出 + 修复引擎 = 自动复现人工修补的 v2 交付（路线逐字节一致）**——
>    pa adopt→potential line == jacky-v2、et renew→curtail line == jacky-v2。缺陷池该条关闭。
> 2. **交互工具化（workspace 侧不入库）**：`w0/tools/solve_grid_batch.py`
>    （批量 solve-grid + PNG + 总览 gallery 生成器，--workers 三路并行模式产品化）、
>    `w0/tools/fan_hint.py`（fan 对检出 + hm 判例修复建议；hm 检出 ✓、ar 零 fan ✓）。
> 3. **发布面解冻（c4159c6）**：README/README_zh-CN/AGENTS/SKILL 四处 grading 口径对齐正本
>    （v2-jladder+graded → best/certified_b/uncertified；冻结表述早于分级卡、与 auto 语料证书矛盾）+
>    CHANGELOG Unreleased 段（manual 管线 + 30 图语料收官 + free 修复）。
>    **版本号未动**（0.8.0 进每张 certificate.json，跳跃 = 破语料字节锚，需重祝福——留 jacky 拍板）。
>    docs-consistency 门 OK。
> 4. **表判 i1–i4 对照数据页**：`w0/decision-samples/table-verdict-i1-i4.html`
>    （四项各带事实/选项/建议；建议打包 B+A+B+C：修订 §1.3 轴弯弧优先、§3.3 下限 10%→6%、
>    折线判决登记不执行、互惠对条款修订——match 520→~561，不动交付字节。等 jacky 一句话）。
> **待办/下一步**：jacky 醒后：① 表判 i1–i4 四个裁定（数据页已备，可"按建议打包"）②
> 版本号跳跃与否（需语料重祝福）③ 后续战役方向（缺省无——全语料已收官）。
> ---

> **会话切换点（2026-12-08 终，换图 #30 supply-disruption 闭环 —— ⭐⭐ 全语料 30/30 收官）**
> jacky 判读定稿：**sd v1 接受**（grade BEST · 门 9/9 · 交叉 0 · **直线 23 全图零弧** ·
> 互连线 积压↔加班 双直线 21.2px · 净距 17.1 · CV 0.206 · 行对齐 0.947 · 5 环全闭合 ·
> **0 引擎接管** 23/23 所见即所得）。
> **⭐⭐ 全语料 30/30 收官：dense 8/8 + typical 12/12 + sparse 10/10。**
> 总账（2026-12-09 勘定，以各 card-* 收官证书为准）：**BEST 23 · certified_b 6 ·
> uncertified 1**——certified_b 6 = beer(1)/ed(1)/pe(1)/wef(0,fan 卡门)/pr(1)/fc(2)；
> uncertified 1 = burnout(3，排布级地板经三阶梯证实 + jacky 明示接受的带外交付)。
> ~~此前"certified_b 7 含 burnout、零 uncertified"为错账~~（burnout 收官证书实为
> uncertified 3；wef 为 certified_b 0 交叉——8/9 卡的是 fan 非交叉）。
> sd 棋盘 = `w0/dbg4/card-sd-solvegrid/jacky-export.json`，终版四件套 `w0/dbg4/card-sd-jacky-v1/`；
> 判读页在 `w0/decision-samples/`。
> sd 轨迹（语料最后一张，也是唯一起步低于 auto 的图）：solve-grid 6x4 起步 certified_b
>（1 交叉带内，auto 反超）→ jacky 全重排 19/19 卡移位（海运链上提 · 港口积压居中 · 牛鞭环
> 底带横排直连）→ **v1 BEST 0 交叉全零弧翻盘**（0 交叉打平 auto + 全直线零弧反超其 3 弯）。
> **本日收官冲刺（12-08 深夜段）**：#21 ar 直通（双 BEST 打平首例）→ **#22–#29 八张一次性
> 批量出图**（三路并行 ~80 分钟：6 反超 · 2 打平 · 全 BEST 全零弧）→ #30 sd 重排翻盘收官。
> sparse 域 10/10：**全部 BEST 全零弧**（起步 9 张 + sd 重排 1 张）。
> 全程判例沉淀见本档各切换点（fan 对消法 / free 态不保直 ×2 / fan 从下数行口径 /
> grid+nodes 并存 / positions-delivered 解法 / 双 BEST 打平 / 排布级不可免三阶梯 ×3
> （burnout/pr/fc））。表判拍板 i1–i4 与引擎缺陷池（free 态不保直等）照旧挂起，由 jacky 定后续。
> ---

> **会话切换点（2026-12-08 续 VI，换图 #21 antibiotic-resistance 闭环 —— sparse 域开跑 + 双 BEST 打平首例）**
> jacky 判读定稿：**ar 起步图直接通过**（grade BEST · 门 9/9 · 交叉 0 · 直线 15 全零弧 ·
> 净距 43.9 · CV 0.148 · 行对齐 1.0 · 4 环全闭合 · 0 引擎接管 15/15 所见即所得 · 成本 5.6）。
> 语料进度 **21/30，余 9**（sparse 1/10）。
> 终版四件套 = `w0/dbg4/card-ar-solvegrid/`（起步即终版，无手调轮）；判读页 + 图在 `w0/decision-samples/`。
> **判例：双 BEST 打平首例** —— auto 基线也是 BEST（12/12 · 0 交叉 · 直 10 + 弧 5），
> sparse 域 auto 面强悍（原 10/10 认证）的首次正面遭遇；起步胜点全直线零弧，
> auto 胜点报告级合规多 3 项——**sparse 域"直通 vs auto"同级同带将常态**，逐图裁量照旧。
> sparse 战绩：1/10（antibiotic-resistance BEST）。
> **待办/下一步**：换图 #22 继续交互（sparse 余 9：customer-service-erosion /
> forest-fire-suppression / microfinance / river-pollution-governance / rural-migration /
> supply-disruption / tech-debt / tourism-overcrowding / workforce-dilution）；
> 表判 i1–i4 照旧挂起。
> ---

> **会话切换点（2026-12-08 续 V，换图 #20 housing-market 闭环 —— ⭐ typical 域 12/12 收官）**
> jacky 判读定稿：**hm v1 接受**（grade BEST · 门 9/9 · 直连交叉 0 · fan 0 · visual 0 ·
> 直线 18 + 弧 2 · 互连线 开发商利润↔地价 双直线 9.0px · 净距 32.5 · CV 0.074 · 行对齐 0.923 ·
> 7 环全闭合 · **0 引擎接管** 20/20 所见即所得）。语料进度 **20/30，余 10 全 sparse**。
> **⭐ typical 域 12/12 收官**：credit / epi / hc / ug / edu / pa / pr / se / tid / et / fc / hm——
> **BEST 10**（credit/epi/hc/ug/edu/pa/se/tid/et/hm）+ **certified_b 带内 2**
> （pr 1 交叉不可免证实 · fc 2 交叉不可免证实）。
> 棋盘 = `w0/dbg4/card-hm-solvegrid/jacky-export.json`，终版四件套 `w0/dbg4/card-hm-jacky-v1/`；
> 判读页 v0–v1 在 `w0/decision-samples/`。
> 轨迹：solve-grid 6x4 起步 certified_b（0 直连交叉 + 1 fan：预期→投机 × 调控→投机 入口相交
> @ [495,425]）→ jacky 四笔外科手调：涨价预期 右移 153px 入第三行（fan 根源直解）+
> 房价→预期 / 预期→投机 两条配弧绕 调控力度 成对展开 + 互连线 透镜改直 → v1 BEST
>（fan 消 · CV 0.145→0.074 · 互连线 4.5px→9.0px 双直线）。
> **判例：fan 对消法 = 入口交叉的两线之一换行/换列**（本轮：预期 右移后两线不再同走廊；
> 配弧是位置变化的自然伴随，成对展开无碰撞）。历史渊源：本图 = 11-26 M2-A.2 签核卡
> "1/23 几何漂移被 jacky 接受"的那张（expect→spec 弧形先例），本轮以全直线+双弧收官呼应。
> typical 战绩：零输入直通 4/4（epi/hc/ug/edu）· 带内直通 1（pr）· 带内起步手调翻 BEST 4
>（pa/se/et/hm）· 全域无 uncertified。
> **待办/下一步**：换图 #21 继续交互（**sparse 域 10 张开跑**：antibiotic-resistance /
> customer-service-erosion / forest-fire-suppression / microfinance / river-pollution-governance /
> rural-migration / supply-disruption / tech-debt / tourism-overcrowding / workforce-dilution）；
> 表判拍板 i1–i4 照旧挂起。
> ---

> **会话切换点（2026-12-08 续 IV，换图 #19 fisheries-coop 闭环 —— typical 密度之王带内收官 + 全图零弧交付）**
> jacky 判读定稿：**fc v2 接受**（grade certified_b · 门 8/9 · 交叉 2 带内 · **直线 25 全图零弧** ·
> 互连线三组全直：鱼类资源↔捕捞量 23.4px · 渔业共管↔渔民互信 21.2px · 鱼类资源↔资源再生 9.0px ·
> 净距 35.3 · CV 0.162 · 行对齐 1.0 · 8 环全闭合 · **0 引擎接管** 25/25 所见即所得）。
> 语料进度 **19/30，余 11**（**typical 11/12，仅余 housing-market**；sparse 余 10）。
> 棋盘 = `w0/dbg4/card-fc-solvegrid/jacky-export.json`（v1 纯线型手调 + v2 regen→stock free→straight），
> 终版四件套 `w0/dbg4/card-fc-jacky-v2/`；判读页 v0–v2 在 `w0/decision-samples/`。
> 轨迹：solve-grid 6x4 起步 certified_b 带内（2 交叉 · 三组互连线透镜 6 弧 · 成本 62.3）→
> jacky 纯线型手调（**0 卡移动**：三组透镜全改直 + coop→effort 设 free）→ v1（交叉 2 不变——
> 引擎对 coop→effort free 重排同走廊，**位置不动消不掉实证**）→ v2 regen→stock free→straight（全图零弧）。
> **对照 auto 基线**（uncertified · 10/12 · 3 交叉 · vg 3 + 折线 2 + wrap 1）：grade 高一级、
> 交叉 2<3、vg/折线/wrap 全清。本图 typical 域密度最高（E/N=1.56 贴 dense 边界）。
> typical 战绩：**11/12 闭环**（gw/epi/hc/ug 零输入直通 · edu BEST 起步+口味轮 · pa/pr 带内
> （pr 后证不可免）· se/tid/et 详见各节 · fc 带内收尾），仅余 housing-market。
> （tier 归属勘定：credit = dense E/N=1.67 非典型域；gw = typical E/N=1.38——本节此前
> 将 credit 误计 typical、漏计 gw，特此勘正。）
> **fc v2 补充（同日，jacky 裁定"那个交叉不可避免"——三阶梯数据证实）**：
> 两对交叉（捕捞量→鱼价 × 共管→努力、捕捞量→利润 × 共管→努力）——
> 直连重锚阶梯两对全部 240×240 = 57,600 组合 0 clean + 弧候选三条边
> （coop→effort / catch→profit / catch→price）各 6,656 全扫 0 clean
> （其余边冻结、硬门全开，burnout/pr 三阶梯判例同款）。
> **共管→捕捞努力 斜线与 捕捞量 双出线走廊的交叉为排布级不可免**，v2 即地板交付。
> **待办/下一步**：换图 #20 继续交互（**typical 收官只差 housing-market 一张**；sparse 余 10）；
> 表判拍板 i1–i4 照旧挂起。
> ---

> **会话切换点（2026-12-08 续 III，换图 #18 energy-transition 闭环 —— auto 反超轮重排翻盘 + free 态不保直再记档）**
> jacky 判读定稿：**et v2 接受**（grade BEST · 门 9/9 · 交叉 0 · 直线 23 + 弧 1 ·
> 净距 20.5 · CV 0.196 · 行对齐 0.941 · 8 环全闭合 · **0 引擎接管** 24/24 所见即所得）。
> 语料进度 **18/30，余 12**（typical 余 2、sparse 余 10）。
> 棋盘 = `w0/dbg4/card-et-solvegrid/jacky-export.json`（v1 重排 + 可再生→弃风 free→straight 修正），
> 终版四件套 `w0/dbg4/card-et-jacky-v2/`；判读页 v0–v2 + 弧区特写在 `w0/decision-samples/`。
> 轨迹：solve-grid 6x4 起步 certified_b 带内（2 交叉 · 直线 24 全零弧 · CV 0.0 完美匀排 · 成本 54.0）→
> **auto 反超轮**（auto 基线 0 交叉——全场唯一 auto 交叉数反超的 typical 图）→ jacky 全重排
> （17/17 卡移位：左传统链 / 右转型链 / 游说环独立左带 + 学习曲线环双曲线手线）→ v1 BEST 0 交叉 →
> 右弧不符修正（可再生→弃风 free→straight，ne→sw 角对角兑现）→ v2 定稿。
> **判例：free 态不保直（第二次实证，pa+et 同族）** —— 引擎对 free 态重排自选线型：
> pa 弓向压伙伴、et 外弯弧与手画不符；候选修法 = free 态直弦门全净时直线优先。
> 显式 straight 交付为现行绕过方案。左弧判例：学习曲线环 新能源收益→可再生装机 在
> 可再生成本/累计经验 占走 x=612 走廊时，弧是唯一无碰撞形态（编辑器弧 + 引擎弓点过门微调）。
> typical 战绩：零输入直通 4/4（epi/hc/ug/edu）+ 带内起步重排 BEST 3 例（pa/se/et）。
> **待办/下一步**：换图 #19 继续交互（typical 余 2：fisheries-coop / housing-market；
> sparse 余 10）；表判拍板 i1–i4 照旧挂起。
> ---

> **会话切换点（2026-12-08 续 II，换图 #17 traffic-induced-demand 闭环 —— typical 零输入直通 6/6）**
> jacky 判读定稿：**tid 起步图直接通过**（grade BEST · 门 9/9 · 交叉 0 · 直线 18 全零弧 ·
> 净距 38.2 · CV 0.114 · 行对齐 0.917（停车带列外卡，报告项 ≥0.60 ✓）· 7 环全闭合 ·
> 0 引擎接管 18/18 所见即所得 · 成本 9.4）。语料进度 **17/30，余 13**（typical 余 3、sparse 余 10）。
> 终版四件套 = `w0/dbg4/card-tid-solvegrid/`（起步即终版，无手调轮）；判读页 + 图在 `w0/decision-samples/`。
> **判例：typical 零输入直通 6/6**（epi/hc/ug/edu/se/tid）；对照 auto 基线
> （certified_b · 10/12 · 1 交叉 · 弧 5 + 折线 1）全优。域战绩：typical 7/8
>（零输入直通 6 + pa 带内起步重排 BEST），仅余 energy-transition / fisheries-coop / housing-market。
> **待办/下一步**：换图 #18 继续交互（typical 余 3：energy-transition / fisheries-coop /
> housing-market；sparse 余 10）；表判拍板 i1–i4 照旧挂起。
> ---

> **会话切换点（2026-12-08 续，换图 #16 startup-engine 闭环 —— 三轮迭代全零弧收官 + 落位指令口径微记）**
> jacky 判读定稿：**se v3 接受**（grade BEST · 门 9/9 · 交叉 0 · **直线 19 全零弧 · 斜线仅 5** ·
> 净距 64.0 · CV 0.125 · 行对齐 1.0 · 6 环全闭合 · **0 引擎接管** 19/19 所见即所得）。
> 语料进度 **16/30**（typical 余 5、sparse 余 10）。
> 棋盘 = `w0/dbg4/card-se-solvegrid/jacky-export-v2.json`，终版四件套 `w0/dbg4/card-se-jacky-v3/`；
> 判读页 v0–v3 + v1/v2 对比页在 `w0/decision-samples/`。
> 轨迹：solve-grid 6x4 起步即 BEST（直线 19 · 斜 7 · 成本 16.0）→ jacky 三条落位指令
> （融资第二行 / 产品第三行 / 画布扩大——**从下往上数**口径澄清）→ v1 融资↔资金跑道换位
> + 烧钱上提（配套修 15.4° 锚角破门）→ v2 产品完善度落第三行-从下数（3 弧绕行）→
> **v3 全重排一版到位**：R2 链拉平（收入→估值→融资→资金跑道 三连横读 + 用户流失→产品完善度→
> 团队扩张 顶行横链 + 右缘竖读 + 烧钱沉底）——直线 19 全零弧 · 斜 5 · 净距 64，落位意图与
> 减曲折同时兑现。
> **判例/口径微记**：① "第 N 行" = **从下往上数**（本轮澄清，今后默认口径）；
> ② manual JSON 纯 grid 形态被拒（nodes 必在场，grid 是增强）；nodes 从 grid×pitch
> 重建（x=origin+col·px）可避开规整器半列漂移（v1 曾以自由坐标撞 runway↔hire 4px 卡距）；
> ③ 交付画布均匀重基（+48,+24 类）使 arc_search 的 manual 坐标断言失败——解法 =
> 从 layout.json 生成 positions-delivered.json（pr 轮样例同款）。
> typical 战绩更新：零输入直通 4/4（epi/hc/ug/edu）+ 带内起步重排 BEST 2 例（pa/se）；
> se v3 = 落位指令型重排的全零弧收官样例。
> **待办/下一步**：换图 #17 继续交互（typical 余 4：energy-transition / fisheries-coop /
> housing-market / traffic-induced-demand；sparse 余 10）；表判拍板 i1–i4 照旧挂起。
> ---

> **会话切换点（2026-12-08，换图 #15 project-rework 闭环 —— typical 零调整直通 + 不可免交叉证实；语料过半）**
> jacky 判读定稿：**pr 起步图直接通过**（"完成度很高，唯一交叉不可避免"——数据证实）。
> grade certified_b · 门 8/9 · 交叉 1 带内（疲劳→差错率 × 进度压力→新增人手 @ [392,320]）·
> **不可免三阶梯全 0 clean**：直连重锚 240×240 = 57,600 组合 + 弧候选双边各 6,656
> （straight_reanchor_scan + arc_search，其余边冻结、硬门全开）· 14 检查 fail=0 ·
> 净距 43.9 · CV 0.302 · 行对齐 1.0 · **直线 18 全零弧** · 6 环全闭合 · 0 引擎接管 · 成本 22.9。
> 语料进度 **15/30 过半**（typical 余 5、sparse 余 10）。
> 终版四件套 = `w0/dbg4/card-pr-solvegrid/`（起步即终版，无手调轮）；判读页 + 图在 `w0/decision-samples/`。
> **判例：直通带内终态第二例（hc 直通判例 + beer/ed 带内接受判例合并适用）** —— 中轴长横 ×
> 斜下行，全空间无单边重组解；对照 auto 基线（certified_b · 10/12 · 1 交叉 · 弧 4 + vg 1 + 折线 1）
> 同带同级但线型全直（四种线型退化清零）。
> 工具口径小记：solve-grid 交付画布均匀重基（如 +48,+24）会使 arc_search 的 manual 坐标断言失败；
> 解法 = 从 layout.json 生成 positions-delivered.json 喂扫描（样例留 card-pr-solvegrid/）。
> **待办/下一步**：换图 #16 继续交互（typical 余 4：energy-transition / fisheries-coop /
> housing-market / startup-engine / traffic-induced-demand；sparse 余 10）；表判拍板 i1–i4 照旧挂起。
> ---

> **会话切换点（2026-12-08，换图 #15 project-rework 闭环 —— typical 零调整直通 + 不可免交叉证实；语料过半）**

> **会话切换点（2026-12-07 续 II，换图 #14 product-adoption 闭环 —— 带内起步重排冲 BEST）**
> jacky 判读定稿：**pa v2 接受**（grade BEST · 门 9/9 · 交叉 0 · 直线 17 + 弧 2 ·
> 互连线 采纳↔潜在 双直线 9.0px · 净距 16.2 · CV 0.53 · 行对齐 0.769 · 7 环全闭合 ·
> **0 引擎接管**，19/19 边所见即所得）。语料进度 **14/30，余 16**（typical 余 6、sparse 余 10）。
> 棋盘 = `w0/dbg4/card-pa-solvegrid/jacky-export.json`（v1 重排 + 采纳→潜在 free→straight 修正），
> 终版四件套 `w0/dbg4/card-pa-jacky-v2/`；判读页 v0–v2 + 图在 `w0/decision-samples/`。
> 轨迹：solve-grid 6x4 起步 certified_b 带内（1+1 fan · 14 检查 fail=0 · 成本 41.6）→
> jacky 全重排（收入/研发拉顶带、质量/口碑沉底带、采纳核心右移中柱竖读 + 互连线改直
> + 现有→收入 手弧）一击消交叉 → BEST。
> **判例：free 态互连线错向弓（缺陷池候选改进，未动引擎）** —— 引擎对 free 态重排偏弧形，
> 即使直弦门全净仍自选弧且弓向朝伙伴侧吃分离（9→4.9px）；与 beer"透镜弧不对称"同族。
> 本次以显式 straight 交付绕过。诚实代价记档（ed 不规则判例同型）：CV 0.197→0.53、
> 行对齐 1.0→0.769、净距 18.4→16.2 贴门。
> typical 战绩更新：零输入直通 4/4（epi/hc/ug/edu）+ 带内起步一轮重排 BEST 1 例（pa）。
> **待办/下一步**：换图 #15 继续交互（typical 余 6：energy-transition / fisheries-coop /
> housing-market / project-rework / startup-engine / traffic-induced-demand；sparse 余 10）；
> 表判拍板 i1–i4 照旧挂起。
> ---

> **会话切换点（2026-12-07 续，换图 #13 education-quality 闭环 —— typical 零输入 4/4）**
> jacky 判读定稿：**edu v1 接受**（grade BEST · 门 9/9 · 交叉 0 · **直线 18 全图零弧** ·
> 互连线 成绩↔补习 双直线 9.0px（beer 口味判例同数值）· 净距 88.0 · CV 0.16 · 行对齐 1.0 ·
> 6 环全闭合 · **0 引擎接管**，18/18 边所见即所得）。语料进度 **13/30，余 17**（typical 余 7、sparse 余 10）。
> 棋盘 = `w0/dbg4/card-edu-solvegrid/jacky-export.json`，终版四件套 `w0/dbg4/card-edu-jacky-v1/`；
> 判读页 v0–v1 + 图在 `w0/decision-samples/`。
> 轨迹：solve-grid 6x4 起步即 BEST（0 交叉 · 14 检查 fail=0 · 成本 5.9 · 净距 88）→
> jacky 唯一口味修正 = 互连线 透镜双弧 → 双直线（beer 判例同型），回放零接管原样交付。
> **typical 域零输入战绩 4/4**（epi/hc/ug/edu）；对照 auto 基线（certified_b · 11/12 · 1 交叉 ·
> 弧 6 · 净距 16.7）五项全优——solver 6x4 起步即高一整级。
> **待办/下一步**：换图 #14 继续交互（typical 余 7 / sparse 余 10）；表判拍板 i1–i4 照旧挂起。
> ---

> **会话切换点（2026-12-07，换图 #12 burnout-quality 闭环 —— dense 域收官 8/8 + 排布级不可免交叉首例）**
> jacky 判读定稿：**burnout v3 接受**（uncertified · 门 8/9 · 交叉 3 —— **排布级地板，数据证实**：
> 直连重锚阶梯三对全部 240×240 = 57,600 组合 0 clean + 弧候选阶梯六条涉事边各 6,656 候选 0 clean
> （straight_reanchor_scan + arc_search，其余边冻结、硬门全开，pe 三阶梯判例同款）·
> 净距 16.5 · 压卡 0 · CV 0.198 · 行对齐 0.859 · 直线 27 + 弧 3 · 互连线 积压↔工时 13.5px ·
> 20 环全闭合 · 30/30 端点全槽位钉选）。语料进度 **12/30，余 18**（**dense 8/8 收官**；typical 余 8、sparse 余 10）。
> 棋盘 = `w0/dbg4/card-burnout-solvegrid/jacky-export-v2.json`（v1 交付态 + 离职/客户满意 对齐微调
> + 积压↔工时、工时→疲劳 两条手弧），终版四件套 `w0/dbg4/card-burnout-jacky-v3/`；
> 判读页 v1–v3 + 选项对比页 + 红圈标注图在 `w0/decision-samples/`。
> 轮次轨迹：solve-grid 8x4 起步（成本 256.6，uncertified 5 交叉）→ jacky 全重排 v1
> （5→3，18/18 卡移位）→ 对齐轮 v3（交叉 3 不变；对齐兑现：质量→客户满意 0.0°、
> 客户→新业务 0.2°、离职→人手 0.7°——R1/R3 对移动卡精准垂直交付）。
> **判例：排布级不可免交叉经明示通过为终态（带外交付首例）** —— 三对在锚位/线型全空间
> 无单边重组解（数据如上），jacky 裁定"最少 3"证实后定稿。引擎 grade 诚实 uncertified 不动；
> 骨架下界 2（诊断口径）说明**他排布**或可达 ≤2、未证——回炉通道保持开放。
> **口径差记档（v2 spec-minus 实验，否决）**：保线型剥锚 → 语言重推导：交叉 3 守住但
> 净距门破（fatigue→prod vs training 9.3px < 16）+ 引擎接管 1→6 + >20° 端点 18→17（几乎无效）
> —— **剥锚重推导不是无害优化**，样式边语言 exempt 口径照旧，冻结交付勿轻剥。
> **垂直化诊断记档**：60 端点实测 18–19 个入射偏差 >20°；根因三条 = ①样式边语言完全 exempt
> ②±1±1 斜邻居 R2 角对角约定（gw v12 判例）③R1 同列容差 = 亚像素 <0.5px
> （anchorlang.derive_edge_anchors）。对齐轮实证：对齐卡的边经 R1/R3 达 0.0–0.7°；
> 斜邻居三角（离职/招聘/人手）斜角为约定形态，招聘列对齐被 离职→人手 竖线穿列压卡否证。
> **待办/下一步**：
> 1. 换图 #13 继续交互（余 18 = typical 8 + sparse 10；**dense 8/8 全闭环收官**）
> 2. 表判拍板项 1–4 照旧挂起（`w0/decision-samples/i1–i4`），未动
> 3. 引擎缺陷池不变（兜底弧原始端点、fallback 克隆抹 ua_ends + meta 无记录、
>    collapse-to-straight 残留弓道点、预览不跑门回退）；本轮新增候选改进：
>    spec-minus-anchors 一次性重推导的净距风险（v2 实证，候选改进非缺陷）
> ---

> **会话切换点（2026-12-06 凌晨，换图 #11 water-energy-food 闭环 —— 拓扑地板 0 达成 + 弧线接受裁定）**
> jacky 判读定稿：**wef v1 接受**（certified_b · 门 8/9 · **几何交叉 0**——CP-SAT 上界 0 在交付上达成，
> 全语料最大 dense（n=20 m=33）的"生成器缺口"由手排填平，wm/cp 先例后第三例 · visual 1 fan
> （化肥→产量 × 土壤→产量 产量卡前互叉，band ≤2 带内合法）· 压卡 0 · 边框净距 16.6 ·
> 卡距 30.0 · CV 0.365 · 行对齐 0.9 · 直线 29 + 弧 4 · 24 环全闭合 · 33/33 端点全槽位钉选）。
> 语料进度 **11/30，余 19**。棋盘 = `w0/dbg4/card-wef-solvegrid/jacky-export.json`，
> 终版四件套 `w0/dbg4/card-wef-jacky-v1/`；判读页 v1–v2 在 `w0/decision-samples/`。
> 起步 = solve-grid 8x4（成本 254.5，uncertified 10 交叉）→ jacky 一轮手排直接 0。
> **判例：弧线接受裁定（jacky，#11）**——"弧线可以让线离方框距离远点"：复杂图（无明显规律、
> 只能尽量 H/V 排列，行对齐 0.9 / CV 0.365 即上限）中，引擎绕障弧是合理形态，不必强直。
> pe 轮"不要任何弯曲"是逐边逐图裁量，不是全局口径（直通判例同型的"默认姿态非强制工序"）。
> **口径差记档（所见即所得的已知缝隙）**：编辑器预览不跑引擎硬门回退——jacky 指定的弦
> （irrig→crop 15.9px / coolwater→water 12.4px 净距不足、water→hydro 压自家盒）在预览中
> 呈直线，CLI 回放撞门后由引擎候选池接管改道（两根弧 + 一根引擎直线）；fooddem→fert 为
> 引擎自选弧；water→irrig 为 jacky 的 free 曲线（w-g2→e-g1）照实回放成弧。锚位层
> 所见即所得成立（a435260），**线型层预览≠交付**是已知缝——预览器加门回退模拟为候选改进。
> 引擎接管四处 jacky 均接受，定稿含弧。
> **待办/下一步**：
> 1. 换图 #12 继续交互（余 19）——dense 仅余 burnout-quality（n=18 m=30，骨架区间 [2,6]
>    未定，auto 交付 vis 7）；typical 余 8、sparse 余 10
> 2. 表判拍板项 1–4 照旧挂起（`w0/decision-samples/i1–i4`），未动
> 3. 引擎缺陷池不变：兜底弧原始端点、fallback 克隆抹 ua_ends + meta 无记录、
>    collapse-to-straight 残留弓道点、预览不跑门回退（本轮新增，候选改进非缺陷）
> ---

> **会话切换点（2026-12-05 深夜，换图 #10 platform-ecosystem 闭环 —— 不可免交叉三阶梯判例 + 全直线交付判例）**
> jacky 判读定稿：**pe v4 接受**（certified_b · 门 8/9 · 交叉 1 带内 · 26 条全直线 0 弯曲 ·
> 压卡 0 · 边框净距 21.5 · CV 0.349 · s=1.127）。语料进度 **10/30，余 20**。棋盘 =
> `w0/dbg4/card-pe-solvegrid/jacky-export.json`（26/26 边全槽位钉选），终版四件套
> `w0/dbg4/card-pe-jacky-v4/`；判读页 v1–v3 在 `w0/decision-samples/`。
> **判例：不可免交叉 = 三阶梯 + 拓扑地板双向钉死** —— 剩余交叉 price→sellerprofit ×
> sellers→ads（NE→SW 长对角 × 中柱垂直，广告竞价卡占走廊）：① price→sellerprofit 作弧
> 6656 候选 0 clean；② sellers→ads 作弧 6656 候选 0 clean；③ **双边直连重锚阶梯**
> （新工具 `w0/tools/straight_reanchor_scan.py`，240×240 锚对、其余边冻结、顶门全开）
> 0 clean。拓扑口径一致：骨架下界 1 · 上界 1（构造性精确解）—— 1 交叉贴地板。
> CV 0.062→0.352 = 消三处起步交叉的诚实代价（ed lwbs 判例同型）。
> **判例：弯道改直的标准工序**（jacky "这要改成直的斜线"）—— free/弓道线改直
> 不是改样式就完：直连弦过硬门复查（1px 压盒 + 6px 附着豁免 + 16px 净距 + 20° 入射），
> 本图 nw→s-g1 直弦离 gmv 15.3 差 0.7px，**全部 225 锚对引擎原判据无一存活**
> （西出压自家盒/北出净距不足）→ **位置不动直连无解；最小解锁 = 涉事卡 2px 微移**
> （gmv 774→776，直弦净距 17.0 ✓）。副作用已裁：gmv→platrev 指定锚（se→nw）被引擎
> 接管（2px 撞门 11.7px，引擎路线仍纯直线、构图自然，jacky 接受）；最小卡距 28→20。
> **引擎缺陷记档（待裁，不在交互提交）**：① `_manual_gate_fallback` 回退用
> `_clone_route(_manual_base[i])` 整条克隆，把 T1 的 `ua_ends` 一并抹掉，且回退原因
> 只在 CLI 打印、meta 无 `manual_fallback` 记录（本轮 v2/v3/v4/F 六次回放对照实证）；
> ② 指定锚 + 无样式路径的 "collapse to straight" 只改 kind 不删中间弓道点
> （`pts[1:-1]` 残留，渲染仍弯——variant A 实证）。修法牵动 auto 语料字节契约，
> 与 ed 兜底弧缺陷同池，需专项语料回归，未排期。
> **本轮增量**：诊断期六次回放（A/B/D/F/v2/v3）+ 引擎判据直连扫描器
> `straight_reanchor_scan.py` 入 w0/tools（workspace 侧不入库）。
> **待办/下一步**：
> 1. 换图 #11 继续交互（余 20）——标准动作链照旧；dense 余三：water-energy-food /
>    burnout-quality / platform… 已闭环 pe，余 wef（上界 0 · 交付差 11 最大缺口）、
>    burnout（区间 [2,6] 未定）；sparse 余 10、typical 余 8
> 2. 表判拍板项 1–4 照旧挂起（`w0/decision-samples/i1–i4`），未动
> 3. 上述两处引擎缺陷 + 透镜弧对称化，同池挂起
> ---

> **本轮复盘（2026-12-05 交互日，7 图闭环 2/30→9/30 —— 供新对话开局速读）**
> **协议（现行）**：标准动作链 = solve-grid/编辑器起步 → 如实呈报（uncertified 照报）→
> jacky 三选一：**直通**（无特殊形态时合法，hc/ug 判例）/ **手调后回放定稿**（viewer 全槽位
> 导出 → `--anchor-language on`）/ **接受带内缺陷**（beer/ed 各留 1 交叉，带内是合法终态）。
> 手选是默认姿态不是强制工序，逐图裁量。所见即所得依赖全槽位导出（a435260）：凡是用户
> "看着已定"的交互状态必须进导出数据，否则下游重推导会替换用户的决定。
> **已修缺陷（勿重犯）**：①活态未钉端原始边界点漂移 + 导出丢槽位（beer）→ 端点量化 +
> 全槽位导出；②箭头被卡片盖（渲染层卡片后画 + 锚内缩 3px）→ 中点口径构造性消除；
> ③第一版遮挡修复公式 max 应 min，浅斜线箭头被推到线中央反向 —— 渲染层改动**必须过
> 眼睛**（证书拦不住视觉错），且先跑基线对照定性"是否新引入"再修。
> **拓扑判例**：四卡 X 交叉几何必然（ed），弧修复阶梯 k≤1.0 扫不到的让位不存在，超出
> 阶梯的大弓**手拉到位**（wm：起跳面决定出切是否擦自家框，n 面俯冲压卡、e 面干净）；
> 半位换交叉可赢但要有五案对照数据（ed lwbs，正交位全劣化）；互连线直平行 vs 透镜弧
> 是口味（beer，两组互连线 4px 门 + 分离 31/24px 实测）。
> **域战绩**：typical 零输入 3/3 BEST（epi/hc/ug，12–15 节点 6x4）；dense 起步 1/4 best
> （16–18 节点 8x4，beer certified_b 带 2 交叉、ed uncertified）—— **注意力按域分配：
> dense 起步预期要手选，typical 预期直通**。
> **挂起（新对话优先级参考）**：兜底弧原始端点缺陷（ed 起步 uncertified 根因，修法牵动
> auto 语料字节契约，需专项回归）；probe_interactive 6 处既有失败（export 断言未跟全槽位
> 口径 + vg 逐帧对照 ×4 + arc 跟随，基线复现已定性）；表判拍板 i1–i4；旧合成图图例反转。
> **下一步**：换图 #12（余 19）。
> ---

> **会话切换点（2026-12-05 夜 V，换图 #9 urban-growth 闭环 —— 本轮人机交互收官）**
> jacky 判读定稿：**ug v1 接受**（grade BEST · 门 9/9 全过 · 0 交叉 · 净距 28.0 ·
> 18 全直线 0 弧）。语料进度 **9/30，余 21**。棋盘 = `w0/dbg4/card-ug-solvegrid/jacky-export.json`，
> 终版四件套 `w0/dbg4/card-ug-jacky-v1/`；判读页 `w0/decision-samples/card-ug-judgment-page-v2.html`。
> 读向判例：左列增长链竖读（土地→建设→存量）+ 人口底枢纽四向扇出 + 就业/企业右列。
> **本轮（12-05）交互收官盘点**：单日闭环 **7 张**（#3 beer certified_b / #4 epi BEST /
> #5 hc BEST 零手选直通 / #6 ed certified_b / #7 wm BEST / #8 cp BEST / #9 ug BEST）；
> 语料 2/30 → 9/30。引擎卡五笔：a435260（viewer 未钉端量化 + 全槽位导出）、6845d39
> （箭头中点口径全局）、3b24c57（手动画布居中通道）+ 交接 docs 四笔。新口径/判例清单：
> ①箭头全线中点（含图例，arrow/arrow_dir 数据字段）②手动交付画布双轴居中 ③不规则换
> 交叉按数据裁（ed lwbs）④零手选直通判例（hc）⑤弧起跳面决定出切是否擦自家框（wm 大弧）。
> **挂起（未动）**：表判拍板 i1–i4；兜底弧原始端点缺陷（需专项语料回归定修法）；
> probe_interactive 6 处既有失败（export 断言跟全槽位口径 + vg 逐帧对照 ×4 + arc 跟随）；
> 旧合成图图例反转（add_legend.py 两行）。
> **下一步**：换图 #10 继续交互（余 21）；typical 域零输入战绩 3/3、dense 域 1/4 起步
> 即 best，可按域预算注意力。
> ---

> **会话切换点（2026-12-05 夜 IV，换图 #7 world-mini 闭环 —— 箭头中点口径全局落地）**
> jacky 判读定稿：**wm v4 接受**（grade BEST · 门 9/9 全过 · 0 交叉 · 净距 17.4 ·
> 25 直线 + 2 弧 · 0 折线）。语料进度 7/30，余 23。棋盘 =
> `w0/dbg4/card-wm-solvegrid/jacky-export-v4.json`（54/56 端点全钉，2 端引擎净锚换线），
> 终版四件套 `w0/dbg4/card-wm-jacky-v6/`；判读页 v1–v4 在 `w0/decision-samples/`。
> **箭头中点口径（jacky 裁定，全局新规范）**：所有箭头放**线的中点**（弧长中点 + 所在段方向），
> 无一带终点，图例样例同步；中点天然远离卡片，"箭头被方框边沿挡住"（渲染层卡片后画盖住
> 内缩锚上的箭尖）连根消失。三方同算法：render._edge_svg（读 layout 新字段 arrow/arrow_dir）、
> viewer updateEdge（实时重绘）、routing.poly_mid_and_dir（唯一实现）。旧文件无 arrow_dir
> 回退终点箭头。dx/dy 画布平移只移 arrow 不动 arrow_dir（方向平移不变）。
> 过程缺陷记档：第一版修复用边界退出距离把箭尖撤到框沿，公式 max 应为 min，浅斜线被推到
> 线中央且反向（"有的放中点，有的放终点"+"不知道是什么"的来历）—— 中点口径替代后撤净。
> **交互增量**：jacky 全重排消 2 交叉 → 手弯 pop→output 大弧（起跳 n 面压自家框被拒 →
> 起跳换 e 面 + ctrl[1175,300] 沿右边距扫下，最小卡距 36.3px，原样采纳无接管，grade
> certified_b→BEST）→ 四条微小互连弧改直线（分离 31.2/23.9px）+ 八处锚位纠正
> （output→agri 新锚组合差 1px 到门，引擎净锚直线交付）。改弧手法判例：起跳面决定出切
> 是否擦自家框，长弓超出弧修复阶梯 k≤1.0 时引擎自扫不到，需手拉中点手柄到位。
> **探针欠账记档**：probe_interactive 6 处失败（export 断言未跟全槽位口径 + vg 折线逐帧
> 对照 ×4 + arc 贝塞尔跟随 ×1）在基线 HEAD 原样复现，非本会话引入；随下次引擎卡清理。
> **待办/下一步**：
> 1. 换图 #8 继续交互（余 23）
> 2. 表判拍板项 1–4 照旧挂起（`w0/decision-samples/i1–i4`），未动
> ---

> **会话切换点（2026-12-05 夜 III，换图 #6 emergency-dept 闭环 —— 不规则换交叉的实证 + 兜底弧缺陷记档）**
> jacky 判读定稿：**ed v1 接受**（certified_b · 门 8/9 · 交叉 1 带内接受（board→load ×
> triage→error，查错带）· 净距 18.4 · s=1.185）。语料进度 6/30，余 24。棋盘 =
> `w0/dbg4/card-ed-solvegrid/jacky-export.json`（56/56 全钉），终版四件套
> `w0/dbg4/card-ed-jacky-v1/`；判读页 `w0/decision-samples/card-ed-judgment-page-v2.html`。
> **判例：不规则换交叉，数据支持** —— jacky 把 lwbs（未诊离开）拉到半位 (310,255) 消掉一条
> 交叉，代价 = CV 0.167→0.219、行对齐 1.0→0.941、三边门接管改道；四个正交对齐位实测全部
> 保交叉但 CV 全劣化（0.254–0.278）、行对齐案贴卡（gap 0）、下移案压卡 uncertified ——
> 原案全场最优，jacky 裁定保留（"不规则感 = 消交叉的诚实代价"实证入库）。
> **引擎缺陷记档（待裁，不在交互提交）**：手动模式环弧偏好虽关（arc_pref_override={}），
> 但直弦被门卡时路由从候选池选兜底弧（routing.py arc() 恒在、带罚分），池内弧端点 =
> 边界瞄点 + 沿边偏移（_anchors/_anchor_variants 口径），不在 16 锚集 —— ed 起步
> load→overtime 即此（离最近锚 16px，anchors_standard 破地板 → 起步 uncertified；
> jacky 全槽位钉选后修复）。候选修法两档：手动交付路径量化所选候选端点（低影响）/
> 语言层覆盖扩展（R0 兜底）。牵动 auto 全语料字节稳定性，需专项语料回归，未排期。
> **待办/下一步**：
> 1. 换图 #7 继续交互（余 24）
> 2. 表判拍板项 1–4 照旧挂起（`w0/decision-samples/i1–i4`），未动
> ---

> **会话切换点（2026-12-05 夜 II，换图 #5 healthcare-capacity 闭环 —— 首例零手选直通）**
> jacky 判读定稿：**hc solve-grid 起步图直接通过**（grade BEST · 门 9/9 · 0 交叉 · 净距 36.5 ·
> 21 直线 0 弧 · 9 环全闭合）。语料进度 5/30，余 24。终版四件套 =
> `w0/dbg4/card-hc-solvegrid/`；判读页 `w0/decision-samples/card-hc-judgment-page.html`。
> **判例记录**：手动协议的"手选是必要环节/产出不算定稿"是默认姿态，不是强制工序 ——
> jacky 逐图裁量：本图无需特殊形态（无弧、无互连线、无对称轴诉求），起步即定稿。
> typical 域求解器起步战绩 2/2 零输入 BEST（epi + hc）。
> **待办/下一步**：
> 1. 换图 #6 继续交互（余 24）
> 2. 表判拍板项 1–4 照旧挂起（`w0/decision-samples/i1–i4`），未动
> ---

> **会话切换点（2026-12-05 夜，换图 #4 epidemic-response 闭环 —— 全槽位导出首次实战）**
> jacky 判读定稿：**epi v1 接受**（grade BEST · 门 9/9 · 0 交叉 · 净距 89.4 · 行对齐 1.0 ·
> s=1.328）。语料进度 4/30，余 26。
> jacky 两处主调（疫苗接种 → 左上角、医疗余量 → 左下角，拉出左列平衡链环路视觉）+
> **新导出口子首战生效**：18/18 边、36/36 端点全槽位钉选进导出，回放零语言介入、
> 零回退，所见即所得成立（beer 轮"锚点不一样"类问题不再可能）。附带效应：起步图 4 弧
> 在钉选端下自然收直，交付 18 直线 0 弧。棋盘 = `w0/dbg4/card-epi-solvegrid/jacky-export.json`，
> 终版四件套 `w0/dbg4/card-epi-jacky-v1/`；判读页 `w0/decision-samples/card-epi-judgment-page-v2.html`。
> 结构型对照更新：稀疏网格（gw）/ 密图双环（credit）/ 密图长链（beer）/ typical-SIR（epi，
> solve-grid 零输入即 grade BEST，手选从简即定稿）。
> **待办/下一步**：
> 1. 换图 #5 继续交互（余 26）
> 2. 表判拍板项 1–4 照旧挂起（`w0/decision-samples/i1–i4`），未动
> ---

> **会话切换点（2026-12-05 晚，换图 #3 beer-supply-chain 闭环 + viewer 活态锚点两修）**
> jacky 判读定稿：**beer v4 接受**（grade certified_b · 门 8/9 · 交叉 1 带内接受 · 27 直线 0 弧 ·
> 净距 52.3 · 行对齐 1.0）。语料进度 3/30，余 27。
> **换图 #3 = beer-supply-chain（四级供应链牛鞭，n=16 m=27 tier=dense）**：标准动作链
> solve-grid 8x4 起步（成本 48.4）→ jacky 编辑器两轮手调 → 全槽位导出回放 → 判读。
> 唯一交叉（word→dinv × winv→wback）= 四卡 X（word 西南/winv 西北/dinv 东北/wback 东南）
> 拓扑强制：弧修复全阶梯（双侧 × k=0.10..1.00 × 全锚对）无可读让位；wback 南移实测压
> lead 掉到 uncertified —— **接受带内 1 交叉**（jacky 裁定）。锚位棋盘 =
> `w0/dbg4/card-beer-solvegrid/jacky-board-v3-full-anchors.json`（54 端点全钉），
> 终版四件套 `w0/dbg4/card-beer-jacky-v4/`；判读页 v1–v4 在 `w0/decision-samples/`。
> **viewer 活态锚点缺陷两修（jacky 手调实证暴露，引擎侧已修）**：
> ① **未钉端活态重锚原先落原始边界点**（`endPt` 兜底 = `anchor(n,toward)` border-aim，
> 不在 16 锚集）：拖一张卡 16 端点漂离（最远 13.7px），端点拖拽只在 16 集吸附 →
> 漂移位置永远选不中（"选不中那些额外的锚点"实证）。修 = 兜底接同一 give-way 阶梯
> （最近可行标准锚，全占位才回退原始点），与 CLI 回放同口径；修后拖 winv/dback 多轮
> 活态端点 0 漂离。引擎静态交付本就合规（54/54 d=0.0），缺陷纯在活态层。
> ② **导出只带显式钉选锚**（`if (hasUa)`）：修复①后未钉端在 viewer 里"看着已钉"，
> 但不进导出文件 → 回放时锚位语言重挑（斜接边面金点被换成角对角，15/54 端点不一致，
> "锚点的选择不一样"实证）。修 = 导出携带**全部端点的解析槽位**（nearestAnchorId，
> ua 优先）；实测导出 54/54，回放所见即所得。语言层此后只服务 solve-grid/纯位置路径。
> 伴随缺陷记档：**互连线兜底路由的透镜弧对不对称**（蓝 3px 弯/橙 0.3px，肉眼"只见一条
> 弧"）—— 候选改进 = 等量反向弯；本图以恢复 jacky 直平行钉选（g1/g2，9.0px 过 4px 门）
> 关闭，不动路由。
> **验测**：端点/导出套件 14 passed（新增钉子 test_js_undesignated_fallback_never_raw_border、
> test_js_export_carries_resolved_slots_for_every_end）+ caliber 五套件 50 passed；
> gw v12 / credit v15 存档回放四件套逐字节恒等（demo 仅内嵌 JS 块更新，与导出修复同类）。
> 全量回归后台在跑，落地数字回填提交信息。
> **待办/下一步**：
> 1. 换图 #4 继续交互（余 27）——标准动作链照旧（solve-grid/编辑器起步 → 手选 →
>    全槽位导出 → `--anchor-language on` 回放 → 判读；新导出自带全锚，语言自动让位）
> 2. 表判拍板项 1–4 照旧挂起（`w0/decision-samples/i1–i4`），未动
> 3. 透镜弧对称化：引擎候选，未排期
> ---

> **会话切换点（2026-12-05，固化引擎卡落地：手动模式默认行为四阶段入引擎）**
> jacky 两项裁定：**credit v15 接受定稿**（grade best · 9/9 · 0 交叉复核一致）；
> 主线下一步 = **固化引擎卡**（排布求解 + 矩阵规整 + 锚位语言 + 图例自动）。
> **引擎卡内容（stdraw20 分支新提交）**：
> - `stdraw/gridsolve.py`：①退火网格求解器（泛化自 w0/tools/grid_solver.py，
>   同成本模型：H/V 0 / ±1±1 +2 / 长斜线 10+4·min(|dc|,|dr|) / 净距<16 +80、
>   <24 +3 / 交叉 +15 / 居中 0.06）+ ②矩阵规整器（排/列/半列 → x,y，
>   半列 = 浮点 c+0.5 即 invest "0.5列" 约定；行距钳到 check-8 预算
>   800−154px，credit v13c 教训内置；显式 pitch/origin 可覆盖）
> - `stdraw/anchorlang.py`：③锚位语言 T1 默认推导——R1 同行/列 → 面中点
>   （强制中点，高于避中点习惯）；R2 斜线 → 行进象限角对角（含长浅斜线，
>   gw v12 四角对角全部复现）；R3 角锚到不了交付精度到达角门
>   （≥20°+0.05 guard，metrics 口径）→ 垂直面金点对（credit_pipeline.face_id
>   逐字移植）；**按边语义**：凡有显式锚/样式/折点的边 = 用户碰过，语言
>   完全不介入；R4（框线数避中点）与 R5（对称轴）= 覆盖域，不自动
>   （v15 invest 中点例外即实证）
> - `layout_auto` 接线：语言推导锚进 T1 冻结集（ua_ends）——**全边 T1
>   钉死成为交互协议管线的默认**（密图 anchor_snap 陷阱的引擎级解）；
>   from_layout meta 新增 `anchor_sources`{user_edges, language_edges} +
>   `language_anchors`（与 user_anchors 分开记，诚实溯源）；门违例候选
>   照旧 `manual_fallback` 记录并回退引擎路线
> - **语言作用域（全量回归 5 红换来的口径修正）**：x,y 的 `--from-layout`
>   回放受 round-trip 契约钉死（auto 坐标原样回放须逐字节复现，A1 类
>   测试实证），语言钉死会改路由现选锚 → **默认关闭**；
>   `AutoConfig.manual_anchor_language=False` + CLI `--anchor-language
>   auto|on|off`（默认 auto：`--solve-grid` 与 grid 形态 JSON 自动开，
>   其余关；on/off 强制）。viewer 完整导出回放时加 `--anchor-language
>   on` 即得全边钉死
> - `__main__` CLI：`--solve-grid CxR`（无 manual JSON 的手动模式默认管线，
>   写 manual-grid.json 供编辑器循环）＋`--anchor-language auto|on|off`
>   ＋`--legend[=auto|tl|tr|bl|br]`；manual JSON 新接受 grid 形态
>   （{grid:{id:[col,row]}, pitch?, origin?}，nodes 在场时优先）
> - `render.py`：④原生图例——**单行紧凑形态（12-05 晚二轮细化，jacky
>   已判读定稿"图例这样可以了"）**：无"图 例"标题、无框、红蓝两行并
>   一行（促进=朱砂 swatch 在前、抑制=制图蓝在后，前向箭头，总占
>   ~140×18px），落**画布头部留白**（左/中/右三槽扫无遮压槽位，通常
>   零扩画布）；头部真被占才让出几行（顶扩 ~32px，渲染缩放门内；门紧
>   则右侧带/回退）。主题口径：促进=edge_pos 朱砂、抑制=edge_neg 制图
>   蓝（旧合成图反转缺陷记档不变）
> - **判读裁定（12-05 晚，jacky）**：① 图例压卡不接受 → 上行扩带修正，
>   冒烟复核通过（画布 640→796 宽，证书逐字节不变）；② 语言默认出图
>   **不接受** → **定案：手选是必要环节**。标准动作 = solve-grid / 编辑器
>   起步 → jacky 手选特殊形态（弧与 ctrl / 面中点例外 / 对称轴 / 自由
>   直连）→ viewer 完整导出 → `--anchor-language on` 回放 → 判读。
>   语言的角色 = 钉底防 dense 陷阱 + 常规边自动化，产出**不算定稿**
> - **缺陷记档（图例颜色反转）**：w0/tools/add_legend.py 及两张已定稿
>   合成图的注入图例把两行画反了（蓝=促进/红=抑制，而边语义 + = 朱砂；
>   实证 profit→invest 是 + 画朱砂线）。引擎图例按主题口径；工具反转
>   保留在旧合成图中未回改，jacky 知悉即可
> - **viewer 导出丢边修复**（conf→saving 缺失实证，交接文档上节第 4 条）：
>   根因 = `_interactive_js.buildLayout` 的增量导出条件
>   （st!=='auto'||wps||hasUa）把未触碰边整条省略。改为**全边导出**
>   （未触碰边 = {a,b,style:'auto'}，引擎侧 styles 字典弃 auto、无锚条目
>   → 语言兜底钉死，惰性无损）；playwright 实证 25/25 全导出、
>   conf→saving 在、回喂引擎与存档回放几何一致
> **验收（全部完成）**：
> - credit v15 / groundwater v12 存档 JSON 回放（无旗，历史语义）：**四件套
>   （layout / certificate / geometry_report / demo-2d.html 除导出块 JS 外）
>   逐字节恒等**；导出块 JS 差异 = viewer 全边导出修复（69 行，见下）
> - groundwater v12 **纯位置推导**（剥光全部显式锚，`--anchor-language on`）：
>   geometry + html **逐字节恒等**，grade best；18/18 语言推导（4 角对角与
>   jacky 手选全同，14 H/V 中点与路由器现选全同）
> - credit 纯位置/剥锚两档：**仍 grade best · 0 交叉**；交付差异恰 3-4 条
>   = jacky 选择边（invest 两斜线中点、lever→default、两弧 style/ctrl）；
>   credit→invest 语言候选（ne/sw）净距 16.0<16 被门回退成引擎路线 =
>   与存档一致（诚实记录）；spec-minus（保 style 剥锚）弧照常 replay
> - `--solve-grid 6x5` 冒烟（groundwater）：零手工输入全管线 grade best ·
>   0 交叉 · 净距 43.9 · 行对齐 1.0；样图
>   `w0/decision-samples/card-gw-solvegrid.png`（图例四角皆紧取最小遮压，
>   待 jacky 判读）
> - credit 9×9 全协议求解（10 restarts × 60000 iters，454s）：**0 交叉 ·
>   0 阻挡（最小净距 23px）**，成本 86.8，解 =
>   `w0/dbg4/card-solver-credit-grid.json`（与存档 grid-v5 不同解同事实）
> - 单元测试 35 条新绿（tests/test_anchor_language.py 18 +
>   test_gridsolve.py 10 + test_render_legend.py 7；R1/R2/R3、合并语义、
>   集成冻结、grid 形态、图例字节安全/主题墨色/空象限）
> - **全量回归**：首轮 5 红（test_manual_layout / waypoint 16 锚 /
>   ua 邻端 / 低密度回退×2）→ 全部是语言默认开启对 auto 位置回放场景
>   的过激（round-trip 契约与 snap 回退机制被语言钉死破坏）→ 作用域化
>   修正后复跑全绿（数字见提交信息）
> **待办/下一步**：
> 1. 换图继续交互（语料余 28 张）——标准动作链见上（手选必要环节）
> 2. 表判拍板项 1–4 照旧挂起（`w0/decision-samples/i1–i4`），未动
> 3. 旧合成图图例反转如需修正：改 add_legend.py 两行或以引擎 --legend 重出
> ---

> **会话切换点（2026-12-04/05，手动排布交互流：两图闭环 + 排布求解器 + 锚位语言 + 图例）**
> 新交互协议（jacky 定义）：编辑器拖排布（或求解器出排布）→ 结构注明（排/列/半列）
> → 规整化 → 锚位语言 T1 → 引擎验证 → 图例 → 渲染判读；交互回写以 viewer 导出为准。
> 两图闭环（`--from-layout` 手动模式，均 grade best · 14/14）：
> - **groundwater（稀疏）**：5排3列 + 取水管制 0.5列 → 全直线（14 H/V + 4 角对角 +
>   取水管制等腰三角）→ `w0/dbg4/manual-groundwater-v12-corners`（图例已注入）。
> - **credit-cycle（密图双环）**：9×9 排布求解器平面嵌入（0 交叉 0 阻挡）→
>   16 H/V + 7 角对角 + 4 长斜线（面金点）→ **grade best**（自动基线
>   uncertified · vis 3）→ `w0/dbg4/manual-credit-v15`；终版锚位
>   `w0/decision-samples/positions-credit-v15.json`。
> **锚位设计语言（三轮交互沉淀，规则化）**：
> 1. 同行/同列 → 面中点直线（H/V 强制中点：金点让线倾斜 1–8° 破坏正交，
>    优先级高于避中点习惯）
> 2. ±1±1 斜接 → 角对角（朝向彼此的角；长浅斜线角锚入射 17° 实证合规）
> 3. 长斜线（非 ±1±1）→ 行进方向 ⊥ 的面金点（角锚入射 8–15° < 20° 门限实证）
> 4. 两线框 → 双中点（进出中心感）；三线以上框 → 避中点（尤其斜线）；
>    **例外以 jacky 交互层最终选择为准**（invest 0.5列特殊框双斜线中点进出，
>    jacky 覆盖建议并回退 AI 的金点修正）
> 5. 对称轴兼顾既有垂直对齐（v14：等腰三角轴取两底角框公共列 conf/npl，
>    非机械取枢纽列；conf/npl/risk/capital 随之平移 22px 使三约束同时成立）
> 6. 图例：促进/抑制双色 + 前向箭头 + 空象限落位
> **密图模式陷阱**：density ≥1.5 触发 dense anchor_snap 探针，未钉边端点被挪
> （moved_before_revert 30 → 9 交叉污染）。手动模式必须**全边 T1 钉死**
> （含 H/V 面中点），冻结集让探针无从插手。
> **工具链（w0/tools，workspace 侧不入库）**：layout_editor.py +
> layout_editor_template.html（交互编辑器：拖拽/导出）、grid_solver.py（退火排布
> 求解器：交叉+阻挡+净距目标）、credit_pipeline.py / credit_manual_v13.py
> （网格→T1→引擎）、add_legend.py（图例注入，四角可切）。
> **交互回写协议**：viewer 导出（manual-layout JSON）只含改动边/锚（增量），
> 与现行 spec 合并应用；viewer 导出可能丢边（conf→saving 缺失实证）——
> 合并时须对照图全集补齐。
> **渲染缩放门（check 8）**：s = min(1280/W, 680/H) ≥ 0.85；内容高 + 边距
> ~154px 决定 H。credit v13c 行距压缩 10%（658→590）后通过；自动语料 26/30
> 同挂此门（历史既认，非缺陷）。
> **待办/下一步**：
> 1. jacky 判读 credit v15 渲染（`w0/decision-samples/credit-v15-final.png`）
> 2. 换图继续交互（语料余 28 张），或固化引擎卡：手动模式默认行为
>    （排布求解 + 矩阵规整 + 锚位语言 + 图例自动）——设计稿全（本节 + w0/tools）
> 3. 表判拍板项 1–4 仍挂起（样图 `w0/decision-samples/i1–i4`），与本流程独立
> 4. 交互层导出丢边（conf→saving 缺失）viewer 侧待查
> ---

> **会话切换点（2026-12-03，判决表刷新 + 基线更正 + 联合改道修复 + 出口 veto 层）**
> 工作分支 `table-veto`（自 `stdraw20` 的 `13d3869` 分出）：`3339cb7`
> （edgefacts 仪器）← 出口 veto 层（本节所述，与本文档同一提交；
> 全语料测量结果回填后再提交一次文档）。
> `stdraw20` 分支：`13d3869` ← `0c3b286` ← `12f4ba0` ← `02b58a5`
> （fix(routing)：joint_reroute 自 11-25 起的 NameError + 回归测试）
> ← `e3e5766`（语言门修复）← `316659d`（判决表刷到上游 264800c +
> 表测试 + conformance 基线更正）← `ff8e4f8` ← `07c3fa5` ← `63c4b3f`
> （上游 0.10.2 吸收卡）。
> 全量 324 tests 全绿（系统 python，12-03 最终接线复测；曾出现的
> scalability 失败是并发负载读数，见缺陷第 4 条②）。
>
> **已核实（12-03）**：
> - 修复前的 HEAD 引擎与 11-26 基线在 30 张图上逐字节等价：实验跑
>   27 张同 + education 回退回放同 + fisheries-coop / supply-disruption
>   在 HEAD 重放同（基线 = `w0/dbg4/w2-m1a2-final`，23/30）。
>   `w0/dbg4/w2-ladder` 是 12-02 实验树（已回退代码）的产物，**不是
>   HEAD 基线**。
> - 12-02 记录的 conformance 基线（79% / 133 / 55）作废（探针垂距
>   bug）；现行 510 / 114 / 26（事实 = veto 验收的最终口径；26 = 可执行 10 +
>   折线判决 13 + 对形式 3，另 Y8-only 32、带 yield 56），归因与分歧结构见
>   `docs/stdraw20-sync-0102-inventory.md` §2.1，上游增量见其 §五。
> - 回归命令用系统 `python`（`<user-home>/AppData/Local/Programs/
>   Python/Python312/python.exe`）；`.venv` 缺 playwright，会静默跳过
>   字体环境测试（276 + 1 skipped）。
> - CLI 退出码 1 = 自检 14 项未全过（26/30 张图，主因第 8 项渲染
>   缩放），不是崩溃；输出字节不受影响。
> - **修复后的全语料对照已完成（12-03）**：30 张图 × 4 个文件
>   （layout / certificate / geometry_report / loops_audit）与
>   `w2-m1a2-final` **逐字节相同**，23/30 不变（sparse 10/10、
>   typical 11/12、dense 2/8），无超时无缺图，总耗时 10908s。结论：
>   `joint_reroute` 修复在语料上**零影响**（该通道在 30 张图上都没有
>   被调用到交叉边对），11-25 以来的语料测量不受这个 bug 影响，基线
>   无需重祝福。`w0/dbg4/w2-jrr-fix` = HEAD 引擎的完整全语料跑，可作
>   HEAD 基线使用（零扰动门 BASE 仍指 `gate-rerun5`，不必改）。
>
> **本次挖出的原有缺陷**：
> 1. **`Router.joint_reroute` 自 11-25（dense 卡提交）起必崩**：删除
>    共端点跳过时一并删掉了 `ea, eb` 的定义，函数体里三处仍读 `ea`；
>    任何交叉边对都抛 NameError，被布局层的宽 except 吞掉，"第二招
>    修复"（联合改道 + 重排重打包）整体静默跳过。该函数此前零测试
>    覆盖。已修（3 行）+ `tests/test_joint_reroute.py`（修复前 3 红 /
>    修复后 3 绿）。暴露面：只在传统路由首轮未过硬门且交叉 > 2 对的
>    图上被调用——四图探针（project-rework / education-quality /
>    credit-cycle / platform-ecosystem）均未调用；**全语料对照证实 30
>    张图零影响**。受影响的是进入"第二招修复"的图（如 n20 随机图，
>    可扩展性测试的输出里能看到这个 NameError）。
> 2. 语言门自 11-24 起崩溃（清单里残留已删除的 3D 示例页），已修；
>    修好后仅查出 metrics.py 一条中文注释，已译。
> 3. **热点改道在 M2-A 记账边界之下运行，已存交叉数过期（12-03 发现并
>    修复）**：边界先存 `router_cross_pairs`，热点改道（11-24 加入）随后
>    删交叉，存数过期 → 证书"双口径交叉记账一致"门误拒。语料 3 张图
>    中招：burnout-quality（theory 9 vs geometric 7）、platform-ecosystem
>    （5 vs 2）、water-energy-food（11 vs 9）——三图本就因诚实遮挡下限
>    uncertified，等级不受影响，但门数少 1。修复 = 任一后置通道改了
>    路线就重取计数（热点改道只减交叉、veto 只服务零交叉候选，计数
>    只可能下降）。回放确认：burnout 9/12→10/12、platform 7/12→8/12、
>    water-energy 8/12→9/12，等级全部不变。
> 4. `ci_checks` 仍有两项原有失败，未处理：① 示例页 / 证书过期（上次
>    重新生成 11-23，其后引擎 63 个提交——发布面冻结的预期后果）；
>    ② `test_scalability` n20 随机图的墙钟读数曾被记 513s / 447s
>    （> 300s 预算；历史安静机器 122.5s）——**12-03 澄清：那两次都是
>    在回放 / 语料并发负载下测的**。安静机器复测每次渲染约 250s，
>    预算门通过（全量 324 项全绿）。残留问题：仍是历史值的约 2 倍
>    （疑与 11-25 之后的 dense 探针 / planarized finalist 有关；卡 B
>    提速包的优先级依据）。
>
> **管线事实（主卡落点依据，12-03 勘察）**：
> - 边规则 v1 的预判交付在全部 29 张 cp-sat 图上都是图级豁免
>   （`edge_rules.exempt`：传统交付在硬门对比中胜出，
>   `layout_auto.py` 2964-2973），最终交付全部来自不带 presets 的
>   `Router.route_all()` + `_repair_chain`（`layout_auto.py:3062`，
>   调用点 3969）→ `_arc_readable`（3981）→ `_visual_hotspot_reroute`
>   （4035）。因此"decide() 前置于锚位选择"不能只落在
>   `edgerules.assign`；规则 3"B 类 = 弧"也只在预判层生效。
> - 传统路径上**没有显式的线型判决**：弧与直线同池竞争，`_evaluate`
>   （`routing.py:679-821`）里弧 / 直线之间没有差别项（仅互惠对的弧
>   -2.0；vg +120 / poly +40 / wrap +200），弧只在少交叉（40/个）、
>   少压框（4000/个）、少净距缺陷（30/px）、少锚角缺陷时才赢——
>   交付的弧基本都是"被逼出来的弯"。路径末端没有弧 ↔ 直线的出口
>   复核。候选锚位 = 中心连线射线交点 ± 切向偏移（±10/20/30），
>   不是 16 标准锚位。
> - **`_loop_arc_sides` 的路由偏好（`arc_pref`）在语料上到不了交付**：
>   图级豁免后重建的路由器不带 `arc_pref`。**隔离实验（12-03）**：
>   仅去掉路由器的 `arc_pref`、保留评估开关，education-quality 与基线
>   逐边相同（18 边的 kind / anchors / points 零差异，cb / vis 1）。
>   机制上对所有豁免图成立，未逐图验证。
> - **12-02"最小切口实验"的归因作废**：该实验改了两处——去掉
>   `arc_pref`，并把 `_las_layered` 置空（`layout_auto.py:2365-2370`，
>   即"有环弧就触发决赛评估"的开关）。既然 `arc_pref` 单独对
>   education 是 no-op，掉证（cb → uncert）只能来自评估开关被关，
>   **不能**证明"弧与锚位对不可分离决策"。`_loop_arc_sides` 在语料上
>   的实际作用只剩这个评估触发器（`_eval_needed`）。
> - **对卡 A 的含义**：可度量、可先行的是**出口 veto 层**（阶段③）——
>   在最终路由状态上逐边比对表判，表判形状可交付才替换，否则字节
>   不变。目标 = 无 yield 的 line / arc 判决全部服务。
>   "decide() 前置"（阶段②）只在"强制弯需要弧感知锚位"时才有增量，
>   而现状 46 条 forced bend 里 41 条已由候选池给出弧。
> - **出口 veto 层（12-03 实现，分支 `table-veto`，全语料测量见下）**：
>   `layout_auto._table_veto` 接在**热点改道之后、装配之前**（路由真正的
>   出口），`AutoConfig.table_veto=False` 关闭；manual 路线、构造引擎、
>   冻结边不碰。第一版接在热点改道之前——前 4 张图的对照里
>   burnout-quality 与基线逐字节相同，而它的弧 → 直线判决在最终画布上
>   可服务：热点改道在 veto 之后运行，最终画布回到了被否决的形状。
>   挪到热点改道之后即修正。**CLI 回放确认（修正后）**：burnout-quality
>   `fatigue->prod` 弧 → 直线落地（热点改道 9→7 在前、veto 在后），
>   project-rework 两条照离线预测落地，等级不变。已存交叉数的重取
>   覆盖两个后置通道（见缺陷第 3 条）。**事实 = veto 验收**（唯一仪器
>   `stdraw/edgefacts.py`，口径见 inventory §2.1"口径收口"）：直线 /
>   弧候选只取可交付锚位，验收 = 标准锚位 + router 诚实评估 + 硬门
>   绝对口径（压框 0、router / 兄弟 / 视觉交叉 0、净距 ≥ 16、锚角
>   ≥ 20°、互惠对间距 ≥ 4px、证书锚角）+ 自身框体侵入与线线重合对
>   已交付路线单调；弧受表的曲率带约束。按构造，无 yield 的 line /
>   arc 判决必可服务（同一批候选里取最低分）；折线判决与互惠对形态
>   （lens / rail）不服务，只登记。单元测试 `tests/test_table_veto.py`
>   （14 条：事实 = 验收逐边一致、绝对兄弟交叉门、可交付锚位、惰性
>   折线事实、小例子开关同字节）。
>   **离线结果**（把 veto 施加到 `w2-jrr-fix` 的 30 张已交付画布）：
>   服务 10 条 / 9 张图（折线 → 弧 7、弧 → 直线 3，全部是环成员边），
>   探针 match 510 → 520、可执行类 10 → 0，其余类不变。注意离线模拟
>   与在线接线不等价（上面的热点改道次序），验收以在线全语料为准。
>   **在线全语料（最终接线，`w0/dbg4/w2-table-veto`，12-03 完成）**：
>   30 图逐图对照 `w2-jrr-fix`——19 张逐字节不变，11 张改动且改动边
>   **恰好是离线预测的 10 条**（折线 → 弧 7 = vg→arc 6 + poly→arc 1、
>   弧 → 直线 3），等级 **23/30 不变**（sparse 10/10、typical 11/12、
>   dense 2/8），无超时无缺图，约 2.5 小时。3 张图门数 +1（记账修复：
>   burnout 9/12→10/12、platform 7/12→8/12、water-energy 8/12→9/12，
>   routing_consistent）。探针在 veto 画布上重测：match 520 / 分歧 104 /
>   无 yield 16（可执行 0 / 折线判决 13 / 对形式 3），Y8-only 32、
>   带 yield 56——与离线模拟（520/104/16）完全一致。改动图的画布有
>   整幅平移（折线绕行消失后装配阶段重新居中），路线本身逐点吻合。
>
> **待 jacky 拍板**：
> 1. 34 条"脊柱同列节点间绕过中间框的环弧"（表判折线绕行，带
>    axis-yielded）：按表改折线，还是修订 §1.3 让轴上的强制弯走弧优先
>    阶梯（与校准总结"弧是平滑的绕行"一致；这 34 条随即全部吻合）。
>    不在 veto 层范围内（带 yield）。
> 2. **§3.3 的 10% 相对弯曲下限 vs 引擎的扁平强制弧**：4 条交付弧
>    （弯曲 6.8%–8.7%）因低于下限、达标的弧又过不了门，被表判"强制
>    绕行"。同 layout A/B（仅测量：强制弧只守 6px 绝对地板）这 4 条
>    判 forced bend = 吻合，match 510 → 514。是否修订 §3.3。
> 3. **折线判决 13 条**（表判绕行：交付弧 10、交付直线 3）：veto 没有
>    能在标准锚位上生成折线的候选生成器，只登记不执行。补生成器，
>    还是接受为登记项（其中 3 条直线是净距 15.46 < 16 的边缘违例，
>    改成折线的视觉代价大）。
> 4. 互惠对形态 3 条（直线对 → lens 2、折线 → lens 1）同样不服务。
> 5. ~~`joint_reroute` 修复后的全语料重祝福是否先于主卡~~ —— 已不
>    需要：修复在全语料上零影响。
>
> **下一会话第一动作（按序）**：
> 1. jacky 拍板上面 1–4（含是否合并）。
> 2. 合并 `table-veto` → `stdraw20`（验收已过：324 测试全绿、语料
>    23/30 不变、改动边与预测一致），`w2-table-veto` 作为新基线，
>    零扰动门 BASE 视情况更新。
> 3. 评估阶段②（decide() 前置于锚位选择）是否还有增量。
> 4. 上游增量小修批（inventory §五）：`eef4371` 先核对
>    `benchmarks/tools/sweep_tiers.py`。
> 5. 其后照旧：卡 B 提速包 → M2-B → 合成语料 → 走廊感知路由 §11b。
> ---
>
> **上一切换点（2026-12-02，上游 0.10.2 吸收卡落地；同日续做纯决策层
> 移植与最小切口实验 → `07c3fa5`、`ff8e4f8`）**
> 最新提交：`63c4b3f`（sync(upstream 0.10.2)：manual 口径正则门降级 +
> 3D 物理删除 + sweep WARN 盲点 + 吸收盘点文档）← `7217541`（暂停
> 检查点）← `833fc94`（校准经验总结）← `7efbe8f`（housing 裁定）
> ← `c76a81f`（M2-A.2 + M1-A.2）。
> 工作树干净；277 tests 全绿（279 − 2 个随 3D 删除的测试）。
> **吸收盘点正本**：`docs/stdraw20-sync-0102-inventory.md`（上游
> 50971c8..3951a51 = 122 提交的主题归类 + 逐项裁定 + 立卡清单）。
> **关键同源收敛**：本仓校准经验总结已被上游吸收并工程化
> （正则门降级 / 环成员直线默认 owner 11-30 裁定 / 退化弧垂距 /
> §21 联合锚位+线型判决表）——下一张行为卡 = 线型阶梯移植（清单
> 卡 A），需全语料重祝福专项会话。
> 队列（2026-12-02 更新，jacky 指示采纳上游"二维路由表"方向）：卡
> **表驱动联合判决**（原卡 A+C 合并；纯决策层 edgestyle.py 已移植 +
> conformance 基线：624 边 79% 匹配 / 133 分歧 / 55 clean-row
> contradiction——**12-03 更正为 510 / 114 / 26**，原数含探针垂距
> bug，正本见 sync-0102-inventory §2.1）→ 卡 B 提速包（含
> EvalCache 架构）→ M2-B → 合成语料 → 走廊感知路由 §11b。
>
> ---
>
> **上一切换点（2026-11-26，暂停一周）**
>
> **签核卡落地结果**（详见 §10/§11，含修正后的诊断）：
> - **M2-A.2 落地**：路由器 `_anchor_angle` + `_cert_angle_ok` 交付
>   精度测量（单 helper 全门点生效）+ anchors 契约（anchors = 交付
>   端点）。普查 852 端点 0 剃刀先证字节安全；实测 22/23 几何哈希
>   恒等，1/23（housing-market）同级同带重排（cb→cb，vis 1→1），
>   8/23 证书值级差异全部 benign（wire_diff："no gate/grade shifts"）。
>   **LIMITS 事故闭合：grade BEST rc=0**（原 19.9991° 拒证类）。
> - **jacky 裁定（2026-11-26 午，"按你推荐做"）：housing-market 这条
>   1/23 几何漂移接受**——z.code 状态会话并排复核两版渲染：改前
>   expect→spec（涨价预期→投机购房）沿最右侧上去、再贴顶行向左，与
>   spec→demand 首尾相接成一条贯穿顶行的直线；改后为右上方大弧，顶行
>   只剩一条短箭头。代价 = 整图下移 80px、viewBox 880×504 → 864×584、
>   渲染缩放 1.349 → 1.164（约小 14%）。等级 certified_b / vis 1 不变。
>   几何基线自此 = gate-rerun5（`w0/tools/zero_perturbation_gate.py`
>   的 BASE 已由 w2-hotspot2 改指；验证见 §13 午后复核）。
> - **M1-A.2 落地（诊断修正）**：finalist 评估器本就跑完整交付管线
>   （原"缺修复链"诊断有误）；真凶 = polish/anneal 是行结构词汇表的
>   placement 搜索，会擦掉 planarized 的平面嵌入。修复 =
>   `_skip_placement_search`（嵌入承载家族跳过 placement 搜索，与
>   交付自洽——采纳者不会被重抛光）。实测 climate 不变（polish 本是
>   no-op，其 9 交叉来自生产路由管线重解嵌入——**走廊感知路由**
>   （roadmap M1-A 相位②几何适配）才是真缺口，见 §11 修正版）；
>   world-mini 翻认证保持。
> - 最终 W2（w2-m1a2-final）数字见 §12 追加段。
>
> **下一会话第一动作（按序）**：
> 1. M2-B Crossing Registry（roadmap §3 M2-B）——前置核对已 30/30
> 2. 合成双语料留出集（M1-A 验收 outstanding 项）
> 3. **走廊感知路由卡**（新，见 §11 修正版）：EmbeddingArtifact 的
>    edge_corridors 约束生产路由器（两阶段验收相位②），climate/
>    platform 的 planarized 收益在那一卡兑现
> 4. 发布面解冻等 §6 旧待拍板项照旧
> 5. 小修（不急）：画布为弧预留的顶部余量过大（见 §13 午后复核）
>
> **上一切换点（凌晨段）内容保留于下方存档。**

<!-- 以下为 2026-11-26 凌晨段存档（其两张签核卡已于当日落地，结果见顶部） -->

> **会话切换点（2026-11-26 凌晨，M2-A.1 + M1-A 验收完成）**
> 1. 同步卡 4625b4c 重祝福：258 全绿 + 零扰动门 23/23 + audit 漂移 13/30 图
>    全部验证为环修正（折叠双计负边，仅 lint 字段，零回流）+ 证书/对账
>    0/23 差异。产物：`w0/dbg4/gate-rerun2-syncbless`（=新字节锚基线）
> 2. M2-A.1 落地：单一舍入函数 q（保型：int 进 int 出——首稿 float 强转
>    曾把 1152 写成 1152.0，6/23 图字节差，已修+测试钉死）+ 对账边界
>    quantize-then-measure（router_cross_pairs 交付精度重算，23/23 中性）
> 3. M1-A 落地：planarization 生成器 = 惰性 finalist（双门武装：
>    dense-profile E/N≥1.6 + layered cheap pairs>2 强制 finalist +
>    layered 交付 vis>2 才进 planar 源；采纳仍走共享缺陷元组严格改善）。
>    **W2 终验收（w0/dbg4/w2-m1a-final）**：world-mini uncertified(vis 7)
>    → **certified_b(vis 0)**（planarized:0，D=∅ 主线，EmbeddingArtifact
>    落交付 meta）；dense 1/8 → **2/8 = 25% 北极星达标**；总认证
>    22/30 → 23/30；**非 dense 23×3 文件 0 字节差**；platform vis 4→3
>    （采纳 planarized，仍 uncertified）。279 tests 全绿。
>    诚实缺口：合成双语料留出集 + 误差链三指标仪表未做（M1-A 验收
>    两个子项 outstanding）。
>
> 签核卡（已落地，见顶部与 §10/§11）：
> - **M2-A.2 交付锚点契约**：单独接线会让 examples/limits-to-growth
>   拒证——4 端点原始锚角 20.0°+ε（正是 0.04px 事故原始边类），交付
>   量化后诚实 19.9x°。根因 = 路由器在永不被交付的坐标上做锚角门。
> - **M1-A.2 repair-in-the-loop finalist 测量**（诊断后经落地修正：
>   真凶是 polish 擦嵌入，见 §11 修正版）。
>
> **事件记录**：上会话（11-23 启动）未退场，与本会话竞态重跑同一
> 验证（20:58 重启 gate rerun + sync-diag 诊断 + 提交 61df9a3）。
> 经 jacky 授权（睡前的"按你推荐做"）清理了其进程并保护产物。
> 若上会话仍活着，**先确认没有并发的 stdraw20 python 进程再跑任何
> 语料验证**（gate 子进程按图 spawn 导入磁盘代码，中途改引擎 =
> 混合代码产物）。
>
> 上一轮切换点内容见下方"2026-11-25 深夜段"存档（其第一动作清单
> 本夜已全部完成）。

<!-- 以下为 2026-11-25 深夜段（本夜已完成的清单，保留存档） -->

> **会话切换点（2026-11-25 深夜，交接给新会话）**
> 最新提交：`4625b4c`（上游同步卡）← `70d594c` ← `9b128ba`/`ca6be69`（两份外部评审）
> ← `742cdd6`（Stage 1 判决表）← `e0c6fd2`（dense 卡）← `ed65f4b`（分级卡）。
> 工作树干净；两份外部评审已全部吸收；执行序 v3 定案（roadmap.md）。
> **新会话第一动作（按序）**：
> 1. `python -m pytest tests/ -q -k "not scalability" -p no:cacheprovider`
>    （4625b4c 同步卡的全量回归尚未跑——loops 奇偶修正可能诚实漂移
>    loop_kinds，漂移须验证为环修正所致才可重祝福）
> 2. 重跑语料门比对：
>    `python -I w0/tools/gate_rerun.py "C:/.../w0/dbg4/gate-rerun2"` 然后
>    `python -I w0/tools/zero_perturbation_gate.py "C:/.../w0/dbg4/gate-rerun2"`
>    （gate-rerun2 可能已有上次的部分产物，建议删目录重跑）
> 3. 全绿后开工 M2-A DeliveredGeometry（roadmap §3 M2-A），随后 M1-A
>    （移植上游 candidate_planar 构造链 + 生成器缺口探测启用规则，
>    消融纪律内置——见 §9.5）
> 已验证：恒等式 30/30、语义往返 112/112、新测试 14/14、零扰动门
> 23/23（同步前基线）。全盘计划见 `docs/stdraw20-roadmap.md`（v3）。
>
> **补充诊断（同步后门跑 21 MISSING 的真相）**：不是同步回归——
> gate-rerun2 的重跑链死在 beer-supply-chain（第 2 图，已知 >900s 慢图）
> 的 1800s 超时上（CPU 争抢下被打穿），runner 无 per-graph 异常处理 →
> 第 3 图起从未运行 → 21 MISSING 是测量装置伪影。进程内复现：beer 的
> layout 正常推进（anchor_snap 多轮 → polish）。gate_rerun.py 已修
> （per-graph try/except + flush，超时图跳过并标注单图重跑）。新会话
> 动作 2 的正确姿势不变（重跑 + 比对），beer 单图超时则单独补跑。

> 目的：任何会话（含新会话）接手 dense 12%→25% 缺口时，从这里开始。
> 三杠杆优先级已由 jacky 授权自排（"三杠杆这件事不用再等我拍板"）；
> 其余需要 jacky 拍板的事项照旧标出（见 §6）。

## 1. 当前状态（2026-11-25）

- 分支 `stdraw20`，本地开发（不上 GitHub，发布面冻结——README/AGENTS/SKILL/
  版本号/CHANGELOG 不动）
- 最近提交：`2201c54`（§13 文档）← `e0c6fd2`（dense 卡）← `b2ff67c`（§12 基线）
  ← `ed65f4b`（分级卡）← `bf3bc41`+`cb81584`（3D 退役）
- 244 tests 全绿（`python -m pytest tests/ -q -k "not scalability"`）
- 3D 层已退役（CLI 不产 demo-3d.html / positions3d.json；`--skip-3d` 为兼容
  no-op；render3d.py / layout3d.py 休眠）

## 2. 基线数字（W2 协议，30 图一次确定性渲染）

| 层 | J 阶梯基线（11-24） | dense 卡后（11-25，`w0/dbg4/w2-hotspot2`） | 北极星 |
|---|---|---|---|
| sparse | 10/10 | 10/10（100%） | ≥90% ✓ |
| typical | 11/12 | 11/12（92%） | ≥60% ✓ |
| dense | 1/8 | 1/8（12%） | ≥25% ✗ |

dense 卡（fan 联合重路由 + 热点重路由）把五张 cp-sat dense 的交叉大幅压下
（platform 8→4、water-energy 14→11、burnout 9→7、credit 5→3、emergency 6→5），
但认证数没动——全部还差 1-2 步过带 2 边界（≥3 交叉 = floor 破 = uncertified）。

**残余定性（探针实证）**：credit/climate 的 polish+退火+热点三层收敛在同一
vis=3；water-energy-food 的 pop->enerdem 无免压框候选。**dense 残余是
placement 决定的，路由层已到极限。**

## 3. 管线地形（改哪里在哪个阶段）

```
layering/positions (_solve_positions / _detect_mode)
  → gated reorder (_reorder_rows + repack，pairs>2 触发)
  → _crossing_polish（Phase 2：端点节点行内交换/±96/±160 位移，
     目标 (gate, fan, visual) 字典序；fan 用 _fan_x_between）
  → Phase B 退火（行移动 + Metropolis）
  → route_all → ⑤ 修复链（coincide/midband/fan_spread/arrival/
     anchor_snap/lens；冻结集 = constructed/wps/styles/anchors）
  → joint_reroute（11-25 起 fan 对参与；门控 pairs>2 等触发）
  → 手工通道（弧修复/弧推广/回退；auto 不走）
  → _visual_hotspot_reroute（11-25 新增；证书口径 worst-edge 全画布
     重选；严格降交叉 + floor 门全保才接受；*"-construct" 引擎与
     constructed 字典边一律跳过——tourism 教训见 §5）
  → router_pairs 对账 → v4 组装
```

关键常量：`POLISH_PAIRS_CAP = 8`（defects>8 跳过 polish，"绝望帽"）、
`POLISH_FAN_NEAR_MISS = 64`（defects≤3 近失图加倍预算）、polish 基础预算
24 次 route_all 试验。polish 的 _count 每次 = 一次完整 route_all（dense
30-240s）。measure_w2 子进程超时 1800s。

## 4. 三杠杆成本收益排序（自授权，jacky 可随时改序）

### ~~Rank 1：加宽 polish 帽（L2）~~ → **实测 wash，已回滚（2026-11-25）**

三图实测（帽 8→16，platform/burnout 首次进 polish）：

| 图 | L2 前最终画布 | L2 后最终画布 | polish 自己阶段的账 |
|---|---|---|---|
| platform | vis 4 + fan 2 = 6 | vis 6 + fan 2 = **8（恶化）** | 9→4（自报大幅改善） |
| burnout | 7 | 6（改善 1） | 15→6 |
| credit | 3+1 | 3+1（持平） | 未触发 |

**根因**：polish 的改善是它**自己阶段画布**上的账——它把 placement 挪进另一个
盆地，下游（修复链+热点）在新盆地只恢复到 8，而原管线在原盆地最终到 6。
**阶段画布的改善不可迁移到最终画布**。帽已回滚 8（platform 复验 4/2），
常量注释里保留了实测数据。

### Rank 1'（原 L3 精化）：polished placement 作为 finalist

L2 的实测把 L3 的设计精化了：polish 的采纳不该是无条件的，而应是**对比制**——
polish 触发时，把 polished placement 作为额外 finalist 与原 placement 各自走完
管线、按最终 visual 缺陷数对比择优。这样 burnout 的 −1 能拿到，platform 的 +2
会被对比否决。实现面：finalist 枚举处（`_finalists`，layered/challenger ×
arc/noarc 的现有机制）加 "polished" 维度（仅 polish 真有改善时生成该候选），
成本 = polish 触发图多一轮 finalist 管线。这是当前推荐的下一步。

### Rank 3：组合热点（L1）

- **做什么**：finalist 组合从 4 个（layered/challenger × arc/noarc）加宽
  （行序变体 / 列序变体 / 旋转起点），visual 缺陷评分择优。
- **收益理由**：portfolio 机制的存在就是证据——graphviz-dot 候选在部分图上
  赢过 cp-sat。placement-forced 残余对结构多样性响应最直接。
- **成本**：每个新 finalist = 完整管线（route_all+链）×4 候选评分，dense
  单图 +50-100% 墙钟。实现面比 L2 大（动 finalist 枚举与评分）。
- **何时启用**：L2 实测收益薄（dense 认证数不动）或 L2 引入超时。

### Rank 3：组合热点（L1）

- **做什么**：热点卡扩到 2 边组合。
- **为什么最后**：joint_reroute 已经做了对级组合（双方候选池 top_k 全组合，
  11-25 起 fan 对也进来），在这些图上已收敛无改善——组合热点大概率是
  同一轮搜索的重复。仅在 L2/L3 都落地后若仍有"单边无解但对级有解"的
  实证时再考虑。

## 5. 冻结教训（新会话必读）

- **构造引擎（`*-construct`）一律跳过热点/重排通道**：ring-construct
  tourism 曾被热点卡 vis 1→0 反丢认证——浮点边缘交叉在交付舍入下消失，
  双口径对账诚实拒发（理论 1 vs 几何 0）+ anchors_standard 破。
- **零漂移三口径面**：metrics（证书）/ Router._own_press / check.py——改
  压框/锚点口径必须三处同步（check 4 用交付锚点坐标非舍入路由点）。
- **热点/重排的接受门**：严格降交叉 + 压框 0 + 净距 ≥16 + 锚角 ≥20 +
  互惠间距 ≥4px；少一项都会把 c/uncertified 之间的图推错方向。
- **W9 coincidence 换锚点交易已退役**（预算 0）：J1 永不被 J4 补偿。

## 6. 待 jacky 拍板（照旧标出）

1. **发布面解冻**：四处旧口径表述（README×2/AGENTS/SKILL 写
   "v2-hardgates 只产 best/uncertified"）+ 版本号/CHANGELOG——解冻时与
   grading-contract.md 对齐。
2. **证书门的具体阈值**：CV ≤0.35、列吸附 ≥0.60、best 形制集的其余阈值
   沿用旧值；你看过渲染后想调哪项随时说。
3. **dense 目标本身**：25% 是 11-14 定的；若 dense 的 placement-forced
   残余被证实普遍（本轮 7 张里 5 张），目标是否调整由你定。
4. ~~**render3d.py / layout3d.py 彻底删除**（等你点头）~~ —— 已在 0.10.2
   吸收卡执行（12-02，`63c4b3f`），本条关闭。

## 7. 测量命令（新会话直接用）

```bash
# 全语料基线（W2 协议；约 40-70 分钟）
cd <user-home>/Projects/stdraw20
python -I w0/w2-corpus/measure_w2.py "C:/.../w0/w2-corpus/out" "C:/.../w0/dbg4/<tag>"
# 注意：两个路径参数必须绝对路径（子进程 cwd=REPO，相对路径会写错位置）

# 全量回归
cd stdraw && python -m pytest tests/ -q -k "not scalability" -p no:cacheprovider

# 单图诊断
python -m stdraw layout <cld> --outdir <out> --skip-3d
python -I w0/tools/dense_xdiag.py     # 8 图逐对交叉分类
python -I w0/tools/hotspot_probe.py   # worst-edge 候选可行性
```

## 8. polish 盆地家族天花板实验（2026-11-25，判定：全灭）

全管线 A/B/C（七张 dense uncertified，最终证书对比）：
A = 帽 8（交付态）、B = polish+退火完全关闭（sitecustomize 补丁）、
C = 帽 16。

| 图 | A | B | C |
|---|---|---|---|
| water-energy-food | vis 11 f 2 | 同 | 同 |
| burnout-quality | vis 7 f 0 | 同 | 同 |
| platform-ecosystem | vis 4 f 2 | 同 | 同 |
| world-mini | vis 7 f 0 | 同 | 同 |
| emergency-dept | vis 5 f 0 | 同 | 同 |
| credit-cycle | vis 3 f 1 | 同 | 同 |
| climate-policy | **vis 3** f 0 | vis **5** f 0 | vis 3 f 0 |

**判定**：六张图三臂逐字节一致；climate-policy 反向证明 polish 有值
（无它 5、有它 3，帽 8 已覆盖）。**没有任何臂翻到 ≤2**——polish 系杠杆
（L2 帽宽 / L3' 对比采纳 / L1 组合热点）对 dense 认证目标的天花板 = 0。

**结论**：dense 残余不在现有布局的搜索深度，在**布局生成器从不产出
≤2 交叉的排列**。下一张卡 = portfolio 生成器多样性：graphviz 家族的
neato / circo 作为新 finalist 候选（`w0/gv-eval` 有历史实验痕迹；
portfolio 接线已存在，finalist 按 visual 缺陷元组择优；对已认证图
零扰动需确认 portfolio 的触发门）。这是布局生成器卡，规模大于 polish 系。

## 9. 外部评审记录（2026-11-25 起）

### 9.1 ChatGPT 评审（已读，第一遍研判）

核心论点：瓶颈已从路由算法转移到**布局解空间表达能力 + 搜索与最终评价
的脱节**；建议从"布局规则工程"转向"受约束的组合优化系统"（保留确定性/
证书/手工回放/构造引擎）。

我方研判：**总体认同，五点强共识**——
1. Phase 1 先测交叉下界（拓扑/几何/stdraw 可实现三层区分；crossing
   lemma 在 E/N 1.6-2.1 不适用）——校准 dense 25% 目标可达性，便宜且
   决定性
2. "任何代理指标都没有最终交付权限"写成架构契约（L0 筛选/L1 预评估/
   L2 最终证书三层，权限边界表）
3. cycle-first 生成器（环是 CLD 视觉组织基本单元）——与 ring-construct
   的关系是扩展不是新建
4. certificate-first 的重构切片序 + 三个停止叠加门控的触发条件
5. preference_lab 独立研究卡（Bradley-Terry 起步、留一图验证、偏好模型
   只是合格候选间的排序器不是裁判）

需适配：planarization 的难点在几何恢复（16 锚点/扇槽/框尺寸体系）；
basin_stability 贵（做诊断不做热路径）；dense m=26-33 非 32-42；
ring-construct 已存在（cycle-first 是扩展）。

他的验收标准草案："至少一张 dense 图 uncertified → certified_b，且 23
张非 dense 全部保持原认证与字节锚"——与我方纪律一致，采纳。

待 Claude Code 评审到达后做三方合并路线裁决。

## 9.2 Claude Code 评审 + 两方合并裁决（2026-11-25，最终路线；输入 = ChatGPT 评审 §9.1 + Claude Code 评审 + 我方实测）

### Claude Code 评审的独特贡献（采纳）

1. **统计现实**：dense 2/8 的置信区间 3%-65%，不要对 8 张图过拟合；
   造合成 dense 留出集（E/N 1.6-2.1、环主导、已知平面性）
2. **交叉下界的正确算法**：欧拉界在此密度为负不可用；**偏斜度 skew
   ≤ cr**（最大平面子图用 CP-SAT + 惰性 Kuratowski 割精确求解，
   m≤40 数十次迭代收敛）；预处理链（互惠折叠/度1剪枝/度2串联消减/
   双连通分量分治）；**vis − 骨架交叉 = 路由层可压缩部分**（漂亮的
   分解）；判读规则：skew≥3 → 该图 floor≤2 口径下不可认证，剔除出
   可达目标；planarization 上界 ≤2 → 解存在，缺的是生成器
3. **生成器性价比重排**（neato 降级——力导向不优化交叉）：
   ① 直接优化交叉的 SA/禁忌/LNS（n≤20 交叉计数 O(m²)≈1600 次测试，
   每秒数万次评估；**J1>J2 词典序授权自由形态生成器为消交叉破坏
   行列排布**——我们自己的模型给的自由）② planarization
   （OGDF/ogdf-python）③ cp-sat 多解池 + **反馈弧集 FAS 变体**
   （选哪些边当回边 = 环主导图交叉的最大杠杆 = layered 词汇表最便宜
   的扩充 = cycle-first 的实现形态）④ 圆形布局+弦交叉最小化
4. **repair-in-the-loop（Lamarckian/memetic）**：搜索目标 = 快速修复链
   后的交叉数，不是修复前的——这就是 polish 9→4/最终 6→8 事故的
   根因解
5. **增量路由缓存**：缓存键 = (边, 端点位置, 邻域障碍哈希)；局部移动
   只失效 5-10/40 条边，真评估降一个数量级——先降本再造更好的代理
6. **quantize-then-measure**：DeliveredGeometry（交付精度舍入后的几何），
   一切接受/拒绝决策只测它——直接消灭 0.04px 舍入事故类
7. **单一交叉清单 + 分类枚举**：crossings(geom) -> list[Crossing]，
   类型标签 PROPER / SHARED_ENDPOINT_FAN / SHARED_ENDPOINT_TOUCH /
   TANGENT；三个口径面 = 同一清单上的过滤器（理论 = 去掉
   SHARED_ENDPOINT_*；visual = 保留 PROPER+FAN；自检 = 自有规则）
   → "理论 + fan = visual" 成为恒等式，对账退化为断言——解决 §7.5
   三口径维护成本
8. **架构切片序**（strangler，逐片字节不变）：LayoutState 数据类 →
   统一 evaluate(state)->Metrics（三视图合一）→ PlacementGenerator
   接口（新生成器的前置）→ 修复链 Stage 化（floor 不恶化不变量）→
   portfolio 编排最后
9. **证书 UX**：先展示实测数字再给等级，等级用陈述事实命名（"0 交叉"
   / "≤2 交叉已披露"）；等级永不卡交付；tourism 类双口径拒发是引擎
   内部不一致，应独立状态而非用户可见 uncertified

### 两份评审的分歧裁决

| 分歧点 | ChatGPT | Claude Code | 裁决 |
|---|---|---|---|
| neato 优先级 | 并行实验 | 降级（力导向不优化交叉） | **采 Claude**：neato/circo 低优先 |
| cycle-first 形态 | 独立生成器 | FAS 变体（回边选择为搜索变量） | **合并**：FAS 变体是 cycle-first 最便宜的实现形态，先进 cp-sat 多解池 |
| 全局消除机制 | CP-SAT 反馈外循环 | SA/LNS repair-in-the-loop | **合并**：增量缓存先行，LNS 邻域按 C 附录设计，接受准则 = 截断链后交叉 |
| 重构紧迫度 | 接近触发 | 拐点已到 | **采 Claude**：拐点已到，但 strangler 逐片，证书面最先 |

### 合并后的路线（四阶段）

**Stage 1（先做，1-2 天，纯测量零引擎改动）**：七张 dense 的 skew 下界
+ planarization 上界 + vis−骨架拆分 → 判决表（哪些图可达、哪些剔除、
缺口是生成器还是拓扑）
**Stage 2（零风险基建）**：quantize-then-measure（证书面先行）+ 单一
crossings 清单三视图 + Kendall τ 埋点
**Stage 3（placement 杠杆，依 Stage 1 判决）**：重构切片 1-3 → SA/LNS
生成器 + cp-sat 多解池/FAS 变体，靶图 climate/credit/platform
**Stage 4**：合成 dense 留出集 + preference_lab + 证书 UX 分层披露

验收标准（两份评审一致，采纳）：至少一张 dense uncertified → certified_b，
23 张非 dense 全部保持原认证与字节锚。

## 9.3 Stage 1 判决表（2026-11-25，项目迄今最重要的测量）

skew = 骨架交叉下界（CP-SAT + 惰性 Kuratowski 精确解，互惠折叠/度剪枝/
串联消减预处理，双连通分量分治）；upper = 平面化上界（最大平面子图平面
直绘 + 贪心重插，启发式）：

| 图 | 骨架 m | skew 下界 | 严格 | 上界 | 交付 vis/fan | 判决 |
|---|---|---|---|---|---|---|
| water-energy-food | 23 | **0** | ✓ | **0** | 11/2 | 生成器缺口 |
| burnout-quality | 23 | 2 | ✓ | 6 | 7/0 | 开放 |
| platform-ecosystem | 22 | 1 | ✓ | **1** | 4/2 | 生成器缺口 |
| world-mini | 21 | **0** | ✓ | **0** | 7/0 | 生成器缺口 |
| emergency-dept | 22 | 1 | ✓ | **1** | 5/0 | 生成器缺口 |
| credit-cycle | 22 | **0** | ✓ | **0** | 3/1 | 生成器缺口 |
| climate-policy | 21 | **0** | ✓ | **0** | 3/0 | 生成器缺口 |

**三个事实**：
1. 无一图 skew≥3——没有图该被剔除出可达目标
2. 六图上界 ≤1，四图上界 = **0**（拓扑上存在零交叉画法），全部精确解
3. 交付 vs 上界鸿沟：water-energy 差 11、world-mini 差 7——dense 缺口
   100% 是生成器缺口

**口径警示**（Claude 评审自带）：这是骨架经典交叉数；框尺寸/16 锚点/
行列/J2 形态使几何可达 ≥ cr，上界是乐观估计。但下界 ≤1 意味着 floor≤2
完全在拓扑可达范围内。

**Stage 3 第一卡定案**：**planarization 生成器**——上界计算过程给出的
拓扑画法直接转 placement 初始解（测量工具变身生成器），再走原生路由+
修复链+finalist 竞争。备选：cp-sat 多解池/FAS 变体、SA/LNS。

## 9.4 ChatGPT 路线图评审（2026-11-25，两处必须修正 + 执行序 v3）

**修正 1（Stage 1 结论过满）**：骨架变换的保交叉数等价性未证明（互惠对
几何上画两条弧、被剪枝的边仍在原图），骨架下界定位为**诊断指标**而非
原图数学下界。判决表修正表述：六图有 ≤1 的构造性拓扑上界（强证据）、
burnout 区间 [2,6] 未定、七图均无已证明拓扑障碍、原图几何可达性待验证。
判决表增补 reduction_validity / original_graph_gap 字段。

**修正 2（M1 坐标转换断层）**：保相对拓扑序 ≠ 保平面嵌入；只输出节点
坐标会让旧路由器重解全部边，丢掉插入顺序。采纳 **EmbeddingArtifact**
（rotation_system / face_structure / skeleton+inserted 边 / 交叉点 /
edge_corridors / generator_id / embedding_hash），两阶段分验（拓扑嵌入
恢复 / 几何适配），M1 验收加误差链三指标：C_embedding → C_normalized
→ C_delivered。

**其余采纳**：M2 拆 M2-A（DeliveredGeometry 单一舍入函数供
JSON/SVG/证书三消费方；测试半数舍入/负零/浮点格式化/极小曲率/ctrl 量化/
尺寸量化/序列化重解析）+ M2-B（Crossing 带稳定 event_id，OVERLAP 单独
建模不塞四类；性质测试六条）；缓存两级化（RouteCandidateCache +
PairwiseCrossingCache）+ 版本键（metric/router/quantization/obstacle）+
full_eval_equivalence 必须逐事件一致；M4 切片序插 DeliveredGeometry 为
②（LayoutState 内部态 ≠ DeliveredGeometry 交付态分离）；修复链 Stage
加 reads/writes 声明 + 保证四级（must_preserve 回滚 / should_improve 交
最终协议 / may_change / requires_revalidation）；语料计数修正（22 非
dense + 1 已认证 dense + 7 dense uncertified——我方"23 非 dense"实为
"23 非靶图"含 tourism，标签改）；FAS 语义警告（反馈环是 CLD 核心语义，
FAS 只做行分配工具、回边经外侧通道/弧线恢复）；偏好第一版 6-8 特征 +
同生成器/跨生成器两类比较分开；三长期指标（Generator Diversity =
生成器间最终节点序 Kendall tau 距离 / Final Evaluation Cost / Regression
Cost）；证书四内部状态（VALID_CERTIFIED / VALID_UNCERTIFIED /
INVALID_GEOMETRY / EVALUATION_INCONSISTENT——tourism 类归最后者）；
时间估算 = 原型时间 ≠ 验收时间。

**执行序 v3（最终）**：
M2-A DeliveredGeometry（复现 tourism + 0.04px 事故为测试，验收=量化
差异全可解释）→ M1-A Planarization 原型（EmbeddingArtifact 从第一天
在；M1 最终候选评价直接用 M2-A 口径，不二次迁移）→ M2-B Crossing
Registry → M3-A 增量缓存（先证等价）→ M3-B LNS（dense ≥3/8，非 dense
不回归）→ M4 切片（逐字节回归）→ M5/M6 独立。
"可以进入执行阶段。只做上述几项修订，不再开启新一轮大规模架构讨论。"

## 9.5 上游 stdraw 0.9.0 盘点与吸收计划（2026-11-25）

上游（`<user-home>/Projects/stdraw`，v0.9.0，fork 后独立演进）已实现：
**候选池管线**（candidate_contract/orchestrator/sources/selection/rank：
零评分权来源、预注册预算 MAX_TOTAL=12/每源 2、失败路径全定义、
v0.8.2 incumbent 兜底）、**planarization 候选源 M1-B**（删边集枚举
|D|≤2 主环保护 → 嵌入×外面枚举（Even-Tarjan st 编号 + 可视性表示）→
面约束画法（2px 整数网格）→ 双变体插回（A 交叉字典序 / B 环加权
J_cross）；v2 消融修正：构造卡高必须取评估口径 ctx——v1 全候选死于
gap 门的教训）、**降级契约 L0/L1/L2 草案**（witness 标记交叉 +
crossed-certified 等级）、**loop-reading 层**（环标签/环侧弧默认/@delay
+ 两硬门）、**lens-chain 模式**、**路由提速包**（精确下界剪枝 + 互惠
间距 memo + bbox 预检；byte-identical；golden 均值 1.63→0.99s）、
**golden archetype set**（8 原型 + CI phase M + 漂移登记）、
**aesthetic_score v1/v3**（AUC 筛选 + 正则 logistic + 人工下界，
M5 邻接）、**DSL/loops 修复**、打包修复。

**同类 bug 核查**（fork 继承，需同步）：DSL 三连（引号注释/转义/
自环重复边拒绝）+ loops 方向（2 项）——stdraw20 均在；routing 提速
包仅有局部版。

**对我方路线的影响**：
1. **M1-A 提速**：candidate_planar 构造链直接移植（含 planar.py 机械
   一并引入）；消融纪律照搬（删源对照 + 归因分记）
2. **启用规则适配**：上游=非平面核心；我方=生成器缺口探测（交付 vis >
   骨架上界）——我方 4/7 骨架平面，上游规则不会触发它们
3. **口径教训内置**：构造卡高 = 评估口径（ctx 参数化，v2 MAJOR-1）
4. **M4 片④参考实现**：orchestrator 权力边界/预算/失败路径/兜底模式
5. **M5 邻接资产**：aesthetic_score v3 与 preference_lab 同构，合并期
   是资产
6. **延后**：loop-reading 层 + lens-chain（产品特性，交付字节面大，
   研究基线会失效）→ 产品合并期

**分叉策略建议**：维持双分支 + 选择性吸收（0.8.1 同步先例）；不 rebase
（研究分支的分级/手工契约与上游候选池合并面太大，研究稳定后再定产品
合并点）。

## 10. M2-A.2 签核卡：交付锚点契约 + 路由器交付精度锚角门

**状态：已落地（提交 c76a81f，jacky 授权"按你推荐做"选 A）。**

**落地结果**：
- 事前普查 852 端点（23 图全量）0 剃刀边 → 字节安全构造性证明
  （角度仅以钳位亏缺进分数，余量 ≥0 候选分数零变化）
- gate-rerun5 vs syncbless：22/23 几何哈希恒等；1/23（housing-market，
  E/N 1.54）同级同带重排（certified_b→certified_b，vis 1→1）——剃刀
  候选在交付精度门下由次优上位，机制已明；8/23 证书值级差异
  （锚角细节值），delivered_wire_diff 判定全部 benign
  （"values only, no gate/grade shifts"）
- **jacky 裁定 2026-11-26：这条漂移接受**（并排渲染复核后，"按你
  推荐做"）——改前后的对比与几何基线追认见顶部切换点；零扰动门的
  BASE 已改指 gate-rerun5
- **LIMITS 事故闭合**：grade BEST rc=0（raw 20.0048/20.0022° 构造的
  锚点不再交付 19.9991°——路由器直接拒绝交付违例候选）
- 279 tests 全绿（LIMITS 契约三连恢复）

（原卡内容存档如下）

**契约已实现（stdraw/delivered.py + 测试 14/14 绿），引擎接线曾写好并
回退——单独接线会产生一个真实等级回归，需与生成侧修复绑定落地。**

**证据（全部可复现）**：
1. 接线实验（layout_auto 装配处 anchors = 交付端点）：冒烟图
   customer-service-erosion 完美——layout.json 唯一差异面 = anchors
   字段（634.62 → 634.6 类），证书逐字节一致，等级保持 certified_b。
   **30/30 基线图都存在 anchors ≠ points 端点的分歧**（实测最大
   0.05px，如 628.0360000000001 vs 628.0）——这是普遍内部不一致，
   不是怪例。
2. 金丝雀：examples/limits-to-growth 拒证。4 个端点
   （potential->rate / adopters->potential，**正是 0.04px 事故的原始
   边类**，check.py 门 4 注释里记着）原始锚角 ≥20.0° 仅 ±0.05px 余量，
   交付量化后 19.9x° → 诚实违例 → 桥接测试 3 个红
   （test_delivery_contract ×2 + test_auto_viewbox）。
3. 根因：路由器锚点门（惩罚 + 硬门散布在 routing.py 803/1050/1165/
   1700/2264/2390）全部在**原始坐标**上测量，交付舍入对短弦出发角的
   扰动可达 ±0.3°。路由器构造出"交付即违例"的锚点，测量侧如实报告——
   这是三层评价契约（roadmap §2）的正确行为，缺陷在生成侧。
4. 语料剃刀普查：gate-rerun3（锚点契约态）前 6 图证书 anchor_violations
   全 0——语料非 dense 侧大概率无剃刀边（普查未跑完即裁决回退，
   M2-A.2 落地时须跑完整 23 图普查）。

**修法选项（jacky 选）**：
- A（推荐）：路由器最终路线验收加交付精度锚角硬门——`_cert_angle_ok`
  已存在（routing.py:2366，注释明说 "the delivered gate is the
  certificate's"），改其测量为量化坐标 + 从诊断日志升格为最终候选
  验收过滤器。风险：全部语料重验证（锚点重选的漂移面）。
- B：路由器全部门判定点逐个量化（6 处），侵入大、漂移面不可控，不推荐。
- C：维持现状（原始锚点双真相），仅把契约写进文档——放弃 M2-A 的
  "一个几何"目标，不推荐。

**落地清单**：q 化 anchors（layout_auto 装配，注释里已留位）+
选项 A + 全量 pytest + 语料普查 + 零扰动门。预计一个标准卡日。

## 11. M1-A.2 签核卡：嵌入保持的 planarized finalist 评估（已落地）+
### 11b. 走廊感知路由（新卡，climate/platform 收益的真正所在）

**M1-A.2 状态：已落地（提交 c76a81f），但原诊断有误，修正如下。**

**修正后的机制**（落地时实测推翻了原卡诊断）：
- ~~"finalist 评估器跑 polish+anneal 无修复链"~~ —— 错。细读代码：
  `_delivered_defects` 早已跑完整交付管线（`_plan_routes` + 修复链 +
  gate_repair，早年手搓 shortcut 已被修正过）。
- 真凶：**polish/anneal 是行结构词汇表的 placement 搜索，跑在
  可见性布局上会擦掉平面嵌入**。修复 = `_skip_placement_search` 参数
  （planarized 家族跳过 placement 搜索；交付自洽——采纳的 finalist
  不会被主路径重抛光，因为 polish/退火在 portfolio 之前已跑过）。
- 实测：climate 的 planar 元组**不变**（(0,0,0,9,2)——polish 对它本
  是 no-op）；world-mini 翻认证保持；platform 不变。

**因此 climate 的 9 交叉真缺口 = 生产路由管线在纯位置输入下重解全部
边，丢失插入顺序与走廊结构**（外部评审修正 2 的预言精确兑现）：
- 可行性探针的 quick x0 来自裸 `Router.route_all`（无 er/lane 机制）
- 交付管线 `_plan_routes`（er 规则 + lane 机制）+ 修复链在同一嵌入上
  产出 9 交叉——不是路由器"算错"，是**走廊信息从未传给它**

**11b 走廊感知路由卡（新）**：EmbeddingArtifact 已落交付 meta
（edge_corridors 未导出——移植时 artifacts 里有列结构 RXe，补导出即可）；
路由器对 planarized 家族的边按走廊约束出线（竖直线 + 指定列），其余图
零触碰（触发门复用 dense-profile + planarized 采纳态）。这是 roadmap
M1-A 两阶段验收的相位②几何适配的正式实现，预计 climate/platform 的
planarized 收益（探针 0/2 交叉）在该卡兑现。立项材料：本节 + §11 原始
探针数据。

（原卡内容存档如下，诊断保留错误版本以存真）

**M1-A 已按最小切口交付（world-mini 翻认证 + dense 25% 达标 +
非 dense 零漂移），但 finalist 评估器的口径缺口限制了额外收益。**

**证据（climate-policy，w2-m1a-final 证书 mode trace 原文）**：
```
full-pipeline finalists: ... | chal-arc=(0,0,0,3,0) [胜，交付 vis 3]
layered-arc=(0,0,0,5,0) planar0-arc=(0,0,0,9,2) [败]
```
而可行性探针同候选 quick-score = (p0,c0,**x0**)（route_all + 修复链 +
gate_repair）。**机制**：可见性布局的干净画布依赖修复链（dense 图 66
端点 anchor_snap 把端点吸附到标准锚位）；finalist 评估器
（_delivered_defects）只跑 polish+anneal 不跑修复链 → planarized 在
评估画布上裸露 9 交叉。世界-mini 是运气好（其 route_all 画布本身就
近干净），platform 采纳后交付 vis 3 = 3（无增益）。

**同根性**：与 M2-A.2 完全同构——"决策画布 ≠ 交付画布"。roadmap §2
三层评价契约 + §9.4 ChatGPT 修正 2（M1 候选评价直接用 DeliveredGeometry
口径）+ M3-B repair-in-the-loop 的汇总入口。

**修法**：planarized 家族的 finalist 测量 = 完整主路径
（route_all + 修复链 + gate_repair + polish + anneal + joint_reroute
+ 热点）后重测——即 M3-B 的"搜索目标 = 快速修复链后的交叉数"。
注意 joint_reroute/热点在 champion 产生前不跑（现有 finalist 架构），
最小修 = 评估器对 planar 家族追加修复链 + gate_repair 段（flag 参数，
不影响 layered/challenger 既有字节）。预期：climate-policy 翻认证
（planarized x0 vs 现役 3）；water-energy/credit/emergency 可能仍是
负收益（探针 13/6/6），由严格改善采纳兜底。
**风险**：评估器口径变化 → planarized 家族采纳面扩大 → 每个采纳图
需交付级复核；不改 layered/challenger 路径 → 非 dense 零影响保持。

## 12. 夜间会话执行档案（2026-11-26 凌晨，存档）

- 第一动作清单按序执行完毕：258 全绿（28m43s）→ 语料门 23/23 PASS
  （gate-rerun2-syncbless 为重祝福产物，gate-rerun2 旧目录曾被污染
  重建）→ ②b audit 漂移验证（w0/tools/audit_old_vs_new.py，折叠模拟
  复现旧 neg 数，13/30 图全 VERIFIED）→ M2-A 开工。
- 并发事件：上会话残留进程 5 个（2 个 gate rerun、1 个 pytest、
  1 个 sync-diag、1 个 run_full_gates 属上游 worktree 不动），清理时
  发现其 agent 重试行为；jacky 睡前授权"按你推荐做"后执行了保护产物
  → 清场 → 接线的顺序。后续语料验证前应复查进程表。
- 提交链：0092006（模块+移植）→ e527ada（M2-A.1 接线）→
  fe6e5b7（M1-A 接线 + dense-profile 门）。
- 产出工具（w0/tools，workspace 侧不入库）：audit_old_vs_new.py、
  planar_probe.py、delivered_wire_diff.py。
- W2 数字（w2-m1a-final vs w2-hotspot2）：sparse 10/10；typical
  11/12（持平）；dense 2/8（+1，25% 北极星达标）；总 23/30（77%）。

## 13. 白天会话档案（2026-11-26 早，M2-A.2 + M1-A.2 落地）

- jacky 醒后授权"按你推荐做" → 两张签核卡当日落地（提交 c76a81f）
- **M2-A.2**：852 端点剃刀普查先证字节安全 → `_anchor_angle`/
  `_cert_angle_ok` 交付精度测量 + anchors 契约接线 → LIMITS 事故
  闭合（grade BEST rc=0）→ gate-rerun5：22/23 几何恒等，1/23
  （housing-market）同级同带重排（cb→cb，vis 1→1，机制=剃刀候选
  重排），8/23 证书值级差异全部 benign（delivered_wire_diff：
  "no gate/grade shifts"）
- **M1-A.2**：落地时推翻原卡诊断——finalist 评估器本就跑完整交付
  管线，真凶 = polish/anneal 擦掉平面嵌入 → `_skip_placement_search`
  （嵌入承载家族不跑 placement 搜索）→ 实测 climate planar 元组不变
  （polish 本是 no-op，9 交叉来自生产路由管线重解嵌入）；world-mini
  翻认证保持
- **新缺口定案 → 走廊感知路由卡（§11b）**：可见性嵌入的位置只进
  方式让生产路由器重解全部边；edge_corridors 约束路由（roadmap
  M1-A 相位②几何适配）是 climate/platform planarized 收益的真正所在
- 最终 W2（w2-m1a2-final，提交树 c76a81f）：sparse 10/10 + typical
  11/12 + dense 2/8 = **23/30（77%）**；world-mini certified_b(vis 0)
  保持；beer certified_b 保持；非 dense 几何门同 gate-rerun5 面
  （22 恒等 + housing 同级重排）；279 tests 全绿
- 基线指针更新：非 dense 字节级基线 = gate-rerun2-syncbless（M2-A.1
  面）；几何哈希 + 证书基线 = gate-rerun5（M2-A.2 面）；W2 表 =
  w2-m1a2-final
- **午后复核（z.code 状态会话，2026-11-26 14:10–14:30）**
  - jacky 裁定 housing-market 漂移**接受**（并排渲染复核，见顶部
    切换点）；`w0/tools/zero_perturbation_gate.py` 的 BASE 由
    w2-hotspot2 改指 gate-rerun5——对 w2-m1a2-final 判 PASS 23/23，
    对 w2-m1a-final（旧代码）仍报 housing DRIFT，门没有失敏
  - **W2 的 elapsed 读数受机器负载污染**：w2-m1a2-final 逐图合计
    3h18m，w2-m1a-final 为 2h02m（中位 1.81×，26/30 图 ≥1.5×），
    **不是代码变慢**。同机交替计时 3 轮（机器负载 56–65%）：
    rural-migration 旧 48.3s / 新 50.2s，tech-debt 旧 59.1s /
    新 61.9s——差 4–5%，在同一侧三轮的波动内；旧代码自身也比
    夜间读数慢 1.8×。跨时段的 elapsed 不可比，长验证挑空闲时段
    跑。耗时长的图未重测。
  - 小瑕疵（不急）：housing-market 的画布为 expect→spec 的弧在顶部
    多留了 80px——`_edge_geom_bounds`（layout_auto.py ~3364）把弧的
    ctrl 点计入外沿（注释自述"conservative"），而这条弧的实际曲线
    峰并没有高过顶行，于是顶部空出一条带、整图缩小约 14%
