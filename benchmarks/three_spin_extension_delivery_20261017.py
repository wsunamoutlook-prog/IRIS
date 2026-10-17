"""Read-only aggregation of frozen outputs; never edit fit values."""
from pathlib import Path
import argparse,json,csv,hashlib,tarfile
import numpy as np
ROOT=Path(__file__).resolve().parents[1]

def load(p):return json.loads(p.read_text())
def run(out,run):
 out=out.absolute();run=run.absolute()
 out.mkdir(parents=True,exist_ok=False);summary=load(run/'summary.json');base=load(run/'baseline.json');results=load(run/'results.json');controls=load(run/'controls.json');rows=[];cards=[]
 for spin in (0,.5,1):
  for branch in ('elastic','endothermic','exothermic'):
   before=next(r['best'] for r in base if r['spin']==spin and r['branch']==branch)
   choices=[(run/'baseline'/f'spin{spin}_{branch}',before)]
   for r in results:
    if r['spin']==spin and r['branch']==branch and r['best']:choices.append((run/r['key'],r['best']))
   path,b=max(choices,key=lambda p:p[1]['q']);c=b['candidate']
   rows.append(dict(spin=spin,branch=branch,before_q=before['q'],after_q=b['q'],delta_q=b['q']-before['q'],before_mass_GeV=before['candidate']['mass_GeV'],mass_GeV=c['mass_GeV'],before_delta_keV=before['candidate']['delta_keV'],delta_keV=c['delta_keV'],selected_signal=b['selected_signal_count'],coefficient_GeV_minus2=b['coefficient_GeV_minus2'],NR_error=b['nr_error'],partial_wave=b['fitted_partial_wave'],source=str(path.relative_to(ROOT))))
   cards.append(dict(spin=spin,branch=branch,source=str(path.relative_to(ROOT)),candidate=c,fitted_coefficient_GeV_minus2=b['coefficient_GeV_minus2'],q=b['q']))
 with (out/'comparison.csv').open('w') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 partner=load(run/'partner.json');pb=partner['best']
 cards.append(dict(spin=1,branch='endothermic',origin='additional_reasoned_control_not_DE',source=str((run/'partner').relative_to(ROOT)),candidate=pb['candidate'],fitted_coefficient_GeV_minus2=pb['coefficient_GeV_minus2'],q=pb['q']))
 (out/'amplitudes.json').write_text(json.dumps(cards,indent=2)+'\n')
 attempts=[]
 for p in sorted(run.glob('round*/spin*/trials.jsonl')):
  for line in p.read_text().splitlines():attempts.append(dict(path=str(p.relative_to(ROOT)),**json.loads(line)))
 reasons={}
 for r in attempts:
  if r['status']=='unscored':reasons[r['reason']]=reasons.get(r['reason'],0)+1
 (out/'unscored_reasons.json').write_text(json.dumps(reasons,indent=2)+'\n')
 coverage=load(ROOT/'benchmarks/three_spin_coverage_final_20261017/summary.json')
 phys=load(ROOT/'benchmarks/vector_extension_physics_v1_20261017/summary.json')
 ref=load(ROOT/'benchmarks/irreducible_reference_final_20261017/summary.json')
 pole=load(ROOT/'benchmarks/three_spin_pole_loop_final_20261017/summary.json')
 tests=load(ROOT/'logs/validation_summary.json');real=load(ROOT/'benchmarks/real_species_extension_v1_20261017/summary.json');deg=load(ROOT/'benchmarks/three_spin_response_degeneracy_v1_20261017/summary.json');tree=load(ROOT/'benchmarks/scalar_loop_tree_audit_v1_20261017/summary.json')
 for item in (coverage,phys,ref,pole,tests,real,deg,tree):
  if item['source_hash']!=summary['source_hash']:raise ValueError('Mixed source final evidence')
 cap=[
 ('Generic external spin tensors','implemented','regular full matrices + patch F projections','rank/boost/unit/full-spin tests','4 / 16 / 36 for massive spin 0 / half / 1','src/dm_discovery/spin_one.py','nuclear scoring is a smaller space'),
 ('Scalar local grammar','implemented finite scope','SPVA main DE; DV related dressing; DA gated','14 slots audited; historical tests rerun','canonical d<=8 regular generators and polynomial dressings','src/dm_discovery/scalar_space.py','general s/DT higher intrinsic currents; consistent DA nuclear bank'),
 ('Dirac local grammar','implemented finite scope','regular TT/VA added to DE; old AA/AV/chart retained','714 redundant slots audited; full matching on each fit','d<=8, complex transitions, independent p/n','src/dm_discovery/fermion_space.py','not all slots numerically matched; intrinsic currents and general s'),
 ('Vector general contacts','implemented finite scope','general regular-contact matcher; V-k example in DE','3984 redundant slots attempted; off-grid + physical gates','up to 3 momenta, d<=8; numerical leading five-current map','src/dm_discovery/vector_matching.py','2538 unresolved/unsupported including zeros needing algebraic quotient; no all-36 nuclear claim'),
 ('Rank-two response','implemented','new vector rate used in main search','960 independent response comparisons; explicit free spin sums','five one-nucleon currents, irreducible ranks 0..2','src/dm_discovery/irreducible_response.py','higher velocity/two-body currents outside scope'),
 ('Real vector crossing','implemented finite scope','schema + fixed-shape fit controls','crossing projector/inverse/forbidden sector tests','real elastic and real transition at declared local orders','src/dm_discovery/spin_one.py','not exhaustive real-sector DE; no full crossed-channel bootstrap'),
 ('Scalar exchange / bubble, vector external legs','implemented finite scope','rate/detector/control fits','all-spin shared scalar-density checks, cuts, dispersion, partial waves','factorized scalar t pole, I/Q, scalar-pair self-energy','src/dm_discovery/spin_one.py','vector mediator, arbitrary vertex/box loops absent; pole controls not full continuous search'),
 ('Higher intrinsic currents / general s','partial','unsupported raises before scoring','explicit rejection and coverage reasons','generation may work without nuclear score','src/dm_discovery/vector_matching.py','requires matching and new intrinsic-current nuclear matrix elements'),
 ('Natural-Xe full nuclear closure','incomplete','frozen hybrid bank only','versioned inputs; negative response not clipped','old validated M/spin/current subset','benchmarks/f_spin_bank_20261013','consistent Phi/M interference and Xe124/126 in alternative GCN bank'),
 ('Three-spin DE comparison','implemented bounded','two rounds; shared data/background; retained baseline','final matching/waves/folding/NLL + 3 nuisance starts','500..5000 GeV, delta +/-400 keV, finite F priors','benchmarks/three_spin_extension_20261017.py','not exhaustive/global optimum or spin evidence'),
 ('LZ inference','approximate_recast','unchanged measured-EC background likelihood','same hashes; numerical profile checks','existing released-data conditional model','src/dm_discovery/spin_comparison.py','official multidimensional response/background inputs still incomplete; pvalues null'),
 ]
 with (out/'capability_matrix.csv').open('w') as f:
  w=csv.writer(f);w.writerow(['capability','implementation','integration','validation','scope','source','remaining_blocker','priority']);w.writerows([(*r, 'P1' if i in (3,4,7,8,9,10) else 'P2') for i,r in enumerate(cap)])
 changed=[]
 with tarfile.open(ROOT/'logs/three_spin_extension_before_20261017/source.tar.gz') as tf:
  old={m.name:tf.extractfile(m).read() for m in tf.getmembers() if m.isfile() and m.name.endswith('.py') and '/._' not in m.name}
  for p in sorted(list((ROOT/'src').rglob('*.py'))+list((ROOT/'tests').rglob('*.py'))):
   k=str(p.relative_to(ROOT))
   if k not in old or old[k]!=p.read_bytes():changed.append(dict(path=k,status='added' if k not in old else 'changed',sha256=hashlib.sha256(p.read_bytes()).hexdigest()))
 (out/'changed_files.json').write_text(json.dumps(changed,indent=2)+'\n')
 stat=dict(summary,scored_screens=sum(r['q'] is not None for r in attempts),unscored_screens=sum(r['q'] is None for r in attempts),control_statuses={s:sum(r['best']['status']==s for r in controls) for s in ('scored','unresolved')},validation=tests,physics=phys,independent_response=ref,pole_loop=pole,coverage=coverage,real_species=real,response_degeneracy=deg,partner=partner,scalar_loop_tree=tree)
 (out/'summary.json').write_text(json.dumps(stat,indent=2)+'\n')
 import matplotlib
 matplotlib.use('Agg')
 import matplotlib.pyplot as plt
 fig,ax=plt.subplots(figsize=(8,4.5));xs=np.arange(3);colors=['#167d8d','#8955ba','#cf7621'];branches=['elastic','endothermic','exothermic']
 for i,s in enumerate((0,.5,1)):
  rr=[next(r for r in rows if r['spin']==s and r['branch']==b) for b in branches];x=xs+(i-1)*.22
  ax.scatter(x,[r['before_q'] for r in rr],s=60,facecolors='none',edgecolors=colors[i],marker='o')
  ax.scatter(x,[r['after_q'] for r in rr],s=50,c=colors[i],label=f'spin {s:g}')
  for xx,r in zip(x,rr):ax.plot([xx,xx],[r['before_q'],r['after_q']],c=colors[i])
 ax.scatter([1.22],[pb['q']],s=130,c=colors[2],marker='*',edgecolors='black',linewidths=.5,label='vector counterpart (extra control)')
 ax.set_xticks(xs,branches);ax.set_ylabel(r'Profiled $q=2\Delta\log\mathrm{Lik}$');ax.legend(frameon=False,fontsize=8,ncol=2);ax.set_title('Same LZ inputs and background; finite DE comparison')
 ax.text(.01,-.2,'Open: baseline. Filled: best DE. Star: separately audited control.\nApproximate recast; no spin evidence or global significance.',transform=ax.transAxes,fontsize=9);ax.grid(axis='y',alpha=.2);fig.tight_layout();fig.savefig(out/'comparison.pdf');fig.savefig(out/'comparison.png',dpi=160);plt.close(fig)
 table='\n'.join(f"| {r['spin']:g} | {r['branch']} | {r['before_q']:.6f} | {r['after_q']:.6f} | {r['delta_q']:+.6f} | {r['mass_GeV']:.3f} | {r['delta_keV']:.3f} |" for r in rows)
 report=f'''# 三种自旋的有限范围补全与复核

本轮继续 amplitude-first；没有构造 Lagrangian，没有改变 LZ 事件、背景、核响应库或探测器输入。
本轮排名使用冻结的 LZ science/control/auxiliary likelihood；Fermi、CMS 等没有被当作这些核子级新振幅的通用约束。未声明跨尺度产生/湮灭幅时不评分。
旧版本保存在 logs/three_spin_extension_before_20261017/source.tar.gz；本轮 evaluator 0.17.0。

## 比较结果

q 是同一背景模型下的剖面似然改善，不是自旋的显著性、Bayes evidence 或新物理发现。
相同 DE 次数不能保证不同维数空间具有相同搜索完整度。表中保留旧候选，比较经过新 evaluator 复核的基线与新结果。

|spin|分支|基线 q|本轮最佳 q|变化|质量 GeV|delta keV|
|---|---|---:|---:|---:|---:|---:|
{table}

精确参数和全部 F 表达式见 amplitudes.json；连续 F 使用已声明的有限多项式，不是无限函数搜索。

## 一个实际振幅的跨自旋对应测试

主表是原定两轮 DE 的结果。随后另构造了 **一个**明确的 vector covariant：核子 pseudoscalar bilinear 乘 epsilon(eps_out*,eps_in,k,l)，按方法说明中的 H_- 组合施加正反通道共轭关系；质量、delta、pn 比沿用已保留的 Dirac X_A N_P 候选，只重新拟合总体强度和相同背景 nuisance。它的理论卡完整保存在 amplitudes.json 最后一项与项目内 benchmarks/three_spin_partner_v1_20261017/candidate/candidate.json，完整匹配、分波、核响应、探测器与似然都独立重跑，未借用 Dirac 分数。

得到 vector **q={pb['q']:.8f}**，质量 {pb['candidate']['mass_GeV']:.6f} GeV，delta={pb['candidate']['delta_keV']:.6f} keV；与 Dirac 的领先 NR 归一化探测器模板误差 {partner['detector_shape_error']:.4g}，real-vector even 投影的模板误差 {partner['real_projected_shape_error']:.4g}。这一个候选没有偷偷并入 DE 主表；它说明 vector 并非只能停留在旧菜单的 q=8.415，而有限搜索菜单/初始化会影响表面排序。对应的是相同近似内的预测，不是两个完整相对论理论完全等同，也不是官方数据的自旋测量。

## 实际补了什么

- 共享任意自旋到 rank 2 的五类单核子流响应，保留复数 p/n 干涉；vector 新增 TA/TV 对称极化电流。
- 一般局域矢量收缩已有独立于命名菜单的 leading NR 匹配器，带缩放、独立点及完整物理矩阵检查。
- 实矢量增加明确 crossing 投影及 elastic/transition 系数关联；仅写 real 系数不算自共轭约束。
- 矢量外态支持声明的 scalar t pole 与双标量 self-energy bubble；保留 tree-loop 干涉，检查 cut/dispersion/微扰范围。
- Dirac 连续搜索补入 regular TT/VA，保留此前结构；scalar 已验证 SPVA 搜索与其他自旋用同一实验条件重跑。

## 运行与验证

- 两轮、18 个 DE cell、{summary['DE_objective_calls']} 次目标函数调用；其中 {stat['scored_screens']} 次成功预评分，{stat['unscored_screens']} 次明确不评分。
- 执行重排的中断与重试另有 {summary.get('interrupted_diagnostic_attempts',0)} 次目标函数预约；合计 {summary.get('physical_objective_attempts',summary['DE_objective_calls'])} 次预约／尝试，不等于同等次数完成的物理评估。这些中断诊断未加入最终排名，原目录保留；见合并运行目录中的 interruption_accounting.json。
- {summary['full_audits']} 次完整候选/控制检查，{summary['nuisance_profile_starts']} 次 nuisance 起点尝试；这些计数均不等于独立理论数。
- 控制卡共 {len(controls)} 个：{stat['control_statuses']}。控制只优化归一化与背景 nuisance，不冒充全参数搜索。
- 真实 API 调用 0，toys 0；三起点复核最大 q 差 {summary['maximum_recheck_q_spread']:.4g}。
- 正式 validator：{tests['passed']} 通过、{tests['failed']} 失败；另一次全量回归记录见日志。
- 独立 WimPyDD 响应实现：{ref['comparisons']} 次比较，最大相对误差 {ref['max_relative_error']:.4g}，预先容差 2e-10 + absolute 1e-18。
- 51 组完整振幅检查：Lorentz 最大误差 {phys['max_lorentz_error']:.4g}，量纲重缩放 {phys['max_dimension_rescaling_error']:.4g}，NR 物理网格 {phys['max_NR_error']:.4g}，缩放极限 {phys['max_scaled_NR_error']:.4g}。
- 共同 scalar pole/bubble 三自旋检查：{pole['rate_points']} 个率点，最大误差 {pole['max_rate_relative_error']:.4g}；另 {pole['cut_dispersion_checks']} 个 cut/dispersion 检查。

- 标量 loop 控制另做了 3 次明确的 tree-only 分波检查，最大拟合后树级界 {tree['maximum_fitted_tree_bound']:.4g}<0.5，未改变拟合。旧 scalar helper 的总幅值范数检查没有冒充完整逐阶 unitary 证明。
- 实粒子额外检查：{real['cases']} 例，包括 real scalar/vector 的 crossing-even/odd 非弹性通道及 Majorana SS/AA/SP；最大 inverse 误差 {real['max_inverse_error']:.4g}。

独立响应代码仍使用相同核结构资料，不是独立核多体/高能 Xe 校准。匹配容差是有限测试网格上的截断检查，不能当成整个核谱误差保证。

## 为什么不能按这个表判定自旋

五类单核子流响应的 rank-0 因子都为 1，rank-1 因子对 spin1/2、spin1 分别为 1/4、2/3。因此在响应层面，把 spin1/2 的 rank-1 系数乘 sqrt(3/8)，可以用 spin1 的相应子空间得到同样的核反冲响应；rank-0 子空间对三种自旋也可相同。{deg['comparisons']} 次随机复数系数核查的最大范数误差为 {deg['maximum_relative_norm_error']:.4g}。

这不保证任何重标定后的 NR 系数都有本轮有限维数内的完整 vector 振幅；没有据此复制候选分数。它说明小的搜索分数差不能直接成为自旋证据。DE 的预评分也与最终完整审核分开记录；只有后者进入保留历史和本表。

## 逐项覆盖和真实阻塞

coverage 审计每个有限槽位，spin0 14、spin1/2 714、spin1 3984；后两者含大量重复项与零项，不能用它们计算完成百分比。
全部逐项定义、匹配项、失败原因保存在 three_spin_coverage_final_20261017。可匹配槽位仍需通过实际参数点的完整审核才能评分。

1. **不是所有 36 个 generic 方向都已有核评分。** 五类单核子流/rank<=2 不是任意高阶速度的完整展开。
2. **一般 s 依赖和更高 intrinsic-velocity/two-body 流仍缺核矩阵元与对应匹配。** 不能靠提高 halo 积分阶数或取阈值值补齐。
3. **一致的自然氙 Phi/M 响应仍有输入缺口。** 当前混合库不允许强行拼接，另一套 GCN 库缺 Xe124/126。没有删除这些同位素来伪装闭合。
4. **大量接近零的 vector 收缩仍需精确代数 quotient。** 数值小不等于物理零；相关项保持 unresolved。
5. **实粒子与 loop 只完成声明的有限构造。** Majorana transition、任意 vector mediator、全部 triangle/box/vertex loops、任意 UV 完备性并未完成。
6. **LZ 仍为 approximate_recast。** 本轮没有补出合作组尚未提供的完整背景/响应。local/global p-values 仍为 null，不能给“DM 或某自旋已被发现”的结论。

最重要下一步是对已匹配且能评分的方向扩大独立物理验证与有预算的搜索，再考虑是否值得构建缺失核流。详细实现、集成、验证、阻塞分别见 capability_matrix.csv。

## 可执行复核命令

```sh
.venv/bin/python benchmarks/irreducible_reference_20261017.py --output benchmarks/irreducible_reference_next
```

运行目录为 dm_discovery；输出目录必须是尚不存在的新目录。它复核三种自旋的核响应，不重新拟合或改数据。

方法说明：docs/THREE_SPIN_EXTENSION_PHYSICS_20261017.md。
参考：[Gondolo et al.](https://arxiv.org/abs/2008.05120)，[Liang et al. PRD 111 095033](https://doi.org/10.1103/PhysRevD.111.095033)。
'''
 (out/'REPORT.md').write_text(report)
 print(json.dumps(stat,indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);p.add_argument('--run',type=Path,required=True);a=p.parse_args();run(a.output,a.run)
