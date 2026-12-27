#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Isolated dependency build/link QA, no app integration, network runtime, or binary distribution.
set -euo pipefail
src="$(realpath "$1")"
sdk="$2"
out="$(realpath -m "$3")"
ndk="$sdk/ndk/28.2.13676358"
[[ -x "$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android28-clang" ]]
[[ "$(git -C "$src" rev-parse HEAD)" == "938b2b47eb2a7c2d12fd0f23aa14b560249883ca" ]]
mkdir -p "$out/build" "$out/prefix" "$out/evidence"
export ANDROID_NDK_ROOT="$ndk"
export PATH="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin:$PATH"
cc="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android28-clang"
readelf="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-readelf"
nm="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin/llvm-nm"
(
 cd "$out/build"
 perl "$src/Configure" android-arm64 -D__ANDROID_API__=28 -Wl,-z,max-page-size=16384 no-shared no-tests no-apps --prefix="$out/prefix" --openssldir="$out/prefix/ssl" --libdir=lib
 make -j2
 make install_dev
)
test -f "$out/prefix/lib/libssl.a"
test -f "$out/prefix/lib/libcrypto.a"
grep -E 'OPENSSL_VERSION_(MAJOR|MINOR|PATCH)' "$out/prefix/include/openssl/opensslv.h" | head -3 > "$out/evidence/version.txt"
grep -Eq 'OPENSSL_VERSION_MAJOR[[:space:]]+3' "$out/prefix/include/openssl/opensslv.h"
grep -Eq 'OPENSSL_VERSION_MINOR[[:space:]]+5' "$out/prefix/include/openssl/opensslv.h"
grep -Eq 'OPENSSL_VERSION_PATCH[[:space:]]+10' "$out/prefix/include/openssl/opensslv.h"
sha256sum "$src/LICENSE.txt" "$out/prefix/lib/libssl.a" "$out/prefix/lib/libcrypto.a" | tee "$out/evidence/identities.txt"
for f in libssl libcrypto; do
 "$readelf" -h "$out/prefix/lib/$f.a" > "$out/evidence/$f-headers.txt"
 python3 - "$out/evidence/$f-headers.txt" <<'PY'
import sys,re,pathlib
s=pathlib.Path(sys.argv[1]).read_text()
machines=re.findall(r'Machine:\s+([^\n]+)',s)
assert machines and all("AArch64" in m for m in machines),machines[:10]
print("PASS ARM64 archive objects",len(machines))
PY
done
# Offline-only link witness exercises ordinary initialization/digest symbols;
# link only, never run any network operation.
cat > "$out/link_witness.c" <<'EOF'
#include <openssl/ssl.h>
#include <openssl/evp.h>
int gto_dependency_link_witness(void) {
    unsigned char buf[EVP_MAX_MD_SIZE]; unsigned int size=0;
    SSL_CTX *ctx=SSL_CTX_new(TLS_method());
    int ok=ctx!=0 && EVP_Digest("GTO",3,buf,&size,EVP_sha256(),0)==1 && size==32;
    SSL_CTX_free(ctx);return ok;
}
EOF
"$cc" -shared -fPIC -Wl,--no-undefined -Wl,-z,max-page-size=16384 -I"$out/prefix/include" "$out/link_witness.c" "$out/prefix/lib/libssl.a" "$out/prefix/lib/libcrypto.a" -ldl -lm -o "$out/isolated-link-witness.so"
"$readelf" -h -l -d "$out/isolated-link-witness.so" > "$out/evidence/witness-elf.txt"
"$nm" --defined-only "$out/isolated-link-witness.so" | grep -F gto_dependency_link_witness > "$out/evidence/witness-symbol.txt"
python3 - "$out/evidence/witness-elf.txt" <<'PY'
import pathlib,sys,re
s=pathlib.Path(sys.argv[1]).read_text()
assert "AArch64" in s
loads=[int(x.split()[-1],16) for x in s.splitlines() if x.lstrip().startswith("LOAD ")]
assert loads and all(x>=16384 for x in loads),loads
print("PASS isolated Android API28 link witness and 16KiB ELF loads",loads)
PY
echo 'PASS pinned OpenSSL 3.5.10 source compile/link candidate only, not native client integration or runtime'
