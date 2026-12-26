#!/usr/bin/env bash
set -euo pipefail
[[ $# == 4 ]] || { echo "usage: $0 <freetype> <libevent> <sdk> <out>" >&2;exit 2; }
ft="$(realpath "$1")";event="$(realpath "$2")";sdk="$(realpath "$3")";out="$(realpath -m "$4")";here="$(cd "$(dirname "$0")" && pwd)"
test "$(git -C "$ft" rev-parse HEAD)" = fbbcf50367403a6316a013b51690071198962920
test "$(git -C "$event" rev-parse HEAD)" = 4c908dde58ef780eeefcc9df4db3063ca62ea862
mkdir -p "$out"/{pkg/lib/arm64-v8a,assets/licenses,classes,dex,static,font-src}
ndk="$sdk/ndk/28.2.13676358";llvm="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin"
opts=(-G Ninja "-DCMAKE_TOOLCHAIN_FILE=$ndk/build/cmake/android.toolchain.cmake" -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-28 -DANDROID_STL=c++_static -DANDROID_SUPPORT_FLEXIBLE_PAGE_SIZES=ON -DCMAKE_BUILD_TYPE=Release -DCMAKE_POSITION_INDEPENDENT_CODE=ON -DBUILD_SHARED_LIBS=OFF)
cmake -S "$ft" -B "$out/ft-build" "${opts[@]}" -DCMAKE_DISABLE_FIND_PACKAGE_ZLIB=TRUE -DCMAKE_DISABLE_FIND_PACKAGE_PNG=TRUE -DCMAKE_DISABLE_FIND_PACKAGE_BZip2=TRUE -DCMAKE_DISABLE_FIND_PACKAGE_HarfBuzz=TRUE -DFT_WITH_ZLIB=OFF -DFT_WITH_PNG=OFF -DFT_WITH_BZIP2=OFF -DFT_WITH_HARFBUZZ=OFF
cmake --build "$out/ft-build" --target freetype -j2
# Android Bionic implements POSIX threads in libc, not a separate libpthread.
# The generic CMake FindThreads test failed on this NDK; establish actual
# required linkage with a cross-compiled independent probe before setting it.
cat > "$out/pthread-probe.c" <<'C'
#include <pthread.h>
static pthread_mutex_t mutex = PTHREAD_MUTEX_INITIALIZER;
static void *worker(void *unused) {
    (void)unused;
    pthread_mutex_lock(&mutex);
    pthread_mutex_unlock(&mutex);
    return 0;
}
int main(void) {
    pthread_t t;
    if (pthread_create(&t, 0, worker, 0)) return 1;
    return pthread_join(t, 0);
}
C
"$llvm/aarch64-linux-android28-clang" -std=c11 "$out/pthread-probe.c" -Wl,--no-undefined -o "$out/pthread-probe"
"$llvm/llvm-readelf" -d "$out/pthread-probe" | grep -F 'Shared library: [libc.so]'
"$llvm/llvm-readelf" --dyn-syms "$out/pthread-probe" | grep -E 'pthread_create|pthread_join|pthread_mutex_(lock|unlock)'
echo 'PASS NDK28 ARM64 API28 libc pthread link probe; runtime still requires JNI event QA'
cmake -S "$event" -B "$out/event-build" "${opts[@]}" -DCMAKE_HAVE_LIBC_PTHREAD=1 -DEVENT__LIBRARY_TYPE=STATIC -DEVENT__DISABLE_OPENSSL=ON -DEVENT__DISABLE_TESTS=ON -DEVENT__DISABLE_REGRESS=ON -DEVENT__DISABLE_BENCHMARK=ON -DEVENT__DISABLE_SAMPLES=ON -DEVENT__DISABLE_THREAD_SUPPORT=OFF
cmake --build "$out/event-build" --target event_core_static event_pthreads_static -j2
ftlib="$(find "$out/ft-build" -name libfreetype.a -type f -print -quit)"
corelib="$(find "$out/event-build" -name libevent_core.a -type f -print -quit)"
pthreadlib="$(find "$out/event-build" -name libevent_pthreads.a -type f -print -quit)"
test -n "$ftlib" && test -n "$corelib" && test -n "$pthreadlib"
cp "$ftlib" "$out/static/libft2.a";cp "$corelib" "$pthreadlib" "$out/static/"
sha256sum "$out/static/"*.a
"$llvm/aarch64-linux-android28-clang" -std=c11 -shared -O2 -fPIC "$here/smoke.c" \
 -I "$out/ft-build/include" -I "$ft/include" -I "$out/event-build/include" -I "$event/include" \
 -Wl,--start-group "$out/static/libft2.a" "$out/static/libevent_core.a" "$out/static/libevent_pthreads.a" -Wl,--end-group \
 -llog -lm -ldl -pthread -Wl,--no-undefined,--exclude-libs,ALL,-z,max-page-size=16384,-z,common-page-size=16384 -o "$out/pkg/lib/arm64-v8a/libdmgx_ftevent_qa.so"
python3 - "$out/pkg/lib/arm64-v8a/libdmgx_ftevent_qa.so" <<'PY'
import hashlib,pathlib,struct,sys
p=pathlib.Path(sys.argv[1]);b=p.read_bytes();assert b[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',b,18)[0]==183
off=struct.unpack_from('<Q',b,32)[0];size,num=struct.unpack_from('<HH',b,54)
ph=[struct.unpack_from('<IIQQQQQQ',b,off+i*size) for i in range(num)]
assert all(x[-1]>=16384 for x in ph if x[0]==1)
relro=[x[3]+x[6] for x in ph if x[0]==0x6474e552];assert relro and all(x%16384==0 for x in relro)
print("PASS ARM64 16KiB LOAD/RELRO",hashlib.sha256(b).hexdigest())
PY
curl --fail --retry 4 --location https://deb.debian.org/debian/pool/main/f/fonts-noto/fonts-noto-core_20201225-2_all.deb -o "$out/noto.deb"
echo "97978d09b68445fcf85342b106cd2e812d7813e3d5626f9884a5f344c3a55973  $out/noto.deb" | sha256sum -c -
dpkg-deb --fsys-tarfile "$out/noto.deb" | tar -x -C "$out/font-src" ./usr/share/fonts/truetype/noto/NotoSans-Regular.ttf ./usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf ./usr/share/doc/fonts-noto-core/copyright
cp "$out/font-src/usr/share/fonts/truetype/noto/NotoSans-Regular.ttf" "$out/assets/latin.ttf"
cp "$out/font-src/usr/share/fonts/truetype/noto/NotoSansThai-Regular.ttf" "$out/assets/thai.ttf"
cp "$out/font-src/usr/share/doc/fonts-noto-core/copyright" "$out/assets/licenses/Noto-OFL.txt"
cp "$ft/docs/FTL.TXT" "$out/assets/licenses/FreeType-FTL.txt"
cp "$event/LICENSE" "$out/assets/licenses/libevent-LICENSE.txt"
jar="$sdk/platforms/android-36/android.jar";bt="$sdk/build-tools/36.0.0"
javac -source 8 -target 8 -bootclasspath "$jar" -d "$out/classes" "$here/MainActivity.java"
"$bt/d8" --lib "$jar" --min-api 28 --output "$out/dex" "$out/classes/io/github/ogc52hz/fteventqa/"*.class
cp "$out/dex/classes.dex" "$out/pkg/"
"$bt/aapt" package -f -M "$here/AndroidManifest.xml" -I "$jar" -A "$out/assets" -F "$out/unsigned.apk"
(cd "$out/pkg" && zip -q -r "$out/unsigned.apk" classes.dex lib)
"$bt/zipalign" -f -P 16 4 "$out/unsigned.apk" "$out/aligned.apk"
keytool -genkeypair -keyalg RSA -keysize 2048 -validity 7 -alias synthetic -keystore "$out/synthetic.jks" -storepass synthetic-test-only -keypass synthetic-test-only -dname 'CN=Disposable font event QA' >/dev/null
"$bt/apksigner" sign --ks "$out/synthetic.jks" --ks-pass pass:synthetic-test-only --key-pass pass:synthetic-test-only --out "$out/synthetic.apk" "$out/aligned.apk"
"$bt/apksigner" verify --verbose "$out/synthetic.apk"
"$bt/zipalign" -c -P 16 4 "$out/synthetic.apk"
"$bt/aapt" dump badging "$out/synthetic.apk"
sha256sum "$out/synthetic.apk"
