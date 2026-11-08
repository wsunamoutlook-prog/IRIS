"""Summarize immutable detector checks and paired fits without changing scores."""
from pathlib import Path
import json,hashlib,xml.etree.ElementTree as ET
from dm_discovery.search import source_fingerprint
from dm_discovery.schemas import digest
from dm_discovery import EVALUATOR_VERSION
ROOT=Path(__file__).resolve().parents[1];B=ROOT/'benchmarks/lz_non_gaussian_20261025'
def read(p):return json.loads(p.read_text())
def main():
 out=B/'delivery_v1';out.mkdir(exist_ok=False)
 check=read(B/'audit_v2/summary.json');bands=read(B/'audit_v2/bands.json');full=read(B/'full_nest_audit_v1/summary.json');nr=read(B/'high_NR_check_v1.json')
 fits={k:read(B/f'conditional_{k}_fit_v1/summary.json') for k in ('moments','latent')}
 if fits['moments']['event_hash']!=fits['latent']['event_hash']:raise ValueError('Changed observations')
 tests=ET.parse(B/'focused_tests_v2.xml').getroot();counts={k:sum(int(z.get(k,0)) for z in tests.iter('testsuite')) for k in ('tests','failures','errors','skipped')}
 validation=read(ROOT/'logs/validation_summary.json')
 if validation['source_hash']!=source_fingerprint(ROOT):raise ValueError('Changed production physics source')
 records=[]
 for name in ('old_moments','new_moments','latent'):
  rs=[z for z in bands if z['model']==name and z['reference_count']==3]
  records.append(dict(model=name,valid_points=len(rs),plot_passes=sum(z['plot_agreement'] for z in rs),
   max_ER_quantile_error=max(abs(z['error_'+k]) for z in rs if z['kind']=='ER' for k in ('q10','q90')),
   max_NR_quantile_error=max(abs(z['error_'+k]) for z in rs if z['kind']=='NR' for k in ('q10','q90'))))
 summary=dict(source_hash=source_fingerprint(ROOT),evaluator_version=EVALUATOR_VERSION,inference_tier='approximate_recast',
  event_hash=fits['moments']['event_hash'],dataset_archive_sha256=read(ROOT/'data/lz_release_network_20260922T212400Z/content_audit.json')['archive_sha256'],
  response_hash=check['response_hash'],production_response_changed=False,theory_changed=False,cluster_jobs_changed=False,
  official_reproduction=False,global_pvalue=None,focused_tests=counts,prior_full_validation=validation,
  upstream_detector_modes=dict(S1='Parametric',S2='Full',position_mm=[0,0,750],waveform_selection=False),
  independent_generated_quanta_events=3000000,statistical_calibration_toys=0,real_API_calls=0,
  calibration_comparisons=records,full_upstream_check=full['results'],fixed_fits=fits,
  fixed_model_energy_coverage=read(B/'fixed_energy_coverage_v1.json'),
  fit_response_diagnostics=read(B/'fit_response_diagnostics_v1.json'),
  component_replay=read(B/'component_replay_v1.json'),
  proxy_MC_cost=read(B/'tail_MC_cost_v1.json'),
  caveats=['Same-model MC validates implementation, not experiment.','Selected analysis templates remain approximate.',
   'Conditional gains/L/M fixed in both paired fits; no comparison to earlier fully-profiled rankings.',
   'NR model >330 keV extrapolated; anchor efficiency is input, not prediction.'])
 (out/'summary.json').write_text(json.dumps(summary,indent=2)+'\n')
 old,new=records[0],records[2];e=next(z for z in bands if z['model']=='latent' and z['kind']=='ER' and z['S1c']==540)
 em=next(z for z in bands if z['model']=='new_moments' and z['kind']=='ER' and z['S1c']==540)
 n=next(z for z in bands if z['model']=='latent' and z['kind']=='NR' and z['S1c']==540)
 rows=[]
 for key,title in [('fermion_endo','固定 O1，m=1000 GeV，delta=300 keV'),('historical_D14','冻结的历史 D14 卡片')]:
  a,b=(fits[v]['rows'][key] for v in ('moments','latent'))
  if a['status']=='scored' and b['status']=='scored':
   rows.append(f"| {title} | {a['q']:.6f} | {b['q']:.6f} | {a['selected_signal_count']:.6f} / {b['selected_signal_count']:.6f} |")
  else:rows.append(f"| {title} | {a['status']} | {b['status']} | 未评分不得作物理排除 |")
 text=f'''# LZ 非高斯响应校核与条件固定模型对照（2026-10-25）

已完成公开 EFT2024 非高斯重组响应、独立 NEST 实现检查、校准图对照，以及
同一组事件下的固定模型条件拟合。**没有完成官方极端 ER/EC 尾部或完整似然
复现；新分支保留为诊断，不自动替换 A/B/C/D 的当前生产响应。**
理论、核响应、halo、事件、测量辅助约束与集群任务未改。没有付费 API 调用。

## 修改了什么

- `benchmarks/lz_eft2024_non_gaussian.py`：保留逐能量偏斜重组涨落，在线性
  S1/S2 空间积分，并准确变换 log(S2) 的分箱边界；补入 DPE 复合二项方差。
  复用了既有 `lz_response_latent.py` 的已测试积分，换入未经修改的上游
  EFT2024 产额/涨落参数。不是从零编造另一条尾部。
  初级总量子/离子分配及部分探测涨落仍采用二阶矩高斯近似、平均离子数
  条件化；不是完整逐事件NEST仿真。极端尾部的剩余近似误差尚无实验界定。
- `benchmarks/nest_eft2024_latents.cpp`：独立调用上游 GetQuanta，并分别使用
  二项探测参考，以及 GetS1(Parametric)/GetS2(Full)。固定 upstream commit
  `541b6430dae6ea289cf110c99f174a9187f7fdee`；没有改 NEST 源码。
- `benchmarks/lz_non_gaussian_fixed_20261025.py`：一致重建普通 ER、EC、MSSI、
  NR 信号、中子及中微子模板；量子级 EC 电荷重新分配保持原有测量均值与
  高壳层条件比例0.9。它仍是假设的 EC 分布，不能把均值测量说成尾部测量。
- 新的本地四进程模板构建器保留每块核函数的哈希与结果；默认/显式增益
  参数使用相同缓存键，避免重复计算。旧结果、失败记录和生产缓存保留。

## 与官方接近到什么程度

依据 [LZ 原文 Fig.2](https://arxiv.org/html/2609.02823v1)，以 flat-in-energy
反冲谱、固定 S1c 比较均值与10/90%分位曲线。参考来自 PDF 矢量路径，
不是新发布的数值标定数据；读图坐标容差预设0.005 log10(S2)，均值和分位
的对照容差分别预设0.02/0.03。

| 响应 | 有完整参考的点 | 同时满足均值/分位容差 | ER分位最大绝对差（log10 S2） |
|---|---:|---:|---:|
'''+''.join(f"| {r['model']} | {r['valid_points']} | {r['plot_passes']} | {r['max_ER_quantile_error']:.6f} |\n" for r in records)+f'''
原计划的 S1c=600 点不在本次提取的完整曲线覆盖内，不能算通过或失败；
上表只统计100、200、300、400、500、540六个S1点的ER/NR共12点。

在异常事件附近 S1c=540：非高斯 ER 均值差 {e['error_mean']:.6f} log10(S2)，
NR 均值差 {n['error_mean']:.6f}。然而 ER 下分位仍差 {e['error_q10']:.6f}，
上分位差 {e['error_q90']:.6f}，未完全满足原标准。比旧 WS2024 明显改善，
但**相较刚接入的 EFT2024 moments，中心带宽几乎没有进一步改善**。

直接上游 NEST 的60万次光/电模拟也出现同方向差异。S1使用上游Parametric模式，
S2使用Full模式，没有实施波形级选择。它在固定中心位置运行，
并非分析的全位置/全时间/全部切选。探索性检查发现，图中虚线与模拟
15.865/84.135%分位更接近；在540处，NR虚线对应模拟约16.9%/85.5%，ER约
17.9%/85.3%。这提示应核实分位定义或完整配置，**不是证明论文图注错误，
也没有据此缩窄响应去迁就曲线**。原10/90%检查结果保持。

高能 NR 的269.9 keV裸ROI通过概率为0.5410；直接NEST在266.9–272.9 keV
窗口加raw-S2切选得到0.5385±0.0067（仅MC误差）。论文约0.5是全部分析选择后
效率，二者不是相同量。当前总效率仍沿用公开锚点输入，不能说已经独立复现。

## 极端尾部：纠正旧报告的判据

S1c=540、log10(S2c)=3.966964处，模型条件ER累积概率由 moments 的
{em['event_CDF']:.5g}变成非高斯分支的{e['event_CDF']:.5g}；对应的CDF等效z
从{em['event_CDF_equivalent_z']:.4f}到{e['event_CDF_equivalent_z']:.4f}。
同一非高斯模型按中位数与低侧10%分位宽度定义的距离则为
{e['lower_width_distance']:.4f}。这些量彼此不同。

因此旧 `ABCD_THREE_SPIN_REPORT_20261025.md` 中直接把CDF等效z与论文6.7σ
相减、以0.5σ差判定复现失败，不能作为官方复现的验收判据；本报告更正该
**解释**，旧产物不改。
不能把上述模型CDF、带内坐标距离或q解释为实验测得的泄漏概率/发现显著性。
极低尾部目前仅是公开模型外推；有限MC没有验证10^-9或10^-17实验概率。
例如70 keV ER落入S1c=500–600、log10(S2c)=3.85–4.15宽区域的代理概率约
2.72e-7；百万次MC只期待0.27个事件。没有因MC为零而裁零概率，也没有为
拿到显著性数字启动数亿次模拟。

## 固定模型条件拟合

两侧均固定 gain1_z=gain2_z=L_z=M_z=0，使用相同数据、分箱、效率锚点、
核响应、unitarity、源强/标记约束；profile其余背景与信号归一化。
质量、分裂、相对耦合与结构完全不搜索。仅整体振幅归一化随拟合变化。
因此下表不能与以前全部nuisance自由的排行榜直接混排。

| 冻结模型 | EFT2024 moments q | EFT2024非高斯 q | 拟合信号数：moments / 非高斯 |
|---|---:|---:|---:|
'''+ '\n'.join(rows)+f'''

空假设NLL：moments={fits['moments']['null_nll']:.6f}，
非高斯={fits['latent']['null_nll']:.6f}。q是各自响应下背景-only与信号+背景
的两倍最佳log-likelihood差；应同时看NLL和标定，不因q升高/降低就选择响应。
完整最优nuisance、逐bin贡献、profile重试/KKT和固定卡片见各fit目录。
每个模板使用同一响应构造；AC的独立经验模板未受光电量子响应改变。

**这是响应敏感性，不是改进了科学拟合。** 新分支的整体背景-only NLL反而
上升约63.82，其中science样本贡献63.41；其余控制样本变化很小。保存的
空假设参数重放逐值恢复原NLL（两侧差均为0），并核验各成分之和。
例如S1c=150–175、log10(S2c)=4.025–4.05的bin有7个观测，背景预期由
1.214降到0.308，差异几乎全部来自普通ER形状。不能靠增宽一个自由尾部
或追求更大的q解决这种失配；需验证对应选择后的ER分布及完整配置。

异常事件所在bin（S1c=500–550，log10(S2c)=3.95–3.975）背景-only预期
由2.339e-4增到2.016e-3；新分支中普通ER约1.755e-3、I125约1.331e-4、
中子约1.222e-4。这些是**当前条件模型profile后的每bin期望数**，不是官方
背景预测、独立测得的尾概率，或把flat-energy CDF乘总事件数得到的泄漏率。
当前普通ER每个S1条带的选后归一化可独立profile；没有测得未选中事件数。
因此D14在该bin的log-likelihood改善贡献由8.605降到4.347，结合其他bin
与辅助约束后得到上表总q。两种固定模型的信号数与归一化变化较小，q的
变化主要反映背景解释力变化；没有重新优化物理参数，不能据此宣称新最优理论。
更完整的分解见 `component_replay_v1.json` 和 `fit_response_diagnostics_v1.json`。

在冻结效率锚点下，D14的预期选后信号约56.6%来自250 keV以上；本轮两个
固定点的330 keV以上贡献均小于3e-12。因此高能已校准区间仍十分重要，
但这两个控制点没有明显利用330 keV以上的模型外推。该比例依赖当前
效率输入，不能当作官方测得的能量分布或外推误差界。

## 验证与可复现性

- 本轮focused tests：{counts['tests']}项，失败{counts['failures']}、错误{counts['errors']}。
  包括原有偏斜积分/DPE/独立自适应积分测试，以及EC守恒、r=1恒等、非法比值
  拒绝、CDF/能量网格、固定参数张量、串并行逐值一致及缓存身份测试。
- 独立上游GetQuanta+二项探测：8个能量点，每点30万次，二维直方图L1最大
  {max(z['histogram_L1'] for z in check['mc']):.6f}，预设上限0.05，全部通过。
  这验证声明的代理实现，不是独立实验标定。
- 关键尾区ER/NR积分加密、S1=540能量网格加密均通过；全部结果见audit_v2。
- 另60万次上游NEST光电模拟（模式如上）；图带统计的bootstrap只量化有限MC误差，
  不是暗物质检验的假阳性toys。科学显著性toys=0，真实API调用=0。
- 生产源码未改；运行前校验此前完整validate receipt与当前source hash一致，
  没有把此前1667项全套测试说成本轮重新运行。新诊断模块单独验证。
- `inference_tier=approximate_recast`，`global_pvalue=null`，
  `official_reproduction=false`；新分支不作为生产默认。

事件hash：`{summary['event_hash']}`。
数据包SHA256：`{summary['dataset_archive_sha256']}`。
生产source hash：`{summary['source_hash']}`。
新响应hash：`{summary['response_hash']}`。
每次拟合还有单独模板/辅助约束/响应哈希；旧缓存未借给新响应。

## 具体还缺什么

1. 用于画Fig.2的数值均值/分位或CDF，以及6.7σ/1.5σ的具体定义。
   还需确认GetQuanta的ER skewness覆盖值、flat-energy端点和取样位置。
   本次使用公开默认SkewnessER=-999；不能断言这等于合作组全部设置。
2. 对应本次切选的 K(S1c,S2c|E,position,time) 或已积分的选后响应，
   以及效率/变化模板及协方差。公开NEST已有部分位置函数；缺的是精确
   分析配置与选择后的联合分布，不是笼统声称所有位置响应都没公开。
3. EC特别是KK/I125、AC与MSSI的选后二维形状及转移不确定性。
   均值产额和总事件计数无法独立约束极低S2尾部。
4. 最小可行官方基准交付：一个O1固定模型的选后信号与分背景二维PDF、
   分样本归一化和nuisance变化。可先验证一个点，无须等待全部底层软件。

上述缺项针对已核验的本地v1发布包及公开模型；未把一次网络请求失败
当作“合作组全网绝对未发布”的证据。无需扩理论或增大agent预算来弥补这些缺口。

## 文件与命令

- 图：`benchmarks/lz_non_gaussian_20261025/figures_v1/response_comparison.png`。
- 响应、数值/MC检查：`response_v1/`、`audit_v2/`、`full_nest_audit_v1/`。
- 一致模板：`conditional_moments_templates_v1/`、`conditional_latent_templates_v3/`。
- 条件拟合：`conditional_moments_fit_v1/`、`conditional_latent_fit_v1/`。

快速复核（不发API、不跑搜索）：
```sh
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
.venv/bin/python -m pytest -q benchmarks/test_lz_non_gaussian_20261025.py tests/test_lz_response_latent.py
```

保留的操作故障：audit_v1遇numpy.bool_序列化错误，修正后audit_v2重跑；
latent单进程构建v1为改用并行主动停止；并行v2发现默认关键字导致缓存重复
计算后停止，v3修正并重跑。都不是物理排除，也未改数值容差或数据。
'''
 target=ROOT/'docs/LZ_NON_GAUSSIAN_RESPONSE_REPORT_20261025.md'
 if target.exists():raise ValueError('Preserve existing report')
 target.write_text(text)
 print(json.dumps(dict(status='reported',focused_tests=counts,calibration_comparisons=records,paired_q={k:{j:r['q'] for j,r in f['rows'].items()} for k,f in fits.items()}),indent=2))
if __name__=='__main__':main()
