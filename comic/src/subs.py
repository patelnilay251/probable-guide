#!/usr/bin/env python3
"""Parse the SDH subtitle track into comic dialogue.

The SDH track carries markup that maps cleanly onto comic grammar:
  [Name] prefix   -> who is speaking, so a tail can point at them
  <i>italic</i>   -> off-screen or voice-over -> caption box, not a balloon
  [bracket only]  -> a sound or music cue -> burst, or dropped
"""
import re
from dataclasses import dataclass, field

SPEAKER_ALIASES = {'pav': 'PAVITR', 'miles': 'MILES', 'gwen': 'GWEN', 'spot': 'THE SPOT',
                   'hobie': 'HOBIE', 'jess': 'JESS', 'lyla': 'LYLA', 'peter': 'PETER',
                   'miguel': 'MIGUEL', 'margo': 'MARGO', 'malala': 'MALALA',
                   'web-slinger': 'WEB-SLINGER', 'man': None, 'woman': None,
                   'girl': None, 'boy': None, 'people': None, 'all': None,
                   'both': None, 'crowd': None, 'passengers': None,
                   'automated voice': 'COMPUTER', 'peters': 'PETERS',
                   'spider-beings': None, 'spider-soldiers': None}

# Cues that describe sound rather than speech.
AMBIENT = re.compile(r'(music|playing|screaming|scream|yell|grunt|chatter|beeping|whirring|'
                     r'rumbling|honks|neighs|sighs|groans|cheering|applauding|speaking in|'
                     r'in English|in normal voice|whispers|grumbling)', re.I)


@dataclass
class Line:
    start: float
    end: float
    speaker: str | None
    text: str
    kind: str            # 'speech' | 'caption' | 'sfx'
    raw: str = field(repr=False, default='')


def _ts(s):
    h, m, rest = s.split(':')
    sec, ms = rest.split(',')
    return int(h) * 3600 + int(m) * 60 + int(sec) + int(ms) / 1000


def parse(path):
    blocks = re.split(r'\n\s*\n', open(path, encoding='utf-8-sig').read())
    out = []
    for b in blocks:
        lines = [l for l in b.strip().split('\n') if l.strip()]
        if len(lines) < 2:
            continue
        m = re.match(r'([\d:,]+)\s*-->\s*([\d:,]+)', lines[1] if lines[0].isdigit() else lines[0])
        if not m:
            continue
        start, end = _ts(m.group(1)), _ts(m.group(2))
        body = lines[(2 if lines[0].isdigit() else 1):]
        # A cue can hold two speakers, each on its own dash-led line.
        parts, cur = [], []
        for l in body:
            # A dash can sit inside the italic tag: "<i>- Being Spider-Man...</i>"
            probe = re.sub(r'^<i>', '', l.lstrip())
            if probe.startswith('-') and cur:
                parts.append(cur); cur = [l.lstrip().replace('-', '', 1).strip()]
            elif probe.startswith('-'):
                cur = [l.lstrip().replace('-', '', 1).strip()]
            else:
                cur.append(l.strip())
        if cur:
            parts.append(cur)
        for p in parts:
            raw = ' '.join(p).strip()
            if not raw:
                continue
            out.append(_classify(start, end, raw))
    return [l for l in out if l]


def _classify(start, end, raw):
    txt = raw
    speaker = None

    m = re.match(r'^\[([^\]]+)\]\s*(.*)$', txt)
    if m:
        tag, rest = m.group(1), m.group(2).strip()
        key = tag.lower().strip()
        if not rest:
            # Nothing but a bracket: a sound cue.
            kind = 'sfx'
            if AMBIENT.search(tag):
                return Line(start, end, None, tag.upper(), 'sfx', raw)
            return Line(start, end, None, tag.upper(), 'sfx', raw)
        if key in SPEAKER_ALIASES:
            speaker = SPEAKER_ALIASES[key]
        elif len(key) <= 16 and not AMBIENT.search(key):
            speaker = tag.upper()
        txt = rest

    # Strip any remaining inline bracket cues, e.g. "[sighs] And what's that?"
    txt = re.sub(r'\[[^\]]*\]', '', txt).strip()
    if not txt:
        return None

    italic = '<i>' in txt
    txt = re.sub(r'</?i>', '', txt).strip()
    txt = re.sub(r'\{\\an\d\}', '', txt).strip()
    txt = re.sub(r'\s+', ' ', txt)
    if not txt or txt in {'-', '--'}:
        return None

    kind = 'caption' if italic else 'speech'
    return Line(start, end, speaker, txt, kind, raw)


if __name__ == '__main__':
    lines = [l for l in parse('sdh.srt') if l.start <= 90.5]
    print(f'{len(lines)} cues in the first 90s\n')
    from collections import Counter
    print('kinds  :', dict(Counter(l.kind for l in lines)))
    print('speakers:', dict(Counter(l.speaker for l in lines if l.speaker).most_common()))
    print()
    for l in lines[:22]:
        who = l.speaker or ('—' if l.kind != 'sfx' else '')
        print(f"  {l.start:6.2f} {l.kind:8} {who:>10}  {l.text[:58]}")
