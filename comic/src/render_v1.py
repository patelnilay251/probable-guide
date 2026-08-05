#!/usr/bin/env python3
"""Reconstruct the first-generation lettering, for side-by-side comparison.

This is a RECONSTRUCTION, not a recovery. The original gen-1 page files were
overwritten because every run wrote to the same `page-*.png` names. What is
reproduced here is the behaviour, from the code as it stood before the lettering
rewrite:

  * rounded-rectangle balloons instead of ellipses
  * balloon and tail drawn as two overlapping shapes, so the tail's outline
    crosses the balloon body
  * tail aimed at the edge-energy centroid, which is usually the highest-contrast
    object rather than a character
  * one fixed font size, no shrink-to-fit
  * no reading-order constraint between two balloons in one panel
  * mechanically ruled panel borders, no paper grain

Run: python3 render_v1.py
"""
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import comic as C
import subs

HERE = Path(C.HERE)
OUT = HERE / 'out' / 'gen-01-reconstructed'
(OUT / 'panels-lettered').mkdir(parents=True, exist_ok=True)

DPI = C.DPI
INK = (17, 15, 14)
BALLOON = (252, 251, 248)
CAPTION_BG = (250, 236, 200)
BORDER = C.BORDER
F_DIALOGUE = ImageFont.truetype(str(HERE / 'fonts/ComicNeue-Bold.ttf'), int(DPI * 0.088))
F_CAPTION = ImageFont.truetype(str(HERE / 'fonts/ComicNeue-Regular.ttf'), int(DPI * 0.082))


def wrap(text, font, max_w, draw):
    words, lines, cur = text.split(), [], ''
    for w in words:
        trial = (cur + ' ' + w).strip()
        if draw.textlength(trial, font=font) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


def quiet_spot(img, w, h, occupied=()):
    e = C.energy_map(img, blur=3)
    H, W = e.shape
    w, h = min(w, W - 2), min(h, H - 2)
    integral = e.cumsum(0).cumsum(1)

    def box(x, y):
        x2, y2 = x + w - 1, y + h - 1
        s = integral[y2, x2]
        if y > 0:
            s -= integral[y - 1, x2]
        if x > 0:
            s -= integral[y2, x - 1]
        if x > 0 and y > 0:
            s += integral[y - 1, x - 1]
        return s

    step = max(4, min(W, H) // 30)
    best, bx, by = float('inf'), 0, 0
    for y in range(0, max(1, int(H * 0.62) - h + 1), step):
        for x in range(0, W - w + 1, step):
            if any(x < ox2 and x + w > ox1 and y < oy2 and y + h > oy1
                   for (ox1, oy1, ox2, oy2) in occupied):
                continue
            s = box(x, y)
            if s < best:
                best, bx, by = s, x, y
    return bx, by


def loud_spot(img):
    """Edge-energy centroid — the gen-1 tail target. This is the thing that kept
    pointing at the chai cup."""
    e = C.energy_map(img, blur=4)
    ys, xs = np.indices(e.shape)
    tot = e.sum() + 1e-6
    return float((xs * e).sum() / tot), float((ys * e).sum() / tot)


def draw_balloon(d, img, text, target, occupied):
    max_w = int(img.width * 0.52)
    lines = wrap(text.upper(), F_DIALOGUE, max_w, d)
    lh = int(F_DIALOGUE.size * 1.22)
    tw = max(d.textlength(l, font=F_DIALOGUE) for l in lines)
    pad = int(DPI * 0.045)
    bw, bh = int(tw + pad * 2), int(len(lines) * lh + pad * 1.7)
    bx, by = quiet_spot(img, bw, bh, occupied)
    cx, cy = bx + bw / 2, by + bh / 2

    tx, ty = target
    ang = math.atan2(ty - cy, tx - cx)
    ex, ey = cx + math.cos(ang) * bw * 0.5, cy + math.sin(ang) * bh * 0.5
    dist = math.hypot(tx - ex, ty - ey)
    reach = min(dist * 0.55, min(img.width, img.height) * 0.16)
    tip = (ex + math.cos(ang) * reach, ey + math.sin(ang) * reach)
    p1 = (cx + math.cos(ang - 0.42) * bw * 0.42, cy + math.sin(ang - 0.42) * bh * 0.42)
    p2 = (cx + math.cos(ang + 0.42) * bw * 0.42, cy + math.sin(ang + 0.42) * bh * 0.42)
    d.polygon([p1, p2, tip], fill=BALLOON, outline=INK, width=BORDER)
    d.rounded_rectangle([bx, by, bx + bw, by + bh], radius=int(bh * 0.36),
                        fill=BALLOON, outline=INK, width=BORDER)
    y = by + pad * 0.85
    for l in lines:
        d.text((bx + bw / 2, y), l, font=F_DIALOGUE, fill=INK, anchor='ma')
        y += lh
    return (bx, by, bx + bw, by + bh)


def draw_caption(d, img, text, index=0):
    max_w = int(img.width * 0.46)
    lines = wrap(text, F_CAPTION, max_w, d)
    lh = int(F_CAPTION.size * 1.2)
    tw = max(d.textlength(l, font=F_CAPTION) for l in lines)
    pad = int(DPI * 0.035)
    bw, bh = int(tw + pad * 2), int(len(lines) * lh + pad * 1.5)
    bx = int(DPI * 0.04) if index % 2 == 0 else img.width - bw - int(DPI * 0.04)
    by = int(DPI * 0.04)
    d.rectangle([bx, by, bx + bw, by + bh], fill=CAPTION_BG, outline=INK, width=BORDER)
    y = by + pad * 0.7
    for l in lines:
        d.text((bx + pad, y), l, font=F_CAPTION, fill=INK)
        y += lh
    return (bx, by, bx + bw, by + bh)


def letter_v1(panel):
    img = panel.img.copy()
    d = ImageDraw.Draw(img)
    target = loud_spot(img)
    placed = []
    for i, c in enumerate([l for l in panel.lines if l.kind == 'caption'][:1]):
        placed.append(draw_caption(d, img, c.text, i))
    for s in [l for l in panel.lines if l.kind == 'speech'][:2]:
        placed.append(draw_balloon(d, img, s.text, target, placed))
    return img


def render_page_v1(tiers, path):
    page = Image.new('RGB', (C.PAGE_W, C.PAGE_H), C.PAPER)
    d = ImageDraw.Draw(page)
    block_w = C.PAGE_W - C.MARGIN * 2
    block_h = C.PAGE_H - C.MARGIN * 2
    raw_h = [(block_w - C.GUTTER * (len(t) - 1)) / sum(p.aspect for p in t) for t in tiers]
    natural = sum(raw_h) + C.GUTTER * (len(tiers) - 1)
    scale = min(1.0, block_h / natural)
    heights = [h * scale for h in raw_h]
    x_off = C.MARGIN + (block_w - block_w * scale) / 2

    y = C.MARGIN
    for tier, h in zip(tiers, heights):
        x = x_off
        for p in tier:
            w = h * p.aspect
            box = (int(x), int(y), int(x + w), int(y + h))
            p.img = C.best_crop(p.img_full, p.aspect).resize(
                (box[2] - box[0], box[3] - box[1]), Image.LANCZOS)
            page.paste(letter_v1(p), (box[0], box[1]))
            d.rectangle(box, outline=INK, width=BORDER)   # ruled, not inked
            x += w + C.GUTTER * scale
        y += h + C.GUTTER
    page.save(path)


if __name__ == '__main__':
    shots = json.load(open(HERE / 'shots-hist.json'))
    dialogue = [l for l in subs.parse(HERE / 'sdh.srt') if l.start <= 91]
    pages = C.build_tiers(shots, dialogue)
    last_sig = None
    for pi, tiers in enumerate(pages):
        for tier in tiers:
            for p in tier:
                f, last_sig = C.pick_frame(p.shot, dialogue, avoid_sig=last_sig)
                p.img_full = C.grab(f / C.FPS)
        render_page_v1(tiers, OUT / f'page-{pi+1:02d}.png')
        for tier in tiers:
            for p in tier:
                letter_v1(p).save(OUT / 'panels-lettered' / f"panel-{p.shot['index']:02d}.jpg",
                                  quality=92)
        print(f'  page {pi+1}: {sum(len(t) for t in tiers)} panels')
    print(f'-> {OUT}')
