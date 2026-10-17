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
 dict(id=1,title='Candidate model proposals',color=BLUE,
      done=['Finite grammar; random proposals','Controlled JSON / operator templates'],
      todo=['LLM proposals; general theory generation'],
      note='',sources=['src/dm_discovery/grammar.py','src/dm_discovery/schemas.py']),
 dict(id=2,title='LangGraph workflow',color=BLUE,
      done=['Synthetic-search stage orchestration','Budgets, caching and resume'],
      todo=['SM / high-E integration into main search'],
      note='',sources=['src/dm_discovery/search.py','docs/DETERMINISTIC_PIPELINE.md']),
 dict(id=3,title='Current-run memory',color=BLUE,
      done=['Successes, failures and scores logged','Model, data, source and stage hashes'],
      todo=[],note='Logging is done; strategy learning: box 4',
      sources=['src/dm_discovery/search.py','src/dm_discovery/storage.py']),
 dict(id=4,title='Strategy update & loop',color=BLUE,
      done=[],todo=['Update proposals using evaluation results','Use memory to guide the next proposal'],
      note='Actual LLM calls: 0',
      sources=['src/dm_discovery/search.py','src/dm_discovery/schemas.py']),
 dict(id=5,title='Grammar & symmetries',color=GREEN,
      done=['Schema / fixed-template checks','d5 Higgs-portal representation checks*'],
      todo=['General fields / invariant enumeration','General d ≤ 7 generation / checks'],
      note='A fixed-template compiler is implemented',
      sources=['src/dm_discovery/schemas.py','src/dm_discovery/sm_portal.py','tests/test_round5_connections.py']),
 dict(id=6,title='Amplitudes & matching',color=GREEN,
      done=['Six Dirac nucleon templates','Fixed portal: tree level + LO*'],
      todo=['General symbolic amplitudes / models','Broader matching, NLO / RG'],
      note='Analytic templates numerically cross-checked',
      sources=['src/dm_discovery/matching.py','src/dm_discovery/sm_portal.py','tests/test_pipeline.py']),
 dict(id=7,title='Nuclear response / recoil',color=GREEN,
      done=['Low-E rates; fixed high-E O1/O4*','Nuclear / halo numerical checks'],
      todo=['LZ nuclear inputs; high-q accuracy','High-E O1: all natural-Xe isotopes'],
      note='High-E O1/O4 are NR EFT benchmarks',
      sources=['src/dm_discovery/physics.py','src/dm_discovery/nuclear_backend.py','benchmarks/lz_round10_fixed_forward_verified_20260914/summary.json']),
 dict(id=8,title='Detector response',color=GREEN,
      done=['Synthetic response and counts','Mean NEST S1/S2*'],
      todo=['Full LZ PDFs, efficiency, calibration','Validation against measured NR PDFs'],
      note='Mean curves are not full response PDFs',
      sources=['src/dm_discovery/detector.py','benchmarks/lz_round9_nest_means_verified_20260914/summary.json']),
 dict(id=9,title='Fitting & data scoring',color=RED,
      done=['Synthetic fits, optimization and scores','Shared-nuisance components*'],
      todo=['Real LZ three-sample joint fit','External bounds / global significance'],
      note='global_pvalue = null',
      sources=['src/dm_discovery/likelihoods.py','src/dm_discovery/joint_likelihood.py','src/dm_discovery/constraints.py','benchmarks/lz_round11_readiness_20260914/summary.json']),
]


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def text(ax,x,y,s,size=17,color=INK,ha='left',weight='normal',bounds=None,**kwargs):
    t=ax.text(x,y,s,fontsize=size,color=color,ha=ha,va='center',fontweight=weight,**kwargs)
    if bounds is not None:TEXT.append((t,bounds,s))
    return t


def badge(ax,x,y,label):
    done=label=='DONE';color=DONE if done else TODO;width=90 if done else 145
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
    text(ax,x+w/2,y+35,f"{m['id']}.  {m['title']}",18 if top else 15.5,m['color'],ha='center',weight='bold',bounds=bounds,zorder=3)
    left=x+23
    if m['done']:
        badge(ax,left,y+80,'DONE')
        for j,line in enumerate(m['done']):
            text(ax,left,y+119+34*j,line,15.2 if top else 13.1,bounds=bounds,zorder=3)
    if m['todo']:
        yy=y+80 if not m['done'] else y+(195 if top else 208)
        badge(ax,left,yy,'NOT DONE')
        for j,line in enumerate(m['todo']):
            text(ax,left,yy+39+34*j,line,15.2 if top else 13.1,bounds=bounds,zorder=3)
    if m['note']:
        ny=y+h-33
        text(ax,left,ny,m['note'],12.5 if top else 10.8,MUTED,bounds=bounds,zorder=3)


def main():
    p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args()
    out=ROOT/args.output;out.mkdir(parents=True,exist_ok=False)
    actual=source_fingerprint(ROOT)
    if actual!=EXPECTED_SOURCE:raise ValueError('Re-audit status labels after production source change')
    font_manager.fontManager.addfont(FONT)
    family=font_manager.FontProperties(fname=FONT).get_name()
    plt.rcParams.update({'font.family':'DejaVu Sans','svg.fonttype':'path','axes.unicode_minus':False})
    fig=plt.figure(figsize=(22,14.7),facecolor='white');ax=fig.add_axes([0,0,1,1])
    ax.set(xlim=(0,W),ylim=(H,0));ax.axis('off')
    text(ax,70,54,'DM DISCOVERY | CURRENT PIPELINE & COMPLETION STATUS',25,weight='semibold')
    text(ax,70,104,'Same layered architecture as modified gravity. DONE applies only to the stated capability and validation scope.',16,MUTED)
    text(ax,70,158,'AI AGENT + LANGGRAPH',21,BLUE,weight='semibold')
    text(ax,2130,158,'Adaptive AI loop: NOT DONE',18,TODO,ha='right',weight='semibold')
    ax.plot([70,2130],[182,182],color=BLUE,lw=1.2)
    top_y,top_h,gap=265,280,34
    top_w=(2060-3*gap)/4
    xs=[70+i*(top_w+gap) for i in range(4)]
    # The strategy-return loop is a target, so both connections remain dashed.
    arrow(ax,[(xs[3]+top_w/2,top_y),(xs[3]+top_w/2,223),(xs[0]+top_w/2,223),(xs[0]+top_w/2,top_y)],True)
    text(ax,1100,220,'Strategy feedback → next proposal: NOT DONE',17,TODO,ha='center',bbox=dict(facecolor='white',edgecolor='none',pad=5))
    for i,m in enumerate(MODULES[:4]):card(ax,m,xs[i],top_y,top_w,top_h,True)
    for i in range(3):arrow(ax,[(xs[i]+top_w,top_y+140),(xs[i+1],top_y+140)],i==2)
    text(ax,70,651,'DETERMINISTIC PHYSICS PIPELINE',21,GREEN,weight='semibold',bbox=dict(facecolor='white',edgecolor='none',pad=3))
    text(ax,2130,651,'Real LZ event analysis: NOT DONE',18,TODO,ha='right',weight='semibold',bbox=dict(facecolor='white',edgecolor='none',pad=3))
    ax.plot([70,2130],[680,680],color=GREEN,lw=1.2)
    by,bh,bgap=726,358,26
    bw=(2060-4*bgap)/5
    bx=[70+i*(bw+bgap) for i in range(5)]
    # Existing finite-grammar synthetic chain is the solid path.
    arrow(ax,[(xs[0]+top_w/2,top_y+top_h),(xs[0]+top_w/2,708),(bx[0]+bw/2,708),(bx[0]+bw/2,by)])
    text(ax,xs[0]+top_w/2+24,582,'Candidate model + parameters',16,BLUE)
    # Actual result logging, explicitly restricted to the synthetic main chain.
    arrow(ax,[(bx[4]+bw/2,by),(bx[4]+bw/2,588),(xs[2]+top_w/2,588),(xs[2]+top_w/2,top_y+top_h)])
    text(ax,1530,615,'Synthetic-chain scores / failure feedback (connected)',16,BLUE,ha='center')
    for i,m in enumerate(MODULES[4:]):card(ax,m,bx[i],by,bw,bh)
    for i in range(4):arrow(ax,[(bx[i]+bw,by+170),(bx[i+1],by+170)])
    # Scope strips prevent the diagram from implying a completed LZ search.
    for y,color,bg,title,body in [
        (1135,GREEN,'#f0f7f2','DONE | Limited synthetic chain',
         'Finite proposals → low-E physics → synthetic response → fitting / scoring → records. synthetic_test only.'),
        (1208,BLUE,'#f0f4fd','DONE | Separate benchmarks*',
         'SM portal; high-E O1/O4 → spectra → NEST means. NOT DONE: main-search integration and real LZ likelihood.')]:
        ax.add_patch(FancyBboxPatch((70,y-29),2060,59,boxstyle='round,pad=0,rounding_size=10',facecolor=bg,edgecolor='none'))
        text(ax,88,y,title,16,color,weight='semibold')
        text(ax,680,y,body,13.2)
    text(ax,70,1290,'Blue: proposals / workflow',15,BLUE)
    text(ax,426,1290,'Green: deterministic physics',15,GREEN)
    text(ax,780,1290,'Red: statistics / data',15,RED)
    arrow(ax,[(1170,1290),(1235,1290)]);text(ax,1250,1290,'Solid: connected limited chain',14.3)
    arrow(ax,[(1720,1290),(1785,1290)],True);text(ax,1800,1290,'Dashed: not connected',14.3,TODO)
    text(ax,70,1345,'Implementation, integration and experimental validation are distinct. Numerical checks do not establish nuclear-model accuracy or LZ reproduction.',13.5,MUTED)
    text(ax,70,1395,f'As of {STAMP}  ·  {EVALUATOR_VERSION}  ·  Evidence: source code and rounds 9–11 artifacts',14,MUTED)
    fig.canvas.draw();renderer=fig.canvas.get_renderer()
    overflow=[]
    for obj,box,label in TEXT:
        extent=obj.get_window_extent(renderer).transformed(ax.transData.inverted())
        x0,x1=sorted([extent.x0,extent.x1]);y0,y1=sorted([extent.y0,extent.y1])
        if x0<box[0] or x1>box[2] or y0<box[1] or y1>box[3]:overflow.append(label)
    if overflow:raise ValueError('Text exceeds card bounds: '+repr(overflow))
    fig.savefig(out/'dm_pipeline_status_en.png',dpi=150,facecolor='white')
    fig.savefig(out/'dm_pipeline_status_en.svg',facecolor='white')
    plt.close(fig)
    evidence=sorted({s for m in MODULES for s in m['sources']})
    summary=dict(analysis_id='dm-pipeline-status-diagram-en-20260915',language='en',kind='documentation_not_new_physics_result',
        as_of=STAMP,inference_scope='synthetic_test; real LZ pipeline incomplete',
        evaluator_version=EVALUATOR_VERSION,source_hash=actual,
        dataset_hash=hashlib.sha256(json.dumps({s:sha(ROOT/s) for s in evidence},sort_keys=True).encode()).hexdigest(),
        global_pvalue=None,modules=MODULES,source_files={s:sha(ROOT/s) for s in evidence},
        layout_checks={'card_text_overflow':overflow},
        authoring_source='benchmarks/draw_dm_pipeline_status_en.py',
        authoring_source_sha256=sha(Path(__file__)),
        figure_files={p.name:sha(p) for p in out.glob('dm_pipeline_status_en.*')})
    (out/'status_and_evidence.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    md=['# DM pipeline status: evidence',f'As of {STAMP}. Diagram translation only; no search was run or physics engine modified.',
        'DONE refers only to the stated capability. Unfinished items stay NOT DONE even when other capabilities in the same box are implemented.',
        'Solid arrows show the executed limited synthetic chain. Items marked * have separate entry points or benchmarks and are not yet unified in the main search.',
        'Missing experimental PDFs, efficiency and calibration, nuclear-accuracy validation, and the adaptive AI loop remain NOT DONE.','']
    for m in MODULES:
        md += [f"## {m['id']}. {m['title']}"]
        md += ['- DONE: '+v for v in m['done']]
        md += ['- NOT DONE: '+v for v in m['todo']]
        md += ['- Note: '+m['note']] if m['note'] else []
        md += ['- Evidence: '+', '.join(f'`{s}`' for s in m['sources']),'']
    (out/'README.md').write_text('\n'.join(md)+'\n')
    print(json.dumps({'status':'rendered','output_dir':str(out),'card_text_overflow':overflow,
        'source_hash':actual,'physics_changed':False},ensure_ascii=False,indent=2))


if __name__=='__main__':main()
