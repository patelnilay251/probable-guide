#!/usr/bin/env python3
"""Background-plate reconstruction: warp a whole shot into one canvas by
per-frame homography, then take a temporal median so the moving cast drops out
and the painted set remains.

The premise super-resolution lacked. There, the "scene" was a new drawing every
frame, so nothing persisted for a global shift to align. Here the target is only
the background, which genuinely is a fixed thing being panned across — the
characters are the part we want gone, and a median is how you get rid of them.
"""
import subprocess
import warnings

import cv2
import numpy as np

FPS = 24000 / 1001
W, H = 1280, 534


def decode(start_frame, count, scale=1.0):
    """Decode `count` frames starting at `start_frame` from the tonemapped copy."""
    w, h = int(round(W * scale)), int(round(H * scale))
    if w % 2:
        w += 1
    if h % 2:
        h += 1
    cmd = ['ffmpeg', '-v', 'error', '-ss', f'{start_frame / FPS:.6f}',
           '-i', 'work.mp4', '-frames:v', str(count)]
    if scale != 1.0:
        cmd += ['-vf', f'scale={w}:{h}:flags=lanczos']
    cmd += ['-f', 'rawvideo', '-pix_fmt', 'rgb24', '-']
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    n = len(raw) // (w * h * 3)
    return np.frombuffer(raw, np.uint8)[:n * w * h * 3].reshape(n, h, w, 3)


# --------------------------------------------------------------- registration

def gray(f):
    return cv2.cvtColor(f, cv2.COLOR_RGB2GRAY)


def features(g, n=4000, mask=None):
    sift = cv2.SIFT_create(nfeatures=n)
    kp, des = sift.detectAndCompute(g, mask)
    return kp, des


def match(kpa, desa, kpb, desb, ratio=0.75):
    """Lowe-ratio matched point pairs, b -> a."""
    if desa is None or desb is None or len(kpa) < 4 or len(kpb) < 4:
        return np.zeros((0, 2), np.float32), np.zeros((0, 2), np.float32)
    bf = cv2.BFMatcher(cv2.NORM_L2)
    raw = bf.knnMatch(desb, desa, k=2)
    good = [m for m, n in (p for p in raw if len(p) == 2) if m.distance < ratio * n.distance]
    pb = np.float32([kpb[m.queryIdx].pt for m in good])
    pa = np.float32([kpa[m.trainIdx].pt for m in good])
    return pa, pb


def homography(pa, pb, thresh=2.0):
    """Fit b -> a. Returns (Hint, inlier_mask) or (None, None)."""
    if len(pa) < 8:
        return None, None
    Hm, mask = cv2.findHomography(pb, pa, cv2.RANSAC, thresh, maxIters=5000,
                                  confidence=0.999)
    if Hm is None:
        return None, None
    return Hm, mask.ravel().astype(bool)


def residual(Hm, pa, pb, inl):
    """RMS reprojection error over inliers, in pixels."""
    if Hm is None or inl is None or inl.sum() < 4:
        return float('nan')
    proj = cv2.perspectiveTransform(pb[inl].reshape(-1, 1, 2), Hm).reshape(-1, 2)
    return float(np.sqrt(((proj - pa[inl]) ** 2).sum(axis=1).mean()))


# ------------------------------------------------------------------- mosaicing

def chain(frames, step=1, nfeat=2000, thresh=1.5, min_inl=25):
    """Homography from each frame into frame 0's coordinates.

    Chained through consecutive pairs rather than matched directly against
    frame 0: a fast move puts the endpoints beyond descriptor matching range,
    while each single step stays small. Returns (Hs, stats).
    """
    idxs = list(range(0, len(frames), step))
    feats, Hs, stats = {}, {}, []

    def get(i):
        if i not in feats:
            feats[i] = features(gray(frames[i]), n=nfeat)
        return feats[i]

    Hs[idxs[0]] = np.eye(3)
    Hc = np.eye(3)
    for a, b in zip(idxs, idxs[1:]):
        kpa, desa = get(a)
        kpb, desb = get(b)
        pa, pb = match(kpa, desa, kpb, desb)
        Hm, inl = homography(pa, pb, thresh=thresh)
        ok = Hm is not None and inl.sum() >= min_inl
        stats.append(dict(a=a, b=b, ok=bool(ok),
                          inliers=0 if inl is None else int(inl.sum()),
                          matched=len(pa),
                          rms=residual(Hm, pa, pb, inl) if ok else None))
        Hc = Hc @ (Hm if ok else np.eye(3))
        Hs[b] = Hc.copy()
        feats.pop(a, None)
    return Hs, stats


def canvas_bounds(Hs, w, h, pad=0):
    """Union of warped footprints. Returns (offset_matrix, CW, CH)."""
    corners = np.float32([[0, 0], [w, 0], [w, h], [0, h]]).reshape(-1, 1, 2)
    pts = np.vstack([cv2.perspectiveTransform(corners, M).reshape(-1, 2)
                     for M in Hs.values()])
    x0, y0 = np.floor(pts.min(axis=0)).astype(int) - pad
    x1, y1 = np.ceil(pts.max(axis=0)).astype(int) + pad
    T = np.array([[1, 0, -x0], [0, 1, -y0], [0, 0, 1]], np.float64)
    return T, int(x1 - x0), int(y1 - y0)


def warp(frame, M, CW, CH, mask=None):
    """Warp a frame (and its validity mask) into canvas coordinates."""
    out = cv2.warpPerspective(frame, M, (CW, CH), flags=cv2.INTER_LANCZOS4,
                              borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    src = np.ones(frame.shape[:2], np.float32) if mask is None else mask.astype(np.float32)
    val = cv2.warpPerspective(src, M, (CW, CH), flags=cv2.INTER_LINEAR,
                              borderMode=cv2.BORDER_CONSTANT, borderValue=0)
    return out, val > 0.999


def chain_anchored(frames, step=1, nfeat=2500, thresh=1.5, min_inl=25, look=4):
    """Like `chain`, but a frame that will not match is dropped rather than
    assigned identity.

    Substituting identity on failure silently claims the camera stopped, which
    corrupts every later frame in the chain. Two shots here need this: a whip pan
    outruns descriptor matching, and this film cuts to flat stylised flash frames
    that carry no features at all. So try the last successfully registered frame
    first, then progressively earlier ones; if nothing matches, leave the frame
    unregistered and keep the anchor where it was.
    """
    idxs = list(range(0, len(frames), step))
    feats = {}

    def get(i):
        if i not in feats:
            feats[i] = features(gray(frames[i]), n=nfeat)
        return feats[i]

    Hs = {idxs[0]: np.eye(3)}
    anchors = [idxs[0]]                       # registered frames, most recent last
    stats = []
    for b in idxs[1:]:
        kpb, desb = get(b)
        got = None
        for a in reversed(anchors[-look:]):
            kpa, desa = get(a)
            pa, pb = match(kpa, desa, kpb, desb)
            Hm, inl = homography(pa, pb, thresh=thresh)
            if Hm is not None and inl.sum() >= min_inl:
                got = (a, Hm, int(inl.sum()), residual(Hm, pa, pb, inl), len(pa))
                break
        if got is None:
            stats.append(dict(b=b, ok=False, via=None, inliers=0, rms=None))
            continue
        a, Hm, ni, rms, nm = got
        Hs[b] = Hs[a] @ Hm
        anchors.append(b)
        stats.append(dict(b=b, ok=True, via=a, inliers=ni, rms=rms, matched=nm))
        keep = set(anchors[-look:]) | {b}
        for k in list(feats):
            if k not in keep:
                feats.pop(k)
    return Hs, stats


def shorth(stack, valid, k_frac=0.25, band=48, min_k=5):
    """Per-pixel shortest-half location estimate over a time stack.

    A median asks "what is the middle value here", which is the wrong question
    when a character occupies a pixel for most of the shot: the middle value is
    then the character. The shorth asks "where are these samples densest", which
    is the right question, because a painted background is nearly constant over
    time while a character passing through contributes a spread of values. So the
    tightest window in the sorted samples is the background even when the
    background is a minority.

    Formally: sort the samples by luminance, find the narrowest window holding
    k of them, and average the frames in that window. Breakdown point is 1 - k/n
    rather than the median's 0.5.
    """
    n, H, W = stack.shape[0], stack.shape[1], stack.shape[2]
    out = np.zeros((H, W, 3), np.float32)
    used = np.zeros((H, W), np.int32)
    for y in range(0, H, band):
        y1 = min(y + band, H)
        blk = stack[:, y:y1].astype(np.float32)
        vl = valid[:, y:y1]
        # Invalid samples are pushed to +inf so they sort to the end and never
        # land inside a candidate window.
        lum = (0.299 * blk[..., 0] + 0.587 * blk[..., 1] + 0.114 * blk[..., 2])
        lum = np.where(vl, lum, np.inf)
        order = np.argsort(lum, axis=0)
        ls = np.take_along_axis(lum, order, axis=0)
        cnt = vl.sum(axis=0)
        k = np.maximum(min_k, (cnt * k_frac).astype(np.int32))
        kmax = int(k.max())

        best_w = np.full((y1 - y, W), np.inf, np.float32)
        best_s = np.zeros((y1 - y, W), np.int32)
        for kk in range(min_k, kmax + 1):
            here = (k == kk) & (cnt >= kk)
            if not here.any():
                continue
            w = ls[kk - 1:] - ls[:n - kk + 1]
            w = np.where(np.isfinite(w), w, np.inf)
            s = np.argmin(w, axis=0)
            wv = np.take_along_axis(w, s[None], axis=0)[0]
            upd = here & (wv < best_w)
            best_w[upd] = wv[upd]
            best_s[upd] = s[upd]

        acc = np.zeros((y1 - y, W, 3), np.float32)
        num = np.zeros((y1 - y, W), np.float32)
        for j in range(kmax):
            take = (j < k) & (best_s + j < n)
            if not take.any():
                continue
            idx = np.clip(best_s + j, 0, n - 1)
            src = np.take_along_axis(order, idx[None], axis=0)[0]
            vals = np.take_along_axis(blk, src[None, ..., None], axis=0)[0]
            okv = np.take_along_axis(vl, src[None], axis=0)[0] & take
            acc[okv] += vals[okv]
            num += okv
        good = num > 0
        out[y:y1][good] = acc[good] / num[good, None]
        used[y:y1] = num.astype(np.int32)
    return out, used


def iterative_plate(stack, valid, iters=3, min_area=900, close=15, min_keep=3):
    """Background estimate by iterated spatial foreground masking.

    The two-pass version of this rejected, per pixel, the samples furthest from
    the first median. That is backwards exactly where it matters: at a pixel the
    character occupies in most frames, the first median *is* the character, so the
    few genuine background samples are the ones that look like outliers and get
    thrown away. The estimator was most confident where it was most wrong.

    A character is a connected region, so the fix is to decide foreground
    spatially and then let that decision speak for every pixel inside it. An
    interior pixel that agrees with a contaminated median is still masked, because
    the blob it belongs to was identified by its edges — where contrast against
    the background is unmistakable — and closed inward.

    Returns (plate, clean_count, hole_mask).
    """
    n = stack.shape[0]
    st = stack.astype(np.float32)

    def med(use, band=64):
        """Banded masked median: the full float stack times a np.where copy is
        gigabytes at real frame counts."""
        H = st.shape[1]
        out = np.zeros(st.shape[1:], np.float32)
        with np.errstate(all='ignore'), warnings.catch_warnings():
            warnings.simplefilter('ignore', RuntimeWarning)
            for y in range(0, H, band):
                y1 = min(y + band, H)
                out[y:y1] = np.nan_to_num(np.nanmedian(
                    np.where(use[:, y:y1, :, None], st[:, y:y1], np.nan), axis=0))
        return out

    plate = med(valid)
    keep = valid.copy()
    ko = np.ones((3, 3), np.uint8)
    kc = np.ones((close, close), np.uint8)
    for _ in range(iters):
        dev = np.abs(st - plate[None]).max(axis=3)
        # One robust global scale, not a per-pixel one: a per-pixel spread is
        # itself contaminated by the character it is meant to detect.
        sigma = 1.4826 * np.median(dev[valid])
        thr = max(20.0, 4.0 * sigma)
        keep = valid.copy()
        for t in range(n):
            m = ((dev[t] > thr) & valid[t]).astype(np.uint8)
            m = cv2.morphologyEx(m, cv2.MORPH_OPEN, ko)
            m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, kc)
            nl, lab, stt, _ = cv2.connectedComponentsWithStats(m, 8)
            fg = np.zeros_like(m, bool)
            for i in range(1, nl):
                if stt[i, cv2.CC_STAT_AREA] >= min_area:
                    fg |= (lab == i)
            keep[t] &= ~fg
        cnt = keep.sum(axis=0)
        enough = cnt >= min_keep
        plate = med(np.where(enough[None], keep, valid))
    cnt = keep.sum(axis=0)
    return plate, cnt.astype(np.int32), (cnt < min_keep) & (valid.sum(axis=0) > 0)
