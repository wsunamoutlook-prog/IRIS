# 非 SS 非弹性、s 依赖、高阶速度与 loop 扩展报告

2026-10-13。最终 evaluator：**0.9.1**。在现有 dm_discovery 上继续工作，未修改 modified-gravity，未引入 Lagrangian 生成器。先更新目标 MD，再实现、校验、运行实际反馈并修复数值问题。历史源码、结果和失败尝试均保留。

## 做到了什么、没做到什么

| 项目 | 实现状态 | 主搜索集成 | 验证范围与剩余阻塞 |
|---|---|---|---|
| 非 SS Dirac 非弹性 | 已实现精确不等质量自旋振幅、领先 NR 匹配、复系数干涉和核谱 | 已接入同一 LZ likelihood/reward | SS/SP/PS/PP/VV/AA/AV/VA/TT 两种 delta 符号；一般块需逐个通过残差门槛。并非任意不等质量理论已验证 |
| 全 16 个 A 方向 | 保留；没有退回 SS 或四 seed 菜单 | 16 个均可提案，核评分仍有限 | 在 ±350 keV 的泛型点 rank=16；单方向核计算 15/16 可执行。第 16 方向的 U_vv 核响应缺失。数值 rank 不是任意质量的解析证明 |
| s 依赖 F | 已实现有限多项式的自由核子速度展开，含非弹性 Laurent 关联项 | 保存展开/误差/阻塞，尚不发放核数据 reward | 缺核内动能密度与更高导数多极矩阵元，不能拿 halo 速度替代核内速度 |
| 高阶速度自旋结构 | U_vv、U_vcross 的算符和非弹性变换已实现、逐自旋验证 | 自由核子可计算；Xe 高阶响应未接入 | 需要新的核单粒子算符、矩阵元、干涉及独立核基准 |
| one-loop | 扩展到两个可不同质量、可区分的实标量中间态自能；cut/色散/减除/微扰门槛 | SP tree/loop 配对已实际评分 | 只完成声明的 g_chi g_N kappa² 阶贡献；非通用 box/triangle/全部一圈 |
| unitarity | 不等入/出相空间部分波、逆过程共轭、角度重建、J=8/12/16 细化 | 限制实际拟合归一化；数值未解不给 reward | 仅有限自由核子能区和指定通道块的必要条件；不是完整耦合道 S 矩阵证明 |
| 数值积分 | 修复窄非弹性谱的固定步长误差 | 所有候选在新版本重算 | 自适应步长有界至 0.03125 keV；最终独立 Gauss 检查通过 |
| 数据/统计 | 使用固定的 2026-10-12 measured-EC activity_selection 输入、相同响应与 nuisance | 本次比较是 LZ 条件二维近似 likelihood | EC 极端尾部、高能 NR 校准及高 q 核误差仍未被本轮解决；无官方完整复现 |

源码：[不等质量振幅/部分波](</Users/sunwenrong/Desktop/AI WIMP/dm_discovery/src/dm_discovery/f_transitions.py>)、[NR matching](</Users/sunwenrong/Desktop/AI WIMP/dm_discovery/src/dm_discovery/f_matching.py>)、[自由核子速度展开](</Users/sunwenrong/Desktop/AI WIMP/dm_discovery/src/dm_discovery/f_velocity_jet.py>)、[loop](</Users/sunwenrong/Desktop/AI WIMP/dm_discovery/src/dm_discovery/f_loops.py>)、[核响应](</Users/sunwenrong/Desktop/AI WIMP/dm_discovery/src/dm_discovery/f_nuclear.py>)、[积分收敛](</Users/sunwenrong/Desktop/AI WIMP/dm_discovery/src/dm_discovery/f_energy.py>)、[LZ 评分](</Users/sunwenrong/Desktop/AI WIMP/dm_discovery/src/dm_discovery/f_lz_latest.py>)。

## 保持 amplitude-first 的具体计算

搜索对象仍是整组相关的 F 及 active spin directions。F 保留加法、乘法、有限整数幂的组合表达式与合法 covariant 相关组合，并非几个固定函数模板；本轮固定 degree<=8 的有限预算，不宣称覆盖任意函数。注册 pole/cut 的质量、耦合、内部态与减除条件必须明确。

q 定义为传给核子的动量。非弹性不是只修改 v_min：先用

    v_el_perp = v_inel_perp + delta q/|q|²

重写算符。令 a=delta m_N/|q|²，有 c10→c10−ia c7、c11→c11−ia c8、c9→c9−ia c12、c6→c6+ia(c13+c14)。核响应使用 Re(c_tau c_tau'^*)。AV 因而包含 O8/O9/O11；新增虚系数由运动学与逆通道共轭关系固定，并非 agent 自由猜测。

独立依据为 [Barello–Chang–Newby, arXiv:1409.0536](https://arxiv.org/abs/1409.0536) 的 Eq.5/10/13、Table I 与 Appendix C，并转换 q 符号；核一体响应约定参考 [Anand–Fitzpatrick–Haxton, arXiv:1308.6288](https://arxiv.org/abs/1308.6288)。额外导数 covariant 未必只需此位移：编译器检查实际不等质量振幅，残差不合格则明确阻塞。

精确矢量纵向项也补了不等质量 Ward contraction：除了 AA 诱导的 PP，还保留 VA 诱导的 −2i delta m_N/M_V² SP 项。测试比较完整自旋矩阵而非只比较自旋求和。

自由核子 s 展开以 u=q²/m_N²、w=v_inel_perp² 为坐标，y 以平均入/出质量定义对称阈值：

    y = m_chi m_N w/Lambda_ref²
      + (m_chi+m_N)² m_N u/(4 m_chi Lambda_ref²)
      + m_chi delta²/(m_N Lambda_ref² u) + 更高 NR 阶。

这是有限代数展开，不是对几个速度点做函数拟合。它显示了为什么一般 s 依赖会要求核内动量算符；1/u 是坐标项，不是新 mediator。

新增 loop 指定 X,Y 为内部标量态，外部 DM 仍是 spin-1/2。采用 Sigma_R(0)=Sigma_R'(0)=0；spacelike 实部与独立两次减除色散积分比对，timelike 虚部与独立 complex-log 积分/二体 cut 比对。保留 1/D+Sigma_R/D²，|Sigma_R/D|<=0.1；D=M²−t，其中 M 是此减除方案的质量参数，不冒充修正后的精确极点质量。D^-2 是微扰插入，不是额外物理双极点。事件率保留 tree²+tree-loop 干涉、去除 loop²，负值或总修正>30% 会阻塞，绝不取绝对值或裁零。

更多公式与边界见 [PHYSICS.md](</Users/sunwenrong/Desktop/AI WIMP/dm_discovery/docs/PHYSICS.md>)。

## 候选与参数比较

数据、背景、增益 nuisance、halo 和复杂度权重均固定。所有实验结果均为 **approximate_recast**；local_pvalue=global_pvalue=null，official_reproduction=false。

奖励 R=2ΔlogLik−0.15 C。这是声明的搜索评分，不是显著性、AIC 或模型证据。质量/分裂是少量离散提案，连续拟合共同振幅尺度和同一组实验 nuisance；本轮没有完成全局质量、分裂、p/n 比搜索。各卡均取同号等幅 p/n，不能据此判断 isospin。

| 候选 | m_chi/GeV | delta/keV | 2ΔlogLik | reward | 选中信号计数 | 拟合振幅系数 |
|---|---:|---:|---:|---:|---:|---|
| reference_SS_350 | 1000 | 350 | 6.321411 | 6.021411 | 0.970704 | 4.1223e-06 |
| AV_momentum_cubed | 1000 | 0 | 7.019039 | 6.494039 | 0.971991 | 3.022e-06 |
| AA_transition350 | 1000 | 350 | 8.224514 | 7.924514 | 0.971027 | 0.000138709 |
| AV_transition350 | 1000 | 350 | 8.087703 | 7.787703 | 0.971010 | 0.000796571 |
| SP_pole_transition350 | 1000 | 350 | 8.200502 | 7.600502 | 0.971024 | pole product = 0.00145649 |
| SP_pairloop_transition350 | 1000 | 350 | 8.200528 | 7.300528 | 0.971024 | pole product = 0.00145341 |
| invariant_s_diagnostic | 1000 | 350 | 未评分 | null | — | 缺核响应，见下文 |
| sixteenth_direction_diagnostic | 1000 | 350 | 未评分 | null | — | 缺核响应，见下文 |
| AA_transition325 | 1000 | 325 | 6.725481 | 6.425481 | 0.970834 | 1.63237e-05 |
| AA_transition360 | 1000 | 360 | 6.714961 | 6.414961 | 0.970658 | 0.00320731 |
| AA_mass900_transition350 | 900 | 350 | 8.284397 | 7.984397 | 0.971031 | 0.000266957 |
| AA_mass1500_transition350 | 1500 | 350 | 7.761224 | 7.461224 | 0.970968 | 5.38675e-05 |

Contact 系数单位 GeV^-2，表达式与 reference 必须同时给出；不同结构的系数不能直接比较强弱。AV*x³ 使用 reference=0.25 GeV。SP 的 pole product 是拟合后的无量纲 g_chi,S g_N,P，不单独决定两个顶点耦合。

上轮最佳是弹性 AV*x³：reward≈6.49404。新候选中最高的是 **AA、900 GeV、350 keV**：reward≈7.98440，2ΔlogLik≈8.28440，选中信号≈0.97103，共同系数≈2.66957e-4 GeV^-2。同为 AA 的 1000 GeV 点 reward≈7.92451，差约0.06；**不能把900 GeV当作质量测量，更不能据此命名某种粒子**。delta 从325到360 keV时归一化变化近两百倍，也说明运动学截止、halo与核响应对参数解释很重要。

配对 SP loop 相对 tree 的 2ΔlogLik 只增加约2.6e-5，复杂度多扣0.3；这批数据没有支持额外 loop 自由度。该结论仅针对这对固定内部质量/耦合候选，不排除其他 loop 模型。

原始三轮确实根据实际反馈提案；最终修复版固定重放同一批卡，不能算成第二次独立发现。Fermi/CMS/XENON 未被自动拼到本次通用核子振幅评分中。尤其 Fermi/CMS 需要额外的基本粒子通道映射，不能靠 crossing 核子振幅杜撰。

## 独立基准、重复验证与发现的 bug

- 全量命令：validate **649 passed，0 failed，0 skipped**。工程测试不等于物理或实验验证。
- 24 个不等质量 scalar/pseudoscalar 解析 trace 点：最大相对误差 1.01e-14，预设1e-8。
- 18 个双符号 transition 匹配：缩放极限最大误差 2.06e-05，预设1e-4；物理检查点的完整自旋振幅领先 NR 余项最大 2.753%，预设10%。后者不是核误差界。
- 独立 loop 色散最大相对误差 4.82e-15；complex-log cut 最大绝对差 1.36e-14。容差1e-7相对+1e-12绝对。
- 10 个有效卡独立 Poisson+Gaussian NLL 核算：最大误差 2.27e-13，预设1e-8；reward 算术误差0。有限差分梯度最大归一化误差 8.72e-09，预设2e-4。
- 7 个候选换起点重拟合，共 10 次尝试，未通过 KKT 的尝试保留并有界重启；最终都通过同一判据。最大 NLL 差 2.41e-09，预设1e-3。
- 四个末轮窄谱，用独立复合 Gauss 积分、在响应/核插值结点和 halo 支持端点处分段：计数最大相对差 1.48e-06、PDF total variation 最大 1.16e-06，预设均1e-4。

实际修复：(1) 非弹性矢量纵向项；(2) 复系数核干涉；(3) fixed-order loop rate；(4) pole/loop J=8不足时的有界角度细化；(5) 近截止窄谱的固定积分步长。0.9.0 的 delta360 计数在0.5→0.25 keV时变化1.7797e-4，未通过原容差，所以更新至0.9.1并重跑全部候选。最大 reward 修正0.0007314，排序未改变。

另外，曾触发旧 evaluator 的源码哈希保护；新投影放进新模块后，旧 partial_waves.py 已恢复其原始内容，未破坏旧数据/响应缓存。历史 signal 在旧0.5 keV积分下仍通过原先严格值/导数测试；更新积分只按原先声明的整体形状容差及独立 Gauss 基准验证。没有靠放宽原物理容差使测试通过。

## 计数与证据

最终卡数12，对应8种表达式/构造家族；其中10张卡、6种家族得到评分。AA 的质量/分裂变化不另算独立自旋结构。最终搜索 ledger：13次 profile尝试（11次收敛，含null）、1148次优化目标求值、12次 evaluator调用、3次文件提案，外部API=0，toys=0。修复前另有一轮同样12卡/13次profile的记录，未覆盖；重算不是12种新结构。这里的 evaluator调用数不等于所有内部自旋矩阵求值次数。

- [先写的目标与执行顺序](</Users/sunwenrong/Desktop/AI WIMP/dm_discovery/AMPLITUDE_F_SEARCH_SPEC.md>)
- [预先比较协议及数值修复说明](</Users/sunwenrong/Desktop/AI WIMP/dm_discovery/benchmarks/f_extensions_comparison_protocol_20261013.md>)
- [最终12卡、memory与counter](</Users/sunwenrong/Desktop/AI WIMP/dm_discovery/benchmarks/f_extensions_refined_agent_20261013/summary.json>)
- [完整提案与结果链](</Users/sunwenrong/Desktop/AI WIMP/dm_discovery/benchmarks/f_extensions_refined_agent_20261013/memory.json>)
- [独立物理基准](</Users/sunwenrong/Desktop/AI WIMP/dm_discovery/benchmarks/f_extensions_verified_physics_20261013/summary.json>)
- [NLL、梯度与换起点复核](</Users/sunwenrong/Desktop/AI WIMP/dm_discovery/benchmarks/f_extensions_verified_review_20261013/summary.json>)
- [独立积分与末轮复核](</Users/sunwenrong/Desktop/AI WIMP/dm_discovery/benchmarks/f_extensions_verified_checks_v2_20261013/summary.json>)
- [新增/修改源码清单](</Users/sunwenrong/Desktop/AI WIMP/dm_discovery/benchmarks/f_extensions_verified_physics_20261013/source_changes.json>)
- [修复前记录及失效范围](</Users/sunwenrong/Desktop/AI WIMP/dm_discovery/benchmarks/f_extensions_agent_20261013/INTEGRATION_NOTICE.md>)

Source hash: `df046c8eab939b20fcddb53e8e53d6cc64787d8bd41791a9eea9304a202ba68e`。
Dataset hash: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`。

## 还卡在哪里，以及下一步

1. **一般 s 与 U_vv/U_vcross 的核嵌入**：已定位所需的 kinetic-density、高阶导数和自旋加权双速度多极矩阵元。现有 dmscatter 标准算符/表没有这些响应；OBDM可作为输入，但还需推导单粒子矩阵元、算符排序、核质心处理、所有干涉，并做独立核模型基准。若坚持一体近似，必须声明此截断；一般自由核子在壳振幅也不会自动给出所有不可约两核子流。不是“再下载一份LZ数据”就能补齐，亦不是必须回到Lagrangian。此前缺失的完整天然Xe Phi-double-prime响应、Majorana核评分与一般Majorana跃迁约束也没有因此自动补齐；不能把本轮Dirac跃迁结果直接标成Higgsino。
2. **通用 loop**：还缺声明的各中间态/较低点振幅、全部 cuts、rational/local counterterm 与减除条件、积分约化及完整阶次的一致性。现在有可工作的最小 self-energy 构造，不能广告为任意一圈自动生成器。
3. **实验与核模型误差**：仍缺可验证的极端EC泄漏/罕见背景条件分布、高能NR校准及高q核响应误差。这些限制现有reward的物理解读，本轮没有修改背景尾部来追求更好拟合。
4. **下一项优先工作**：在明确一体核近似下，为最低阶 kinetic-density/U_vv 推导并实现 Xe 单粒子多极矩阵元，先做独立有限核模型验证，再开放对应 reward。现有可评分子空间已经能做条件比较，不必因此伪造缺失分支。

实际可执行的有限基准命令（输出目录须尚不存在）：

```sh
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
.venv/bin/python benchmarks/f_extensions_physics.py --output benchmarks/f_extensions_physics_next
```

本轮主要复现命令还包括 validate、f_extensions_replay.py、f_extensions_review.py 和 f_extensions_final_checks.py。每个脚本的参数和最终保存目录见对应 protocol/summary；所有验证均已实际执行。
