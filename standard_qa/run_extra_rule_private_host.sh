#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Bounded local game-rule initialization QA against an authorized private fixture.
# No Android, full duel, external network, unsafe Lua libraries, or public fixture/logs.
set -euo pipefail
[[ $# == 3 ]] || { echo "usage: $0 <pinned-ocgcore> <private-fixture> <new-private-output>" >&2; exit 2; }
here="$(cd "$(dirname "$0")" && pwd)"
core="$(realpath "$1")";fixture="$(realpath "$2")";out="$(realpath -m "$3")"
test "$(git -C "$core" rev-parse HEAD)" = 9a0c558c2d686542f7914a6d529fd7aa57746aed
test "$(git -C "$core/lua/src" rev-parse HEAD)" = 6e22fedb74cf0c9b6656e9fce8b7331db847c605
test -f "$fixture/cards.tsv" && test -f "$fixture/normal_ids.txt"
test ! -e "$out"; mkdir -p "$out/host-objects"
export core out
{
 find "$core" -maxdepth 1 -name '*.cpp' -type f
 find "$core/RNG" -name '*.cpp' -type f
 find "$core/lua/src" -maxdepth 1 -name '*.c' -type f | grep -Ev '/(lbitlib|lcorolib|ldblib|linit|loadlib|loslib|ltests|lua|luac|lutf8lib|onelua)\.c$'
} | sort > "$out/host-source-list.txt"
test "$(sed 's|.*/||' "$out/host-source-list.txt" | sort | uniq -d | wc -l)" = 0
test "$(wc -l < "$out/host-source-list.txt")" -gt 35
cat "$out/host-source-list.txt" | xargs -P3 -I'{}' bash -c 'f="$1";g++ -std=c++17 -O0 -g0 -fPIC -fno-rtti -fexceptions -DOCGCORE_EXPORT_FUNCTIONS -I"$core/lua/src" -include "$core/lua/luaconf-customize.h" -x c++ -c "$f" -o "$out/host-objects/$(basename "$f").o"' _ '{}' > "$out/core-build.log" 2>&1
g++ -shared -Wl,--no-undefined "$out/host-objects/"*.o -o "$out/libocgcore.so" >> "$out/core-build.log" 2>&1
g++ -std=c++17 -O0 -I"$core" "$here/extra_rule_init_private.cpp" -L"$out" -locgcore -Wl,-rpath,'$ORIGIN' -o "$out/extra_rule_init"
sha256sum "$out/libocgcore.so" "$out/extra_rule_init" > "$out/native-sha.txt"
: > "$out/summary.txt"
all=1
for id in 0 511005092 511005093 511004322 95000000 511004014 511002621 511600002 110000000 777777777 95200000 153999999 511004000 151999999; do
 if timeout 25 "$out/extra_rule_init" "$fixture" "$id" > "$out/rule-$id.log" 2>&1 && grep -q '^PASS rule=' "$out/rule-$id.log"; then
   echo "case $id status PASS" | tee -a "$out/summary.txt"
 else
   echo "case $id status UNVERIFIED" | tee -a "$out/summary.txt";all=0
 fi
 grep -E '^(PASS|UNVERIFIED) rule=' "$out/rule-$id.log" | tee -a "$out/summary.txt" || true
done
test "$(grep -c '^case .*status PASS$' "$out/summary.txt")" = 14
test "$all" = 1
echo 'PASS 13 actual rule initializations plus Normal control (first-prompt gate)'
# Separate bounded valid response and Main Phase checks. No invalid inputs,
# no external server, no unsafe libraries. These do not complete a duel.
for mode in --advance-one --advance-main --advance-turn2; do
  case "$mode" in --advance-one) prefix=ADVANCE_PASS;; --advance-main) prefix=MAIN_GATE_PASS;; --advance-turn2) prefix=TURN2_GATE_PASS;; esac
  dir="$out/${mode#--}";mkdir -p "$dir"
  : > "$dir/summary.txt";all=1
  for id in 511005092 511005093 511004322 95000000 511004014 511002621 511600002 110000000 777777777 95200000 153999999 511004000 151999999; do
    if timeout 90 "$out/extra_rule_init" "$fixture" "$id" "$mode" > "$dir/rule-$id.log" 2>&1 && grep -q "^$prefix " "$dir/rule-$id.log"; then
      echo "case $id $mode PASS" | tee -a "$dir/summary.txt"
    else
      echo "case $id $mode UNVERIFIED" | tee -a "$dir/summary.txt";all=0
    fi
    grep -E '^(ADVANCE_|MAIN_GATE_|TURN2_GATE_)' "$dir/rule-$id.log" | tee -a "$dir/summary.txt" || true
  done
  test "$all" = 1
  test "$(grep -c '^case .* PASS$' "$dir/summary.txt")" = 13
done
echo 'PASS 13 original rule initialization, legal first response, first Main Phase, and turn-two Main Phase gates, local safe Lua libraries. Full gameplay and Android still untested.'
