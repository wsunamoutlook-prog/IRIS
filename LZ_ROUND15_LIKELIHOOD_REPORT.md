# 第十五轮：与 theory 解耦的 LZ likelihood

2026-09-22。用户希望优先完成 likelihood，并准备另行把 theory search 改为从 amplitude 出发。本轮继续现有工程，增加独立实验统计模块；没有改写原理论搜索、matching 或 modified-gravity 工程。

**交付的是可运行、可验证的统计核心、真实三样本数据适配、信号接口和真实计数降维基准。完整 LZ 二维形状似然尚未完成：官方 v1 包没有给出充分的信号响应与背景 PDF。没有把缺失 PDF 用事件拟合结果或任意 Gaussian 代替。**

## 本轮完成范围

| 内容 | 实现/接入 | 验证与实际运行 | 边界 |
|---|---|---|---|
| 三样本观测 | 固定 SHA 的 HEPData v1；1710/66/55 点 | 实际读入、坐标及计数核验 | 没有从 S1/S2 直接编造逐事件 NR 能量 |
| 统计引擎 | 2-D 分箱或整样本 Poisson；共享 nuisance；一次性相关 Gaussian 辅助项 | 数学参考、梯度、边界与预算测试 | 是 binned 引擎，不称为官方 unbinned 实现 |
| veto transfer | 明示互斥的仿射概率；非负、和为一；可共享 tagging 参数 | 概率守恒、相关辅助项、独立导数核验 | 不自动假设 prompt/delayed 独立相乘 |
| rate/response 接口 | 与 amplitude、拉格朗日量及 NR 模型种类无关 | 单位、曝光、选择、能量域与 target 校验 | amplitude 到核反冲率仍属上游物理 |
| 真实计数基准 | 三样本计数 + 文献 prefit 背景期望 | 7 个固定强度 profile + 1 次自由拟合，全部收敛 | 丢弃位置/谱形，不解释 248 keV 候选 |
| 真实二维入口 | 坐标、完整分箱、空 bin 和一致性校验已接入 | 独立产物保留真实二维计数 | 没有模板时返回 missing_data，NLL=null |
| 当前 XENON1T 联合分析 | 保留此前 lz-joint-fit | 既有测试继续通过 | 新三样本形状项尚未替换旧候选项 |

## 核心统计与接口

`mathcal L_int` 表示相互作用拉格朗日量；`Lik` 表示似然；`NLL=-log(Lik)` 是评分。

新接口为：

```
amplitude / Lagrangian / NR EFT
 -> 上游完成核子/核响应、干涉、同位素和 halo 积分
 -> RecoilPrediction: bin-averaged dR/dER [events/kg/day/keV]
 -> SelectedResponse: migration × selection probabilities
 -> bin-integrated expected counts, exposure applied once
 -> ExperimentLikelihood: fixed evaluation / nuisance profile
```

不将 amplitude 字符串交给 eval/exec。target、能量网格、选择和观测分箱必须相符。非零表外率不能被忽略成零效率。负率不裁零。真实数据拒绝 synthetic response。来源、预测/响应 hash 和显式近似都留档。若 theory 已固定物理耦合，调用时固定 `signal_strength=1`；自由 profile strength 会额外引入归一化参数，不能无意改变模型。

源码：`experiment_likelihood.py`、`signal_contract.py`、`lz_experiment.py`；CLI：`lz-likelihood`。JSON schema 已生成于 docs 下，供后续 amplitude 端按数据契约对接。

## 真实计数基准及其限制

背景输入来自 arXiv:2609.02823v1 的 Table 1/S1/S2 **Expected Events** 列，共 13 个背景共享归一化。每个背景只用一次 Table 1 的 prefit Gaussian；没有把 sideband 的同源不确定度再作为独立测量乘入。使用表中中央值固定非中子背景的跨样本比例，辅助协方差作对角近似，prompt gamma/MSSI 的 tagging 不确定度没有在该基准中 profile。

中子总数无直接 Gaussian 率约束。采用明示近似的互斥概率 `(1-lambda_PN-lambda_DN,lambda_PN,lambda_DN)`，对应 tagging 约束 0.05±0.01、0.87±0.02。信号参数是 science 的 selected yield，另外两个样本由文献中无关脉冲 coincidence 0.0001/0.0286 的固定互斥近似给出。完整转移及相关性仍需更充分实验输入。

没有使用 post-fit 背景或 post-fit 中子上限来约束同一数据。HTML 表 S1 的 MSSI expected tagging 行与正文 94±2% 存在明显不一致，因此没有把该行转成新的 Gaussian 约束；基准保留 prefit yields 的固定比，并报告该限制。

最终 8 次拟合共 872 次统计目标评估，均通过优化器状态和 KKT 检查。自由拟合 science signal yield 约 3.8002；零信号相对最优点的 Delta NLL 约 0.00026025。**这不是测得约 3.8 个暗物质事件，也不是局部显著性。** 该弱偏好仅来自总数与 prefit 约束，不能识别高能候选，更不能据此推荐某个 amplitude 模型。

最佳计数约为 science 1710.0312、prompt 66.7649、delayed 54.9637。保留 Gaussian 密度常数后绝对 NLL 可以为负；不同表征的绝对 NLL 不可与旧单事件模式直接比较。

## 验证

最终工程验证 **308 passed，0 failed，0 skipped**。新增测试覆盖真实归档身份、坐标、空 bin、不丢事件、重复样本、非物理输入、共享/相关辅助、概率守恒、梯度、解析解、独立 profile、预算及响应域。

独立基准预先声明：profile NLL 绝对误差 ≤5e-6；合成响应计数绝对误差 ≤1e-12。

- 独立 profile 使用 Poisson deviance + Gaussian 残差的 least_squares，配合 softmax 中子分流；生产路径是解析梯度 SLSQP + 仿射分流。比较固定 signal=0、100 和自由拟合三个情形。
- 最大 NLL 误差：**5.240252676230739e-14**。
- 合成线性反冲谱与显式标量积分卷积比较，最大计数误差：**3.552713678800501e-15**。
- 此处是数值统计/接口验证，不是独立探测器标定或完整 LZ 形状验证。

初次计数拟合有一个固定零信号点未通过比优化器 success 更严格的梯度检查，整次运行如实标为 review_required，旧目录保留。定位到接近饱和 Poisson 模型时大对数相减的精度损失，改为代数等价的稳定 deviance 形式后重跑；没有放宽收敛容差。旧验证日志也均归档。

最终 source hash：`d0334559c93386032105049927eed1e0e7398677932c2c7bd2d345f4b3e70cd7`。
原始 release SHA：`c1191aea9ee7935ca1e7a13368227dea8710f5b3bb0433007f88f886073bc91c`。

## 实际产物与命令

- `benchmarks/lz_likelihood_counts_verified_20260922/`：真实计数拟合、完整输入和 source snapshot。
- `benchmarks/lz_likelihood_reference_20260922/`：独立参考、预声明容差、真实二维观测分箱和合成响应比较。
- `benchmarks/lz_likelihood_2d_readiness_verified_20260922/`：真实事件及明确的 missing_data 状态。
- `docs/LZ_EXPERIMENT_LIKELIHOOD.md`：统计定义、近似、接口及使用说明。
- `docs/recoil_prediction_v1.schema.json`、`docs/selected_response_v1.schema.json`、`docs/experiment_likelihood_v1.schema.json`：对接规范。

实际执行 validate、lz-likelihood 计数模式、二维输入检查以及独立 reference。没有新物理扫描、toys、LLM 调用或收费服务；所有新结果 global_pvalue=null。

可重复的命令（输出目录必须不存在）：

```sh
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
.venv/bin/python -m dm_discovery lz-likelihood \
  --config configs/lz_likelihood_counts.yaml \
  --output benchmarks/lz_likelihood_counts_next
```

## 下一项实际科学阻塞

要让后续 amplitude 搜索利用这个候选的二维形状信息，需要一套明确来源、规范归一化、覆盖所需能区的 signal response 和背景 templates，然后先做固定模型基准。统计底座和真实事件适配已就位，但不能把已发布的耦合上下限反推成唯一 likelihood，也不能把同一事件的官方限制表与事件数据独立相乘。

完整三样本项一旦通过验证，应替换旧候选项；XENON1T 表外高能响应仍需单独解决。
