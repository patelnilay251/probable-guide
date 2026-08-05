#!/usr/bin/env python3
"""Find where the speaking character is, so a balloon tail has a target.

Haar cascades turned out to be high-precision and low-recall on this film: at a
sensible scale they fire on 7 of 41 panels and every hit is a real face, but they
miss every masked character — and most characters here are masked, so there is no
eye/nose/mouth shading pattern to key on.

So: use a face when one is found, otherwise fall back to a figure detector built
on what actually separates foreground from background in this film. The painted
backgrounds are soft and desaturated; the characters are hard-edged and
saturated. Edge density times saturation isolates them well.
"""
import numpy as np
import cv2

_FRONTAL = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_frontalface_default.xml')
_PROFILE = cv2.CascadeClassifier(cv2.data.haarcascades + 'haarcascade_profileface.xml')


def find_face(bgr):
    """Largest confident face box, or None. Detection runs at ~320px wide: at
    full resolution the same cascade fires on background texture."""
    h, w = bgr.shape[:2]
    scale = 320 / max(w, 1)
    small = cv2.resize(bgr, (int(w * scale), int(h * scale))) if scale < 1 else bgr
    g = cv2.equalizeHist(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY))
    boxes = []
    for c in (_FRONTAL, _PROFILE):
        for (x, y, bw, bh) in c.detectMultiScale(g, 1.08, 5, minSize=(18, 18)):
            boxes.append((bw * bh, x, y, bw, bh))
    if not boxes:
        return None
    _, x, y, bw, bh = max(boxes)
    inv = 1 / scale if scale < 1 else 1.0
    return (x * inv, y * inv, bw * inv, bh * inv)


def figure_mask(bgr):
    """Foreground-ness map: hard edges that are also saturated."""
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    sat = hsv[..., 1].astype(np.float32) / 255.0
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    edge = np.abs(cv2.Laplacian(cv2.GaussianBlur(g, (0, 0), 1.2), cv2.CV_32F))
    edge /= (edge.max() + 1e-6)
    score = cv2.GaussianBlur(edge * (0.35 + sat), (0, 0), 6)
    return score / (score.max() + 1e-6)


def find_figure(bgr):
    """Centroid of the best figure blob, biased upward toward the head.

    Picking the *largest* blob aimed at the chai cup again and again: a big
    smooth saturated object beats a character on area alone. A character carries
    edges throughout — costume seams, face, hair — and several hues at once,
    where the cup is one hue and smooth inside. So blobs are scored on interior
    edge density and hue spread, with area only as a mild term.

    Heads sit above torsos, so the target is lifted off the centroid; a tail
    aimed at the centroid lands on a chest."""
    s = figure_mask(bgr)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    hue = hsv[..., 0].astype(np.float32)
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    edge = np.abs(cv2.Laplacian(g, cv2.CV_32F))
    edge /= (edge.max() + 1e-6)

    thr = float(np.percentile(s, 88))
    mask = (s >= thr).astype(np.uint8)
    n, labels, stats, cents = cv2.connectedComponentsWithStats(mask, 8)
    H, W = s.shape
    if n <= 1:
        return (W / 2, H / 2)

    best, pick = -1.0, 1
    total = float(H * W)
    for i in range(1, n):
        area = stats[i, cv2.CC_STAT_AREA]
        if area < total * 0.004:
            continue
        sel = labels == i
        interior = float(edge[sel].mean())
        # Circular spread of hue: a multi-hue blob reads as a figure, a single
        # flat hue as an object.
        h = hue[sel] * (2 * np.pi / 180.0)
        spread = 1.0 - float(np.hypot(np.cos(h).mean(), np.sin(h).mean()))
        score = (area / total) ** 0.35 * (0.25 + interior) * (0.35 + spread)
        if score > best:
            best, pick = score, i

    cx, cy = cents[pick]
    top, height = stats[pick, cv2.CC_STAT_TOP], stats[pick, cv2.CC_STAT_HEIGHT]
    return (float(cx), float(max(top + height * 0.18, cy - height * 0.30)))


def speaker_target(pil_img):
    """Where a tail should point, in pixel coords. Face if found, else figure."""
    bgr = cv2.cvtColor(np.asarray(pil_img), cv2.COLOR_RGB2BGR)
    f = find_face(bgr)
    if f:
        x, y, w, h = f
        return (x + w / 2, y + h * 0.55), 'face'
    return find_figure(bgr), 'figure'
