# B/C 交错搜索、分层 memory 与组合反馈

本轮只改本地搜索编排。数据、背景、振幅构造、核匹配、unitarity 与
profile likelihood 未改；没有连接集群、修改正在运行的 D、提交作业、
调用真实 API 或生成新的 LZ 拟合结果。

## 新规则

`JointConfig.structure_policy="interleaved_v1"` 为 B/C 默认策略。
前24个提案按三个运动学分支和四个 K 层交错：K=1、2--3、4--8、9--Kmax。
完整目录每层6轮，每个分支每层2轮。小目录删除空层并循环剩余层。
随机先验是层内 K 均匀、给定 K 后无放回均匀抽支持；不是对所有振幅均匀。
第25轮起，每连续4个提案槽有一个强制探索槽，轮换 K 层；剩余槽可让 agent
选新组合、使用有界权重或重访。失败提案占用原槽，不再卡在单项预热。
实际100轮调度：24启动轮 + 76自适应轮，其中19个自适应轮强制探索。
B 的 DE 初始种群和 C 的直接参数批次各保留至少25%的广域随机点；
DE 子代不算均匀探索样本，这与结构探索是两个不同配额。

`search_metric="q"` 仍为默认优化目标；reward/复杂度保留为事后诊断。
单项高低分不删除组合。权重只影响自适应建议，不改变强制探索分布。
B 保留 agent 种子加 DE，C 直接算 agent 参数批次；两者继续 profile 同样的
归一化与背景。没有更改种群、迭代数或总预算的默认值。

## Memory 和反馈

上下文依次预留全局目标冠军、相关多项好例/反例、实测组合关系的两端证据，
再加入组成单项、失败类别、近期点及相关补充。每层的可用数、实际选中数、
目标名额和缺失类别均记录；不会把尚未计算的组合写成低分。
完整历史留在不可变文件中，上下文中只有按字节预算挑选的证据。
完整最新二维 bin 图保留一份；历史点只附标量诊断，避免重复超限。
如果必需内容本身超过上限，在 API 调用前明确失败，不偷偷删 bin。

组合反馈规范化零系数，区分声明的支持 K 和实际非零构造数；只有分支、
质量和分裂匹配，且其他系数保持不变时，才标记增删块、相对符号或单块
系数对照。全局符号翻转单独标记。多参数一起变的对比不能当作受控探针。
所有关系保留两端参数点和哈希，未评分端点只产生 inconclusive。
q 差值包含同规则下的 nuisance/归一化重拟合，不是单独的干涉项、显著性，
也不能相加为复杂组合的预测。

提示词给出可选的“基准/零掉一块/翻转该块符号”三点建议。实际 provider
可以选择是否提出，系统不会捏造缺失点或暗中追加预算。mock 已实际提出
这些探针；B 的反馈使用被计算的原始种子，不把 DE 后代冒充受控对照。
关系识别目前是有界的基准点对比与匹配历史检索，不穷举所有 O(N²) 点对。

## 兼容与范围

新合同版本为 `joint-structure-coefficient-4`；旧 checkpoint 不能静默切换。
`--structure-policy legacy_sequential` 保留旧调度；它不是完整旧程序的替身。
完整修改前代码在本目录 before/ 中。两份既有集群恢复脚本逐字未改。
C 核心入口使用无损的基准行＋逐行明确数值覆盖协议，避免大组合中反复输出
相同系数；没有插值或增加点数。48项×75点的离线适配器与解码回归通过，
任意稠密变化仍可能超过输出上限，已知截断记未评分提案并反馈，
未知传输结果仍停止派发，避免重复计费。没有自动迁移历史作业。

当前仍只覆盖这条 B/C 已接入的 Dirac contact 搜索空间；没有借此次编排
修改宣称新增 spin、pole/loop、核响应或理论完备性。

## 验证

- 新增/相关回归：80 项通过，包含串并行一致、完整 bin 保留、
  密集48项参数 memory、证据哈希、截断处理、q/reward 冲突与恢复预算。
- 全项目：1644 passed，0 failed，0 skipped。
- B/C 各100轮 mock、各1600个数学参数点；均从首轮断点继续，完成后重放
  没有重复工作。B 1600 DE 点，C 1600直接点，真实 API 调用0。
- 额外串行／2 CPU 对照：B/C 各8轮、每种执行方式128点，包含多项组合；
  完整逐点记录一致，证据在 parallel_multiterm/receipt.json。
- mock 使用3个构造坐标；完整45/39/39目录另外做纯调度验证。
  同一100轮调度中旧策略全是单项，新策略实际安排单项和多项。
  这不是物理评分对照，更不是已验证真实 agent 的学习能力提高。
- 首次受沙箱限制的多进程检查保留；随后在允许本地进程通信的环境通过。
  长流程辅助脚本第一次读取原始 inventory 时缺少派生 max_degree，已按原
  加载器相同规则补上；失败日志保留，最终证据为 mock100_v3/。
  第一次全回归在844项通过后主动中断，以加入密集 C 输出修复；该次不算
  完整验证，记录保留于 interrupted_validation_before_patch_transport/。

源码 `92e1775641d251133d58f938fe9f8816241926aa06e85cda91ac3dfcdfeab4a7`；evaluator `deterministic-evaluator-0.26.0`。
mock dataset=`joint-mathematical-fixture-v1`，background=`no-experimental-background`，
inference tier=`synthetic_test`，global_pvalue=null。真实实验输入保持原冻结
合同，本轮没有新的实验分数。

## 实际命令

```sh
.venv/bin/python -m pytest -q tests/test_interleaved_search.py tests/test_joint_search.py tests/test_joint_campaign.py tests/test_q_first_search.py
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python benchmarks/bc_interleaved_checks_20261024.py --output benchmarks/BC_interleaved_20261024/mock100_v3
```

复跑需使用新 output 目录，以上目录已存在。后续真实运行必须使用新合同，
重新核对相应源码的 validation/matching inventory 凭据；本轮未部署。
