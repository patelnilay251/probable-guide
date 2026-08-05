# comic

Turning 90 seconds of *Spider-Man: Across the Spider-Verse* (2023) into comic
pages — automatically, from the film's own frames and its subtitle track.

The clip is the Mumbattan sequence: Pavitr's introduction through the chai
argument, his room, the market. 41 detected shots over four pages.

Nothing here stylises the image. The film is already comic art — Ben-Day dots,
halftone screens, chromatic aberration are in the frames — so the work is
selection, cropping, tiering and lettering.

## What's in `out/`

| Directory | What it is |
|---|---|
| `gen-02-current/` | The current generation. 4 pages, plus all 41 panels individually in `panels-lettered/` and un-lettered in `panels-raw/`. `panels.json` records which shot, page, tier and dialogue each panel came from. |
| `gen-01-reconstructed/` | The earlier lettering, for comparison. 4 pages plus 41 lettered panels. **This is a reconstruction, not a recovery** — see below. |
| `../legacy/` | `page-05-gen2-survivor.png`, the one genuinely original page from an earlier generation. |

### On the lost generations

Every render wrote to the same `page-*.png` filenames, so each generation
overwrote the last. By the time the pages were worth keeping, the earlier ones
were gone. The single survivor in `legacy/` lived only by accident: it is page 5
of a five-page generation, and later generations produced four pages, so nothing
overwrote it.

`src/render_v1.py` therefore *reconstructs* the first-generation lettering from
the code as it stood before the rewrite — rounded-rectangle balloons, tail aimed
at the edge-energy centroid, one fixed font size, no reading-order constraint,
ruled rather than inked borders. It reproduces the behaviour, not the original
bytes.

`src/export_panels.py` now writes into `out/<generation>/`, so this cannot happen
again.

## The three things that make it read as a comic

**Tiers, not a grid.** Real comics lay out in horizontal tiers whose height falls
out of how many panels they hold and at what aspect. Panel width tracks shot
duration, so a 12-second shot claims a full-width tier and a half-second cut gets
a narrow slot.

**Detail-seeking crops.** The source is 2.39:1, so an unconstrained crop makes
every panel a letterbox strip. A sliding window picks the crop holding the most
edge energy, with a penalty against looking like the previous panel.

**Comic grammar from the subtitle markup.** The SDH track carries structure that
maps directly onto comic convention:

| SRT | Comic |
|---|---|
| plain text | speech balloon with a tail |
| `<i>italic</i>` — off-screen or voice-over | rectangular caption box |
| `[Name]` prefix | who the tail points at |
| `[bracketed only]` — a sound cue | burst lettering |

That last distinction is what stops the page reading like screenshots with text
pasted on. Pavitr's whole "being Spider-Man is so easy" monologue narrates in
caption boxes while the on-screen banter stays in balloons, because the subtitle
file already knew the difference.

## Findings worth keeping

**The film's own craft breaks standard shot detection.** Frame-difference
detection produced four separate "shots" of 0.17s each inside one continuous
aerial move. The cause is specific to this film: characters are animated on twos
and threes, so a drawing is held for several frames, the difference signal drops
to zero, and the spike when the next drawing appears reads as a cut. Switching to
colour-histogram distance fixed it, and gave a *plateau* — thresholds 0.25 through
0.30 all yield 41 shots, where frame difference slid monotonically from 68 shots
to 17 with no stable region. See `diagnostics/shotdetect-*.jpg`.

**Animation cadence, recovered from the spectrum.** A drawing held for k frames
makes the difference signal periodic at fps/k, so the cadence is a peak in the
Fourier transform — 11.99 Hz for twos, 7.99 for threes. Per shot, the separation
is stark: on-twos shots show a peak 20x the spectral median with an alternation
index of 0.78–0.98, on-ones shots sit at 0.9–5.9x and 0.01–0.19.

**63% of the runtime is on twos** — 24 of 41 shots, 1287 of 2036 frames.
Runtime-weighted rate **16.4 fps**. See
`diagnostics/cadence-fourier-figure.png`.

Two earlier attempts were wrong and the reasons are worth recording. A whole-clip
FFT finds nothing: cuts are impulses that smear energy across the spectrum, and
the low-frequency cut rhythm at 0.06–0.13 Hz dominates. And a **fixed epsilon on
the difference signal cannot detect held frames at all** — lossy encoding leaves a
residue whose size scales with scene complexity, so in shot 4 the residue is
0.011–0.020 against a threshold of 0.004 and the shot read as on-ones while its
diffs plainly alternate 90, 18, 78, 20, 78, 14. That method errs in both
directions, also calling tiny real motion "held" in quiet shots, and its aggregate
of **13.99 fps was too low**. The spectral estimator is relative, so the noise
floor cancels.

**Face detection measured honestly.** Haar cascades appeared to fire on 80% of
panels at full resolution — those were false positives on background texture. At
sensible scale it fires on **7 of 41**, and every hit is a real face. The misses
are all masked characters, which is most of the cast: there is no eye/nose/mouth
shading for a cascade to key on. See `diagnostics/haar-face-boxes-audit.jpg`.

So tail targeting is a hybrid — Haar when it fires, otherwise a figure detector
built on what actually separates foreground from background here: the painted
backgrounds are soft and desaturated, the characters hard-edged and saturated.
Roughly 22 of the 36 panels with a character in frame land on a head, against the
edge-energy centroid which pointed at a chai cup nearly every time.

**A refinement that didn't work.** Scoring figure blobs by interior edge density
and hue spread — reasoning that a cup is one flat hue and smooth inside while a
character has costume seams and several hues — came out roughly neutral. Panel 10
improved, panel 18 slid from a head onto a shirt. Kept for the sounder reasoning,
not claimed as a gain. Compare `tail-targets-v1.jpg` against
`tail-targets-v2-refined.jpg`.

**The clip arrived with broken colour.** Tagged `smpte2084`/`bt2020` — raw PQ
crushed into 8-bit with no tonemapping, which gave everything a yellow-green haze
and flattened the Ben-Day dot texture out of existence. `hable` at `npl=100`
recovers it. See `diagnostics/tonemap-hdr-vs-fixed.jpg`.

## What's still wrong

**Dialogue placement uses the wrong model.** Each cue goes to the shot it
overlaps most in time, which is why "HEY, GIRL. TONIGHT, I WAS THINKING--" sits
on the Inspector Singh panel. Film deliberately offsets sound from image — a line
often plays over a reaction shot of the listener — so temporal overlap is not the
right key. A comic puts the line where the *speaker* is.

**Nothing knows who anyone is.** The figure detector finds *a person*, not
Pavitr. Fixing that unlocks the dialogue problem, and it is cheap here because
every character has a violently distinctive palette: cluster figure regions by
colour signature across the film, hand-label the handful of clusters once.

**Crops optimise edge energy, which finds texture rather than subject.** That is
why the chai cup keeps winning. Composition rules — contain the subject, give it
headroom, leave lead room — should be the objective, with energy as tiebreaker.

**Duration is a poor proxy for importance.** In film, long often means quiet
dialogue and short often means impact, so a fast cut to a shocking image
currently gets a tiny panel when a comic would give it a full tier.

**There is no answer key.** Every improvement here was judged by eye, which is
the trap this kind of project falls into. Three cheap ground truths are available
and none are used yet: hand-label the cuts in these 90 seconds once and shot
detection becomes precision and recall; the SDH speaker labels are partial truth
for "is the speaker in frame"; balloon placement has an obvious metric in
fraction of balloon area covering a detected face, which should be zero.

**150 dpi is the ceiling.** The source clip is 1280px wide, so every panel is
currently a downscale — which is why it looks clean. Print wants 300 dpi and a
re-export from the 10-bit source.

## Running it

```
pip install numpy pillow "opencv-python-headless==4.10.0.84"
# needs ffmpeg with libzimg for the HDR tonemap
```

The video is not in this repo. Regenerating from scratch needs `work.mp4` — a
tonemapped SDR copy of the clip — beside the scripts:

```
ffmpeg -i clip.mp4 -an -vf "zscale=t=linear:npl=100,format=gbrpf32le,\
zscale=p=bt709,tonemap=tonemap=hable:desat=0,\
zscale=t=bt709:m=bt709:r=tv,format=yuv420p" -c:v libx264 -crf 16 work.mp4

python3 src/detect.py                      # shots + cadence -> shots-hist.json
python3 src/comic.py                       # pages
python3 src/export_panels.py gen-03        # panels, into a fresh directory
python3 src/render_v1.py                   # the earlier lettering, for comparison
```

## Credit

Frames are from *Spider-Man: Across the Spider-Verse* (2023), Sony Pictures
Animation. Held here as derived analysis output, not as a copy of the film. The
video itself is deliberately not committed.

Fonts are Comic Neue and Bangers, both SIL Open Font License, via Google Fonts.
