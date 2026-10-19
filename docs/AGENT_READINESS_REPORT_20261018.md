# Agent 整条链路接入审计 — 2026-10-18

本轮检查现有 unified LangGraph 从 provider 到提案验证、DE、物理检查、冻结实验
评分、memory 和跨进程恢复的链路。目标见 [目标 MD](AGENT_READINESS_GOALS_20261018.md)。
没有改变 F 的物理定义、核匹配、数据或背景；没有调用真实 API。

## 结论和当前阻塞

已发现并修复会影响真实接入的集成问题；本地完整回归和离线协议接真实 evaluator
的整条链路均通过。**这不证明真实模型权限、额度、延迟或科学推理质量已验证。**
目前 live 模板预检明确阻塞于两个项目：尚未填写具体 API 模型 ID；当前进程没有
`OPENAI_API_KEY`。没有读取或保存任何真实密钥。另需用户授权具体模型和调用/费用预算，
再启动新的 live 运行；历史离线结果不能当作真实 API 调用证据。

外部接口当前是 OpenAI Responses + Structured Outputs。并非任意 provider 通用接口，
也不使用 ChatGPT/Codex 订阅登录充当 API 凭据。完整通用 UV、任意 F、所有核响应
和所有散射通道不因 agent 接通而获得支持；不支持的候选保持无分数并返回原因。

## 已复现的问题和修复

| 问题 | 之前的实际行为/风险 | 本轮处理 | 主要证据 |
|---|---|---|---|
| provider 超时或报错 | 注入 timeout 后仍调用第二轮，最后 `completed`，只有笼统错误 | 认证、限流、服务端错误、未知网络结果分类；第一次故障停止；恢复不重发 | `before_failures.json`；`test_provider_fault_stops_and_resume_does_not_call_again` |
| 密钥/模型未准备好 | 缺密钥可能在已预约 provider 工作后失败 | 在创建运行目录/预约工作前检查；拒绝模型占位符 | `test_missing_credential_fails_before_output_or_reservation`；live 预检 |
| LLM 写错 DE 路径 | 超出数组长度的路径可能抛出 IndexError 中断 graph | 变成 native proposal validation error，下一轮反馈可修复 | `test_invalid_native_card_is_feedback_not_transport_failure[coordinate_index]` |
| 长 memory 超预算 | 代表性历史 314143 bytes，超过 100000-byte 上限 | 确定性有界视图；保留最佳、近期结果、失败见证；完整历史与哈希不变 | 20 轮 × 4 候选 fixture；独立 80-entry 压力测试 |
| incomplete/refusal 丢信息 | 响应不完整时难以区分 token 上限、拒答和传输失败，usage 可能遗失 | 保留安全失败码、response ID、实际报告 usage；停止且不自动重试 | incomplete/refusal 故障注入 |
| 响应大小限制不一致 | HTTP 读上限 1 MiB，但复用 proposal JSON 解析器导致隐含 64 KiB 限制 | transport 解析上限显式 1 MiB；提案仍严格限制 64 KiB | `test_http_response_and_proposal_have_distinct_size_limits` |
| 输入资产延迟加载 | provider 之后才可能发现核/响应资产缺失 | live 路径在调用前加载并校验冻结资产及 null 初值；增加只读预检 | `unified-preflight` 产物 |
| completed 易被误读 | 轮数结束不代表得到了可评分候选 | 增加 `has_scored_result`、`scored_candidates`、提案验证失败数 | 整条链路第一轮暂停与最终完成输出 |

涉及源码：`unified_provider.py`、`agent_providers.py`、`unified_context.py`、
`unified_schema.py`、`unified_agent.py`、`unified_ledger.py`、`unified_preflight.py`
和 CLI。timeout 默认仍 45 s，可显式设至 300 s；live 模板为 120 s。
没有打印 HTTP 异常正文、认证头或密钥。

## 实际运行证据

- 全套 validator：**1096 passed / 0 failed / 0 skipped**，160.51 s。
- 定向 provider/graph/hard-gate 回归：**64 passed**，8.60 s。
- 20 轮 × 4 候选的 graph 压力测试：使用 **synthetic_test evaluator**，
  检验 80 条候选 memory 记录、有界请求与恢复；允许重复候选复用缓存，
  不能当作 80 个独立理论、80 次独立物理计算或真实 LLM 推理。
- 故障注入包括 timeout、HTTP 401/429/500、incomplete、refusal、malformed response；
  每个场景停止后再次恢复，不增加传输调用。
- 旧 ledger 的已保存回复恢复、未知结果不重放、预算耗尽、篡改检测、源码变化拒绝恢复
  也由完整/定向测试覆盖。

实际三自旋链路使用注入的 **离线 Responses transport**，走与 live 相同的请求构造、
响应解析和 native proposal 验证，再执行真实冻结实验 evaluator。三个阶段分别由
独立 Python 进程执行：`start`、`finish`、`check`。

1. 第 1 轮故意给出非法 native card，保存验证反馈后暂停；无物理调用。
2. 新进程续跑第 2 轮，读取错误反馈，给出 spin-0 候选和一个固定归一化旧振幅控制。
   控制点被 unitarity 硬门槛拒绝，`reward=null`。
3. 第 3、4 轮收到真实物理拒绝见证和已评分结果，分别传入 spin-1/2、spin-1 候选。
4. 完成后再次从新进程 resume，memory 哈希和全部计数不变，未重发请求或重做拟合。

这是脚本确定的提案/反馈协议演练，不是声称 LLM 自己理解反馈并发现更好理论。
三种自旋各使用 5 个 DE 初始种群点、0 代演化，对分裂在 346.8–347.1 keV 的小区间
做评分；目的在于验证接线，不能称为新的充分优化或全局扫描。

| spin | family | 可评分点 | 本轮最佳 q | 相对原最佳 Δq | 质量 GeV | 分裂 keV |
|---|---|---:|---:|---:|---:|---:|
| 0 | scalar | 5 | 8.873707345463 | 0 | 750 | 346.958510971 |
| 1/2 | fermion_local | 5 | 8.873707285486 | 0 | 750 | 346.958510971 |
| 1 | vector | 5 | 8.873707265190 | 0 | 750 | 346.958510971 |

所有最佳点均为历史候选的复现。本轮 DE 坐标数由两个改为一个，复杂度罚项相应少
0.05，因此不能把 reward 的 0.05 增加解读为拟合改善；**q 没变**。

独立工作账本：4 次离线 protocol transport；15 个连续参数点 + 1 个固定控制点；
16 次物理调用；21 次 nuisance-profile 尝试，其中 16 次收敛返回（未收敛尝试按原规则
在预算内重启）；1215 次 profile 目标函数评估；0 toys；**0 次真实 API 调用**。
报告里的 120 transport tokens 是故意构造的 fixture usage，用来检查记账，不是真实 token 使用或费用。

## 物理和数据边界

- evaluator 仍为 `deterministic-evaluator-0.21.1`，本轮没有修改物理计算；
  grammar/集成版本为 `unified-amplitude-proposal-3`。
- 数据哈希：`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`。
- 背景哈希：`bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d`。
- 源码及测试哈希：`c563f90b659bef9f90c82591eabb8db82027516e0d96f2264b6f2d3917aa1e40`。
- `FrozenExperiment(neutron_tagged)` 的已有测量/效率/中子辅助约束及大气模板保持不变。
- 仍是 `approximate_recast`；`official_reproduction=false`；`global_pvalue=null`。
- unitarity 的有限能区和最小耦合通道假设见
  [硬约束报告](UNITARITY_HARD_GATE_REPORT_20261018.md)，不是全能区、全通道证明。
- 本轮不新增实验模板、物理独立基准、搜索策略校准或真实 agent 搜索质量验证。

## 启动方法与还会主动停止的情况

从项目目录运行以下只读检查，不调用 API：

```sh
.venv/bin/python -m dm_discovery unified-preflight \
  --config configs/unified_agent_mock_20261018.json
```

实际输出为 `ready_for_declared_offline_checks`。真实 API 模板的预检：

```sh
.venv/bin/python -m dm_discovery unified-preflight \
  --config configs/unified_agent_live_template_20261018.json
```

当前输出 `blocked` 并明确列出缺模型 ID 和本机环境变量。模板限 3 个请求、每轮一个
候选、每个连续候选五成员一代 DE；不是无限循环。3 × 8192 output token 上限不包括
另外计费的 input token，不能当作美元预算。具体授权和命令见
[运行说明](LANGGRAPH_UNIFIED_AGENT_USAGE_20261018.md)。

以下停止是预期行为，不会伪装成成功：缺数据/依赖、源码变更后未重验、旧 source/
config/data/provider checkpoint 与新运行不兼容、预算耗尽、API 拒绝/超时/限流、
请求连同必要约束超过 context 上限、未知未完成工作。数值失败与不支持的物理只记录
无分数反馈，不是物理排除；它们不能通过提高拟合质量绕过硬约束。

Agent 继续选择离散振幅结构、F 的合法表达式和参数边界；连续参数仍交给 DE，
背景 nuisance 交给已验证的确定性 profile。真实 agent 首次运行应使用新目录并在
一轮后暂停检查。

## 文件和命令证据

产物目录：`benchmarks/agent_readiness_20261018/`：

- `source_snapshot.zip`、`before_validation_summary.json`、`before_failures.json`：修复前快照和复现。
- `after_validation_summary.json`：新源码完整验证。
- `preflight_mock.json`、`preflight_live_template.json`：实际 CLI 预检。
- `real_chain/verification.json`：实际链路结论、每个 spin、冻结 hash、独立账本计数。
- `real_chain/contexts/`、`memory/`、`rounds/`、`work.jsonl`、`checkpoints.sqlite`：逐步证据。
- `real_chain/source_snapshot.zip`：本轮执行源码/配置快照。

验证命令：

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -m pytest -q \
  tests/test_agent_readiness.py tests/test_unified_agent.py tests/test_unitarity_hard_gate.py
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python -m dm_discovery validate \
  --config configs/validation.yaml
```

离线真实 evaluator 演练使用新目录时执行（无网络；不能覆盖已存在的历史输出）：

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python benchmarks/agent_readiness_offline_20261018.py --phase start --output benchmarks/agent_readiness_next
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python benchmarks/agent_readiness_offline_20261018.py --phase finish --output benchmarks/agent_readiness_next
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python benchmarks/agent_readiness_offline_20261018.py --phase check --output benchmarks/agent_readiness_next
```

API 请求结构和 incomplete/refusal 语义对照
[OpenAI Structured Outputs 官方说明](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses)。
本地 schema/protocol 合规测试不能代替具体模型的 live smoke test。
