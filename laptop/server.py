"""Studio tool server: a small local MCP server that the Claude desktop app starts.

Each routine job becomes one tool call, so Claude doesn't have to work it out again every time.
It only touches the shared folder. It never posts, never deletes and never types a password.
"""
import contextlib, functools, json, os, sys, time
import _path  # noqa: F401
import library as L

try:
    from mcp.server.mcpserver import MCPServer as Server      # mcp 2.x
except ImportError:
    from mcp.server.fastmcp import FastMCP as Server          # mcp 1.x

mcp = Server("studio", instructions=(
    "To load prompts: list_batch, then copy_prompt for each code, click the generator's text box and press ctrl+v. "
    "Before downloading: expect_downloads in the order the files will arrive. After: check_renders and contact_sheet. "
    "Anything public waits for the owner's yes."))


def tool(fn):
    """Send stray prints to stderr (stdout carries the protocol) and return errors as plain text."""
    @functools.wraps(fn)
    def run(*a, **k):
        try:
            with contextlib.redirect_stdout(sys.stderr):
                return fn(*a, **k)
        except Exception as e:
            return f"error: {e}"
    return mcp.tool()(run)


@tool
def health() -> str:
    """Is the shared folder there, is the sorter running, and how many downloads are waiting?"""
    beat = os.path.join(L.STATUS, "sorter_heartbeat.txt")
    age = time.time() - os.path.getmtime(beat) if os.path.exists(beat) else None
    return "\n".join([f"shared folder: {'ok' if os.path.isdir(L.SHARED) else 'MISSING'}",
                      "sorter: " + ("running" if age is not None and age < 60 else "NOT running (start laptop/start_laptop.bat)"),
                      f"downloads waiting: {len(L.read_json(L.EXPECT, []))}"])


@tool
def list_batch(batch: str) -> str:
    """List the prompt codes in prompts/<batch>.md with their lengths."""
    return "\n".join(f"{c} {len(t):,} characters" for c, t in L.batch(batch)) or "no labeled prompts in that file"


@tool
def copy_prompt(code: str, prefix: str = "") -> str:
    """Put one prompt on this computer's clipboard, ready for ctrl+v. prefix goes in front of it."""
    from clipboard import copy
    text = prefix + L.prompt(code)
    ok, note = copy(text)
    return f"copied {code}, {len(text):,} characters ({note})" if ok else "error: " + note


@tool
def expect_downloads(entries: list[dict[str, str]], replace: bool = False) -> str:
    """Tell the sorter what will arrive, in order. entries: [{"code": "250101-B1-P1", "generator": "GenA"}]"""
    q = [] if replace else L.read_json(L.EXPECT, [])
    for e in entries:
        if not L.CODE.fullmatch(e.get("code", "")) or not e.get("generator", "").isalnum():
            raise ValueError(f"bad entry {e}")
        q.append({"code": e["code"], "generator": e["generator"]})
    L.write_text(L.EXPECT, json.dumps(q, indent=1))
    return f"{len(q)} downloads waiting"


@tool
def check_renders(batch: str) -> str:
    """Read the lettering in every render of a batch and compare it with its prompt."""
    from render_check import check
    cache_file = os.path.join(L.STATUS, f"check_{batch}.json")
    L.inside(cache_file)
    cache, out, t = L.read_json(cache_file, {}), [], time.time()
    for code, _, gen, path in L.renders(batch):
        key = f"{os.path.basename(path)}:{os.path.getsize(path)}"
        if key not in cache:
            if time.time() - t > 30:
                out.append("more to do: call check_renders again")
                break
            cache[key] = check(path, L.prompt(code))
        verdict, notes = cache[key]
        out.append(f"{verdict} {code} {gen} {'; '.join(notes)}".strip())
    L.write_text(cache_file, json.dumps(cache, indent=1))
    return "\n".join(out) or "no renders for " + batch


@tool
def contact_sheet(batch: str) -> str:
    """One picture with every render of a batch: rows are prompts, columns are generators."""
    from PIL import Image, ImageDraw
    items = L.renders(batch)
    if not items:
        raise ValueError("no renders for " + batch)
    slots, gens = sorted({i[1] for i in items}), sorted({i[2] for i in items})
    w, h, bar = 400, 711, 30
    sheet = Image.new("RGB", (w * len(gens), (h + bar) * len(slots)), (14, 15, 20))
    d = ImageDraw.Draw(sheet)
    for code, s, g, p in items:
        x, y = gens.index(g) * w, slots.index(s) * (h + bar)
        with Image.open(p) as im:
            im = im.convert("RGB")
            im.thumbnail((w - 8, h - 8))
            sheet.paste(im, (x + (w - im.width) // 2, y + bar + (h - im.height) // 2))
        d.text((x + 8, y + 8), f"{code} {g}", fill=(235, 238, 245))
    out = L.inside(os.path.join(L.STATUS, f"contact_{batch}.jpg"))
    sheet.save(out, quality=85)
    return out


@tool
def log_note(text: str) -> str:
    """Add one dated line to the shared log."""
    with open(os.path.join(L.STATUS, "log.md"), "a", encoding="utf-8") as f:
        f.write(f"- {time.strftime('%Y-%m-%d %H:%M')} {' '.join(text.split())[:500]}\n")
    return "logged"


if __name__ == "__main__":
    mcp.run(transport="stdio")
