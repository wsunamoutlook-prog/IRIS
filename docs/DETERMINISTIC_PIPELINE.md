# Deterministic evaluator v0.4

当前状态：已实现可运行、分阶段留档的**合成数据计算链**。官方 LZ 数值复现仍 blocked。

第五轮新增一个固定的 SM-singlet Dirac、CP-even、d5 Higgs portal 编译器，
连到现有核子 SS → O1 → Helm 前向链；`joint-physical-fit` 复用原联合似然，
连续拟合上游 Wilson 系数并每次重新计算两个互斥样本的物理计数。它是独立 CLI
物理拟合路径，尚未替换旧 `scan/agent` 的单样本通用语法评分。XENON1T 固定
公开模板的近似限制复算在 benchmarks 中单独运行，不改变主实验数据契约。

归档响应现在把 cancellation ratio、accuracy_unverified 与精度推断资格写入
阶段及拟合产物。缓存身份使用新的 adapter 哈希/后端版本；旧缓存和历史产物保留。
没有通过裁零、绝对值或 PSD 投影“修复”响应。可计算的正值也不自动获得误差保证。

## 固定参数链与外层搜索

```text
ModelSpec
  → schema / 声明范围检查
  → 核子双线性振幅与 leading-NR 匹配（NR 输入明确跳过）
  → 核响应、速度积分、dR/dER
  → 探测器迁移与效率、各观测 bin 的信号事件数
  → Poisson likelihood + 辅助观测，profile 背景归一化
  → 适用约束覆盖清单
  → 带哈希的阶段产物
```

`pipeline.evaluate_fixed(model, dataset, backend)` 无随机数、时钟、文件写入或提案行为。同一模型、数据和后端内容产生相同结果。固定参数指信号参数固定；背景 nuisance 由固定数值算法 profile。

`search.optimize` 在该接口外拟合信号参数。DE 使用固定种子、单进程，再做局部优化，受调用数与时间预算限制；这是可重复的有限预算搜索，不是全局最优证明。不同运行的墙钟截止可能影响已完成搜索范围，所以要同时审查 stop_reason、调用数和最终复算，而不只比较种子。

AI/provider 位于再外一层。当前 provider 是有限随机语法，无 LLM、自适应策略或付费调用。物理链不会执行模型文本。

## 阶段接口

`StageArtifact` 有 interface_version、stage、implementation_version、input_hashes、payload；artifact_hash 为排序、禁止 NaN 的 JSON SHA256。每阶段引用上一阶段哈希；核响应另引用后端哈希，探测器另引用数据哈希。模型、匹配、反冲能谱、bin 信号、profiled likelihood 和约束覆盖均可追溯。

最终固定点评估带 model_hash、nr_hash、analysis_id、dataset_hash、evaluator_version、backend_hash、inference_tier。`verify_stages` 可检测产物内容被改动或断链。它是完整性核对，不是签名认证或新的物理证明。

每次扫描的最佳点会经过一次计入预算的独立复算，结果在 `evaluations/<attempt>-<hash>.json`；attempt 引用该产物。运行自动保存源码、测试、配置、验证摘要和依赖锁的 ZIP 快照；大体积出版社归档由 SHA256 引用，需要保留原归档。旧代码/配置不能直接恢复进新 evaluator。

## 支持矩阵

| 后端 | 靶材 | 模型与通道 | 数据层级 |
|---|---|---|---|
| Helm | 合成天然氙 | O1、O11、两者组合；特殊 O1 ±delta | synthetic_test |
| WimPyDD 1.6.2 归档 W | **纯 Xe-129 或纯 Xe-131** | 弹性 O1/O4/O6/O10/O11，最多两个算符；保留 O4/O6 及 pn 干涉 | synthetic_test |
| 核子级相对论模板 | 随匹配后的后端 | Dirac SS、VV、AA、SP、PS、PP，leading nonzero NR order | synthetic_test |
| LZ 2026 响应/似然 | 未核验 | 阻塞，不退回合成分析 | blocked |

纯同位素靶材是明确的工程试验设定，**不是天然氙，也不是 LZ 的靶材声明**。归档缺 Xe-124/126，不补零、不重新归一化其他同位素、不形成完整天然氙归档总率。

归档接口限 0 < ER ≤ 38 keV，另检查 q ≤ min(q_max, 0.1 cutoff, 0.1 mchi)。模型上的 q_max 不是核结构精度保证。不外推到 248 keV。不支持该后端的非弹性过程。

## 核响应接口

隔离 Python 3.10 子进程只读取已核验的出版社源，导出数值 W_M、W_Sigma''、W_Sigma' 和固定参考探针。请求仅包含白名单靶材及 q 数组；禁止执行模型代码。子进程限 90 秒，共享缓存锁等待限 95 秒；源码和原 ZIP 每次准备均校验。

主进程采用 NIST 同位素质量、统一单位和归一化，并在同一 q 下使用归档 W，不调用归档的完整实验模拟。归档算符质量 0.931 GeV 与项目的 0.93891875434 GeV 不同：参考探针通过按 O6 的二次、O10/O11 的一次幂缩放系数统一约定。W 中自身的旧核结构常量保持原样，不冒充 LZ 更新版。

主进程独立实现二次型组合，与上游完整振幅函数逐点比对，另核对速度项为零、q→0 的 O1 核电荷、数值速度积分、干涉和耦合齐次性。这些验证确认适配与归一化，**不提供独立核结构精度认证**。

缓存包含请求、后端版本、源码哈希、归档哈希、靶材、能量网格和响应内容哈希。不同靶材/网格/版本不混用，不插值。发现负平方振幅报错，不截断成零。

## 拟合与统计

- `fixed_ratios`：质量 10–300 GeV、共同强度 0–100；系数乘 sqrt(strength)。
- `independent_pn`：质量 10–300 GeV，各算符的 p/n 系数各自乘 [-10,10] 内有符号因子；提案中的非零系数作为固定尺度，所有尺度、参数名和边界均留档。这是有限盒状参数域，非 Bayesian prior。
- 背景归一化 profile 在 [0,5]，显式检查两端；Gaussian auxiliary 的观测值和 sigma 来自数据对象。
- 背景-only 永远保留；零信号时质量不可辨识。pn/双算符退化和有限预算不能当作唯一物理解。
- 同一 analysis_id、数据、响应、拟合域内比较；不跨靶材或跨配置合并排行。外部约束未完成意味着 incomplete_coverage，非允许模型认证。
- `toys.json` 仍只校准固定模板。`calibrate-search` 则对每份背景模拟数据重跑声明的全部候选及同预算拟合，输出整个有限搜索的经验尾部概率、分辨率和 binomial interval。当前只有小样本工程演示，条件是背景真实归一化 1；不提供全 nuisance 空间覆盖率、不用于 LZ 发现声称。

## 实验入口门槛

1. 取得官方发布包并确认论文/合作组/版本/表格身份。
2. 核对事件或计数、背景 PDF、共享 nuisance、样本重叠、效率和探测器响应。
3. 取得与目标分析一致的核响应，预先声明比较容限。
4. 对一个固定公开模型复现谱、事件数和资料允许的统计结果。
5. 通过后单独启用 approximate_recast 或 official_reproduction；当前代码均拒绝这两个推断层级的扫描。

`inspect-release` 可只读盘点 ZIP/tar、校验内容哈希和 YAML 表名，拒绝 HTML 错误页与危险路径。成功盘点只意味着 inventoried_not_validated，不能自动解锁实验推断。

## 已发现的核响应精度限制

独立 pn 扫描发现归档 W 的部分对称二次型有很小的负特征值，在某些相消方向会产生负平方振幅。`benchmarks/nuclear_precision_audit.json` 保存两个靶材、三个响应通道的诊断。尚未证明具体误差来源，也未取得更高精度表。

处理方式：该参数点记为 unreliable_nuclear_response，保存坐标、模型哈希和原因，NLL 记 null。只给优化器内部一个拒绝哨兵值，不把它保存成物理似然。优化继续检查其余点，最终最佳点仍必须独立复算。真实 NaN/其他数值故障仍会使该候选失败。

有失效点的 attempt 明确标为 parameter_domain_coverage=restricted_by_invalid_points。无失效点被访问也不表示整个参数域已验证。相消区包括部分未出现负值的点，仍缺核响应精度保证；当前不能据此作精密限制。没有截零、PSD 投影、补表或偷偷收窄耦合范围。

## v0.3 数据、阶段与恢复加固

新增 `SyntheticDataset` 严格数据接口：原始提交 JSON 的 hash 先验证，再检查字段、计数类型/精确双精度范围、各向量长度、靶材/核后端/hash 一致性、注入与 bootstrap 声明。额外字段和身份冲突会被拒绝；重新计算 hash 不能让不一致的描述自动合法。该接口仍只能接受合成层级。

模型在 evaluator 入口重新通过 Pydantic 验证，防止未验证的 `model_copy` 更新绕过自旋等限制。`verify_stages` 必须看到完整六阶段及正确顺序，不能把空链或截断链当成功。`verify_evaluation` 另核对身份、分箱信号、总预期、似然、约束等重复摘要与对应阶段一致。它验证完整性，不代替物理重算或来源认证。

中断恢复保留已持久化的有效最好点和全部已预留调用，最终仍需占用预算独立重算；优化器内部 DE 状态没有恢复。JSONL 尾部截断、SQLite 与 JSON 不符、丢失已提交 JSON、损坏 ZIP 都明确拒绝，不能以丢弃文件来恢复预算。source gate 现在包括依赖锁和 pyproject；实际运行环境仍须保持一致。跨代码/evaluator/likelihood 版本不能覆盖重生成旧报告，应直接读取旧产物或用原快照环境。

速度分布的小 vlab / 小 vesc/v0 数值相消已修复，使用稳定函数与受控积分；不再将负数或非有限数值直接截成零。具体数值域及独立检验见 PHYSICS.md。

新增独立 `joint-profile` CLI，对明确声明互斥的合成样本、共享背景归一化及一次性相关 Gaussian 辅助观测做 nuisance profile。输入的是已含曝光与效率的期望事件数，不能重复乘曝光。它是多样本统计组件，尚未接到模型搜索的主似然，更没有启用 LZ 数据。见 JOINT_LIKELIHOOD.md。

`extended_nll` 保留历史的“已乘 yield 的 intensity”约定并明确文档；新增 `extended_pdf_nll` 接受归一化 PDF 并恰好乘一次 yield，极小 mixture 使用对数计算。事件点上的 PDF 值不能证明全 ROI 归一化，该责任仍属于上游模型。
