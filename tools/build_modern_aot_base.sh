#!/usr/bin/env bash
# Rebuild optional FFA and AOT bridge from pinned public source after modern native client compile.
# Code-only base is internal QA and is never uploaded or distributed.
set -euo pipefail
[[ $# == 5 ]] || { echo "usage: $0 <upstream> <windbot> <candidate-domain> <candidate-core> <candidate-lua>" >&2;exit 2; }
upstream="$(realpath "$1")";windbot="$(realpath "$2")";domain="$(realpath "$3")";core="$(realpath "$4")";lua="$(realpath "$5")"
root="$(cd "$(dirname "$0")/.." && pwd)"
ndk="$ANDROID_HOME/ndk/28.2.13676358";llvm="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin"
libs="$upstream/libs/arm64-v8a"
for lib in libEDOProClient.so libocgcore.so libassetcopier.so libopenal.so;do test -f "$libs/$lib";done
# Preserve the original OCGCore v11 public C ABI. This is static evidence only.
python3 "$root/tools/check_ocgcore_api_exports.py" "$upstream/deps/edopro/ocgcore/ocgapi.h" "$libs/libocgcore.so" --nm "$llvm/llvm-nm"
echo "43c7b0b0a13c1be4ce5b976fc6a55029849324e90fdac01e1d2694c4487342e8  $libs/libopenal.so" | sha256sum -c -
# Rebuild the optional isolated 3/4-player JNI, no private pack.
ANDROID_BUILD=1 CXX="$llvm/aarch64-linux-android28-clang++" bash "$root/ffa/build-jni.sh" "$domain" "$core" "$lua" "$RUNNER_TEMP/ffa-modern"
cp "$RUNNER_TEMP/ffa-modern/libdmgx_ffa.so" "$libs/"
"$llvm/llvm-readelf" -d "$libs/libdmgx_ffa.so"
! "$llvm/llvm-readelf" -d "$libs/libdmgx_ffa.so" | grep -E 'NEEDED.*(libocgcore|libEDOProClient|libc\+\+_shared)'
# Same previously observed non-probe NativeAOT bridge source and official Android SQLite dependency.
test "$(git -C "$windbot" rev-parse HEAD)" = bffe6b62679c8b2fafea8f59740e03a132517da4
python3 "$root/tools/patch_windbot_aot_poc.py" "$windbot"
cat > "$windbot/net8/Directory.Build.props" <<'XML'
<Project>
  <PropertyGroup>
    <BaseIntermediateOutputPath>obj/$(MSBuildProjectName)/</BaseIntermediateOutputPath>
    <MSBuildProjectExtensionsPath>$(BaseIntermediateOutputPath)</MSBuildProjectExtensionsPath>
    <BaseOutputPath>bin/$(MSBuildProjectName)/</BaseOutputPath>
  </PropertyGroup>
</Project>
XML
# Hosted runner may also have a newer SDK. Pin resolution in this disposable
# checkout rather than letting the default highest installed SDK be selected.
dotnet --list-sdks
test ! -e "$root/global.json"
cat > "$root/global.json" <<'JSON'
{"sdk":{"version":"10.0.405","rollForward":"disable","allowPrerelease":false}}
JSON
cd "$root"
selected_sdk="$(dotnet --version)"
echo "Selected exact SDK: $selected_sdk"
test "$selected_sdk" = 10.0.405
export PATH="$llvm:$PATH"
timeout 12m dotnet publish "$windbot/net8/WindBotAndroidAot.csproj" -c Release -r linux-bionic-arm64 -p:PublishAot=true -p:RuntimeFrameworkVersion=10.0.16 -p:DisableUnsupportedError=true -p:PublishAotUsingRuntimePack=true --source https://api.nuget.org/v3/index.json --output "$RUNNER_TEMP/windbot-modern"
# A pinned-source rebuild on this integrated runner compiled successfully but produced
# a different binary from the historical separately built seven-library QA base.
# Do not certify it using the old runtime evidence or substitute an old binary.
# Require a second clean build on the same runner and exact same hash, record
# both hashes and keep subsequent ELF/import/package and actual UI gates.
old_reference=fb4e67c8ff22210e1451722820b8e55454cdf8df5593a988347727befecb8a6a
first_hash="$(sha256sum "$RUNNER_TEMP/windbot-modern/Windbot.so" | cut -d' ' -f1)"
printf 'Historical AOT reference (not current runtime evidence): %s\nCurrent source-built AOT candidate: %s\n' "$old_reference" "$first_hash"
# Remove only intermediate/output directories for this exact disposable QA project.
rm -rf -- "$windbot/net8/obj/WindBotAndroidAot" "$windbot/net8/bin/WindBotAndroidAot"
timeout 12m dotnet publish "$windbot/net8/WindBotAndroidAot.csproj" -c Release -r linux-bionic-arm64 -p:PublishAot=true -p:RuntimeFrameworkVersion=10.0.16 -p:DisableUnsupportedError=true -p:PublishAotUsingRuntimePack=true --source https://api.nuget.org/v3/index.json --output "$RUNNER_TEMP/windbot-modern-repeat"
second_hash="$(sha256sum "$RUNNER_TEMP/windbot-modern-repeat/Windbot.so" | cut -d' ' -f1)"
echo "Second independent source-built AOT candidate: $second_hash"
test "$first_hash" = "$second_hash"
echo "PASS exact same-run clean source rebuild; NEW runtime candidate, not the historical AOT binary"
mkdir -p "$root/qa-evidence"
printf "%s\n" "$first_hash" > "$root/qa-evidence/aot-rebuild-sha256.txt"
"$llvm/llvm-readelf" -h -l -d "$RUNNER_TEMP/windbot-modern/Windbot.so"
"$llvm/llvm-nm" -D --defined-only "$RUNNER_TEMP/windbot-modern/Windbot.so"
# Bounded retry from official NuGet endpoints only; exact package digest required.
sqlite_pkg="$RUNNER_TEMP/sqlite-android.nupkg"
sqlite_ok=0
for sqlite_url in \
  'https://api.nuget.org/v3-flatcontainer/sqlitepclraw.lib.e_sqlite3.android/2.1.14/sqlitepclraw.lib.e_sqlite3.android.2.1.14.nupkg' \
  'https://www.nuget.org/api/v2/package/SQLitePCLRaw.lib.e_sqlite3.android/2.1.14'; do
  for attempt in 1 2; do
    if curl --fail --silent --show-error --location --retry 1 --retry-delay 4 --max-time 60 "$sqlite_url" -o "$sqlite_pkg.partial"; then
      echo "ca0abf7f28d6559c8cf7b767a70ef6ec2109cb9bdd93dfe6266c65d893788fdf  $sqlite_pkg.partial" | sha256sum -c -
      mv "$sqlite_pkg.partial" "$sqlite_pkg"
      sqlite_ok=1
      break
    fi
    sleep 8
  done
  test "$sqlite_ok" = 0 || break
done
test "$sqlite_ok" = 1
python3 - "$RUNNER_TEMP/sqlite-android.nupkg" "$libs/libe_sqlite3.so" <<'PY'
import sys,zipfile,hashlib,io,pathlib,struct
data=pathlib.Path(sys.argv[1]).read_bytes()
assert hashlib.sha256(data).hexdigest()=="ca0abf7f28d6559c8cf7b767a70ef6ec2109cb9bdd93dfe6266c65d893788fdf"
with zipfile.ZipFile(io.BytesIO(data)) as z:
 aar=z.read("lib/net6.0-android31.0/SQLitePCLRaw.lib.e_sqlite3.android.aar")
with zipfile.ZipFile(io.BytesIO(aar)) as z:
 b=z.read("jni/arm64-v8a/libe_sqlite3.so")
assert hashlib.sha256(b).hexdigest()=="a578840c80adc0f319f05bef43f798ebe0b38bcb3e9526f925f700e16f5b1d9b"
assert b"libc.so.6"+bytes([0]) not in b
pathlib.Path(sys.argv[2]).write_bytes(b)
print("PASS exact official Android SQLitePCLRaw (not glibc)")
PY
cp "$RUNNER_TEMP/windbot-modern/Windbot.so" "$libs/libwindbotaot.so"
python3 "$root/tools/patch_windbot_android_aot.py" "$upstream" "$RUNNER_TEMP/wbbridge.c"
"$llvm/aarch64-linux-android28-clang" -shared -fPIC "$RUNNER_TEMP/wbbridge.c" -o "$libs/libdmgx_wb_bridge.so" -llog -ldl -Wl,-z,max-page-size=16384,-z,common-page-size=16384
python3 "$root/tools/check_windbot_api28_imports.py" "$libs" "$ndk/toolchains/llvm/prebuilt/linux-x86_64/sysroot/usr/lib/aarch64-linux-android/28"
# Keep candidate licensing notes in local QA base, independently of final release review.
lic="$upstream/src/main/assets/licenses"
mkdir -p "$lic"/{source-built-audio,source-built-irrlicht,source-built-sqlite,windbot}
cp -a "$RUNNER_TEMP/sfaudio-qa/assets/licenses/." "$lic/source-built-audio/"
cp -a "$RUNNER_TEMP/irr-qa/assets/licenses/." "$lic/source-built-irrlicht/"
cp -a "$RUNNER_TEMP/sqlite-qa/assets/licenses/." "$lic/source-built-sqlite/"
cp "$windbot/LICENSE" "$windbot/COPYING" "$lic/windbot/"
cp "$upstream/LICENSE" "$lic/EDOPro-Android-LICENSE.txt"
cp "$upstream/deps/edopro/LICENSE" "$lic/EDOPro-client-LICENSE.txt"
curl --fail --silent --show-error --location --retry 3 --retry-delay 2 --retry-max-time 90 --max-time 60 https://raw.githubusercontent.com/dotnet/runtime/v10.0.16/LICENSE.TXT -o "$lic/windbot/dotnet-LICENSE.txt"
curl --fail --silent --show-error --location --retry 3 --retry-delay 2 --retry-max-time 90 --max-time 60 https://raw.githubusercontent.com/dotnet/runtime/v10.0.16/THIRD-PARTY-NOTICES.TXT -o "$lic/windbot/dotnet-THIRD-PARTY-NOTICES.txt"
curl --fail --silent --show-error --location --retry 3 --retry-delay 2 --retry-max-time 90 --max-time 60 https://raw.githubusercontent.com/dotnet/efcore/v10.0.16/LICENSE.txt -o "$lic/windbot/EFCore-LICENSE.txt"
# Inspect the specific observed Android 11 translation compatibility instruction; diagnostic only.
if ! timeout 180 python3 "$root/tools/diagnose_api30_simd_opcode.py" "$libs" --addr2line "$llvm/llvm-addr2line" | tee "$root/qa-evidence/api30-opcode-inventory.txt"; then
  echo 'UNVERIFIED native opcode inventory diagnostic' | tee -a "$root/qa-evidence/api30-opcode-inventory.txt"
fi
# Preserve all new native bytes through Gradle.
printf 'sdk.dir=%s\n' "$ANDROID_HOME" > "$upstream/local.properties"
echo 'org.gradle.jvmargs=-Xmx4096M' >> "$upstream/gradle.properties"
python3 - "$upstream/build.gradle" <<'PY'
import pathlib,sys
p=pathlib.Path(sys.argv[1]);s=p.read_text()
old="\t\tmavenCentral()\n\t\tgoogle()";assert s.count(old)==2
s=s.replace(old,"\t\tgoogle()\n\t\tmavenCentral()")
anchor="useLegacyPackaging = true";assert s.count(anchor)==1
s=s.replace(anchor,anchor+'\n            keepDebugSymbols += ["**/*.so"]')
p.write_text(s)
PY
git -C "$upstream" diff --check
mkdir -p "$root/qa-evidence"
if ! (cd "$upstream" && ./gradlew assembleDebug --no-daemon --stacktrace) 2>&1 | tee "$root/qa-evidence/gradle.txt"; then
 grep -q '429\|Too Many Requests' "$root/qa-evidence/gradle.txt" || exit 1
 sleep 120
 (cd "$upstream" && ./gradlew assembleDebug --no-daemon --stacktrace) 2>&1 | tee -a "$root/qa-evidence/gradle.txt"
fi
apk="$upstream/build/outputs/apk/debug/EDOPro-debug.apk"
bt="$ANDROID_HOME/build-tools/36.0.0"
"$bt/apksigner" verify --verbose "$apk"
"$bt/zipalign" -c -P 16 4 "$apk"
"$bt/aapt" dump badging "$apk" | tee "$root/qa-evidence/aot-badging.txt"
grep -F "sdkVersion:'28'" "$root/qa-evidence/aot-badging.txt"
grep -F "targetSdkVersion:'36'" "$root/qa-evidence/aot-badging.txt"
grep -F "native-code: 'arm64-v8a'" "$root/qa-evidence/aot-badging.txt"
grep -F "package: name='io.github.ogc52hz.dmgxduel'" "$root/qa-evidence/aot-badging.txt"
"$bt/aapt" dump permissions "$apk" | tee "$root/qa-evidence/aot-permissions.txt"
! grep -E 'android.permission.(READ_EXTERNAL_STORAGE|WRITE_EXTERNAL_STORAGE|MANAGE_EXTERNAL_STORAGE)' "$root/qa-evidence/aot-permissions.txt"
"$bt/aapt" dump xmltree "$apk" AndroidManifest.xml | tee "$root/qa-evidence/aot-manifest.txt"
grep -E 'extractNativeLibs.*(0xffffffff|true)' "$root/qa-evidence/aot-manifest.txt"
! grep -i 'mono.*runtime\|mono.*provider' "$root/qa-evidence/aot-manifest.txt"
sha256sum "$apk"
python3 - "$apk" "$libs" <<'PY'
import pathlib,zipfile,hashlib,struct,sys
root=pathlib.Path(sys.argv[2])
expected={"libEDOProClient.so","libocgcore.so","libassetcopier.so","libopenal.so","libdmgx_ffa.so","libwindbotaot.so","libe_sqlite3.so","libdmgx_wb_bridge.so"}
with zipfile.ZipFile(sys.argv[1]) as z:
    assert z.testzip() is None and len(z.namelist())==len(set(z.namelist()))
    entries={n.rsplit("/",1)[-1]:n for n in z.namelist() if n.startswith("lib/arm64-v8a/") and n.endswith(".so")}
    assert set(entries)==expected=={p.name for p in root.glob("*.so")},entries
    assert not any("ffa-private/" in n or "assets/assemblies/" in n or "mono" in n.lower() or n.lower().endswith((".mp3",".wav",".ogg",".flac",".cdb")) for n in z.namelist())
    for name,n in entries.items():
        b=z.read(n)
        assert z.getinfo(n).compress_type==zipfile.ZIP_DEFLATED and b==(root/name).read_bytes(),name
        assert b[:6]==b"\x7fELF\x02\x01" and struct.unpack_from("<H",b,18)[0]==183
        off=struct.unpack_from("<Q",b,32)[0];size,num=struct.unpack_from("<HH",b,54)
        ph=[struct.unpack_from("<IIQQQQQQ",b,off+i*size) for i in range(num)]
        assert all(x[-1]>=16384 for x in ph if x[0]==1),name
        relro=[x[3]+x[6] for x in ph if x[0]==0x6474e552]
        assert relro and all(end%16384==0 for end in relro),(name,relro)
        print("PASS native exact bytes 16KiB LOAD/RELRO",name,hashlib.sha256(b).hexdigest())
    dex=b"".join(z.read(n) for n in z.namelist() if n.startswith("classes") and n.endswith(".dex"))
    for marker in (b"Lio/github/edo9300/edopro/AssetCopyPolicy;",b"Lio/github/edo9300/edopro/PictureImportActivity;",b"Lio/github/edo9300/edopro/StartupDiagnostics;",b"Llibwindbot/windbot/WindBot;",b"AOT_RUN_DISPATCH_OK"):
        assert marker in dex,marker
    assert b"AOT_QA_LOCAL_TCP_OK" not in dex and b"AOT_QA_LOCAL_TCP_FAILED" not in dex
    assert b"MANAGED_OUTPUT" not in z.read(entries["libdmgx_wb_bridge.so"])
    print("PASS production-equivalent eight native libs and original Java guard paths, no probe or private data; runtime test still required")
PY
