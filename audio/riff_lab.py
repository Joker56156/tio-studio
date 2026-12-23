#!/usr/bin/env python3
"""Riff Lab: makes new 8-bar riffs as MIDI files, with preview audio, ready to upload to a music generator.

Every riff: 8 bars of 4/4, one monophonic line on channel 1, 16th grid,
PPQ 480, tempo and time signature at tick 0, gate 85%, no CC, bends or
program changes, range <= 18 semitones inside E3..B4 (MIDI 52..71),
A A B A form in 2-bar phrases.
"""
import json, math, random, struct, sys, wave
from pathlib import Path
import numpy as np
from PIL import Image

PPQ, STEP, STEPS, PHRASE = 480, 120, 128, 32
LO, HI, GATE = 52, 71, 0.85
OUT, STILL = Path("library"), None  # set in main()
E = 52  # E3
SCALES = {
    "phrygian": [0, 1, 3, 5, 7, 8, 10],
    "phrygian_dom": [0, 1, 4, 5, 7, 8, 10],
    "hungarian_min": [0, 2, 3, 6, 7, 8, 11],
    "locrian": [0, 1, 3, 5, 6, 8, 10],
    "octatonic_hw": [0, 1, 3, 4, 6, 7, 9, 10],
}

def deg(scale, d, root=E):
    s = SCALES[scale]; o, i = divmod(d, len(s))
    return root + 12 * o + s[i]

def euclid(k, n, rot=0):
    pat = [((i * k) // n) != (((i - 1) * k) // n) for i in range(n)]
    pat = pat[1:] + pat[:1]  # start on a hit
    return pat[-rot:] + pat[:-rot] if rot else pat

def aaba(a, b):
    """a, b: dict step->pitch over 32 steps. Returns 128-step dict."""
    out = {}
    for k, ph in enumerate([a, a, b, a]):
        for s, p in ph.items():
            out[k * PHRASE + s] = p
    return out

def hilbert_d2xy(n, d):
    x = y = 0; s = 1; t = d
    while s < n:
        rx = 1 & (t // 2); ry = 1 & (t ^ rx)
        if ry == 0:
            if rx == 1: x, y = s - 1 - x, s - 1 - y
            x, y = y, x
        x += s * rx; y += s * ry; t //= 4; s *= 2
    return x, y

# ---------------- recipes (all driven by rng, so each seed is a new riff) ----------------
DARK = ["phrygian", "phrygian_dom", "hungarian_min", "locrian", "octatonic_hw"]
ROOTS = {"E": 52, "F": 53, "F#": 54, "G": 55, "D#": 51, "D": 50, "C#": 49}

def pick_key(rng, scales=DARK):
    k = rng.choice(list(ROOTS)); return k, ROOTS[k], rng.choice(scales)

def r_euclid_cowbell(rng):
    key, root, sc = pick_key(rng)
    k = rng.choice([5, 7, 9, 11]); rot = rng.randrange(16)
    clen = rng.choice([3, 4, 5, 6])
    color = [0] + [rng.randrange(0, 6) for _ in range(clen - 1)]
    shift = rng.choice([1, 2, 3, 4])
    def phrase(r, sh):
        hits = [b * 16 + i for b in range(2) for i, h in enumerate(euclid(k, 16, r)) if h]
        return {s: deg(sc, color[i % clen] + sh, root) for i, s in enumerate(hits)}
    bpm = rng.choice([132, 136, 140, 145, 150])
    return aaba(phrase(rot, 0), phrase((rot + 3) % 16, shift)), bpm, f"E({k},16) vs {clen}-note color", key, sc

FR = "ABCDEFG"
def cipher(word):  # French cipher: A-G, then H=A, I=B ... wraps every 7 letters
    return [FR[(ord(c) - 65) % 7] for c in word.upper() if c.isalpha()]
NAT = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
WORDS = ["CASTLE", "MARBLE", "WINTER", "HARBOR", "LANTERN", "ORBIT", "VELVET"]

def r_sigil(rng):
    word = rng.choice(WORDS); letters = cipher(word)
    ps = [48 + NAT[l] for l in letters]
    ps = [p + 12 if p < 52 else p for p in ps]
    k = min(16, max(len(ps), 5)); hits = [i for i, h in enumerate(euclid(k, 16, rng.randrange(16))) if h]
    a = {}
    for b in range(2):
        for i, s in enumerate(hits):
            a[b * 16 + s] = ps[(i + b * 2) % len(ps)]
    t = rng.choice([6, 5, 7, -6])
    if rng.random() < 0.5:
        b_ = {s: p + t for s, p in a.items()}
    else:  # retrograde: same rhythm, pitches backwards
        ks = sorted(a); b_ = dict(zip(ks, [a[x] for x in reversed(ks)]))
    return aaba(a, b_), rng.choice([120, 128, 135, 140]), f"cipher of '{word}' = {'-'.join(letters)}", letters[0], "cipher"

def r_octa_palindrome(rng):
    key, root, _ = pick_key(rng); sc = "octatonic_hw"
    g = rng.choice([3, 5, 7])                       # fake 3/16, 5/16 or 7/16 groups over 4/4
    half = [rng.randrange(0, 6) for _ in range(g // 2 + 1)]
    cell = half + half[-2::-1]                      # palindrome
    inv = [cell[0] * 2 - x + 7 for x in cell]
    def phrase(c, base):
        out = {}
        for n in range(0, 32, g):
            out[n] = deg(sc, c[(n // g) % len(c)] + base, root)
            if n + 2 < 32 and g > 3: out[n + 2] = deg(sc, c[(n // g + 2) % len(c)] + base, root)
        return out
    return aaba(phrase(cell, 0), phrase(inv, rng.choice([1, 2]))), rng.choice([135, 140, 150]), f"octatonic palindrome, {g}-step groups", key, sc

def r_rule110(rng):
    key, root, sc = pick_key(rng)
    rule = rng.choice([110, 30, 90, 54, 150]); w = 16
    row = [rng.randint(0, 1) for _ in range(w)]; rows = []
    for _ in range(80):
        rows.append(row)
        row = [(rule >> (row[(i - 1) % w] << 2 | row[i] << 1 | row[(i + 1) % w])) & 1 for i in range(w)]
    good = [r for r in rows[6:] if 5 <= sum(r) <= 9] or [[1, 0, 0, 1] * 4] * 6
    i1, i2 = rng.sample(range(len(good)), 2) if len(good) > 1 else (0, 0)
    def phrase(r1, r2, sh):
        out = {}
        for b, r in enumerate([r1, r2]):
            for i, on in enumerate(r):
                if on:
                    nb = r[(i - 1) % w] * 2 + r[(i + 1) % w]
                    out[b * 16 + i] = deg(sc, [0, 1, 3, 4][nb] + sh * b, root)
        return out
    a = phrase(good[i1], good[(i1 + 1) % len(good)], 2)
    b = phrase(good[i2], good[(i2 + 1) % len(good)], 3)
    return aaba(a, b), rng.choice([140, 145, 150, 160]), f"Rule {rule} rows as gates", key, sc

def r_hilbert_still(rng):
    if not STILL:
        return None
    key, root, sc = pick_key(rng)
    im = Image.open(STILL).convert("L")
    if rng.random() < 0.5: im = im.transpose(Image.FLIP_LEFT_RIGHT)
    im = im.rotate(rng.choice([0, 90, 180, 270]))
    g = np.asarray(im.resize((16, 16), Image.LANCZOS), float)
    path = [g[hilbert_d2xy(16, d)[1], hilbert_d2xy(16, d)[0]] for d in range(256)]
    v = np.array(path).reshape(64, 4).mean(1); thr = rng.uniform(0.08, 0.2)
    def phrase(seg):
        seg = (seg - seg.min()) / (np.ptp(seg) + 1e-9); out = {}
        for i in range(32):
            if (abs(seg[i] - seg[i - 1]) if i else 1) > thr or i % 8 == 0:
                out[i] = deg(sc, int(round(seg[i] * 7)), root)
        return out
    return aaba(phrase(v[:32]), phrase(v[32:])), rng.choice([110, 120, 128]), f"Hilbert scan of {Path(STILL).name}", key, sc

def r_turing(rng):
    key, root, sc = pick_key(rng)
    reg = [rng.randint(0, 1) for _ in range(rng.choice([8, 12, 16]))]
    flips = set(rng.sample(range(32), rng.choice([1, 2, 3])))
    taps = rng.sample(range(len(reg)), 3)
    def run(fl):
        r = reg[:]; out = {}
        for i in range(32):
            bit = r.pop()
            if i in fl: bit ^= 1
            r.insert(0, bit)
            if bit or i % 8 == 0:
                out[i] = deg(sc, r[taps[0]] * 4 + r[taps[1]] * 2 + r[taps[2]], root)
        return out
    return aaba(run(set()), run(flips)), rng.choice([124, 132, 140]), f"{len(reg)}-bit locked register, {len(flips)} flip(s) in B", key, sc

def r_genetic(rng):
    key, root, sc = pick_key(rng)
    pool = [deg(sc, d, root) for d in range(0, 8)]
    def fit(cc):
        notes = [p for p in cc if p is not None]
        if not 12 <= len(notes) <= 18: return -99
        st = [abs(b - a) for a, b in zip(notes, notes[1:])]
        sc_ = sum(1 for x in st if x <= 2) + 2.5 * sum(1 for x in st if x == 6) - 3 * sum(1 for x in st if x > 7)
        sc_ += 3 if notes[0] == root else 0
        sc_ += 0.4 * sum(1 for i in range(16) if cc[i] is not None and cc[i + 16] is not None)
        return sc_
    rand = lambda: [rng.choice(pool) if rng.random() < 0.5 else None for _ in range(32)]
    pop = [rand() for _ in range(80)]
    for _ in range(300):
        pop.sort(key=fit, reverse=True); pop = pop[:20]
        while len(pop) < 80:
            x, y = rng.sample(pop[:20], 2); cut = rng.randrange(32); ch = x[:cut] + y[cut:]
            ch[rng.randrange(32)] = rng.choice(pool) if rng.random() < 0.6 else None
            pop.append(ch)
    best = max(pop, key=fit)
    a = {i: p for i, p in enumerate(best) if p is not None}
    b = {i: p + rng.choice([5, 7, 6]) for i, p in a.items()}
    return aaba(a, b), rng.choice([132, 140, 145]), "300-generation genetic pick", key, sc

RECIPES = [("01_EuclidCowbell", r_euclid_cowbell), ("02_Sigil", r_sigil),
           ("03_OctaPalindrome", r_octa_palindrome), ("04_CellularHarvest", r_rule110),
           ("05_HilbertStill", r_hilbert_still), ("06_TuringRegister", r_turing),
           ("07_GeneticPick", r_genetic)]

# ---------------- fit to range ----------------
def fit_range(notes):
    lo, hi = min(notes.values()), max(notes.values())
    while hi - lo > 18:  # fold the outliers an octave inward
        mid = (lo + hi) / 2
        notes = {s: (p - 12 if p > mid + 9 else p + 12 if p < mid - 9 else p) for s, p in notes.items()}
        lo, hi = min(notes.values()), max(notes.values())
    shift = 0
    while lo + shift < LO: shift += 12
    while hi + shift > HI: shift -= 12
    return {s: p + shift for s, p in sorted(notes.items())}

# ---------------- MIDI writer ----------------
def vlq(n):
    b = [n & 0x7F]; n >>= 7
    while n: b.insert(0, (n & 0x7F) | 0x80); n >>= 7
    return bytes(b)

def write_mid(path, notes, bpm, name):
    Path(path).write_bytes(midi_bytes(notes, bpm, name))

def midi_bytes(notes, bpm, name):
    ev = [(0, b"\xff\x03" + vlq(len(name)) + name.encode()),
          (0, b"\xff\x51\x03" + struct.pack(">I", round(60e6 / bpm))[1:]),
          (0, b"\xff\x58\x04\x04\x02\x18\x08")]
    steps = sorted(notes)
    for i, s in enumerate(steps):
        nxt = steps[i + 1] if i + 1 < len(steps) else STEPS
        length = min(nxt - s, 8) * STEP
        on, off = s * STEP, s * STEP + int(length * GATE)
        ev.append((on, bytes([0x90, notes[s], 100])))
        ev.append((off, bytes([0x80, notes[s], 0])))
    ev.sort(key=lambda e: (e[0], e[1][0] == 0x90))
    ev.append((STEPS * STEP, b"\xff\x2f\x00"))
    trk, t = b"", 0
    for tick, data in ev:
        trk += vlq(tick - t) + data; t = tick
    return b"MThd" + struct.pack(">IHHH", 6, 0, 1, PPQ) + b"MTrk" + struct.pack(">I", len(trk)) + trk

# ---------------- validator (reads the file back) ----------------
def validate(src):
    d = src if isinstance(src, bytes) else Path(src).read_bytes(); errs = []
    fmt, ntrk, ppq = struct.unpack(">HHH", d[8:14])
    if ntrk != 1: errs.append("tracks!=1")
    if ppq != PPQ: errs.append("ppq")
    i, t, end, run = 22, 0, len(d), 0
    on, notes, tempo0, ts0, last = {}, [], False, False, 0
    while i < end:
        n = 0
        while True:
            c = d[i]; i += 1; n = (n << 7) | (c & 0x7F)
            if not c & 0x80: break
        t += n; st = d[i]
        if st == 0xFF:
            typ = d[i + 1]; ln = d[i + 2]
            if typ == 0x51 and t == 0: tempo0 = True
            if typ == 0x58 and t == 0 and d[i + 3] == 4 and d[i + 4] == 2: ts0 = True
            if typ == 0x2F: last = t
            i += 3 + ln; continue
        hi, ch = st & 0xF0, st & 0x0F
        if ch != 0: errs.append("channel")
        if hi not in (0x80, 0x90): errs.append(f"event {hex(hi)}")
        p, v = d[i + 1], d[i + 2]; i += 3
        if hi == 0x90 and v:
            if on: errs.append(f"overlap@{t}")
            if t % STEP: errs.append(f"offgrid@{t}")
            on[p] = t
        else:
            s = on.pop(p); notes.append((s, t, p))
    if not tempo0: errs.append("no tempo@0")
    if not ts0: errs.append("no 4/4@0")
    if last != STEPS * STEP: errs.append(f"length {last / (4 * PPQ)} bars")
    ps = [n[2] for n in notes]
    if max(ps) - min(ps) > 18: errs.append(f"range {max(ps) - min(ps)}")
    if min(ps) < LO or max(ps) > HI: errs.append("outside E3-B4")
    gates = [(e - s) / STEP for s, e, _ in notes]
    return {"ok": not errs, "errors": sorted(set(errs)), "notes": len(notes),
            "range": f"{min(ps)}-{max(ps)} ({max(ps) - min(ps)} st)",
            "per_bar": round(len(notes) / 8, 1)}

# ---------------- similarity screen ----------------
FAMOUS = {  # rough interval contours from memory; a coarse screen only
    "Jaws": [1, -1, 1, -1, 1, -1, 1],
    "Halloween": [5, 0, -5, 5, 0, -5, 5, -4],
    "Fur Elise": [-1, 1, -1, 1, -5, 3, -2, -3],
    "Dies Irae": [-1, 1, -3, 2, -4, 2, 0],
    "Hall of the Mountain King": [2, 1, 2, 2, -4, 4, -1],
    "Toccata in D minor": [-2, 2, -2, -2, -1, -2, -2, 1],
    "Twinkle": [0, 7, 0, 2, 0, -2],
}
def intervals(notes):
    ps = [notes[s] for s in sorted(notes)]
    return [b - a for a, b in zip(ps, ps[1:])]
def longest_common(a, b):
    best = 0
    for i in range(len(a)):
        for j in range(len(b)):
            k = 0
            while i + k < len(a) and j + k < len(b) and a[i + k] == b[j + k]: k += 1
            best = max(best, k)
    return best

# ---------------- preview synth ----------------
SR = 44100
def synth(notes, bpm, loops=2):
    spb = 60 / bpm / 4; n = int(STEPS * spb * SR * loops) + SR
    out = np.zeros(n); steps = sorted(notes)
    for L in range(loops):
        for i, s in enumerate(steps):
            nxt = steps[i + 1] if i + 1 < len(steps) else STEPS
            dur = min(nxt - s, 8) * spb * GATE
            f = 440 * 2 ** ((notes[s] - 69) / 12)
            t = np.arange(int(dur * SR)) / SR
            w = sum(2 * ((t * f * dt) % 1) - 1 for dt in (1, 1.006, 0.994)) / 3
            w = 0.6 * w + 0.4 * np.sign(np.sin(2 * np.pi * f * t))
            env = np.minimum(1, t / 0.004) * np.exp(-t * 3.5)
            st = int((L * STEPS + s) * spb * SR)
            out[st:st + len(t)] += w * env * 0.35
    a = 0.12  # one-pole lowpass for a darker tone
    try:
        from scipy.signal import lfilter
        y = lfilter([a], [1, a - 1], out)
    except ImportError:  # no scipy: slower pure-Python filter
        y = np.empty_like(out); acc = 0.0
        for j, x in enumerate(out.tolist()):
            acc += a * (x - acc); y[j] = acc
    y *= 2.2
    for b in range(STEPS * loops // 4):                       # quiet kick + hat bed
        st = int(b * 4 * spb * SR)
        if b % 2 == 0:
            t = np.arange(int(0.25 * SR)) / SR
            k = np.sin(2 * np.pi * (45 + 90 * np.exp(-t * 30)) * t) * np.exp(-t * 9) * 0.3
            y[st:st + len(k)] += k[:len(y) - st]
        hs = st + int(2 * spb * SR); hl = int(0.03 * SR)
        y[hs:hs + hl] += np.random.default_rng(b).normal(0, 0.04, hl)[:len(y) - hs] * np.exp(-np.arange(hl) / 300)
    return np.clip(y / max(1e-9, np.abs(y).max()) * 0.89, -1, 1)

def write_wav(path, y):
    with wave.open(str(path), "w") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((y * 32767).astype("<i2").tobytes())

# ---------------- main ----------------
def make_set(seed, out):
    out.mkdir(parents=True, exist_ok=True); report = []; made = {}
    for name, fn in RECIPES:
        for attempt in range(12):                    # retry until it passes every check
            rng = random.Random(f"{seed}-{name}-{attempt}")
            r = fn(rng)
            if r is None: break
            notes, bpm, desc, key, sc = r
            notes = fit_range(notes)
            if len(notes) < 16: continue
            iv = intervals(notes)
            sim = {k: longest_common(iv, f) for k, f in FAMOUS.items()}
            if max(sim.values()) >= 6: continue
            mid = out / f"Riff_{seed}_{name}_{bpm}bpm.mid"
            data = midi_bytes(notes, bpm, f"Riff {seed} {name}")
            v = validate(data)
            if v["ok"]:
                mid.write_bytes(data); break  # only files that pass are saved
        else:
            print("gave up on", name); continue
        if r is None: print("skip", name, "(no still)"); continue
        if PREVIEW: write_wav(out / f"Riff_{seed}_{name}_{bpm}bpm_preview.wav", synth(notes, bpm))
        worst = max(sim, key=sim.get); made[name] = notes
        report.append({"seed": seed, "riff": name, "file": mid.name, "bpm": bpm, "key": key, "scale": sc,
                       "idea": desc, "attempt": attempt, **v,
                       "closest_famous": f"{worst} ({sim[worst]})"})
    (out / "riff_report.json").write_text(json.dumps(report, indent=1))
    idx = OUT / "index.csv"; new = not idx.exists()
    with open(idx, "a", encoding="utf-8") as f:
        if new: f.write("seed,riff,bpm,key,scale,notes,range,idea,file\n")
        for r in report:
            f.write(f"{seed},{r['riff']},{r['bpm']},{r['key']},{r['scale']},{r['notes']},{r['range']},\"{r['idea']}\",{out.name}/{r['file']}\n")
    if PREVIEW:
        parts = []
        for r in report:
            w = wave.open(str(out / r["file"].replace(".mid", "_preview.wav")))
            parts += [np.frombuffer(w.readframes(w.getnframes()), "<i2"), np.zeros(int(SR * 1.2), "<i2")]
        with wave.open(str(out / f"Riff_{seed}_AuditionReel.wav"), "w") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(np.concatenate(parts).tobytes())
    for r in report:
        print(f"  {r['riff']:20} {r['bpm']:>3}bpm {r['key']:>2} {r['scale']:14} notes={r['notes']:>3} {r['idea']}")
    return report

def main():
    import argparse
    global OUT, STILL, PREVIEW
    ap = argparse.ArgumentParser(description="Riff Lab: riff MIDIs")
    ap.add_argument("--sets", type=int, default=1, help="how many new sets to make")
    ap.add_argument("--seed", type=int, help="remake one exact set by its seed number")
    ap.add_argument("--still", help="picture for the Hilbert riff")
    ap.add_argument("--still-dir", help="folder of pictures; each set picks one by its seed")
    ap.add_argument("--library", default="library", help="where sets are saved")
    ap.add_argument("--no-preview", action="store_true", help="MIDI only, faster")
    a = ap.parse_args()
    OUT, STILL, PREVIEW = Path(a.library), a.still, not a.no_preview
    OUT.mkdir(parents=True, exist_ok=True)
    seeds = [a.seed] if a.seed is not None else [random.SystemRandom().randrange(1000, 99999) for _ in range(a.sets)]
    for sd in seeds:
        if a.still_dir:
            pics = sorted(p for p in Path(a.still_dir).iterdir() if p.suffix.lower() in (".jpg", ".jpeg", ".png"))
            if pics: STILL = str(random.Random(sd).choice(pics))
        print(f"Set {sd}:")
        make_set(sd, OUT / f"Set_{sd}")
    print("Done. Sets saved in", OUT.resolve())

if __name__ == "__main__":
    main()
