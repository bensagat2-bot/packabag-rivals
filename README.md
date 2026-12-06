# Rivals -> Pack a Bag

Compatibility port of the Limerence Rivals bundle for **Pack a Bag** (Roblox place
109401699316304, universe 10781141279).

The original bundle fetches its UI framework from limerence.biz, which is offline
(HTTP 522). This repo vendors that framework as source, patches the game gates, and
ships the whole thing either as four loader files or as one paste-able script.

## Layout

```
dist/
  allinone.luau     one-file build, base64 + deflate, no executor workspace needed
  loader.luau       file-based entry point
  packages.luau     vendored UI/utility bundle used by loader.luau
  rivals.luau       patched Rivals build
tools/
  patch_rivals.py   applies the Pack a Bag patches to the original bundle
  bundle_all.py     builds dist/packages.luau (React, Charm, Signal, Sift, Janitor, Ripple)
  make_allinone.py  compresses dist/* into dist/allinone.luau
  inflate.luau      pure-Luau raw-deflate + base64 decoder used by the one-file build
source/
  rivals.txt        original bundle input for patch_rivals.py (not committed)
```

## Quick start

### One file

1. Join **Pack a Bag**.
2. Attach an executor.
3. Open dist/allinone.luau, copy everything, paste into the executor, execute.
4. Console prints the load banner; **Left Alt** opens the menu.

### Loader files

Copy dist/loader.luau, dist/packages.luau and dist/rivals.luau into the executor
workspace, then run:

```lua
loadstring(readfile("loader.luau"), "@loader")()
```

Teleport persistence uses queue_on_teleport -> loader.luau, so this route needs the
files to stay in the workspace.

## Patches applied

| # | Patch | Why |
|---|-------|-----|
| 1 | Package bootstrap short-circuits to getgenv().__limerence_pkgs | limerence.biz package CDN is dead |
| 2 | rivals profile gains [109401699316304] = 0 | Pack a Bag place never trips the version prompt |
| 3 | Teleport GameId gate allows universe 10781141279 | Queue payload survives Pack a Bag joins |
| 4 | Teleport reload targets loader.luau | Re-binds the vendored packages after a teleport |
| 5 | Asset downloader skips limerence.biz | Dead host no longer stalls boot on 76 core files |
| 6 | Asset loader tolerates missing files | Boot continues with fallback fonts and no icons |

## Vendored libraries

| Export | Source | Version |
|---|---|---|
| React, ReactRoblox | jsdotlua/react-lua | 17.2.1 |
| Charm | littensy/charm | 0.10.0 |
| ReactCharm | littensy/react-charm | 0.3.0 |
| Signal | Sleitnick/RbxUtil | current |
| Sift | cxmeel/sift | 0.0.11 |
| Janitor | howmanysmall/Janitor | current |
| Ripple | littensy/ripple | 0.10.2 |
| ReactRipple | littensy/react-ripple | 3.0.1 |

All MIT. See THIRD_PARTY_NOTICES.md.

## Rebuild

Requirements: Python 3.10+, network access (npm registry + GitHub).

1. Drop the original bundle at source/rivals.txt.
2. Run:

```powershell
powershell -File tools/build.ps1
```

or individually:

```powershell
python tools/patch_rivals.py     # source/rivals.txt -> dist/rivals.luau
python tools/bundle_all.py       # -> dist/packages.luau
python tools/make_allinone.py    # dist/* -> dist/allinone.luau
```

bundle_all.py downloads npm packages and GitHub sources into tools/_cache/ on first
run. patch_rivals.py is idempotent and falls back to an existing dist/rivals.luau if
the original source is not present.

## Requirements

Executor needs: loadstring, getgenv, gethui, filtergc, setthreadidentity,
readfile/writefile (file route only). Desktop executor class - mobile/free executors
without filtergc fail at module discovery.

## Verified

- luau-compile (Luau 0.749) clean on dist/rivals.luau, dist/packages.luau,
  dist/loader.luau and dist/allinone.luau.
- Package bundle loads in plain Luau; all nine exports instantiate.
- Signal fire, Sift array/dictionary calls, Janitor Add(fn, true)/Cleanup, Ripple
  spring setGoal/getGoal, ReactRipple hooks - smoke-tested.
- Deflate round-trip byte-exact: packages 1,802,320 B and rivals 3,482,951 B.

## Notes

- WeaponInventory is not a package; it is a PlayerDataController:Get("WeaponInventory")
  key read out of the game, left untouched.
- If the menu opens but targeting is dead and the console prints
  "failed to find modules: ...", that list names the client modules the mod renamed.
- The patched bundle still runs in Rivals itself; only the Pack a Bag profile entry
  was added.

## License

Port tooling and wrapper code: MIT. Vendored components: MIT, see
THIRD_PARTY_NOTICES.md.
