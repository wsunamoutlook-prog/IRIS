# 第五轮：能力审计、独立基准与 SM / 联合物理连接

| 此前认为缺失或描述不清的能力 | 本轮开始时实际核查结果 | 本轮动作与当前状态 | 源码 / 测试 / 产物证据 | 剩余阻塞 |
|---|---|---|---|---|
| Fermion、振幅、matching | 已有六类 Dirac 核子双线性解析模板；不是只有 NR 枚举 | 复用并补独立逐点比较，未重写 | matching.py；test_pipeline.py；round5_physics_verified | 没有 Majorana/标量 DM 或通用符号生成器 |
| 确定性链、恢复、预算 | 已有完整六阶段、严格数据契约、预留预算和最佳点恢复 | 基线与最终回归通过；141份历史产物按 fit_id 核对 | logs/round5/historical_entity_audit.json；test_persistence_round4.py | best_point_resume，不是优化器内部状态恢复 |
| 独立物理证据 | 已有解析极限、复振幅及归档适配检查，但不能统称独立核物理验证 | 新增 O1/O11/SS 速率及计数独立实现，逐点通过 | benchmark_comparison.csv；round5_physics.py | 共享 Helm / hadronic 输入，未验证核多体模型 |
| 核响应相消 | 旧失败点仍真实存在；“上一批没触发”不等于修复 | 定向重现负值及全网格正小响应；新 evaluator 传播精度状态、失效旧缓存身份并重算 | nuclear_backend.py、pipeline.py、search.py；cancellation_diagnostic.json | 输入误差界未取得；不能消除负值或认证相消区精度 |
| 真正 SM 不变模型 | 主链此前没有；DirectDM 只有独立 vector-charge 探针 | 新增一个 CP-even d5 singlet Dirac Higgs portal，贯通到预期计数 | sm_portal.py；test_round5_connections.py；portal_evaluations/...ee2a7727 | 固定模板；tree EW/LO QCD；全 d≤7、通用 RG、外部约束未实现 |
| 多样本共享 nuisance | 统计组件已存在，旧5个强度点的物理调用数为0 | 复用组件，新增真正连续上游 C 拟合；17次物理调用，已收敛 | joint_physics.py；joint_physics_runs/...5a0c6a41 | 新专用 CLI 路径；旧 scan/agent 未换为联合评分；仅 synthetic_test |
| 实验固定模型基准 | LZ 发布包未取得，内容未知 | 有限重试仍403/404；另取得并复算 XENON1T 公开固定 SI 模板，approximate_recast | acquisition_round5_network / acquisition_round5_xenon；round5_xenon_final | 没有完整事件级似然；XENON 模板不能验证本引擎高能范围或替代 LZ |
| AI 自适应发现 | grammar_random + memory 留档；memory 没有改变下次提案 | 准确保留未实现状态；0真实/0 mock LLM调用，费用0 | grammar.py、search.py、ScanConfig | 缺实现及获授权 provider/预算；新策略必须单独校准 |

下文路径均相对于实际项目 `/Users/sunwenrong/Desktop/AI WIMP/dm_discovery`。
`capability_matrix.csv` 有41项，分别使用 implementation_status、integration_status、
validation_status、evidence_level、supported_scope、源码、证据、阻塞和优先级；没有统一的 done。

## 1. 执行依据、实际目录与留档

在现有工程继续，没有建立替代项目。实际项目不是 Git 仓库；用源码指纹、ZIP 快照和
SHA256 记录状态。读取根目录与 src/dm_discovery/AGENTS.md、阶段说明、第四轮报告、
此前报告、物理/持久性审查、计算链设计、联合似然说明、DATA_HANDOFF_CHECKLIST、数据
审计/manifest、源代码、测试、核精度审计及实际运行记录。

未找到用户指定的精确文件名 `DM_Discovery_Codex_Round5_Audit_and_Gap_Closure.md`。
项目实际有 `DM_Discovery_Codex_Round5_v2_Science_Gates_and_SM_Benchmark.md`，已读取。
以用户本条请求为执行授权，并参考该 v2 文档细化门槛和有限预算；没有声称读过缺失文件。

基线源码保存于 `logs/round5/baseline`，基线 hash：
`e27bf646fe6ba697d4f5d4a6d34c280ed0add80fc545fccd0561485649e0acc9`。
最终 evaluator 为 `deterministic-evaluator-0.4.0`，最终源码 hash：
`7fd6aa98e2378f671328454fd8450639a285e2ba46ac7bb3533cfb7642b387a7`。
冻结源码、配置、验证结果及交付脚本哈希见 `round5_delivery_manifest.json`。

只读核验了2460个先前登记的历史文件，变更数为0；包括 FIRST 至 FOURTH 报告和旧运行。
WimPyDD 原出版社归档/提取文件核验通过；XENON 下载源码46个成员与原 ZIP 逐字节一致。
没有修改旧 modified-gravity 工程。新结果没有覆盖或重新生成旧版本排名。

## 2. 已有能力的准确范围

**生成层级。** 旧 `grammar.proposals` 是有限 NR 选择和核子级模板选择。expanded_elastic
的15个声明匹配后只有8种 NR 算符组合；改变耦合、质量、排列不增加独立算符结构。
本轮 `HiggsPortalSpec` 增加一个固定 SM 不变收缩的编译器，不是按任意场内容枚举
规范/Lorentz 不变量的通用生成器。`simplified_model`、`UV_complete` 的 schema 标签仍
被物理验证拒绝，不能当成已实现。

| DM 类型 | Schema / 场层面 | 实际振幅与 matching | 可计算到的阶段 |
|---|---|---|---|
| Dirac spin 1/2 | 支持 | 六类核子双线性；新增单一 d5 portal | 声明后端内 rate、计数、合成单样本/专用联合物理拟合 |
| Majorana | 旧 enum 存在；VV先在schema拒绝 | 全部 Majorana 在 validate_physics 拒绝，归一化未验证 | 没有可用生产 rate |
| 双暗态 | splitting 与初始态占比参数 | 只有常数非对角 O1 的 leading-NR 现象模型 | Helm 的 endo/exothermic rate；没有两场质量矩阵/混合和通用 matching |
| 标量 DM | dm_spin 被固定为0.5 | 不支持 | 不支持；模型里的 Higgs 是标量不等于标量 DM |

**质量维数。** 显式新 mediator 的可重整化 d≤4 分支尚未实现。SM 不变 DM EFT 的
d≤7 是目标，本轮实际只实现一个 d5 不变量。旧六种四费米核子接触算符是 d6，
不是 SM 规范不变 d6 基。积分掉 Higgs 后的 `(chi_bar chi) mq(qbar q)` 和
`(chi_bar chi) G²` 是低能质量加权 d7 项，不能据此宣称完整 SM d7。O10/O11 是编号。

**SM。** 新 portal 包含真正 Higgs doublet 表示、SM Yukawa 对树级散射的贡献，
计算轻夸克、重夸克/胶子到核子的 LO matching。没有完整 SM 全过程、任意 EW
matching/RG、NLO 阈值、一般 UV 模型或热遗迹计算。保留的 DirectDM 2.2.2 独立旧环境
探针通过3个 vector-charge 检查，主环境的 ODE 警告版本仍留档；这不等于通用 RG 已验证。

**解析模板与真实执行。** 生产链计算的是有来源、经过验证的解析 matching 因子；
不在每个拟合点运行符号代数，也不执行任意 Lagrangian 文本。exact_bilinear_amplitude
确实计算 Dirac 旋量，在测试和本轮基准执行，用于验证符号和归一化。

统一约定：metric(+---)，ubar u=2m，q传递给核子，P=i gamma5，
`Mrel=4 mchi mN sum(c_i^N O_i)`，实系数单位GeV^-2，mN为固定平均核子质量。
O4=Schi·SN，O6=(Schi·q/mN)(SN·q/mN)，O10=iSN·q/mN，O11=iSchi·q/mN。

| 模板的拉格朗日量项（每个 N=p,n） | 实际振幅形式（公共 C_N） | 匹配结果 | 截断与证据 |
|---|---|---|---|
| C_N(chi_bar chi)(N_bar N) | (ubarχ uχ)(ubarN uN) | c1=C_N | 首个非零阶 q⁰；独立复矩阵、Dirac trace、完整SS rate/counts |
| C_N(chi_bar gammaμ chi)(N_bar gammaμ N) | (ubarχ gammaμ uχ)(ubarN gammaμ uN) | c1=C_N | 首个非零阶 q⁰；复矩阵验证；SS+VV因遗漏阶相消风险拒绝 |
| C_N(chi_bar gammaμ gamma5 chi)(N_bar gammaμ gamma5 N) | 相同双线性的旋量收缩 | c4=−4 C_N | leading spin项；复矩阵及AA/PP相对干涉符号测试 |
| C_N(chi_bar chi)(N_bar i gamma5 N) | scalar × pseudoscalar旋量 | c10=−C_N | 首个非零q阶；保留复相位验证 |
| C_N(chi_bar i gamma5 chi)(N_bar N) | pseudoscalar × scalar旋量 | c11=(mN/mχ)C_N | 首个非零q阶；保留复相位验证 |
| C_N(chi_bar i gamma5 chi)(N_bar i gamma5 N) | pseudoscalar × pseudoscalar旋量 | c6=(mN/mχ)C_N | 首个非零q²阶；复矩阵及AA/PP干涉验证 |

全部省略更高 v/q 阶、loop 和二体核电流；不保证 leading amplitude 相消附近的精度。
来源是 [Anand 等的 NR 响应约定](https://arxiv.org/abs/1308.6288)及本地明确推导/独立
旋量检验。实际表达式与验证点见 `matching.py`、`tests/test_pipeline.py`、
`benchmarks/round5_physics_verified/benchmark_comparison.csv`，不是未执行接口。

## 3. 后端交叉适用域与相消问题

| 后端 × 靶材 | 算符 / 干涉 | 能区与运动学 | 耦合域与科学限制 |
|---|---|---|---|
| Helm × 9种天然Xe同位素 | O1、O11、两者组合；pn相干项；O1/O11交叉项自旋平均为零 | 合成 true .05–38keV；逐点q≤min(qmax,.1cutoff,.1mχ) | 实有符号p/n；独立公式检查通过，但Helm模型误差未认证 |
| Helm × 天然Xe特殊O1转移 | 常数非对角O1振幅 | ±delta，schema范围±100keV、abs(delta)/m≤1e−3；显式初态占比 | 解析两体端点/相空间验证；非通用非弹性EFT |
| Archive × 纯Xe129或Xe131 | O1/O4/O6/O10/O11，最多2项；pn与O4/O6干涉 | 弹性、0<E≤38keV且逐点q/contact检查；不插值/外推 | 非相消检查为适配器验证；输入舍入精度未认证；不支持高能/核激发 |
| Archive × 天然Xe、高能LZ | 未完成 | 当前明确拒绝 | Xe124/126响应缺失；不能补零、重归一化或用纯129乘丰度代替 |

同位素原子数丰度与质量分数分开，质量来自已核验NIST输入。内部速度用 v/c，eta
是其逆速度平均；外部独立参考用 km/s，通量/截面单位只转换一次。原有零实验室速度
极限、极端halo和378点诊断保留；有限网格不证明连续全域无误差。

从旧 run `20260913T220236Z-9cc0381f` 的 attempt1 / physics_call89 定向复现 O11：
mχ=132.43093706174324 GeV，cp=−4.2620373056292684e−7、cn=3.123124425006529e−7 GeV^-2。
E=7.105283757338552keV，q=.04130288332901461GeV，完整平方振幅约
**−6.554217651918565e−20 GeV^-4**。80位 Decimal 对原有输入仍给出负值，排除了
“仅最后一步双精度二次型运算”作为唯一原因；不能由此断言上游输入精度已经修复。

| 定向情况 | E/keV | abs(完整和)/逐项绝对值和 | 完整 O11 振幅平方 / GeV^-4 | 评价状态 |
|---|---:|---:|---:|---|
| 历史失败点 | 7.10528 | 8.888e−7 | −6.554e−20 | unreliable_nuclear_response |
| 邻近耦合比−.0002 | 7.10528 | 7.900e−7 | −3.205e−21 | unreliable_nuclear_response |
| 邻近耦合比+.0002 | 7.10528 | 6.146e−7 | −2.496e−21 | unreliable_nuclear_response |
| cp=cn对照 | 7.10528 | 1 | 5.686e−14 | 数值可计算，仍无核模型误差界 |
| 局部正小值 | 7.10528 | 9.893e−7 | 4.007e−21 | 其他能点为负，完整谱仍拒绝 |
| 全网格为正的小响应 | .05 | 2.201e−8 | 9.756e−25 | positive_rate_but_accuracy_unverified |

最后一行 cp=1e−7、cn≈−7.1962e−8 GeV^-2，完整512点均正。新六阶段评价返回
0.0012358633 个合成信号期望，但明确 `coefficient_error_bound=null`、
`precision_inference_eligible=false`，见 `logs/round5/cancellation_forward/result.json`。
这里检查的是所声明 O11 完整率核，不是要求每个干涉分量非负。相消比是敏感度诊断，
不是误差条。没有取绝对值、裁零或强制PSD投影；数值失败不等于实验排除。

本轮修复的是**可靠性披露和结果传播**，未虚构解决源核响应误差。evaluator升至0.4.0、
归档后端升至 `archive-W-three-responses-elastic-reliability-v2`；adapter hash/版本改变
使旧缓存不再命中新分支，旧缓存保留。新版本定向基准、正小响应全链及AA固定点评价已重跑，
没有把旧2631次搜索结果直接纳入新版本排名。

## 4. 独立物理比较

全部容限在相应输出目录的 `predeclared_tolerances.json` 中先写入。速率独立参考采用
km/s 速度积分、显式sin/cos Helm形式和Pauli迹，不调用生产 eta/speed_pdf/coherent_squared。
SS探测器参考用独立连续积分。NIST同位素和Helm模型是共享输入，不能宣称独立核多体验证。
公式来源：[Lewin–Smith](https://doi.org/10.1016/S0927-6505(96)00047-3)、
[Anand 等](https://arxiv.org/abs/1308.6288)。

| 比较 | 预声明容限 | 实际最大误差 | 证据范围 |
|---|---|---|---|
| O1/O11/SS各7个能点的rate | 相对3e−7 +绝对1e−16 events/(kg day keV) | 相对9.451e−15 | .1、1、5、10、20、35、38keV，mχ50GeV；独立公式实现 |
| SS完整前向链的3个bin | 相对.002 +绝对1e−10 events | 相对7.243e−8 | 同一有限合成响应定义下独立积分 |
| 六种复振幅LO极限 | norm差≤1e−6×norm(参考LO矩阵) | 六点全部通过，逐点绝对差见CSV | 比较复数矩阵，不只比较平方；mχ50、p1e−4GeV、θ=.83 |
| 新portal的mass/c1/σSI | 相对2e−13（近零采用已声明绝对尺度；σ零点精确零） | mass为0、c1约1.164e−16、σ约1.486e−16 | C=0/.2/.5，独立解析公式 |
| portal精确树级旋量平方 | 相对1e−12 +绝对1e−40 | 相对5.415e−16 | 独立Dirac trace对照，含传播子 |
| portal谱/3个bin | rate同上；bin相对.002+绝对1e−10 | rate6.254e−16；bin7.096e−8 | 同一SM点到计数的独立前向比较 |

原始表在 `round5_physics_verified` 和 `round5_portal_final`；根目录
`benchmark_comparison.csv` 汇总151行：144行有事先容限且通过，7行是与XENON模板的
共同低能区诊断、没有被当作通过/失败。**151行不是151个独立理论或科学验证。**
合成注入再拟合只作为自洽/统计工程测试，不作为上述独立参考。

## 5. 真实数据与固定实验基准

**LZ：发布包仍未取得，内容未知。** 本轮从实际 arXiv abstract 再次核验到
[HEPData DOI链接](https://arxiv.org/abs/2609.02823)。有限路线为合作组publications、
HEPData record、DOI；没有无限重试或绕过访问控制。record HTTP403 HTML、DOI HTTP404 HTML，
错误页保存在获取日志目录并标记access_response_not_validated_data。不能把失败解释成
该表不存在，也没有核验到包内标题/作者/附件。论文中的总计数、曝光、ROI是元数据，
未用于构造虚假事件或侧带；本轮没有异常搜索。

**XENON：另一个公开固定模型基准已完成。** [合作组public-data页面](https://xenonexperiment.org/public-data/)
实际链接到 XENON1T/xenon1t_approximate_nuclear_recoil_likelihood。下载并固定commit
`e4632582c5e17187c29f04f8bede7ed09c10c79d`，原ZIP SHA256：
`2272faab3c49f7a5a766411a219f143330b62f5f31eec173b90abc1a787551d8`；MIT许可。
包版本0.1.0、表内Version1.4/date10/19/2021。输入包括277×80迁移矩阵（含效率）、
80个bin的profile likelihood、官方90% Neyman阈值、50GeV SI参考谱及发布限制表。

完整ZIP因为包含无关XENONnT projection toy大成员触发现有inspect-release安全大小限制。
未放宽限制；另制逐字节选取的XENON1T表/ancillary/许可盘点子包，保留原ZIP、成员哈希、
排除说明并成功运行inspect-release。子包不是合作组另一次发布，未使用其中的projection结果。
发布程序旧版将ndarray当作brentq标量下界，与当前SciPy不兼容；首次失败保留。
基准脚本仅在内存中增加标量类型转换桥接，源码文件不变，likelihood和optimizer逻辑未改。

固定50GeV SI参考谱使用完整 true 0.875–70.125keV域，不截掉项目暂不支持的高能部分；
没有额外再乘一次曝光或效率。对本项目rate只做1–38keV单独诊断，不能偷换成完整实验信号。
参考：[近似方法说明](https://arxiv.org/abs/2210.07231)、
[XENON1T原结果](https://arxiv.org/abs/1805.12562)。

| 固定模型量 | 独立实现 | 发布包代码/表 | 比较 |
|---|---:|---:|---|
| σ=1e−45cm² 时总预期计数 | 173.56016485 | 80bin逐项比较 | 最大相对差1.727e−8，容限5e−5 |
| 渐近90%上限/cm² | 5.3674278233e−47 | 5.3674278207e−47（包代码） | 相对差4.94e−10，容限.005 |
| 保守Neyman90%上限/cm² | 5.4676362634e−47 | 5.4676362620e−47（包代码） | 相对差2.64e−10，容限.005 |
| 与完整分析发布表50GeV上限比较 | 同上两种方法 | 5.26e−47 | 分别+2.04% / +3.95%，预声明10% |

10%是该重分析方法对重WIMP的合理验收范围，不是为了本轮数字事后调整。7个共同低能点
的本项目谱与公开谱差约−0.036%至−0.273%；由于CSV没有完全固定其生成约定，保留为
diagnostic_only，不借它宣称更强精度。

这只支持 **approximate_recast：公开binwise近似likelihood的固定模板限制重算**。
没有重建完整事件级likelihood、背景形状/共享nuisance，也没有将XENON作为通用外部约束
加入模型搜索。主pipeline仍拒绝未验证实验payload；没有任何本轮结果标official_reproduction。

四项门槛见 `data/acquisition_round5_summary.json`：LZ数据/信号/探测器/推断均阻塞；
XENON在固定模板的公开近似表示内通过；SM与新联合链通过的是明确synthetic_test门槛。
需要的LZ原包、背景/辅助约束、样本响应与高能核输入见更新的资料清单；XENON资料无需再提供。

## 6. 新 SM 实例的实际前向链

固定模型：chi是Dirac SM singlet(1,1,0)，H是SM Higgs(1,2,1/2)，chi具有保守暗U(1)
和Z2；CP-even、实C。维数由场的canonical dimension检查得到5，固定收缩为
`(chi_bar chi)(H_dagger_i H_i)`。完整可读拉格朗日量：

L = L_SM + chi_bar(i slash(partial)−m0)chi − (C/Lambda)(chi_bar chi)(H†H).

H=(0,(v+h)/sqrt(2))，因此 mχ=m0+C v²/(2Lambda)、yχh=Cv/Lambda，
chi-chi-h-h项的拉格朗日量系数为−C/(2Lambda)。所选正质量、CP-even分支混合角为0，
没有假造一个不需要的混合矩阵。树振幅系数 yχh(mq/v)/(mh²+q²)，contact matching
Cq=C/(Lambda mh²)。c/b/t每种重夸克通过 LO trace anomaly 给出2fTG/27，
Cg=−Cq/4（alpha_s/pi加权G²基）。fN=fud+fs+(2/9)fTG=.2961111111。

来源：[Fedderke等，Eqs2.1–2.3与6.4](https://arxiv.org/abs/1404.2283)，本项目portal号相反；
[Hoferichter等，Eqs2–5及Table1下输入](https://arxiv.org/html/1708.02245v2)。
fud=.052、fs=.043固定，使用共同mN，c1p=c1n；没有把论文NLO/二体.307/.308值偷偷混入LO。
mass-weighted scalar operator在所保留LO下不需要数值RG；没有声称做了高阶运行或误差预算。

实际run：`portal_evaluations/synthetic_test/20260914T131155Z-ee2a7727`。
m0=50GeV、C=.2、Lambda=1000GeV、mh=125.1GeV、v=246GeV：

- mχ=56.0516GeV，质量位移6.0516GeV，yχh=.0492。
- c1p=c1n=3.55302361584e−9GeV^-2。
- 50000kg day的有限合成响应下，预期信号36.5627653175个。
- 源模型、独立/派生参数、场表示检查、完整Lagrangian、matching、NR和六阶段结果均留档。
- 独立可变物理参数为m0/C/Lambda；本次联合拟合只变C。hadronic/halo是固定输入；
  c1p/c1n/physical_mass/splitting不能作为独立输入覆盖，非法输入测试确实拒绝。

q≤.1GeV时传播子contact省略量q²/mh²≤6.390e−7，仅是该项展开的误差估计。
没有覆盖强子矩阵元、核模型和探测器的总误差。有效域还要求max(mχ,v,mh)/Lambda≤.25、
abs(C)≤1、正物理质量10–1000GeV。无thermal relic、间接探测或collider结论。

## 7. 真正的联合物理拟合

复用现有 `JointLikelihood`，没有另写一套联合统计引擎。专用调用链是：
HiggsPortalSpec(C) → mass/amplitude/LO matching → O1 rate → 两套条件响应/计数
→ 共享beta/gamma profile → 连续有界C优化。旧scan/agent仍用单样本evaluator，二者明确区分。

数据是一次明确的有限Poisson源，经互补的能量依赖选择分配到science/control；保留唯一
事件ID和bin，互斥事件不重复。生成时正确保留效率、未检测事件及迁移，曝光只应用一次。
注入C=.2时两个样本的信号期望是23.0321 / 13.5307，控制信号泄漏没有被手动设零。
最终观测计数57 / 72，是合成数据。两个共享背景归一化的辅助协方差
[[.04,.012],[.012,.09]]由声明生成过程使用；Gaussian辅助观测独立采样、在likelihood只计一次。

run：`joint_physics_runs/synthetic_test/20260914T131155Z-5a0c6a41`。

| 项目 | 实际值 |
|---|---:|
| 独立模型结构 / 连续完成拟合 | 1 / 1 |
| C范围与本轮调用上限 | [0,.8] / 60 |
| 最佳C | .1662804738701769 |
| 对应mχ/GeV | 55.0313145784 |
| 对应c1p=c1n/GeV^-2 | 2.95399225257e−9 |
| 最佳共享beta / gamma | 1.16308379 / 1.28097157 |
| NLL(background) / NLL(best) | 58.31910639 / 56.42811656 |
| delta logL | 1.89098982 |
| physics_calls / statistics_evaluations | 17 / 251 |
| projected profile derivative | −.0001318505（容限.01） |
| 最佳点内部nuisance投影梯度 | 1.3763e−8（容限1e−6） |
| 状态 | completed / converged |
| global_pvalue | null |

物理账本在计算前预留；17次含端点、连续优化、梯度诊断和最终最佳点复算。
全部参数记录中的质量与p/n由同一C保持关联。独立后验核验又执行1次物理/16次统计计算，
单独记录，不篡改17次生产预算。完成后resume返回already_completed，没有追加物理调用。
有意在第10次预留调用中断的测试验证best-point恢复和失败调用记账，但不称exact优化器恢复。

同一联合引擎计算C=0背景点与最佳信号点；统计组件原有解析/独立概率测试继续通过。
新增与独立Poisson+Gaussian直接最小化的比较对齐了Gaussian常数，不混比旧引擎绝对NLL。
检查收敛不等于证明全局最优，也没有置信区间或统计校准。新calibration protocol绑定
模型、数据生成、共享nuisance、边界、预算、停止与恢复策略、种子；不能继承旧随机搜索p值。

## 8. 外部约束、AI与历史计数复核

`TheoryValidity=pass`仅是声明范围检查，不能解读为完整SM/真空/幺正性/宇宙学通过。
DirectDetection返回missing_data，RelicDensity、SolarCapture_IceCube、IndirectDetection、
Collider返回unsupported。单独XENON限制基准不自动改变这些通用约束状态。

当前没有 LLM→提案→评分→memory→改变下次提案闭环。`grammar_random`预先给定有限
序列；LangGraph记录memory，但proposal函数不读取它来调整提案。没有真实或mock LLM
实验，没有获授权provider/预算，也没有付费调用。没有把随机基线标为AI发现。

历史实体映射已逐项验证，而不只做算术：

| 范围 | 候选/拟合 | 物理调用 | toy / 产物含义 |
|---|---:|---:|---|
| 第四轮3个主run | 39候选，36完成 | 1371 | 每次完成拟合对应一个完整链文件 |
| 第四轮整搜索校准 | 观测1份+背景toy6份，各15次拟合，共105 | 1260 | 105份拟合产物；6个toy，不是105个toy |
| 历史上述合计 | 141次完成拟合 | 2631 | 精确映射141个fit_id到141个产物路径；不是141次独立物理验证 |
| expanded grammar | 15声明→8种NR算符结构 | 不适用 | 不按参数点/等价模板累加结构数 |
| 本轮新生产联合拟合 | 1结构，1拟合 | 17 | 数据生成另1次；0整搜索校准toy |
| 本轮portal/AA固定点评价 | 2固定点，非2次搜索拟合 | 各1 | 各自fixture生成另计 |
| 本轮最终独立SM基准 | 1模型的3个C点，非搜索 | 6次rate/forward、3次精确振幅，fixture另1 | 表内30项比较；不算30模型 |
| 本轮最终XENON基准 | 1固定模型，2种上限规则 | 项目rate诊断1次向量调用 | 80bin/两个阈值计算，无新toy或结构搜索 |

新生产3个目录合计23个文件、3份顶层评价产物；最终3个基准目录合计19个文件。
获取原件、源码快照、CSV行数、测试临时文件和恢复故障注入均不算额外科学成果。
正式验证计数范围见 `logs/round5/production_verification.json`；本轮没有重复旧2631次扫描。
测试调用、独立积分函数的内部采样、定向诊断调用没有伪装成生产搜索预算。

基线完整验收：**237 passed / 14.95s**。新增/修改的针对性回归先60 passed、后19 passed；
这些包含重复旧测试，不能相加当独立测试总数。最终完整验收：**256 passed / 12.06s**，
failed=0、skipped=0。测试总数只说明回归状态；上述物理与公开实验比较是另列证据。

## 9. 修改、实际命令、失败留档

新增 sm_portal.py、joint_physics.py、严格配置/JSON schemas、连接测试、有限基准和审计脚本。
修改 nuclear_backend.py、pipeline.py、search.py 的可靠性传播/版本身份；matching.py修正文档
范围；cli.py接入两条命令；audit.py保留按分析区分的数据门槛。更新当前README、PHYSICS、
DETERMINISTIC_PIPELINE、JOINT_LIKELIHOOD、资料清单、项目状态和文件索引。历史报告未改。

以下均实际执行，日志在 `logs/round5/`，输出目录保留原ID：

```sh
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python benchmarks/round5_inventory.py
.venv/bin/python benchmarks/round5_acquisition.py --output data/acquisition_round5_network
.venv/bin/python benchmarks/fetch_xenon_release.py
.venv/bin/python -m dm_discovery inspect-release --archive data/acquisition_round5_xenon/derived_xenon1t_only.zip
.venv/bin/python -m pytest tests/test_round5_connections.py tests/test_pipeline.py -q
.venv/bin/python -m pytest tests/test_round5_connections.py -q
.venv/bin/python -m dm_discovery portal-evaluate --model configs/models/higgs_portal_d5.json --config configs/round5_portal.yaml
.venv/bin/python -m dm_discovery joint-physical-fit --config configs/round5_joint_physical.yaml
.venv/bin/python benchmarks/round5_physics.py --output benchmarks/round5_physics_verified
.venv/bin/python benchmarks/round5_portal.py --output benchmarks/round5_portal_final
.venv/bin/python benchmarks/round5_xenon_fixed.py --output benchmarks/round5_xenon_final
.venv/bin/python -m dm_discovery evaluate --model configs/models/axial_nucleon.json --config configs/expanded_xe129.yaml
.venv/bin/python -m dm_discovery joint-physical-fit --config configs/round5_joint_physical.yaml --resume 20260914T131155Z-5a0c6a41
.venv/bin/python -m dm_discovery audit-data
.venv/bin/python benchmarks/verify_round5.py
.venv/bin/python benchmarks/round5_capabilities.py
.venv/bin/python benchmarks/round5_comparisons.py
```

完整验收是基线一次、源码冻结后最终一次。核验后仅修改外部基准脚本/文档，未改变核心
源码或测试指纹。XENON参考额外依赖tqdm==4.67.1安装到隔离的.runtime/xenon-benchmark，
没有修改主依赖锁或vendor。大文件网络获取在获准的只读网络访问中进行，无外发本地数据。

失败均保留：初次sandbox DNS失败；LZ403/404；错误www XENON端点TLS失败后从实际合作组
public-data入口取得有效包；完整包盘点大小限制；XENON旧求根接口的RuntimeError；
`round5_physics_final` 中“全网格正且在原负点能量极度相消”的诊断选点断言失败。
后者改为在完整网格寻找正谱自身最相消能量，未改物理公式/容限，成功目录是
`round5_physics_verified`。此外编写新portal基准时的语法错误在执行前修正，不影响核心验证。

## 10. 可以支持的结论、仍不能支持的结论与下一步

现在可以支持：已声明低能Helm子空间的独立数值一致性；六类Dirac核子解析模板的
leading-NR归一化/符号；一个真正SM不变d5模型在tree/LO假设下的完整前向计算；
保留上游关系的双样本合成连续物理拟合；XENON1T固定SI50公开近似模板的限制重算。

现在不能支持：发现暗物质、最新LZ异常显著性、完整事件级实验复现、核响应相消区有精度
保证的模型排序/排除、任意SM/d≤7/UV完备、Majorana/标量DM全链、热遗迹或通过全部
外部约束、LLM自适应发现。所有新的未经搜索策略校准的结果 global_pvalue=null。

最重要的下一项是取得可追溯的高精度/独立核响应或输入误差界，先解决定向相消反例，
再讨论天然氙完整高能范围与科学排序；LZ原始发布包同时是其真实分析的数据门槛。
不需要用户重复提供已下载的XENON包，也不需要现在交API key。

以下命令已经存在，可在项目目录直接执行；新输出目录必须尚不存在：

```sh
.venv/bin/python benchmarks/round5_physics.py --output benchmarks/round5_physics_next
```

它可重现当前独立基准和未解决的相消问题，用于核验将来引入的新响应；命令本身不宣称
下载或修复缺失输入。另可运行README中的有限joint-physical-fit继续当前合成模型研究。
