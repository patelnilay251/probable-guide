#!/usr/bin/env python3
"""Does the shorth actually beat the median, or does it just look busier?

The trap this project keeps hitting is a metric that rewards an artifact — the
high-frequency ratio scored scanline stripes at 3x and splat cross-hatch at
sigma 0.25. So a new estimator does not get adopted on the strength of a nicer
picture. It gets swept across occlusion duty cycles against known truth, and it
has to beat the median in the middle of the range and fail with it at the end,
because a pixel the cast never uncovers is unrecoverable by any estimator and an
estimator claiming otherwise is inventing detail.

Locked camera throughout: that isolates the estimator from registration, which is
already verified to 0.02 px on the locked case.
"""
import warnings

import cv2
import numpy as np

import plate as P

N, FW, FH = 90, 1280, 534
BLOCK = np.array([225, 40, 60], np.uint8)
src = P.decode(1180, 1)[0]


def build(duty):
    """Occluder covers a target fraction of frames at the pixels it visits.

    Travel is set from the duty: a block of width w that slides a distance d
    covers a mid-path pixel for roughly w/(w+d) of the shot.
    """
    w = 260
    travel = 0.0 if duty >= 0.999 else w * (1.0 / duty - 1.0)
    frames, ever = [], np.zeros((FH, FW), bool)
    for i in range(N):
        f = src.copy()
        u = i / (N - 1)
        x0 = int(360 + u * travel)
        y0, y1 = 120, 470
        x1 = min(x0 + w, FW)
        if x1 > x0:
            f[y0:y1, x0:x1] = BLOCK
            ever[y0:y1, x0:x1] = True
        frames.append(f)
    return np.array(frames), ever, travel


def score(plate, ever):
    left = 100.0 * ((np.abs(plate - BLOCK).max(axis=2) < 42) & ever).sum() / ever.sum()
    mse = ((plate.astype(np.float32) - src.astype(np.float32))[ever] ** 2).mean()
    return left, (10 * np.log10(255 ** 2 / mse) if mse > 0 else 99.0)


print(f"{'duty':>6} {'travel':>7} | {'median left':>12} {'median PSNR':>12} | "
      f"{'shorth left':>12} {'shorth PSNR':>12} | reading")
for duty in (0.25, 0.40, 0.55, 0.70, 0.85, 1.00):
    frames, ever, travel = build(duty)
    valid = np.ones((N, FH, FW), bool)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)
        med = np.nanmedian(frames.astype(np.float32), axis=0)
    sho, _used = P.shorth(frames, valid, k_frac=0.22)
    ml, mp = score(np.clip(med, 0, 255).astype(np.uint8), ever)
    sl, sp = score(np.clip(sho, 0, 255).astype(np.uint8), ever)
    if duty >= 0.999:
        note = ('both fail, as they must' if ml > 20 and sl > 20
                else 'GATE BROKEN: recovered a never-visible background')
    else:
        note = ('shorth wins' if sl < ml - 1 or sp > mp + 1 else
                'tie' if abs(sl - ml) < 1 else 'median wins')
    print(f"{duty:>6.2f} {travel:>7.0f} | {ml:>11.1f}% {mp:>12.2f} | "
          f"{sl:>11.1f}% {sp:>12.2f} | {note}")
