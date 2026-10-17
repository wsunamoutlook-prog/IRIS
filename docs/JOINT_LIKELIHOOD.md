# 合成范围的联合多样本似然

本模块 `src/dm_discovery/joint_likelihood.py` 是独立、可导入的统计组件，版本为 `synthetic-joint-poisson-gaussian-v1`。项目已提供单独的 `joint-profile` CLI 和 `joint_runner.py`，用于运行这个组件的合成模板示例。它与主物理模型搜索使用的似然分开，没有加载 LZ 数据，也没有开放 `approximate_recast` 或 `official_reproduction`。输入只能声明 `inference_tier="synthetic_test"`。

## 计算对象与归一化

对样本 \(r\) 的互斥 bin \(i\)，使用

\[
\mu_{ri}(s,\boldsymbol\beta)
= s S_{ri}+\sum_c\beta_{j(r,c)}B_{rci},\qquad
s\ge0,\quad 0\le\beta_j^{\mathrm{lower}}<\beta_j^{\mathrm{upper}}<\infty.
\]

- `signal_expected_counts` 给出共同信号强度 `signal_strength=1` 时的各 bin 事件数。
- 每个背景分量的 `expected_counts` 给出其全局 nuisance 归一化等于 1 时的事件数。
- 两类模板都已经包含 bin 积分、曝光和选择效率，是 **事件数，不是单位曝光的率、概率密度或归一化形状**。
- `exposure_kg_day` 必须有限且为正，作为审计元数据进入 hash；计算不会再乘一次曝光。
- 每个样本必须显式提供 `template_convention="expected_counts_including_exposure_and_selection"` 和 `bin_independence="disjoint_poisson_bins"`。
- 不同分量可以引用同一个 nuisance；即使分量属于不同样本，也只优化同一个参数。共享名称的模板在对应列相加。

NLL 包含完整的 Poisson 常数和可选的多元 Gaussian 辅助观测密度常数：

\[
-\log L = \sum_{r,i}\left[\mu_{ri}-n_{ri}\log\mu_{ri}+\log\Gamma(n_{ri}+1)\right]
+\frac12(\boldsymbol\beta_A-\boldsymbol a)^T\Sigma^{-1}(\boldsymbol\beta_A-\boldsymbol a)
+\frac12\log\det\Sigma+\frac{|A|}{2}\log(2\pi).
\]

Gaussian 项整体只加入一次。`GaussianAuxiliary.names` 定义其观测向量与协方差的顺序，可以覆盖全部 nuisance，也可以只覆盖一个子集；其名字必须唯一且已被声明。相关性体现在这一个协方差矩阵里。Gaussian **观测值** 可以是负数，模型中的背景归一化仍受非负边界约束。这里的 Gaussian 是辅助观测的采样模型，没有实施 Bayesian 积分，也没有将其称作后验。

`n=0, mu=0` 的 Poisson 项为零；`n>0, mu=0` 的模型概率为零。后者在返回对象中表示为 `status="impossible", nll=null`，对应样本的 NLL 同样为 `null`，避免将 Infinity 写入 JSON。有限 Gaussian 密度的 NLL 可以为负，这不是错误。

## 必须声明的数据独立性

调用者必须声明 `sample_independence="conditionally_independent_disjoint_event_samples"`。每个样本的 `event_sample_id` 必须唯一；同一个事件集合的另一种分 bin 或一维投影不应作为新样本重复相乘。各 bin 本身也必须互斥。

辅助观测另需声明 `independence="independent_of_event_samples"`。已经包含在控制样本里的相同计数，不能再次作为独立 Gaussian 观测。共享 nuisance 是模型参数关联，不能替代对事件重叠的处理。

**模块只能校验声明与标识符，无法从汇总直方图证明事件互斥或辅助数据独立。** 调用者需要在上游保存事件选择及来源证据。它不支持重叠样本的联合密度、同一样本的重复投影、固定总数的 multinomial 替代模型或未知观测间相关性。

## Python 接口示例

下面是人为构造的搜索样本与控制样本，不对应任何实验发布：

```python
from dm_discovery.joint_likelihood import JointLikelihood, JointLikelihoodSpec

spec = JointLikelihoodSpec.model_validate({
    "analysis_id": "synthetic-joint-example",
    "inference_tier": "synthetic_test",
    "sample_independence": "conditionally_independent_disjoint_event_samples",
    "nuisances": [
        {"name": "shared_beta", "lower": 0.0, "upper": 5.0},
        {"name": "local_gamma", "lower": 0.0, "upper": 5.0},
    ],
    "samples": [
        {
            "name": "search", "event_sample_id": "synthetic-search-events",
            "counts": [8, 3], "signal_expected_counts": [2.0, 0.5],
            "backgrounds": [
                {"name": "beta", "nuisance": "shared_beta", "expected_counts": [3.0, 1.0]},
                {"name": "gamma", "nuisance": "local_gamma", "expected_counts": [1.0, 2.0]},
            ],
            "exposure_kg_day": 1000.0,
            "template_convention": "expected_counts_including_exposure_and_selection",
            "bin_independence": "disjoint_poisson_bins",
        },
        {
            "name": "control", "event_sample_id": "synthetic-control-events",
            "counts": [20], "signal_expected_counts": [0.0],
            "backgrounds": [
                {"name": "beta", "nuisance": "shared_beta", "expected_counts": [18.0]},
            ],
            "exposure_kg_day": 200.0,
            "template_convention": "expected_counts_including_exposure_and_selection",
            "bin_independence": "disjoint_poisson_bins",
        },
    ],
    "auxiliary": {
        "names": ["shared_beta", "local_gamma"],
        "observation": [1.0, 1.0],
        "covariance": [[0.04, 0.015], [0.015, 0.09]],
        "independence": "independent_of_event_samples",
    },
})
engine = JointLikelihood(spec)
fixed = engine.evaluate(1.0, {"shared_beta": 1.0, "local_gamma": 1.0})
profiled = engine.profile(1.0, max_evaluations=500, max_iterations=300)
print(fixed.model_dump_json(indent=2))
print(profiled.model_dump_json(indent=2))
```

规范对象包括 `BackgroundComponent`、`PoissonSample`、`NuisanceNormalization`、`GaussianAuxiliary` 和 `JointLikelihoodSpec`，均禁止额外字段，输入向量转换为不可变 tuple。`JointLikelihood` 编译时会重新验证整个嵌套规范，避免未经验证的 `model_copy` 更新绕过检查。

`JointEvaluation` 返回总 NLL、分样本 Poisson NLL、一次性辅助 NLL、各样本期望事件数、参数值和版本/层级/hash。`JointEvaluation` 和 `JointProfileResult` 都保存 `analysis_id`，便于单独归档时辨识分析。`dataset_hash` 是完整合成规范的 SHA256，包含事件计数、模板、辅助观测、曝光、边界和声明；它不是未获取的实验原始数据文件 hash。

## 独立 CLI 与留档

示例配置 `configs/joint_synthetic.yaml` 使用上述两类合成样本、两个相关背景归一化，并在预先声明的信号强度网格 `[0.0, 0.5, 1.0, 2.0, 4.0]` 上分别做 nuisance profile。它不搜索物理模型、不重新调用核响应或探测器后端。

从项目根目录执行：

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python -m dm_discovery joint-profile --config configs/joint_synthetic.yaml
```

运行器要求最近一次主验证通过，并且其源码 hash 与当前源码一致；验证结果缺失、失败或过期时拒绝运行。每次运行在 `joint_runs/synthetic_test/<UTC时间戳>-<随机标识>/` 创建独立目录，保存：

- `config.json`：输入规范、强度网格和优化预算。
- `source_snapshot.zip` 与 `source_snapshot_manifest.json`：源码快照及其清单。
- `profile_000.json` 等：每个强度点的完整结果和收敛诊断。
- `summary.json`：各点 NLL、背景归一化、状态及投影梯度。
- `manifest.json`：分析身份、数据/配置/源码 hash、组件版本、合成层级、总评估次数和运行状态；`physics_calls=0`。

全部强度点收敛时状态为 `completed`，CLI 返回 0；存在未收敛点时状态为 `review_required`，CLI 返回 2；执行异常记录为 `failed`。优化评估与最后的结果重算分别汇总为 `optimizer_evaluations`、`result_evaluations`。示例每点最多 300 次优化评估、200 次迭代；运行器最多允许 50 个强度点、每点 1000 次优化评估和 1000 次迭代。

这只是固定合成计数模板的强度网格，没有形成连续信号强度的最优拟合、置信区间或显著性，也没有将联合似然替换进主物理模型搜索或开启真实 LZ 推断。

## Profile 行为与诊断

`profile(signal_strength, ...)` 固定信号强度，仅拟合所有全局背景归一化。默认从各有限区间中点开始，可显式提供完整且在界内的 `initial` 字典。初始点出现零概率时退回中点。

计算采用带解析梯度的有界 SLSQP。先检查全上界点与全下界点并留作候选。由于模板非负，若全上界点仍在某个有观测的 bin 上给出零期望，则整个参数盒内都不可行，直接返回 `impossible`。下界和上界候选会纳入最终比较，避免漏掉一维端点。

使用 SLSQP 的原因来自独立解析测试：L-BFGS-B 在首个试探点落到 `n>0, mu=0` 的无穷 NLL 边界时，可能不移动便报告相对函数变化成功。本模块保留真实零概率，没有把无穷 NLL 改成任意大罚分。

输出将优化器自己的成功状态与数值收敛检查分开：

- `optimizer_success/status/message/method` 保留原始优化器状态；无 nuisance 和全域不可行时会给出明确说明。
- 只有优化器报告成功，并且投影梯度的最大绝对分量不超过 `gradient_tolerance`，才有 `converged=true`。边界上指向可行区外的下降方向按 KKT 符号投影为零。
- `active_lower_bounds`、`active_upper_bounds` 显示落在边界容差内的参数。边界容差是无量纲归一化参数的绝对容差；每个区间宽度必须大于其两倍。
- `budget_exhausted` 与 `optimizer_not_converged` 仍返回最好的有限参数点，但不能作为已收敛结果使用。
- `evaluations` 统计不同参数点的联合 NLL/梯度计算，受到 `max_evaluations` 硬上限约束；重复参数点使用本次调用的缓存。最后生成分样本返回结果会再做一次固定点评估，明确记为 `result_evaluations=1`。因此总联合数值评估不超过 `max_evaluations + 1`，不涉及新的物理后端调用。
- 默认最多 500 次优化评估、300 次迭代；允许范围为 3–10000 次评估和 1–5000 次迭代。不存在无限循环或后台任务。它没有子进程级墙钟超时。

固定模板和仿射非负均值使这个 nuisance 子问题是凸问题，但返回的成功标记只是给定容差下的数值诊断。没有宣称任意病态输入的最优解证书；未被约束且退化的方向也不保证估计唯一。固定环境与输入下无随机步骤，测试检查重复结果一致；不承诺不同 BLAS/SciPy 版本的逐位一致。

## 检查边界与限制

计数必须是非负整数类型，浮点数（包括 `1.0`）、布尔值和字符串不接受；上限 `2**53 - 1` 保证转换为计算用双精度时单个计数可精确表示。模板、参数、曝光和辅助输入均必须有限；模板不能负；各样本的向量长度必须一致。数值溢出会报错，不能被当作零信号或不可行物理模型吞掉。

协方差必须是方阵、满足相对 `1e-12` 对称性检查，并通过 Cholesky 正定检查。仅对容差内的反对称舍入误差取对称平均；不裁剪负特征值、不添加虚构对角误差。条件数大于 `1e12` 或逆矩阵不有限时拒绝，要求调用者处理数值病态。

资源界限为最多 32 个样本、32 个 nuisance、每样本 32 个背景分量、每样本 10000 个 bin、总计 100000 个 bin。

这个统计组件本身不执行信号强度或物理参数搜索。第五轮在外层新增了下述物理拟合。
仍不包含模板形状 nuisance、有限 MC 模板统计误差、曝光/效率不确定度、非 Gaussian
辅助采样、置信区间、coverage、全局显著性或模型选择校准。不能用增加独立 Gaussian
项替代未提供的相关数据。

## 第五轮：连续物理拟合连接

```sh
.venv/bin/python -m dm_discovery joint-physical-fit --config configs/round5_joint_physical.yaml
```

`joint_physics.predict` 每次重新执行同一个 d5 Dirac Higgs portal 的编译、质量和
匹配，再计算天然氙 Helm O1 rate。拟合的唯一独立参数为 C∈[0,.8]；m0=50 GeV、
Lambda=1000 GeV 及 hadronic/halo 固定。c1p、c1n 和 mchi 都由 C 派生，不能在
matching 后独立覆盖。现有 `joint_likelihood.JointLikelihood.profile` 同时拟合
共享 beta/gamma 两个背景归一化，并计一次相关 Gaussian 辅助观测。

合成源明确定义于 true E∈[.05,38] keV。一个 Poisson 事件流经过条件概率
p_science=.65+.15 tanh((E−12)/6)、p_control=1−p_science 分到互斥样本；已有
Gaussian 迁移和 logistic 效率只乘一次。保留唯一事件 ID、样本和 bin，控制区的
信号泄漏由同一 response 计算。它不假设真实实验高能迁移尾部为零。

运行保存在 `joint_physics_runs/synthetic_test/`。物理调用在计算前预留，所有参数
评估独立落盘；最终最佳点复算计入总预算。默认最多60次物理调用，每次 profile
最多300次内部优化评估，另记结果计算。原 Store、run lock、source gate 和
best_point_resume 被复用。优化器成功标记、端点检查、有限差分 profile 梯度和
预算状态分别记录；这不认证全局最优。中断恢复重新启动标量优化，保留已有有效点
和被中断调用的预算，不声称 exact_optimizer_resume。

新的 calibration protocol 绑定模型、上下界、响应/生成过程、共享 nuisance、
预算、停止规则、恢复策略和种子；尚未校准，所有新结果 `global_pvalue=null`。
这条路径已接入实际物理拟合，旧有限语法 `scan/agent` 仍走单样本 evaluator。

## 独立验证

运行单模块测试：

```sh
.venv/bin/python -m pytest tests/test_joint_likelihood.py -q
```

测试包括单 bin Poisson 解析极值、共享 nuisance 的充分统计量极值、Gaussian + Poisson 解析二次方程根、与 SciPy 直接概率密度计算比较、与独立嵌套一维最小化比较、相关项符号、辅助项只计一次、分量拆分不变性、曝光不重复施加、边界极值、零概率、强制预算中断、迭代未收敛、重复性，以及类型/维度/正定性/独立性声明等非法输入。

这些是合成统计组件的验证，不能代替真实实验的样本独立性证据、背景模板、协方差、效率和官方统计程序复现。
