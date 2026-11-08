# Bootstrap 振幅分支：目标、边界与验证顺序

状态：**第一阶段有限构造与独立基准已完成**，证据见
[第一阶段报告](BOOTSTRAP_AMPLITUDE_REPORT_20261023.md)。随后已完成有限核匹配
adapter 与本地等预算对照，见 [第二阶段报告](BOOTSTRAP_ADAPTER_REPORT_20261023.md)。
以下保留第一阶段的范围记录；其中“不启动搜索”指该理论基准阶段。
旧搜索已经保存，第二阶段未调用真实 API 或集群。

## 1. 可回溯的原搜索基线

- 仓库：https://github.com/wsunamoutlook-prog/dm_discovery
- 原搜索提交：`1ecb3a4bad0a24c0bc0e6ce3921a1f97966b03da`。
- 保存标签：`search-baseline-pre-bootstrap-20261023`。
- 本分支：`bootstrap/amplitude-consistency`，从上述提交创建。
- 基线说明：[SEARCH_BASELINE_BEFORE_BOOTSTRAP_20261023.md](SEARCH_BASELINE_BEFORE_BOOTSTRAP_20261023.md)。
- 最新检查：[THREE_SPIN_CPL20_CHECK_REPORT_20261023.md](THREE_SPIN_CPL20_CHECK_REPORT_20261023.md)。

保持历史候选、报告和原始结果不变。新实验使用新的配置、产物目录和版本标识，
不覆盖旧结果。新产生的 SQLite 运行检查点仍在本地；Git 中保存的 JSON
证据不等于完整的活动 LangGraph 数据库备份。

## 2. 要检验的研究假设

保留 amplitude-first 表示 `M = sum_a F_a A_a`。优先研究能否直接构造
**满足关联约束的整组 F**，减少当前独立抽样产生的无法构造、无法匹配或
无法稳定评分的候选；不预设 bootstrap 一定改善拟合，也不把高分作为物理一致性的证明。

20 轮基线有 13 个未支持构造，仅 2 个候选获得有效评分。这首先说明当前
抽样与实现覆盖脱节，不证明这些提案在物理上全部不成立，也不证明数据没有问题。
新分支先隔离理论构造问题；LZ 数据和背景不变。

## 3. 保留的物理与搜索边界

- 入射 DM 的 spin 0、1/2、1 均保留；generic 坐标分别为 4、16、36 个。
  该计数不等于有限阶 local contact 空间已经完整，也不等于全部方向均已核匹配。
- 核子通道 N=p,n；弹性与两暗态跃迁、逆过程、species/self-conjugacy
  条件分开声明。不默认施加 P、C 或 CP，不要求先构造 Lagrangian。
- contact、physical poles 和受约束 loop 都保留在正式框架内。
  各自实现到哪里、验证到哪里单列，不能用少数熟悉模板替代整个理论空间。
- 保留至少 25% 探索。关联 F 的构造可能改变原来的独立 Bernoulli 开关先验；
  必须显式报告这种改变，并与原策略比较，不能声称两种先验相同。
- Agent 提议结构、物理中间态及允许的函数族；确定性模块执行约束与评分；
  DE 优化剩余连续自由参数。数值未决、未支持和物理不通过保持不同状态。
- LZ 数据、背景、已验证核响应和 likelihood 暂不改变。缺核匹配的振幅
  可以做理论检验，但不能假装已经能对数据评分。

## 4. 第一阶段：微扰 on-shell 构造，不直接声称完整 S-matrix bootstrap

先以 spin-1/2 两暗态核子散射作可核查的理论基准，再扩展到 spin 0、1。
这只是验证顺序，不是删除其他自旋。工作分解为：

1. **固定有限问题。** 列明外态、允许的中间态、质量条件、能区、微扰阶数、
   局域动量阶数及解析结构。可先研究四费米子局域项 `d_op <= 8` 的候选截断，
   但覆盖范围必须通过生成元、关系和秩分析确定，不能直接引用 generic 16 维计数。
2. **坐标和局域性。** 区分 generic spin chart 与 local contact 生成规则；
   由代数变换导出坐标分母，在完整逐自旋 M 中验证表观奇点消除。
   特殊运动学采用稳定的等价表示，不靠 spin-summed 结果掩盖相消误差。
3. **真实 pole。** 声明物理中间态，用合法三点振幅构造 factorized residues；
   检查 crossed/inverse channels 中需要的关联。不能把任意 rational 分母当 mediator。
4. **Loop。** 对声明的低阶振幅与中间态计算 cuts，单独控制 rational、local
   和 subtraction 项。并非每个 loop 都必须有同一外部过程的 tree amplitude；
   必须检查其 cut 两侧实际需要哪些低阶过程。
5. **微扰 unitarity。** 明确 flux 和 partial-wave 归一化及开放通道。
   若 `S_J = I + 2 i a_J`，保留通道块满足 `Im a_J - a_J^dagger a_J >= 0`；
   完整封闭通道集合满足等式。按微扰阶数展开检验，不能把实 tree amplitude
   当作全阶精确振幅并因缺失 loop 吸收部直接判错。以双通道 tree 的非对角耦合
   产生高一阶对角吸收部作为必要单元基准。
6. **后续再评估色散/positivity。** 约束正确扣除极点、处理自旋运动学后的振幅组合，
   不简单要求每个 `F_a >= 0`。有限阶解析 ansatz、有限 J 和有限采样不能冒充
   对全能区所有通道的证明。

可以研究的表示为 `F = F_poles + F_cuts + F_local/subtraction`。
这是一种待实现的组织方式，不代表当前已能生成任意该形式的振幅。
核子的复合结构、强子阈值和可能的 QED 红外问题必须限定处理域；
低能点核子有效振幅不能直接外推为全能区 UV 理论。

## 5. 验证与进入搜索的条件

先完成独立理论验证，再接数据评分：

- 与已知振幅逐自旋比较，覆盖 local、pole 和选定的一阶 loop；
  同时提供应失败或应未支持的负例。列明解析恒等、数值抽查和覆盖证明的区别。
- 检查维数、逆过程/适用 crossing、残数、cuts、特殊极限及阈值附近的稳定性。
- unitarity 不能放宽成 reward 惩罚；物理不通过拒绝，数值失败保留未决并反馈原因。
  新检查与旧 gate 的适用条件须先对齐，不能无说明地替换。
- 物理 evaluator 改动后更新版本、使受影响缓存失效，并保存新 source fingerprint
  对应的验证证据。基线的 1356 项通过不能自动继承。
- 小规模对照采用相同数据、背景和明确的计算预算；分别记录有效候选比例、
  物理调用数、数值失败率、成本、原始 q 和结构 reward。
  历史最佳只作为单独对照，不混入无历史信息搜索后宣称新发现。
- 保持 `inference_tier=approximate_recast`、`global_pvalue=null`；
  新搜索策略没有完成统计校准前，不借用旧策略的显著性。

## 6. 完成标准与本次状态

每个功能分别记录：定义明确 / 已实现 / 单测通过 / 独立物理验证 /
已接入核响应与数据 / 已进入搜索。新内容不自动继承旧版的验证状态。
第一项交付应是有限 grammar 的精确定义、覆盖说明和独立振幅基准，
不是立即启动大量搜索。实验章节、观测数据和背景保持不变。

### 本轮具体实施合同

- 首个实现为两个可区分 massive Dirac 暗态与点核子 p/n；一般复跃迁系数由
  Hermitian 物种矩阵参数化，允许对角和非对角项。spin 0/1 的旧实现不删除，
  但本轮不把新构造未经验证推广给它们。
- 复用 714 个冗余 `d_op <= 8` Lorentz 收缩生成项；用整组相关坐标变换定义 F。
  不声称它们是 714 个独立物理结构。generic chart 在奇异点不给伪有限 F，
  通过相同局域构造的 regular matrix 求值；列明此处与任意独立 F 抽样的区别。
- factorized scalar t poles 从两暗态 S/P 三点耦合和核子 S/P 耦合生成，
  可选已声明 X/Y scalar-pair 自能；不声称覆盖全部 mediator 或 loop 拓扑。
- 增加包含显式对角/跃迁项的耦合 partial waves 与两体相空间 cut 检验。
  tree 的必要范数界和 `Im a^(1)=a^(0)†a^(0)` 分开；cut 本身不是完整 loop。
- 独立参考使用另一套 gamma 表象与显式逐自旋 Born 振幅，以及独立色散积分。
  预声明相对容差：正常点振幅 2e-10、坐标重建 2e-8、相空间 cut 2e-7、
  自能色散 2e-7；接近零的矩阵使用声明绝对尺度，不以零作相对分母。
- 与旧版比较的是同一已知振幅的逐点预测及旧门槛，不把这一轮说成拟合排名改变。
  先做 targeted tests 和独立基准，再做本地回归；新输出带版本和哈希。

文献定位（需按各文献假设使用，不直接继承其完备性）：

- Durieux et al., [Constructing massive on-shell contact terms](https://arxiv.org/abs/2008.09652)：generic basis 与 local contact 生成规则。
- Hebbar, Karateev, Penedones, [Spinning S-matrix Bootstrap in 4d](https://arxiv.org/abs/2011.11708)：自旋、crossing 与 partial-wave unitarity。
- Bern, Dixon, Kosower, [On-Shell Methods in Perturbative QCD](https://arxiv.org/abs/0704.2798)：cuts 与 rational 项。
- Paulos et al., [The S-matrix Bootstrap III: Higher Dimensional Amplitudes](https://arxiv.org/abs/1708.06765)：有限解析参数化及截断。
- de Rham et al., [UV complete me: Positivity Bounds for Particles with Spin](https://arxiv.org/abs/1706.02712)：有自旋振幅的 positivity 条件。
