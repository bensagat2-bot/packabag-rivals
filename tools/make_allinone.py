#!/usr/bin/env python3
# Build dist/allinone.luau: deflate + base64 payloads, pure-Luau inflate, one paste.
import base64, os, zlib

ROOT = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(ROOT, "..", "dist")
packages = open(os.path.join(DIST, "packages.luau"), "rb").read()
rivals = open(os.path.join(DIST, "rivals.luau"), "rb").read()
inflate_src = open(os.path.join(ROOT, "inflate.luau"), encoding="utf-8").read()

def raw_deflate(data):
    c = zlib.compressobj(9, zlib.DEFLATED, -15)
    return c.compress(data) + c.flush()

pkg_b64 = base64.b64encode(raw_deflate(packages)).decode()
riv_b64 = base64.b64encode(raw_deflate(rivals)).decode()

level = 1
while ("]" + "=" * level + "]") in pkg_b64 or ("]" + "=" * level + "]") in riv_b64:
    level += 1
open_delim = "[" + "=" * level + "["
close_delim = "]" + "=" * level + "]"

head = """--!nocheck
-- Pack a Bag port of the Rivals (Limerence) build - single paste, no files.
-- Place 109401699316304 / universe 10781141279.
-- Payload is raw deflate + base64, inflated in Lua before loadstring.

local inflateModule = (function()
""" + inflate_src + """
end)()

local PACKAGE_DATA = """ + open_delim + """
""" + pkg_b64 + """
""" + close_delim + """
local RIVALS_DATA = """ + open_delim + """
""" + riv_b64 + """
""" + close_delim + """

local PACKAGE_SOURCE = inflateModule.inflate(inflateModule.base64Decode(PACKAGE_DATA))
local RIVALS_SOURCE = inflateModule.inflate(inflateModule.base64Decode(RIVALS_DATA))
PACKAGE_DATA, RIVALS_DATA = nil, nil

local function getEnv()
\tif type(getgenv) == "function" then
\t\treturn getgenv()
\tend
\treturn _G
end

local env = getEnv()
local function compile(source, chunkname)
\tlocal chunk, err = loadstring(source, chunkname)
\tif not chunk then
\t\terror("[packabag] compile failed: " .. tostring(err), 0)
\tend
\treturn chunk
end

local packageChunk = compile(PACKAGE_SOURCE, "@packabag_packages")
local okPackages, packages = pcall(packageChunk)
if not okPackages or type(packages) ~= "table" then
\twarn("[packabag] package bundle failed: " .. tostring(packages))
\treturn
end
PACKAGE_SOURCE = nil
env.__limerence_pkgs = packages
env.__limerence_pkgs_packabag = packages

print("[packabag] place " .. tostring(game.PlaceId) .. " (universe " .. tostring(game.GameId) .. ") - loading Rivals build")

local rivalChunk = compile(RIVALS_SOURCE, "@rivals_packabag")
RIVALS_SOURCE = nil
rivalChunk()
print("[packabag] loaded - Left Alt opens the menu")
"""

dst = os.path.join(DIST, "allinone.luau")
open(dst, "w", encoding="utf-8", newline="\n").write(head)
print("wrote", dst, len(head), "bytes; pkg b64", len(pkg_b64), "rivals b64", len(riv_b64))
