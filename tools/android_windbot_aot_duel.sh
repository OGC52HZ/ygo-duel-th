#!/usr/bin/env bash
# SPDX-License-Identifier: AGPL-3.0-or-later
# Isolated synthetic runtime smoke for experimental Bionic WindBot NativeAOT.
# No actual EDOPro APK or user material; loopback-only authored native host duel.
set -euo pipefail
mode="$1"
work="$2"
if [ "$mode" = prepare ]; then
  aot="$3"
  room="$4"
  fixture="$5"
  sdk="$ANDROID_HOME/build-tools/36.0.0"
  platform="$ANDROID_HOME/platforms/android-36/android.jar"
  clang="$ANDROID_HOME/ndk/28.2.13676358/toolchains/llvm/prebuilt/linux-x86_64/bin/aarch64-linux-android28-clang"
  mkdir -p "$work"/{src,classes,dex,libs}
  test -f "$aot/Windbot.so"
  test -f "$aot/libe_sqlite3.so"
  for lib in Windbot.so libe_sqlite3.so; do
    sha256sum "$aot/$lib"
    readelf -h -lW -dW "$aot/$lib"
    readelf -h "$aot/$lib" | grep -q AArch64
  done
  # Use actual AOT source build, not a replacement or stub.
  cp "$aot/Windbot.so" "$work/libs/libwindbotaot.so"
  cp "$aot/libe_sqlite3.so" "$work/libs/libe_sqlite3.so"
  cat > "$work/src/ControlActivity.java" <<'JAVA'
package io.github.ogc52hz.dmgxwbcontrol;
import android.app.Activity;
import android.os.Bundle;
import android.util.Log;
import android.widget.TextView;
import java.io.*;
public class ControlActivity extends Activity {
    private static native int run(String dir,String db1,String db2,String db3,String launch);
    private String copy(String file) throws IOException {
        File dest = new File(getFilesDir(),file);
        if(!dest.getParentFile().isDirectory()&&!dest.getParentFile().mkdirs())throw new IOException("fixture directory");
        try(InputStream in=getAssets().open(file);OutputStream out=new FileOutputStream(dest)) {
            byte[] b=new byte[8192];int n;while((n=in.read(b))!=-1)out.write(b,0,n);
        }
        return dest.getAbsolutePath();
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        Log.i("DMGXWbControl","JAVA_ONCREATE_OK");
        TextView view=new TextView(this); view.setText("SMOKE_RUNNING");setContentView(view);
        new Thread(()->{
            String result;
            try {
                String db1=copy("qa1.cdb"),db2=copy("qa2.cdb");
                System.loadLibrary("wbcontrol");
                String db3=copy("game.cdb"),deck=copy("seat2.ydk");
                copy("Dialogs/QA.json");
                org.json.JSONObject args=new org.json.JSONObject();
                args.put("Host","127.0.0.1");args.put("Port","17911");args.put("Version","720937");
                args.put("Name","QAWindBot");args.put("Deck","MokeyMokey");args.put("DeckFile",deck);
                args.put("Dialog","QA");args.put("Chat","0");args.put("Hand","1");args.put("Debug","1");
                args.put("HostInfo","");
                int rc=run(getFilesDir().getAbsolutePath(),db1,db2,db3,args.toString());
                result=rc==0?"AOT_INIT_DATABASES_AND_BOT_CALL_OK":"AOT_TEST_FAILED rc="+rc;
            }catch(Exception|LinkageError e){result="JAVA_FAILURE "+e.getClass().getSimpleName()+": "+e.getMessage();}
            Log.i("DMGXWbControl",result);
            final String label=result;runOnUiThread(()->view.setText(label));
        }).start();
    }
}
JAVA
  cat > "$work/src/wbcontrol.c" <<'C'
#include <jni.h>
#include <android/log.h>
#include <dlfcn.h>
#include <string.h>
#include <unistd.h>
#define LOG(...) __android_log_print(ANDROID_LOG_INFO,"DMGXWbControl",__VA_ARGS__)
typedef int (*input_fn)(const char *,int);
typedef int (*count_fn)(void);
JNIEXPORT jint JNICALL Java_io_github_ogc52hz_dmgxwbcontrol_ControlActivity_run(JNIEnv *env,jclass cls,jstring dir,jstring db1,jstring db2,jstring db3,jstring launch) {
 (void)cls;
 LOG("NATIVE_CONTROL_ENTER page=%d",getpagesize());
 void *sql=dlopen("libe_sqlite3.so",RTLD_NOW|RTLD_LOCAL);
 if(!sql){LOG("SQLITE_DLOPEN_FAILED %s",dlerror());return 10;}
 LOG("SQLITE_DLOPEN_OK");
 void *aot=dlopen("libwindbotaot.so",RTLD_NOW|RTLD_LOCAL);
 if(!aot){LOG("AOT_DLOPEN_FAILED %s",dlerror());return 11;}
 LOG("AOT_DLOPEN_OK");
 input_fn init=(input_fn)dlsym(aot,"dmgx_wb_init");
 input_fn db=(input_fn)dlsym(aot,"dmgx_wb_add_database");
 count_fn count=(count_fn)dlsym(aot,"dmgx_wb_database_count");
 input_fn bot=(input_fn)dlsym(aot,"dmgx_wb_run");
 if(!init||!db||!count||!bot){LOG("AOT_SYMBOL_FAILED");return 12;}
 LOG("AOT_SYMBOLS_OK");
 const char *p=(*env)->GetStringUTFChars(env,dir,0);
 LOG("AOT_INIT_ENTER");
 int r=init(p,(int)strlen(p));(*env)->ReleaseStringUTFChars(env,dir,p);
 LOG("AOT_INIT_RESULT %d",r);if(r!=0)return 13;
 int n=count();LOG("AOT_INITIAL_COUNT %d",n);if(n!=0)return 14;
 p=(*env)->GetStringUTFChars(env,db1,0);
 r=db(p,(int)strlen(p));(*env)->ReleaseStringUTFChars(env,db1,p);
 n=count();LOG("AOT_DB1_RESULT %d count=%d",r,n);if(r!=0||n!=1)return 15;
 p=(*env)->GetStringUTFChars(env,db2,0);
 r=db(p,(int)strlen(p));(*env)->ReleaseStringUTFChars(env,db2,p);
 n=count();LOG("AOT_DB2_RESULT %d count=%d",r,n);if(r!=0||n!=2)return 16;
 r=db(0,0);n=count();LOG("AOT_INVALID_INPUT_RESULT %d count=%d",r,n);if(r!=-1||n!=2)return 17;
 p=(*env)->GetStringUTFChars(env,db3,0);
 r=db(p,(int)strlen(p));(*env)->ReleaseStringUTFChars(env,db3,p);
 n=count();LOG("AOT_GAME_DB_RESULT %d count=%d",r,n);if(r!=0||n!=182)return 18;
 p=(*env)->GetStringUTFChars(env,launch,0);
 r=bot(p,(int)strlen(p));(*env)->ReleaseStringUTFChars(env,launch,p);
 LOG("AOT_BOT_ASYNC_CALL_RESULT %d",r);if(r!=0)return 19;
 return 0; /* Actual host verifies bot protocol independently of async return. */
}
C
  "$clang" -shared -fPIC "$work/src/wbcontrol.c" -o "$work/libs/libwbcontrol.so" -llog -ldl -Wl,-z,max-page-size=16384,-z,common-page-size=16384
  javac -source 8 -target 8 -cp "$platform" -d "$work/classes" "$work/src/ControlActivity.java"
  "$sdk/d8" --lib "$platform" --min-api 28 --output "$work/dex" "$work/classes/io/github/ogc52hz/dmgxwbcontrol/ControlActivity.class"
  cat > "$work/AndroidManifest.xml" <<'XML'
<manifest xmlns:android="http://schemas.android.com/apk/res/android" package="io.github.ogc52hz.dmgxwbcontrol" android:versionCode="1">
  <uses-sdk android:minSdkVersion="28" android:targetSdkVersion="36"/>
  <uses-permission android:name="android.permission.INTERNET"/>
  <application android:debuggable="true" android:extractNativeLibs="true" android:label="DMGX synthetic WindBot runtime" android:theme="@android:style/Theme.Material.Light.NoActionBar">
    <activity android:name=".ControlActivity" android:exported="true"/>
  </application>
</manifest>
XML
  "$sdk/aapt" package -f -M "$work/AndroidManifest.xml" -I "$platform" -F "$work/raw.apk"
  python3 - "$work" "$room" "$fixture" <<'PY'
import sys,zipfile,sqlite3,pathlib,hashlib,json
w=pathlib.Path(sys.argv[1])
for index in (1,2):
 p=w/f"qa{index}.cdb"
 with sqlite3.connect(p) as db:
  db.execute("CREATE TABLE datas(id INTEGER PRIMARY KEY, ot INTEGER, alias INTEGER, setcode INTEGER, type INTEGER, level INTEGER, race INTEGER, attribute INTEGER, atk INTEGER, def INTEGER)")
  db.execute("CREATE TABLE texts(id INTEGER PRIMARY KEY, name TEXT, desc TEXT)")
  db.execute("INSERT INTO datas VALUES(?,?,?,?,?,?,?,?,?,?)",(990000000+index,3,0,0,17,4,1,1,1200,900))
  db.execute("INSERT INTO texts VALUES(?,?,?)",(990000000+index,f"Synthetic QA {index}","Locally authored runtime fixture; not a real card."))
  assert db.execute("PRAGMA integrity_check").fetchone()==("ok",)
 print(p.name,hashlib.sha256(p.read_bytes()).hexdigest())
with zipfile.ZipFile(w/"raw.apk","a") as z:
 z.write(w/"dex/classes.dex","classes.dex",compress_type=zipfile.ZIP_STORED)
 for p in (w/"libs").glob("*.so"):z.write(p,f"lib/arm64-v8a/{p.name}",compress_type=zipfile.ZIP_DEFLATED)
 for p in w.glob("*.cdb"):z.write(p,"assets/"+p.name,compress_type=zipfile.ZIP_DEFLATED)
 room=pathlib.Path(sys.argv[2]);fixture=pathlib.Path(sys.argv[3])
 with sqlite3.connect(room/"cards.cdb") as db:
  assert db.execute("SELECT count(*) FROM datas").fetchone()==(180,)
 z.write(room/"cards.cdb","assets/game.cdb",compress_type=zipfile.ZIP_DEFLATED)
 z.write(fixture/"seat2.ydk","assets/seat2.ydk",compress_type=zipfile.ZIP_DEFLATED)
 dialog={k:[""] for k in ("welcome","deckerror","duelstart","newturn","endturn","directattack","attack","ondirectattack","activate","summon","setmonster","chaining","surrender","custom")}
 dialog["facedownmonstername"]="Synthetic"
 z.writestr("assets/Dialogs/QA.json",json.dumps(dialog))
 assert z.testzip() is None
PY
  keytool -genkeypair -keyalg RSA -keysize 2048 -validity 30 -alias smoke -keystore "$work/qa.jks" -storepass synthetic-only -keypass synthetic-only -dname "CN=Disposable synthetic QA" >/dev/null
  "$sdk/zipalign" -f -P 16 4 "$work/raw.apk" "$work/aligned.apk"
  "$sdk/apksigner" sign --ks "$work/qa.jks" --ks-pass pass:synthetic-only --key-pass pass:synthetic-only --out "$work/qa.apk" "$work/aligned.apk"
  "$sdk/apksigner" verify "$work/qa.apk"
  sha256sum "$work/qa.apk"
elif [ "$mode" = runtime ]; then
  expected="$3"
  p=io.github.ogc52hz.dmgxwbcontrol
  test "$(adb shell getconf PAGE_SIZE | tr -d '\r')" = "$expected"
  abi="$(adb shell getprop ro.product.cpu.abilist | tr -d '\r')"
  grep -qw arm64-v8a <<<"${abi//,/ }"
  trap 'adb logcat -d -s DMGXWbControl:I AndroidRuntime:E | tail -150; adb logcat -b crash -d | tail -100; adb shell dumpsys activity exit-info "$p" | grep -Ei "reason=|description=|status=" | head -20 || true' EXIT
  adb logcat -c
  adb install --no-streaming "$work/qa.apk"
  adb shell dumpsys package "$p" | grep 'primaryCpuAbi=arm64-v8a'
  adb reverse tcp:17911 tcp:17911
  python3 "$4/room_host_windbot_android.py" --binary "$5/client/bin/x64/release/ygoprodll" --room "$5/room" --fixture "$5/fixture" --package "$p"
  adb reverse --remove tcp:17911
  for n in $(seq 1 45); do
    logs="$(adb logcat -d -s DMGXWbControl:I)"
    if grep -q AOT_INIT_DATABASES_AND_BOT_CALL_OK <<<"$logs";then break;fi
    if grep -Eq 'AOT_TEST_FAILED|JAVA_FAILURE' <<<"$logs";then break;fi
    sleep 2
  done
  adb shell pidof "$p"
  grep -q "NATIVE_CONTROL_ENTER page=$expected" <<<"$logs"
  grep -q AOT_DLOPEN_OK <<<"$logs"
  grep -q AOT_INIT_DATABASES_AND_BOT_CALL_OK <<<"$logs"
  grep -q 'AOT_DB1_RESULT 0 count=1' <<<"$logs"
  grep -q 'AOT_DB2_RESULT 0 count=2' <<<"$logs"
  echo "PASS actual ARM64 translated API36 page=$expected native AOT init and actual original loopback room bot duel protocol; no physical or full private app claim"
else
  exit 2
fi
