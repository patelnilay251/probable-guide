#!/usr/bin/env python3
"""Assemble comic pages from detected shots plus the SDH dialogue track.

Nothing here stylises the image. The film is already comic art — Ben-Day dots,
halftone screens, chromatic aberration are in the frames — so the work is
selection, cropping, tiering and lettering.

Three things carry most of the comic feel:

  Tiers, not a grid. Real comics lay out in horizontal tiers of varying height,
  so panel width tracks shot duration and a long shot gets a wide panel.

  Detail-seeking crops. The source is 2.39:1, so unconstrained every panel is a
  letterbox strip. Choosing the crop window that maximises edge energy for a
  target aspect gives layout variety and better composition at once.

  Grammar from the subtitle markup. Italic cues are off-screen voice, which is a
  caption box in comics, not a balloon. That distinction is what stops the page
  reading like screenshots with text pasted on.
"""
import json
import math
import subprocess
import textwrap
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

import figure
import letter as L
import subs

HERE = Path(__file__).parent
FPS = 24000 / 1001
VIDEO = HERE / 'work.mp4'

# 150 dpi on US comic trim (6.625 x 10.1875 in). Deliberately not 300: the clip
# is 1280px wide, so a full-width panel at 300dpi would need upscaling. This
# keeps every panel a downscale.
DPI = 150
PAGE_W, PAGE_H = int(6.625 * DPI), int(10.1875 * DPI)
MARGIN = int(0.32 * DPI)
GUTTER = int(0.10 * DPI)
BORDER = max(2, DPI // 50)

PAPER = (238, 233, 224)
INK = (17, 15, 14)
BALLOON = (252, 251, 248)
CAPTION_BG = (250, 236, 200)

LETTERER = L.Letterer(str(HERE / 'fonts/ComicNeue-Bold.ttf'),
                      str(HERE / 'fonts/ComicNeue-Regular.ttf'),
                      str(HERE / 'fonts/Bangers-Regular.ttf'), DPI)


# ---------------------------------------------------------------- frame choice

def sharpness(img):
    """Variance of a Laplacian. Low on motion blur and on dissolve frames."""
    g = np.asarray(img.convert('L'), dtype=np.float32)
    lap = (-4 * g + np.roll(g, 1, 0) + np.roll(g, -1, 0)
           + np.roll(g, 1, 1) + np.roll(g, -1, 1))[1:-1, 1:-1]
    return float(lap.var())


def grab(t, scale=None):
    out = HERE / '_grab.png'
    vf = f'scale={scale}:-2' if scale else 'null'
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-ss', f'{t:.3f}',
                    '-i', str(VIDEO), '-frames:v', '1', '-vf', vf, '-y', str(out)], check=True)
    return Image.open(out).convert('RGB')


def pick_frame(shot, dialogue, avoid_sig=None):
    """Sharpest candidate inside the shot, biased toward moments when someone is
    talking so the panel actually shows the speaker."""
    a, b = shot['start_frame'], shot['end_frame']
    inset = max(1, int((b - a) * 0.12))
    lo, hi = a + inset, max(a + inset, b - inset)
    cands = sorted({lo, (lo + hi) // 2, hi, lo + (hi - lo) // 4, lo + 3 * (hi - lo) // 4})

    speaking = [l for l in dialogue
                if l.start < shot['start_s'] + shot['duration_s'] and l.end > shot['start_s']]
    best, best_score, best_img = None, -1, None
    for f in cands:
        t = f / FPS
        img = grab(t, scale=640)
        s = sharpness(img)
        if speaking and any(l.start <= t <= l.end for l in speaking):
            s *= 1.25          # prefer a frame while the line is actually spoken
        if avoid_sig is not None:
            # Adjacent shots in one scene can resolve to the same picture.
            d = float(np.abs(_sig(img) - avoid_sig).mean())
            s *= 0.55 + min(d, 0.18) * 2.6
        if s > best_score:
            best, best_score, best_img = f, s, img
    return best, _sig(best_img)


# ------------------------------------------------------------------- cropping

def energy_map(img, blur=2):
    """Edge energy, coarse. Used twice: to pick a crop, and inverted to place
    balloons where the picture is quiet."""
    g = np.asarray(img.convert('L').filter(ImageFilter.GaussianBlur(blur)), dtype=np.float32)
    gx = np.abs(np.diff(g, axis=1, prepend=g[:, :1]))
    gy = np.abs(np.diff(g, axis=0, prepend=g[:1, :]))
    return gx + gy


def _sig(img):
    """Tiny colour signature, for telling near-identical crops apart."""
    return np.asarray(img.resize((12, 8)).convert('RGB'), dtype=np.float32).ravel() / 255.0


def best_crop(img, aspect, avoid=None):
    """Window of the requested aspect that holds the most edge energy.

    `avoid` is the signature of the previous panel: candidates that look almost
    the same are penalised, so a run of similar shots does not all crop down to
    the same close-up."""
    W, H = img.size
    tw, th = (W, int(round(W / aspect))) if W / aspect <= H else (int(round(H * aspect)), H)
    tw, th = min(tw, W), min(th, H)
    e = energy_map(img)
    integral = e.cumsum(0).cumsum(1)

    def box_sum(x, y):
        x2, y2 = x + tw - 1, y + th - 1
        s = integral[y2, x2]
        if y > 0:
            s -= integral[y - 1, x2]
        if x > 0:
            s -= integral[y2, x - 1]
        if x > 0 and y > 0:
            s += integral[y - 1, x - 1]
        return s

    step = max(4, min(W, H) // 40)
    cands = []
    for y in range(0, H - th + 1, step):
        for x in range(0, W - tw + 1, step):
            cands.append((box_sum(x, y), x, y))
    cands.sort(reverse=True)
    if avoid is None:
        _, bx, by = cands[0]
        return img.crop((bx, by, bx + tw, by + th))
    # Re-rank the strongest few by how different they look from the last panel.
    best, bx, by = -1e18, cands[0][1], cands[0][2]
    for s, x, y in cands[:12]:
        c = img.crop((x, y, x + tw, y + th))
        diff = float(np.abs(_sig(c) - avoid).mean())
        score = s / (cands[0][0] + 1e-6) + 2.2 * min(diff, 0.25)
        if score > best:
            best, bx, by = score, x, y
    return img.crop((bx, by, bx + tw, by + th))


# --------------------------------------------------------------------- tiers

# (aspect ratio of each panel in the tier). Aspects are relative; the renderer
# solves widths so the tier fills the text block exactly.
TIER_TEMPLATES = {
    1: [[2.55]],
    2: [[2.10, 1.45], [1.45, 2.10], [1.75, 1.75]],
    3: [[1.55, 1.55, 1.55], [1.20, 2.20, 1.20]],
}


@dataclass
class Panel:
    shot: dict
    lines: list
    aspect: float
    img: Image.Image = None
    box: tuple = None


def weight(shot, lines):
    """How much page space a shot has earned. Duration dominates; a shot with no
    dialogue of its own is worth a little less."""
    w = math.sqrt(shot['duration_s'])
    if not lines:
        w *= 0.82
    return w


def assign_dialogue(shots, dialogue):
    """Each cue goes to exactly one shot: the one it overlaps most in time.

    Assigning a cue to every shot it touches is why the first draft printed the
    same line in three consecutive panels — cues routinely straddle a cut."""
    owned = {i: [] for i in range(len(shots))}
    for l in dialogue:
        best, best_ov = None, 0.0
        for i, sh in enumerate(shots):
            a, b = sh['start_s'], sh['start_s'] + sh['duration_s']
            ov = max(0.0, min(b, l.end) - max(a, l.start))
            if ov > best_ov:
                best, best_ov = i, ov
        if best is not None:
            owned[best].append(l)
    return owned


def tier_natural_height(tier, block_w):
    return (block_w - GUTTER * (len(tier) - 1)) / sum(p.aspect for p in tier)


def paginate(tiers, block_w, block_h):
    """Pack tiers onto pages until the next one would overflow. Fixed tiers per
    page left a third of some pages blank, because tier height varies with how
    many panels it holds."""
    pages, cur, h = [], [], 0.0
    for t in tiers:
        th = tier_natural_height(t, block_w)
        add = th if not cur else th + GUTTER
        if cur and h + add > block_h * 1.06:
            pages.append(cur)
            cur, h = [t], th
        else:
            cur.append(t)
            h += add
    if cur:
        pages.append(cur)
    return pages


def build_tiers(shots, dialogue, per_page_rows=4):
    """Group shots into tiers, giving heavier shots their own or a wider slot."""
    owned = assign_dialogue(shots, dialogue)
    items = [(s, owned[i]) for i, s in enumerate(shots)]
    weights = [weight(s, ls) for s, ls in items]
    hi = np.percentile(weights, 78)

    tiers, i = [], 0
    while i < len(items):
        w = weights[i]
        if w >= hi:
            n = 1
        else:
            n = 3 if (len(items) - i) >= 3 and w < np.percentile(weights, 42) else 2
        n = min(n, len(items) - i)
        group = items[i:i + n]
        tmpl = TIER_TEMPLATES[n][0] if n != 2 else (
            TIER_TEMPLATES[2][0] if weights[i] >= weights[i + 1] else TIER_TEMPLATES[2][1])
        tiers.append([Panel(s, ls, a) for (s, ls), a in zip(group, tmpl)])
        i += n
    return paginate(tiers, PAGE_W - MARGIN * 2, PAGE_H - MARGIN * 2)


# ------------------------------------------------------------------ lettering

def quiet_finder(img):
    """Closure that returns the least-busy free spot of a requested size.

    Reading order matters in comics: the first line spoken must sit above or left
    of the second. `after` carries the previous balloon's box so a later balloon
    cannot land above it and invert the order."""
    e = energy_map(img, blur=3)
    H, W = e.shape
    integral = e.cumsum(0).cumsum(1)

    def box(x, y, w, h):
        x2, y2 = min(x + w - 1, W - 1), min(y + h - 1, H - 1)
        v = integral[y2, x2]
        if y > 0:
            v -= integral[y - 1, x2]
        if x > 0:
            v -= integral[y2, x - 1]
        if x > 0 and y > 0:
            v += integral[y - 1, x - 1]
        return v

    def find(w, h, occupied=()):
        w, h = min(w, W - 4), min(h, H - 4)
        step = max(4, min(W, H) // 34)
        prev = occupied[-1] if occupied else None
        for relax in (False, True):
            best, bx, by = float('inf'), None, None
            for y in range(2, H - h - 1, step):
                for x in range(2, W - w - 1, step):
                    if any(x < ox2 and x + w > ox1 and y < oy2 and y + h > oy1
                           for (ox1, oy1, ox2, oy2) in occupied):
                        continue
                    if prev and not relax:
                        # must not sit above the previous balloon's upper third
                        if y + h * 0.5 < prev[1] + (prev[3] - prev[1]) * 0.35:
                            continue
                    v = box(x, y, w, h)
                    if v < best:
                        best, bx, by = v, x, y
            if bx is not None:
                return bx, by
        return max(2, (W - w) // 2), max(2, H - h - 2)

    return find


def letter(panel):
    img = panel.img.copy()
    draw = ImageDraw.Draw(img)
    quiet = quiet_finder(img)
    target, _kind = figure.speaker_target(img)

    speeches = [l for l in panel.lines if l.kind == 'speech'][:2]
    captions = [l for l in panel.lines if l.kind == 'caption'][:1]
    sfx = [l for l in panel.lines if l.kind == 'sfx'][:1]

    occupied = []
    for i, c in enumerate(captions):
        occupied.append(LETTERER.caption(img, draw, c.text, corner=panel.shot['index'] % 2))
    for sp in speeches:
        occupied.append(LETTERER.balloon(img, draw, sp.text, target, occupied, quiet))
    for fx in sfx:
        LETTERER.sfx(img, draw, fx.text, (img.width * 0.5, img.height * 0.30))
    return img


# -------------------------------------------------------------------- render

def render_page(tiers, path):
    page = Image.new('RGB', (PAGE_W, PAGE_H), PAPER)
    d = ImageDraw.Draw(page)
    block_w = PAGE_W - MARGIN * 2
    block_h = PAGE_H - MARGIN * 2

    # Tier heights: solve so each tier's panels fill block_w at a shared height,
    # then scale all tiers to fill the page block vertically.
    raw_h = []
    for tier in tiers:
        aspect_sum = sum(p.aspect for p in tier)
        gutters = GUTTER * (len(tier) - 1)
        raw_h.append((block_w - gutters) / aspect_sum)
    # Each tier already fills block_w exactly at its natural height. If the
    # stack is taller than the page, scale width AND height by the same factor
    # and centre — scaling height alone is what pushed panels off the right edge.
    natural = sum(raw_h) + GUTTER * (len(tiers) - 1)
    scale = min(1.0, block_h / natural)
    heights = [h * scale for h in raw_h]
    tier_w = block_w * scale
    x_off = MARGIN + (block_w - tier_w) / 2

    prev_sig = None
    y = MARGIN
    for tier, h in zip(tiers, heights):
        x = x_off
        for p in tier:
            w = h * p.aspect
            box = (int(x), int(y), int(x + w), int(y + h))
            crop = best_crop(p.img_full, p.aspect, avoid=prev_sig).resize(
                (box[2] - box[0], box[3] - box[1]), Image.LANCZOS)
            prev_sig = _sig(crop)
            p.img = crop
            page.paste(letter(p), (box[0], box[1]))
            L.inked_rect(d, box, colour=INK, width=BORDER,
                         jitter=max(1.0, DPI / 110), seed=p.shot['index'] * 17 + 3)
            x += w + GUTTER * scale
        y += h + GUTTER

    page = L.paper_grain(page, amount=4)
    page.save(path)
    return page


if __name__ == '__main__':
    shots = json.load(open(HERE / 'shots-hist.json'))
    dialogue = [l for l in subs.parse(HERE / 'sdh.srt') if l.start <= 91]
    print(f'{len(shots)} shots, {len(dialogue)} cues')

    pages = build_tiers(shots, dialogue)
    print(f'{len(pages)} pages, tiers per page: {[len(p) for p in pages]}')

    last_sig = None
    for pi, tiers in enumerate(pages):
        for tier in tiers:
            for p in tier:
                f, last_sig = pick_frame(p.shot, dialogue, avoid_sig=last_sig)
                p.img_full = grab(f / FPS)
        out = HERE / f'page-{pi+1:02d}.png'
        render_page(tiers, out)
        n = sum(len(t) for t in tiers)
        print(f'  page {pi+1}: {n} panels -> {out.name}')
