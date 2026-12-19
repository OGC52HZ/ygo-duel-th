#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
domain="$(realpath "$1")"
core="$(realpath "$2")"
out="$(realpath -m "$3")"
mkdir -p "$out"/{core,lua,baseline}
test "$(git -C "$domain" rev-parse HEAD)" = 1e6940f98bc866483bb5dc6dabf7648849ac97e8
test "$(git -C "$core" rev-parse HEAD)" = e7f3e9b461c09c1aca63a291883bb33ac21d6f58
git -C "$domain" apply --check "$root/port-user-core.patch"
git -C "$domain" apply "$root/port-user-core.patch"
mapfile -t patches < <(find "$domain/packages/duel-server/domain-core/patches" -maxdepth 1 -name '[0-9][0-9][0-9][0-9]-*.patch' | LC_ALL=C sort)
echo "Ported patch count: ${#patches[@]}"
cxx="${CXX:-g++}"
export cxx core out
lua_files=(lapi lauxlib lbaselib lcode lctype ldebug ldo ldump lfunc lgc liolib llex lmathlib lmem lobject lopcodes lparser lstate lstring lstrlib ltable ltablib ltm lundump lvm lzio)
printf '%s\n' "${lua_files[@]}" | xargs -P3 -I'{}' bash -c '"$cxx" -std=c++17 -O0 -g0 -fPIC -I"$core/lua/src" -include "$core/lua/luaconf-customize.h" -x c++ -c "$core/lua/src/$1.c" -o "$out/lua/$1.o"' _ '{}'
sources=(card duel effect field interpreter libcard libdebug libduel libeffect libgroup ocgapi operations playerop processor processor_visit scriptlib)
compile() {
 local variant="$1"; export variant
 printf '%s\n' "${sources[@]}" | xargs -P3 -I'{}' bash -c '"$cxx" -std=c++17 -O0 -g0 -fPIC -fno-rtti -I"$core" -I"$core/lua/src" -c "$core/$1.cpp" -o "$out/$variant/$1.o"' _ '{}'
}
compile baseline
"$cxx" -std=c++17 -O0 -I"$core" "$root/../native-core-stage3/core_regression.cpp" "$out/baseline/"*.o "$out/lua/"*.o -ldl -lm -o "$out/baseline_test"
"$out/baseline_test" > "$out/baseline.trace" 2> "$out/baseline.report"
cat "$out/baseline.report"
git -C "$core" -c user.name="DMGX test" -c user.email="test@example.invalid" -c core.hooksPath=/dev/null -c commit.gpgsign=false am --quiet "${patches[@]}"
compile core
"$cxx" -std=c++17 -O0 -I"$core" "$root/ffa_core_test.cpp" "$out/core/"*.o "$out/lua/"*.o -ldl -lm -o "$out/ffa_core_test"
"$out/ffa_core_test" 2>&1 | tee "$out/report.txt"
"$cxx" -std=c++17 -O0 -I"$core" "$root/../native-core-stage3/core_regression.cpp" "$out/core/"*.o "$out/lua/"*.o -ldl -lm -o "$out/patched_test"
"$out/patched_test" > "$out/patched.trace" 2> "$out/patched.report"
cat "$out/patched.report"
sha256sum "$out/baseline.trace" "$out/patched.trace"
cmp "$out/baseline.trace" "$out/patched.trace" && echo "PASS: 2-side core transcript matches baseline." || echo "WARNING: 2-side core transcript differs; investigate before release."
