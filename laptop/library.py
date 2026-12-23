"""Shared helpers: folders, prompt files, render names and path checks.

A batch is a text file named <batch>.md with a label line and a fenced block for each prompt:
    250101-B1-P1 short title
    ```
    the prompt
    ```
Renders are named <code>_<Generator>.<ext>, for example 250101-B1-P1_GenA.png
"""
import json, os, re
import _path  # noqa: F401
import studio_config as cfg

CODE = re.compile(r"\b(\d{6}-B\d+-P\d+)\b")
RENDER = re.compile(r"^(\d{6}-B\d+-P(\d+))_([A-Za-z0-9]+)\.(jpe?g|png|webp)$", re.I)
SHARED = cfg.load()["shared"]
PROMPTS, RENDERS, STATUS = (os.path.join(SHARED, d) for d in ("prompts", "renders", "status"))
EXPECT = os.path.join(STATUS, "expect.json")
for _d in (PROMPTS, RENDERS, STATUS):
    os.makedirs(_d, exist_ok=True)


def inside(path):
    """Refuse any path outside the shared folder."""
    p, r = os.path.realpath(path), os.path.realpath(SHARED)
    if os.path.commonpath([os.path.normcase(p), os.path.normcase(r)]) != os.path.normcase(r):
        raise ValueError("that path is outside the shared folder")
    return p


def read_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def write_text(path, text):
    """Write to a temporary file first, so a crash never leaves half a file."""
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    os.replace(tmp, path)


def batch(name):
    """[(code, prompt)] from <shared>/prompts/<name>.md"""
    path = inside(os.path.join(PROMPTS, name + ".md"))
    if not os.path.isfile(path):
        raise ValueError(f"no file prompts/{name}.md")
    out, code, buf, on = [], None, [], False
    for line in open(path, encoding="utf-8").read().splitlines():
        if line.strip().startswith("```"):
            if on and code:
                out.append((code, "\n".join(buf).strip()))
                code = None
            buf, on = [], not on
        elif on:
            buf.append(line)
        elif CODE.search(line):
            code = CODE.search(line).group(1)
    return out


def prompt(code):
    if not CODE.fullmatch(code):
        raise ValueError("a code looks like 250101-B1-P1")
    for c, t in batch(code.rsplit("-P", 1)[0]):
        if c == code:
            return t
    raise ValueError("no prompt for " + code)


def renders(name):
    """[(code, slot, generator, path)] for a batch, one per code and generator."""
    folder, seen = inside(os.path.join(RENDERS, name)), {}
    for f in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        m = RENDER.match(f)
        if m:
            seen.setdefault((int(m.group(2)), m.group(3)), (m.group(1), os.path.join(folder, f)))
    return [(c, s, g, p) for (s, g), (c, p) in sorted(seen.items())]
