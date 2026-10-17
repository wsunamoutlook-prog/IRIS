# 当前工程状态 — v0.4

完整记录见 FIFTH_ROUND_REPORT.md；capability_matrix.csv 分开记录实现、集成和验证状态。
完整回归256项通过，不用测试数代替物理或实验验证。

| 能力 | 当前证据 | 剩余门槛 |
|---|---|---|
| 六阶段计算、恢复与预算 | 复核历史141次拟合/产物映射；新链复用既有接口 | 仅best_point_resume，不恢复优化器内部状态 |
| Helm天然氙低能O1/O11 | 独立速率与卷积基准通过 | 核结构模型误差、真实探测器、高能范围未认证 |
| 归档Xe129/Xe131弹性五算符 | 新版本重算AA前向链；定向复现相消负值和正小值 | 需要独立高精度响应或误差界；天然氙缺Xe124/126，高能不支持 |
| 一个SM来源模型 | d5 CP-even Dirac Higgs portal，场表示/维数/质量/树级振幅/LO夸克胶子/NR/计数贯通 | 固定模板；没有全d≤7基、一般RG、Majorana或标量DM |
| 联合物理拟合 | 上游C连续变化，两个互斥样本，共享beta/gamma；17物理调用/251统计评估 | 新独立CLI路径；旧scan/agent尚未用联合评分；无新策略校准 |
| 公开实验固定基准 | XENON1T 50GeV SI公开近似似然，计数及限制比较通过 | approximate_recast；不等于事件级likelihood或本引擎全能区验证 |
| 最新LZ | 原文链接核验；有限获取记录403/404 | 发布包内容未知，四项分析门槛未通过 |
| AI/外部约束 | 准确保留未实现/缺数据状态，0 LLM调用/0费用 | 需要实际模型映射、数据、provider预算及新校准 |

下一优先事项是取得独立高精度核响应/误差界，针对现有相消反例进行验证；随后按真实输入
拓展天然氙及能区。最新LZ同时等待官方发布包，不因缺包阻止低能已验证子空间继续发展。
有新响应后，先执行有限定向基准，再改变搜索排名；不要扩大随机扫描寻找“通过”点。

```sh
.venv/bin/python benchmarks/round5_physics.py --output benchmarks/round5_physics_next
```

输出目录必须未存在。这条命令可重现当前基准及仍未解决的相消诊断；它本身不下载或修复核响应。
固定XENON模板可独立复算：

```sh
.venv/bin/python benchmarks/round5_xenon_fixed.py --output benchmarks/round5_xenon_next
```

保留FIRST至FOURTH报告、旧运行/校准/评价文件、raw和vendor原件。项目不是Git仓库，
依靠源码指纹、ZIP快照、原始归档和SHA256留档；未编辑旧modified-gravity工程。
