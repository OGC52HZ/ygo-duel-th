#include <jni.h>
#include <android/log.h>
#include <ft2build.h>
#include FT_FREETYPE_H
#include <event2/event.h>
#include <event2/thread.h>
#include <stdint.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>
#include <sys/socket.h>

#define TAG "DMGX_FTEVENT_QA"
#define INFO(...) __android_log_print(ANDROID_LOG_INFO,TAG,__VA_ARGS__)
#define ERROR(...) __android_log_print(ANDROID_LOG_ERROR,TAG,__VA_ARGS__)
static int font(JNIEnv* env,FT_Library lib,jbyteArray bytes,const unsigned long* cps,size_t count){
    jsize n=(*env)->GetArrayLength(env,bytes);if(n<=0)return 0;
    jbyte* b=(*env)->GetByteArrayElements(env,bytes,0);if(!b)return 0;
    FT_Face face=0;int ok=0;
    if(FT_New_Memory_Face(lib,(const FT_Byte*)b,n,0,&face))goto done;
    if(FT_Set_Pixel_Sizes(face,0,26))goto done;
    for(size_t i=0;i<count;i++){
        if(!FT_Get_Char_Index(face,cps[i])||FT_Load_Char(face,cps[i],FT_LOAD_RENDER))goto done;
        FT_Bitmap* p=&face->glyph->bitmap;
        if(!p->width||!p->rows||!p->buffer||p->pixel_mode!=FT_PIXEL_MODE_GRAY)goto done;
        unsigned nonzero=0;int pitch=p->pitch<0?-p->pitch:p->pitch;
        for(unsigned y=0;y<p->rows;y++)for(unsigned x=0;x<p->width;x++)nonzero+=p->buffer[y*pitch+x]!=0;
        if(!nonzero)goto done;
        INFO("PASS FreeType glyph U+%04lX width=%u rows=%u nonzero=%u",cps[i],p->width,p->rows,nonzero);
    }
    ok=1;
done:
    if(face)FT_Done_Face(face);
    (*env)->ReleaseByteArrayElements(env,bytes,b,JNI_ABORT);
    return ok;
}
struct state { struct event_base* base; int got_read; int got_timer; };
static void finish_if_ready(struct state* s){if(s->got_read&&s->got_timer)event_base_loopbreak(s->base);}
static void on_read(evutil_socket_t fd,short flags,void* arg){
    (void)flags;struct state* s=arg;char b[4];ssize_t n=read(fd,b,sizeof(b));
    s->got_read=n==4&&!memcmp(b,"DMGX",4);finish_if_ready(s);
}
static void on_timer(evutil_socket_t fd,short flags,void* arg){
    (void)fd;(void)flags;struct state* s=arg;s->got_timer=1;finish_if_ready(s);
}
static int event_test(void){
    if(evthread_use_pthreads()!=0)return 0;
    struct event_base* base=event_base_new();if(!base)return 0;
    int pair[2];if(socketpair(AF_UNIX,SOCK_STREAM,0,pair)!=0){event_base_free(base);return 0;}
    struct state s={base,0,0};
    struct event* read_event=event_new(base,pair[0],EV_READ,on_read,&s);
    struct event* timer=evtimer_new(base,on_timer,&s);
    struct timeval ten_ms={0,10000},deadline={2,0};
    int ok=read_event&&timer&&event_add(read_event,0)==0&&evtimer_add(timer,&ten_ms)==0&&
        event_base_loopexit(base,&deadline)==0&&write(pair[1],"DMGX",4)==4&&event_base_dispatch(base)==0&&s.got_read&&s.got_timer;
    if(ok)INFO("PASS libevent source version=%s method=%s local socketpair bytes=4 and timer fired",event_get_version(),event_base_get_method(base));
    if(read_event)event_free(read_event);if(timer)event_free(timer);
    close(pair[0]);close(pair[1]);event_base_free(base);return ok;
}
JNIEXPORT jint JNICALL Java_io_github_ogc52hz_fteventqa_MainActivity_nativeRun(JNIEnv* env,jclass cls,jbyteArray latin,jbyteArray thai){
    (void)cls;INFO("STAGE native guest_pages=%ld",sysconf(_SC_PAGESIZE));
    FT_Library lib=0;if(FT_Init_FreeType(&lib))return 1;
    FT_Int major=0,minor=0,patch=0;FT_Library_Version(lib,&major,&minor,&patch);
    INFO("FreeType version=%d.%d.%d",major,minor,patch);
    unsigned long lat_cps[]={0x41,0x5a},thai_cps[]={0x0e01,0x0e44,0x0e49};
    int ok=major==2&&minor==10&&patch==0&&font(env,lib,latin,lat_cps,2)&&font(env,lib,thai,thai_cps,3);
    FT_Done_FreeType(lib);
    if(!ok){ERROR("FAIL glyph raster");return 2;}
    if(!event_test()){ERROR("FAIL local event test");return 3;}
    return 0;
}
