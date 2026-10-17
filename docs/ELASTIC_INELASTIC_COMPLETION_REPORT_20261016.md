# 两种自旋的弹性与非弹性核散射：执行报告

## 状态与结论边界

本轮继续现有项目。目标先写入 `ELASTIC_INELASTIC_COMPLETION_GOALS_20261016.md`，
之后修改振幅和核响应；没有引入 Lagrangian，没有更换 LZ 事件、背景、探测器响应或 halo。
数值结果部分须以本报告末尾的最终汇总产物为准；初始搜索和失败尝试均保留。

这次完成的是**有限局域振幅空间的构造扩展、可验证子空间的核响应和有预算的搜索**。
它不是所有可能的弹性／非弹性核散射理论都已实现，更不是连续参数的穷尽搜索。
外态为同自旋的 massive chi_i N -> chi_j N；氙核保持基态。
分别计算 delta=0、delta>0、delta<0，不自动假设两个暗态同时存在特定丰度。
这里的非弹性指暗态改变质量；核激发后发射gamma、电子散射、吸收和辐射过程不在本轮范围。

## 实际新增能力

| 环节 | 本轮内容 | 明确的边界 |
|---|---|---|
| spin-0 | 复用四个 generic spin structures、D<=8 局域构造及物种关系；独立 p/n 的 F 和非弹性复相位；新增一致响应中的 DA/O3 评分 | 完整 D8 生成不等于所有 s 依赖均可在核内评分 |
| spin-1/2 | 建立 S/P/V/A/T Clifford 张量和所有允许 metric/epsilon 收缩的 D<=8 冗余生成规则 | 714 个槽不是 714 个独立物理结构；完整 on-shell 商空间未求完 |
| 非弹性匹配 | 精确使用不等质量外态 Dirac 方程，化简自身流与 k/l/q 的收缩；反通道取适当共轭 | 仍缺部分 tensor/epsilon 的 delta 敏感项 |
| 核响应 | 两种自旋共享 O1、O3--O15 的一致 one-body 响应；包含 Phi、Delta 及干涉，允许复 p/n 系数 | 不包括 O2、Uvv、一般高阶内禀核子速度流；不是两体流计算 |
| 数值稳定性 | 独立直接折叠、Gauss 阶数加密、核响应逐点交叉检验；相消失败保留 | 不用绝对值、裁零或正定投影掩盖错误 |
| 搜索 | DE 优化质量、质量差和多个 A/F 的连续系数组合；另外 profile 总信号及相同背景 nuisance | 有限预算与坐标先验；未证明全局最优，也不是已校准的自旋判别 |

`src/dm_discovery/fermion_space.py`、`on_shell_contacts.py` 和
`complete_nuclear.py` 为本轮主要新增源码。旧分支仍可运行。
新 FermionSpace 已接入本轮有审计记录的 DE runner；原 provider/LLM 主接口还没有统一全部新类型。
因此不能把这个有界研究 runner 写成“全部生产 AI 闭环均已升级”。

## 振幅空间、维数与匹配

振幅保持 M_N=sum_a F_a^N A_a^N。每个规范化坐标的维数为2，F 的共同系数维数为-2；
显式动量除以 reference mass 只改变数值坐标，不降低 operator dimension。
reference=.25 GeV 不是推断出的 mediator 质量或 EFT cutoff。

spin-0 的既有有限 D8 构造有每核子12个独立局域系数；本轮搜索并未覆盖其中所有 s 方向。
spin-1/2 用 Clifford 完备性与4维不变量收缩给出冗余 spanning construction，
包含16个 d6、72个 d7、626个 d8 槽。独立计数仍为 null。
714次表示转换最大相对误差1.8508e-16；这是数值恒等检查，完备性论证另见
`FERMION_CONTACT_SCOPE_20261016.md`，不能从几个成功例子推断完备。

三种质量差上的2142个冗余槽测试，1041通过自由核子匹配门槛，112被精确 Ward 恒等式判零，
989仍不支持或未解决。后者包括793个尚未解析分类的 null/冗余诊断、82个 delta 敏感匹配、
48个一般 s、30个高阶内禀速度、24个匹配／外推问题及12个阶数未稳定的情况。
这些数目都不是独立物理方向数。失败状态不进入物理排除结论。

实际 DE 的 scalar 坐标为 S/P/V/A 的独立 p/n 线性 t 多项式，扩展组再加入 DA；
fermion 为15个可评分 chart 方向及扩展组3个 regular slots（42、289、111）。
非弹性允许相对复相位。没有 K<=3 截断，但方向16/Uvv仍不能评分。
其他可生成的局域张量不因为没有在本次有限 DE 中抽到就被说成不存在。
质量500--5000 GeV、delta -400--400 keV 是本次计算范围，不是自旋零质量的物理限制。

## 核物理验证及发现的问题

1. 用独立 dmscatter Fortran 程序检验 GCN/JJ55 两套相同核结构假设下的率比。
   两套 fermion 检查各700点，最大相对误差约3.65e-8；两套 scalar 检查各196点，
   最大约5.35e-9。共1792个成功率比检查，546次成功参考程序调用。
   预设容差为2e-4相对、1e-14绝对。率比参考是 O1；这不是独立验证绝对实验率或核多体模型。
2. 另用自由点核子的完整 Pauli 自旋迹检验绝对响应归一化，覆盖两种DM自旋和p/n；
   预设2e-13容差。它补充绝对点核子归一化，不能取代真实氙核验证。
3. 原外部参考在不同比例 p/n 的 O8/O9 干涉上不一致。按照 AFH 的响应公式逐项定位，
   独立副本中修正一个 isospin index 排序：-c8(tau1)c9(tau2)改为-c9(tau1)c8(tau2)。
   原源码、失败比对、修补文件均保留于 `.runtime/dmscatter-isospin-reference-20261016` 及旧benchmark。
   这是本地定位／修正，未声称已获原作者确认；生产公式没有用拟合参考数值来调节。
4. 组件插值检查不能保证相消候选的率误差。额外逐点检查先发现1.30%的局部误差；
   加密285--290、300--305 keV网格后，历史 A14 和当前领先 scalar 的4508点检查通过，
   其中964点率非零，最大相对误差3.3218e-4，低于预设1e-3。
   更密抽查还发现一个较差的初始 fermion 混合候选在极小 Xe134 贡献附近有相对误差26%。
   该失败没有删除；加密表也没有被宣称对所有候选具有统一相对误差保证。
   最终候选必须另行复核，初始 DE 只是筛选。

独立比对仍共享 GCN/JJ55 密度、halo 及 one-body 假设。这里的 synthetic_test 指
物理程序基准，不是重新生成实验观测。LZ 拟合一律是 approximate_recast。
参考：[AFH 响应公式](https://arxiv.org/html/1308.6288)、
[Lorentz-to-Galileo 字典](https://arxiv.org/abs/1806.01291)、
[dmscatter](https://arxiv.org/abs/2209.09187)。

## 仍然补不了或尚未完成的具体部分

- **完整自然氙的新增流**：当前公开且已核验的密度库缺 Xe124、Xe126。一致 M/Phi/干涉
  不能靠 Helm M 推出来。需要两种同位素的基态 one-body density matrices 或等价一致响应，
  包括归一化、模型与轨道约定及误差。现阶段只在这两个同位素按精确与 NR 阈值都关闭的
  吸热窗口使用新增全流响应。弹性／放热的旧受限流可以算，新增全流不能声称已补齐。
- **一般 s 和高阶内禀速度**：缺核内 current 推导和对应矩阵元计算，不是把 F 多加一项
  或多做一个 halo 积分就能完成。七个已有同位素的密度可以提供部分输入，但当前库不算这些流。
- **剩余非弹性 tensor 匹配、完整解析去冗余**：数学与实现工作尚未完成，不是不存在可行路线。
  例如D8槽158的 epsilon(V_chi,V_N,k,q) 振幅可以生成，但delta=350 keV时现有领先匹配的
  相对残差约0.516；需要补同阶delta项。这个缺口不能归咎于实验数据不足。
- **完整物种／暗态系统**：本轮主要优化 complex scalar / Dirac；real scalar、Majorana 的
  已有约束和测试不等于它们所有分支都被搜索。多暗态同时入射需要丰度和通道账本。
- **全部 pole/loop、两体流、全能区耦合通道 unitarity**：仍不具备。当前必要树级分波检查
  只约束声明的能区和振幅块，不能证明任意 UV completion 或完整 S 矩阵。
- **实验端**：本轮没有改变之前公开输入不足造成的二维背景／高能响应限制；也没有新增
  外部实验联合拟合。核结构缺口与 LZ ER/EC 尾部缺口是不同问题。

详细输入清单见 `SCATTERING_INPUT_GAPS_20261016.md`。

## 复现与统计说明

全套测试879通过、0失败、0跳过；新增模块针对性测试66通过。当前 evaluator=0.15.1，
source hash=43eabab229d7d41027608b445cd048d3dfc560673a1793e8ad131def98d9f164。
早期搜索、875项测试和其后新增绝对归一化测试的源版本分别归档，不伪装为同一运行。

LZ 数据 hash=7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e；
event hash=77ee32d20a94dae39bb97e89ea7791acf0f45734a02383f5e50351ee1e4e0429。
固定5个样本、1859个事件、2869个 bins；科学样本1710事件。
本轮表中的评分只来自这套冻结的 LZ 条件似然（neutron_tagged 配置）；没有加入
Fermi-LAT、CMS 或 XENON 的项，因此不是所有实验的联合排名。
所有中断／失败消耗计入总预算；未发起真实 API 调用和新 toys。

q=2(NLL_background-NLL_signal+background)仅为同一条件似然下的拟合改善。
两种自旋的参数数目、可评分范围和搜索充分程度不同，不能直接用q差宣称自旋选择。
未执行本搜索策略的统计校准，local_pvalue=global_pvalue=null。
GCN/JJ55 是模型敏感性比较，不是官方误差带；固定形状重拟合也不是在 JJ55 上重新完成 DE。

```sh
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -m dm_discovery validate --config configs/validation.yaml
```

有界搜索与最终复核已完成。汇总在 `benchmarks/elastic_inelastic_delivery_20261016`；
原始搜索、中断记录、失败检查和旧响应网格全部保留，没有覆盖。

## 已完成的新核响应组复核

以下是两轮初始 DE、两轮历史点保留的 fermion refinement 后，使用加密响应、重新 profile
总归一化和相同 nuisance 的结果。JJ55 列保持同一振幅形状，未在 JJ55 下另外优化质量和 F。

| 候选 | mass (GeV) | delta (keV) | GCN q | JJ55 q |
|---|---:|---:|---:|---:|
| spin-0，S/P/V/A/DA 的允许组合 | 851.6791 | 361.2545 | 8.80357096 | 8.80265892 |
| spin-1/2，历史 A14 保留点 | 1296.5185 | 362.1514 | 8.61823147 | 7.45821754 |

旧 scalar O3/DA 领先点是 mass=1000 GeV、delta=365.3070 keV，GCN q=8.58384。
扩展组合在当前预算里给出约0.22的q改善；fermion补充搜索没有超过历史点。
这不是质量测量，不附伪造的误差条；两个相近q的不同mass不能用来声称发现不同粒子。
fermion 的核模型敏感性大于本次两种自旋在 GCN 下约0.19的q差。
这四个条件拟合的额外选中信号期望均约0.971事件。背景模型与约束保持不变，
其 nuisance 仍随候选一起 profile；“背景不变”不等于把 nuisance 固定在同一数值。

复核中一个 JJ55 nuisance 起点的 SLSQP 停在 KKT=5.5e-5附近，略高于5e-5标准。
失败产物保留在 `scattering_extended_recheck_v1_20261016`。v2使用最多4次、幅度1e-4
的小扰动重启，只改变优化起点，不改变似然、约束、KKT标准或数据；最终4组全部通过。
最大起点q差3.0808e-8。加密前后GCN的scalar/fermion q变化均小于1e-6。

在共同领先NR子空间中，还额外检查了 scalar P 与 fermion SP 的同谱映射：
每个控制的5个q点上，NR系数最大相对误差2.24e-16。该控制不意味着所有scalar截断都能直接映射成同阶
fermion截断，例如scalar A的线性t dressing经该映射可能超过fermion D8。
超出截断的映射须拒绝；不能为了获得漂亮的公平比较而暗中扩大某一方的空间。

## 旧核响应组：三种运动学的最终比较

这组保留自然氙的旧 Helm M／奇质量同位素响应假设，仅加密数值插值，
不能与上面的新增一致核流组混为一个完备搜索。以下均为最终重新拟合的保留点，
不是全局最优值；质量、质量差没有测量误差的含义。

| 自旋 | 分支 | mass (GeV) | delta (keV) | q | 选中信号期望 |
|---|---|---:|---:|---:|---:|
| 0 | 弹性 | 1823.5060 | 0 | 6.74686651 | 2.49556 |
| 1/2 | 弹性，共同谱形控制 | 1823.5060 | 0 | 6.74686651 | 2.49556 |
| 0 | 吸热 | 870.3122 | 350 | 8.41525334 | 0.97105 |
| 1/2 | 吸热，保留历史 A14 | 1296.5185 | 362.1514 | 8.61823160 | 0.97107 |
| 0 | 放热 | 2027.5366 | -160.7962 | 6.69251561 | 2.94838 |
| 1/2 | 放热，共同谱形控制 | 4274.2221 | -346.6600 | 6.36874490 | 0.97133 |

两个独立 fermion DE 起点在弹性分支最高只得到q=4.65809，放热最高q=4.94517。
把已知合法的 scalar P 同谱控制映射进 fermion SP 后，分别提高到表中的6.74687和6.36874。
这些控制是明确评价的已知点，**不是 fermion DE 独立发现**。弹性相同q直接表明原始优化差距
不能解释成自旋偏好。两种自旋的截断对应、参数化和搜索效率也不能假定一致。
吸热的两轮补充 DE 没有超过历史A14。所有DE轮次都达到预算而未获全局收敛保证。

最终六个候选均通过多起点 nuisance 检查，最大起点q差3.0863e-8；
响应网格加密导致的q变化均小于1e-4。另对六个候选作8694个额外逐点核响应检查，
其中1762个非零点，最大相对误差3.3218e-4 < 预设1e-3。
此处保留原Helm/奇同位素近似，参考检查不把它升级成完整核多体验证。

## 本轮实际运行账本与产物

| 计数类型 | 数目 | 含义 |
|---|---:|---|
| DE目标函数调用／预留 | 1418 | 含中断未完成调用；低于预先声明的1500上限 |
| nuisance拟合起点／预留 | 1603 | 包含失败和重启；不是1603个独立理论 |
| 完整前向审计 | 44 | 含固定控制和最终复核 |
| 已通过独立率比比较 | 1792 | 546次成功参考程序调用；不包含失败试验 |
| 独立物理结构数 | 未确定 | 冗余槽、参数点、拟合次数不能充当这个数 |
| 新统计 toys／真实API调用 | 0／0 | 未做本轮搜索策略显著性校准 |

最终汇总附有每个振幅块的p/n系数、F的多项式和共同归一化，并记录背景 nuisance
相对无信号拟合的变化。A14是历史振幅标签，在零起点chart编号中为13，**不是NR O14**。
共同归一化依赖坐标选择，不能把不同参数化的单个C直接当成同一个物理耦合比较。

- [拟合与参数比较](../benchmarks/elastic_inelastic_delivery_20261016/fit_comparison.csv)
- [最终振幅及F表](../benchmarks/elastic_inelastic_delivery_20261016/final_amplitudes.md)
- [22项能力矩阵](../benchmarks/elastic_inelastic_delivery_20261016/capability_matrix.csv)
- [实际运行计数](../benchmarks/elastic_inelastic_delivery_20261016/run_counts.csv)
- [背景参数变化](../benchmarks/elastic_inelastic_delivery_20261016/background_parameter_shifts.csv)
- [输入与源码校验摘要](../benchmarks/elastic_inelastic_delivery_20261016/summary.json)

![两种自旋的条件拟合比较](../benchmarks/elastic_inelastic_delivery_20261016/comparison.png)

已运行的核心命令包括全套validate、`pytest -q tests/test_complete_scattering.py`、
有界DE及refinement、两组最终recheck和逐点响应比较。全部保存于本轮logs和benchmarks。
可用以下命令重新验证当前源码；不会启动DE或更换数据：

```sh
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -m dm_discovery validate --config configs/validation.yaml
```

下一项理论优先工作是把剩余不等质量tensor/epsilon匹配补到同一展开阶并验证；
核物理输入优先项是Xe124/126的一致响应，以便把已实现的新核流推广到完整自然氙的
弹性／放热分支。继续增加DE轮次不能代替这两项，也不能弥补未发布的LZ官方响应和背景输入。
