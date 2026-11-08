# Q-first 搜索更新（2026-10-24）

新运行默认 `search_metric="q"`：在通过原有物理和数值检查的候选中，最大化原有 signed q。
reward 和复杂度照常记录，留作事后比较，不再参与 q 模式的 DE、候选保留或搜索偏好。
没有把 `complexity_weight` 偷改成零；reward 仍有原来的含义。

## 已修改的链路

- Unified DE 和 joint A/B/C 使用同一个显式目标；A/B 的参数优化、C 的直接参数点选择一致。
- `best` 对应所选目标，`best_q` 与 `best_reward` 各自保存真正的最优点，可能不同。
- 自适应 F 分布、parent 排名、memory 筛选、二维残差反馈及 provider 指令均使用所选目标。
  joint memory 优先保留全局目标冠军，再提供相关支持、反例和不同失败类别。
- 原有 25% 探索安排、参数范围、核响应、profile likelihood 和 unitarity 硬门槛不变。
- 数值失败、缺响应和物理失败保持不同状态；即使错误记录带有很大的 q，也不能成为冠军。
- 目标写入冻结的运行合同。改变目标或源码的 checkpoint 不能直接续跑。
  保留 `search_metric="reward"` 作为明确的旧规则对照；没有重写旧结果。

## 验证证据

当前源码：`14dbc8322eaadf5240c8e3a484746355474906c05efba5495d65b1fd21ba75b4`；物理 evaluator：`deterministic-evaluator-0.26.0`。
完整验证：**1620 passed，0 failed，0 skipped**。

```bash
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
```

新回归位于 `tests/test_q_first_search.py`：刻意设置 q 与 reward 排序相反，
检查 SciPy 实际收到的目标、真实本地多进程与串行一致、两个冠军分别记录、失败排除、
provider/parent/残差反馈选择，以及 A/B/C 的 checkpoint 恢复和目标不匹配拒绝。
原有 reward 模式与保存的旧 DE 实现逐字段比较；只新增了明确的目标和双冠军诊断。
旧 mock 测试原先只有 reward 的记录现在显式提供 q；运行时没有用 reward 冒充缺失的 q。

14 项针对性测试全部通过；另完成 500 轮数学 mock 长流程，500 轮主冠军均与最高 q 一致，
双冠军引用完整，真实 API 调用为 0。长流程凭据为 `benchmarks/q_first_search_20261024/long_mock_receipt.json`。
这些 mock 的分数不是 LZ 拟合结果。

本地 `cluster/abc100_status.py` 同时兼容旧版主冠军和新版独立 reward 冠军；
已用本轮 A/B/C 数学测试的逐点结果独立核对查询输出，3 组均通过。没有上传该脚本或连接集群。

完整测试日志及精确源码凭据在 `benchmarks/q_first_search_20261024/full_validation/`。
早期测试输出保留在同目录：一次沙箱限制了多进程 socket，后在允许本地进程通信的环境验证；
一次旧测试要求结果字典完全没有新字段，已改为验证全部旧字段和 DE 轨迹仍一致。
长流程抽查还发现 unified memory 没有复制两个冠军，已补上指向完整不可变结果的摘要引用，
并增加完整 unified graph 恢复与汇总测试；第一次全回归在 827 项通过后主动中断，未当作通过。
最终以上述完整验证为准。

## 部署与科学范围

本次真实 API 调用 0，新实验拟合 0，cluster 修改 0。正在运行的 D 使用原冻结代码继续运行，
没有停止、重启或被悄悄切换目标。以上默认值适用于后续使用新源码启动的 unified/joint 运行。
旧 benchmark 驱动和历史排名不是新协议的证据，复现应使用其原始冻结源码。

固定结构中只有在复杂度成本不随参数改变时，最大化 q 与 reward 才等价；
精确零系数/相消可能改变成本，不能无条件宣称两种搜索轨迹相同。
更高 q 只表示当前条件似然下拟合更好；本次没有产生新的 LZ 最优值，
也没有完成搜索策略的统计校准，`global_pvalue=null`。

新的有限 mock 命令示例（纯流程测试，不读实验拟合，不调用 API）：

```bash
.venv/bin/python -m dm_discovery.joint_search --arm B --mode mock \
  --search-metric q --rounds 4 --population 8 --generations 1 --batch-size 8 \
  --point-budget 64 --api-budget 4 --workers 2 \
  --output benchmarks/q_first_B_mock_new
```

输出目录需使用新的名称。物理/真实 provider 运行还必须沿用冻结输入、当前源码验证的
匹配 inventory、明确预算与已有凭据授权，不能将上面的数学 mock 得分当作实验结果。
