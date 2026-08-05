#!/usr/bin/env python3
"""Cadence from the spectrum, per shot.

Corrects two errors in the first attempt.

  A whole-clip FFT is the wrong analysis. Cuts are impulses that smear energy
  across the spectrum, and the low-frequency cut rhythm (0.06-0.13 Hz) dominates
  everything. Cadence only shows up per shot, with the cut spike excluded.

  A fixed epsilon on the difference signal cannot detect held frames. Lossy
  encoding leaves a residue on a held frame whose size scales with scene
  complexity: in shot 4 that residue is 0.011-0.020, five times the threshold
  that worked elsewhere, so the shot read as on-ones when its diffs plainly
  alternate 90, 18, 78, 20, 78, 14. The spectral estimator is relative, so the
  noise floor cancels.
"""
import json
import numpy as np

FPS = 24000 / 1001
W, H = 96, 40


def diff_signal():
    a = np.fromfile('frames.raw', dtype=np.uint8).reshape(-1, H, W, 3).astype(np.float32) / 255
    return np.concatenate([[0.0], np.abs(np.diff(a, axis=0)).mean(axis=(1, 2, 3))])


def shot_signal(sig, shot, drop_head=2, drop_tail=1):
    """Interior of a shot. The first frames after a cut carry the cut impulse."""
    a, b = shot['start_frame'] + drop_head, shot['end_frame'] + 1 - drop_tail
    return sig[a:b] if b - a > 8 else None


def norm_spectrum(seg):
    x = seg - seg.mean()
    x = x * np.hanning(len(x))
    mag = np.abs(np.fft.rfft(x))
    freq = np.fft.rfftfreq(len(x), d=1 / FPS)
    return freq, mag / (mag.max() + 1e-12)


def band_ratio(freq, mag, target, width=0.55):
    """Peak magnitude near `target` Hz, over the spectrum's median. A ratio well
    above 1 means real periodic structure rather than broadband motion."""
    sel = np.abs(freq - target) <= width
    if not sel.any():
        return 0.0
    return float(mag[sel].max() / (np.median(mag) + 1e-9))


def alternation(seg):
    """Correlation with (-1)^n. This is the Nyquist DFT term, normalised — 1.0 is
    a perfect every-other-frame pattern, i.e. on twos."""
    x = seg - seg.mean()
    return float(abs((x * ((-1.0) ** np.arange(len(x)))).sum()) / (np.abs(x).sum() + 1e-12))


def classify(seg):
    freq, mag = norm_spectrum(seg)
    r2 = band_ratio(freq, mag, FPS / 2)
    r3 = band_ratio(freq, mag, FPS / 3)
    r4 = band_ratio(freq, mag, FPS / 4)
    alt = alternation(seg)
    if alt >= 0.45 and r2 >= 3.0:
        return 2, alt, (r2, r3, r4)
    if r3 >= 4.0 and r3 > r2:
        return 3, alt, (r2, r3, r4)
    if r4 >= 4.0 and r4 > max(r2, r3):
        return 4, alt, (r2, r3, r4)
    return 1, alt, (r2, r3, r4)


if __name__ == '__main__':
    sig = diff_signal()
    shots = json.load(open('shots-hist.json'))
    rows = []
    for s in shots:
        seg = shot_signal(sig, s)
        if seg is None:
            continue
        k, alt, r = classify(seg)
        rows.append({'index': s['index'], 'start_s': s['start_s'],
                     'frames': int(len(seg)), 'on': k, 'alt': alt,
                     'r2': r[0], 'r3': r[1], 'r4': r[2],
                     'eff_fps': FPS / k})
    print(f'{len(rows)} shots long enough to analyse (of {len(shots)})\n')
    from collections import Counter
    c = Counter(r['on'] for r in rows)
    tot_f = sum(r['frames'] for r in rows)
    print('=== cadence by shot ===')
    for k in sorted(c):
        fr = sum(r['frames'] for r in rows if r['on'] == k)
        print(f'  on {k}s: {c[k]:>2} shots, {fr:>4} frames ({100*fr/tot_f:4.1f}% of runtime)'
              f'  -> {FPS/k:5.2f} fps')
    # runtime-weighted effective rate
    eff = sum(r['frames'] * r['eff_fps'] for r in rows) / tot_f
    print(f'\n  runtime-weighted effective rate: {eff:.2f} fps')
    print(f'  (fixed-epsilon method reported 13.99 — biased LOW: it errs both ways,')
    print(f'   calling tiny real motion "held" in quiet shots and calling compression')
    print(f'   noise "motion" in busy ones; the first error dominates the aggregate)')

    print('\n=== clearest examples ===')
    twos = sorted([r for r in rows if r['on'] == 2 and r['frames'] > 40],
                  key=lambda r: -r['alt'])
    ones = sorted([r for r in rows if r['on'] == 1 and r['frames'] > 40],
                  key=lambda r: r['alt'])
    for label, lst in (('on twos', twos[:3]), ('on ones', ones[:3])):
        for r in lst:
            print(f"  {label}: shot {r['index']:>2} @{r['start_s']:5.1f}s {r['frames']:>3}f "
                  f"alt {r['alt']:.3f}  r2 {r['r2']:5.1f}  r3 {r['r3']:4.1f}")
    json.dump(rows, open('cad2_shots.json', 'w'), indent=1)
    np.save('cad_sig.npy', sig)
    print('\nsaved cad2_shots.json')
