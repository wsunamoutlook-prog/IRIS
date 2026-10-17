# Current update: LZ response refinement (2026-10-10, evaluator 0.6.2)

**Official fixed-model reproduction remains unpassed. Theory is unchanged.**
This round completed 8 paired response/efficiency cases after recovering one
optimizer failure without relaxing the original KKT tolerance. All work remains
`approximate_recast`; local/global p-values are null.

The new latent response retains skew recombination in linear S1/S2, adds DPE
variance and resolves rare-bin quadrature that a coarse rule missed. Independent
NEST-proxy checks used 5.4 million bounded quanta draws (not significance toys).
The full suite passed 436 tests; post-run checks found 50 converged profile
attempts out of 58, preserving all 8 rejected attempts. The original failed
ER-only case and its separate recovery are both retained.

For the same O1, 1000 GeV, delta=300 keV benchmark and the same input efficiency
anchors, q0 is 1.988 for the old response, 2.033 for latent NR only, and 0 for
latent ER or both. **The new ER model worsens the global best NLL by about 13.6**.
It is a diagnostic branch, not a replacement for a calibrated LZ nominal PDF;
q0=0 here does not establish absence of the LZ signal.

The NR proxy still predicts about .941 at 269.9 keV under the old ROI-times-.96
convention, whereas the paper quotes .5 after all selections. The .96 value is
an average over 14--250 keV, not a certified constant at higher energy. The new
fits use textual acceptance anchors as inputs, not as an independent validation.
The background-only legacy fit can assign about .949 ER events to S1=500--550;
missing component spectra/calibration constraints are an independent limitation
of the floating-ER conditional likelihood.

- Report: [LZ_RESPONSE_REFINEMENT_REPORT_20261010.txt](LZ_RESPONSE_REFINEMENT_REPORT_20261010.txt)
- Exact input request: [LZ_RESPONSE_MISSING_INPUTS_20261010.txt](docs/LZ_RESPONSE_MISSING_INPUTS_20261010.txt)
- Combined evidence: `benchmarks/lz_response_delivery_final_20261010/`
- Immutable initial run: `benchmarks/lz_response_refinement_20261010/`
- ER-only convergence recovery: `benchmarks/lz_response_fit_recovery_20261010/`

Priority: obtain selected 2-D signal/background templates for one official fixed
model, with nuisance variations/covariance and the statistical convention.
For general recoil spectra, obtain a selected response matrix indexed by true
NR energy. Local verified HEPData v1 lacks these complete inputs; fresh HEPData
access returned 403, so the current publication state could not be established.

The previous status is retained below; its results belong to the earlier proxy.

---

# 当前 LZ 工作入口

2026-10-10 更新：已实现并运行真实三样本的条件二维近似似然，理论端未扩展。
使用公开事件坐标、NEST quanta 矩和明确标注的探测器/背景近似，复用现有
共享 nuisance 引擎。官方固定模型比较、九种背景假设和数值检查均有运行产物。
**官方复现尚未通过；不能用于发现显著性或精确耦合排除。**

本轮报告：[LZ 二维近似似然](LZ_2D_APPROX_REPORT_20261010.txt)。
主结果：`benchmarks/lz_2d_final_20261010/summary.json`。
响应/分箱补充：`benchmarks/lz_2d_followup_logstable_20261010/summary.json`。
所有结果标注 `approximate_recast`，`local_pvalue/global_pvalue=null`。

以下保留 2026-09-14 的历史状态（不代表当前实现）：
[第九至十一轮报告](LZ_ROUNDS_9_11_REPORT.md)。

已连通固定 O1/O4 理论模型、外部高 q 核响应、条件 halo 反冲谱及论文调参的
NEST 平均 S1/S2。O4 外部完整率比较已通过，NR 实验标定和完整 LZ detector PDF
尚未验证。真实三样本拟合仍因发布输入不足而阻塞；未计算模型优劣或显著性。

下一步优先核验实际官方发布包和 NR 响应基准；具体输入见
[当前资料清单](LZ_REQUIRED_INPUTS_ROUND11.md)。原有第五轮及六至八轮报告均保留。

机器可读状态：`benchmarks/lz_rounds9_11_delivery_20260914/summary.json`；
输入检查：`benchmarks/lz_round11_readiness_20260914/input_gates.csv`；
能力增量：`capability_matrix_round11.csv`。
