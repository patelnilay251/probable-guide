#!/usr/bin/env python3
"""Recover animation cadence from the frame-difference signal.

A drawing held for k frames means the pixel difference is non-zero once every k
frames, so the difference signal is periodic at fps/k. On twos that is
23.976/2 = 11.99 Hz, on threes 7.99 Hz. The cadence therefore appears as a peak
in the Fourier transform of the difference signal — no labels, no assumptions.

Two independent estimators are computed, plus one from outside the pixels
entirely, so the answer can be cross-checked rather than asserted:

  spectral  peak in the FFT of the difference signal
  held-run  fraction of frames whose difference is ~zero -> fps x (1 - held)
  bitstream per-frame packet size from the encoder, which spends almost nothing
            on a repeated frame. Independent of my own pixel maths.
"""
import json
import subprocess

import numpy as np

FPS = 24000 / 1001
W, H = 96, 40
EPS = 0.004          # a held frame still differs a little: the encode is lossy


def diff_signal():
    a = np.fromfile('frames.raw', dtype=np.uint8).reshape(-1, H, W, 3).astype(np.float32) / 255
    d = np.abs(np.diff(a, axis=0)).mean(axis=(1, 2, 3))
    return np.concatenate([[0.0], d])


def spectrum(sig):
    """One-sided magnitude spectrum in Hz, mean removed and Hann windowed."""
    x = sig - sig.mean()
    x = x * np.hanning(len(x))
    mag = np.abs(np.rfft(x)) if hasattr(np, 'rfft') else np.abs(np.fft.rfft(x))
    freq = np.fft.rfftfreq(len(x), d=1 / FPS)
    return freq, mag / (mag.max() + 1e-12)


def held_fraction(sig):
    return float((sig[1:] < EPS).mean())


def effective_fps(sig):
    return FPS * (1.0 - held_fraction(sig))


def packet_sizes(path='work.mp4'):
    out = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0',
                          '-show_entries', 'packet=size', '-of', 'csv=p=0', path],
                         capture_output=True, text=True).stdout
    return np.array([int(v) for v in out.split() if v.strip().isdigit()], dtype=np.float64)


if __name__ == '__main__':
    sig = diff_signal()
    shots = json.load(open('shots-hist.json'))
    print(f'{len(sig)} frames, {len(sig)/FPS:.2f}s, fps {FPS:.3f}')

    print('\n=== cadence landmarks ===')
    for k in (1, 2, 3, 4):
        print(f'  on {k}s -> new drawing every {k} frames -> {FPS/k:6.3f} Hz')

    freq, mag = spectrum(sig)
    print('\n=== global spectrum: strongest peaks ===')
    # local maxima, sorted by magnitude
    peaks = [i for i in range(2, len(mag) - 1)
             if mag[i] > mag[i - 1] and mag[i] > mag[i + 1]]
    peaks.sort(key=lambda i: -mag[i])
    for i in peaks[:6]:
        near = min((1, 2, 3, 4), key=lambda k: abs(freq[i] - FPS / k))
        err = abs(freq[i] - FPS / near)
        tag = f'  <- on {near}s (off by {err:.3f} Hz)' if err < 0.25 else ''
        print(f'  {freq[i]:7.3f} Hz   mag {mag[i]:.3f}{tag}')

    print('\n=== whole clip, two estimators ===')
    print(f'  held fraction           {held_fraction(sig)*100:5.1f}%')
    print(f'  effective fps (held)    {effective_fps(sig):5.2f}')
    # spectral estimate: energy at Nyquist (twos) relative to total
    nyq = mag[-1]
    print(f'  magnitude at fps/2      {nyq:.3f}   (Nyquist bin = on-twos)')

    print('\n=== per shot ===')
    rows = []
    for s in shots:
        a, b = s['start_frame'], s['end_frame'] + 1
        seg = sig[a:b]
        if len(seg) < 24:
            continue
        hf = held_fraction(seg)
        f2, m2 = spectrum(seg)
        rows.append({'index': s['index'], 'start_s': s['start_s'],
                     'frames': len(seg), 'held': hf,
                     'eff_fps': FPS * (1 - hf), 'nyq': float(m2[-1])})
    rows.sort(key=lambda r: r['eff_fps'])
    print('  most on-twos (lowest effective fps):')
    for r in rows[:4]:
        print(f"    shot {r['index']:>2} @{r['start_s']:5.1f}s  {r['frames']:>3}f  "
              f"held {r['held']*100:4.1f}%  eff {r['eff_fps']:5.2f} fps  nyqmag {r['nyq']:.2f}")
    print('  most on-ones (highest effective fps):')
    for r in rows[-4:]:
        print(f"    shot {r['index']:>2} @{r['start_s']:5.1f}s  {r['frames']:>3}f  "
              f"held {r['held']*100:4.1f}%  eff {r['eff_fps']:5.2f} fps  nyqmag {r['nyq']:.2f}")

    pk = packet_sizes()
    print(f'\n=== bitstream cross-check ({len(pk)} packets) ===')
    small = pk < np.percentile(pk, 100 * held_fraction(sig))
    agree = float((small[1:len(sig)] == (sig[1:len(pk)] < EPS)[:len(small)-1]).mean())
    print(f'  median packet {np.median(pk):8.0f} B   10th pct {np.percentile(pk,10):8.0f} B')
    print(f'  agreement between "tiny packet" and "held frame": {agree*100:.1f}%')

    np.save('cad_sig.npy', sig)
    json.dump(rows, open('cad_shots.json', 'w'), indent=1)
    np.save('cad_packets.npy', pk)
    print('\nsaved cad_sig.npy, cad_shots.json, cad_packets.npy')
