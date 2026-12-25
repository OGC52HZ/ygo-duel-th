#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Build a disposable, same-signed Android framework instrumentation APK.
# Never install this test on a user's device. No external storage permission.
set -euo pipefail
work="$1"
keystore="$2"
sdk="$ANDROID_HOME/build-tools/36.0.0"
platform="$ANDROID_HOME/platforms/android-36/android.jar"
if [ ! -f "$platform" ]; then
  yes | "$ANDROID_HOME/cmdline-tools/latest/bin/sdkmanager" --install "platforms;android-36" || test -f "$platform"
fi
mkdir -p "$work/src" "$work/classes" "$work/dex"
cat > "$work/src/AssetProbe.java" <<'JAVA'
package io.github.ogc52hz.dmgxqa.instrument;
import android.app.Activity;
import android.app.Instrumentation;
import android.content.Context;
import android.os.Bundle;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.Arrays;

public final class AssetProbe extends Instrumentation {
    private String mode;
    private static final byte[] CONFIG="DMGX_SYNTHETIC_CONFIG_V1\n".getBytes(StandardCharsets.UTF_8);
    private static final byte[] SCRIPT="DMGX_SYNTHETIC_SCRIPT_V1\n".getBytes(StandardCharsets.UTF_8);
    private static final byte[] SENTINEL="DMGX_TEST_WARM_SKIP\n".getBytes(StandardCharsets.UTF_8);
    @Override public void onCreate(Bundle args) {
        super.onCreate(args);
        mode=args==null ? "" : args.getString("mode","");
        start();
    }
    private static void check(boolean ok,String label) {
        if(!ok) throw new AssertionError(label);
    }
    @Override public void onStart() {
        Bundle result=new Bundle();
        try {
            Context context=getTargetContext();
            check("io.github.ogc52hz.dmgxduel".equals(context.getPackageName()),"wrong target");
            File base=context.getExternalFilesDir("EDOPro");
            if(base==null) base=new File(context.getFilesDir(),"EDOPro");
            File config=new File(base,"config/qa_fixture.txt");
            File script=new File(base,"script/qa_fixture.txt");
            File marker=new File(context.getFilesDir(),"assets_copied");
            check("27".equals(new String(Files.readAllBytes(marker.toPath()),StandardCharsets.US_ASCII).trim()),"checkpoint mismatch");
            switch(mode) {
                case "verify":
                    check(Arrays.equals(Files.readAllBytes(config.toPath()),CONFIG),"config mismatch");
                    check(Arrays.equals(Files.readAllBytes(script.toPath()),SCRIPT),"script mismatch");
                    break;
                case "warm_write":
                    check(Arrays.equals(Files.readAllBytes(config.toPath()),CONFIG),"before warm config mismatch");
                    check(Arrays.equals(Files.readAllBytes(script.toPath()),SCRIPT),"before warm script mismatch");
                    Files.write(config.toPath(),SENTINEL);
                    check(Arrays.equals(Files.readAllBytes(config.toPath()),SENTINEL),"sentinel write mismatch");
                    break;
                case "warm_verify":
                    check(Arrays.equals(Files.readAllBytes(config.toPath()),SENTINEL),"warm sentinel overwritten");
                    check(Arrays.equals(Files.readAllBytes(script.toPath()),SCRIPT),"warm script mismatch");
                    break;
                case "remove_script":
                    check(Arrays.equals(Files.readAllBytes(config.toPath()),SENTINEL),"before repair sentinel mismatch");
                    check(Arrays.equals(Files.readAllBytes(script.toPath()),SCRIPT),"before repair script mismatch");
                    // Only the exact synthetic test file, then its now-empty directory.
                    // Never recursively remove unknown files.
                    Files.delete(script.toPath());
                    Files.delete(script.getParentFile().toPath());
                    check(!script.exists()&&!script.getParentFile().exists(),"script directory still exists");
                    break;
                default: throw new AssertionError("unknown test action");
            }
            result.putString("result","PASS");
            result.putString("mode",mode);
            finish(Activity.RESULT_OK,result);
        } catch(Exception | AssertionError e) {
            result.putString("result","FAIL");
            result.putString("mode",mode);
            // No absolute paths, no card data: this is a synthetic test result.
            result.putString("error",e instanceof AssertionError ? String.valueOf(e.getMessage()) : e.getClass().getSimpleName());
            finish(Activity.RESULT_CANCELED,result);
        }
    }
}
JAVA
cat > "$work/AndroidManifest.xml" <<'XML'
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="io.github.ogc52hz.dmgxqa.instrument" android:versionCode="1" android:versionName="1">
  <uses-sdk android:minSdkVersion="28" android:targetSdkVersion="36"/>
  <application android:debuggable="true" android:label="DMGX disposable asset QA"/>
  <instrumentation android:name="io.github.ogc52hz.dmgxqa.instrument.AssetProbe" android:targetPackage="io.github.ogc52hz.dmgxduel" android:functionalTest="true"/>
</manifest>
XML
javac -source 8 -target 8 -cp "$platform" -d "$work/classes" "$work/src/AssetProbe.java"
"$sdk/d8" --lib "$platform" --min-api 28 --output "$work/dex" "$work/classes/io/github/ogc52hz/dmgxqa/instrument/AssetProbe.class"
"$sdk/aapt" package -f -M "$work/AndroidManifest.xml" -I "$platform" -F "$work/raw.apk"
python3 - "$work/raw.apk" "$work/dex/classes.dex" <<'PY'
import pathlib,sys,zipfile
with zipfile.ZipFile(sys.argv[1],"a") as z:z.writestr("classes.dex",pathlib.Path(sys.argv[2]).read_bytes(),compress_type=zipfile.ZIP_STORED)
PY
"$sdk/zipalign" -f 4 "$work/raw.apk" "$work/aligned.apk"
"$sdk/apksigner" sign --ks "$keystore" --ks-pass pass:synthetic-test-only --key-pass pass:synthetic-test-only --out "$work/instrument.apk" "$work/aligned.apk"
"$sdk/apksigner" verify "$work/instrument.apk"
echo "PASS built same-signed disposable Android instrumentation for app-context synthetic files only"
