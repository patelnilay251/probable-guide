# plate

Reconstructing the painted sets of *Spider-Man: Across the Spider-Verse* (2023)
from the film's own frames, by warping a whole shot into one canvas and taking a
per-pixel temporal median — so the moving cast drops out and the background
remains.

Same 90-second Mumbattan clip as [`../comic`](../comic), same 41 detected shots.

## What's in `out/`

| File | What it is |
|---|---|
| `plate-cast-removed.png` | The headline. A frame of the Mumbattan street beside the same street with Pavitr subtracted out of it. |
| `plate-wider-than-frame.png` | Two shots whose camera moved far enough that the fused canvas exceeds the frame, with one frame's footprint outlined inside it. |
| `plate-measurements.png` | What the method can and cannot do, measured. |
| `plate-31.png` | The street plate at full resolution. 14 frames. |
| `plate-23.png` | The promenade, 64 frames. The foreground sign is gone; the crowd smears. |
| `plate-28.png` | The crane down into the market. 1.37× by 2.39× one frame. |
| `plate-16.png` | The pile of comics. 1.26× by 1.43×. |
| `plate-01.png` | A failure, kept: 4.38× wide but only 5 samples deep, so it is a motion-blur streak rather than a plate. |

## The one rule that governs everything

A temporal median removes a thing when the background behind it is visible in
more than half the frames. That has nothing to do with whether the character
moves — it is whether the character moves **relative to the plate**:

| | occluder travels | occluder static |
|---|---|---|
| **camera moves** | erased | **survives** |
| **camera locked** | erased | **survives** |

All four are in `src/plate_validate.py` as a gate, against a synthetic camera
over a real frame of the film, and **two of them have to fail**. A gate that
only checks the passing cases cannot tell a working method from a metric that
says yes to everything.

The first version of that gate passed all four, and it was the gate that was
wrong, not the method: the occluder was fixed in *frame* coordinates, so camera
pan alone swept it across the plate and "does a stationary character survive?"
was never asked.

Measured: camera recovered to 0.02–0.41 px, chain drift 0.43 px over 60 frames,
0.0% of the occluder left in both erasing cases and ~64% in both surviving ones.

## Findings worth keeping

**15 of 40 shots never move the camera.** This film composes with locked frames
and in-frame motion. Those shots register to 0.06 px and need no warp at all —
but they are also where a character who stands still is unrecoverable. The chai
scene (shots 19 and 22) gives ghosts, not plates, and that is the negative
control coming true on real footage. See
`diagnostics/seated-cast-survives.png`.

**Shot 31 works because Pavitr walks.** He is in all 14 frames, but no pixel is
his for more than half the shot, so the median drops him. About 80% of him goes;
what is left is a smear, which is the honest edge of the method.

**The moving shots are strongly multiplane.** Beyond an 8 px reprojection error a
single homography rejects 81% of matches on shot 1 and 100% on shot 28 — the film
builds its world in stacked depth planes and moves the camera through them, and
no 8-parameter warp covers two planes at once. RANSAC hides this: it fits the
dominant plane and calls the rest outliers, so the inlier RMS looks fine while a
third of the frame is misaligned. Shot 16 is the exception and the reason is
visible in the picture — it is a flat pile of comic books, and a plane is the one
case a homography handles exactly.

**Two better-sounding estimators were built and rejected.** Both fell to the same
discipline: sweep across occlusion duty against known truth rather than
spot-check.

- *The shorth* (average the tightest window in the sorted samples) beat the
  median from duty 0.40 to 0.85 — and lost badly at 0.25, where the median is
  already perfect. It prefers the least-variable samples, and a flat costume
  colour varies less than a halftone-textured painted background, so its bias
  points exactly the wrong way for this film's art style. One duty value would
  have hidden that.
- *An iterated spatial foreground mask* tied the median everywhere, for a
  diagnosable reason: it bootstraps from the first median, so at a pixel the
  character owns, that median **is** the character and the mask marks the true
  background as foreground. The polarity inverts. Only a fallback rescued it to
  parity.

The plain median shipped. What limits the result is how many frames leave a given
pixel unoccluded, and no estimator manufactures a sample that was never taken.

**No two shots share a camera setup.** Pooling frames across a cut would have
been free extra samples — a cut is a discontinuity in time, not in space — but
nothing in the clip reached 40 inliers against shot 31. Every angle here is
unique.

**Substituting identity for a failed match is worse than dropping the frame.**
It silently claims the camera stopped and corrupts every later frame in the
chain. Two shots need the fallback in `chain_anchored`: a whip pan outruns
descriptor matching, and this film cuts to flat stylised flash frames with no
features at all. Shot 36 went from 14 broken links to 44 frames correctly
identified as unregisterable and skipped.

**The screen-space worry didn't materialise.** Halftone dots and chromatic
aberration are applied after render, so they do not move when the camera does,
and SIFT keying on them would have reported a camera that never moved while
showing excellent inlier counts. Checked directly in `src/probe_screen.py`
against whole-frame phase correlation: it does not happen. The dots are locked to
the artwork, not the screen.

**Histogram shot detection merges montages.** Shot 17 measures 7.72× by 6.23× and
it is not one shot — it is a panel-split montage that stayed within one palette,
so the chain was tracking a sliding comic panel. This is the exact complement of
the finding in `../comic`, where frame-difference detection *over*-segmented one
continuous move into four shots.

## What's still wrong

**The crowd stays.** Market extras animate but hold their ground in world
coordinates, so they own their pixels and survive every time. Shot 28's plate has
Pavitr gone and the entire crowd intact.

**Nothing recovers a seated character**, and nothing in this approach can. The
fix is not a better estimator, it is a different signal — optical flow labels
moving pixels without bootstrapping from a contaminated median, which is the one
avenue here that does not have the polarity problem baked in.

**Parallax caps the moving shots.** A homography is the wrong model for a
multiplane scene. A per-plane segmentation, or a depth-aware warp, is the real
answer and is a much larger piece of work.

**The duty statistic in `locked_scan.py` has a blind spot** and it is documented
in the code: where a character never moves, the median becomes the character, so
those pixels report near-zero deviation — indistinguishable from clean background
by that statistic alone. It ranks candidates; it does not certify them, and the
pictures still had to be looked at.

## Running it

```
pip install numpy pillow matplotlib "opencv-python-headless==4.10.0.84" scikit-image
# needs ffmpeg with libzimg for the HDR tonemap
```

The video is not in this repo. Regenerating needs `work.mp4` — a tonemapped SDR
copy of the clip — beside the scripts, built as described in
[`../comic/README.md`](../comic/README.md), plus `shots-hist.json` and
`cad2_shots.json` from that project.

```
python3 src/probe_decode.py       # verify the decoder seeks accurately first
python3 src/plate_validate.py     # the gate — 4 cases, 2 must fail
python3 src/estimator_gate.py     # median vs shorth vs iterative mask
python3 src/survey.py             # camera motion, all 40 shots
python3 src/locked_scan.py        # rank the locked shots
python3 src/plate_build.py 31     # one plate
python3 src/render_plates.py      # the two image deliverables
python3 src/plot_plate.py         # the measurements figure
```

`data/plate_results.json` records the measured numbers the figure is drawn from,
so every value in it is traceable to the script that produced it.

## Credit

Frames are from *Spider-Man: Across the Spider-Verse* (2023), Sony Pictures
Animation. Held here as derived analysis output, not as a copy of the film. The
video itself is deliberately not committed.
