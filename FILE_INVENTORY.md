# 当前文件索引 — v0.4

优先阅读 [第五轮报告](FIFTH_ROUND_REPORT.md)、[README](README.md) 和 [计算链设计](docs/DETERMINISTIC_PIPELINE.md)。历史报告与运行保留。

## 核心代码

- [__init__.py](src/dm_discovery/__init__.py)
- [__main__.py](src/dm_discovery/__main__.py)
- [audit.py](src/dm_discovery/audit.py)
- [backend_audit.py](src/dm_discovery/backend_audit.py)
- [calibration.py](src/dm_discovery/calibration.py)
- [cli.py](src/dm_discovery/cli.py)
- [constraints.py](src/dm_discovery/constraints.py)
- [data_contract.py](src/dm_discovery/data_contract.py)
- [detector.py](src/dm_discovery/detector.py)
- [grammar.py](src/dm_discovery/grammar.py)
- [joint_likelihood.py](src/dm_discovery/joint_likelihood.py)
- [joint_runner.py](src/dm_discovery/joint_runner.py)
- [likelihoods.py](src/dm_discovery/likelihoods.py)
- [matching.py](src/dm_discovery/matching.py)
- [nuclear_backend.py](src/dm_discovery/nuclear_backend.py)
- [physics.py](src/dm_discovery/physics.py)
- [pipeline.py](src/dm_discovery/pipeline.py)
- [release_inspection.py](src/dm_discovery/release_inspection.py)
- [response_worker.py](src/dm_discovery/response_worker.py)
- [schemas.py](src/dm_discovery/schemas.py)
- [search.py](src/dm_discovery/search.py)
- [storage.py](src/dm_discovery/storage.py)
- [wimpydd_worker.py](src/dm_discovery/wimpydd_worker.py)

## 测试

- [test_backend_audit.py](tests/test_backend_audit.py)
- [test_contract_round4.py](tests/test_contract_round4.py)
- [test_engine.py](tests/test_engine.py)
- [test_halo_stability.py](tests/test_halo_stability.py)
- [test_joint_likelihood.py](tests/test_joint_likelihood.py)
- [test_persistence_round4.py](tests/test_persistence_round4.py)
- [test_physics.py](tests/test_physics.py)
- [test_pipeline.py](tests/test_pipeline.py)
- [test_resume.py](tests/test_resume.py)
- [test_statistics.py](tests/test_statistics.py)

## 配置

- [agent.yaml](configs/agent.yaml)
- [backend_audit.yaml](configs/backend_audit.yaml)
- [expanded_couplings.yaml](configs/expanded_couplings.yaml)
- [expanded_xe129.yaml](configs/expanded_xe129.yaml)
- [expanded_xe131.yaml](configs/expanded_xe131.yaml)
- [joint_synthetic.yaml](configs/joint_synthetic.yaml)
- [reference.yaml](configs/reference.yaml)
- [round4_archive.yaml](configs/round4_archive.yaml)
- [round4_calibration.yaml](configs/round4_calibration.yaml)
- [round4_helm.yaml](configs/round4_helm.yaml)
- [round4_pn.yaml](configs/round4_pn.yaml)
- [search_calibration.yaml](configs/search_calibration.yaml)
- [smoke.yaml](configs/smoke.yaml)
- [validation.yaml](configs/validation.yaml)

## 模型示例

- [axial_nucleon.json](configs/models/axial_nucleon.json)

## 文档与模式

- [DATA_HANDOFF_CHECKLIST.md](docs/DATA_HANDOFF_CHECKLIST.md)
- [DETERMINISTIC_PIPELINE.md](docs/DETERMINISTIC_PIPELINE.md)
- [JOINT_LIKELIHOOD.md](docs/JOINT_LIKELIHOOD.md)
- [PERSISTENCE_REVIEW_ROUND4.md](docs/PERSISTENCE_REVIEW_ROUND4.md)
- [PHYSICS.md](docs/PHYSICS.md)
- [PHYSICS_REVIEW_ROUND4.md](docs/PHYSICS_REVIEW_ROUND4.md)
- [USER_PROJECT_BRIEF.md](docs/USER_PROJECT_BRIEF.md)
- [config_schema.json](docs/config_schema.json)
- [dataset_schema.json](docs/dataset_schema.json)
- [joint_run_schema.json](docs/joint_run_schema.json)
- [model_schema.json](docs/model_schema.json)
- [references.json](docs/references.json)
- [stage_schema.json](docs/stage_schema.json)

## 结果与工程核验

- 当前运行和校准路径：[第四轮报告](FOURTH_ROUND_REPORT.md)。
- 历史结果：[第三轮报告](THIRD_ROUND_REPORT.md)、[第二轮报告](SECOND_ROUND_REPORT.md)、[第一轮报告](FIRST_ROUND_REPORT.md)。
- 完整性检查：[verification.json](logs/round4/verification.json)，脚本 [verify_round4.py](benchmarks/verify_round4.py)。
- 实际中断恢复证据：[resume_probe.json](logs/round4/resume_probe.json)。
- 历史报告保护证据：[historical_report_guard.json](logs/round4/historical_report_guard.json)。
- 第四轮运行和调试记录：logs/round4；联合似然结果：joint_runs/synthetic_test。
- 核响应相消域诊断：[nuclear_precision_audit.json](benchmarks/nuclear_precision_audit.json)。
- 原始来源：data/raw；归档源：vendor；响应缓存：cache/nuclear_responses。

## 第五轮新增交付

- FIFTH_ROUND_REPORT.md：审计、公式、基准、运行计数和未闭合门槛。
- capability_matrix.csv：41项能力，独立记录实现/集成/验证/范围/证据/阻塞/优先级。
- benchmark_comparison.csv：151行数值比较；144行在预声明容限内，7行仅诊断，不是151次独立科学验证。
- src/dm_discovery/sm_portal.py、joint_physics.py：固定SM编译器与连续联合物理拟合。
- tests/test_round5_connections.py：独立公式、模型关系、样本选择、共享profile和中断恢复。
- configs/models/higgs_portal_d5.json、configs/round5_portal.yaml、configs/round5_joint_physical.yaml。
- docs/higgs_portal_schema.json、docs/joint_physical_config_schema.json。
- benchmarks/round5_physics.py、round5_portal.py、round5_xenon_fixed.py：可复算有限基准。
- benchmarks/round5_physics_verified、round5_portal_final、round5_xenon_final：最终比较结果。
- portal_evaluations/synthetic_test/20260914T131155Z-ee2a7727：SM前向链。
- joint_physics_runs/synthetic_test/20260914T131155Z-5a0c6a41：连续联合拟合。
- evaluations/synthetic_test/20260914T131410Z-f09f8431：新版本AA归档后端回归。
- logs/round5：基线/最终验证、原始失败、定向正小响应前向结果、实体映射和完整性核对。
- data/acquisition_round5_network、data/acquisition_round5_xenon：获取日志、原始下载、官方源码和本地盘点子集。
- data/acquisition_round5_summary.json：按LZ/XENON/SM/联合分析拆开的四项门槛。
- round5_delivery_manifest.json、logs/round5/final_source_snapshot：交付文件哈希和冻结源码。

benchmarks/round5_physics_final 是一次诊断选点断言失败的保留目录；最终成功目录为
round5_physics_verified。round5_xenon_fixed 是旧SciPy接口兼容性失败的保留目录；
最终成功目录为round5_xenon_final。未用成功结果覆盖失败证据。
