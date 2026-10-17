"""Build the round-4 narrative from preserved local verification evidence."""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]


def read(relative):
    return json.loads((ROOT / relative).read_text())


v = read("logs/round4/verification.json")
p = read("logs/round4/resume_probe.json")
h = read("logs/round4/historical_report_guard.json")
assert v["status"] == p["status"] == h["status"] == "passed"
assert v["source_hash"] == p["source_hash"] == h["source_hash"]
assert h["all_file_bytes_and_file_set_unchanged"]
joint = read(v["joint"]["directory"] + "/summary.json")
labels = ["Helm 天然氙基线", "归档 Xe-129，固定 p/n 比例", "归档 Xe-129，独立有符号 p/n"]
run_rows = "\n".join(
    f'| {label} | {r["attempts"]} | {r["statuses"].get("completed", 0)} | '
    f'{r["physics_calls"]} | {r["best_delta_logL"]:.6f} | '
    f'[{Path(r["directory"]).name}]({r["directory"]}/run_report.md) |'
    for label, r in zip(labels, v["runs"]))
joint_rows = "\n".join(
    f'| {r["signal_strength"]:g} | {r["nll"]:.9f} | {r["nuisance_values"]["shared_beta"]:.6f} | '
    f'{r["nuisance_values"]["local_gamma"]:.6f} | {r["status"]} |'
    for r in joint["profiles"])
identities = "\n".join(
    f'- `{r["analysis_id"]}`：`{r["dataset_hash"]}`。'
    for r in v["runs"])
report = f"""# 第四轮报告 — deterministic pipeline v0.3

2026-09-13。确定性主链已经实现，并继续在声明的合成范围内验收。本轮将工作推进到数据契约、统计组件和中断恢复的加固：**237 项测试通过，36 次模型拟合完成，141 份完整阶段产物核验通过。所有分析仍是 synthetic_test，真实 LZ 复现仍 blocked。**

## 1. 本轮完成的工作

| 工作 | 具体结果 |
|---|---|
| 严格数据契约 | 合成数据先核对原始 JSON hash，再校验整数计数、有限数值、网格、靶材/核后端身份、注入与 bootstrap 声明；不一致内容即使重新计算 hash 也会被拒绝。 |
| 完整计算链核验 | 六阶段必须齐全且有序；模型、分析身份、后端、数据、分箱信号、总期望、似然及约束摘要与对应阶段绑定。模型入口重新验证，阻止未校验的对象更新绕过限制。 |
| 中断恢复 | 恢复已落盘的最佳有效参数点；已经预留但未返回的计算仍占预算；最后最佳点仍要占用预算重新计算。 |
| 留档保护 | 损坏 JSONL、SQLite/JSON 不一致、缺失提交文件、损坏源码 ZIP 均明确停止；跨版本代码拒绝重生成旧报告。依赖声明和锁文件纳入源码指纹。 |
| 速度积分稳定性 | 修复小实验室速度及小 vesc/v0 时的数值相消，新增明确数值域；负数、非有限速度积分或核事件率不会被截成零信号。 |
| 无分箱似然接口 | 保留旧 intensity 输入约定；新增 normalized-PDF 入口，yield 只乘一次，极小 mixture 在对数域计算。上游仍须证明 ROI 归一化。 |
| 多样本统计组件 | 多样本 Poisson、共享背景 nuisance、一次性相关 Gaussian 辅助观测、解析梯度、边界/收敛诊断和硬评估预算；新增可运行的 joint-profile CLI。 |

主链仍为 ModelSpec → 振幅/NR 匹配 → 核响应/反冲能谱 → 合成探测器响应 → 背景 profile 似然 → 约束覆盖。结构提案与信号参数优化位于主链外；当前提案器仍是有限随机语法，无自适应 AI。

详见 [计算链接口](docs/DETERMINISTIC_PIPELINE.md)、[物理复核](docs/PHYSICS_REVIEW_ROUND4.md)、[持久化复核](docs/PERSISTENCE_REVIEW_ROUND4.md)、[联合似然接口](docs/JOINT_LIKELIHOOD.md)。

## 2. 修复是否有效

**中断恢复进行了实际落盘的故障注入实验。** 在第 10 个调用已经预留、尚未执行 evaluator 时主动抛出 KeyboardInterrupt，随后重新进入优化。既有最佳 NLL 为 `{p['prior_best_nll']}`，恢复后仍为 `{p['resumed_best_nll']}`；找回 9 个有效点，本次再用 2 个调用，总预留数保持 12。其中 1 个故意中断，因此只有 11 份成功参数记录。原账本和参数记录前缀未变，最终重新计算与阶段验证通过。它是明确注入的工程故障，不是声称发生过真实意外断电。

证据：[resume_probe.json](logs/round4/resume_probe.json)，完整产物在 [恢复实验目录]({Path(p['output_dir']).relative_to(ROOT).as_posix()})。恢复仍会重新启动优化器，不恢复 DE 内部种群或迭代状态。

**旧报告保护也实际执行。** 使用 v0.3 尝试重生成第三轮运行 `20260913T220236Z-b715d469` 的报告，版本门禁拒绝；前后全部 {h['files_checked']} 个文件的集合和字节一致。证据：[historical_report_guard.json](logs/round4/historical_report_guard.json)。其他历史报告、原始数据和 vendor 没有被本轮重写。

**halo 数值错误已有独立极限检查。** 在 `vmin=110 km/s, v0=220 km/s, vesc=544 km/s, vlab=1e-15 km/s`，旧实现误返回 eta=0；新实现为 `1202.0923544395193`，与零实验室速度解析极限一致，速度 PDF 积分为 1。默认 halo 不受此已发现错误影响；默认 eta 为 `997.7004584408307`。极端 `v0=1e12 km/s` 改为明确拒绝，不生成 NaN。额外 378 点积分诊断无失败，但不视为连续全域的误差上界证明。

## 3. 新运行及预算

| 合成配置 | 已提交候选 | 完成拟合 | 物理参数评估 | 最佳 ΔlogL vs 背景 | 运行报告 |
|---|---:|---:|---:|---:|---|
{run_rows}

总计 39 个候选、36 个完成拟合、**1371 次参数评估**。Helm 的另 3 个候选因 O4/O6/O10 超出该后端范围被明确拒绝，不作为拟合成功。有限预算拟合不保证全局最优或每个优化器已经收敛；“完成”表示规定流程和最后复算已结束。不同配置的 ΔlogL 不合并排行。

本批参数点没有触发 `unreliable_nuclear_response`。这不推翻第三轮已发现的归档核响应相消区问题：有限采样没有覆盖所有耦合方向；部分正的小响应同样缺乏精度保证。原 [相消域诊断](benchmarks/nuclear_precision_audit.json) 保留。

同时完成一个背景数据观测实例及 6 份背景 toy 的完整有限搜索，每份 15 个候选、最多 180 次评估，共 **1260 次评估、105 次候选拟合**。6 份 toy 中有 2 份统计量不小于观测值，plus-one 尾部估计为 `3/7 = 0.4285714286`，最小分辨率 `1/7`。这只是 v0.3 小规模工程回归；没有替代第三轮 20-toy 记录，更没有提高它的统计精度。不据此声称 LZ 显著性或任意理论搜索的全局显著性。

校准产物：[summary.json]({v['calibration']['directory']}/summary.json)。三个扫描配置是 `configs/round4_helm.yaml`、`configs/round4_archive.yaml`、`configs/round4_pn.yaml`；校准配置是 `configs/round4_calibration.yaml`。

## 4. 多样本共享 nuisance 已能独立运行

样例包括互斥的搜索样本和控制样本，共享 `shared_beta`，另有 `local_gamma`，辅助观测的 2×2 协方差含非零相关项。各模板已经包含曝光和选择效率；代码不会重复乘曝光，也不会为各样本重复加入同一辅助约束。

| 固定信号强度 | Profile NLL | shared_beta | local_gamma | 状态 |
|---:|---:|---:|---:|---|
{joint_rows}

5/5 点收敛，合计 72 次优化评估和 5 次最终结果计算；最大投影梯度为 `{v['joint']['max_projected_gradient']:.3e}`。另对所有保存参数做固定点重算，与保存值逐项相同。物理后端调用数为 0，因为输入是固定计数模板。

这些数值只是预设强度网格，不能解释为连续信号强度最优估计、置信区间或显著性。该组件尚未替换主物理搜索的单样本似然，也没有使用真实 LZ 样本。联合组件保留高斯归一化常数；主单样本实现省略参数无关高斯常数，不跨两个引擎比较绝对 NLL。

运行结果：[联合似然汇总]({v['joint']['directory']}/summary.json)。命令：

```sh
.venv/bin/python -m dm_discovery joint-profile --config configs/joint_synthetic.yaml
```

## 5. 验证与可追溯性

- 主验收：`.venv/bin/python -m dm_discovery validate --config configs/validation.yaml`，237 passed，0 failed，0 skipped；[完整日志](logs/round4/validation_final.log)。
- 新扫描与校准的 141 份完整阶段产物核验通过：数据身份、hash 链、摘要、账本、参数记录、已存 SQLite/JSON 一致。
- 同一个 Helm 最佳点重新执行两次，完整结果均与原留档精确一致；额外占用 2 次验证物理调用。
- 5 个正式运行源码 ZIP 验证通过；恢复实验另存一份源码快照；出版社 vendor 完整性核验通过。
- [验证程序](benchmarks/verify_round4.py) 与 [验证汇总](logs/round4/verification.json) 留档；[恢复实验程序](benchmarks/round4_persistence_probe.py) 可独立重做并创建新目录。
- 本轮生产扫描及校准共 2631 次物理参数评估。恢复实验另预留 12 次，其中成功执行 11 次。上述计数不包含单元测试、合成数据生成、固定模板 toys、早期调试运行；不同类型计数没有冒充同一个严格预算。

主 evaluator：`deterministic-evaluator-0.3.0`。主似然：`binned-poisson-Gaussian-bg-v3`。独立联合统计组件：`synthetic-joint-poisson-gaussian-v1`。源码指纹：

```text
{v['source_hash']}
```

该指纹覆盖源码、测试、pyproject 和两个依赖锁文件；配置另外记录 hash 并放入源码 ZIP。实际安装环境仍需相同，不承诺不同 SciPy/BLAS 版本逐位一致。墙钟超时按每次调用过程计时，也不是可强制杀死任意底层计算的全局预算。

正式扫描的数据身份如下，各运行另保存完整 manifest：

{identities}
- 联合统计组件 `{joint['analysis_id']}`：`{joint['dataset_hash']}`。
- 搜索校准与恢复实验的数据身份见各自 manifest/summary；所有产物层级均为 `synthetic_test`。

调试中的失败记录保留：`contract_initial.log` 中两项测试原先预期较晚的物理错误，严格数据入口提前给出 ValueError；测试调整为验证实际契约后通过。整合阶段 234 项测试通过，随后补齐计数边界和归档溢出检查，最终完整验收为 237 项。没有删除初次失败日志来替换证据。

## 6. 现在还需要什么

**最有价值的下一份资料仍是 HEPData 182472 v1 的官方原始发布包。** 当前下载障碍尚未解除；本轮没有把未知表格当作已取得输入。拿到文件后先放入 `data/incoming/`，用 `inspect-release --archive <实际路径>` 只读盘点，再判断缺项。完整清单见 [资料交接表](docs/DATA_HANDOFF_CHECKLIST.md)。

实验推进还取决于事件/分箱计数、背景模板、样本关系及共享 nuisance、效率/探测器响应、LZ 对应高能核响应和公开数值基准。联合似然组件已经准备好处理一部分统计结构，但不能代替这些资料。现有归档仍只覆盖纯 Xe-129/Xe-131、低能弹性响应；天然氙缺同位素响应，不能外推到 LZ 高能域。

拿到资料后，应先选择一个固定模型，声明比较容限，复现谱或事件数，再决定是否能启用 approximate_recast 或 official_reproduction。更广 quark/RG/UV 语法、外部约束、halo nuisance、AI 自适应提案和高精度完整搜索校准仍是后续工作。

本轮所有计算已结束，API 开销为 0；没有创建定时任务或遗留持续扫描。当前代码、配置、结果和恢复说明已留在本项目。
"""
(ROOT / "FOURTH_ROUND_REPORT.md").write_text(report)
print("Wrote FOURTH_ROUND_REPORT.md from verified artifacts")
