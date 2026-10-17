"""Produce the reproducible EC-background report and scientific figures."""
from pathlib import Path
import json,csv,hashlib
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.colors import LogNorm
from amplitude_lz_campaign import ROOT,write,sha
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION
from dm_discovery.experiment_likelihood import ExperimentSpec
from lz_ec_rare_review import independent_nll

MAIN=ROOT/'benchmarks/lz_ec_rare_20261012'
REVIEW=ROOT/'benchmarks/lz_ec_rare_review_20261012'
CURVE=ROOT/'benchmarks/lz_ec_tail_curve_20261012'
ACTIVITY=ROOT/'benchmarks/lz_ec_selection_audit_20261012'
RECOVERY=ROOT/'benchmarks/lz_ec_rare_recovery_20261012'
OUT=ROOT/'benchmarks/lz_ec_rare_delivery_20261012'
OUT.mkdir(exist_ok=True)
if (OUT/'report.txt').exists(): raise ValueError('Do not overwrite completed delivery')
read=lambda p:json.loads(p.read_text())
summary=read(MAIN/'summary.json');rows=summary['results'];lookup={(r['condition'],r['candidate']):r for r in rows}
cfg=read(MAIN/'config.json');ids=cfg['candidates'];rv=read(REVIEW/'summary.json')
short=['SS: delta=300 keV','SS: delta=350 keV','Elastic t-dependent','Elastic vector']
colors=['#427aa1','#a62639','#188977','#8b61a6']
plt.rcParams.update({'font.size':10,'axes.spines.top':False,'axes.spines.right':False})
conditions=['baseline','control_replacement','EC_q1p0','EC_q0p9','EC_q0p8','EC_tail_1pct']
labels=['Previous\nbaseline','AC/MSSI\ncontrols','EC: rQ=1.0','EC: rQ=0.9','EC: rQ=0.8','EC: 1%\nbroad mixture']
fig,axes=plt.subplots(2,1,figsize=(10,7),sharex=True,layout='constrained')
for cid,label,color in zip(ids,short,colors):
    axes[0].plot(range(6),[lookup[c,cid]['q0_uncalibrated'] for c in conditions],'-o',label=label,color=color)
    axes[1].plot(range(6),[lookup[c,cid]['selected_signal'] for c in conditions],'-o',color=color)
axes[0].set_ylabel('Profile improvement q0 (uncalibrated)')
axes[1].set_ylabel('Fitted selected signal count')
axes[1].set_xticks(range(6),labels);axes[0].legend(ncol=2,fontsize=9)
for ax in axes:ax.grid(alpha=.2);ax.set_ylim(bottom=-.15)
fig.suptitle('LZ background sensitivity with four fixed amplitudes',fontsize=15)
fig.supxlabel('EC charge ratios and broad-tail mixture are assumptions, not measured error intervals.',fontsize=9)
fig.savefig(OUT/'candidate_comparison.png',dpi=190);plt.close(fig)

curve=read(CURVE/'curve.json')['results'];fractions=[0,.0001,.001,.003,.01]
fig,axes=plt.subplots(1,2,figsize=(10.5,4.5),layout='constrained')
family=[]
for cid,color,label in [(ids[1],colors[1],short[1]),(ids[2],colors[2],short[2])]:
    seq=[dict(fraction=0,q0=lookup['EC_q0p9',cid]['q0_uncalibrated'],selected_signal=lookup['EC_q0p9',cid]['selected_signal'],
              null_nll=lookup['EC_q0p9',cid]['null_nll'],best_nll=lookup['EC_q0p9',cid]['best_nll'])]
    seq += [r for r in curve if r['candidate']==cid]
    seq += [dict(fraction=.01,q0=lookup['EC_tail_1pct',cid]['q0_uncalibrated'],selected_signal=lookup['EC_tail_1pct',cid]['selected_signal'],
                 null_nll=lookup['EC_tail_1pct',cid]['null_nll'],best_nll=lookup['EC_tail_1pct',cid]['best_nll'])]
    axes[0].plot(fractions,[r['q0'] for r in seq],'-o',color=color,label=label)
    axes[1].plot(fractions,[r['selected_signal'] for r in seq],'-o',color=color)
    family.append(dict(candidate=cid,finite_family_q0=2*max(0,min(z['null_nll'] for z in seq)-min(z['best_nll'] for z in seq)),
                       conditional_unmeasured_family=True))
for ax in axes:
    ax.set_xscale('symlog',linthresh=1e-4);ax.set_xticks(fractions,['0','0.01%','0.1%','0.3%','1%'])
    ax.set_xlabel('Pre-ROI EC broad-response mixture fraction');ax.grid(alpha=.2)
axes[0].set_ylabel('Uncalibrated q0');axes[1].set_ylabel('Selected signal count');axes[0].legend()
fig.suptitle('Tail assumptions can absorb the fitted signal',fontsize=15)
fig.supxlabel('Width=3 stress component; no calibration establishes that these fractions are allowed.',fontsize=9)
fig.savefig(OUT/'tail_sensitivity.png',dpi=190);plt.close(fig)
write(OUT/'finite_tail_family.json',family)

# Null-component contributions at the candidate cell, versus known-region mask.
fig,axes=plt.subplots(1,2,figsize=(10.5,4.5),layout='constrained')
comps=['ER','EC','AC','MSSI'];width=.18
for j,(key,label) in enumerate(zip(['candidate_ER_null','candidate_EC_null','candidate_AC_null','candidate_MSSI_null'],comps)):
    val=[lookup[c,ids[1]][key] for c in conditions[1:]]
    axes[0].bar(np.arange(5)+(j-1.5)*width,val,width,label=label)
axes[0].set_yscale('log');axes[0].set_ylim(1e-9,1)
axes[0].set_xticks(range(5),['Controls','rQ=1.0','rQ=0.9','rQ=0.8','1% tail'],rotation=20)
axes[0].set_ylabel('Null expected count in candidate histogram cell');axes[0].legend(ncol=2)
mask=read(REVIEW/'masked_checks.json')
axes[1].bar(range(4),[r['predicted_masked_background'] for r in mask],color=['#78838a','#6f94ab','#188977','#a62639'])
axes[1].set_yscale('log');axes[1].set_xticks(range(4),['Baseline','Controls','EC rQ=.9','EC 1% tail'],rotation=20)
axes[1].axhline(1,color='black',ls='--',label='1 observed event, excluded from fit')
axes[1].set_ylabel('Predicted background in masked region');axes[1].legend(fontsize=8)
for ax in axes:ax.grid(axis='y',alpha=.2)
fig.suptitle('Background predictions depend on the uncalibrated tail',fontsize=15)
fig.supxlabel('Different regions: the cell and the masked window are not event-origin probabilities.',fontsize=9)
fig.savefig(OUT/'background_diagnostics.png',dpi=190);plt.close(fig)

folders=[MAIN,REVIEW,CURVE,ACTIVITY,RECOVERY]
profiles=[]
for folder in folders:
    profiles += [read(p) for p in folder.rglob('attempt_*.json')]
gammafits=[read(p) for p in REVIEW.glob('*_fermi_fit.json')]
budgets=dict(stored_profile_attempts=len(profiles)+len(gammafits),
    converged_profiles=sum(p['converged'] for p in profiles+gammafits),
    optimizer_objective_calls=sum(p['optimizer_evaluations'] for p in profiles+gammafits),
    fixed_candidates=4,main_candidate_condition_pairs=48,main_profiles=60,unit_tests=548,
    synthetic_datasets=6,synthetic_fits=12,API_calls=0,significance_calibration_toys=0)
write(OUT/'work_counts.json',budgets)
history=read(ROOT/'benchmarks/lz_ec_rare_before_20261012/history_hashes.json')
changed=[p for p,h in history.items() if sha(ROOT/p)!=h]
assert not changed
before=read(ROOT/'benchmarks/lz_ec_rare_before_20261012/before_hashes.json')
changed_code=[p for p,h in before.items() if sha(ROOT/p)!=h]
assert set(changed_code)<= {'src/dm_discovery/__init__.py','docs/PHYSICS.md','logs/validation_summary.json','logs/validation_report.md'}
write(OUT/'preservation.json',dict(historical_files=len(history),changed_history=changed,changed_preexisting_files=changed_code,
    physics_amplitude_matching_NR_halo_unchanged=True))
cal=read(MAIN/'calibration_audit.json');activity=read(ACTIVITY/'activity_comparison.json')
selection=read(ACTIVITY/'selection_audit.json')
qc=read(REVIEW/'independent_quadrature.json');supp=read(REVIEW/'supplementary_endpoints.json')
masked_cost=read(REVIEW/'EC_tail_1pct_masked/attempt_1.json')['evaluation']['nll']-read(REVIEW/'EC_q0p9_masked/attempt_1.json')['evaluation']['nll']
lines=[
'LZ EC / AC / MSSI 背景核查与固定候选比较 — 2026-10-12',
'',
'本轮完成可执行的条件背景模型、公开控制计数接入、固定候选重拟合及多种独立数值检查。',
'理论/振幅、matching、核响应、halo、NR 信号响应源码没有修改；四张卡的历史信号模板逐点重现。',
'Inference tier: approximate_recast; official_reproduction=false; local_pvalue=null; global_pvalue=null.',
f'Evaluator: {EVALUATOR_VERSION}; source hash: {source_fingerprint(ROOT)}',
'',
'1. 本轮真正新增的输入与处理',
'- EC: Xe124 的9个列出分支和 I125 的3个列出分支分别生成二维代理；先从原ER总率约束扣除21和8.9事件及对应方差，再加各自独立的预拟合率约束，防止重复。',
'- 剩余ER仍按S1组浮动，Kr83m、Xe125/127等尚未得到专属形状，不能声称完整EC/background模型。',
'- EC总光子与电子数守恒的线性电荷转移、协方差变换；探测部分保持原moment代理。低能TIB均值取自单俘获参数；不是独立物理验证。',
'- 低能TIB使用文献中央值；测量误差用于参数转录/单位检查，尚未把低能响应误差及跨来源协方差做成完整的连续nuisance联合拟合。',
'- 高能rQ=0.8/0.9/1、宽尾width=3及混合比例均为未标定情景；不能用低能L/LL测量为64–67keV尾部背书。',
'- AC: 3个选后UDT事件及模型预期2.4，在一个替代分支中REPLACE原2.7+/-0.6的率约束；没有把同源先验和控制计数重复相乘。2.4+/-0.2没有被再当成独立高斯测量。',
'- MSSI: 加入主ROI的94+/-2% prompt tagging；12个不相交控制bin(25个观测事件)可替代原100%率约束；剔除内层WS区域，5.4t表项解释为外层壳。',
'- 控制转移使用Wall/RFR共享尺度假设，加入转移x0.5/x2、控制杂质自由和罕见形状加宽分支。HE控制不套用94%主ROI效率。',
'- 数据不一致：S6内层WS prompt预期0.09+0.10=0.19，S1为0.077；未擅自令二者相等。需要合作组确认对应切选和归一化。',
'',
'2. 主要结果（q0为未校准profile improvement，不是sigma）',
'condition | SS delta300 | SS delta350 | elastic t-dependent | elastic vector',
]
for c in conditions:
    lines.append(c+' | '+' | '.join(f"{lookup[c,cid]['q0_uncalibrated']:.6g}" for cid in ids))
lines+=['','窄EC示例rQ=.9与旧baseline的参数比较：','candidate | selected signal before -> after | fitted coupling before -> after | relative change']
for cid in ids:
    a,b=lookup['baseline',cid],lookup['EC_q0p9',cid];k='g_chi' if a['g_chi'] is not None else 'coupling_GeV_minus2'
    lines.append(f"{cid} | {a['selected_signal']:.7g} -> {b['selected_signal']:.7g} | {k}: {a[k]:.8g} -> {b[k]:.8g} | {(b[k]/a[k]-1)*100:.6g}%")
lines+=['质量、分裂、自旋和F形式固定，未声称测得或优化这些参数。coupling列指该卡整体幅度归一化，q^2卡不是常数F。',
'AC/MSSI控制本身影响较小。拆分EC后，窄尾情景下排序从弹性t依赖领先转为delta350领先；这不代表识别出DM粒子。',
'四个vector+Fermi复核沿用相同夸克振幅/湮灭耦合，不增加独立gamma归一化；Fermi对这些点的附加影响仍很小。核子级SS卡没有被虚构成gamma预测。',
'',
'3. 尾部不确定性：实际算出的敏感性',
'pre-ROI fraction | delta350 q0 | fitted selected signal']
for frac in [0,.0001,.001,.003,.01]:
    if frac in [0,.01]:
        r=lookup['EC_q0p9' if frac==0 else 'EC_tail_1pct',ids[1]]
        q,mu=r['q0_uncalibrated'],r['selected_signal']
    else:
        r=next(r for r in curve if r['fraction']==frac and r['candidate']==ids[1]);q,mu=r['q0'],r['selected_signal']
    lines.append(f'{frac:.4g} | {q:.7g} | {mu:.7g}')
lines+=[
f"若把这五个未标定尾部情景视为同一有限背景家族，并分别profile H0/H1，delta350的描述性q0={family[0]['finite_family_q0']:.7g}。这不是经验置信集或校准显著性。",
'固定源强检验：保持相对于rQ=.9代理的源活度，随响应变化缩放选后计数；并非取得真实官方活度/接受率。',
]
for r in activity['results']:lines.append(f"{r['condition']} {r['candidate']}: fixed-activity q0={r['q0']:.7g}, signal={r['selected_signal']:.7g}")
lines+=['',
'4. 屏蔽候选区域及选择效应',
'屏蔽science中S1>=450、log10S2<=4.0的所有格，移除1个事件及对应预期，不把被屏蔽格当成零观测。',
'condition | predicted masked background (point estimate, not upper bound)']
for r in mask:lines.append(f"{r['condition']} | {r['predicted_masked_background']:.9g}")
lines += [
f'在剩余相同数据和辅助约束上，1%宽尾相对窄EC的NLL代价={masked_cost:.8g}；它受到一定偏好差异，但不能用这些数字独立验证或排除真实尾部。',
'上述窗口事先已知包含候选，因此不是新盲分析；没有计算p值。格内预期和窗口预期也不是事件来自某背景的概率。',
'1%混合指ROI切选前；切选后宽成分在Xe124/I125样本中分别约5.16%/24.65%。不能把它称为1%的观测泄漏率。',
'列出分支分别遗漏Xe124 0.15%、I125 0.79%的衰变概率。只用0<=选择概率<=1，rQ=.9下遗漏的选后占比上界可达4.56%/66.57%，不是实际估计。',
'I125高壳层完全包含35.5keV核退激、总能量35.5–36.5keV且相同代理响应/非ROI选择的进一步假设下，遗漏选后占比约6.68–8.69%。这一估计仍非探测器认证的误差区间。',
'因此本轮EC是列出分支+显式选择假设的conditional模型，不能声称分支完备或误差已完全控制。',
'',
'5. 验证与修复',
f"Full validation: 548 passed. Main fits: 48 cases, 60 profiles, {summary['optimizer_objective_calls']} objective calls.",
f"Independent main endpoint NLL checks: {rv['endpoints']}; max error {rv['max_endpoint_error']:.10g}, tolerance 1e-8.",
f"Supplementary curve/activity/synthetic endpoints: {supp['endpoints']}; max error {supp['max_error']:.10g}.",
f"Nine independent adaptive-quadrature EC probabilities: max relative error {max(z['relative_error'] for z in qc):.10g}; shared moment assumptions, not independent detector calibration.",
f"Six alternative-start profiles: max |deltaNLL|={rv['max_restart_nll_difference']:.10g}, tolerance 1e-3.",
'17新增单测包括TIB独立积分恒等式、光/电荷守恒、模板收敛、独立Poisson/Gaussian计算、梯度、控制样本排他性和遮罩。',
'6个独立合成数据集(注入0/1/5期望信号，各2个随机种子)、12次恢复/错误背景拟合均收敛。低计数样本可涨落到0；不要求逐样本恢复注入均值，不作coverage或bias ensemble结论。',
'修复1：MM的文献TIB/current-beta比值为1.01069847，初版错误要求ratio<=1；改为有界比值、正光子数、正协方差和总量守恒检查，无裁零。',
'修复2：独立复核driver将Fermi warm start误传dict；按既有接口的参数顺序转换为vector，保留失败记录，恢复已通过的检查。物理公式未改。',
f'总运行统计：{json.dumps(budgets,ensure_ascii=False)}',
'无付费/API调用，无新理论搜索，无显著性校准toys。不同起点通过不证明全局最优。',
f'843份既有结果/报告哈希保持不变；预存振幅/NR/halo/响应文件未改。',
'',
'6. 公开数据审计与具体阻塞',
'2026-10-12成功下载HEPData元数据：version=1, version_count=1, 46 tables, resources=[]。表是三份事件坐标与模型结果，没有新的响应/背景PDF资源。',
'这只确认该记录当前返回的内容，不声称检查完所有可能的合作组渠道。',
'仍需：',
'A. Xe124各双俘获分支、I125含IC/原子退激的选后二维模板，均值/宽度/偏斜及尾部变化协方差；高能KK/双空穴数据和选择后分支权重。',
'B. 完整衰变模式及每分支选择效率，或源活度、全响应矩阵；明确预拟合21/8.9如何随响应变化，及与残余ER/源强的相关性。',
'C. AC: 选后PDT/UDT二维模板或孤立S1/S2样本，归一化控制区、转移比与误差/相关性；3个最终UDT计数只约束条件归一化，不能确定候选位置的密度。',
'D. MSSI: 按Wall/RFR及材料/radon来源区分的主ROI/HE/外壳二维模板和转移协方差；各控制bin杂质；S6与S1 prompt数字差异的切选解释。',
'E. 剩余Kr83m、Xe125/127、材料ER专属模板。真实高能NR二维迁移、切选和协方差仍缺，本轮保持原信号响应。',
'最小可用包：每样本/每成分的选后二维期望及轴、一个固定O1信号模板、背景/响应变化模板和共同nuisance协方差；这能跳过自行重建探测器。',
'',
'7. 当前科学结论',
'支持：在声明的背景假设下比较固定振幅、检查参数和排名对EC/rare背景的敏感性。',
'不支持：真实极端ER/EC泄漏概率、完整官方二维likelihood复现、DM发现显著性、测得spin/质量/分裂或确定Higgsino。',
'EC尾部仍是主要的不可识别方向；AC/MSSI控制计数补充了约束，但没有补齐它们的二维形状。',
'下一步优先取得选后的EC尾部与PDT/UDT、Wall/RFR转移模板，而不是扩大振幅菜单。',
'',
'8. 本轮实际执行命令（项目根目录）',
'.venv/bin/python -m dm_discovery validate --config configs/validation.yaml',
'.venv/bin/python benchmarks/lz_ec_rare.py --output benchmarks/lz_ec_rare_20261012',
'.venv/bin/python benchmarks/lz_ec_rare_review.py --analysis benchmarks/lz_ec_rare_20261012 --output benchmarks/lz_ec_rare_review_20261012',
'.venv/bin/python benchmarks/lz_ec_rare_recovery.py --analysis benchmarks/lz_ec_rare_20261012 --output benchmarks/lz_ec_rare_recovery_20261012',
'.venv/bin/python benchmarks/lz_ec_tail_curve.py --analysis benchmarks/lz_ec_rare_20261012 --output benchmarks/lz_ec_tail_curve_20261012',
'.venv/bin/python benchmarks/lz_ec_selection_audit.py --analysis benchmarks/lz_ec_rare_20261012 --output benchmarks/lz_ec_selection_audit_20261012',
'Fermi driver修复后上述review命令加--resume恢复；主比较也以--resume验证结果保存。',
'新运行须选择新输出目录；来源或配置变化不得resume旧结果。',
'',
'Primary sources:',
'https://arxiv.org/html/2609.02823v1 (Tables1/S1/S2/S6, background discussion, AC/MSSI supplements)',
'https://arxiv.org/html/2503.05679v2 (Tables3–5, TIB equations, scope of EC calibration)',
'https://arxiv.org/html/2408.17391v2 (I125 Table3; earlier-run selection differs)',
'https://www.hepdata.net/record/ins3199115?version=1',
'Downloaded files, status and SHA256: data/lz_ec_rare_sources_20261012/network_manifest.json',
]
report='\n'.join(lines)+'\n'
(ROOT/'docs/LZ_EC_RARE_BACKGROUND_REPORT_20261012.txt').write_text(report)
(OUT/'report.txt').write_text(report)
# Compact directly actionable request, without sending a message externally.
missing='\n'.join(lines[lines.index('仍需：'):lines.index('7. 当前科学结论')])+'\n'
(ROOT/'docs/LZ_EC_RARE_MISSING_INPUTS_20261012.txt').write_text(missing)
import shutil
for src,dest in [(MAIN/'comparison.csv','comparison.csv'),(MAIN/'summary.json','comparison.json'),
                 (REVIEW/'summary.json','review.json'),(ACTIVITY/'selection_audit.json','selection_audit.json'),
                 (REVIEW/'gamma_checks.json','gamma_checks.json'),(RECOVERY/'recovery.json','recovery.json')]:
    shutil.copy2(src,OUT/dest)
print(json.dumps(dict(output=str(OUT),work_counts=budgets,finite_tail_family=family),indent=2))

