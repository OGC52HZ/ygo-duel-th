#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Isolated source build and link-only witness. No live SSH/Git/server traffic.
set -euo pipefail
sdk="$(realpath "$1")"; openssl="$(realpath "$2")"; git2="$(realpath "$3")"; out="$(realpath -m "$4")"
ndk="$sdk/ndk/28.2.13676358"
llvm="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin"
sysroot="$ndk/toolchains/llvm/prebuilt/linux-x86_64/sysroot"
test -x "$llvm/aarch64-linux-android28-clang"
test -f "$openssl/lib/libssl.a"; test -f "$openssl/lib/libcrypto.a"
[[ "$(git -C "$git2" rev-parse HEAD)" == 22ebbe6b04048de51b74d4735de48503f9f3a7b6 ]]
mkdir -p "$out/download" "$out/evidence" "$out/ssh-prefix" "$out/git-prefix" "$out/empty-pkgconfig"
(
 cd "$out/download"
 base=https://deb.debian.org/debian/pool/main/libs/libssh2
 for fn in libssh2_1.11.1-6.dsc libssh2_1.11.1.orig.tar.gz libssh2_1.11.1.orig.tar.gz.asc libssh2_1.11.1-6.debian.tar.xz; do
  curl --fail --location --retry 2 --connect-timeout 30 --output "$fn" "$base/$fn"
 done
 cat > SHA256SUMS <<'EOF'
74a21ac2c6fd1ad234f8c9f7313649ceb7edd3e9ea8e35bcec9aa71f04e44d23  libssh2_1.11.1-6.dsc
d9ec76cbe34db98eec3539fe2c899d26b0c837cb3eb466a56b0f109cabf658f7  libssh2_1.11.1.orig.tar.gz
f5618c9356a1d5a8059d6cf64015d86547f06b2b8b1f542fbbaf381a736c8075  libssh2_1.11.1.orig.tar.gz.asc
458237338c295ff7679bc76b00a82ae2c2501e647d107166f9e3fafbb6dd388a  libssh2_1.11.1-6.debian.tar.xz
EOF
 sha256sum -c SHA256SUMS | tee "$out/evidence/source-sha-check.txt"
 # Standard Debian source extraction applies its reviewed patch series. Record
 # signature-verification warnings separately; do not claim PGP validation.
 dpkg-source -x libssh2_1.11.1-6.dsc source > "$out/evidence/extraction.txt" 2>&1
)
src="$out/download/source"
sha256sum "$src/COPYING" "$src/debian/copyright" > "$out/evidence/notices.txt"
common=(-G Ninja -DCMAKE_TOOLCHAIN_FILE="$ndk/build/cmake/android.toolchain.cmake" -DANDROID_ABI=arm64-v8a -DANDROID_PLATFORM=android-28 -DCMAKE_BUILD_TYPE=Release -DCMAKE_POSITION_INDEPENDENT_CODE=ON -DCMAKE_INSTALL_LIBDIR=lib)
ssl=(-DOPENSSL_ROOT_DIR="$openssl" -DOPENSSL_USE_STATIC_LIBS=TRUE -DOPENSSL_INCLUDE_DIR="$openssl/include" -DOPENSSL_SSL_LIBRARY="$openssl/lib/libssl.a" -DOPENSSL_CRYPTO_LIBRARY="$openssl/lib/libcrypto.a")
zlib=(-DZLIB_INCLUDE_DIR="$sysroot/usr/include" -DZLIB_LIBRARY="$sysroot/usr/lib/aarch64-linux-android/28/libz.so")
cmake -S "$src" -B "$out/ssh-build" "${common[@]}" "${ssl[@]}" "${zlib[@]}" \
 -DCMAKE_INSTALL_PREFIX="$out/ssh-prefix" -DBUILD_STATIC_LIBS=ON -DBUILD_SHARED_LIBS=OFF -DBUILD_EXAMPLES=OFF -DBUILD_TESTING=OFF -DCRYPTO_BACKEND=OpenSSL
cmake --build "$out/ssh-build" --parallel 2
cmake --install "$out/ssh-build"
ssh="$out/ssh-prefix/lib/libssh2.a"
test -f "$ssh"
grep -E '^#define LIBSSH2_VERSION[[:space:]]+"1\.11\.1"' "$out/ssh-prefix/include/libssh2.h"
# Do not pick host pkg-config packages in the Android cross compilation.
export PKG_CONFIG_PATH=
export PKG_CONFIG_LIBDIR="$out/empty-pkgconfig"
cmake -S "$git2" -B "$out/git-build" "${common[@]}" "${ssl[@]}" "${zlib[@]}" \
 -DCMAKE_INSTALL_PREFIX="$out/git-prefix" -DBUILD_SHARED_LIBS=OFF -DBUILD_TESTS=OFF -DBUILD_CLI=OFF -DBUILD_EXAMPLES=OFF \
 -DUSE_HTTPS=OpenSSL -DUSE_SSH=libssh2 -DUSE_NTLMCLIENT=OFF -DUSE_ICONV=OFF -DUSE_HTTP_PARSER=builtin -DUSE_BUNDLED_ZLIB=OFF \
 -DLIBSSH2_INCLUDE_DIR:PATH="$out/ssh-prefix/include" -DLIBSSH2_LIBRARY:FILEPATH="$ssh" \
 -DCMAKE_REQUIRED_LIBRARIES="$openssl/lib/libssl.a;$openssl/lib/libcrypto.a;$sysroot/usr/lib/aarch64-linux-android/28/libz.so;dl;m"
cmake --build "$out/git-build" --parallel 2
cmake --install "$out/git-build"
gitlib="$out/git-prefix/lib/libgit2.a"
test -f "$gitlib"
grep -Eq '^USE_SSH:STRING=libssh2' "$out/git-build/CMakeCache.txt"
grep -F "LIBSSH2_LIBRARY:FILEPATH=$ssh" "$out/git-build/CMakeCache.txt"
grep -E '^(USE_HTTPS|USE_SSH|LIBSSH2_LIBRARY|LIBSSH2_INCLUDE_DIR|OPENSSL_SSL_LIBRARY|OPENSSL_CRYPTO_LIBRARY):' "$out/git-build/CMakeCache.txt" > "$out/evidence/git-config.txt"
grep -E '^(CRYPTO_BACKEND|BUILD_STATIC_LIBS|BUILD_SHARED_LIBS|OPENSSL_CRYPTO_LIBRARY):' "$out/ssh-build/CMakeCache.txt" > "$out/evidence/ssh-config.txt"
sha256sum "$ssh" "$gitlib" "$openssl/lib/libssl.a" "$openssl/lib/libcrypto.a" > "$out/evidence/native-sha.txt"
for pair in "ssh:$ssh" "git:$gitlib"; do
 "$llvm/llvm-readelf" -h "${pair#*:}" > "$out/evidence/${pair%%:*}-headers.txt"
done
# Link ordinary initialization and libgit2 public feature reporting only. A link
# alone is not evidence that the witness ran or connected to an SSH server.
cat > "$out/witness.c" <<'EOF'
#include <git2.h>
#include <libssh2.h>
int gto_ssh_transport_link_witness(void) {
    if(libssh2_init(0) != 0) return 0;
    if(git_libgit2_init() < 0) { libssh2_exit(); return 0; }
    int ok = (git_libgit2_features() & GIT_FEATURE_SSH) != 0;
    git_libgit2_shutdown();
    libssh2_exit();
    return ok;
}
EOF
"$llvm/aarch64-linux-android28-clang" -shared -fPIC -Wl,--no-undefined -Wl,-z,max-page-size=16384 \
 -I"$out/git-prefix/include" -I"$out/ssh-prefix/include" "$out/witness.c" "$gitlib" "$ssh" "$openssl/lib/libssl.a" "$openssl/lib/libcrypto.a" -lz -ldl -lm -o "$out/isolated-link-witness.so"
"$llvm/llvm-readelf" -h -l -d "$out/isolated-link-witness.so" > "$out/evidence/witness-elf.txt"
"$llvm/llvm-nm" --undefined-only "$gitlib" | awk '/libssh2_[[:alnum:]_]+$/ {print $NF}' | sort -u > "$out/evidence/ssh-refs.txt"
test -s "$out/evidence/ssh-refs.txt"
python3 - "$out/evidence" <<'PY'
import pathlib, re, sys
p=pathlib.Path(sys.argv[1])
for name in ('ssh','git'):
    text=(p/f'{name}-headers.txt').read_text()
    machines=re.findall(r'Machine:\s+([^\n]+)',text)
    assert machines and all('AArch64' in x for x in machines)
    print(name, 'ARM64 archive objects:',len(machines))
text=(p/'witness-elf.txt').read_text()
loads=[int(x.split()[-1],16) for x in text.splitlines() if x.lstrip().startswith('LOAD ')]
assert 'AArch64' in text and loads and all(x>=16384 for x in loads)
print('PASS isolated ARM64 static libssh2/libgit2 link, 16KiB alignment')
PY
echo "NOT final release: no runtime, network, app integration or binary distribution"
