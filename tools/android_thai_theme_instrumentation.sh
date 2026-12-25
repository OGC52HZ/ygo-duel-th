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
cat > "$work/src/ThaiThemeProbe.java" <<'JAVA'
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

public final class ThaiThemeProbe extends Instrumentation {
    private String mode,oldsha,newsha,oldtheme,newtheme;
    static final byte[] USER="DMGX_QA_THEME_USER_SETTING_PRESERVE\n".getBytes(StandardCharsets.UTF_8);
    static final byte[] CONFIG="DMGX_SYNTHETIC_CONFIG_V1\n".getBytes(StandardCharsets.UTF_8);
    @Override public void onCreate(Bundle args){
        super.onCreate(args);mode=args.getString("mode","");oldsha=args.getString("oldsha","");newsha=args.getString("newsha","");oldtheme=args.getString("oldtheme","");newtheme=args.getString("newtheme","");start();
    }
    static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
    static byte[] read(File f)throws Exception{return Files.readAllBytes(f.toPath());}
    static String sha(File f)throws Exception{
        byte[] d=MessageDigest.getInstance("SHA-256").digest(read(f));StringBuilder s=new StringBuilder();for(byte b:d)s.append(String.format("%02x",b&255));return s.toString();
    }
    static boolean allowed(String s){return s.equals("QAClassic")||s.equals("QANeonTech")||s.equals("QASolarMetal");}
    @Override public void onStart(){
        Bundle result=new Bundle();result.putString("mode",mode);
        try{
            Context c=getTargetContext();check("io.github.ogc52hz.dmgxduel".equals(c.getPackageName()),"wrong package");
            File base=c.getExternalFilesDir("EDOPro");if(base==null)base=new File(c.getFilesDir(),"EDOPro");
            File marker=new File(c.getFilesDir(),"assets_copied"),system=new File(base,"config/system.conf"),config=new File(base,"config/qa_fixture.txt"),user=new File(base,"config/qa_theme_user.txt");
            check("27".equals(new String(read(marker),StandardCharsets.US_ASCII).trim()),"checkpoint");
            check(allowed(oldtheme)&&allowed(newtheme),"unexpected theme");
            check(sha(system).equals(oldsha),"previous config bytes mismatch");
            check(Arrays.equals(read(config),CONFIG),"packaged sentinel changed");
            if("seed".equals(mode)){
                check(!user.exists(),"unexpected user fixture");
                Files.write(user.toPath(),USER);
            }else if("switch".equals(mode)){
                check(Arrays.equals(read(user),USER),"user sentinel changed");
                String text=new String(read(system),StandardCharsets.UTF_8);
                String old="skin = "+oldtheme+"\n", next="skin = "+newtheme+"\n";
                check(text.indexOf(old)>=0&&text.indexOf(old)==text.lastIndexOf(old),"exact skin key not found");
                Files.write(system.toPath(),text.replace(old,next).getBytes(StandardCharsets.UTF_8));
            }else if(!"verify".equals(mode))throw new AssertionError("unknown mode");
            check(Arrays.equals(read(user),USER),"user sentinel lost");check(sha(system).equals(newsha),"other config settings changed");
            result.putString("theme",newtheme);result.putString("result","PASS");finish(Activity.RESULT_OK,result);
        }catch(Exception|AssertionError e){result.putString("result","FAIL");result.putString("error",e instanceof AssertionError?String.valueOf(e.getMessage()):e.getClass().getSimpleName());finish(Activity.RESULT_CANCELED,result);}
    }
}
JAVA
cat > "$work/AndroidManifest.xml" <<'XML'
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="io.github.ogc52hz.dmgxqa.instrument" android:versionCode="1" android:versionName="1">
  <uses-sdk android:minSdkVersion="28" android:targetSdkVersion="36"/>
  <application android:debuggable="true" android:label="DMGX disposable Thai theme QA"/>
  <instrumentation android:name="io.github.ogc52hz.dmgxqa.instrument.ThaiThemeProbe" android:targetPackage="io.github.ogc52hz.dmgxduel" android:functionalTest="true"/>
</manifest>
XML
javac -source 8 -target 8 -cp "$platform" -d "$work/classes" "$work/src/ThaiThemeProbe.java"
"$sdk/d8" --lib "$platform" --min-api 28 --output "$work/dex" "$work/classes/io/github/ogc52hz/dmgxqa/instrument/ThaiThemeProbe.class"
"$sdk/aapt" package -f -M "$work/AndroidManifest.xml" -I "$platform" -F "$work/raw.apk"
python3 - "$work/raw.apk" "$work/dex/classes.dex" <<'PY'
import pathlib,sys,zipfile
with zipfile.ZipFile(sys.argv[1],"a") as z:z.writestr("classes.dex",pathlib.Path(sys.argv[2]).read_bytes(),compress_type=zipfile.ZIP_STORED)
PY
"$sdk/zipalign" -f 4 "$work/raw.apk" "$work/aligned.apk"
"$sdk/apksigner" sign --ks "$keystore" --ks-pass pass:synthetic-test-only --key-pass pass:synthetic-test-only --out "$work/instrument.apk" "$work/aligned.apk"
"$sdk/apksigner" verify "$work/instrument.apk"
echo "PASS built same-signed disposable Android instrumentation for app-context synthetic Thai theme config only"
