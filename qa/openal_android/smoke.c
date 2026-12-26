#include <jni.h>
#include <android/log.h>
#include <AL/al.h>
#include <AL/alc.h>
#include <stdint.h>
#include <string.h>
#include <stdlib.h>
#include <unistd.h>
#include <time.h>

#define TAG "DMGX_OPENAL_QA"
#define INFO(...) __android_log_print(ANDROID_LOG_INFO,TAG,__VA_ARGS__)
#define ERROR(...) __android_log_print(ANDROID_LOG_ERROR,TAG,__VA_ARGS__)

static void sleep_ms(long ms) {
    struct timespec t = {ms/1000,(ms%1000)*1000000};
    nanosleep(&t,0);
}
static int check_state(ALuint source, ALint expected, const char *phase) {
    ALint status=0;
    alGetSourcei(source,AL_SOURCE_STATE,&status);
    ALenum error=alGetError();
    if(error!=AL_NO_ERROR || status!=expected) {
        ERROR("state mismatch %s observed=%d expected=%d error=0x%x",phase,status,expected,error);
        return 0;
    }
    return 1;
}
JNIEXPORT jint JNICALL
Java_io_github_ogc52hz_audioqa_MainActivity_nativeRun(JNIEnv *env,jclass cls,jstring mode) {
    (void)cls;
    const char *choice=(*env)->GetStringUTFChars(env,mode,0);
    if(!choice) return 1;
    const char *expected=strcmp(choice,"null")==0?"No Output":strcmp(choice,"opensl")==0?"OpenSL":0;
    int code=2;
    ALCdevice *device=0;
    ALCcontext *ctx=0;
    ALuint buffer=0,source=0;
    int16_t *pcm=0;
    if(!expected) goto done;
    INFO("STAGE native entry backend=%s",choice);
    // A translated Android guest may not inherit the host-side Java Os.setenv.
    // Set and verify in the same guest C runtime before first OpenAL API call.
    if(setenv("ALSOFT_DRIVERS",choice,1)!=0 || setenv("ALSOFT_LOGLEVEL","3",1)!=0) {code=13;goto done;}
    const char *guest_driver=getenv("ALSOFT_DRIVERS");
    if(!guest_driver || strcmp(guest_driver,choice)) {code=14;goto done;}
    INFO("guest ALSOFT_DRIVERS=%s",guest_driver);
    device=alcOpenDevice(0);
    if(!device) {ERROR("alcOpenDevice failed for %s",choice);goto done;}
    const ALCchar *actual=alcGetString(device,ALC_ALL_DEVICES_SPECIFIER);
    if(!actual || strcmp(actual,expected)) {
        ERROR("Unexpected backend device name=%s expected=%s",actual?actual:"(null)",expected);
        code=3;goto done;
    }
    ctx=alcCreateContext(device,0);
    if(!ctx || !alcMakeContextCurrent(ctx)) {code=4;goto done;}
    INFO("backend=%s actual_device=%s version=%s guest_pages=%ld",choice,actual,alGetString(AL_VERSION),sysconf(_SC_PAGESIZE));
    pcm=malloc(44100u*sizeof(*pcm));
    if(!pcm){code=5;goto done;}
    // 1 second of synthetic non-musical calibration pulses.
    for(int i=0;i<44100;i++) pcm[i]=(i%1600<120)?7000:(i%1600<240)?-7000:0;
    alGenBuffers(1,&buffer);
    alBufferData(buffer,AL_FORMAT_MONO16,pcm,44100u*sizeof(*pcm),44100);
    alGenSources(1,&source);
    alSourcei(source,AL_BUFFER,(ALint)buffer);
    alSourcei(source,AL_LOOPING,AL_TRUE);
    if(alGetError()!=AL_NO_ERROR) {code=6;goto done;}
    alSourcePlay(source);
    if(!check_state(source,AL_PLAYING,"play")){code=7;goto done;}
    ALint offset=0;
    for(int n=0;n<40;n++) {
        sleep_ms(50);
        alGetSourcei(source,AL_SAMPLE_OFFSET,&offset);
        if(alGetError()!=AL_NO_ERROR){code=8;goto done;}
        if(offset>0 && offset<44100)break;
    }
    if(offset<=0 || offset>=44100) {ERROR("Playback cursor did not advance: %d",offset);code=9;goto done;}
    INFO("observed advancing sample offset=%d",offset);
    alSourcePause(source);
    if(!check_state(source,AL_PAUSED,"pause")){code=10;goto done;}
    alSourcePlay(source);
    if(!check_state(source,AL_PLAYING,"resume")){code=11;goto done;}
    alSourceStop(source);
    if(!check_state(source,AL_STOPPED,"stop")){code=12;goto done;}
    code=0;
done:
    if(source)alDeleteSources(1,&source);
    if(buffer)alDeleteBuffers(1,&buffer);
    free(pcm);
    if(ctx){alcMakeContextCurrent(0);alcDestroyContext(ctx);}
    if(device)alcCloseDevice(device);
    (*env)->ReleaseStringUTFChars(env,mode,choice);
    return code;
}
