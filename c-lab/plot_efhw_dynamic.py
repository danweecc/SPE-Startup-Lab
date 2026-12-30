"""Optional chart for the verified EFHW dynamic comparison."""
import csv
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np

folder=Path(sys.argv[1])
with (folder/'summary.csv').open() as src:
    rows=[r for r in csv.DictReader(src) if r['group'].isdigit()]
y=np.arange(len(rows))
fig,(a,b)=plt.subplots(1,2,figsize=(10,6.3),sharey=True)
fig.subplots_adjust(top=.80,bottom=.13,left=.12,right=.94,wspace=.22)
fig.text(.038,.93,'EFHW tuning at 5 W',fontsize=20,weight='bold',color='#122f39')
fig.text(.038,.876,'37 paired hardware profiles    /    Detector dynamics on both paths    /    Radio foldback on stock',fontsize=11,color='#426069')
for key,c,name,offset in [('left','#365da2','Stock',-.18),('right','#007c68','AUTO',.18)]:
    counts=[int(r[key+'_usable']) for r in rows]
    a.barh(y+offset,counts,.31,color=c,label=name)
    for i,r in enumerate(rows):
        a.text(counts[i]+.5,i+offset,str(counts[i]),va='center',fontsize=8,color=c)
        if r['common']=='0':
            if key=='left':
                b.text(.1,i,'No common completion',va='center',fontsize=9,color='#627983')
            continue
        sec=float(r[key+'_ms'])/1000
        b.barh(i+offset,sec,.31,color=c)
        b.text(sec+.18,i+offset,f'{sec:.2f}',va='center',fontsize=8,color=c)
for ax,title in [(a,'Matches at SWR ≤ 1.50   /   37'),(b,'Median simulated seconds')]:
    ax.set_title(title,loc='left',pad=12,fontsize=12,weight='bold')
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0,labelsize=10)
    ax.set_axisbelow(True)
    ax.grid(axis='x',color='#dee6ed')
    ax.set_ylim(len(rows)-.5,-.5)
a.set_yticks(y,[f"{int(r['group'])/1000:.3f}" for r in rows])
a.set_xlim(0,41)
a.set_xticks([0,10,20,30,37])
b.set_xlim(0,1.2*max(float(r['left_ms'] or 0) for r in rows)/1000)
a.legend(loc='lower left',bbox_to_anchor=(0,-.22),ncol=2,frameon=False)
fig.text(.46,.027,'MHz   /   Timing includes only common completions.',fontsize=9,color='#426069')
fig.savefig(folder/'comparison.png',dpi=155)
