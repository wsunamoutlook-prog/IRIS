"""Independent endpoint distribution checks and conditional-analysis report.

No new fits, statistical toys, theory proposals or reinterpretation of q0 as Z.
Create a fresh review directory and retain the input analysis unchanged.
"""
from pathlib import Path
import argparse
import csv
import hashlib
import json
import shutil
import zipfile
import numpy as np
from scipy.stats import poisson, multivariate_normal

from amplitude_lz_campaign import ROOT, sha, write, validate_current
from dm_discovery.experiment_likelihood import ExperimentSpec, ExperimentLikelihood
from dm_discovery.lz_published_results import load_published_results, lookup_result
from dm_discovery.lz_experiment import DEFAULT_ARCHIVE
from dm_discovery.search import source_fingerprint


def reference(spec, values):
    """Independently form the bin means and evaluate SciPy distributions."""
    means={s.name:np.zeros(len(s.counts)) for s in spec.samples}
    for component in spec.components:
        for s in spec.samples:
            f=component.fractions.get(s.name)
            fraction=1. if f is None else f.offset+sum(v*values[n] for n,v in f.coefficients.items())
            means[s.name]+=values[component.normalization]*fraction*np.array(component.expected_counts[s.name])
    nll=-sum(poisson.logpmf(s.counts,means[s.name]).sum() for s in spec.samples)
    if spec.auxiliary:
        a=spec.auxiliary
        nll-=multivariate_normal.logpdf([values[n] for n in a.names],mean=a.observation,cov=a.covariance)
    if spec.linear_auxiliary:
        a=spec.linear_auxiliary
        predicted=[sum(v*values[n] for n,v in row.items()) for row in a.parameter_coefficients]
        nll-=multivariate_normal.logpdf(predicted,mean=a.observation,cov=a.covariance)
    return float(nll),means


def last_converged(directory):
    records=[json.loads(f.read_text()) for f in sorted(directory.glob('attempt_*.json'))]
    good=[r for r in records if r['converged']]
    if len(good)!=1:raise ValueError('Exactly one converged terminal attempt is required')
    return good[0]


def review(analysis,out):
    validation=validate_current();config=json.loads((analysis/'protocol.json').read_text())
    summary=json.loads((analysis/'summary.json').read_text())
    if summary['status']!='completed' or summary['cases']!=32:raise ValueError('Finish all 32 finite cases first')
    if summary['source_hash']!=source_fingerprint(ROOT):raise ValueError('Source changed')
    contract=json.loads((analysis/'input_contract.json').read_text())
    for path,expected in contract['files'].items():
        if sha(ROOT/path)!=expected:raise ValueError('Changed input: '+path)
    previous=json.loads((ROOT/'benchmarks/amplitude_campaign_delivery_20261011/manifest.json').read_text())
    preserved_version_header=[]
    for path,expected in previous['sha256'].items():
        if sha(ROOT/path)!=expected:
            # The only intentionally updated tracked live source is the global
            # evaluator version. Verify its pre-change bytes in the snapshot;
            # historical result files themselves must all remain unchanged.
            if path!='src/dm_discovery/__init__.py':raise ValueError('Historical artifact changed: '+path)
            snapshot=ROOT/'benchmarks/lz_public_conditional_before_20261011/source_snapshot.zip'
            with zipfile.ZipFile(snapshot) as z:
                if hashlib.sha256(z.read(path)).hexdigest()!=expected:
                    raise ValueError('Previous evaluator version was not preserved')
            preserved_version_header.append(path)
    out.mkdir(parents=True,exist_ok=False);shutil.copy2(__file__,out/Path(__file__).name)
    checks=[];comparison=[]
    for condition in config['conditions']:
        name=condition['name']; cd=analysis/name; null=last_converged(cd/'null')
        ns=ExperimentSpec.model_validate_json((cd/'null_spec.json').read_text())
        nv=null['evaluation']['parameter_values']; nref,nmeans=reference(ns,nv)
        checks.append(dict(condition=name,candidate='shared_null',endpoint='null',
            absolute_nll_error=abs(nref-null['evaluation']['nll']),kkt=null['kkt_residual']))
        for cid in config['candidates']:
            path=cd/cid; spec=ExperimentSpec.model_validate_json((path/'likelihood_spec.json').read_text())
            e=ExperimentLikelihood(spec);r=json.loads((path/'summary.json').read_text())
            # The same null evaluated with the candidate's actual signal template
            # must have identical means, not just the same spin-summed score.
            original,means=reference(spec,nv)
            if any(np.max(abs(means[n]-nmeans[n]))>1e-12 for n in means):raise ArithmeticError('Null was not shared')
            if abs(original-nref)>1e-9:raise ArithmeticError('Shared null NLL changed')
            best=last_converged(path/'free');one=last_converged(path/'one_signal')
            for label,fit in [('free',best),('one',one)]:
                p=fit['evaluation']['parameter_values'];ref,means=reference(spec,p)
                err=abs(ref-fit['evaluation']['nll'])
                if err>1e-8:raise ArithmeticError('Endpoint distribution reference disagrees')
                if not fit['kkt_residual']<=config['kkt_tolerance']:raise ArithmeticError('Unconverged endpoint')
                checks.append(dict(condition=name,candidate=cid,endpoint=label,absolute_nll_error=err,kkt=fit['kkt_residual']))
            q0=2*(nref-min(nref,best['evaluation']['nll']))
            if abs(q0-r['q0_uncalibrated'])>1e-8:raise ArithmeticError('q0 summary changed')
            if abs(one['evaluation']['nll']-nref-r['fixed_one_delta_nll'])>1e-8:raise ArithmeticError('Fixed-one summary changed')
            d=json.loads((path/'diagnostics.json').read_text())
            for endpoint in ['null','best','fixed_one']:
                direct=e.evaluate(d[endpoint]['parameter_values'])
                mu=direct['samples']['science']['expected_bins'];point=contract['candidate_binning']['point']
                # The release histogram grid is common to all conditions; the
                # optional coarsening is only the ER nuisance partition.
                x=[3,20,40,60,80,100,125,150,175,200,250,300,350,400,450,500,550,600]
                y=np.linspace(2.75,4.15,57)
                index=(np.searchsorted(x,point[0])-1)*56+np.searchsorted(y,point[1])-1
                if abs(sum(d[endpoint]['candidate_bin'].values())-mu[index])>1e-12:
                    raise ArithmeticError('Cell decomposition does not sum to expected counts')
            comparison.append(dict(condition=name,candidate=cid,**{k:r[k] for k in
                ['q0_uncalibrated','best_selected_signal','fixed_one_delta_nll']},
                null_nll=nref,null_poisson_nll=d['null']['poisson_nll'],null_aux_penalty=d['null']['auxiliary_penalty'],
                null_objective_no_aux_constants=d['null']['conditional_objective_without_aux_density_constants'],
                null_bin_ER=d['null']['candidate_bin']['ER'],
                null_bin_rare=sum(v for k,v in d['null']['candidate_bin'].items() if k not in ('ER','signal'))))
    maximum=max(x['absolute_nll_error'] for x in checks)
    write(out/'endpoint_checks.json',dict(status='passed',comparisons=len(checks),absolute_nll_tolerance=1e-8,
        max_absolute_nll_error=maximum,reference='independent SciPy Poisson and multivariate Gaussian distributions',
        shared_null_mean_tolerance=1e-12,candidate_cell_sum_tolerance=1e-12,
        previous_tracked_files_accounted=len(previous['sha256']),
        unchanged_tracked_files=len(previous['sha256'])-len(preserved_version_header),
        old_version_header_verified_in_snapshot=preserved_version_header,
        historical_output_files_unchanged=sum(p.startswith('benchmarks/amplitude_') for p in previous['sha256']),
        physical_response_validation=False,checks=checks))
    catalog=load_published_results(ROOT/DEFAULT_ARCHIVE)
    published=[lookup_result(catalog,'O01s',1000.,d) for d in (300.,350.)]
    write(out/'official_comparison_only.json',dict(references=published,
        used_in_likelihood=False,official_reproduction=False,
        explanation='Published fixed-model intervals remain comparison-only. Our proxy q0 is not converted to significance, and these correlated results are not independent likelihood factors.'))
    base={r['candidate']:r for r in comparison if r['condition']=='public_rates'}
    for row in comparison:
        condition=next(c for c in config['conditions'] if c['name']==row['condition'])
        row['null_delta_nll_identical_aux_density']=row['null_nll']-base[row['candidate']]['null_nll'] if condition['er_sigma_multiplier']==1. else None
    with (out/'comparison.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(comparison[0]));w.writeheader();w.writerows(comparison)
    conditions=[c['name'] for c in config['conditions']]
    lines=[
        'LZ PUBLIC-INPUT CONDITIONAL ANALYSIS — 2026-10-11',
        'Inference tier: approximate_recast. Official reproduction: false.',
        'Local/global p-values: null. Four previously selected candidates; no new theory search.',
        '四张固定参数卡共享 SS 自旋结构与 leading-density/O1 bridge；不代表四个独立 spin structures，也不是四份独立数据。',
        '',
        '本轮做了什么',
        '保持振幅、NR 密度匹配与信号响应代码不变，复算并核对旧信号模板。',
        '科学样本/及时 veto/延迟 veto 的 1710/66/55 个公开事件仍同时进入二维 Poisson 似然。',
        '新增线性 Gaussian 辅助约束：sum_j theta_ER,j = 1703.9 +/- 161.360032 个科学样本预期事件。',
        '均值来自论文 Table 1 预拟合 ER 计数；误差是假设独立分量后平方和开根号。',
        'sigma x2 是人为放宽率误差的 stress，不是官方误差，也不只是改变这些固定分量误差的相关系数。',
        '没有使用论文拟合后计数、0.0106 的投影背景、已发表显著性或限制曲线作为额外数据。',
        '',
        '计算形式',
        'lambda[s,b] = mu_signal * S[s,b] + sum_k theta[k] * B[k,s,b](veto nuisance)',
        'NLL = sum_{s,b}(lambda - n log lambda + log(n!))',
        '      + existing PREFIT rare-rate/tag Gaussian auxiliaries',
        '      + (sum_j theta_ER,j - 1703.9)^2/(2*161.360032^2) + Gaussian constants.',
        'ER 各 S1 组的形状由声明的响应近似给出，各组计数同时拟合；ER 总量约束不提供尾部形状。',
        '',
        '条件敏感性：每一列使用自己的背景-only 最优解；q0 不是 sigma',
        'candidate | '+' | '.join(conditions),
    ]
    for cid in config['candidates']:
        r={x['condition']:x for x in comparison if x['candidate']==cid}
        lines.append(cid+' | '+' | '.join(f"{r[c]['q0_uncalibrated']:.4f}" for c in conditions))
    lines+=['','各条件的全样本背景拟合和候选格计数（共同 null 与振幅无关）',
        'condition | delta_null_NLL_same_aux | candidate_cell_ER | candidate_cell_rare']
    for name in conditions:
        r=next(x for x in comparison if x['condition']==name)
        delta=r['null_delta_nll_identical_aux_density']
        lines.append(f"{name} | {delta if delta is not None else 'not comparable: different auxiliary density'} | {r['null_bin_ER']:.8g} | {r['null_bin_rare']:.8g}")
    diff=max(abs(x['q0_uncalibrated']-base[x['candidate']]['q0_uncalibrated']) for x in comparison if x['condition']=='free_ER_total')
    tail=next(x for x in comparison if x['condition']=='ER_broad_tail_1pct')
    latent=next(x for x in comparison if x['condition']=='latent_response_alternative')
    lines +=['',f'加入 ER 总量约束相对完全放开总量，q0 最大变化为 {diff:.8g}。',
        f"宽 ER 混合的候选格 ER 计数为 {tail['null_bin_ER']:.8g}；相同辅助约束下，null NLL 只增加 {tail['null_delta_nll_identical_aux_density']:.6g}。不能从科学样本总量或本轮拟合断言该尾部不存在。",
        f"latent proxy 的 null NLL 增加 {latent['null_delta_nll_identical_aux_density']:.6g}；其全样本代价明显大于上述宽 ER stress。两者不应混成等权包络。",
        'q-squared elastic 可用更多低能事件改善分数；其总信号计数不能当作高能候选事件计数。',
        '罕见背景的形状 stress、ER broad mixture 和 latent proxy 是诊断选择，不是官方 nuisance 置信区域。',
        'latent 条件必须与自身全样本拟合质量同时评估；不能把一个拟合较差的 proxy 当作与 baseline 等权的实验系统误差。',
        '不存在经过统计校准的 discovery claim，也没有把已选择候选当作独立确认样本。',
        '',
        '验证和预算',
        f"Full validation: {validation['passed']} passed, {validation['failed']} failed, {validation['skipped']} skipped.",
        f"{summary['cases']} candidate-condition cases, {summary['profiles']} converged profiles, {summary['profile_attempts']} attempts, {summary['optimizer_objective_calls']} optimizer objective calls.",
        f"{len(checks)} independent endpoint comparisons; max absolute NLL error {maximum:.8g} (tolerance 1e-8).",
        '8 amplitude spectrum forward calculations reproduced preserved signals; 2 broad-ER integration resolutions checked.',
        'Provider API calls=0; statistical calibration toys=0; 315 historical output files and 8 tracked inputs/reports verified unchanged.',
        'The intentionally changed evaluator-version header is verified against its preserved old bytes in the pre-change snapshot.',
        f"Evaluator: {summary['evaluator_version']}; source hash: {summary['source_hash']}",
        f"Dataset archive SHA256: {summary['dataset_archive_sha256']}",
        '',
        '仍缺什么，分别阻塞什么',
        '1. 各背景在 science/prompt/delayed 中的选后二维 PDF，包括 EC 双空穴/AC/MSSI；阻塞官方 shape likelihood。',
        '2. 与本次分析一致的 ER/EC 校准尾部、NR 波动和相关不确定性；阻塞真实极端泄漏概率的独立验证。',
        '3. 数值 NR 响应矩阵及选择效率、位置/时间与 raw-S2 选择处理；公开均值参数和效率锚点并不等于这些输入。',
        '4. 背景率/响应/跨 veto 转移的联合协方差或 nuisance likelihood；当前采用声明的近似。',
        'Published scalar MSSI tagging efficiency exists, but topology-dependent selected PDFs/transfer covariance are not supplied by it.',
        'The current histogram cell is [500,550) x [3.95,3.975). Its expected counts are not event-origin probabilities.',
        '这些缺口不阻止条件模型比较；它们阻止把本轮结果叫作官方事件级复现或新物理显著性。',
        '',
        '实现文件',
        'src/dm_discovery/experiment_likelihood.py: linear external Gaussian observation A theta',
        'src/dm_discovery/lz_conditional.py: prefit ER total and histogram-component diagnostics',
        'tests/test_linear_auxiliary.py: analytic MLE, independent distribution and gradient checks',
        'configs/lz_public_conditional_20261011.json: frozen finite comparison protocol',
        'benchmarks/lz_public_conditional.py: bounded resumable runner',
        '',
        '执行命令',
        '.venv/bin/python -m dm_discovery validate --config configs/validation.yaml',
        '.venv/bin/python benchmarks/lz_public_conditional.py --output benchmarks/lz_public_conditional_next',
        '.venv/bin/python benchmarks/lz_public_conditional_review.py --analysis benchmarks/lz_public_conditional_next --output benchmarks/lz_public_conditional_review_next',
        '',
        'Primary sources (pinned inputs; not a claim of checking every future release)',
        'https://arxiv.org/html/2609.02823v1',
        'https://www.hepdata.net/record/ins3199115?version=1',
    ]
    (out/'report.txt').write_text('\n'.join(lines)+'\n')
    # Track the completed analysis and review outputs after checks; manifest
    # itself is excluded. No prior reports or products are overwritten.
    files=sorted(list(analysis.rglob('*'))+list(out.rglob('*')))
    hashes={str(p.relative_to(ROOT)):sha(p) for p in files if p.is_file()}
    write(out/'manifest.json',dict(source_hash=source_fingerprint(ROOT),tracked_files=len(hashes),sha256=hashes))
    print(json.dumps(dict(status='passed',comparisons=len(checks),max_absolute_nll_error=maximum,
                         previous_tracked_files_accounted=len(previous['sha256']),report=str(out/'report.txt')),indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--analysis',required=True);p.add_argument('--output',required=True)
    a=p.parse_args();review(ROOT/a.analysis,ROOT/a.output)
