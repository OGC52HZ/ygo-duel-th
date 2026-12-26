#include <jni.h>
#include <android/log.h>
#include <irrlicht.h>
#include <unistd.h>
#include <memory>
#include <vector>
#include <stdexcept>
#include <cstdlib>
#include <cstdint>

namespace irr { namespace io { IFileSystem* createFileSystem(); } }
namespace irr { namespace video {
    IImageLoader* createImageLoaderPNG();
    IImageLoader* createImageLoaderJPG();
    IImageLoader* createImageLoaderBMP();
} }
#define TAG "DMGX_IRR_QA"
#define INFO(...) __android_log_print(ANDROID_LOG_INFO,TAG,__VA_ARGS__)
#define ERROR(...) __android_log_print(ANDROID_LOG_ERROR,TAG,__VA_ARGS__)
static void check(bool b,const char* e){if(!b)throw std::runtime_error(e);}
template<class T> struct Drop { void operator()(T* p)const{if(p)p->drop();} };
template<class T> using Owner=std::unique_ptr<T,Drop<T>>;
static std::vector<uint8_t> bytes(JNIEnv* env,jbyteArray input) {
    check(input!=nullptr,"missing image bytes");
    auto n=env->GetArrayLength(input);check(n>0 && n<65536,"bad fixture size");
    std::vector<uint8_t> out(n);
    env->GetByteArrayRegion(input,0,n,reinterpret_cast<jbyte*>(out.data()));
    check(!env->ExceptionCheck(),"could not read Java array");
    return out;
}
static Owner<irr::video::IImage> decode(irr::io::IFileSystem& fs, const std::vector<uint8_t>& data,int kind) {
    Owner<irr::io::IReadFile> f(fs.createMemoryReadFile(data.data(),static_cast<irr::s32>(data.size()),kind==0?"fixture.png":kind==1?"fixture.jpg":"fixture.bmp",false));
    check(bool(f),"memory read file");
    Owner<irr::video::IImageLoader> loader(kind==0?irr::video::createImageLoaderPNG():kind==1?irr::video::createImageLoaderJPG():irr::video::createImageLoaderBMP());
    check(bool(loader) && loader->isALoadableFileFormat(f.get()),"format probe");
    check(f->seek(0),"rewind format");
    Owner<irr::video::IImage> image(loader->loadImage(f.get()));
    check(bool(image),"original image load");
    return image;
}
extern "C" JNIEXPORT jint JNICALL
Java_io_github_ogc52hz_irrqa_MainActivity_nativeRun(JNIEnv* env,jclass,jbyteArray png,jbyteArray jpeg,jbyteArray bmp) {
    try {
        INFO("STAGE native guest_pages=%ld",sysconf(_SC_PAGESIZE));
        Owner<irr::io::IFileSystem> fs(irr::io::createFileSystem());check(bool(fs),"original filesystem");
        auto png_data=bytes(env,png),jpeg_data=bytes(env,jpeg);
        auto p=decode(*fs,png_data,0);
        check(p->getDimension().Width==8 && p->getDimension().Height==8,"PNG dimensions");
        for(unsigned y=0;y<8;y++)for(unsigned x=0;x<8;x++){
            auto pixel=p->getPixel(x,y);
            check(pixel.getRed()==20+15*x && pixel.getGreen()==30+20*y &&
                  pixel.getBlue()==200-5*x-3*y && pixel.getAlpha()==64+10*(x+y),"PNG exact RGBA");
        }
        INFO("PASS PNG 64 exact RGBA pixels; original Irrlicht loader");
        auto j=decode(*fs,jpeg_data,1);
        check(j->getDimension().Width==16 && j->getDimension().Height==16,"JPEG dimensions");
        for(unsigned y=0;y<16;y++)for(unsigned x=0;x<16;x++){
            auto pixel=j->getPixel(x,y);
            check(std::abs(int(pixel.getRed())-24)<=6 && std::abs(int(pixel.getGreen())-100)<=6 &&
                  std::abs(int(pixel.getBlue())-202)<=6,"JPEG approximate solid-color decode");
        }
        INFO("PASS JPEG 256 RGB pixels within lossy tolerance; original Irrlicht loader");
        INFO("STAGE valid 17x11 24-bit BMP decode");
        auto b=decode(*fs,bytes(env,bmp),2);
        check(b->getDimension().Width==17 && b->getDimension().Height==11,"BMP dimensions");
        for(unsigned y=0;y<11;y++)for(unsigned x=0;x<17;x++){
            auto pixel=b->getPixel(x,y);
            check(pixel.getRed()==210 && pixel.getGreen()==120 && pixel.getBlue()==70,"BMP exact RGB");
        }
        INFO("PASS BMP 187 exact RGB pixels; original Irrlicht loader");
        return 0;
    } catch(const std::exception& e){ERROR("FAIL native %s",e.what());return 1;}
      catch(...){ERROR("FAIL unidentified native exception");return 2;}
}
