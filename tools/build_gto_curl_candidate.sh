#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Isolated source compile/link QA only; no app wiring, network operation or binary output distribution.
set -euo pipefail
archive="$(realpath "$1")"
sdk="$2"
openssl="$(realpath "$3")"
out="$(realpath -m "$4")"
ndk="$sdk/ndk/28.2.13676358"
llvm="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin"
sysroot="$ndk/toolchains/llvm/prebuilt/linux-x86_64/sysroot"
# Official release tarball, verified locally using the release signature and author fingerprint.
echo "fc2186817a3966cc99567da5d7284bcd5ed0538d654a634f666ebeeeebe4b174  $archive" | sha256sum -c -
mkdir -p "$out/source"
tar -xJf "$archive" -C "$out/source"
src="$out/source/curl-8.24.0"
grep -Eq '^#define LIBCURL_VERSION[[:space:]]+"8\.24\.0"' "$src/include/curl/curlver.h"
test -x "$llvm/aarch64-linux-android28-clang"
test -f "$openssl/lib/libssl.a"
test -f "$openssl/lib/libcrypto.a"
grep -Eq 'OPENSSL_VERSION_MAJOR[[:space:]]+3' "$openssl/include/openssl/opensslv.h"
grep -Eq 'OPENSSL_VERSION_MINOR[[:space:]]+5' "$openssl/include/openssl/opensslv.h"
grep -Eq 'OPENSSL_VERSION_PATCH[[:space:]]+10' "$openssl/include/openssl/opensslv.h"
mkdir -p "$out/build" "$out/prefix" "$out/evidence"
# Explicitly bounded dependency subset. These choices are not a production protocol/feature decision.
cmake -S "$src" -B "$out/build" -G Ninja \
 -DCMAKE_TOOLCHAIN_FILE="$ndk/build/cmake/android.toolchain.cmake" -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-28 \
 -DCMAKE_BUILD_TYPE=Release -DCMAKE_POSITION_INDEPENDENT_CODE=ON -DCMAKE_INSTALL_PREFIX="$out/prefix" -DCMAKE_INSTALL_LIBDIR=lib \
 -DBUILD_CURL_EXE=OFF -DBUILD_SHARED_LIBS=OFF -DBUILD_STATIC_LIBS=ON -DBUILD_TESTING=OFF -DBUILD_EXAMPLES=OFF \
 -DBUILD_LIBCURL_DOCS=OFF -DBUILD_MISC_DOCS=OFF \
 -DCURL_USE_OPENSSL=ON -DOPENSSL_ROOT_DIR="$openssl" -DOPENSSL_USE_STATIC_LIBS=TRUE \
 -DOPENSSL_INCLUDE_DIR="$openssl/include" -DOPENSSL_SSL_LIBRARY="$openssl/lib/libssl.a" -DOPENSSL_CRYPTO_LIBRARY="$openssl/lib/libcrypto.a" \
 -DCURL_ZLIB=ON -DZLIB_INCLUDE_DIR="$sysroot/usr/include" -DZLIB_LIBRARY="$sysroot/usr/lib/aarch64-linux-android/28/libz.so" \
 -DCURL_BROTLI=OFF -DCURL_ZSTD=OFF -DUSE_NGHTTP2=OFF -DCURL_USE_LIBPSL=OFF -DCURL_USE_LIBSSH2=OFF -DCURL_USE_GSSAPI=OFF
cmake --build "$out/build" --parallel 2
cmake --install "$out/build"
lib="$out/prefix/lib/libcurl.a"
test -f "$lib"
grep -E '^#define LIBCURL_VERSION ' "$out/prefix/include/curl/curlver.h" | tee "$out/evidence/version.txt"
grep -Eq '^#define LIBCURL_VERSION[[:space:]]+"8\.24\.0"' "$out/prefix/include/curl/curlver.h"
grep -E '^(CURL_USE_OPENSSL|OPENSSL_SSL_LIBRARY|OPENSSL_CRYPTO_LIBRARY|CURL_ZLIB|ZLIB_LIBRARY|CURL_USE_LIBSSH2|USE_NGHTTP2|CURL_USE_LIBPSL):' "$out/build/CMakeCache.txt" | tee "$out/evidence/configure-options.txt"
grep -F "OPENSSL_SSL_LIBRARY:FILEPATH=$openssl/lib/libssl.a" "$out/build/CMakeCache.txt" || grep -F "OPENSSL_SSL_LIBRARY:UNINITIALIZED=$openssl/lib/libssl.a" "$out/build/CMakeCache.txt"
grep -Eq '^CURL_USE_OPENSSL:BOOL=ON' "$out/build/CMakeCache.txt"
sha256sum "$archive" "$src/COPYING" "$lib" "$openssl/lib/libssl.a" "$openssl/lib/libcrypto.a" | tee "$out/evidence/identities.txt"
"$llvm/llvm-readelf" -h "$lib" > "$out/evidence/libcurl-headers.txt"
python3 - "$out/evidence/libcurl-headers.txt" <<'PY'
import pathlib,re,sys
s=pathlib.Path(sys.argv[1]).read_text()
m=re.findall(r'Machine:\s+([^\n]+)',s)
assert m and all("AArch64" in x for x in m)
print("PASS ARM64 curl archive objects",len(m))
PY
# Link only; no call to curl_easy_perform or any network operation.
cat > "$out/witness.c" <<'EOF'
#include <curl/curl.h>
int gto_curl_link_witness(void) {
    if(curl_global_init(CURL_GLOBAL_DEFAULT)!=CURLE_OK) return 0;
    CURL *c=curl_easy_init();
    int ok=c!=0 && curl_version_info(CURLVERSION_NOW)!=0;
    curl_easy_cleanup(c);curl_global_cleanup();return ok;
}
EOF
"$llvm/aarch64-linux-android28-clang" -shared -fPIC -Wl,--no-undefined -Wl,-z,max-page-size=16384 \
 -I"$out/prefix/include" "$out/witness.c" "$lib" "$openssl/lib/libssl.a" "$openssl/lib/libcrypto.a" -lz -ldl -lm -o "$out/isolated-curl-witness.so"
"$llvm/llvm-readelf" -h -l -d "$out/isolated-curl-witness.so" > "$out/evidence/witness-elf.txt"
"$llvm/llvm-nm" --defined-only "$out/isolated-curl-witness.so" | grep -F gto_curl_link_witness > "$out/evidence/witness-symbol.txt"
python3 - "$out/evidence/witness-elf.txt" <<'PY'
import pathlib,sys
s=pathlib.Path(sys.argv[1]).read_text()
assert "AArch64" in s
loads=[int(x.split()[-1],16) for x in s.splitlines() if x.lstrip().startswith("LOAD ")]
assert loads and all(x>=16384 for x in loads),loads
print("PASS isolated Android API28 curl+OpenSSL link and 16KiB ELF loads",loads)
PY
echo 'PASS isolated curl source build with pinned OpenSSL, link-only, no runtime, no client integration'
