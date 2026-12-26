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
 if(argc!=3)return 2;
 Fixture f;if(!loadFixture(argv[1],f))return 2;const uint32_t trapId=std::stoul(argv[2]);
 if(!f.cards.count(trapId)||f.cards.at(trapId).data.type!=TYPE_TRAP)return 2;
 State s{&f,trapId};OCG_DuelOptions o{};o.seed[0]=1;o.seed[1]=2;o.seed[2]=3;o.seed[3]=4;
 o.flags=DUEL_MODE_MR5|DUEL_PSEUDO_SHUFFLE;o.team1={8000,5,1};o.team2={8000,5,1};
 o.cardReader=reader;o.payload1=&s;o.scriptReader=script;o.payload2=&s;o.logHandler=logHandler;o.payload3=&s;o.cardReaderDone=done;o.payload4=&s;o.enableUnsafeLibraries=0;
 DuelGuard g;if(OCG_CreateDuel(&g.d,&o)!=OCG_DUEL_CREATION_SUCCESS||!g.d)return 2;
 if(!script(&s,g.d,"constant.lua")||!script(&s,g.d,"utility.lua"))return 2;
 for(int team=0;team<2;team++)for(int i=39;i>=0;i--){auto code=team==0&&i==0?trapId:f.normals[team*40+i];OCG_NewCardInfo c{(uint8_t)team,0,code,(uint8_t)team,LOCATION_DECK,0,POS_FACEDOWN_DEFENSE};OCG_DuelNewCard(g.d,&c);}
 OCG_StartDuel(g.d);
 auto count=[&](uint32_t loc){return OCG_DuelQueryCount(g.d,0,loc);};
 std::vector<uint8_t> prompt;unsigned turn=0,phase=0,draws=0,solves=0;
 int msg=-1,status=-1;bool bad=false,setChosen=false,verifiedSet=false,verifiedNoSameTurn=false,endChosen=false,activated=false,done=false;
 auto process=[&](){for(unsigned k=0;k<2000;k++){
  status=OCG_DuelProcess(g.d);uint32_t n=0;auto b=(const uint8_t*)OCG_DuelGetMessage(g.d,&n);
  while(n){if(n<4||!b){bad=true;break;}uint32_t len;memcpy(&len,b,4);b+=4;n-=4;if(!len||len>n){bad=true;break;}msg=*b;prompt.assign(b,b+len);
   if(msg==MSG_NEW_TURN)turn++;if(msg==MSG_NEW_PHASE&&len>=3){uint16_t v;memcpy(&v,b+1,2);phase=v;}
   if(msg==MSG_RETRY)bad=true;if(activated&&msg==MSG_DRAW)draws++;if(activated&&msg==MSG_CHAIN_SOLVED)solves++;b+=len;n-=len;
  }if(bad||s.errors||s.failedLoads||s.missingData||status==OCG_DUEL_STATUS_AWAITING||status==OCG_DUEL_STATUS_END)break;
 }};
 process();if(msg!=MSG_SELECT_IDLECMD||turn!=1||phase!=PHASE_MAIN1||count(LOCATION_HAND)!=5||count(LOCATION_DECK)!=35)return 1;
 for(unsigned step=0;step<50;step++){
  if(bad||s.errors||s.failedLoads||s.missingData||status!=OCG_DUEL_STATUS_AWAITING)break;
  if(activated&&solves==1&&turn==2&&count(LOCATION_GRAVE)==1&&draws==1){done=true;break;}
  auto rd32=[&](size_t off){uint32_t v=0;memcpy(&v,prompt.data()+off,4);return v;};
  std::vector<uint32_t> response;std::vector<uint8_t> raw;
  if(msg==MSG_SELECT_IDLECMD&&turn==1&&prompt.size()>=2&&prompt[1]==0){
   size_t off=2;bool ok=true;int setIdx=-1;bool trapAdvertised=false;
   for(int j=0;j<6&&ok;j++){if(off+4>prompt.size()){ok=false;break;}auto n=rd32(off);off+=4;size_t each=6+(j==2?1:4)+(j==5?9:0);
    if(n>512||n>(prompt.size()-off)/each){ok=false;break;}
    if(j==4||j==5)for(uint32_t i=0;i<n;i++)if(rd32(off+i*each)==trapId){if(j==4)setIdx=i;else trapAdvertised=true;}
    off+=n*each;
   }
   if(ok&&off+3==prompt.size()){
    if(!setChosen&&setIdx>=0&&!trapAdvertised){response={uint32_t(setIdx<<16)|4u};setChosen=true;}
    else if(setChosen&&!trapAdvertised&&prompt[off+1]&&count(LOCATION_HAND)==4&&count(LOCATION_SZONE)==1&&count(LOCATION_GRAVE)==0){
      verifiedSet=true;verifiedNoSameTurn=true;endChosen=true;response={7};
    }
   }
  }else if(msg==MSG_SELECT_PLACE&&prompt.size()==7&&prompt[2]==1&&prompt[1]==0){uint32_t mask=rd32(3);for(unsigned i=0;i<5;i++)if(!(mask&(1u<<(8+i)))){raw={0,LOCATION_SZONE,(uint8_t)i};break;}}
  else if(msg==MSG_SELECT_CHAIN&&prompt.size()>=16&&prompt[3]<=1){
   auto n=rd32(12);
   if(turn==2&&!activated&&prompt[1]==0&&n==1&&prompt.size()>=20&&rd32(16)==trapId){response={0};activated=true;}
   else if(prompt[3]==0){response={0xffffffffu};}
  }
  if(response.empty()&&raw.empty()){bad=true;std::cerr<<"unsupported observed prompt "<<msg<<" turn "<<turn<<" phase "<<phase<<"\n";break;}
  if(!raw.empty())OCG_DuelSetResponse(g.d,raw.data(),uint32_t(raw.size()));else OCG_DuelSetResponse(g.d,response.data(),uint32_t(response.size()*4));
  process();
 }
 bool optional=std::all_of(s.missingNames.begin(),s.missingNames.end(),[&](const auto& n){if(n=="c0.lua")return true;for(auto id:f.normals)if(n=="c"+std::to_string(id)+".lua")return true;return false;});
 bool pass=done&&!bad&&verifiedSet&&verifiedNoSameTurn&&endChosen&&activated&&solves==1&&draws==1&&s.ruleLoads>=1&&!s.errors&&!s.failedLoads&&!s.missingData&&optional&&count(LOCATION_HAND)==5&&count(LOCATION_DECK)==34&&count(LOCATION_GRAVE)==1&&count(LOCATION_SZONE)==0&&OCG_DuelQueryCount(g.d,1,LOCATION_HAND)==6;
 std::cout<<(pass?"PASS":"UNVERIFIED")<<" set_turn1="<<verifiedSet<<" activation_forbidden_same_turn="<<verifiedNoSameTurn<<" turn="<<turn<<" trap_chain="<<activated<<" solved="<<solves<<" draw_messages="<<draws<<" hand="<<count(LOCATION_HAND)<<" deck="<<count(LOCATION_DECK)<<" grave="<<count(LOCATION_GRAVE)<<" szone="<<count(LOCATION_SZONE)<<" opponent_hand="<<OCG_DuelQueryCount(g.d,1,LOCATION_HAND)<<" errors="<<s.errors<<" optional_only="<<optional<<"\n";
 return pass?0:1;
}
