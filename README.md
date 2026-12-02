# DM Discovery — amplitude-first scattering

[浏览全部 346,500 个暗物质参数点、模型卡与前十名](docs/releases/sm200-c313/README.md)

当前发布包含 OSCAR 上 `gpt-6.2-astra` 从 C262 到 C461 的两段接续配置。
A 基线在 200 轮完成。C 在 C231 用完首批 200,000 次参数尝试，Astra 从 C232 接续，
到 C261 累计用去 221,003 次。接下来的 200 轮分为 C262–C311（50 轮）和
C312–C461（150 轮）。每个有效 DM 提案使用 750 个模型点和 250 个探索点，
两段合计最多新增 200,000 次参数尝试，累计上限为 421,003 次。

从 C241 起，模型按背景和配对零假设分别接收 q 与 reward 的领先点，并接收经选择的历史。
C241 实际输入保留了 24 个历史点和全部 2,869 个诊断 bin。原始逐轮记录和 SQLite
检查点保存在集群。物理计算沿用 `deterministic-evaluator-0.30.1`。
干净检出的离线核验命令、部署回执与带时间的运行记录见[发布说明](release/README.md)。

## 2026-11-09 的 A/C 集群快照

**2026-11-09 00:25:23 CST 实查：断点迁移成功，A/C 已实际续跑。**
本地和集群各 367 项回归通过。A94、C47 的实际输入与原始断点重建结果精确匹配，
科学数据与预检一致。C47 提案字段不合规，已记账后跳过；C48 已收到有效回复，
两组正在计算新参数点。C47 完整保留 2,869 个诊断 bin，
实际输入为 286,095 字节，低于 300,000 上限。
本次快照：A94 已完成 183/400 点，
C48 已完成 76/1000 点。
历史成绩视图有明确上限，重复内容采用可还原编码；原始历史、完整类别覆盖、
已试结构和物理约束均保留。200 次调用上限及已消耗预算不变。
当时的验证作业 8654020、迁移作业 8654292 已成功完成，
搜索作业为 A8654293 / C8654294。
详见[上下文修复报告](docs/AC_SM200_CONTEXT_BUDGET_REPORT_20261108.md)、
[实际续跑验收](benchmarks/AC_SM200_context_budget_20261108/live_context_repair_verified_20261109T062243Z.json)和[本次状态](benchmarks/AC_SM200_context_budget_20261108/context_budget_v2_status_20261109T062538Z.json)。

下表统计已结束的轮次及参数点尝试；当前轮内的计算另见状态记录：

| 组别 | 已完成轮数 | 已完成参数点尝试 | 最佳轮次 | 最佳 q |
|---|---:|---:|---:|---:|
| A：agent 结构＋DE400 | 93 | 34,000 | 75 | 10.388241173843653 |
| C：750 显式点＋250 宽探索点 | 47 | 40,000 | 42 | 9.118293228415041 |

原断点 A93/C46 的最佳记录为 A75 / C42：A75 是 Dirac 放热散射，
质量 595 GeV、分裂 −172.02006177882527 keV；C42 为 spin-1 吸热散射，
质量 360 GeV、分裂 +313.40464511250144 keV。
两者使用 `dm_plus_background / reference`，完整候选、评分分解与溯源见
[原断点最佳点记录](benchmarks/AC_SM200_20261103/closed_best_A75_C42_20261108T052832Z.json)。
历次状态见[集群状态](docs/AC_SM200_CLUSTER_STATUS_20261103.md)。
q 是此条件似然中的改善量，不能直接作为全局显著性或发现结论。

## 搜索范围与运行规则

- 搜索 spin 0、1/2、1 的有限 contact、scalar-t pole 及相干混合振幅。
- 54 类是结构分类，不是 54 个具体振幅，也不等于穷尽全部理论形式。
- 初始覆盖后至少保留 25% 结构探索；A 每个 DM 结构用 400 点 DE，
  C 每个 DM 结构用 750 个模型显式不同参数点加 250 个程序宽探索点。
- 已记录且无评分的数值未解点、已收到但无效的提案会记账后跳过。
  未知基础设施错误仍会停止，历史结果和预算不会清零或退款。
- 当前数据推断等级为 `approximate_recast`，`global_pvalue=null`。
  官方完整二维似然复现及一般 UV 完备性仍未建立。

物理范围见 [PHYSICS](docs/PHYSICS.md)，运行协议与修复证据见
[SM200 目标](docs/AC_SM200_CLUSTER_GOAL_20261103.md)和
[提案跳过报告](docs/AC_SM200_PROPOSAL_SKIP_REPORT_20261106.md)。
旧版入口、结果及开发记录见 [历史 README](docs/README_HISTORY_THROUGH_20261107.md)；
其中的“当前”及测试数量指对应历史日期。

## 安装与验证

需要 Git LFS、Python 3.12 和 Python 3.10；后者用于独立的 WimPyDD 环境。
大型公开数据归档和 EFT2024 响应数组使用 Git LFS，必须先取回真实内容。

```bash
git lfs install --local
git lfs pull
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.lock -r requirements-validation.lock
.venv/bin/python -m pip install --no-build-isolation --no-deps -e .
python3.10 -m venv .venv-wimpydd
.venv-wimpydd/bin/python -m pip install -r requirements-wimpydd.lock
.venv/bin/python -m dm_discovery doctor
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
```

367 项当前运行协议回归已在本地和集群通过；1976 项完整科学验证来自
2026-11-05 集群运行，后续部署通过源码、输入和环境校验明确复用。
实际 C47/C48 续跑验证已通过。最新发布检查见
[release](release/README.md)，不能用历史测试数量代替新环境的验证。

科学源码 SHA-256：
`d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3`。
数据 SHA-256：
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`。
凭据、虚拟环境、缓存和运行数据库不入库；第三方数据与软件保留原许可。
