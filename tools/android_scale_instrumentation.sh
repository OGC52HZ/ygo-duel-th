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
cat > "$work/src/ScaleProbe.java" <<'JAVA'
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

public final class ScaleProbe extends Instrumentation {
    private String mode;
    static final String[] ROOTS={"script","pics","textures","deck","expansions","qa_resources"};
    static final int[] SAMPLES={0,1,17,127,511,998,999};
    static final byte[] CONFIG="DMGX_SYNTHETIC_CONFIG_V1\n".getBytes(StandardCharsets.UTF_8);
    static final byte[] SCRIPT="DMGX_SYNTHETIC_SCRIPT_V1\n".getBytes(StandardCharsets.UTF_8);
    static final byte[] WARM="DMGX_SCALE_WARM_CHANGE\n".getBytes(StandardCharsets.UTF_8);
    static final byte[] USER="DMGX_SCALE_NONMANIFEST_USER_DATA\n".getBytes(StandardCharsets.UTF_8);
    @Override public void onCreate(Bundle args){super.onCreate(args);mode=args.getString("mode","");start();}
    static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
    static File folder(File base,int g){return new File(base,ROOTS[g%ROOTS.length]+String.format(Locale.ROOT,"/QAData%02d",g));}
    static String fname(int j){return String.format(Locale.ROOT,"resource%04d.bin",j);}
    static byte[] payload(int g,int j)throws Exception{
        MessageDigest d=MessageDigest.getInstance("SHA-256");
        byte[] bytes=new byte[7168];
        for(int k=0;k<224;k++){
            byte[] block=d.digest(("DMGX-QA-SCALE-V1:"+g+":"+j+":"+k).getBytes(StandardCharsets.US_ASCII));
            System.arraycopy(block,0,bytes,k*32,32);
        }
        return bytes;
    }
    static byte[] read(File f)throws Exception{return Files.readAllBytes(f.toPath());}
    static void equals(File f,byte[] expected,String label)throws Exception{check(Arrays.equals(read(f),expected),label);}
    static void verify(File base,Bundle result)throws Exception{
        long total=0;int count=0,hashes=0;
        MessageDigest digest=MessageDigest.getInstance("SHA-256");
        for(int g=0;g<36;g++){
            File dir=folder(base,g);File[] files=dir.listFiles();
            check(files!=null && files.length==1000,"group count mismatch "+g);
            Set<String> names=new HashSet<>();
            for(File f:files){check(f.isFile() && f.length()==7168,"file size/type mismatch "+g);names.add(f.getName());count++;total+=f.length();}
            for(int j=0;j<1000;j++)check(names.contains(fname(j)),"case-sensitive generated path missing "+g+" "+j);
            for(int j:SAMPLES){
                byte[] actual=read(new File(dir,fname(j)));
                byte[] expected=payload(g,j);
                check(Arrays.equals(digest.digest(actual),digest.digest(expected)) && Arrays.equals(actual,expected),"sample SHA/byte mismatch "+g+" "+j);
                hashes++;
            }
        }
        check(count==36000 && total==258048000 && hashes==252,"totals mismatch");
        result.putInt("files",count);result.putLong("bytes",total);result.putInt("sample_hashes",hashes);
    }
    @Override public void onStart(){
        Bundle result=new Bundle();result.putString("mode",mode);
        try{
            Context c=getTargetContext();check("io.github.ogc52hz.dmgxduel".equals(c.getPackageName()),"wrong package");
            File base=c.getExternalFilesDir("EDOPro");if(base==null)base=new File(c.getFilesDir(),"EDOPro");
            File config=new File(base,"config/qa_fixture.txt"),script=new File(base,"script/qa_fixture.txt"),user=new File(base,"config/qa_scale_user.txt");
            check("27".equals(new String(read(new File(c.getFilesDir(),"assets_copied")),StandardCharsets.US_ASCII).trim()),"checkpoint invalid");
            switch(mode){
                case "verify_first":
                    equals(config,CONFIG,"initial config");equals(script,SCRIPT,"initial script");check(!user.exists(),"unexpected extra fixture");verify(base,result);break;
                case "warm_write":
                    equals(config,CONFIG,"before warm config");Files.write(config.toPath(),WARM);Files.write(user.toPath(),USER);break;
                case "verify_warm":
                    equals(config,WARM,"warm changed config was overwritten");equals(user,USER,"warm user data missing");equals(script,SCRIPT,"warm script");verify(base,result);break;
                case "remove_script":{
                    equals(config,WARM,"before repair config");equals(user,USER,"before repair user data");
                    // Remove only the 6 known generated groups and fixture file.
                    // Refuse unknown file/directory content in this disposable AVD.
                    for(int g=0;g<36;g+=ROOTS.length){
                        File dir=folder(base,g);File[] files=dir.listFiles();
                        check(files!=null && files.length==1000,"unexpected repair group contents");
                        for(int j=0;j<1000;j++)Files.delete(new File(dir,fname(j)).toPath());
                        Files.delete(dir.toPath());
                    }
                    Files.delete(script.toPath());Files.delete(script.getParentFile().toPath());
                    check(!script.getParentFile().exists(),"required directory not removed");break;
                }
                case "verify_repair":
                    equals(user,USER,"repair lost nonmanifest user data");equals(script,SCRIPT,"repair script missing");
                    // Re-copy can overwrite a packaged fixture file; record which, rather than hide it.
                    byte[] current=read(config);
                    if(Arrays.equals(current,CONFIG))result.putString("packaged_config","restored_from_APK");
                    else if(Arrays.equals(current,WARM))result.putString("packaged_config","kept_user_change");
                    else throw new AssertionError("repair packaged config unexpected");
                    verify(base,result);break;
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
  <application android:debuggable="true" android:label="DMGX disposable scale QA"/>
  <instrumentation android:name="io.github.ogc52hz.dmgxqa.instrument.ScaleProbe" android:targetPackage="io.github.ogc52hz.dmgxduel" android:functionalTest="true"/>
</manifest>
XML
javac -source 8 -target 8 -cp "$platform" -d "$work/classes" "$work/src/ScaleProbe.java"
"$sdk/d8" --lib "$platform" --min-api 28 --output "$work/dex" "$work/classes/io/github/ogc52hz/dmgxqa/instrument/ScaleProbe.class"
"$sdk/aapt" package -f -M "$work/AndroidManifest.xml" -I "$platform" -F "$work/raw.apk"
python3 - "$work/raw.apk" "$work/dex/classes.dex" <<'PY'
import pathlib,sys,zipfile
with zipfile.ZipFile(sys.argv[1],"a") as z:z.writestr("classes.dex",pathlib.Path(sys.argv[2]).read_bytes(),compress_type=zipfile.ZIP_STORED)
PY
"$sdk/zipalign" -f 4 "$work/raw.apk" "$work/aligned.apk"
"$sdk/apksigner" sign --ks "$keystore" --ks-pass pass:synthetic-test-only --key-pass pass:synthetic-test-only --out "$work/instrument.apk" "$work/aligned.apk"
"$sdk/apksigner" verify "$work/instrument.apk"
echo "PASS built same-signed disposable Android instrumentation for app-context synthetic scale fixture files only"
