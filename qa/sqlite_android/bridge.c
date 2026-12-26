#include <jni.h>
#include <android/log.h>
#include <unistd.h>
int sqlite_smoke(const char* path);
JNIEXPORT jint JNICALL Java_io_github_ogc52hz_sqliteqa_MainActivity_nativeRun(JNIEnv* env,jclass cls,jstring path){
    (void)cls;
    const char* p=(*env)->GetStringUTFChars(env,path,0);
    if(!p)return 2;
    __android_log_print(ANDROID_LOG_INFO,"DMGX_SQLITE_QA","STAGE native guest_pages=%ld",sysconf(_SC_PAGESIZE));
    int r=sqlite_smoke(p);
    (*env)->ReleaseStringUTFChars(env,path,p);
    return r;
}
