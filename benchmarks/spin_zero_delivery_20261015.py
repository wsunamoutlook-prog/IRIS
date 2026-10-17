"""Read-only result synthesis and preservation audit; no fitted values edited."""
from pathlib import Path
import argparse,json
import numpy as np
from dm_discovery.f_nuclear import sha,write
from dm_discovery.search import source_fingerprint
from dm_discovery import EVALUATOR_VERSION

ROOT=Path(__file__).resolve().parents[1]
def deliver(main,pilot):
    main,pilot=Path(main).resolve(),Path(pilot).resolve();review=main/'review'
    rows=json.loads((main/'results.json').read_text());best=json.loads((review/'best.json').read_text());small=json.loads((pilot/'pilot_summary.json').read_text())
    finalcheck=json.loads((review/'summary.json').read_text());physics=json.loads((ROOT/'benchmarks/spin_zero_physics_20261015/summary.json').read_text())
    wave_reference=json.loads((ROOT/'benchmarks/spin_zero_unitarity_reference_20261015/summary.json').read_text())
    equivalence=json.loads((main/'equivalence/summary.json').read_text())
    if equivalence['status']!='passed':raise ValueError('Raw scalar-leader equivalence unresolved')
    raw_robustness=json.loads((main/'raw_robustness/summary.json').read_text())
    if raw_robustness['status']!='passed':raise ValueError('Raw-leader joint_SM review unresolved')
    old=json.loads((ROOT/'logs/spin_zero_before_20261015/preservation.json').read_text());verified=0
    for p,h in old.items():
        if p in ('src/dm_discovery/__init__.py','logs/validation_summary.json'):continue
        if sha(ROOT/p)!=h:raise ValueError('Historical dependency changed: '+p)
        verified+=1
    validation=json.loads((ROOT/'logs/validation_summary.json').read_text())
    if validation['status']!='passed' or validation['source_hash']!=source_fingerprint(ROOT):raise ValueError('Final validation missing/stale')
    contracts=[json.loads((p/'contract.json').read_text()) for p in (main,pilot)]
    for key in ('event_hash','background_hash','kernel_hash','nuclear_hash','source_hash'):
        if contracts[0][key]!=contracts[1][key]:raise ValueError('Main/pilot input mismatch: '+key)
    if contracts[0]['source_hash']!=source_fingerprint(ROOT):raise ValueError('Study source changed after validation')
    if finalcheck['status']!='passed' or not all(r['all_spins_have_scored_finalists'] for r in small['rows']):raise ValueError('Incomplete review/toy coverage')
    profiles=sum((json.loads((p/'profiles.json').read_text()) for p in (main,pilot)),[])
    audits=sum((json.loads((p/'audits.json').read_text()) for p in (main,pilot)),[])
    trials=[json.loads(line) for p in (main,pilot) for f in p.rglob('trials.jsonl') for line in f.open()]
    if len(trials)>1600 or len(profiles)>4000 or len(audits)>80:raise ValueError('Combined study budgets exceeded')
    counts=dict(DE_calls=len(trials),scored_screens=sum(r['score'] is not None for r in trials),unscored=sum(r['score'] is None for r in trials),
        profile_starts=len(profiles),failed_profile_attempts=sum(not r['converged'] for r in profiles),profile_objective_calls=sum(r['calls'] for r in profiles),
        full_physics_audits=len(audits),toys=small['toys'],real_API_calls=0)
    table=[]
    for r in rows:
        if not r['key'].startswith('observed/') or r['best'] is None:continue
        f=r['best'];q=f['result'];c=q['candidate'];x=f['x']
        table.append(f"| {r['seed']} | {r['spin']} | {r['family']} | {q['q']:.5f} | {q['reward']:.5f} | {c['mass_GeV']:.3f} | {c['delta_keV']:.3f} | {x[2]:.5f} | {x[3]:.5f} | {x[4] if len(x)>4 else '—'} |")
    winners=[];raw_winners=[]
    for label in ('0','0.5'):
        b=best[label]['best'];r=b['result'];c=r['candidate'];x=b['x']
        winners.append(f"| {label} | {best[label]['family']} | {r['q']:.5f} | {r['reward']:.5f} | {c['mass_GeV']:.3f} | {c['delta_keV']:.3f} | {x[2]:.5f} | {x[3]:.5f} | {x[4] if len(x)>4 else '—'} | {r['coefficient_GeV_minus2']:.6g} | {r['selected_signal_count']:.5f} |")
        raw=max((v for v in rows if v['key'].startswith('observed/') and v['spin']==float(label) and v['best']),key=lambda v:v['best']['result']['q'])
        rr=raw['best']['result'];cc=rr['candidate']
        raw_winners.append(f"| {label} | {raw['family']} | {rr['q']:.5f} | {rr['reward']:.5f} | {cc['mass_GeV']:.3f} | {cc['delta_keV']:.3f} |")
    robustness=json.loads((review/'robustness.json').read_text());rt=[]
    for row in robustness:
        r=row['result'];rt.append(f"| {row['spin']} | joint_SM | {r.get('q')} | {r.get('selected_signal_count')} |")
    paired=json.loads((review/'counterparts.json').read_text());pt=[]
    for row in paired:
        r=row['result'];pt.append(f"| {row['source_spin']} | {row['other_spin']} | {row['family']} | {r.get('q')} | {r.get('selected_signal_count')} |")
    event=json.loads((main/'contract.json').read_text())['event_hash'];h=finalcheck['historical_A14']
    report=f'''# Spin 0 / spin 1/2 比较与小规模无 DM 检验 — 2026-10-15

本轮完成标量自由振幅、弹性/非弹性匹配、核率、同背景拟合和有限 DE 比较。
所有真实数据结果仍是 approximate_recast；小规模假事件是 synthetic_test。
没有新增实验数据、背景尾宽、Lagrangian、spin 1 或真实 API 调用。
这不是自旋识别、DM 发现或官方二维 likelihood 复现。

## 本轮同预算比较

下表来自两个 DE 随机种子的最终通过候选，按声明的 reward 选择。
q=2(logLik_B+DM-logLik_B)，reward=q-固定家族复杂度成本。
两者均不等于显著性、后验概率、AIC/BIC。每个家族只有8点初始种群和1代，
重复两个种子；之后对每种自旋按相同规则选出的优胜家族各做12种群、3代的
同预算细化。细化协议和父结果hash独立保留。这仍是有限探索，不是全局最优化
证明，也不是置信区间；细化不包含在小规模pilot校准中。

| 自旋 | 家族 | q | reward | m/GeV | delta/keV | n/p | b | h | 拟合总系数/GeV^-2 | 拟合 science 信号数 |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(winners)}

如果完全不扣复杂度，只看原始q，优胜者如下。两种排名必须分开，
不能把人为选定的reward扣分解释成数据对自旋的证据：

| 自旋 | 原始q最高家族 | q | reward | m/GeV | delta/keV |
|---|---|---:|---:|---:|---:|
{chr(10).join(raw_winners)}

标量原始q优胜点的mixed家族实际上h=0，只剩A结构。
把该点转换到费米子A4，并重新通过匹配、unitarity和拟合，得到
q={equivalence['counterpart_q']:.6f}；两者的核率相对差为
{equivalence['rate_relative_error']:.3g}，q差为{equivalence['q_difference']:.3g}。
因此这里不同的DE原始排名是有限采样的差别，不能当成自旋证据。
原搜索的family reward仍按预定规则保留；没有在看到h=0之后改写旧排名。

历史 A14 在当前背景和新积分器下重新计算：q={h.get('q')},
m={h.get('candidate',{}).get('mass_GeV')} GeV,
delta={h.get('candidate',{}).get('delta_keV')} keV。
它来自更大的旧搜索，单列作参考，不能把它与本轮较小预算直接比较成自旋胜负。

## 两轮的候选和参数

| seed | 自旋 | 家族 | q | reward | m/GeV | delta/keV | n/p | b | h |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
{chr(10).join(table)}

质量范围500–5000 GeV，delta=-100到390 keV，n/p=-1.3到2，b=-2到2，
mixed的h=-2到2。起始种群、每个DE点及失败原因均保留。没有只固定一个异常窗口。
三个对照族分别是scalar S/P/A与fermion A1/A2/A4，具有相同的领先核响应。
在当前NR截断下这种共同响应可严格简并；相同预测不应强行解释成自旋胜负。
mixed的标量是A+P，费米子是A14+AA，等预算不代表两类物理空间相同。
因此另外把共同响应家族的胜出参数原样交给另一种自旋，重新经过完整物理检查和拟合：

| 参数取自自旋 | 改为自旋 | 家族 | q | 信号数 |
|---|---|---|---:|---:|
{chr(10).join(pt)}

该检查直接检验有限DE造成的差别是否被误认为自旋差别；不是再次扩大搜索。
F的实际扫描形式是anchor的(1+b*x)以及mixed第二结构的独立常数；
x=-t/(0.25 GeV)^2。scalar mixed第二项为0.02*h*P，fermion为1e-4*h*AA。
这些尺度仅定义相对系数范围。更一般的有限F表达式可在schema中表示，未全部搜索。
总体振幅归一化与实验nuisance作条件profile；其余上述连续物理参数用DE。

## 标量理论的实际范围

四个一般协变结构S/P/V/A构成2x2的核子自旋矩阵。每个F可为0，
复用有限表达式树；未施加P/C/CP，也未假称支持所有实标量crossing条件。
S/P显式乘2mbar，因此本归一化下A维数2、F维数-2、M维数0。
非弹性A包含必需的+2i delta*mN/q^2 O10项，绝非只替换v_min。
正负delta均经过完整自旋矩阵验证。逐点计算与范围见SPIN_ZERO_SCOPE_20261015.md。

目前核评分覆盖标量领先O1/O7/O10；S/V领先简并。
S-V相消可能暴露O3或更高核流，这类组合被阻塞，不能称已完整覆盖标量核响应。
一般s依赖、完整loop和spin 1未在本轮补齐。两个自旋保留同一高q核响应近似。

## 背景稳健性

主比较使用最新的neutron_tagged：核数据中子混合、标签约束、更新的大气谱、
测量约束EC、ER、AC/MSSI、共享gain以及全部5个不重叠样本。
观测数science1710、prompt66、delayed55、AC3、MSSI25，全区及空bin均进入拟合。
另对两个胜出候选的形状固定后，在joint_SM重新profile：

| 自旋 | 背景 | q | 信号数 |
|---|---|---:|---:|
{chr(10).join(rt)}

原始q优胜的标量A及其费米子A4对应点也分别复核了joint_SM，
q依次为{[r['q'] for r in raw_robustness['rows']]}，
信号数依次为{[r['signal'] for r in raw_robustness['rows']]}。
这两次额外复核计入原先声明的80次完整物理审计上限。

这里没有再次搜索质量或F；只能说明这些固定候选在更灵活SM背景下的表现。
没有补造缺失的官方ER/EC极端尾部、完整中子输运或高能NR选择矩阵。
缺失内容仍限制物理解释；其缺失不是这些SM机制被排除。

## 小规模假阳性检验

预先固定的独立pilot仅搜两个自旋各自的mixed族，每族8初始点+1代，
每个自旋检查两个筛选优胜者的完整匹配/unitarity与最终拟合。
真实数据与每份toy使用完全相同的policy、DE种子、预算、背景和检查。
toy在拟合的无DM模型下对全部5个样本作Poisson抽样，辅助测量保持固定。
因此它是条件于这些辅助测量和plugin背景参数的诊断，不包含未知背景模型。

该pilot真实数据q={small['observed_q']:.6f}；{small['toys']}份toy中，
{small['exceedances']}份达到或超过它。
各toy的q={[round(r['q'],6) for r in small['rows']]}。
各toy选中的自旋={[r['selected_spin'] for r in small['rows']]}。
这些是算法输出标签；q接近数值零时，微小数值差不能赋予该自旋任何物理意义。
8个toy无法测量小概率，即便0次超过也不等于概率0。
该校准不适用于更大的主搜索，更不适用于此前数据驱动的grammar选择。
local_pvalue=global_pvalue=null。

## 数值证据、修复和计数

- 完整测试：{validation['passed']}通过，{validation['failed']}失败，其中新增标量相关48项。
- 独立Dirac trace vs显式旋量：{physics['trace_points']}点，最大相对差{physics['max_trace_error']:.3g}，容差1e-8。
- scaled匹配最大误差{physics['max_scaled_matching_error']:.3g}，容差1e-4；
  所测实际自由核子域最大领先NR余项{physics['max_physical_NR_error']:.3g}，预设门槛10%。
  后者不是核多体误差界，也不是精确NR展开的证明。
- 常数S通道的部分波归一化，与独立低速解析式beta*M/(16*pi)的相对差
  {wave_reference['relative_error']:.3g}，预设容差{wave_reference['tolerance']}。
- 最终候选半整数/整数部分波、逆过程及角度重建、独立积分、响应直接求和、
  profile重启和逐bin Poisson NLL重算见review/checks.json及各final目录。
- 修复了fast响应收缩的subnormal正数对数精度损失：极小和回退到logsumexp，
  没有概率floor/裁零。修复了toy元数据的real/synthetic冲突，并新增测试；
  一次新增测试的总数常量把1859误写为1889，已修正，旧失败日志保留。
- 续跑细化前发现JSON列表与内存元组比较造成错误拒绝。runner升级到1.0.1，
  只修复序列化比对；原runner、原contract和失败日志保留，所有科学字段仍逐一比对。
  新旧runner hash、继承的调用预算记在resume_contract_checks.jsonl，补丁在
  logs/spin_zero_resume_fix_20261015.diff；物理源码/测试hash没有改变。
- 主搜索与pilot合计：{json.dumps(counts,ensure_ascii=False)}。
  这是调用数，不是独立理论数；无任何大规模全局校准或LLM调用。
- 另有搜索前3次人工吞吐量/似然接口profile检查，不混入上述正式运行计数。
- 已核对保留{verified}份旧源码/测试文件；旧结果、原始数据与报告未覆盖。

事件hash：{event}
评估器：{EVALUATOR_VERSION}
源码/测试hash：{source_fingerprint(ROOT)}

## 产物与复跑

主结果：{main.relative_to(ROOT) if main.is_absolute() else main}
小规模pilot：{pilot.relative_to(ROOT) if pilot.is_absolute() else pilot}
图：主结果目录/figures/spin_comparison.png，另有PDF。

```bash
cd '/Users/sunwenrong/Desktop/AI WIMP/dm_discovery'
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python benchmarks/spin_zero_comparison_20261015.py --output benchmarks/spin_zero_main_next --stage main
```

独立代数基准也已整理成可执行脚本并再次通过，保留初次及复查产物：

```bash
.venv/bin/python benchmarks/spin_zero_physics_20261015.py --output benchmarks/spin_zero_physics_next
```

下一项重点是合并已经识别的等价核响应、增加有限DE收敛预算并检查halo/高q
核模型敏感性；数据背景尾部仍是关键限制。spin 1应在这些检查之后单独接入。
'''
    reportpath=ROOT/'docs/SPIN_ZERO_COMPARISON_REPORT_20261015.md';reportpath.write_text(report)
    manifest={str(p.relative_to(ROOT)):sha(p) for folder in (main,pilot) for p in folder.rglob('*') if p.is_file()}
    manifest[str(reportpath.relative_to(ROOT))]=sha(reportpath)
    for pattern in ('benchmarks/spin_zero_*_20261015.py','src/dm_discovery/spin_zero.py',
            'src/dm_discovery/spin_comparison.py','tests/test_spin_zero.py',
            'docs/SPIN_ZERO_*_20261015.md','benchmarks/spin_zero_physics_20261015/*.json',
            'benchmarks/spin_zero_physics_recheck_20261015/*.json',
            'benchmarks/spin_zero_unitarity_reference_20261015/*.json','logs/spin_zero_*_20261015.log'):
        for p in ROOT.glob(pattern):manifest[str(p.relative_to(ROOT))]=sha(p)
    delivery=ROOT/'benchmarks/spin_zero_delivery_20261015';delivery.mkdir(exist_ok=False)
    write(delivery/'manifest.json',manifest);write(delivery/'summary.json',dict(status='passed',counts=counts,source_hash=source_fingerprint(ROOT),event_hash=event,evaluator_version=EVALUATOR_VERSION,validation=validation,old_files_verified=verified,local_pvalue=None,global_pvalue=None))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--main',type=Path,required=True);p.add_argument('--pilot',type=Path,required=True);a=p.parse_args();deliver(a.main,a.pilot)
