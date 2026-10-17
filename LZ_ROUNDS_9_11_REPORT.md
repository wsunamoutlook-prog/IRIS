# LZ 第九至十一轮：NEST、固定模型前向链与联合拟合准入

工作目录已确认：`/Users/sunwenrong/Desktop/AI WIMP/dm_discovery`。2026-09-14。
本轮沿用现有项目。生产 evaluator 仍为 `deterministic-evaluator-0.4.0`，源码 hash
`7fd6aa98e2378f671328454fd8450639a285e2ba46ac7bb3533cfb7642b387a7`。

| 此前待补功能 | 实际核查 | 本轮结果 | 源码、测试和产物 | 剩余阻塞 |
|---|---|---|---|---|
| NEST 33 个参数实际运行 | 此前只有提取值；论文链接的 tag 内有旧 LZ 配置，默认代码未完整包含文中的两项修正 | 固定原始源码和依赖、离线编译；12+3 NR、10 ER、8 ER 涨落参数接入并运行 | `benchmarks/nest_lz_means.cpp`、`lz_nest_response.py`；`lz_round9_nest_means_verified_20260914` | 完成平均产额和 ER sigma 函数；没有完整随机响应或实测校准验证 |
| LZ 发布包 | 此前未取得完整载荷 | 重查原文所指公共入口并留档；未取得数据 | `data/lz_round9_nest_20260914/manifest.json` | LZ 页面 403；HEPData 跳登录页后 403；DOI 404。不能据此推断包内到底有什么 |
| 高能固定 O1/O4 模型 | 此前仅有运动学和若干核响应点 | 两个固定 NR 模型，七种可用同位素、两种核模型、三种静态 halo；连到 NEST 平均 S1/S2 | `benchmarks/lz_fixed_model_forward.py`；`lz_round10_fixed_forward_verified_20260914` | 未施加实验效率；O1 完整天然氙仍缺 124/126；高 q 核精度未认证 |
| 独立完整率比较 | 已有低能作者参考率基准；不能直接延用为高能验证 | 对 Xe129/131、GCN/JJ55 的 24 个 O4 高能率点，比对外部完整率路径 | `independent_O4_rate_check.csv` | 验证适配器/归一化/halo 积分；共享核密度，不是独立核多体或实验验证 |
| 三样本共享 nuisance 似然 | 已有联合分箱似然；单样本 extended PDF helper 也已实现，不能说从零缺失 | 用已存在 helper 检查三样本数学组合；新增实际输入准入检查，正确返回 blocked | `benchmarks/lz_likelihood_readiness.py`；`lz_round11_readiness_20260914` | LZ 的事件/PDF/标记转移函数未取得或未接入；没有真实三样本拟合 |

**第九轮：响应链执行到了哪一层。**

原始 NEST commit 为 `19bc9bc063c62961d2f190beec2db16a9e279aa1`，ZIP SHA256 为
`2566ec3602c8f656ca23814d88f208769fcb61760823c2d0598ac543a40c26dc`。
GCEM 固定为 v1.13.1；原始文件逐一与 ZIP 核对。AppleClang 14.0.3 离线构建
NESTCore；没有全局安装或修改 vendor 源码。构建命令和约定见
[LZ_NEST_BUILD.md](docs/LZ_NEST_BUILD.md)。

适配器按每个能量调用 `GetYieldNR`，将论文给出的高能 p(E) 传入；ER 产额调用
`GetYieldBetaGR`，两项 skew Gaussian 通过 `RecombOmegaER` override 实现。
它是“固定版本 NEST + 论文公式适配器”，不是声称原版 tag 已原样完成所有内容。
旧 `LZ_WS2024.hh` 的校准和选择不能冒充 2026 发布文件。

结果范围：NR 0.5–300 keV，ER 1–300 keV，显式 Xe129/131，场 97 V/cm；密度
2.90/2.95 g/cm³ 为条件假设，OldW=true。236 个请求、944 项逐点数值比较通过。
预先声明产额容差为 `1e-8 + 1e-10*|reference|`；最大相对误差
`5.0942e-16`。ER sigma 函数绝对容差 `1e-13`，最大误差 `4.1633e-17`。
Python 公式和 C++ NEST 独立实现同一模型；这不是独立实验校准。
NR Nq 上输出的 ER sigma 仅用于函数检查，不是 NR 涨落模型。

在 248 keV、Xe129、密度 2.90 的条件点，p=0.54124253：平均电子数 303.506，
固定 p=0.5 时为 381.667，相差 −20.48%；平均 S1c=501.59、S2c=10470.96 phd。
这些数值是曲线坐标，不是该实测事件的拟合或概率。没有从均值制造 NR band、
接受率、能量似然或显著性。没有执行随机 GetQuanta/GetS1/GetS2。

失败也保留：初始驱动的类名/namespace 编译错误留档；第二版的 ER 0.5 keV
给出负的原始光子产额，而 NEST 原例程裁成零。此点明确未通过，旧输出未改写。
现适配器拒绝 ER<1 keV；这是本地验证范围，不是测得的探测阈值。三个越界/未知模型拒绝检查通过。

**第十轮：两个固定高能模型。**

模型固定为：O1 非弹性，mχ=1000 GeV、δ=+300 keV；O4 弹性，mχ=1000 GeV。
均取 cp=cn=10⁻⁷ GeV⁻²，不拟合强度。O1 是常数非对角振幅的领先 NR 分支，
暗态跃迁时原子核保持基态；没有把一般非弹性算符都视为替换 vmin 即可。

采用先前固定的作者 dmscatter/GCN/JJ55 输入，直接在 2–300 keV 的 154 个点计算，
没有插值旧低能 W 表。最终一次完整运行有 18 次外部核/率调用和 1078 个 NEST
平均产额请求，得到 12936 行同位素×模型×halo×能量组合。三种 halo 固定
ρ=.3 GeV/cm³、v0=220、vesc=544、vlab=232/250/276 km/s；不等同于 LZ 的时间加权。

O4 的 J=0 同位素通过基态弹性单体选择定则为零，故此限定响应的天然氙同位素
覆盖完整。O1 缺 Xe124/126 M 密度，天然氙总率保留 null，另列已知同位素的原始
权重和；不填零、不重新归一化。GCN/JJ55 均不是已经核实的 LZ 修改版密度。

外部完整 O4 率比较的第一版出现最高 1.9047% 差异。源码定位到 halo 约定：
dmscatter `eventrate.f90` 调用的是 `distributions.f90:sshm`，其 Galactic 分布
正比于 `[exp(-u²/v0²)-exp(-vesc²/v0²)] Θ(vesc-u)`，而主程序用硬截断 SHM。
用独立 Galactic-frame 径向/角向积分实现该参考分布后，24 点最大相对误差
为 `1.5137e-9`，通过 `1e-16 + 1e-4*|reference|` 容差；没有扩大容差来消除差异。
验证时还显式保持外部程序的单位约定和 Nt 初始化顺序，生产谱仍用 NIST 原子数/kg。
该比较验证完整计算路径的一致性，不能认证共享核密度的物理精度。

主诊断谱继续明确使用硬截断 SHM。在 248 keV 将 vlab 从 232 改到 276 km/s，
GCN 的 O1 已知同位素贡献增至 3.194 倍，O4 增至 1.178 倍；这说明该固定
非弹性点对高速尾假设敏感，不是季节调制预测或对 LZ 的拟合结论。
两种步长积分稳定性检查的最大相对差异约 3.66e-5，不能视为核或探测器误差界。

**第十一轮：联合统计与实际资料。**

已复用 `likelihoods.extended_pdf_nll`，对完全指定的三个 synthetic 样本与论文
Eq.(3) 的直接数学表达式比较；4 个 beta 点通过 1e-12 绝对容差。
包括空样本的期望数惩罚、零强度不相容情形及只计一次的共享 Gaussian auxiliary。
这是既有数学 helper 的组合检查，没有捏造 LZ 三组事件，也没有模拟实验拟合。

`lz_likelihood_readiness.py` 返回退出码 **2**，并写出 `blocked_real_LZ_likelihood`。
它核查当前已知产物，不是一个只要手动改状态就能启动官方拟合的自动导入器。
目前缺：完整三样本事件或充分的公开似然、每类背景/信号的归一化 PDF、样本
acceptance、NR 实测校准、共享标记转移模型及辅助约束、LZ 核输入与时间加权。
发布的总计数不能代替这些对象。论文中的 neutron rate 无直接约束，不能擅加先验。
具体请求见 [LZ_REQUIRED_INPUTS_ROUND11.md](LZ_REQUIRED_INPUTS_ROUND11.md)。

**SM、费米子和 AI 的范围没有被本轮外部诊断扩大。**

现有真正的 SM 实例仍是 singlet Dirac、CP-even、d5 Higgs portal 固定编译器，
含树级 Higgs 和 LO quark/gluon→nucleon matching，已接低能合成计数/联合拟合。
不是任意场与规范表示的通用生成器，也没有完整 d≤7、数值 RG/NLO、Majorana/
标量暗物质全链。此次高能 O1 非弹性与 O4 是 NR EFT 固定对照，尚未由该 SM
portal 导出。原有六种 Dirac 核子模板与有限匹配范围保持不变。
没有付费 provider、真实 LLM 调用、AI 自适应发现或新搜索统计校准。

**运行、保护与计数。**

实际执行并保留的新命令为：

```sh
.venv/bin/python benchmarks/fetch_nest_lz_reference.py --output data/lz_round9_nest_20260914
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python benchmarks/lz_nest_response.py --output benchmarks/lz_round9_nest_means_verified_20260914
.venv/bin/python benchmarks/lz_fixed_model_forward.py --output benchmarks/lz_round10_fixed_forward_verified_20260914
.venv/bin/python benchmarks/lz_likelihood_readiness.py --output benchmarks/lz_round11_readiness_20260914
.venv/bin/python benchmarks/lz_round9_11_delivery.py --output benchmarks/lz_rounds9_11_delivery_20260914
```

生产校验重跑：256 passed in 19.26s。没有用这个数量替代实验验证。
独立结构 2；本轮真实/合成拟合均 0；toys 0；LLM 0；global_pvalue=null。
含失败重试的实际记录：40 次 dmscatter 调用（1 次无结果的错误控制语法），
5 次 NEST 平均产额调用、3710 行平均产额输出，另 3 次拒绝测试调用。
这些不是 3710 个模型、40 次拟合或独立实验。
成功结果与失败重试分列在 `retained_execution_ledger.json`。

三个历史 manifest 的 111、266、159 条文件记录全部匹配（清单之间有重叠，
不能相加当作独立产物数）。源码/缓存未改，旧核响应相消失败也未被这一套
外部核模型“修好”。最新能力增量见 `capability_matrix_round11.csv`。

现在能研究固定模型在已声明核/halo/平均产额假设下的可达性和理论敏感性；
不能判断哪个模型最好解释 LZ 事件、排除区间、最佳截面或发现显著性。
最优先工作是取得并验证实际 NR 响应与三样本发布输入，先复现一个固定模型。
重跑已存在前向链的命令（新目录不可已存在）：

```sh
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
.venv/bin/python benchmarks/lz_fixed_model_forward.py --output benchmarks/lz_fixed_forward_next
```

原始来源：[LZ 原文与补充材料](https://arxiv.org/html/2609.02823v1)、
[论文链接的 NEST tag](https://github.com/NESTCollaboration/nest/releases/tag/v2.4.5beta)、
[固定 dmscatter 源码](https://github.com/ogorton/dmscatter/tree/d5c4046b4d4cd715af12f1251fac40b6e25b85d5)。
图为理论诊断，已目视检查：

![LZ forward diagnostics](benchmarks/lz_rounds9_11_delivery_20260914/lz_forward_diagnostics.png)
