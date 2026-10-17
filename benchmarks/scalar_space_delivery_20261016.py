"""Assemble only measured outcomes; never edit a search score or historical run."""
from pathlib import Path
import argparse,json,csv,collections,shutil
import numpy as np
from scalar_tree_bound_20261016 import bound
from scalar_contact_interval_20261016 import certificate as interval_certificate
from dm_discovery.scalar_space import ScalarSpace,supports
from dm_discovery.f_nuclear import write,sha
from dm_discovery.search import source_fingerprint
ROOT=Path(__file__).resolve().parents[1]

def load(path):return json.loads(path.read_text())
def csvwrite(path,rows):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)

def main():
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    folders={k:ROOT/'benchmarks'/v for k,v in dict(main='scalar_space_search_v1_20261016',
        controls='scalar_space_controls_v1_20261016',leaders='scalar_space_leaders_v1_20261016',O3='scalar_O3_search_v1_20261016',
        O3_background='scalar_O3_background_v1_20261016',O3_JJ55='scalar_O3_jj55_comparison_v1_20261016').items()}
    summaries={k:load(v/'summary.json') for k,v in folders.items()}
    out=a.output;out.mkdir(parents=True,exist_ok=False);results=load(folders['main']/'results.json');rows=[]
    (out/'runners').mkdir()
    runner_manifest=[]
    for source in sorted((ROOT/'benchmarks').glob('scalar_*20261016.py')):
        shutil.copyfile(source,out/'runners'/source.name)
        runner_manifest.append(dict(path=str(source.relative_to(ROOT)),sha256=sha(source),copy='runners/'+source.name))
    write(out/'runner_manifest.json',runner_manifest)
    for item in results:
        r=item['best'] or {};c=r.get('candidate',{})
        rows.append(dict(key=item['key'],branch=item['branch'],support='+'.join(item['support']),DE_calls=item['DE_calls'],
            valid_screens=item['valid_screens'],status=r.get('status','unscored'),q=r.get('q'),reward=r.get('reward'),
            mass_GeV=c.get('mass_GeV'),delta_keV=c.get('delta_keV'),DE_converged=item['DE_converged'],
            global_optimum_certified=False,reason=r.get('reason','')))
    csvwrite(out/'search_results.csv',rows)
    first=[r for r in rows if r['key'].startswith('round1/')]
    assert len(first)==45 and len({(r['branch'],r['support']) for r in first})==45
    # Mathematical inclusion of a searched sub-support supplies a feasible
    # lower bound, not a new fit or proof that the finite DE run converged.
    known_controls=[]
    for control in load(folders['controls']/'fixed_candidates.json'):
        r=control['result']
        known_controls.append(dict(key='controls/'+control['label'],branch=r['branch'],support='+'.join(r['support']),q=r['q']))
    nested=[]
    for row in first:
        S=set(row['support'].split('+'));children=[r for r in rows+known_controls if r['branch']==row['branch'] and set(r['support'].split('+'))<=S and r['q'] is not None]
        child=max(children,key=lambda r:r['q']) if children else None
        nested.append(dict(branch=row['branch'],support=row['support'],measured_cell_q=row['q'],
           already_feasible_subsupport_q=child['q'] if child else None,subsupport_source=child['key'] if child else '',
           finite_search_gap=max(0.,child['q']-row['q']) if child and row['q'] is not None else None,
           interpretation='embedding zero extra coefficients; not a new fit or adjusted ranking'))
    csvwrite(out/'nested_feasible_bounds.csv',nested)
    ledger={};bounds_rows=[];interval_rows=[];(out/'interval_certificates').mkdir()
    for name,path in folders.items():
        trials=[loadline for f in path.rglob('*trials.jsonl') for line in f.read_text().splitlines() if (loadline:=json.loads(line))]
        profiles=[json.loads(x) for x in (path/'profiles.jsonl').read_text().splitlines()]
        reason=collections.Counter(r.get('reason','') for r in trials if r.get('q') is None)
        ledger[name]=dict(DE_calls=len(trials),scored_screens=sum(r.get('q') is not None for r in trials),
            profile_starts=len(profiles),failed_profile_starts=sum(not r['converged'] for r in profiles),
            profile_objective_calls=sum(r['calls'] for r in profiles),full_audits=summaries[name]['full_audits'],
            failure_reasons=dict(reason),real_API_calls=0,toys=0)
        for f in path.rglob('result.json'):
            r=load(f)
            if r.get('candidate') and r.get('q') is not None:
                b=bound(ScalarSpace.model_validate(r['candidate']),r['coefficient_GeV_minus2'])
                if r['fitted_partial_wave']>b['upper']*(1+1e-8):raise AssertionError('Analytic norm upper bound failed numerical cross-check')
                bounds_rows.append(dict(result=str(f.relative_to(ROOT)),status=b['status'],upper=b['upper'],sampled_partial_wave=r['fitted_partial_wave'],criterion=.5))
                interval=interval_certificate(ScalarSpace.model_validate(r['candidate']),r['coefficient_GeV_minus2'])
                ident=f'{len(interval_rows):03d}';write(out/'interval_certificates'/(ident+'.json'),interval)
                interval_rows.append(dict(result=str(f.relative_to(ROOT)),status=interval['status'],upper=interval['upper'],largest_checked_midpoint=interval['largest_checked_midpoint'],criterion=.5,evidence='interval_certificates/'+ident+'.json'))
    totals={k:sum(v[k] for v in ledger.values()) for k in ('DE_calls','scored_screens','profile_starts','failed_profile_starts','profile_objective_calls','full_audits','real_API_calls','toys')}
    assert totals['DE_calls']<=1000 and totals['full_audits']<=60
    csvwrite(out/'contact_tree_bounds.csv',bounds_rows);csvwrite(out/'contact_interval_bounds.csv',interval_rows);write(out/'ledger.json',dict(by_run=ledger,total=totals))
    capabilities=[
      ('generic_scalar_basis','implemented','free_amplitude_and_scored_subset','exact_and_numeric','4 generic on-shell directions; p/n, elastic and transitions','scalar_space.py:regular_matrices; reduction','scalar_space_certificate_v5_20261016','fixed scalar+single-nucleon external states only','P0'),
      ('local_contacts_D8','implemented','partial_nuclear_integration','exact_Clifford_quotient','12 independent coefficients/N; 14 regular slots; all 1,x,y dressings','scalar_space.py:contact_slots; ScalarSpace','scalar_space_certificate_v5_20261016/clifford_certificate.json','generic s dressing lacks full intrinsic-velocity nuclear currents','P1'),
      ('real_scalar_species','implemented','not_separately_exhaustively_searched','crossing_and_inverse_tests','diagonal real:6/N; distinct real transitions include imaginary crossing-odd coefficients','scalar_space.py:ScalarSpace.valid','tests/test_scalar_space.py','real s/u pole crossing closure and arbitrary multi-state S matrix missing','P1'),
      ('t_scalar_vector_poles','implemented_subset','available_free_and_t_only_NR','residue_NR_inverse_tests','massive scalar/vector poles; vector longitudinal term','scalar_space.py:ScalarExchange','tests/test_scalar_space.py','Pauli/EDM vertices, massless/long-range and higher mediator spins not enumerated','P2'),
      ('s_u_fermion_poles','implemented_subset','free_amplitude_only','spin_sum_residue_and_inverse_tests','declared real endpoint vertices; diagonal positivity/Hermiticity enforced','scalar_space.py:ScalarExchange; ScalarSpace.valid','tests/test_scalar_space.py','crossed nuclear embedding and real-scalar pole closure missing','P2'),
      ('loops','implemented_subset','restricted_t_self_energy_rate','cut_dispersion_fixed_order_checks','one XY scalar bubble insertion, fixed subtraction, no loop squared','scalar_space.py; f_loops.py','scalar_space_review_v2_20261016','generic triangle/box/vertex and renormalization closure missing','P2'),
      ('O1_O7_O10_LZ','implemented','main_search','matching_folding_profile_checks','all15 SPVA supports times3 branches; independent p/n t polynomials and transition phases','scalar_search.py','scalar_space_search_v1_20261016','bounded DE is not global optimization; high-q nuclear model uncertain','P1'),
      ('O3_scalar_NR','implemented','free_nucleon_and_restricted_GCN_pilot','exact_matrix_NR_and_external_nuclear_check','DA local generator; consistent GCN all open Xe isotopes','scalar_space.py; benchmarks/scalar_closed_xe_20261016.py','scalar_nuclear_feasibility_v2_20261016; scalar_O3_search_v1_20261016','open Xe124/126 still lack response input; pilot not universal backend','P1'),
      ('general_s_high_velocity','free_amplitude_implemented','nuclear_scoring_blocked','local_algebra_only','all allowed y dressings and DT free matrices','scalar_space.py:compile_space','tests/test_scalar_space.py','intrinsic velocity and higher nuclear many-body responses','P1'),
      ('unitarity','necessary_checks_implemented','finalist_gate_and_extra_contact_bound','quadrature_inverse_reconstruction; interval_contact_partial_waves','finite sampled energies plus interval bound for all retained D<=8 contact blocks over1–100 MeV','scalar_space.py:unitarity_check; benchmarks/scalar_contact_interval_20261016.py','contact_interval_bounds.csv; contact_tree_bounds.csv','no all-order full coupled-channel certificate; an unresolved upper bound is inconclusive','P1'),
      ('search_completeness','discrete_support_enumeration','bounded_DE','45_cells_and_separate_restarts','declared finite scored subsets only','benchmarks/scalar_space_search_20261016.py','search_results.csv; nested_feasible_bounds.csv','continuous convergence, full D8 nuclear coverage and pole/loop searches incomplete','P1'),
      ('LZ_likelihood','approximate_recast','shared_frozen_primary','controls_and_joint_SM_reprofiles','all5 current samples, original events/background/detector inputs','spin_comparison.py:FrozenExperiment','scalar_space_controls_v1_20261016; scalar_space_leaders_v1_20261016','official ER/EC tails and high-energy response not fully published/validated locally','P1'),
      ('other_final_states','out_of_scope','not_scored','not_claimed','this round is scalar-nucleon nuclear scattering','docs/SCALAR_THEORY_SPACE_20261016.md','scope_document','DM-electron, absorption, emission, arbitrary additional species require separate amplitudes/responses','P2')]
    keys=['capability','implementation_status','integration_status','validation_status','supported_scope','source','evidence','remaining_blocker','priority']
    csvwrite(out/'capability_matrix.csv',[dict(zip(keys,r)) for r in capabilities])
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    labels=['+'.join(s) for s in supports()];branches=['elastic','endothermic','exothermic'];grid=np.full((15,3),np.nan)
    for i,s in enumerate(labels):
        for j,b in enumerate(branches):
            rr=[r['q'] for r in rows if r['support']==s and r['branch']==b and r['q'] is not None]
            if rr:grid[i,j]=max(rr)
    fig,ax=plt.subplots(figsize=(7.8,7.5));im=ax.imshow(grid,cmap='Blues',vmin=0,vmax=max(9.,np.nanmax(grid)),aspect='auto')
    ax.set_xticks(range(3),['Elastic','Endothermic','Exothermic']);ax.set_yticks(range(15),labels)
    for i in range(15):
        for j in range(3):
            v=grid[i,j];ax.text(j,i,'unscored' if np.isnan(v) else f'{v:.2f}',ha='center',va='center',color='white' if v>5 else '#183042',fontsize=10)
    ax.set_title('Spin-0 DM contact search: tested combinations',loc='left',pad=14)
    ax.set_ylabel('Active nucleon bilinears')
    fig.colorbar(im,ax=ax,label=r'$q=2\,\Delta\log\mathrm{Lik}$')
    fig.text(.13,.025,'Frozen LZ approximate recast · bounded DE · no global optimum or significance claim',fontsize=8)
    fig.tight_layout(rect=[0,.04,1,1]);fig.savefig(out/'support_search.png',dpi=180);fig.savefig(out/'support_search.pdf');plt.close(fig)
    summary=dict(status='assembled',runner_sha256=sha(Path(__file__)),current_source_hash=source_fingerprint(ROOT),validation=load(ROOT/'logs/validation_summary.json'),
        search_source_hash=summaries['main']['source_hash'],event_hash=summaries['main']['event_hash'],dataset_hash=summaries['main']['dataset_hash'],
        inference_tier='approximate_recast',global_pvalue=None,local_pvalue=None,counts=totals,
        baseline_discrete_cells=45,main_completed_runs=len(rows),O3_completed_runs=len(load(folders['O3']/'results.json')),
        cells_with_demonstrated_optimizer_gap=sum(r['finite_search_gap'] is not None and r['finite_search_gap']>1e-4 for r in nested),
        uniform_tree_bound_passed=sum(r['status']=='sufficient_tree_bound_passed' for r in bounds_rows),uniform_tree_bound_total=len(bounds_rows),
        interval_tree_bound_passed=sum(r['status']=='retained_tree_block_interval_bound_passed' for r in interval_rows),interval_tree_bound_total=len(interval_rows),
        interval_bound_inconclusive=sum(r['status']=='inconclusive_interval_bound' for r in interval_rows),
        interval_checked_violations=sum(r['status']=='sampled_tree_block_violation' for r in interval_rows),
        complete_scalar_theory=False,complete_D8_nuclear_search=False,complete_continuous_optimization=False)
    write(out/'summary.json',summary);print(json.dumps(summary,indent=2))
    # The report is derived from stored fits; no archived fit/ranking is edited.
    leaders=load(folders['leaders']/'fixed_candidates.json');pilot=load(folders['O3']/'results.json')
    text=[r'''# Spin-0 有限理论空间、搜索与验证 — 2026-10-16

本轮补齐了一个明确截断下的标量局域振幅构造，扩大了实际搜索，并单独打通了
此前缺失的自旋轨道 O3 在一个受限氙响应区域的计算。
**不能称为“所有 spin-0 理论及全部连续参数都已完备搜索”。**
完整的生成空间、核评分范围和实际优化预算分别列在 capability_matrix.csv。

| 项目 | 本轮状态 | 边界 |
|---|---|---|
| 一般标量–核子自旋结构 | 完成四方向构造与验证 | 固定 massive scalar + 单核子外态 |
| 局域 contact，核子级 d_op<=8 | 有明确覆盖与精确代数证据 | 每个核子12个独立系数，非 SMEFT/任意 UV 完备性 |
| 实/复标量、弹性、吸热、放热 | 已实现相应共轭与 crossing 规则 | 不包含任意多暗态的完整耦合 S 矩阵 |
| massive t 标量/矢量、s/u 费米子交换 | 有限构造已实现 | 不是全部三点顶点、mediator 自旋或 massless 长程情形 |
| loop | 一个受约束 XY bubble 插入已实现 | triangle、box、vertex 和一般重整化闭合未完成 |
| 全 d<=8 的 LZ 核评分 | 未完成 | 一般 s 依赖仍缺高阶/内禀速度核流；开放 Xe124/126 缺核响应 |
| 离散组合覆盖 | 主评分子空间45格已逐一处理 | 有限 DE 不等于连续参数全局极值证明 |
| O3 核评分与搜索 | 受限 GCN pilot 完成 | 只在缺失同位素严格关闭时；两轮纯 DA，未搜全 DA 混合组合 |

## 理论空间具体是什么

仍然使用

\[
\mathcal M_N=\sum_{a=S,P,V,A}F_a^N(s,t)\,\mathcal A_a,
\qquad N=p,n.
\]

四个方向分别是核子 S/P/V/A 双线性；标量外腿没有暗费米子双线性。
我们的归一化取 A=(m_sum GammaS,m_sum GammaP,k.GammaV,k.GammaA)，
所以 [A]=2、[F]=-2、[M]=0。P 在这里指核子赝标量结构，不能据此给 DM 命名。
本轮 contact 截断等价于

\[
F_a^N=C\,[a_a^N+b_a^N x+c_a^N y],\quad
x=-t/\Lambda_{\rm ref}^2,\quad y=(s-u)/\Lambda_{\rm ref}^2.
\]

Lambda_ref=0.25 GeV 是计算坐标尺度，不是新物理 cutoff。
每个核子12个局域系数；一般跃迁允许复数，并关联反过程。
对角实标量施加 crossing 后为6个系数/核子。
无默认 P/C/CP 假设，没有 K<=3 截断。形式上的覆盖针对固定正外态质量；
本轮软件/搜索参数域500–5000 GeV、delta在±400 keV内，这是研究范围而非标量质量禁区。

证明从完整 Clifford 成分与可用动量张量出发，包含全部六种两动量 tensor/dual
约化，以及 DV/DA/DT 的精确恒等式；14个规则构造槽的符号秩为12。
特殊角度与低速区使用规则矩阵求值，避免巨大项相消。
依据及归一化见 SCALAR_THEORY_SPACE_20261016.md 和
[Del Nobile (2018), Sec. III A](https://arxiv.org/html/1806.01291v2)。

一个新增方向的具体例子是

\[
F_S=C\frac{2m_N(s-u)}{m_{\rm sum}\Lambda_{\rm ref}^2},\qquad
F_V=-C\frac{4m_N^2-t}{\Lambda_{\rm ref}^2},\qquad F_P=F_A=0.
\]

两项共同组成规则的 DA 振幅，领先匹配到 O3。其固定相关性来自精确代数；
DA 是稳定构造坐标，不把整个搜索菜单限制为这个例子。
一般 y dressing、DT 可以生成完整自由自旋矩阵，但不能据此声称核评分已完成。

## 搜索与拟合结果

主搜索固定原有事件、背景、halo、探测器和 Helm/奇氙响应：
全部15种非空 S/P/V/A 支持组合 × 弹性/吸热/放热 =45格，
之后有第二种子和细化。每个方向的 p/n 常数、t斜率独立；跃迁允许相对复相位。
整体归一化和背景 nuisance 作 profile，其余连续参数用 DE。
reward=q-0.05×声明的 grammar 参数数；这是启发式搜索成本，不是 AIC、证据或概率。
以下是每个运动学分支实际找到、并在当前源版本重新复核的最大原始 q：

| 分支 | A 支持 | q | reward | m/GeV | delta/keV | science 信号数 | 区间树级块界 |
|---|---|---:|---:|---:|---:|---:|---|''']
    for row in leaders:
        r=row['result'];c=r['candidate']
        path=str((folders['leaders']/row['label']/'result.json').relative_to(ROOT))
        interval_status=next(x['status'] for x in interval_rows if x['result']==path)
        status_label={'retained_tree_block_interval_bound_passed':'通过充分界','inconclusive_interval_bound':'尚未认证','sampled_tree_block_violation':'发现违反'}[interval_status]
        text.append(f"| {r['branch']} | {'+'.join(r['support'])} | {r['q']:.6f} | {r['reward']:.6f} | {c['mass_GeV']:.3f} | {c['delta_keV']:.3f} | {r['selected_signal_count']:.6f} | {status_label} |")
    text.append('''
更大的支持组合包含较小组合，因此其真正最优 q 不应更低。
本次有限 DE 在若干格没有达到已知子空间的可行 q；这些差值逐一保存在
nested_feasible_bounds.csv，其中也纳入本轮重算通过的旧 P/A 控制点。
这是直接的优化不完备证据，不能把表格当全局排名。

O3 使用另一套一致的 GCN 核响应，单独列出，不能直接混入上述核模型的排名。
缺失的 Xe124/126 只有在精确两体阈值高于 halo 最大速度时才允许贡献为零；
任何开放的缺失同位素都会阻塞预测。两次有限 DE 只搜索纯 DA 的质量、分裂、
p/n 比与相位，并没有完成所有 DA 混合项搜索：

| O3 种子轮次 | q（GCN） | m/GeV | delta/keV | C/GeV^-2 | q（joint_SM） | q（JJ55，固定理论） |
|---|---:|---:|---:|---:|---:|---:|''')
    bg=load(folders['O3_background']/'results.json');jj=load(folders['O3_JJ55']/'results.json')
    for i,row in enumerate(pilot):
        r=row['best'];c=r['candidate'];text.append(f"| {row['round']} | {r['q']:.6f} | {c['mass_GeV']:.3f} | {c['delta_keV']:.3f} | {r['coefficient_GeV_minus2']:.7g} | {bg[i]['review']['q']:.6f} | {jj[i]['JJ55']['q']:.6f} |")
    text.append('''
两轮质量都留在1 TeV初始锚点附近，不能据此报质量测量或置信区间。
第二轮候选约98.1%的已选择信号来自 Xe136；它利用自旋轨道响应，即使该核总自旋为0。
换 JJ55 后 q 变化小于0.002，归一化变化约2%–3%；这只是核模型对照，不能当核误差包络。
旧 P/A 控制点在原响应下重算 q 保持8.315972/8.415254；在统一 GCN bank 下分别
8.315971/8.415253。原始事件与背景没有因新增通道而变化。

## 验证证据与修复

- 当前源的完整测试813通过、0失败。精确代数证据与单测总数分开。
- 全自旋坐标约化最大 backward error 3.94e-13；独立 Dirac trace 最大相对差3.69e-15。
- 全量纲缩放核对最大误差3.44e-16；固定微扰阶 loop 率线性检验2.94e-16。
- scaled NR 最大相对余项2.04e-5（预设1e-4）；所测实际自由核子点最大约2.76%
  （预设10%）。不是核多体精度或整个运动学连续域的误差证书。
- O3 和全部四种标量 NR 响应及干涉的294个外部程序比值检查，最大差3.08e-11，
  容差2e-4。共享核密度模型，未将其称为实验验证。
- 第一次核对出现1.6%差异，原因是 dmscatter 默认 lowered Maxwellian，主项目
  使用 truncated Maxwellian。独立核对匹配各自 halo 后通过；LZ主搜索 halo没有改。
- GCN/JJ55 每套350个核响应插值检查通过；高q核多体误差仍未被校准。
- 新增解析角投影与独立角积分的126次比较最大差2.49e-13；D<=8 contact 的
  J>=5/2 残量最大6.46e-16。只有 J=1/2,3/2 需要计算。
- 主评分仍用声明的有限能量树级部分波界。另有保守全J范数上界，以及保留
  候选的40位区间算术检查，覆盖1–100 MeV CM动能连续区间。它们不证明完整
  耦合S矩阵或高阶unitarity。保守上界过松只标inconclusive，不当作排除。
- 新解析投影的第一次辅助实现遗漏了反向核子动量的 helicity 相位，已修复；
  原有角积分和历史物理结果没有因此改动。所有失败版本保留。
- 对角费米子 pole 的两个顶点必须相同且满足 Hermiticity，残数的耦合范数非负；
  本轮补了这项拒绝规则。原contact扫描保留0.14.0源快照，当前0.14.1重新复核。
- 一个joint_SM profile在原KKT门槛附近停滞，保留失败记录后更换初始化重拟合，
  门槛仍为5e-5；没有修改观测或放松通过条件。

完整逐点文件、profile日志、初始种群、失败原因、振幅卡、数据hash及源快照均保留。
''')
    text.append('实际运行计数（内部积分函数调用未逐次计数，不伪报为独立物理理论数）：\n\n```json\n'+json.dumps(totals,ensure_ascii=False,indent=2)+'\n```\n')
    text.append(f"已找到优化不完备反例的基线格数：{summary['cells_with_demonstrated_optimizer_gap']}。原始源hash：`{summary['search_source_hash']}`；当前源hash：`{summary['current_source_hash']}`。\n")
    text.append(f"保留结果的连续能区间树级部分波块检验：{summary['interval_tree_bound_passed']}/{summary['interval_tree_bound_total']} 通过充分上界；各结果单独保存在 contact_interval_bounds.csv 和 interval_certificates/。结果包含不同核模型/复核的重复物理候选，不能将此计数当作独立理论数。\n")
    text.append(f"区间上界未能认证：{summary['interval_bound_inconclusive']}；在检查点实际发现必要界违反：{summary['interval_checked_violations']}。前者不等于违反；后者若出现，原始拟合记录仍保留，但不能作为该声明能区内通过物理门槛的结果。状态分类以一个通过点、一个过松界例子和一个实际超界点分别验证（scalar_interval_status_v2_20261016）。\n")
    text.append('''
## 当前能说与不能说

可以说：已建立核子级 d<=8 标量局域振幅的完整有限构造；更一般的标量相互作用
能产生此前没纳入评分的核响应，且受限 O3 候选能在当前近似 LZ likelihood 中
获得与此前候选相近的拟合改善。

不能说：全部 F、全部 pole/loop、全部核反冲理论或连续参数已搜完；不能由这些
q 宣称新物理、确定DM粒子或自旋，也不能把未评分的机制当作排除。
本轮使用全部5个现有样本（science1710、prompt66、delayed55、AC3、MSSI25），
仍属 approximate_recast；官方极端ER/EC尾部与高能响应缺口没有消失。
这里的 q 来自这5个 LZ 样本，不是 LZ、XENON、CMS、Fermi 等全部实验的联合 q。
本轮没有由核子振幅直接外推未声明的湮灭或高能生产通道。
local_pvalue=global_pvalue=null。旧toy校准不适用于新增搜索，真实API调用为0。

下一项实质工作是完成有限 d<=8 空间的核嵌入：一般 s 依赖的内禀速度核流，
开放 Xe124/126 的一致响应，以及 DA 与其他方向的联合搜索。后者已有受限评分
接口，前两项仍需要物理推导/核输入；增加随机尝试次数不能补足它们。

复核理论与当前全部测试：

```bash
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
.venv/bin/python -m dm_discovery validate --config configs/validation.yaml
.venv/bin/python benchmarks/scalar_space_certificate_20261016.py --output benchmarks/scalar_space_certificate_next
```

本轮产物目录：benchmarks/scalar_space_delivery_20261016。
详细理论定义：docs/SCALAR_THEORY_SPACE_20261016.md。
目标与范围：docs/SPIN_ZERO_COMPLETION_GOALS_20261016.md。
''')
    (ROOT/'docs/SPIN_ZERO_COMPLETION_REPORT_20261016.md').write_text('\n'.join(text))
if __name__=='__main__':main()
