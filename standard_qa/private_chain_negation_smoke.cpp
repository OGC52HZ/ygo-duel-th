// SPDX-License-Identifier: AGPL-3.0-or-later
// Private, bounded game-rule initialization QA. No network, deck-file parser,
// external targets or unsafe Lua libraries. This is NOT full rule behavior.
#include "ocgapi.h"
#include "ocgapi_constants.h"
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <map>
#include <set>
#include <sstream>
#include <string>
#include <vector>
namespace fs=std::filesystem;
struct Card { OCG_CardData data{}; std::vector<uint16_t> sets; };
struct Fixture {
  fs::path root;
  std::map<uint32_t,Card> cards;
  std::vector<uint32_t> normals;
  std::vector<fs::path> dirs;
};
struct State {
  const Fixture* f{};
  uint32_t rule{};
  unsigned errors{},missingData{},expectedScriptOnly{},missingScripts{},scriptLoads{},ruleLoads{},failedLoads{};
  std::set<std::string> missingNames;
};
static bool loadFixture(const fs::path& root,Fixture& f) {
  f.root=root;
  std::ifstream in(root/"cards.tsv");
  uint32_t id,alias,type,attribute,scope;int64_t setcode,race;int32_t atk,def,level;
  while(in>>id>>alias>>setcode>>type>>atk>>def>>level>>attribute>>race>>scope){
    if(f.cards.count(id))return false;
    Card c;auto& d=c.data;d.code=id;d.alias=alias;d.type=type;d.attack=atk;d.defense=def;
    d.attribute=attribute;d.race=(uint64_t)race;
    auto level_bits=(uint32_t)level;d.level=level<0?uint32_t(-(level&0xff)):level_bits&0xff;
    d.lscale=(level_bits>>24)&255;d.rscale=(level_bits>>16)&255;
    if(type&TYPE_LINK){d.link_marker=(uint32_t)def;d.defense=0;}
    for(int i=0;i<4;i++){uint16_t sc=(uint64_t(setcode)>>(i*16))&0xffff;if(sc)c.sets.push_back(sc);}
    if(!c.sets.empty())c.sets.push_back(0);
    f.cards.emplace(id,std::move(c));
  }
  for(auto& [id,c]:f.cards)c.data.setcodes=c.sets.empty()?nullptr:c.sets.data();
  std::ifstream deck(root/"normal_ids.txt");while(deck>>id)f.normals.push_back(id);
  for(const char* prefix:{"expansions/script","script"}){
    auto base=root/prefix;f.dirs.push_back(base);
    std::vector<fs::path> sub;
    for(auto& x:fs::directory_iterator(base))if(x.is_directory())sub.push_back(x.path());
    std::sort(sub.begin(),sub.end());f.dirs.insert(f.dirs.end(),sub.begin(),sub.end());
  }
  return f.cards.size()==25156&&f.normals.size()==80;
}
static void reader(void* p,uint32_t code,OCG_CardData* d){
  auto& x=*static_cast<State*>(p);
  auto i=x.f->cards.find(code);
  if(i==x.f->cards.end()){
    if(code==777777777&&x.rule==code)x.expectedScriptOnly++;
    else x.missingData++;
    return; // original client leaves absent data untouched
  }
  *d=i->second.data;
}
static void done(void*,OCG_CardData*){}
static int script(void* p,OCG_Duel duel,const char* name){
  auto& s=*static_cast<State*>(p);
  fs::path relative(name);
  if(relative.is_absolute()||relative.extension()!=".lua"){s.missingScripts++;s.failedLoads++;return 0;}
  for(auto& c:relative)if(c==".."){s.missingScripts++;s.failedLoads++;return 0;}
  for(auto& path:s.f->dirs){
    auto full=path/relative;
    if(!fs::is_regular_file(full))continue;
    std::ifstream in(full,std::ios::binary);
    std::string b((std::istreambuf_iterator<char>(in)),{});
    if(b.size()>=3&&(unsigned char)b[0]==0xef&&(unsigned char)b[1]==0xbb&&(unsigned char)b[2]==0xbf)b.erase(0,3);
    if(b.empty()){s.missingScripts++;s.failedLoads++;return 0;}
    int r=OCG_LoadScript(duel,b.data(),(uint32_t)b.size(),name);
    if(r){s.scriptLoads++;if(name==("c"+std::to_string(s.rule)+".lua"))s.ruleLoads++;}
    else {s.missingScripts++;s.failedLoads++;}
    return r;
  }
  s.missingScripts++;s.missingNames.insert(name);return 0;
}
static void logHandler(void* p,const char* msg,int type){
  auto& s=*static_cast<State*>(p);
  if(type==OCG_LOG_TYPE_ERROR){s.errors++;std::cerr<<"ERROR "<<msg<<"\n";}
}
struct DuelGuard {OCG_Duel d{};~DuelGuard(){if(d)OCG_DestroyDuel(d);}};

int main(int argc,char**argv){
 if(argc!=4)return 2;Fixture f;if(!loadFixture(argv[1],f))return 2;uint32_t trapId=std::stoul(argv[2]),spellId=std::stoul(argv[3]);if(!f.cards.count(trapId)||!f.cards.count(spellId))return 2;
 for(bool negate:{false,true}){
  State s{&f,0};OCG_DuelOptions o{};o.seed[0]=1;o.seed[1]=2;o.seed[2]=3;o.seed[3]=4;o.flags=DUEL_MODE_MR5|DUEL_PSEUDO_SHUFFLE;o.team1={8000,5,1};o.team2={8000,5,1};
  o.cardReader=reader;o.payload1=&s;o.scriptReader=script;o.payload2=&s;o.logHandler=logHandler;o.payload3=&s;o.cardReaderDone=done;o.payload4=&s;o.enableUnsafeLibraries=0;
  DuelGuard g;if(OCG_CreateDuel(&g.d,&o)!=OCG_DUEL_CREATION_SUCCESS||!g.d)return 2;if(!script(&s,g.d,"constant.lua")||!script(&s,g.d,"utility.lua"))return 2;
  for(int team=0;team<2;team++)for(int i=39;i>=0;i--){auto code=i==0?(team?spellId:trapId):f.normals[team*40+i];OCG_NewCardInfo c{(uint8_t)team,0,code,(uint8_t)team,LOCATION_DECK,0,POS_FACEDOWN_DEFENSE};OCG_DuelNewCard(g.d,&c);}
  OCG_StartDuel(g.d);auto count=[&](unsigned team,uint32_t l){return OCG_DuelQueryCount(g.d,team,l);};std::vector<uint8_t> prompt;
  int msg=-1,status=-1;unsigned turn=0,phase=0,steps=0,solves=0,draws=0,negatedMessages=0;bool bad=false,trapSet=false,setVerified=false,spellChosen=false,chainDecision=false,costChosen=false,costMoved=false,done=false;uint32_t costId=0;
  auto process=[&](){for(unsigned k=0;k<2000;k++){status=OCG_DuelProcess(g.d);uint32_t n=0;auto b=(const uint8_t*)OCG_DuelGetMessage(g.d,&n);
   while(n){if(n<4||!b){bad=true;break;}uint32_t len;memcpy(&len,b,4);b+=4;n-=4;if(!len||len>n){bad=true;break;}msg=*b;prompt.assign(b,b+len);if(msg==MSG_NEW_TURN)turn++;if(msg==MSG_NEW_PHASE&&len>=3){uint16_t v;memcpy(&v,b+1,2);phase=v;}if(msg==MSG_RETRY)bad=true;
    if(spellChosen&&msg==MSG_CHAIN_SOLVED)solves++;if(spellChosen&&msg==MSG_DRAW)draws++;if(spellChosen&&msg==MSG_CHAIN_NEGATED)negatedMessages++;
    if(costChosen&&msg==MSG_MOVE&&len>=29){uint32_t code;memcpy(&code,b+1,4);if(code==costId&&b[5]==0&&b[6]==LOCATION_HAND&&b[15]==0&&b[16]==LOCATION_GRAVE)costMoved=true;}
    b+=len;n-=len;}
   if(bad||s.errors||s.failedLoads||s.missingData||status==OCG_DUEL_STATUS_AWAITING||status==OCG_DUEL_STATUS_END)break;
  }};
  process();if(msg!=MSG_SELECT_IDLECMD||turn!=1||phase!=PHASE_MAIN1)return 1;
  for(;steps<70;steps++){
   if(bad||s.errors||s.failedLoads||s.missingData||status!=OCG_DUEL_STATUS_AWAITING)break;
   if(spellChosen&&chainDecision&&msg==MSG_SELECT_IDLECMD&&turn==2&&phase==PHASE_MAIN1){done=true;break;}
   auto rd32=[&](size_t off){uint32_t v=0;memcpy(&v,prompt.data()+off,4);return v;};std::vector<uint32_t> response;std::vector<uint8_t> raw;
   if(msg==MSG_SELECT_IDLECMD&&prompt.size()>=6&&prompt[1]<=1){
    auto p=prompt[1];size_t off=2;bool ok=true;int index=-1;bool sameTrap=false;
    for(int j=0;j<6&&ok;j++){if(off+4>prompt.size()){ok=false;break;}auto n=rd32(off);off+=4;size_t each=6+(j==2?1:4)+(j==5?9:0);if(n>512||n>(prompt.size()-off)/each){ok=false;break;}
     for(uint32_t i=0;i<n;i++){auto code=rd32(off+i*each);if(turn==1&&p==0&&!trapSet&&j==4&&code==trapId)index=i;if(turn==1&&p==0&&j==5&&code==trapId)sameTrap=true;if(turn==2&&p==1&&!spellChosen&&j==5&&code==spellId)index=i;}
     off+=n*each;
    }
    if(ok&&off+3==prompt.size()){
     if(turn==1&&p==0&&!trapSet&&index>=0&&!sameTrap){trapSet=true;response={uint32_t(index<<16)|4u};}
     else if(turn==1&&p==0&&trapSet&&!sameTrap&&prompt[off+1]&&count(0,LOCATION_SZONE)==1&&count(0,LOCATION_HAND)==4){setVerified=true;response={7};}
     else if(turn==2&&p==1&&setVerified&&!spellChosen&&index>=0&&count(1,LOCATION_HAND)==6&&count(1,LOCATION_DECK)==34){spellChosen=true;response={uint32_t(index<<16)|5u};}
    }
   }else if(msg==MSG_SELECT_PLACE&&prompt.size()==7&&prompt[1]<=1&&prompt[2]==1){
    auto mask=rd32(3);for(unsigned i=0;i<5;i++)if(!(mask&(1u<<(8+i)))){raw={prompt[1],LOCATION_SZONE,(uint8_t)i};break;}
   }else if(msg==MSG_SELECT_CHAIN&&prompt.size()>=16&&prompt[3]<=1){
    auto n=rd32(12);
    if(spellChosen&&turn==2&&prompt[1]==0&&!chainDecision&&n==1&&prompt.size()>=20&&rd32(16)==trapId){chainDecision=true;if(negate)response={0};else if(!prompt[3])response={0xffffffffu};}
    else if(!prompt[3])response={0xffffffffu};
   }else if(negate&&chainDecision&&!costChosen&&msg==MSG_SELECT_CARD&&prompt.size()>=15&&prompt[1]==0&&rd32(3)==1&&rd32(7)==1){
    auto n=rd32(11);if(n<=512&&n<=(prompt.size()-15)/14)for(uint32_t i=0;i<n;i++){auto code=rd32(15+i*14);if(f.cards.count(code)&&f.cards.at(code).data.type==(TYPE_MONSTER|TYPE_NORMAL)){costId=code;costChosen=true;response={0,1,i};break;}}
   }
   if(response.empty()&&raw.empty()){bad=true;std::cerr<<"unsupported actual prompt "<<msg<<" turn "<<turn<<" phase "<<phase<<"\n";break;}
   if(!raw.empty())OCG_DuelSetResponse(g.d,raw.data(),uint32_t(raw.size()));else OCG_DuelSetResponse(g.d,response.data(),uint32_t(response.size()*4));process();
  }
  bool optional=std::all_of(s.missingNames.begin(),s.missingNames.end(),[&](const auto& n){if(n=="c0.lua")return true;for(auto id:f.normals)if(n=="c"+std::to_string(id)+".lua")return true;return false;});
  bool pass=done&&!bad&&!s.errors&&!s.failedLoads&&!s.missingData&&optional&&setVerified&&spellChosen&&chainDecision&&solves>=1&&negatedMessages==(negate?1u:0u)&&draws==(negate?0u:1u)&&costChosen==negate&&costMoved==negate&&count(0,LOCATION_HAND)==(negate?3u:4u)&&count(0,LOCATION_GRAVE)==(negate?2u:0u)&&count(0,LOCATION_SZONE)==(negate?0u:1u)&&count(1,LOCATION_HAND)==(negate?5u:7u)&&count(1,LOCATION_DECK)==(negate?34u:32u)&&count(1,LOCATION_GRAVE)==1;
  std::cout<<(pass?"PASS":"UNVERIFIED")<<" choice="<<(negate?"negate":"decline")<<" negated="<<negatedMessages<<" solved="<<solves<<" draw_messages="<<draws<<" cost_to_grave="<<costMoved<<" host_hand="<<count(0,LOCATION_HAND)<<" host_grave="<<count(0,LOCATION_GRAVE)<<" host_szone="<<count(0,LOCATION_SZONE)<<" opponent_hand="<<count(1,LOCATION_HAND)<<" opponent_deck="<<count(1,LOCATION_DECK)<<" opponent_grave="<<count(1,LOCATION_GRAVE)<<" choices="<<steps<<" errors="<<s.errors<<"\n";
  if(!pass)return 1;
 }
 return 0;
}
