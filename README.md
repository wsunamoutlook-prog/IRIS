# DM Discovery — amplitude-first scattering

当前版本：`AC-SM200-proposal-skip-4`，JSON 传输 `SM-prompt-JSON-5`，
物理 evaluator `deterministic-evaluator-0.30.1`。本仓库的 `main` 对应最新源码、
测试、配置、公开输入和必要的验证记录；大型历史运行目录保留在本地，
已提交过的内容也保留在 Git 历史中。
部署文件清单及发布验证见 [release](release/README.md)。

## 当前集群状态

**2026-11-08 00:27 EST 实查：A/C 均已停止，尚未恢复。**
C 在第 47 轮构建上下文时，必要内容为 280,770 字节，超过内部可用的
276,000 字节，未发起该轮模型调用。共享 STOP 随后使 A 完成第 93 轮后退出。
这是上下文预算问题；这次发布没有改变运行协议、提交新作业或恢复定时监控。

| 组别 | 已完成轮数 | 已完成参数点尝试 | 最佳轮次 | 最佳 q |
|---|---:|---:|---:|---:|
| A：agent 结构＋DE400 | 93 | 34,000 | 75 | 10.388241173843653 |
| C：750 显式点＋250 宽探索点 | 46 | 40,000 | 42 | 9.118293228415041 |

A 已完成 54/54 类初始覆盖，进入自适应选择；C 第 46 轮开始时覆盖 39/54 类。
A75 最佳点为 Dirac 放热散射，质量 595 GeV、分裂 −172.02006177882527 keV；
C42 为 spin-1 吸热散射，质量 360 GeV、分裂 +313.40464511250144 keV。
两者都使用 `dm_plus_background / reference`。

完整候选、评分分解与溯源见
[最佳点记录](benchmarks/AC_SM200_20261103/closed_best_A75_C42_20261108T052832Z.json)，
作业退出原因及历次状态见 [集群状态](docs/AC_SM200_CLUSTER_STATUS_20261103.md)。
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

327 项当前运行协议回归已在本地和集群通过；1976 项完整科学验证来自
2026-11-05 集群运行，后续部署通过源码、输入和环境校验明确复用。
它们不代表已解决上面的 C47 上下文预算故障。最新发布检查见
[release](release/README.md)，不能用历史测试数量代替新环境的验证。

科学源码 SHA-256：
`d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3`。
数据 SHA-256：
`7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`。
凭据、虚拟环境、缓存和运行数据库不入库；第三方数据与软件保留原许可。
