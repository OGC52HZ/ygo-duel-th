#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Bounded source build and link witness; no Git repository/transport activity.
set -euo pipefail
src="$(realpath "$1")";sdk="$2";openssl="$(realpath "$3")";out="$(realpath -m "$4")"
ndk="$sdk/ndk/28.2.13676358"
llvm="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin"
sysroot="$ndk/toolchains/llvm/prebuilt/linux-x86_64/sysroot"
[[ "$(git -C "$src" rev-parse HEAD)" == "22ebbe6b04048de51b74d4735de48503f9f3a7b6" ]]
grep -Eq '^#define LIBGIT2_VERSION[[:space:]]+"1\.9\.8"' "$src/include/git2/version.h"
grep -Eq '^#define LIBGIT2_VERSION_PRERELEASE[[:space:]]+NULL' "$src/include/git2/version.h"
test -x "$llvm/aarch64-linux-android28-clang"
test -f "$openssl/lib/libssl.a";test -f "$openssl/lib/libcrypto.a"
mkdir -p "$out/build" "$out/prefix" "$out/evidence"
# SSH deliberately disabled in this isolated build: no claim of production parity.
cmake -S "$src" -B "$out/build" -G Ninja \
 -DCMAKE_TOOLCHAIN_FILE="$ndk/build/cmake/android.toolchain.cmake" -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-28 \
 -DCMAKE_BUILD_TYPE=Release -DCMAKE_POSITION_INDEPENDENT_CODE=ON -DCMAKE_INSTALL_PREFIX="$out/prefix" -DCMAKE_INSTALL_LIBDIR=lib \
 -DBUILD_SHARED_LIBS=OFF -DBUILD_TESTS=OFF -DBUILD_CLI=OFF -DBUILD_EXAMPLES=OFF \
 -DUSE_HTTPS=OpenSSL -DUSE_SSH=OFF -DUSE_NTLMCLIENT=OFF -DUSE_ICONV=OFF -DUSE_HTTP_PARSER=builtin \
 -DOPENSSL_ROOT_DIR="$openssl" -DOPENSSL_USE_STATIC_LIBS=TRUE \
 -DOPENSSL_INCLUDE_DIR="$openssl/include" -DOPENSSL_SSL_LIBRARY="$openssl/lib/libssl.a" -DOPENSSL_CRYPTO_LIBRARY="$openssl/lib/libcrypto.a" \
 -DUSE_BUNDLED_ZLIB=OFF -DZLIB_INCLUDE_DIR="$sysroot/usr/include" -DZLIB_LIBRARY="$sysroot/usr/lib/aarch64-linux-android/28/libz.so"
cmake --build "$out/build" --parallel 2
cmake --install "$out/build"
lib="$out/prefix/lib/libgit2.a";test -f "$lib"
grep -E '^#define LIBGIT2_VERSION[[:space:]]' "$out/prefix/include/git2/version.h" | tee "$out/evidence/version.txt"
grep -E '^(USE_HTTPS|USE_SSH|OPENSSL_SSL_LIBRARY|OPENSSL_CRYPTO_LIBRARY|USE_BUNDLED_ZLIB|ZLIB_LIBRARY):' "$out/build/CMakeCache.txt" | tee "$out/evidence/configuration.txt"
grep -Eq '^USE_HTTPS:STRING=OpenSSL' "$out/build/CMakeCache.txt"
grep -Eq '^USE_SSH:STRING=OFF' "$out/build/CMakeCache.txt"
sha256sum "$src/COPYING" "$lib" "$openssl/lib/libssl.a" "$openssl/lib/libcrypto.a" | tee "$out/evidence/identities.txt"
"$llvm/llvm-readelf" -h "$lib" > "$out/evidence/libgit2-headers.txt"
python3 - "$out/evidence/libgit2-headers.txt" <<'PY'
import pathlib,re,sys
s=pathlib.Path(sys.argv[1]).read_text();m=re.findall(r'Machine:\s+([^\n]+)',s)
assert m and all("AArch64" in x for x in m);print("PASS ARM64 libgit2 archive objects",len(m))
PY
cat > "$out/witness.c" <<'EOF'
#include <git2.h>
int gto_git2_link_witness(void) {
    int a=0,b=0,c=0;
    if(git_libgit2_init()<0)return 0;
    int ok=git_libgit2_version(&a,&b,&c)==0 && a==1 && b==9 && c==8;
    git_libgit2_shutdown();return ok;
}
EOF
"$llvm/aarch64-linux-android28-clang" -shared -fPIC -Wl,--no-undefined -Wl,-z,max-page-size=16384 \
 -I"$out/prefix/include" "$out/witness.c" "$lib" "$openssl/lib/libssl.a" "$openssl/lib/libcrypto.a" -lz -ldl -lm -o "$out/isolated-libgit2-witness.so"
"$llvm/llvm-readelf" -h -l -d "$out/isolated-libgit2-witness.so" > "$out/evidence/witness-elf.txt"
"$llvm/llvm-nm" --defined-only "$out/isolated-libgit2-witness.so" | grep -F gto_git2_link_witness > "$out/evidence/witness-symbol.txt"
python3 - "$out/evidence/witness-elf.txt" <<'PY'
import pathlib,sys
s=pathlib.Path(sys.argv[1]).read_text();assert "AArch64" in s
loads=[int(x.split()[-1],16) for x in s.splitlines() if x.lstrip().startswith("LOAD ")]
assert loads and all(x>=16384 for x in loads),loads
print("PASS isolated Android API28 libgit2+OpenSSL link and 16KiB ELF loads",loads)
PY
echo 'PASS isolated libgit2 source build; no runtime, network operation, app integration, SSH or binary distribution'
