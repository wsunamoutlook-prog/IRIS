"""Read-only analysis of immutable response fits; writes a new report directory."""
from pathlib import Path
import argparse,json,hashlib,shutil
import numpy as np
from scipy.special import ndtr
from lz_2d_fixed_model import ROOT,write
from dm_discovery.lz_2d_approx import MomentResponse
from dm_discovery.lz_response_latent import LatentResponse
from dm_discovery.search import source_fingerprint


def plot(out,run,s):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    er=LatentResponse(ROOT/'benchmarks/lz_latent_response_v1_20261010')
    old=MomentResponse(ROOT/'benchmarks/lz_2d_response_v1_20261010')
    yy=np.linspace(3.85,5.15,55)
    energies=np.arange(1.,200.01,.5);m,c=old.distribution('ER',energies);dx=540.07916-m[:,0]
    w=np.exp(-dx*dx/(2*c[:,0,0]))/np.sqrt(c[:,0,0]);w[[0,-1]]*=.5
    cy=m[:,1]+c[:,1,0]/c[:,0,0]*dx;sy=np.sqrt(c[:,1,1]-c[:,1,0]**2/c[:,0,0])
    legacy=[np.dot(w,ndtr((v-cy)/sy))/w.sum() for v in yy]
    latent=[er.band_cdf('ER',540.07916,v,step=.5) for v in yy]
    fig,ax=plt.subplots(1,2,figsize=(11.5,4.2),layout='constrained')
    ax[0].semilogy(yy,legacy,label='Legacy moment Gaussian',lw=2,color='#61707d')
    ax[0].semilogy(yy,latent,label='Latent recombination proxy',lw=2,color='#087c91')
    ax[0].axvline(3.966964,color='#b85330',ls=':',label='Candidate coordinate')
    ax[0].set(xlabel='log10(S2c / phd)',ylabel='Conditional ER CDF at S1c = 540.08 phd',ylim=(1e-12,1),
              title='Numerical ER tail changes substantially')
    ax[0].legend(fontsize=8,loc='lower right');ax[0].grid(alpha=.2)
    d=np.load(run/'efficiency_diagnostic.npz');en=d['energy']
    ax[1].plot(en,d['legacy_roi']*.96,color='#61707d',label='Legacy ROI x 0.96',lw=2)
    ax[1].plot(en,d['latent_roi']*.96,color='#087c91',label='Latent ROI x 0.96',lw=2)
    ax[1].plot(en,d['anchor_input'],color='#b85330',ls='--',label='Published-anchor input',lw=2)
    ax[1].plot(269.9,.5,'o',color='#b85330');ax[1].axvline(269.9,color='#b85330',ls=':',alpha=.5)
    ax[1].set(xlabel='True NR energy [keV]',ylabel='Probability / surrogate acceptance',xlim=(180,330),ylim=(0,1.03),
              title='High-energy acceptance remains unresolved')
    ax[1].legend(fontsize=8,loc='lower left');ax[1].grid(alpha=.2)
    fig.suptitle('LZ response audit — approximate recast, not experimental calibration',fontsize=12)
    fig.savefig(out/'response_diagnostics.png',dpi=190);plt.close(fig)
    cases=[c for c in s['cases'] if c['status']=='fit_completed']
    fig,ax=plt.subplots(1,2,figsize=(11.5,4.5),layout='constrained')
    labels=[c['case'].replace('_',' ') for c in cases]
    ax[0].barh(labels,[c['q0'] for c in cases],color='#087c91');ax[0].invert_yaxis()
    ax[0].set(xlabel='q0 (uncalibrated profile statistic)',title='Fixed-model signal preference')
    ax[1].barh(labels,[c['best_nll']-cases[0]['best_nll'] for c in cases],color='#b85330');ax[1].invert_yaxis()
    ax[1].set(xlabel='Best NLL minus baseline best NLL',title='Different response models are not equally plausible')
    ax[1].set_yticklabels([])
    fig.suptitle('Same released events, nuisance model and binning; efficiency anchors used as inputs',fontsize=11)
    fig.savefig(out/'paired_fits.png',dpi=190);plt.close(fig)


def main():
    p=argparse.ArgumentParser();p.add_argument('--run',required=True);p.add_argument('--output',required=True);a=p.parse_args()
    run=ROOT/a.run;out=ROOT/a.output;out.mkdir(exist_ok=False,parents=True)
    s=json.loads((run/'summary.json').read_text());tail=json.loads((ROOT/'benchmarks/lz_tail_mc_20261010/summary.json').read_text())
    extra=json.loads((ROOT/'benchmarks/lz_response_extra_checks_v2_20261010/summary.json').read_text())
    recovery_dir=ROOT/'benchmarks/lz_response_fit_recovery_20261010'
    recovery=json.loads((recovery_dir/'summary.json').read_text())
    original_failures=[c for c in s['cases'] if c['status']!='fit_completed']
    recovered=recovery['result']|dict(case='latent_ER_only')
    s['cases']=[recovered if c['case']=='latent_ER_only' else c for c in s['cases']]
    profile_files=list(run.glob('*/fit_*.json'))+list(recovery_dir.glob('*/fit_*.json'))
    profile_records=[json.loads(p.read_text()) for p in profile_files]
    s['profile_fits']=len(profile_records)
    s['optimizer_evaluations']=sum(f['optimizer_evaluations'] for f in profile_records)
    s['case_failures']=sum(c['status']!='fit_completed' for c in s['cases'])
    write(out/'effective_summary.json',s|dict(original_failed_cases=original_failures,recovery=recovery,
        rejected_profile_attempts=sum(not f['converged'] for f in profile_records)))
    if s['source_hash']!=source_fingerprint(ROOT):raise ValueError('Current source differs from evaluated source')
    protected=json.loads((ROOT/'logs/lz_response_refinement_prior_20261010/untouched_source_hashes.json').read_text())
    changed=[p for p,h in protected.items() if hashlib.sha256((ROOT/p).read_bytes()).hexdigest()!=h]
    if changed:raise ValueError('Unexpected source modification: '+str(changed))
    plot(out,run,s)
    base=next(c for c in s['cases'] if c['case']=='moment_baseline')
    er_nuisance=[]
    for c in s['cases']:
        if c['status']!='fit_completed':continue
        casepath=(recovery_dir if c['case']=='latent_ER_only' else run)/c['case']
        records=[json.loads(p.read_text()) for p in sorted(casepath.glob('fit_*.json'))]
        records=[f for f in records if f.get('converged')]
        null=next(f for f in records if abs(f['evaluation']['parameter_values']['signal_strength'])<1e-12
                  and abs(f['evaluation']['nll']-c['null_nll'])<1e-6)
        er_nuisance.append(dict(case=c['case'],null_er_selected_500_550=null['evaluation']['parameter_values']['er_science_15'],
            source='Converged background-only fit; not a new measurement or independent constraint.'))
    write(out/'er_nuisance_audit.json',er_nuisance)
    table=[]
    for c in s['cases']:
        if c['status']!='fit_completed':table.append(f"{c['case']} | FAILED | {c.get('reason')}");continue
        h=c['conditional_c1s_vH2_interval']
        table.append(f"{c['case']} | delta={c['delta_keV']:g} | signal={c['selected_science_signal']:.6g} | q0={c['q0']:.6g} | delta_NLL={c['best_nll']-base['best_nll']:.6g} | h_proxy=[{h[0]:.7g},{h[1]:.7g}]")
    band=s['bands'][0];nr=s['high_NR_diagnostics'][0]
    text=f'''LZ ER 尾部 / 高能 NR 响应复核报告（2026-10-10）

结论：修复并验证了可处理的响应数值近似；官方固定模型的完整复现仍未通过。
本轮没有修改理论端、proposal、bib、历史结果或旧 modified-gravity 项目。
新增响应是 approximate_recast，不是官方 2026 标定响应。模型更忠于所声明
的 NEST 代理，不等于更忠于真实 LZ 标定；本轮保留并报告这种差别。
关键结果：只换NR，q0从1.988变为2.033；换ER后主点q0=0，但整体最佳NLL
恶化约13.6。因此不把新ER代理自动提升为正式LZ nominal背景，也不能据此
声称LZ信号已消失。它保留为经过实现检查、尚未通过实验标定的诊断分支。

已完成 / 未完成
- 已完成：逐步保留偏斜复合涨落；在线性 S1/S2 中卷积、准确变换 logS2 格边界。
- 已完成：补入原二维高斯代理遗漏的双光电子产生(DPE)二项方差。
- 已完成：定位粗重组积分在罕见尾部失效，ER 改为 .125 宽面板 x 6 阶；
  NR .5 x 6 阶，逐点对更细网格验证。没有取绝对值、任意裁零或 PDF floor。
- 已完成：8 点独立 GetQuanta + 二项探测 MC，对全二维直方图验证；再对
  包含候选点的预先固定宽尾区做 3 点独立 MC。非统计显著性 toys。
- 已完成：同一固定 O1 模型四种响应配对拟合，另测 delta=200/350 和效率
  上边缘 5/20 keV 宽度；不是理论搜索，不用论文的限值调参。
- 未完成：真实 ER 极端尾部标定、EC 专属背景模板、全 2026 NR/探测器响应、
  官方完整二维似然及统计校准。具体数据请求见单独清单。

为什么原先复现不上
1) 二维 Gaussian(S1,logS2)只保留矩，尾部对非高斯重组和非线性 log 变换敏感。
   新方法对本地 NEST 代理更可靠，但候选处 ER CDF-equivalent z={band['cdf_equivalent_z']:.6f}，
   按低侧 q10--q50 宽度计算的距离={band['lower_quantile_width_z']:.6f}。
   论文文字给出 6.7 sigma，但没有在我们取得的输入中明确其非高斯定义。
   不能把那一句直接替换成 Phi(-6.7) 的事件泄漏概率，也不能直接比较为同一
   量。原报告把该解读作为检查过于强，本轮明确更正，历史报告保留。
   这些带内坐标距离完全不是暗物质发现显著性。
   ER 真能量上限 100/150/200 keV 的诊断排除了简单积分上限误差作为主要解释。
2) 新 NR 代理在 269.9 keV 的裸 ROI 概率={nr['raw_ROI_probability']:.6f}，
   再乘旧 0.96 存活约定为 {nr['roi_times_assumed_0p96']:.6f}，论文全部选择后为0.5。
   注意0.96仅是论文14--250 keV内的平均总效率，把它外推到269.9 keV并
   乘裸ROI是旧代理的假设。此差距不能单独归咎于NEST平均产额错误；
   缺失的能量依赖SS/分析选择也可能产生差距。
   公布的 g1/g2 一倍误差角点和 NR 宽度 +/-20% 均不能补足差距。
   因此以论文的5.4/269.9 keV半效率及从其平均值假定的.96平台作为外部输入，但这只是
   “总效率 x 条件二维形状”的经验近似，不是重建真实的切选效率。
   在低能7 keV附近，代理裸ROI概率还略低于锚点效率，说明两者并非同一
   完整探测器的自洽响应；本轮固定重DM/高劈裂信号不依赖该低能区，
   但太阳中微子等低能背景依然受此限制。
3) 总背景数、事件坐标和普通 beta 标定带不足以确定各个 EC/AC/MSSI/中子
   分量在候选点的二维密度。当前 ER 分区归一化虽联合浮动，却不能代替
   缺失的条件形状和组件相关性。
   一个直接证据：旧响应背景-only拟合把S1=500--550 phd的selected ER数
   提高到{er_nuisance[0]['null_er_selected_500_550']:.6f}；有信号最佳拟合则几乎为0。
   这是自由分区ER nuisance吸收事件，不能当作独立测得的ER背景。
   缺少绝对分背景能谱约束，是低q0/零下限的独立原因；不能通过人为冻结
   该nuisance、复用postfit作prior、或根据候选事件调整ER宽度来修补。
4) 核响应与静态 halo 仍是先前冻结的 Helm/SHM 代理；官方用不同核响应
   与曝光加权设置。探测器改进不能单独认证最终 coupling interval。

配对结果（共同输入：论文效率锚点，same 17 S1 nuisance regions）
h = c1s * vH^2，表格原生轴解释仍需官方确认。
'''+'\n'.join(table)+f'''

上述 q0 仅为拟合诊断，不转换为 sigma。区间只是未校准 Wilks90 proxy，
不是官方相同构造的90%区间。官方 O01s, m=1000 GeV 的表格参考：
delta=200 上端 .0023；delta=300 下/上端 .0036/.016；delta=350 上端 .14。
不能因为某一上端接近就声称完整复现通过。不同响应的 NLL 也必须一起看，
不能把它们作为等概率系统误差区间。此前发现的分箱依赖仍未完全消除；
本轮配对严格用同一分箱隔离响应效应，未声称连续二维似然已收敛。

验证
全项目 validate：{s['validation_tests']['passed']} passed，{s['validation_tests']['failed']} failed。
8点独立NEST MC每点300000，直方图L1最大
{max(x['histogram_L1'] for x in s['mc_results']):.8g}，预先阈值.05。
ER逐格加密相对误差最大
{s['numerical_checks'][0]['max_bin_relative_error_above_1e_minus12']:.8g} (参考概率>1e-12)，阈值.002；
全尾区积分相对L1 {s['numerical_checks'][0]['relative_total_L1']:.8g}，阈值.0002。
独立自适应积分、DPE复合方差、偏斜分布解析矩、哈希/域检查均通过单测。
另外，NR全ROI九个能量点的加密积分相对L1最大
{max(extra['NR_whole_ROI_relative_L1']):.8g}，阈值.0002；ER候选附近的真能量
网格与.25 keV比较，最大相对L1 {max(extra['ER_relative_L1_vs_quarter_keV']):.8g}，阈值.002。
这些证明实现层面的正确性与声明范围内近似精度，不是实验物理标定。

额外尾区 MC：S1c=500--600 phd, logS2c=3.85--4.15，每能量100万次。
'''
    for r in tail['results']:
        text+=f"ER {r['energy_keV']:g} keV：MC {r['mc_count']}，预测 {r['predicted_count']:.4f}，pull={r['diagnostic_pull']:.3f}，落在预先99.9% Poisson容许范围：{r['passed']}。\n"
    text+=f'''
宽尾区 MC 在有限统计误差内相容，并没有证明百分比级尾部精度，更没有
验证实验的6-sigma尾部。这个相容性阈值不能当作数据显著性。
固定抽样数还以同一99.9%阈值的精确二项区间复核，3点均通过；保留原先
Poisson稀有计数近似输出，见exact_binomial_crosscheck.json。新runner已使用二项区间。

实际计数（本轮，各类不能混为同一数字）
- 固定物理模型结构：1个 O1；主点及2个预定相邻劈裂点。
- 响应/效率拟合设置：{len(s['cases'])}；完成profile fits={s['profile_fits']}；
  优化器目标调用={s['optimizer_evaluations']}；额外初值求根调用={recovery['coordinate_objective_calls']}；
  历史失败case={len(original_failures)}，恢复后未解决失败case={s['case_failures']}。
  profile数量包含未收敛重试，不能全部当作独立成功拟合。
- 独立NEST GetQuanta调用：2,400,000 + 3,000,000 = 5,400,000。
  反复比较同一MC输出不会增加独立样本；旧26,160,000并不计入本轮。
- statistical calibration toys=0；LLM/provider calls=0。
- local_pvalue=null；global_pvalue=null；official_reproduction=false。
- 新 evaluator={s['evaluator_version']}；source hash={s['source_hash']}。
- latents SHA256={s['latents_sha256']}。
- dataset SHA256={s['dataset_archive_sha256']}。

缓存/历史
新响应身份包含导出表、数值网格、混合响应选择、版本；旧缓存不作为新结果。
旧响应/拟合/报告保留在原目录。运行源快照保存在新run内。
{len(protected)}个非本轮响应模块的源码哈希复核完全不变。
理论源没有改动；全局版本仅为使旧缓存失效。历史说明备份在
logs/lz_response_refinement_prior_20261010。

操作小故障记录
ER-only第一次拟合的KKT=5.8468e-5，高于原5e-5阈值，被如实拒绝。
最大残差来自lambda_PN，参数改变量约6e-9已足以影响该梯度。用有界
条件导数求根改善两个tagging参数的初值，再让所有nuisance自由重拟合，
达到原收敛标准；未放宽阈值、改变数据/似然或手改结果。原失败和全部
重试保留，恢复前后模板与原likelihood逐项核验相同（仅初值不同）。
尾区MC的物理结果和summary已成功写出后，最后console打印遇到numpy.bool_
序列化错误。只修正console输出，复核既存MC哈希和summary；没有重抽样或改数。
记录在benchmarks/lz_tail_mc_20261010/console_recovery.json。
补充能量网格脚本第一次运行的整数数组dtype错误已修复；v2重跑通过，
保留原failure.json，不把脚本失败当作物理失败或排除。

下一步最重要的输入
优先取得一个官方固定模型的selected 2-D signal/background模板及nuisance
响应；这足以校验固定模型，未必需要先拿齐全部原始探测器标定。
若继续支持任意反冲谱，则需K(S1c,S2c|E_NR,selection)响应矩阵及效率/协方差。
详细字段、替代交付路径和已取得/仍缺信息见
 docs/LZ_RESPONSE_MISSING_INPUTS_20261010.txt。
HEPData本次请求403，不能据此断言没有更新。v1本地包确实缺上述完整模板。

可执行命令（必须使用新的output目录，保留旧结果）
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 .venv/bin/python benchmarks/lz_response_refinement.py --output benchmarks/lz_response_refinement_next
.venv/bin/python benchmarks/lz_tail_mc_check.py --output benchmarks/lz_tail_mc_next
若ER-only出现同一收敛问题，可用已实现的恢复命令（读取已保存模板，不重做响应）：
.venv/bin/python benchmarks/lz_response_recover_fit.py --run benchmarks/lz_response_refinement_next --output benchmarks/lz_response_fit_recovery_next

主要证据
{run.relative_to(ROOT)}/summary.json
{run.relative_to(ROOT)}/response_audit.json
{run.relative_to(ROOT)}/numerical_checks.json
{run.relative_to(ROOT)}/independent_mc.json
benchmarks/lz_tail_mc_20261010/summary.json
benchmarks/lz_response_extra_checks_v2_20261010/summary.json
benchmarks/lz_response_fit_recovery_20261010/summary.json
src/dm_discovery/lz_response_latent.py
tests/test_lz_response_latent.py

来源
https://arxiv.org/html/2609.02823v1 (calibration definition, Eq4/Eq5, gains, efficiency, limitations)
https://github.com/NESTCollaboration/nest/releases/tag/v2.4.5beta
https://www.hepdata.net/record/ins3199115?version=1 (local verified v1; fresh access unavailable)
'''
    (out/'LZ_RESPONSE_REFINEMENT_REPORT_20261010.txt').write_text(text)
    write(out/'delivery_manifest.json',dict(run=str(run),run_summary_sha256=hashlib.sha256((run/'summary.json').read_bytes()).hexdigest(),
        source_hash=s['source_hash'],evaluator_version=s['evaluator_version'],inference_tier='approximate_recast',
        unchanged_protected_source_files=len(protected),official_reproduction=False,local_pvalue=None,global_pvalue=None))
    shutil.copy2(__file__,out/Path(__file__).name)
    print(str(out/'LZ_RESPONSE_REFINEMENT_REPORT_20261010.txt'))

if __name__=='__main__':main()
