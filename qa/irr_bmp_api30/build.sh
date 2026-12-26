#!/usr/bin/env bash
# Original Irrlicht source candidate build and isolated synthetic image smoke only.
set -euo pipefail
[[ $# == 3 ]] || { echo "usage: $0 <pinned Irrlicht checkout> <Android SDK> <out>" >&2;exit 2; }
source="$(realpath "$1")";sdk="$(realpath "$2")";out="$(realpath -m "$3")"
here="$(cd "$(dirname "$0")" && pwd)"
pin=2d34ef898e59f5c0165b4bd13bd26d5c4e8756b5
test "$(git -C "$source" rev-parse HEAD)" = "$pin"
test -z "$(git -C "$source" status --porcelain)"
mkdir -p "$out"
cp -a "$source" "$out/irr-source";source="$out/irr-source"
# Make the upstream NDK include paths explicitly rooted in its LOCAL_PATH.
python3 - "$source/source/Irrlicht/Android/jni/Android.mk" <<'PY'
import pathlib,sys
p=pathlib.Path(sys.argv[1]);s=p.read_bytes()
old1=b"LOCAL_C_INCLUDES := ../../../include"
new1=b"LOCAL_C_INCLUDES := $(LOCAL_PATH)/../../include"
old2=b"LOCAL_C_INCLUDES += ../zlib ../jpeglib ../libpng"
new2=b"LOCAL_C_INCLUDES += $(LOCAL_PATH)/zlib $(LOCAL_PATH)/jpeglib $(LOCAL_PATH)/libpng"
assert s.count(old1)==s.count(old2)==1
p.write_bytes(s.replace(old1,new1).replace(old2,new2))
PY
# NDK r28 removes ALooper_pollAll. Official Android docs require pollOnce
# and re-checking application state on wake. Preserve the two existing
# >=0 event-drain loops and their outside state checks; negative returns
# (callback/wake/timeout/error) exit the drain and re-evaluate state.
python3 - "$source/source/Irrlicht/Android/CIrrDeviceAndroid.cpp" <<'PY'
import pathlib,hashlib,sys
p=pathlib.Path(sys.argv[1]);b=p.read_bytes()
assert hashlib.sha256(b).hexdigest()=="f5f9b802cc7ee868ac47b11e2bb8f46cb11bc0c93892c884cf084fb07f69d4c5"
assert b.count(b"ALooper_pollAll(")==2
b=b.replace(b"ALooper_pollAll(",b"ALooper_pollOnce(")
assert hashlib.sha256(b).hexdigest()=="845b5b19b2f4cac1124a18bf9036b1ecb9a2c242e9bb7315a9b7d3e31478ea69"
p.write_bytes(b)
PY
case "${GTO_BMP_CASE:-original}" in
 original) ;;
 integer) python3 "$here/patch_bmp_integer.py" "$source/source/Irrlicht/CImageLoaderBMP.cpp" ;;
 *) exit 2 ;;
esac
git -c core.whitespace=cr-at-eol -C "$source" diff --check
git -C "$source" diff -- source/Irrlicht/Android/jni/Android.mk source/Irrlicht/Android/CIrrDeviceAndroid.cpp source/Irrlicht/CImageLoaderBMP.cpp > "$out/include-path.patch"
ndk="$sdk/ndk/28.2.13676358";llvm="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin"
cd "$source/source/Irrlicht/Android"
"$ndk/ndk-build" -j2 APP_ABI=arm64-v8a APP_PLATFORM=android-28 APP_STL=c++_static APP_CPPFLAGS=-std=gnu++14 APP_OPTIM=release NDEBUG=1 NDK_OUT="$out/obj" NDK_LIBS_OUT="$out/libs"
lib="$out/obj/local/arm64-v8a/libIrrlicht.a"
test -f "$lib"
"$llvm/llvm-ar" t "$lib" > "$out/archive-members.txt"
python3 - "$source/source/Irrlicht/Android/jni/Android.mk" "$out/archive-members.txt" <<'PY'
from pathlib import Path,PurePosixPath
import collections,re,sys
s=Path(sys.argv[1]).read_text().split("LOCAL_SRC_FILES :=",1)[1].split("LOCAL_STATIC_LIBRARIES",1)[0]
expected=collections.Counter(PurePosixPath(p).stem+".o" for p in re.findall(r"[a-zA-Z0-9_./-]+\.(?:cpp|c)(?=\s|\\)",s))
actual=collections.Counter(PurePosixPath(p).name for p in Path(sys.argv[2]).read_text().splitlines())
# Recent llvm-ar may name members foo.cpp.o; canonicalize only source suffix.
actual=collections.Counter({re.sub(r"\.(cpp|c)\.o$",".o",p):n for p,n in actual.items()})
assert sum(expected.values())==329
assert expected==actual, (expected-actual,actual-expected)
print("PASS 329/329 original Android recipe archive members")
PY
sha256sum "$lib"
if [[ "${GTO_BMP_CASE:-original}" == original ]];then echo "fc3e58945cc5e35e0c4ac8535d2028918a4fdb76a7b405349d8c9470b364b37f  $lib" | sha256sum -c -;fi
"$llvm/llvm-nm" -C "$lib" > "$out/symbols.txt"
grep -F 'irr::video::CEGLManager::loadFunction(char const*)' "$out/symbols.txt" | head -3
grep -F ' U eglGetProcAddress' "$out/symbols.txt" | head -3
mkdir -p "$out/pkg/lib/arm64-v8a" "$out/assets/licenses" "$out/classes" "$out/dex"
extras=()
glue="$out/obj/local/arm64-v8a/libandroid_native_app_glue.a"
if [[ -f "$glue" ]];then extras+=("$glue");fi
"$llvm/aarch64-linux-android28-clang++" -std=gnu++14 -shared -O2 -fPIC -static-libstdc++ \
 -I "$source/include" "$here/smoke.cpp" -Wl,--start-group "$lib" "${extras[@]}" -Wl,--end-group \
 -landroid -llog -lEGL -lGLESv1_CM -lGLESv2 -ldl -lm \
 -Wl,--no-undefined,--exclude-libs,ALL,-z,max-page-size=16384,-z,common-page-size=16384 \
 -o "$out/pkg/lib/arm64-v8a/libdmgx_irr_qa.so"
python3 - "$out/pkg/lib/arm64-v8a/libdmgx_irr_qa.so" <<'PY'
import hashlib,pathlib,struct,sys
p=pathlib.Path(sys.argv[1]);b=p.read_bytes();assert b[:6]==b'\x7fELF\x02\x01' and struct.unpack_from('<H',b,18)[0]==183
off=struct.unpack_from('<Q',b,32)[0];size,num=struct.unpack_from('<HH',b,54)
ph=[struct.unpack_from('<IIQQQQQQ',b,off+i*size) for i in range(num)]
assert all(x[-1]>=16384 for x in ph if x[0]==1)
relro=[x[3]+x[6] for x in ph if x[0]==0x6474e552];assert relro and all(x%16384==0 for x in relro)
print("PASS ARM64 16KiB LOAD/RELRO",hashlib.sha256(b).hexdigest())
PY
"$llvm/llvm-readelf" -d "$out/pkg/lib/arm64-v8a/libdmgx_irr_qa.so" | tee "$out/dynamic.txt"
! grep -F '[libc++_shared.so]' "$out/dynamic.txt"
python3 - "$out/assets" <<'PY'
import pathlib,struct,zlib,sys
root=pathlib.Path(sys.argv[1])
def chunk(k,d): return struct.pack(">I",len(d))+k+d+struct.pack(">I",zlib.crc32(k+d)&0xffffffff)
# Simple original generated RGBA pattern; no game image.
raw=b"".join(b"\0"+bytes(v for x in range(8) for v in (20+15*x,30+20*y,200-5*x-3*y,64+10*(x+y))) for y in range(8))
png=b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",8,8,8,6,0,0,0))+chunk(b"IDAT",zlib.compress(raw))+chunk(b"IEND",b"")
(root/"fixture.png").write_bytes(png)
(root/"fixture.ppm").write_bytes(b"P6\n16 16\n255\n"+bytes((24,100,202))*256)
# Valid portable 24-bit BMP, 17x11 with one byte of row alignment.
w,h=17,11
stride=((w*3+3)//4)*4
pixels=(bytes((70,120,210))*w+b"\0"*(stride-w*3))*h
header=struct.pack("<2sIHHI",b"BM",54+len(pixels),0,0,54)
dib=struct.pack("<IiiHHIIiiII",40,w,h,1,24,0,len(pixels),2835,2835,0,0)
(root/"fixture.bmp").write_bytes(header+dib+pixels)
PY
ffmpeg -hide_banner -loglevel error -y -i "$out/assets/fixture.ppm" -frames:v 1 -pix_fmt yuvj444p -q:v 2 -update 1 "$out/assets/fixture.jpg"
rm "$out/assets/fixture.ppm"
cp "$source/LICENSE" "$out/assets/licenses/Irrlicht-LICENSE.txt"
cp "$source/source/Irrlicht/libpng/LICENSE" "$out/assets/licenses/libpng-LICENSE.txt"
cp "$source/source/Irrlicht/jpeglib/README" "$out/assets/licenses/JPEG-README.txt"
cp "$source/source/Irrlicht/zlib/README" "$out/assets/licenses/zlib-README.txt"
cp "$source/source/Irrlicht/bzip2/LICENSE" "$out/assets/licenses/bzip2-LICENSE.txt"
cp "$source/source/Irrlicht/aesGladman/Readme.txt" "$out/assets/licenses/AES-README.txt"
cp "$out/include-path.patch" "$out/assets/licenses/"
printf 'Synthetic test only. Irrlicht source %s\nhttps://github.com/edo9300/irrlicht1-8-4/tree/%s\n' "$pin" "$pin" > "$out/assets/licenses/source.txt"
jar="$sdk/platforms/android-36/android.jar";bt="$sdk/build-tools/36.0.0"
javac -source 8 -target 8 -bootclasspath "$jar" -d "$out/classes" "$here/MainActivity.java"
"$bt/d8" --lib "$jar" --min-api 28 --output "$out/dex" "$out/classes/io/github/ogc52hz/irrqa/"*.class
cp "$out/dex/classes.dex" "$out/pkg/"
"$bt/aapt" package -f -M "$here/AndroidManifest.xml" -I "$jar" -A "$out/assets" -F "$out/unsigned.apk"
(cd "$out/pkg" && zip -q -r "$out/unsigned.apk" classes.dex lib)
"$bt/zipalign" -f -P 16 4 "$out/unsigned.apk" "$out/aligned.apk"
keytool -genkeypair -keyalg RSA -keysize 2048 -validity 7 -alias synthetic -keystore "$out/synthetic.jks" -storepass synthetic-test-only -keypass synthetic-test-only -dname 'CN=Disposable Irrlicht QA' >/dev/null
"$bt/apksigner" sign --ks "$out/synthetic.jks" --ks-pass pass:synthetic-test-only --key-pass pass:synthetic-test-only --out "$out/synthetic.apk" "$out/aligned.apk"
"$bt/apksigner" verify --verbose "$out/synthetic.apk"
"$bt/zipalign" -c -P 16 4 "$out/synthetic.apk"
"$bt/aapt" dump badging "$out/synthetic.apk"
sha256sum "$out/synthetic.apk"
python3 "$here/../../tools/diagnose_api30_simd_opcode.py" "$out/pkg/lib/arm64-v8a" --addr2line "$llvm/llvm-addr2line" | tee "$out/opcode-inventory.txt"
