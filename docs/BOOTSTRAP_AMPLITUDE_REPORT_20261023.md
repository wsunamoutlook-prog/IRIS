# Bootstrap 分支第一阶段：受约束 F 与独立振幅基准

本轮完成一个有限、可执行、单独验证的**两暗态 Dirac 核子振幅构造**。
没有开始新一轮数据搜索，没有改变 LZ 数据、背景或核响应。
它不是完整非微扰 S-matrix bootstrap，也不宣称已经覆盖所有 DM 理论。

分支 `bootstrap/amplitude-consistency`；旧基线
`1ecb3a4bad0a24c0bc0e6ce3921a1f97966b03da` 保留在 main 和保存标签中。

| 项目 | 旧版情况 | 本轮完成 | 仍未完成 |
|---|---|---|---|
| 局域生成规则 | 已有 Lorentz 收缩枚举与若干 chart 转换 | 在同一构造中关联两暗态、p/n 和整组 F；714 个原始生成项逐项核对 | 一般 unequal-mass 最小独立 SCT 商空间；任意函数完备性 |
| 对称性 | 若干通道逆过程与特定 species 检查 | 复 Hermitian 物种系数；完整逐自旋逆过程、Lorentz 变换、维数检查 | 一般反粒子 crossing 网络；本构造中的 Majorana/实粒子投影 |
| Pole | 有 scalar pole 及有限 factorization | 由物种三点耦合生成相关 S/P residue，并与独立 Born 计算比较 | 通用 mediator spins、所有 s/u pole 和其他三点结构 |
| Loop | 已有 scalar-pair 自能 | 将该固定阶自能接入相关 F；修复新构造中恰好阈值的数值问题；独立色散核对 | 任意 topology、vertex/box 及所有微扰阶数 |
| Unitarity | 最小通道有限能区 tree 硬门槛 | 加入显式对角与跃迁 tree 块；构造必需的两体吸收部，比较独立相空间积分 | 完整 loop 实部和交叉 cuts；连续全能区或全通道证明 |
| 数据搜索 | 原有三种 spin 搜索仍保留 | 本轮仅理论基准，已有预测逐点对比 | 新构造的通用核匹配、agent/DE 集成和新排名 |

## F 的准确含义：这一版采用相关坐标构造

考虑两个可区分 Dirac 暗态，`chi_i N -> chi_j N`，N=p,n，i,j=0,1。
不默认 P、C、CP；不先构造 Lagrangian。

设 T_alpha 是由 S、P=i gamma5、V、A、T=i[gamma,gamma]/2 两条费米子线、
k=p1+p3、ell=p2+p4、q=p1-p3 和 metric/epsilon 完全收缩产生的局域张量。
显式动量数 r_alpha 与 s,t dressing 的阶数满足

```text
r_alpha + 2(u_alpha+v_alpha) <= 2,
d_op = 6 + r_alpha + 2(u_alpha+v_alpha) <= 8.
```

沿用的枚举有 d=6/7/8 分别 16/72/626 项，总数 714。
它们有零项、重复项与 on-shell 关系，**不是 714 个独立基底方向**。
覆盖声明是这个明确的 Lorentz-contraction ansatz；独立参考的有限点检验
不能替代完整符号商空间证明。

每个局域生成项、每个核子有一个无量纲 Hermitian 矩阵：

```text
H_alpha^N = [[h11, h12_real - i h12_imag],
             [h12_real + i h12_imag, h22]].
```

行是 outgoing species，列是 incoming species。每个核子每项四个实参数；
p/n 可以独立，某个参数或整项可以为零。当前不做 MCMC、DE 或随机开关抽样。
给定构造坐标后，程序得到

```text
M_ji^N = sum_alpha H_alpha,ji^N * T_alpha / Lambda_ref^(2+r_alpha)
                                  * (s/Lambda_ref^2)^u_alpha
                                  * (t/Lambda_ref^2)^v_alpha
         + declared scalar-pole and self-energy contributions.

T_alpha = sum_a R_a,alpha(s,t;m) A_a,
F_a,ji^N = sum_alpha R_a,alpha H_alpha,ji^N / Lambda_ref^(2+r_alpha)
                           * (s/Lambda_ref^2)^u_alpha * (t/Lambda_ref^2)^v_alpha
            + F_a,ji,pole^N + F_a,ji,self-energy^N.
```

R 由完整逐自旋矩阵的坐标变换计算，不是给几个数据点拟合出来的 F。
一般 R 本轮仍是数值逐点转换；没有声称已经给出了所有元素的符号 rational 表达式。
单个 F 中的坐标分母只能来自 chart 逆变换，与 mediator 分母分开记录。
chart 退化时返回 F=None，用同一个构造的 regular matrix 计算物理振幅。

**因此，这在自由参数层面确实是在局域构造坐标及三点耦合上搜索，得到相关 F。**
不是把任意 16 条函数分别交给 agent，也不是把 g 改名为 F 就声称独立函数搜索。
它保留的结构远多于 SS/VV/AA/PP 四个 seeds，但没有覆盖任意函数。
本轮尚未把它接入搜索，所以原独立 Bernoulli 抽样与 25% 探索配额未被暗改。

每个 T_alpha 维数为 2+r_alpha，A_a 在此归一化下维数为 2，故 F 维数 -2，M 维数 0。
已测试包括导数、s dressing、epsilon、pole 和 loop 的单位重标度。
Lambda_ref 是坐标归一化；不自动代表 EFT 有效性截止或真实 mediator mass。

## AA：六个相关 F，不是只允许一个简单方向

本例 `M=(0.2/7^2) (ubar_chi gamma^mu gamma5 u_chi)(ubar_N gamma_mu gamma5 u_N)`。
更一般地令该振幅的整体系数为 g，m=m_chi，n=m_N，
U=s-m^2-n^2，D=lambda(s,m^2,n^2)+s*t，其中 lambda 是 Kallen 函数。
既有 elastic chart 中的解析表达式为

```text
F1  = -g*m*n*(2U+t)^2/(t*D)
F3  =  g*m^2*(2U+t)*(4n^2-t)/(t*D)
F6  =  4g*m*n/t
F9  =  g*n^2*(4m^2-t)*(2U+t)/(t*D)
F11 = -g*m*n*(4m^2-t)*(4n^2-t)/(t*D)
F16 =  g*m*n*(2U+t)/D
```

其他 F 为零。这是旧 `aa_f` 的解析 identity；本轮独立检查其重建和极限，
没有把有限点检查说成新完成的符号证明。t、D 是 chart 分母，不是 mediator。
在 m_chi=3、m_N=1 GeV，p=1.1 GeV、cos(theta)=-0.35 的点，非零方向是

```text
(a=1,3,6,9,11,16)
F_a = (0.04601016428, -0.04875490918, -0.01499222278,
       -0.02927173094, 0.03101794149, 0.007306191840) GeV^-2.
```

完整精度和未裁除的数值残差保存在 `aa_example.json`。
与既有解析六系数公式的相对误差 4.20e-16。
相互独立地开关这六个系数，通常就不再是该 AA 振幅。

前向、后向、p=0 以及低速病态 chart 不强行求逆；regular matrix 始终与独立参考比较。
阈值极限为 `-4 m_chi m_N (0.2/49) sum_i sigma_i tensor sigma_i`，有限。
不使用取绝对值、任意裁零或伪逆来掩盖物理/坐标问题。

## 三点残数、loop 与实际修复

一个声明的 scalar t pole 具有

```text
F_[SS,SP,PS,PP],ji^N = outer((gS_chi,ji,gP_chi,ji),(gS_N,gP_N))/(Mphi^2-t).
```

dark gS/gP 各是 Hermitian 物种矩阵；核子 gS/gP 是实数。
这自动约束 residue 的秩至多为 1；单个 pole 不允许四个互不相关的 residue 系数。
真正的 mediator pole 仍报 physical_pole，不以坐标问题放行。
多 mediator 是显式求和，本构造资源上限 8 个，不代表物理上只有 8 个。

可选的 X/Y 自能有明确阈值 `(mX+mY)^2`，固定 `Pi_R(0)=Pi_R'(0)=0`，
保留 `1/(Mphi^2-t) + Pi_R(t)/(Mphi^2-t)^2`，不重求和。
这只是 `g_chi*g_N*kappa^2` 阶的指定拓扑，不能说完整 loop 已完成。

另修复了零残数的极点判定：对相同传播子的各个三点耦合乘积，
用存储浮点数的精确有理数表示先合并；只有严格为零才删除该极点。
不同质量或不同自能的传播子不合并。相差一个浮点间隔的非零残数仍保留极点，
不靠容差裁零。原始零残数错误通过定向用例复现后修复。

新发现的数值问题是 mX=0.01、mY=3 GeV 的**恰好阈值**：旧积分未收敛。
新构造利用

```text
A(x)-t*x*(1-x) = ((mX+mY)*x-mY)^2,  t=(mX+mY)^2
```

解析积分对数奇异部分；其余光滑积分保持原精度门槛。
通过独立的两次减除色散积分检查实部，吸收部在阈值为零。
旧 `f_loops.py` 未修改，旧失败与新版通过都保存在对照中。
没有据此声称修复了阈值附近所有质量比例、任意相消或所有 loop 数值问题。

## Unitarity：检查了什么，没检查什么

先独立计算所有开放的 `chi_i N -> chi_j N` helicity 块，包括显式对角 tree 项。
p/n 分开。采用

```text
S_J = I + 2 i a_J,
a_J,fi = sqrt(beta_f beta_i)/(32 pi) integral dz d^J M_hel,fi.
```

积分加倍、非积分节点重建和 Hermiticity 检验后，才执行硬门槛 `max |eig a0| <= 1/2`。
超界是 physical_rejection；未收敛是 numerical_unresolved，没有混淆。
本轮有效检查 32 个“模型/核子/能量”点，最大 tree 范数 0.0125137。
最大角度重建误差 9.90e-14，最大积分加倍误差 1.10e-14。
这些是给定模型和有限节点的验证，不是所有能量的定理。

在下一微扰阶，已声明两体中间态的贡献必须满足

```text
Im a1 := (a1-a1^dagger)/(2i) = a0^dagger a0,
Im M_ii(forward) = (1/2) sum_k integral dPhi2_k M_ki^dagger M_ki,
dPhi2_k = beta_k/(32 pi^2) dOmega.
```

右边构造不是整个 a1。只有完整指定该阶的全部相关中间态时才能把它作为该阶的完整等式；
这里明确计算的是所声明两体 cut 的义务，不假设其他高能通道不存在。
检验 supplied absorptive 时的相等条件也是对这一个被声明完整的 cut。

用 canonical-spin 固体角积分与 helicity partial waves 两条不同路线交叉核对，
27 次前向逐自旋比较的最大相对误差 5.05e-15（预先容差 2e-7）。
一个纯非对角 SP tree 例子的对角 tree 范数为 0，但所需 loop 对角吸收部范数
为 2.90079e-6。把它也设成零会被拒绝。
这解决的是“非对角 tree 不能让对角通道在所有阶都为零”的检查缺口。

未构造一般 nonforward cut、完整色散实部、crossed cuts、全 counterterm 关系；
没有用 `a1=i*a0^dagger*a0` 冒充完整 loop，也没有使用 K-matrix 手工 unitarization。

## 独立性、误差与旧版比较

源代码：[bootstrap_f.py](../src/dm_discovery/bootstrap_f.py)、
[bootstrap_unitarity.py](../src/dm_discovery/bootstrap_unitarity.py)。
独立参考：[bootstrap_reference_20261023.py](../benchmarks/bootstrap_reference_20261023.py)：
不导入生产物理函数，使用 Weyl gamma 表象、显式 Lorentz 索引求和及色散积分。
测试：[test_bootstrap_f.py](../tests/test_bootstrap_f.py)。

| 比较 | 数量 | 最大误差 | 预声明容差 |
|---|---:|---:|---:|
| SS/SP/PS/PP/VV/AA/VA/AV/TT 独立 Born，含两向非弹性 | 324 | 相对 2.38e-14 | 2e-10，绝对项 2e-13 |
| 714 个冗余 local 生成项独立核对 | 714 | 非零项相对 1.36e-15；全体绝对 2.82e-15 | 同上 |
| correlated F 重建完整逐自旋 M | 243 | 相对 1.15e-10 | 2e-8，绝对项 2e-13 |
| 逆过程 Hermitian 关系 | 324 | 本次为 0 | 2e-10，绝对项 2e-13 |
| 两次减除色散参考 | 15 | 相对 8.49e-13 | 2e-7 |
| 两体 cut 的相空间/partial-wave 比较 | 27 | 相对 5.06e-15 | 2e-7，绝对项 1e-15 |
| 与旧 contact 实现 | 714 | 相对 1.42e-16 | 2e-10，绝对项 2e-13 |
| 与旧 elastic partial-wave 投影 | 5 | 本次为 0 | 2e-8，绝对项 1e-15 |

714 项中有 332 个在该点的参考范数不大于预声明绝对容差。
不能对这些近零项用巨大相对误差断言物理不一致；原始误差全部保留，未裁零。
反之，有限点吻合也不能证明所有 on-shell 恒等式或全局完备性。

总计 2,426 项比较包括独立物理比较、旧代码回归和坐标/对称性自洽检查；
**不是 2,424 个独立物理基准或理论**。另有 6 个负例全部按预期分类：
缺失吸收部、NaN、J 截断不足、真实 tree 超界、声明的 mediator resonance 和一个浮点间隔的非零残数。
第一版产物与失败测试日志保留。第一轮全量回归在发现零残数边界后主动中断，
不计为通过；v3 基准脚本的 pole-only 测试夹具复用错误也已修正，原日志保留。
最终物理基准在
`benchmarks/bootstrap_amplitudes_20261023_v4/`。

定向回归 149 项通过；最终全量回归 **1401 passed，0 failed，0 skipped**，
pytest 用时 1029.28 秒，运行前后 source fingerprint 相同。完整证据为
`benchmarks/bootstrap_regression_20261023_v2/summary.json`、`pytest.log`、`pytest.xml`。
全量回归包含旧工程的 500 轮 mock 续跑测试；它使用 fixture evaluator，
不计为本轮新增物理候选、数据拟合或真实 API 调用。

版本 `deterministic-evaluator-0.24.0`；source hash
`c069066e190c18082627b123a86b9a70f1ebb7d724983480b41e58db85e23dc5`。
本轮 `synthetic_test`，dataset_hash=null，因为没有使用观测做拟合。
另保留冻结的实验合同：dataset
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`，background
`bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`。
数据/config/LZ/探测器/likelihood 源码与基线差异为空；四个复用旧物理模块的内容哈希相同。
没有新 q、候选排名、API 调用或 toys；global_pvalue=null。

## 具体阻塞与下一步

1. 完整 loop 需要 general nonforward/crossed cuts、色散重建和减除项关系；
   单独已有自能与两体吸收部不能替代它们。
2. 一般 Dirac 粒子/反粒子 crossing 和 Majorana/实粒子约束尚未接入新构造。
   Lorentz covariance 与逆过程 Hermiticity 通过不等于这一部分通过。
3. 本阶段首先验证 spin-1/2；spin 0/1 的旧代码保留，尚没有同等的新 coupled-F 构造证据。
4. 任意新 F 的核匹配、高阶核流及完整响应输入仍是独立问题。
   当前不把理论可计算直接写成 LZ 可评分。
   接搜索前还必须接入适用的 on-shell/Ward 零项约化与冗余控制；
   本轮原始枚举保留这些项作覆盖核查，不能把近零的浮点残差归一化放大后当作新信号。

下一项可执行工作是从已验证的 contact/scalar-pole 子空间中选择有现成核匹配的通道，
建立严格 adapter 与覆盖表，再做同数据同预算对照；不能先给缺匹配的结构分数。
本轮基准可独立重跑（输出目录必须不存在）：

```sh
.venv/bin/python benchmarks/bootstrap_amplitudes_20261023.py --output benchmarks/bootstrap_amplitudes_check_next
```

本轮定向测试命令为

```sh
.venv/bin/python -m pytest -q tests/test_bootstrap_f.py tests/test_amplitude_space.py tests/test_amplitude_extensions.py tests/test_unitarity_hard_gate.py
```

全量回归执行 `python -m pytest -q --junitxml=<新输出目录>/pytest.xml`，
并将 OPENBLAS_NUM_THREADS、OMP_NUM_THREADS、VECLIB_MAXIMUM_THREADS 设置为 1。
多进程 IPC 测试使用获准的本地执行环境；没有修改测试以绕过权限或放宽物理容差。
没有覆盖旧 `logs/validation_summary.json`；未来接入新真实数据搜索前，
仍须按 AGENTS.md 运行正式 validate 并建立新配置/源码的搜索合同。

理论依据：generic spin basis 与局域 contact 生成规则的区别见
[Durieux et al. Secs. 2, 4](https://arxiv.org/abs/2008.09652)；
有自旋 partial-wave 与 crossing 的条件见
[Hebbar, Karateev, Penedones Sec. 2](https://arxiv.org/abs/2011.11708)；
cuts 不自动决定所有 rational 项的讨论见
[Bern, Dixon, Kosower](https://arxiv.org/abs/0704.2798)。
本报告没有把上述文献对各自外态和解析假设的结论直接当成本项目的完备性证书。
