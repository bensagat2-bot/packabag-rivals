#!/usr/bin/env python3
# Build the full UI/utility bundle: React stack, Charm, Signal, Sift, Janitor, Ripple, ReactRipple.
import base64, json, os, re, sys, tarfile, urllib.parse, urllib.request, posixpath

ROOT = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(ROOT, "_cache")
STORE = os.path.join(CACHE, "npm")
EXTRA = os.path.join(CACHE, "extra")
OUT = os.path.join(ROOT, "..", "dist", "packages.luau")
CHARM_ROOT = os.path.join(CACHE, "charm")
CHARM_SRC = os.path.join(CHARM_ROOT, "packages", "charm", "src")

def ensure_extras():
    os.makedirs(EXTRA, exist_ok=True)
    def get(url, path):
        if not os.path.isfile(path):
            print("fetch", url)
            urllib.request.urlretrieve(url, path)
    def untar(tgz, dest):
        if os.path.isdir(dest) and os.listdir(dest):
            return
        os.makedirs(dest, exist_ok=True)
        with tarfile.open(tgz, "r:gz") as t:
            for m in t.getmembers():
                parts = m.name.split("/")[1:]
                if not parts or parts[-1] == "":
                    continue
                m.name = os.path.join(*parts)
                if m.isdir():
                    os.makedirs(os.path.join(dest, m.name), exist_ok=True)
                elif m.isfile():
                    os.makedirs(os.path.dirname(os.path.join(dest, m.name)), exist_ok=True)
                    open(os.path.join(dest, m.name), "wb").write(t.extractfile(m).read())
    get("https://raw.githubusercontent.com/Sleitnick/RbxUtil/main/modules/signal/init.luau", os.path.join(EXTRA, "signal.luau"))
    for name, url in (
        ("sift", "https://codeload.github.com/cxmeel/sift/tar.gz/refs/heads/main"),
        ("janitor", "https://codeload.github.com/howmanysmall/Janitor/tar.gz/refs/heads/main"),
        ("ripple", "https://codeload.github.com/littensy/ripple/tar.gz/refs/heads/main"),
    ):
        tgz = os.path.join(EXTRA, name + ".tar.gz")
        get(url, tgz)
        untar(tgz, os.path.join(EXTRA, name))
    charm_tgz = os.path.join(CACHE, "charm.tar.gz")
    get("https://codeload.github.com/littensy/charm/tar.gz/refs/tags/charm-v0.10.0", charm_tgz)
    untar(charm_tgz, CHARM_ROOT)
REG = "https://registry.npmjs.org/"

def fetch_json(url):
    with urllib.request.urlopen(url, timeout=60) as r:
        return json.loads(r.read().decode())

def pkg_meta(name):
    return fetch_json(REG + urllib.parse.quote(name, safe=""))

def safe(name):
    return name.replace("@", "").replace("/", "_")

def install(name, version):
    dest = os.path.join(STORE, safe(name) + "@" + version)
    if os.path.isdir(dest) and os.listdir(dest):
        return dest
    meta = pkg_meta(name)
    url = meta["versions"][version]["dist"]["tarball"]
    os.makedirs(dest, exist_ok=True)
    tgz = os.path.join(STORE, safe(name) + "@" + version + ".tgz")
    if not os.path.isfile(tgz):
        print("download", name, version)
        urllib.request.urlretrieve(url, tgz)
    with tarfile.open(tgz, "r:gz") as t:
        for m in t.getmembers():
            parts = m.name.split("/")[1:]
            if not parts or parts[-1] == "":
                continue
            m.name = os.path.join(*parts)
            if m.isdir():
                os.makedirs(os.path.join(dest, m.name), exist_ok=True)
            elif m.isfile():
                os.makedirs(os.path.dirname(os.path.join(dest, m.name)), exist_ok=True)
                open(os.path.join(dest, m.name), "wb").write(t.extractfile(m).read())
    return dest

def resolve_version(name, want):
    meta = pkg_meta(name)
    want = want.lstrip("^~")
    if want in meta["versions"]:
        return want
    return meta["dist-tags"]["latest"]

ensure_extras()

installed = {}
queue = [("@jsdotlua/react", None), ("@jsdotlua/react-roblox", None)]
while queue:
    name, want = queue.pop()
    if name in installed:
        continue
    v = resolve_version(name, want) if want else pkg_meta(name)["dist-tags"]["latest"]
    d = install(name, v)
    installed[name] = (v, d)
    deps = pkg_meta(name)["versions"][v].get("dependencies", {}) or {}
    for dep, dw in deps.items():
        if dep not in installed:
            queue.append((dep, dw))

print("npm:", ", ".join(sorted(installed)))

mods = {}
pkg_index = {}
pkg_main = {}

for name, (ver, d) in installed.items():
    plain, roblox = {}, {}
    for base, _, files in os.walk(d):
        for fn in files:
            if not (fn.endswith(".luau") or fn.endswith(".lua")):
                continue
            full = os.path.join(base, fn)
            rel = os.path.relpath(full, d).replace("\\", "/")
            for suf, table_ in ((".roblox.luau", roblox), (".roblox.lua", roblox), (".luau", plain), (".lua", plain)):
                if rel.endswith(suf):
                    table_[rel[:-len(suf)]] = rel
                    break
    pkg_index[name] = (plain, roblox)
    try:
        pj = json.load(open(os.path.join(d, "package.json"), encoding="utf-8"))
        pkg_main[name] = pj.get("main") or pj.get("module") or ""
    except Exception:
        pkg_main[name] = ""
    for table_ in (plain, roblox):
        for key, rel in table_.items():
            mods[name + "@" + ver + ":" + rel] = (os.path.join(d, rel.replace("/", os.sep)), name, rel, "npm")

def strip_ext(key):
    for suf in (".roblox.luau", ".roblox.lua", ".luau", ".lua"):
        if key.endswith(suf):
            return key[:-len(suf)]
    return key

def find_in_pkg(pkg, key):
    key = strip_ext(key)
    plain, roblox = pkg_index[pkg]
    if key in roblox:
        return pkg, roblox[key]
    if key in plain:
        return pkg, plain[key]
    k2 = key.rstrip("/") + "/init"
    if k2 in roblox:
        return pkg, roblox[k2]
    if k2 in plain:
        return pkg, plain[k2]
    return None

def resolve(pkg, rel, spec):
    spec = spec.strip()
    if spec.startswith("@pkg/"):
        spec = spec[len("@pkg/"):]
        if spec.startswith("@"):
            parts = spec.split("/")
            dep = parts[0] + "/" + parts[1]
            sub = "/".join(parts[2:])
        else:
            dep = spec
            sub = ""
        if dep in pkg_index:
            key = sub if sub else (pkg_main.get(dep, "") or "init")
            for attempt in (key, "src/" + key, "src/" + key + "/init"):
                r = find_in_pkg(dep, attempt)
                if r:
                    return dep + "@" + installed[dep][0] + ":" + r[1]
        return None
    if spec.startswith("."):
        joined = posixpath.normpath(posixpath.join(posixpath.dirname(rel), spec))
        r = find_in_pkg(pkg, joined)
        if r:
            return pkg + "@" + installed[pkg][0] + ":" + r[1]
        return None
    if spec in pkg_index:
        key = pkg_main.get(spec, "") or "init"
        r = find_in_pkg(spec, key)
        if r:
            return spec + "@" + installed[spec][0] + ":" + r[1]
    return None

require_re = re.compile(r"""require\s*\(\s*(['"])([A-Za-z0-9_@./-]+)\1\s*\)""")
transformed = {}
unresolved = []

for mid, (path, pkg, rel, kind) in mods.items():
    src = open(path, "r", encoding="utf-8-sig", errors="replace").read()

    def scene_repl(m):
        name = m.group(1)
        r = find_in_pkg(pkg, posixpath.normpath(posixpath.join(posixpath.dirname(rel), name)))
        if not r:
            unresolved.append((mid, "script:" + name))
            return m.group(0)
        return 'require("' + pkg + "@" + installed[pkg][0] + ":" + r[1] + '")'

    src = re.sub(r"""require\s*\(\s*script\.Parent\["([^"]+)"\]\s*\)""", scene_repl, src)
    src = re.sub(r"""require\s*\(\s*script\.Parent\.([A-Za-z_][A-Za-z0-9_]*)\s*\)""", scene_repl, src)
    src = re.sub(r"^local Packages = script\.Parent\.Parent\r?\n", "", src, flags=re.M)

    def repl(m):
        target = resolve(pkg, rel, m.group(2))
        if not target:
            unresolved.append((mid, m.group(2)))
            return m.group(0)
        return 'require("' + target + '")'

    src = require_re.sub(repl, src)
    transformed[mid] = src

# ---------------- extra packages (instance-style) ----------------
def read(path):
    return open(path, "r", encoding="utf-8-sig", errors="replace").read()

class Extra:
    def __init__(self, name, root, exclude=()):
        self.name = name
        self.root = root
        self.files = {}
        for base, _, files in os.walk(root):
            for fn in files:
                if not (fn.endswith(".lua") or fn.endswith(".luau")):
                    continue
                rel = os.path.relpath(os.path.join(base, fn), root).replace("\\", "/")
                if any(x in rel for x in exclude):
                    continue
                self.files[rel] = rel
        self.by_module = {}
        for rel in self.files:
            key = strip_ext(rel)
            self.by_module[key] = rel
        self.transformed = {}
        self.ids = {rel: name + ":" + strip_ext(rel) for rel in self.files}

    def file_for(self, key):
        key = key.strip("/")
        if key in self.by_module:
            return self.by_module[key]
        alt = key + "/init"
        if alt in self.by_module:
            return self.by_module[alt]
        return None

    def resolve_fields(self, current_rel, fields):
        # leaf modules have no children; init modules own their directory children
        cur = current_rel
        is_init = posixpath.basename(cur).startswith("init.")
        for field in fields:
            if field == "Parent":
                start_dir = posixpath.dirname(cur) if is_init else posixpath.dirname(cur)
                parent_dir = posixpath.dirname(start_dir) if is_init else start_dir
                if parent_dir == "" and is_init and posixpath.dirname(start_dir) == "":
                    parent_dir = ""
                parent_init = None
                for cand in ((parent_dir + "/init.luau") if parent_dir else "init.luau", (parent_dir + "/init.lua") if parent_dir else "init.lua"):
                    if cand in self.files:
                        parent_init = cand
                        break
                if not parent_init:
                    return None
                cur = parent_init
                is_init = True
            else:
                if not is_init:
                    return None
                base = posixpath.dirname(cur)
                child = posixpath.join(base, field) if base else field
                f = self.file_for(child)
                if not f:
                    return None
                cur = f
                is_init = posixpath.basename(cur).startswith("init.")
        return cur

    def navigate(self, start_rel, fields):
        # start at a module node (file), then walk fields
        cur = start_rel
        is_init = posixpath.basename(cur).startswith("init.")
        for field in fields:
            if field == "Parent":
                start_dir = posixpath.dirname(cur)
                parent_dir = posixpath.dirname(start_dir) if is_init else start_dir
                parent_init = None
                for cand in ((parent_dir + "/init.luau") if parent_dir else "init.luau", (parent_dir + "/init.lua") if parent_dir else "init.lua"):
                    if cand in self.files:
                        parent_init = cand
                        break
                if not parent_init:
                    return None
                cur = parent_init
                is_init = True
            else:
                if not is_init:
                    return None
                base = posixpath.dirname(cur)
                child = posixpath.join(base, field) if base else field
                f = self.file_for(child)
                if not f:
                    return None
                cur = f
                is_init = posixpath.basename(cur).startswith("init.")
        return cur

    def transform(self, overrides):
        pat = re.compile(r"""require\s*\(\s*script((?:\.[A-Za-z_][A-Za-z0-9_]*|\[['"][^'"]+['"]\])*)\s*\)""")
        var_assign = re.compile(r"""local\s+([A-Za-z_][A-Za-z0-9_]*)\s*=\s*script((?:\.[A-Za-z_][A-Za-z0-9_]*|\[['"][^'"]+['"]\])*)\s*$""", re.M)
        var_req = re.compile(r"""require\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)((?:\.[A-Za-z_][A-Za-z0-9_]*|\[['"][^'"]+['"]\])*)\s*\)""")
        for rel, src in ((r, read(os.path.join(self.root, r))) for r in self.files):
            name = self.name

            def fields_of(expr):
                return [a or b for a, b in re.findall(r"""\.([A-Za-z_][A-Za-z0-9_]*)|\[['"]([^'"]+)['"]\]""", expr)]

            aliases = {}
            for m in var_assign.finditer(src):
                target = self.navigate(rel, fields_of(m.group(2)))
                if target:
                    aliases[m.group(1)] = target
            if aliases:
                src = var_assign.sub("", src)

            def sub(m):
                expr = m.group(1)
                fields = fields_of(expr)
                override = overrides(fields)
                if override:
                    return 'require("' + override + '")'
                target = self.navigate(rel, fields)
                if not target:
                    unresolved.append((name + ":" + rel, "script" + expr))
                    return m.group(0)
                return 'require("' + self.ids[target] + '")'

            src = pat.sub(sub, src)

            def subvar(m):
                var = m.group(1)
                if var not in aliases:
                    return m.group(0)
                fields = fields_of(m.group(2))
                override = overrides(fields)
                if override:
                    return 'require("' + override + '")'
                target = self.navigate(aliases[var], fields)
                if not target:
                    unresolved.append((name + ":" + rel, var + m.group(2)))
                    return m.group(0)
                return 'require("' + self.ids[target] + '")'

            src = var_req.sub(subvar, src)

            # literal requires for packages that use string paths
            def lit(m):
                spec = m.group(2)
                if spec.startswith("@self/"):
                    spec = "./" + spec[len("@self/"):]
                    base_rel = os.path.basename(rel)
                base = posixpath.dirname(rel)
                target = posixpath.normpath(posixpath.join(base, spec)) if spec.startswith(".") else None
                if target is None:
                    return m.group(0)
                f = self.file_for(target)
                if not f:
                    unresolved.append((name + ":" + rel, spec))
                    return m.group(0)
                return 'require("' + self.ids[f] + '")'

            src = require_re.sub(lit, src)
            self.transformed[rel] = src

        for rel, src in self.transformed.items():
            transformed[self.ids[rel]] = src

def no_override(fields):
    return None

signal = Extra("signal", EXTRA)  # placeholder; handled manually below
# --- signal is a single file at extra/signal.luau
signal_src = read(os.path.join(EXTRA, "signal.luau"))
signal_id = "signal:sleitnick"
transformed[signal_id] = signal_src

sift = Extra("sift", os.path.join(EXTRA, "sift", "src"), exclude=(".spec.", "TestRunner"))
sift.transform(no_override)
sift_entry = sift.by_module["init"]

janitor = Extra("janitor", os.path.join(EXTRA, "janitor", "src"), exclude=("__tests__", "jest.config"))
janitor_files = dict(janitor.files)
# Promise.luau tries to pull a sibling package; strip that, it is only used by AddPromise
janitor_promise = janitor.transformed.get("Promise.luau")
jans = read(os.path.join(EXTRA, "janitor", "src", "Promise.luau"))
jans = re.sub(r"^local Packages = script\.Parent\.Parent\r?\n", "", jans, flags=re.M)
jans = re.sub(r"^local Promise: any = .*$", "local Promise: any = nil", jans, count=1, flags=re.M)
janitor.transform(no_override)
janitor.transformed["Promise.luau"] = jans
transformed[janitor.ids["Promise.luau"]] = jans
janitor_entry = janitor.by_module["init"]

ripple = Extra("ripple", os.path.join(EXTRA, "ripple", "packages", "ripple", "src"), exclude=("__tests__",))
ripple.transform(no_override)
ripple_entry = ripple.by_module["init"]

def react_ripple_override(fields):
    if fields and fields[-1] == "React":
        return "@jsdotlua/react@" + installed["@jsdotlua/react"][0] + ":src/init.luau"
    if fields and fields[-1] == "Ripple":
        return ripple.ids[ripple_entry]
    return None

react_ripple = Extra("react-ripple", os.path.join(EXTRA, "ripple", "packages", "react-ripple", "src"), exclude=("__tests__",))
react_ripple.transform(react_ripple_override)
react_ripple_entry = react_ripple.by_module["init"]

# janitor requires FastDefer/Promise via script.X -> its module node owns children only if init;
# handle those directly:
for rel, src in list(janitor.transformed.items()):
    pass

# Patch janitor init requires that may have been left unresolved as script.FastDefer/Promise
j_init_id = janitor.ids[janitor_entry]
j_src = janitor.transformed[janitor_entry]
j_src = j_src.replace('require(script.FastDefer)', 'require("' + janitor.ids["FastDefer.luau"] + '")')
j_src = j_src.replace('require(script.Promise)', 'require("' + janitor.ids["Promise.luau"] + '")')
transformed[j_init_id] = j_src
janitor.transformed[janitor_entry] = j_src

print("modules:", len(transformed), "unresolved:", len(unresolved))
for u in unresolved[:40]:
    print("  unresolved", u)

# charm (already vendored under build/charm)
charm_dir = CHARM_SRC
CHARM_FILES = ["atom", "computed", "effect", "mapped", "observe", "store", "subscribe", "types", "init"]
charm_ids = {f: "charm@0.10.0:" + f for f in CHARM_FILES}
for f in CHARM_FILES:
    src = read(os.path.join(charm_dir, f + ".luau"))
    src = re.sub(
        r"require\s*\(\s*script(?:\.Parent)?\.([A-Za-z_]+)\s*\)",
        lambda m: 'require("' + charm_ids[m.group(1)] + '")',
        src,
    )
    transformed[charm_ids[f]] = src
charm_init = charm_ids["init"]

react_rc_id = "littensy/react-charm@0.3.0:src/init"
react_init = "@jsdotlua/react@" + installed["@jsdotlua/react"][0] + ":src/init.luau"
transformed[react_rc_id] = (
    'local Charm = require("' + charm_init + '")\n'
    'local React = require("' + react_init + '")\n'
    'local function useAtom(callback, dependencies)\n'
    '\tlocal state, setState = React.useState(callback)\n'
    '\tReact.useEffect(function()\n'
    '\t\tsetState(callback())\n'
    '\t\treturn Charm.subscribe(callback, setState)\n'
    '\tend, dependencies or {})\n'
    '\treturn state\n'
    'end\n'
    'return { useAtom = useAtom }\n'
)

rr_init = "@jsdotlua/react-roblox@" + installed["@jsdotlua/react-roblox"][0] + ":src/init.luau"

out = []
out.append("-- React 17.2.1 / ReactRoblox / Charm 0.10.0 / ReactCharm / Signal / Sift / Janitor / Ripple / ReactRipple (MIT)")
out.append("local __modules = {}")
out.append("local __cache = {}")
out.append("local function __require(id)")
out.append("\tlocal hit = __cache[id]")
out.append("\tif hit ~= nil then return hit end")
out.append("\tlocal chunk = __modules[id]")
out.append("\tif not chunk then error('missing module: ' .. tostring(id)) end")
out.append("\t__cache[id] = {}")
out.append("\tlocal value = chunk(__require)")
out.append("\t__cache[id] = value")
out.append("\treturn value")
out.append("end")
for mid, src in transformed.items():
    out.append('__modules["' + mid + '"] = function(require)')
    out.append(src)
    out.append("end")
out.append("return {")
out.append('\tReact = __require("' + react_init + '"),')
out.append('\tReactRoblox = __require("' + rr_init + '"),')
out.append('\tCharm = __require("' + charm_init + '"),')
out.append('\tReactCharm = __require("' + react_rc_id + '"),')
out.append('\tSignal = __require("' + signal_id + '"),')
out.append('\tSift = __require("' + sift.ids[sift_entry] + '"),')
out.append('\tJanitor = __require("' + janitor.ids[janitor_entry] + '"),')
out.append('\tRipple = __require("' + ripple.ids[ripple_entry] + '"),')
out.append('\tReactRipple = __require("' + react_ripple.ids[react_ripple_entry] + '"),')
out.append("}")
bundle = "\n".join(out)
open(OUT, "w", encoding="utf-8", newline="\n").write(bundle)
print("wrote", OUT, len(bundle), "bytes")
