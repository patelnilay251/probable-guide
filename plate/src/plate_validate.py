#!/usr/bin/env python3
"""Ground-truth gate. Run this before believing any plate.

The super-resolution attempt failed partly because its synthetic test used ideal
isotropic motion the real clip never has, so the gate passed on a case that did
not exist. This one is adversarial instead: a real frame from this film as the
background (real texture, real halftone screens), a camera that pans AND rotates
AND zooms, and an occluder placed in *world* coordinates so its motion is
independent of the camera's.

The first version of this gate had the occluder fixed in frame coordinates, and
both cases passed. That was not the estimator being good, it was the test being
wrong: a frame-fixed block is swept across the plate by the camera pan alone, so
"does a stationary character survive?" was never asked. Fixing it exposes the
rule that actually governs this method — what matters is not whether the
character moves, but whether it moves *relative to the plate*:

    camera moves + occluder travels  -> erased
    camera moves + occluder static   -> SURVIVES  (it owns those plate pixels)
    camera locked + occluder travels -> erased
    camera locked + occluder static  -> SURVIVES

Two of the four must fail. A gate that only checks the passing cases cannot tell
a working method from a metric that says yes to everything.
"""
import warnings

import cv2
import numpy as np

import plate as P

N = 60
FW, FH = 1280, 534
PAD_T, PAD_L = 180, 300
CX, CY = FW / 2, FH / 2
BASE = np.array([[1, 0, PAD_L], [0, 1, PAD_T], [0, 0, 1]], float)
BLOCK = np.array([225, 40, 60], np.uint8)


def synth_camera(i, moving):
    """Ground truth: frame-i pixel coordinates -> background ("world") coords."""
    if not moving:
        return BASE.copy()
    t = i / (N - 1)
    tx, ty = 420.0 * t, 90.0 * np.sin(np.pi * t)
    ang, sc = np.deg2rad(4.0 * t), 1.0 + 0.10 * t
    c, s = np.cos(ang) * sc, np.sin(ang) * sc
    R = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    to_c = np.array([[1, 0, -CX], [0, 1, -CY], [0, 0, 1]], float)
    fro_c = np.array([[1, 0, CX + tx], [0, 1, CY + ty], [0, 0, 1]], float)
    return BASE @ fro_c @ R @ to_c


def occluder_world(i, travel):
    """Occluder rectangle in world coords. Pauses for the middle third, because
    a pause is the case that breaks a median and an always-moving test hides it."""
    t = i / (N - 1)
    u = t if t < 0.33 else (0.33 if t < 0.66 else t - 0.33)
    x0 = PAD_L + 150 + u * travel
    y0 = PAD_T + 130 + 60 * np.sin(u * 6)
    return x0, y0, x0 + 210 * (0.85 + 0.4 * u), y0 + 300 * (0.85 + 0.25 * u)


def build(bg, moving, travel):
    """N rendered frames, plus the world-space region the occluder ever touched."""
    Hw, Ww = bg.shape[:2]
    frames = []
    ever = np.zeros((Hw, Ww), np.uint8)
    for i in range(N):
        wm = np.zeros((Hw, Ww), np.uint8)
        x0, y0, x1, y1 = (int(round(v)) for v in occluder_world(i, travel))
        cv2.rectangle(wm, (x0, y0), (x1, y1), 255, -1)
        ever |= wm
        Minv = np.linalg.inv(synth_camera(i, moving))
        f = cv2.warpPerspective(bg, Minv, (FW, FH), flags=cv2.INTER_LANCZOS4)
        fm = cv2.warpPerspective(wm, Minv, (FW, FH), flags=cv2.INTER_LINEAR)
        f[fm > 127] = BLOCK
        frames.append(f)
    return np.array(frames), ever


def median_plate(frames, Hs, T, CW, CH, band=48):
    """Temporal median in canvas coordinates, ignoring out-of-frame pixels."""
    keys = sorted(Hs)
    warped = np.empty((len(keys), CH, CW, 3), np.float32)
    valid = np.empty((len(keys), CH, CW), bool)
    for j, k in enumerate(keys):
        warped[j], valid[j] = P.warp(frames[k], T @ Hs[k], CW, CH)
    plate = np.zeros((CH, CW, 3), np.float32)
    cov = valid.sum(axis=0).astype(np.int32)
    with warnings.catch_warnings():
        warnings.simplefilter('ignore', RuntimeWarning)   # all-NaN = uncovered
        for y in range(0, CH, band):
            y1 = min(y + band, CH)
            st = np.where(valid[:, y:y1, :, None], warped[:, y:y1], np.nan)
            plate[y:y1] = np.nan_to_num(np.nanmedian(st, axis=0))
    return plate, cov


src = P.decode(1180, 1)[0]                       # a market frame: dense texture
bg = cv2.copyMakeBorder(src, PAD_T, PAD_T, PAD_L, 700, cv2.BORDER_REFLECT)
corners = np.float32([[0, 0], [FW, 0], [FW, FH], [0, FH]]).reshape(-1, 1, 2)

CASES = [
    ('camera moves + occluder travels', True,  1300.0, 'erased'),
    ('camera moves + occluder static',  True,     0.0, 'survives'),
    ('camera locked + occluder travels', False, 1300.0, 'erased'),
    ('camera locked + occluder static',  False,    0.0, 'survives'),
]

print(f"{'case':<34} {'H err':>7} {'drift':>7} {'left':>7} {'PSNR':>7}  expect     verdict")
rows = []
for name, moving, travel, expect in CASES:
    frames, ever = build(bg, moving, travel)
    Hs, stats = P.chain(frames, step=1, nfeat=2500)
    fails = sum(1 for s in stats if not s['ok'])

    errs = []
    for k in sorted(Hs):
        truth = np.linalg.inv(synth_camera(0, moving)) @ synth_camera(k, moving)
        got = cv2.perspectiveTransform(corners, Hs[k]).reshape(-1, 2)
        want = cv2.perspectiveTransform(corners, truth).reshape(-1, 2)
        errs.append(float(np.abs(got - want).max()))

    T, CW, CH = P.canvas_bounds(Hs, FW, FH)
    plate, cov = median_plate(frames, Hs, T, CW, CH)
    ref = cv2.warpPerspective(bg, T @ np.linalg.inv(BASE), (CW, CH),
                              flags=cv2.INTER_LANCZOS4)

    zone = cv2.warpPerspective(ever, T @ np.linalg.inv(BASE), (CW, CH),
                               flags=cv2.INTER_LINEAR) > 127
    test = zone & (cov >= 5)
    still = (np.abs(plate - BLOCK).max(axis=2) < 42) & test
    left = 100.0 * still.sum() / max(test.sum(), 1)
    mse = ((plate - ref.astype(np.float32))[test] ** 2).mean()
    psnr = 10 * np.log10(255 ** 2 / mse) if mse > 0 else 99.0
    hm, dr = float(np.median(errs)), float(errs[-1])

    if expect == 'erased':
        verdict = 'PASS' if (left < 1.0 and hm < 1.0 and psnr > 24) else 'FAIL'
    else:
        verdict = 'PASS (fails as it must)' if left > 20.0 else 'GATE BROKEN'
    print(f"{name:<34} {hm:>7.3f} {dr:>7.3f} {left:>6.1f}% {psnr:>7.2f}  "
          f"{expect:<10} {verdict}")
    rows.append(dict(case=name, h_err=round(hm, 4), drift=round(dr, 4),
                     left=round(float(left), 2), psnr=round(float(psnr), 2),
                     fails=fails, canvas=[CW, CH], verdict=verdict))
    np.save(f"val_{'mov' if moving else 'lock'}_{int(travel)}.npy",
            np.clip(plate, 0, 255).astype(np.uint8))

import json
json.dump(rows, open('plate_validate.json', 'w'), indent=1)
