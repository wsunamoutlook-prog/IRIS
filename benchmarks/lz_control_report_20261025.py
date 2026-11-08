"""Generate the audit report from completed artifacts, never from planned runs."""
from pathlib import Path
import json,hashlib,xml.etree.ElementTree as ET
from dm_discovery.search import source_fingerprint
ROOT=Path(__file__).resolve().parents[1];B=ROOT/'benchmarks/lz_calibration_control_20261025'
def main():
    d=json.loads((B/'delivery_v1/summary.json').read_text())
    mc=json.loads((B/'configuration_comparison_v1/summary.json').read_text())
    tests=ET.parse(B/'focused_tests_v5.xml').getroot()
    suites=list(tests) if tests.tag=='testsuites' else [tests]
    t={k:sum(int(s.attrib.get(k,0)) for s in suites) for k in ('tests','failures','errors','skipped')}
    if t['failures'] or t['errors'] or t['skipped']:raise ValueError('Incomplete focused validation')
    names=dict(moments='EFT2024 moments，固定增益',latent='非高斯，LUX默认偏斜',moments_profiled='EFT2024 moments，profile增益/EC',exec_beta='非高斯，execNEST ER偏斜=0')
    table='| 响应 | 普通区域+controls NLL | 7-event bin预测 | g1/g2 pull |\n|---|---:|---:|---|\n'
    for r in d['results']:
        if r['scope']!='low_s1_science_plus_controls':continue
        p=r['gain_EC_pulls'];table+=f'| {names[r["branch"]]} | {r["nll"]:.6f} | {r["bin443_expected"]:.6f} | {p["gain1_z"]:.3f} / {p["gain2_z"]:.3f} |\n'
    bands='| 上游模拟设置 | ER通过点/6 | NR通过点/6 | ER最大分位误差 log10(S2c) |\n|---|---:|---:|---:|\n'
    for n,r in mc['results'].items():bands+=f'| {n} | {r["ER"]["passed"]} | {r["NR"]["passed"]} | {r["ER"]["max_quantile_error"]:.6f} |\n'
    q=json.loads((B/'exec_beta_templates_v2/quadrature_checks.json').read_text())
    text=f'''# LZ 校准与控制样本诊断（2026-10-25）

完成了配置定位、独立上游抽样、控制/普通区域拟合和逐分箱重放。
**尚未完成官方选后 ER/EC 极端尾部或完整 likelihood 复现。**
没有新 DM 搜索或排名，没有 API 调用；理论、事件、背景组分/辅助数据和
生产 evaluator 未改。比较中的响应配置各自保存，不自动晋升为生产默认。

## 1. 找到的具体配置差异

固定 NEST commit `541b6430dae6ea289cf110c99f174a9187f7fdee` 中，
`src/execNEST.cpp` 的 GetQuanta 调用显式传 ER skewness `0.`；
之前的库调用传 `-999.`，会使用 NEST.cpp 内的 LUX ER skewness 模型。
EFT2024 detector card 并未替调用方决定这个独立参数。
这与 sigma_p(logNq) 的能量依赖形状参数是两个概念。
**不能据此断定合作组生成 Fig.2 时实际使用了0，也不能把二者混为同一设置。**

新生成100万次上游模拟：中心位置/ER skew=0共40万；默认ER skew+均匀圆柱
取样40万；ER skew=0+Full S1共20万。每组ER/NR各半。S2均为Full。
复用上轮60万中心/default模拟作参照，不计入新模拟数。未修改上游源码。
体积测试的实际半径600 mm、z=200–1300 mm；它是敏感性检查，并非重建了
LZ官方校准/FV分布。最初protocol文字中的r平方单位笔误已在comparison
summary显式更正，原manifest保留。

固定S1=100、200、300、400、500、540；均值/10-90分位容差仍为0.02/0.03。
参考为已核验PDF矢量曲线，不是独立校准事件。

{bands}
这些是逐点数值/绘图容差检查，不是统计GoF、选后效率验证或尾部证书。
改偏斜、位置取样或S1模式均未解决全部ER带宽差异。NR中心带检查较一致，
但未独立验证完整选择后响应。没有把虚线改叫16/84分位来强行通过。
每点MC误差、两种S1窗口宽度、曲线误差及CDF位置均在configuration_comparison_v1。

## 2. 普通ER失配不是只靠异常点才看得到

问题bin443为S1c=150–175、log10(S2c)=4.025–4.05，观测7个。
上游MC在该S1条带及ROI内的条件分箱频率：默认LUX设置0/456；
execNEST设置15/398；Full S1设置10/201。默认0次的95%双侧
Clopper–Pearson上端为0.00806，绝不是物理概率为零。
两组skew=0的频率分别约0.0377和0.0498；误差见configuration_bins_v2。
这独立指出ER偏斜设定会显著影响该普通残差，不能只责怪积分代码。
这些MC未实施完整science选择，不能直接作为官方背景模板。

新增skew=0积分代理对bin443的条件概率为0.03436，与独立上游MC的
15/398相容。但在同条带靠ROI上边界的bin447，代理为0.45284，
完整NEST为214/398=0.53769，MC的95%区间为[0.48732,0.58749]。
这是仍存在的完整探测响应差异；不能声称整个选后分布已独立通过。
完整NEST采用card的g1=0.1104、g2约34.5263及Full S2；代理采用分析名义
g1=0.110、g2=34.5及所声明的探测涨落近似，尚未把差异唯一分解到某一项。
进一步只把代理增益改为上述public-card值，bin447概率为0.45188，
仍未接近0.53769；这组小幅名义增益差异不能解释该分箱的差距。
十个有MC统计的已选残差bin有九个落在各自MC区间内，仅作诊断，不是
预注册的多重检验通过率。异常bin在这批MC没有足够统计，返回null而非证书。

因此一致重建了固定skew=0的ER、EC和既有MSSI代理模板，保留相同EC均值
转移/高壳层假设、AC经验模板、NR与NR派生模板。没有拟合新宽度、尾部混合
比例或ER偏斜参数。单独manifest/hash记录该分支。
普通ER仍是假定的flat-energy混合和每S1条带独立归一化；EC/MSSI仍有原代理
假设。这个对照能够定位原因，不能单凭拟合变好决定哪一种响应是真实的。

## 3. 不用高S1 science事件调整响应的联合拟合

新增不可重叠、带哈希的掩码：

- controls_only：只含prompt、delayed、AC_UDT、MSSI_disjoint。
- low_s1_science_plus_controls：再加入S1c<300的science。
- 所有S1c>=300 science留出，包括异常事件；不参与以上任何优化。

已有数据曾被看过，这是回溯诊断，不称为盲分析。信号强度固定0，
不搜索质量、分裂、F或自旋。四种响应各两种掩码，共{d['background_profiles']}个背景profile。
所有已有增益/EC/源强/标记及总ER约束只使用一次，既不重复加入science
计数，也不把官方模型曲线或postfit总数作为新辅助观测。

{table}
NLL仅能在同一掩码、样本和常数约定下比较；不能把controls-only的值与
第二种掩码直接相减。上表全部优化收敛，最大KKT残差
{max(r['kkt'] for r in d['results']):.3g}，标准5e-5；逐值重放最大NLL差
{max(abs(r['replay_error']) for r in d['results']):.3g}。
表中增益pull以既有测量误差为单位；固定分支的0不代表误差消失。

**这里只对moment分支profile了增益与低壳层EC响应变化；两个latent分支
仍条件于名义增益/EC均值。** 现有公开信息不足以让本轮完成真实校准事件
的尾部形状联合拟合。不能写成已从校准数据测出了非高斯尾部。

## 4. 控制样本能约束什么，不能约束什么

输入为1710 science、66 prompt、55 delayed；另外既有AC UDT控制计数3、
MSSI不重叠控制计数25。掩码留出5个高S1 science事件。
具体每样本观测/期望、全部逐bin Poisson项和分背景贡献已导出，
没有仅展示异常点。

异常所在500–550条带的delayed计数为0，ER delayed/science转移为
0.0294451。仅这个控制计数、在固定转移率及其他背景非负的条件下，
单侧95%保守上界为 -log(0.05)/0.0294451=101.74 个science ER事件。
它不是带系统误差的完整上限，也不是异常bin内事件数。

模型确实还有1674、标准差约161.21的**预拟合总ER**辅助约束；本轮保留，
它由已发布各成分预拟合计数相加、误差按独立假设平方相加构造，
不是合作组另外发布的一个独立总量测量；成分间缺失的协方差仍是限制。
没有把它遗漏或重算成另一份事件数据。它约束17个ER条带之和，不能确定
高S1条带分布或S2极端尾形。ER_transfer_slices给出了改变高S1 ER计数时的
完整条件NLL变化，含这个总量项；它不是profile置信区间。

因此，控制区的最佳拟合高S1 ER计数接近0，只是弱约束下的边界解。
不能把对应留出区点预测称为已被实验确定的极低背景。
普通ER拟合改善也不能替代极端尾部校准。

## 5. 验证、身份和边界

- 本轮最终focused tests：{t['tests']}通过，0失败，0跳过；涵盖掩码不泄漏、
  修改留出数据不改变目标/梯度、Poisson+aux重建、有限差分梯度、弱控制信息、
  声明的skew变更、原有潜变量积分/守恒/概率/并行缓存检查。
- 新skew=0模板在1–200 keV的11个预定检查能量加密验证。最大相对L1为
  {max(x['relative_L1'] for x in q):.6g}；概率>1e-12的bin最大相对差
  {max(x['per_bin_relative'] for x in q):.6g}；各自标准0.0002与0.002。
  没有活跃bin的高能点不被当成逐bin尾部验证，L1检查仍保留。
- 生产source hash `{source_fingerprint(ROOT)}`，与此前validate receipt相符。
  此前1667全套测试没有在本轮重跑，不能计入本轮测试数。
- 事件hash `{d['event_hash']}`；本轮没有改变事件、背景辅助输入、
  核响应、unitarity、agent政策或任何集群作业。
- 所有科学拟合仍为approximate_recast，official_reproduction=false，
  global_pvalue=null。没有新的DM q值、理论排名或发现显著性结论。

保留失败记录：configuration_bins_v1在空MC条带出现除零，v2改为返回
无统计估计并保留上界语义；exec_beta_templates_v1粗积分在80 keV未达标，
v2加密通过且未放宽容差；一次新增测试漏计总ER辅助项，修正测试为分开核对
Poisson信息和辅助项，实际likelihood未改变。未把上述失败当物理排除。

## 6. 下一步与交付

下一项应取得一个可复现官方ER校准生成配置/数值曲线或校准直方图，
以及同切选分背景PDF及变化模板。尤其确认独立的SkewnessER设置、
分位算法、位置/选择条件和相关误差。完整清单见
`docs/LZ_CALIBRATION_CONTROL_INPUT_GAPS_20261025.md`。
公开NEST已经有部分位置函数；缺的是完整分析配置和选后联合分布，
不是笼统地说什么响应都没公开。

当前可以研究响应敏感性、检验实现、找出约束薄弱的条带；不能依据两种
未完全校准的响应之一宣布DM更可信或精确计算异常显著性。

可复核命令（不调用API、不启动搜索）：

```sh
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
.venv/bin/python -m pytest -q benchmarks/test_lz_calibration_control_20261025.py benchmarks/test_lz_non_gaussian_20261025.py tests/test_lz_response_latent.py
```

产物：`benchmarks/lz_calibration_control_20261025/`；
`delivery_v1/bin_components.csv`为完整逐bin贡献，
`delivery_v1/summary.json`为拟合/身份汇总，
`delivery_v1/auxiliary_audit.json`为约束及来源，
`figures_v1/calibration_control.png`为对照图。

参考：[LZ正文/Fig.2/补充材料](https://arxiv.org/html/2609.02823v1)，
[固定版本NEST调用](https://github.com/NESTCollaboration/nest/blob/541b6430dae6ea289cf110c99f174a9187f7fdee/src/execNEST.cpp#L1065)。
'''
    path=ROOT/'docs/LZ_CALIBRATION_CONTROL_REPORT_20261025.md'
    if path.exists():raise FileExistsError(path)
    path.write_text(text)
    files=[p for p in B.rglob('*') if p.is_file() and p.name!='deliverable_manifest.json']
    files += [path,ROOT/'docs/LZ_CALIBRATION_CONTROL_GOALS_20261025.md',ROOT/'docs/LZ_CALIBRATION_CONTROL_INPUT_GAPS_20261025.md']
    files += [ROOT/'benchmarks'/n for n in ('lz_calibration_control_20261025.py','lz_configuration_mc_20261025.py','nest_configuration_audit_20261025.cpp','lz_configuration_compare_20261025.py','lz_configuration_bins_20261025.py','lz_exec_beta_response_20261025.py','lz_control_delivery_20261025.py','lz_control_plot_20261025.py','lz_control_report_20261025.py','test_lz_calibration_control_20261025.py')]
    (B/'deliverable_manifest.json').write_text(json.dumps({str(p.relative_to(ROOT)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files},indent=2)+'\n')
    print(path)
if __name__=='__main__':main()
