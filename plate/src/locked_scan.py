#!/usr/bin/env python3
"""Which locked shot will give a clean plate?

The synthetic sweep says the median erases an occluder cleanly when it covers a
given pixel in less than about a third of the frames, and fails progressively
above that. So the useful question per shot is how its cast is distributed over
that range: a character who *crosses* frame leaves every pixel briefly, a
character who *sits* owns their pixels outright and is unrecoverable.

Registration is skipped: these shots measured 1.00x canvas with 0.07-0.23 px
chain RMS, so the identity is already the right warp and SIFT would only add
cost. That is worth stating rather than assuming, which is why the survey ran
first.

One honest limit on the duty number below. Where a character never moves, the
median *becomes* the character, so those pixels report near-zero deviation —
indistinguishable from clean background by this statistic alone. Low duty is
therefore necessary but not sufficient, and the pictures still have to be looked
at. The number is here to rank candidates, not to certify them.
"""
import json

import cv2
import numpy as np

import plate as P

LOCKED = [19, 20, 21, 22, 23, 24, 25, 26, 27, 31, 32, 33, 34, 35]
shots = {s['index']: s for s in json.load(open('shots-hist.json'))}
cad = {r['index']: r for r in json.load(open('cad2_shots.json'))}

print(f"{'shot':>4} {'dur':>6} {'used':>5} | {'duty<.35':>9} {'.35-.6':>7} "
      f"{'>.6':>6} | {'plate vs frame':>14}  reading")
rows = []
for idx in LOCKED:
    sh = shots[idx]
    step = 2 if cad.get(idx, {}).get('on') == 2 else 1     # measured cadence, not a guess
    fr = P.decode(sh['start_frame'] + 2, sh['frames'] - 4)[::step]
    n = len(fr)
    if n < 12:
        continue
    st = fr.astype(np.float32)
    med = np.median(st, axis=0)
    dev = np.abs(st - med[None]).max(axis=3)
    mad = np.median(dev, axis=0)
    thr = np.maximum(2.5 * mad, 12.0)
    duty = (dev > thr[None]).mean(axis=0)

    lo = float((duty < 0.35).mean())
    mid = float(((duty >= 0.35) & (duty < 0.6)).mean())
    hi = float((duty >= 0.6).mean())
    # How much the plate differs from a representative frame: a plate identical
    # to its frames means nothing was removed.
    ref = fr[n // 2].astype(np.float32)
    delta = float(np.abs(med - ref).mean())
    reading = ('nothing to remove' if delta < 4 else
               'cast largely static' if hi > 0.06 else
               'cast crosses — good candidate')
    print(f"{idx:>4} {sh['duration_s']:>6.2f} {n:>5} | {100*lo:>8.1f}% {100*mid:>6.1f}% "
          f"{100*hi:>5.1f}% | {delta:>14.1f}  {reading}")
    rows.append(dict(index=idx, n=n, duty_lo=round(lo, 4), duty_mid=round(mid, 4),
                     duty_hi=round(hi, 4), delta=round(delta, 2), reading=reading))
    cv2.imwrite(f'lp-{idx:02d}.png', cv2.cvtColor(
        np.clip(med, 0, 255).astype(np.uint8), cv2.COLOR_RGB2BGR))

json.dump(rows, open('locked_scan.json', 'w'), indent=1)
