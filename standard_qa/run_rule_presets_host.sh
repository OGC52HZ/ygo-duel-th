#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
set -euo pipefail
[[ $# == 5 ]] || { echo "usage: $0 core client synthetic-fixture standard-output new-mode-output" >&2; exit 2; }
here="$(cd "$(dirname "$0")" && pwd)"
core="$(realpath "$1")"; client="$(realpath "$2")"; fixture="$(realpath "$3")"; standard="$(realpath "$4")"
[[ $(git -C "$core" rev-parse HEAD) == 9a0c558c2d686542f7914a6d529fd7aa57746aed ]]
[[ $(git -C "$core/lua/src" rev-parse HEAD) == 6e22fedb74cf0c9b6656e9fce8b7331db847c605 ]]
[[ $(git -C "$client" rev-parse HEAD) == a56b9bbb4b28ead5b69f2faf0040d35f9314982a ]]
[[ -f "$standard/libocgcore.so" && -f "$standard/ydk_parser.inc" ]]
# Generate and compare all inputs to fresh deterministic fixtures; no private data accepted.
mkdir "$5"; out="$(realpath "$5")"
python3 "$here/prepare_synthetic_fixture.py" --out "$out/generated"
for f in cards.tsv seat0.ydk seat1.ydk seat2.ydk seat3.ydk; do cmp "$fixture/$f" "$out/generated/$f"; done
"${CXX:-g++}" -std=c++17 -O0 -I"$core" -I"$standard" "$here/rule_presets_smoke.cpp" -L"$standard" -locgcore -Wl,-rpath,"$standard" -o "$out/rule_presets_smoke"
timeout 90s "$out/rule_presets_smoke" "$out/generated" | tee "$out/rule-presets.log"
test "$(grep -c '^PASS .*first_hand=' "$out/rule-presets.log")" -eq 8
grep -Fx 'PASS 8 original native mode presets (synthetic gameplay; no client UI, effect cards or Android)' "$out/rule-presets.log"
sha256sum "$here/rule_presets_smoke.cpp" "$standard/libocgcore.so" "$out/rule_presets_smoke" "$out/rule-presets.log" "$out/generated/cards.tsv" "$out/generated/"*.ydk

