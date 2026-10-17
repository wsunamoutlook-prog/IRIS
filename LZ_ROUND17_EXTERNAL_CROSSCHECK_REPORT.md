# 第十七轮：LZ 条件解释的跨实验固定模型检验

2026-09-23 UTC（用户本地 2026-09-22）。继续现有 dm_discovery 工程。没有改动 modified-gravity、旧搜索结果、原始数据或历史报告。

**实际做了计算，当前没有得到“模型已经通过全部外部约束”的结论。** 主要发现是实验公开窗口与高劈裂模型的反冲能量严重错位；同时，不同 LZ 条件解释在钨靶高能区可以给出非常不同的预测。

## 模型与统一归一化

只计算已有物理分支：自然同位素、等质子/中子耦合、常数 O1 非弹性吸热散射，使用 SHM 与现象学 Helm。不是新 SM 模型或 amplitude 搜索。

五个固定点为 `(mchi/GeV, delta/keV) = (1000,200), (1000,250), (1000,300), (1000,350), (550,343.5)`。最后一个是此前搜索附近的舍入诊断点，不是重新拟合的最优点。halo 固定 rho=0.3 GeV/cm³、v0=220 km/s、vesc=544 km/s，分别检查 vlab=232、250、276 km/s，共 15 个场景。这些是条件敏感性场景，不是有先验权重的后验样本，也不是时间平均的年调制计算。

每个场景用原有 LZ 单事件 surrogate 令近似窗口内期望数为 1：曝光 2.84 tonne-year、常数预选择接受率 0.5、Gaussian sigma=sqrt(23²+23²) keV、标量窗口 [5.4,269.9] keV。所有这些响应近似均沿用之前的显式假设；**不是官方 S1/S2 likelihood 或已标定响应**。同一场景求出的 cp=cn 被原样用于每个外部实验，绝不逐实验自由调归一化。

还记录 LZ 近似响应在 248 keV 处的条件密度，以区分“在窗口内期望一个事件”和“偏好该候选位置”。该密度不是新显著性。改变 LZ 接受率到 0.25 或 0.75 时，所有外部预测一起乘以 0.5/acceptance，耦合乘其平方根。没有将第十六轮总计数最佳强度当作暗物质信号，也没有把该计数项与同一候选重复相乘。

## 原始材料与实际取得的数据

来源与 HTTP 状态、文件字节数、SHA256 保存在 `data/external_crosscheck_20260923/manifest.json`。

- [CRESST 官方数据入口](https://cresst-experiment.org/papers/data)：实际下载官方 `Files.zip`（747716 bytes，SHA256 `07a3ad4a62132aa29e8d0c31ecc1b5591d515d1eb86955cee65a4053e212cf03`）与说明 PDF。只读 ZIP 成员，不执行包内任何代码。
- [CRESST 数据说明](https://cresst-experiment.org/fileadmin/user_upload/cresst/PDFs/DataDescription_080217.pdf)：TUM40 曝光 29.35 kg-day、75 个 AR 事件，Lise 52.15 kg-day、1949 个 AR 事件。AR 分别为 [0.603,40] 与 [0.307,40] keV。O/Ca/W 分别有 10000 行 cut-survival 表。ER-band 文件与 AR 文件不混用。
- [PICO 非弹性实验论文](https://arxiv.org/html/2301.08993v1)：原文下载成功。CF3I 曝光 3415 kg-day、阈值变化于 7–20 keV；C3F8 两个 run 总曝光 2571 kg-day。该分析的核反冲上限为 100 keV，更高能量缺少声学标定。没有从插图估计接受率，也没有取得充分的数值 nucleation efficiency / run likelihood 来重建官方约束。
- XENON1T 复用已有 hash-pinned 真实 NR binwise likelihood 和响应矩阵，真能量域 [0.875,70.125] keV。此前该发布方法的固定模型基准已有验证；本轮没有把它称作完整事件级 likelihood。
- NIST 的 W/I/F/C/Ca/O 自然同位素质量与丰度通过网页工具核验后转录到源码并保存进 dataset.json。直接下载这些网页返回 403，该失败如实保存在 manifest；不声称有成功保存的 NIST 原始 HTML。网页例：[W](https://physics.nist.gov/cgi-bin/Compositions/stand_alone.pl?ele=W)、[I](https://physics.nist.gov/cgi-bin/Compositions/stand_alone.pl?ele=I)。

## 运动学窗口：最大的实际限制

以下为 vlab=232 km/s，即最大实验室速度 776 km/s。自然同位素混合的下限取所有可达同位素的最小值，不能以主同位素代替完整混合。

| mchi [GeV] | delta [keV] | Xe 最低真反冲 [keV] | I 最低真反冲 [keV] | W 最低真反冲 [keV] |
|---:|---:|---:|---:|---:|
| 1000 | 200 | 33.24 | 36.68 | 21.96 |
| 1000 | 250 | 59.09 | 66.38 | 37.14 |
| 1000 | 300 | 100.89 | 117.52 | 58.59 |
| 1000 | 350 | 180.62 | 252.35 | 88.96 |
| 550 | 343.5 | 248.23 | 运动学不可达 | 94.04 |

因此，1 TeV/350 keV 点的主要信号不在当前 XENON 响应表、PICO 100-keV 分析窗口或 CRESST 40-keV AR 内。**窗口没有覆盖不等于模型通过约束。** CRESST 的 AR 是重建能量窗口，真反冲可以发生迁移；本轮对该迁移作明确情景检查，不由运动学图直接推导完整实验排除。PICO 在 vlab=276 km/s 时对 1 TeV/300 keV 点重新有一点窗口重叠，说明速度假设本身重要。

## 实际计数与外部结果

### CRESST：公开 AR 的保守计数检查已计算

将每种核反冲谱先作能量卷积，再乘该核种在重建能量上的公开 cut-survival，最后乘 kg-day 曝光。没有重复乘选择效率。响应分别测试：理想能量测量、说明书的 baseline Gaussian、sigma=0.5 keV 与 1 keV Gaussian。

说明书只保证 baseline 常数分辨率在低能 O(keV) 的适用性；**本轮没有标定几十 keV 的分辨率，也不将两个更宽 Gaussian 情景称为实验误差范围**。结果因此保留 conditional approximate_recast 标签。

计数界固定使用整套官方 AR，不事后选取空的高能子窗口。把全部事件都允许为信号，未知背景只要求非负。分别由 `P(N<=n|s90)=0.1` 得到保守的单实验 90% 信号计数界：

- TUM40：s90=87.3645。
- Lise：s90=2006.8016。

所有 15 场景和四种响应近似中，预测/计数界最大为 `1.10485e-7`（LZ 接受率 0.5）。接受率降到 0.25 时外部计数加倍，仍很小。因此这些**整 AR 总计数界**没有排除所查点；不等于已经通过 CRESST 的最优区间方法、所有既往高能分析或完整探测器约束。高劈裂点的数值计数为零或极小值，只是这些响应近似和数值精度下的结果，不是给未知高能响应设零。

### PICO：窗口审计 + 可见计数的理想上界

使用 CF3I 3415 kg-day、最宽 [7,100] keV 真反冲窗口，计算未乘效率的事件数。由于真实接受率 <=1、实际阈值可更高，这只能作为已发表分析窗口内的计数上界，**不是效率为 100% 的实验拟合**。

15 场景中的最大理想上界约 0.0017255 个事件；LZ 接受率 0.25 时加倍为约 0.003451。说明本轮选取的条件归一化下，该窗口的信号非常小。C3F8 在所查场景中运动学关闭。没有构造 PICO likelihood、没有读图生成数值限制，正式 constraint_decision 保持 null。

### XENON1T：表内真实项已算，完整约束仍未获验证

同一耦合的氙谱按完整运动学范围积分，表内真反冲折叠公开矩阵，表外真反冲单独计数。

以 vlab=232 km/s 为例，1 TeV/200 keV 点表内预期约 0.01994 个可见事件，但表外真反冲约 0.5602 个，遗漏 NLL 上界约 5.8739，远超预声明的 0.01 容差。1 TeV/350 keV 点表内为零、表外约 3.0475 个，且最坏迁移可能超过公开 likelihood 每 bin 的信号网格。15 场景全部保持 `response_unsupported`，`full_response_nll=null`。不能把表内零预测写成通过 XENON1T。

## 更有检验价值的高能预测

下面是未乘任何 CRESST 曝光、选择或分辨率的 CaWO4 理论反冲率，区间为真能量 120–300 keV；不是探测器可见计数。

| 条件模型 | vlab=232 km/s | vlab=250 km/s | vlab=276 km/s |
|---|---:|---:|---:|
| 1 TeV、delta=350 keV | 0.00105875 | 0.00010203 | 0.00002066 |
| 550 GeV、delta=343.5 keV | 11.1254 | 0.00164776 | 0.00004776 |

单位 events/(kg day)。每列都重新将该模型归一到一个 LZ proxy 事件；在同列内部，各实验共用同一耦合。第二个模型在 776 km/s 截断附近只能依靠很小的氙相空间，需要非常大的归一化；钨有更大的可达相空间，因此产生很大的预测。改变 halo 后，所需耦合发生剧烈变化。**这揭示的是该条件解释对速度尾部的强依赖，不能把表格范围当作置信区间。**

该差异给出明确的后续检验方向：核验覆盖约 90–300 keV 的重靶核反冲数据及对应接受率。不能用只到 40 keV 的公开 AR 或另一个 ER-band 样本来代替；也不能据此推断所有 CRESST 高能资料都未公开。旧理论文章中的高能重分析需另行逐项核验样本、效率和归一化。

## 实现与验证

- `src/dm_discovery/external_o1.py`：新外部研究分支，化合物化学计量、完整自然同位素、常数 O1 率和窗口计算、CRESST 真数据适配、保守计数界。
- `tests/test_external_o1.py`：自然氙归一化与已有 kernel 一致性、轻靶关闭和重靶窗口、化学计量、耦合平方缩放、真实 CRESST 包及 Poisson 反演。
- `benchmarks/lz_external_crosscheck.py`：五个固定点、三种 halo、真实接受率的计数检查与 XENON 表外审计。
- `benchmarks/lz_external_predictions.py`：同一耦合下的候选条件密度、PICO 理想计数上界、高能 CaWO4 理论率。
- 工程验证 319 passed，0 failed，0 skipped；旧 validation/pytest 记录已归档。
- 32 个 rate 比较使用独立三角函数 Helm、独立 Galactic 速度积分及化合物计数归一化；6 个最低速度比较使用独立相对论能动量守恒。
- rate 容差预先设相对 2e-7 + 绝对 1e-24，最大相对差 `6.68e-15`。NR/相对论最低速度相对容差 5e-5，最大差 `2.46e-6`。
- 120 对 CRESST 粗细积分全部通过相对 0.003 + 绝对 1e-8 容差；最大绝对差 `7.20e-14` 个事件。极小尾部的相对误差可很大，应结合绝对容差；不能把它解释为探测器精度。
- 额外 15 场景的 32/64 阶积分与 LZ 单事件归一化检查全部通过。
- 上述验证共享 Helm/SHM/NIST 假设，是数学与数值验证，不是独立核多体或实验响应验证。

固定结构 1 个；物理参数点 5 个；halo 场景 15 个；没有新优化拟合、DE 扫描、toys 或 LLM 调用。主脚本及补充脚本按循环记录可核算为 407 次向量率函数调用（不含单测），另有 32 次独立标量率参考和 6 次独立运动学参考；次数不等于独立模型数。

研究 evaluator 新版本 `external-heavy-target-o1-helm-1.0.0`，仅用于本轮新目录，不读取旧缓存。旧 ModelSpec evaluator 未改变。source hash `7ca4b328ed756558438ecba3ecbca0c67f374f9a5248bf6c9c4eeb55bf734329`；dataset hash `8535240952880de5f8c999b885b475e9492b9d511309ca0ad0e6bbc2f7cbe464`。benchmark 脚本另保存副本和文件 hash。

## 产物与下一步

- `benchmarks/lz_external_crosscheck_20260923/`：protocol、源快照、真实观测计数、全部固定点、独立基准和积分收敛记录。
- `benchmarks/lz_external_predictions_20260923/`：高能外推预测及理想计数上界，明确未乘实验接受率。
- `benchmarks/lz_external_figures_20260923/`：实际窗口对照图和 halo 条件预测图。

下一项最有价值的工作是**核验 CRESST/其他钨靶高能 NR 样本及响应，或取得氙实验高能响应**，然后先检验这些固定点。当前不应继续用表外响应缺失的低能 likelihood 给新 amplitude 搜索模型排序，也不应宣称这些点已通过全部外部实验。

可执行的有界重跑命令（输出目录必须不存在）：

```sh
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
.venv/bin/python benchmarks/lz_external_crosscheck.py \
  --output benchmarks/lz_external_crosscheck_next
```

所有结果 `global_pvalue=null`、`all_constraints_satisfied=null`，没有将官方发布值当作新的独立数据重复计入。
