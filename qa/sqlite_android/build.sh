#!/usr/bin/env bash
# Official public-domain SQLite source, generated data only.
set -euo pipefail
[[ $# == 2 ]] || { echo "usage: $0 <sdk> <output>" >&2;exit 2; }
sdk="$(realpath "$1")";out="$(realpath -m "$2")";here="$(cd "$(dirname "$0")" && pwd)"
mkdir -p "$out"/{src,pkg/lib/arm64-v8a,assets/licenses,classes,dex}
curl --fail --silent --show-error --location --retry 3 --max-time 120 https://www.sqlite.org/2021/sqlite-amalgamation-3360000.zip -o "$out/sqlite-amalgamation-3360000.zip"
echo "999826fe4c871f18919fdb8ed7ec9dd8217180854dd1fe21eea96aed36186729  $out/sqlite-amalgamation-3360000.zip" | sha256sum -c -
python3 - "$out" <<'PY'
import zipfile,hashlib,pathlib,sys
p=pathlib.Path(sys.argv[1])
with zipfile.ZipFile(p/"sqlite-amalgamation-3360000.zip") as z:
 for n in ["sqlite3.c","sqlite3.h","sqlite3ext.h"]:
  b=z.read("sqlite-amalgamation-3360000/"+n)
  if n=="sqlite3.c":assert hashlib.sha3_256(b).hexdigest()=="2a8e87aaa414ac2d45ace8eb74e710935423607a8de0fafcb36bbde5b952d157"
  if n=="sqlite3.h":assert hashlib.sha256(b).hexdigest()=="001f26c0b2ca407a9a5d3f5e0690d7e576687b23110e18d2a08014dd774eb71c"
  if n=="sqlite3ext.h":assert hashlib.sha256(b).hexdigest()=="5be8b74802530d9e8fd1c767a21fda2b31a51476cf1c9a26b25b49903ffbe112"
  (p/"src"/n).write_bytes(b)
print("PASS official SQLite amalgamation SHA3-256 and exact legacy headers")
PY
ndk="$sdk/ndk/28.2.13676358";llvm="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin";clang="$llvm/aarch64-linux-android28-clang"
"$clang" -std=c11 -O2 -fPIC -DSQLITE_THREADSAFE=1 -I "$out/src" -c "$out/src/sqlite3.c" -o "$out/sqlite3.o"
"$llvm/llvm-ar" rcs "$out/libsqlite.a" "$out/sqlite3.o"
sha256sum "$out/libsqlite.a"
"$clang" -std=c11 -shared -O2 -fPIC -DSQLITE_SMOKE_LIBRARY -I "$out/src" "$here/sqlite_smoke.c" "$here/bridge.c" "$out/libsqlite.a" \
 -llog -ldl -lm -pthread -Wl,--no-undefined,--exclude-libs,ALL,-z,max-page-size=16384,-z,common-page-size=16384 \
 -o "$out/pkg/lib/arm64-v8a/libdmgx_sqlite_qa.so"
python3 - "$out/pkg/lib/arm64-v8a/libdmgx_sqlite_qa.so" <<'PY'
import hashlib,pathlib,struct,sys
p=pathlib.Path(sys.argv[1]);b=p.read_bytes();assert b[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',b,18)[0]==183
off=struct.unpack_from('<Q',b,32)[0];size,num=struct.unpack_from('<HH',b,54)
ph=[struct.unpack_from('<IIQQQQQQ',b,off+i*size) for i in range(num)]
assert all(x[-1]>=16384 for x in ph if x[0]==1)
relro=[x[3]+x[6] for x in ph if x[0]==0x6474e552];assert relro and all(x%16384==0 for x in relro)
print("PASS ARM64 16KiB LOAD/RELRO",hashlib.sha256(b).hexdigest())
PY
printf '%s\n' 'SQLite 3.36.0 public domain software, https://www.sqlite.org/copyright.html' 'https://www.sqlite.org/releaselog/3_36_0.html' 'Synthetic QA fixture only, not the game.' > "$out/assets/licenses/SQLite-source.txt"
jar="$sdk/platforms/android-36/android.jar";bt="$sdk/build-tools/36.0.0"
javac -source 8 -target 8 -bootclasspath "$jar" -d "$out/classes" "$here/MainActivity.java"
"$bt/d8" --lib "$jar" --min-api 28 --output "$out/dex" "$out/classes/io/github/ogc52hz/sqliteqa/"*.class
cp "$out/dex/classes.dex" "$out/pkg/"
"$bt/aapt" package -f -M "$here/AndroidManifest.xml" -I "$jar" -A "$out/assets" -F "$out/unsigned.apk"
(cd "$out/pkg" && zip -q -r "$out/unsigned.apk" classes.dex lib)
"$bt/zipalign" -f -P 16 4 "$out/unsigned.apk" "$out/aligned.apk"
keytool -genkeypair -keyalg RSA -keysize 2048 -validity 7 -alias synthetic -keystore "$out/synthetic.jks" -storepass synthetic-test-only -keypass synthetic-test-only -dname 'CN=Disposable SQLite QA' >/dev/null
"$bt/apksigner" sign --ks "$out/synthetic.jks" --ks-pass pass:synthetic-test-only --key-pass pass:synthetic-test-only --out "$out/synthetic.apk" "$out/aligned.apk"
"$bt/apksigner" verify --verbose "$out/synthetic.apk"
"$bt/zipalign" -c -P 16 4 "$out/synthetic.apk"
"$bt/aapt" dump badging "$out/synthetic.apk"
sha256sum "$out/synthetic.apk"
