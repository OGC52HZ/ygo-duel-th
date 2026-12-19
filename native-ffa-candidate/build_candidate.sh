#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
set -euo pipefail
root="$(cd "$(dirname "$0")" && pwd)"
domain="$(realpath "$1")"
core="$(realpath "$2")"
lua="$(realpath "$3")"
out="$(realpath -m "$4")"
mkdir -p "$out"/{core,lua}
test "$(git -C "$domain" rev-parse HEAD)" = 1e6940f98bc866483bb5dc6dabf7648849ac97e8
test "$(git -C "$core" rev-parse HEAD)" = efc21aa433b88cd35b7c37db4072a35c58d9d435
test "$(git -C "$lua" rev-parse HEAD)" = 75ea9ccbea7c4886f30da147fb67b693b2624c26
mapfile -t patches < <(find "$domain/packages/duel-server/domain-core/patches" -maxdepth 1 -name '[0-9][0-9][0-9][0-9]-*.patch' | LC_ALL=C sort)
echo "Candidate patch count: ${#patches[@]}"
git -C "$core" -c user.name="DMGX test" -c user.email="test@example.invalid" -c core.hooksPath=/dev/null -c commit.gpgsign=false am --quiet "${patches[@]}"
cxx="${CXX:-g++}"
export cxx core lua out
lua_files=(lapi lauxlib lbaselib lcode lcorolib lctype ldblib ldebug ldo ldump lfunc lgc linit liolib llex lmathlib lmem loadlib lobject lopcodes loslib lparser lstate lstring lstrlib ltable ltablib ltm lundump lutf8lib lvm lzio)
printf '%s\n' "${lua_files[@]}" | xargs -P3 -I'{}' bash -c '"$cxx" -std=c++17 -O0 -g0 -fPIC -I"$lua" -x c++ -c "$lua/$1.c" -o "$out/lua/$1.o"' _ '{}'
sources=(card duel effect field interpreter libcard libdebug libduel libeffect libgroup ocgapi operations playerop processor processor_visit scriptlib)
printf '%s\n' "${sources[@]}" | xargs -P3 -I'{}' bash -c '"$cxx" -std=c++17 -O0 -g0 -fPIC -fno-rtti -I"$core" -I"$lua" -c "$core/$1.cpp" -o "$out/core/$1.o"' _ '{}'
"$cxx" -std=c++17 -O0 -I"$core" "$root/ffa_core_test.cpp" "$out/core/"*.o "$out/lua/"*.o -ldl -lm -o "$out/ffa_core_test"
"$out/ffa_core_test" 2>&1 | tee "$out/report.txt"
