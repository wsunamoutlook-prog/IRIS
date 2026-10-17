"""Source-grounded status diagram; creates new vector/raster artifacts only.

This is a fresh scientific workflow figure inspired by the supplied layout.
No input image is edited and no physics, cache, or historical result is changed.
"""
from pathlib import Path
import argparse
import hashlib
import json
import os

os.environ.setdefault('MPLCONFIGDIR','/private/tmp/dm-pipeline-matplotlib')
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import FancyBboxPatch,FancyArrowPatch,PathPatch
from matplotlib.path import Path as MPath

from dm_discovery import EVALUATOR_VERSION
from dm_discovery.search import source_fingerprint

ROOT=Path(__file__).resolve().parents[1]
STAMP='2026-09-15'
EXPECTED_SOURCE='7fd6aa98e2378f671328454fd8450639a285e2ba46ac7bb3533cfb7642b387a7'
W,H=2200,1470
BLUE='#244ac8';GREEN='#22643d';RED='#bc353c';INK='#202a37';MUTED='#586575'
DONE='#216d49';TODO='#a55b19'
FONT='/System/Library/Fonts/PingFang.ttc'
TEXT=[]
MODULES=[
 dict(id=1,title='候选模型提案',color=BLUE,
      done=['有限语法与随机候选','受控 JSON／固定算符模板'],
      todo=['LLM 提案、通用理论生成'],
      note='',sources=['src/dm_discovery/grammar.py','src/dm_discovery/schemas.py']),
 dict(id=2,title='LangGraph 编排',color=BLUE,
      done=['合成主搜索的阶段编排','预算、缓存、断点恢复'],
      todo=['SM／高能基准统一接入搜索'],
      note='',sources=['src/dm_discovery/search.py','docs/DETERMINISTIC_PIPELINE.md']),
 dict(id=3,title='当前运行 Memory',color=BLUE,
      done=['成功／失败与评分记录','模型、数据、源码与阶段哈希'],
      todo=[],note='记录已完成；策略学习见模块 4',
      sources=['src/dm_discovery/search.py','src/dm_discovery/storage.py']),
 dict(id=4,title='策略更新与闭环',color=BLUE,
      done=[],todo=['根据结果更新候选分布','让记忆改变下一轮提案'],
      note='真实 LLM 调用：0',
      sources=['src/dm_discovery/search.py','src/dm_discovery/schemas.py']),
 dict(id=5,title='语法与对称性',color=GREEN,
      done=['schema／固定模板检查','d5 Higgs portal 表示核对*'],
      todo=['任意场／规范不变量枚举','通用 d≤7 生成与检查'],
      note='已有的是固定模板编译器',
      sources=['src/dm_discovery/schemas.py','src/dm_discovery/sm_portal.py','tests/test_round5_connections.py']),
 dict(id=6,title='振幅与 matching',color=GREEN,
      done=['六类 Dirac 核子模板','固定 portal：树级＋LO*'],
      todo=['通用符号振幅／任意模型','更广 matching、NLO／RG'],
      note='解析模板已有独立数值检查',
      sources=['src/dm_discovery/matching.py','src/dm_discovery/sm_portal.py','tests/test_pipeline.py']),
 dict(id=7,title='核响应与反冲谱',color=GREEN,
      done=['低能率；固定高能 O1/O4*','核响应与 halo 数值检查'],
      todo=['LZ 核输入与高 q 精度验证','高能 O1 全天然氙同位素'],
      note='高能 O1/O4 是 NR EFT 对照',
      sources=['src/dm_discovery/physics.py','src/dm_discovery/nuclear_backend.py','benchmarks/lz_round10_fixed_forward_verified_20260914/summary.json']),
 dict(id=8,title='探测器响应',color=GREEN,
      done=['合成响应与计数','NEST 平均 S1/S2*'],
      todo=['LZ 完整响应、效率与标定','实测 NR 分布验证'],
      note='平均曲线不等于完整响应 PDF',
      sources=['src/dm_discovery/detector.py','benchmarks/lz_round9_nest_means_verified_20260914/summary.json']),
 dict(id=9,title='拟合与数据评分',color=RED,
      done=['合成拟合、参数优化与评分','共享 nuisance 组件*'],
      todo=['真实 LZ 三样本联合拟合','LZ 外部约束／全局显著性'],
      note='global_pvalue = null',
      sources=['src/dm_discovery/likelihoods.py','src/dm_discovery/joint_likelihood.py','src/dm_discovery/constraints.py','benchmarks/lz_round11_readiness_20260914/summary.json']),
]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def text(ax,x,y,s,size=17,color=INK,ha='left',weight='normal',bounds=None,**kwargs):
    t=ax.text(x,y,s,fontsize=size,color=color,ha=ha,va='center',fontweight=weight,**kwargs)
    if bounds is not None:TEXT.append((t,bounds,s))
    return t


def badge(ax,x,y,label):
    done=label=='做完';color=DONE if done else TODO;width=86 if done else 110
    ax.add_patch(FancyBboxPatch((x,y-18),width,36,boxstyle='round,pad=0,rounding_size=8',
                              facecolor='#eaf5ef' if done else '#fff1e3',edgecolor='none',zorder=3))
    text(ax,x+width/2,y,label,13,color,ha='center',weight='semibold',zorder=4)


def arrow(ax,points,dashed=False):
    verts=points;path=MPath(verts,[MPath.MOVETO]+[MPath.LINETO]*(len(verts)-1))
    ax.add_patch(FancyArrowPatch(path=path,arrowstyle='-|>',mutation_scale=15,lw=1.6,
        linestyle=(0,(5,4)) if dashed else '-',color='#8e693e' if dashed else INK,zorder=1))


def card(ax,m,x,y,w,h,top=False):
    ax.add_patch(FancyBboxPatch((x,y),w,h,boxstyle='round,pad=0,rounding_size=17',
        facecolor='#ffffff' if m['id']!=4 else '#fffaf4',edgecolor=m['color'],lw=1.6,
        linestyle=(0,(5,3)) if m['id']==4 else '-',zorder=2))
    if m['id']==9:
        ax.add_patch(FancyBboxPatch((x+5,y+5),w-10,h-10,boxstyle='round,pad=0,rounding_size=14',
            facecolor='none',edgecolor=m['color'],lw=.65,zorder=2))
    bounds=(x+16,y+12,x+w-16,y+h-12)
    text(ax,x+w/2,y+35,f"{m['id']}.  {m['title']}",20 if top else 18.1,m['color'],ha='center',weight='semibold',bounds=bounds,zorder=3)
    left=x+23
    if m['done']:
        badge(ax,left,y+80,'做完')
        for j,line in enumerate(m['done']):
            text(ax,left,y+119+34*j,line,16.5 if top else 15.0,bounds=bounds,zorder=3)
    if m['todo']:
        yy=y+80 if not m['done'] else y+(195 if top else 208)
        badge(ax,left,yy,'没做完')
        for j,line in enumerate(m['todo']):
            text(ax,left,yy+39+34*j,line,16.5 if top else 15.0,bounds=bounds,zorder=3)
    if m['note']:
        ny=y+h-33
        text(ax,left,ny,m['note'],14.2 if top else 12.5,MUTED,bounds=bounds,zorder=3)


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args()
    out=ROOT/args.output;out.mkdir(parents=True,exist_ok=False)
    actual=source_fingerprint(ROOT)
    if actual!=EXPECTED_SOURCE:raise ValueError('Re-audit status labels after production source change')
    font_manager.fontManager.addfont(FONT)
    family=font_manager.FontProperties(fname=FONT).get_name()
    plt.rcParams.update({'font.family':family,'svg.fonttype':'path','axes.unicode_minus':False})
    fig=plt.figure(figsize=(22,14.7),facecolor='white');ax=fig.add_axes([0,0,1,1])
    ax.set(xlim=(0,W),ylim=(H,0));ax.axis('off')
    text(ax,70,54,'DM DISCOVERY｜当前链路与完成状态',29,weight='semibold')
    text(ax,70,104,'沿用 modified-gravity 的分层架构；“做完”仅限框内注明的能力与验证范围。',18,MUTED)
    text(ax,70,158,'AI AGENT + LANGGRAPH',21,BLUE,weight='semibold')
    text(ax,2130,158,'AI 自适应闭环：没做完',18,TODO,ha='right',weight='semibold')
    ax.plot([70,2130],[182,182],color=BLUE,lw=1.2)
    top_y,top_h,gap=265,280,34
    top_w=(2060-3*gap)/4
    xs=[70+i*(top_w+gap) for i in range(4)]
    # The strategy-return loop is a target, so both connections remain dashed.
    arrow(ax,[(xs[3]+top_w/2,top_y),(xs[3]+top_w/2,223),(xs[0]+top_w/2,223),(xs[0]+top_w/2,top_y)],True)
    text(ax,1100,220,'策略反馈 → 下一次提案：没做完',17,TODO,ha='center',bbox=dict(facecolor='white',edgecolor='none',pad=5))
    for i,m in enumerate(MODULES[:4]):card(ax,m,xs[i],top_y,top_w,top_h,True)
    for i in range(3):arrow(ax,[(xs[i]+top_w,top_y+140),(xs[i+1],top_y+140)],i==2)
    text(ax,70,651,'DETERMINISTIC PHYSICS PIPELINE',21,GREEN,weight='semibold',bbox=dict(facecolor='white',edgecolor='none',pad=3))
    text(ax,2130,651,'真实 LZ 事件分析：没做完',18,TODO,ha='right',weight='semibold',bbox=dict(facecolor='white',edgecolor='none',pad=3))
    ax.plot([70,2130],[680,680],color=GREEN,lw=1.2)
    by,bh,bgap=726,358,26
    bw=(2060-4*bgap)/5
    bx=[70+i*(bw+bgap) for i in range(5)]
    # Existing finite-grammar synthetic chain is the solid path.
    arrow(ax,[(xs[0]+top_w/2,top_y+top_h),(xs[0]+top_w/2,708),(bx[0]+bw/2,708),(bx[0]+bw/2,by)])
    text(ax,xs[0]+top_w/2+24,582,'候选模型＋参数',16,BLUE)
    # Actual result logging, explicitly restricted to the synthetic main chain.
    arrow(ax,[(bx[4]+bw/2,by),(bx[4]+bw/2,588),(xs[2]+top_w/2,588),(xs[2]+top_w/2,top_y+top_h)])
    text(ax,1530,615,'合成主链的评分／失败反馈（已接通）',16,BLUE,ha='center')
    for i,m in enumerate(MODULES[4:]):card(ax,m,bx[i],by,bw,bh)
    for i in range(4):arrow(ax,[(bx[i]+bw,by+170),(bx[i+1],by+170)])
    # Scope strips prevent the diagram from implying a completed LZ search.
    for y,color,bg,title,body in [
        (1135,GREEN,'#f0f7f2','做完｜受限合成主链',
         '有限候选 → 低能物理 → 合成响应 → 参数拟合／评分 → 留档。仅 synthetic_test。'),
        (1208,BLUE,'#f0f4fd','做完｜独立入口与基准*',
         'SM portal；高能 O1/O4 → 理论谱 → NEST 均值。没做完：统一接入主搜索及真实 LZ 似然。')]:
        ax.add_patch(FancyBboxPatch((70,y-29),2060,59,boxstyle='round,pad=0,rounding_size=10',facecolor=bg,edgecolor='none'))
        text(ax,88,y,title,17,color,weight='semibold')
        text(ax,440,y,body,16.0)
    text(ax,70,1290,'蓝色框：提案与编排',15,BLUE)
    text(ax,426,1290,'绿色框：确定性物理',15,GREEN)
    text(ax,780,1290,'红色框：统计／数据',15,RED)
    arrow(ax,[(1170,1290),(1235,1290)]);text(ax,1250,1290,'实线：已接通的受限主链',14.3)
    arrow(ax,[(1720,1290),(1785,1290)],True);text(ax,1800,1290,'虚线：尚未接通',14.3,TODO)
    text(ax,70,1345,'标注规则：实现、集成和实验验证分开判断；数值检查通过不等于核模型精度或 LZ 实验复现通过。',16,MUTED)
    text(ax,70,1395,f'核查日期 {STAMP}  ·  {EVALUATOR_VERSION}  ·  来源：实际源码与第九至十一轮产物',14,MUTED)
    fig.canvas.draw();renderer=fig.canvas.get_renderer()
    overflow=[]
    for obj,box,label in TEXT:
        extent=obj.get_window_extent(renderer).transformed(ax.transData.inverted())
        x0,x1=sorted([extent.x0,extent.x1]);y0,y1=sorted([extent.y0,extent.y1])
        if x0<box[0] or x1>box[2] or y0<box[1] or y1>box[3]:overflow.append(label)
    if overflow:raise ValueError('Text exceeds card bounds: '+repr(overflow))
    fig.savefig(out/'dm_pipeline_status_zh.png',dpi=150,facecolor='white')
    fig.savefig(out/'dm_pipeline_status_zh.svg',facecolor='white')
    plt.close(fig)
    evidence=sorted({s for m in MODULES for s in m['sources']})
    summary=dict(analysis_id='dm-pipeline-status-diagram-20260915',kind='documentation_not_new_physics_result',
        as_of=STAMP,inference_scope='synthetic_test; real LZ pipeline incomplete',
        evaluator_version=EVALUATOR_VERSION,source_hash=actual,
        dataset_hash=hashlib.sha256(json.dumps({s:sha(ROOT/s) for s in evidence},sort_keys=True).encode()).hexdigest(),
        global_pvalue=None,modules=MODULES,source_files={s:sha(ROOT/s) for s in evidence},
        layout_checks={'card_text_overflow':overflow},
        authoring_source='benchmarks/draw_dm_pipeline_status.py',
        authoring_source_sha256=sha(Path(__file__)),
        figure_files={p.name:sha(p) for p in out.glob('dm_pipeline_status_zh.*')})
    (out/'status_and_evidence.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    md=['# DM 链路图状态依据',f'核查日期：{STAMP}。只生成说明图，没有运行搜索或修改物理引擎。',
        '“做完”仅指对应行的有限能力。未完成项不因为同一框内已有代码而改标完成。',
        '实线展示已运行的受限合成主链；带 * 的能力使用独立入口/基准，尚未统一接入主搜索。',
        'PDF/效率/标定中的实验缺口、核物理精度缺口，以及 AI 策略闭环均保留为没做完。','']
    for m in MODULES:
        md += [f"## {m['id']}. {m['title']}"]
        md += ['- 做完：'+v for v in m['done']]
        md += ['- 没做完：'+v for v in m['todo']]
        md += ['- 说明：'+m['note']] if m['note'] else []
        md += ['- 证据：'+', '.join(f'`{s}`' for s in m['sources']),'']
    (out/'README.md').write_text('\n'.join(md)+'\n')
    print(json.dumps({'status':'rendered','output_dir':str(out),'card_text_overflow':overflow,
        'source_hash':actual,'physics_changed':False},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
