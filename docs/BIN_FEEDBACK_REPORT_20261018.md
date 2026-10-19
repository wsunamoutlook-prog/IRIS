# 三种 spin 混合搜索：二维残差与逐 bin 似然反馈

本轮已把逐 bin 反馈接到统一 LangGraph 的真实 evaluator → memory → 下一次
provider context。六轮混合 mock 运行完成，数据、背景模型、振幅 grammar、
物理 evaluator、unitarity 能区和 reward 定义保持不变。没有真实 API 调用。

## 反馈究竟包含什么

来自实际联合 profile 后的预测，不是另外逐 bin 拟合：

| 样本 | bin 数 | 观测总计数 | 坐标 |
|---|---:|---:|---|
| science | 952 | 1710 | 17 × 56，S1c / log10(S2c) |
| prompt | 952 | 66 | 同上 |
| delayed | 952 | 55 | 同上 |
| AC_UDT | 1 | 3 | 控制计数索引 |
| MSSI_disjoint | 12 | 25 | 控制计数索引 |

共 2,869 个 bin，包含零计数 bin。二维边界、binning hash 和 C-order 展平
均与冻结输入核对。没有为 AC/MSSI 虚构二维事件坐标。

每个 bin 保存观测 n、预测 mu、绝对 Poisson NLL（包含 log(n!)）、
signed Poisson-deviance residual，以及

`delta_q_i = 2*(NLL_null_i - NLL_candidate_i)`。

残差正号表示预测偏低，负号表示预测偏高；delta_q 正号表示相对 null 改善，
负号表示恶化。背景参数在 null / candidate 下分别联合 profile，因此这些贡献
也包含背景重新拟合的效果，不能解释成“纯 DM 贡献”。

辅助约束保留原有相关性，单独给出
`q_aux = 2*(aux_NLL_null - aux_NLL_candidate)`，不随意分摊到事件 bin。
程序要求 `sum(delta_q_i) + q_aux = q`，容差 atol=1e-7、rtol=1e-9。
数值不成立会返回数值未解决，不会被标成物理排除。

每轮完整原精度信息保存在不可变 `work/physics/*.json` 的
`value.fit_feedback`。memory 保存摘要、最大残差、最大改善/恶化位置及哈希。
下一次 provider 实际收到最近有成功评分的一轮中最佳候选的全部 bin 数组，
显式舍入至六位有效数字；不是只收到无法自行读取的文件路径。
原精度 null 图仍留在产物，发送视图包含 fitted 图和 delta_q，可由两者恢复
舍入前的 null NLL 关系。旧轮次保留摘要，避免每轮反复发送全部历史网格。

上下文实测为 209,581–253,690 bytes，新配置预留 300,000 bytes。
低于 240,000 的配置在真实 evaluator 开始 provider 工作前报错；实际序列化
仍逐轮检查，历史可以明确缩减，完整当前图不能静默截断。字节不是 token，
将来授权真实 API 时应把增加的输入用量计入预算。

## 六轮 mock 运行的范围和结果

使用一个 graph、一个 memory、一个 null fit，顺序为 0 → 1/2 → 1 → 0 → 1/2 → 1。
三种 spin 是替代解释，不是同时相加的三种信号成分。

这是反馈集成回归：用已有 P、SP、I×P 候选作可评分的锚点，质量固定 750 GeV，
每轮 DE 初始 population=5、generation=1，优化 delta 和中子 F 的常数项。
delta 范围 [346.8,347.1] keV；中子常数在 -1.5473044118666357 ± 0.05。
背景 nuisance 按原模型 profile。三个锚点不改变正式可提案的振幅菜单，也不是
本轮对全部 A/F 空间或质量空间的穷尽搜索。

首个三轮循环包含原候选精确参数，用于评分回归。后三轮读取共享二维残差，
通过有界 mock 规则扰动 F 的系数起点，再由 DE 优化。该规则不是学习出来的
策略，也不假定某个残差方向一定对应某个 F 的正确修正。单测保持其他输入
不变，只改变残差，就能改变下一条 F 提案，验证反馈确实被使用。

| 轮 | spin / family | 本轮最佳 q | delta [keV] | 中子 F 常数项 |
|---:|---|---:|---:|---:|
| 1 | 0 / scalar | 8.873707345 | 346.958511 | -1.547304412 |
| 2 | 1/2 / fermion_local | 8.873707285 | 346.958511 | -1.547304412 |
| 3 | 1 / vector | 8.873707265 | 346.958511 | -1.547304412 |
| 4 | 0 / scalar | 8.871333461 | 346.958511 | -1.544993411 |
| 5 | 1/2 / fermion_local | 8.872863850 | 347.021810 | -1.550265429 |
| 6 | 1 / vector | 8.864267754 | 347.098340 | -1.560809345 |

三种 spin 的历史最佳仍分别是前 3 轮的锚点；后三轮未改善历史最佳。
固定候选的 q 和选中信号计数与上一轮产物相比，差值均为 0。
scalar / fermion_local / vector 的历史最佳选中信号计数分别为
0.9572241091 / 0.9572220891 / 0.9572214157。
三个 q 只差约 8.0e-8，在此局部测试中没有实际 spin 排序依据。
固定质量不能被解读为重新测出了质量偏好。

本轮 reward 为 q - 0.275，三个历史最佳约 8.598707；它是坐标相关复杂度先验，
不是统计显著性。上一轮某次接口回归只放开一个 DE 坐标，复杂度不同，不能
将两次原始 reward 的差值当成物理改善。

## 残差提供的具体信息

以历史最佳 scalar 为例：

- science bin 888，S1c ∈ [500,550]、log10(S2c) ∈ [3.95,3.975]，观测 1，
  拟合期望约 0.03870225，贡献 delta_q ≈ +8.831206。
- 附近空 bin 890，S1c 同范围、log10(S2c) ∈ [4,4.025]，拟合期望约 0.16766595，
  贡献 delta_q ≈ -0.326213。
- 所有计数 bin 的合计贡献是 8.846444403，辅助约束贡献 +0.027262943，
  总和 8.873707345。不能只拿第一个 bin 的正贡献报告“显著性”。

图见 `benchmarks/bin_feedback_20261018/mixed_mock/residual_maps.png`（另有 PDF）。
行是 science / prompt / delayed，列是 null 残差 / candidate 残差 / delta_q。
前两列红色是预测偏低、蓝色是偏高；第三列绿色改善、紫红色恶化，颜色使用
明确标出的对称对数刻度。黑框标出 bin 888。图已检查可读性。

## 测试、工作量与失败记录

- 全套 validator：1116 passed，0 failed，0 skipped，141.85 s。
- 最终针对性测试：84 passed，6.97 s；涵盖零计数、极小预测、近相等数值、
  mask、二维轴/哈希、辅助项、上下文预算、反馈影响提案、混合 memory 和恢复。
- 独立 Poisson 核查使用 `scipy.stats.poisson.logpmf`，覆盖 58 个成功的独立
  物理参数点 × 2869 bin = 166402 bin。最大单 bin NLL 误差
  4.884981308350689e-14，最大重建总 q 误差 5.169198402654729e-13。
  这独立验证似然算术，不等于独立验证探测器/背景模型。
- 六份 mock 提案、三种结构族、60 次 DE 目标调用、59 次实际物理调用
  （一个重复点复用缓存）、86 次 profile 尝试、4788 次 nuisance 目标计算。
  59 次 profile 通过收敛判据，包含共享 null；58 个独立信号点成功评分。
  DE 调用中有 59 次 scored（含缓存复用）和 1 次 numerical_unresolved。
- 第 3 轮一个 vector 点 delta=346.9663215734411 keV、F 常数=-1.5655717453219946，
  三次 profile 的 KKT 残差约 5.26563e-5，高于既有 5e-5 判据。未放松判据，
  q/reward 留空，不进入排名；下一轮收到数值失败原因。其失败不证明物理排除。
- 第一轮后跨进程恢复通过；全部完成后再次恢复，调用数、memory hash 和六条
  mock 记录不变，没有重跑。所有账本工作都有明确结果；这与其中一个物理点
  返回 numerical_unresolved 是两个不同概念。
- 真实 API=0，assistant-file 调用=0，toys=0。新 mock 策略没有统计校准，
  `global_pvalue=null`，未借用旧搜索的校准。

## 改动和证据

新增 `src/dm_discovery/fit_feedback.py`，统一 evaluator 在原 profile 完成后生成
诊断，统一 graph 在下一轮 context 装载并验证原精度产物哈希。provider grammar
升至 `unified-amplitude-proposal-4`，反馈版本为 `profiled-bin-feedback-1`。
`unified_context.py` 的预算错误明确说明完整 bin 图，`unified_preflight.py`
增加后续完整反馈的预算预检。两个旧隔离测试 fixture 显式 stub 新诊断步骤；
诊断本身由新增的测试和真实运行独立核查。没有改动任何物理、响应或背景公式。

物理 evaluator 仍为 `deterministic-evaluator-0.21.1`。完整 source hash 为
`fbb79c7688a076831ce12f26fe89ffb3617d94aac5e4ac0cc1f62d22593b319e`；
source / grammar / feedback contract 防止旧 checkpoint 或结果混入本轮。
旧报告和运行目录未覆盖，任务开始前快照在 `benchmarks/bin_feedback_20261018/`，
本轮运行目录内另有新源码快照。

冻结 dataset hash：`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`。
冻结 background hash：`bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`。

主要证据：

- `logs/bin_feedback_full_validation_20261018.log`
- `logs/bin_feedback_targeted_final_20261018.log`
- `benchmarks/bin_feedback_20261018/preflight.json`
- `benchmarks/bin_feedback_20261018/mixed_mock/verification.json`
- `benchmarks/bin_feedback_20261018/mixed_mock/resume_verified.json`
- `benchmarks/bin_feedback_20261018/mixed_mock/mock_observations.jsonl`
- 该目录的 `contexts/`、`memory/`、`rounds/`、`work/physics/`、`work/profile/`

本轮实际命令：

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -m dm_discovery validate --config configs/validation.yaml
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -m pytest tests/test_bin_feedback.py tests/test_unified_agent.py tests/test_agent_readiness.py tests/test_unitarity_hard_gate.py -q
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -m dm_discovery unified-preflight --config configs/unified_bin_feedback_mock_20261018.json
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python benchmarks/bin_feedback_campaign_20261018.py --phase start
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python benchmarks/bin_feedback_campaign_20261018.py --phase finish
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python benchmarks/bin_feedback_campaign_20261018.py --phase check
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python benchmarks/bin_feedback_check_20261018.py
```

复现实验使用新 `--output` 目录；不要覆盖本次产物。详情见统一运行说明。
当前完成的是反馈链路和算术验证，不是 live agent 的推理质量、全理论空间搜索、
官方 LZ likelihood 重建或新物理发现。下一步可在明确 provider/模型与调用预算后，
用此混合入口做有限真实 agent 试运行，并另行评价策略的搜索质量和统计校准。
