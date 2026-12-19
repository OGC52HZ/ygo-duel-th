#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
core="$(realpath "$1")"
out="$(realpath -m "$2")"
mkdir -p "$out"/{lua,baseline,patched}
cd "$core"
test "$(git rev-parse HEAD)" = e7f3e9b461c09c1aca63a291883bb33ac21d6f58
test -f lua/src/lua.h
git apply --check "$root/01-core-seat-topology.patch"
cxx="${CXX:-g++}"
export cxx core out
lua_files=(lapi lauxlib lbaselib lcode lctype ldebug ldo ldump lfunc lgc liolib llex lmathlib lmem lobject lopcodes lparser lstate lstring lstrlib ltable ltablib ltm lundump lvm lzio)
printf '%s\n' "${lua_files[@]}" | xargs -P2 -I'{}' bash -c '"$cxx" -std=c++17 -O0 -g0 -fPIC -I"$core/lua/src" -include "$core/lua/luaconf-customize.h" -x c++ -c "$core/lua/src/$1.c" -o "$out/lua/$1.o"' _ '{}'
ar rcs "$out/liblua-fixture.a" "$out"/lua/*.o
sources=(card duel effect field interpreter libcard libdebug libduel libeffect libgroup ocgapi operations playerop processor processor_visit scriptlib)
build_core() {
    local variant="$1"
    export variant
    printf '%s\n' "${sources[@]}" | xargs -P2 -I'{}' bash -c '"$cxx" -std=c++17 -O0 -g0 -fPIC -fno-rtti -I"$core" -I"$core/lua/src" -c "$core/$1.cpp" -o "$out/$variant/$1.o"' _ '{}'
    local flags=()
    if [[ "$variant" == patched ]]; then flags+=(-DDMGX_PATCHED_TEST); fi
    "$cxx" -std=c++17 -O0 -I"$core" "${flags[@]}" "$root/core_regression.cpp" "$out/$variant/"*.o "$out/liblua-fixture.a" -ldl -lm -o "$out/$variant/core_regression"
    "$out/$variant/core_regression" >"$out/$variant.trace" 2>"$out/$variant.report" || { cat "$out/$variant.report"; return 1; }
    cat "$out/$variant.report"
}
build_core baseline
git apply "$root/01-core-seat-topology.patch"
git apply --check "$root/02-core-explicit-card-ranges.patch"
git apply "$root/02-core-explicit-card-ranges.patch"
"$cxx" -std=c++17 -Wall -Wextra -Werror -I"$core" "$root/seat_topology_test.cpp" -o "$out/seat_topology_test"
"$out/seat_topology_test" | tee "$out/seat_topology.report"
build_core patched
cmp "$out/baseline.trace" "$out/patched.trace"
sha256sum "$out/baseline.trace" "$out/patched.trace" | tee "$out/trace_hashes.txt"
echo "PASS: original vs patched core transcripts byte-for-byte identical in 3 fixture duels."
