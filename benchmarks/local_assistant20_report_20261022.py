"""Summarize only this fresh local screen and its predeclared refinements."""
from pathlib import Path
import json,csv
from collections import Counter
ROOT=Path(__file__).resolve().parents[1]
S=ROOT/'benchmarks/local_assistant20_screen50_20261022';R=ROOT/'benchmarks/local_assistant20_refine3_20261022'
def readmem(b,n):return json.loads((b/f'run/memory/round_{n}.json').read_text())['memory']
def fmt(x):return f'{x:.8g}'
def polynomial(e):
 from dm_discovery.f_grammar import Expression
 p=Expression.model_validate(e).polynomial()
 return ' + '.join(f'({v:.10g})'+(f' x^{a}' if a else '')+(f' y^{b}' if b else '') for (a,b),v in sorted(p.items())) or '0'
def write():
 screen=readmem(S,20);refine=readmem(R,3)
 sa=json.loads((S/'evidence_audit.json').read_text());ra=json.loads((R/'evidence_audit.json').read_text())
 assert sa['status']==ra['status']=='passed'
 assert sa['contract']['source_hash']==ra['contract']['source_hash']
 assert sa['contract']['experiment']==ra['contract']['experiment']
 best=max(refine,key=lambda r:r['best']['reward']);b=best['best'];card=b['card']
 selected=json.loads((R/'selection.json').read_text())['selected']
 lines=['# 本地新版 20 组初筛与前 3 名复核 — 2026-10-22','',
 '本报告仅使用本轮新建 memory 与产物。初筛由本会话中的助手逐轮读取当前反馈、提交提案；没有调用外部 API 或 mock。助手已见过历史对话，因此这是未导入旧候选/旧 memory 的新起点测试，不是严格盲试。',
 '', '## 执行范围与证据','',
 '- 集群作业 7713158 与 round-100 控制器已取消并核实；已有远端产物保留。',
 '- 原先未完成的 500 点预试验单独保留并排除正式排名。其最初未读反馈时写出的第一张卡用于正式空 memory 的第一轮；没有导入预试验拟合值。',
 '- 正式初筛：20 组 × 50 DE 点；前 3 名按 reward、q、轮次排序，不静默去重。',
 '- 复核：前 3 组各 500 DE 点；沿用各组选定时的参数范围和自由参数子集。这是参数复核，不是 3 种新发现。',
 '- 数据、背景、halo、population 假设与 unitarity 门槛保持不变；本轮没有修改 src 或 tests。',
 '- 源哈希匹配的全量验证为 1311 passed / 0 failed；本轮额外重跑 tests/test_search_repair.py 与 tests/test_profile_recovery.py，17 passed。运行产物审计另行核对预算、reward、逐 bin 贡献、硬约束和失败类别。',
 '', '## 最好结果','',f'- family: {best["family"]}; q = {b["q"]:.9f}; reward = {b["reward"]:.9f}.',
 f'- m_in = {card["mass_GeV"]:.10g} GeV; delta = {card["delta_keV"]:.10g} keV; selected signal count = {b["selected_signal_count"]:.9g}.',
 f'- profiled amplitude scale = {b["amplitude_scale"]:.10g}; base coefficient = {card["coefficient_GeV_minus2"]:.10g} GeV^-2; product = {b["amplitude_scale"]*card["coefficient_GeV_minus2"]:.10g} GeV^-2.',
 f'- tested partial-wave norm = {b["fitted_partial_wave"]:.10g}, below 0.5 in the declared finite-channel/energy test. This is not a full S-matrix or UV-completion certificate.',
 '- Unitarity scope: proton/neutron charge sectors are separate; the transition and its reverse are included. Additional diagonal tree interactions are zero by the declared run hypothesis, not ruled out by data. Tested kinetic-energy nodes are 1e-5, 1e-4, 1e-3, 0.003, 0.01, 0.03, 0.06, 0.1, 0.2, 0.3, 0.5 GeV plus geometric midpoints. Other species, radiation, hadronic production and crossed high-energy channels are outside this gate; no continuous-energy certificate is claimed.',
 '- q = 2(log Lik_signal+background - log Lik_background), with common background nuisances profiled. Reward subtracts 0.05 times the implemented structural cost; this is not AIC/BIC.',
 '- approximate_recast; official_reproduction=false; global_pvalue=null. No search-calibrated discovery significance, spin measurement, relic prediction or UV particle identification follows.',
 '', '## 复核前后','', '| 初筛轮次 | 自旋/族 | 初筛 q | 500 点后 q | 复核自由参数数 | m_in [GeV] | delta [keV] |','|---|---|---:|---:|---:|---:|---:|']
 for old,new in zip(selected,refine):
  nb=new['best'];p=json.loads((R/f'proposal_{new["round"]}.json').read_text())['candidates'][0]
  lines.append(f'| {old["round"]} | {new["family"]} | {old["best"]["q"]:.7f} | {nb["q"]:.7f} | {len(p["coordinates"])} | {nb["card"]["mass_GeV"]:.8g} | {nb["card"]["delta_keV"]:.8g} |')
 lines+=['','初筛第 18 与 20 组为同一 scalar S+P transition 支持，保留为两组参数复核；不能计作两个独立理论。第 18、19 组固定各自 F，只优化 mass/delta；第 20 组联合优化 mass/delta 与四个 F 系数。三组参数维数不同，不能据此给自旋做公平的统计排序。',
 '', '## 最佳振幅与 F','', f'x = -t / ({card["reference_GeV"]:.9g} GeV)^2. The overall profiled coefficient above multiplies the following native covariants; omitted directions vanish in this tested card.','']
 for t in card.get('terms',card.get('blocks',[])):
  name=t.get('direction') or (t['contact']['left']+t['contact']['right'])
  if t.get('tensor'):name=t['tensor']+' * '+name
  lines += [f'- `{name}`: P_p(x) = {polynomial(t["proton"])}; P_n(x) = {polynomial(t["neutron"])}.']
 lines += ['', 'For scalar S/P, C_S=(m_a+m_b) ubar_N u_N and C_P=(m_a+m_b) ubar_N i gamma5 u_N. For fermion PS/PP, C_PS=(ubar_chi_b i gamma5 u_chi_a)(ubar_N u_N) and C_PP=(ubar_chi_b i gamma5 u_chi_a)(ubar_N i gamma5 u_N). These are native regular amplitude coordinates; no Lagrangian model identity is asserted.',
 '', '## 初筛全部 20 组','', '| 轮次 | 模式 | 族 | m_in [GeV] | delta [keV] | q | reward | 优化维数 | 点结果 |','|---:|---|---|---:|---:|---:|---:|---:|---|']
 rows=[]
 for row in screen:
  bb=row['best'];pp=json.loads((S/f'proposals/round_{row["round"]:02d}.json').read_text())['candidates'][0];d=dict(round=row['round'],mode=row['search_audit']['mode'],family=row['family'],mass_GeV=bb['card']['mass_GeV'],delta_keV=bb['card']['delta_keV'],q=bb['q'],reward=bb['reward'],free_coordinates=len(pp['coordinates']),outcomes=json.dumps(row['outcome_counts'],sort_keys=True));rows.append(d)
  lines.append('| '+ ' | '.join([str(d['round']),d['mode'],d['family'],fmt(d['mass_GeV']),fmt(d['delta_keV']),fmt(d['q']),fmt(d['reward']),str(d['free_coordinates']),d['outcomes']])+' |')
 with (S/'screening_table.csv').open('w') as f:
  w=csv.DictWriter(f,fieldnames=list(rows[0]));w.writeheader();w.writerows(rows)
 sectors=Counter(r['search_audit']['physics_coverage']['sector'] for r in screen)
 lines+=['','## 覆盖与未完成部分','',f'- 初筛共有 {sa["distinct_structures"]} 个结构支持（含 branch/species 标签），探索轮为 1、5、9、13、17，共 25%；20 次提案不等于 20 种独立理论。',f'- 按 sector 分配的提案数：`{dict(sectors)}`。',
 '- 这次只检验 3 种原生 covariant 内容：scalar S+P、fermion PS+PP、vector Q*S+JA；scalar/fermion 各包含弹性和吸热分支。它不是完整基底、所有 F 或所有 species 的遍历。',
 '- 未覆盖 vector 吸热、三种 spin 的放热分支、real/Majorana/所有混合相位、pole/loop 或新 F-family 注册。20 轮结束时首个 20 轮反思窗口才完成，没有执行第 21 轮的可选 family 提案。',
 '- 原始探索质量范围 1..100000 GeV（log）；delta 正支原始 1e-6..1000 keV，以质量相关 endo_fraction 采样。后续局部参数箱见每轮 proposal JSON。固定 halo SHM: rho=0.3 GeV/cm^3, v0=220, vesc=544, vlab=232 km/s。',
 '- 入射占比采用 conditional=1，不是计算出的宇宙学丰度。此次测试为 DM 核散射候选，没有新跑 SM 替代解释。',
 '', '## 发现的问题与结论边界','',
 '- 搜索分配存在短预算局限：首个吸热探索直到第 13 轮；前 12 轮最高 q 约 3.96，打开吸热分支后升至 7.59。11/20 个提案分配给 scalar 弹性。建议未来独立试验先覆盖 spin×branch，再执行至少 25% 探索的评分分配；本轮未中途改变策略。',
 '- F 相对系数范围有实际影响：scalar S/P 使用同数量级小范围时偏重相干响应，扩大相对 P 权重后改善。大无量纲相对系数不等于同样大的物理耦合；必须连同 profiled 总归一化及硬 unitarity 检查。',
 '- 50 点 DE 预算有限，未证明最优；高质量端退化和边界行为未转换为质量置信区间。不同 spin 的 F 搜索量及自由参数数不同，不能据这些分数认定 spin。',
 '- 初筛有 1 个 profile KKT 未收敛点：KKT=5.630235049e-5，门槛5e-5；三次预算内精度重试停在同一点。保持 q/reward=null，不松门槛，不作为物理排除；后续点与轮次正常继续。具体卡与诊断见 numerical_failures.json。',
 '', '## 实际账目','']
 for label,a in [('screen',sa),('refinement',ra)]:
  cnt=a['counts'];lines += [f'- {label}: DE={cnt["reserved"]["de"]}; physical={cnt["reserved"]["physics"]}; reserved profile solves={cnt["reserved"]["profile"]}; optimizer objective evaluations={cnt["optimizer_evaluations"]}; outcomes={a["outcomes"]}; real API={cnt["real_api_calls"]}; mock={cnt["mock_calls"]}; toys={cnt["toys"]}.',f'  Runtime evidence audit: passed across {a["point_artifacts_checked"]} DE artifacts; max bin+aux q reconstruction error={a["largest_feedback_reconstruction_error"]:.4g}.']
 lines+=['','Failed-point outcome counts are per DE evaluation, whereas actual physical call counts account for ledger reuse; they need not match. Ledger unresolved=0 means no pending work, not zero numerical-unresolved outcomes. Provider calls in refinement are deterministic transport of the already-selected assistant-authored cards, not three further reasoning/API calls.',
 '', '## Frozen provenance','',f'```json\n{json.dumps(sa["contract"]["experiment"],indent=2)}\n```','',f'Evaluator: `{sa["contract"]["evaluator_version"]}`; source: `{sa["contract"]["source_hash"]}`.',
 '', '## Commands','', '```sh', '.venv/bin/python benchmarks/local_assistant20_verify_20261022.py benchmarks/local_assistant20_screen50_20261022 --rounds 20 --points 50', '.venv/bin/python benchmarks/local_assistant20_verify_20261022.py benchmarks/local_assistant20_refine3_20261022 --rounds 3 --points 500', '.venv/bin/python -m pytest tests/test_search_repair.py tests/test_profile_recovery.py -q', '```', 'These audit/test commands do not launch another physics search. Do not rerun a campaign into an existing immutable output directory.','']
 target=ROOT/'docs/LOCAL_ASSISTANT20_REPORT_20261022.md';target.write_text('\n'.join(lines));(R/'best_result.json').write_text(json.dumps(b,indent=2)+'\n');print(target)
if __name__=='__main__':write()
