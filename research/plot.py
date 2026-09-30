"""Figures from saved measurements only. Optional matplotlib, not a runtime dependency."""
import argparse,json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
    ap=argparse.ArgumentParser();ap.add_argument('--out',type=Path,default=ROOT/'out/figures');args=ap.parse_args();args.out.mkdir(parents=True,exist_ok=True)
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    import numpy as np
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'svg.hashsalt':'relispline-0.5.0','axes.spines.top':False,'axes.spines.right':False,'savefig.facecolor':'white'})
    r=json.loads((ROOT/'research/results/bytes.json').read_text(encoding='utf-8'))
    fig,axs=plt.subplots(1,2,figsize=(10.8,3.9),gridspec_kw={'width_ratios':[1.6,1]},layout='constrained')
    labels=['Encoding only\n(historical cohort)','Sample selection\n(same shared format)','Actual product file\n(same zlib transport)'];xx=np.arange(3)
    for k,(source,color) in enumerate([('appliances','#177d70'),('eegmmidb','#567caa')]):
        a=next(x for x in r['encoding_only']['source_strata'] if x['source']==source)
        b=next(x for x in r['final']['table_b_strata'] if x['source']==source)
        c=next(x for x in r['final']['table_c_strata'] if x['source']==source)
        yy=[a['reduction_percent']['record_mean'],b['br_vs_point_percent']['record_mean'],c['product_vs_original_percent']['record_mean']]
        bars=axs[0].bar(xx+(k-.5)*.34,yy,.32,color=color,label=['Temperature','EEG'][k]);axs[0].bar_label(bars,fmt='%.2f',padding=3,fontsize=8)
    axs[0].set_xticks(xx,labels);axs[0].set_ylim(0,64);axs[0].set_ylabel('Mean reduction (%)');axs[0].set_title('Different comparisons — do not add');axs[0].legend(frameon=False,fontsize=9)
    for source,color in [('appliances','#177d70'),('eegmmidb','#567caa')]:
        rows=[x for part in ['scale','large'] for x in r[part]['table_c'] if x['case']['source']==source and x['case']['p']==8];rows.sort(key=lambda x:x['case']['n'])
        axs[1].plot(range(len(rows)),[x['product_vs_original_percent'] for x in rows],marker='o',color=color)
    axs[1].axhline(0,color='#b8bec2',lw=.8);axs[1].set_xticks(range(4),['512','2048','4096','8192']);axs[1].set_xlabel('Samples per curve (8 curves)');axs[1].set_ylabel('File reduction vs original (%)');axs[1].set_title('Scale includes zero and negative gains');axs[1].annotate('−48.57%\nfile growth',(3,-48.56898468639528),xytext=(-55,8),textcoords='offset points',color='#9b493a',fontsize=9)
    fig.savefig(args.out/'results.svg',metadata={'Date':None});fig.savefig(args.out/'results.png',dpi=150);plt.close(fig)
    rows=json.loads((ROOT/'research/results/budgets.json').read_text(encoding='utf-8'))
    fig,axs=plt.subplots(2,3,figsize=(11.6,6),layout='constrained')
    for i,source in enumerate(['appliances','eegmmidb']):
        for method,color in [('br','#177d70'),('joint','#b56b40')]:
            rr=sorted([x for x in rows if x['source']==source and x['method']==method],key=lambda x:x['budget_seconds']);xx=[x['budget_seconds'] for x in rr]
            for j,(key,label) in enumerate([('file_bytes','Shared file (B)'),('relative_gap','Relative bound gap'),('seconds','Measured total (s)')]):
                axs[i,j].plot(xx,[x[key] for x in rr],marker='o',label=method.upper(),color=color);axs[i,j].set_ylabel(label);axs[i,j].set_xticks([1,5,15]);axs[i,j].set_xlabel('Budget (s)');axs[i,j].set_title(['Temperature','EEG'][i]);axs[i,j].margins(y=.18)
        axs[i,0].legend(frameon=False)
    fig.suptitle('Known development cases, 128 samples × 4 curves; medians of 3 repeats; no optimum certified',fontsize=11)
    fig.savefig(args.out/'budgets.svg',metadata={'Date':None});fig.savefig(args.out/'budgets.png',dpi=150);plt.close(fig)
    print('Figures generated from stored configuration aggregates and budget records.')
if __name__=='__main__':main()
