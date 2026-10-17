# 第一轮交付报告

已在独立的 `dm_discovery` 工程中实现并运行有限范围的暗物质 EFT 搜索原型。
**当前只支持合成数据工程验证，不支持解释 LZ 异常、实验排除或新理论发现。**

## 实际交付

- 严格 ModelSpec、受控有限语法、模型/结构哈希、单位和适用性检查。
- O1、O11、O1+O11 的天然氙低能 coherent Helm 计算；特殊 O1 吸热/放热通道。
- 核子级 SS 拉格朗日量 → 确定性振幅 → 解析匹配 → O1 → 率 → 响应 → Poisson 似然。
- LangGraph 阶段编排、有限预算 DE/局部优化、当前 run 记忆、SQLite、不可变 attempt、响应缓存、断点恢复。
- 带背景基准的排名、参数样本、失败表、约束覆盖表、运行/验证报告及合成数据诊断图。
- 每个成功 run 保存代码快照与 SHA256；没有 Git 仓库，git_commit=null，以代码哈希记录版本。

文件清单见 [FILE_INVENTORY.md](FILE_INVENTORY.md)，各模块说明见 [README.md](README.md)。

## 验证与实际运行

当前测试：**49 通过，0 失败，0 跳过**。另有 1 项官方数值复现门槛 **blocked / 未运行**，不计作通过。

独立 SI 截面—速度积分基准在 1、5、20、35 keV 四点通过，最大相对差约 3.74e-8，小于预先设定 3e-7；这是解析公式基准，不是实验曲线复现。

| 成功 run | 数据 | 候选尝试 | 拟合完成 | unsupported | 参数评估 |
|---|---|---:|---:|---:|---:|
| [20260913T203141Z-f76aba8b](runs/synthetic_test/20260913T203141Z-f76aba8b/run_report.md) | 纯背景合成样本 | 9 | 6 | 3 | 473 |
| [20260913T203143Z-582c0e64](runs/synthetic_test/20260913T203143Z-582c0e64/run_report.md) | 信号注入合成样本 | 9 | 6 | 3 | 480 |

成功交付合计 **18 次候选尝试、12 次拟合、6 次不支持、953 次参数评估**。
9 个候选条目重复用于两种合成数据；不是发现 18 个理论。支持 3 个 NR 结构、1 个 SS 相对论模板及 O1 的两个非弹性分支。SS 与 O1 的领先阶 NR 映射等价。
每个成功 run 另有一次合成信号生成、一次 toy 模板计算，不计入参数优化预算。
每组运行 30 个背景 toys 和 30 个注入 toys，共 120 个，仅用于固定模板工程检验；global_pvalue=null。

旧版首次两组运行在保存 toy JSON 时失败（额外共 953 次参数评估），已保存记录，见 [FAILED_RUNS.md](logs/FAILED_RUNS.md)。修复序列化及运行完成状态，升级版本后全量重新运行，没有手改排名。包含调试失败的项目搜索总计为 36 次候选尝试、1906 次参数评估；单元测试和解析基准调用另计。

恢复运行的实际检查确认 attempt 文件和物理/参数调用日志哈希均不变，未重复拟合；详见 [resume_integrity.json](logs/resume_integrity.json)。

## 已核验资料与缺口

已下载 LZ arXiv:2609.02823v1 正文/补充材料、摘要页及 NIST 天然氙表，来源时间和 SHA256 见 [data_manifest.json](data_manifest.json)。
论文标明的科学样本计数为 1710，不是 1；其科学/辅助样本不能用单个异常事件代替。详见 [DATA_AUDIT.md](DATA_AUDIT.md)。

论文实际链接 HEPData **182472 v1**，但下载返回 403，表名和发布内容尚未验证。
当前既缺少已核验实验响应/背景/辅助样本输入，也未实现 LZ 一致的高动量核响应，因此未进行 approximate_recast 或 official_reproduction。
本地低能默认 q-domain 会拒绝 248 keV 计算。

**你最需要补充：官方 HEPData 原始发布包。** 可以下载后放入 `data/incoming/`，再提供本机路径。
它是否包含足够事件、模板和响应尚待检查；完整清单见 [DATA_HANDOFF_CHECKLIST.md](docs/DATA_HANDOFF_CHECKLIST.md)。
旧 modified-gravity 项目已找到并作架构参考，不需要重新提供；本轮没有修改它。

DirectDM 2.2.2 安装成功，经固定兼容 setuptools 后可导入，向量电荷示例 c1p/c1n 符合预期；但有 ODEintWarning，未认可为一般已验证后端。WimPyDD 上游访问受阻，未安装、未确认其许可证。详见 [probe](benchmarks/directdm_probe.json)。

## 尚未完成

- O4/O6/O10、自旋/高能核响应及更广非弹性 EFT。
- 一般相对论算符搜索、夸克匹配、UV completion。
- 官方 LZ 拟合和限制曲线复现；实验/天体/碰撞机/丰度约束实装。
- LLM provider、自适应提案策略和随机/LLM 公平对照。当前 agent 仅是真正运行的随机语法 LangGraph 基线；API 调用为 0。
- 质量可辨识性定量分析、完整搜索 trials 校准、正式显著性与覆盖率。
- 任意外部后端卡死时的硬进程超时（当前在快速本地 evaluator 调用边界检查超时）。

未实现外部约束一律 missing_data/unsupported，不是 pass。有限优化预算完成不等于认证全局最优。

## 本轮实际执行的主要命令

在本项目目录执行：

```bash
python3.12 -m venv .venv
.venv/bin/python -m pip install numpy scipy pydantic PyYAML pytest matplotlib langgraph directdm
.venv/bin/python -m pip install setuptools==80.9.0
.venv/bin/python -m pip install --no-build-isolation --no-deps -e .
.venv/bin/python -m pip freeze --exclude-editable
.venv/bin/python -m pip check
.venv/bin/python -m dm_discovery doctor
.venv/bin/python -m dm_discovery audit-data
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python -m dm_discovery reproduce --config configs/reference.yaml
.venv/bin/python -m dm_discovery scan --config configs/smoke.yaml
.venv/bin/python -m dm_discovery agent --config configs/agent.yaml
.venv/bin/python benchmarks/probe_directdm.py
.venv/bin/python benchmarks/analytic_comparison.py
.venv/bin/python -m dm_discovery scan --config configs/smoke.yaml --resume 20260913T203141Z-f76aba8b
.venv/bin/python -m dm_discovery report --run-id 20260913T203143Z-582c0e64
```

`reproduce` 如实返回退出码 2 / blocked。测试与安装日志在 `logs/`。首轮网络受限和 editable 安装失败日志也已保留；随后安装修复完成且 pip check 通过。

下一条可直接执行的验证命令：

```bash
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
```
