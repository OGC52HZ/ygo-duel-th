#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
set -euo pipefail
[[ $# == 3 ]] || { echo "usage: $0 pinned-core pinned-client new-output-dir" >&2; exit 2; }
here="$(cd "$(dirname "$0")" && pwd)"
core="$(realpath "$1")"; client="$(realpath "$2")"
[[ $(git -C "$core" rev-parse HEAD) == 9a0c558c2d686542f7914a6d529fd7aa57746aed ]]
[[ $(git -C "$client" rev-parse HEAD) == a56b9bbb4b28ead5b69f2faf0040d35f9314982a ]]
git -C "$core" diff --quiet HEAD -- ocgapi_constants.h
mkdir "$3"; out="$(realpath "$3")"
python3 "$here/extract_deck_validation.py" --client "$client" --out "$out/baseline" | tee "$out/extract.log"
"${CXX:-g++}" -std=c++17 -O0 -I"$core" -I"$out/baseline" "$here/deck_validation_smoke.cpp" -o "$out/deck-baseline"
timeout 30s "$out/deck-baseline" baseline | tee "$out/baseline.log"
grep -Fx 'OBSERVED appended-new-ID accepted=1 side_after=6' "$out/baseline.log"
grep -Fx 'PASS baseline 23 original method assertions; no full client/server or Android claim' "$out/baseline.log"
cp -r "$out/baseline" "$out/fixed"
python3 "$here/../tools/patch_side_multiset.py" --test-copy "$out/fixed/deck_methods.inc" | tee "$out/patch.log"
python3 "$here/../tools/patch_side_multiset.py" --test-copy "$out/fixed/deck_methods.inc" | tee -a "$out/patch.log"
"${CXX:-g++}" -std=c++17 -O0 -I"$core" -I"$out/fixed" "$here/deck_validation_smoke.cpp" -o "$out/deck-fixed"
timeout 30s "$out/deck-fixed" fixed | tee "$out/fixed.log"
grep -Fx 'OBSERVED appended-new-ID accepted=0 side_after=5' "$out/fixed.log"
grep -Fx 'PASS fixed 23 original method assertions; no full client/server or Android claim' "$out/fixed.log"
sha256sum "$here/extract_deck_validation.py" "$here/deck_validation_smoke.cpp" "$here/run_deck_validation_host.sh" "$here/../tools/patch_side_multiset.py" "$out/baseline.log" "$out/fixed.log" "$out/deck-baseline" "$out/deck-fixed"

