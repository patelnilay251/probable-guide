#!/usr/bin/env python3
"""The two image deliverables.

  plate-cast-removed.png — a frame of the Mumbattan street beside the same street
  with Pavitr subtracted out of it. Nothing is painted in: every pixel of the
  plate is a median of pixels the film actually showed at that location.

  plate-wider-than-frame.png — two shots whose camera moved far enough that the
  fused canvas exceeds the frame. A white outline marks where one frame sits
  inside it, so the gain is shown rather than asserted.

Layout heights are measured from the text rather than guessed, because three
earlier figures in this project shipped with the header overlapping the column
labels.
"""
import json

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import plate as P
import plate_build as B

PLANE = (13, 13, 13)
INK = (255, 255, 255)
INK2 = (195, 194, 183)
MUTED = (137, 135, 129)
ACCENT = (57, 135, 229)

FD = '/usr/share/fonts/truetype/dejavu'
F_H1 = ImageFont.truetype(f'{FD}/DejaVuSans-Bold.ttf', 30)
F_BODY = ImageFont.truetype(f'{FD}/DejaVuSans.ttf', 14)
F_LAB = ImageFont.truetype(f'{FD}/DejaVuSans-Bold.ttf', 14)
F_SUB = ImageFont.truetype(f'{FD}/DejaVuSans.ttf', 12)
F_FOOT = ImageFont.truetype(f'{FD}/DejaVuSans.ttf', 11.5)
PAD = 30


def text_block(d, x, y, lines, gap=5):
    """Draw (font, colour, string) lines top-down; return the y below them."""
    for font, col, s in lines:
        if s:
            d.text((x, y), s, font=font, fill=col)
        y += (font.getbbox('Ag')[3] - font.getbbox('Ag')[1]) + gap + \
             (font.size // 3 if font is F_H1 else 0)
    return y


def headline():
    shots = {s['index']: s for s in json.load(open('shots-hist.json'))}
    sh = shots[31]
    frame = P.decode(sh['start_frame'] + 2, 14)[7]
    pl = cv2.cvtColor(cv2.imread('plate-31.png'), cv2.COLOR_BGR2RGB)
    h, w = frame.shape[:2]
    pl = pl[:h, :w]

    head = [(F_H1, INK, 'The street, with the cast removed'),
            (F_BODY, INK2, 'Shot 31 of the Mumbattan sequence: 14 frames, locked camera, '
                           'registered to 0.06 px. Pavitr is present in every one of'),
            (F_BODY, INK2, 'them — but he walks, so no pixel is his for more than half the '
                           'shot, and a per-pixel temporal median drops him.'),
            (F_BODY, PLANE, ' '),
            (F_BODY, MUTED, 'Nothing is painted in or inpainted. Every pixel below is a '
                            'median of pixels the film showed at that location.')]
    probe = Image.new('RGB', (10, 10))
    dp = ImageDraw.Draw(probe)
    y = text_block(dp, 0, 0, head)
    top = PAD + y + 22

    H = top + (h + 24 + 20) * 2 + 18 + PAD
    img = Image.new('RGB', (PAD * 2 + w, H), PLANE)
    d = ImageDraw.Draw(img)
    text_block(d, PAD, PAD, head)

    y = top
    for arr, lab, sub in ((frame, 'one frame', 'frame 1856 of the clip'),
                          (pl, 'the plate', '14 frames, per-pixel median')):
        d.text((PAD, y), lab, font=F_LAB, fill=INK)
        d.text((PAD + F_LAB.getlength(lab) + 14, y + 1), sub, font=F_SUB, fill=MUTED)
        y += 24
        img.paste(Image.fromarray(arr), (PAD, y))
        d.rectangle([PAD, y, PAD + w - 1, y + h - 1], outline=(56, 56, 53))
        y += h + 20
    d.text((PAD, y + 2),
           'What is left of him is a smear, and that is the method\'s honest limit: '
           'where a character occupies a pixel in more than half the frames, no median '
           'can recover what was behind them.',
           font=F_FOOT, fill=MUTED)
    img.save('plate-cast-removed.png')
    print('plate-cast-removed.png', img.size)


def footprint(Hs, T, key, w, h):
    c = np.float32([[0, 0], [w, 0], [w, h], [0, h]]).reshape(-1, 1, 2)
    return cv2.perspectiveTransform(c, T @ Hs[key]).reshape(-1, 2)


def wider():
    panels = []
    for idx, title, note in (
            (28, 'shot 28 — the camera cranes down into the market',
             'The crane means Pavitr sweeps across the plate rather than sitting on it, '
             'so he erases. The crowd does not: they hold their ground in world '
             'coordinates and stay.'),
            (16, 'shot 16 — the camera moves across a pile of comics',
             'The pile is flat, which is the one case a homography handles exactly. '
             'More of the stack is legible here than in any single frame of the film.')):
        r = B.build(idx)
        pl = r['plate']
        h, w = r['frames'].shape[1:3]
        keys = sorted(r['Hs'])
        cx, cy = r['size'][0] / 2, r['size'][1] / 2
        mid = min(keys, key=lambda k: np.hypot(
            *(footprint(r['Hs'], r['T'], k, w, h).mean(axis=0) - (cx, cy))))
        quad = footprint(r['Hs'], r['T'], mid, w, h).astype(np.int32)
        vis = pl.copy()
        cv2.polylines(vis, [quad], True, ACCENT, 3, cv2.LINE_AA)
        panels.append((vis, title, note, r['size'], w, h))

    CW = 980
    scaled = []
    for vis, title, note, size, w, h in panels:
        sh_ = int(CW * vis.shape[0] / vis.shape[1])
        scaled.append((cv2.resize(vis, (CW, sh_), interpolation=cv2.INTER_AREA),
                       title, note, size, w, h))

    head = [(F_H1, INK, 'Wider than any frame of the film'),
            (F_BODY, INK2, 'Each frame of a moving shot is warped into a shared canvas by '
                           'its own homography, chained through consecutive pairs — a fast'),
            (F_BODY, INK2, 'move outruns direct matching, but every single step stays '
                           'small. The blue outline is where one frame sits inside the result.')]
    probe = ImageDraw.Draw(Image.new('RGB', (10, 10)))
    top = PAD + text_block(probe, 0, 0, head) + 20

    H = top + sum(22 + s[0].shape[0] + 67 for s in scaled) + PAD
    img = Image.new('RGB', (PAD * 2 + CW, H), PLANE)
    d = ImageDraw.Draw(img)
    text_block(d, PAD, PAD, head)

    y = top
    for vis, title, note, size, w, h in scaled:
        d.text((PAD, y), title, font=F_LAB, fill=INK)
        y += 22
        img.paste(Image.fromarray(vis), (PAD, y))
        y += vis.shape[0] + 4
        d.text((PAD, y), f'canvas {size[0]}x{size[1]} px  ·  '
                         f'{size[0]/w:.2f}x by {size[1]/h:.2f}x one frame', font=F_SUB,
               fill=ACCENT)
        y += 17
        wrapped = note
        d.text((PAD, y), wrapped, font=F_FOOT, fill=MUTED)
        y += 42
    img.save('plate-wider-than-frame.png')
    print('plate-wider-than-frame.png', img.size)


if __name__ == '__main__':
    headline()
    wider()
