# 第十三轮：将 differential evolution 接入 LZ 近似拟合

2026-09-17。当前LZ入口为`lz-event-de`，继续使用248keV候选事件的近似统计模型。
原低能合成主搜索的`src/dm_discovery/search.py`原本已经调用DE并衔接局部优化；
第十二轮新增的高能LZ近似入口使用有限网格。本轮将连续参数优化接入这条LZ路径，
没有重写旧搜索或把旧统计校准用于新策略。

## 参数与算法

| 假设 | DE优化坐标 | 固定或解析处理 |
|---|---|---|
| 通用等p/n耦合O1 | log10(m_chi/GeV)、delta/keV | p/n相等，总耦合在有限范围内解析profile |
| 通用Z比例O1 | 同上 | p/n比固定为弱中性流比例；没有假定Higgsino湮灭通道 |
| 纯1.08TeV Higgsino散射模板 | delta/keV | 质量、弱耦合固定，不自由调整总计数 |

可选`free_pn_angle`参数化已实现且有坐标及共用内核检查，但本轮正式运行未打开。
本轮仍是O1弹性/吸能非弹性子空间，未增加新的UV生成、Majorana matching或AI闭环。
DE负责固定模型内的参数值优化；对称性、算符和模型结构仍是外层问题。

默认质量范围50–10000GeV、劈裂0–600keV。耦合使用
`g=sqrt(cp²+cn²)`，默认搜索范围1e-12至1e-3GeV^-2。
这是**明示的搜索范围，不是实验排除、概率先验或UV有效性证明**。
自由强度alpha的解析极值1/N被限制在相应有限区间内；边界命中单独记录。

优化采用SciPy1.18.1的`differential_evolution`，两次随机种子1701/2903，
popsize=6、maxiter=45、mutation=(0.5,1)、recombination=0.7，单worker，关闭polish。
停止条件为种群NLL标准差不超过1e-4；独立重启评分比较容差预先设为0.01。
每个模型用相同数据/响应/halo下的旧网格最佳点作为x0，因此是有网格引导的重启。
随机种群不同，但不能称为完全无先验引导的独立发现。
[SciPy官方算法说明](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.differential_evolution.html)。

## 初次运行暴露的问题及实际修复

初次运行保留在`benchmarks/lz_round13_de_20260917`：6次优化中4次发生未解决的
数值精度失败；另外两个拟合返回有限值。没有把失败记成物理排除。

连续搜索暴露出粗网格没充分采到的归一化退化：靠近halo运动学边界时，
模型可以把单位耦合的事件率压得极小，再把耦合提高很多以恢复约一个事件。
初版甚至找到cn约10GeV^-2的解；该结果不能作为可靠的物理最佳解释。
现在设置显式、可修改的有限耦合范围，并实际检验改变上界后的结果。

初版固定步长积分还会漏掉很窄的同位素运动学区间，在固定弱耦合的大计数区域
也不能达到所需NLL精度。现改用：

- 对每个氙同位素显式划分最高速度对应的反冲端点，以及eta函数的分支变化点；
- 每段最多5keV，用8/16阶Gauss积分交叉检查，必要时限定一次32阶重试；
- 每个重启的最佳点再将积分阶数加倍验证；
- 正响应下仍算不准就中止该拟合并记录数值失败；没有绝对值或裁零处理。

独立参考沿用单独的三角函数Helm实现、Galactic-frame速度积分、原子数占比归一化，
并用自适应积分检查三个不同的初次失败位置和350keV基准。
4个案例全部通过：最大计数/事件强度相对误差3.12e-10，最大NLL绝对差3.73e-8；
预先声明容差分别为1e-5和0.003。
该比较验证共同物理假设下的数值积分，未提供新的核多体或实验响应精度认证。

## 修复后的实际结果

以下均为rho=.3GeV/cm³、v0=220、vesc=544、v_lab=232km/s，假设接受率0.5，
高斯展宽32.5269keV。NLL来自原来的单候选事件近似；外部文献限制单独标注，
没有伪装成联合likelihood中的高斯项。

| 假设 | 耦合上界/GeV^-2 | 最佳m_chi/GeV | 最佳delta/keV | 最佳NLL | 耦合触及上界 |
|---|---:|---:|---:|---:|---|
| 等p/n O1 | 1e-3 | 549.19 | 343.49 | 4.92573 | 是 |
| Z比例O1 | 1e-3 | 555.94 | 344.09 | 4.92939 | 是 |
| 固定Higgsino | 固定弱耦合 | 1080 | 350.6206 | 5.51664 | 不适用 |
| 等p/n O1敏感性检查 | 1e-4 | 888.86 | 362.23 | 5.00615 | 是 |
| Z比例O1敏感性检查 | 1e-4 | 1057.57 | 366.90 | 5.01681 | 是 |

默认三种假设的最佳NLL分别比同一统计假设、兼容耦合范围内的旧网格点改善
0.08372、0.07998、0.01055。这是描述性评分改善，未换算显著性。
Higgsino的最佳计数约0.869；固定耦合模型同时权衡计数和能量位置，不要求最佳计数恰好为1。

自由O1模型改变耦合上界后，最佳质量和劈裂明显移动，且耦合仍触及上界。
因此不能把表里的质量/劈裂当作已测定参数。这正是连续优化带来的有用诊断：
需要具体媒介模型和真正适用的额外约束，才能削弱此退化。
Higgsino点仍被此前接入的条件太阳俘获文献约束排除；优化算法没有改变该约束的适用范围。

修复后的默认6次及上界敏感性4次优化均满足SciPy收敛条件，所有最佳点积分检查通过，
数值失败0次。默认重启最大NLL差2.27e-5；敏感性运行最大差0.002257，均小于
预先设定的0.01。重启一致不是全局最优或参数可辨识性的证明。

![DE收敛与旧网格对照](benchmarks/lz_round13_de_delivery_20260917/de_convergence.png)

## 实现、测试和审计记录

新增源码`src/dm_discovery/lz_de.py`，CLI入口位于`src/dm_discovery/cli.py`。
使用`configs/lz_event_de.yaml`和`configs/lz_event_de_coupling_sensitivity.yaml`。
参数化、硬预算、缓存命中、物理零支持、数值失败、原失败点回归，以及与另一种
一维优化器的实模型交叉比较位于`tests/test_lz_de.py`。
完整工程验证结果为**274passed**；独立积分基准另存为
`benchmarks/lz_round13_quadrature_check_20260917`。

每次前向调用先持久化预算扣除，再进入物理计算；所有提案、命中缓存的提案、
每代结果及最终验证均有台账。优化器的物理无支持点不调用内核；数值失败另记。
新输出目录拒绝覆盖，没有恢复预算或无限搜索。历史运行、旧缓存和第十二轮
报告保留；新运行使用新的evaluator/search版本和source hash。

| 执行阶段 | 优化运行次数 | 前向调用 | 状态 |
|---|---:|---:|---|
| 初版，保留失败记录 | 6 | 2204 | 4次数值失败 |
| 修复后默认 | 6 | 3122 / 上限6000 | 全部收敛、数值验证通过 |
| 耦合上界敏感性 | 4 | 1762 / 上限5000 | 全部收敛、数值验证通过 |
| 独立积分基准 | 非拟合 | 4 | 通过 |

这些优化执行合计16次、前向调用7088次；独立基准另外4次。
工程单元测试中的小型优化器交叉检查不计为生产搜索。
重复种子和改变耦合边界没有增加独立物理结构数。toys=0，LLM调用=0。

当前研究evaluator为`lz-endpoint-gauss-recast-1.0.0`，search版本为
`lz-differential-evolution-1.1.0`。底层率与likelihood公式仍来自第十二轮的
`lz-one-candidate-helm-recast-1.0.0`；改动为积分方案和有限参数搜索域。
source hash：`642cd60cf78ec51ef9e3f83929813cb863214e20654e8d924d672c3f069cce0b`。
本轮单一观测情景的dataset hash：
`7ec417d7687966e94fa860afafcd635a92af5bc65a42b8ff46c6d17219ac6916`。
所有结果仍为`approximate_recast`，独立数值基准为`synthetic_test`，
`global_pvalue=null`。DE种群分布不是后验分布或置信区间。

## 可执行入口

```sh
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
.venv/bin/python -m dm_discovery lz-event-de \
  --config configs/lz_event_de.yaml \
  --output benchmarks/lz_de_next
```

输出目录必须不存在。以后修改源码或测试后先运行：
`.venv/bin/python -m dm_discovery validate --config configs/validation.yaml`。
完整配置与统计边界见`docs/LZ_DIFFERENTIAL_EVOLUTION.md`。
