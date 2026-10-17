# LZ HEPData v1 发布核验：2026-09-22

结论：对应 arXiv:2609.02823 的 LZ HEPData 182472 v1 已正式公开，且本次实际下载成功。此前“未取得发布包、内容未知”的项目状态已经改变。本次只进行数据取得和内容核验，没有修改物理 evaluator、似然、旧报告或拟合结果，没有运行新搜索。

## 来源、日期与原始归档

- 官方 DOI：https://doi.org/10.17182/hepdata.182472.v1
- 记录：https://www.hepdata.net/record/182472?format=json
- 下载地址：https://www.hepdata.net/download/submission/ins3199115/1/yaml
- HEPData publication_date：2026-09-22；last_updated：2026-09-22 07:49:39 GMT。
- DataCite DOI registered：2026-09-22T07:49:41Z，state=findable，version=1。
- DOI、记录 JSON、DataCite 元数据均实际返回 HTTP 200。
- 压缩包 29,752 bytes，SHA256：`c1191aea9ee7935ca1e7a13368227dea8710f5b3bb0433007f88f886073bc91c`。
- 本地目录：`data/lz_release_network_20260922T212400Z/`。
- 原始包：`HEPData_182472_v1_yaml.tar.gz`；来源响应、下载 manifest、逐文件哈希 inventory、内容审计分别保存，不覆盖原始数据。
- 初次受限网络的 DNS 失败另存在 `data/lz_release_check_20260922T212344Z/`，没有作为服务器未发布的证据。

这是公开材料访问与内容审计，`inference_tier=not_applicable`；取得官方数据本身不是 `official_reproduction`。

## 实际内容

压缩包共 47 个文件：一个 submission.yaml 和 46 张数据表。

| 表组 | 实际内容 | 数量 |
|---|---|---:|
| Science Sample Data | S1c [phd] 与 log10(S2c [phd]) 事件坐标 | 1710 行 |
| Prompt Veto Sample Data | 同上 | 66 行 |
| Delayed Veto Sample Data | 同上 | 55 行 |
| L01s/L01v 至 L20s/L20v | 质量网格上的耦合上下限、预期中位数及 ±1/±2 sigma 带、局部显著性 | 40 张表 |
| O01s、O01v、O04s | 质量与劈裂网格上的同类统计结果 | 3 张表，每张 20 行 |

所有表均核对列长度一致、值为有限数值。事件列 header 写 log(S2c)，submission 说明明确为 log_10，因此按十进制解释。三个样本各自内部没有完全重复的坐标对；这不代替样本选择及独立性审计。

Science 第 1077 行（从 1 开始）为 S1c=540.07916 phd、log10(S2c)=3.966964，对应 S2c≈9267.52999 phd，与已知候选摘要坐标吻合。这是坐标核对，包内没有用于身份交叉验证的事件编号或时间戳。Science 1710 行也与项目保存的论文 v1 observed counts 相符。

O01s/O01v/O04s 质量取值为 400、1000、4000 GeV，劈裂取值为 0、50、150、200、250、300、350 keV；每张表 20 行而非完整 3×7 网格。不能擅自补齐缺失点。O01s 表最大局部显著性为 3.3，O01v/O04s 为 3.4，均为合作组结果，不是本项目重新计算。

## 本包未提供的内容

检查全部文件和 HEPData 列出的 additional resources 后，未见：

- 信号效率曲线或选择 acceptance；
- 真反冲能量到 S1/S2 的迁移矩阵或完整随机响应；
- 各样本归一化背景 PDF、信号 PDF；
- 可执行完整 likelihood 或可直接评价的 profile-likelihood 网格；
- nuisance 辅助约束协方差；
- 事件编号、时间戳等额外逐事件字段。

这里的“未见”仅针对本次下载的 v1 发布包及其列出的附件，不代表这些内容在论文或其他官方材料中全部不存在。结果表是限制/显著性摘要，不能据此唯一重建任意参数点的 likelihood。

## 对现有工程的影响

1. 三样本观测数据已经取得。接下来可以导入实际 S1c/log10(S2c) 样本，并核对论文观测分布。
2. O01s、O01v、O04s 表直接提供与现有物理分支相关的官方固定模型基准。需先核对算符定义、耦合归一化/单位、核响应、halo 与统计约定，再比较数值；不能把表中耦合直接当作当前代码的 GeV^-2 系数。
3. 当前只有单候选的近似 LZ 项不应被无条件升级为完整实验似然。构建 S1/S2 三样本模型仍需响应与背景模板，已有合成共享 nuisance 组件可以复用。
4. 官方结果表和发布事件源于同一批数据，不能把二者当作独立约束相乘；未来三样本项也应替换旧候选项，不能重复计入候选。
5. 此次 LZ 发布不自动补全 XENON1T 高真反冲能量响应，旧联合拟合在这一点上的局限仍存在。
6. 没有进行新显著性或全局校准；既有搜索的 `global_pvalue=null` 保持不变。

最优先的后续工作是完成三样本观测适配和官方固定模型基准核对，再在现有响应与背景输入的支持范围内升级 LZ 似然。

## 本次执行记录

通过 requests 读取官方记录与 DOI 元数据并下载版本固定的原始 YAML 包；复用 `dm_discovery.release_inspection.inspect_release` 做不解压、不执行的安全盘点；逐表检查列、长度和有限数值；核对 science 总数和候选坐标。未修改生产源码，未启动 DE 或 toys，未调用 LLM provider。

机器可读证据：同目录下的 `manifest.json`、`download_manifest.json`、`inventory.json`、`content_audit.json`。
