# 第十二轮：围绕248keV候选事件继续理论分析

日期：2026-09-17。已执行一次有界粗扫和一次定向细扫，均为
**approximate_recast**。完整LZ数据不再是这条近似研究路径的启动条件。
论文报告的中心能量为248keV，本文将其作为“假设来自DM的候选事件”，
没有把它当成已确认的暗物质信号。

| 工作 | 本轮实际完成 | 证据 | 仍缺什么 |
|---|---|---|---|
| 利用候选事件给模型评分 | 接通假设单个事件归属于信号的能量似然；扫描两种能量展宽、两种常数接受率、两个静态SHM情景 | `src/dm_discovery/lz_recast.py`、两次运行的`protocol.json`与`grid.csv` | 实测能量相关接受率、完整S1/S2响应、背景与三样本统计模型 |
| 高能自然氙O1前向链 | 九种同位素、LO弹性/吸能非弹性O1、现象学Helm形状 | 独立基准`benchmarks/round12_recast_physics_20260917` | 高q核结构精度；本轮未把Helm当作LZ的DMFormFactor复现 |
| 固定Higgsino基准 | 1.08TeV、树级Z交换固定耦合，质量劈裂参与扫描 | 两轮`grid.csv`中`fixed_thermal_higgsino` | 完整电弱Lagrangian编译、neutralino混合与独立丰度计算 |
| 太阳俘获/IceCube | 按模型和halo适用范围计算文献约束状态，参与筛选 | `constraint_ledger.json`、`constraint_aware_best.json` | 独立俘获/热化/湮灭求解；其他质量和通用O1的约束 |
| XENON1T | 读取版本固定的官方SI90%限制表，对弹性等质子中子耦合SHM点比较截面 | 同上；原始限制表随运行复制并记录hash | 高能非弹性和其他p/n比例的实验重解释；未构造联合似然 |
| 完整数据接口 | `official_bundle`和路径参数已留出；缺文件或未验证适配器会明确报错 | `observation_backend`及对应测试 | 将来发布包的实际适配与固定模型复现 |
| 旧结果保留 | 两轮使用全新目录，不读写旧缓存；旧验证日志已备份 | `logs/round12_prior_state_20260917`、交付manifest | 无历史结果覆盖 |

## 得到的物理结果

固定1.08TeV纯Higgsino、基准SHM的近似最佳劈裂为350–352.5keV；
使用v_lab=276km/s的静态敏感性情景时，最佳网格点移至385–387.5keV。
这些是四组响应假设下的网格最佳点范围，**不是置信区间**。
细扫步长为2.5keV，质量固定；未宣称连续或全模型空间的最优解。

| v_lab | 假设接受率 | 高斯宽度/keV | 最佳delta/keV | ROI内预期信号数 |
|---|---:|---:|---:|---:|
| 232km/s | 0.5 | 23 | 350 | 1.01246 |
| 232km/s | 1.0 | 23 | 352.5 | 1.05170 |
| 232km/s | 0.5 | 32.5269 | 350 | 1.01169 |
| 232km/s | 1.0 | 32.5269 | 352.5 | 1.07426 |
| 276km/s | 0.5 | 23 | 385 | 0.76139 |
| 276km/s | 1.0 | 23 | 387.5 | 0.85164 |
| 276km/s | 0.5 | 32.5269 | 385 | 0.79357 |
| 276km/s | 1.0 | 32.5269 | 387.5 | 0.92530 |

但这些Higgsino解释均被本轮接入的文献太阳俘获约束排除，**条件是接受该论文
对纯热Higgsino、全部DM丰度、太阳成分、湮灭和热化的假设**。
该文在1.08TeV得到delta>566keV；这里是应用已发表的理论约束，
并没有独立重算太阳俘获。[来源：2609.02775v1](https://arxiv.org/html/2609.02775v1)。

另外，直接由运动学得到，在两个指定halo情景下，自然氙能够发生任何吸能散射的
最大delta分别为379.53和423.79keV。因此在这些假设内，即使改变常数接受率，
也无法与566keV以上的区间重叠。这个结论不依赖是否刚好取到了最佳网格点，
但不能外推到任意高速halo尾或其他DM模型。

![近似Higgsino拟合与条件外部约束](benchmarks/lz_round12_delivery_20260917/lz_higgsino_constraint.png)

自由耦合的非弹性O1在该简化模型下可以产生有限评分。这些点的湮灭、
媒介粒子、丰度历史与UV有效性尚未指定；**不能直接套用纯Higgsino的太阳约束，
也不能据此称它们已通过全部约束**。粗扫中的部分最佳点位于质量上边界，
改变展宽假设也会改变最佳质量或p/n比例；单事件不支持确定这些参数。
自由强度的最大似然预期计数总是1，这是条件似然的解析性质，不能当作独立成功。

XENON1T限制曲线仅对基准halo下的弹性等p/n耦合点适用。本轮这20个响应情景点
的拟合截面低于该限制；它们仍因248keV谱形评分很差而不优先。
例如10000GeV弹性O1的NLL为12.405，而同一响应/halo的粗扫最佳O1为5.263。
两者差值只用于当前假设下的描述性排序，没有换算成显著性。
非弹性点和非等p/n点返回`not_applicable`；改变地球速度后返回`unsupported`。
没有把旧弹性限制曲线强套成非弹性排除线。
[XENON1T原文的halo与SI范围](https://arxiv.org/pdf/1805.12562)。

## 方法与验证

评分明确使用

`NLL = N_ROI - log(lambda(E_observed=248keV))`。

它以“恰有一个归属于DM的候选事件”为条件，未拟合其余实验事件和背景。
采用实测公开的事件中心值与2.84tonne-year曝光；高斯展宽、常数接受率以及
5.4–269.9keV标量观测窗是明示的近似。没有从图中反推实验接受率，
没有把官方S1/S2高能侧带改写成空的反冲能量bin，也没有使用官方显著性反造似然。
类似的单候选事件近似有理论文献先例，但本轮不是其完整复现。
[LZ原文](https://arxiv.org/html/2609.02823v1)、
[Fan与Reece的近似分析](https://arxiv.org/pdf/2609.01504v2)。

独立参考另写了正弦/余弦Helm函数、Galactic-frame速度积分、原子数占比归一化、
单位换算和自适应能量积分，没有用被测率函数生成参考答案。
率容差预先声明为相对2e-7加绝对1e-24；积分容差为相对0.003加绝对1e-25。
30个逐点率比较全部通过，最大相对误差8.3335e-15；
12个积分比较全部通过，最大相对误差5.1243e-6。
这检验的是共同Helm/SHM/NIST假设下的独立数值实现，不能代表核多体或实验验证。

两轮所有点均额外比较0.5与0.25keV积分网格，预先声明相对容差0.01：
最大计数相对差3.6899e-5，最大事件强度相对差5.5409e-6，数值失败为0。
核响应未取绝对值或任意裁零；只有运动学确实无支持时才记为不可达。
现有完整工程测试为**263passed**，独立物理基准另外保存；测试总数没有代替物理验证。

## 实际运行与计数

已执行：

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python benchmarks/round12_recast_physics.py --output benchmarks/round12_recast_physics_20260917
.venv/bin/python -m dm_discovery lz-event-recast --config configs/lz_event_recast.yaml --output benchmarks/lz_round12_event_recast_20260917
.venv/bin/python -m dm_discovery lz-event-recast --config configs/lz_event_recast_thermal_refinement.yaml --output benchmarks/lz_round12_thermal_refinement_20260917
.venv/bin/python benchmarks/round12_recast_report.py --coarse benchmarks/lz_round12_event_recast_20260917 --refined benchmarks/lz_round12_thermal_refinement_20260917 --output benchmarks/lz_round12_delivery_20260917
```

| 计数 | 粗扫 | 定向细扫 | 两次执行合计 |
|---|---:|---:|---:|
| 参数/模型假设/halo组合 | 286 | 198 | 484（含重复，去重466） |
| 前向调用（含粗/细积分） | 572 | 396 | 968 |
| 有限似然评分 | 540 | 636 | 1176（去重1116） |
| 自由归一化解析拟合 | 472 | 424 | 896 |
| 含四种响应情景的记录行 | 1144 | 792 | 1936 |
| 数值失败 | 0 | 0 | 0 |
| toys / LLM调用 | 0 / 0 | 0 / 0 | 0 / 0 |

只有一个NR算符O1，涉及弹性和吸能非弹性两种运动学分支；
两种p/n模式和固定Higgsino基准属于三种假设，不是成百上千个独立理论。
第二次扫描依据第一次结果细化了网格，未进行该搜索策略的统计校准。
两轮`global_pvalue=null`；没有借用旧随机搜索的校准。

研究evaluator为`lz-one-candidate-helm-recast-1.0.0`；旧低能evaluator仍为0.4.0。
source hash为`057722f687cdfcd6528121da1bbe6d69f479de70b23c112e97f0212e550faee8`；
两轮dataset hash均为`246961405d5e5b5e9946edf0e3345572ca662cff044de33299e9603c299409bf`，
配置hash不同。原始输入、协议、配置、源码快照、网格、约束台账和图均已保存。

## 后续入口

最值得推进的是把未指定湮灭性质的非弹性O1落实为一个具体媒介模型，
据此计算它真正适用的太阳、间接探测与碰撞机约束，并测试谱形对响应假设的敏感性。
一个有动机的候选是非弹性暗光子媒介模型；目前还没有实现该模型或证明其可行。
完整LZ发布包到位后，通过单独的`official_bundle`入口接入。
数据字段、适配边界和当前统计含义见
[接口说明](docs/LZ_RECAST_AND_FULL_DATA_INTERFACE.md)。

可重新执行细扫的命令如下；时间戳创建新输出目录，历史结果不会被覆盖：

```sh
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
.venv/bin/python -m dm_discovery lz-event-recast \
  --config configs/lz_event_recast_thermal_refinement.yaml \
  --output "benchmarks/lz_thermal_rerun_$(date -u +%Y%m%dT%H%M%SZ)"
```

若以后修改了源码或测试，先重新执行上面的`validate`命令。
旧`LZ_CURRENT_STATUS.md`作为第9–11轮交付的已哈希文件保留；本报告为新增的当前研究入口。
