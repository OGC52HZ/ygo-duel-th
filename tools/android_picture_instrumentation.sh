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
cat > "$work/src/PictureProbe.java" <<'JAVA'
package io.github.ogc52hz.dmgxqa.instrument;
import android.app.Activity;
import android.app.Instrumentation;
import android.content.Context;
import android.os.Bundle;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.security.MessageDigest;
import java.util.Arrays;

public final class PictureProbe extends Instrumentation {
    private String mode, oldsha, newsha;
    @Override public void onCreate(Bundle args) {
        super.onCreate(args);mode=args.getString("mode","");oldsha=args.getString("oldsha","");newsha=args.getString("newsha","");start();
    }
    static void check(boolean value,String label){if(!value)throw new AssertionError(label);}
    static String sha(File f)throws Exception{
        byte[] digest=MessageDigest.getInstance("SHA-256").digest(Files.readAllBytes(f.toPath()));
        StringBuilder b=new StringBuilder();
        for(byte x:digest)b.append(String.format("%02x",x & 255));
        return b.toString();
    }
    @Override public void onStart(){
        Bundle result=new Bundle();result.putString("mode",mode);
        try{
            Context c=getTargetContext();
            check("io.github.ogc52hz.dmgxduel".equals(c.getPackageName()),"wrong package");
            File base=c.getExternalFilesDir("EDOPro");if(base==null)base=new File(c.getFilesDir(),"EDOPro");
            File pics=new File(base,"pics"),old=new File(pics,"900000000.png"),missing=new File(pics,"900000039.png");
            check(sha(old).equals(oldsha),"original image changed");
            check(!missing.exists(),"root path should not be overwritten");
            check("27".equals(new String(Files.readAllBytes(new File(c.getFilesDir(),"assets_copied").toPath()),StandardCharsets.US_ASCII).trim()),"checkpoint invalid");
            check("DMGX_SYNTHETIC_CONFIG_V1\n".equals(new String(Files.readAllBytes(new File(base,"config/qa_fixture.txt").toPath()),StandardCharsets.UTF_8)),"config changed");
            File imports=new File(pics,"dmgx-imported"),stage=new File(pics,".dmgx-import-staging");
            File[] all=imports.listFiles();
            if("before".equals(mode)){
                check(all==null || all.length==0,"unexpected pre-existing import");
            }else if("after".equals(mode)){
                check(all!=null && all.length==1,"exactly one committed set required");
                File set=all[0];
                check(set.isDirectory() && set.getName().matches("[0-9a-f-]{36}"),"invalid set");
                check(Arrays.equals(Files.readAllBytes(new File(set,".dmgx-complete").toPath()),new byte[]{49}),"missing complete marker");
                check(sha(new File(set,"900000039.png")).equals(newsha),"new image bytes mismatch");
                check(!new File(set,"900000000.png").exists(),"existing image duplicated");
                check(!new File(set,"900000040.png").exists(),"invalid ZIP partially committed");
                File[] staged=stage.listFiles();check(staged!=null && staged.length==0,"staging not cleaned");
                check(set.listFiles().length==2,"unexpected files in imported set");
            }else throw new AssertionError("unknown mode");
            result.putString("result","PASS");finish(Activity.RESULT_OK,result);
        }catch(Exception|AssertionError e){result.putString("result","FAIL");result.putString("error",e instanceof AssertionError?String.valueOf(e.getMessage()):e.getClass().getSimpleName());finish(Activity.RESULT_CANCELED,result);}
    }
}
JAVA
cat > "$work/AndroidManifest.xml" <<'XML'
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="io.github.ogc52hz.dmgxqa.instrument" android:versionCode="1" android:versionName="1">
  <uses-sdk android:minSdkVersion="28" android:targetSdkVersion="36"/>
  <application android:debuggable="true" android:label="DMGX disposable picture QA"/>
  <instrumentation android:name="io.github.ogc52hz.dmgxqa.instrument.PictureProbe" android:targetPackage="io.github.ogc52hz.dmgxduel" android:functionalTest="true"/>
</manifest>
XML
javac -source 8 -target 8 -cp "$platform" -d "$work/classes" "$work/src/PictureProbe.java"
"$sdk/d8" --lib "$platform" --min-api 28 --output "$work/dex" "$work/classes/io/github/ogc52hz/dmgxqa/instrument/PictureProbe.class"
"$sdk/aapt" package -f -M "$work/AndroidManifest.xml" -I "$platform" -F "$work/raw.apk"
python3 - "$work/raw.apk" "$work/dex/classes.dex" <<'PY'
import pathlib,sys,zipfile
with zipfile.ZipFile(sys.argv[1],"a") as z:z.writestr("classes.dex",pathlib.Path(sys.argv[2]).read_bytes(),compress_type=zipfile.ZIP_STORED)
PY
"$sdk/zipalign" -f 4 "$work/raw.apk" "$work/aligned.apk"
"$sdk/apksigner" sign --ks "$keystore" --ks-pass pass:synthetic-test-only --key-pass pass:synthetic-test-only --out "$work/instrument.apk" "$work/aligned.apk"
"$sdk/apksigner" verify "$work/instrument.apk"
echo "PASS built same-signed disposable Android instrumentation for app-context synthetic picture import files only"
