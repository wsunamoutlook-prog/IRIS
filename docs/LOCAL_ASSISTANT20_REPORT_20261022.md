# 本地新版 20 组初筛与前 3 名复核 — 2026-10-22

本报告仅使用本轮新建 memory 与产物。初筛由本会话中的助手逐轮读取当前反馈、提交提案；没有调用外部 API 或 mock。助手已见过历史对话，因此这是未导入旧候选/旧 memory 的新起点测试，不是严格盲试。

## 执行范围与证据

- 集群作业 7713158 与 round-100 控制器已取消并核实；已有远端产物保留。
- 原先未完成的 500 点预试验单独保留并排除正式排名。其最初未读反馈时写出的第一张卡用于正式空 memory 的第一轮；没有导入预试验拟合值。
- 正式初筛：20 组 × 50 DE 点；前 3 名按 reward、q、轮次排序，不静默去重。
- 复核：前 3 组各 500 DE 点；沿用各组选定时的参数范围和自由参数子集。这是参数复核，不是 3 种新发现。
- 数据、背景、halo、population 假设与 unitarity 门槛保持不变；本轮没有修改 src 或 tests。
- 源哈希匹配的全量验证为 1311 passed / 0 failed；本轮额外重跑 tests/test_search_repair.py 与 tests/test_profile_recovery.py，17 passed。运行产物审计另行核对预算、reward、逐 bin 贡献、硬约束和失败类别。

## 最好结果

- family: scalar; q = 8.268061451; reward = 7.893061451.
- m_in = 21937.90858 GeV; delta = 378.482843 keV; selected signal count = 0.971021642.
- profiled amplitude scale = 55.98236956; base coefficient = 1e-06 GeV^-2; product = 5.598236956e-05 GeV^-2.
- tested partial-wave norm = 0.002849307661, below 0.5 in the declared finite-channel/energy test. This is not a full S-matrix or UV-completion certificate.
- Unitarity scope: proton/neutron charge sectors are separate; the transition and its reverse are included. Additional diagonal tree interactions are zero by the declared run hypothesis, not ruled out by data. Tested kinetic-energy nodes are 1e-5, 1e-4, 1e-3, 0.003, 0.01, 0.03, 0.06, 0.1, 0.2, 0.3, 0.5 GeV plus geometric midpoints. Other species, radiation, hadronic production and crossed high-energy channels are outside this gate; no continuous-energy certificate is claimed.
- q = 2(log Lik_signal+background - log Lik_background), with common background nuisances profiled. Reward subtracts 0.05 times the implemented structural cost; this is not AIC/BIC.
- approximate_recast; official_reproduction=false; global_pvalue=null. No search-calibrated discovery significance, spin measurement, relic prediction or UV particle identification follows.

## 复核前后

| 初筛轮次 | 自旋/族 | 初筛 q | 500 点后 q | 复核自由参数数 | m_in [GeV] | delta [keV] |
|---|---|---:|---:|---:|---:|---:|
| 20 | scalar | 8.1185348 | 8.2680615 | 6 | 21937.909 | 378.48284 |
| 18 | scalar | 7.9529862 | 8.0152744 | 2 | 99383.129 | 380.66895 |
| 19 | fermion | 7.7120217 | 7.8325607 | 2 | 96458.603 | 386.71163 |

初筛第 18 与 20 组为同一 scalar S+P transition 支持，保留为两组参数复核；不能计作两个独立理论。第 18、19 组固定各自 F，只优化 mass/delta；第 20 组联合优化 mass/delta 与四个 F 系数。三组参数维数不同，不能据此给自旋做公平的统计排序。

## 最佳振幅与 F

x = -t / (0.1 GeV)^2. The overall profiled coefficient above multiplies the following native covariants; omitted directions vanish in this tested card.

- `S`: P_p(x) = (1); P_n(x) = (0.3369562575) + (-0.1792223454) x^1.
- `P`: P_p(x) = (-536.9127426); P_n(x) = (-100.1133279).

For scalar S/P, C_S=(m_a+m_b) ubar_N u_N and C_P=(m_a+m_b) ubar_N i gamma5 u_N. For fermion PS/PP, C_PS=(ubar_chi_b i gamma5 u_chi_a)(ubar_N u_N) and C_PP=(ubar_chi_b i gamma5 u_chi_a)(ubar_N i gamma5 u_N). These are native regular amplitude coordinates; no Lagrangian model identity is asserted.

## 初筛全部 20 组

| 轮次 | 模式 | 族 | m_in [GeV] | delta [keV] | q | reward | 优化维数 | 点结果 |
|---:|---|---|---:|---:|---:|---:|---:|---|
| 1 | explore | scalar | 7408.41 | 0 | 1.7096889 | 1.3846889 | 5 | {"scored": 44, "unsupported_physics": 6} |
| 2 | exploit | scalar | 91270.98 | 0 | 1.735491 | 1.410491 | 5 | {"scored": 46, "unsupported_physics": 4} |
| 3 | exploit | scalar | 1276.1884 | 0 | 3.7487708 | 3.4237708 | 5 | {"scored": 47, "unsupported_physics": 3} |
| 4 | exploit | scalar | 35164.347 | 0 | 3.943109 | 3.618109 | 5 | {"scored": 50} |
| 5 | explore | fermion | 45802.844 | 0 | 2.6740873 | 2.3490873 | 5 | {"scored": 47, "unsupported_physics": 3} |
| 6 | exploit | scalar | 42804.215 | 0 | 3.9496218 | 3.6246218 | 5 | {"scored": 50} |
| 7 | exploit | scalar | 84467.65 | 0 | 3.9577634 | 3.6327634 | 5 | {"scored": 50} |
| 8 | exploit | scalar | 84467.65 | 0 | 3.9577634 | 3.6327634 | 5 | {"scored": 50} |
| 9 | explore | vector | 62440.064 | 0 | 2.2036782 | 1.8786782 | 5 | {"scored": 48, "unsupported_physics": 2} |
| 10 | exploit | scalar | 84467.65 | 0 | 3.9577634 | 3.6327634 | 3 | {"scored": 50} |
| 11 | exploit | scalar | 73245.921 | 0 | 3.9605484 | 3.6355484 | 3 | {"scored": 50} |
| 12 | exploit | scalar | 54230.622 | 0 | 3.9624288 | 3.6374288 | 5 | {"scored": 50} |
| 13 | explore | scalar | 11565.182 | 368.05911 | 7.5898634 | 7.2148634 | 6 | {"scored": 42, "unsupported_physics": 8} |
| 14 | exploit | vector | 24279.31 | 0 | 2.8418359 | 2.5168359 | 5 | {"scored": 44, "unsupported_physics": 6} |
| 15 | exploit | fermion | 2919.5542 | 0 | 3.272821 | 2.947821 | 5 | {"scored": 45, "unsupported_physics": 5} |
| 16 | exploit | scalar | 54230.622 | 0 | 3.9624288 | 3.6374288 | 5 | {"scored": 50} |
| 17 | explore | fermion | 67625.04 | 372.22509 | 7.0322629 | 6.6572629 | 6 | {"scored": 45, "unsupported_physics": 5} |
| 18 | exploit | scalar | 34620.601 | 376.78311 | 7.9529862 | 7.5779862 | 2 | {"scored": 50} |
| 19 | exploit | fermion | 56240.213 | 381.97195 | 7.7120217 | 7.3370217 | 2 | {"scored": 50} |
| 20 | exploit | scalar | 6437.8813 | 378.39288 | 8.1185348 | 7.7435348 | 6 | {"numerical_unresolved": 1, "scored": 49} |

## 覆盖与未完成部分

- 初筛共有 5 个结构支持（含 branch/species 标签），探索轮为 1、5、9、13、17，共 25%；20 次提案不等于 20 种独立理论。
- 按 sector 分配的提案数：`{'0/elastic': 11, '1/2/elastic': 2, '1/elastic': 2, '0/endo': 3, '1/2/endo': 2}`。
- 这次只检验 3 种原生 covariant 内容：scalar S+P、fermion PS+PP、vector Q*S+JA；scalar/fermion 各包含弹性和吸热分支。它不是完整基底、所有 F 或所有 species 的遍历。
- 未覆盖 vector 吸热、三种 spin 的放热分支、real/Majorana/所有混合相位、pole/loop 或新 F-family 注册。20 轮结束时首个 20 轮反思窗口才完成，没有执行第 21 轮的可选 family 提案。
- 原始探索质量范围 1..100000 GeV（log）；delta 正支原始 1e-6..1000 keV，以质量相关 endo_fraction 采样。后续局部参数箱见每轮 proposal JSON。固定 halo SHM: rho=0.3 GeV/cm^3, v0=220, vesc=544, vlab=232 km/s。
- 入射占比采用 conditional=1，不是计算出的宇宙学丰度。此次测试为 DM 核散射候选，没有新跑 SM 替代解释。

## 发现的问题与结论边界

- 搜索分配存在短预算局限：首个吸热探索直到第 13 轮；前 12 轮最高 q 约 3.96，打开吸热分支后升至 7.59。11/20 个提案分配给 scalar 弹性。建议未来独立试验先覆盖 spin×branch，再执行至少 25% 探索的评分分配；本轮未中途改变策略。
- F 相对系数范围有实际影响：scalar S/P 使用同数量级小范围时偏重相干响应，扩大相对 P 权重后改善。大无量纲相对系数不等于同样大的物理耦合；必须连同 profiled 总归一化及硬 unitarity 检查。
- 50 点 DE 预算有限，未证明最优；高质量端退化和边界行为未转换为质量置信区间。不同 spin 的 F 搜索量及自由参数数不同，不能据这些分数认定 spin。
- 初筛有 1 个 profile KKT 未收敛点：KKT=5.630235049e-5，门槛5e-5；三次预算内精度重试停在同一点。保持 q/reward=null，不松门槛，不作为物理排除；后续点与轮次正常继续。具体卡与诊断见 numerical_failures.json。

## 实际账目

- screen: DE=1000; physical=993; reserved profile solves=1058; optimizer objective evaluations=76517; outcomes={'scored': 957, 'unsupported_physics': 42, 'numerical_unresolved': 1}; real API=0; mock=0; toys=0.
  Runtime evidence audit: passed across 1000 DE artifacts; max bin+aux q reconstruction error=2.522e-13.
- refinement: DE=1500; physical=1491; reserved profile solves=1955; optimizer objective evaluations=120107; outcomes={'scored': 1500}; real API=0; mock=0; toys=0.
  Runtime evidence audit: passed across 1500 DE artifacts; max bin+aux q reconstruction error=6.75e-14.

Failed-point outcome counts are per DE evaluation, whereas actual physical call counts account for ledger reuse; they need not match. Ledger unresolved=0 means no pending work, not zero numerical-unresolved outcomes. Provider calls in refinement are deterministic transport of the already-selected assistant-authored cards, not three further reasoning/API calls.

## Frozen provenance

```json
{
  "auxiliary_and_template_hash": "7dfec95c1607c7a5c354d5c92b9b91e5b5099c2c36b73ae8fcc7d7b82b333df0",
  "background_hash": "bd75c5955c60dd88396f02c56bc99796d818665c9963a9aaa6979fe0d4de2e3d",
  "background_scenario": "neutron_tagged",
  "background_scope": "latest EC measurement/efficiency bank + tagged neutron constraint + DUNE atmospheric template; no invented tail broadening",
  "dataset_hash": "7a59d16e50a64c24278c0e408ab5174a55b9c7e81a5903e5ae9c1e4580b3685e",
  "event_hash": "77ee32d20a94dae39bb97e89ea7791acf0f45734a02383f5e50351ee1e4e0429",
  "feedback_version": "profiled-bin-feedback-1",
  "global_pvalue": null,
  "inference_tier": "approximate_recast",
  "kernel_hash": "5d711ec334d58c3021a64e2b55bdf469a2c9bad2c2ada0b32c64cf8051bae77d",
  "nuclear_manifest_hash": "fc571b9e1c5672f90c7b8e6dcc6bb27b6cd1f2244d80881728e290197db228d5",
  "official_reproduction": false,
  "profile_policy": "kkt-preserving-ftol-refinement-1",
  "reward_version": "evaluated-structural-cost-2",
  "spec_data_source_hash": "c1191aea9ee7935ca1e7a13368227dea8710f5b3bb0433007f88f886073bc91c",
  "splitting_search": {
    "branch_budget": "Agent selects a branch; no quota implied by coordinate interval length",
    "definition": "outgoing minus incoming dark-state rest mass; not recoil energy",
    "elastic": "fixed zero, separate discrete control",
    "endothermic": {
      "coordinate": "(delta-lower)/(min(upper, Xe halo threshold at trial mass)-lower)",
      "optimizer_bounds": [
        0.0,
        1.0
      ],
      "proposal_bounds_unit": "keV",
      "scale": "endo_fraction"
    },
    "exothermic": {
      "coordinate": "asinh(delta_keV / 1 keV)",
      "positive_minimum_splitting": null,
      "scale": "asinh",
      "transition_scale_keV": 1.0
    },
    "lower_keV": -200000.0,
    "nr_screen": {
      "max_outgoing_speed_c": 0.1,
      "max_splitting_fraction": 0.001,
      "meaning": "Conservative necessary expansion screens, not truncation-error bounds"
    },
    "parameter": "delta_keV",
    "scope": "Frozen halo and 1..700 keV true-recoil support; no extrapolated response or lifetime",
    "upper_keV": 1000.0,
    "version": "branch-splitting-1"
  },
  "unitarity_policy": {
    "channels": "minimal_nucleon_tree",
    "comparison_rtol": 1e-10,
    "energies_GeV": [
      1e-05,
      0.0001,
      0.001,
      0.003,
      0.01,
      0.03,
      0.06,
      0.1,
      0.2,
      0.3,
      0.5
    ],
    "geometric_midpoints": true,
    "hermiticity_rtol": 2e-08,
    "limit": 0.5,
    "quadrature_rtol": 2e-08,
    "reconstruction_rtol": 2e-07,
    "version": "finite-coupled-tree-1"
  }
}
```

Evaluator: `deterministic-evaluator-0.22.0`; source: `ddcdf6f95c63aaa228efe42b8ee3ef91716375444c4eab563794c392be4c4c9d`.

## Commands

```sh
.venv/bin/python benchmarks/local_assistant20_verify_20261022.py benchmarks/local_assistant20_screen50_20261022 --rounds 20 --points 50
.venv/bin/python benchmarks/local_assistant20_verify_20261022.py benchmarks/local_assistant20_refine3_20261022 --rounds 3 --points 500
.venv/bin/python -m pytest tests/test_search_repair.py tests/test_profile_recovery.py -q
```
These audit/test commands do not launch another physics search. Do not rerun a campaign into an existing immutable output directory.
