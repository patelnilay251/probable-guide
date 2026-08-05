#!/usr/bin/env python3
"""Is each shot one plane, or several?

A homography can align a *planar* scene under any camera motion, or any scene
under pure camera rotation. It cannot align a scene with depth under a camera
that translates: near and far objects move by different amounts, and no single
8-parameter warp covers both. This film builds its world in stacked depth planes
and moves the camera through them, so this is the question that decides whether
the plate can be sharp.

RANSAC hides it. It fits the dominant plane and calls everything else an outlier,
so the inlier RMS looks fine while a third of the frame is misaligned. So measure
the *outliers*: how many matches the best homography rejects, and how far it
misses them by. A planar scene has few rejects and small misses; a multiplane
scene has a large, structured reject population.

The control is the locked shot. With no camera translation there is no parallax
regardless of depth, so if the method is sound, shot 19 must come out clean.
"""
import json

import cv2
import numpy as np

import plate as P

shots = {s['index']: s for s in json.load(open('shots-hist.json'))}


def probe(idx, gap):
    sh = shots[idx]
    n = min(sh['frames'] - 4, gap + 1)
    fr = P.decode(sh['start_frame'] + 2, n)
    a, b = fr[0], fr[-1]
    kpa, desa = P.features(P.gray(a), n=4000)
    kpb, desb = P.features(P.gray(b), n=4000)
    pa, pb = P.match(kpa, desa, kpb, desb)
    Hm, inl = P.homography(pa, pb, thresh=2.0)
    if Hm is None:
        return None
    proj = cv2.perspectiveTransform(pb.reshape(-1, 1, 2), Hm).reshape(-1, 2)
    err = np.hypot(*(proj - pa).T)
    out = ~inl
    return dict(idx=idx, gap=int(len(fr) - 1), matched=len(pa),
                inlier_pct=round(100.0 * inl.mean(), 1),
                rms_in=round(float(np.sqrt((err[inl] ** 2).mean())), 2),
                med_out=round(float(np.median(err[out])), 1) if out.any() else 0.0,
                p90_out=round(float(np.percentile(err[out], 90)), 1) if out.any() else 0.0,
                far_pct=round(100.0 * float((err > 8).mean()), 1))


print(f"{'shot':>4} {'gap':>4} {'matched':>8} {'inlier':>7} {'rms in':>7} "
      f"{'med out':>8} {'p90 out':>8} {'>8px':>6}   reading")
for idx, note in ((19, 'locked camera - control'),
                  (22, 'locked camera - control'),
                  (28, 'crane down through the market'),
                  (36, 'swing across the city'),
                  (1, 'flight toward camera'),
                  (25, 'street, near-locked')):
    r = probe(idx, 24)
    if r is None:
        print(f"{idx:>4}   homography failed")
        continue
    verdict = ('one plane' if r['far_pct'] < 6 else
               'multiplane' if r['far_pct'] < 25 else 'strongly multiplane')
    print(f"{r['idx']:>4} {r['gap']:>4} {r['matched']:>8} {r['inlier_pct']:>6.1f}% "
          f"{r['rms_in']:>7.2f} {r['med_out']:>8.1f} {r['p90_out']:>8.1f} "
          f"{r['far_pct']:>5.1f}%   {verdict} — {note}")
