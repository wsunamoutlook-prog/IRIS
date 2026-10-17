# 多 A、多 F 与 differential evolution：三轮实际搜索报告

2026-10-13。继续现有 dm_discovery；amplitude-first，不构造 Lagrangian。

## 结论

本轮确实搜索了多个自旋方向、多个 F 的组合，并用 differential evolution
优化连续参数。3 轮实际反馈，共 11 个搜索阶段、9 种声明的支持/动量幂组合；
主搜索 564 次 DE 目标调用，两个单结构公平对照另有 120 次，总计 684 次。
这不是 684 种独立理论。提案由本对话助手读取真实反馈后形成，未调用付费 provider，
未训练模型权重，未做 toys。

多结构搜索找到 A14 主导的候选。删项和连续参数对照后，A14 单方向比增加弱小分量更划算。
在本轮有限预算、可评分范围和固定 LZ 模型内，A14 对照 reward 为 8.318907，
AA 同预算 DE 对照为 8.124698，差仅 0.194209。这个小差距不能支持粒子识别、
唯一相互作用、质量测量或发现显著性。更复杂的组合没有在本轮胜过单方向对照；
这不等于排除了其他多结构/F 空间。

原始 DE 都按预先声明的代数和迭代预算停止；没有全局最优或完整优化收敛证书。

## 固定的数据、物理和统计边界

- 数据仍为 2026-10-12 measured-EC `activity_selection` LZ 条件二维近似 likelihood。
  事件、背景、测量约束、增益响应、halo、核响应及复杂度权重全部固定。
- p/n 是核子振幅。此次评分并未凭空给一般核子振幅增加 Fermi/CMS 通道预测。
- 使用已支持的一体 NR 响应；一般 s 依赖、高阶核内速度流等未被静默截断后评分。
- `approximate_recast`，`official_reproduction=false`，`local_pvalue=global_pvalue=null`。
- Reward 沿用 `2 Delta logLik - 0.15 C`。C 是原来的坐标依赖复杂度计数，
  不是 AIC、Bayes evidence、算符维数惩罚或基底不变的物理量。
  较高 reward 不能直接转换成发现 sigma。

## 实际搜索的 F 空间

这次的每个有限提案形如

\[
\mathcal M_N=\alpha c_{\rm ref}\,u_N
\left[s_0x^{k_0}(1+b x)\mathcal C_0+
\sum_{j=1}^{K-1}r_j s_j x^{k_j}\mathcal C_j\right],
\qquad x=-t/(0.25\,\mathrm{GeV})^2,
\]

其中 `u_p=1, u_n=r_np`，`c_ref=1e-8 GeV^-2`。C 可以是直接的 A 方向，也可以是
带固定相关系数的正规协变构造。s_j 是声明的数值坐标尺度，以固定参考运动学下的
预测计数确定，不使用观测事件拟合它；它不是额外物理参数。alpha 由内层归一化拟合确定。
C 均采用项目中质量维数二的归一化，故完整 M 的质量维数为零。

- 提案层决定支持、构造块、整数动量幂和参数范围。本轮使用 2–3 个块，
  **没有把整个物理空间重新限制为 K<=3 个 A 方向**；一个相关协变块可以包含更多 A。
- DE 优化 `log10(m_chi), delta, r_np, r_j, b`。三块提案有六个连续搜索坐标，
  两块有五个；单结构对照优化质量、分裂、p/n 比三个坐标。
- 共同强度和相同的实验 nuisance 用原 SLSQP/KKT 门槛 profile，
  **每一个 DE 参数点都重新 profile nuisance**。不固定背景参数来制造拟合改善。
- 本轮只有一个跨各块共享的 n/p 比，不是每个 F 的 p/n 完全独立搜索。
- 本轮取常数、多个 t 幂和可带零点的线性修饰；pole、loop 和一般 s 依赖不是这批提案的扫描内容。
  这是明确的有限子空间，不宣称穷尽所有合法 F。

直接使用过 A1、A2、A4、A5、A6、A8、A13、A14，以及 TT、TVq、TAq 等相关协变构造。
例如 TVq 是 `i q_nu (chi-bar sigma^{mu nu} chi)(N-bar gamma_mu N)/Lambda_ref`，
其领先匹配包含 O1*q²、O4*q²、O5、O6；TAq 打开 O9。
这些名字指核子层面的振幅构造，不等同于已确认的电磁 mediator 或 SM completion。

本轮使用的支持与动量幂均通过现有编译器逐项检查；未实施 P、C 或 CP 的默认筛除。
完整逐自旋匹配残差、逆通道关系和有限能区部分波条件继续生效。

## 真实的三轮反馈

1. 第一轮：四组不同三块组合，直接覆盖不同自旋/动量/速度方向，不使用 AA/AV 名称作为搜索菜单。
   192 个 DE 点。最佳是 A8+A14+A2，reward 7.322722。
2. 第二轮：依据第一轮结果细化胜出组合，加入张量—导数干涉和低分裂高动量幂的竞争解释。
   192 个 DE 点。最好组合仍未超过第一轮；低分裂组合 reward 5.258616。
3. 独立分解显示第一轮最佳中 A14 占约 94% 的孤立分量计数。
   两次删项复核发现，单独 A14 的原始拟合也稍好；第三轮因此测试 A14+A2 与 A14+A8，
   并明确给一个提案零系数起点。第三轮 180 个 DE 点。
   零系数起点是助手明确提出的结构删减，不能冒充 DE 随机发现了精确的零。

同时给 AA 与 A14 各做 60 点、相同质量/分裂/pn 范围的 DE 对照。
这控制了“只是比旧固定点更充分地调参”的影响；同样点数不保证不同维数搜索具有相同优化精度。
第三轮 `A14_A2_sparse_start` 的最优实际只有 A14 非零，报告中不把它计作胜出的两方向模型。

初轮质量范围 500–3000 GeV、分裂 -100–380 keV；后续聚焦/竞争范围逐轮预先写入 proposal。
第三轮和单结构对照质量范围为 500–5000 GeV、分裂 330–390 keV。
另有第二轮低分裂 -100–60 keV 的竞争提案。每轮具体范围、种子、初始点和预算均保存在 configs 与结果中。

## 统一比较

| 候选 | $2\Delta\log\operatorname{Lik}$ | Reward |
|---|---:|---:|
| 旧 AA 固定点 | 8.284397 | 7.984397 |
| AA，DE 单构造块对照 | 8.424698 | 8.124698 |
| A14，DE 单方向对照 | 8.618907 | 8.318907 |
| A14 + A2，真正的两方向组合 | 8.523082 | 7.848082 |
| A14 + A8，真正的两方向组合 | 8.584715 | 7.759715 |
| A8 + A14 + A2，第一轮三方向组合 | 8.522722 | 7.322722 |

![同一 LZ 输入下的比较](../benchmarks/f_de_delivery_20261013/comparison.png)

每组的全部阶段结果：

| Family/stage | DE calls | Best verified reward | 2 Delta logLik |
|---|---:|---:|---:|
| density_pseudoscalar_mix | 48 | 6.853103 | 8.053103 |
| velocity_longitudinal_mix | 48 | 7.082208 | 8.282208 |
| mixed_spin_velocity | 48 | 7.322722 | 8.522722 |
| tensor_pseudoscalar_mix | 48 | 6.968129 | 8.168129 |
| mixed_spin_refinement | 48 | 7.322722 | 8.522722 |
| tensor_derivative_interference | 48 | 7.195627 | 8.320627 |
| current_interference | 48 | 7.319363 | 8.444363 |
| low_split_momentum_mixture | 48 | 5.258616 | 7.058616 |
| A14_A2_sparse_start | 60 | 8.242337 | 8.542337 |
| A14_A2_mixed_start | 60 | 7.848082 | 8.523082 |
| A14_A8_interference | 60 | 7.759715 | 8.584715 |


## 当前最好条件候选的参数

A14 单方向 DE 对照：

- 入射质量 1296.518454 GeV；分裂 +362.151435 keV；n/p 比 -0.994734。
- 选中信号计数约 0.971074；这不是观测到了约一个 DM 粒子的结论。
- 在项目的 A 归一化下，F14^p=-0.0812270621 GeV^-2，
  F14^n=+0.0807992992 GeV^-2，其余 F 为零。共同整体符号无可观测意义。
- A14（人类一基编号，源码 direction=13）为

\[
\mathcal A_{14}=
\left[\bar u_{\chi_b}\frac{\gamma\cdot\ell}{2m_N}\gamma^5u_{\chi_a}\right]
\left[\bar u_N' i\gamma^5u_N\right],\qquad \ell=p_2+p_4.
\]

其领先自由核子结构为 O13；非弹性核计算还包含必需的相关 O6 项。
这说明搜索找到了一个不同于 AA/AV 的可评分方向，不说明发现了一种新基本粒子。

公平 AA 对照为 747.514753 GeV、+346.074493 keV、n/p=-1.102922。
质量、分裂和 p/n 随结构变化明显；这些是有界优化点，**不是置信区间或参数测量**。
相同预算、有限种子、未评分边界、已知实验/核模型缺口均限制这种比较。

## 数值与工程验证

- 改动前 649 项测试通过；新增 DE/缓存/反馈检查后 654 项通过；
  修复下述方向字段并加入回归检查后，当前全套 **656 passed**。
- 原 SS、AV、AA 固定基准重算，reward 与旧版本完全一致。
- 缓存只复用同一响应数组；与原始前向链比较计数、形状和增益导数。
  没有在物理参数空间拟合 surrogate，也没有将单独分量的 rate 简单相加而丢掉干涉。
- 最终独立核对 26 份结果的 Poisson+Gaussian likelihood 算术和 reward；
  最大绝对 NLL 误差 1.14e-13。
- 对三个不同支持/幂结构，独立分段 Gauss 求积、改变 nuisance 起点、
  加密逐自旋匹配检查并加入 F 多项式零点附近的点。
  计数最大相对误差 4.63e-07，形状 total variation 最大 4.73e-07；
  预设容差均为 1e-4。换起点 NLL 最大差 2.99e-10，预设 1e-3。
- 加密自由核子振幅的最大 NR 截断残差 2.357%，低于原定 10% 门槛。
  这不是高 q 核多体误差的验证，也不是 LZ 官方完整复现。
- 有限能区部分波约束施加在最终拟合归一化上。仍不是全能区、完整耦合道 S 矩阵证明。

## 实际发现并修复的缺陷

不等质量 audit 原来对直接 F 提案也做数值逆投影。约 3 TeV 的一个 A14+A8 候选
在检查点的 chart 病态，因此错误地把 active directions 记录为 []；实际振幅、核谱、likelihood 非零且正常。

已修正为使用已知直接 F，再验证 `chart @ F = full spin matrix`。
旧源码和结果保留；evaluator 更新至 0.9.2，来源哈希使旧运行不能被悄悄续写。
四个代表候选重新执行完整 evaluator，**reward 差及参考计数差均为零**。
出问题的方向字段从 [] 正确变为 [7,13]，即人类编号 A8、A14。

完整 DE 轨迹属于 0.9.1；0.9.2 是事后的审计字段修复与四点回归，不冒充重跑了整个 DE 搜索。
已逐文件确认核匹配、核率、响应、似然和优化器公式未变。原始 source snapshot 与当前修复后的 snapshot 都保留。

## 未评分点与剩余限制

684 次 DE 调用中，最初 574 点获得筛选分数：

- 84 点没有非零接受信号，包括运动学关闭/领先信号为零的情形；按原政策保留未评分。
- 16 点在近关闭或稀有同位素主导区没有通过原能量积分收敛门槛，未发放 reward。
- 10 点 nuisance profile 未收敛；换起点后全部达到原 KKT 门槛，筛选分数均较低，未改变排序。

对两个求积失败点做了独立 8/16 阶分段 Gauss 诊断，发现计数可稳定求出。
其中 A14 点所需归一化受有限能区 unitarity 强烈限制；AA 点并不受同样的计数上限抑制。
**不能据此把所有未评分边界点当物理排除，也不能宣称当前最优覆盖了这些点。**
诊断没有偷偷替换生产积分器或补写原 DE 分数；开放这些点需要新的求积执行规范和重跑。

实验 EC 极端尾部、高能 NR 响应与高 q 核模型误差仍是现有 approximate_recast 的限制。
此次没有通过改背景、调实验误差或放宽物理容差获得更好的结果。

下一项最直接的数值工作是将已诊断可行的端点分段 Gauss 方法做成经过独立校验的生产积分备选，
然后在新版本/新预算下重跑相关边界。进一步宣称结构偏好还需要统计校准和实验/核模型敏感性分析。

## 计数与文件

- 684 次 DE 目标调用：主搜索 564 + 单结构对照 120。
- 11 个搜索阶段，9 种声明的支持/幂组合；另有两个单结构对照。
- 35 次完整 `LatestFEvaluator.evaluate`：搜索 finalists 22、单结构对照 4、旧基准 3、
  删项 2、元数据修复复算 4。重复验证不另算独立结构。
- 所有保存的 profile/重启合计 683 次，优化目标求值 63430 次。
  这些数字不等于内部全部自旋矩阵或核响应函数调用数。
- 付费 API=0，toys=0；提出方案的是当前对话中的助手，不把 mock 当成真实智能搜索。

关键文件：

- 目标：[F_COMBINATION_DE_GOALS_20261013.md](../F_COMBINATION_DE_GOALS_20261013.md)
- DE 驱动：[f_de.py](../src/dm_discovery/f_de.py)
- 回归测试：[test_f_de.py](../tests/test_f_de.py)
- 三轮提案：[第一轮](../configs/f_de_round1_20261013.json)、[第二轮](../configs/f_de_round2_20261013.json)、[第三轮](../configs/f_de_round3_20261013.json)
- 原始记忆链：[memory.json](../benchmarks/f_combination_de_20261013/memory.json)
- 统一交付：[summary.json](../benchmarks/f_de_delivery_20261013/summary.json)
- 独立复核：[summary.json](../benchmarks/f_de_final_review_20261013/summary.json)
- 修复与复算：[summary.json](../benchmarks/f_de_metadata_verified_20261013/summary.json)
- 数值边界诊断：[summary.json](../benchmarks/f_de_quadrature_diagnostic_20261013/summary.json)

当前可执行的有界回归命令：

```sh
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -m pytest tests/test_f_de.py tests/test_f_extensions.py -q
```

启动一份新的第一轮搜索（输出目录须不存在；先通过 validate）：

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python benchmarks/f_de_run.py --proposal configs/f_de_round1_20261013.json --output benchmarks/f_combination_de_next
```

后续轮必须读取新运行的 memory 并生成匹配其哈希的新 proposal，不能直接把历史第二轮配置强行续进去。

Dataset SHA-256: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`

DE campaign source SHA-256 (0.9.1): `552db6dc3fccda93b67237021fad3c95cad8494193f462bf38cd23ef077a0645`

Current source SHA-256 (0.9.2): `c69e19f829332814508b47d243a769cc7f0da6f06cbb2f03c86109092eec0f09`
