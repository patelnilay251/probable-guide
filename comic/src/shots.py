#!/usr/bin/env python3
"""Shot segmentation from ffmpeg scdet scores.

The threshold is not a detail: on this clip, 5 gives 68 shots and 15 gives 17.
So this script emits the shot list at a chosen threshold and a contact sheet to
check it against, rather than trusting a default.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).parent
FPS = 24000 / 1001


def load_scores(path=HERE / 'scores.txt'):
    txt = path.read_text()
    return [(int(f), float(t), float(s)) for f, t, s in re.findall(
        r'frame:(\d+)\s+pts:\d+\s+pts_time:([\d.]+)\nlavfi\.scd\.score=([\d.]+)', txt)]


def find_cuts(frames, threshold, merge_within=2):
    """Frame indices where a new shot starts.

    A hard cut often scores high on two consecutive frames, so neighbours are
    merged — otherwise every cut yields a spurious 1-frame shot.
    """
    cuts = []
    for f, _, s in frames:
        if s >= threshold and (not cuts or f - cuts[-1] > merge_within):
            cuts.append(f)
    return cuts


def segment(frames, threshold):
    n = len(frames)
    starts = [0] + [c for c in find_cuts(frames, threshold) if c > 0]
    shots = []
    for i, a in enumerate(starts):
        b = starts[i + 1] - 1 if i + 1 < len(starts) else n - 1
        if b < a:
            continue
        shots.append({
            'index': len(shots),
            'start_frame': a,
            'end_frame': b,
            'frames': b - a + 1,
            'start_s': a / FPS,
            'duration_s': (b - a + 1) / FPS,
            # Representative frame: the middle of the shot, which avoids
            # dissolve residue at the head and motion blur at the tail.
            'key_frame': a + (b - a) // 2,
            'peak_score': max(s for f, _, s in frames if a <= f <= b),
        })
    return shots


def contact_sheet(shots, video, out, cols=8, tile_w=240):
    """One thumbnail per shot, labelled, so adjacent tiles that show the same
    shot reveal a false cut."""
    tmp = HERE / '_tiles'
    tmp.mkdir(exist_ok=True)
    for t in tmp.glob('*.png'):
        t.unlink()
    for s in shots:
        ts = s['key_frame'] / FPS
        label = f"{s['index']}  {s['start_s']:.1f}s  {s['duration_s']:.2f}s  sc{s['peak_score']:.0f}"
        subprocess.run([
            'ffmpeg', '-hide_banner', '-loglevel', 'error', '-ss', f'{ts:.3f}', '-i', str(video),
            '-frames:v', '1', '-vf',
            f"scale={tile_w}:-2,drawtext=text='{label}':x=4:y=4:fontsize=13:fontcolor=white:"
            f"box=1:boxcolor=black@0.75,pad=iw+2:ih+2:1:1:color=0x333333",
            '-y', str(tmp / f"{s['index']:03d}.png")
        ], check=True)
    subprocess.run([
        'ffmpeg', '-hide_banner', '-loglevel', 'error', '-pattern_type', 'glob',
        '-i', str(tmp / '*.png'), '-filter_complex', f'tile={cols}x{(len(shots)+cols-1)//cols}',
        '-y', str(out)
    ], check=True)


if __name__ == '__main__':
    threshold = float(sys.argv[1]) if len(sys.argv) > 1 else 5.0
    frames = load_scores()
    shots = segment(frames, threshold)
    (HERE / f'shots-{threshold:g}.json').write_text(json.dumps(shots, indent=1))
    print(f'threshold {threshold:g}: {len(shots)} shots')
    for s in shots[:4]:
        print(f"  {s['index']:>3} {s['start_s']:6.2f}s  {s['duration_s']:5.2f}s  peak {s['peak_score']:5.1f}")
    contact_sheet(shots, HERE / 'work.mp4', HERE / f'sheet-{threshold:g}.png')
    print(f'sheet-{threshold:g}.png written')
