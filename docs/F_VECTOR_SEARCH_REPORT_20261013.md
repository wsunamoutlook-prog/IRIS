# F-vector 搜索扩展与实际闭环核查

日期：2026-10-13。执行规范先写于 `AMPLITUDE_F_SEARCH_SPEC.md`。
正式结果：`benchmarks/f_agent_verified_20261013/`。
版本：`deterministic-evaluator-0.8.1`。
源代码/测试指纹：`549a7682bb7780d9f7c7cffb0544d883990295052d413702a911ae6ef49c7821`。

本轮已经走通非 SS 的提案、物理检查、核响应、最新 LZ 近似似然、reward、memory 和下一轮提案。
它仍不是“任意合法振幅都能得到完整实验评分”的完成声明。

| 要求 | 实现与集成 | 验证证据 | 尚未完成的范围 |
|---|---|---|---|
| 完整 generic A | 16 个相对论自旋方向全部可提案、计算；无 K≤3 | 符号行列式证明、16 方向逐项核查、特殊极限测试 | 证明限定可区分、有质量、弹性自旋 1/2 外态；不是任意 UV/局域算符覆盖证明 |
| 不只跑 SS | AA、AV、AA+PP 已接入真实数据条件拟合 | 3 轮、9 候选，8 个非 SS；逐项保留结果 | 非 SS 非弹性、Majorana 核评分仍未接通 |
| F 不是几个固定模板 | 数据型表达式树，s/t 多项式组合、独立 p/n 系数、相关 regular covariants、注册 pole/loop | 多项式组合、量纲、AA 六坐标、pole/cut、禁止任意执行代码的测试 | 不接受任意未验证分母或任意复函数；不是“所有已知振幅” |
| 对称性 | 协变基底、标量不变量、逆过程 Hermiticity；不默认 P/C/CP | 全自旋矩阵检查；量纲整体缩放、Majorana/transition 分支检查 | 一般物种/跨通道 crossing、完整 SM 规范约束未证明 |
| unitarity | 有限能量部分波门槛约束拟合归一化；注册 bubble cut 与微扰域检查 | 强耦合拒绝测试、角积分/重构收敛、最终拟合耦合复查 | 非完整耦合通道 S-matrix 或 UV 证书 |
| 最新数据 | 复用 2026-10-12 measured-EC activity_selection；信号背景共享 gain | 旧 SS350 结果复现；背景/数据/响应 hash 锁定 | 仍缺精确 EC 极端尾部和高能 NR 校准，不是官方完整 likelihood |
| 核响应 | 11 种领先阶 NR operator 的指定自然氙混合响应 | 外部核响应插值、独立速度积分、干涉符号、全自旋 matching 检查 | Φ''、更高速度核流和一般 s 依赖没有评分；高 q 核误差未校准 |
| reward/闭环 | 提案→检查→拟合→分项 reward→memory→新提案；无效结果没有 reward | mock 反馈/恢复测试、3 轮本人反馈提案、似然/梯度/重复起点核查 | 没有训练模型权重；新 full-F 接口未接真实 provider API |

## A 的具体含义和完整性

定义的不是“SS 一项”，而是

\[
\mathcal M_N=\sum_{i,j=0}^3F_{4i+j+1}^N(s,t)X_iN_j,
\qquad N=p,n.
\]

令外腿顺序为 chi(p1), N(p2) → chi(p3), N(p4)，自旋器满足 ubar u=2m。
X 对应矩阵为 (1, i gamma5, gamma.(p2+p4)/(2mN), gamma.(p2+p4)gamma5/(2mN))，
N 对应矩阵为 (1, i gamma5, gamma.(p1+p3)/(2mChi), gamma.(p1+p3)gamma5/(2mChi))。
四乘四的全部乘积给出 16 项。数学编号 1..16，代码 direction 编号 0..15。

在对称散射平面取 incoming chi 三动量 (x,0,z)、outgoing (x,0,-z)，
将单条费米子线的四个矩阵展开在 (1,sigma_x,sigma_y,sigma_z) 上，得到 B_chi。
质量壳关系 E²=mChi²+x²+z² 下，符号化简给出

\[
\det B_\chi=-16x^2z^2(E+e)^2/m_N^2,
\quad \det(B_\chi\otimes B_N)=(\det B_\chi)^4(\det B_N)^4\ne0.
\]

所以一般运动学下确实张成全部 4×4 外态自旋矩阵。阈值、前向和后向是这套计算坐标的退化点，
并不意味着物理振幅必须发散。regular covariant 在这些点直接求值，避免病态逆矩阵。
符号质量壳余项严格为零；公式与实际 Dirac 自旋器的 Pauli 映射数值误差最大 3.02e-16。
证据：`benchmarks/f_basis_final_20261013/`、`benchmarks/f_final_checks_v2_20261013/`。

AA 实际需要数学编号 **1,3,6,9,11,16** 六个相关 F；AV 需要 **4,12,13,15**。
相关 AA 在完整矩阵中可匹配到 O4；单独选择 A16 不是 AA，领先项需要额外的速度核流。
不能因为 AA 用到了 A16，就声称已经能给任意孤立 A16 提案做核评分。
完整性证据是 generic 运动学证据，不是无限局域接触空间的完备性证明。
理论区分参见 [AHH](https://arxiv.org/abs/1709.04891)、[Durieux et al.](https://arxiv.org/abs/2008.09652)。

## Agent 实际能怎样生成 F

直接坐标允许

\[
 F_a^N=C_{\rm ref}\,P_a^N(x,y),\quad
 x=-t/\Lambda_{\rm ref}^2,\quad
 y=[s-(m_\chi+m_N)^2]/\Lambda_{\rm ref}^2.
\]

P 是 constant、x、y、加法、乘法、非负整数次幂组成的树，零系数允许。
p/n 分开定义，多方向可以同时非零。C_ref 量纲 -2、每个归一化 A 量纲 2，M 量纲为零；
regular covariant 多出来的显式动量用 reference 的相应幂归一化。

本轮 degree 预算 8；解析器目前上限 16、每棵树 128 节点、每候选 64 块和 8 个交换。
这些上限是有限资源约束，不是自然界只有这几类函数的断言。质量范围此版为 500..5000 GeV，
delta 为 0..400 keV，但可评分非弹性分支仍仅有 scalar；本次实际固定 mChi=1000 GeV 和默认 SHM。
本次实际探索了常数、x²、x³ 和 x²(1-0.4x)，并非把这四种表达式写成候选菜单。

对于 AA 等需要相关/奇异坐标系数的局域振幅，Agent 还可以提供一般 Lorentz contraction
以及 P，程序通过已存在的解析坐标变换得到整组 F，直接在 regular 矩阵上求值。
这确实是在 regular contact coordinates 上选择构造块；没有把它改名成独立任意 F 搜索。
该接口利用 S/P/V/A/T、metric/epsilon 和指定动量收缩，范围超出 SS/VV/AA/PP 四个例子。

真实 pole 由指定的 scalar/vector 中间态与三点耦合构造，不能任意添加坐标分母充当 mediator。
注册的 loop 为指定实标量中间态 self-energy bubble，减除 Pi(0)=Pi'(0)=0，要求
|Pi/(M²-t)|≤0.1 并核验 cut。一般 box/triangle、任意 logarithm、任意 absorptive 函数并未实现。
新的函数原语必须单独实现和验证，未支持时不发数据 reward。

**F 的生成范围大于目前核评分范围。** 一般 y/s 依赖可以计算相对论振幅，但其速度/核内动量匹配
尚未接通，不会偷换成阈值常数。x³ dressing 已超过旧 d_op≤8 接触试验域；对 AA/AV 的该项对应
六个附加导数。绝不能把 degree=8 写成“所有质量维数≤8 算符”。

## 物理检查、matching 和数据

弹性 Dirac 分支核查逆过程 Hermiticity、完整自旋矩阵 F 重构、阈值/前后向极限。
树级部分波取相对动量 0.02、0.15、0.4 GeV，J≤8，32 点角积分及加倍检查；不收敛就 unresolved。
拟合中的信号归一化受测试到的 |Re a|≤1/2 门槛限制。最终所有 9 个拟合候选的测试值均低于门槛；
最高评分 AV x³ 的最大测试特征值为 3.715e-5。没有由此宣称所有能量/通道严格 unitary。
非弹性 SS 使用单独的 Hermitian 过渡矩阵与有限能量下全角度范数上界。

NR matching 用完整复数 4×4 自旋矩阵求领先齐次项，做小参数外推与独立运动学检查。
每个组合再与精确自旋器比较，避免领先项相消后错误返回“零信号”。这不是解析全阶 matching。
独立已知例子包括 SS、SP、PS、PP、VV、AA、VA、AV、TT；没有只比较 spin-summed |M|²。

核响应可用 O1/O4/O5/O6/O7/O8/O9/O10/O11/O13/O14，保留 p/n 与算符干涉。
采用全九同位素 Helm 密度 M，以及 pinned dmscatter GCN 的 Xe129/131 自旋/流响应；
J=0 的相应选择定则零与“缺数据置零”区分。Φ'' 及相关混合响应未实现，O3/O12/O15 会拒绝评分。
使用 [Anand–Fitzpatrick–Haxton](https://arxiv.org/abs/1308.6288) 的响应约定，
显式转换本项目“q 指向靶核”的符号并检查 Delta–Sigma 干涉。

16 个单独常数系数方向都通过相对论检查；其中 15 个通过目前的领先 NR matching 与核评分入口，
孤立 direction=15 返回 unsupported。证据：`benchmarks/f_capability_final_20261013/coverage.json`。
这不是任意混合、任意 F 都通过的证明。候选级 free-spin NR 余项预设容差 10%，
q 范围 0.005..0.45 GeV；本次 AA 约 2.27%，AA+PP 约 2.53%，AV 约 2.63e-8。
这个容差不包含高 q 核结构、双体流或探测器误差。

数据 hash：`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`。
本轮使用最新的 **LZ measured-EC activity_selection 近似似然**，复用已有事件、计数、EC 活度/支化比/
charge-yield/gain 约束、AC/MSSI 控制和同一背景响应。没有任意加宽尾部，没有更换数据来挑选赢家。
固定 NR acceptance 与 1..700 keV 分析窗仍为条件假设，窗外不评分。
EC 极端尾部、罕见背景形状以及高能 NR 响应缺口仍存在。
Fermi/CMS 不能自动约束一般核子振幅，本轮没有给它们杜撰高能预测。

## 三轮实际反馈与参数

第一轮保留 SS350 回归基准并加入 AA、AV；第二轮依据它们较低的 reward 加入动量依赖与干涉；
第三轮沿改善方向增加一阶并测试一个发生转折的组合多项式。每轮 context、memory hash、提案理由、
所有候选和评分都保存在对应 round 目录。由本助手根据上一轮反馈提出，**不是 mock，也不是外部 API**。
mock 的三轮反馈单独在合成测试中验证。

R=2(logLik_best-logLik_null)-0.15 C，C 按规范化表达式的块数、p/n 系数槽、幂次和交换复杂度计算。
各项分开存储。它不是 AIC 或基底无关的贝叶斯证据，也不是“实际拟合了这么多独立参数”。
AA 的六个相关坐标不会被算成六个独立耦合；任意等价表达式去重目前只覆盖声明的规范化范围。

表中归一化参数是乘在整张候选卡上的共同振幅系数；对于 x dressing，reference=0.25 GeV。
本次 p/n 系数相同，连续拟合共同归一化和实验 nuisance；没有声称完成质量、p/n 比及所有多项式系数的全局优化。

| 轮次 / 候选 | 领先 NR | 2ΔlogLik | penalty | reward | 拟合选中信号数 | 共同系数 GeV^-2 |
|---|---|---:|---:|---:|---:|---:|
| 1 / SS, delta=350 keV | O1 | 6.321373 | .300 | 6.021373 | .970704 | 4.12229e-6 |
| 1 / AA | O4 | 2.319901 | .300 | 2.019901 | 3.092929 | 1.13194e-7 |
| 1 / AV | O8,O9 | 1.873159 | .300 | 1.573159 | 3.996721 | 7.08361e-7 |
| 2 / AA x² | O4 | 6.139781 | .450 | 5.689781 | .979259 | 3.29877e-7 |
| 2 / AV x² | O8,O9 | 6.343363 | .450 | 5.893363 | .986520 | 2.50249e-6 |
| 2 / AA+30000 PP | O4,O6 | 1.888327 | .600 | 1.288327 | 3.305778 | 1.22695e-7 |
| 3 / AV x³ | O8,O9 | 7.019042 | .525 | **6.494042** | .971991 | 3.02201e-6 |
| 3 / AV x²(1-.4x) | O8,O9 | 5.898177 | .825 | 5.073177 | .999276 | 3.67977e-6 |
| 3 / AA x³ | O4 | 6.855830 | .525 | 6.330830 | .971585 | 4.05086e-7 |

不同动量幂次的共同系数不能脱离 reference 与表达式直接当同一物理耦合比较。
SS350 与上一版最新背景分析吻合；新候选排序表明实现确实能离开 SS，并非判定 LZ 发现了 AV 暗物质。
单事件附近的谱形可被提高幂次调节；这尤其需要将来的独立约束与搜索统计校准。
所有结果 inference_tier=approximate_recast，official_reproduction=false，local_pvalue=global_pvalue=null。

## 实際检查、修复与计数

1. 全套测试与项目要求的 validate：**605 passed，0 failed，0 skipped**。
   基础物理比较覆盖量纲、16 个方向、AA 相关性、9 个 bilinear 的独立领先项、干涉、数值失败门槛和反馈。
2. 外部核模型：2 次 Fortran 运行，100 个响应插值比较，预设 0.3% 相对+2e-7 绝对容差全部通过。
   这是核模型的插值基准，不是高能核散射实验验证。
3. 全 9 个候选独立重写 Poisson+Gaussian NLL 算术：最大误差 1.14e-13；reward 算术误差零。
   十个参数的有限差分梯度相对归一化误差最大 8.45e-9，预设容差 2e-4。
4. 对第一轮和第三轮共 6 个候选换起点重新拟合，全收敛；最大 NLL 差 1.21e-9，预设容差 1e-3。
5. 第三轮三个候选的能量积分步长从 .5 keV 减为 .25 keV：
   最大选中计数变化 4.84e-6，最大 PDF total variation 1.62e-6，预设容差均 1e-4。
   这只检验积分稳定性，不扩展物理响应可信范围。

实际发现并修复了一个影响评分逻辑的问题：第一次未收敛的背景零假设被错误缓存，使后续候选可能获得 reward。
现在只缓存通过收敛判据的零假设，最多三个记录完整的起点；历史参数仅作起点，必须重新计算。
旧运行 `benchmarks/f_agent_assistant_20261013/` 已添加 INVALIDATED 标记并保留，不能拿它的 reward 当结果。
新运行冷起点和首次暖起点均未通过严格门槛，第三次收敛后才给所有候选评分。
另修复 ledger 将 physics 结果误计入优化调用的问题，并做了回归测试。

复查脚本曾把返回的概率误当 log 概率，导致错误的 PDF 比较。该脚本已修正，
初次检查目录保留 INVALIDATED；正式 `f_final_checks_v2_20261013` 全部通过，生产似然未因此修改。

正式闭环计数：3 次 assistant 提案、9 张不同候选卡、9 次物理评分工作、12 次 profile 尝试、
10 次通过收敛门槛、1050 次优化目标调用。另有上述 6 次独立复查 profile，单列不混入闭环计数。
9 张卡不是 9 个独立自旋基底：这里探索了 SS、AA、AV、AA+PP 及不同 coefficient functions。
外部 API=0，付费调用=0，toys=0。605 项测试数量不能代替上述物理/数值证据。

## 文件、命令和下一步

新增主要源码：`f_grammar.py`、`f_matching.py`、`f_nuclear.py`、`f_lz_latest.py`、`f_agent.py`。
修改 CLI、版本和旧 Ledger 的计数逻辑；历史 SS 命令保留。
本轮开始前备份：`logs/amplitude_f_before_20261013/`。没有修改 modified-gravity 项目。

复核证据：

- `benchmarks/f_agent_verified_20261013/summary.json`：正式闭环计数与状态。
- `benchmarks/f_agent_review_20261013/summary.json`：独立 NLL/梯度/reward 与三次重拟合。
- `benchmarks/f_final_checks_v2_20261013/summary.json`：实际 Pauli 映射、另外三次重拟合、积分收敛。
- `benchmarks/f_capability_final_20261013/coverage.json`：16 个方向逐一核查及 unsupported 原因。
- `benchmarks/f_spin_bank_20261013/manifest.json`：外部核响应来源/hash/插值比较。
- `configs/f_proposals_20261013/verified_round{1,2,3}.json`：本人实际提交的提案。

已存在、可直接执行的全套复核命令：

```bash
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
```

读取已完成闭环的安全恢复命令（不新增拟合）：

```bash
.venv/bin/python -m dm_discovery amplitude-f-agent \
  --config configs/f_agent_assistant_20261013.json \
  --output benchmarks/f_agent_verified_20261013 --resume
```

最重要的后续工作是扩展已声明但未评分的高阶核流/s 依赖匹配，并对高评分动量依赖候选做核响应与
背景假设敏感性检验。当前背景数据缺口未消失，不宜靠继续提高多项式阶数声称新物理。
新 full-F provider 接口可以继续接 API，但本轮只完成 mock 和 assistant_file，未发任何真实 API 请求。
