# 已知模型独立验证与数值修复（2026-10-18）

## 本轮结论与范围

本轮继续现有 amplitude-first 工程：先声明外态与 on-shell 顶点，构造相关
F-vector/完整逐自旋振幅，再匹配至已支持的核响应。没有改成 Lagrangian 搜索，
没有修改数据、背景或历史排名，也没有启动新的候选搜索、DE 拟合或付费 API。

目标与预先容差见 [目标 MD](KNOWN_MODEL_VALIDATION_GOALS_20261018.md)。
旧源码及此前失败点保存在 `logs/known_models_before_20261018/`；基线 commit
为 `5e77dee1d472962c7eca8e13ffb8d535f87714a7`。新 evaluator 为
`deterministic-evaluator-0.18.0`，旧评分缓存和恢复记录不能跨 source fingerprint
直接使用。新的独立振幅检验为 `synthetic_test`、`dataset_hash=null`，没有实验显著性。

| 项目 | 实现 | 主链集成 | 本轮独立验证 | 仍不支持/不应推出的结论 |
|---|---|---|---|---|
| 小分母与相消 | on-shell 分母、数值状态、关联标量极点差、高精度 Born 构造 | 各自对应的振幅路径；通用未解决相消无 reward | 软极限、换单位、极端相消、正反过程 | 并非任意表达式的稳定化证明 |
| 两个 Majorana 暗态的 Higgsino Z 交换 | 新增受限 `MajoranaTransition`；暗端 V、核子端 V/A | FCandidate → matching → Xe → 固定 LZ signal bank | 独立 Weyl 旋量、逆过程、归一化、有限能量分波 | 一般 Majorana 混合、带电伴态、弹性 EW loop、遗迹丰度 |
| spin 0 实标量 Higgs portal | 既有 scalar pole 路径；新增命名基准 | 原有 scalar matching 路径 | 完整 2×2 自旋矩阵、解析 trace/截面、NR 系数 | 一个控制模型不能证明所有标量 F-space 完备 |
| spin 1/2 Dirac 标量 portal | 既有 scalar pole 路径；新增命名基准 | FCandidate/NR | 完整 4×4 矩阵、解析 trace/截面、NR 系数 | WIMP 是粒子类别，不是唯一可验证的振幅 |
| spin 1 实矢量混合标量 portal | 两个相关 pole，保留相反 residues | 原有 vector matching；近简并代数式同时用于 matching | 全部三个极化态的 6×6 矩阵、trace/截面、NR 系数 | 不是动能混合暗光子的吸收模型，也非全能量 UV 验证 |
| 暗光子作为 mediator | 既有 massive vector exchange | 点核子电荷近似下的振幅 | 独立 V×V 振幅，点中子电荷为零 | 未加入核子磁矩/有限 q 电磁 form factors |
| QCD axion 的导数耦合 Born 子振幅 | 新增 `DerivativeScalarBorn` 稳定构造 | 独立核子振幅工具，未开放轻质量搜索/实验评分 | 导数顶点 vs 独立 PS poles + 固定 contact | 完整 QCD/chiral matching、介子与其他接触项、探测器信号 |
| 暗光子本身是入射 DM | 未实现完整相关过程 | 未集成 | 不标通过 | 电子/原子吸收与介质响应；核子 2→2 并不能代替 |

## 1. 相消与极点：具体修了什么

### 1.1 不能用绝对 GeV 阈值识别物理 pole

旧判定 `abs(den)<1e-13*max(M²,1)` 会把软 axion 的非零分母误判为 pole。
此前失败点是 m_a=5.7e-15 GeV、p=m_a×10^-3；其
s−m_N²=1.07036791513e-14 GeV²，并不在中间核子的 pole 上。

现用 on-shell 恒等式（p_1/p_3 为入射/出射暗粒子，p_2 为入射核子）：

\[
M^2-r_s^2=(M-m_N)(M+m_N)-m_a^2-2p_1\cdot p_2,
\]
\[
M^2-r_u^2=(M-m_N)(M+m_N)-m_b^2+2p_3\cdot p_2.
\]

相同注册质量的第一项先精确消掉。判定误差按参与求和的各项量级缩放，
没有固定 GeV 地板。区分：声明的 invariant 恰在 pole 位置；接近 pole 而
输入精度不足；分母虽小却可解析。真正的 pole 不擅自加 width。
这里的 pole 诊断是分母/注册通道诊断，非“任何零分母都必有非零 residue”定理。
恰好抵消的已注册 residues 应先在代数层消去。

### 1.2 两个相反标量 residues 的稳定求值

混合标量媒介的正常振幅含有

\[
\frac1{M_1^2-t}-\frac1{M_2^2-t}
=\frac{(M_2-M_1)(M_2+M_1)}{(M_1^2-t)(M_2^2-t)}.
\]

`scalar_exchange_blocks` 只在顶点完全一致、residue 精确相反的结构匹配时
使用该恒等式；不同质量使用上式，相同质量得到解析零。scalar/vector 的
matching 也使用同一关联，避免振幅修好了但 NR 系数仍直接相减。
测试包含只差一个浮点 ULP 的媒介质量。这里没有任意裁零、取绝对值或加宽。

### 1.3 导数 axion–核子 Born 的极端相消

声明顶点系数 c_N=C_N/(2f_a)，以及 g_aN=2m_N c_N。
在本文件约定下，完整点核子 Born 构造满足

\[
\mathcal M_{\partial a}
=\mathcal M_{PS,s}+\mathcal M_{PS,u}
+\frac{g_{aN}^2}{m_N}\bar u_N' u_N.
\]

只拼两个 pseudoscalar poles 会遗漏固定 contact。上述等价关系只针对这里
指定的 Born 构造，不宣称已经包含完整的 QCD axion 有效相互作用。

旧失败点 p=0.01 GeV、cosθ=−1：各项总量级约 1.10e-24，完整矩阵范数
约 1.65e-78；float64 直接相减给出约 6.49e-40 的误差。只报告相对于每个
diagram 的 1e-15 误差会掩盖完整振幅错了约 1e38 倍这一事实。

新生产路径直接缝合导数顶点，用局部 80/110 位精度和稳定 on-shell 分母；
独立参考以 Weyl 旋量构造 PS poles + contact，使用 120 位精度。两者不共享
生产旋量/γ 矩阵。输出前检查精度提升后的相对收敛。对不能表示、未证实的零
或未收敛结果明确报数值错误，不自动变成物理排除。

其余一般振幅用补偿求和及跨构造块的舍入误差检查。此检查无法证明每个块
内部没有相消；需要另行注册解析恒等式或高精度实现，不能声称通用问题解决。

## 2. Higgsino：补的是哪个分支

新增有限的两个非简并 Majorana 暗态，质量范围和分裂窗口沿用现有工程。
暗端为 off-diagonal vector current，核子端允许 V/A。对于按质量排序的两个态，
选定约定

\[
\mathcal M_{21}=+i\,\frac{J_\chi^\mu
(g_{\mu\nu}-q_\mu q_\nu/m_Z^2)J_N^\nu}{m_Z^2-t},
\qquad \mathcal M_{12}=\mathcal M_{21}^{\dagger}
\]

（逆过程同时交换外态和动量）。反方向实现 −i；不把两个跃迁系数当作独立
自由数。对角 Majorana vector 仍不允许，新分支也不接受任意 axial 暗流、
混合 contact 或未注册 loop。

核子 vector 部分的低动量约定是

\[
|c_1^n|=G_F/\sqrt2,\qquad c_1^p/c_1^n=-(1-4s_W^2),
\qquad \sigma_n^{(\delta\to0)}=\frac{G_F^2\mu_n^2}{2\pi}.
\]

1080 GeV 基准给出约 7.41948e-39 cm²；这只是零分裂归一化参考，
不是非弹性核散射的完整截面。文献中另有约小四倍的旧归一化，已保留原始
不一致记录，不能为贴合旧数字随意把耦合除以二。
[Pospelov–Ramani Eq. 4 及随后说明](https://arxiv.org/html/2609.02775v1)
明确讨论 vector-like current 的四倍差异；
[另一推导 Appendix G.3](https://arxiv.org/html/2609.02608v2)提供交叉核对。

`higgsino_transition()` 默认只取相干的核子 vector 子振幅。另以明确给定的
核子轴荷 (1.36,−1.18) 检查 Vχ×AN 及纵向传播项的代数和 matching；这些输入
不是本轮从数据拟合出来的。尚未加入 induced-pseudoscalar 与有限 q 的强子
form factors，因此不能称为“全精度 Higgsino–核子模型”。

本轮验证 δ=±350 keV，逐自旋反过程关系、NR 转换以及有限能量分波。
零分裂的两个不同 Majorana 态需要显式 species orientation，当前新接口
不把它误当成对角矢量散射。放热实验预测还依赖入射激发态丰度，未由本轮计算。

## 3. 三种自旋的独立控制振幅

令 B_N=bar(u_N')u_N，g_N=f_N m_N/v，f_p=0.30、f_n=0.32、v=246 GeV，
m_h=125.1 GeV，m_DM=1000 GeV。本轮核子输入固定，没有把强子参数当作精确真值。

\[
\mathcal M_0=\frac{g_{SSh}g_N}{m_h^2-t}B_N,
\qquad g_{SSh}=0.1v;
\]
\[
\mathcal M_{1/2}=\frac{y_\chi g_N}{m_h^2-t}
(\bar u_\chi'u_\chi)B_N,\qquad y_\chi=0.1;
\]
\[
\mathcal M_1=g_{XXh}g_N
\left(\frac1{m_h^2-t}-\frac1{m_\rho^2-t}\right)
(-\epsilon'^*\!\cdot\epsilon)B_N,
\quad g_{XXh}=\frac{2m_X^2}{v_D}\sin\alpha\cos\alpha,
\]

其中 v_D=5000 GeV、m_ρ=500 GeV、α=0.02。标量与矢量三点耦合质量维数为 1，
fermion Yukawa 维数为 0；上述 reduced 2→2 振幅均无量纲。程序分别检验单位缩放。
这些均由合法顶点与传播子构造，局域 pole residue 为顶点乘积；第二个 vector
portal pole 的 residue 符号相反。真实散射网格 t≤0 没有访问 timelike pole，
因此网格检验本身不应被称为对复运动学 factorization 的独立证明。

完整 Higgs portal 的模型背景可参见
[GAMBIT 的三种自旋研究](https://arxiv.org/abs/1808.10465)；
两个混合标量的 vector portal 及干涉截面参见
[Baek–Ko–Park–Senaha Eq. 9/16](https://arxiv.org/html/1212.2131v3)。
我们采用这些明确的散射子振幅，不计算论文中的全部模型约束。

独立参考使用 Weyl 旋量的谱平方根；生产路径使用 Dirac 表示。
矢量极化参考采用快度 boost，独立于生产分量公式，并包含两个横向态与纵向态。
两条路径共用输入质量、核子耦合与外部四动量；这里的独立性针对旋量/极化
代数及解析 trace/截面，不是独立核响应或探测器验证。
除逐自旋矩阵外，另检验解析 spin averages：

\[
\overline{|\mathcal M_0|^2}=|K_0|^2(4m_N^2-t),
\]
\[
\overline{|\mathcal M_{1/2}|^2}=|K_{1/2}|^2(4m_\chi^2-t)(4m_N^2-t),
\]
\[
\overline{|\mathcal M_1|^2}=|K_1|^2(4m_N^2-t)
\left(1-\frac{t}{3m_X^2}+\frac{t^2}{12m_X^4}\right).
\]

K 是各式中去掉自旋结构后的标量 prefactor。阈值总截面与独立的
μ²|c_1|²/π 比较；标量、矢量的 c_1 包含 1/(2m_DM)，不能沿用 Dirac
的归一化而漏掉此因子。坐标退化点继续计算正常的完整矩阵，F 投影返回
`coordinate_degenerate_use_regular_matrix`，不伪造一个发散 F 为新物理。

## 4. 独立验证、主链对照与限制

最终源码的两轮结果为 `known_models_verified_grid1_20261018`（976 个检查）和
`known_models_verified_grid2_20261018`（1186 个检查），均通过。
合计 2162 个逐点/派生量比较，不是 2162 个独立理论或拟合。

| 独立全自旋振幅比较 | 两网格最大相对误差 | 容差 |
|---|---:|---:|
| 实标量 Higgs portal | 8.50e-16 | 1e-10 |
| Dirac 标量 portal | 9.87e-16 | 1e-10 |
| 实矢量混合标量 portal | 6.71e-16 | 1e-10 |
| Higgsino 吸热/放热，含指定 V/A 核子流的最坏情况 | 7.65e-15 | 1e-10 |
| 暗光子 mediator | 8.32e-16 | 1e-10 |

表中稍向上取整。Born 的两种独立高精度构造在转换至 float64 后输出一致；
这是输出精度下的一致，不代表解析误差严格为零。80/110 位提升的最大相对
变化为 1.91e-26，小于预先容差 1e-20；逐点记录同时给出 diagram 和总振幅量级。

机器可读逐点结果保存在 `benchmarks/known_models_*_20261018/pointwise.json`；
每轮 protocol 记录源码和独立参考哈希、运动学网格、容差、evaluator。
网格 1/2 的内点不同，包含阈值和前/后向公共边界；它们是有限区域数值验证。
单测、数值验证与解析恒等式的证明层级不能混为一谈。

全部验证使用预先声明的 full-spin/trace 相对容差 1e-10，F 重建 1e-8，
独立 leading NR 系数 2e-7，高精度提升 1e-20。有限 q 下 leading NR 矩阵
余项的最大值约 2.75%（三种 scalar-portal 控制）和 0.246%（Higgsino）。
这与相对论矩阵的约 1e-15 数值误差不是一回事，也不是核多体或探测器误差界。

分波检查只约束指定外态、有限能量、有限角动量与已检查的求积收敛。
跃迁块使用相应奇异值约束；不宣称完整 coupled-channel、全能量或 loop unitarity。

Higgsino 的固定前向对照使用原核响应、原 LZ detector kernels 和背景输入，
将新 Majorana 跃迁与旧的相同实 vector 块比较。全局相位应消失于事件率，
这是集成/回归检验，而非独立物理基准。核子 axial 基准的代数测试不能
自动升级为已验证的完整 LZ axial 模型。

最终前向对照 `known_model_forward_verified_20261018/summary.json` 给出：
δ=+350 keV 的计数相对差为 0，δ=−350 keV 为 6.67e-16；归一化二维
log-template 系数的最大绝对差为 2.85e-14。基准仍使用原 halo/入射态丰度
假设；尤其放热态的高计数不能用来断言该态实际存在或占据全部 halo。

固定背景仍为 `activity_selection`；数据哈希
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`，背景 bank
`bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`。
任何后续基于这套实验近似的结果仍是 `approximate_recast`，不是
`official_reproduction`。本轮 `fit_calls=0`、`ranking_changed=null`、
`global_pvalue=null`；没有新的质量偏好、spin 排名或发现结论。

## 5. 仍然缺什么

- 完整 QCD axion：需要明确 chiral EFT 阶数及相应的介子、contact、核/原子响应，
  不能从修好 Born 数值相消直接推出已经能分析真实 axion 信号。
  本轮质量/核子耦合压力测试参考 [1511.02867](https://arxiv.org/html/1511.02867v2)。
- 入射暗光子 DM：典型吸收过程是 A'+Xe→Xe⁺+e⁻，需要电子/原子与介质响应。
  [1412.8378](https://arxiv.org/html/1412.8378v2)讨论的是这类吸收问题；
  有 spin-1 核子散射坐标并不自动包含它。
- Higgsino：其他电弱通道、带电伴态、弹性 loop、induced-pseudoscalar、
  有限 q 核子 form factors、激发态占比和宇宙学历史均未完整计算。
- 一般相消：目前识别具体关联恒等式；任意 F 表达式内部稳定化和任意 pole/loop
  仍需专门构造与验证。失败继续保留为未解决，不获得 likelihood reward。
- LZ 原来的高能核响应与尾部不确定性没有因本轮振幅修复而消失。

本轮不需要新增实验输入来运行已交付的振幅基准；以上缺口中有些需要新增
理论构造，有些需要不同的实验响应数据，应分开推进。

## 6. 复现入口

最终源码回归：**982 passed，127.74 秒**；最终两组独立物理基准与固定探测器
前向对照均通过。原先全套检查的两个失败来自历史源码哈希锁定，新版以明确
的兼容哈希解决，未删除旧约束或修改历史 manifest；额外测试仍会拒绝篡改的
物理 helper 和 detector source。全部早期失败日志与最终成功日志保存在
`logs/known_models_validation_20261018/`，该目录同时保存最终源码快照、产物
哈希和 `summary.json`。测试数量仅表示软件回归，独立物理误差见上表。

本轮最终源码 fingerprint 为
`5de4d552fbd50c96147cfc1c1d54c48a4018b16e60aa9ee0d93081a3cf0ba576`。
历史中间轮的目录没有覆盖；`verified_grid1/2` 和 `forward_verified` 才是
这里引用的最终版本。

从项目根目录执行（每次使用尚不存在的 output 目录）：

```sh
PYTHONDONTWRITEBYTECODE=1 OPENBLAS_NUM_THREADS=1 .venv/bin/python -B benchmarks/known_models_20261018.py --output benchmarks/known_models_next --grid 2 --partial-waves
```

固定探测器前向回归入口为 `benchmarks/known_model_forward_20261018.py --output <新目录>`。
全套回归入口为 `.venv/bin/python -m pytest -q -p no:cacheprovider`。
源码有改动时必须重新记录 source fingerprint，不能借用本轮报告冒充新版本通过。
