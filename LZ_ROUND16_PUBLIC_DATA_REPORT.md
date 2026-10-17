# 第十六轮：使用已发布数据继续推进

2026-09-22。沿用 dm_discovery，未改动 theory、matching、核响应、旧搜索或 modified-gravity 工程。原始 HEPData v1 与历史产物保留。本轮没有新建实验响应或背景 PDF，没有开始 amplitude 搜索。

## 本轮实际交付

| 工作 | 结果 | 证据与边界 |
|---|---|---|
| 官方结果表适配 | 导入 43 张表、575 个参数点；保留原始列名、数值、表 DOI、行号和文件 hash | `src/dm_discovery/lz_published_results.py`；是发布结果查询，不是 likelihood 重建 |
| 固定模型参考 | 支持精确 table/mass/delta 查询；没有发布的点返回 `not_tabulated` | `fixed_model_reference_queries.json`；不插值，不换算 coupling，不返回约束 pass/fail |
| 三样本事件展示 | 1710/66/55 个真实坐标全部画出；标出已知候选的坐标匹配 | `observations.png`；没有用 S1/S2 自行赋予每个事件 NR 能量 |
| 计数 likelihood 压力测试 | 四套假设、每套六个固定信号点加一个自由拟合 | 28 次拟合中 27 次通过严格收敛；一组仍标记待复核 |
| 数值失败复核 | 失败点再作一次有界 warm start，并作独立 least_squares 检查 | NLL 一致，但严格梯度残差仍未达标，不把失败改成成功 |
| 后续数据接口 | 复用第十五轮 `SelectedResponse`、`ExperimentSpec` 与二维入口 | 响应、背景模板和完整辅助参数仍待补充；新 release 需明确版本审计 |

## 当前公开结果怎么用

来源是已经下载并核验 SHA 的 [HEPData v1](https://www.hepdata.net/record/ins3199115?version=1)，DOI `10.17182/hepdata.182472.v1`，包 SHA256 为 `c1191aea9ee7935ca1e7a13368227dea8710f5b3bb0433007f88f886073bc91c`。本轮对固定的本地 v1 包执行解析，不声称重新检查了是否有更新版本。

例如 O01s 在 mass=1000 GeV、delta=350 keV 的原生表值：Upper Limit=0.14、Lower Limit=0.04、Local Significance=3.3。这只是原表转录，不是我们的拟合、显著性或 coupling 换算。Native convention 未核对转换前，不能把该数值与项目中的 GeV^-2 coupling 直接比较。

O01s 的 mass=400 GeV、delta=350 keV，以及 delta=100 keV 的查询明确返回缺失。此前近似搜索的 mass=549.6 GeV、delta=343.5 keV 也不是发布表上的点。不能填补缺格或借用邻近点的显著性。发布表与事件来自同一批 LZ 数据，不能作为两个独立 likelihood 相乘。

本适配器 `inference_tier=null`、`status=published_reference_only`，因为它没有进行推断。引用官方数字不等于 `official_reproduction`。

## 真实计数敏感性

预先保存协议：固定 selected science signal yield 网格 `[0,1,10,100,300,600]`；每套假设再做一次自由强度拟合；每次最多 1600 次统计目标调用、500 次迭代；KKT 容差 `2e-5`。改变的是 13 个背景 Gaussian 辅助参数的协方差，不改变真实事件或中子 tagging 输入。

四套假设为原始误差、背景标准差乘 0.5、背景标准差乘 2、背景间统一相关系数 0.5。后三者是人为压力测试，不能作为测得的不确定度分布或完整系统误差包络。

| 假设 | 最佳 selected science signal yield | 零信号相对最优点 Delta NLL | yield=600 的 Delta NLL | 状态 |
|---|---:|---:|---:|---|
| 原始独立背景误差 | 3.8002 | 0.00026025 | 6.3997 | 全部通过 |
| 背景标准差乘 2 | 3.8516 | 0.00007009 | 1.6791 | 全部通过 |
| 背景相关系数 0.5 | 32.9519 | 0.02155354 | 6.4563 | 全部通过 |
| 背景标准差乘 0.5 | 不作完整曲线结论 | 不发布接受值 | 不发布接受值 | 固定零信号点未过 KKT |

各曲线只减去自身假设下的最小 NLL；不同辅助协方差的绝对 NLL 不能直接比较。这些数字说明：总计数拟合受背景假设影响，而且完全没有候选坐标的形状信息。最佳强度不能解释为测到了相应数量的 DM 事件。没有从本轮曲线生成置信区间、局部显著性或全局显著性，所有 `global_pvalue=null`。

初次 28 次拟合共 3124 次统计目标评估。27 次通过；半误差零信号点 KKT 残差 `6.0782e-5`，高于 `2e-5`。额外一次 warm start 共 69 次评估，残差降为 `2.3707e-5`，仍不达标。独立参考使用 Poisson deviance 残差、softmax 中子分流及 least_squares，报告 `nfev=6`（该数值不等于所有有限差分函数调用数）；与重试的 NLL 绝对差为 `4.4409e-14`，小于预设 `5e-6`。因此目标值一致性已验证，生产优化器的严格收敛状态仍保留 `review_required`。没有放宽容差或将数值失败视为物理排除。

## 验证、产物与计数

- 全工程验证：314 passed，0 failed，0 skipped。新增 6 项检查官方固定点、缺失网格、轴语义、不可变查询及新版本拒绝机制。
- 独立结构搜索数 0；物理 evaluator 调用数 0；toys 0；LLM 调用 0。
- 首次生产拟合 28；额外生产重试 1；独立参考拟合 1，分别留档。
- 统计引擎保持 `experiment-poisson-shared-transfer-1.0.0`；未修改物理或似然公式。数据适配器版本 `lz-published-results-v1.0.0`。
- 当前 source hash：`43f74e7acd5325dca1de17ea0d3c186684430a8116cb284174d72ffb917f7017`。benchmark 脚本另随产物保存，因为工程 source hash 不覆盖 benchmarks。
- `benchmarks/lz_public_workbench_20260922/`：完整协议、43 张表、真实事件、28 次拟合、源代码快照与 hash 清单；总体状态 `review_required`。
- `benchmarks/lz_count_stress_recheck_20260922/`：原失败点、单次重试、独立参考和预声明容差；仍 `review_required`。
- `benchmarks/lz_public_workbench_figures_20260922/`：修正图下注释排版后的三张图及生成脚本；不重做拟合，不覆盖旧图。
- 之前 validation 日志保存于 `logs/before_lz_public_workbench_20260922T235617Z/`。

## 接下来怎么接

现在可以查阅官方固定模型结果、查看真实事件、评估降维计数项，并开发上游 amplitude 到反冲谱的契约。还不能用这套总计数项评价高能候选的形状或声称某个 amplitude 模型解释了事件。

下一项科学工作仍是取得或独立建立有校准依据的信号响应和背景模板，先在预先选定的固定模型上比较官方结果，再接入模型搜索。新模板仍走 `RecoilPrediction → SelectedResponse → ExperimentLikelihood`。仅发布了更多限制曲线而没有响应/PDF 时，不自动把二维入口升级为可用。

可以重跑本轮有界检查（输出目录必须不存在；预计仍如实返回待复核状态）：

```sh
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
.venv/bin/python benchmarks/lz_public_data_workbench.py \
  --output benchmarks/lz_public_workbench_next
```

也可直接查询现有发布表：

```sh
.venv/bin/python - <<'PY'
from dm_discovery.lz_experiment import DEFAULT_ARCHIVE
from dm_discovery.lz_published_results import load_published_results, lookup_result
print(lookup_result(load_published_results(DEFAULT_ARCHIVE), 'O01s', 1000, 350))
PY
```
