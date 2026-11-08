"""Audit and summarize the completed cold run, without another physics scan."""
import json
from collections import Counter
from pathlib import Path
import sys
import hashlib
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from dm_discovery.f_grammar import FCandidate
from dm_discovery.search import source_fingerprint

ROOT=Path(__file__).resolve().parents[1]


def main():
    out=Path(sys.argv[1]);summary=json.loads((out/'summary.json').read_text())
    search=json.loads((out/'search_summary.json').read_text())
    assert summary['status']=='completed' and summary['winner_validation']['status']=='passed'
    assert summary['protocol']['source_hash']==source_fingerprint(ROOT)
    assert hashlib.sha256((out/'driver_executed.py').read_bytes()).hexdigest()==summary['protocol']['driver_sha256']
    manifest=json.loads((out/'cold_manifest.json').read_text())
    assert len(manifest)==39 and len(search['rounds'])==45
    assert Counter(p['spec']['branch'] for p in manifest)==dict(elastic=13,endo=13,exo=13)
    spec={p['spec']['id']:p['spec'] for p in manifest}
    journal=[json.loads(s) for s in (out/'work.jsonl').read_text().splitlines()]
    entries=[r for r in journal if r['event']=='reserved' and r['kind']=='de']
    outcomes=Counter();identities=set();qvalues=[];best=-np.inf;running=[]
    for entry in entries:
        d=json.loads((out/'work/de'/(entry['key']+'.json')).read_text())
        assert d['status']=='returned'
        r=d['value'];outcomes[r['status']]+=1
        if r['status']=='scored':
            assert r['inference_tier']=='approximate_recast' and r['global_pvalue'] is None
            assert r['unitarity_summary']['status']=='passed_tested_hard_gate'
            assert abs(r['reward']-(r['q']-.05*r['complexity']['score']))<1e-8
            f=r['fit_feedback_summary'];assert abs(f['q_bins']+f['q_aux']-r['q'])<1e-7
            identities.add(FCandidate.model_validate(r['card']).identity)
            qvalues.append(r['q']);best=max(best,r['q'])
        else:
            assert r.get('q') is None and r.get('reward') is None
            qvalues.append(np.nan)
        running.append(best if np.isfinite(best) else np.nan)
    assert len(entries)==6900==summary['counters']['reserved']['de']
    assert summary['counters']['unresolved']==0 and summary['counters']['real_api_calls']==0
    assert abs(best-summary['best_q']['q'])<1e-10
    audit=dict(status='passed',de_points=len(entries),outcomes=dict(outcomes),
        unique_scored_card_identities=len(identities),checks=['source and driver fingerprints','39 predeclared proposals',
        'balanced discrete branches','all 6900 point outcomes','hard gates for every score','reward algebra',
        'per-bin plus auxiliary q identity','no sentinel physical scores','completed budget ledger','maximum q recomputed'],
        source_hash=summary['protocol']['source_hash'],inference_tier='approximate_recast',global_pvalue=None)
    (out/'final_audit.json').write_text(json.dumps(audit,indent=2)+'\n')
    fig,axes=plt.subplots(1,2,figsize=(12,4.2),constrained_layout=True)
    x=np.arange(1,len(qvalues)+1)
    axes[0].scatter(x,qvalues,s=3,c='#9ca3af',alpha=.16,rasterized=True)
    axes[0].plot(x,running,c='#0f766e',lw=2,label='Best sampled q')
    axes[0].axvline(3900,c='#64748b',ls='--',lw=1,label='Refinement begins')
    axes[0].set(xlabel='DE parameter evaluations (reservation order)',ylabel='Raw q',title='Cold search: no historical candidate seeds')
    axes[0].legend(fontsize=8,loc='lower right');axes[0].grid(alpha=.15)
    colors=['#2563eb','#d97706','#16a34a']
    selected=json.loads((out/'refinement_selection.json').read_text())
    for rank,parent in enumerate(selected,1):
        label='+'.join(spec[parent['id']]['tensors'])
        if len(label)>15:label='9-contact mixture'
        for restart in ('warm','cold'):
            r=json.loads((out/'rounds'/f'refine_{rank}_{restart}.json').read_text())
            progress=r['optimization_feedback']['progress']
            xs=np.cumsum([p['evaluations'] for p in progress]);ys=[p['best_q_so_far'] for p in progress]
            axes[1].plot(xs,ys,color=colors[rank-1],ls='-' if restart=='warm' else '--',
                label=label+(' / current-run seed' if restart=='warm' else ' / fresh start'))
    axes[1].set(xlabel='DE evaluations within refinement',ylabel='Best q so far',title='500-point continuation and independent restart')
    axes[1].legend(fontsize=7);axes[1].grid(alpha=.15)
    fig.savefig(out/'search_progress.png',dpi=180);fig.savefig(out/'search_progress.pdf');plt.close(fig)
    b=summary['best_q'];c=b['card'];rounds=search['rounds'];counts=summary['counters']
    lines=['# 冷启动有限振幅搜索结果（2026-10-23）','',
        f"最高原始 q = **{b['q']:.12f}**，reward = **{b['reward']:.12f}**。",'',
        '本次不用历史候选、历史参数、旧排名或旧 memory 生成提案。39 张初始卡在评分前一次性保存。',
        '助手已看过历史结果，因此这是程序输入受控的冷启动，不是对研究者盲测。',
        '第二阶段只用本轮初筛结果选前三名：各追加 500 点，同时各做一次全新起点的 500 点重搜。',
        '没有真实 LLM/API/mock 提案调用。这是离线构造与 DE 优化实验。','',
        '## 范围与冻结条件','',
        '仅当前已接核匹配的 spin-1/2 Dirac 子空间：九种规则局域张量、独立 p/n 常数和一次 t dressing，以及实数 factorized scalar t poles。',
        '三种运动学分支各 13 个初筛候选。并未搜索全部 714 生成元、spin 0/1、新 loop 或任意 F。',
        '质量 1–100000 GeV（log）；delta 包络 [-200000,1000] keV，吸热使用质量相关阈值分数，放热使用 asinh。',
        '接收范围、NR 误差、unitarity、实验响应、背景及 profile 策略均未放松。',
        '固定 SHM、条件入射占比 1；没有推导新粒子的宇宙丰度或寿命。',
        '生产 evaluator 的背景 null 使用原有数值初值；没有将历史 DM 候选作为搜索初值。最终另从无 warm-start 的 nuisance 初值复核。','',
        '## 计算与核验','',
        f"- 初筛 39×100，追加 6×500，实际 DE 点 **{len(entries)}**；physics ledger 调用 **{counts['reserved']['physics']}**。",
        f"- outcomes: `{dict(outcomes)}`；不同已评分卡 identity 数 {len(identities)}（不是独立物理理论数）。",
        f"- profile 调用 {counts['reserved']['profile']}，实际 profile objective evaluations {counts['optimizer_evaluations']}。",
        f"- 所有 45 个优化任务累计耗时 {sum(r['seconds'] for r in rounds)/3600:.3f} 小时（不含初始化与最终复核）。",
        '- 现有 1445-test 正式验证的源代码指纹保持相同，直接复用；本轮单独检查了 39 卡生成、分支覆盖、线性 F、独立重启和不可覆盖记录。',
        '- 全部 6900 点做终审：门槛、reward 代数、二维 bin 与辅助项 q 和式、失败分类、总预算以及最大值复算均通过。',
        '- 第一次启动被沙箱阻止 IPC：0 候选 physics 调用，保留 20 个未知 DE reservation 和一个 null profile。',
        '  改为允许本地 IPC 后，使用字节相同的初始 manifest 在新目录执行；没有丢弃任何已评分候选。','',
        '## 前三名与独立起点','',
        '| 初筛结构 | 分支 | 初筛 q | 本轮初筛点继续 500 | 全新起点 500 |','|---|---|---:|---:|---:|']
    for rank,parent in enumerate(selected,1):
        a=json.loads((out/'rounds'/f'refine_{rank}_warm.json').read_text());z=json.loads((out/'rounds'/f'refine_{rank}_cold.json').read_text())
        sp=spec[parent['id']]
        lines.append(f"| {'+'.join(sp['tensors'])} | {sp['branch']} | {parent['q']:.9f} | {a['best_q']['q']:.9f} | {z['best_q']['q']:.9f} |")
    lines+=['','## 本轮最高 q 的完整参数','',f"- m = {c['mass_GeV']:.12g} GeV；delta = {c['delta_keV']:.12g} keV。",
        f"- 选中信号期望数 = {b['selected_signal_count']:.12g}；profile 振幅倍数 = {b['amplitude_scale']:.12g}。",
        f"- 有限域 partial-wave 指标 = {b['fitted_partial_wave']:.12g}；profile_limit_active = {b['profile_limit_active']}。",
        '以 x=-t/(0.25 GeV)^2 写规则张量前的系数；对应 generic F 由已验证的相关坐标转换得到。',
        f"无 pole 时整体 G_eff = {c['coefficient_GeV_minus2']*b['amplitude_scale']:.12g} GeV^-2。",'',
        '| 张量 | p: c0 | p: c1 | n: c0 | n: c1 |','|---|---:|---:|---:|---:|']
    from dm_discovery.polynomial_numerics import exact_polynomial
    for block in FCandidate.model_validate(c).blocks:
        values=[]
        for n in ('proton','neutron'):
            pp=dict(exact_polynomial(getattr(block,n)));values.extend([float(pp.get((i,0),0)) for i in (0,1)])
        lines.append('| '+block.contact.left+block.contact.right+' | '+' | '.join(f'{v:.12g}' for v in values)+' |')
    if c['exchanges']:lines+=['','Pole 参数：','```json',json.dumps(c['exchanges'],indent=2),'```']
    lines+=['','## 独立复核与结论边界','',
        '| 重算路径 | q | 独立 nuisance 起点 q | 与搜索 q 最大绝对差 |','|---|---:|---:|---:|']
    for r in summary['winner_validation']['rows']:
        lines.append(f"| {r['label']} | {r['replayed_q']:.12f} | {r['independent_start_q']:.12f} | {max(abs(r['replay_difference']),abs(r['independent_difference'])):.3g} |")
    lines+=['','预先复核容差为绝对 q 差 1e-5。这里复核固定点，不是再次寻找最优。',
        f"优化器返回 success=True 的任务数为 {sum(r['solver']['success'] for r in rounds)}/45；耗尽预算不是数学收敛证明。",
        '不同起点得到相近高 q 是有限的稳定性证据，不能证明全局最优；未对整个自适应搜索做统计校准。',
        '因此保留 approximate_recast、global_pvalue=null。q 不是 sigma，不认定新粒子或质量测量。',
        '高分可以在不注入历史候选的情况下重新找到；此前 8 提案×25 点不构成充分寻优。',
        '不能把改进归因于 bootstrap 本身：结构覆盖、优化预算、先验和阶段选择均与旧 pilot 不同。','',
        f"Evaluator: `{summary['protocol']['evaluator_version']}`。",f"Source: `{summary['protocol']['source_hash']}`。",
        f"Dataset: `{summary['protocol']['dataset_hash']}`。",f"Background: `{summary['protocol']['background_hash']}`。",'',
        '完整候选、逐点 ledger、39 组初筛与 6 组追加结果、独立复核及图均在本目录。',
        '![搜索轨迹](search_progress.png)','',
        '## 全部初筛结果','',
        '| 编号 | 结构 | 分支 | q | reward | mass GeV | delta keV |','|---|---|---|---:|---:|---:|---:|']
    for p in manifest:
        r=json.loads((out/'rounds'/(p['spec']['id']+'.json')).read_text());v=r['best_q'];sp=p['spec']
        structure=' + '.join(filter(None, ('+'.join(sp['tensors']), 'scalar pole' if sp['pole'] else '')))
        lines.append(f"| {sp['id']} | {structure} | {sp['branch']} | {v['q']:.8f} | {v['reward']:.8f} | {v['card']['mass_GeV']:.8g} | {v['card']['delta_keV']:.8g} |")
    (out/'REPORT.md').write_text('\n'.join(lines)+'\n')
    print(json.dumps(dict(status='passed',report=str(out/'REPORT.md'),best_q=b['q'],point_outcomes=dict(outcomes))))


if __name__=='__main__':main()
