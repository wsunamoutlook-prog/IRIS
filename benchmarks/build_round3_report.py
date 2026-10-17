"""Build a human-readable report from verified artifacts, never change run results."""
from pathlib import Path
import json
from dm_discovery.grammar import proposals
from dm_discovery.matching import compile_model
root=Path(__file__).resolve().parents[1]
v=json.loads((root/'logs/round3/verification.json').read_text())
assert v['status']=='passed'
cal=v['calibrations'][0]
models=proposals(1,'expanded_elastic')
structures=len({compile_model(m)[0].structure_hash for m in models})
text=f'''# 第三轮交付：deterministic pipeline v0.2

**固定参数计算链已实现并通过合成范围验收；还没有复现 LZ 实验。**

本轮将原来的 Helm/SS 小原型扩展为带阶段版本、哈希、独立入口和归档核响应的完整合成计算链。用户可以提交受控模型 JSON，从振幅和匹配一路运行到谱、探测器信号、profiled likelihood 和约束覆盖记录。

## 实现了什么

- `pipeline.evaluate_fixed`：同一模型、数据和后端内容产生相同结果；各阶段可通过哈希追溯。
- 归档 WimPyDD 的 W_M/W_Sigma''/W_Sigma' 导出，独立 Python 3.10 子进程，超时和完整性检查，共享缓存并发等待。
- **纯 Xe-129 / 纯 Xe-131 合成靶材**：低能弹性 O1/O4/O6/O10/O11、pn 干涉及 O4/O6 干涉；最多两个算符。
- 六类 Dirac 核子双线性 SS/VV/AA/SP/PS/PP 的 leading-nonzero NR 匹配，独立复自旋振幅检验符号和质量因子。
- 固定耦合比例或独立有符号 p/n 系数拟合；背景 nuisance 来自数据中的辅助观测，并显式核对 profile 边界。
- 每个最佳点独立复算并保存阶段产物；自动源码/配置/验证快照；恢复不会重复消耗已完成的拟合预算。
- 完整有限模型搜索的条件背景 bootstrap，以及只读官方数据包盘点工具。

15 个候选由 5 个 NR 单算符、3 个 NR 组合、6 个相对论单模板和 1 个相对论组合构成，匹配后只有 **{structures} 个 NR 算符结构**。等价匹配、不同耦合与重复运行不计作新理论。

## 验收结果

- **{v['validation']['passed']} 项测试通过，0 失败、0 跳过**。包括独立复振幅、核电荷低-q 极限、速度积分、干涉、归一化、严格输入、缓存篡改/并发、失效参数点处理、预算、断点恢复和完整有限搜索重复性。
- 两种靶材各 32 个主进程/上游振幅参考探针，最大相对差约 1.4e-15 / 7.8e-15，预先声明容限 1e-10；速度项均为零。
- 两次独立 CLI 单点评估的结果 JSON 完全一致，结果哈希 `{v['fixed_evaluation_repeatability']['result_hash']}`。
- 实际恢复运行前后 **{v['resume_checked_files']} 个关键文件哈希完全一致**，包括 attempt、最佳点产物、数据、预算账本、源码快照和 toys。
- 出版社原 ZIP 与提取源再次通过哈希检查。独立耦合诊断图已目视核对标签、坐标和 synthetic 标记。

最终代码指纹：`{v['validation']['source_hash']}`。
证据：[机器验证摘要](logs/round3/verification.json)、[测试日志](logs/round3/validation_release.log)、[恢复核验](logs/round3/resume_integrity.json)。

## 最终扫描

| 配置 | 候选拟合完成 | 物理调用 | 失效参数点 | 运行结果 |
|---|---:|---:|---:|---|
'''
for r in v['runs']:
 label=r['target']+' / '+r['fit_parameterization']
 text+=f"| {label} | {r['completed']} / 15 | {r['physics_calls']} | {r['invalid_parameter_points']} | [{r['run_id']}](runs/synthetic_test/{r['run_id']}/run_report.md) |\n"
text+=f'''
三组共 45 个候选拟合、{v['production_scan_physics_calls']} 次调用；其中 6 个参数点因归档核响应失效被拒绝，物理 NLL 留空，其余点及最终最佳点成功计算。运行级 completed 表示有限预算拟合完成，不表示全域可靠或全局最优。数据/配置不同的排行未合并。

完整有限搜索的模拟校准另运行了 1 份观测合成样本和 20 份背景 toy，每份 15 个模型、每模型最多 20 次调用，共 **{cal['total_physics_calls']} 次调用、315 个候选拟合**。每份都重跑了模型选择和参数优化，不是固定模板代替完整搜索。

背景 exceedances={cal['exceedances']}/20，plus-one 尾概率约 {cal['p_plus_one']:.3f}；binomial 95% 区间 [{cal['binomial_95_interval'][0]:.3f}, {cal['binomial_95_interval'][1]:.3f}]，最低可分辨 plus-one 概率 1/21。这只是固定有限算法、真实背景归一化为 1 的合成工程检验，**不是 LZ 全局显著性，也没有 nuisance-uniform 覆盖率认证**。见 [校准结果]({cal['directory']}/summary.json)。

上述计数不含中间调试运行、单元测试、数据生成/固定模板生成的 rate 调用及独立单点评估。历史运行全部保留。

## 发现并处理的问题

1. 多任务同时读取共享缓存时，原非阻塞锁导致一个任务在 preflight 退出。增加有界等待及并发回归测试；原日志 `logs/round3/scan_xe129.log` 保留，失败目录 `20260913T215729Z-7ca6f485` 未伪造完成清单。
2. 独立 pn 拟合在部分相消点遇到负平方振幅。归档 W 的某些二次型存在微小负特征值；具体精度来源未认证。没有截零或 PSD 投影。该点记录为 unreliable_nuclear_response、NLL=null，优化继续检查其他点；存在失效点的模型标为 restricted_by_invalid_points。相消域不能用于精密限制。见 [核响应诊断](benchmarks/nuclear_precision_audit.json)。
3. 早期独立 pn 调试运行 `20260913T215958Z-9e309ccc` 因遇到首个失效点即终止候选，只有 10/15 拟合成功。原 attempt 不变；修复后新运行完成 15/15，并保留失效点记录。

## 尚未完成与需要的资料

- **LZ 真数据复现仍 blocked**：HEPData 页面仍要求真人验证，未取得表格清单或完整发布包。请手动完成验证，或将官方原始 ZIP/tar 放入项目 `data/incoming/`。
- 需要核验实际发布内容是否足够提供事件/计数、背景 PDF、共享 nuisance、探测器响应、科学/控制样本 acceptance 和数值参考。
- 需要与 LZ 分析一致的高-q 核响应，以及相消区所需的更高精度核响应。归档缺 Xe-124/126，未将其补零或重新归一化；当前纯同位素试验不代表天然氙。
- 外部实验约束、halo nuisance、更广夸克匹配/RG/UV 模型和 AI 自适应提案尚未实现。LLM/API 调用为 0。它们在路线图中明确保留，不以测试通过冒充已完成。

操作命令见 [README](README.md)，接口与边界见 [deterministic pipeline 设计](docs/DETERMINISTIC_PIPELINE.md)。
'''
(root/'THIRD_ROUND_REPORT.md').write_text(text)
