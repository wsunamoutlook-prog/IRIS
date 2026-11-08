# 联合结构—系数搜索：实现与验证记录

本轮按先写目标 MD、再实现的顺序进行。目标见
`JOINT_STRUCTURE_COEFFICIENT_SEARCH_GOALS_20261024.md`，运行方法与准确范围见
`JOINT_SEARCH_ABC_20261024.md`。本轮没有访问集群、启动付费 API、推送 GitHub，
也没有修改 LZ 数据、背景、匹配公式、unitarity 规则或 reward 公式。

## 已实现的区别

| 组别 | 结构和参数由谁提出 | 参数点如何计算 | memory |
|---|---|---|---|
| A | 旧 contact agent 提一个结构及一组初值 | 旧 DE 流程 | 旧摘要及最佳/最近卡片 |
| B | agent 联合提出结构、多个参数点及待验证关系 | 多初值 DE，另保留广域随机初始点 | 新的逐点 memory、关系证据、拟合反馈 |
| C | 与 B 相同的联合提案格式 | 直接计算 agent 参数批次及广域探索点，物理参数不调用 DE | 与 B 相同 |

B 已同步补齐；它不是只给旧 DE 加一段提示词。B/C 共用同一个 LangGraph 的
提案、验证、记忆及关系反馈节点，只在参数评估节点分流。整体信号归一化和
背景 nuisance 在三组中继续使用相同的 profile。因此 C 并非所有参数都由
agent 直接给定，也不能据此说绝对耦合常数已经被辨认出来。

A 同样使用扩展 contact catalog。这次 A/B/C 对比的是搜索方法，并不是给
之前的“九种／扩展空间”两组重新命名。

当前接入的是扩展 Dirac contact 空间。旧九种包含其中，但新入口并未把其他
spin、一般 pole/loop 也宣称为已接入。O3/O12 使用现有已验证响应；缺少开放
Xe124/126 Phi 响应的点仍返回能力缺口，不能给它们物理负分。

## 覆盖和学习

1. 按分支先做单项覆盖，再均衡覆盖 K，随后保持至少每四次一次的强制结构探索。
   没有 K<=3 限制；K 是构造坐标数，不是独立物理维数。
2. B/C 至少四分之一的初始/直接参数点由协调器做广域探索。后续 DE 子代不
   被冒充为均匀样本。agent 可以更新有界 K/坐标权重，也可以提出相关组合。
3. 每个计算点保存完整结构、质量、分裂、系数、q、reward、状态及拟合反馈引用。
   上下文检索同时包括高分、低分和失败反例；完整记录保留在磁盘。
4. agent 可以在计算前提出参数关系假说，系统用实际两点结果给出支持、反驳
   或无法判断，并注明改变了哪些坐标。多参数同时改变不能当作单参数因果证明。
5. 缺响应、数值失败、明确物理失败及基础设施故障分开处理。普通失败不终止
   下一个候选；未知 API/worker 结果保留 reservation，不能盲目重发。

这里的学习是利用上下文与记忆改变后续提案，不是训练模型权重。流程测试
不能证明真实 LLM 会学得好，也不能证明 C 比 B 更优。

## 旧版保留与代码

- 旧文件快照、SHA-256 和起始 Git HEAD：
  `benchmarks/joint_search_20261024/baseline/manifest.json`。
- 新入口：`src/dm_discovery/joint_search.py`。
- 提案/覆盖规则：`src/dm_discovery/joint_policy.py`。
- 完整参数和关系记忆：`src/dm_discovery/joint_memory.py`。
- 对既有模块的改动仅为：DE 接受可选多点初始种群、ledger 支持独立的
  direct-point 计数、多进程 dispatcher 支持该计数。未提供新参数时旧行为保留。
- 旧 `contact_search.py`、Claude transport、`unified_context.py`、两阶段脚本及
  `random.md` 与快照逐字相同。测试还加载了保存的旧 optimizer，确认旧路径
  与扩展后默认路径输出相同。

## 验证产物

当前源码指纹：
`1f5f5bde5910363dc37634f7bfb0693a6117b74a7618870d85c538f9158a3cf8`。

| 检查 | 实际结果 | 产物（位于 `benchmarks/joint_search_20261024/`） |
|---|---|---|
| 联合搜索专项测试 | 38 项通过，包括真实本地多进程一致性 | `joint_focused_final.xml` |
| 项目完整验证 | 1602 passed，0 failed，0 skipped；937.66 秒 | `validated_full_suite/validation_summary.json`、`validated_release_console.txt` |
| 两个种子的 A/B/C mock 对照 | 160 次 mock 提案、1920 个参数点；同一组/种子 320 点 | `validated_mock_comparison/summary.json` |
| 断点续跑与完成后重放 | 每组都先停一轮后恢复，再重放；work journal 未增加重复工作 | 各 mock 子目录的 `checkpoints.sqlite`、`work.jsonl` |
| 关系反馈 | B/C 同时产生支持和反驳；专项测试验证未评分点返回无法判断 | mock 子目录的 `rounds/`、`contexts/` |
| 最大支持集合构造 | K=45 弹性、K=39 吸热/放热，batch=4/8 均通过 schema/构造 | `validated_full_support_schema.json` |
| 500 次调度演练 | 各分支自适应探索均不低于 25%；没有提案调用或物理点 | `policy_dry_run.json` |
| 独立振幅/匹配证书重跑 | 1440 次逐自旋恒等检查，0 失败；旧九种保留 | `validated_matching_inventory/summary.json` |
| O3/O12 固定前向检查 | 新 direct-point 路径的 q、拟合信号计数与同响应参考完全一致 | `validated_fixed_forward/summary.json` |
| 真实二维反馈入图 | 完整 bin 反馈已进入下一轮 context；在 provider 节点前停止 | `validated_fixed_forward/contexts/0003.json` |

固定点均为 m=1000 GeV、delta=365 keV，预先声明 q 绝对容差 1e-5，
拟合信号计数相对容差 2e-8：

| 控制点 | q | 拟合信号计数 | 与参考 q 差 | 与参考计数相对差 |
|---|---:|---:|---:|---:|
| O3 | 8.38411715152256 | 0.9710374145549958 | 0 | 0 |
| O12 | 8.626692951691211 | 0.9710799458781428 | 0 | 0 |

这两点是预先指定的历史控制点，只做实现回归；不是 agent 新找到的模型，
也不是新的独立实验复现。整个固定点检查为 2 次 direct-point 计算、0 次 DE、
0 次 provider 调用。LZ 数据 hash 为
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`，
背景 hash 为
`bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`。

中途两次主动中断全套测试，是为了补充长任务预算、上下文和极端权重边界；
中断记录分别保留，未计为通过。以 `validated_*` 文件和上述源码指纹为最终结果，
其他较早的 mock/验证目录保留为实现过程记录，不混入最终数字。

执行过的主要命令：

```sh
.venv/bin/python -m pytest -q tests/test_joint_search.py --disable-warnings --maxfail=3 --junitxml benchmarks/joint_search_20261024/joint_focused_final.xml
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python benchmarks/joint_workflow_checks_20261024.py --output benchmarks/joint_search_20261024/validated_mock_comparison
.venv/bin/python benchmarks/contact_onshell_matching_20261023.py --output benchmarks/joint_search_20261024/validated_matching_inventory
.venv/bin/python benchmarks/joint_fixed_forward_20261024.py --output benchmarks/joint_search_20261024/validated_fixed_forward
```

复跑时使用新 output 目录；已有产物不覆盖。本机沙箱拒绝多进程通信时，首次
并行测试如实失败；在允许本地进程通信的环境重跑后通过。未跳过并行检查。

## 如何解释对照

每个 mock 种子分配三组各 320 个参数点：A/B 各 20 次提案，C 40 次。
两个种子共 160 次 mock 提案、1920 个参数点。mock 只使用三个构造坐标的
数学目标函数，目的是在小预算内实际走到自适应阶段，并检验断点与反馈。
其 q 不是 LZ 统计量，不能和历史 8.8 等真实 recast 结果比较。

真实 catalog 的 45/39/39 个 eligible 坐标共有 123 个分支内单项，再有
123 个均衡 K 批次。20 轮真实 pilot 仍处于预热阶段，不能称已验证成熟
自适应搜索。相同物理点预算下 B/C 的提案次数、覆盖和预热阶段会不同，
必须一起报告；要隔离优化器的单独因果作用，还需固定支持序列的额外对照。

当前没有新增“最佳物理理论”或真实 agent 搜索质量结论。实验层级仍为
`approximate_recast`，`global_pvalue=null`。
