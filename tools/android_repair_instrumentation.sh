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
cat > "$work/src/RepairProbe.java" <<'JAVA'
package io.github.ogc52hz.dmgxqa.instrument;
import android.app.Activity;
import android.app.Instrumentation;
import android.content.Context;
import android.os.Bundle;
import java.io.File;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.StandardOpenOption;
import java.security.MessageDigest;
import java.util.Arrays;

public final class RepairProbe extends Instrumentation {
    private String mode,systemsha,editedsha;
    static final byte[] CONFIG="DMGX_SYNTHETIC_CONFIG_V1\n".getBytes(StandardCharsets.UTF_8);
    static final byte[] SCRIPT="DMGX_SYNTHETIC_SCRIPT_V1\n".getBytes(StandardCharsets.UTF_8);
    static final byte[] USER_SYSTEM="\n# DMGX_QA_USER_SYSTEM_SENTINEL\n".getBytes(StandardCharsets.UTF_8);
    static final byte[] USER_DECK="#created by user QA\n#main\n900000001\n#extra\n!side\n".getBytes(StandardCharsets.UTF_8);
    static final byte[] USER_REPLAY="DMGX_QA_EDITED_REPLAY_INERT\n".getBytes(StandardCharsets.UTF_8);
    static final byte[] DEFAULT_REPLAY="DMGX_QA_PACKAGED_REPLAY_INERT\n".getBytes(StandardCharsets.UTF_8);
    static final byte[] MISSING_DECK="# synthetic packaged deck fixture\n#main\n900000000\n#extra\n!side\n".getBytes(StandardCharsets.UTF_8);
    static final byte[] USER_EXTRA="DMGX_QA_NONMANIFEST_USER_FILE\n".getBytes(StandardCharsets.UTF_8);
    static final byte[] IMMUTABLE_EDIT="DMGX_QA_MUTATED_IMMUTABLE\n".getBytes(StandardCharsets.UTF_8);
    @Override public void onCreate(Bundle args){super.onCreate(args);mode=args.getString("mode","");systemsha=args.getString("systemsha","");editedsha=args.getString("editedsha","");start();}
    static void check(boolean b,String m){if(!b)throw new AssertionError(m);}
    static byte[] read(File f)throws Exception{return Files.readAllBytes(f.toPath());}
    static void equals(File f,byte[] expected,String label)throws Exception{check(Arrays.equals(read(f),expected),label);}
    static String sha(File f)throws Exception{
        byte[] d=MessageDigest.getInstance("SHA-256").digest(read(f));StringBuilder s=new StringBuilder();for(byte b:d)s.append(String.format("%02x",b&255));return s.toString();
    }
    static void write(File f,byte[] b)throws Exception{Files.write(f.toPath(),b);}
    void verifyUser(File system,File deck,File replay,File extra,boolean defaultSystem)throws Exception{
        check(sha(system).equals(defaultSystem?systemsha:editedsha),"system.conf bytes changed");
        equals(deck,USER_DECK,"existing deck overwritten");
        equals(replay,USER_REPLAY,"existing replay overwritten");
        equals(extra,USER_EXTRA,"nonmanifest user data lost");
    }
    @Override public void onStart(){
        Bundle result=new Bundle();result.putString("mode",mode);
        try{
            Context c=getTargetContext();check("io.github.ogc52hz.dmgxduel".equals(c.getPackageName()),"wrong package");
            File base=c.getExternalFilesDir("EDOPro");if(base==null)base=new File(c.getFilesDir(),"EDOPro");
            File marker=new File(c.getFilesDir(),"assets_copied");
            File system=new File(base,"config/system.conf"),config=new File(base,"config/qa_fixture.txt");
            File deck=new File(base,"deck/QA40.ydk"),missing=new File(base,"deck/QA-missing.ydk");
            File replay=new File(base,"replay/QA-replay.yrp"),extra=new File(base,"config/qa_user_file.txt");
            File script=new File(base,"script/qa_fixture.txt");
            String checkpoint=new String(read(marker),StandardCharsets.US_ASCII).trim();
            check(checkpoint.equals(mode.equals("verify_failed_repair")?"pending":"27"),"checkpoint mismatch: "+checkpoint);
            switch(mode){
                case "verify_first":
                    check(sha(system).equals(systemsha),"initial system.conf bytes");
                    check(deck.isFile(),"initial packaged deck");equals(replay,DEFAULT_REPLAY,"initial replay");
                    equals(missing,MISSING_DECK,"initial missing-deck fixture");equals(config,CONFIG,"initial config");equals(script,SCRIPT,"initial script");
                    check(!extra.exists(),"unexpected user file on clean install");break;
                case "edit_existing":
                    check(sha(system).equals(systemsha),"before user edit");
                    Files.write(system.toPath(),USER_SYSTEM,StandardOpenOption.APPEND);
                    write(deck,USER_DECK);write(replay,USER_REPLAY);write(extra,USER_EXTRA);write(config,IMMUTABLE_EDIT);
                    verifyUser(system,deck,replay,extra,false);break;
                case "verify_warm":
                    verifyUser(system,deck,replay,extra,false);equals(config,IMMUTABLE_EDIT,"warm immutable fixture overwritten");equals(script,SCRIPT,"warm script");break;
                case "remove_script":
                    verifyUser(system,deck,replay,extra,false);
                    write(config,IMMUTABLE_EDIT);
                    Files.delete(script.toPath());
                    Files.delete(new File(base,"script/constant.lua").toPath());
                    Files.delete(new File(base,"script/utility.lua").toPath());
                    Files.delete(script.getParentFile().toPath());
                    Files.delete(missing.toPath());
                    check(!script.getParentFile().exists()&&!missing.exists(),"required/missing fixtures not removed");break;
                case "verify_repair":
                    verifyUser(system,deck,replay,extra,false);
                    equals(config,CONFIG,"immutable config not refreshed");equals(script,SCRIPT,"script not repaired");equals(missing,MISSING_DECK,"missing packaged deck not restored");break;
                case "remove_system":
                    verifyUser(system,deck,replay,extra,false);
                    Files.delete(system.toPath());write(config,IMMUTABLE_EDIT);
                    check(!system.exists()&&system.getParentFile().isDirectory()&&script.getParentFile().isDirectory(),"missing system only precondition");break;
                case "verify_missing_system":
                    verifyUser(system,deck,replay,extra,true);equals(config,CONFIG,"immutable stale after missing system repair");equals(script,SCRIPT,"script disturbed");break;
                case "simulate_upgrade":
                    verifyUser(system,deck,replay,extra,true);
                    Files.write(system.toPath(),USER_SYSTEM,StandardOpenOption.APPEND);write(config,IMMUTABLE_EDIT);
                    write(marker,"26".getBytes(StandardCharsets.US_ASCII));break;
                case "verify_failed_repair":
                    verifyUser(system,deck,replay,extra,false);
                    // The absent last entry occurs after required dirs and packaged files were recreated.
                    equals(script,SCRIPT,"required directory not recreated before failure");
                    equals(config,CONFIG,"immutable not copied before failure");equals(missing,MISSING_DECK,"missing packaged deck not copied before failure");
                    break;
                default:throw new AssertionError("unknown mode");
            }
            result.putString("result","PASS");finish(Activity.RESULT_OK,result);
        }catch(Exception|AssertionError e){result.putString("result","FAIL");result.putString("error",e instanceof AssertionError?String.valueOf(e.getMessage()):e.getClass().getSimpleName());finish(Activity.RESULT_CANCELED,result);}
    }
}
JAVA
cat > "$work/AndroidManifest.xml" <<'XML'
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="io.github.ogc52hz.dmgxqa.instrument" android:versionCode="1" android:versionName="1">
  <uses-sdk android:minSdkVersion="28" android:targetSdkVersion="36"/>
  <application android:debuggable="true" android:label="DMGX disposable repair QA"/>
  <instrumentation android:name="io.github.ogc52hz.dmgxqa.instrument.RepairProbe" android:targetPackage="io.github.ogc52hz.dmgxduel" android:functionalTest="true"/>
</manifest>
XML
javac -source 8 -target 8 -cp "$platform" -d "$work/classes" "$work/src/RepairProbe.java"
"$sdk/d8" --lib "$platform" --min-api 28 --output "$work/dex" "$work/classes/io/github/ogc52hz/dmgxqa/instrument/RepairProbe.class"
"$sdk/aapt" package -f -M "$work/AndroidManifest.xml" -I "$platform" -F "$work/raw.apk"
python3 - "$work/raw.apk" "$work/dex/classes.dex" <<'PY'
import pathlib,sys,zipfile
with zipfile.ZipFile(sys.argv[1],"a") as z:z.writestr("classes.dex",pathlib.Path(sys.argv[2]).read_bytes(),compress_type=zipfile.ZIP_STORED)
PY
"$sdk/zipalign" -f 4 "$work/raw.apk" "$work/aligned.apk"
"$sdk/apksigner" sign --ks "$keystore" --ks-pass pass:synthetic-test-only --key-pass pass:synthetic-test-only --out "$work/instrument.apk" "$work/aligned.apk"
"$sdk/apksigner" verify "$work/instrument.apk"
echo "PASS built same-signed disposable Android instrumentation for app-context synthetic repair policy fixtures only"
