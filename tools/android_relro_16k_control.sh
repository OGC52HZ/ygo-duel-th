#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Public disposable Android 16 KiB RELRO differential; NOT production binary.
# Positive controls retain RELRO. Deliberately old layout only in synthetic probes.
set -euo pipefail
mode="$1"
work="$2"
if [ "$mode" = prepare ]; then
  base="$3"
  keystore="$4"
  sdk="$ANDROID_HOME/build-tools/36.0.0"
  platform="$ANDROID_HOME/platforms/android-36/android.jar"
  ndk="$ANDROID_HOME/ndk/21.4.7075529"
  test -f "$platform" && test -x "$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android28-clang"
  mkdir -p "$work"/{classes,dex,src,libs}
  cat > "$work/src/ControlActivity.java" <<'JAVA'
package io.github.ogc52hz.dmgxcontrol;
import android.app.Activity;
import android.os.Bundle;
import android.util.Log;
import android.widget.TextView;
import java.io.File;
import java.nio.file.Files;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
public class ControlActivity extends Activity {
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        String kind=getIntent().getStringExtra("kind");
        Log.i("DMGXRelroControl","JAVA_ONCREATE_OK kind="+kind);
        String result="JAVA_ONLY_OK";
        try {
            if ("armcopy".equals(kind)) {
                System.loadLibrary("assetcopier");
                File out=new File(getFilesDir(),"qa-copy.txt");
                if(!io.github.edo9300.edopro.AssetCopy.copyAssetToDestination(getAssets(),"qa-copy.txt",out.getAbsolutePath())
                   || !Arrays.equals(Files.readAllBytes(out.toPath()),"DMGX_SYNTHETIC_16K_COPIER\n".getBytes(StandardCharsets.US_ASCII)))
                    throw new IllegalStateException("copy failed");
                result="ARM64_ACTUAL_COPIER_OK";
            } else if (!"plain".equals(kind)) {
                System.loadLibrary("relroc");
                result="RELRO_JNI_LOAD_AND_WRITE_OK";
            }
        } catch(Exception | LinkageError e) { result="LOAD_OR_COPY_FAILED "+e.getClass().getSimpleName(); }
        Log.i("DMGXRelroControl",result);
        TextView v=new TextView(this);v.setText(result);setContentView(v);
    }
}
JAVA
  cat > "$work/src/AssetCopy.java" <<'JAVA'
package io.github.edo9300.edopro;
import android.content.res.AssetManager;
public final class AssetCopy {
    public static native boolean copyAssetToDestination(AssetManager manager,String source,String destination);
}
JAVA
  cat > "$work/src/relro.c" <<'C'
#include <jni.h>
#include <stdint.h>
#include <unistd.h>
#include <android/log.h>
/* Exact same source both link modes. No memory-protection changes at runtime. */
__attribute__((visibility("default"))) volatile uint64_t qa_writable_data=0x12345678u;
__attribute__((visibility("default"))) volatile uint64_t qa_writable_bss[64];
__attribute__((used)) static volatile uint64_t * const qa_relro_reference=&qa_writable_data;
JNIEXPORT jint JNICALL JNI_OnLoad(JavaVM *vm, void *reserved) {
    (void)vm;(void)reserved;
    __android_log_print(ANDROID_LOG_INFO,"DMGXRelroControl","RELRO_PROBE_BEFORE_WRITE page=%d",getpagesize());
    *qa_relro_reference=0x76543210u;
    qa_writable_bss[0]=qa_writable_data;
    if(qa_writable_bss[0]!=0x76543210u)return JNI_ERR;
    __android_log_print(ANDROID_LOG_INFO,"DMGXRelroControl","RELRO_PROBE_WRITE_OK");
    return JNI_VERSION_1_6;
}
C
  javac -source 8 -target 8 -cp "$platform" -d "$work/classes" "$work/src/ControlActivity.java" "$work/src/AssetCopy.java"
  "$sdk/d8" --lib "$platform" --min-api 28 --output "$work/dex" "$work/classes/io/github/ogc52hz/dmgxcontrol/ControlActivity.class" "$work/classes/io/github/edo9300/edopro/AssetCopy.class"
  cat > "$work/layout.py" <<'PY'
import sys,struct,pathlib,subprocess,re
p=pathlib.Path(sys.argv[1]);mode=sys.argv[2];b=p.read_bytes()
assert b[:6]==b"\x7fELF\x02\x01"
off=struct.unpack_from("<Q",b,32)[0];ents,num=struct.unpack_from("<HH",b,54)
ph=[struct.unpack_from("<IIQQQQQQ",b,off+j*ents) for j in range(num)]
assert all(x[-1]>=16384 for x in ph if x[0]==1)
r=[x for x in ph if x[0]==0x6474e552];assert len(r)==1
start=r[0][3];end=start+r[0][6];roundend=(end+16383)&~16383
syms=subprocess.check_output(["readelf","-Ws",str(p)],text=True)
addrs={}
for line in syms.splitlines():
 f=line.split()
 if len(f)>=8 and f[-1] in ("qa_writable_data","qa_writable_bss"):addrs[f[-1]]=int(f[1],16)
assert len(addrs)==2
print(p.name,mode,"RELRO",hex(start),hex(end),"16KiB-rounded end",hex(roundend),"globals", {k:hex(v) for k,v in addrs.items()})
if mode=="old":
 assert end%4096==0 and end%16384!=0
 assert end<=addrs["qa_writable_data"]<roundend
else:
 assert end%16384==0 and all(x>=roundend for x in addrs.values())
PY
  ccdir="$ndk/toolchains/llvm/prebuilt/linux-x86_64/bin"
  for abi in arm64-v8a x86_64; do
    case "$abi" in arm64-v8a) compiler="$ccdir/aarch64-linux-android28-clang";nickname=arm;; *) compiler="$ccdir/x86_64-linux-android28-clang";nickname=x86;; esac
    found=no
    # Try documented linker variants solely to reproduce the measured layout;
    # refuse any fixture that doesn't meet the ELF invariants.
    for linker in gold bfd lld; do
      ok=yes
      for variant in old fixed; do
        common=4096
        [ "$variant" = old ] || common=16384
        lib="$work/libs/""$nickname""_$variant.so"
        if ! "$compiler" -fuse-ld="$linker" -O0 -fPIC -shared "$work/src/relro.c" -o "$lib" -llog -Wl,-z,relro,-z,now,-z,max-page-size=65536,-z,common-page-size="$common"; then ok=no; break; fi
        if ! python3 "$work/layout.py" "$lib" "$variant"; then ok=no; break; fi
      done
      if [ "$ok" = yes ]; then found=yes; echo "PASS matched source/linker $abi $linker 4KiB-common vs 16KiB-common layouts"; break; fi
    done
    [ "$found" = yes ] || { echo "Explicit differential ELF layout unavailable for $abi"; exit 2; }
    for variant in old fixed; do
      readelf -lW "$work/libs/""$nickname""_$variant.so" | grep -E 'LOAD|GNU_RELRO'
    done
  done
  for kind in plain armcopy arm_old arm_fixed x86_old x86_fixed; do
    pkg="io.github.ogc52hz.dmgxcontrol.$kind"
    cat > "$work/AndroidManifest.xml" <<XML
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="$pkg" android:versionCode="1">
  <uses-sdk android:minSdkVersion="28" android:targetSdkVersion="36"/>
  <application android:debuggable="true" android:extractNativeLibs="true" android:label="DMGX synthetic layout control" android:theme="@android:style/Theme.Material.Light.NoActionBar">
    <activity android:name="io.github.ogc52hz.dmgxcontrol.ControlActivity" android:exported="true"/>
  </application>
</manifest>
XML
    "$sdk/aapt" package -f -M "$work/AndroidManifest.xml" -I "$platform" -F "$work/$kind-raw.apk"
    python3 - "$work/$kind-raw.apk" "$work/dex/classes.dex" "$base" "$kind" "$work/libs" <<'PY'
import sys,zipfile,pathlib,hashlib
apk,dex,base,kind,libs=sys.argv[1:]
assert hashlib.sha256(pathlib.Path(base).read_bytes()).hexdigest()=="3075fb717f58042e6a1e48dbef28528b2af7d4b6b01a00a5773caa52af3a4ead"
with zipfile.ZipFile(apk,"a") as out:
 out.writestr("classes.dex",pathlib.Path(dex).read_bytes(),compress_type=zipfile.ZIP_STORED)
 if kind=="armcopy":
  with zipfile.ZipFile(base) as z:lib=z.read("lib/arm64-v8a/libassetcopier.so")
  assert hashlib.sha256(lib).hexdigest()=="2e59d267244f2af0fab77ab9af78884beece6aff0e631d5ab345bf97c4b87024"
  out.writestr("lib/arm64-v8a/libassetcopier.so",lib,compress_type=zipfile.ZIP_DEFLATED)
  out.writestr("assets/qa-copy.txt",b"DMGX_SYNTHETIC_16K_COPIER\n")
 elif kind!="plain":
  abi="arm64-v8a" if kind.startswith("arm_") else "x86_64"
  out.writestr("lib/"+abi+"/librelroc.so",pathlib.Path(libs,kind+".so").read_bytes(),compress_type=zipfile.ZIP_DEFLATED)
PY
    "$sdk/zipalign" -f -P 16 4 "$work/$kind-raw.apk" "$work/$kind-aligned.apk"
    "$sdk/apksigner" sign --ks "$keystore" --ks-pass pass:synthetic-test-only --key-pass pass:synthetic-test-only --out "$work/$kind.apk" "$work/$kind-aligned.apk"
    "$sdk/apksigner" verify "$work/$kind.apk"
    sha256sum "$work/$kind.apk"
  done
  echo "PASS prepared tiny independent Java/native/differential controls; not a playable app"
elif [ "$mode" = runtime ]; then
  test "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1 || test "$(adb shell getprop ro.boot.qemu | tr -d '\r')" = 1
  test "$(adb shell getconf PAGE_SIZE | tr -d '\r')" = 16384
  abi="$(adb shell getprop ro.product.cpu.abilist | tr -d '\r')"
  grep -qw arm64-v8a <<<"$abi" || { case "$abi" in *arm64-v8a*) ;; *) exit 1;; esac; }
  result=0
  for kind in plain armcopy arm_old arm_fixed x86_old x86_fixed; do
    pkg="io.github.ogc52hz.dmgxcontrol.$kind"
    echo "=== CONTROL $kind ==="
    adb logcat -c
    adb install --no-streaming "$work/$kind.apk" || { echo "CONTROL_INSTALL_FAILED $kind"; result=1; continue; }
    abi_actual="$(adb shell dumpsys package "$pkg" | grep 'primaryCpuAbi=' | head -1 || true)"
    echo "$abi_actual"
    case "$kind" in arm*) [[ "$abi_actual" == *arm64-v8a* ]] || result=1;; x86*) [[ "$abi_actual" == *x86_64* ]] || result=1;; esac
    adb shell am start -W -n "$pkg/io.github.ogc52hz.dmgxcontrol.ControlActivity" --es kind "$kind" || true
    sleep 8
    logs="$(adb logcat -d -s DMGXRelroControl:I)"
    crash="$(adb logcat -b crash -d | tail -80)"
    echo "$logs";echo "$crash"
    live=no;adb shell pidof "$pkg" >/dev/null && live=yes
    echo "CONTROL_PROCESS_ALIVE=$live"
    adb shell dumpsys activity exit-info "$pkg" | grep -Ei 'reason=|subreason=|description=|status=|importance=' | head -15 || true
    case "$kind" in
      plain) if [ "$live" = yes ] && grep -q JAVA_ONLY_OK <<<"$logs"; then echo "PASS plain Java 16KiB"; else result=1; fi;;
      armcopy) if [ "$live" = yes ] && grep -q ARM64_ACTUAL_COPIER_OK <<<"$logs"; then echo "PASS exact ARM64 AssetCopy actual fixture bytes 16KiB"; else result=1; fi;;
      *_fixed) if [ "$live" = yes ] && grep -q RELRO_PROBE_WRITE_OK <<<"$logs" && grep -q RELRO_JNI_LOAD_AND_WRITE_OK <<<"$logs"; then echo "PASS fixed 16KiB-common RELRO $kind"; else result=1; fi;;
      *_old)
        if [ "$live" = no ] && grep -q RELRO_PROBE_BEFORE_WRITE <<<"$logs" && grep -q SEGV_ACCERR <<<"$crash"; then
          echo "MODEL_REPRODUCED $kind"
        else echo "MODEL_NOT_REPRODUCED_OR_UNVERIFIED $kind (see actual logs)"; fi;;
    esac
    adb shell am force-stop "$pkg" || true
  done
  exit "$result"
else
  exit 2
fi
