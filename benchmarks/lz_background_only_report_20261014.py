"""Summarize immutable paired-profile outputs; no fitting or result rewriting."""
from pathlib import Path
import argparse
import json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
NAMES = {
    'reference': ('参考模型', 'Reference'),
    'split_selection': ('低/高能选择效率分开', 'Split selection'),
    'correlated_errors': ('未知协方差的替代设定', 'Covariance diagnostic'),
    'I125_other_high': ('I125剩余分支能量上端', 'I125 energy endpoint'),
    'high_charge_0p8': ('高能EC电荷比0.8（未标定）', 'High-energy charge 0.8'),
    'high_charge_1p0': ('高能EC电荷比1.0（未标定）', 'High-energy charge 1.0'),
    'transfer_half': ('MSSI转移系数×0.5（未标定）', 'MSSI transfer x0.5'),
    'transfer_double': ('MSSI转移系数×2（未标定）', 'MSSI transfer x2'),
    'control_contamination': ('允许MSSI控制样本杂质', 'Control contamination'),
}


def report(folder):
    summary = json.loads((folder/'summary.json').read_text())
    rows = json.loads((folder/'rows.json').read_text())
    checks = json.loads((folder/'checks.json').read_text())
    assert len(rows) == 36 and summary['status'] == 'passed'
    primary = [r for r in rows if r['candidate'] == 'C1_A14']
    conditions = list(NAMES)
    candidates = ['C1_A14', 'C2_AA', 'R3b_A14_A2', 'R3c_A14_A8']
    colors = ['#006b52', '#64748b', '#6355bd', '#b85e28']
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 10})
    fig, axes = plt.subplots(1, 2, figsize=(12.7, 5.4), gridspec_kw={'width_ratios': [1.15, 1]})
    y = np.arange(len(conditions))
    for label, color in zip(candidates, colors):
        values = [next(r['q_uncalibrated'] for r in rows if r['condition'] == name and r['candidate'] == label) for name in conditions]
        axes[0].plot(values, y, 'o-', lw=1, ms=4, color=color, label=label.replace('_', ' '))
    axes[0].set_yticks(y, [NAMES[n][1] for n in conditions])
    axes[0].invert_yaxis()
    axes[0].set_xlim(0, 10)
    axes[0].set_xlabel(r'Uncalibrated improvement $2\Delta\log\mathrm{Lik}$')
    axes[0].set_title('Four frozen amplitudes; background refitted')
    axes[0].legend(loc='lower left', fontsize=8)
    axes[1].barh(y, [r['null_background_window'] for r in primary], color='#9a431a', height=.55)
    axes[1].set_yticks(y, ['']*len(y))
    axes[1].invert_yaxis()
    axes[1].set_xscale('log')
    axes[1].axvline(1, color='black', ls='--', lw=1)
    axes[1].set_xlim(1e-4, 2)
    axes[1].set_xlabel('H0 expected background in known-event window')
    axes[1].set_title('One observed event in this diagnostic window')
    for ax in axes:
        ax.spines[['top', 'right']].set_visible(False)
        ax.grid(axis='x', alpha=.2)
        ax.set_axisbelow(True)
    fig.suptitle('LZ conditional background comparison | approximate recast', fontsize=14)
    fig.text(.5, .012, 'Fixed moment-response family. No calibrated significance or true-tail upper limit.', ha='center', fontsize=9)
    fig.tight_layout(rect=[0, .045, 1, .94])
    fig.savefig(folder/'background_comparison.png', dpi=180)
    plt.close(fig)

    reference = primary[0]
    contamination = next(r for r in primary if r['condition'] == 'control_contamination')
    reference_null = json.loads((folder/'reference/H0/diagnostics.json').read_text())
    contamination_null = json.loads((folder/'control_contamination/H0/diagnostics.json').read_text())
    control_gain = reference_null['parts']['MSSI_disjoint']-contamination_null['parts']['MSSI_disjoint']
    total_gain = reference_null['nll']-contamination_null['nll']
    frac = reference['improvement_parts']['science_known_window']/reference['q_uncalibrated']
    tables = ['| 背景设定 | H0 NLL | H0+DM NLL | q（未校准） | DM选后期望数 | H0窗口背景期望 |',
              '|---|---:|---:|---:|---:|---:|']
    for r in primary:
        tables.append(f"| {NAMES[r['condition']][0]} | {r['null_nll']:.6f} | {r['best_nll']:.6f} | {r['q_uncalibrated']:.6f} | {r['fitted_signal_count']:.6f} | {r['null_background_window']:.6g} |")
    ranking = []
    for name in conditions:
        group = sorted([r for r in rows if r['condition'] == name], key=lambda r: -r['q_uncalibrated'])
        ranking.append(f"- {NAMES[name][0]}："+' > '.join(r['candidate'] for r in group))
    mask_rows = []
    for name in ('reference', 'split_selection', 'high_charge_0p8'):
        d = json.loads((folder/name/'H0_leave_window_out/diagnostics.json').read_text())
        mask_rows.append(f"| {NAMES[name][0]} | {sum(d['known_window'].values()):.6g} | {sum(d['candidate_cell'].values()):.6g} |")
    nll_errors = []
    kkt = []
    for p in folder.glob('*/*/diagnostics.json'):
        nll_errors.append(abs(json.loads(p.read_text())['independent_nll_error']))
    for p in folder.glob('*/*/fit.json'):
        kkt.append(json.loads(p.read_text())['kkt'])
    exact = [c for c in checks if c['kind'] == 'direct_EC_quadrature']
    grad = [c for c in checks if c['kind'] == 'gradient']
    restart = [c for c in checks if c['kind'] == 'alternate_start']
    qs = [r['q_uncalibrated'] for r in primary]
    mus = [r['fitted_signal_count'] for r in primary]
    scales = [r['amplitude_scale_ratio_to_reference'] for r in rows]
    text = f'''# LZ纯背景与DM比较：2026-10-14

在本轮九种已声明的背景设定中，四个冻结振幅仍有正的条件拟合改善。
参考最佳候选C1的q范围为{min(qs):.6f}–{max(qs):.6f}，选后DM期望数
为{min(mus):.6f}–{max(mus):.6f}。这只描述已检查的固定moment响应家族，
没有证明真实背景尾部足够小，也没有排除纯背景解释。

## 固定了什么、实际拟合了什么

使用当前四个已验证端点C1、AA控制C2、R3b、R3c，固定各自质量、分裂、
F表达式、相对p/n耦合、反冲谱与信号响应。每个背景条件重新拟合H0和
四个H1的背景/校准参数及共同信号强度。质量等参数没有重新搜索。
共同振幅尺度相对各自参考拟合的变化范围为
{(min(scales)-1)*100:.4f}%到{(max(scales)-1)*100:.4f}%。

实际science=1710、prompt=66、delayed=55事件，AC控制3事件、MSSI不相交控制
25事件；每个主要样本952个二维bin，空bin也参与。没有添加新数据或宽尾模型。

## C1在各背景条件下的结果

{chr(10).join(tables)}

q=2(NLL_H0-NLL_H1)。同一行的H0/H1使用同样辅助数据及背景假设。
不同协方差设定的Gaussian归一化不同，不能拿它们的原始总NLL互相排名。
选择效率/高能均值/控制转移等设定不是经过校准的联合置信区间。

## 纯背景能不能比原来的DM模型分数更好？实际出现了，但来源要分清

允许12个MSSI不相交控制bin各有一个非负未知杂质计数后，纯背景NLL从
{reference['null_nll']:.6f}降到{contamination['null_nll']:.6f}，确实低于原参考
背景+DM的{reference['best_nll']:.6f}。这一变化增加了12个背景参数。
纯背景NLL改善{total_gain:.6f}中，{control_gain:.6f}（{100*control_gain/total_gain:.2f}%）
来自MSSI控制样本，已知异常窗口的NLL变化仅
{contamination_null['parts']['science_known_window']-reference_null['parts']['science_known_window']:.6g}。

在相同杂质背景下，加入DM的NLL进一步降到{contamination['best_nll']:.6f}，
q仍为{contamination['q_uncalibrated']:.6f}。
所以这个原始拟合分数反超并没有解释掉异常事件；它主要暴露原控制样本
纯MSSI归因的限制。更多自由参数带来的总分提高不能直接当作更强物理证据，
本轮没有用未校准的参数惩罚把它宣布为首选背景模型。

四个冻结候选按本轮q的排序：

{chr(10).join(ranking)}

这些差别很小，没有统计校准；不能据此认定某自旋结构被实验识别。

## 改善来自哪里

诊断窗口沿用此前已知事件定义：S1c>=450 phd、log10(S2c)<=4。
窗口含1个观测事件；该定义不是盲选区。
参考C1总改善{reference['q_uncalibrated']:.9f}中，窗口贡献
{reference['improvement_parts']['science_known_window']:.9f}，占{frac*100:.2f}%；
其余science区贡献{reference['improvement_parts']['science_other']:.9f}，
veto、控制与辅助项合计贡献
{sum(v for k,v in reference['improvement_parts'].items() if not k.startswith('science')):.9f}。
因此该偏好主要由高能异常区域驱动。各项是同一组整体拟合端点的NLL差分解，
不是分别独立拟合出来的统计显著性。

将窗口观测和期望一起屏蔽、仅用其余数据拟合H0，再外推窗口：

| 设定 | 窗口背景期望 | 事件所在bin背景期望 |
|---|---:|---:|
{chr(10).join(mask_rows)}

不能把这些期望数当成该事件来自背景的概率，也不能把已知窗口诊断当成
盲预测检验。固定尾部形状下的微小外推值不约束未建模的稀有过程。

## 验证与运行记录

- 项目原有完整验证：656项通过；物理源码未修改。
- 最终运行45个主端点（9个H0、36个H1），6个复起点、3个遮罩H0。
- 最终运行{summary['profile_attempts']}次profile启动，
  {summary['converged_attempts']}次通过；{summary['optimizer_evaluations']}次优化目标调用。
- 前一轮{summary['previous_run_attempts']}次启动保留；合计
  {summary['combined_profile_attempts']}次，未超过90次预算。
- 接受端点最大KKT残差：{max(kkt):.6g}，容差5e-5。
- 独立Poisson/Gaussian NLL最大误差：{max(nll_errors):.6g}，容差1e-8。
- 复起点最大|deltaNLL|：{max(abs(c['delta_nll']) for c in restart):.6g}，容差1e-3。
- 有限差分梯度最大缩放误差：{max(c['maximum_scaled_error'] for c in grad):.6g}，容差2e-4。
- 六个端点的直接EC积分复核：最大|deltaNLL|=
  {max(abs(c['delta_nll']) for c in exact):.6g}，最大归一化形状L1=
  {max(c['max_normalized_line_L1'] for c in exact):.6g}，候选格EC最大相对误差=
  {max(c['candidate_EC_relative_error'] for c in exact):.6g}，均通过预设容差。
- 数值积分复核共享物理响应假设，不是新的独立探测器尾部校准。
- 原输入及源码哈希保持不变；新理论计算、API调用和显著性toys均为0。

第一次运行的冷启动H0已到达相近NLL，但未通过KKT阈值，因此不作为通过端点。
失败输出及原driver保留在`benchmarks/lz_background_only_20261014/`。
随后只调整可行初始点，没有改变目标函数、背景宽度或收敛阈值。

## 可以和不可以得出的结论

本轮没有找到：在这些有明确来源或已声明条件假设的背景替代设定下，
让当前四个冻结候选的DM改善消失的情景。
但这不等于纯背景被排除：所有情景仍共享同类moment尾部，未知的高能EC
非Gaussian尾、AC/MSSI选后二维形状、控制转移协方差及未列出分支仍是缺口。
尤其不能将“九种设定都通过”理解为完整覆盖背景模型空间。

高能EC电荷比0.8/1.0、MSSI转移0.5/2以及未知协方差都是敏感性情景，
没有获得相应校准数据就不能声称它们围住真实背景。
下一步最有价值的输入仍是本次运行/选择对应的背景二维模板与nuisance变化，
或可独立测量该区域泄漏的校准/控制样本。

Inference tier: `{summary['inference_tier']}`。
Official reproduction: false。Local p-value: null。Global p-value: null。
Evaluator: `{summary['evaluator_version']}`。
Driver: `{summary['driver_version']}`。
Source hash: `{summary['source_hash']}`。
Dataset hash: `{summary['dataset_hash']}`。

## 文件与命令

- 目标及预声明：`docs/LZ_BACKGROUND_ONLY_GOALS_20261014.md`
- 完整结果：`{folder.relative_to(ROOT)}/comparison.csv`
- 诊断、失败记录及输入清单：同一结果目录中的JSON文件。
- 比较图：`{folder.relative_to(ROOT)}/background_comparison.png`

在项目根目录，以新输出目录运行：

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 .venv/bin/python benchmarks/lz_background_only_20261014.py --output benchmarks/lz_background_only_repeat
```

这条命令会重新进行有限profile；已有目录会拒绝覆盖。它不是新理论搜索。
'''
    dest = ROOT/'docs/LZ_BACKGROUND_ONLY_REPORT_20261014.md'
    dest.write_text(text)
    print(dest)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--results', type=Path, required=True)
    args = parser.parse_args()
    report(args.results.resolve())
