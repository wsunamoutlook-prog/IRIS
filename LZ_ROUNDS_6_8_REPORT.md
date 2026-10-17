# 第六至八轮：以 LZ 248 keV 事件为核心

日期：2026-09-14。延续现有 dm_discovery；本次连续完成三轮有限工作。研究优先级记录在 [LZ_EVENT_RESEARCH_PROGRAM.md](LZ_EVENT_RESEARCH_PROGRAM.md)。

| 轮次 | 已执行的工作 | 实际结果 | 尚未完成的连接 |
|---|---|---|---|
| 6：LZ 来源与输入 | 更新原文/发布入口；提取单事件观测元数据、NEST 参数和补充表；核查四篇已有解释的作者摘要 | 单事件 S1c/S2c/时间可追溯；33 个 NEST 参数可机器读取；完整 HEPData 包仍未取得 | 没有完整 science/veto 事件及背景 PDF；没有可直接使用的官方联合响应 |
| 7：事件可达性 | 精确相对论运动学与现有 NR 公式比较；质量/分裂/速度条件检查；比较 S8 破折号标记 | 1323 点比较通过；189 个端点能量守恒检查通过；96 个 S8 标记一致（24 个独立 mass/splitting 组合） | 运动学可达不等于能够拟合；没有重算 S8 显著性 |
| 8：事件能区核响应 | 在独立参考程序中计算 7 种氙同位素、两套密度、12 个能量点 | 14 次外部调用、168 行 W 输出、2520 个耦合/算子组合；有限内部检查通过 | 高 q 外部精度与 LZ 核输入匹配仍未验证；没有 detector convolution 或 LZ 拟合 |

## 第六轮：有哪些真正的 LZ 输入

重新核验 [LZ 正文及补充材料 v1](https://arxiv.org/html/2609.02823v1)。论文报告的是高能核反冲候选事件；[摘要](https://arxiv.org/abs/2609.02823)给出约 248 keV、局部最高 3.4σ、全局 2.6σ。后两者是合作组结果，本项目未重算。

单事件公开元数据已绑定正文段落 `S0.SS0.SSS0.Px4.p5.1` 与实际 HTML 哈希：

- S1c=540.1 phd，S2c=9268 phd；
- 时间 2023-06-16 21:22:39 UTC；
- 核反冲重建能量 248 keV，统计和系统不确定度各 23 keV。

文件：`benchmarks/lz_round7_kinematics_20260914/event_anchor.json`。未把两个误差合成一个未经验证的高斯 likelihood，未推断周围能区为零事件。

本轮提取正文和补充材料中的 9 张数据表及 6 个表格式公式，保留单元格 rowspan/colspan、表 ID；其中 S3/S4/S5 的 **33 个 NEST 参数**另存为 CSV。之前笼统写“调参值未取得”需要细化：**参数值在论文补充表中已公开；尚缺可运行且验证过的完整 detector/selection 链**。论文 NEST v2.4.5 引用的实际链接是 [v2.4.5beta release](https://github.com/NESTCollaboration/nest/releases/tag/v2.4.5beta)，不是我们已安装并验证过的运行环境。

真实网络留档：arXiv 正文/摘要和四篇理论作者摘要返回 200；LZ 首页与 HEPData record 返回 403；HEPData DOI 返回 404。最初沙箱 DNS 请求未成功，之后经授权的公开只读网络请求完成；两批日志均保留。没有绕过访问控制，也没有把错误页面当成数据。详见 `data/lz_round6_sources_20260914_network/manifest.json`。

明确取得的层级为**论文元数据及参数**，不是完整事件级数据发布。science、prompt veto、delayed veto 的完整坐标、各背景 PDF、共享 nuisance 的辅助输入、效率与迁移仍需取得/验证。背景总数与参数表不能补出二维 PDF。

### 已有解释与研究切入点

本轮做的是作者摘要层的初步查重，未冒充全面文献复核：

| 作者公开论文 | 已涉及的方向 | 对本项目的影响 |
|---|---|---|
| [Di Mauro, 2609.02608v2](https://arxiv.org/abs/2609.02608v2) | 运动学边界、非弹性 pseudo-Dirac/Higgsino、遗迹与间接约束 | 单纯提出非弹性解释已有明显重叠 |
| [Borah 等, 2609.07800](https://arxiv.org/abs/2609.07800) | 非弹性 singlet-doublet 和更完整粒子模型 | 仅加入 SM 场与 splitting 不足以确立创新 |
| [Heikinheimo / Zimmermann, 2609.11600](https://arxiv.org/abs/2609.11600) | 宇宙线加速与 O6/O10 动量相关谱 | 本项目当前 halo/运动学不支持把此机制直接加入搜索；摘要关于“零背景”的措辞不作为数据 |
| [Lou / Lu, 2609.01592](https://arxiv.org/abs/2609.01592) | 吸收机制并讨论 KamLAND 张力 | 当前不是吸收/核 breakup 引擎；其侧带和约束结论须独立核查 |

拟定研究切入点是：**在同一 LZ 输入和统计框架下，比较候选解释对核响应、探测器与 halo 假设的稳定性**。这只是待验证的方向，未确认文献空缺、未声称已有新物理发现。

## 第七轮：SM 示例与 LZ 事件的联系

NR 运动学使用
`vmin = abs(mA ER / mu + delta) / sqrt(2 mA ER)`。
独立参考从靶核静止系的精确四动量守恒出发，对最终 DM 质量 mχ+δ 施加 on-shell 条件，数值求 `abs(cos(theta))=1`，不复用生产 NR vmin 公式生成答案。

范围：9 种氙同位素，225/248/271 keV 三个敏感性锚点，7 个质量和 7 个 splitting。225/271 只用于敏感性检查，不是由观测误差构造的置信区间。运行前容差是相对 5×10⁻⁵ 加绝对 10⁻³ km/s；1323 个点最大相对差 3.00206×10⁻⁵、最大绝对差 0.0141629 km/s，全部通过各点容差。这检查的是声明点的 NR 近似，并不验证高 q 核结构或探测器。

248 keV 对应 q≈0.2392–0.2506 GeV，远超当前生产率引擎的默认 q≤0.1 GeV 范围。本轮实际调用该率引擎仍返回 `outside_validity`，没有扩大能区上限使其静默运行。

| 条件性实验室最大速度 | 248 keV 弹性散射的最小 DM 质量（随氙同位素） |
|---|---:|
| 776 km/s | 77.08–78.36 GeV |
| 794 km/s | 74.21–75.53 GeV |
| 820 km/s | 70.42–71.77 GeV |

这些是速度上限假设下的运动学边界，**不是 LZ 排除限**。本轮没有建立 LZ 的实际逐日 livetime 与 halo 时间积分；事件时间已取得，时间权重尚未取得。

当前默认 d5 Higgs portal 点 mχ=56.0516 GeV，在默认 776 km/s 上限下最高氙弹性反冲约 **165.28 keV**。它不支持名义上的 248 keV 反冲。因此该点调整为 SM 链的验证对照，而不是核心 LZ 候选。更大质量的 portal 在运动学上可能可达，仍需比较低/高能谱与其他约束；本轮没有排除整个模型族。

S8 的 96 项（4 个 interaction 标签重复覆盖 24 个 mass/splitting 组合）只比较“有数值/破折号”的运动学标记，在明确的 794 km/s 条件下全部一致。表中 sigma 原值仅作为来源元数据保留，**并未重建或计算官方显著性**。

## 第八轮：真正推进到事件对应的动量

复用上一轮已固定的 dmscatter 作者代码与提高输出精度的副本，保留内核及 GCN/JJ55 原始核密度。仅在这个外部参考里计算 1e-6、5.4、20、38、75、100、150、200、225、248、269.9、300 keV 的核响应；1e-6 是近零归一化点，300 keV 是迁移尾部相关的理论诊断点，均不是新 LZ 选择边界。

逐点输出含 O1/O4/O6/O10/O11，cp=cn、cp=−cn、proton-only 三类指定耦合。核子算子组合采用现有解析公式，**不是新增的独立 matching 验证**。本轮 2520 个指定组合没有负 A0；这不证明所有相消方向均可靠，也不修复旧多项式归档的负响应。

同为 cp=cn，在 248 keV，JJ55/GCN 的响应比：

| 同位素 | O1 / O11 | O4 | O6 / O10 |
|---|---:|---:|---:|
| Xe129 | 1.01667 | 0.79399 | 0.83468 |
| Xe131 | 1.13032 | 0.86481 | 0.92074 |

这是两套核输入之间的差异，不能解释为统计误差条或实验优劣排名。它说明在事件能区，仅更换核模型就会影响候选模型的率与耦合推断，值得纳入后续比较。

天然氙覆盖必须按通道分开：

- **M / O1 / O11：**缺 Xe124、Xe126 密度，合计原子丰度 0.001842。保持缺失/null，未填零、未重归一化七种同位素。
- **基态弹性一体 Σ / O4 / O6 / O10：**Xe129/131 可直接计算；其余 J=0 同位素由角动量选择定则给出严格零，属于有物理依据的零。本轮亦对有密度的五种 J=0 同位素实际检查其 Σ 输出全零。此结论不推广到核激发、任意响应或任意非弹性核过程。

24 个内部检查覆盖近零核子数归一化和 J=0 选择定则。上一轮 Si29 外部参考通过不能自动证明这里的高 q Xe 精度；GCN/JJ55 也不是已确认与 LZ 修改版一致的输入。宏观两体 NR 运动学通过，也不等于六种相对论核子模板在高 q 的截断误差已经验证：事件处 q/mN 约 0.26，必须另检验所保留的振幅阶数。生产后端、缓存和适用域均未替换。

## 交付、验证与下一步

新增四个可执行脚本：`lz_source_audit.py`、`lz_event_kinematics.py`、`lz_highq_nuclear.py`、`lz_event_figures.py`；位置均为 `benchmarks/`。另有版本化来源、逐点 CSV、运行 ledger、参数/事件元数据、能力差异表、资料清单和科学图。

![LZ 事件运动学与核模型对照](</Users/sunwenrong/Desktop/AI WIMP/dm_discovery/benchmarks/lz_rounds6_8_delivery_20260914/lz_event_diagnostics.png>)

图中质量曲线是直接计算的运动学函数，右图是核模型比值；没有拟合的数据点或虚构零事件侧带。最初绘图封装误传质量数组给只支持标量质量的既有函数，已改为逐个标量调用；这是绘图适配修正，未改生产物理函数。

新增拟合、toys、LLM 调用均为 **0**。所有计算按 `synthetic_test` 存档，并进一步标注 `paper_anchored_kinematics_not_likelihood` 或 `LZ_energy_nuclear_theory_diagnostic`；不是 LZ approximate_recast，也不是 official_reproduction。`global_pvalue=null`。

现有核心仍为 `deterministic-evaluator-0.4.0`；核心哈希未变。第五轮及核响应续作的冻结交付另做哈希核验；没有覆盖历史报告和结果。未以重跑全套核心测试代替本轮直接物理比较。

最重要的下一项是把**已公开参数与实际 NEST 实现/校准基准连通，并取得官方事件、背景和响应发布包**；随后优先固定一个非弹性 O1 与一个自旋通道做 LZ 前向复现。具体状态见 `benchmarks/lz_rounds6_8_delivery_20260914/lz_input_inventory.json`。

以下命令可在当前本机直接重跑有限的事件运动学检查，保留本轮产物：

```sh
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
.venv/bin/python benchmarks/lz_event_kinematics.py --output benchmarks/lz_event_kinematics_next
```

外部高 q 参考重跑命令：

```sh
.venv/bin/python benchmarks/lz_highq_nuclear.py --output benchmarks/lz_highq_nuclear_next
```

两者均要求新输出目录。此时还不能执行真正的 LZ 事件拟合；命令成功也不能解除数据/探测器/统计门槛。
