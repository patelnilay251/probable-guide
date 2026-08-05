#!/usr/bin/env python3
"""Figure: animation cadence recovered from the Fourier transform.

Dark mode, reference palette dark steps. Two categorical slots only, validated:
CVD dE 26.8, normal-vision 31.8, both >= 3:1 on the dark surface.
Slot 1 blue = on ones, slot 2 orange = on twos, held constant across all panels.
"""
import json

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle

import cadence2 as C

FPS = C.FPS

SURFACE = '#1a1a19'
PLANE = '#0d0d0d'
INK = '#ffffff'
INK2 = '#c3c2b7'
MUTED = '#898781'
GRID = '#2c2c2a'
AXIS = '#383835'
S_ONES = '#3987e5'    # slot 1
S_TWOS = '#d95926'    # slot 2

plt.rcParams.update({
    'font.family': 'DejaVu Sans', 'font.size': 9,
    'figure.facecolor': PLANE, 'axes.facecolor': SURFACE,
    'text.color': INK2, 'axes.labelcolor': INK2,
    'xtick.color': MUTED, 'ytick.color': MUTED,
    'axes.edgecolor': AXIS, 'axes.linewidth': 0.8,
    'grid.color': GRID, 'grid.linewidth': 0.8, 'grid.linestyle': '-',
    'xtick.direction': 'out', 'ytick.direction': 'out',
    'legend.frameon': False,
})


def style(ax, xlabel=None, ylabel=None, title=None):
    ax.set_facecolor(SURFACE)
    for s in ('top', 'right'):
        ax.spines[s].set_visible(False)
    for s in ('bottom', 'left'):
        ax.spines[s].set_color(AXIS)
    ax.grid(True, axis='y', alpha=1.0, zorder=0)
    ax.set_axisbelow(True)
    if xlabel:
        ax.set_xlabel(xlabel, color=MUTED, fontsize=8.5)
    if ylabel:
        ax.set_ylabel(ylabel, color=MUTED, fontsize=8.5)
    if title:
        ax.set_title(title, color=INK, fontsize=10.5, loc='left', pad=9,
                     fontweight='semibold')


sig = np.load('cad_sig.npy')
shots = json.load(open('shots-hist.json'))
rows = json.load(open('cad2_shots.json'))
by_idx = {s['index']: s for s in shots}

TWOS, ONES = 7, 23          # clearest examples, both > 40 frames
seg_t = C.shot_signal(sig, by_idx[TWOS])
seg_o = C.shot_signal(sig, by_idx[ONES])
r_t = next(r for r in rows if r['index'] == TWOS)
r_o = next(r for r in rows if r['index'] == ONES)

fig = plt.figure(figsize=(11.2, 11.0), dpi=150)
gs = fig.add_gridspec(4, 1, height_ratios=[0.40, 1.0, 1.15, 0.60],
                      hspace=0.78, left=0.078, right=0.975, top=0.955, bottom=0.105)

# ---------------------------------------------------------------- hero figure
axh = fig.add_subplot(gs[0]); axh.axis('off')
axh.text(0, 0.52, '63%', color=INK, fontsize=52, fontweight='bold',
         va='center', ha='left', transform=axh.transAxes)
axh.text(0.212, 0.80, 'of the runtime is animated on twos', color=INK,
         fontsize=13.5, va='center', ha='left', transform=axh.transAxes)
axh.text(0.212, 0.42, 'Recovered from the frame-difference spectrum alone — no labels, no metadata.',
         color=INK2, fontsize=9.5, va='center', ha='left', transform=axh.transAxes)
axh.text(0.212, 0.14, '24 of 41 shots  ·  1287 of 2036 frames  ·  runtime-weighted rate 16.4 fps',
         color=MUTED, fontsize=9, va='center', ha='left', transform=axh.transAxes)

# --------------------------------------------- panel A: the mechanism, visible
axA = fig.add_subplot(gs[1])
N = 40
for seg, col, lab in ((seg_o, S_ONES, 'on ones'), (seg_t, S_TWOS, 'on twos')):
    y = seg[:N] / seg[:N].mean()      # each to its own mean: one shared axis
    axA.plot(np.arange(N), y, color=col, lw=2, solid_joinstyle='round',
             solid_capstyle='round', zorder=3, label=lab)
style(axA, 'frame within the shot', 'difference, relative to shot mean',
      'How a held drawing looks:  every other frame goes quiet')
axA.set_xlim(-0.6, N - 0.4)
axA.set_ylim(0, 4.35)
axA.legend(loc='lower right', labelcolor=INK2, fontsize=9, handlelength=1.6, ncol=2,
           bbox_to_anchor=(1.0, 1.005), columnspacing=1.8)
axA.text(15.6, 3.78, f'shot {TWOS} — high, quiet, high, quiet', color=S_TWOS, fontsize=9.5,
         ha='left', va='center')
axA.text(15.6, 3.34, f'shot {ONES} — every frame carries a new drawing', color=S_ONES,
         fontsize=9.5, ha='left', va='center')

# ------------------------------------------------- panel B: the Fourier proof
axB = fig.add_subplot(gs[2])
for seg, col, lab, r in ((seg_o, S_ONES, 'on ones', r_o), (seg_t, S_TWOS, 'on twos', r_t)):
    f, m = C.norm_spectrum(seg)
    axB.plot(f, m, color=col, lw=2, solid_capstyle='round', zorder=3, label=lab)
for k, note in ((4, 'on fours'), (3, 'on threes')):
    axB.axvline(FPS / k, color=AXIS, lw=0.8, zorder=1)
    axB.text(FPS / k, 1.02, f'{note}  {FPS/k:.2f} Hz', color=MUTED, fontsize=8,
             ha='center', va='bottom')
axB.axvline(FPS / 2, color=INK2, lw=0.8, zorder=1)
axB.text(FPS / 2 - 0.1, 1.02, f'on twos  {FPS/2:.2f} Hz', color=INK, fontsize=8.5,
         ha='right', va='bottom', fontweight='bold')
style(axB, 'frequency (Hz)', 'magnitude, normalised per shot',
      'The cadence is a peak in the spectrum')
axB.set_xlim(0, FPS / 2 * 1.005)
axB.set_ylim(0, 1.30)
axB.legend(loc='lower right', labelcolor=INK2, fontsize=9, handlelength=1.6, ncol=2,
           bbox_to_anchor=(1.0, 1.005), columnspacing=1.8)
axB.annotate(f'peak {r_t["r2"]:.0f}x the median', xy=(FPS / 2 - 0.12, 0.94),
             xytext=(FPS / 2 - 1.35, 0.62), color=S_TWOS, fontsize=9.5,
             ha='right', va='center', arrowprops=dict(arrowstyle='->', color=S_TWOS, lw=1.2))
axB.text(1.15, 0.50, 'on twos is the fastest cadence a 23.98 fps signal can carry,\n'
                     'so its peak lands exactly on the Nyquist limit — the right edge.\n'
                     'on ones has nothing there: new information every frame is\n'
                     'broadband, not periodic.',
         color=MUTED, fontsize=8.8, va='center', ha='left', linespacing=1.75)

# ----------------------------------------------- panel C: cadence over 90 sec
axC = fig.add_subplot(gs[3])
for r in rows:
    sh = by_idx[r['index']]
    col = S_TWOS if r['on'] == 2 else S_ONES
    dur = sh['duration_s']
    axC.add_patch(Rectangle((sh['start_s'], 0.16), max(dur - 0.09, 0.06), 0.68,
                            facecolor=col, edgecolor='none', zorder=3))
axC.set_xlim(0, 90.05)
axC.set_ylim(0, 1.0)
axC.set_yticks([])
axC.grid(False)
style(axC, 'time in clip (seconds)', None,
      'Cadence per shot across the 90 seconds')
axC.spines['left'].set_visible(False)
axC.set_ylim(0, 1.55)
for x, lab, col, ha in ((14.0, 'Pavitr swings in', S_TWOS, 'left'),
                        (61.5, 'street — continuous motion', S_ONES, 'center')):
    axC.annotate(lab, xy=(x, 0.86), xytext=(x, 1.26), color=col, fontsize=8.8,
                 ha=ha, va='center',
                 arrowprops=dict(arrowstyle='-', color=col, lw=0.9))
for xs, lab, col in ((70.0, 'on twos', S_TWOS), (79.5, 'on ones', S_ONES)):
    axC.add_patch(Rectangle((xs, 1.44), 1.6, 0.16, facecolor=col, edgecolor='none',
                            clip_on=False))
    axC.text(xs + 2.2, 1.52, lab, color=INK2, fontsize=8.8, va='center')

fig.text(0.078, 0.028, 'Spider-Man: Across the Spider-Verse (2023) · Mumbattan sequence, 90 s · '
                       'frame difference at 96x40, Hann-windowed rFFT per shot, cut frames excluded',
         color=MUTED, fontsize=7.8)
fig.savefig('cadence-figure.png', facecolor=PLANE)
print('cadence-figure.png written')
