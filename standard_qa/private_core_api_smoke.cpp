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
 if(argc!=4)return 2;int major=-1,minor=-1;OCG_GetVersion(&major,&minor);if(major!=OCG_VERSION_MAJOR||minor!=OCG_VERSION_MINOR)return 2;Fixture f;if(!loadFixture(argv[1],f))return 2;uint32_t attacker=std::stoul(argv[2]),defender=std::stoul(argv[3]);
 if(!f.cards.count(attacker)||!f.cards.count(defender))return 2;
 const auto& a=f.cards.at(attacker).data;const auto& d=f.cards.at(defender).data;
 if(a.type!=(TYPE_MONSTER|TYPE_NORMAL)||d.type!=(TYPE_MONSTER|TYPE_NORMAL)||a.attack!=1900||d.attack!=1500||a.level!=4||d.level!=4)return 2;
 State s{&f,0};OCG_DuelOptions o{};o.seed[0]=1;o.seed[1]=2;o.seed[2]=3;o.seed[3]=4;o.flags=DUEL_MODE_MR5|DUEL_PSEUDO_SHUFFLE;o.team1={8000,5,1};o.team2={8000,5,1};
 o.cardReader=reader;o.payload1=&s;o.scriptReader=script;o.payload2=&s;o.logHandler=logHandler;o.payload3=&s;o.cardReaderDone=done;o.payload4=&s;o.enableUnsafeLibraries=0;
 DuelGuard g;if(OCG_CreateDuel(&g.d,&o)!=OCG_DUEL_CREATION_SUCCESS||!g.d)return 2;if(!script(&s,g.d,"constant.lua")||!script(&s,g.d,"utility.lua"))return 2;
 for(int team=0;team<2;team++)for(int i=39;i>=0;i--){auto code=i==0?(team?defender:attacker):f.normals[team*40+i];OCG_NewCardInfo c{(uint8_t)team,0,code,(uint8_t)team,LOCATION_DECK,0,POS_FACEDOWN_DEFENSE};OCG_DuelNewCard(g.d,&c);}
 OCG_StartDuel(g.d);
 std::vector<uint8_t> prompt;int msg=-1,status=-1;unsigned turn=0,phase=0,steps=0,attackChoices=0,summons=0;bool bad=false,hostSummon=false,oppSummon=false,defenderDestroyed=false,won=false,queriesVerified=false;int winner=-1;
 std::vector<uint32_t> damage;
 auto process=[&](){for(unsigned k=0;k<2000;k++){status=OCG_DuelProcess(g.d);uint32_t n=0;auto b=(const uint8_t*)OCG_DuelGetMessage(g.d,&n);
  while(n){if(n<4||!b){bad=true;break;}uint32_t len;memcpy(&len,b,4);b+=4;n-=4;if(!len||len>n){bad=true;break;}msg=*b;prompt.assign(b,b+len);if(msg==MSG_NEW_TURN)turn++;if(msg==MSG_NEW_PHASE&&len>=3){uint16_t v;memcpy(&v,b+1,2);phase=v;}if(msg==MSG_RETRY)bad=true;if(msg==MSG_SUMMONED)summons++;
   if(msg==MSG_DAMAGE&&len==6){uint32_t amount;memcpy(&amount,b+2,4);if(b[1]==1)damage.push_back(amount);else bad=true;}
   if(msg==MSG_MOVE&&len>=29){uint32_t code;memcpy(&code,b+1,4);if(code==defender&&b[5]==1&&b[6]==LOCATION_MZONE&&b[15]==1&&b[16]==LOCATION_GRAVE)defenderDestroyed=true;}
   if(msg==MSG_WIN&&len>=3){winner=b[1];won=true;}
   b+=len;n-=len;}
  if(bad||s.errors||s.failedLoads||s.missingData||status==OCG_DUEL_STATUS_AWAITING||status==OCG_DUEL_STATUS_END||won)break;
 }};
 process();if(msg!=MSG_SELECT_IDLECMD||turn!=1||phase!=PHASE_MAIN1)return 1;
 for(;steps<200&&!won;steps++){
  if(bad||s.errors||s.failedLoads||s.missingData||status!=OCG_DUEL_STATUS_AWAITING)break;
  if(!queriesVerified&&turn==1&&summons==1&&msg==MSG_SELECT_IDLECMD){
    OCG_QueryInfo qi{QUERY_CODE|QUERY_POSITION|QUERY_ATTACK,0,LOCATION_MZONE,0,0};
    uint32_t n=0;auto p=(const uint8_t*)OCG_DuelQuery(g.d,&n,&qi);if(!p||n<30)return 1;
    std::vector<uint8_t> one(p,p+n);
    size_t pos=0;bool code=false,attack=false,position=false,ended=false;
    while(pos+2<=one.size()){
      uint16_t length;memcpy(&length,one.data()+pos,2);pos+=2;if(length<4||length>one.size()-pos)return 1;
      uint32_t flag;memcpy(&flag,one.data()+pos,4);
      if(length==8){uint32_t value;memcpy(&value,one.data()+pos+4,4);if(flag==QUERY_CODE)code=value==attacker;else if(flag==QUERY_ATTACK)attack=value==1900;else if(flag==QUERY_POSITION)position=value==POS_FACEUP_ATTACK;}
      pos+=length;if(flag==QUERY_END){ended=true;break;}
    }
    if(!code||!attack||!position||!ended||pos!=one.size())return 1;
    p=(const uint8_t*)OCG_DuelQueryLocation(g.d,&n,&qi);if(!p||n<4+one.size())return 1;
    uint32_t body;memcpy(&body,p,4);if(body!=n-4||!std::equal(one.begin(),one.end(),p+4))return 1;
    if(OCG_DuelQueryCount(g.d,0,LOCATION_MZONE)!=1||OCG_DuelQueryCount(g.d,0,LOCATION_HAND)!=4)return 1;
    p=(const uint8_t*)OCG_DuelQueryField(g.d,&n);if(!p||n<8)return 1;uint32_t lp;memcpy(&lp,p+4,4);if(lp!=8000)return 1;
    queriesVerified=true;std::cout<<"PASS original version "<<major<<"."<<minor<<" single card and location query agree with field and count\n";
   }
  auto rd32=[&](size_t off){uint32_t v=0;memcpy(&v,prompt.data()+off,4);return v;};std::vector<uint32_t> response;std::vector<uint8_t> raw;
  if(msg==MSG_SELECT_IDLECMD&&prompt.size()>=6&&prompt[1]<=1){
   auto player=prompt[1];size_t off=2;int idx=-1;bool ok=true;
   for(int j=0;j<6&&ok;j++){if(off+4>prompt.size()){ok=false;break;}auto n=rd32(off);off+=4;size_t each=6+(j==2?1:4)+(j==5?9:0);if(n>512||n>(prompt.size()-off)/each){ok=false;break;}if(j==0)for(uint32_t i=0;i<n;i++)if(rd32(off+i*each)==(player?defender:attacker)){idx=int(i);break;}off+=n*each;}
   if(ok&&off+3==prompt.size()){
    if(idx>=0&&((turn==1&&!player&&!hostSummon)||(turn==2&&player&&!oppSummon))){response={uint32_t(idx<<16)};if(player)oppSummon=true;else hostSummon=true;}
    else if(!player&&turn>=3&&phase==PHASE_MAIN1&&prompt[off])response={6};
    else if(prompt[off+1])response={7};
   }
  }else if(msg==MSG_SELECT_PLACE&&prompt.size()==7&&prompt[2]==1){auto mask=rd32(3);for(unsigned i=0;i<5;i++)if(!(mask&(1u<<i))){raw={prompt[1],LOCATION_MZONE,(uint8_t)i};break;}}
  else if(msg==MSG_SELECT_POSITION&&prompt.size()==7){if(prompt.back()&POS_FACEUP_ATTACK)response={POS_FACEUP_ATTACK};}
  else if(msg==MSG_SELECT_BATTLECMD&&prompt.size()>=10&&prompt[1]==0){
   auto n=rd32(2);size_t off=6+19ull*n;
   if(n<=512&&off+4<=prompt.size()){auto m=rd32(off);off+=4;if(m<=512&&m<=(prompt.size()-off)/8&&off+8*m+2==prompt.size()){
    for(uint32_t i=0;i<m;i++)if(rd32(off+i*8)==attacker){response={(i<<16)|1u};attackChoices++;break;}
    if(response.empty()){if(prompt[off+8*m+1])response={3};else if(prompt[off+8*m])response={2};}
   }}
  }else if(msg==MSG_SELECT_CARD&&prompt.size()>=15&&prompt[1]==0&&rd32(3)==1&&rd32(7)>=1){auto n=rd32(11);if(n<=512&&n<=(prompt.size()-15)/14)for(uint32_t i=0;i<n;i++)if(rd32(15+i*14)==defender){response={0,1,i};break;}}
  if(response.empty()&&msg==MSG_SELECT_CARD&&prompt.size()>=15&&phase==PHASE_END&&prompt[1]<=1&&rd32(3)==1&&rd32(7)==1){auto n=rd32(11);if(n<=512&&n<=(prompt.size()-15)/14)for(uint32_t i=0;i<n;i++){auto code=rd32(15+i*14);if(f.cards.count(code)&&f.cards.at(code).data.type==(TYPE_MONSTER|TYPE_NORMAL)){response={0,1,i};break;}}}
  else if(msg==MSG_SELECT_CHAIN&&prompt.size()>=16&&prompt[3]==0)response={0xffffffffu};
  if(response.empty()&&raw.empty()){bad=true;std::cerr<<"unsupported actual prompt "<<msg<<" turn "<<turn<<" phase "<<phase<<"\n";break;}
  if(!raw.empty())OCG_DuelSetResponse(g.d,raw.data(),uint32_t(raw.size()));else OCG_DuelSetResponse(g.d,response.data(),uint32_t(response.size()*4));process();
 }
 const std::vector<uint32_t> wanted{400,1900,1900,1900,1900};
 bool optional=std::all_of(s.missingNames.begin(),s.missingNames.end(),[&](const auto& n){if(n=="c0.lua"||n=="c"+std::to_string(attacker)+".lua"||n=="c"+std::to_string(defender)+".lua")return true;for(auto id:f.normals)if(n=="c"+std::to_string(id)+".lua")return true;return false;});
 bool pass=queriesVerified&&won&&winner==0&&turn==11&&!bad&&!s.errors&&!s.failedLoads&&!s.missingData&&optional&&hostSummon&&oppSummon&&summons==2&&defenderDestroyed&&attackChoices==5&&damage==wanted;
 std::cout<<(pass?"PASS":"UNVERIFIED")<<" winner="<<winner<<" turn="<<turn<<" summons="<<summons<<" defender_destroyed="<<defenderDestroyed<<" attacks="<<attackChoices<<" damage=";for(auto n:damage)std::cout<<n<<",";std::cout<<" choices="<<steps<<" errors="<<s.errors<<" optional_only="<<optional<<"\n";return pass?0:1;
}
