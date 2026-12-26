#!/usr/bin/env bash
# Source-pinned audio subset proof, synthetic test APK only.
set -euo pipefail
[[ $# == 8 ]] || { echo "usage: $0 <android> <client> <ogg> <vorbis> <flac> <verified-openal-output> <sdk> <out>" >&2; exit 2; }
android="$(realpath "$1")";client="$(realpath "$2")";ogg="$(realpath "$3")";vorbis="$(realpath "$4")";flac="$(realpath "$5")";openal="$(realpath "$6")";sdk="$(realpath "$7")";out="$(realpath -m "$8")"
here="$(cd "$(dirname "$0")" && pwd)"
pin() { test "$(git -C "$1" rev-parse HEAD)" = "$2"; }
pin "$android" 36517642ce8151d9e6e5fb1acb801dfa7a8ef1f5
pin "$client" a56b9bbb4b28ead5b69f2faf0040d35f9314982a
pin "$ogg" bada45718453ac27b56773ae663f7e65112f6a6e
pin "$vorbis" d22c3ab5f633460abc2532feee60ca0892134cbf
pin "$flac" f764434a39e8a8715d5871bb263189e5a7298280
pin "$openal/openal-source" f5e0eef34db3a3ab94b61a2f99f84f078ba947e7
echo "43c7b0b0a13c1be4ce5b976fc6a55029849324e90fdac01e1d2694c4487342e8  $openal/pkg/lib/arm64-v8a/libopenal.so" | sha256sum -c -
mkdir -p "$out"/{stage,objects,static,prefix,pkg/lib/arm64-v8a,assets,classes,dex}
stage="$out/stage";prefix="$out/prefix"
verified=0
while IFS=$'\t' read -r tree sha path; do
  case "$tree" in android) src="$android/$path";rel="${path#deps/}";;client)src="$client/$path";rel="$path";;*)exit 2;;esac
  [[ "$(git hash-object "$src")" == "$sha" ]] || { echo "Source hash mismatch: $tree/$path" >&2;exit 1; }
  mkdir -p "$stage/$(dirname "$rel")";cp "$src" "$stage/$rel"
  verified=$((verified+1))
done < "$here/../audio_source_host/pinned-audio-inputs.tsv"
[[ "$verified" == 83 ]]
echo "PASS 83 exact source/recipe/header blobs"
ndk="$sdk/ndk/28.2.13676358";llvm="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin"
common=(-G Ninja "-DCMAKE_TOOLCHAIN_FILE=$ndk/build/cmake/android.toolchain.cmake"
 -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-28 -DANDROID_STL=c++_static
 -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON -DCMAKE_BUILD_TYPE=Release
 -DBUILD_SHARED_LIBS=OFF -DCMAKE_POSITION_INDEPENDENT_CODE=ON -DBUILD_TESTING=OFF
 "-DCMAKE_INSTALL_PREFIX=$prefix" -DCMAKE_INSTALL_LIBDIR=lib)
cmake -S "$ogg" -B "$out/ogg-build" "${common[@]}" -DINSTALL_DOCS=OFF
cmake --build "$out/ogg-build" -j2
cmake --install "$out/ogg-build"
test -f "$prefix/lib/libogg.a"
cmake -S "$vorbis" -B "$out/vorbis-build" "${common[@]}" "-DOGG_ROOT=$prefix" "-DOGG_INCLUDE_DIRS=$prefix/include" "-DOGG_LIBRARIES=$prefix/lib/libogg.a"
cmake --build "$out/vorbis-build" -j2
cmake --install "$out/vorbis-build"
test -f "$prefix/lib/libvorbis.a" && test -f "$prefix/lib/libvorbisfile.a"
# Upstream 1.3.3 tag has stale CMake project version 1.3.2; configure.ac
# confirms 1.3.3. Correct version metadata only in copied synthetic build.
cp -a "$flac" "$out/flac-source"
flac="$out/flac-source"
python3 - "$flac" <<'PY'
import pathlib,sys
root=pathlib.Path(sys.argv[1]);p=root/"CMakeLists.txt";s=p.read_text()
assert 'AC_INIT([flac], [1.3.3]' in (root/"configure.ac").read_text()
old="project(FLAC VERSION 1.3.2)"
assert s.count(old)==1
p.write_text(s.replace(old,"project(FLAC VERSION 1.3.3)",1))
PY
git -C "$flac" diff --check
git -C "$flac" diff -- CMakeLists.txt > "$out/flac-version-metadata.patch"
cmake -S "$flac" -B "$out/flac-build" "${common[@]}" -DBUILD_CXXLIBS=OFF -DBUILD_EXAMPLES=OFF -DWITH_OGG=ON -DWITH_ASM=OFF "-DOGG_INCLUDE_DIR=$prefix/include" "-DOGG_LIBRARY=$prefix/lib/libogg.a"
cmake --build "$out/flac-build" --target FLAC -j2
cp "$out/flac-build/src/libFLAC/libFLAC.a" "$prefix/lib/"
cp -a "$flac/include/FLAC" "$prefix/include/"
# Compile exactly the Android audio subset selected by the historical archive.
cxx="$llvm/aarch64-linux-android28-clang++"
include=(-I "$stage/sfAudio/include" -I "$openal/openal-source/include" -I "$prefix/include" -I "$stage/sfAudio/external/headers" -I "$stage/fmt/include")
while IFS= read -r f; do
  "$cxx" -std=c++17 -O2 -fPIC -include cstdint -DFLAC__NO_DLL "${include[@]}" -c "$f" -o "$out/objects/$(basename "$f" .cpp).o"
done < <(find "$stage/sfAudio/src" -name '*.cpp' ! -name '*mpg123*' | sort)
test "$(find "$out/objects" -name '*.o' | wc -l)" = 17
"$llvm/llvm-ar" rcs "$out/static/libsfaudio.a" "$out"/objects/*.o
"$llvm/llvm-ar" t "$out/static/libsfaudio.a"
"$cxx" -std=c++17 -O2 -fPIC -I "$stage/fmt/include" -c "$stage/fmt/src/format.cc" -o "$out/format.o"
"$llvm/llvm-ar" rcs "$out/static/libfmt.a" "$out/format.o"
cp "$openal/pkg/lib/arm64-v8a/libopenal.so" "$out/pkg/lib/arm64-v8a/"
sha256sum "$out/static/libsfaudio.a" "$out/static/libfmt.a" "$prefix/lib/libogg.a" "$prefix/lib/libvorbis.a" "$prefix/lib/libvorbisfile.a" "$prefix/lib/libFLAC.a"
"$cxx" -std=c++17 -shared -fPIC -O2 -include cstdint -static-libstdc++ "${include[@]}" "$here/smoke.cpp" \
 -Wl,--start-group "$out/static/libsfaudio.a" "$out/static/libfmt.a" "$prefix/lib/libFLAC.a" "$prefix/lib/libvorbisfile.a" "$prefix/lib/libvorbis.a" "$prefix/lib/libogg.a" -Wl,--end-group \
 -L "$out/pkg/lib/arm64-v8a" -lopenal -llog -lm -pthread -Wl,--no-undefined,--exclude-libs,ALL,-z,max-page-size=16384,-z,common-page-size=16384 \
 -o "$out/pkg/lib/arm64-v8a/libdmgx_sfaudio_qa.so"
"$llvm/llvm-readelf" -d "$out/pkg/lib/arm64-v8a/libdmgx_sfaudio_qa.so" | tee "$out/dynamic.txt"
grep -F '[libopenal.so]' "$out/dynamic.txt"
! grep -F '[libc++_shared.so]' "$out/dynamic.txt"
python3 - "$out/pkg/lib/arm64-v8a" <<'PY'
import pathlib,struct,hashlib,sys
for path in sorted(pathlib.Path(sys.argv[1]).glob('*.so')):
 b=path.read_bytes();assert b[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',b,18)[0]==183
 off=struct.unpack_from('<Q',b,32)[0];size,num=struct.unpack_from('<HH',b,54)
 ph=[struct.unpack_from('<IIQQQQQQ',b,off+i*size) for i in range(num)]
 assert all(x[-1]>=16384 for x in ph if x[0]==1)
 relro=[x[3]+x[6] for x in ph if x[0]==0x6474e552];assert relro and all(x%16384==0 for x in relro)
 print("PASS ARM64 16KiB LOAD and RELRO",path.name,hashlib.sha256(b).hexdigest())
PY
# Create a deterministic calibration pulse rather than reusing any recording.
python3 - "$out/assets/pulse.wav" <<'PY'
import struct,wave,sys
samples=[7000 if i%1600<120 else -7000 if i%1600<240 else 0 for i in range(44100)]
with wave.open(sys.argv[1],"wb") as w:
 w.setparams((1,2,44100,len(samples),"NONE","not compressed"));w.writeframes(struct.pack("<"+"h"*len(samples),*samples))
PY
ffmpeg -hide_banner -loglevel error -y -i "$out/assets/pulse.wav" -c:a flac "$out/assets/pulse.flac"
ffmpeg -hide_banner -loglevel error -y -i "$out/assets/pulse.wav" -c:a libvorbis -q:a 5 "$out/assets/pulse.ogg"
ffmpeg -hide_banner -loglevel error -y -i "$out/assets/pulse.wav" -c:a libmp3lame -b:a 128k "$out/assets/pulse.mp3"
mkdir -p "$out/assets/licenses"
cp "$ogg/COPYING" "$out/assets/licenses/Ogg-COPYING.txt"
cp "$vorbis/COPYING" "$out/assets/licenses/Vorbis-COPYING.txt"
cp "$flac/COPYING.Xiph" "$out/assets/licenses/FLAC-COPYING-Xiph.txt"
cp "$openal/openal-source/COPYING" "$out/assets/licenses/OpenAL-COPYING.txt"
cp "$openal/android-soname.patch" "$out/assets/licenses/"
cp "$out/flac-version-metadata.patch" "$out/assets/licenses/"
cp "$android/LICENSE" "$out/assets/licenses/Android-upstream-LICENSE.txt"
printf '%s\n' 'Synthetic QA only; pinned source branches and source recipe at qa/sfaudio_android; no release APK.' > "$out/assets/licenses/source-note.txt"
jar="$sdk/platforms/android-36/android.jar";bt="$sdk/build-tools/36.0.0"
javac -source 8 -target 8 -bootclasspath "$jar" -d "$out/classes" "$here/MainActivity.java"
"$bt/d8" --lib "$jar" --min-api 28 --output "$out/dex" "$out/classes/io/github/ogc52hz/sfaudioqa/"*.class
cp "$out/dex/classes.dex" "$out/pkg/"
"$bt/aapt" package -f -M "$here/AndroidManifest.xml" -I "$jar" -A "$out/assets" -F "$out/unsigned.apk"
(cd "$out/pkg" && zip -q -r "$out/unsigned.apk" classes.dex lib)
"$bt/zipalign" -f -P 16 4 "$out/unsigned.apk" "$out/aligned.apk"
keytool -genkeypair -keyalg RSA -keysize 2048 -validity 7 -alias synthetic -keystore "$out/synthetic.jks" -storepass synthetic-test-only -keypass synthetic-test-only -dname 'CN=Disposable sfAudio QA' >/dev/null
"$bt/apksigner" sign --ks "$out/synthetic.jks" --ks-pass pass:synthetic-test-only --key-pass pass:synthetic-test-only --out "$out/synthetic.apk" "$out/aligned.apk"
"$bt/apksigner" verify --verbose "$out/synthetic.apk"
"$bt/zipalign" -c -P 16 4 "$out/synthetic.apk"
"$bt/aapt" dump badging "$out/synthetic.apk"
sha256sum "$out/synthetic.apk"
