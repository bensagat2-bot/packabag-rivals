#!/usr/bin/env python3
# Apply the Pack a Bag compatibility patches to the original Rivals bundle.
# Input:  source/rivals.txt  (or rivals.txt in the repo root, or an existing dist/rivals.luau)
# Output: dist/rivals.luau
import os, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(ROOT, "..", "dist")
DST = os.path.join(DIST, "rivals.luau")
CANDIDATES = [
    os.path.join(ROOT, "..", "source", "rivals.txt"),
    os.path.join(ROOT, "..", "rivals.txt"),
    DST,
]

SRC = None
for candidate in CANDIDATES:
    if os.path.isfile(candidate):
        SRC = candidate
        break
if not SRC:
    sys.exit("missing input: drop the original bundle at source/rivals.txt")

s = open(SRC, encoding="utf-8-sig", errors="replace").read()
changed = []

def must_replace(text, needle, repl, label):
    if repl in text:
        return text
    i = text.find(needle)
    if i < 0:
        raise SystemExit("anchor missing: " + label)
    changed.append(label)
    return text[:i] + repl + text[i + len(needle):]

# 1. package bootstrap: serve the embedded bundle instead of the dead CDN
s = must_replace(
    s,
    "local function fetchSource()\n                local h = game.HttpGet(game, b.url)",
    "local function fetchSource()\n"
    "                local cached = getgenv and getgenv().__limerence_pkgs\n"
    "                if type(cached) == 'table' then\n"
    "                    return 'return getgenv().__limerence_pkgs'\n"
    "                end\n"
    "                local h = game.HttpGet(game, b.url)",
    "package bootstrap")

# 2. profile entry: mark Pack a Bag as supported so the version gate never prompts
s = must_replace(
    s,
    "rivals = {[17625359962] = 1032},",
    "rivals = {[17625359962] = 1032, [109401699316304] = 0},",
    "profile table")

# 3. teleport handoff: allow Pack a Bag's universe id through the GameId gate
s = must_replace(
    s,
    "local ar = 'if game.GameId ~= ' .. aq .. ' then",
    "local ar = 'if game.GameId ~= ' .. aq .. ' and game.GameId ~= 10781141279 then",
    "teleport gate")

# 4. teleport handoff: reload through the port loader, not the raw bundle
s = must_replace(
    s,
    'loadfile("rivals.luau")()',
    'loadfile("loader.luau")()',
    "teleport reload")


# 5. core asset downloads: limerence.biz/get is dead, do not hang the boot on it
s = must_replace(
    s,
    "            function c.download(d, e)\n"
    "                if isfile(e) then\n"
    "                    return true\n"
    "                end\n"
    "\n"
    "                local f = game.HttpGet(game, d)",
    "            function c.download(d, e)\n"
    "                if isfile(e) then\n"
    "                    return true\n"
    "                end\n"
    "                if string.find(d, 'limerence.biz', 1, true) then\n"
    "                    return nil\n"
    "                end\n"
    "\n"
    "                local f = game.HttpGet(game, d)",
    "asset download skip")

# 6. core asset loader: missing files are skipped instead of erroring on readfile
s = must_replace(
    s,
    "            function m.Load(o, p)\n"
    "                local q, r = d.load(p or readfile(o), o)",
    "            function m.Load(o, p)\n"
    "                if not p and not (isfile and isfile(o)) then\n"
    "                    return false\n"
    "                end\n"
    "                local q, r = d.load(p or readfile(o), o)",
    "asset load guard")

os.makedirs(DIST, exist_ok=True)
open(DST, "w", encoding="utf-8", newline="\n").write(s)
print("wrote", DST, len(s), "bytes; patches applied:", len(changed))
