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
cat > "$work/src/Scale52Probe.java" <<'JAVA'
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
import java.util.HashSet;
import java.util.Locale;
import java.util.Set;
public final class Scale52Probe extends Instrumentation {
    private String mode;
    static final String[] GROUPS={"reference","script_like","expansion_like"};
    static final int[] COUNTS={25500,21000,5500};
    static final byte[] CONFIG="DMGX_SYNTHETIC_CONFIG_V1\n".getBytes(StandardCharsets.UTF_8);
    static final byte[] SCRIPT="DMGX_SYNTHETIC_SCRIPT_V1\n".getBytes(StandardCharsets.UTF_8);
    static final byte[] WARM="GTO_SCALE52_WARM_CHANGE\n".getBytes(StandardCharsets.UTF_8);
    static final byte[] USER="GTO_SCALE52_NONMANIFEST_USER_DATA\n".getBytes(StandardCharsets.UTF_8);
    @Override public void onCreate(Bundle args){super.onCreate(args);mode=args.getString("mode","");start();}
    static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
    static File folder(File base,int g){return new File(base,"qa_resources/"+GROUPS[g]);}
    static String fname(int j){return String.format(Locale.ROOT,"resource%05d.bin",j);}
    static byte[] payload(int g,int j)throws Exception{
        MessageDigest d=MessageDigest.getInstance("SHA-256");
        byte[] bytes=new byte[3328];
        for(int k=0;k<104;k++){
            byte[] block=d.digest(("GTO-QA-SCALE52-V1:"+g+":"+j+":"+k).getBytes(StandardCharsets.US_ASCII));
            System.arraycopy(block,0,bytes,k*32,32);
        }
        return bytes;
    }
    static byte[] read(File f)throws Exception{return Files.readAllBytes(f.toPath());}
    static void equals(File f,byte[] expected,String label)throws Exception{check(Arrays.equals(read(f),expected),label);}
    static void verify(File base,Bundle result)throws Exception{
        long total=0;int count=0,hashes=0;
        MessageDigest digest=MessageDigest.getInstance("SHA-256");
        for(int g=0;g<GROUPS.length;g++){
            File[] files=folder(base,g).listFiles();
            check(files!=null && files.length==COUNTS[g],"group count mismatch "+g);
            Set<String> names=new HashSet<>();
            for(File f:files){check(f.isFile() && f.length()==3328,"file size/type mismatch "+g);names.add(f.getName());count++;total+=f.length();}
            for(int j=0;j<COUNTS[g];j++)check(names.contains(fname(j)),"generated path missing "+g+" "+j);
            for(int k=0;k<100;k++){
                int j=k*(COUNTS[g]-1)/99;
                byte[] actual=read(new File(folder(base,g),fname(j))),expected=payload(g,j);
                check(Arrays.equals(digest.digest(actual),digest.digest(expected)) && Arrays.equals(actual,expected),"sample SHA/byte mismatch "+g+" "+j);
                hashes++;
            }
        }
        check(count==52000 && total==173056000 && hashes==300,"totals mismatch");
        result.putInt("files",count);result.putLong("bytes",total);result.putInt("sample_hashes",hashes);
    }
    @Override public void onStart(){
        Bundle result=new Bundle();result.putString("mode",mode);
        try{
            Context c=getTargetContext();check("io.github.ogc52hz.dmgxduel".equals(c.getPackageName()),"wrong package");
            File base=c.getExternalFilesDir("EDOPro");if(base==null)base=new File(c.getFilesDir(),"EDOPro");
            File config=new File(base,"config/qa_fixture.txt"),script=new File(base,"script/qa_fixture.txt"),user=new File(base,"config/qa_scale52_user.txt");
            check("27".equals(new String(read(new File(c.getFilesDir(),"assets_copied")),StandardCharsets.US_ASCII).trim()),"checkpoint invalid");
            switch(mode){
                case "verify_first":equals(config,CONFIG,"initial config");equals(script,SCRIPT,"initial script");check(!user.exists(),"unexpected extra fixture");verify(base,result);break;
                case "warm_write":equals(config,CONFIG,"before warm config");Files.write(config.toPath(),WARM);Files.write(user.toPath(),USER);break;
                case "verify_warm":equals(config,WARM,"warm config overwritten");equals(user,USER,"warm user data missing");equals(script,SCRIPT,"warm script");verify(base,result);break;
                default:throw new AssertionError("unknown scale probe mode");
            }
            result.putString("result","PASS");finish(Activity.RESULT_OK,result);
        }catch(Exception|AssertionError e){result.putString("result","FAIL");result.putString("error",e instanceof AssertionError?String.valueOf(e.getMessage()):e.getClass().getSimpleName());finish(Activity.RESULT_CANCELED,result);}
    }
}
JAVA
cat > "$work/AndroidManifest.xml" <<'XML'
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="io.github.ogc52hz.dmgxqa.instrument" android:versionCode="1" android:versionName="1">
  <uses-sdk android:minSdkVersion="28" android:targetSdkVersion="36"/>
  <application android:debuggable="true" android:label="GTO disposable 52000-path QA"/>
  <instrumentation android:name="io.github.ogc52hz.dmgxqa.instrument.Scale52Probe" android:targetPackage="io.github.ogc52hz.dmgxduel" android:functionalTest="true"/>
</manifest>
XML
javac -source 8 -target 8 -cp "$platform" -d "$work/classes" "$work/src/Scale52Probe.java"
"$sdk/d8" --lib "$platform" --min-api 28 --output "$work/dex" "$work/classes/io/github/ogc52hz/dmgxqa/instrument/Scale52Probe.class"
"$sdk/aapt" package -f -M "$work/AndroidManifest.xml" -I "$platform" -F "$work/raw.apk"
python3 - "$work/raw.apk" "$work/dex/classes.dex" <<'PY'
import pathlib,sys,zipfile
with zipfile.ZipFile(sys.argv[1],"a") as z:z.writestr("classes.dex",pathlib.Path(sys.argv[2]).read_bytes(),compress_type=zipfile.ZIP_STORED)
PY
"$sdk/zipalign" -f 4 "$work/raw.apk" "$work/aligned.apk"
"$sdk/apksigner" sign --ks "$keystore" --ks-pass pass:synthetic-test-only --key-pass pass:synthetic-test-only --out "$work/instrument.apk" "$work/aligned.apk"
"$sdk/apksigner" verify "$work/instrument.apk"
echo "PASS built same-signed disposable Android instrumentation for app-context synthetic scale fixture files only"

