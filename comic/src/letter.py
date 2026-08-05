#!/usr/bin/env python3
"""Balloons, captions and lettering.

The single biggest change from the first draft is that a balloon and its tail are
drawn as one silhouette rather than two overlapping shapes. Drawing an ellipse
and then a triangle leaves the triangle's outline crossing the balloon body — a
visible seam that reads as a mistake. Building both into a mask, dilating it to
get the ring, and stroking that once gives a single continuous contour, which is
how a real balloon is inked.

Second change: comics letter at a roughly constant size across a page regardless
of panel size, and control balloon area by giving small panels less to say. We
cannot shorten the dialogue, so the font holds constant until a balloon would eat
more than a set fraction of its panel, then steps down for that balloon alone.
"""
import math
import random

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

INK = (16, 14, 13)
BALLOON_FILL = (253, 252, 249)
CAPTION_FILL = (250, 235, 197)
THOUGHT_FILL = (250, 250, 252)


class Letterer:
    def __init__(self, font_path_bold, font_path_reg, font_path_display, dpi):
        self.dpi = dpi
        self._bold = font_path_bold
        self._reg = font_path_reg
        self._disp = font_path_display
        self._cache = {}
        self.base = max(9, int(dpi * 0.083))
        self.stroke = max(2, int(dpi / 68))

    def font(self, kind, size):
        key = (kind, size)
        if key not in self._cache:
            path = {'bold': self._bold, 'reg': self._reg, 'disp': self._disp}[kind]
            self._cache[key] = ImageFont.truetype(path, size)
        return self._cache[key]

    # ------------------------------------------------------------- text metrics

    def wrap_balanced(self, text, font, max_w, draw):
        """Wrap, then even out the line lengths.

        A greedy wrap regularly leaves one word alone on the last line, which in
        a balloon looks like a typo. Re-wrapping at the average width the line
        count implies fixes it without adding lines."""
        words = text.split()
        if not words:
            return []

        def greedy(width):
            lines, cur = [], ''
            for w in words:
                trial = (cur + ' ' + w).strip()
                if draw.textlength(trial, font=font) <= width or not cur:
                    cur = trial
                else:
                    lines.append(cur)
                    cur = w
            if cur:
                lines.append(cur)
            return lines

        lines = greedy(max_w)
        if len(lines) > 1:
            total = draw.textlength(' '.join(words), font=font)
            even = total / len(lines) * 1.06
            alt = greedy(min(max_w, even))
            if len(alt) == len(lines):
                lines = alt
        return lines

    def block_size(self, lines, font, draw, leading=1.20):
        w = max((draw.textlength(l, font=font) for l in lines), default=0)
        lh = font.size * leading
        return w, lh * len(lines), lh

    # ------------------------------------------------------------ silhouettes

    def _stamp(self, img, shapes, fill, stroke_col=INK, stroke=None):
        """Draw a union of shapes as one filled silhouette with one outline.

        shapes: list of ('ellipse'|'polygon'|'rect', geometry)
        """
        stroke = stroke or self.stroke
        mask = Image.new('L', img.size, 0)
        md = ImageDraw.Draw(mask)
        for kind, geom in shapes:
            if kind == 'ellipse':
                md.ellipse(geom, fill=255)
            elif kind == 'polygon':
                md.polygon(geom, fill=255)
            else:
                md.rectangle(geom, fill=255)
        # Dilate then subtract: the difference is a ring that follows the union's
        # true outline, including where tail meets body.
        grown = mask.filter(ImageFilter.MaxFilter(stroke * 2 + 1))
        ring = ImageChops.subtract(grown, mask)
        img.paste(Image.new('RGB', img.size, fill), mask=mask)
        img.paste(Image.new('RGB', img.size, stroke_col), mask=ring)
        return mask

    # ---------------------------------------------------------------- balloons

    def balloon(self, img, draw, text, target, occupied, quiet_fn, thought=False):
        """Place and draw one speech balloon. Returns its bounding box."""
        W, H = img.size
        # Shrink until it fits; never clamp afterwards. Clamping the ellipse
        # after wrapping the text is what clipped "GLAD YOU ASKED, NEW GUY" —
        # the box got smaller, the lines did not.
        MAX_AREA, MAX_W, MAX_H = 0.30, 0.74, 0.56
        size = self.base
        floor = max(8, int(self.base * 0.58))
        while True:
            font = self.font('bold', size)
            # Narrow the wrap until the ellipse is a balloon shape rather than a
            # stretched lozenge. On a wide panel a line that simply fits produces
            # a 5:1 ellipse, which reads as a banner, not as speech; real
            # balloons sit around 1.5-2.5:1.
            budget = W * 0.40
            for _ in range(4):
                lines = self.wrap_balanced(text.upper(), font, budget, draw)
                tw, th, lh = self.block_size(lines, font, draw)
                bw = tw * 1.34 + size * 0.85
                bh = th * 1.58 + size * 0.60
                if bh <= 0 or bw / bh <= 2.45 or len(lines) >= 4:
                    break
                budget *= 0.74
            fits = (bw <= W * MAX_W and bh <= H * MAX_H
                    and bw * bh <= W * H * MAX_AREA)
            if fits or size <= floor:
                break
            size = max(floor, int(size * 0.90))
        bw, bh = int(bw), int(bh)

        bx, by = quiet_fn(bw, bh, occupied)
        cx, cy = bx + bw / 2, by + bh / 2

        # Tail: from the balloon edge toward the target, stopping well short.
        tx, ty = target
        ang = math.atan2(ty - cy, tx - cx)
        ex = cx + math.cos(ang) * bw * 0.5
        ey = cy + math.sin(ang) * bh * 0.5
        dist = math.hypot(tx - ex, ty - ey)
        reach = max(self.stroke * 5, min(dist * 0.62, min(W, H) * 0.17))
        tip = (ex + math.cos(ang) * reach, ey + math.sin(ang) * reach)
        # Keep the tip inside the panel.
        tip = (min(max(tip[0], 3), W - 3), min(max(tip[1], 3), H - 3))
        spread = 0.30
        p1 = (cx + math.cos(ang - spread) * bw * 0.5, cy + math.sin(ang - spread) * bh * 0.5)
        p2 = (cx + math.cos(ang + spread) * bw * 0.5, cy + math.sin(ang + spread) * bh * 0.5)

        shapes = [('ellipse', [bx, by, bx + bw, by + bh])]
        if thought:
            # Thought balloons trail bubbles instead of a tail.
            for k, f in ((0.55, 0.11), (0.78, 0.075), (0.95, 0.05)):
                r = min(bw, bh) * f
                px = ex + math.cos(ang) * reach * k
                py = ey + math.sin(ang) * reach * k
                shapes.append(('ellipse', [px - r, py - r, px + r, py + r]))
        else:
            shapes.append(('polygon', [p1, p2, tip]))

        self._stamp(img, shapes, THOUGHT_FILL if thought else BALLOON_FILL)

        y = cy - th / 2
        for l in lines:
            draw.text((cx, y), l, font=font, fill=INK, anchor='ma')
            y += lh
        return (bx, by, bx + bw, by + bh)

    # ---------------------------------------------------------------- captions

    def caption(self, img, draw, text, corner=0, occupied=()):
        """Rectangular narration box, pinned to a frame corner."""
        W, H = img.size
        size = max(9, int(self.base * 0.92))
        for _ in range(5):
            font = self.font('reg', size)
            lines = self.wrap_balanced(text, font, W * 0.44, draw)
            tw, th, lh = self.block_size(lines, font, draw, leading=1.16)
            if th < H * 0.34:
                break
            size = int(size * 0.9)
        pad = int(self.dpi * 0.032)
        bw, bh = int(tw + pad * 2), int(th + pad * 1.6)
        inset = int(self.dpi * 0.03)
        bx = inset if corner % 2 == 0 else W - bw - inset
        by = inset if corner < 2 else H - bh - inset
        self._stamp(img, [('rect', [bx, by, bx + bw, by + bh])], CAPTION_FILL,
                    stroke=max(1, self.stroke - 1))
        font = self.font('reg', size)
        y = by + pad * 0.8
        for l in lines:
            draw.text((bx + pad, y), l, font=font, fill=INK)
            y += lh
        return (bx, by, bx + bw, by + bh)

    # -------------------------------------------------------------------- sfx

    def sfx(self, img, draw, text, at):
        """Onomatopoeia: display face, heavy outline, tilted."""
        size = int(self.dpi * 0.22)
        font = self.font('disp', size)
        w = draw.textlength(text.upper(), font=font)
        layer = Image.new('RGBA', (int(w + size), int(size * 2)), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        ld.text((layer.width / 2, layer.height / 2), text.upper(), font=font,
                fill=(255, 236, 92, 255), anchor='mm',
                stroke_width=max(3, self.stroke * 2), stroke_fill=INK)
        layer = layer.rotate(random.uniform(-11, 11), expand=True,
                             resample=Image.BICUBIC)
        img.paste(layer, (int(at[0] - layer.width / 2), int(at[1] - layer.height / 2)), layer)


# ------------------------------------------------------------------- page trim

def inked_rect(draw, box, colour=INK, width=3, jitter=1.6, seed=0):
    """Panel border with a slight wobble, so the page reads as inked rather than
    mechanically ruled. Seeded, so a re-run is identical."""
    rnd = random.Random(seed)
    x0, y0, x1, y1 = box

    def edge(a, b, n=7):
        pts = []
        for i in range(n + 1):
            t = i / n
            x = a[0] + (b[0] - a[0]) * t
            y = a[1] + (b[1] - a[1]) * t
            pts.append((x + rnd.uniform(-jitter, jitter), y + rnd.uniform(-jitter, jitter)))
        return pts

    ring = (edge((x0, y0), (x1, y0)) + edge((x1, y0), (x1, y1))[1:]
            + edge((x1, y1), (x0, y1))[1:] + edge((x0, y1), (x0, y0))[1:])
    draw.line(ring + [ring[0]], fill=colour, width=width, joint='curve')


def paper_grain(img, amount=5, seed=7):
    """Very light monochrome grain over the whole page."""
    rnd = random.Random(seed)
    noise = Image.effect_noise(img.size, 22).convert('L')
    noise = noise.point(lambda v: 128 + (v - 128) * amount / 100)
    return ImageChops.overlay(img, Image.merge('RGB', (noise, noise, noise)))
