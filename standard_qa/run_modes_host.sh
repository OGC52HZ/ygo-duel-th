#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
set -euo pipefail
[[ $# == 5 ]] || { echo "usage: $0 core client synthetic-fixture standard-output new-mode-output" >&2; exit 2; }
here="$(cd "$(dirname "$0")" && pwd)"
core="$(realpath "$1")"; client="$(realpath "$2")"; fixture="$(realpath "$3")"; standard="$(realpath "$4")"
mkdir "$5"; out="$(realpath "$5")"
[[ $(git -C "$core" rev-parse HEAD) == 9a0c558c2d686542f7914a6d529fd7aa57746aed ]]
[[ $(git -C "$core/lua/src" rev-parse HEAD) == 6e22fedb74cf0c9b6656e9fce8b7331db847c605 ]]
[[ $(git -C "$client" rev-parse HEAD) == a56b9bbb4b28ead5b69f2faf0040d35f9314982a ]]
test -f "$standard/libocgcore.so"; test -f "$standard/ydk_parser.inc"
mkdir "$out/shims" "$out/replay"
cp "$here/replay_host_shims/"*.h "$out/shims/"
git -C "$client" show HEAD:gframe/replay.cpp > "$out/shims/replay.cpp"
[[ $(sha256sum "$out/shims/replay.cpp" | cut -d' ' -f1) == 006413b8a7b2ce5d614a24b9e5d60134250b995c6313389e86da4d8d910e16fd ]]
includes=(-I"$client/gframe" -I"$core" -I"$standard" -I"$here" -I"$out")
link=(-L"$standard" -locgcore -Wl,-rpath,"$standard")
lzma=()
for f in Alloc LzFind LzmaDec LzmaEnc LzmaLib; do
  gcc -O1 -I"$client/gframe/lzma" -c "$client/gframe/lzma/$f.c" -o "$out/$f.o"
  lzma+=("$out/$f.o")
done
build_replay(){
  g++ -std=c++17 -O1 "${includes[@]}" -c "$out/shims/replay.cpp" -o "$out/replay.o"
  g++ -std=c++17 -O1 "${includes[@]}" "$here/replay_smoke.cpp" "$out/replay.o" "${lzma[@]}" "${link[@]}" -o "$out/replay_smoke"
}
build_replay
set +e
"$out/replay_smoke" "$fixture" "$out/replay" > "$out/replay-baseline.log" 2>&1
status=$?
set -e
[[ $status == 1 ]]
grep -F '159 responses, 359 packets' "$out/replay-baseline.log"
grep -Fx 'FAIL stream packet mismatch index=14 msg=61 expected=0 got=15' "$out/replay-baseline.log"
python3 "$here/../tools/patch_replay.py" --test-copy "$out/shims/replay.cpp"
build_replay
"$out/replay_smoke" "$fixture" "$out/replay" | tee "$out/replay-patched.log"
python3 "$here/extract_network.py" --client "$client" --out "$out" | tee "$out/network-source-hashes.log"
g++ -std=c++17 -O1 "${includes[@]}" -c "$client/gframe/core_utils.cpp" -o "$out/core_utils.o"
g++ -std=c++17 -O1 "${includes[@]}" "$here/network_smoke.cpp" "$out/core_utils.o" "${link[@]}" -l:libevent-2.1.so.7 -pthread -o "$out/network_smoke"
"$out/network_smoke" "$fixture" | tee "$out/network-smoke.log"
g++ -std=c++17 -O1 "${includes[@]}" "$here/hand_test_smoke.cpp" "${link[@]}" -o "$out/hand_test_smoke"
"$out/hand_test_smoke" "$fixture" | tee "$out/hand-test-smoke.log"
sha256sum "$standard/libocgcore.so" "$out/"*.log "$out/replay/"*.yrpX
