#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Original pinned OCGCore Linux host gate. Not Android/client UI/network.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
core="$(realpath "$1")";client="$(realpath "$2")";fixture="$(realpath "$3")";out="$(realpath -m "$4")"
test "$(git -C "$core" rev-parse HEAD)" = 9a0c558c2d686542f7914a6d529fd7aa57746aed
test "$(git -C "$core/lua/src" rev-parse HEAD)" = 6e22fedb74cf0c9b6656e9fce8b7331db847c605
test "$(git -C "$client" rev-parse HEAD)" = a56b9bbb4b28ead5b69f2faf0040d35f9314982a
test ! -e "$out" || { echo "Output must be a new directory" >&2; exit 1; }
mkdir -p "$out"
python3 "$here/extract_ydk_parser.py" --client "$client" --out "$out/ydk_parser.inc" | tee "$out/source-pins.log"
mapfile -t core_sources < <(find "$core" -maxdepth 1 -name '*.cpp' -type f | sort)
mapfile -t rng_sources < <(find "$core/RNG" -name '*.cpp' -type f | sort)
mapfile -t lua_sources < <(find "$core/lua/src" -maxdepth 1 -name '*.c' -type f | grep -Ev '/(lbitlib|lcorolib|ldblib|linit|loadlib|loslib|ltests|lua|luac|lutf8lib|onelua)\.c$' | sort)
test "${#core_sources[@]}" -ge 16
test "${#lua_sources[@]}" -gt 20
cxx="${CXX:-g++}"
"$cxx" -std=c++17 -O0 -g0 -fPIC -fno-rtti -fexceptions -shared -DOCGCORE_EXPORT_FUNCTIONS -I"$core/lua/src" -include "$core/lua/luaconf-customize.h" -x c++ "${core_sources[@]}" "${rng_sources[@]}" "${lua_sources[@]}" -Wl,--no-undefined -o "$out/libocgcore.so" 2>&1 | tee "$out/core-build.log"
"$cxx" -std=c++17 -O0 -I"$core" -I"$out" "$here/standard_team_smoke.cpp" -L"$out" -locgcore -Wl,-rpath,'$ORIGIN' -o "$out/standard_team_smoke"
timeout 90s "$out/standard_team_smoke" "$fixture" "$out" | tee "$out/standard-team-smoke.log"
sha256sum "$out/libocgcore.so" "$out/standard_team_smoke" "$out/standard-team-smoke.log" "$out/ydk_parser.inc"
