"""Figure for the post-hoc descriptive feasibility analysis of the v4 campaign (read-only on inputs).

Reads the latest resultado_campanha_v4/descritiva_viabilidade_*.json and writes
experiments/article_vrppdtw/article_ieee_assets/ablation_feasibility_v4.pdf (and .png).
Run with an interpreter that has matplotlib (the campaign Python has none), e.g. `py -3.14 -m ...` from the repo root.
Encoding: hue = objective vector (2D blue, 5D orange; validated pair), line style = dominance rule
(solid constraint-dominance, dashed Pareto), so identity never relies on color alone.
"""
import glob
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
SRC = sorted(glob.glob(str(HERE / 'resultado_campanha_v4' / 'descritiva_viabilidade_*.json')))[-1]
OUT = HERE.parent / 'article_vrppdtw' / 'article_ieee_assets' / 'ablation_feasibility_v4'
INST = ['a2-16', 'b2-16', 'a3-24', 'b3-24', 'a4-32', 'b4-32']
STYLE = {'factorial_2d_constraint': ('#257de0', '-', '2D, constraint-dominance'),
         'factorial_2d_pareto': ('#257de0', '--', '2D, Pareto'),
         'factorial_5d_constraint': ('#f47230', '-', '5D, constraint-dominance'),
         'factorial_5d_pareto': ('#f47230', '--', '5D, Pareto')}

data = json.loads(Path(SRC).read_text(encoding='utf-8'))['summary']
plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 9, 'axes.edgecolor': '#9c9c9c',
                     'axes.linewidth': 0.6, 'xtick.color': '#555555', 'ytick.color': '#555555'})
fig, axes = plt.subplots(2, 3, figsize=(7.2, 4.2), sharex=True, sharey=True)
for ax, inst in zip(axes.flat, INST):
    for method, (color, ls, label) in STYLE.items():
        grid = data[f'{inst}|{method}']['mean_feasible_fraction_on_grid']
        pts = [(int(k), v) for k, v in grid.items() if v is not None]
        ax.plot([p[0] for p in pts], [p[1] for p in pts], color=color, linestyle=ls, linewidth=1.6, label=label)
    ax.set_title(inst, fontsize=9, color='#222222')
    ax.set_ylim(-0.02, 1.02)
    ax.set_xlim(0, 1000)
    ax.grid(axis='y', color='#e6e6e6', linewidth=0.6)
    ax.spines[['top', 'right']].set_visible(False)
for ax in axes[1]:
    ax.set_xlabel('Evaluations')
for ax in axes[:, 0]:
    ax.set_ylabel('Feasible fraction')
handles, labels = axes[0, 0].get_legend_handles_labels()
fig.legend(handles, labels, loc='upper center', ncol=4, frameon=False, fontsize=8, bbox_to_anchor=(0.5, 1.0))
fig.tight_layout(rect=(0, 0, 1, 0.93))
fig.savefig(str(OUT) + '.pdf')
fig.savefig(str(OUT) + '.png', dpi=200)
print('written', OUT, 'from', Path(SRC).name)
