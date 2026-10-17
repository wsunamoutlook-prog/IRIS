# DM 链路图状态依据
核查日期：2026-09-15。只生成说明图，没有运行搜索或修改物理引擎。
“做完”仅指对应行的有限能力。未完成项不因为同一框内已有代码而改标完成。
实线展示已运行的受限合成主链；带 * 的能力使用独立入口/基准，尚未统一接入主搜索。
PDF/效率/标定中的实验缺口、核物理精度缺口，以及 AI 策略闭环均保留为没做完。

## 1. 候选模型提案
- 做完：有限语法与随机候选
- 做完：受控 JSON／固定算符模板
- 没做完：LLM 提案、通用理论生成
- 证据：`src/dm_discovery/grammar.py`, `src/dm_discovery/schemas.py`

## 2. LangGraph 编排
- 做完：合成主搜索的阶段编排
- 做完：预算、缓存、断点恢复
- 没做完：SM／高能基准统一接入搜索
- 证据：`src/dm_discovery/search.py`, `docs/DETERMINISTIC_PIPELINE.md`

## 3. 当前运行 Memory
- 做完：成功／失败与评分记录
- 做完：模型、数据、源码与阶段哈希
- 说明：记录已完成；策略学习见模块 4
- 证据：`src/dm_discovery/search.py`, `src/dm_discovery/storage.py`

## 4. 策略更新与闭环
- 没做完：根据结果更新候选分布
- 没做完：让记忆改变下一轮提案
- 说明：真实 LLM 调用：0
- 证据：`src/dm_discovery/search.py`, `src/dm_discovery/schemas.py`

## 5. 语法与对称性
- 做完：schema／固定模板检查
- 做完：d5 Higgs portal 表示核对*
- 没做完：任意场／规范不变量枚举
- 没做完：通用 d≤7 生成与检查
- 说明：已有的是固定模板编译器
- 证据：`src/dm_discovery/schemas.py`, `src/dm_discovery/sm_portal.py`, `tests/test_round5_connections.py`

## 6. 振幅与 matching
- 做完：六类 Dirac 核子模板
- 做完：固定 portal：树级＋LO*
- 没做完：通用符号振幅／任意模型
- 没做完：更广 matching、NLO／RG
- 说明：解析模板已有独立数值检查
- 证据：`src/dm_discovery/matching.py`, `src/dm_discovery/sm_portal.py`, `tests/test_pipeline.py`

## 7. 核响应与反冲谱
- 做完：低能率；固定高能 O1/O4*
- 做完：核响应与 halo 数值检查
- 没做完：LZ 核输入与高 q 精度验证
- 没做完：高能 O1 全天然氙同位素
- 说明：高能 O1/O4 是 NR EFT 对照
- 证据：`src/dm_discovery/physics.py`, `src/dm_discovery/nuclear_backend.py`, `benchmarks/lz_round10_fixed_forward_verified_20260914/summary.json`

## 8. 探测器响应
- 做完：合成响应与计数
- 做完：NEST 平均 S1/S2*
- 没做完：LZ 完整响应、效率与标定
- 没做完：实测 NR 分布验证
- 说明：平均曲线不等于完整响应 PDF
- 证据：`src/dm_discovery/detector.py`, `benchmarks/lz_round9_nest_means_verified_20260914/summary.json`

## 9. 拟合与数据评分
- 做完：合成拟合、参数优化与评分
- 做完：共享 nuisance 组件*
- 没做完：真实 LZ 三样本联合拟合
- 没做完：LZ 外部约束／全局显著性
- 说明：global_pvalue = null
- 证据：`src/dm_discovery/likelihoods.py`, `src/dm_discovery/joint_likelihood.py`, `src/dm_discovery/constraints.py`, `benchmarks/lz_round11_readiness_20260914/summary.json`

