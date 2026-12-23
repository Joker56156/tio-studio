"""Reads the lettering in a render and compares it with the words the prompt put in "quotes".

PASS    every quoted string was read and there is no other lettering
REVIEW  a quoted string is missing or misspelled, or there is extra lettering
This only takes notes. It never moves, edits or deletes a render. Needs: pip install rapidocr onnxruntime pillow
"""
import difflib, re
from PIL import Image

_engine = None
norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())


def read(path):
    global _engine
    if _engine is None:
        from rapidocr import RapidOCR
        _engine = RapidOCR(params={"Global.log_level": "critical"})
    import numpy as np
    with Image.open(path) as im:
        im = im.convert("RGB")
        im.thumbnail((2048, 2048))
        r = _engine(np.array(im))
    return [t for t, s in zip(r.txts or [], r.scores or []) if s >= .8]


def check(path, prompt):
    want = re.findall(r'["\u201c]([^"\u201c\u201d]{1,80})["\u201d]', prompt)
    got = read(path)
    left, notes = list(got), []
    joined = norm("".join(got))
    for w in want:
        n = norm(w)
        near = max(((difflib.SequenceMatcher(None, n, norm(g)).ratio(), g) for g in got), default=(0, ""))
        if n and n in joined:
            left = [g for g in left if norm(g) not in n and n not in norm(g)]
        elif near[0] > .65:
            notes.append(f'"{w}" reads as "{near[1]}"')
            left = [g for g in left if g != near[1]]
        else:
            notes.append(f'"{w}" not found')
    left = [g for g in left if len(norm(g)) > 2]
    if left:
        notes.append("extra lettering: " + ", ".join(left[:6]))
    return ("REVIEW", notes) if notes else ("PASS", [])
