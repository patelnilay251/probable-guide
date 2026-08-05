#!/usr/bin/env python3
"""Compare background estimators against known truth across occlusion duty.

Every estimator here gets swept, not spot-checked, because the failure this
project keeps repeating is a metric that rewards an artifact — the
high-frequency ratio scored scanline stripes as a 3.3x gain, then splat
cross-hatch as 1.21x. The shorth already fell to this sweep: it beat the median
in the middle of the range and lost badly at duty 0.25, because it prefers the
least-variable window and a flat costume colour is less variable than a
halftone-textured painted background. One duty value would have hidden that.

Two requirements to be adopted:
  * never lose to the plain median anywhere in the range;
  * still fail at duty 1.00, where the background is never visible and any
    estimator reporting success is inventing detail.

Locked camera throughout, isolating the estimator from registration (already
verified to 0.02 px on the locked case).
"""
import warnings

import numpy as np

import plate as P

N, FW, FH = 36, 1280, 534
BLOCK = np.array([225, 40, 60], np.uint8)
src = P.decode(1180, 1)[0]


def build(duty):
    w = 260
    travel = 0.0 if duty >= 0.999 else w * (1.0 / duty - 1.0)
    frames, ever = [], np.zeros((FH, FW), bool)
    for i in range(N):
        f = src.copy()
        x0 = int(360 + (i / (N - 1)) * travel)
        x1, y0, y1 = min(x0 + w, FW), 120, 470
        if x1 > x0:
            f[y0:y1, x0:x1] = BLOCK
            ever[y0:y1, x0:x1] = True
        frames.append(f)
    return np.array(frames), ever, travel


def score(plate, ever):
    p = np.clip(plate, 0, 255).astype(np.uint8)
    left = 100.0 * ((np.abs(p - BLOCK).max(axis=2) < 42) & ever).sum() / ever.sum()
    mse = ((p.astype(np.float32) - src.astype(np.float32))[ever] ** 2).mean()
    return left, (10 * np.log10(255 ** 2 / mse) if mse > 0 else 99.0)


print(f"N = {N} frames, locked camera\n"
      f"{'duty':>6} {'travel':>7} | {'median':>16} | {'shorth':>16} | "
      f"{'iterative mask':>16} {'holes':>7} | verdict")
print('-' * 104)
worse = []
for duty in (0.25, 0.40, 0.55, 0.70, 0.85, 1.00):
    frames, ever, travel = build(duty)
    valid = np.ones(frames.shape[:3], bool)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        med = np.median(frames.astype(np.float32), axis=0)
    sho, _ = P.shorth(frames, valid, k_frac=0.22)
    it, _cnt, hole = P.iterative_plate(frames, valid, iters=3)

    ml, mp = score(med, ever)
    sl, sp = score(sho, ever)
    il, ip = score(it, ever)
    hp = 100.0 * hole[ever].mean()

    if duty >= 0.999:
        v = ('all fail, as they must' if min(ml, sl, il) > 20
             else 'GATE BROKEN: invented a never-visible background')
    elif il > ml + 1.0:
        v = 'iterative LOSES to median'
        worse.append(duty)
    elif il < ml - 1.0 or ip > mp + 1.0:
        v = 'iterative wins'
    else:
        v = 'tie with median'
    print(f"{duty:>6.2f} {travel:>7.0f} | {ml:>9.1f}% {mp:>5.1f}dB | "
          f"{sl:>9.1f}% {sp:>5.1f}dB | {il:>9.1f}% {ip:>5.1f}dB {hp:>6.1f}% | {v}")

print('-' * 104)
print('iterative mask: ADOPT' if not worse else
      f'iterative mask: REJECT — loses to the plain median at duty {worse}')
