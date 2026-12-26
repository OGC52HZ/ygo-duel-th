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
        initialized=false;
        try {
            System.loadLibrary("dmgx_wb_bridge");
            int r=nativeOperation(0,input(assetPath));
            if(r!=0)throw new IllegalStateException("WindBot initialization failed ("+r+")");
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
 int fd=(int)(intptr_t)arg;char b[512];ssize_t n;
 while((n=read(fd,b,sizeof(b)-1))>0){b[n]=0;LOG("MANAGED_OUTPUT %s",b);}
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
def main():
 p=argparse.ArgumentParser();p.add_argument("upstream",type=Path);p.add_argument("c_output",type=Path);a=p.parse_args()
 root=a.upstream
 build=root/"build.gradle"
 s=build.read_text()
 anchor='implementation(files("libs/libWindbot.aar"))'
 if s.count(anchor)!=1:raise ValueError("Expected original WindBot AAR dependency")
 build.write_text(s.replace(anchor,"// QA-only experimental AOT replacement; original AAR excluded."))
 java=root/"src/main/java/libwindbot/windbot/WindBot.java"
 if java.exists():raise ValueError("Unexpected existing original Java class")
 java.parent.mkdir(parents=True,exist_ok=True);java.write_text(JAVA)
 a.c_output.parent.mkdir(parents=True,exist_ok=True);a.c_output.write_text(C)
 print("Prepared optional original-static-API WindBot JNI bridge; no release claim")
if __name__=="__main__":main()
