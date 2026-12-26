#include <jni.h>
#include <android/log.h>
#include <sfAudio/InputSoundFile.hpp>
#include <sfAudio/SoundBuffer.hpp>
#include <sfAudio/Sound.hpp>
#include <sfAudio/Music.hpp>
#include <fmt/format.h>
#include <AL/al.h>
#include <AL/alc.h>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <unistd.h>
#include <chrono>
#include <thread>
#include <vector>
#include <stdexcept>
#include <string>

#define TAG "DMGX_SFAUDIO_QA"
#define INFO(...) __android_log_print(ANDROID_LOG_INFO,TAG,__VA_ARGS__)
#define ERROR(...) __android_log_print(ANDROID_LOG_ERROR,TAG,__VA_ARGS__)
static void check(bool value,const char* msg) { if(!value) throw std::runtime_error(msg); }
static void run(const std::string& backend,const std::string& root) {
    check(backend=="null" || backend=="opensl","invalid backend");
    const std::string expected=backend=="null"?"No Output":"OpenSL";
    check(setenv("ALSOFT_DRIVERS",backend.c_str(),1)==0 && setenv("ALSOFT_LOGLEVEL","3",1)==0,"guest setenv");
    const char* guest=getenv("ALSOFT_DRIVERS");
    check(guest && backend==guest,"guest getenv");
    INFO("guest ALSOFT_DRIVERS=%s",guest);
    check(fmt::format("{}",25217)=="25217","fmt");
    for (const std::string ext: {"wav","flac","ogg","mp3"}) {
        sf::InputSoundFile file;
        check(file.openFromFile(root+"/pulse."+ext),"open format");
        const auto n=file.getSampleCount();
        check(n==44100 && file.getChannelCount()==1 && file.getSampleRate()==44100,"sample metadata");
        std::vector<int16_t> data(n);
        check(file.read(data.data(),n)==n,"decode count");
        int64_t energy=0;
        const bool lossless=(ext=="wav"||ext=="flac");
        for(size_t i=0;i<data.size();++i) {
            int v=data[i];energy+=int64_t(v)*v;
            if(lossless) {
                int expected_pcm=i%1600<120?7000:i%1600<240?-7000:0;
                check(v==expected_pcm,"lossless PCM mismatch");
            }
        }
        check(energy>1000000000LL,"non-silent decode");
        file.seek(uint64_t{1000});check(file.getSampleOffset()==1000,"seek offset");
        int16_t part[8];
        check(file.read(part,8)==8,"read after seek");
        if(lossless) for(int i=0;i<8;i++)check(part[i]==data[1000+i],"lossless seek content");
        INFO("PASS decode %s samples=%llu energy=%lld",ext.c_str(),(unsigned long long)n,(long long)energy);
    }
    sf::SoundBuffer buffer;
    check(buffer.loadFromFile(root+"/pulse.wav"),"buffer load");
    check(buffer.getSampleCount()==44100,"buffer sample count");
    ALCcontext* ctx=alcGetCurrentContext();
    check(ctx!=nullptr,"OpenAL context missing");
    ALCdevice* dev=alcGetContextsDevice(ctx);
    check(dev!=nullptr,"OpenAL device missing");
    const char* actual=alcGetString(dev,ALC_ALL_DEVICES_SPECIFIER);
    check(actual && expected==actual,"unexpected backend device");
    INFO("actual_device=%s version=%s guest_pages=%ld",actual,alGetString(AL_VERSION),sysconf(_SC_PAGESIZE));
    sf::Sound sound; sound.setBuffer(buffer);sound.setLoop(true);
    sound.play(); check(sound.getStatus()==sf::SoundSource::Playing,"buffer play");
    int64_t offset=0;
    for(int i=0;i<40;i++){
        std::this_thread::sleep_for(std::chrono::milliseconds(50));
        offset=sound.getPlayingOffset().asMicroseconds();
        if(offset>0)break;
    }
    check(offset>0,"buffer offset not advancing");
    sound.pause();check(sound.getStatus()==sf::SoundSource::Paused,"buffer pause");
    sound.play();check(sound.getStatus()==sf::SoundSource::Playing,"buffer resume");
    sound.stop();check(sound.getStatus()==sf::SoundSource::Stopped,"buffer stop");
    INFO("PASS buffered control offset_us=%lld",(long long)offset);
    sf::Music stream;check(stream.openFromFile(root+"/pulse.ogg"),"stream open");stream.setLoop(true);
    stream.play();std::this_thread::sleep_for(std::chrono::milliseconds(125));
    check(stream.getStatus()==sf::SoundSource::Playing,"stream play");
    offset=0;
    for(int i=0;i<40;i++){
        std::this_thread::sleep_for(std::chrono::milliseconds(50));
        offset=stream.getPlayingOffset().asMicroseconds();
        if(offset>0)break;
    }
    check(offset>0,"stream offset not advancing");
    stream.pause();check(stream.getStatus()==sf::SoundSource::Paused,"stream pause");
    stream.play();std::this_thread::sleep_for(std::chrono::milliseconds(125));
    check(stream.getStatus()==sf::SoundSource::Playing,"stream resume");
    stream.stop();check(stream.getStatus()==sf::SoundSource::Stopped,"stream stop");
    INFO("PASS streamed control offset_us=%lld",(long long)offset);
}
extern "C" JNIEXPORT jint JNICALL
Java_io_github_ogc52hz_sfaudioqa_MainActivity_nativeRun(JNIEnv* env,jclass,jstring mode,jstring dir) {
    const char* m=env->GetStringUTFChars(mode,nullptr);
    const char* p=env->GetStringUTFChars(dir,nullptr);
    int result=1;
    if(m && p)try{run(m,p);result=0;}
    catch(const std::exception& e){ERROR("FAIL C++ %s",e.what());}
    catch(...){ERROR("FAIL unidentified native exception");}
    if(m)env->ReleaseStringUTFChars(mode,m);
    if(p)env->ReleaseStringUTFChars(dir,p);
    return result;
}
