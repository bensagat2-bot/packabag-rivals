--!nocheck
-- Pack a Bag port loader for the Limerence Rivals build.
-- Executor workspace needs: loader.luau, packages.luau, rivals.luau
-- Place 109401699316304 / universe 10781141279 (Pack a Bag)
local PLACE_ID = 109401699316304
local UNIVERSE_ID = 10781141279

local function fail(message)
	warn("[packabag] " .. message)
	error("[packabag] " .. message, 0)
end

local function readSource(path)
	local ok, data = pcall(readfile, path)
	if ok and type(data) == "string" and #data > 0 then
		return data
	end
	return nil
end

local function contains(source, needle)
	return string.find(source, needle, 1, true) ~= nil
end

local function mustReplace(source, needle, replacement, label)
	if contains(source, replacement) then
		return source
	end
	local startAt = string.find(source, needle, 1, true)
	if not startAt then
		fail("patch anchor missing: " .. label)
	end
	return string.sub(source, 1, startAt - 1) .. replacement .. string.sub(source, startAt + #needle)
end

-- 1. UI packages: React 17, ReactRoblox, Charm 0.10, ReactCharm.
-- The original build fetches this from limerence.biz, which is offline.
local packages = getgenv().__limerence_pkgs_packabag
if type(packages) ~= "table" then
	local bundle = readSource("packages.luau")
	if not bundle then
		fail("packages.luau missing from the executor workspace")
	end
	local chunk, compileError = loadstring(bundle, "@packabag_packages")
	if not chunk then
		fail("packages.luau failed to compile: " .. tostring(compileError))
	end
	local ok, value = pcall(chunk)
	if not ok or type(value) ~= "table" then
		fail("packages.luau failed to run: " .. tostring(value))
	end
	packages = value
	getgenv().__limerence_pkgs_packabag = packages
end
getgenv().__limerence_pkgs = packages

-- 2. Game source with the Pack a Bag patches applied.
local source = readSource("rivals.luau") or readSource("rivals.txt")
if not source then
	fail("rivals.luau missing from the executor workspace")
end

source = mustReplace(
	source,
	"local function fetchSource()\n                local h = game.HttpGet(game, b.url)",
	"local function fetchSource()\n"
		.. "                local cached = getgenv and getgenv().__limerence_pkgs\n"
		.. "                if type(cached) == 'table' then\n"
		.. "                    return 'return getgenv().__limerence_pkgs'\n"
		.. "                end\n"
		.. "                local h = game.HttpGet(game, b.url)",
	"package bootstrap")

if not contains(source, tostring(PLACE_ID)) then
	source = mustReplace(
		source,
		"rivals = {[17625359962] = 1032},",
		"rivals = {[17625359962] = 1032, [" .. tostring(PLACE_ID) .. "] = 0},",
		"profile table")
end

if not contains(source, tostring(UNIVERSE_ID)) then
	source = mustReplace(
		source,
		"local ar = 'if game.GameId ~= ' .. aq .. ' then",
		"local ar = 'if game.GameId ~= ' .. aq .. ' and game.GameId ~= " .. tostring(UNIVERSE_ID) .. " then",
		"teleport gate")
end

source = mustReplace(
	source,
	'loadfile("rivals.luau")()',
	'loadfile("loader.luau")()',
	"teleport reload")

-- 3. Run it.
local chunk, compileError = loadstring(source, "@rivals_packabag")
if not chunk then
	fail("rivals.luau failed to compile: " .. tostring(compileError))
end

print(string.format("[packabag] place %d (universe %d) - loading Rivals build", PLACE_ID, UNIVERSE_ID))
chunk()
print("[packabag] loaded - Left Alt opens the menu")
