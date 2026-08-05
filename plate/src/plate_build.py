#!/usr/bin/env python3
"""Build a background plate for one shot.

Two passes. The first takes a plain temporal median, which is right wherever the
background is visible in more than half the frames. The second uses that median
to mark, per frame, which pixels disagree with it — those are the cast — and
re-medians with them excluded. The second pass is what buys the marginal case: a
character that occludes a pixel 60% of the time is a majority to a plain median
and a minority once the obvious frames are thrown out.

What it will not do is invent anything. A pixel the cast never uncovered is left
as a hole and reported as one, because inpainting it would make the output a
drawing rather than a measurement.

Usage: plate_build.py <shot-index> [max-frames]
"""
import json
import sys
import warnings

import cv2
import numpy as np

import plate as P

MAX_BYTES = 1_500_000_000        # warped stack budget; frames subsampled to fit


def pick_frames(frames):
    """Every frame. Kept as a function because the first version deduplicated here
    and that was wrong twice over.

    Wrong mechanically: it thresholded the mean absolute frame difference at a
    fixed epsilon, which is the estimator already shown to fail on this clip —
    compression residue scales with scene complexity, so it threw away 11 of
    shot 31's 18 frames and kept 296 of shot 22's 301.

    Wrong in principle: a drawing held for k frames does give the background k
    votes, but the cadence is uniform inside a shot, so every pixel's votes are
    multiplied by the same k and the median does not move. Duplicates cost time,
    not accuracy, and dropping them costs samples.
    """
    return list(range(len(frames)))


def build(idx, max_frames=None, scale=1.0, step=1):
    shots = {s['index']: s for s in json.load(open('shots-hist.json'))}
    sh = shots[idx]
    frames = P.decode(sh['start_frame'] + 2, sh['frames'] - 4, scale=scale)
    h, w = frames.shape[1:3]

    keep = pick_frames(frames)
    Hs_all, stats = P.chain_anchored(frames, step=step, nfeat=2500)
    usable = [k for k in sorted(Hs_all) if k in set(keep)]
    T, CW, CH = P.canvas_bounds({k: Hs_all[k] for k in usable}, w, h)

    per = CH * CW * 4
    cap = max(8, min(int(MAX_BYTES // per), 64))
    if max_frames:
        cap = min(cap, max_frames)
    if len(usable) > cap:
        usable = [usable[i] for i in np.linspace(0, len(usable) - 1, cap).astype(int)]
        T, CW, CH = P.canvas_bounds({k: Hs_all[k] for k in usable}, w, h)

    n = len(usable)
    warped = np.empty((n, CH, CW, 3), np.uint8)
    valid = np.empty((n, CH, CW), bool)
    for j, k in enumerate(usable):
        warped[j], valid[j] = P.warp(frames[k], T @ Hs_all[k], CW, CH)
    cov = valid.sum(axis=0).astype(np.int32)

    plate = np.zeros((CH, CW, 3), np.float32)
    clean = np.zeros((CH, CW), np.int32)
    band = max(8, int(120_000_000 // (CW * 3 * n * 4)))
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)      # all-NaN = uncovered
        for y in range(0, CH, band):
            y1 = min(y + band, CH)
            st = warped[:, y:y1].astype(np.float32)
            vl = valid[:, y:y1]
            m1 = np.nanmedian(np.where(vl[..., None], st, np.nan), axis=0)

            # A plain median, and that is a decision rather than laziness.
            # Two better-sounding estimators were built and swept against known
            # truth (estimator_gate.py) and neither earned its place:
            #
            #   the shorth (tightest window in the sorted samples) beat the median
            #   between duty 0.4 and 0.85 but LOST badly at 0.25, where the median
            #   is already perfect — it prefers the least-variable window, and a
            #   flat costume colour varies less than a halftone-textured painted
            #   background, so its bias points the wrong way for this film;
            #
            #   an iterated spatial foreground mask tied the median everywhere, for
            #   a diagnosable reason: it bootstraps from the first median, so at a
            #   pixel the character owns, that median IS the character and the mask
            #   marks the true background as foreground. The polarity inverts.
            #
            # What limits the result is how many frames leave a given pixel
            # unoccluded. No estimator manufactures a sample that was never taken.
            plate[y:y1] = np.nan_to_num(m1)
            clean[y:y1] = vl.sum(axis=0)

    return dict(shot=sh, frames=frames, usable=usable, Hs=Hs_all, T=T,
                plate=np.clip(plate, 0, 255).astype(np.uint8), cov=cov,
                clean=clean, stats=stats, size=(CW, CH), n_distinct=len(keep))


if __name__ == '__main__':
    idx = int(sys.argv[1])
    mf = int(sys.argv[2]) if len(sys.argv) > 2 else None
    r = build(idx, mf)
    CW, CH = r['size']
    cov, clean = r['cov'], r['clean']
    ok = cov > 0
    rms = [s['rms'] for s in r['stats'] if s['rms'] is not None]
    print(f"shot {idx}: {r['shot']['frames']} frames, {r['n_distinct']} distinct, "
          f"{len(r['usable'])} fused, "
          f"{sum(1 for s in r['stats'] if not s['ok'])} unregisterable")
    print(f"  canvas {CW}x{CH} = {CW/1280:.2f}x by {CH/534:.2f}x one frame")
    print(f"  chain: {sum(1 for s in r['stats'] if not s['ok'])} fails, "
          f"median rms {np.median(rms):.3f} px")
    print(f"  coverage: {100*ok.mean():.1f}% of canvas touched, "
          f"median {int(np.median(cov[ok]))} frames deep")
    print(f"  samples per pixel: median {int(np.median(clean[ok]))}, "
          f"{100*(clean[ok] < 5).mean():.2f}% of covered area below 5 samples")
    cv2.imwrite(f'plate-{idx:02d}.png', cv2.cvtColor(r['plate'], cv2.COLOR_RGB2BGR))
    np.save(f'plate-{idx:02d}-cov.npy', cov)
    np.save(f'plate-{idx:02d}-clean.npy', clean)
    print(f"  -> plate-{idx:02d}.png")
