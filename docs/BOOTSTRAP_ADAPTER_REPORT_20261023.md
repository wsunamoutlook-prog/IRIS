# Correlated F 核匹配接入与等预算对照

## 本轮的改变

`bootstrap_adapter.py` 把已经独立检查过的 CorrelatedF 构造中的有限子空间，
接到现有的核匹配、核响应、二维探测器响应和 profile likelihood。
`BootstrapNuclearEvaluator` 对每一个 DE 点先做逆转换和完整逐自旋恒等检查，
再执行原有物理门槛。没有修改原 matching、核响应、背景、likelihood 或
unitarity 模块，也没有把 unitarity 改成可用高分抵消的罚项。

这里是 **spin-1/2 的首个有限 adapter**，不是 spin 0/1 的新 bootstrap
集成，不是把全部理论空间缩为九种作用，也不是完整 S-matrix bootstrap。

| 构造 | 本 adapter | 准确边界 |
|---|---|---|
| SS/SP/PS/PP/VV/VA/AV/AA/TT | 可送入原核匹配 | 每项独立 p/n，常数或一次 t dressing；仍逐点检查截断误差 |
| Scalar t pole | 可送入原核匹配 | 实 S/P 三点耦合的 factorized residue，允许与 contact 干涉 |
| 弹性 | 支持 | 只保留第一个物种的对角 tree 通道，另一物种无耦合 |
| 非弹性及逆过程 | 支持 | 两个非简并 Dirac 态，实跃迁耦合，两对角 tree 块严格为零 |
| 其他非零物种通道 | 拒绝接入 | 避免被旧最小通道 unitarity gate 漏检 |
| 一般 s dressing / 其他导数、epsilon 结构 | 本 adapter 未支持 | 不能以 714 项理论构造存在作为核匹配证据 |
| Loop、一般复跃迁、自共轭物种 | 本 adapter 未支持 | 正式理论定义仍保留；需各自完整接入和验证 |

18 个已登记的 `tensor × t power` 在 714 项原始枚举中的位置见
`benchmarks/bootstrap_adapter_validation_20261023/contact_coverage.json`。
另有 9 个已知张量的 s dressing 未接入，以及 687 个其他原始收缩项未登记
或仍需精确约化。它们不是 696 个被物理排除的理论，也不能直接当独立结构计数。

## F 与连续参数如何进入评分

构造表示仍为 `M = sum_a F_a A_a`；稳定求值使用等价的规则局域张量 T。
本 adapter 的局域部分为

```text
M_local^N = sum_alpha [H_alpha,0^N + H_alpha,1^N t/ref^2] T_alpha/ref^2
          = G sum_alpha [c_alpha,0^N + c_alpha,1^N x] T_alpha,
x = -t/ref^2,
c_alpha,0^N = H_alpha,0^N/(G ref^2),
c_alpha,1^N = -H_alpha,1^N/(G ref^2).
```

因此 `F_a = sum_alpha R_a,alpha G(c_alpha,0+c_alpha,1 x)`，再加声明的 pole
贡献。R 是完整自旋坐标转换，不能独立破坏 AA 等相关系数的关系。
这里确实在规则构造坐标上搜索，从而得到相关 F，不是任意函数生成器。

DE 使用现有 native schema 的实系数、pole 顶点及质量参数；每个点都可
回到相同的 CorrelatedF 类。结构、动量阶数、halo、入射态占比和实验输入
不属于 DE 可改字段。本对照固定条件占比为 1，未预测丰度或寿命。
质量分裂单独保留，避免用两个 TeV 质量相减丢失精度；无法表示的非零分裂
返回数值未决。精确相同张量的多项式系数可约掉，未证明的浮点相消不能放大成信号。

## 对照的含义与预算

预先规则见 [目标 MD](BOOTSTRAP_ADAPTER_GOALS_20261023.md)。旧风格组使用
16 个独立 chart 方向开关；新组使用九个规则构造开关并生成相关 F。
两组都是空记忆开始，初始开关概率 1/2；前四轮及后续四轮中的至少一轮
均匀探索，其他轮只从本组已评分结果进行有限经验重加权。真实 LLM 调用为 0。

两组都限制为 tree、t-only、一次 dressing，使用相同的 C/CP/C/P/C/CP/C/P
及 elastic/endo/exo/exo/endo/exo/elastic/endo 顺序，共用初始质量、分裂与
pole 抽样。P-only 两轮连 DE 坐标和随机种子都相同，属于转换等价性控制。
这不是逐字重跑旧的七类 C/P/L 搜索，也不能用新结果宣布 loop 无用。

每组 8 个提案，每个最多 25 个 DE 点（5 population × 至多 5 代含初始代），
无 polish。每组上限 200 点，提前结束或未支持不补抽、不把剩余预算挪到赢家。
质量为 log10 [1,100000] GeV；分裂沿用 endo fraction / exo asinh 与
[-200000,1000] keV 包络。系数 [-4,4]、ref=0.25 GeV、G=1e-8 GeV^-2；
scalar pole mass log10 [0.01,1000] GeV，各三点实耦合 [-0.001,0.001]。

两种先验不同，参数维数、平均复杂度也不同。reward 仍是旧的
`q - 0.05 * structural_cost`，不是显著性、AIC/BIC 或基底不变量。
必须同时比较原始 q、可评分比例、失败原因及实耗点数。25 点对十几至几十维
优化只是接入检查，不能证明找到最优解，更不能由这一次 pilot 证明新方法优越。

两边的**截断后物理空间也不完全相同**：例如正常 AA 需要相关的 rational
chart 系数，旧的逐方向有限多项式不自动包含它；反之，旧 chart 本身含动量，
再乘一次 t 可以达到比本 adapter 的无导数双线性加 t 更高的动量阶数。
所以搜索对照检验的是“换用已支持构造规则后的实际可用性”，不能隔离宣称
算法、先验或某种 bootstrap 公理本身导致提升。固定同一模型的转换检查与
相同 pole 的 DE 控制，才负责检验纯数值接入是否改变结果。

## 验证与实测结果

定向回归 **199 passed**；正式全量验证 **1445 passed，0 failed，0 skipped**。
完整验证耗时 845.84 秒；旧验证文件已备份。物理源码指纹在验证、对照和复核期间保持一致。

| 指标 | 旧风格独立 chart | 相关 F adapter |
|---|---:|---:|
| 提案数 | 8 | 8 |
| 有评分的提案 | 4 | 8 |
| DE 上限 | 200 | 200 |
| 实际 DE / physics 调用 | 140 | 200 |
| 评分成功的参数点 | 76 | 152 |
| 未支持参数点 | 52 | 24 |
| 数值未决参数点 | 12 | 24 |
| profile 调用（含 null/精度续算） | 91 | 182 |
| 实际 profile objective evaluations | 4896 | 10872 |
| 最大原始 q | 5.723000881 | 8.148794815 |
| 最大 reward | 5.373000881 | 7.454198593 |
| 逐轮累计耗时，秒（不含初始化） | 509.03 | 803.27 |
| 均匀提案数 | 5 | 5 |

两边的预算上限相同，**实际耗费不同**：旧组四个提案全未支持，DE 提前结束，
没有把这 60 个未用点补给其他候选。事后仅取两组各自最先执行的 140 个参数点，
旧组仍为 q=5.723000881，新组已达到 q=8.148794815（新组第 123 点）。
这个无额外拟合的诊断排除了“仅因多用 60 点”的解释，但没有控制不同空间、先验、
参数维数和单随机种子的影响。不能据此做统计优越性或发现声明。

旧组缺高阶速度核流的失败有 32 点；新组为 0，因为本 adapter 事先只登记了
有匹配的构造。这是有意的覆盖对齐，不是补出了这些缺失核流。两边各有 5 点因
合并振幅的 NR 截断余项超限而未支持；反冲支持超出冻结窗口分别有 15/19 点。
数值未决分别 12/24 点，均是 partial-wave 收敛／重建问题，未当物理排除。
新组有更多有效优化点，也接触了更多数值未决点；不能简单宣称所有数值失败都减少了。

四个固定转换控制的 NR 系数、反冲谱权重、预期计数、二维响应，在抽查点的差异均为 0。
SS、SP、AA 三个可评分控制的 q 差异也为 0。0.7 GeV mediator 的混合控制在两边
均因 Jmax=16 时重建余差 3.224e-7 > 2e-7 返回 numerical_unresolved。
单独保留原失败点，再做 Mphi=10 GeV 的固定诊断：两边都通过，q=0.378967430。
这个后置诊断不是一个搜索候选，也没有用于选择搜索先验或替换原失败记录。

第 4、8 轮的共同 pole 控制，两组的逐轮 outcome counts 和最佳 q 完全一致。
两组最高 q 用新 ledger 重新计算，结果完全复现；改变 signal/null 背景参数初始值后，
旧组 q 改变 4.334e-9，新组改变 5.379e-9，低于预声明绝对容差 1e-5。
这是固定参数的 profile 稳定性检查，不是新的 DE 优化；原搜索排名未改。

### 本次两个不同的“最优”

| 选择标准 | 构造 | mass / GeV | delta / keV | q | reward |
|---|---|---:|---:|---:|---:|
| 旧组最高 q / reward | scalar t pole | 7461.541095 | -638.775143 | 5.723000881 | 5.373000881 |
| 新组最高 q | PP + VA + AV + AA + TT | 51516.132790 | 372.330474 | 8.148794815 | 7.298794815 |
| 新组最高 reward | VA + AV + AA | 15978.324477 | -741.839581 | 8.054198593 | 7.454198593 |

新组最高 q 的拟合选中计数为 0.971011803，有限域最大 partial-wave 范数为
0.020559667，低于硬门槛 0.5；最高 reward 候选相应为 0.970992448 和 0.000357256。
它们是本次小预算试验中的参数点，不是 DM 质量、寿命、占比或粒子身份的测量。
尤其不能由 51.5 TeV / 16.0 TeV 两个点断言必须是这些质量。

为了准确给出 F：以下用规则张量 T 的坐标列出实际函数。令 x=-t/(0.25 GeV)^2，
完整 generic F 仍由 F_a=sum_alpha R_a,alpha G_eff(c0_alpha+c1_alpha*x) 得到。
G_eff 已包含 profile 的统一振幅倍数；DE 中的 [-4,4] 是形状坐标范围，不能
把它误解为最终 profile 后有效耦合的独立物理硬上限。

**最高 q：G_eff=0.000102658010272 GeV^-2**；无 pole。

| T_alpha | c0 p | c1 p | c0 n | c1 n |
|---|---:|---:|---:|---:|
| PP | 2.72453664 | 3.2402646 | 2.85975559 | 1.42294826 |
| VA | 3.57657332 | 0.234538056 | -2.41875257 | -3.22132858 |
| AV | 2.45573939 | 0 | -2.84700895 | 0 |
| AA | -1.39253725 | -0.698316108 | 1.21596178 | -3.0553798 |
| TT | 1.63563491 | 3.92216937 | 2.2959017 | -1.21543113 |

**最高 reward：G_eff=3.73531092858e-06 GeV^-2**；无 pole。

| T_alpha | c0 p | c1 p | c0 n | c1 n |
|---|---:|---:|---:|---:|
| VA | -2.95471158 | 2.22757232 | -1.97697052 | 3.62474415 |
| AV | 1.68294115 | 0.0244913625 | -1.29990525 | -2.57988137 |
| AA | 1.90201647 | -1.93919355 | 0.953089098 | -3.66984559 |

这里“20 个 DE 坐标”等计数包含质量、分裂与形状坐标；另有整体强度和背景 profile，
而公共幅度缩放本身也有表示冗余。因此它不是独立物理参数秩，reward 不等于 AIC。

### 证据与复现边界

- Evaluator: `deterministic-evaluator-0.24.1`。
- Source: `7252077f8e86aef54f6a16895364c881d4f4869370b6ca4f5d2086b034bf679e`。
- 验证：`benchmarks/bootstrap_adapter_validation_20261023/`。
- 预先冻结协议、全部提案、参数点 ledger、结果：`benchmarks/bootstrap_adapter_comparison_20261023/`。
- 前向转换：`benchmarks/bootstrap_adapter_forward_check_20261023/`。
- 重 mediator 诊断：`benchmarks/bootstrap_adapter_heavy_pole_control_20261023/`。
- 独立起点复核：`benchmarks/bootstrap_adapter_winner_check_20261023/`。
- 全部真实 API 调用、真实 LLM 调用和本轮 toys 均为 0；没有借用历史最佳候选作为种子。
- 数据/background/nuclear/kernel/auxiliary/profile/reward/unitarity 合同均与旧版相同；
  结论始终为 approximate_recast，global_pvalue=null，非 official_reproduction。

开发中修复了 adapter 对绕过验证的 model_copy 的检查，以及 benchmark JSON 的 tuple/list
幂等比较和 winner 复核脚本的直接执行 import 路径。后两项只涉及 driver，不改变物理源代码。
运行时 driver 快照保存在比较目录，SHA 与原协议相同；其后序列化修正没有修改原协议哈希，
因此新版 driver 会正确拒绝按旧 driver hash 续跑。未来新目录使用修正版；原结果保持原样。
初始测试失败、import 失败和后续通过记录均保留。

### 可以和不可以据此说什么

可以说：已验证的有限相关 F 子空间接通了现有核和数据 evaluator；这一次离线 pilot
减少了因缺核流造成的无效提案，并在相同上限以及事后相同实耗点数诊断中找到更高 q。
不能说：完整 F 空间已核匹配；bootstrap 已优于旧方法；真实 AI 已发现新物理；
所选质量或 spin 有统计偏好；完整 LZ likelihood 或全能区 S-matrix 已验证。

下一项有意义的验证是多个新随机种子、对齐可评分的物理子空间与复杂度分层，
再给候选更充分的 DE 预算。当前主要剩余数值问题仍是轻 pole 的角度截断，以及
需要高阶核流或更小 NR 余项的组合；本轮没有通过放松门槛来处理它们。

## 可重跑命令

先按仓库要求运行正式验证，再使用一个不存在的新输出目录：

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python benchmarks/bootstrap_adapter_compare_20261023.py --output benchmarks/bootstrap_adapter_comparison_next
```

已有输出只能通过 `--resume` 使用相同源代码、driver、配置和输入继续；
未知执行状态保留，不自动免费重跑。此 driver 仅本地离线对照，不提交集群，
不请求 API。上层通用 LangGraph 的默认策略尚未自动切换为此试验策略。
