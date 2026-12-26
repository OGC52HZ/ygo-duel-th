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
  unsigned errors{},missingData{},expectedScriptOnly{},missingScripts{},scriptLoads{},ruleLoads{};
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
  if(relative.is_absolute()||relative.extension()!=".lua"){s.missingScripts++;return 0;}
  for(auto& c:relative)if(c==".."){s.missingScripts++;return 0;}
  for(auto& path:s.f->dirs){
    auto full=path/relative;
    if(!fs::is_regular_file(full))continue;
    std::ifstream in(full,std::ios::binary);
    std::string b((std::istreambuf_iterator<char>(in)),{});
    if(b.size()>=3&&(unsigned char)b[0]==0xef&&(unsigned char)b[1]==0xbb&&(unsigned char)b[2]==0xbf)b.erase(0,3);
    if(b.empty()){s.missingScripts++;return 0;}
    int r=OCG_LoadScript(duel,b.data(),(uint32_t)b.size(),name);
    if(r){s.scriptLoads++;if(name==("c"+std::to_string(s.rule)+".lua"))s.ruleLoads++;}
    else s.missingScripts++;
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
  Fixture f;if(!loadFixture(argv[1],f)){std::cerr<<"fixture failed\n";return 2;}
  State s{&f,(uint32_t)std::stoul(argv[2])};
  OCG_DuelOptions o{};o.seed[0]=1;o.seed[1]=2;o.seed[2]=3;o.seed[3]=4;
  o.flags=DUEL_MODE_MR5|DUEL_PSEUDO_SHUFFLE;o.team1={8000,5,1};o.team2={8000,5,1};
  o.cardReader=reader;o.payload1=&s;o.scriptReader=script;o.payload2=&s;
  o.logHandler=logHandler;o.payload3=&s;o.cardReaderDone=done;o.payload4=&s;
  o.enableUnsafeLibraries=0; // deliberate isolated safe-script diagnostic, differs from client setting
  DuelGuard g;
  bool created=OCG_CreateDuel(&g.d,&o)==OCG_DUEL_CREATION_SUCCESS&&g.d;
  if(!created){std::cerr<<"create failed\n";return 1;}
  if(!script(&s,g.d,"constant.lua")||!script(&s,g.d,"utility.lua")){std::cerr<<"bootstrap failed\n";return 1;}
  if(s.rule){OCG_NewCardInfo special{0,0,s.rule,0,0,0,POS_FACEDOWN_DEFENSE};OCG_DuelNewCard(g.d,&special);}
  for(int team=0;team<2;team++){
    for(int i=39;i>=0;i--){
      OCG_NewCardInfo c{(uint8_t)team,0,f.normals[team*40+i],(uint8_t)team,LOCATION_DECK,0,POS_FACEDOWN_DEFENSE};
      OCG_DuelNewCard(g.d,&c);
    }
  }
  OCG_StartDuel(g.d);
  int status=-1,last=-1,turns=0,frames=0;bool retry=false,malformed=false;
  for(int i=0;i<2000;i++){
    status=OCG_DuelProcess(g.d);uint32_t n=0;
    auto b=(const uint8_t*)OCG_DuelGetMessage(g.d,&n);
    while(n){
      if(n<4||!b){malformed=true;break;}
      uint32_t len;memcpy(&len,b,4);b+=4;n-=4;
      if(!len||len>n){malformed=true;break;}
      last=*b;frames++;if(last==MSG_NEW_TURN)turns++;
      if(last==MSG_RETRY)retry=true;
      b+=len;n-=len;
    }
    if(malformed||retry||s.errors||status==OCG_DUEL_STATUS_AWAITING||status==OCG_DUEL_STATUS_END)break;
  }
  unsigned h0=OCG_DuelQueryCount(g.d,0,LOCATION_HAND),h1=OCG_DuelQueryCount(g.d,1,LOCATION_HAND);
  // Independent first control observed exactly 80 ordinary Normal-card
  // script requests plus c0.lua absent, with no core error. Every actual
  // special rule case had the identical set. Count ONLY these confirmed
  // optional requests; any existing script load failure or additional missing
  // name still fails. Require the script-only rule's absent metadata exactly.
  std::set<std::string> expectedOptional{"c0.lua"};
  bool normalOnly=true;
  for(auto id:f.normals){auto i=f.cards.find(id);normalOnly&=i!=f.cards.end()&&i->second.data.type==(TYPE_MONSTER|TYPE_NORMAL);expectedOptional.insert("c"+std::to_string(id)+".lua");}
  bool onlyExpectedOptional=normalOnly&&expectedOptional.size()==81&&s.missingNames==expectedOptional&&s.missingScripts==expectedOptional.size();
  bool scriptOnlyCorrect=s.expectedScriptOnly==(s.rule==777777777?1u:0u);
  bool controlCorrect=s.rule!=0||(last==MSG_SELECT_IDLECMD&&turns==1&&h0==5&&h1==5);
  bool pass=status==OCG_DUEL_STATUS_AWAITING&&!malformed&&!retry&&!s.errors&&!s.missingData&&onlyExpectedOptional&&scriptOnlyCorrect&&controlCorrect&&(!s.rule||s.ruleLoads==1)&&frames>0;
  std::cout<<(pass?"PASS":"UNVERIFIED")<<" rule="<<s.rule<<" first_status="<<status<<" last_msg="<<last
           <<" script_loads="<<s.scriptLoads<<" exact_rule_loads="<<s.ruleLoads
           <<" logs_error="<<s.errors<<" missing_scripts="<<s.missingScripts<<" expected_optional_only="<<onlyExpectedOptional
           <<" unexpected_missing_data="<<s.missingData<<" known_script_only="<<s.expectedScriptOnly
           <<" turns="<<turns<<" frames="<<frames<<" hand0="<<h0<<" hand1="<<h1
           <<" retry="<<retry<<" malformed="<<malformed<<" unsafe_libraries=0\n";
  for(auto& n:s.missingNames)std::cerr<<"missing script "<<n<<"\n";
  return pass?0:1;
}

