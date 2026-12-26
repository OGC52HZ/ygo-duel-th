#include <sfAudio/InputSoundFile.hpp>
#include <sfAudio/SoundBuffer.hpp>
#include <sfAudio/Sound.hpp>
#include <sfAudio/Music.hpp>
#include <fmt/format.h>
#include <vector>
#include <iostream>
#include <chrono>
#include <thread>
#include <cstdlib>
static void require(bool x,const char* msg){if(!x){std::cerr<<"FAIL "<<msg<<"\n";std::exit(1);}}
int main() {
  require(fmt::format("{}", 25217)=="25217","fmt");
  for(const auto* ext:{"wav","flac","ogg","mp3"}){
    const auto path=fmt::format("fixture/pulse.{}",ext);
    sf::InputSoundFile file;
    require(file.openFromFile(path),"open");
    auto n=file.getSampleCount();
    require(n>=44100-2304 && n<=44100+2304,"sample count");
    require(file.getChannelCount()==1 && file.getSampleRate()==44100,"channels/rate");
    std::vector<int16_t> samples(n);
    require(file.read(samples.data(),n)==n,"decode full sample count");
    long long energy=0;
    for(size_t i=0;i<samples.size();i++){
      auto x=samples[i];energy+=static_cast<long long>(x)*x;
      if(std::string(ext)=="wav" || std::string(ext)=="flac") {
        const int expected=(i%1600<120)?7000:(i%1600<240)?-7000:0;
        require(x==expected,"PCM lossless");
      }
    }
    require(energy>1000000000LL,"non-silent decode");
    file.seek(uint64_t{1000});
    require(file.getSampleOffset()==1000,"seek");
    int16_t part[8];require(file.read(part,8)==8,"read after seek");
    for(size_t i=0;i<8;i++){
      if(std::string(ext)=="wav" || std::string(ext)=="flac")require(part[i]==samples[1000+i],"seek sample agreement");
    }
    std::cout<<"PASS "<<ext<<" samples="<<n<<" energy="<<energy<<"\n";
  }
  sf::SoundBuffer buffer;require(buffer.loadFromFile("fixture/pulse.wav"),"sound buffer");
  sf::Sound sound; sound.setBuffer(buffer);sound.setLoop(true);
  sound.play();require(sound.getStatus()==sf::SoundSource::Playing,"sound play");
  sound.pause();require(sound.getStatus()==sf::SoundSource::Paused,"sound pause");
  sound.play();require(sound.getStatus()==sf::SoundSource::Playing,"sound replay");
  sound.stop();require(sound.getStatus()==sf::SoundSource::Stopped,"sound stop");
  sf::Music stream;require(stream.openFromFile("fixture/pulse.ogg"),"stream open");stream.setLoop(true);stream.play();
  std::this_thread::sleep_for(std::chrono::milliseconds(100));require(stream.getStatus()==sf::SoundSource::Playing,"stream play");
  stream.pause();require(stream.getStatus()==sf::SoundSource::Paused,"stream pause");
  stream.play();std::this_thread::sleep_for(std::chrono::milliseconds(100));require(stream.getStatus()==sf::SoundSource::Playing,"stream resume");
  stream.stop();require(stream.getStatus()==sf::SoundSource::Stopped,"stream stop");
  std::cout<<"PASS playback control null sink and fmt\n";
}
