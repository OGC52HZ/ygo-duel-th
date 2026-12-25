// SPDX-License-Identifier: AGPL-3.0-or-later
// Original client query codec and exact receive callback over real loopback TCP.
// Not the complete NetServer/GenericDuel application or online room.
#define STANDARD_QA_NO_MAIN
#include "standard_team_smoke.cpp"
#include "core_utils.h"
#include "bufferio.h"
#include <arpa/inet.h>
#include <sys/socket.h>
#include <netinet/in.h>
#include <unistd.h>
#include <fcntl.h>
#include <cerrno>
#include <unordered_map>
#include <chrono>
#include <thread>
extern "C" {
struct event_base;struct bufferevent;struct evbuffer;
event_base* event_base_new();void event_base_free(event_base*);int event_base_loop(event_base*,int);
bufferevent* bufferevent_socket_new(event_base*,int,int);void bufferevent_free(bufferevent*);
void bufferevent_setcb(bufferevent*,void(*)(bufferevent*,void*),void(*)(bufferevent*,void*),void(*)(bufferevent*,short,void*),void*);
int bufferevent_enable(bufferevent*,short);evbuffer* bufferevent_get_input(bufferevent*);
size_t evbuffer_get_length(const evbuffer*);ssize_t evbuffer_copyout(evbuffer*,void*,size_t);int evbuffer_remove(evbuffer*,void*,size_t);
}
static constexpr int EV_READ=2,EVLOOP_NONBLOCK=2,BEV_OPT_CLOSE_ON_FREE=1;
static constexpr uint8_t CTOS_RESPONSE=0x01,CTOS_PLAYER_INFO=0x10,CTOS_JOIN_GAME=0x12,CTOS_LEAVE_GAME=0x13,CTOS_SURRENDER=0x14,CTOS_CHAT=0x16,CTOS_HS_TOOBSERVER=0x21;
struct TestPlayer{uint8_t state=0;};
struct NetServer{
 static inline std::unordered_map<bufferevent*,TestPlayer> users;
 static inline uint8_t net_server_read[0x20000];
 static inline std::vector<std::vector<uint8_t>> received;
 static void ServerEchoRead(bufferevent*,void*);
 static void HandleCTOSPacket(TestPlayer*,uint8_t* p,uint32_t n){received.emplace_back(p,p+n);} // test sink, not actual room dispatcher
};
#include "server_echo_read.inc"
static bool allowPacket(uint8_t state,uint8_t pktType){TestPlayer player{state};auto dp=&player;
#include "server_state_gate.inc"
}
static void stateGate(){
 require(allowPacket(CTOS_RESPONSE,CTOS_RESPONSE),"current response blocked");
 require(!allowPacket(CTOS_LEAVE_GAME,CTOS_RESPONSE),"spectator response allowed");
 require(!allowPacket(0xff,CTOS_RESPONSE),"inactive response allowed");
 require(allowPacket(CTOS_LEAVE_GAME,CTOS_LEAVE_GAME)&&allowPacket(CTOS_LEAVE_GAME,CTOS_CHAT),"spectator leave/chat blocked");
 std::cout<<"PASS original packet-state predicate: active response allowed, observer/inactive response blocked, observer leave/chat allowed (source predicate only)\n";
}
static void tcpSend(int fd,const std::vector<uint8_t>& b){
 size_t off=0;while(off<b.size()){auto n=send(fd,b.data()+off,b.size()-off,0);require(n>0,"TCP send");off+=n;}
}
static std::vector<uint8_t> frame(const std::vector<uint8_t>& p){
 require(p.size()<=65535,"framing bound");uint16_t n=p.size();std::vector<uint8_t> v(2);std::memcpy(v.data(),&n,2);v.insert(v.end(),p.begin(),p.end());return v;
}
static void network(){
 int server=socket(AF_INET,SOCK_STREAM,0);require(server>=0,"socket");
 sockaddr_in addr{};addr.sin_family=AF_INET;addr.sin_addr.s_addr=htonl(INADDR_LOOPBACK);addr.sin_port=0;
 require(bind(server,reinterpret_cast<sockaddr*>(&addr),sizeof(addr))==0&&listen(server,1)==0,"loopback listen");
 socklen_t alen=sizeof(addr);require(getsockname(server,reinterpret_cast<sockaddr*>(&addr),&alen)==0,"getsockname");
 int client=socket(AF_INET,SOCK_STREAM,0);require(client>=0&&connect(client,reinterpret_cast<sockaddr*>(&addr),sizeof(addr))==0,"TCP loopback connect");
 int accepted=accept(server,nullptr,nullptr);require(accepted>=0,"TCP accept");close(server);
 require(fcntl(accepted,F_SETFL,O_NONBLOCK)==0,"nonblock");
 auto base=event_base_new();require(base!=nullptr,"event base");
 auto bev=bufferevent_socket_new(base,accepted,BEV_OPT_CLOSE_ON_FREE);require(bev!=nullptr,"bufferevent");
 NetServer::users[bev]={};NetServer::received.clear();
 bufferevent_setcb(bev,NetServer::ServerEchoRead,nullptr,nullptr,nullptr);require(bufferevent_enable(bev,EV_READ)==0,"bufferevent enable");
 auto pump=[&](){for(int i=0;i<50;i++){event_base_loop(base,EVLOOP_NONBLOCK);std::this_thread::sleep_for(std::chrono::milliseconds(1));}};
 std::vector<uint8_t> p1{CTOS_PLAYER_INFO,1,2,3,4};auto f1=frame(p1);
 tcpSend(client,{f1[0]});pump();require(NetServer::received.empty(),"fragmented length premature callback");
 tcpSend(client,{f1[1],f1[2],f1[3]});pump();require(NetServer::received.empty(),"fragmented payload premature callback");
 tcpSend(client,std::vector<uint8_t>(f1.begin()+4,f1.end()));pump();require(NetServer::received==std::vector<std::vector<uint8_t>>{p1},"fragmented frame delivery mismatch");
 auto zero=frame({}),p2=std::vector<uint8_t>{CTOS_JOIN_GAME,9,8},p3=std::vector<uint8_t>{CTOS_HS_TOOBSERVER};
 auto f2=frame(p2),f3=frame(p3);zero.insert(zero.end(),f2.begin(),f2.end());zero.insert(zero.end(),f3.begin(),f3.end());
 tcpSend(client,zero);pump();require(NetServer::received==std::vector<std::vector<uint8_t>>{p1,p2,p3},"coalesced/zero frame mismatch");
 std::vector<uint8_t> p4(4096,0x42);p4[0]=CTOS_RESPONSE;tcpSend(client,frame(p4));pump();require(NetServer::received.size()==4&&NetServer::received.back()==p4,"large response framing mismatch");
 close(client);NetServer::users.erase(bev);bufferevent_free(bev);event_base_free(base);
 std::cout<<"PASS actual TCP loopback + libevent original receive callback: fragmented header/payload, coalesced frames, zero-length skip, 4096-byte frame; test dispatch only (not room server)\n";
}
static std::vector<uint32_t> queryCodes(const std::vector<uint8_t>& b){
 Reader r{b.data(),b.size()};auto total=r.get<uint32_t>();require(total==r.n,"query stream length");
 std::vector<uint32_t> codes;
 while(r.n){auto len=r.get<uint16_t>();if(!len)continue;require(len>=4&&len<=r.n,"query field length");Reader item{r.p,len};auto flag=item.get<uint32_t>();if(flag==QUERY_CODE)codes.push_back(item.get<uint32_t>());r.skip(len);}
 return codes;
}
static std::pair<std::vector<uint32_t>,std::vector<uint32_t>> filters(OCG_Duel d,int team,uint8_t loc,uint32_t flags){
 OCG_QueryInfo info{flags,static_cast<uint8_t>(team),loc,0,0};uint32_t n=0;
 auto b=static_cast<const uint8_t*>(OCG_DuelQueryLocation(d,&n,&info));require(b&&n,"native query");
 CoreUtils::QueryStream q(b);std::vector<uint8_t> own,pub;q.GenerateBuffer(own,true);q.GeneratePublicBuffer(pub);
 return {queryCodes(own),queryCodes(pub)};
}
static void nextMain(Game& g){
 for(int i=0;i<1000;i++){g.prompt.clear();int status=OCG_DuelProcess(g.d);uint32_t n=0;auto data=static_cast<const uint8_t*>(OCG_DuelGetMessage(g.d,&n));g.parse(data,n);
  if(status==OCG_DUEL_STATUS_AWAITING){require(!g.prompt.empty(),"no prompt");if(g.prompt[0]==MSG_SELECT_IDLECMD)return;g.respond();}
  require(status!=OCG_DUEL_STATUS_END,"unexpected duel end");}
 throw std::runtime_error("next main limit");
}
static void queryPrivacy(const Catalog& cards,std::array<Deck,4>& decks){
 HostTrace tr;Game g(cards,decks,1,1,false,-1,&tr);nextMain(g);
 for(int t=0;t<2;t++){
  auto [own,pub]=filters(g.d,t,LOCATION_HAND,0x3781fff);
  require(own.size()==5&&pub.empty(),"hidden hand public code leak");
  for(auto code:own)require(g.belongs(t,0,code),"own hand code wrong");
 }
 g.answer(3);nextMain(g);auto [setOwn,setPub]=filters(g.d,0,LOCATION_MZONE,0x3981fff);
 require(setOwn.size()==1&&setPub.empty(),"face-down field identity leaked");
 g.answer(7);nextMain(g);g.answer(0);nextMain(g);
 auto [faceOwn,facePub]=filters(g.d,1,LOCATION_MZONE,0x3981fff);
 require(faceOwn.size()==1&&facePub==faceOwn,"public face-up code removed");
 std::vector<uint8_t> all;for(auto& p:tr.packets){BufferIO::insert_value<uint32_t>(all,p.size());all.insert(all.end(),p.begin(),p.end());}
 CoreUtils::PacketStream stream(all.data(),all.size());size_t i=0;
 for(auto& p:stream){require(i<tr.packets.size()&&p.message==tr.packets[i][0]&&p.buffer==std::vector<uint8_t>(tr.packets[i].begin()+1,tr.packets[i].end()),"original packet stream decode mismatch");++i;}
 require(i==tr.packets.size(),"packet count");
 std::cout<<"PASS actual native queries through original CoreUtils: own hand codes visible, public/observer hidden hand and face-down field IDs suppressed, face-up monster public; actual PacketStream exact decode\n";
 // Original GenericDuel MSG_DRAW masking loop, applied to real native draw data.
 unsigned masked=0;
 for(auto packet:tr.packets)if(packet[0]==MSG_DRAW){
  auto* pbuf=packet.data()+1;auto player=BufferIO::Read<uint8_t>(pbuf);auto count=BufferIO::Read<uint32_t>(pbuf);
  auto* pbufw=pbuf;auto original=packet;
#include "draw_mask.inc"
  auto* prev=original.data()+6;auto* cur=packet.data()+6;
  for(unsigned j=0;j<count;j++){auto code=BufferIO::Read<uint32_t>(prev),pos=BufferIO::Read<uint32_t>(prev);auto filtered=BufferIO::Read<uint32_t>(cur),same=BufferIO::Read<uint32_t>(cur);
   require(code>0&&same==pos&&filtered==((pos&POS_FACEUP)?code:0),"draw masking wrong");if(!(pos&POS_FACEUP))++masked;}
  require(player<2,"draw team");
 }require(masked>0,"no hidden draw");
 std::cout<<"PASS original GenericDuel draw masking loop on real native draws: "<<masked<<" hidden codes zeroed, positions preserved\n";
}
int main(int argc,char** argv){try{
 require(argc==2,"synthetic fixture directory required");std::filesystem::path f=argv[1];auto cards=loadCatalog(f/"cards.tsv");std::array<Deck,4> decks;
 for(int i=0;i<4;i++)decks[i]=importDeck(f/("seat"+std::to_string(i)+".ydk"));
 network();stateGate();queryPrivacy(cards,decks);
 std::cout<<"PASS original protocol components host gate; NOT complete LAN/online/spectator application or Android\n";return 0;
 }catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}}
