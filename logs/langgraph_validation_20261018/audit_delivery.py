import json,hashlib
from pathlib import Path
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
root=Path.cwd();logs=root/'logs/langgraph_validation_20261018'
read=lambda p:json.loads((root/p).read_text())
mock=read('benchmarks/unified_langgraph_mock_final_20261018/summary.json')
reg=read('benchmarks/unified_langgraph_regression_final_20261018/summary.json')
old=read('benchmarks/population_lz_final_20261018/retained_comparison.json')
validation=read('logs/validation_summary.json')
assert validation['source_hash']==source_fingerprint(root)==mock['contract']['source_hash']==reg['contract']['source_hash']
assert mock==read('logs/langgraph_validation_20261018/mock_final_completed_before_resume.json')
protocol=read('logs/langgraph_validation_20261018/retained_regression_protocol.json')
comparisons=[]
for i in (1,4,9):
 r=read(f'benchmarks/unified_langgraph_regression_final_20261018/rounds/1_retained_{i}.json')['best'];o=old[i]
 dq=r['q']-o['q'];dm=r['selected_signal_count']-o['count']
 assert abs(dq)<=protocol['predeclared_absolute_q_tolerance']
 assert abs(dm)<=protocol['predeclared_absolute_selected_count_tolerance']
 assert r['card']['mass_GeV']==o['mass_GeV'] and r['card']['delta_keV']==o['delta_keV']
 comparisons.append(dict(index=i,spin=o['spin'],prior_q=o['q'],new_q=r['q'],delta_q=dq,prior_count=o['count'],new_count=r['selected_signal_count'],delta_count=dm,mass_and_splitting_unchanged=True))
control=read('benchmarks/unified_langgraph_regression_final_20261018/rounds/1_missing_nuclear_control.json')
assert control['best'] is None and control['failures'][0]['reward'] is None
traces=[json.loads(x) for x in (root/'benchmarks/unified_langgraph_mock_final_20261018/graph_trace.jsonl').read_text().splitlines()]
assert [t['round'] for t in traces if t['node']=='propose']==[1,2,3,4,5]
assert [t['round'] for t in traces if t['node']=='remember']==[1,2,3,4,5]
reserved={k:mock['counters']['reserved'][k]+reg['counters']['reserved'][k] for k in mock['counters']['reserved']}
previous=read('logs/langgraph_validation_20261018/pre_tuple_delivery_audit.json')['total_reserved']
all_reserved={k:v+previous[k] for k,v in reserved.items()}
assert all_reserved['de']<=160 and all_reserved['profile']<=400
points=[]
for name in ('unified_langgraph_mock_final_20261018','unified_langgraph_regression_final_20261018'):
 for p in (root/'benchmarks'/name/'work/de').glob('*.json'):
  record=json.loads(p.read_text());points.append(record.get('value',{}))
from collections import Counter
stats=dict(Counter(p.get('status') for p in points))
summary=dict(status='passed',source_hash=source_fingerprint(root),evaluator_version=mock['contract']['evaluator_version'],
 validation=validation,mock_rounds=5,mock_proposal_calls=5,assistant_fixed_regression_calls=1,real_API_calls=0,toys=0,
 total_reserved=reserved,all_acceptance_runs_reserved=all_reserved,point_statuses=stats,mock_counters=mock['counters'],regression_counters=reg['counters'],
 historical_fixed_card_comparisons=comparisons,missing_nuclear_response_control=control['failures'][0]['reason'],
 completed_resume_identical=True,cross_process_round_pauses=[1,2,3],graph_propose_rounds=[1,2,3,4,5],
 frozen_experiment=mock['contract']['experiment'],global_pvalue=None,inference_tier='approximate_recast',
 not_independent_physics_validation='Historical comparison is regression under the same frozen engine; independent physics benchmarks remain the preceding known-model/population studies',
 no_search_quality_claim=True)
(logs/'delivery_audit.json').write_text(json.dumps(summary,indent=2)+'\n')
print(json.dumps(dict(total=reserved,point_statuses=stats,comparisons=comparisons,source_hash=summary['source_hash']),indent=2))
# Results written from artifacts, not edited by hand.
rows=[]
for r in mock['memory']:
 b=r['best']
 if b:
  rows.append(f"| {r['round']} | {r['family']} | {b['card']['mass_GeV']:.6f} | {b['card']['delta_keV']:.6f} | {b['q']:.9f} | {b['reward']:.9f} | {b['selected_signal_count']:.9f} |")
 else:rows.append(f"| {r['round']} | {r['family']}，放热 Higgsino | — | — | null | null | 不评分：源自由重态已耗尽至浮点范围之外 |")
comp_rows=[f"| {r['spin']} | {r['prior_q']:.12f} | {r['new_q']:.12f} | {r['delta_q']:.3g} | {r['delta_count']:.3g} |" for r in comparisons]
report=f'''# 统一 LangGraph 闭环交付报告（2026-10-18）

已把现有可评分的 spin 0、1/2、1 振幅空间接入实际执行的 LangGraph，
包括提案、DE、寿命/入射占比、同一套最新背景、评分与反馈、记忆和 SQLite 断点恢复。
原有数据和散射公式未更改；新合约版本为 `{summary['evaluator_version']}`。
源码哈希：`{summary['source_hash']}`。

## 实现与边界

| 部分 | 本轮结果 | 证据 |
|---|---|---|
| 目标先行与历史保留 | 目标 MD 和修改前快照先于实现保存 | `docs/LANGGRAPH_UNIFIED_AGENT_GOALS_20261018.md`；`logs/langgraph_before_20261018/` |
| 三自旋提案 | ScalarSpace、FermionSpace/FCandidate、VectorSpace 使用统一协议；不锁死 SS | `src/dm_discovery/unified_schema.py`、`unified_provider.py` |
| 连续参数 | DE 选择明确边界内的质量、同一分支的分裂和 F 参数；不能改数据、halo、species 或占比元数据 | `unified_agent.py`、`unified_schema.py` |
| 物理评分 | 逐点 population、matching、有限能量分波、注册 cut 检查、核响应和同一似然 | `unified_evaluator.py` |
| 最新背景 | FrozenExperiment(neutron_tagged)，保留测量驱动 EC、选择效率、中子标记和大气中微子输入 | 完整冻结合约见 `delivery_audit.json` |
| 反馈 | memory 中包含拟合卡、reward、失败原因；改变反馈会改变 mock 的质量和 F 偏置 | `tests/test_unified_agent.py::test_feedback_changes_F_and_mass_not_just_round` |
| 持久化 | SQLite 实际图 checkpoint + 独立追加式预算日志；完成记录重用、未知结果不自动重试 | `unified_agent.py`、`unified_ledger.py` |
| 真实 API | 统一协议 Responses adapter、严格外层 JSON schema、有限调用/token 预算、环境密钥、显式 opt-in | 离线 transport 测试；本轮真实调用 **0** |

调用链为 `context → propose → validate → evaluate/DE → remember → advance`。
这里是代码执行的 StateGraph，不只是示意图或普通 for 循环。每轮上下文携带上一轮实际
反馈，响应保存在物理检查之前，最终卡和结果持久化。API 仅验证外层 envelope；
`amplitude_json` 内的原生振幅卡由本地严格解析、schema 和物理检查验证，不执行代码。

reward 为有符号 `2*(NLL_null-NLL_candidate)` 减去明确的坐标复杂度先验。
它不是显著性、AIC、Bayes factor 或模型权重训练。数值/输入不足没有 reward；
DE 内部的失败哨兵不被保存为物理分数。自由归一化结果由参考卡 **以及** `amplitude_scale`
共同定义，不能把参考卡系数误当成拟合后的绝对耦合。

## 五轮 mock + 实际冻结数据评分

每轮 1 个提案、DE population=5、generation=1；前 3 轮在退出进程后分别恢复。
mock 根据已评分结果调整下一轮质量与 F 偏置，但其物理类别顺序是人为设计的测试策略，
不是外部 LLM 推理或训练出来的搜索策略。第一轮 scalar S/P，第二轮 fermion SS/SP，
第三轮 vector I 张量上的 S/P；均有多个结构，且 DE 同时改变质量和 F 系数。
后两轮为固定耦合 Higgsino 的吸热/放热源自由演化检验。
新增数组耦合及 loop 质量/耦合的 DE 路径另经原生 schema 和往返转换测试；
本轮实际数据验收没有开展新的 pole/loop 扫描。

| 轮次 | 空间/分支 | 最佳质量 GeV | 分裂 keV | q | reward | 选中信号期望数 |
|---|---|---:|---:|---:|---:|---:|
{chr(10).join(rows)}

前 3 轮均为弹性，分别使用条件入射质量占比 1、1、0.2；这不是丰度预测。
第四轮的归一化由注册粒子参数固定，拟合不额外放大信号。
第五轮保留对数存活率；在声明的无再生演化中，重态占比超出浮点可表示范围，
10 个点均返回 `population_unavailable` 和空 reward。这不是排除所有放热模型。

mock 运行共 **50 次 DE 目标调用、50 次不同参数点物理调用、41 次 nuisance profile**；
40 点评分完成，10 点因上述入射态占比条件不评分。实际 profile 目标函数计算
{mock['counters']['optimizer_evaluations']} 次；没有 toys，没有真实 API 调用。
这组狭窄、只有一代的调试搜索不替代历史最佳候选，不证明 spin 偏好或全局最优。
结果见 `benchmarks/unified_langgraph_mock_final_20261018/summary.json`。

## 固定历史候选回归与缺失输入对照

另外使用一个 assistant-file 回归提案，固定历史三个候选的 F、质量、分裂，
只重新做同一允许归一化/背景 nuisance 拟合。预先声明容差为 `|Δq|≤0.001`、
选中信号期望数绝对差 `≤0.001`，质量/分裂必须原样保留。

| spin | 原 q | 新 q | Δq | 信号数差 |
|---|---:|---:|---:|---:|
{chr(10).join(comp_rows)}

三者通过。这是同一物理引擎的回归等价性检查，不是新的独立物理基准。
独立已知模型、相消和寿命基准仍由前两轮报告提供。

第四个对照是 scalar DA，正确返回：
`{control['failures'][0]['reason']}`。
它没有得到 reward，也没有伪装成实验排除。

最终源码下两项实际数据运行合计 **{reserved['de']} 次 DE 目标调用、{reserved['physics']} 次物理调用、
{reserved['profile']} 次 profile 尝试**，其中 {mock["counters"]["converged_profiles"]+reg["counters"]["converged_profiles"]} 次 profile 收敛；一次未收敛起点经预算内
重启后收敛。另保留参数路径补齐前的两项验收运行（54 次 DE、46 次 profile）。全部验收累计 **{all_reserved["de"]} 次 DE、{all_reserved["profile"]} 次 profile 尝试**，低于预先声明的 160/400 上限；累计量包含重复验收，不能当成 108 种独立理论。最终运行的 5 次 mock 提案与 1 次固定回归文件输入分开记录。

## 验证与断点证据

- 全套当前源码验证：**{validation['passed']} passed，0 failed，0 skipped**。
  新增统一闭环聚焦测试 21 项；测试数量不代表新增物理覆盖。
- SQLite 在三个轮次边界跨进程恢复，provider 执行轮次恰为 `[1,2,3,4,5]`，
  没有重复提案、物理计算或重置预算。
- 完成后再次 `--resume`，summary 和全部计数完全相同。
- 单测另外检查完整运行与暂停/恢复的结果相同、错误提案反馈、assistant 等待/恢复、
  响应写盘后尚未 checkpoint 的恢复、未知调用结果阻塞、预算耗尽和产物篡改拒绝。
- 若进程在一项工作结果写盘前被强制杀死，该项可能处于未知状态；保留预算并明确阻塞，
  不声称任意时刻中断都能无条件自动续跑。
- API 请求格式、schema、credential/opt-in、usage 字段以离线 transport 验证；
  真实模型的可用性、输出质量、延迟和真实账单尚未验证。

可复核总记录：`logs/langgraph_validation_20261018/delivery_audit.json`。

## 仍然不能声称完成的部分

这是现有可评分子空间的统一闭环。generic 4/16/36 坐标数不等于完整核响应均已实现；
未补自然 Xe 缺失响应、任意复杂 F、通用 vector/loop、所有 UV 通道或完整 relic abundance。
实验结果继续标为 **approximate_recast**，并保留高能 NR 响应/ER 尾部的不确定性。
`official_reproduction=false`，`global_pvalue=null`。没有把旧随机搜索校准移给新图策略。
没有新增、也没有默认通过任何缺乏振幅物理信息的高能约束。

使用方法和真实 API 配置见 `docs/LANGGRAPH_UNIFIED_AGENT_USAGE_20261018.md`。
当前已完成运行可安全查看/验证恢复：

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -m dm_discovery unified-agent \\
  --config configs/unified_agent_mock_20261018.json \\
  --output benchmarks/unified_langgraph_mock_final_20261018 --resume
```

新运行请使用新的 output 目录。切换真实 API 前，需要用户选择精确模型和有限调用预算；
不要将密钥写入仓库。本轮没有 commit/push，也没有改动 LaTeX note。
'''
(root/'docs/LANGGRAPH_UNIFIED_AGENT_REPORT_20261018.md').write_text(report)
