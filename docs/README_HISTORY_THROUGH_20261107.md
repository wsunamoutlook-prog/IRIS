# DM Discovery — amplitude-first scattering

## A/C 无效提案跳过修复（2026-11-06）

SM200 现对已收到、可确认无评分的格式/结构错误保留调用记账并继续下一轮，
向模型提供错误反馈；已知数值未解点继续跳过。允许完整 JSON 代码块外有
说明文字，不改参数、物理约束或评分。303 项相关回归在本地和集群均通过；
物理源码、输入和环境未变，1976 项完整物理验证有明确来源地复用。
11 月 7 日补充支持完整裸 JSON 前后的说明文字和空标签，保持参数及原有物理
校验不变；327 项本地及 327 项集群相关检查通过。当前部署为
`project_proposal_skip2 / proposal_skip_campaign2`。A8518147/C8518148 各分配
8 核，已确认从旧 A26/C16 断点恢复实际计算，历史与预算完整保留。
A22/C15 无效提案均已自动跳过，未拖停后续搜索；C15 不重算或退款。
11 月 7 日 03:59 EST 按用户要求停止主动监控，集群作业保留运行。
最近实查时间、进度和结果见[集群状态](docs/AC_SM200_CLUSTER_STATUS_20261103.md)。
详见[修复报告](docs/AC_SM200_PROPOSAL_SKIP_REPORT_20261106.md)。

## A/C 数值未解决点跳过修复（2026-11-05）

当前 SM200 运行控制统一跳过各 evaluator 阶段已记录、无评分的
`numerical_unresolved`，覆盖振幅前置检查、unitarity、拟合、似然诊断及
SM/背景路径，保留失败诊断和全部预算记账。282 项相关回归通过。
修复已部署到 `project_numerical_skip1 / numerical_skip_campaign1`；验证
作业 8408004 已通过 1976 项全量测试、282 项相关回归、全部物理对照和
断点迁移预检。11 月 5 日 16:15 EST 实查 A/C 8408005/8408006 均 RUNNING，
已从 A12/C8 恢复，当前分别计算 A14/C9；原 A11 两个数值点已按新规则跳过。
详见[修复报告](docs/AC_SM200_NUMERICAL_SKIP_REPORT_20261105.md)。

## A 的结构选择修正（2026-11-02）

后续 A 使用 `cluster/a_agent_structure.py` 的显式新协议：agent 选择振幅
结构和一个参数种子，DE 在该结构内使用每组 400 点预算。用户选定先完成
54 个类别的覆盖（spin × 散射分支 × 局域/纯 pole/混合及单/多项划分），
随后允许偏好分配，并保留至少 25% 轮次用于结构探索。程序约束探索类别，
不预先固定具体振幅项和阶数；类别覆盖不等于穷尽理论或物理排除。

已完成的 `a_de400_20261030.py` 是历史**固定结构对照**，不能把它的结果
重新标为自适应结构搜索，也不能用新协议续写其断点。新入口必须显式传入
`coverage_detail="54"` 和新的获准预算。物理 evaluator 仍为 0.28.2；本次
代码修正没有提交新集群作业或恢复自动监控。验证状态与部署前要求见
[修正目标](docs/A_AGENT_STRUCTURE_GOAL_20261102.md)及
[修正记录](docs/A_AGENT_STRUCTURE_REPORT_20261102.md)。

## C 的结构选择修正（2026-11-02）

新入口 `cluster/c_agent_structure.py` 使用独立的 `agent_structure_c_v1`
协议，与新 A 共用 54 类覆盖及至少 25% 结构探索。探索轮只限定类别，
具体 spin/分支（在当轮可选类别内）、项、阶数和 pole 由 agent 选择；
覆盖后可以偏向或显式回访已有结构，不要求穷尽全局组合。

每组保持 **750 个 LLM 显式不同参数点＋250 个程序宽探索点**，共 1000 点，
不接 DE，不给批内反馈，不替模型补足缺失点。无效提案记账后暂停，恢复时
也不会自动重试。完整诊断、错误摘要和既有记忆选择规则保留。

这是新的可选协议；旧 C 的 frontier/固定结构结果及预算原样保留，不能
直接套用新协议续写旧断点。本次仅实现与离线验证，未启动付费搜索、提交
集群作业或恢复监控。详见[目标](docs/C_AGENT_STRUCTURE_GOAL_20261102.md)和
[修正记录](docs/C_AGENT_STRUCTURE_REPORT_20261102.md)。

## 当前入口：三自旋 A/B/C/D，C 为主（2026-10-27）

本地 evaluator 为 `0.28.0`。使用 `python -m dm_discovery.multi_spin_search`，
默认 C / offline mock；C 联合提出结构和系数，B 为 agent 参数种子＋DE，
A 为单个种子＋DE，D 为无 memory 随机＋DE。四组统一按 q 优化。
起步 72 提案三个自旋各 24 个等预算分配，之后 B/C 可依据评分证据调权，
每四个提案仍保留一个均衡探索提案。共享至多 8 CPU，默认每提案 100 点。

新增有限 scalar t-channel pole 搜索：默认 `--interaction-space contact_pole`，
包含纯 contact、纯 pole 及相干混合振幅；`--interaction-space contact` 保留旧对照。
最多两个标量媒介，精确保留 `1/(M^2-t)`，其质量按 0.01–1000 GeV 对数参数化。
该范围是构造范围，不保证所有轻媒介点能通过现有有限角动量数值检查；数值未解点
不能算作物理排除。没有新增 loop、一般矢量媒介或全 UV 模型。
见[目标](docs/THREE_SPIN_POLE_GOALS_20261027.md)及
[参数、范围与运行说明](docs/THREE_SPIN_POLE_RUN_20261027.md)。
本地基准、固定点评分和轻媒介数值缺口见
[pole 验证报告](docs/THREE_SPIN_POLE_REPORT_20261027.md)。
物理搜索额外要求当前源码的独立 pole 基准证书。旧断点与旧分数不迁入新合约。

已接入公开 NEST EFT2024 产额/涨落参数，相关信号与背景模板同时更新。
这是新的 conditional moment recast，**尚未复现官方极端 ER 尾部或完整
选后二维 likelihood**。旧模板、排名和运行中的集群任务保留；不同响应
版本的 q 不能直接混排。本次未启动新的付费 API 搜索或集群作业。

详细有限构造范围、参数、运行命令和响应局限见
[三自旋运行说明](docs/ABCD_THREE_SPIN_RUN_20261025.md)及
[本轮目标](docs/ABCD_THREE_SPIN_GOALS_20261025.md)。
测试记录、新旧响应固定模型对照和未解决的尾部缺口见
[本轮报告](docs/ABCD_THREE_SPIN_REPORT_20261025.md)。
`logs/validation_summary.json` 保存实际最近一次全项目验证状态；历史测试
数量、旧配置及旧任务状态不能替代当前检查。

2026-10-25 非高斯响应校核：`benchmarks/lz_non_gaussian_20261025/`
保留 EFT2024 重组分布、独立 NEST 抽样和官方 Fig.2 的校准带对照。
这是隔离的诊断分支，尚未提升为搜索默认响应。CDF 等效 z、分位宽度距离和
论文的带内“sigma”必须分别报告；在定义未确认前，不再使用两者直接相减的
0.5-sigma 判据。目标及运行边界见
[响应校核目标](docs/LZ_NON_GAUSSIAN_RESPONSE_GOALS_20261025.md)。
[响应校核报告](docs/LZ_NON_GAUSSIAN_RESPONSE_REPORT_20261025.md)记录24项focused
测试、300万次上游模拟及条件固定模型对照。新分支中心带宽仍有差异，整个
science样本的拟合反而变差；固定O1/D14的q降低不能解释成新的官方物理结论。
必须先解决选后ER形状/配置的差异，再决定是否替换生产响应。

## 以下为 2026-10-19 及更早的历史记录

2026-10-19 本地更新：统一 agent 的 spin 0、1/2、1 入射质量范围为 **1 GeV–100 TeV**；
新提案的质量 DE 坐标必须为 `log10(mass_GeV)`。默认 mock 的通用三自旋分支也使用
全区间对数坐标；注册 Higgsino 寿命分支保留原适用范围。这是搜索范围，不是热丰度或
全通道 unitarity 认证。[目标](docs/MASS_DOMAIN_LOG_GOALS_20261019.md)与
[验证报告](docs/MASS_DOMAIN_LOG_REPORT_20261019.md)。
已完成 28 轮的真实 API 集群任务继续暂停，保留旧源码/范围/断点，尚未部署或续跑此更新。

质量分裂候选范围为 **−200 MeV 至 +1 MeV**；弹性点单独处理，吸热分支随试探质量
限制在氙靶晕速度运动学阈值内，放热分支用 `asinh(delta_keV / 1 keV)` 搜索。
该范围不代表全部可评分；超出已验证的 NR、核响应或寿命范围时明确返回不支持。
详见[质量分裂范围与验证报告](docs/SPLITTING_DOMAIN_REPORT_20261019.md)。

下一轮配置为 [`configs/unified_live500_de500_sol61_20261019.json`](configs/unified_live500_de500_sol61_20261019.json)：
每个连续参数提案最多 **500 次 DE 评估**（25 个种群成员，初始种群加 19 代）；
500 个提案最多 250000 次 DE 评估，API 上限仍为 500 次。
Agent 接收参数边界、优化进度和失败原因反馈，选择下一轮参数子集、范围及初值。
[反馈验证](docs/AGENT_DE_PARAMETER_REPORT_20261019.md)和[预算说明](docs/DE500_BUDGET_20261019.md)
记录适用范围。旧集群脚本仍引用历史配置；新配置需要新运行目录及当前源码验证，尚未启动。

另已加入真正按 DE 参数点并行的
[`unified_live500_de500_parallel8_sol61_20261019.json`](configs/unified_live500_de500_parallel8_sol61_20261019.json)：
最多 8 个完整物理评分同时计算，使用 deferred 整代更新、单一记账/反馈协调进程和
只读共享响应数组，500 次评估预算不变。它不同于此前仅并行 unitarity 能量点的适配器。
集群入口为 `cluster/de_parallel8.sbatch`（8 CPU、32 GiB）；
[执行与验证说明](docs/DE_PARALLEL8_USAGE_20261019.md)。该入口尚未提交，旧任务继续暂停。

新增至少 25% 探索的最新配置为
[`unified_live500_de500_explore25_parallel8_sol61_20261019.json`](configs/unified_live500_de500_explore25_parallel8_sol61_20261019.json)。
8 CPU 动态共用，每四个提案至少一个探索；重复探索不计入合格配额，下一轮继续补齐。
其余轮次按排名加权选择高分结构，再用 DE 优化。记录新结构、新质量/分裂区域及实际评估数，
不因新颖性额外加分。
[配额、去重范围与使用说明](docs/EXPLORATION_QUOTA_USAGE_20261019.md)。

最新准备的配置为
[`unified_live500_freflect20_explore25_parallel8_sol61_20261019.json`](configs/unified_live500_freflect20_explore25_parallel8_sol61_20261019.json)：
每完成 20 轮，下一次提案可附带一个 F 函数族建议，也可不提。原生函数的关联参数构造
经过编译器核查及种子匹配/unitarity 检查后注册，后续 DE 保留关联；未知解析原语仍待支持，
不伪造评分。25% 探索配额、500 次 API 上限、原数据和背景不变。
新集群入口默认引用此配置，但没有提交或续跑。
见[目标](docs/F_FAMILY_REFLECTION_GOALS_20261019.md)和
[函数族规则、验证范围与使用说明](docs/F_FAMILY_REFLECTION_USAGE_20261019.md)，
以及[实现与最终验证报告](docs/F_FAMILY_REFLECTION_REPORT_20261019.md)。

当前本地 evaluator 合约为 `0.21.3`（2026-10-19）。massive spin-0、spin-1/2、spin-1
已在明确声明的子空间接通振幅、NR 匹配、核反冲、探测器响应和条件 LZ 似然；
三者作为替代假设分别拟合。新增 spin-1 包含全部三个物理极化，generic 振幅坐标数为 36，
但坐标完备不等于所有方向都有核匹配和实验评分。最新版本扩展了五类单核子流、
rank≤2 响应与部分 pole/loop 构造；精确支持范围和未解决项见下列报告，不能称为全理论空间已完成。

新增统一 LangGraph 闭环：三种自旋的振幅提案 → DE → 寿命/入射占比与
物理检查 → 同一套最新背景似然 → reward/反馈 → 下一轮。SQLite 支持跨进程恢复；
Responses API 接口采用显式 opt-in。旧源码的真实 API 集群任务已运行 28 轮后暂停；
上述新范围、参数反馈和 DE 预算尚未用于真实 API 搜索。

最新检查将有限能区的 unitarity 作为硬约束：物理失败、数值未解决和不支持的
物理均不进入排名，并把原因传回 memory。真实 API 接入前使用 `unified-preflight`
核验环境和输入；API 超时/报错停止，不自动重试，长历史使用保留完整哈希的有界摘要。
启动预检不调用 API；旧任务的真实 API 调用记录不等于新配置已验证或搜索已收敛。

反馈现含完整 2,869 个 bin 的观测/预测、Poisson deviance 残差与逐 bin 的
likelihood 改善/恶化，辅助约束单独计入并重建总 q。三种 spin 共用搜索历史；
反馈不改变评分或背景。原精度数组留在不可变产物，下一轮接收显式舍入的完整数组。
新配置使用 300 kB 上下文预算，不能把残差当显著性或独立验证。

- [硬约束能区、耦合通道与验证范围](docs/UNITARITY_HARD_GATE_REPORT_20261018.md)
- [Agent 整条链路接入审计](docs/AGENT_READINESS_REPORT_20261018.md)
- [二维反馈目标与冻结范围](docs/BIN_FEEDBACK_GOALS_20261018.md)
- [二维反馈、六轮混合 mock 与逐 bin 验证报告](docs/BIN_FEEDBACK_REPORT_20261018.md)

固定质量扫描已完成 36 个质量/自旋单元：50–5000 GeV，三种自旋分别优化质量分裂
与有限 F 系数，并 profile 同一套背景参数。数据和背景版本保持不变。本轮仅扫描此前
胜出的 P / SP / I×P 振幅族及线性 t dressing，不代表全部自旋基底或任意 F。
网格内最佳点在 750 GeV，但 500–5000 GeV 的最佳 q 差别仅约 0.131，呈现宽的条件退化带；
这不是质量测量、置信区间或连续参数的全局最优证明。39 次原始优化器对照全部通过，
最大 |delta q| 为 4.21e-9；完整 36 单元复用检查没有新增物理调用。独立调用账本见报告。

- [质量扫描目标与固定搜索范围](docs/MASS_PROFILE_GOALS_20261018.md)
- [质量扫描结果、数值复核与适用范围](docs/MASS_PROFILE_REPORT_20261018.md)
- [质量扫描独立优化器检查与验证方案](docs/MASS_PROFILE_VERIFICATION_20261018.md)
- [每种自旋 20 轮有限搜索报告](docs/ASSISTANT_60_ROUND_REPORT_20261018.md)

本轮入口：

- [统一 LangGraph 目标](docs/LANGGRAPH_UNIFIED_AGENT_GOALS_20261018.md)
- [运行、断点恢复与 API 接口说明](docs/LANGGRAPH_UNIFIED_AGENT_USAGE_20261018.md)
- [统一闭环交付报告](docs/LANGGRAPH_UNIFIED_AGENT_REPORT_20261018.md)
- [上一轮寿命、占比与 F 数值可靠性报告](docs/POPULATION_RELIABILITY_REPORT_20261018.md)

- [目标和冻结输入](docs/THREE_SPIN_EXTENSION_GOALS_20261017.md)
- [三自旋扩展的振幅、匹配及验证范围](docs/THREE_SPIN_EXTENSION_PHYSICS_20261017.md)
- [三自旋有限搜索报告、参数与验证证据](benchmarks/three_spin_extension_delivery_final_20261017/REPORT.md)
- [当前技术 note 的 LaTeX 主文件](docs/AImplitude_Technical_Note_20261016/main.tex)（目录名保留，已补充质量和质量分裂范围）

当前源码的完整回归为 **1293 passed / 0 failed / 0 skipped**，包含原有 500 轮 mock 闭环。
F 函数族机制另完成 65 轮八进程/串行/恢复重放：17 个探索、48 个利用，注册一个关联函数族，
实际使用 7 次，并覆盖待支持和不提出分支；评估与反馈精确一致。这些重放使用数学测试目标，
没有真实 API 调用或实验拟合。当前验证与离线预检证据位于
`logs/f_family_reflection_20261019/summary.json`。
上一轮的[探索配额报告](docs/EXPLORATION_QUOTA_REPORT_20261019.md)及
`logs/exploration_quota_20261019/summary.json` 保留当时的 500 槽配额和 20 轮重放证据。
此前的[并行验证报告](docs/DE_PARALLEL8_REPORT_20261019.md)记录三种自旋固定点的串并行精确一致性，
以及 8 点一批的本机冷启动 3.25 倍、已初始化 5.15 倍提速；这不是整场搜索的速度保证。
此前执行层的源码、数据与性能证据保留在 `logs/de_parallel8_20261019/summary.json`。
LZ 仍为 **approximate_recast**，`global_pvalue=null`；并行不构成新的物理验证或发现。
有限 DE 预算下的最佳候选不等于已证明的全局最优。历史结果与源码快照保留。

```bash
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python -m dm_discovery unified-preflight --config configs/unified_agent_mock_20261018.json
.venv/bin/python benchmarks/irreducible_reference_20261017.py --output benchmarks/irreducible_reference_next
```

## 仓库与环境

本仓库保留源码、测试、配置、公开数据及其来源/哈希、第三方软件许可、研究说明、
LaTeX 源文件和插图、历史运行与源码快照。历史结果保持原样；其中记录的旧绝对路径
仅是运行溯源信息，不能直接当作新机器的路径。旧打包 ZIP/PDF 也不保证与最新 note 源文件同步。
三自旋汇总目录的 20 个目录链接已改为相对路径，链接目标与研究结果不变，便于在其他机器打开。

`.venv/`、`.venv-wimpydd/`、`.runtime/`、`cache/`、`tmp/`、临时编译文件及凭据
不纳入 Git；建立仓库不会删除这些本地文件。虚拟环境不是可跨机器复制的安装包，
新机器需按下方锁定依赖重建。GitHub 仓库默认保持私有；没有为第三方材料重新授予许可。

约 296 MiB 的原始中子数据 ZIP 使用 **Git LFS**。克隆后先运行：

```bash
git lfs install --local
git lfs pull
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m pip install --no-build-isolation --no-deps -e .
python3.10 -m venv .venv-wimpydd
.venv-wimpydd/bin/python -m pip install -r requirements-wimpydd.lock
.venv/bin/python -m dm_discovery doctor
```

需要预先安装 Git LFS、Python 3.12 与 Python 3.10。归档后端和特定扩展还需遵守对应
报告的依赖与输入说明；仅安装主环境不代表每个历史 benchmark 均可直接重跑。
未通过正式 validator 前不要启动扫描。创建 Git 仓库不新增物理验证，也不改变历史测试结果。

以下保留 v0.4 的原始说明和命令，**其中“当前”、测试数和功能状态均指当时版本**，
不代表上方当前版本的能力清单。具体科学主张应以相应运行的版本、输入哈希和范围说明为准。

## 历史说明：deterministic pipeline v0.4

已经实现受控模型到解析振幅/NR 匹配、核响应、能谱、合成探测器、似然及有限搜索的计算链，新增一个固定 d5 Dirac Higgs portal 和连续联合物理拟合。主物理搜索仍为 **synthetic_test**；另外完成了 XENON1T 公开固定模板的 **approximate_recast**。完整 LZ 复现仍 blocked。

当前结果见 [第五轮报告](FIFTH_ROUND_REPORT.md)、[能力矩阵](capability_matrix.csv) 和 [逐点基准](benchmark_comparison.csv)。256项完整回归通过；独立物理比较、固定实验模板限制、SM前向链和联合物理拟合分别留档，不能互相替代。历史237项及141份拟合产物已按实际ID复核。接口与范围见 [计算链设计](docs/DETERMINISTIC_PIPELINE.md)、[物理约定](docs/PHYSICS.md) 和 [资料清单](docs/DATA_HANDOFF_CHECKLIST.md)。

## 运行

```bash
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
.venv/bin/python -m dm_discovery doctor
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml

# 单个 AA 核子模型：逐阶段计算并保存内容哈希
.venv/bin/python -m dm_discovery evaluate --model configs/models/axial_nucleon.json --config configs/expanded_xe129.yaml

# 纯 Xe-129 注入、纯 Xe-131 背景基准：各 15 个候选
.venv/bin/python -m dm_discovery scan --config configs/expanded_xe129.yaml
.venv/bin/python -m dm_discovery scan --config configs/expanded_xe131.yaml

# 独立有符号 p/n 耦合拟合
.venv/bin/python -m dm_discovery scan --config configs/expanded_couplings.yaml

# 20 份背景模拟数据，每份重跑整个声明的有限搜索
.venv/bin/python -m dm_discovery calibrate-search --config configs/search_calibration.yaml

# 独立的双样本统计组件：共享 nuisance、相关高斯辅助观测
.venv/bin/python -m dm_discovery joint-profile --config configs/joint_synthetic.yaml

# 一个实际SM规范不变模型的完整前向链
.venv/bin/python -m dm_discovery portal-evaluate --model configs/models/higgs_portal_d5.json --config configs/round5_portal.yaml

# 两个互斥合成样本，连续拟合上游C，最多60次物理调用
.venv/bin/python -m dm_discovery joint-physical-fit --config configs/round5_joint_physical.yaml
```

上述本地命令无需 API key、GPU 或付费许可证。`agent` 仍运行 grammar_random，没有真实 LLM 或自适应提案闭环。XENON参考包另外需要 `.runtime/xenon-benchmark` 中锁定的 tqdm 4.67.1，安装记录保留在第五轮日志。

保留的 Helm 天然氙低能基准：`scan --config configs/smoke.yaml`。该后端继续只支持 O1/O11 与特殊 O1 非弹性通道，不因新后端存在而静默切换。

## 数据审计与实验门槛

```bash
.venv/bin/python -m dm_discovery audit-data
.venv/bin/python -m dm_discovery reproduce --config configs/reference.yaml
# 拿到官方 ZIP/tar 后，只读盘点（用实际文件路径替换）
.venv/bin/python -m dm_discovery inspect-release --archive /path/to/official-release.zip
```

`reproduce` 当前正确返回退出码 2 和 blocked。数据包盘点不等于身份、响应或似然已验证，也不会自动启用实验拟合。

## 结果和复现

每次扫描在 `runs/synthetic_test/<run_id>/` 创建独立目录，包含背景-only 的排名、全部参数评估、失败与约束覆盖表、不可变 attempt、最佳点阶段产物、诊断图、运行清单和源码 ZIP 快照。单点评估在 `evaluations/synthetic_test/`，完整搜索模拟试验在 `calibrations/synthetic_test/`，独立的联合似然测试在 `joint_runs/synthetic_test/`。

```bash
.venv/bin/python -m dm_discovery scan --config configs/expanded_xe129.yaml --resume <run_id>
.venv/bin/python -m dm_discovery report --run-id <run_id>
```

恢复要求原始配置和源码指纹一致，跳过已提交 attempt，未完成 attempt 保留既有最佳有效点并用剩余预算重新优化；不是恢复优化器内部迭代状态。调用前先写预算账本，完成后另存参数记录，中断但未返回的调用仍计入预算。截断账本、SQLite/JSON 不一致或损坏的源码快照会停止恢复，保留文件供检查。源码指纹包含依赖声明和 lock 文件；仍需使用相同已安装环境。共享核响应缓存会等待正在构建它的任务；同一 run 仍拒绝两个进程同时写入。

旧版本报告可直接阅读；当前代码会拒绝重新生成源码、evaluator 或 likelihood 版本不同的旧报告。请使用对应源码快照和环境复现历史运行。

主拟合的墙钟超时在 evaluator 调用边界检查，不能强制中断一次卡死的本地 C 调用。旧 WimPyDD 的导出工作已放进独立子进程，设 90 秒上限；缓存锁等待上限 95 秒。

## 环境

主 `.venv` 为 Python 3.12，`requirements.lock` 固定依赖。归档工具使用独立 Python 3.10 的 `.venv-wimpydd`，依赖固定在 `requirements-wimpydd.lock`。原出版社 ZIP、提取源及许可位于 data/raw/software 与 vendor，并有哈希核验。复现时需一并保留；源码快照只引用大型归档的哈希。

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock
.venv/bin/python -m pip install --no-build-isolation --no-deps -e .
python3.10 -m venv .venv-wimpydd
.venv-wimpydd/bin/python -m pip install -r requirements-wimpydd.lock
```

DirectDM 保留独立兼容性探针，尚未作为通用夸克匹配/RG 后端启用。

## 边界

- 新归档后端：仅纯 Xe-129/Xe-131、弹性、0–38 keV 内且满足 q/contact guard。不是 LZ 2026 的核响应或探测器。
- O1/O4/O6/O10/O11 与最多双算符组合；SS/VV/AA/SP/PS/PP 为核子级、Dirac、leading-nonzero-order 模板，非 UV 完备模型。
- SM实例只支持一个CP-even d5 portal，tree EW/LO QCD，固定hadronic输入；d≤4 mediator和完整d≤7 EFT仍未实现。p/n与质量在拟合中保持上游关系。
- 15 个候选包含单算符、组合及相对论匹配等价模型，不代表 15 个新理论。
- 优化器不认证全局最优；不跨配置/靶材/数据合并排名。耦合可按固定比例或独立 pn 有限盒状边界拟合，halo 固定。
- `joint-profile` 保留固定模板组件；新增 `joint-physical-fit` 已连物理后端、样本选择、连续上游参数及共享背景profile。旧 `scan/agent` 仍是单样本路径；真实实验联合似然未接入。详见 [接口与约定](docs/JOINT_LIKELIHOOD.md)。
- 归档负响应仍拒绝，正小响应也标 `accuracy_unverified`；不能用它们给出有精度保证的排除或科学排序。
- 外部约束仍 incomplete_coverage。固定模板 toys 与整套搜索的条件合成 calibration 都不构成 LZ 发现显著性、精确覆盖率或任意理论搜索的全局显著性。
