# A/B/C/D 三自旋与 EFT2024 响应更新

**C 已设为新的统一入口默认主搜索；A/B/D 保留为对照。旧集群任务没有改动，没有发起真实 API 调用。**

C 联合提出结构和明确的参数点，不再对这些振幅参数运行 DE；B 使用 agent 参数种子＋DE；A 使用单个种子＋DE；D 是无 memory 的随机结构＋DE。四组均按 q 优化，reward/complexity 只报告。信号归一化和背景 nuisance 仍需 profile。

## 自旋与资源

起步 72 提案，三个自旋各 24 个等预算分配。随后 B/C 可引用已经评分的跨自旋证据调整权重，每四次提案至少一次强制探索，探索按自旋轮换。A/D 始终均分。共享最多 8 个 CPU；1/3 指分配的参数点预算，不保证 1/3 的实际 CPU 秒数。

完整注册表为 7/48/52 个冗余构造，generic rank 为 4/16/36。通过有限单项核匹配的弹性子集为 6/45/32，吸热和放热分别为 6/39/24。主采样使用这些已检查的入口；未通过者保留明确的 capability witness，不能当物理排除。每个组合、参数点仍重新检查匹配、核响应、占比、unitarity 和数值收敛。

本轮没有完成全部 Majorana/实矢量限制、所有高阶核流、所有复相位或通用 pole/loop。这一版是明确的 contact 对照；不宣称三个自旋具有相同的完整 EFT 截断。

## 实际验证

- 全项目：1667 passed，0 failed，0 skipped。其中新版相关回归有 91 项单独复核通过。
- A/B/C/D 各 96 轮离线 mock（8 workers），覆盖起步、调权、续跑和强探索；mock 的 q 不用于 LZ 结论。
- C 的真实物理评分链另跑 3 轮、12 个参数点：{'scored': 12}。提案来自离线脚本，真实 API 调用为零；这是接口 smoke，不是新最优结果或学习效果证明。
- 用实际拟合的完整二维残差、各 bin 贡献和三个自旋的记录，分别通过 B/C context 节点；检查反馈未截断、跨自旋 memory 可检索。
- 完整 52 项 vector 支持的 75 个明确参数点，compact 输出为 6174 bytes，精确还原；B 的批次也通过同类离线传输检查。真实模型输出质量仍需实际运行检验。
- 107 构造 × 三运动学分支：321 个逐自旋正反过程检查通过；221 个有限 free-nucleon matching 点通过，100 个明确不支持。不是所有质量和所有组合的证明。
- 新响应 508 项数值检查通过。保留了第一版 MC 协方差相对误差检查未通过的记录，并以新独立种子重检统计一致性；不把 MC 自洽当独立探测器校准。

## 响应更新与固定模型

公开 NEST EFT2024 的 upstream quanta moments 已接入，NR 信号、普通 ER、EC、MSSI、中子及大气中微子的相关模板一起重建。事件、控制计数和测量辅助约束不变；模板与缓存使用新版本及独立哈希。原始输出、旧模板和历史排名保留。

真实反冲网格仍为 1–700 keV，其中 NR 超过 330 keV 的部分是公开模型外推，未变成经新校准验证的响应。

固定振幅、质量、分裂和相对系数不变，仅重新 profile 背景及归一化。以下是输入响应变化的对照，不是新 agent 搜索的最优结果：

| 固定控制 | 旧响应 q | EFT2024 moments q | 新响应拟合信号数 | 状态 |
|---|---:|---:|---:|---|
| fermion_elastic | 约 0 | 约 0 | 约 0 | scored |
| fermion_endo | 1.181291 | 5.852724 | 0.961578 | scored |
| historical_D14 | 9.093816 | 7.956735 | 0.969062 | scored |
| scalar_elastic | 约 0 | 约 0 | 约 0 | scored |
| scalar_endo | 1.181291 | 5.852724 | 0.961578 | scored |
| vector_elastic | 约 0 | 约 0 | 约 0 | scored |
| vector_endo | 1.181291 | 5.852724 | 0.961578 | scored |

固定检查总状态：`passed_finite_forward_checks`。表中小于 1e-6 的数值显示为约 0，原始值保留。详细容差、profile 轨迹和逐点结果在 `benchmarks/ABCD_three_spin_20261025/fixed_response_v1/`。

同一历史 D14 卡片的 q 从约 9.094 变成 7.957，而固定 O1 吸热点从约 1.181 变成 5.853。没有重新搜索参数；这说明响应更新会改变相对偏好，旧排名不能直接迁移。

**官方 ER 尾部仍未复现。** 用与旧检查相同的能量混合和 moment proxy，异常点的 NR band 诊断从 -1.82 到 -1.74（论文约 -1.5），ER 从 -5.78 到 -8.27（论文约 -6.7）。ER 未满足预先沿用的 0.5-sigma 容差。这个条件计算不是官方校准带，不能声称拿到完整选后 PDF。

仍缺：本次选择条件的非 Gaussian ER/EC 极端尾、AC/MSSI 选后形状及转移协方差、完整位置/时间响应、选择效率关联误差。高能核响应也有独立的不确定性。这些不能由 NEST 均值/方差替代。本结果维持 `approximate_recast`，`global_pvalue=null`。

## 使用与证据

详细参数、四组差异、采样及启动命令见 [运行说明](ABCD_THREE_SPIN_RUN_20261025.md)；目标见 [目标 MD](ABCD_THREE_SPIN_GOALS_20261025.md)。主入口为 `src/dm_discovery/multi_spin_search.py`，默认 `--arm C --mode mock`。

公开响应来源：[NEST EFT2024 detector card，固定 commit 541b643](https://github.com/NESTCollaboration/nest/blob/541b6430dae6ea289cf110c99f174a9187f7fdee/include/Detectors/LZ_WS2024.hh)。下载副本、编译信息、随机种子和哈希均保存在 data/lz_eft2024_public_20261025 及 benchmarks/lz_eft2024_response_20261025。

零 API 的可执行 smoke：

```sh
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
.venv/bin/python -m dm_discovery.multi_spin_search --arm C --mode mock \
  --rounds 6 --point-budget 48 --batch-size 8 --population 8 --generations 0 \
  --workers 8 --output benchmarks/three_spin_C_smoke_next
```

Evaluator: `deterministic-evaluator-0.27.0`。Source: `65546dbfcd6fee107a27dc2cd753f2effd1662b0cb055d9ddf85128fb91d5a57`。
Dataset: `7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e`。Event: `77ee32d20a94dae39bb97e89ea7791acf0f45734a02383f5e50351ee1e4e0429`。

不把本轮 mock 当真实 AI 效果，不从固定卡重算推出新的全局最优，也不把跨自旋分数接近解释为识别了粒子自旋。
