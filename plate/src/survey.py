#!/usr/bin/env python3
"""Which shots actually move the camera far enough to build a plate wider than
one frame?

Chained consecutive homographies, not first-to-last directly: a whip pan moves
too far for descriptors to match across, but each single step is small. The cost
is drift, which accumulates over the chain — measured here, corrected later.

Run at half scale for speed and scaled back up; the answer wanted is "tens of
pixels or hundreds", so half-scale precision is ample.
"""
import json
import sys

import cv2
import numpy as np

import plate as P

SCALE = 0.5
shots = json.load(open('shots-hist.json'))
STEP = 2          # skip a frame; on-twos means half are duplicates anyway

out = []
for sh in shots:
    if sh['frames'] < 12:
        continue
    fr = P.decode(sh['start_frame'] + 2, sh['frames'] - 4, scale=SCALE)
    if len(fr) < 12:
        continue
    h, w = fr.shape[1:3]
    idxs = list(range(0, len(fr), STEP))
    feats = {}

    def get(i):
        if i not in feats:
            feats[i] = P.features(P.gray(fr[i]), n=1200)
        return feats[i]

    Hc = np.eye(3)                       # frame i -> frame 0
    chain, fails, rmss, inls = [np.eye(3)], 0, [], []
    for a, b in zip(idxs, idxs[1:]):
        kpa, desa = get(a)
        kpb, desb = get(b)
        pa, pb = P.match(kpa, desa, kpb, desb)
        Hm, inl = P.homography(pa, pb, thresh=1.5)
        if Hm is None or inl.sum() < 25:
            fails += 1
            Hm = np.eye(3)
        else:
            rmss.append(P.residual(Hm, pa, pb, inl))
            inls.append(int(inl.sum()))
        Hc = Hc @ Hm
        chain.append(Hc.copy())
        feats.pop(a, None)

    # Union of all warped frame footprints, in frame-0 coordinates.
    corners = np.float32([[0, 0], [w, 0], [w, h], [0, h]]).reshape(-1, 1, 2)
    pts = np.vstack([cv2.perspectiveTransform(corners, Hm).reshape(-1, 2)
                     for Hm in chain])
    x0, y0 = pts.min(axis=0)
    x1, y1 = pts.max(axis=0)
    s = 1.0 / SCALE
    out.append(dict(index=sh['index'], frames=sh['frames'],
                    duration_s=round(sh['duration_s'], 2),
                    pairs=len(idxs) - 1, fails=fails,
                    med_inliers=int(np.median(inls)) if inls else 0,
                    med_rms=round(float(np.median(rmss)), 3) if rmss else None,
                    canvas_w=int(round((x1 - x0) * s)),
                    canvas_h=int(round((y1 - y0) * s)),
                    gain_w=round(float((x1 - x0) / w), 2),
                    gain_h=round(float((y1 - y0) / h), 2)))
    print(f"shot {out[-1]['index']:>3}  {out[-1]['frames']:>4}f "
          f"{out[-1]['duration_s']:>6.2f}s  fails {fails:>2}/{len(idxs)-1:<3} "
          f"inl {out[-1]['med_inliers']:>4}  rms {out[-1]['med_rms']}  "
          f"canvas {out[-1]['canvas_w']}x{out[-1]['canvas_h']} "
          f"= {out[-1]['gain_w']}x by {out[-1]['gain_h']}x", flush=True)

json.dump(out, open('survey.json', 'w'), indent=1)
print(f"\n{len(out)} shots surveyed -> survey.json", file=sys.stderr)
