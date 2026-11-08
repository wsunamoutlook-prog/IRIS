"""Generate an evidence-linked ranking MD; never edit historical scores."""
import argparse
from collections import Counter
from pathlib import Path
import json
import hashlib
import math
from dm_discovery.f_grammar import FCandidate
from dm_discovery.local_contact_space import tensor_id
from dm_discovery.schemas import digest


def num(x):
    return format(float(x),'.11g')


def coefficients(b):
    vals=[]
    for n in ('proton','neutron'):
        p=getattr(b,n).polynomial()
        assert set(p)<= {(0,0),(1,0)}
        vals.extend([p.get((0,0),0.),p.get((1,0),0.)])
    return vals


def tensor_tex(t):
    """Render the exact stored metric/epsilon slot contraction convention."""
    from dm_discovery.amplitude_space import RANK
    n=RANK[t.left]+RANK[t.right]+len(t.momenta)
    names=iter([r'\mu',r'\nu',r'\rho',r'\sigma',r'\lambda',r'\tau'])
    index={}
    for i,j in t.pairs:
        s=next(names);index[i]=(s,'^');index[j]=(s,'_')
    for i in t.epsilon:index[i]=(next(names),'^')
    assert set(index)==set(range(n))
    def obj(base,slots):
        upper=''.join(index[i][0] for i in slots if index[i][1]=='^')
        lower=''.join(index[i][0] for i in slots if index[i][1]=='_')
        return '{'+base+'}'+('^{'+upper+'}' if upper else '')+('_{'+lower+'}' if lower else '')
    a=RANK[t.left];b=RANK[t.right]
    pieces=[obj(t.left+r'_{\chi}',range(a)),obj(t.right+'_{N}',range(a,a+b))]
    pieces += [obj(k,[a+b+i]) for i,k in enumerate(t.momenta)]
    if t.epsilon:pieces.insert(0,r'\epsilon_{'+''.join(index[i][0] for i in t.epsilon)+'}')
    nq=t.momenta.count('q')
    if nq:pieces.insert(0,'i' if nq==1 else 'i^{'+str(nq)+'}')
    expr=' '.join(pieces)
    if t.momenta:expr=r'\frac{'+expr+r'}{\Lambda_{\rm ref}^{'+str(len(t.momenta))+'}}'
    return expr


def group_key(c):
    terms=sorted((tensor_id(b.contact),tuple(sorted(b.proton.polynomial())),tuple(sorted(b.neutron.polynomial()))) for b in c.blocks)
    return digest(dict(branch='elastic' if c.delta_keV==0 else 'endo' if c.delta_keV>0 else 'exo',terms=terms))


def main():
    p=argparse.ArgumentParser();p.add_argument('--snapshot',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    assert not a.output.exists(),'Do not replace a historical ranking; create/archive a dated snapshot first'
    raw=a.snapshot.read_bytes();snapshot=json.loads(raw);groups={};arm_best={};counts={}
    contract=next(iter(snapshot['runs'].values()))
    sh=contract['contract']['source_hash'];data=contract['experiment']['dataset_hash'];bg=contract['experiment']['background_hash']
    for arm,run in snapshot['runs'].items():
        assert run['contract']['source_hash']==sh
        assert run['experiment']['dataset_hash']==data and run['experiment']['background_hash']==bg
        counts[arm]=dict(committed_rounds=run['completed_rounds'],scored_rounds=sum(bool(r['winners']) for r in run['rounds']))
        winners=[]
        for row in run['rounds']:
            for selected_by,v in row['winners'].items():
                c=FCandidate.model_validate(v['card']);assert c.species=='Dirac' and not c.exchanges
                assert all(b.contact is not None for b in c.blocks)
                assert v['status']=='scored' and v['details']['inference_tier']=='approximate_recast'
                assert v['details']['global_pvalue'] is None
                assert math.isclose(v['reward'],v['q']-.05*v['complexity']['score'],abs_tol=1e-10)
                for b in c.blocks:coefficients(b)
                key=group_key(c);record=dict(model_id='M-'+key[:10],group_key=key,arm=arm,round=row['round'],
                    source_selected_by=selected_by,round_file=row['round_file'],round_sha256=row['round_sha256'],
                    card_identity=c.identity,**v)
                groups.setdefault(key,[]).append(record);winners.append(record)
        arm_best[arm]={m:max(winners,key=lambda r:r[m]) for m in ('q','reward')}
    rankings={}
    for metric in ('q','reward'):
        ordered=sorted((max(rs,key=lambda r:r[metric]) for rs in groups.values()),key=lambda r:r[metric],reverse=True)
        anchor=None;rank=0
        for i,r in enumerate(ordered):
            if anchor is None or anchor-r[metric]>1e-5:rank=i+1;anchor=r[metric]
            r=dict(r,rank=rank,metric=metric)
            rankings.setdefault(metric,[]).append(r)
    winner=rankings['q'][0];c=FCandidate.model_validate(winner['card']);d=winner['details']
    assert winner['arm']=='D' and winner['round']==14,'Update narrative if the formal winner changes'
    assert len(c.blocks)==25
    slots=sum(sum(v!=0 for v in coefficients(b)) for b in c.blocks)
    assert slots==60
    out=a.snapshot.parent
    artifact=dict(snapshot_utc=snapshot['snapshot_utc'],snapshot_sha256=hashlib.sha256(raw).hexdigest(),
        source_hash=sh,dataset_hash=data,background_hash=bg,evaluator_version=contract['contract']['evaluator_version'],
        inference_tier='approximate_recast',global_pvalue=None,counts=counts,representation_groups=len(groups),
        ranking_scope='Union of committed-round q/reward winners; not all points or independent physical models',
        grouping='branch + regular tensor IDs + nonzero polynomial monomials for each p/n; no general on-shell equivalence quotient',
        tie_tolerance=1e-5,arm_best=arm_best,rankings=rankings)
    def immutable_json(path,value):
        if path.exists():
            assert json.loads(path.read_text())==value,'Refuse to replace changed evidence: '+str(path)
        else:
            encoded=json.dumps(value,indent=2,allow_nan=False)
            with path.open('x') as f:f.write(encoded)
    immutable_json(out/'ranking.json',artifact)
    lines=[]
    def add(x=''):lines.append(x)
    def link(r,metric):return f"[{r['model_id']}](#model-{r['model_id'].lower()})" if r['model_id'] in detailed else r['model_id']
    detailed={r['model_id'] for r in rankings['q'][:10]+rankings['reward'][:5]}
    add('# AImplitude 当前模型 ranking（2026-10-24 快照）')
    add();add(f"快照时间：`{snapshot['snapshot_utc']}`。由保存结果自动生成，未手改分数。")
    add();add('**正式 A/B/C/D 搜索的当前最高 q：D 第 14 组，q = '+num(winner['q'])+'；它是拟合榜第一，不是 reward 榜第一，也不是已发现的粒子或全局最优证明。**')
    add();add('## 1. 排名范围、指标与来源')
    add();add('本榜只比较当前同 source、同数据、同背景的 A/B/C/D **spin-1/2 Dirac contact** 搜索。未把历史 spin-0/1、旧核响应版本或不同背景的分数混在一起。只使用已经提交完成的轮次；运行中轮次尚未返回的点不进入榜单。')
    add();add('| 组 | 已记录轮次 | 有可评分结果的轮次 | 最高 q | 最高 reward |')
    add('|---|---:|---:|---:|---:|')
    for arm,n in counts.items():add(f"| {arm} | {n['committed_rounds']} | {n['scored_rounds']} | {arm_best[arm]['q']['q']:.8f} | {arm_best[arm]['reward']['reward']:.8f} |")
    add();add('D 第 16 组含 49 个明确标记的中断参数槽，并非完整成功计算；不进入可评分候选。D 继续运行，A/B/C 已停，此文件是固定快照。')
    add();add(r'\[q=2(\log L_{\rm fit}-\log L_{\rm background}),\qquad R=q-0.05C_{\rm complexity}.\]')
    add();add('q 衡量当前近似 likelihood 的改善；reward 另加表示相关的复杂度偏好。复杂度不是独立物理参数数，也不是 AIC/BIC。物理门失败、缺核响应、数值失败和中断不赋有限 q，不当作被排除的物理模型。差值不超过 `1e-5` 的结果标作并列，不强行解释末位数字。')
    add();add(f"将各轮 q/reward 获选点按实际非零协变结构和 p/n 多项式支撑分组，得到 **{len(groups)} 个表示结构组**。这不是 {len(groups)} 个已证明互不等价的理论；没有完成全部 on-shell 商空间约化。本榜覆盖这些获选记录，不声称列全每个中间参数点。")
    add();add(f"- evaluator：`{artifact['evaluator_version']}`\n- source：`{sh}`\n- dataset：`{data}`\n- background：`{bg}`\n- inference tier：`approximate_recast`\n- `global_pvalue=null`；q≈9 不是 9σ。")
    add();add('原始快照与所有精确参数：[`cluster_snapshot.json`](benchmarks/model_ranking_20261024/cluster_snapshot.json)、[`ranking.json`](benchmarks/model_ranking_20261024/ranking.json)。JSON 保留全精度、原结果路径及 SHA-256，下面只为阅读进行舍入。')
    def table(metric,rows):
        add('| 排名 | 模型 ID | 来源 | q | reward | 项数 | m_in [GeV] | delta [keV] |')
        add('|---:|---|---|---:|---:|---:|---:|---:|')
        for r in rows:
            cc=r['card'];add(f"| {r['rank']} | {link(r,metric)} | {r['arm']} / {r['round']} | {r['q']:.8f} | {r['reward']:.8f} | {len(cc['blocks'])} | {num(cc['mass_GeV'])} | {num(cc['delta_keV'])} |")
    add();add('## 2. 正式搜索 q 排名：前十个表示组');add();table('q',rankings['q'][:10])
    add();add('## 3. 正式搜索 reward 排名：前十个表示组');add();table('reward',rankings['reward'][:10])
    dr=next(r for r in rankings['reward'] if r['group_key']==winner['group_key'])
    add();add(f"D-14 的表示组在 reward 榜排 **第 {dr['rank']}**。两张表各取该组对应指标最好的已保存参数点，故同一模型 ID 的质量、系数不一定相同。")
    add();add('## 4. 当前 q 第一名的全部主要参数')
    add();add('| 参数 | 数值／含义 |');add('|---|---|')
    params=[('spin / species','1/2；Dirac；两暗态吸热跃迁'),('过程',r'$\chi_a+N\to\chi_b+N,\ N=p,n$'),
        ('入射质量 m_a [GeV]',num(c.mass_GeV)),('质量分裂 delta [keV]',num(c.delta_keV)),
        ('出射质量 m_b [GeV]',num(c.mass_GeV+c.delta_keV*1e-6)),
        ('核子质量 m_N [GeV]','0.93891875434；p/n 共用质量，耦合分别取值'),
        ('Lambda_ref [GeV]',num(c.reference_GeV)+'；坐标归一化尺度，不是测得的 mediator 质量'),
        ('输入 g_ref [GeV^-2]',num(c.coefficient_GeV_minus2)),
        ('profiled 振幅倍数 kappa',num(d['amplitude_scale'])),
        ('拟合后公共 g_fit [GeV^-2]',num(c.coefficient_GeV_minus2*d['amplitude_scale'])),
        ('选区内信号期望事件数',num(d['selected_signal_count'])),
        ('F 非零系数槽',str(slots)+'；不是独立物理自由度计数'),
        ('入射暗态占比','1；conditional 假设，未由丰度／寿命计算推出'),
        ('Halo 密度 [GeV/cm^3]',num(c.halo.rho_GeV_cm3)),
        ('Halo 速度 [km/s]',f'v0={c.halo.v0_kms:g}, vesc={c.halo.vesc_kms:g}, vlab={c.halo.vlab_kms:g}；积分速度分布，非单一入射速度'),
        ('开放的 Xe 同位素',', '.join(str(i['A']) for i in d['isotopes'] if not i['closed'])),
        ('最大已检验拟合后 partial wave',num(d['fitted_partial_wave'])+'；有限能区／通道检查，不是完整 S-matrix 证明'),
        ('自由核子 matching 最大相对误差',num(d['matching_maximum_relative_error'])+'；不是核多体误差'),
        ('q / reward',f"{num(winner['q'])} / {num(winner['reward'])}"),
        ('复杂度 C',num(winner['complexity']['score'])+' = 25 + 0.5*60 + 1(mass) + 1(norm) + 1(delta)')]
    for k,v in params:add(f'| {k} | {v} |')
    add();add('该点是 D 第 14 组第 76 号参数索引的 `budget_fill` 随机补充点，不是 agent 记忆种子，也不是 DE 已收敛的极值。')
    add();add('## 5. 精确振幅约定与系数表')
    add();add(r'下列每个模型使用 $\bar uu=2m$，$g_{\mu\nu}=\mathrm{diag}(1,-1,-1,-1)$，$\epsilon_{0123}=+1$，$k=p_1+p_3$，$\ell=p_2+p_4$（表中记为 $l$），$q=p_1-p_3=p_4-p_2$，$x=-t/\Lambda_{\rm ref}^2$。')
    add();add(r'$S=\bar u\,u$，$P=\bar u\,i\gamma_5u$，$V^\mu=\bar u\gamma^\mu u$，$A^\mu=\bar u\gamma^\mu\gamma_5u$，$T^{\mu\nu}=\bar u\,\frac{i}{2}[\gamma^\mu,\gamma^\nu]u$；下标 $\chi,N$ 指明外线。每个 $q$ 因子按代码的 Hermitian 约定附带一个 $i$，表中显式保留。')
    add();add(r'暗线双线性具体为 $\bar u_b(p_3)\Gamma u_a(p_1)$，核子线为 $\bar u_N(p_4)\Gamma u_N(p_2)$；表中的上下洛伦兹指标按上述度规收缩。')
    add();add(r'\[\mathcal M_N=\kappa_{\rm fit}g_{\rm ref}\sum_{\alpha=1}^{K}(c_{\alpha0}^{N}+c_{\alpha1}^{N}x)\,\mathcal C_\alpha.\]')
    add();add(r'表中 $\mathcal C_\alpha$ 已包含 $\Lambda_{\rm ref}^{-n_{\rm mom}}$，所以每项 $[\mathcal C_\alpha]=2$，$[g_{\rm ref}]=-2$，完整振幅维数为 0。系数表中的四列都是无量纲数。零就是零；非弹性是暗态改变，核子外线仍为同一种 $N$。')
    add();add('这组 F 只含 contact 常数／一次 x 多项式，无 s dressing、无 physical pole、无 loop。统一的公共幅度由 likelihood profile 决定；不能把 60 个存储系数与公共幅度直接相加，当成 61 个独立可辨识耦合。')
    seen=set()
    for r in rankings['q'][:10]+rankings['reward'][:5]:
        if r['model_id'] in seen:continue
        seen.add(r['model_id']);cc=FCandidate.model_validate(r['card']);dd=r['details']
        add();add(f"<a id=\"model-{r['model_id'].lower()}\"></a>")
        add(f"### {r['model_id']}：{r['arm']} 第 {r['round']} 组，{len(cc.blocks)} 项")
        add();add(f"下面是该条记录的参数（来源指标 `{r['metric']}`）：q={num(r['q'])}，reward={num(r['reward'])}；m={num(cc.mass_GeV)} GeV，delta={num(cc.delta_keV)} keV，Lambda_ref={num(cc.reference_GeV)} GeV，g_ref={num(cc.coefficient_GeV_minus2)} GeV^-2，kappa_fit={num(dd['amplitude_scale'])}，g_fit={num(cc.coefficient_GeV_minus2*dd['amplitude_scale'])} GeV^-2，选区信号={num(dd['selected_signal_count'])}。")
        add();add('| alpha | 局域构造 C_alpha（精确收缩） | c_p0 | c_p1 | c_n0 | c_n1 |')
        add('|---:|---|---:|---:|---:|---:|')
        for j,b in enumerate(cc.blocks,1):add('| '+str(j)+' | $'+tensor_tex(b.contact)+'$ | '+' | '.join(num(v) for v in coefficients(b))+' |')
    add();add('## 6. 为什么 16 个通用自旋方向可以出现 25 项？')
    add();add(r'**16 数的是 generic 自旋结构方向；25 数的是这里实际使用的局域接触构造项，两者不是同一计数。** 对固定四个可区分 spin-1/2 外腿，在一般非退化运动学下，逐自旋振幅矩阵有 $2\times2\times2\times2=16$ 个分量。选取完整坐标可写 $\mathcal M_N=\sum_{a=1}^{16}F_a^N(s,t)\mathcal A_a$。')
    add();add(r'为了直接保证局域构造、避免在阈值处使用病态坐标，当前 evaluator 计算的是 $\sum_\alpha G_\alpha^N\mathcal C_alpha$。除 $SS,VV$ 等项，还有不同的动量插入、张量与 epsilon 收缩。同一个 generic 自旋方向可以收到多个构造项的贡献：')
    add();add(r'\[\mathcal C_\alpha=\sum_{a=1}^{16}R_{a\alpha}(s,t)\mathcal A_a,\qquad F_a^N=\kappa_{\rm fit}g_{\rm ref}\sum_{\alpha=1}^{25}R_{a\alpha}(s,t)(c_{\alpha0}^N+c_{\alpha1}^Nx).\]')
    add();add('这保持 amplitude-first，没有先假设 Lagrangian。上式的 R 是表示转换，不是 25 个独立新方向；数值计算在坏坐标附近使用规则的 C 直接求完整逐自旋振幅，而不强行反演 R。')
    add();add('还必须区分：允许任意标量函数时的 16 维自旋空间，与固定局域性／动量阶数下的多项式生成空间。后者可以有超过 16 个系数构造，不能因为项数大于 16 就判为错误；同时，本项目只做了已明确实现的 Dirac/Gordon、反对称和动量恒等式约化，尚未完成全部 Schouten/Fierz/on-shell 冗余约化。因此这 25 项既不能称为 25 个独立 basis，也不能未经证明就说恰好代表 25 个独立相互作用。')
    add();add('当前 25 项的直接来源：D 对该吸热分支目录中的 **39 个允许构造**，逐项以 **1/2 概率开启**；第 14 组恰好抽中 25 个，并不是事先固定必须有 25 项。允许构造不等于任意参数点都通过核响应、matching 和 unitarity 门。预先保存的抽样记录见 [`cluster_cold_manifest.json`](benchmarks/D100_deployment_20261024/cluster_cold_manifest.json)，index=14、branch=endo、allowed_count=39；种子为 2026102401。')
    add();add('60 是这 25 项的 p/n 非零多项式系数槽数。用构造项数惩罚复杂度可能受坐标冗余影响，这也是需要同时保存 q 榜的原因。')
    add();add('## 7. 诊断结果单列：不能冒充正式 cold-start 搜索新发现')
    audit=json.loads((a.snapshot.parents[1]/'D_resume_audit_20261024/fixed_checks/summary.json').read_text())
    add();add('| 固定参数对照 | q | reward |');add('|---|---:|---:|')
    for name,label in [('D_constant_F','D-14 去掉所有线性 F 项'),('C_at_D_kinematics','C 单项振幅换成 D-14 的质量／分裂'),('D_at_C_kinematics','D-14 的 25 项换成 C 最佳质量／分裂')]:
        rr=audit['rows'][name];add(f"| {label} | {rr['q']:.8f} | {rr['reward']:.8f} |")
    add();add('所以若把事后诊断也算进所有已计算点，常数-F 简化版的 q=9.09382831 略高于正式 D-14，差仅约 1.2e-5；不能漏报它，也不把这种微小提升宣传成另一项发现。本排名主表明确只记录正式搜索。')
    add();add('D-14 的高分主要来自质量—分裂与响应谱形的配合：只有 Xe-136 开放，反冲区间约 241–258 keV；距离固定 SHM 下的吸热门槛只约 0.09 keV。该点对速度分布截止很敏感，核响应与 LZ 背景仍有近似不确定性。无缓存 q 复算误差小于 2e-10；更严格的接受计数复现阈值未完全通过，原审计保留该失败标记，详见下方报告。')
    add();add('完整检查：[D 最佳点审计](docs/D_RESUME_AND_WINNER_AUDIT_REPORT_20261024.md)。本轮没有改变任何搜索策略、F、数据、背景或正在运行的 D。')
    add();add('## 8. 背景 nuisance 参数：当前 q 第一名')
    add();add('这些由同一冻结 likelihood profile 得到，不是 agent 另选的粒子参数。保持内部名称和数值，不把归一化乘子、校准 z 参数和分箱期望混为同一单位。精确定义见原 likelihood 配置。')
    add();add('| 原参数名 | 拟合值 |');add('|---|---:|')
    for k,v in sorted(d['fit']['parameters'].items()):add(f'| `{k}` | {num(v)} |')
    add();add('## 9. 全部获选表示组的 q 排序');add();table('q',rankings['q'])
    add();add('## 10. 全部获选表示组的 reward 排序');add();table('reward',rankings['reward'])
    add();add('重新生成时使用新的快照／输出文件；脚本拒绝覆盖历史 ranking。')
    add();add('```bash\nPYTHONPATH=src:. .venv/bin/python benchmarks/build_model_ranking_20261024.py --snapshot benchmarks/model_ranking_20261024/cluster_snapshot.json --output ranking_next.md\n```')
    a.output.write_text('\n'.join(lines)+'\n')
    checks=dict(source_hash=sh,dataset_hash=data,background_hash=bg,recorded_groups=len(groups),
        checked_reward_formulas=True,all_cards_schema_valid=True,winner_blocks=25,winner_polynomial_slots=60,
        formal_q_winner=dict(arm=winner['arm'],round=winner['round'],q=winner['q'],reward=winner['reward']),
        formal_reward_winner=dict(arm=rankings['reward'][0]['arm'],round=rankings['reward'][0]['round'],reward=rankings['reward'][0]['reward']),
        winner_reward_rank=dr['rank'],md_sha256=hashlib.sha256(a.output.read_bytes()).hexdigest(),
        scope='Artifact and source-record validation only; no new physics evaluations or API calls')
    immutable_json(out/'checks.json',checks)
    print(json.dumps(checks,indent=2))


if __name__=='__main__':main()
