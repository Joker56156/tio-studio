"""Looks for personal details before you share this folder.   python tools/scrub.py [word ...]

Finds user folders, email addresses, share links, long ids and keys, plus any words you add
(your name, computer names, brand names). Prints file and line. Exit code 1 if anything is found.
"""
import os, re, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RULES = {"user folder": r"[A-Za-z]:[\\/]+Users[\\/]+(?!<|you\b)\w+|/(?:home|Users)/\w+", "email": r"[\w.+-]+@[\w-]+\.\w{2,}",
         "share link": r"(docs|drive)\.google\.com/\S+|claude\.ai/(chat|artifact|project)\S*",
         "id": r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b",
         "key": r"\b(sk-|ghp_|github_pat_|hf_|AIza)[A-Za-z0-9_-]{16,}"}
for w in sys.argv[1:]:
    RULES["your word"] = RULES.get("your word", "") + ("|" if "your word" in RULES else "") + re.escape(w)
files = subprocess.run(["git", "-C", ROOT, "ls-files", "-co", "--exclude-standard"], capture_output=True, text=True).stdout.split("\n")
n = 0
for f in filter(None, files):
    if f == "tools/scrub.py":
        continue
    try:
        lines = open(os.path.join(ROOT, f), encoding="utf-8").read().split("\n")
    except (OSError, UnicodeDecodeError):
        print("not text, look at it yourself:", f)
        continue
    for i, line in enumerate(lines, 1):
        for name, r in RULES.items():
            m = re.search(r, line, re.I)
            if m:
                n += 1
                print(f"{f}:{i} {name}: {m.group(0)}")
print("nothing found" if not n else f"{n} to look at")
sys.exit(1 if n else 0)
