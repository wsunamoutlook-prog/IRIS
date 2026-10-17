# 三种自旋的有限范围补全与复核

本轮继续 amplitude-first；没有构造 Lagrangian，没有改变 LZ 事件、背景、核响应库或探测器输入。
本轮排名使用冻结的 LZ science/control/auxiliary likelihood；Fermi、CMS 等没有被当作这些核子级新振幅的通用约束。未声明跨尺度产生/湮灭幅时不评分。
旧版本保存在 logs/three_spin_extension_before_20261017/source.tar.gz；本轮 evaluator 0.17.0。

## 比较结果

q 是同一背景模型下的剖面似然改善，不是自旋的显著性、Bayes evidence 或新物理发现。
相同 DE 次数不能保证不同维数空间具有相同搜索完整度。表中保留旧候选，比较经过新 evaluator 复核的基线与新结果。

|spin|分支|基线 q|本轮最佳 q|变化|质量 GeV|delta keV|
|---|---|---:|---:|---:|---:|---:|
| 0 | elastic | 6.746858 | 6.746858 | +0.000000 | 1823.506 | 0.000 |
| 0 | endothermic | 8.415254 | 8.415254 | +0.000000 | 870.312 | 350.000 |
| 0 | exothermic | 6.692579 | 6.692579 | +0.000000 | 2027.537 | -160.796 |
| 0.5 | elastic | 6.746858 | 6.746858 | +0.000000 | 1823.506 | 0.000 |
| 0.5 | endothermic | 8.618181 | 8.618191 | +0.000010 | 1296.518 | 362.151 |
| 0.5 | exothermic | 6.402561 | 6.570390 | +0.167829 | 4274.222 | -346.660 |
| 1 | elastic | 6.746858 | 6.746858 | +0.000000 | 1823.506 | 0.000 |
| 1 | endothermic | 8.415254 | 8.415254 | +0.000000 | 870.312 | 350.000 |
| 1 | exothermic | 6.692579 | 6.692579 | +0.000000 | 2027.537 | -160.796 |

精确参数和全部 F 表达式见 amplitudes.json；连续 F 使用已声明的有限多项式，不是无限函数搜索。

## 一个实际振幅的跨自旋对应测试

主表是原定两轮 DE 的结果。随后另构造了 **一个**明确的 vector covariant：核子 pseudoscalar bilinear 乘 epsilon(eps_out*,eps_in,k,l)，按方法说明中的 H_- 组合施加正反通道共轭关系；质量、delta、pn 比沿用已保留的 Dirac X_A N_P 候选，只重新拟合总体强度和相同背景 nuisance。它的理论卡完整保存在 amplitudes.json 最后一项与项目内 benchmarks/three_spin_partner_v1_20261017/candidate/candidate.json，完整匹配、分波、核响应、探测器与似然都独立重跑，未借用 Dirac 分数。

得到 vector **q=8.61818112**，质量 1296.518454 GeV，delta=362.151435 keV；与 Dirac 的领先 NR 归一化探测器模板误差 2.274e-13，real-vector even 投影的模板误差 0。这一个候选没有偷偷并入 DE 主表；它说明 vector 并非只能停留在旧菜单的 q=8.415，而有限搜索菜单/初始化会影响表面排序。对应的是相同近似内的预测，不是两个完整相对论理论完全等同，也不是官方数据的自旋测量。

## 实际补了什么

- 共享任意自旋到 rank 2 的五类单核子流响应，保留复数 p/n 干涉；vector 新增 TA/TV 对称极化电流。
- 一般局域矢量收缩已有独立于命名菜单的 leading NR 匹配器，带缩放、独立点及完整物理矩阵检查。
- 实矢量增加明确 crossing 投影及 elastic/transition 系数关联；仅写 real 系数不算自共轭约束。
- 矢量外态支持声明的 scalar t pole 与双标量 self-energy bubble；保留 tree-loop 干涉，检查 cut/dispersion/微扰范围。
- Dirac 连续搜索补入 regular TT/VA，保留此前结构；scalar 已验证 SPVA 搜索与其他自旋用同一实验条件重跑。

## 运行与验证

- 两轮、18 个 DE cell、288 次目标函数调用；其中 285 次成功预评分，3 次明确不评分。
- 执行重排的中断与重试另有 23 次目标函数预约；合计 311 次预约／尝试，不等于 311 次完成的物理评估。这些中断诊断未加入最终排名，原目录保留；见合并运行目录中的 interruption_accounting.json。
- 59 次完整候选/控制检查，445 次 nuisance 起点尝试；这些计数均不等于独立理论数。
- 控制卡共 20 个：{'scored': 20, 'unresolved': 0}。控制只优化归一化与背景 nuisance，不冒充全参数搜索。
- 真实 API 调用 0，toys 0；三起点复核最大 q 差 1.701e-07。
- 正式 validator：962 通过、0 失败；另一次全量回归记录见日志。
- 独立 WimPyDD 响应实现：960 次比较，最大相对误差 3.927e-14，预先容差 2e-10 + absolute 1e-18。
- 51 组完整振幅检查：Lorentz 最大误差 1.414e-12，量纲重缩放 4.651e-16，NR 物理网格 0.02753，缩放极限 2.042e-05。
- 共同 scalar pole/bubble 三自旋检查：30 个率点，最大误差 9.043e-13；另 18 个 cut/dispersion 检查。

- 标量 loop 控制另做了 3 次明确的 tree-only 分波检查，最大拟合后树级界 2.664e-07<0.5，未改变拟合。旧 scalar helper 的总幅值范数检查没有冒充完整逐阶 unitary 证明。
- 实粒子额外检查：11 例，包括 real scalar/vector 的 crossing-even/odd 非弹性通道及 Majorana SS/AA/SP；最大 inverse 误差 1.132e-16。

独立响应代码仍使用相同核结构资料，不是独立核多体/高能 Xe 校准。匹配容差是有限测试网格上的截断检查，不能当成整个核谱误差保证。

## 为什么不能按这个表判定自旋

五类单核子流响应的 rank-0 因子都为 1，rank-1 因子对 spin1/2、spin1 分别为 1/4、2/3。因此在响应层面，把 spin1/2 的 rank-1 系数乘 sqrt(3/8)，可以用 spin1 的相应子空间得到同样的核反冲响应；rank-0 子空间对三种自旋也可相同。120 次随机复数系数核查的最大范数误差为 2.381e-16。

这不保证任何重标定后的 NR 系数都有本轮有限维数内的完整 vector 振幅；没有据此复制候选分数。它说明小的搜索分数差不能直接成为自旋证据。DE 的预评分也与最终完整审核分开记录；只有后者进入保留历史和本表。

## 逐项覆盖和真实阻塞

coverage 审计每个有限槽位，spin0 14、spin1/2 714、spin1 3984；后两者含大量重复项与零项，不能用它们计算完成百分比。
全部逐项定义、匹配项、失败原因保存在 three_spin_coverage_final_20261017。可匹配槽位仍需通过实际参数点的完整审核才能评分。

1. **不是所有 36 个 generic 方向都已有核评分。** 五类单核子流/rank<=2 不是任意高阶速度的完整展开。
2. **一般 s 依赖和更高 intrinsic-velocity/two-body 流仍缺核矩阵元与对应匹配。** 不能靠提高 halo 积分阶数或取阈值值补齐。
3. **一致的自然氙 Phi/M 响应仍有输入缺口。** 当前混合库不允许强行拼接，另一套 GCN 库缺 Xe124/126。没有删除这些同位素来伪装闭合。
4. **大量接近零的 vector 收缩仍需精确代数 quotient。** 数值小不等于物理零；相关项保持 unresolved。
5. **实粒子与 loop 只完成声明的有限构造。** Majorana transition、任意 vector mediator、全部 triangle/box/vertex loops、任意 UV 完备性并未完成。
6. **LZ 仍为 approximate_recast。** 本轮没有补出合作组尚未提供的完整背景/响应。local/global p-values 仍为 null，不能给“DM 或某自旋已被发现”的结论。

最重要下一步是对已匹配且能评分的方向扩大独立物理验证与有预算的搜索，再考虑是否值得构建缺失核流。详细实现、集成、验证、阻塞分别见 capability_matrix.csv。

## 可执行复核命令

```sh
.venv/bin/python benchmarks/irreducible_reference_20261017.py --output benchmarks/irreducible_reference_next
```

运行目录为 dm_discovery；输出目录必须是尚不存在的新目录。它复核三种自旋的核响应，不重新拟合或改数据。

方法说明：docs/THREE_SPIN_EXTENSION_PHYSICS_20261017.md。
参考：[Gondolo et al.](https://arxiv.org/abs/2008.05120)，[Liang et al. PRD 111 095033](https://doi.org/10.1103/PhysRevD.111.095033)。
