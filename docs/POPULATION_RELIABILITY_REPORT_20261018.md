# F 数值可靠性、入射暗态与 Higgsino 条件检验

本轮按 [目标与预算](POPULATION_RELIABILITY_GOALS_20261018.md) 执行，继续 amplitude-first。
数据、背景、核响应与探测器响应保持原版本；没有搜索 Lagrangian，没有调用付费模型。
最终 evaluator 为 **0.19.0**。实验结果仍是 `approximate_recast`，
`official_reproduction=false`，`global_pvalue=null`。

**主要结论：数值修复没有改变保留候选的 LZ 预测，但寿命约束改变了放热 Higgsino 的物理解读。**
在纯 Higgsino 辐射衰变、原初两态且没有再生的假设下，今天不存在足以产生可观测放热信号的重态占比。
这不排除其他寿命很长的非弹性暗物质，也不等同于排除尚未计算的局地再生情景。

## 1. 本轮完成范围

| 工作 | 实现与集成 | 验证证据 | 尚未完成的部分 |
|---|---|---|---|
| F 内部多项式相消 | 精确合并有限 AST 系数；病态点改用精确有理数求值；非零溢出、下溢及精度不足明确失败 | 45 个独立高精度参考点，最大相对误差 2.22e-16；回归及全套测试 | 任意函数、任意自旋矩阵内部恒等式的通用稳定化 |
| 入射态占比 | 活跃 spin-0、1/2、1 卡片及前向率接入；占比只乘事件率一次 | 三种自旋比例测试；振幅完全不变；10 个探测器前向比较 | 冻结丰度、宇宙学产生、空间输运与再生模型 |
| 两态寿命 | 无源一对一衰变及反过程态标记，数目占比精确转换为质量占比；保留对数存活率 | 守恒、初始极限、微小时刻、极长时刻和反过程测试 | 一般粒子的寿命不能仅从核子散射 F 推出 |
| Higgsino 辐射 loop | 注册纯双重态 W-loop 文献宽度；固定 Z 散射耦合与事件归一化 | 16 点独立积分，最大相对误差 4.44e-16；文献舍入归一化偏差 2.46% | 未重新计算完整电弱图、混合谱及其他全部衰变道 |
| 放热 Higgsino | 原初衰变占比与条件占比分别计算；耗尽态不给自由振幅 reward | 存活率审计；固定形状、固定耦合的占比诊断拟合 | 地球/太阳再生的通量和速度分布 |
| 吸热 Higgsino | 固定规范耦合，DE 扫质量与质量差，背景 nuisance 按原方案 profile | 两轮各 32 次 DE 目标调用；最终点匹配与有限域部分波检查 | 全局收敛、完整丰度预测、互补数据的模型专属联合似然 |
| 弹性 loop 影响 | 文献 SI 上限范围的 O1 核响应诊断，与不同末态的非弹性率非相干相加 | 混合概率及 nuisance 导数测试；实际 LZ 重拟合 | 完整 Majorana 弹性电弱/强子匹配及 SI/SD 关联误差 |
| 互补约束 | 已核查模型关联、文献和本地数据可用性 | [专项审计](POPULATION_COMPLEMENTARITY_AUDIT_20261018.md) | 不能把尚未算出的太阳俘获、Higgsino 湮灭或产生过程标成通过 |

旧源代码与已有未提交修改已保存在
[`logs/population_before_20261018`](../logs/population_before_20261018/)，没有回滚或覆盖历史候选。

## 2. F 修复了什么，未承诺什么

之前有限表达式可能把 `1e16 + 1 - 1e16` 算成 0。现在先对**已存储的二进制浮点输入**做精确代数合并，
再求值；这个例子对所有排列都得到 1。对于 `(x-1)^2` 这样的近根相消，精度判据会触发有理数计算。
非零量若不能在返回的浮点数中达到要求，返回数值失败，不裁成零。

这不恢复输入构造之前已经丢失的数字，也不证明所有解析函数均能稳定计算。
当前目标仍是有限多项式 AST（已有的节点/次数上限），加上已有单独验证的 pole/Born 构造。
没有放开对称性、维数、极点来源、匹配或部分波约束。

入口与证据：

- [`polynomial_numerics.py`](../src/dm_discovery/polynomial_numerics.py)：规范化、误差门槛、精确后备求值。
- [`f_grammar.py`](../src/dm_discovery/f_grammar.py)：表达式求值及复杂度计算接入。
- [`test_population_reliability.py`](../tests/test_population_reliability.py)：相消、下溢、量纲缩放和 reward 回归。
- [`population_physics_final_20261018`](../benchmarks/population_physics_final_20261018/)：逐点独立数值参考，预先规定相对容差 1e-12。

本轮增加的是数值可靠性，没有宣称扩大任意 F 的物理覆盖范围。

## 3. 振幅、占比与寿命如何分开

令 (r_i=\rho_i/\rho_{\rm DM}) 是入射态占总局域暗物质质量密度的比例。使用

\[
\frac{dR_i}{dE_R}=r_i\left.\frac{dR_i}{dE_R}\right|_{\rho_i=\rho_{\rm DM}},
\qquad \mathcal M\ \text{不乘占比}.
\]

无源两态模型采用

\[
f_2(t)=f_2(0)e^{-t/\tau},\qquad f_1(t)=1-f_2(t),\qquad
r_i(t)=r_{\rm total}\frac{m_i f_i(t)}{m_1 f_1(t)+m_2 f_2(t)}.
\]

这里 (f_i) 是数目比例，(r_i) 是质量比例；总的**现在局域密度**仍为输入，不是本轮预测的遗迹丰度。
吸热过程使用轻态，放热过程使用重态。实现使用稳定的 `expm1` 和对数存活率，避免把极小的非零量冒充严格零。

卡片默认 `population.mode=conditional, incoming_mass_fraction=1`，保留旧分析的显式条件假设。
无源模型须明确指定 `source_free_two_state`、初始占比、年龄以及寿命/已注册衰变模型。
纯 Higgsino 寿命标签只接受对应固定耦合的 Z 转换振幅，不对任意 F 自动套用。

对一般自由归一化振幅，减小占比常能由增大耦合补偿：(h\to h/\sqrt r)。
因此拟合不变并不是测出了占比。三种自旋均验证了 (r=0.1) 时计数乘 0.1、形状保持不变。
但耦合补偿会增大部分波；保留的两个强耦合标量/矢量吸热候选在已检查的有限域内要求 (r\gtrsim0.0156)。
这是该有限域必要条件，不是完整 UV 单位性证明或普适丰度下限。

源码为 [`incoming_population.py`](../src/dm_discovery/incoming_population.py)，接入
`f_nuclear`、`scalar_space`、`spin_one`、`complete_nuclear` 和 `LatestFEvaluator`。
耗尽或无法解析的入射态返回 `reward=null`。固定粒子耦合不能被另一个自由信号归一化偷偷替代。
固定模型与零信号不构成通常的自由强度嵌套检验，因此允许其相对零信号的对数似然差为负。

## 4. 放热 Higgsino：散射振幅存在，不代表入射重态存在

采用 [Fan–Reece Eqs.47–48](https://arxiv.org/html/2609.01504v1#S6.SS2) 的显式辐射寿命表达式，
在纯双重态、小质量差近似下得到：1.1 TeV、350 keV 时，寿命约 **0.02603 秒**，

\[
c\tau\simeq7803\ {\rm km},\qquad v\tau\simeq7.8\ {\rm km}\quad(v=10^{-3}c).
\]

1.08 TeV、放热分裂 −350 keV 的寿命为 0.02554 秒。设原初重态数目占比为 1/2、年龄为 4.35e17 秒，
得到 (\log r_2\simeq-1.7031\times10^{19})。它不是严格数学零，但其直接探测贡献不可观测。
只保留此放热信号道时，似然趋近背景零信号结果。主评分器不给它补偿性的大耦合或虚假的成功标记。

另做了一个刻意分开的反事实诊断：质量与规范耦合固定，沿用原冷晕速度形状，**假设**重态占比可以自由选择：

| 量 | 数值 |
|---|---:|
| 若重态占全部局域密度的预期选择后计数 | 1,392,768.6 |
| 条件最佳重态质量占比 | 6.9567e-7 |
| 条件最佳信号计数 | 0.96891 |
| 条件拟合改善 (q=2(\log\mathrm{Lik}-\log\mathrm{Lik}_0)) | 1.7570 |

这既没有解释重态从哪里来，也没有预测再生后的速度分布，不能作为可行 Higgsino 解释进入排名。
例如 (r_2/\tau\simeq2.72\times10^{-5}\,\mathrm{s}^{-1}) 仅是维持该比例的速率尺度，不是已算出的再生源项。
单个固定点的结果也不是放热形状的全局最优值。

证据：[`higgsino_exothermic.json`](../benchmarks/population_lz_v2_20261018/higgsino_exothermic.json)、
[`population_exothermic_control_20261018`](../benchmarks/population_exothermic_control_20261018/)。
再生只完成阈值运动学检查；重元素可能打开上散射通道，仍缺丰度、轨迹、源通量与衰变输运。

## 5. 吸热 Higgsino 与必要的 loop 检查

吸热假设使用轻态；在无源衰变模型中，轻态今天占比趋近 1，因此与之前条件设为 1 的前向预测一致。
此处固定 Z 耦合、p/n 关系及总局域密度，DE 只优化质量与分裂。
范围是 500.001–5000 GeV、250–399 keV；该范围是本轮有限搜索，不是全部 Higgsino 参数空间。

| 计算 | 质量 (GeV) | 分裂 (keV) | 信号计数 | (q) |
|---|---:|---:|---:|---:|
| 参考点 | 1080 | 350 | 1.97625 | 5.49401 |
| DE 第 1 轮最佳 | 3582.66 | 367.351 | 0.66553 | 6.54287 |
| DE 第 2 轮最佳 | 1988.07 | 362.653 | 0.84258 | 6.63528 |
| 第 2 轮点加弹性 O1 诊断，质量/分裂固定 | 1988.07 | 362.653 | 0.87311 | 6.63123 |

质量仍明显移动，不能宣称优化已收敛。1.99 TeV 点的总局域占比设为 1，并不是证明了它能产生正确的热遗迹丰度。
这些 (q) 只是固定近似似然下的拟合改善，不能直接读成发现显著性，也不能直接与自由度不同的候选作模型概率排序。

弹性诊断采用 [Hill–Solon Eq.5](https://arxiv.org/pdf/1309.4092) 的纯双重态 SI 截面范围，
取 (10^{-48}\,\mathrm{cm}^2)、p=n 的 O1 响应。它增加约 **0.03054** 个选择后事件，使 (q) 改变 **−0.00406**。
本轮程序尚无完整 Majorana 弹性 loop 匹配，因此使用归一化到该截面的 Dirac SS → O1 **响应代理**，
不是算出了 Higgsino 的全部 loop 振幅。不能据此推断 loop 对太阳俘获/冷却也不重要。

弹性与非弹性末态不同，按事件率非相干相加。新增 `incoherent_signal.py` 在每个 nuisance 点精确混合归一化概率及导数，
不混合对数再插值，不干涉两个不同末态的振幅。背景条目保持原值。

结果见 [`population_lz_final_20261018`](../benchmarks/population_lz_final_20261018/)，
两轮 DE 详情保存在 [`population_lz_v2_20261018`](../benchmarks/population_lz_v2_20261018/)。

## 6. 互补约束：最值得继续的是太阳俘获

只知道核子散射振幅不足以决定湮灭产物或对撞机产生。必须另外声明相应的 on-shell 过程、伴态和耦合；
这仍可坚持 amplitude-first，不要求先做 Lagrangian 搜索。

- **IceCube / 太阳俘获：**已有专门文献对 1.08 TeV Higgsino 得到约 506 keV 的分裂下界，考虑冷却可加强到约 566 keV，
  因而挑战约 350 keV 的解释。这是[该论文的模型条件结论](https://arxiv.org/html/2609.02775v1)，
  不是本项目独立复现，不能把两个数字套成覆盖所有质量、所有 F 的硬切。
  官方 [IceCube 数据发布页](https://icecube.wisc.edu/data-releases/2025/09/search-for-high-energy-neutrinos-from-the-sun-using-ten-years-of-icecube-data/)
  已存在；其 Dataverse 下载接口本轮返回 HTTP403，未核验包内响应。除此之外仍缺太阳元素剖面、俘获后轨道/热化、湮灭与中微子传播。
- **Fermi-LAT：**本地 dwarf likelihood、J 因子与 PPPC 光子谱包都在；PPPC 已有 W/Z 列。
  缺的是 Higgsino 湮灭/分支比/Sommerfeld 计算及现有夸克通道接口的扩展验证。不是简单地“没有 Fermi 数据”。
- **H.E.S.S./CMS：**未具备候选对应的线谱/连续谱及响应似然，或伴态寿命、产生、事件接受率验证；本轮不返回通过/排除。
- **其他直接探测：**沿用已有资料；需核验同一非弹性模型是否落在公开响应的能量范围内。本轮未添加新的外部得分。

见 [互补约束与缺口逐项记录](POPULATION_COMPLEMENTARITY_AUDIT_20261018.md)。
不需要先完成“所有 loop”才能继续；最小有用下一步是复现一个固定 Higgsino 点的太阳俘获与中微子约束，
再决定是否有必要扩展质量扫描。当前结果不能把 Higgsino 宣布成经过所有实验允许的解释。

## 7. 验证、失败记录与可复现命令

最终全套验证 **1012 项通过**，另有已知模型独立网格 **1186 项检查通过其声明范围**。
这些不是 1186 个新理论。已知模型网格覆盖 spin-0、1/2、1 portal、Higgsino 正负分裂 V/VA、暗光子交换及受限 Born 构造。
F 重建误差最大 4.71e-14；NR 截断余项是单独的物理近似误差（部分 portal 约 2.75%），没有伪装成浮点误差。
坐标退化点明确记录，不把退化投影误报为一般 F 坐标通过。

独立基准包括 45 个多项式点、16 个文献寿命公式点；后者是不同算法对文献公式的验证，不是独立推导全部电弱图。
预先容差分别为 1e-12、1e-10；文献舍入寿命使用 20% 容差。

本轮计数（含保留的中断/重试，不重复伪装成独立理论）：

| 计数项 | 数目 |
|---|---:|
| 重新核查的保留卡片 | 10 |
| DE 预约 / 完成 / 中断 | 81 / 80 / 1 |
| 已完成 DE 中不同参数点 | 61 |
| 获得收敛物理评分的 DE 调用 | 64 |
| 未评分的已完成调用 | 16：11 个无可接受领先阶信号，5 个 nuisance 未收敛 |
| nuisance profile 预约 / 完成 | 105 / 104 |
| 其中 DE 内预约 / 最终检查预约 | 87 / 18，最终预算上限 24 |
| 收敛的 profile 尝试 | 82 |
| 内层优化器评估数 | 4940 |
| 新 toys / 真实 LLM API 调用 | 0 / 0 |

数值未收敛或未能生成可评分信号的点没有当成物理排除。DE 使用失败哨兵继续搜索，报告不把这些点变成有效 likelihood。

保留了三个阶段：v1 在修正不同末态混合实现之前中断；v2 完成 DE，但完整 Majorana 弹性匹配报未支持；
final 用明确标注的 O1 响应诊断完成，不覆盖失败日志。随后追加单点反事实重态占比检查。
final 对旧 DE 点没有谎称重新优化；来源 hash 与继承链均写入产物。最终源码又重算了全部 10 个旧卡片前向预测。

完整日志和计数审计在 [`logs/population_validation_20261018`](../logs/population_validation_20261018/)。
源码 hash 为 `3b000408dc3ffcd1cd686106593bddf5bcc433ec0c5df49ee4b1e24de0515576`；
各阶段数据/背景/核响应/探测器 hash 完全一致，见其中的 `delivery_audit.json`。

在项目根目录可重跑独立物理检查（输出目录必须尚不存在）：

```sh
.venv/bin/python benchmarks/population_physics_20261018.py --output benchmarks/population_physics_next
```

本轮执行过的主要验证与有限扫描命令：

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python benchmarks/known_models_20261018.py --output benchmarks/population_known_models_final_20261018 --grid 2 --partial-waves
.venv/bin/python benchmarks/population_lz_20261018.py --output benchmarks/population_lz_final_20261018 --continue-from benchmarks/population_lz_v2_20261018 --finish-only
.venv/bin/python benchmarks/population_exothermic_control_20261018.py --output benchmarks/population_exothermic_control_20261018 --continue-from benchmarks/population_lz_final_20261018
```

上面的已有输出路径是执行记录，不能直接覆盖重跑。独立已知模型运行参数与容差以其保存的 protocol 为准。

## 8. 三种自旋保留卡片的逐项比较

下表的质量、质量差及 F 形状**固定为旧卡片**，本轮重新 profile 信号归一化和背景 nuisance。
因此“未变”不是新一次全局 DE 再次找到了同样的质量。计数比例测试另用了占比 0.1。
10 个卡片最大 \(|\Delta q|=2.27\times10^{-13}\)，归一化系数最大相对变化 2.11e-11；没有实质排名变化。
第 10 行是 spin-1 对应构造，不能只看前 9 行就声称 spin-1/2 优于 spin-1。

| # | Spin | 过程 | 质量 GeV | 分裂 keV | 旧 q | 本轮 q | 本轮归一化系数 GeV⁻² |
|---|---|---|---:|---:|---:|---:|---:|
| 1 | 0 | elastic | 1823.50595 | 0.00000 | 6.74685770 | 6.74685770 | 1.3613322e-06 |
| 2 | 0 | endothermic | 870.31217 | 350.00000 | 8.41525414 | 8.41525414 | 2.8064585 |
| 3 | 0 | exothermic | 2027.53659 | -160.79615 | 6.69257929 | 6.69257929 | 1.297015e-06 |
| 4 | 0.5 | elastic | 1823.50595 | 0.00000 | 6.74685770 | 6.74685770 | 1.3613322e-06 |
| 5 | 0.5 | endothermic | 1296.51845 | 362.15143 | 8.61819123 | 8.61819123 | 8.1228457e-06 |
| 6 | 0.5 | exothermic | 4274.22205 | -346.65995 | 6.57038953 | 6.57038953 | 9.8889892e-09 |
| 7 | 1 | elastic | 1823.50595 | 0.00000 | 6.74685770 | 6.74685770 | 1.3613322e-06 |
| 8 | 1 | endothermic | 870.31217 | 350.00000 | 8.41525414 | 8.41525414 | 2.8064593 |
| 9 | 1 | exothermic | 2027.53659 | -160.79615 | 6.69257929 | 6.69257929 | 1.2970144e-06 |
| 10 | 1 | endothermic | 1296.51845 | 362.15143 | 8.61818112 | 8.61818112 | 1.2769039e-06 |

各行精确参数、卡片来源、形状及部分波证据见 [retained_comparison.json](../benchmarks/population_lz_final_20261018/retained_comparison.json) 和 [v1/retained](../benchmarks/population_lz_v1_20261018/retained/)。
