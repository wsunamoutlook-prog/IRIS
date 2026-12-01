# LZ 氙反冲搜索结果 · A200 与 C313

2026 年 12 月 1 日的科研快照。A 已完成。C 列出从原搜索经保留历史的 Astra 接续累计得到的闭合结果。两路使用的参数点预算和反馈历史不同。

| 搜索 | 闭合提案 | 暗物质批次 | 已闭合参数尝试 | 最高 q 的点 | q | 同点 reward |
|---|---:|---:|---:|---|---:|---:|
| A 基线 | 200 | 183 | 73,200 | A196 | 10.438037 | 10.138037 |
| C 累计 | 313 | 273 | 273,003 | C311 · r0311_p0177 | 14.477170 | 13.802170 |

C311 同时取得累计最高 q 和 reward。该点为自旋 1/2 的吸热 Dirac 暗物质，质量 156 GeV，能级劈裂 +169.949 keV。在这组参数下，模型预计 7.93 个信号事件通过选择。C312 和 C313 的轮内最高 q 分别为 14.471427 和 13.483635。[逐轮曲线、完整数值及参数](https://github.com/wsunamoutlook-prog/dm_discovery/releases/download/sm200-backup-20261201/SM200-C313-results.json)

C314 的模型请求已有回执。12 月 1 日 15:22 UTC 的状态记录显示，400 个预留参数点中有 300 个完成，这 300 个点里的最高 q 为 10.624864。该轮单独列为未闭合，以上累计值截止 C313。

## 下载最新逐点结果

[下载 C311–C314 科研增量（15.9 MB）](https://github.com/wsunamoutlook-prog/dm_discovery/releases/download/sm200-backup-20261201/sm200-results-C313-20261201.tar.gz) · [文件与账本校验回执](https://github.com/wsunamoutlook-prog/dm_discovery/releases/download/sm200-backup-20261201/oscar-c313-verified.json)

- `rounds/` 和 `points/` 保存 C311、C312、C313 的原始轮次记录及每轮 1,000 个参数点。未闭合 C314 的 300 个已评分点单列在 `partial/C314-scored.json`。
- 包内保留这四轮的上下文、初始参数点、模型请求与返回回执。`manifest.json` 给出每个成员的字节数及 SHA-256。
- `ledger/work.after-C310.jsonl` 从已备份的 C310 账本尾部起连续追加 20,104 条。离线重建时，只将它接到 C310 基线一次。先前 C311 现场增量的 2,891 条记录已经包含在这段账本内。本包用于科研分析，执行续跑另需匹配的 OSCAR 检查点和中间文件。

压缩包 SHA-256 为 `fbea04c7a2d1bffb582d325fba47ce370de1f12cee35b1d0d01912649e740272`。

## 论文图表对应的证据

C300 在其拟合归一化和固定探测器响应下，有 86.0% 的入选预期信号来自 30–55 keV 的真实核反冲，9.1% 来自 200–260 keV。事后选择的六个探测器分箱合计观测到 6 个事件，背景拟合预期为 1.78 个，C300 的信号加背景拟合为 4.35 个。这些能谱比例对应 C300。压缩包提供原始诊断、图、C304 的分箱结果及带时间的 C313/C314 状态记录。[证据和逐文件校验值](https://github.com/wsunamoutlook-prog/dm_discovery/releases/download/sm200-backup-20261201/SM200-C313-research-evidence.tar.gz)

## 复现边界

- 评估器 `deterministic-evaluator-0.30.1`，推断层级 `approximate_recast`，全局显著性尚未标定（`global_pvalue=null`）。
- 数据集 SHA-256 为 `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`。
- 评估器源码 SHA-256 为 `d55f14e6f7a5df3867414e4a0571093aa73110c43c99077676f765e4bd5301e3`。
- 历史 Release 的 `RESTORE-OSCAR.txt` 记载 A200、C310 的逐点表、账本及对应检查点边界。逐调用物理和 profile 中间文件保存在 OSCAR。[备份 Release](https://github.com/wsunamoutlook-prog/dm_discovery/releases/tag/sm200-backup-20261201)
