#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Disposable synthetic control: Java-only vs exact public ARM64 assetcopier ABI.
set -euo pipefail
mode="$1"
work="$2"
if [ "$mode" = prepare ]; then
  base="$3"
  keystore="$4"
  sdk="$ANDROID_HOME/build-tools/36.0.0"
  platform="$ANDROID_HOME/platforms/android-36/android.jar"
  if [ ! -f "$platform" ]; then
    yes | "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" --install "platforms;android-36" || test -f "$platform"
  fi
  mkdir -p "$work/classes" "$work/dex" "$work/src"
  cat > "$work/src/ControlActivity.java" <<'JAVA'
package io.github.ogc52hz.dmgxcontrol;
import android.app.Activity;
import android.os.Bundle;
import android.os.Process;
import android.util.Log;
import android.widget.TextView;
public class ControlActivity extends Activity {
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        boolean probe = getIntent().getBooleanExtra("native_probe",false);
        String result = "JAVA_ONCREATE_OK";
        Log.i("DMGXControl", result+" process64="+Process.is64Bit()+" probe="+probe);
        if(probe) {
            try { System.loadLibrary("assetcopier"); result="ARM64_LOADER_OK"; }
            catch(LinkageError | SecurityException e) { result="ARM64_LOADER_FAILED"; }
            Log.i("DMGXControl",result);
        }
        TextView view=new TextView(this);
        view.setText(result);
        setContentView(view);
    }
}
JAVA
  javac -source 8 -target 8 -cp "$platform" -d "$work/classes" "$work/src/ControlActivity.java"
  "$sdk/d8" --lib "$platform" --min-api 28 --output "$work/dex" "$work/classes/io/github/ogc52hz/dmgxcontrol/ControlActivity.class"
  for kind in plain arm; do
    pkg="io.github.ogc52hz.dmgxcontrol.$kind"
    cat > "$work/AndroidManifest.xml" <<XML
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="$pkg" android:versionCode="1" android:versionName="1">
  <uses-sdk android:minSdkVersion="28" android:targetSdkVersion="36"/>
  <application android:debuggable="true" android:label="DMGX synthetic control" android:theme="@android:style/Theme.Material.Light.NoActionBar">
    <activity android:name="io.github.ogc52hz.dmgxcontrol.ControlActivity" android:exported="true"/>
  </application>
</manifest>
XML
    "$sdk/aapt" package -f -M "$work/AndroidManifest.xml" -I "$platform" -F "$work/$kind-raw.apk"
    python3 - "$work/$kind-raw.apk" "$work/dex/classes.dex" "$base" "$kind" <<'PY'
import sys,zipfile,pathlib,hashlib
apk,dex,base,kind=sys.argv[1:]
assert hashlib.sha256(pathlib.Path(base).read_bytes()).hexdigest()=="875a9464921e647a8b1a753ca0141bc77d00860a000ea5444e3c1babfab1bc77"
with zipfile.ZipFile(apk,"a") as out:
 out.writestr("classes.dex",pathlib.Path(dex).read_bytes(),compress_type=zipfile.ZIP_STORED)
 if kind=="arm":
  with zipfile.ZipFile(base) as z:
   lib=z.read("lib/arm64-v8a/libassetcopier.so")
  out.writestr("lib/arm64-v8a/libassetcopier.so",lib,compress_type=zipfile.ZIP_STORED)
PY
    "$sdk/zipalign" -f -P 16 4 "$work/$kind-raw.apk" "$work/$kind-aligned.apk"
    "$sdk/apksigner" sign --ks "$keystore" --ks-pass pass:synthetic-test-only --key-pass pass:synthetic-test-only --out "$work/$kind.apk" "$work/$kind-aligned.apk"
    "$sdk/apksigner" verify "$work/$kind.apk"
  done
  echo "PASS prepared independent Java-only and public ARM64 native-loader control apps (synthetic, no user data)"
elif [ "$mode" = runtime ]; then
  test "$(adb shell getprop ro.kernel.qemu | tr -d '\r')" = 1 || test "$(adb shell getprop ro.boot.qemu | tr -d '\r')" = 1
  for kind in plain arm; do
    pkg="io.github.ogc52hz.dmgxcontrol.$kind"
    echo "=== CONTROL $kind ==="
    adb logcat -c
    adb install --no-streaming "$work/$kind.apk" || { echo "CONTROL_INSTALL_FAILED $kind"; continue; }
    args=()
    [ "$kind" != arm ] || args=(--ez native_probe true)
    adb shell am start -W -n "$pkg/io.github.ogc52hz.dmgxcontrol.ControlActivity" "${args[@]}" || true
    sleep 5
    adb shell dumpsys package "$pkg" | grep -E 'primaryCpuAbi=|secondaryCpuAbi=' | head -4 || true
    adb shell pidof "$pkg" >/dev/null && echo CONTROL_PROCESS_ALIVE || echo CONTROL_PROCESS_DEAD
    adb logcat -d -s DMGXControl:I | grep -E 'JAVA_ONCREATE_OK|ARM64_LOADER' || true
    adb shell dumpsys activity exit-info "$pkg" | grep -Ei 'reason=|subreason=|description=|status=|importance=' | head -15 || true
    adb logcat -b crash -d | tail -40 || true
    adb shell am force-stop "$pkg" || true
  done
else
  echo "Usage: $0 prepare <dir> <public-code-only.apk> <ephemeral-test-keystore> | runtime <dir>" >&2
  exit 2
fi
