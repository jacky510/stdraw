# stdraw20 · W1 门语义重设计 + ortho 配方退役（落地记录）

> 任务书：`stdraw20_统一流水线升级任务书_v2.5.md` W1 卡（K4）。
> 拍板口径（jacky 2026-11-12，「按推荐继续做」）：① 字节门取方案 a（分文件硬门 +
> 证书预期差异清单）；② ortho 配方并入本卡硬退役；③ 泄漏门卫生修复保留为独立
> 提交；W6 前提问题留到 W6 开卡用数据定。
> 基座：`stdraw20` 分支，承 W0 报告（docs/stdraw20-w0-verification.md）。

---

## 1. 提交清单

| 提交 | 内容 |
|---|---|
| chore(hygiene) `4459108` | 3 个文件的注释/文档文本里内部卡号与本机路径改写，泄漏门恢复原生通过（W0 §5.1） |
| feat(retire) `3485631` | ortho-v1 全竖直配方退役（W0 §5.4）：CLI 只收 `--recipe auto`；删 `planar.py`、v1 `certificate()`、`scene_from_planar`、render 的 ortho 模板、delivery 的 strip 路径；CI 相位 A 与 `tests/baselines/` 两 pin 退役。验证：59 图 7 文件零漂移 + pytest 170 绿 + ci_checks 全绿 |
| feat(cert) `2868b84` | K4 门语义：`hard_ok_core` / `hard_ok_best` 拆分、分级窗口、`certified_b` / `c`、`schema_version: 2`、RED 探针、second 残留引用清理、sweep 工具 rc=1 记哈希修正 |
| chore(ci) `089aa75` | CI grade 白名单收紧 + demos 证书重锚（K4 要求的「基线单独一次提交」） |

## 2. ortho 退役（验证结论）

auto 路径逐字节不受影响：A 档 59 图对纯净基座腿 **7 个产物文件全同（ZERO-DRIFT）**；
pytest 170 passed；ci_checks 全相位通过。`--recipe ortho` 现由 argparse 明确拒绝
（`invalid choice: 'ortho' (choose from auto)`），有测试锁定。

second 的唯一活体在 v1 `certificate()`，随退役整体消失——K4「删 second」的代码
部分由此完成；其余消费面（CI 白名单、compare_solver、test_visual_crossings）在
K4 提交内清理。

## 3. K4 门语义实现

### 3.1 拆分（`stdraw/metrics.py` `certificate_auto`）

| 名称 | 构成 | 用途 |
|---|---|---|
| `hard_ok_core` | 各布局模式分支门 + `anchors_standard` | 几何事实门（不含可视交叉） |
| `hard_ok_best` | `hard_ok_core` + `visual_crossings_zero` | 金标准；与拆分前的 `hard_ok` 真值逐一相同 |

模块常量：`JOINT_THRESHOLD = 10`、`GRADED_N_MAX = 20`、
`CERTIFIED_B_MAX_VISUAL = 2`、`SCHEMA_VERSION = 2`。

### 3.2 评级判定（自上而下，先中先得）

| 序 | 条件 | grade |
|---|---|---|
| 1 | crossings == 0 且 hard_ok_best 且 dual_ok | `best`（语义、note 文字均不变） |
| 2 | 非 dual_ok（路由理论对数 ≠ 交付几何复检数） | `uncertified`（拒发证，不变） |
| 3 | 窗口内 且 hard_ok_core 且 fan 可视交叉 == 0 且 可视交叉 ≤ 2 | `certified_b` |
| 4 | 窗口内 且 hard_ok_core | `c` |
| 5 | 其余 | `uncertified`（note 文字不变） |

窗口 = `JOINT_THRESHOLD < n <= GRADED_N_MAX`（默认 11–20）。窗口外（n ≤ 10 或
n > 20）只有 `best` / `uncertified`，与改前逐字节同语义。门字典 `gates` 未增删任何
键（≤10 的门元组不变）。

### 3.3 证书 schema

- 顶层首键 `"schema_version": 2`；`grade_note` 之后新增 `"joint_threshold": 10`
  （证书自解释窗口开关，供 W9 的 8/10/12 对比溯源）。
- `certified_b` 的 note 写明：几何硬门全过、可视交叉数、无扇形 X、交叉坐标在
  `metrics.visual_crossing_details`、布局与走线是启发式结果而非模型级最优证明。
- grade 枚举现为 `best` / `certified_b` / `c` / `uncertified`；旧值未动。仓内
  reader（`render.py` 印章样式）对非 best 一律按 muted 处理，即未知等级 fail-closed。

## 4. RED 判别力探针（`tests/test_certified_grades.py`，12 例）

场景均为手工构造（不经布局与路由），端点落标准 16 锚，直接钉评级数学。
「K4 前」一列是同一场景在改造前代码上的实测，即 RED 态留档。

| 场景 | n | 核心门 | 可视交叉 / 扇形 | K4 前 | K4 后 | 判别含义 |
|---|---|---|---|---|---|---|
| 6×2 网格 1 个 X | 12 | 全过 | 1 / 0 | uncertified | **certified_b** | B 可达 |
| 6×2 网格 2 个 X | 12 | 全过 | 2 / 0 | uncertified | **certified_b** | 预算边界含 2 |
| 6×2 网格 3 个 X | 12 | 全过 | 3 / 0 | uncertified | **c** | 超预算即拒 B |
| 4×3 网格 扇形 X | 12 | 全过 | 1 / 1 | uncertified | **c** | 扇形 X 拒 B |
| 6×2 网格 弦穿他框 | 12 | box_press/clearance 挂 | 0 / 0 | uncertified | uncertified | 几何门挂即无中间档 |
| 6×2 网格 1 个 X + 双口径不一致 | 12 | 全过 | 1 / 0 | uncertified | uncertified | 拒发证优先 |
| 4×2 网格 1 个 X | 8 | 全过 | 1 / 0 | uncertified | uncertified | 窗口下沿关闭 |
| 7×3 网格 1 个 X | 21 | 全过 | 1 / 0 | uncertified | uncertified | 窗口上沿关闭 |
| 6×2 网格 无交叉 | 12 | 全过 | 0 / 0 | best | best | 窗口内 best 仍可冲 |

另 3 例：`JOINT_THRESHOLD` 调到 12 时同一 12 节点场景回落 uncertified（显式开关）；
schema 字段与首键位置；任何场景不再产出已退役的 `second`。

## 5. 验证（方案 a，全部实测）

- **pytest**：182 passed / 1 skipped（安静机 1283s；此前在三路并行验证下
  `test_scalability` 的 300s 墙钟门闪过一次，单独复跑与 ci_checks 相位 E 同测
  均绿——负载闪烁，非语义回归）。
- **ci_checks**：全相位绿（泄漏门原生通过；相位 I demos 新鲜度在本卡重锚后
  通过；负载下总耗时 2521.6s，其中 E 相位 1039.7s）。
- **59 图预期差异对拍**（磁盘直读全码，含 rc=1 图）：
  - 5 类硬门文件（layout.json / graph.json / graph.cld / loops_audit.json /
    geometry_report.json）**全部 59 张逐字节相同**——门语义改造零布局字节影响；
  - certificate.json 全 59 张恰好多两个 schema 键，其余键与键序全部一致；
  - grade 变化 1 张且在窗口内：`random-n20-i11` uncertified → `c`（与离线
    预演一致）；demo-2d.html 仅该图随 grade 变化，其余 58 张字节不变。
  - RESULT: **EXPECTED-DIFF ONLY (PASS)**。
- **对拍工具口径修正**（随 ③ 提交）：`sweep_tiers.py` 此前只给 rc=0 的图记
  文件哈希——random n20 全家（20 张）+ n10 两张共 **22/59 张历来在字节门外**，
  历史「ZERO-DRIFT」对它们是空洞的（W0 报告 §4.4 的「413 个哈希全同」按此
  更正为实拍 259 个、其余为空集相等）。工具已改为 rc≠TIMEOUT 一律记哈希；
  对旧格式腿的比较用磁盘直读对拍器补覆盖。W1 起换锚新基线腿（全码索引）。

## 6. random 族在新语义下的分布（W2 基线预告，腿实测印证）

| 族 | 图数 | best | certified_b | c | uncertified | 备注 |
|---|---|---|---|---|---|---|
| random n20（11–20 窗口内） | 20 | 0 | **0** | 1（i11） | 19（含 2 张双口径不一致拒证） | 可视交叉 18–52/图，B 预算（≤2）结构性不可达 |
| random n10（窗口外，n=10） | 20 | 0 | — | — | 20 | 11/20 核心门全过；其中 6 张可视交叉 ≤2 且无扇形 X |

- **n20 的 certified-B 基线 = 0/20**：随机稠密图（E/N=1.6）交叉数远超预算，
  与引擎质量无关，是语料性质——北极星在 random 族上从零起跳。
- **W9 素材（jt=8 预演）**：n10 中 i00/i04/i05/i14/i17/i18 六张若
  `JOINT_THRESHOLD=8` 即为 certified_b（核心门全过 + 可视交叉 ≤2 + 无扇 X）。
  8/10/12 对比时按此清单复核。

## 7. 留给后续卡的事项

- **W9 发布面**（需 jacky 在场）：README 双语 grade 表（`second` 行 → `certified_b` /
  `c`）与功能/CLI 表的 ortho 条目、`docs/layout-modes*.md` 分级叙述、AGENTS.md
  Part Two 第 4 项与 Limitations、`skills/stdraw/SKILL.md`；`benchmarks/REPORT.md`
  的 stdraw·ortho 行属已发布数字，按仓规只加历史注记。
- **对拍基线换锚**：本卡之后证书字节以新 schema 为准，W2 起各卡的「改前腿」
  改用本卡腿（仓外 `w0/legs/w1-k4`），全文件 sha 对拍恢复为硬门。
- `themes.py` 的 `leader_line` / `line` 两个 token 仅 ortho 模板用过，现为无引用
  数据键，留待发布面收口时一并清理。
