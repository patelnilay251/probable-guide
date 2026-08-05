#!/usr/bin/env python3
"""Export every panel individually, lettered and raw.

Writes into a versioned directory so a re-run cannot overwrite an earlier
generation — which is exactly how the first generations of pages were lost.
"""
import json, os, sys
from pathlib import Path
from PIL import Image, ImageDraw

import comic as C
import subs

GEN = sys.argv[1] if len(sys.argv) > 1 else 'gen-current'
OUT = Path(C.HERE) / 'out' / GEN
(OUT / 'panels-lettered').mkdir(parents=True, exist_ok=True)
(OUT / 'panels-raw').mkdir(parents=True, exist_ok=True)

shots = json.load(open(C.HERE / 'shots-hist.json'))
dialogue = [l for l in subs.parse(C.HERE / 'sdh.srt') if l.start <= 91]
pages = C.build_tiers(shots, dialogue)

manifest, last_sig, n = [], None, 0
for pi, tiers in enumerate(pages):
    for ti, tier in enumerate(tiers):
        for p in tier:
            f, last_sig = C.pick_frame(p.shot, dialogue, avoid_sig=last_sig)
            p.img_full = C.grab(f / C.FPS)
            # Same crop the page renderer would choose at this aspect.
            crop = C.best_crop(p.img_full, p.aspect)
            p.img = crop
            idx = p.shot['index']
            raw = OUT / 'panels-raw' / f'panel-{idx:02d}.jpg'
            let = OUT / 'panels-lettered' / f'panel-{idx:02d}.jpg'
            crop.save(raw, quality=92)
            C.letter(p).save(let, quality=92)
            n += 1
            manifest.append({
                'panel': idx, 'page': pi + 1, 'tier': ti + 1,
                'shot_start_s': round(p.shot['start_s'], 3),
                'shot_duration_s': round(p.shot['duration_s'], 3),
                'key_frame': int(f), 'aspect': p.aspect,
                'lines': [{'kind': l.kind, 'speaker': l.speaker, 'text': l.text}
                          for l in p.lines],
            })
json.dump(manifest, open(OUT / 'panels.json', 'w'), indent=1)
print(f'{n} panels -> {OUT}')
