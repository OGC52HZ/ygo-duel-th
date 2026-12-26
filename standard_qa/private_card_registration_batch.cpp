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

int main(int argc,char** argv) {
 if(argc!=5)return 2;
 const std::string category=argv[2];
 if(category!="effect"&&category!="spell"&&category!="trap")return 2;
 const size_t begin=std::stoull(argv[3]), count=std::stoull(argv[4]);
 if(count==0||count>500)return 2;
 Fixture f;if(!loadFixture(argv[1],f))return 2;
 std::map<std::string,std::vector<uint32_t>> group;
 std::ifstream in(f.root/"cards.tsv");
 uint32_t id,alias,type,attribute,scope;int64_t setcode,race;int32_t atk,def,level;
 while(in>>id>>alias>>setcode>>type>>atk>>def>>level>>attribute>>race>>scope){
   if((scope&0x1000)||(type&TYPE_TOKEN))continue;
   if(type&TYPE_EFFECT&&type&TYPE_MONSTER)group["effect"].push_back(id);
   else if(type&TYPE_SPELL)group["spell"].push_back(id);
   else if(type&TYPE_TRAP)group["trap"].push_back(id);
 }
 if(group["effect"].size()!=13295||group["spell"].size()!=5568||group["trap"].size()!=3891)return 2;
 unsigned all=0,bad=0;
 for(auto& [kind,ids]:group){
   if(kind!=category)continue;
   if(begin>=ids.size()||count>ids.size()-begin)return 2;
   unsigned ok=0,failed=0;
   for(size_t i=begin;i<begin+count;i++){
     auto code=ids[i]; State s{&f,0};
     OCG_DuelOptions o{};o.seed[0]=1;o.seed[1]=2;o.seed[2]=3;o.seed[3]=4;
     o.flags=DUEL_MODE_MR5|DUEL_PSEUDO_SHUFFLE;o.team1={8000,5,1};o.team2={8000,5,1};
     o.cardReader=reader;o.payload1=&s;o.scriptReader=script;o.payload2=&s;
     o.logHandler=logHandler;o.payload3=&s;o.cardReaderDone=done;o.payload4=&s;
     o.enableUnsafeLibraries=0;
     DuelGuard g;
     if(OCG_CreateDuel(&g.d,&o)!=OCG_DUEL_CREATION_SUCCESS||!g.d)return 2;
     if(!script(&s,g.d,"constant.lua")||!script(&s,g.d,"utility.lua"))return 2;
     auto& d=f.cards.at(code).data;
     s.rule=d.alias&&uint64_t(d.alias)<uint64_t(code)+10&&uint64_t(code)<uint64_t(d.alias)+10?d.alias:code;
     uint8_t location=(d.type&(TYPE_FUSION|TYPE_SYNCHRO|TYPE_XYZ|TYPE_LINK))?LOCATION_EXTRA:LOCATION_DECK;
     OCG_NewCardInfo c{0,0,code,0,location,0,POS_FACEDOWN_DEFENSE};
     OCG_DuelNewCard(g.d,&c);
     bool expected=std::all_of(s.missingNames.begin(),s.missingNames.end(),[](auto& n){return n=="c0.lua";});
     bool pass=s.ruleLoads>=1&&!s.errors&&!s.failedLoads&&!s.missingData&&expected;
     if(pass)ok++;else {failed++;std::cerr<<"private sample failure "<<kind<<" "<<code<<" loads="<<s.ruleLoads<<" errors="<<s.errors<<" missing="<<s.missingScripts<<" data="<<s.missingData<<"\n";}
   }
   std::cout<<kind<<" begin="<<begin<<" count="<<count<<" denominator="<<ids.size()<<" initial_registration_pass="<<ok<<" fail="<<failed<<"\n";
   all+=ok;bad+=failed;
 }
 std::cout<<"TOTAL initial_registration_pass="<<all<<" fail="<<bad<<" (no duel play)\n";
 return (bad||all+bad!=count)?1:0;
}
