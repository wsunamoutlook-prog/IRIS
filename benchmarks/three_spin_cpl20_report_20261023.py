"""Summarize the bounded run from immutable records, without refitting."""
import json
from pathlib import Path
from collections import Counter
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from dm_discovery.f_grammar import Expression

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'benchmarks/three_spin_cpl20_check_20261023'

def main():
    s=json.loads((OUT/'screen/summary.json').read_text())
    assert s['status']=='completed' and s['rounds_completed']==20
    a=json.loads((OUT/'evidence_audit.json').read_text())
    controls=json.loads((OUT/'controls/summary.json').read_text())
    p=OUT/'refinement/summary.json';ref=json.loads(p.read_text()) if p.exists() else None
    if ref:
        ra=json.loads((OUT/'refinement/evidence_audit.json').read_text())
        assert ra['status']=='passed' and ra['best_q']==ref['best']['q']
    scored=[r for r in s['memory'] if r.get('best')]
    best=max(scored,key=lambda r:r['best']['reward']) if scored else None
    allq=[r['best'] for r in scored]+([ref['best']] if ref and ref.get('best') else [])
    winner=max(allq,key=lambda r:r['reward']) if allq else None
    lines=['# 三自旋 C/P/L：20 轮本地检查 — 2026-10-23','',
        '本轮保持源码、数据、背景、halo 和 unitarity 不变。使用新 seed=20261023、空 memory；历史卡只在独立对照目录中使用。主搜索为当前有限抽样策略 + mock 传输 + DE，不是一次真实 LLM 推理质量实验。','',
        '## 结果与预算','',
        f'- 完成 {s["rounds_completed"]} 个提案尝试；{s["search_allocation"]["admitted"]} 个构造被接纳；{s["scored_candidates"]} 个候选得到至少一个有效评分。',
        f'- DE 点结果：`{a["point_outcomes"]}`。构造阶段未支持的尝试另计，不能算作 DE 点或物理排除。',
        '- 主搜索每个可构造候选最多 50 点（population=10，4 generations，4 workers，deferred）。全体点均无法评分时 DE 可以提前终止；不把此终止当作物理最优。',
        f'- 抽样统计：`{json.dumps(s["search_allocation"],ensure_ascii=False)}`。','',
        '| 对象 | q | reward | m [GeV] | delta [keV] |','|---|---:|---:|---:|---:|']
    def row(name,b):
        c=b['card'];return f'| {name} | {b["q"]:.9f} | {b["reward"]:.9f} | {c["mass_GeV"]:.8g} | {c["delta_keV"]:.8g} |'
    if best:lines.append(row('20 轮内最好：round '+str(best['round']),best['best']))
    if ref and ref.get('best'):lines.append(row('该结构追加最多 200 DE 点',ref['best']))
    lines+=['','追加优化只改变同一个候选的连续参数，不能算作第 21 个独立理论。q 为带信号和无信号的 profile log-likelihood 差的两倍；reward=q−0.05×结构代价。','',
        '## 全部 20 次尝试','',
        '| 轮次 | 自旋族 | C/P/L | 分支 | 开启方向/自由参数 | DE 点 | 有效评分点 | q | reward |',
        '|---:|---|---|---|---|---:|---:|---:|---:|']
    for r in a['attempts']:
        q='—' if r['q'] is None else f'{r["q"]:.6f}';rw='—' if r['reward'] is None else f'{r["reward"]:.6f}'
        lines.append(f'| {r["round"]} | {r["family"]} | {r["sectors"]} | {r["branch"]} | {r["active_direction_count"]}/{r.get("free_parameter_count","—")} | {r["evaluations"]} | {r["outcomes"].get("scored",0)} | {q} | {rw} |')
    lines+=['','## 独立于搜索的历史对照','',
        '| 对照 | 状态 | q | 与原记录差 |','|---|---|---:|---:|']
    for r in controls['rows']:
        q='—' if r['q'] is None else f'{r["q"]:.9f}';d='—' if r['delta_q'] is None else f'{r["delta_q"]:.3g}'
        lines.append(f'| {r["label"]} | {r["status"]} | {q} | {d} |')
    lines+=['','这些对照带有历史信息，不能算作本轮随机发现。原生 vector I–P 对照仍可由 evaluator 计算；这里没有声称它已被新的有限多项式 dyad grammar 精确覆盖。','',
        '## 失败类别','', '| DE 点原因 | 次数 |','|---|---:|']
    for why,count in sorted(a['point_reasons'].items(),key=lambda kv:-kv[1]):lines.append(f'| {why.replace(chr(10)," ").replace("|","/")} | {count} |')
    lines+=['','构造失败：`'+json.dumps(s['search_allocation']['construction_failures'])+'`。这些是当前实现/覆盖限制，q 和 reward 均为空，不能当作排除。','',
        '## 最佳卡与完整账目','']
    if winner and winner.get('family')=='fermion':
        c=winner['card']
        def polynomial(e):
            terms=Expression.model_validate(e).polynomial()
            return ' + '.join(f'({v:.9g})'+(f' x^{i}' if i else '')+(f' y^{j}' if j else '') for (i,j),v in sorted(terms.items())) or '0'
        lines+=['对该 fermion 候选，程序使用以下完整归一化：','',
            r'$$F_a^N=R\left[G\,P_a^N(x)+\sum_j r_{ja}^N D_j(t)\right],\qquad x=-t/\Lambda_{\rm ref}^2.$$',
            '',f'这里 G={c["coefficient_GeV_minus2"]:.9g} GeV^-2，Lambda_ref={c["reference_GeV"]:.9g} GeV，profile 振幅倍率 R={winner["amplitude_scale"]:.12g}。标量交换 D_j=1/(M_j^2−t)，其 residue 在 A1/A2/A5/A6 上分别是 (g_chi,S g_N,S, g_chi,S g_N,P, g_chi,P g_N,S, g_chi,P g_N,P)。已注册 loop 则使用同一卡指定的固定阶 D_j。未列出的 contact 多项式为零；pole contribution 要另外相加，不能漏掉或再乘一次 G。','',
            '| A（1-based） | P_proton(x,y) | P_neutron(x,y) |','|---|---|---|']
        for b in c['blocks']:
            if b.get('direction') is not None:lines.append(f'| A{b["direction"]+1} | {polynomial(b["proton"])} | {polynomial(b["neutron"])} |')
        lines+=['','| 交换 | M [GeV] | g_chi (S,P) | g_p (S,P) | g_n (S,P) |','|---|---:|---|---|---|']
        for e in c['exchanges']:lines.append(f'| {e["kind"]} | {e["mass_GeV"]:.10g} | {e["chi"]} | {e["proton"]} | {e["neutron"]} |')
        lines+=['','下面保留完整卡，以上展示数字只为阅读，复算请使用 JSON 的原始精度。','']
    if winner:lines+=['```json',json.dumps(winner,ensure_ascii=False,indent=2),'```','']
    lines+=['主搜索：','```json',json.dumps(s['counters'],indent=2),'```','历史诊断：','```json',json.dumps(controls['counters'],indent=2),'```']
    if ref:lines+=['追加优化：','```json',json.dumps(ref['counters'],indent=2),'```']
    lines+=['','## 可重复执行与结论边界','',
        '检查脚本支持 `screen`、`resume_screen`、`controls`、`refine`、`audit`、`audit_refine` 模式；重新搜索不可覆盖现有目录。报告生成命令：`.venv/bin/python benchmarks/three_spin_cpl20_report_20261023.py`。','',
        f'源码 `{a["source_hash"]}`；evaluator `{a["evaluator_version"]}`。',
        f'数据 `{a["dataset_hash"]}`；背景 `{a["background_hash"]}`。',
        '`approximate_recast`，`global_pvalue=null`。没有新的实验背景验证、搜索校准显著性、自旋测量或 UV 粒子身份结论。',
        '完整输入契约见 protocol.json / screen/contract.json，完成后续跑一致性见 completed_resume_check.json。']
    (OUT/'results.md').write_text('\n'.join(lines)+'\n')
    fig,(ax,bx)=plt.subplots(2,1,figsize=(10,6.5),sharex=True,gridspec_kw={'height_ratios':[2,1]},layout='constrained')
    xs=np.arange(1,21);qs=np.array([r['q'] if r['q'] is not None else np.nan for r in a['attempts']])
    ax.plot(xs,qs,'o',color='#246b91',label='Scored candidate q')
    runbest=[];v=np.nan
    for q in qs:
        if np.isfinite(q):v=max(v,q) if np.isfinite(v) else q
        runbest.append(v)
    ax.step(xs,runbest,where='post',color='#246b91',label='Best q so far')
    ax.axhline(controls['rows'][0]['q'],ls='--',color='#b3532f',label='Historical control (separate replay)')
    if ref and ref.get('best'):ax.plot(21,ref['best']['q'],'*',ms=12,color='#65934d',label='Same support: +200-point budget')
    ax.set(ylabel='Profile likelihood improvement q',title='20 local CPL attempts: frozen LZ inputs; no historical initialization')
    ax.legend(fontsize=8,loc='lower right');ax.grid(alpha=.2)
    bottom=np.zeros(20)
    for key,color,label in [('scored','#65934d','Scored'),('unsupported_physics','#a6a6a6','Unsupported'),('numerical_unresolved','#e0a445','Numerical failure'),('physical_rejection','#a95050','Physical rejection')]:
        values=np.array([r['outcomes'].get(key,0) if r['evaluations'] else 0 for r in a['attempts']])
        bx.bar(xs,values,bottom=bottom,color=color,label=label);bottom+=values
    missing=[r['round'] for r in a['attempts'] if not r['evaluations']]
    bx.plot(missing,np.zeros(len(missing)),'x',color='#333',label='No DE: construction/null')
    bx.set(ylabel='DE points',xlabel='Proposal attempt; +200 = refinement of the same winner',xticks=range(1,22),xlim=(.4,21.6))
    bx.set_xticklabels([str(i) for i in range(1,21)]+['+200'])
    bx.legend(fontsize=8,ncols=3);bx.grid(axis='y',alpha=.2)
    fig.savefig(OUT/'convergence.png',dpi=160);plt.close(fig)
    if ref:
        old=next(r for r in controls['rows'] if r['label']=='s05')
        b=winner;card=b['card'];base=best['best']
        record_root=OUT/('refinement' if b is ref['best'] else 'screen')
        full_b=json.loads((record_root/b['fit_feedback_ref']['path']).read_text())['value']
        assert full_b['q']==b['q']
        refinement_fit=json.loads((OUT/'refinement/fit.json').read_text())
        trace=refinement_fit['optimization_feedback']['progress']
        fig,ax=plt.subplots(figsize=(8,4),layout='constrained')
        evaluations=np.cumsum([x['evaluations'] for x in trace])
        ax.step(evaluations,[x['best_q_so_far'] for x in trace],where='post',color='#246b91',label='Same candidate: best q')
        ax.axhline(base['q'],color='#888',ls=':',label='50-point screen winner')
        ax.axhline(old['q'],color='#b3532f',ls='--',label='Separate historical control')
        ax.set(xlabel='Additional DE evaluations (fixed support and bounds)',ylabel='Profile likelihood improvement q',title='Budget diagnostic; no global convergence certificate')
        ax.grid(alpha=.2);ax.legend(fontsize=8)
        fig.savefig(OUT/'refinement_trace.png',dpi=160);plt.close(fig)
        diagnostics=[
            '# 20 轮 CPL 搜索：结果与差距诊断','',
            f'20 轮初筛最好 q={base["q"]:.9f}，reward={base["reward"]:.9f}；对同一结构追加 {ref["evaluations"]} 个 DE 点后，最好 q={b["q"]:.9f}，reward={b["reward"]:.9f}。同一 evaluator 重算的历史 spin-1/2 基准为 q={old["q"]:.9f}、reward={old["reward"]:.9f}。','',
            '本轮是当前 CPL 抽样策略、mock 传输、LangGraph、DE 和真实冻结输入 evaluator 的本地检查，不是一次真实 LLM 研究能力测试。没有 API、集群或 GitHub 操作；没有把历史候选或 memory 填入主搜索。','',
            '## 20 轮究竟搜索了什么','',
            '| 项目 | 实际记录 |','|---|---|',
            '| 提案次数 | 20，spin 0 / 1/2 / 1 分别为 10 / 8 / 2 |',
            '| 构造未支持 | 13：10 个 L/CL 缺独立 loop 实现，3 个 P/PL 开关与已注册 factorization 支持不兼容 |',
            '| 全零对照 | 1，无 DE、无信号拟合 |',
            '| 进入 DE | 6 个非零候选，各 50 点，共 300 点 |',
            '| 得到分数的候选 | 2：scalar CPL 放热、fermion CP 放热；其余 4 个没有有效评分 |',
            '| 初筛参数点 | 52 scored，224 unsupported_physics，24 numerical_unresolved；0 physical_rejection |',
            '| 均匀提案 | 4 个 warmup + 后续每四轮一次，共 8/20；另 12 次按当前 memory 的经验分布抽样 |',
            '| 历史诊断 | 单独 13 次物理调用，不能算作新理论 |','',
            '因此没有证据说 spin-1 更差，也没有对 elastic / endothermic / exothermic 完成公平比较。本次有效评分只覆盖放热候选；并未在吸热分支有效探索到历史赢家所在区域。',
            '本轮每个原始 draw/support 都记录在 contexts/、rounds/ 和 evidence_audit.json。提案数、拟合次数、物理调用数和有效理论数不能互换。','',
            '## 当前赢家','',
            f'- family={b["family"]}；m_in={card["mass_GeV"]:.12g} GeV；delta=m_out−m_in={card["delta_keV"]:.12g} keV。',
            f'- 选择区预期信号数 {b["selected_signal_count"]:.12g}；profile 振幅倍率 {b["amplitude_scale"]:.12g}。',
            f'- 测试范围内的 fitted partial-wave norm={b["fitted_partial_wave"]:.12g}，上限 0.5。这是既定有限能区、最小耦合通道检查。',
            f'- 自由核子 NR 截断抽查最大相对误差 {full_b["matching"]["maximum_relative_error"]:.6g}，既定容差 {full_b["matching"]["relative_tolerance"]}；这不是核多体误差界，也不是连续运动学区间的证明。',
            f'- 固定 halo 最大实验室速度下，氙同位素可达反冲的下沿范围为 {min(x["lower_keV"] for x in full_b["kinematics"]["isotope_overlaps"]):.6g}–{max(x["lower_keV"] for x in full_b["kinematics"]["isotope_overlaps"]):.6g} keV。当前响应预测只覆盖 1–700 keV，没有据此补出窗外探测器响应。',
            '- 该 fermion 候选有 9 个开启的 generic directions、3 个 scalar t-channel exchange，37 个 DE 坐标；使用实系数和 t-only 多项式。没有把它命名为 Higgsino 或其他确定 UV 粒子。',
            '- 它是放热两态解释，入射态占比仍是 conditional=1；不是预测出的寿命或宇宙学激发态丰度。',
            '- 完整 F 多项式、pole masses/couplings、归一化和原精度 JSON 见 results.md 的“最佳卡与完整账目”。','',
            '## 为什么与历史结果不同','',
            '1. **物理 evaluator 没有丢掉历史高分。** 三种 spin 的历史卡都精确重现原 q（本次差为 0；预先容差 1e-4）。数据、背景、核响应、profile 和 unitarity 契约逐项核对不变。历史结果是已有优化信息的固定对照，不能当作与 20 轮空 memory 随机搜索相同的起点。','',
            '2. **当前实数 F 范围仍能表示一个更高分的邻近对照。** 去掉历史小虚部后，scalar 和 fermion q 约 8.88255；以新 policy 的 G=1e-8 和 generic SP 坐标重算仍得到同样的值（差小于 6e-10）。这些是带历史信息的诊断，不是本轮新发现。vector 的原生 I tensor 尚未在有限多项式 dyad grammar 中给出精确转换，所以“36 维 generic basis”不能替代这一覆盖证明。','',
            '3. **抽样范围与可评分能力明显脱节。** 13/20 个原始提案没有可用构造。进入 DE 后，103 点因一般 s 依赖缺核匹配，74 点因冻结的 1–700 keV 响应窗无法给出所需预测；另外还有 off-grid/高阶匹配、NR 余项、五核流响应、运动学有效域及 perturbative-domain 问题。24 个数值未决点中，20 个涉及 partial waves，4 个涉及 scalar-pair loop quadrature。所有这些都无物理分数，不能当作实验排除。','',
            '这里有两种不同问题：独立 loop-induced 构造尚未实现，是实现缺口；已注册 pole 的 factorization 又要求相关方向组合，不能保证每个独立 Bernoulli mask 都可由该有限 registry 实现。后者不能解释成这些方向组合被所有物理理论禁止，也不能用随意打包或暗中重抽掩盖当前 registry 的限制。','',
            '4. **独立半概率开关不等于对复杂度均匀。** 4/16/36 方向平均开启 2/8/18 项。在 spin-1/2 条件下，恰好只开指定的一项概率为 1/65536；历史 SP 单方向不会经常被随机抽到。这里不能把非零方向数、独立参数数和构造块数混为一谈。','',
            f'5. **有限 DE 预算与 reward 必须分开看。** 本轮赢家有 37 个连续坐标，初筛只有 50 点，追加为 {ref["evaluations"]} 点；追加前后 delta q={b["q"]-base["q"]:.9f}。未给出全局最优证明。其结构代价为 {b["complexity"]["score"]}，历史为 6.5；相应 reward 惩罚差为 {0.05*(b["complexity"]["score"]-6.5):.6f}。reward 是坐标依赖的结构正则项，不是 AIC/BIC 或发现显著性；必须同时比较原始 q。','',
            f'追加 DE 的 solver success={refinement_fit["DE_converged"]}；停止说明为 `{refinement_fit["optimization_feedback"]["solver"]["message"]}`。逐代曲线见 `refinement_trace.png`，不把耗尽预算当作已收敛。','',
            '6. **学习信号太少。** 主搜索仅 2 个有分数的候选可训练经验分布。最后一次提案的学习权重为 2/(2+32)，约 0.059，后期仍很接近初始分布。扩大实际可评分覆盖比单纯增加轮数更紧迫。','',
            '7. **目前的学习范围也有限。** CPL sampler 只重加权 family / sector / t-or-st / branch 和方向开关；多项式阶数、具体 monomial 与新提案的连续参数仍重新抽取，不会利用二维残差自行推导新 F，也不会继承整组已拟合参数。每张卡内部由 DE 调参数；本次单独的赢家 refinement 才显式沿用其拟合值。因此不能把这次结果称为真实 LLM 根据物理反馈创造函数族的能力测试。','',
            '固定 scalar real-F 对照在 m=750 GeV、delta=346.9585 keV 时 q=8.88255；只把 delta 降低 10/20 keV，q 降至 6.74962/5.04038。提高 10/20 keV 的点在当前响应/halo 范围内未评分，不能赋 q=0。此诊断显示阈值附近对参数敏感，但没有证明 DE 必然失败。','',
            '## 建议下一步（本轮未暗中改规则）','',
            '- 先做构造／可评分能力预检，将缺匹配的结构留在显式待补队列；不要重复用整组 DE 消耗同一个已知缺口。不得把未知结果当作负 reward。',
            '- 保留全部基底方向和 25% 原始均匀探索；另设按开启数 K 分层的试验。若 K 在 0..n 均匀、给定 K 后均匀选方向，则每个方向的边际开启率仍是 1/2，同时不会几乎只抽到密集支持。这是另一种相关开关先验，不等于原来的独立 Bernoulli，需单独声明、比较，不能悄悄改含义。',
            '- L/CL 的独立 loop-induced 构造、通用 s 依赖核匹配、vector 的稳定相关 F 表示，以及轻 pole 的 partial-wave 数值验证仍需实际补齐；formal theory space 中保留它们不等于已可评分。',
            '- 暂无依据认为改成 MCMC 就能修复上述覆盖缺口。应先在相同有效结构、相同预算与多个 seed 下比较优化器，再讨论更换。',
            '- 当前 CPL mode 的提案由策略固定生成，mock 只传输；可选 F-family 反思关闭。这里没有验证真实 LLM 自主创造函数族的效果。','',
            '## 验证、续跑与科学边界','',
            '全量验证：1356 passed，0 failed（930.48 s）。首次受限环境运行的 14 个多进程测试因 Unix socket 权限失败，原日志保留；在与搜索相同的本地并行权限环境重跑后全部通过，没有放松测试或物理门槛。',
            f'追加优化逐点审计通过：{json.dumps(ra["point_outcomes"])}。全部参数点核查 reward 恒等式、bin+auxiliary 的 q 重建、有限 hard gate 状态和调用账目；未评分点保留空 q/reward。',
            '并发验证更新全局 validation_summary，令搜索在第 18 轮后因验证状态检查暂停；验证恢复后从同一契约续跑。screen_resume.json 核实前 18 轮 memory 保留，completed_resume_check.json 核实完成后再次恢复没有新增调用。这也暴露了全局验证状态与活动作业的耦合；以后应采用按 source hash 固定的验证证据，避免无关环境复测影响同源作业。',
            '没有修改 src、tests、数据、背景或 unitarity。新增的是目标 MD、有限配置、检查/报告脚本和不可覆盖的运行产物。',
            f'源码 {a["source_hash"]}；evaluator {a["evaluator_version"]}。数据 {a["dataset_hash"]}；背景 {a["background_hash"]}。',
            '`approximate_recast`；`global_pvalue=null`。这些 q 是当前背景/响应假设下的条件拟合改善，不是自旋偏好、粒子鉴定或新物理发现。','',
            '产物目录：`benchmarks/three_spin_cpl20_check_20261023/`。完整逐轮表、F 和账目见 `results.md`；主搜索逐点核查见 `evidence_audit.json`；历史对照见 `controls/summary.json`；追加优化及审计见 `refinement/summary.json`、`refinement/evidence_audit.json`。',
            '', '可执行的只读审计命令：', '```sh', '.venv/bin/python benchmarks/three_spin_cpl20_20261023.py audit', '```']
        (ROOT/'docs/THREE_SPIN_CPL20_CHECK_REPORT_20261023.md').write_text('\n'.join(diagnostics)+'\n')
    print(json.dumps(dict(report=str(OUT/'results.md'),best_q=None if winner is None else winner['q'],screen_counters=s['counters']),indent=2))

if __name__=='__main__':main()
