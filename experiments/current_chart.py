"""Recreate the stock MID figure from simulated traces using matplotlib."""
import csv
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root=Path(__file__).resolve().parents[1]
fig,(ax,lcd)=plt.subplots(2,1,figsize=(10,5.6),height_ratios=[3,1],sharex=True)
fig.subplots_adjust(left=.09,right=.97,top=.83,bottom=.14,hspace=.19)
fig.text(.09,.93,"Stock 1.3K-FA   /   Starting in MID",size=18,weight="bold",color="#182737")
fig.text(.09,.872,"Startup Lab    7.140 MHz   ·   15 W simulated drive   ·   50 ohms   ·   23 °C ambient   ·   fixed 55% efficiency",color="#465768")
for file,name,label,color in [
    ("equilibrium","30_09_20_D.pk2","Sep 2020 D","#ad5106"),
    ("equilibrium","09_11_21_B_V3.pk2","Nov 2021 B and C","#3754b6"),
    ("plateau","21_09_22_A_V3.pk2","Sep 2022 A","#933f87"),
    ("plateau","08_06_26_A_V3.pk2","Jun 2026 A","#007f71")]:
    with (root/"evidence"/("carrier-"+file+".csv")).open() as f:
        data=[r for r in csv.DictReader(f) if r["build"]==name]
    t=[int(r["ms"])/1000 for r in data]
    ax.plot(t,[float(r["temp"]) for r in data],label=label,color=color,lw=2.6)
    if file=="equilibrium" and "20_D" in name:
        lcd.step(t,[int(r["lcd"].split()[-2]) for r in data],color=color,where="post",lw=2)
        lcd.axvspan(179,243,color=color,alpha=.12)
        lcd.text(211,88.5,"64 s",ha="center",color=color)
ax.set(ylabel="Heatsink (°C)",ylim=(20,100),xlim=(0,360))
ax.legend(frameon=False,loc="lower right",ncol=2,fontsize=9)
ax.text(202,94,"MID held",color="#ad5106")
ax.text(219,57,"Reduced to LOW",color="#3754b6")
lcd.set(ylabel="2020 LCD (°C)",ylim=(87,92),yticks=[88,89,90,91],xlabel="Simulated seconds after PTT")
lcd.set_xticks(range(0,361,30))
for a in (ax,lcd):
    a.spines[:].set_visible(False)
    a.grid(color="#d7e1e7",linewidth=.7)
    a.tick_params(length=0,pad=6,colors="#384c5f")
fig.savefig(root/"docs/images/mid-thermal.png",dpi=130)
