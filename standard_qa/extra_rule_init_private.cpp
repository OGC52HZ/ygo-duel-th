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
  if(argc!=3&&argc!=4)return 2;
  const bool advance=argc==4&&std::string(argv[3])=="--advance-one";
  const bool toMain=argc==4&&std::string(argv[3])=="--advance-main";
  const bool toTurn2=argc==4&&std::string(argv[3])=="--advance-turn2";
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
  std::vector<uint8_t> firstPrompt;
  for(int i=0;i<2000;i++){
    status=OCG_DuelProcess(g.d);uint32_t n=0;
    auto b=(const uint8_t*)OCG_DuelGetMessage(g.d,&n);
    while(n){
      if(n<4||!b){malformed=true;break;}
      uint32_t len;memcpy(&len,b,4);b+=4;n-=4;
      if(!len||len>n){malformed=true;break;}
      last=*b;firstPrompt.assign(b,b+len);frames++;if(last==MSG_NEW_TURN)turns++;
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
  if(advance && pass && s.rule){
    // Only one valid ordinary game selection, never malformed/rejected input.
    // Format and constants from pinned original Core playerop.cpp.
    std::vector<uint32_t> response;
    auto read32=[&](size_t offset){uint32_t value=0;memcpy(&value,firstPrompt.data()+offset,sizeof(value));return value;};
    bool supported=firstPrompt.size()>=2&&firstPrompt[1]<2;
    if(supported&&last==MSG_SELECT_YESNO){supported=firstPrompt.size()==10;if(supported)response={1};}
    else if(supported&&last==MSG_SELECT_CARD){
      supported=firstPrompt.size()>=15;
      if(supported){auto min=read32(3),max=read32(7),count=read32(11);supported=min<=max&&max<=count&&count<=4096; if(supported){response={0,min};for(uint32_t i=0;i<min;i++)response.push_back(i);}}
    }else if(supported&&last==MSG_SELECT_CHAIN){
      supported=firstPrompt.size()>=16&&firstPrompt[3]<=1;
      if(supported){auto count=read32(12);bool forced=firstPrompt[3];supported=count<=4096&&(!forced||count>0);if(supported)response={count?0u:0xffffffffu};}
    }else supported=false;
    if(!supported||response.empty()){std::cout<<"ADVANCE_UNVERIFIED unsupported legal prompt type="<<last<<"\n";return 1;}
    int first=last;unsigned before=s.missingScripts;
    OCG_DuelSetResponse(g.d,response.data(),uint32_t(response.size()*sizeof(uint32_t)));
    int nextStatus=-1,nextLast=-1,nextFrames=0;bool nextRetry=false,nextMalformed=false;
    for(int i=0;i<2000;i++){
      nextStatus=OCG_DuelProcess(g.d);uint32_t n=0;auto b=(const uint8_t*)OCG_DuelGetMessage(g.d,&n);
      while(n){if(n<4||!b){nextMalformed=true;break;}uint32_t len;memcpy(&len,b,4);b+=4;n-=4;if(!len||len>n){nextMalformed=true;break;}nextLast=*b;nextFrames++;if(nextLast==MSG_RETRY)nextRetry=true;b+=len;n-=len;}
      if(nextMalformed||nextRetry||s.errors||nextStatus==OCG_DUEL_STATUS_AWAITING||nextStatus==OCG_DUEL_STATUS_END)break;
    }
    bool advanced=(nextStatus==OCG_DUEL_STATUS_AWAITING||nextStatus==OCG_DUEL_STATUS_END)&&nextFrames>0&&!nextMalformed&&!nextRetry&&!s.errors&&!s.missingData&&s.missingScripts==before&&s.missingNames==expectedOptional;
    std::cout<<(advanced?"ADVANCE_PASS":"ADVANCE_UNVERIFIED")<<" rule="<<s.rule<<" first_prompt="<<first<<" next_status="<<nextStatus<<" next_message="<<nextLast<<" next_frames="<<nextFrames<<" logs_error="<<s.errors<<" retry="<<nextRetry<<" malformed="<<nextMalformed<<" missing_scripts="<<s.missingScripts<<"\n";
    if(!advanced)pass=false;
  }
  if((toMain||toTurn2)&&pass&&s.rule){
    int msg=last, t=turns, phase=-1, finalStatus=status, selections=0;
    auto prompt=firstPrompt; bool supported=true, bad=false, reached=false,summonAttempt=false,endChosen=false,summonObserved=false;
    auto optionalOkay=[&](){
      if(s.failedLoads)return false;
      for(auto& n:s.missingNames){
        if(n=="c0.lua")continue;
        if(n.size()<6||n.front()!='c'||n.substr(n.size()-4)!=".lua")return false;
        auto digits=n.substr(1,n.size()-5);if(digits.empty()||digits.size()>10||digits.find_first_not_of("0123456789")!=std::string::npos)return false;
        uint64_t id=std::stoull(digits);if(id>UINT32_MAX)return false;
        auto i=f.cards.find((uint32_t)id);if(i==f.cards.end()||i->second.data.type!=(TYPE_MONSTER|TYPE_NORMAL))return false;
      }return true;
    };
    const int boundedLimit=s.rule==511005093?180:(toTurn2?64:32);
    for(int step=0;step<boundedLimit&&!bad;step++){
      // No arbitrary action after first main command prompt.
      if(msg==MSG_SELECT_IDLECMD&&t>=(toTurn2?2:1)){reached=true;break;}
      if(finalStatus!=OCG_DUEL_STATUS_AWAITING||prompt.size()<2||prompt[1]>1){supported=false;break;}
      auto rd32=[&](size_t off){uint32_t v=0;memcpy(&v,prompt.data()+off,4);return v;};
      std::vector<uint32_t> response;std::vector<uint8_t> raw;
      if(toTurn2&&msg==MSG_SELECT_IDLECMD&&t==1){
        // Parse only normal summon count / end availability from actual original idle prompt.
        size_t off=2;uint32_t summonCount=0;bool ok=true;
        for(int j=0;j<6&&ok;j++){if(off+4>prompt.size()){ok=false;break;}auto count=rd32(off);off+=4;if(j==0)summonCount=count;size_t each=6+(j==2?1:4)+(j==5?9:0);if(count>512||count>(prompt.size()-off)/each){ok=false;break;}off+=size_t(count)*each;}
        if(ok&&off+3==prompt.size()){bool endAvailable=prompt[off+1]!=0;if(!summonAttempt&&summonCount>0){response={0};summonAttempt=true;}else if(endAvailable){response={7};endChosen=true;}}
      }else if(toTurn2&&msg==MSG_SELECT_PLACE&&prompt.size()==7&&prompt[2]==1){
        auto mask=rd32(3);for(unsigned j=0;j<5;j++)if(!(mask&(1u<<j))){raw={prompt[1],LOCATION_MZONE,(uint8_t)j};break;}
      }else if(msg==MSG_SELECT_YESNO&&prompt.size()==10)response={1};
      else if(msg==MSG_SELECT_EFFECTYN&&prompt.size()>=10)response={1};
      else if(msg==MSG_SELECT_OPTION&&prompt.size()>=3&&prompt[2]>0)response={0};
      else if(msg==MSG_SELECT_CARD&&prompt.size()>=15){auto min=rd32(3),max=rd32(7),count=rd32(11);if(min<=max&&max<=count&&count<=4096){response={0,min};for(uint32_t i=0;i<min;i++)response.push_back(i);}}
      else if(msg==MSG_SELECT_UNSELECT_CARD&&prompt.size()>=16){auto finish=prompt[2],cancel=prompt[3];auto count=rd32(12);if(finish==1)response={0xffffffffu};else if(count>0&&count<=4096)response={1,0};else if(cancel==1)response={0xffffffffu};}
      else if(msg==MSG_SELECT_CHAIN&&prompt.size()>=16&&prompt[3]<=1){auto count=rd32(12);if(prompt[3]&&count>0)response={0};else if(!prompt[3])response={0xffffffffu};}
      else if(msg==MSG_SELECT_POSITION&&prompt.size()==7){uint8_t mask=prompt.back();for(unsigned j=0;j<4;j++)if(mask&(1u<<j)){response={1u<<j};break;}}
      else if(msg==MSG_ROCK_PAPER_SCISSORS&&prompt.size()==2){response={uint32_t(prompt[1]==0?1:2)};}
      else if(msg==MSG_ANNOUNCE_NUMBER&&prompt.size()>=3&&prompt[2]>0&&prompt.size()==3+8*size_t(prompt[2])){response={0};}
      else if(msg==MSG_ANNOUNCE_CARD&&s.rule==151999999&&prompt.size()==51&&prompt[2]==6){
        // Exact observed Action Field predicate from the authorized script:
        // TYPE_ACTION AND TYPE_FIELD, with aliases allowed. Match the actual
        // engine prompt opcodes before choosing an existing valid card.
        const std::array<uint64_t,6> expected{0x10000000ull,OPCODE_ISTYPE,TYPE_FIELD,OPCODE_ISTYPE,OPCODE_AND,OPCODE_ALLOW_ALIASES};
        bool same=true;for(size_t j=0;j<expected.size();j++){uint64_t op=0;memcpy(&op,prompt.data()+3+8*j,8);same&=op==expected[j];}
        if(same)for(const auto& [id,card]:f.cards){if(!card.data.alias&&(card.data.type&0x10000000u)&&(card.data.type&TYPE_FIELD)){response={id};break;}}
      }
      if(response.empty()&&raw.empty()){supported=false;break;}
      if(!raw.empty())OCG_DuelSetResponse(g.d,raw.data(),uint32_t(raw.size()));else OCG_DuelSetResponse(g.d,response.data(),uint32_t(response.size()*sizeof(uint32_t)));selections++;
      for(int k=0;k<2000;k++){
        finalStatus=OCG_DuelProcess(g.d);uint32_t n=0;auto b=(const uint8_t*)OCG_DuelGetMessage(g.d,&n);
        while(n){if(n<4||!b){bad=true;break;}uint32_t len;memcpy(&len,b,4);b+=4;n-=4;if(!len||len>n){bad=true;break;}
          msg=*b;prompt.assign(b,b+len);if(msg==MSG_NEW_TURN)t++;if(msg==MSG_NEW_PHASE&&len>=3){uint16_t v;memcpy(&v,b+1,2);phase=v;}if(msg==MSG_RETRY)bad=true;if(msg==MSG_SUMMONED&&summonAttempt)summonObserved=true;b+=len;n-=len;
        }
        if(bad||s.errors||s.missingData||!optionalOkay()||finalStatus==OCG_DUEL_STATUS_AWAITING||finalStatus==OCG_DUEL_STATUS_END)break;
      }
      if(s.errors||s.missingData||!optionalOkay())bad=true;
    }
    bool ready=reached&&t==(toTurn2?2:1)&&(!toTurn2||endChosen)&&phase==PHASE_MAIN1&&!bad&&supported&&optionalOkay()&&s.expectedScriptOnly==(s.rule==777777777?1u:0u);
    std::cout<<(toTurn2?(ready?"TURN2_GATE_PASS":"TURN2_GATE_UNVERIFIED"):(ready?"MAIN_GATE_PASS":"MAIN_GATE_UNVERIFIED"))<<" rule="<<s.rule<<" choices="<<selections<<" turn="<<t<<" phase="<<phase<<" last_message="<<msg<<" status="<<finalStatus<<" logs_error="<<s.errors<<" failed_loads="<<s.failedLoads<<" unexpected_data="<<s.missingData<<" optional_only="<<optionalOkay()<<" supported="<<supported<<" bad="<<bad<<" summon_attempt="<<summonAttempt<<" summon_observed="<<summonObserved<<" end_chosen="<<endChosen<<"\n";
    if(!ready)pass=false;
  }
  for(auto& n:s.missingNames)std::cerr<<"missing script "<<n<<"\n";
  return pass?0:1;
}

