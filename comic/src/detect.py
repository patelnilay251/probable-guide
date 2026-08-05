#!/usr/bin/env python3
"""Shot detection and animation-rate measurement.

Frame-difference detection fails on this film for a specific reason: characters
are animated on twos, threes and fours, so a drawing is held for several frames.
The difference signal therefore sits at zero and then spikes when the next
drawing appears, and a threshold reads that spike as a cut. On a 90s clip that
produced four "shots" of 0.17s each inside one continuous aerial move.

So cuts are found from colour *distribution* distance instead: a new drawing of
the same shot barely moves the histogram, a genuine cut moves it a lot.

The held-frame structure that breaks the naive method is itself the signal for
effective frame rate, so both come out of one pass.
"""
import json
import numpy as np

W, H = 96, 40
FPS = 24000 / 1001
BINS = 8  # per channel -> 512-bin joint histogram


def load(path='frames.raw'):
    a = np.fromfile(path, dtype=np.uint8)
    return a.reshape(-1, H, W, 3).astype(np.float32) / 255.0


def histograms(frames):
    """Joint RGB histogram per frame, L1-normalised."""
    q = np.clip((frames * BINS).astype(np.int32), 0, BINS - 1)
    idx = (q[..., 0] * BINS + q[..., 1]) * BINS + q[..., 2]      # (N, H, W)
    flat = idx.reshape(len(frames), -1)
    out = np.zeros((len(frames), BINS ** 3), dtype=np.float32)
    for i, row in enumerate(flat):
        out[i] = np.bincount(row, minlength=BINS ** 3)
    return out / out.sum(axis=1, keepdims=True)


def pixel_delta(frames):
    """Mean absolute pixel change. Near-zero means the frame was held."""
    d = np.abs(np.diff(frames, axis=0)).mean(axis=(1, 2, 3))
    return np.concatenate([[0.0], d])


def hist_distance(hists):
    """Chi-squared distance between consecutive histograms."""
    a, b = hists[:-1], hists[1:]
    chi = 0.5 * np.sum((a - b) ** 2 / (a + b + 1e-8), axis=1)
    return np.concatenate([[0.0], chi])


def held_runs(delta, eps=0.004):
    """Lengths of consecutive-identical-frame runs → the animation cadence.

    eps is above zero because the encode is lossy: a genuinely held drawing
    still differs by a little compression noise.
    """
    runs, cur = [], 1
    for d in delta[1:]:
        if d < eps:
            cur += 1
        else:
            runs.append(cur)
            cur = 1
    runs.append(cur)
    return np.array(runs)


def find_cuts(chi, delta, chi_th=0.30, min_len=5):
    """Cut = large histogram jump, with a floor on shot length.

    min_len is 5 frames (~0.21s). Real cuts that fast exist in this film, but
    they cannot be told apart from cadence spikes by this method, so the floor
    is stated rather than hidden — it is the known limitation of the approach.
    """
    cand = [i for i in range(1, len(chi)) if chi[i] >= chi_th]
    cuts = []
    for c in cand:
        if not cuts or c - cuts[-1] >= min_len:
            cuts.append(c)
        elif chi[c] > chi[cuts[-1]]:
            cuts[-1] = c  # keep the stronger of two close candidates
    return cuts


def segment(cuts, n):
    starts = [0] + [c for c in cuts if 0 < c < n]
    shots = []
    for i, a in enumerate(starts):
        b = (starts[i + 1] - 1) if i + 1 < len(starts) else n - 1
        if b < a:
            continue
        shots.append({'index': len(shots), 'start_frame': int(a), 'end_frame': int(b),
                      'frames': int(b - a + 1), 'start_s': a / FPS,
                      'duration_s': (b - a + 1) / FPS,
                      'key_frame': int(a + (b - a) // 2)})
    return shots


if __name__ == '__main__':
    frames = load()
    print(f'{len(frames)} frames, {len(frames)/FPS:.1f}s')
    delta = pixel_delta(frames)
    chi = hist_distance(histograms(frames))

    runs = held_runs(delta)
    print('\n=== animation cadence (held-frame run lengths) ===')
    vals, counts = np.unique(runs, return_counts=True)
    for v, c in zip(vals, counts):
        if v <= 8:
            print(f'  held {v} frame(s): {c:>4} runs  ({100*c/len(runs):5.1f}%)  '
                  f'-> {FPS/v:5.1f} fps effective')
    print(f'  mean hold {runs.mean():.2f} frames -> {FPS/runs.mean():.1f} fps effective')

    print('\n=== cut threshold sensitivity (chi-squared) ===')
    for th in (0.15, 0.2, 0.25, 0.3, 0.4, 0.5, 0.7):
        c = find_cuts(chi, delta, th)
        print(f'  chi>={th:<4}: {len(c):>3} cuts -> {len(c)+1:>3} shots, '
              f'mean {len(frames)/FPS/(len(c)+1):5.2f}s')

    cuts = find_cuts(chi, delta)
    shots = segment(cuts, len(frames))
    json.dump(shots, open('shots-hist.json', 'w'), indent=1)
    np.save('chi.npy', chi)
    np.save('delta.npy', delta)
    print(f'\n{len(shots)} shots -> shots-hist.json')
    d = np.array([s['duration_s'] for s in shots])
    print(f'shot length: median {np.median(d):.2f}s  mean {d.mean():.2f}s  '
          f'min {d.min():.2f}s  max {d.max():.2f}s')
