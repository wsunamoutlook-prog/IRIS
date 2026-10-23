# 20 轮 CPL 搜索：结果与差距诊断

20 轮初筛最好 q=8.487034977，reward=6.712034977；对同一结构追加 200 个 DE 点后，最好 q=8.636877852，reward=6.861877852。同一 evaluator 重算的历史 spin-1/2 基准为 q=8.873707285、reward=8.548707285。

本轮是当前 CPL 抽样策略、mock 传输、LangGraph、DE 和真实冻结输入 evaluator 的本地检查，不是一次真实 LLM 研究能力测试。没有 API、集群或 GitHub 操作；没有把历史候选或 memory 填入主搜索。

## 20 轮究竟搜索了什么

| 项目 | 实际记录 |
|---|---|
| 提案次数 | 20，spin 0 / 1/2 / 1 分别为 10 / 8 / 2 |
| 构造未支持 | 13：10 个 L/CL 缺独立 loop 实现，3 个 P/PL 开关与已注册 factorization 支持不兼容 |
| 全零对照 | 1，无 DE、无信号拟合 |
| 进入 DE | 6 个非零候选，各 50 点，共 300 点 |
| 得到分数的候选 | 2：scalar CPL 放热、fermion CP 放热；其余 4 个没有有效评分 |
| 初筛参数点 | 52 scored，224 unsupported_physics，24 numerical_unresolved；0 physical_rejection |
| 均匀提案 | 4 个 warmup + 后续每四轮一次，共 8/20；另 12 次按当前 memory 的经验分布抽样 |
| 历史诊断 | 单独 13 次物理调用，不能算作新理论 |

因此没有证据说 spin-1 更差，也没有对 elastic / endothermic / exothermic 完成公平比较。本次有效评分只覆盖放热候选；并未在吸热分支有效探索到历史赢家所在区域。
本轮每个原始 draw/support 都记录在 contexts/、rounds/ 和 evidence_audit.json。提案数、拟合次数、物理调用数和有效理论数不能互换。

## 当前赢家

- family=fermion；m_in=588.698334363 GeV；delta=m_out−m_in=-886.251211036 keV。
- 选择区预期信号数 0.971076911784；profile 振幅倍率 244.8478664。
- 测试范围内的 fitted partial-wave norm=1.08013109093e-05，上限 0.5。这是既定有限能区、最小耦合通道检查。
- 自由核子 NR 截断抽查最大相对误差 0.0515827，既定容差 0.1；这不是核多体误差界，也不是连续运动学区间的证明。
- 固定 halo 最大实验室速度下，氙同位素可达反冲的下沿范围为 223.118–235.962 keV。当前响应预测只覆盖 1–700 keV，没有据此补出窗外探测器响应。
- 该 fermion 候选有 9 个开启的 generic directions、3 个 scalar t-channel exchange，37 个 DE 坐标；使用实系数和 t-only 多项式。没有把它命名为 Higgsino 或其他确定 UV 粒子。
- 它是放热两态解释，入射态占比仍是 conditional=1；不是预测出的寿命或宇宙学激发态丰度。
- 完整 F 多项式、pole masses/couplings、归一化和原精度 JSON 见 results.md 的“最佳卡与完整账目”。

## 为什么与历史结果不同

1. **物理 evaluator 没有丢掉历史高分。** 三种 spin 的历史卡都精确重现原 q（本次差为 0；预先容差 1e-4）。数据、背景、核响应、profile 和 unitarity 契约逐项核对不变。历史结果是已有优化信息的固定对照，不能当作与 20 轮空 memory 随机搜索相同的起点。

2. **当前实数 F 范围仍能表示一个更高分的邻近对照。** 去掉历史小虚部后，scalar 和 fermion q 约 8.88255；以新 policy 的 G=1e-8 和 generic SP 坐标重算仍得到同样的值（差小于 6e-10）。这些是带历史信息的诊断，不是本轮新发现。vector 的原生 I tensor 尚未在有限多项式 dyad grammar 中给出精确转换，所以“36 维 generic basis”不能替代这一覆盖证明。

3. **抽样范围与可评分能力明显脱节。** 13/20 个原始提案没有可用构造。进入 DE 后，103 点因一般 s 依赖缺核匹配，74 点因冻结的 1–700 keV 响应窗无法给出所需预测；另外还有 off-grid/高阶匹配、NR 余项、五核流响应、运动学有效域及 perturbative-domain 问题。24 个数值未决点中，20 个涉及 partial waves，4 个涉及 scalar-pair loop quadrature。所有这些都无物理分数，不能当作实验排除。

这里有两种不同问题：独立 loop-induced 构造尚未实现，是实现缺口；已注册 pole 的 factorization 又要求相关方向组合，不能保证每个独立 Bernoulli mask 都可由该有限 registry 实现。后者不能解释成这些方向组合被所有物理理论禁止，也不能用随意打包或暗中重抽掩盖当前 registry 的限制。

4. **独立半概率开关不等于对复杂度均匀。** 4/16/36 方向平均开启 2/8/18 项。在 spin-1/2 条件下，恰好只开指定的一项概率为 1/65536；历史 SP 单方向不会经常被随机抽到。这里不能把非零方向数、独立参数数和构造块数混为一谈。

5. **有限 DE 预算与 reward 必须分开看。** 本轮赢家有 37 个连续坐标，初筛只有 50 点，追加为 200 点；追加前后 delta q=0.149842875。未给出全局最优证明。其结构代价为 35.5，历史为 6.5；相应 reward 惩罚差为 1.450000。reward 是坐标依赖的结构正则项，不是 AIC/BIC 或发现显著性；必须同时比较原始 q。

追加 DE 的 solver success=False；停止说明为 `Maximum number of iterations has been exceeded.`。逐代曲线见 `refinement_trace.png`，不把耗尽预算当作已收敛。

6. **学习信号太少。** 主搜索仅 2 个有分数的候选可训练经验分布。最后一次提案的学习权重为 2/(2+32)，约 0.059，后期仍很接近初始分布。扩大实际可评分覆盖比单纯增加轮数更紧迫。

7. **目前的学习范围也有限。** CPL sampler 只重加权 family / sector / t-or-st / branch 和方向开关；多项式阶数、具体 monomial 与新提案的连续参数仍重新抽取，不会利用二维残差自行推导新 F，也不会继承整组已拟合参数。每张卡内部由 DE 调参数；本次单独的赢家 refinement 才显式沿用其拟合值。因此不能把这次结果称为真实 LLM 根据物理反馈创造函数族的能力测试。

固定 scalar real-F 对照在 m=750 GeV、delta=346.9585 keV 时 q=8.88255；只把 delta 降低 10/20 keV，q 降至 6.74962/5.04038。提高 10/20 keV 的点在当前响应/halo 范围内未评分，不能赋 q=0。此诊断显示阈值附近对参数敏感，但没有证明 DE 必然失败。

## 建议下一步（本轮未暗中改规则）

- 先做构造／可评分能力预检，将缺匹配的结构留在显式待补队列；不要重复用整组 DE 消耗同一个已知缺口。不得把未知结果当作负 reward。
- 保留全部基底方向和 25% 原始均匀探索；另设按开启数 K 分层的试验。若 K 在 0..n 均匀、给定 K 后均匀选方向，则每个方向的边际开启率仍是 1/2，同时不会几乎只抽到密集支持。这是另一种相关开关先验，不等于原来的独立 Bernoulli，需单独声明、比较，不能悄悄改含义。
- L/CL 的独立 loop-induced 构造、通用 s 依赖核匹配、vector 的稳定相关 F 表示，以及轻 pole 的 partial-wave 数值验证仍需实际补齐；formal theory space 中保留它们不等于已可评分。
- 暂无依据认为改成 MCMC 就能修复上述覆盖缺口。应先在相同有效结构、相同预算与多个 seed 下比较优化器，再讨论更换。
- 当前 CPL mode 的提案由策略固定生成，mock 只传输；可选 F-family 反思关闭。这里没有验证真实 LLM 自主创造函数族的效果。

## 验证、续跑与科学边界

全量验证：1356 passed，0 failed（930.48 s）。首次受限环境运行的 14 个多进程测试因 Unix socket 权限失败，原日志保留；在与搜索相同的本地并行权限环境重跑后全部通过，没有放松测试或物理门槛。
追加优化逐点审计通过：{"scored": 129, "numerical_unresolved": 26, "unsupported_physics": 45}。全部参数点核查 reward 恒等式、bin+auxiliary 的 q 重建、有限 hard gate 状态和调用账目；未评分点保留空 q/reward。
并发验证更新全局 validation_summary，令搜索在第 18 轮后因验证状态检查暂停；验证恢复后从同一契约续跑。screen_resume.json 核实前 18 轮 memory 保留，completed_resume_check.json 核实完成后再次恢复没有新增调用。这也暴露了全局验证状态与活动作业的耦合；以后应采用按 source hash 固定的验证证据，避免无关环境复测影响同源作业。
没有修改 src、tests、数据、背景或 unitarity。新增的是目标 MD、有限配置、检查/报告脚本和不可覆盖的运行产物。
源码 2401d6d0166113650c24c71c121e29f3287f344db064573f9cfbeb43ff08106c；evaluator deterministic-evaluator-0.23.1。数据 7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e；背景 bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d。
`approximate_recast`；`global_pvalue=null`。这些 q 是当前背景/响应假设下的条件拟合改善，不是自旋偏好、粒子鉴定或新物理发现。

产物目录：`benchmarks/three_spin_cpl20_check_20261023/`。完整逐轮表、F 和账目见 `results.md`；主搜索逐点核查见 `evidence_audit.json`；历史对照见 `controls/summary.json`；追加优化及审计见 `refinement/summary.json`、`refinement/evidence_audit.json`。

可执行的只读审计命令：
```sh
.venv/bin/python benchmarks/three_spin_cpl20_20261023.py audit
```
