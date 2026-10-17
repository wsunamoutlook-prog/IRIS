# LZ多解释 Agent：实现与三轮验证报告

2026-10-15，继续现有 dm_discovery。保持 amplitude-first；未改动旧振幅、matching、核响应或LZ探测器公式。

## 实际完成范围

新增“解释提案→能力/数据检查→确定性预测→LZ拟合→外部交叉检验→分项反馈→下一轮提案”入口。DM不再是强制信号。

| 分支 | 提案能力 | 本轮计算/验证范围 |
|---|---|---|
| 已知普通背景 | 可选无DM解释 | 当前测量约束与既有响应模型的纯背景拟合 |
| EC选择/高能电荷响应 | 注册条件场景 | 低/高选择分开；0.8/0.9/1.0均值场景可计算，非真实误差区间 |
| MSSI | 注册条件场景 | 主区/控制转移、控制样本未知杂质；不向异常bin添加自由背景 |
| Galactic DM | 完整FCandidate接口，多A及相关F | 沿用既有可匹配/核评分子空间、有限能区unitarity；本轮重算A14和A14+A8 |
| 新中微子作用 | 可提交外态、源、振幅方案、伴随预测 | 缺完整源谱/新作用核响应及独立约束映射，not_evaluable |
| 非SHM暗粒子源 | 可提交来源及散射振幅方案 | 缺产生振幅、源强及非SHM前向链，not_evaluable |
| 新中子输运/探测器机制 | 可保留研究提案 | 未注册完整输运/校准模块，不能数值评分 |

不是任意粒子解释都已经实现，也不是把未知机制套用DM振幅或既有背景模板。原16方向F接口保留；核可评分范围仍受既有缺口限制。

## 固定数据与评分规则

LZ science/prompt/delayed=1710/66/55，AC控制3事件，MSSI不相交控制25事件；同一二维bin、同一辅助测量及协方差。保留所有空bin。
本轮没有重新运行DE或优化DM质量、质量分裂及F形状；Agent选择声明的候选，连续profile优化共同振幅归一化和背景/响应nuisance。

调度reward = 相对共同H0的有符号2ΔlogLik − 0.15×构造复杂度 − 2×额外拟合参数数目。非参考场景计一个构造单位；DM强度计一个参数，EC分开效率计一个，控制杂质计12个。原有辅助数据只计一次。
这只是固定的搜索调度规则，不是AIC、Bayes factor、粒子概率或显著性。改变成本权重会改变部分排序；原始NLL与分项改善始终保留。

同一DM候选还单独与相同背景场景的H0比较，避免把背景改变的改善归给DM。

## 三轮实际反馈

1. 参考背景、A14、EC选择替代及中微子研究提案。A14改善集中在异常窗口；EC选择的改善主要在其余科学样本。XENON响应覆盖失败被明确反馈。
2. 针对上一轮结果，比较MSSI控制杂质与EC平均电荷变化及各自的A14替代。控制自由度主要改善控制样本。一项KKT未达标，未给reward。
3. 根据控制改善的来源，转而检验MSSI主区/控制转移；加入相干A14+A8；提出另一个源驱动暗粒子假设并记录其缺口。

最终3轮、12个不同假设，9个轮内评分，2个缺物理/数据未评分，1个轮内数值未决。另有3轮确定性mock；不能把mock当真实LLM实验。真实运行由本次会话助手逐轮读取memory后写提案，外部API调用为0。

## 结果比较

| 解释 | NLL（越低越好） | 相对参考H0的2ΔlogLik | 同背景下DM改善 | 选后DM期望数 |
|---|---:|---:|---:|---:|
| 参考纯背景 | 582.210797 | 0.000000 | — | 0 |
| A14 DM＋参考背景 | 577.901344 | 8.618907 | 8.618907 | 0.971073 |
| EC低/高能选择分开，无DM | 581.832421 | 0.756753 | — | 0 |
| MSSI控制样本允许杂质，无DM | 576.655461 | 11.110673 | — | 0 |
| 同上＋A14 DM（独立复核） | 572.340596 | 19.740402 | 8.629728 | 0.971142 |
| 高能EC电荷比0.8，无DM | 585.684292 | -6.946990 | — | 0 |
| 同上＋A14 DM | 581.518065 | 1.385465 | 8.332455 | 0.969407 |
| MSSI主区转移×2，无DM | 582.241489 | -0.061384 | — | 0 |
| 同上＋A14 DM | 577.937281 | 8.547033 | 8.608417 | 0.971007 |
| A14＋A8 DM＋参考背景 | 577.918440 | 8.584715 | 8.584715 | 0.971068 |

MSSI纯背景总改善11.110673中，控制样本贡献11.048835，约99.44%；异常窗口仅贡献0.00017011。它的原始总NLL确实胜过参考DM，但不能据此说异常被解释了。新增12个参数的调度成本也单独记录。

在本次可评分的固定候选/背景范围内，A14参考模型仍具有最高调度reward。A14+A8没有超过A14；差异不足以识别相互作用。

A14固定质量1296.518454 GeV，分裂+362.151435 keV；参考拟合期望DM数0.971073124。与上一轮q差3.88e-10、期望计数差2.37e-7。背景条件变化后A14计数约0.9694–0.9711，共同振幅尺度约2.63688–2.63923；质量和F本轮没有重优化，不能宣称其被重新测定且不变。
A14+A8使用既有候选的声明参数：质量3004.174517 GeV，分裂374.786347 keV。完整表达式保存在逐轮proposal和shared/dm/*/candidate.json。

## 外部数据：做到了什么

XENON1T已对本轮完整F-vector核谱实际计算：分段Gauss积分、同位素运动学端点、发布迁移矩阵及固定参考的binwise likelihood。它是LZ最优点的交叉检验，不是联合优化。

A14反冲支持约198–550 keV；本地发布的true-energy响应范围0.875–70.125 keV。表内计数和表内deltaNLL为0，但表外期望约9.76个真实反冲/该参考曝光，无法给出所需的完整似然界。因此full_response_nll=null，状态missing_high_or_low_energy_response，绝不写成通过或排除。两个振幅都逐项保留覆盖状态。

Fermi/CMS/IceCube/HESS没有从核子F推断出新分数。Fermi数据虽在本地，当前核子非弹性振幅未定义elementary annihilation、末态谱和暗态丰度；CMS缺生产与接受率；IceCube缺俘获/湮灭预测。缺的是具体物理连接和/或数据，不需要强制改用Lagrangian。既有狭窄elementary-vector/Fermi分支仍保留，但没有偷用于这些F候选。

## 检查与保留的失败

- 全套验证677 passed（新增21项）；此前第一版676通过，增加提案文件预检查回归后再次全套通过。
- 最终生产run：16次profile尝试，11次通过，1027次优化目标调用；12个evaluator jobs中包含背景、缓存复用和未评分提案，不能把它称为12次独立振幅计算。两份不同振幅完成新的完整audit/matching/forward。
- 独立复核：10次profile尝试，4次通过，877次优化目标调用。包括3个不同端点的替代起点及1个轮内未决端点的复核。
- 初始中断run另有5次profile、4次通过、283次目标调用。累计31次profile，19次通过，2187次优化目标调用；未超过80次预算。失败均保留。
- 9个轮内评分端点的独立Poisson/Gaussian NLL最大误差2.27e-13，容差1e-8；3个起点复核最大NLL差1.52e-9，容差1e-3；3个梯度检查最大缩放误差7.80e-9，容差2e-4。
- MSSI+DM轮内三次拟合KKT未通过。独立复核改变可行起点后KKT=1.291e-05，通过5e-5门槛，q=8.629728077。原memory/排序未改写；此端点是复核证据，不冒充当时Agent已拿到的反馈。
- 134份最终run产物在resume后逐字节一致；新增profile=0。138份历史输入核查无变化。既有src文件仅版本常量改变，新功能均为新增模块。
- 初始round2本地提案生成语法错误使文件缺失，旧请求失败记录保留。新增启动前文件检查，防止缺失文件消耗provider reservation，随后在新run重做。
- 复核报告初次保存遇到NumPy bool序列化错误；修复脚本并由原journal恢复，未重跑已完成profile，保留全部拟合记录。
- 没有付费API调用、统计toys或新的实验数据。mock合成结果与真实数据条件拟合分目录保存。

## 仍不能得出的结论与下一步

不能据此排除所有背景、识别粒子、证明完整unitarity/UV completion、宣称通用中微子或任意暗粒子源已可搜索。所有背景条件仍共用近似尾部族；有限条件稳定性不能代替稀有尾部校准。

下一项最值得补的输入是与当前选择匹配的高能响应/背景二维模板及控制转移不确定性；对于当前高能DM候选，外部直接探测要有覆盖其反冲能区的响应。新中微子分支则需先建立包含SM干涉、明确源谱和核响应的独立计算链。

本次最小多解释闭环已实际运行；研究描述不等于可评分实现。

## 代码和可执行命令

- 目标：docs/EXPLANATION_AGENT_GOALS_20261015.md
- 使用说明：docs/EXPLANATION_AGENT_USAGE_20261015.md
- 提案与reward：src/dm_discovery/explanation_grammar.py
- 记忆/提案/预算/续跑：src/dm_discovery/explanation_agent.py
- LZ分派与分项检查：src/dm_discovery/explanation_evaluator.py
- XENON交叉检验：src/dm_discovery/explanation_xenon.py
- 主产物：benchmarks/explanation_agent_v2_20261015/
- 独立复核及比较表：benchmarks/explanation_review_20261015/{checks.json,comparison.csv,recoveries.json}
- mock：benchmarks/explanation_mock_20261015/
- 保存的初始run：benchmarks/explanation_agent_20261015/

在项目根目录启动一个新输出目录并执行首轮（随后等待下一轮提案）：

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python benchmarks/explanation_agent_run.py --config configs/explanation_agent_20261015.json --output benchmarks/explanation_next_run --proposal configs/explanation_proposal_round1_20261015.json
```

Evaluator: deterministic-evaluator-0.10.0。Source hash: `f3c8baa1a92ca25255464c647909556e885751aab792d3b86f411716bab7dc09`。
Dataset hash: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`。
Inference tier: approximate_recast。official_reproduction=false；joint_score=null；all_constraints_satisfied=null；local_pvalue=null；global_pvalue=null。
