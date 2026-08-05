#!/usr/bin/env python3
"""Figure: what background-plate reconstruction can and cannot do on this film.

Dark mode, reference palette dark steps, three categorical slots — the documented
maximum that validates all-pairs in both modes. Slot 1 blue is the estimator that
shipped, slot 2 orange and slot 3 aqua the two that were rejected, held constant
across panels. Status red marks the unrecoverable region, which is a state rather
than a series.

Panel B plots gain *above* one frame on a linear axis rather than total gain on a
log axis. A log axis put every locked shot in a sliver at the floor and printed
minor ticks like 6x10^0; here a locked shot is simply a bar of zero height, which
is what "the camera did not move" should look like.
"""
import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.lines import Line2D
from matplotlib.patches import Patch, Rectangle

SURFACE = '#1a1a19'
PLANE = '#0d0d0d'
INK = '#ffffff'
INK2 = '#c3c2b7'
MUTED = '#898781'
GRID = '#2c2c2a'
AXIS = '#383835'
S1 = '#3987e5'      # slot 1 — per-pixel median, adopted
S2 = '#d95926'      # slot 2 — shorth, rejected
S3 = '#199e70'      # slot 3 — iterative spatial mask, rejected
CRIT = '#d03b3b'    # status: unrecoverable

plt.rcParams.update({
    'font.family': 'DejaVu Sans', 'font.size': 9,
    'figure.facecolor': PLANE, 'axes.facecolor': SURFACE,
    'text.color': INK2, 'axes.labelcolor': INK2,
    'xtick.color': MUTED, 'ytick.color': MUTED,
    'axes.edgecolor': AXIS, 'axes.linewidth': 0.8,
    'grid.color': GRID, 'grid.linewidth': 0.8, 'grid.linestyle': '-',
    'xtick.direction': 'out', 'ytick.direction': 'out', 'legend.frameon': False,
})

R = json.load(open('plate_results.json'))
survey = json.load(open('survey.json'))


def style(ax, xlabel=None, ylabel=None, title=None, axis='y'):
    ax.set_facecolor(SURFACE)
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    for s in ('bottom', 'left'):
        ax.spines[s].set_color(AXIS)
    ax.grid(True, axis=axis, alpha=1.0, zorder=0)
    ax.set_axisbelow(True)
    if xlabel:
        ax.set_xlabel(xlabel, color=MUTED, fontsize=8.5)
    if ylabel:
        ax.set_ylabel(ylabel, color=MUTED, fontsize=8.5)
    if title:
        ax.set_title(title, color=INK, fontsize=10.5, loc='left', pad=26,
                     fontweight='bold')


fig = plt.figure(figsize=(11.4, 12.6), dpi=150)
gs = fig.add_gridspec(4, 1, height_ratios=[0.46, 1.16, 0.94, 0.78],
                      hspace=0.86, left=0.075, right=0.972, top=0.962, bottom=0.058)

# ------------------------------------------------------------------ hero figure
axh = fig.add_subplot(gs[0]); axh.axis('off')
axh.text(0, 0.72, '15 of 40', color=INK, fontsize=42, fontweight='bold',
         va='center', ha='left', transform=axh.transAxes)
axh.text(0, 0.28, 'shots never move the camera', color=INK,
         fontsize=15, va='center', ha='left', transform=axh.transAxes)
HX = 0.405
axh.text(HX, 0.86, 'Which decides the whole method. A locked camera registers to '
                   '0.06 px and needs',
         color=INK2, fontsize=9.8, va='center', ha='left', transform=axh.transAxes)
axh.text(HX, 0.66, 'no warp at all — but it also means a character who stands still '
                   'owns those pixels',
         color=INK2, fontsize=9.8, va='center', ha='left', transform=axh.transAxes)
axh.text(HX, 0.46, 'outright, and nothing recovers what was behind them.',
         color=INK2, fontsize=9.8, va='center', ha='left', transform=axh.transAxes)
axh.text(HX, 0.20, 'measured by chained homography per shot · 40 shots of 12+ frames',
         color=MUTED, fontsize=8.6, va='center', ha='left', transform=axh.transAxes)

# ------------------------------------------- panel A: the reach of the estimator
axA = fig.add_subplot(gs[1])
E = R['estimator_sweep']
duty = np.array(E['duty']) * 100
axA.add_patch(Rectangle((60, -3), 45, 112, facecolor=CRIT, alpha=0.10,
                        edgecolor='none', zorder=1))
axA.text(102.5, 4, 'unrecoverable by any estimator:\nthe background is never once visible',
         color=CRIT, fontsize=8.6, ha='right', va='bottom', linespacing=1.6)
axA.plot(duty, E['median'], color=S1, lw=2.4, marker='o', ms=6,
         solid_capstyle='round', zorder=4)
axA.plot(duty, E['iterative'], color=S3, lw=1.5, ls=(0, (3, 3)), marker='^', ms=5,
         zorder=5)
axA.plot(duty, E['shorth'], color=S2, lw=2.2, marker='s', ms=5.5,
         solid_capstyle='round', zorder=4)
style(axA, 'how much of the time the character covers a given pixel (%)',
      'how much of the character survives\ninto the plate (%)',
      'What the method can erase')
axA.set_xlim(20, 105)
axA.set_ylim(-3, 109)
axA.legend(handles=[
    Line2D([], [], color=S1, lw=2.4, marker='o', ms=6, label='per-pixel median — adopted'),
    Line2D([], [], color=S2, lw=2.2, marker='s', ms=5.5, label='shorth — rejected'),
    Line2D([], [], color=S3, lw=1.5, ls=(0, (3, 3)), marker='^', ms=5,
           label='iterative spatial mask — rejected, ties exactly')],
    loc='lower left', labelcolor=INK2, fontsize=8.8, handlelength=2.2, ncol=3,
    bbox_to_anchor=(0.185, 1.003), columnspacing=1.5)
axA.annotate('the shorth loses where the median is already perfect: it\n'
             'prefers the least-variable samples, and a flat costume\n'
             'colour varies less than a halftone-textured painting',
             xy=(25.7, 20.2), xytext=(31.5, 74), color=S2, fontsize=8.7,
             ha='left', va='center', linespacing=1.75,
             arrowprops=dict(arrowstyle='->', color=S2, lw=1.1,
                             connectionstyle='arc3,rad=0.2'))
axA.annotate('0.3% left —\nerased outright', xy=(25, 0.3), xytext=(21.4, 14),
             color=S1, fontsize=8.8, ha='left', va='center', linespacing=1.6,
             arrowprops=dict(arrowstyle='->', color=S1, lw=1.1))

# ------------------------------------------------- panel B: how the film is shot
axB = fig.add_subplot(gs[2])
sv = sorted(survey, key=lambda s: max(s['gain_w'], s['gain_h']))
gains = np.array([max(s['gain_w'], s['gain_h']) for s in sv])
excess = gains - 1.0
cols = [S1 if g < 1.03 else (S2 if s['fails'] else S3) for g, s in zip(gains, sv)]
axB.bar(range(len(sv)), excess, color=cols, edgecolor='none', zorder=3, width=0.76)
style(axB, 'shot index, ordered by how much the camera moves',
      'canvas size, relative to one frame', 'How far each shot moves its camera')
axB.set_yticks([0, 1, 2, 3, 4, 5, 6, 7])
axB.set_yticklabels(['1x', '2x', '3x', '4x', '5x', '6x', '7x', '8x'])
axB.set_xticks(range(len(sv)))
axB.set_xticklabels([s['index'] for s in sv], fontsize=6.5)
axB.set_xlim(-0.8, len(sv) - 0.2)
axB.set_ylim(-0.06, 7.2)
axB.legend(handles=[Patch(facecolor=S1, label='locked — 15 shots, zero bar'),
                    Patch(facecolor=S3, label='moves, chain clean'),
                    Patch(facecolor=S2, label='moves, chain breaks')],
           loc='lower left', labelcolor=INK2, fontsize=8.8, handlelength=1.5,
           ncol=3, bbox_to_anchor=(0.30, 1.003), columnspacing=1.6)
axB.annotate('shot 17 is not one shot — histogram detection merged a\n'
             'panel-split montage, so this 7.7x is a sliding comic panel',
             xy=(len(sv) - 1.3, 6.72), xytext=(len(sv) - 6.5, 4.5), color=MUTED,
             fontsize=8.4, ha='right', va='center', linespacing=1.75,
             arrowprops=dict(arrowstyle='->', color=MUTED, lw=1.0))
pos = {s['index']: i for i, s in enumerate(sv)}
for tgt, lab, dx in ((28, 'shot 28', -3.4), (16, 'shot 16', -6.2)):
    i = pos[tgt]
    axB.annotate(lab, xy=(i, excess[i] + 0.10), xytext=(i + dx, 2.55),
                 color=INK2, fontsize=8.5, ha='center', va='center',
                 arrowprops=dict(arrowstyle='->', color=INK2, lw=1.0,
                                 connectionstyle='arc3,rad=-0.25'))
axB.text(pos[16] - 4.8, 3.05, 'the two plates worth looking at', color=INK2,
         fontsize=8.5, ha='center', va='center')

# ---------------------------------------------------- panel C: the gate, 4 cases
axC = fig.add_subplot(gs[3]); axC.axis('off')
axC.text(0, 1.14, 'The gate: two of the four cases have to fail',
         color=INK, fontsize=10.5, fontweight='bold', va='top',
         transform=axC.transAxes)
axC.text(0, 0.96, 'Synthetic camera over a real frame of the film, occluder placed in '
                  'world coordinates so its motion is independent of the',
         color=MUTED, fontsize=8.6, va='top', transform=axC.transAxes)
axC.text(0, 0.83, 'camera\'s. A gate that only checks the passing cases cannot tell a '
                  'working method from a metric that says yes to everything.',
         color=MUTED, fontsize=8.6, va='top', transform=axC.transAxes)
COLS = [('case', 0.0), ('camera error', 0.40), ('drift over 60f', 0.555),
        ('occluder left', 0.725), ('outcome', 0.865)]
for t, x in COLS:
    axC.text(x, 0.62, t, color=MUTED, fontsize=8.3, va='center',
             transform=axC.transAxes)
for i, g in enumerate(R['gate']):
    y = 0.47 - i * 0.137
    passing = g['verdict'] == 'PASS'
    col = S1 if passing else CRIT
    axC.plot([0.0, 1.0], [y + 0.066, y + 0.066], color=GRID, lw=0.8,
             transform=axC.transAxes, clip_on=False)
    for t, x, c, b in ((g['case'], 0.0, INK2, False),
                       (f"{g['h_err']:.3f} px", 0.40, INK2, False),
                       (f"{g['drift']:.3f} px", 0.555, INK2, False),
                       (f"{g['left']:.1f}%", 0.725, col, True),
                       ('erased' if passing else 'survives — as it must',
                        0.865, col, False)):
        axC.text(x, y, t, color=c, fontsize=8.9, va='center',
                 fontweight='bold' if b else 'normal', transform=axC.transAxes)

fig.text(0.075, 0.018,
         'Spider-Man: Across the Spider-Verse (2023) · Mumbattan sequence, 90 s, 41 shots · '
         'SIFT + RANSAC homography chained through consecutive frames · '
         'estimators swept against known truth',
         color=MUTED, fontsize=7.8)
fig.savefig('plate-measurements.png', facecolor=PLANE)
print('plate-measurements.png written')
