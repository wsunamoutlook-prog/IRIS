# Codex 执行任务：AI Dark-Matter Theory Discovery

你是这个科研代码项目的执行型 coding agent。请直接检查工作区、建立项目、实现代码、运行验证并保存结果，不要只返回研究建议或目录框架。

## 1. 目标与研究边界

建立一个可复现、可长期迭代的暗物质相互作用/理论搜索系统。沿用我们 modified-gravity 项目的方法：

受控语法生成理论
→ 确定性物理一致性检查
→ 确定性符号/数值计算
→ 与真实数据比较
→ 记录成功和失败
→ AI 更新提案策略
→ 下一轮。

新项目的正式前向链为：

ModelSpec / Lagrangian
→ grammar + symmetry + consistency checks
→ scattering amplitude
→ hadronic / nonrelativistic EFT matching
→ nuclear response + recoil spectrum
→ detector response
→ likelihood + applicable external constraints
→ parameter optimization
→ structure ranking
→ memory / proposal update。

研究目标是系统寻找并比较允许的 interaction structures，不是预先证明 LZ 发现了暗物质、SUSY 或某个粒子。背景模型必须始终保留为比较基准。

NREFT 搜索是首个可运行层和物理验证基线；正式理论生成还须推进至受控的相对论 EFT/Lagrangian 语法。不要把“扫描几个现成算符的参数”直接宣称为新 UV 理论发现。

## 2. 先检查已有工程，禁止破坏旧项目

先读当前工作区的 AGENTS.md、AGENT.md，以及相关子目录的阶段说明，再检查代码和 git status。

若本地可访问 modified-gravity 项目，重点了解：
- GR_grammar_masker_v3.2.py
- EOM v5.2.py
- Builder v5.2.py
- Solver v5.2.py
- LangGraph state、proposal schema、validation harness、memory、checkpoint 和结果目录。

这些名称只是定位线索，实际以当前仓库为准。找不到旧仓库时不要猜路径或声称已经读取；按照本任务重建相同设计原则并继续。

默认新建独立的 dm_discovery 项目；若当前目录已经是该项目，则继续现有工程。旧 modified-gravity 代码只作为架构参考，不把 FLRW EOM 或 cosmology likelihood 原样搬入。

禁止覆盖旧结果、手改缓存或排行榜、删除历史失败记录、回滚无关用户改动。阶段间使用带版本和哈希的文件/对象接口；不能把缺失的上游输出偷偷替换成手填表达式。

AI 提案不等于验证通过。AI 不得修改物理裁决、实验数据、既定 cuts 或参考答案来提高评分。生成模型用受控 AST/JSON，不执行 LLM 输出的任意 Python 字符串。

## 3. 第一项实质工作：数据与来源审计

先查并记录 LZ 官方论文、补充材料、官方网页，以及论文链接的 data release。起点：
https://lz.lbl.gov/
https://arxiv.org/abs/2609.02823
https://arxiv.org/html/2609.02823v1

以实际核验的版本为准。此前对话中的 DOI、曝光量、能量窗口、事件数、显著性和外部论文结论都是待核实线索，不得直接写成实验输入。

沿论文的真实链接检查 HEPData/附件。确认标题、作者/合作组、版本、表格名称和下载内容匹配；不要把网页错误页保存成数据。下载失败应如实记录，不用猜测文件内容补齐。

建立 data_manifest.json 和 DATA_AUDIT.md，逐项记录：
- 原始来源 URL、论文/数据版本、获取时间、文件名、SHA256。
- 曝光量、同位素信息、观测变量、分析区域、筛选定义和适用能区。
- 是否公开事件坐标、分箱计数、背景模型、辅助样本、效率、响应矩阵、协方差及 likelihood 代码。
- 数值来自官方表格、官方代码、图像数字化还是本项目假设。
- 缺失项及它们具体阻止哪些分析。
- 不同数据集的运行时段、事件区域是否重叠，避免重复利用同一批数据。

特别注意：一个异常 NR 候选不等于整个实验数据集只有一个事件。不要把未给出计数的区域写成零事件，也不要将实验展示用背景侧带自动当作具有完整信号 acceptance 的搜索区域。

每次分析必须带 analysis_id、dataset_hash 和 inference_tier：
- official_reproduction：取得并实际验证足够的官方模型与输入。
- approximate_recast：明确记录简化、数字化、响应假设和适用范围。
- synthetic_test：只用于工程、统计或注入测试。

三种结果分开保存、分开排名。数据不够时，继续完成物理引擎和 synthetic tests；真实数据拟合必须显式 blocked/unsupported，不能静默用模拟数据代替。

## 4. 搜索空间：分层，但不预设 SUSY

ModelSpec 使用 Pydantic 或等价严格 schema，至少包含：
model_level、field_content、DM spin、Dirac/Majorana 属性、对称性、interaction terms、operator basis/conventions、matching scale、质量与 splitting、couplings/priors、halo scenario、初态丰度假设、适用范围及 provenance。

区分四个标签：NR_EFT、relativistic_EFT、simplified_model、UV_complete。不能仅凭 Lorentz invariance 就把模型标成 UV_complete。

阶段 A：NREFT 基线与受控搜索。
先支持经过核验的自旋 1/2 子空间，单算符起步，再扩展到少量双算符干涉。初始核验集合可包括 O1、O4、O6、O10、O11，但必须统一其定义、q 方向、质量归一化及 proton/neutron 系数约定。

允许 elastic、endothermic、exothermic 分支；每个分支必须由通过测试的后端支持，不支持就明确标记。不要只修改 v_min 就声称完成所有 inelastic operators。

阶段 B：正式的受控 Lagrangian/相对论 EFT 生成。
先实现一个小而真实的语法，例如确定场属性的费米子 DM 与夸克/核子双线性算符。至少完成一个明确模型的 amplitude → matching → rate 全链验证，再扩展算符或 mediator。核子级 EFT 必须标明它不是 quark-level 或完整 UV 模型。

检查 Lorentz、所声明能标下的 gauge symmetry、Hermiticity、算符质量维数、量子数、稳定性假设和适用的动力学一致性。Majorana 禁戒双线性不能混入；声明为 gauge mediator 的模型需要相应的一致性检查，否则只能标为适用范围有限的 simplified model。

允许经过验证的 analytic matching templates，但要注明推导来源、截断阶数，并用独立基准测试。禁止用 LLM 猜出来的 matching table 充当计算结果。相关模型中被诱导出的其他算符和系数关系不能随意丢弃。

SUSY/Higgsino 放在独立 benchmark/interpretation registry，不作为必选先验，不按“像 Higgsino”奖励模型。不同 UV 模型可映射到相同 NREFT；保存 UV hash 和 NR hash，不能从同一个 NR 最优点反推出唯一 UV 理论。

首版不要求完整 MSSM 扫描、自动生成任意 UV completion、任意 boosted-DM 模型或端到端训练大模型。对这些方向保留接口并列入后续阶段。

## 5. 确定性物理引擎

明确区分核子 N 与靶核 A。内部统一自然单位，I/O 明确 GeV、keV_nr、km/s、cm²、kg-day/tonne-year；单位转换应集中实现并测试。

对非相对论、靶核保持基态、|delta| << m_chi 的散射，使用并验证：
q² = 2 m_A E_R
mu_A = m_chi m_A / (m_chi + m_A)
delta = m_out - m_in
v_min(E_R) = |m_A E_R / mu_A + delta| / sqrt(2 m_A E_R)

delta > 0 是吸热上散射，delta < 0 是放热下散射。验证 elastic 极限、运动学禁区、端点和 inelastic transverse velocity 定义。区分 DM 内态跃迁与靶核本身被激发，后者不自动包含在上述通道中。

每单位探测器质量的 recoil rate 应包含靶核数归一化，例如：
dR/dE_R = (rho_chi/m_chi) sum_A (xi_A/m_A)
          integral d³v f_lab(v) v d sigma_A/dE_R。
这里 xi_A 是靶核质量分数；完成自然单位到实验计数率的转换。

使用真实天然同位素丰度和适用的核响应。保留同一模型中的算符干涉与 proton/neutron 干涉，检查总率非负。不能把所有 O_i 都乘同一个 Helm form factor，也不能默认所有相互作用都有简单 A² 增强。

核响应必须有明确 q/能量适用范围；禁止无说明外推。对高动量、contact approximation、NR expansion 以及 mediator 积分消去条件设置可审计检查；超出支持范围应停止该计算或换用经过验证的描述，而不是悄悄截断。

Halo 模块先实现归一化的截断 Maxwellian/Standard Halo Model；复现官方结果时用官方约定。rho_chi、v0、v_esc、v_lab 的取值与 nuisance 假设全部配置化。速度分布的极端尾部须做积分收敛和敏感性测试。

exothermic 分支必须显式记录初始激发态比例。若未计算该比例的宇宙学演化和寿命，只能给条件性的 phenomenological 结论。boosted 分支不能直接套用非相对论公式到相对论速度。

优先评估 WimPyDD、DirectDM 或其他可验证后端的实际支持范围、安装条件和许可证。DirectDM 是 matching 工具，不假定它自动支持任意非弹性模型；WimPyDD 也不等于自带此次 LZ 完整 likelihood。缺失接口要显式 unsupported。

## 6. 探测器响应与似然：不能只拟合 248 keV 一个点

通过响应核计算观测空间中的预期信号：
s(x|theta,eta) = exposure * integral dE_R [dR/dE_R] K(x|E_R,eta)。

K 可以包含效率与选择概率，此时其积分不必为 1；若拆成 epsilon 与归一化 resolution，必须确保效率只乘一次。

有官方完整输入时，在官方观测变量和辅助样本中实现相应 likelihood。有依据的能量空间近似可以用于 recast，但必须标注为 approximate_recast，不能称为复现官方统计推断。

不得把单个事件的能量误差当作全能区通用分辨率；不得把近似能量上界视为没有响应尾部的硬截止；不得人为让理论谱无限尖锐来抬高单事件 likelihood。

明确实现 extended Poisson likelihood，例如在一个样本中：
log L = -(mu_s + mu_b) + sum_events log[s(x_i) + b(x_i)]
        + auxiliary_constraint_terms。

mu_s/mu_b 与事件密度必须在同一选择区域积分。分箱版本必须包含空 bin 的 Poisson 项，不能只保留出现异常的 bin。不同实验或控制样本只能在独立性/共享 nuisance 关系明确后组合。

必须比较 background-only 与 background+signal。背景不确定性、低能样本和高能区域的约束都要按实际公开信息处理；背景不足不能自动推导出 DM。

缺少某侧带的信号 acceptance 时，不得强行算该模型被侧带排除。可以做明确标注的响应敏感性研究，但不得把假设结果混成官方限制。

## 7. 统计原则与评分

迁移旧项目的验证和学习架构，但不要照搬 Gaussian chi-square 排名作为稀疏事件分析。

同一固定结构内，用实际运行得到的 profile likelihood/NLL 优化连续参数。跨结构同时报告拟合改善、参数数目/退化、模型复杂度、外部约束覆盖和鲁棒性。所有可比较排名必须使用同一 dataset、likelihood 版本、nuisance 规则和 inference_tier。

至少保存 nll_best、delta_logL_vs_background、参数边界/可辨识性诊断、constraint_status 和 complexity。若另设 agent reward，它只是搜索启发式，不是发现显著性。

AIC/BIC 可作为经说明的辅助诊断，不能成为“发现暗物质”的标准；不得把有效样本量随意设成 1 来计算 BIC，也不能用任意罚项伪造联合 likelihood。

不要默认 Wilks 或 Z=sqrt(TS) 成立。稀疏计数、参数边界、零信号下不可辨识的质量/splitting，以及跨模型扫描都需要检查。

实现可重现的 background-only pseudo-experiments 与 signal-injection tests。正式 p-value/coverage 需要足够模拟及 MC 误差评估；小规模 smoke toys 不能支持高显著性声明，零次超越也不等于 p=0。

搜索后再挑最优模型产生额外 trials。若要报告全局显著性，必须校准包含自适应选择步骤的搜索程序；没有完成就写 global_pvalue=null，并说明原因。不要把论文原有的 global significance 借给我们的新搜索。

## 8. 外部约束采用可审计插件，不做虚假全局裁决

设计 DirectDetection、RelicDensity、SolarCapture/IceCube、IndirectDetection、Collider、TheoryValidity 等接口；首版先完成实际有可靠输入、适用范围明确的模块。

每项返回：pass / fail / not_applicable / unsupported / missing_data，以及来源、假设和评价范围。未实现/缺数据不是 pass；一个参数点失败也不等于整个模型结构被排除。

不要把标准 elastic SI 上限直接套到 inelastic 或 momentum-dependent 模型。不要把 IceCube 限制当成只依赖散射截面的通用 cut：捕获、湮灭通道、平衡假设、丰度与态跃迁都要与模型一致。

只有指定了完整相关动力学与宇宙学假设，才施加相应 relic abundance 结论。允许显式的 subcomponent 情景，但 local density 与 cosmological fraction 的联系必须说明，不能自由归一化后又称作 thermal relic 预测。

重叠的 LZ 分析不能简单把 likelihood 相乘。外部论文的排除曲线若不足以重建 likelihood，作为适用性检查或条件性约束记录，不凭空转换成高斯观测。

报告应写“在已实现并适用的约束下未被排除”，不能写“通过所有实验约束”。

## 9. AI 外循环与参数内循环

采用 LangGraph 编排，状态顺序为：
load_run_state
→ load_current_run_memory
→ propose_model
→ validate_schema_and_grammar
→ canonicalize_and_deduplicate
→ validate_physics
→ compile_amplitude_and_matching
→ build_response_cache
→ optimize_parameters
→ evaluate_applicable_constraints
→ score_and_record
→ reflect
→ update_memory
→ checkpoint
→ continue_or_stop。

NR_EFT 模式使用专门的 baseline 分支，不把跳过 amplitude/UV matching 伪装成通过这些阶段。

外循环决定结构/算符组合；内循环先用确定性优化，如 differential evolution + 局部 refinement。固定 seed、参数边界、函数评估预算和停止条件，记录收敛性。不要让 LLM 替代数值积分、matching、拟合或约束裁决。

失败分类至少区分：invalid_schema、invalid_theory、unsupported_matching、kinematically_forbidden、outside_validity、numerical_failure、missing_data、constraint_failure、completed。

同一结构重复提案默认不超过 10 次，内部参数采样不算新理论；项重排、耦合重命名不算新发现。缓存 key 包括理论、参数、后端、数据、响应、配置版本。

cold_start 模式只使用当前 run 的事实记录，不注入历史 winner；warm_start 单独标注。预训练 LLM 仍可能知道 SUSY 等文献，不能把 cold_start 宣传为“AI 从未知道该理论”。

对比 grammar-random baseline 与 LLM-guided search，在相同结构空间、物理预算和种子协议下比较。surrogate 仅可用于建议下一点，最后的优胜模型必须经过真实 evaluator 重算。

先不训练 RL，不要求 GPU。LLM provider 由配置接入；没有 API key 时运行标记清楚的 grammar-random baseline，不能造出“LLM 输出”。API 调用须有显式预算上限；不要泄露 key。LangSmith tracing 可选，关闭时仍保存完整本地日志。

## 10. 工程接口与持久化

建议结构，可按实际工程调整，但要保留阶段边界：
dm_discovery/
  AGENTS.md
  pyproject.toml
  configs/
  src/dm_discovery/
    schemas/
    grammar/
    physics/
    matching/
    nuclear/
    halo/
    detector/
    likelihoods/
    constraints/
    search/
    agents/
    storage/
    cli.py
  tests/
  benchmarks/
  data/raw/
  data/processed/
  runs/
  docs/

实现 CPU 可运行的 Python package 和 CLI。下面是待实现的命令接口，不是假定已存在：
python -m dm_discovery doctor
python -m dm_discovery audit-data
python -m dm_discovery validate --config configs/validation.yaml
python -m dm_discovery reproduce --config configs/reference.yaml
python -m dm_discovery scan --config configs/smoke.yaml
python -m dm_discovery agent --config configs/agent.yaml
python -m dm_discovery report --run-id <run_id>

使用隔离环境和锁定依赖。安装失败不假装工具可用，不要求昂贵许可证才能运行基本测试。

使用 SQLite/等价事务存储 + 不可变的逐次 attempt artifacts，支持断点续跑、防止并发覆盖。保存 ModelSpec、模型哈希、上下游输出、参数、NLL、各区域预期事件数、约束状态、失败原因、耗时、seed、git commit、依赖与数据哈希。

长跑必须可中断恢复。设置每模型 timeout、最大提案数、最大物理调用数和 API 成本预算。记录 requested/started/completed/rejected/unsupported，不能因为循环切片错误只跑几个模型却报告完成全扫。

每个 run 至少输出：
model_ranking.csv
parameter_samples.csv
rejection_summary.csv
constraint_coverage.csv
run_manifest.json
validation_report.md
run_report.md
以及带 inference_tier 和数据来源标签的 spectra/diagnostic plots。

## 11. 必须运行的测试与复现门槛

先运行测试，再允许长跑。测试至少覆盖：
1. 单位、同位素归一化、halo 归一化与速度积分收敛。
2. delta→0 极限，吸热阈值、放热运动学、禁区严格零率。
3. O1 的已知极限，以及已支持 spin/momentum-dependent 相互作用的独立数值基准。
4. 单算符及双算符干涉的归一化、符号和非负率。
5. 响应卷积守恒/效率、能区迁移、无 double counting。
6. Poisson 空 bin、零信号、非负背景和极端参数的稳定性。
7. 模型去重、缓存失效、resume 与完整 attempt 计数。
8. 至少一个受控相对论 EFT 模型的确定性 amplitude/matching 全链验证。
9. synthetic background-only 和注入信号的闭环测试；不能要求单事件唯一恢复真实质量或 UV 模型。
10. 在输入充分的前提下复现至少一项公开基准曲线/计数/限制，并报告逐点差异。

复现容差应依据积分精度、数据数字化误差和后端差异预先声明，不能看到结果后扩大容差来制造通过。没有足够数据时，相关真实数据复现标 blocked，而非 skipped 后宣称全通过。

调试基准和正式搜索分开；发现 evaluator bug 后必须版本升级、使相关缓存失效并重跑受影响结果，不能只修正排行榜中的几个数。

## 12. 本轮执行顺序和交付要求

直接按下面的顺序开始，不要只交研究计划：

M0：检查工作区，创建项目级/阶段级 agent 说明，完成来源与数据审计，写 DATA_AUDIT.md 和 IMPLEMENTATION_PLAN.md。

M1：实现有测试的 NREFT rate → detector → Poisson likelihood 确定性闭环；完成 synthetic tests 和可获取的独立基准对照。

M2：接入经过审计的真实实验输入，或明确 blocked 的具体缺失项。能做 approximate recast 就给出有依据的近似、误差/敏感性分析和单独结果，不冒充官方复现。

M3：实现受控 Lagrangian/relativistic EFT 语法及至少一个完整 matching 示例，连通正式前向链。

M4：接 LangGraph、当前 run memory、结构/参数两层搜索和持久化。先做有限预算 smoke run；建议从约 10–20 个结构、每结构几十个参数评估起步，实际根据性能配置，不自动启动无上限长跑。

每个里程碑产出可执行代码和真实运行日志，后续里程碑不允许用 TODO/mock 冒充完成。遇到某个外部依赖或实验输入阻塞时，继续做不依赖它的任务，明确区分 completed、blocked 和 planned。

最终汇报：实际新增/修改的文件；实际执行的命令；测试通过/失败/未运行数量；已核验的数据；本轮具体运行的模型与参数评估数；能支持的物理结论；尚不能支持的结论；下一条准确的可执行命令。

项目第一轮的成功标准是：得到一个数据来源清楚、物理计算可核验、错误不被隐藏、能够继续扩展的理论搜索系统，而不是强行得到“一个解释 LZ 的最优新模型”。现在开始实际执行。

## 参考入口：逐一核验并写入项目引用记录

LZ 官方论文：
https://arxiv.org/abs/2609.02823

WimPyDD：
https://arxiv.org/abs/2106.06207

DirectDM 官方说明与 Python 仓库：
https://directdm.github.io/
https://github.com/DirectDM/directdm-py

核响应与 NREFT：
https://arxiv.org/abs/1308.6288

非弹性 EFT：
https://arxiv.org/abs/1409.0536

Likelihood-based inference：
https://arxiv.org/abs/1007.1727

这些是来源入口，不代表全部软件已安装、全部通道已实现，或数据已足以重建官方 likelihood。以实际审计和测试为准。
