#!/usr/bin/env python3
"""Do any two shots share a camera setup?

Shot 31 gives a good plate but only has 18 frames, and with a character that
large some pixels are occluded in more than half of them — which is precisely the
case the synthetic sweep says is unrecoverable. More frames is the only real fix.

Editing offers some for free. Coverage cuts back and forth between setups, so a
later shot may return to an angle already seen, and a cut is only a discontinuity
in *time* — if the camera is in the same place, the frames are poolable and the
character will be somewhere else in them.

Tested, not assumed: match every shot's middle frame against shot 31's, and
require both a high inlier fraction and a small warp. A high inlier count with a
wild homography is a degenerate fit, which is how shot 28 produced a 153 px
"inlier RMS" earlier.
"""
import json

import cv2
import numpy as np

import plate as P

REF = 31
shots = {s['index']: s for s in json.load(open('shots-hist.json'))}


def mid_frame(idx):
    sh = shots[idx]
    return P.decode(sh['start_frame'] + sh['frames'] // 2, 1)[0]


ref = mid_frame(REF)
kpr, desr = P.features(P.gray(ref), n=4000)
corners = np.float32([[0, 0], [1280, 0], [1280, 534], [0, 534]]).reshape(-1, 1, 2)

print(f"ref = shot {REF}\n{'shot':>4} {'matched':>8} {'inliers':>8} {'inl%':>6} "
      f"{'rms':>6} {'corner shift':>13}  reading")
hits = []
for idx in sorted(shots):
    if idx == REF or shots[idx]['frames'] < 8:
        continue
    f = mid_frame(idx)
    kp, des = P.features(P.gray(f), n=4000)
    pa, pb = P.match(kpr, desr, kp, des)
    Hm, inl = P.homography(pa, pb, thresh=2.5)
    if Hm is None or inl.sum() < 20:
        continue
    moved = cv2.perspectiveTransform(corners, Hm).reshape(-1, 2)
    shift = float(np.abs(moved - corners.reshape(-1, 2)).max())
    pct = 100.0 * inl.mean()
    rms = P.residual(Hm, pa, pb, inl)
    same = pct > 55 and shift < 900 and rms < 2.0 and inl.sum() > 120
    if inl.sum() >= 40:
        print(f"{idx:>4} {len(pa):>8} {int(inl.sum()):>8} {pct:>5.1f}% {rms:>6.2f} "
              f"{shift:>13.0f}  {'SAME SETUP' if same else 'different'}")
    if same:
        hits.append(dict(index=idx, inliers=int(inl.sum()), inl_pct=round(pct, 1),
                         rms=round(rms, 3), shift=round(shift, 1),
                         H=Hm.tolist()))

json.dump(dict(ref=REF, hits=hits), open('pool.json', 'w'), indent=1)
print(f"\n{len(hits)} shot(s) share shot {REF}'s setup: {[h['index'] for h in hits]}")
