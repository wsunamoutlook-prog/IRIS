# 第四轮：持久化、预算与有限搜索校准复核

复核范围为 `search.py`、`storage.py`、`calibration.py`、`cli.py`。读取了项目及模块 AGENTS.md。最初只读检查，随后按主任务授权修复 `search.py` / `storage.py` 并新增 `tests/test_persistence_round4.py`。未修改历史 run、原始数据、vendor、排名或主验证日志；没有运行大型扫描或付费 API。

## 已复现并修复

| 优先级 | 缺陷 | 改后行为 |
|---|---|---|
| P1 | 未完成 attempt 恢复仅保留调用数，丢失已落盘最佳点；返回的 attempt 调用数也只含恢复后部分 | 从持久化参数记录找回有效最佳点，校验其参数域、reservation、模型/数据/config/source cache key；最终仍计入预算重新计算。报告跨中断总调用数和本次调用数。 |
| P1 | `Store.recover` 不比较已入库记录与 JSON，也不检查 JSON 缺失 | 在导入任何 orphan JSON 之前，检查 SQLite 行 ID、payload ID、文件名、JSON 内容一致及完整存在。不一致直接拒绝。JSON 已写但 DB 尚未提交的正常恢复仍支持。 |
| P1 | JSONL 最后一行被截断后，解析错误可能被 graph 当成普通模型 numerical_failure，污染剩余搜索 | journal 统一严格解析；截断、空白行、非对象或非有限 JSON 常数抛 `RuntimeError`。进入 graph 前预检三个 journal。保留原字节，不自动截去尾部，也不补回可能已经花掉的预算。 |
| P2 | validation/source gate 不包含依赖声明文件 | `pyproject.toml`、`requirements.lock`、`requirements-wimpydd.lock` 的内容进入 source fingerprint。任一修改使旧 gate 失效。 |
| P2 | 存在 `source_snapshot.zip` 就跳过；中断留下的截断 ZIP 可被误认为有效快照 | 必须同时存在 manifest；核对 source hash、整包 SHA256、成员清单/数量、CRC 及逐文件 SHA256。损坏产物保留并拒绝继续。 |
| P2 | `report` 使用当前似然重算历史 background baseline，再与旧 attempt NLL 一起覆盖 CSV，可能混用版本 | 在打开 SQLite 或写入任何文件之前，比较 run 的 source_hash、evaluator_version、likelihood_version 与当前上下文。任一不一致即明确拒绝，旧报告所有字节保持不变。 |

### 有限预算中断的真实计算复现

模型为 O1，固定 p/n 比，合成数据 `synthetic_dataset(seed=4, exposure=10000, injection_scale=10)`；优化种子 5，每模型与全局预算均为 12。第 10 次 physics call 已预留、尚未计算时抛出 `KeyboardInterrupt`，随后恢复。

| 指标 | 修复前 | 修复后 |
|---|---:|---:|
| 中断前已完成的有效点 | 9 | 9 |
| 中断前最佳 NLL | 23.518819299289557 | 23.518819299289557 |
| 恢复结果最佳 NLL | 26.183302562127807 | 23.518819299289557 |
| 背景 NLL | 26.183302562127807 | 26.183302562127807 |
| journal 实际计费调用数 | 12 | 12 |
| attempt.physics_calls | 2 | 12 |
| 恢复后本次调用数 | 2 | 2 |
| 最终独立 recheck | 有，但错误选择了背景初始点 | 有，保留并重算中断前最佳点 |

改后共 11 条有效参数样本和 12 次已计费 reservation；二者相差的 1 次是已预留但中断的调用。还测试了第 11 次调用中断、仅剩 1 次预算的情况：若已有持久化有效点，允许将这 1 次全部用于最终 recheck。

修复前隔离证据：`/private/tmp/dm-review-round4/evidence-ub6ahppw/result.json`。修复后隔离证据：`/private/tmp/dm-review-round4/after-zyd37aad/result.json`。这些 tmp 文件可能被系统清理；可保留的最小复现位于新增测试文件中。

### 完整性检查的最小复现

- 先提交 attempt 1，SQLite 中 NLL 为 3，然后只把 `attempts/0001.json` 的 NLL 改为 123。原 `recover()` 返回成功；现实现抛 `RuntimeError`。
- 删除已提交 attempt 1 的 JSON。原实现返回成功；现实现拒绝。另一个尚未入库的合法 orphan 在这种冲突发生时也不会先被导入。
- 仅修改 `requirements.lock`，原 source hash 不变；现 source hash 变化。
- 写入 13 字节 `PK\x03\x04truncated` 作为已有 ZIP，原 `snapshot_sources()` 返回成功且 manifest 不存在；现实现拒绝并保持字节不变。

## 验证

运行：

```sh
.venv/bin/python -m pytest -q tests/test_persistence_round4.py tests/test_resume.py tests/test_engine.py
```

结果为 **31 passed，7.23 秒**。覆盖恢复后的最佳点保持、跨中断预算、单次剩余 recheck、immutable JSON/SQLite 冲突、合法 orphan 恢复、journal 截断与格式损坏、依赖声明 gate、ZIP 损坏及三种版本不一致时的报告保护。新增测试全部使用隔离 tmp 目录，不接触旧实验。

跨版本报告测试分别改变 source_hash、evaluator_version、likelihood_version；三个 case 都在任何数据库创建或数值后处理前拒绝。逐文件比较确认旧 CSV、Markdown 和 manifest 字节及文件集合完全不变。当前版本正常报告与恢复流程仍由原 `test_resume.py` 端到端覆盖。

主任务在汇总其他物理/数据接口变更后还需重新运行项目 `validate`；本复核没有更新主 validation gate。

## 仍需明确的边界与后续项

1. **恢复不是 DE 内部状态恢复。** 现实现保留历史最好点和全部已花预算，重新启动优化器。相同调用预算下，经过中断的搜索不保证与不中断搜索访问完全相同的点；不能把两者声称为逐点相同算法轨迹。`resume_state.optimizer_state_restored=false` 已记录。若预算已耗尽而 final artifact 尚未提交到 attempt，仍会明确 budget_exhausted，不能凭空增加预算。
2. **损坏 journal 选择拒绝继续，不自动修复。** 尾部可能属于已执行但未完整写入的调用，自动丢弃会低估预算。需要未来设计保留原文件的显式恢复记录，或把 reservation 和参数结果放入事务型数据库。当前 `exclusive=True` 写入中断仍可能留下不完整 JSON；现恢复会拒绝，不会伪装成功。
3. **依赖声明一致不等于实际环境一致。** manifest 记录实际包版本，但 resume 尚未逐项验证当前安装包/Python 版本；锁文件内容不变却手工替换运行环境仍可能影响数值。下一步应定义只包含关键数值依赖的 runtime fingerprint，同时覆盖独立 WimPyDD 环境。
4. **历史报告使用规则。** 跨版本重新生成现已拒绝；可直接读取保存的历史报告。若必须重生成，需要恢复相同 source/evaluator/likelihood 上下文和适用环境。版本字段缺失的旧 manifest 同样不会默认放行。本次没有改写任何历史排名。
5. **壁钟超时为本次 optimize 调用的边界检查。** 单个 evaluator 调用不能被该计时器强制打断，中断恢复会开始新的计时区间。跨中断物理调用预算已保持；总墙钟上限尚非硬保证。

## 完整搜索模拟的统计可比性

当前 `calibrate-search` 对 observed 和每个背景 toy 使用同一有限候选列表、配置、固定优化器种子和预算；每个 toy 都重新跑 graph。遇到不完整/数值失败的搜索会让整次 calibration 失败，不会静默丢掉失败 toy；还检查了 model status 序列一致。plus-one 尾概率、二项分布区间及有限分辨率均有留档。这是合理的有限算法工程检查，不能推出任意理论空间或全 nuisance 范围的显著性。

仍应注意：

- 当前 calibration 没有 resume 接口，toy 目录不可覆盖；中断后需要新 calibration。若未来支持恢复，不应混用上述“重新启动优化器但保留 best”的轨迹和不中断算法校准，除非把中断策略纳入被校准算法。
- `synthetic_dataset` 的 observed 辅助观测固定为 1；`bootstrap_dataset` 的辅助观测按高斯波动。对一个指定 observed 数据计算背景尾概率并不要求 observed 本身再随机化，但当前演示不构成完整 null ensemble 的频率覆盖测试。未来做覆盖率或功效实验时，observed ensemble 与 null toy 必须明确采用相同辅助观测生成约定。
- 无拟合收敛证明；因此校准的是有限预算算法输出，而非精确 profile-likelihood 全局极值。数据相关提前收敛可能使调用数不同，这本身不意味着算法不匹配。
- 状态、阶段链完整性只能证明程序与产物结构；物理范围、真实实验响应及官方基准是否有效仍由主任务的物理/数据验收决定。本复核没有为这些事项增加认证。
