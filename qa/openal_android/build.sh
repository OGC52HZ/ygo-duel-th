#!/usr/bin/env bash
# Build source-pinned OpenAL shared library and disposable synthetic JNI test.
# No full game APK, user assets or downloaded music involved.
set -euo pipefail
[[ $# == 3 ]] || { echo "usage: $0 <OpenAL clean pinned checkout> <Android SDK> <output>" >&2; exit 2; }
source="$(realpath "$1")"; sdk="$(realpath "$2")"; out="$(realpath -m "$3")"
here="$(cd "$(dirname "$0")" && pwd)"
pin=f5e0eef34db3a3ab94b61a2f99f84f078ba947e7
[[ "$(git -C "$source" rev-parse HEAD)" == "$pin" ]]
[[ -z "$(git -C "$source" status --porcelain)" ]]
mkdir -p "$out"
# Build a local source copy, preserving the clean checked-out reference.
cp -a "$source" "$out/openal-source"
source="$out/openal-source"
# Android must resolve the exact .so basename from the APK. Remove desktop
# versioned filename/SONAME metadata only in this Android test build.
python3 - "$source/CMakeLists.txt" <<'PY'
import pathlib, sys
p=pathlib.Path(sys.argv[1]); s=p.read_text()
old='''SET_TARGET_PROPERTIES(${IMPL_TARGET} PROPERTIES OUTPUT_NAME ${LIBNAME}
    VERSION ${LIB_VERSION}
    SOVERSION ${LIB_MAJOR_VERSION}
)'''
new='''IF(ANDROID)
    SET_TARGET_PROPERTIES(${IMPL_TARGET} PROPERTIES OUTPUT_NAME ${LIBNAME})
ELSE()
''' + old + '''
ENDIF()'''
assert s.count(old)==1
p.write_text(s.replace(old,new,1))
PY
git -C "$source" diff --check
git -C "$source" diff -- CMakeLists.txt > "$out/android-soname.patch"
ndk="$sdk/ndk/28.2.13676358"
llvm="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin"
sysroot="$ndk/toolchains/llvm/prebuilt/linux-x86_64/sysroot"
jar="$sdk/platforms/android-36/android.jar"; bt="$sdk/build-tools/36.0.0"
cmake -S "$source" -B "$out/openal-build" -G Ninja \
 -DCMAKE_TOOLCHAIN_FILE="$ndk/build/cmake/android.toolchain.cmake" \
 -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-28 -DANDROID_STL=c++_static \
 -DCMAKE_BUILD_TYPE=Release -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON \
 '-DCMAKE_SHARED_LINKER_FLAGS=-Wl,-z,max-page-size=16384,-z,common-page-size=16384' \
 -DLIBTYPE=SHARED -DALSOFT_UTILS=OFF -DALSOFT_EXAMPLES=OFF -DALSOFT_TESTS=OFF \
 -DALSOFT_CONFIG=OFF -DALSOFT_BACKEND_WAVE=OFF -DALSOFT_REQUIRE_OPENSL=ON \
 -DOPENSL_INCLUDE_DIR="$sysroot/usr/include" -DOPENSL_ANDROID_INCLUDE_DIR="$sysroot/usr/include" \
 -DOPENSL_LIBRARY="$sysroot/usr/lib/aarch64-linux-android/28/libOpenSLES.so"
cmake --build "$out/openal-build" --target OpenAL -j 2
mkdir -p "$out/pkg/lib/arm64-v8a" "$out/pkg/dex" "$out/classes" "$out/licenses"
cp "$out/openal-build/libopenal.so" "$out/pkg/lib/arm64-v8a/"
lib="$out/pkg/lib/arm64-v8a/libopenal.so"
"$llvm/llvm-readelf" -d "$lib" | tee "$out/openal-dynamic.txt"
grep -F '[libopenal.so]' "$out/openal-dynamic.txt"
grep -F '[libOpenSLES.so]' "$out/openal-dynamic.txt"
! grep -F '[libc++_shared.so]' "$out/openal-dynamic.txt"
"$llvm/aarch64-linux-android28-clang" -shared -fPIC -O2 "$here/smoke.c" \
 -I "$source/include" -L "$out/pkg/lib/arm64-v8a" -lopenal -llog \
 -Wl,-z,max-page-size=16384,-z,common-page-size=16384 \
 -o "$out/pkg/lib/arm64-v8a/libdmgx_openal_qa.so"
"$llvm/llvm-readelf" -d "$out/pkg/lib/arm64-v8a/libdmgx_openal_qa.so" | tee "$out/qa-dynamic.txt"
grep -F '[libopenal.so]' "$out/qa-dynamic.txt"
python3 - "$out/pkg/lib/arm64-v8a" <<'PY'
import pathlib, struct, hashlib, sys
for p in sorted(pathlib.Path(sys.argv[1]).glob('*.so')):
    b=p.read_bytes()
    assert b[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',b,18)[0]==183
    off=struct.unpack_from('<Q',b,32)[0]; size,num=struct.unpack_from('<HH',b,54)
    ph=[struct.unpack_from('<IIQQQQQQ',b,off+i*size) for i in range(num)]
    assert all(x[-1]>=16384 for x in ph if x[0]==1)
    relro=[x[3]+x[6] for x in ph if x[0]==0x6474e552]
    assert relro and all(end%16384==0 for end in relro)
    print('PASS ARM64 16KiB alignment + RELRO', p.name, hashlib.sha256(b).hexdigest())
PY
javac -source 8 -target 8 -bootclasspath "$jar" -d "$out/classes" "$here/MainActivity.java"
"$bt/d8" --lib "$jar" --min-api 28 --output "$out/pkg/dex" "$out/classes/io/github/ogc52hz/audioqa/MainActivity.class"
mv "$out/pkg/dex/classes.dex" "$out/pkg/classes.dex"
cp "$source/COPYING" "$out/licenses/OpenAL-COPYING.txt"
printf 'OpenAL Soft version 1.20.1 source %s\nhttps://github.com/kcat/openal-soft/tree/%s\nLocal Android packaging-only change: android-soname.patch\n' "$pin" "$pin" > "$out/licenses/OpenAL-source.txt"
cp "$out/android-soname.patch" "$out/licenses/"
"$bt/aapt" package -f -M "$here/AndroidManifest.xml" -I "$jar" -A "$out/licenses" -F "$out/unsigned.apk"
(cd "$out/pkg" && zip -q -r "$out/unsigned.apk" classes.dex lib)
"$bt/zipalign" -f -P 16 4 "$out/unsigned.apk" "$out/aligned.apk"
keytool -genkeypair -keyalg RSA -keysize 2048 -validity 7 -alias synthetic -keystore "$out/synthetic.jks" -storepass synthetic-test-only -keypass synthetic-test-only -dname 'CN=Disposable audio QA' >/dev/null
"$bt/apksigner" sign --ks "$out/synthetic.jks" --ks-pass pass:synthetic-test-only --key-pass pass:synthetic-test-only --out "$out/synthetic.apk" "$out/aligned.apk"
"$bt/apksigner" verify --verbose "$out/synthetic.apk"
"$bt/zipalign" -c -P 16 4 "$out/synthetic.apk"
"$bt/aapt" dump badging "$out/synthetic.apk"
sha256sum "$out/synthetic.apk"
