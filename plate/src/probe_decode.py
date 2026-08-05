#!/usr/bin/env python3
"""Sanity-check the decoder before trusting anything measured through it.

`-ss` before `-i` is a fast seek to the preceding keyframe. If it landed wrong,
or if frames came back duplicated, every registration number above is noise
about nothing — which is exactly the trap the earlier motion survey fell into
(it reshaped a 266-row array as 267 and reported the resulting garbage as a
1.0 px median shift).
"""
import json

import numpy as np

import plate as P

shots = {s['index']: s for s in json.load(open('shots-hist.json'))}

for idx in (22, 19, 17, 36):
    sh = shots[idx]
    fr = P.decode(sh['start_frame'] + 6, 30)
    d = np.abs(fr[1:].astype(np.int16) - fr[:-1].astype(np.int16)).mean(axis=(1, 2, 3))
    uniq = len({f.tobytes() for f in fr})
    print(f"shot {idx:>3}  decoded {len(fr):>2} frames, {uniq} unique   "
          f"mean|diff| per step: min {d.min():.3f} max {d.max():.3f}")
    print(f"          {' '.join(f'{v:.1f}' for v in d[:16])}")

# And confirm the seek lands where it claims: decode the whole clip's first
# frames sequentially and compare against a seek to frame 900.
head = P.decode(0, 1000)
seek = P.decode(900, 3)
print()
for k in range(3):
    same = np.array_equal(head[900 + k], seek[k])
    off = np.abs(head[900 + k].astype(np.int16) - seek[k].astype(np.int16)).mean()
    print(f"seek frame {900+k}: byte-identical to sequential decode = {same}"
          f"   mean|diff| {off:.4f}")
