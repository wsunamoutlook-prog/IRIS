"""Assemble an evidence report from completed runs, without editing results."""
from pathlib import Path
import argparse
import hashlib
import json
import shutil

ROOT=Path(__file__).resolve().parents[1]

def read(path):
    return json.loads(path.read_text())

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--study',default='benchmarks/lz_2d_final_20261010')
    p.add_argument('--followup',default='benchmarks/lz_2d_followup_logstable_20261010')
    p.add_argument('--output',default='benchmarks/lz_2d_delivery_20261010')
    a=p.parse_args();study=ROOT/a.study;follow=ROOT/a.followup
    s=read(study/'summary.json');f=read(follow/'summary.json')
    v=read(ROOT/'logs/validation_summary.json')
    if not (s['source_hash']==f['source_hash']==v['source_hash'] and v['status']=='passed'):
        raise ValueError('Current validation and completed run sources must agree')
    out=ROOT/a.output;out.mkdir(exist_ok=False,parents=True)
    shutil.copy2(__file__,out/Path(__file__).name)
    for name in ['validation_summary.json','validation_report.md','pytest.log','pytest.xml']:
        shutil.copy2(ROOT/'logs'/name,out/name)
    for name in ['two_dimensional_fit.png','background_sensitivity.png']:
        shutil.copy2(study/name,out/name)
    inputs=[study/'summary.json',follow/'summary.json',study/'official_fixed_reference.json',
            study/'heldout_comparisons.json',study/'response_checks.json',study/'numerical_checks.json',
            study/'predeclared_protocol.json',follow/'followup_protocol.json']
    provenance={str(q.relative_to(ROOT)):hashlib.sha256(q.read_bytes()).hexdigest() for q in inputs}
    cases=[]
    for directory in [study,follow]:
        for q in sorted(directory.glob('*/summary.json')):
            r=read(q)
            if r.get('status')=='fit_completed':cases.append((q,r))
    attempts=[q for directory in [study,follow] for q in directory.glob('*/fit_*.json')]
    fits=[read(q) for q in attempts]
    counts=dict(fixed_interaction_structures=1,fixed_mass_values=1,fixed_splittings_keV=[200,300,350],
        background_scenarios=9,completed_case_evaluations=len(cases),profile_fit_attempts=len(fits),
        optimizer_objective_evaluations=sum(r['optimizer_evaluations'] for r in fits),
        rejected_fit_attempts=sum(not r['converged'] for r in fits),
        response_quanta_mc_calls=f['independent_mc_repeat']['quanta_draws_total'],
        statistical_calibration_toys=0,llm_calls=0,
        count_scope='Final study and log-stable followup only; development attempts are preserved separately.')
    n=s['nominal'];ref=read(study/'official_fixed_reference.json')['row']['values']
    rows=s['background_sensitivity'];held=read(study/'heldout_comparisons.json')
    table=['scenario | fitted science signal | q0 | best NLL - nominal | upper coupling proxy']
    for r in rows:
        table.append(f"{r['scenario']} | {r['selected_science_signal']:.6f} | {r['q0']:.6f} | "
                     f"{r['best_nll']-n['best_nll']:.6f} | {r['conditional_c1s_vH2_interval'][1]:.8g}")
    comparison=['delta [keV] | our conditional interval | official interval | upper relative error']
    for r,reference in [(n,ref)]+[(h,h['official_reference']['row']['values']) for h in held]:
        low,high=r['conditional_c1s_vH2_interval']
        comparison.append(f"{r['delta_keV']:.0f} | [{low:.8g}, {high:.8g}] | "
                          f"[{reference['Lower Limit']}, {reference['Upper Limit']}] | "
                          f"{abs(high/reference['Upper Limit']-1):.3%}")
    numerical=read(study/'numerical_checks.json')
    response=read(study/'response_checks.json')
    anchors=[]
    for r in f['efficiency_anchor_cases']:
        if r.get('status')=='fit_completed':
            anchors.append(f"upper turnoff width {r['high_efficiency_width']:.0f} keV: "
                f"q0={r['q0']:.6f}, upper coupling proxy={r['conditional_c1s_vH2_interval'][1]:.8g}")
        else:anchors.append(str(r))
    text=f'''LZ TWO-DIMENSIONAL APPROXIMATE LIKELIHOOD — 2026-10-10

结论
二维近似似然已实现、接入现有共享 nuisance 引擎并在真实三样本上运行。
官方固定模型的复现检查已经执行，但没有通过；不能写成“官方模型已复现”。
理论端未扩展。推断级别 approximate_recast；local_pvalue=global_pvalue=null。
软件测试 {v['passed']} passed, {v['failed']} failed, {v['skipped']} skipped。
软件测试通过不等于探测器、背景或官方统计分析通过验证。

一、这次实际使用了什么
输入是 HEPData 182472 v1 的 science=1710、prompt=66、delayed=55 个事件的
(S1c, log10(S2c)) 坐标。未用“248 keV +/- error”替代二维事件，也未把论文的
局部显著性或已发表限制当成独立数据。
固定模型是 O1 isoscalar, m_chi=1000 GeV, delta=300 keV；预选的邻近检查点
是 delta=200/350 keV。这些都是同一相互作用结构，不是三个新理论。
曝光 220 day x 4710 kg。自然氙九同位素、现有 Helm O1 和静态 SHM；
rho=0.3 GeV/cm^3, v0=220, vesc=544, vlab=232 km/s。
参考归一化用 h=c1s*v_H^2=0.1、v_H=246 GeV（论文写246.2 GeV，差异已声明），
cp=cn=h/v_H^2，sigma_N=mu_N^2 cp^2/pi；信号计数随 h^2 缩放。
这未复现合作组 DMFormFactor-v6 核响应及按曝光加权的 halo。

二、明确的 likelihood 定义
L(mu,beta,eta)= product_(sample s, 2D bin b) Pois(n_sb | nu_sb)
                x Gaussian(auxiliary observations | eta, covariance).
nu_sb = mu*r_s*T_signal,b + sum_j beta_j*r_ER,s*T_ER,jb
        + sum_k eta_k*B_ks*T_kb + n_neutron*f_s(lambda_PN,lambda_DN)*T_neutron,b.
mu 是已选 science 信号计数；各 T 在已选 ROI 上归一化。
signal transfer r=(1, 0.0001/0.9713, 0.0286/0.9713)。
science ER 有17个粗 S1 区间的自由计数；delayed ER 与之共享 accidental-veto
比率；prompt ER 有独立17个自由计数。ER条件二维形状固定为 flat-energy
NEST proxy，ER谱的自由计数在同一次联合 likelihood 中估计，不重复当 calibration。
AC、MSSI、atmospheric NR、solar NR 各有一个共享总量 nuisance，使用论文 PREFIT
总量及误差的 Gaussian auxiliary，一次计入；不同背景相关系数设零是额外假设。
neutron 总量自由，三个互斥样本的比例为(1-PN-DN, PN, DN)，PN/DN各有一次辅助约束。
初始值不从事件训练。主分析共42参数、2856观测 bins；加密观察 bins 时维持
相同17个ER粗分区，因此没有同时偷偷增加背景自由度。
未施加被合并ER分量的各自谱形及总量先验。这比合作组背景模型更灵活，
尤其允许高S1区域出现孤立ER nuisance，不能称为同一个完整LZ likelihood。

三、响应与背景近似
实际编译并调用 pinned NEST v2.4.5beta 的 GetQuanta，记录光子/电子的一阶、
二阶矩及协方差。论文均值参数及ER recombination参数沿用既有核验输入；
NR fluctuation widths是WS2024 proxy，未由2026标定验证。
矩经过光子探测和单电子响应近似后，构建(S1,logS2)相关Gaussian。
g1=.110,g2=34.5；有效电子生存率.70、单电子相对宽度.35等均是明示近似。
没有完整位置映射、raw S2 selection、trigger以及EC-specific响应。
仅一、二阶矩不能验证罕见的非Gaussian尾部，这正是背景敏感性的重要来源。
NR网格1--700 keV；330 keV以上是明示的NEST模型外推，各case单独记录入选占比。
ER网格1--200 keV；Gaussian积分保留ROI损失，不把每个真能量行自动归一成1。
另提供published_anchors模式：先取ROI条件形状，再乘独立效率曲线。
5.4/269.9 keV处50%和96%平台来自论文文字，是输入，不是独立验证。
上端roll-off宽度5/10/20 keV是情景假设，不是公开测量。
AC、MSSI、neutron及solar谱形都是声明的surrogates。
atmospheric谱采用coherent CEvNS及Helm，入射通量5--1000 MeV的幂律族；
已对通量积分作独立数值检验，但未复现官方大气中微子通量计算。

四、官方固定模型比较——失败项明确保留
比较量h=c1s*v_H^2。HEPData表头未明确幂次；通过独立检查Figure6上画出的h^2
在delta=0/300/350的值与表中数值平方对应，采用表格为未平方h的解释。
仍建议向发布方确认该表头。没有用已发表上限反调响应或信号归一化。
我们的区间只是Delta NLL=2.705543454/2的Wilks 90%阈值代理，没有toy校准；
不是官方两侧区间的统计构造，因此以下是诊断性比较。

{chr(10).join(comparison)}

主点上限接近不构成复现：非零下限未复现，delta350严重偏离。
上限相对容差30%在主运行前保存；delta350未通过。不得从这些代理区间作精确排除。
delta350还接近所选halo的运动学端点，不能把该点差异全部归因于背景。

五、背景假设对同一固定信号的影响
q0=2*(NLL_background_only - NLL_best)。不把sqrt(q0)写成显著性。
各行是独立条件模型，既不是九个独立实验，也不是一个经过校准的nuisance prior。

{chr(10).join(table)}

1%三倍宽ER尾部可以消除本固定信号的拟合改善，但其整体NLL也增加。
ER宽度+/-20%的模型对大批普通事件拟合更差，不能只报告其q0较小而忽略代价。
MSSI x10仅是压力测试，不能称为发布误差范围内的变化。
情景范围不是置信区间，也不是“背景已解释事件”的概率结论。
没有对情景挑选校准p值，更没有把合作组或历史搜索的global p借给本分析。

六、独立检查、数值检查和剩余偏差
response checks (actual, reference, absolute tolerance):
{json.dumps(response,ensure_ascii=False,indent=2)}

数值积分/分箱检查：
{json.dumps(numerical,ensure_ascii=False,indent=2)}

第二次重点加密的q0={f['focused_binning']['q0']:.8g}，
与第一次加密差={f['focused_binning']['q0_difference_from_first_refinement']:.8g}，
第二次检查是否小于0.5：{f['focused_binning']['passed_second_refinement']}。
一次细化通过宽松工程阈值不证明已达到连续极限；不忽略初次细化失败。
两独立NEST随机种子所得信号模板L1差={f['independent_mc_repeat']['signal_L1_difference']:.8g}，
总计数相对差={f['independent_mc_repeat']['count_relative_difference']:.8g}。
它只检验quanta抽样稳定性，不是探测器标定或背景尾部验证。

使用文字效率锚点的补充模型：
{chr(10).join(anchors)}
这些锚点模型不会把输入锚点重新记为测试通过。
原始ROI-only模型在269.9 keV的效率检查失败；锚点模型补上总效率信息，
但不能自动补齐条件二维形状、EC响应、背景PDF或高q核响应。
极小尾部现改为log-CDF/log-sum-exp积分，不取绝对值、不随意裁负数或补PDF底。
旧width20数值失败被保留，不能解释成物理排除。
新增16项测试覆盖独立Gaussian积分、极端尾部、CEvNS独立积分、计数守恒、
共享nuisance与事件非重复使用、固定ER分区、响应hash和外推拒绝。

七、工作量和可追溯性
{json.dumps(counts,ensure_ascii=False,indent=2)}
响应quanta随机抽样不是显著性校准toy；优化器objective调用不是独立物理模型。
初期未通过KKT、输出序列化失败、后续width20下溢的历史目录均保留。
最终followup的拟合全部完成后，曾因主运行的分箱汇总尚未生成而中断总表组装。
主运行完成该步骤后，使用--summarize-existing验证原始快照并补齐汇总；
没有重拟合或修改已保存的拟合值，过程保存在AGGREGATION_INTERRUPTION.txt。
当前source hash: {s['source_hash']}
evaluator: {s['evaluator_version']}; likelihood: {s['likelihood_version']}
release hash: {s['release_hash']}
response moments hash: {s['response_hash']}
每个case保存likelihood_spec.json、templates.npz、fit_*.json、profile.json(若计算)、
fit_predictions.npz、summary.json；主目录保留预设protocol和源代码快照。
当前结果: {a.study}
补充结果: {a.followup}

八、当前可用与不可用
可用：对同一个固定O1模型，在同一真实三样本上开展明确条件下的二维重拟合；
比较背景/响应假设、查看逐bin预期、诊断哪项输入阻碍官方复现。
不可用：宣称复现官方二维事件似然、发现新物理、给出校准local/global p、
精确限制新的任意振幅或宣称已消除背景解释。不能把本轮上限碰巧接近当成功。
最高优先级：取得/验证低ER尾部与高能NR条件响应、EC组分和rare-background PDF，
并采用与官方一致的核响应/halo及统计构造。可先用该接口替换相应模板，
无需扩展理论grammar；完整LZ输入仍缺失的地方在spec.assumptions中明确记录。

九、执行命令（新输出目录不可已有）
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python benchmarks/lz_2d_fixed_model.py --output benchmarks/lz_2d_next
.venv/bin/python benchmarks/lz_2d_followup.py --output benchmarks/lz_2d_followup_next --baseline benchmarks/lz_2d_next
.venv/bin/python benchmarks/lz_2d_report.py --study benchmarks/lz_2d_next --followup benchmarks/lz_2d_followup_next --output benchmarks/lz_2d_delivery_next
按顺序执行：followup读取主运行的第一次分箱细化结果。
只重跑主点可加 --nominal-only，但这不足以重新验证整个研究。

十、主要来源
LZ原文及补充材料：https://arxiv.org/html/2609.02823v1
本地PDF data/lz_2d_sources_20261010/paper_v1.pdf，
SHA256 54ae96529a3765ea5e285e9fc225b5517d594aebc4d6e272125a2d6254609dbd。
Figure6用于耦合表幂次交叉检查；Tables1/S1/S2只用prefit列；S3/S4/S5为NEST参数。
公开事件/固定模型表：https://www.hepdata.net/record/ins3199115?version=1
O01s table DOI：https://doi.org/10.17182/hepdata.182472.v1/t44
使用本地hash固定的v1发布包；在线抓取受限不被解释成“合作组未发布任何数据”。
CEvNS物理参考：https://arxiv.org/abs/1307.5458；本轮通量谱是明示近似。
未给合作组或任何其他人发送消息；LLM付费调用为0；proposal/bib未修改。
'''
    report=out/'LZ_2D_APPROX_REPORT_20261010.txt';report.write_text(text)
    delivery=dict(status='implemented_but_official_reproduction_failed',inference_tier='approximate_recast',
        source_hash=s['source_hash'],evaluator_version=s['evaluator_version'],validation=v,
        counts=counts,inputs_sha256=provenance,official_reproduction=False,
        local_pvalue=None,global_pvalue=None,report=str(report.relative_to(ROOT)))
    (out/'summary.json').write_text(json.dumps(delivery,indent=2,allow_nan=False))
    top=ROOT/'LZ_2D_APPROX_REPORT_20261010.txt'
    if top.exists():raise FileExistsError('Preserve previous top-level report; delivery copy already written')
    shutil.copy2(report,top)
    print(json.dumps(dict(report=str(top),counts=counts),ensure_ascii=False))

if __name__=='__main__':main()
