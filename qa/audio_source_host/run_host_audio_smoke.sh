#!/usr/bin/env bash
# Host-only source/decoder/control regression; no device or Android build assertion.
set -euo pipefail
[[ $# == 2 ]] || { echo "Usage: $0 <pinned Android source root> <pinned EDOPro client source root>" >&2; exit 2; }
android="$(realpath "$1")"; client="$(realpath "$2")"
here="$(cd "$(dirname "$0")" && pwd)"
for cmd in git g++ python3 ffmpeg timeout ldconfig; do command -v "$cmd" >/dev/null || { echo "Missing tool: $cmd" >&2; exit 2; }; done
tmp="$(mktemp -d)"; trap 'rm -rf -- "$tmp"' EXIT
verified=0
while IFS=$'\t' read -r tree sha path; do
  case "$tree" in
    android) src="$android/$path"; rel="${path#deps/}";;
    client) src="$client/$path"; rel="$path";;
    *) exit 2;;
  esac
  [[ "$(git hash-object "$src")" == "$sha" ]] || { echo "Wrong source blob: $tree/$path" >&2; exit 1; }
  mkdir -p "$tmp/$(dirname "$rel")"; cp "$src" "$tmp/$rel"
  verified=$((verified+1))
done < "$here/pinned-audio-inputs.tsv"
[[ "$verified" == 83 ]] || { echo "Unexpected manifest count: $verified" >&2; exit 1; }
echo "Verified $verified pinned source/header/recipe blobs"
cd "$tmp"; mkdir host_objects fixture
while IFS= read -r f; do
  g++ -std=c++17 -O2 -fPIC -include cstdint -I sfAudio/include -I sfAudio/external/headers -c "$f" -o "host_objects/$(basename "$f" .cpp).o"
done < <(find sfAudio/src -name '*.cpp' ! -name '*mpg123*' | sort)
g++ -std=c++17 -O2 -fPIC -I fmt/include -c fmt/src/format.cc -o host_objects/format.o
[[ "$(find host_objects -name '*.o' | wc -l)" == 18 ]]
python3 - <<'PY'
import wave,struct
# Independent non-musical 1 s calibration pulse; no third-party media.
pcm=[(7000 if i%1600<120 else -7000 if i%1600<240 else 0) for i in range(44100)]
with wave.open('fixture/pulse.wav','wb') as w:
 w.setparams((1,2,44100,len(pcm),'NONE','not compressed'));w.writeframes(struct.pack('<'+'h'*len(pcm),*pcm))
PY
ffmpeg -hide_banner -loglevel error -y -i fixture/pulse.wav -c:a flac fixture/pulse.flac
ffmpeg -hide_banner -loglevel error -y -i fixture/pulse.wav -c:a libvorbis -q:a 5 fixture/pulse.ogg
ffmpeg -hide_banner -loglevel error -y -i fixture/pulse.wav -c:a libmp3lame -b:a 128k fixture/pulse.mp3
# Use locally installed host runtime libs; not the Android prebuilts.
cache="$(ldconfig -p)"
libs=()
for stem in libopenal libFLAC libvorbisfile libvorbis libogg; do
  lib="$(awk -v s="$stem" '$1 ~ ("^" s "\\.so\\.[0-9]+$") && !found {print $NF; found=1}' <<< "$cache")"
  [[ -n "$lib" && -f "$lib" ]] || { echo "Missing host library: $stem" >&2; exit 2; }
  libs+=("$lib")
done
printf 'Host library: %s\n' "${libs[@]}"
g++ -std=c++17 -O2 -include cstdint -I sfAudio/include -I sfAudio/external/headers -I fmt/include "$here/audio_host_smoke.cpp" host_objects/*.o -pthread "${libs[@]}" -o audio_host_smoke
ALSOFT_DRIVERS=null timeout 15 ./audio_host_smoke
