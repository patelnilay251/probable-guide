#!/usr/bin/env python3
"""Does feature matching work on this film at all?

Two effects in Spider-Verse are applied in *screen space*, after the 3D render:
halftone/Ben-Day dot screens and chromatic aberration. Screen-space texture does
not move when the camera does. If SIFT keys on the dots, it will report a camera
that never moved, and every homography will come out as identity — the whole
method would fail silently while reporting excellent inlier counts.

So: measure the motion this reports, and separately measure the motion that is
actually there, and see if they agree.
"""
import json

import cv2
import numpy as np

import plate as P


def probe(shot, gap):
    fr = P.decode(shot['start_frame'] + 6, gap + 1)
    a, b = fr[0], fr[gap]
    ga, gb = P.gray(a), P.gray(b)
    kpa, desa = P.features(ga)
    kpb, desb = P.features(gb)
    pa, pb = P.match(kpa, desa, kpb, desb)
    Hm, inl = P.homography(pa, pb)
    n_in = 0 if inl is None else int(inl.sum())
    res = P.residual(Hm, pa, pb, inl)

    # What the homography says the frame corners moved.
    corners = np.float32([[0, 0], [P.W, 0], [P.W, P.H], [0, P.H]]).reshape(-1, 1, 2)
    if Hm is not None:
        moved = cv2.perspectiveTransform(corners, Hm).reshape(-1, 2)
        span = float(np.abs(moved - corners.reshape(-1, 2)).max())
    else:
        span = float('nan')

    # Independent check: how far does the *content* actually move? Whole-frame
    # phase correlation is blind to descriptors and gives a global shift.
    from skimage.registration import phase_cross_correlation
    (sy, sx), _, _ = phase_cross_correlation(ga.astype(np.float64),
                                             gb.astype(np.float64),
                                             upsample_factor=20, normalization=None)
    return dict(idx=shot['index'], gap=gap, kp=len(kpa), matched=len(pa),
                inliers=n_in, rms=res, corner_shift=span,
                phase_shift=float(np.hypot(sx, sy)))


shots = {s['index']: s for s in json.load(open('shots-hist.json'))}
rows = []
for idx in (22, 19, 17, 36, 25):
    for gap in (2, 8, 24):
        if shots[idx]['frames'] > gap + 8:
            rows.append(probe(shots[idx], gap))

print(f"{'shot':>4} {'gap':>4} {'kp':>5} {'match':>6} {'inl':>5} {'rms px':>7} "
      f"{'H corner':>9} {'phase':>7}")
for r in rows:
    print(f"{r['idx']:>4} {r['gap']:>4} {r['kp']:>5} {r['matched']:>6} "
          f"{r['inliers']:>5} {r['rms']:>7.2f} {r['corner_shift']:>9.1f} "
          f"{r['phase_shift']:>7.1f}")
json.dump(rows, open('probe_screen.json', 'w'), indent=1)
