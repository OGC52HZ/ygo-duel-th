#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Opt-in source-only Android WindBot AOT bridge experiment.
Run on disposable pinned Android checkout after existing recovery patches.
No core/UI modifications or native AAR binary patch. No release integration.
"""
import argparse
from pathlib import Path
JAVA=r'''package libwindbot.windbot;

import android.util.Log;
import java.nio.charset.StandardCharsets;

/** Experimental bridge preserving the original static Java API. */
public final class WindBot {
    private static final String TAG = "DMGXWindBotAot";
    private static boolean initialized;
    private static String initializedPath;
    private WindBot() {}
    private static native int nativeOperation(int op,byte[] input);
    private static native int nativeCount();
    private static byte[] input(String value) {
        if(value == null)throw new IllegalArgumentException("Missing WindBot input");
        byte[] b=value.getBytes(StandardCharsets.UTF_8);
        if(b.length==0 || b.length>1024*1024)throw new IllegalArgumentException("Invalid WindBot input length");
        return b;
    }
    public static synchronized void initAndroid(String assetPath) {
        if(initialized && assetPath.equals(initializedPath)) {Log.i(TAG,"AOT_INIT_ALREADY_READY");return;}
        initialized=false;
        try {
            System.loadLibrary("dmgx_wb_bridge");
            int r=nativeOperation(0,input(assetPath));
            if(r!=0)throw new IllegalStateException("WindBot initialization failed ("+r+")");
            initializedPath=assetPath;
            initialized=true;
            Log.i(TAG,"AOT_INIT_OK");
        } catch(LinkageError e) {
            Log.e(TAG,"AOT_LOAD_FAILED "+e.getClass().getSimpleName());
            throw new IllegalStateException("WindBot native runtime unavailable",e);
        } catch(RuntimeException e) {
            Log.e(TAG,"AOT_INIT_FAILED "+e.getClass().getSimpleName());
            throw e;
        }
    }
    public static synchronized void addDatabase(String databasePath) {
        if(!initialized){Log.e(TAG,"AOT_DB_SKIPPED_NOT_INITIALIZED");return;}
        try {
            int r=nativeOperation(1,input(databasePath));
            if(r!=0)throw new IllegalStateException("WindBot database failed ("+r+")");
            Log.i(TAG,"AOT_DB_OK count="+nativeCount());
        }catch(RuntimeException|LinkageError e){Log.e(TAG,"AOT_DB_FAILED "+e.getClass().getSimpleName());}
    }
    public static synchronized void runAndroid(String parameters) {
        if(!initialized){Log.e(TAG,"AOT_RUN_SKIPPED_NOT_INITIALIZED");return;}
        try {
            /* DMGX_QA_SYNTHETIC_LOOPBACK_PROBE */
            int r=nativeOperation(2,input(parameters));
            if(r!=0)throw new IllegalStateException("WindBot launch dispatch failed ("+r+")");
            Log.i(TAG,"AOT_RUN_DISPATCH_OK");
        }catch(RuntimeException|LinkageError e){Log.e(TAG,"AOT_RUN_FAILED "+e.getClass().getSimpleName());}
    }
}
'''
C=r'''/* Opt-in experimental ARM64 Android JNI adapter, original Java API above. */
#include <jni.h>
#include <android/log.h>
#include <dlfcn.h>
#include <pthread.h>
#include <unistd.h>
#include <stdint.h>
#define LOG(...) __android_log_print(ANDROID_LOG_INFO,"DMGXWindBotAot",__VA_ARGS__)
typedef int (*input_fn)(const char*,int);
typedef int (*count_fn)(void);
static pthread_once_t once=PTHREAD_ONCE_INIT;
static input_fn fn[3];
static count_fn count;
static int load_status=-100;
#ifdef DMGX_SYNTHETIC_MANAGED_LOG
/* Synthetic fixture build only. Never enabled in a real/private release. */
#include <stdio.h>
static void *capture(void *arg){
 int fd=(int)(intptr_t)arg;char b[512],line[1024];ssize_t n;size_t pos=0;
 while((n=read(fd,b,sizeof(b)))>0)for(ssize_t i=0;i<n;i++){
   if(b[i]=='\n'||pos==sizeof(line)-1){line[pos]=0;LOG("MANAGED_OUTPUT %s",line);pos=0;}
   if(b[i]!='\n')line[pos++]=b[i];
 }
 if(pos){line[pos]=0;LOG("MANAGED_OUTPUT %s",line);}
 close(fd);return 0;
}
static int start_capture(void){
 int fds[2];if(pipe(fds))return -1;
 if(dup2(fds[1],1)<0||dup2(fds[1],2)<0)return -1;
 close(fds[1]);setvbuf(stdout,0,_IONBF,0);setvbuf(stderr,0,_IONBF,0);
 pthread_t t;if(pthread_create(&t,0,capture,(void*)(intptr_t)fds[0]))return -1;
 pthread_detach(t);return 0;
}
#endif
static void load(void) {
#ifdef DMGX_SYNTHETIC_MANAGED_LOG
 if(start_capture()!=0){load_status=-110;return;}
#endif
 void *sql=dlopen("libe_sqlite3.so",RTLD_NOW|RTLD_LOCAL);
 if(!sql){LOG("AOT_SQLITE_LOAD_FAILED");load_status=-101;return;}
 void *aot=dlopen("libwindbotaot.so",RTLD_NOW|RTLD_LOCAL);
 if(!aot){LOG("AOT_LIBRARY_LOAD_FAILED");load_status=-102;return;}
 fn[0]=(input_fn)dlsym(aot,"dmgx_wb_init");
 fn[1]=(input_fn)dlsym(aot,"dmgx_wb_add_database");
 fn[2]=(input_fn)dlsym(aot,"dmgx_wb_run");
 count=(count_fn)dlsym(aot,"dmgx_wb_database_count");
 if(!fn[0]||!fn[1]||!fn[2]||!count){load_status=-103;return;}
 load_status=0;LOG("AOT_LIBRARY_LOAD_OK page=%d",getpagesize());
}
JNIEXPORT jint JNICALL Java_libwindbot_windbot_WindBot_nativeOperation(JNIEnv *env,jclass cls,jint op,jbyteArray arr) {
 (void)cls;
 if(op<0||op>2||!arr)return -104;
 jsize n=(*env)->GetArrayLength(env,arr);
 if(n<1||n>1024*1024)return -104;
 pthread_once(&once,load);if(load_status)return load_status;
 jbyte *data=(*env)->GetByteArrayElements(env,arr,0);if(!data)return -105;
 int result=fn[op]((const char*)data,n);
 (*env)->ReleaseByteArrayElements(env,arr,data,JNI_ABORT);
 return result;
}
JNIEXPORT jint JNICALL Java_libwindbot_windbot_WindBot_nativeCount(JNIEnv *env,jclass cls) {
 (void)env;(void)cls;pthread_once(&once,load);return load_status?load_status:count();
}
'''
def edit_once(s,old,new):
 if s.count(old)!=1:raise ValueError("Unexpected Android pinned anchor "+old[:90])
 return s.replace(old,new,1)
def patch_async(root):
 # MainActivity launch is entered only after AssetCopy and original FFA guard.
 # Preserve existing native argument assembly after successful background init;
 # never invoke native Activity from a failed/destroyed startup.
 p=root/"src/main/java/io.github.edo9300.edopro/MainActivity.java"
 s=p.read_text()
 begin=s.index("    private void launchOriginalV27() {")
 end=s.index("\t\t/*",s.index("StartupDiagnostics.note(StartupTrace.Event.WINDBOT_INIT_FAILED);",begin))
 old=s[begin:end]
 assert "WindBot.initAndroid" in old and "use_windbot = false" in old and "StartupDiagnostics.note(StartupTrace.Event.WINDBOT_INIT_OK)" in old
 new="""    private boolean aotLaunchPending;
    private void launchOriginalV27() {
        if(aotLaunchPending || isFinishing() || isDestroyed()) return;
        aotLaunchPending=true;
        final String assetPath=working_directory+"/WindBot";
        new Thread(() -> {
            boolean ok=false;
            try {
                WindBot.initAndroid(assetPath);
                StartupDiagnostics.note(StartupTrace.Event.WINDBOT_INIT_OK);
                ok=true;
            } catch(RuntimeException | LinkageError failure) {
                StartupDiagnostics.note(StartupTrace.Event.WINDBOT_INIT_FAILED);
            }
            final boolean ready=ok;
            runOnUiThread(() -> {
                if(isFinishing() || isDestroyed()) return;
                if(!ready) {
                    StartupDiagnostics.failure(this,"ไม่สามารถเริ่มระบบ AI WindBot",StartupDiagnostics.gameDirectory(this));
                    return;
                }
                // Do not re-enter or issue duplicate native launch callbacks.
                launchOriginalV27AfterAot();
            });
        }, "DMGX-AOT-initialize").start();
    }
    private void launchOriginalV27AfterAot() {
        final boolean use_windbot=true;
"""
 s=edit_once(s,old,new)
 p.write_text(s)
 # Preserve DB attachment -> bot launch order without blocking Android UI.
 p=root/"src/main/java/io.github.edo9300.edopro/EpNativeActivity.java"
 s=p.read_text()
 s=edit_once(s,"\tprivate boolean use_windbot;","""\tprivate boolean use_windbot;
    private volatile boolean windbotActivityDestroyed;
    private final java.util.concurrent.ExecutorService windbotQueue=
        java.util.concurrent.Executors.newSingleThreadExecutor(r -> new Thread(r,"DMGX-AOT-ordered"));
    private void enqueueWindbot(Runnable job) {
        if(windbotActivityDestroyed)return;
        try {windbotQueue.execute(() -> {if(!windbotActivityDestroyed)job.run();});}
        catch(java.util.concurrent.RejectedExecutionException ignored){}
    }""")
 s=edit_once(s,"WindBot.runAndroid(args);","enqueueWindbot(() -> WindBot.runAndroid(args));")
 s=edit_once(s,"WindBot.addDatabase(args);","enqueueWindbot(() -> WindBot.addDatabase(args));")
 s=edit_once(s,"public void onDestroy() {\n\t\tsuper.onDestroy();","public void onDestroy() {\n        windbotActivityDestroyed=true;\n        windbotQueue.shutdownNow();\n\t\tsuper.onDestroy();")
 p.write_text(s)
def main():
 p=argparse.ArgumentParser();p.add_argument("upstream",type=Path);p.add_argument("c_output",type=Path);p.add_argument("--qa-loopback-probe",action="store_true");a=p.parse_args()
 root=a.upstream
 build=root/"build.gradle"
 s=build.read_text()
 anchor='implementation(files("libs/libWindbot.aar"))'
 if s.count(anchor)!=1:raise ValueError("Expected original WindBot AAR dependency")
 build.write_text(s.replace(anchor,"// QA-only experimental AOT replacement; original AAR excluded."))
 java=root/"src/main/java/libwindbot/windbot/WindBot.java"
 if java.exists():raise ValueError("Unexpected existing original Java class")
 java.parent.mkdir(parents=True,exist_ok=True)
 code=JAVA
 if a.qa_loopback_probe:
  # Test-only explicit same-process listener verification; do not add extra
  # connection to real user builds. Reject nonloopback in disposable QA.
  code=code.replace("/* DMGX_QA_SYNTHETIC_LOOPBACK_PROBE */", r"""try {
                org.json.JSONObject json=new org.json.JSONObject(parameters);
                if(!"127.0.0.1".equals(json.optString("Host","127.0.0.1")))throw new IllegalArgumentException("Non-loopback QA host");
                int port=Integer.parseInt(json.getString("Port"));
                try(java.net.Socket probe=new java.net.Socket()) {
                    probe.connect(new java.net.InetSocketAddress("127.0.0.1",port),2000);
                }
                Log.i(TAG,"AOT_QA_LOCAL_TCP_OK port="+port);
                // Original Android JSON omits Debug; enable only synthetic diagnostic logs.
                // Pinned GameBehavior.OnMove/OnAttack/OnDamage log only when _debug.
                json.put("Debug","1");parameters=json.toString();
            } catch(Exception fail) {
                Log.e(TAG,"AOT_QA_LOCAL_TCP_FAILED "+fail.getClass().getSimpleName());
                throw new IllegalStateException("QA local TCP test failed",fail);
            }""")
 java.write_text(code)
 patch_async(root)
 a.c_output.parent.mkdir(parents=True,exist_ok=True);a.c_output.write_text(C)
 print("Prepared optional original-static-API WindBot JNI bridge; no release claim")
if __name__=="__main__":main()
