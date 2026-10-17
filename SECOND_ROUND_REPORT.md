# 第二轮：官方软件归档与后端验证

本轮取得 WimPyDD 官方软件归档并完成独立数值检查；**LZ 2026 的实验数据包仍未取得，真实拟合保持 blocked**。
本轮没有新增模型搜索，没有把旧软件里的响应当成 LZ 官方响应。

## 实际取得的软件

- 出版社页面：[Mendeley Data](https://data.mendeley.com/datasets/rfjb6tkzr8/1)，DOI `10.17632/rfjb6tkzr8.1`。
- 数据发布版本 1；内部软件文件名 `WimPyDD_1.6.2.zip`；MIT 许可证已核验。
- 大小 38,973,291 字节；实际 SHA256 与发布方元数据完全一致：
  `eb9e0f20228c32cc3977ddc5767ead6bb9eb0d0e47e3226770ac99e731d15a3f`。
- 原始 ZIP/文件元数据在 `data/raw/software/`；源代码原样提取到 `vendor/wimpydd-1.6.2/`。
- 提取排除了归档中的 `.git` 和 Python 字节码，检查路径穿越与符号链接；未修改上游源代码。
- 独立 Python 3.10 环境 `.venv-wimpydd`，NumPy 1.26.4、SciPy 1.11.4、Matplotlib 3.8.4；依赖锁 `requirements-wimpydd.lock`。
- 审计时在 runtime 副本运行；原始归档和 vendor 文件哈希复查未变。

## 已运行的验证

主项目单元/集成测试：**57 通过，0 失败，0 跳过**。官方实验复现门槛仍 blocked，未计作通过。

后端审计目录：[本轮结果](benchmarks/backend_audits/20260913T210806Z-a5e561ca/manifest.json)。

| 检查 | 结果 | 范围 |
|---|---|---|
| 点质子自旋矩阵对照 | 21/21 通过 | O1/O4/O6/O10/O11、O4+O6、O1+O11；3 个小 q 点 |
| 最大相对差 | 1.166e-06 | 预先设置容差 2e-5，保留归档代码常数约定 |
| O1 吸热/弹性/放热端点 | 3/3 通过 | 独立两体运动学端点 |
| 氙低能截面探针 | 30 组调用 | 5 算符 × 6 能量，0.1–38 keV；每组含 9 同位素槽位 |
| 截面非负性 | 所有可用表项通过 | 非负不等于核模型精度认证 |
| DirectDM 兼容环境 | 3/3 通过 | u/d 向量电荷的 c1p/c1n，mχ=100 GeV、q=0.05 GeV |

数值表：
- [自旋基准](benchmarks/backend_audits/20260913T210806Z-a5e561ca/spin_trace_comparison.csv)
- [端点基准](benchmarks/backend_audits/20260913T210806Z-a5e561ca/endpoint_comparison.csv)
- [氙截面探针](benchmarks/backend_audits/20260913T210806Z-a5e561ca/xenon_cross_section_probe.csv)
- [DirectDM 结果](benchmarks/directdm_legacy_probe.json)

归档 WimPyDD 使用 c0=cp+cn、c1=cp−cn。独立自旋迹检查直接构造 Pauli 张量积，包括 O4/O6 干涉；没有猜测 matching table。
上游常数 mN=0.931 GeV、c=3e5 km/s 用于约定测试，不把它与主 evaluator 精确常数的差别误作物理差异。

DirectDM 在该兼容环境的有限检查未出现 ODEintWarning；仍有 pkg_resources 弃用提示。主环境的原始警告和首轮结果均保留。不能据这三个向量电荷点认可任意夸克匹配或非弹性模型。

## 发现的核响应缺口

归档中的 Xe-124、Xe-126 使用 `itar=0` 缺表标记，合计原子丰度 0.00184（0.184%）。上游会返回零；本项目审计将其变成 **null / missing_response**，没有伪装成真实零率，也没有重归一化余下同位素。

该归档采用其文档中的 Anand/Catena 核响应，**不等于 LZ 使用的 GCN5082/DMFormfactor-v6 修改版本**。没有生成完整天然氙总信号，没有把主搜索中的 O4/O6/O10 解锁，也没有验证 248 keV 的高动量响应。

## HEPData 获取仍被阻塞

已再次沿论文链接检查 [HEPData 182472](https://www.hepdata.net/record/182472)：

- 浏览器停在 Cloudflare“请验证您是真人”，需要用户手动完成。
- DOI `10.17182/hepdata.182472.v1` 本次返回 HTTP 404。
- DataCite 对该 DOI 的记录查询也返回 HTTP 404，原始响应在 `logs/round2/`。
- 这些结果只能说明本次访问/解析失败，不能断言发布包不存在。表名、事件列表、背景 PDF 和响应文件仍未取得。

也检查了 LZ 官方网页及出版物入口，未取得可以替代本次发布包的对应机器可读数据。没有用较早的 LZ 数据替换本次分析。

下一步需要你在浏览器中手动完成 HEPData 验证。如果可以下载，保留原始压缩包并放入 `data/incoming/`；取得后才能继续核对具体缺失的表和代码。

## 新增接口与命令

```bash
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
.venv/bin/python -m dm_discovery backend-audit --config configs/backend_audit.yaml
```

该命令每次新建独立审计目录，先验证发布方和源文件哈希，再启动子进程，90 秒超时终止。仅接受固定审计模式、有限低能网格，不能改成 experimental inference。

本轮还实际执行 `validate`、`audit-data`、`doctor`、`reproduce` 及 `benchmarks/probe_directdm_legacy.py`。
`reproduce` 继续正确返回退出码 2 / blocked。没有付费 API 调用；没有新增参数扫描或实验结论。

新增/修改的核心文件：`backend_audit.py`、`wimpydd_worker.py`、`cli.py`、`audit.py`、`tests/test_backend_audit.py`、`configs/backend_audit.yaml`、`benchmarks/probe_directdm_legacy.py`、两份环境锁/软件清单、资料审计与 README。此前运行记录未修改。
