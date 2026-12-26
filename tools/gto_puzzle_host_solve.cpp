// SPDX-License-Identifier: AGPL-3.0-or-later
// Original synthetic bounded Single Mode source-control test.
#include "ocgapi.h"
#include "ocgapi_constants.h"
#include <fstream>
#include <string>
#include <iostream>
#include <cstring>
#include <cstdint>
#include <vector>
struct State{unsigned errors=0,miss=0;};
void card(void* p,uint32_t c,OCG_CardData* d){
 auto& s=*static_cast<State*>(p);if(c<900000000||c>=900000180){s.miss++;return;}
 *d={};d->code=c;d->type=TYPE_MONSTER|TYPE_NORMAL;d->attack=1200+100*((c-900000000)%9);d->defense=1000;d->level=4;d->race=1;d->attribute=1;
}
int script(void*,OCG_Duel d,const char* n){const char b[]="-- synthetic fixture\n"; if(std::strcmp(n,"constant.lua")&&std::strcmp(n,"utility.lua"))return 0; return OCG_LoadScript(d,b,sizeof(b)-1,n);}
void logger(void* p,const char* s,int type){if(type==OCG_LOG_TYPE_ERROR){static_cast<State*>(p)->errors++;std::cerr<<s<<"\n";}}
int main(int argc,char** argv){if(argc!=2)return 2;std::ifstream in(argv[1],std::ios::binary);std::string b((std::istreambuf_iterator<char>(in)),{});if(b.empty())return 1;
 State s;OCG_Duel d{};OCG_DuelOptions opts{};opts.seed[0]=1;opts.seed[1]=2;opts.seed[2]=3;opts.seed[3]=4;opts.team1={8000,5,1};opts.team2=opts.team1;opts.cardReader=card;opts.payload1=&s;opts.scriptReader=script;opts.logHandler=logger;opts.payload3=&s;opts.enableUnsafeLibraries=0;
 if(OCG_CreateDuel(&d,&opts)!=OCG_DUEL_CREATION_SUCCESS)return 1;
 bool loaded=OCG_LoadScript(d,b.data(),uint32_t(b.size()),"QA_Original_Puzzle.lua")!=0;
 auto c0=OCG_DuelQueryCount(d,0,LOCATION_MZONE),c1=OCG_DuelQueryCount(d,1,LOCATION_MZONE),d0=OCG_DuelQueryCount(d,0,LOCATION_DECK),d1=OCG_DuelQueryCount(d,1,LOCATION_DECK);
 std::cout<<"loaded "<<loaded<<"; field "<<c0<<","<<c1<<"; decks "<<d0<<","<<d1<<"; errors "<<s.errors<<"; unknown cards "<<s.miss<<"\n";
 bool ok=loaded&&c0==1&&c1==1&&d0==5&&d1==5&&!s.errors&&!s.miss;
 
 if(!ok){OCG_DestroyDuel(d);return 1;}
 OCG_StartDuel(d);unsigned phase=0,turn=0,damage=0,choices=0,attacks=0;int winner=-1;bool bad=false;int msg=-1,status=-1;std::vector<uint8_t> prompt;
 auto process=[&](){
  for(unsigned k=0;k<300;k++){
   status=OCG_DuelProcess(d);uint32_t n=0;auto b=(const uint8_t*)OCG_DuelGetMessage(d,&n);
   while(n){if(n<4||!b){bad=true;break;}uint32_t len;memcpy(&len,b,4);b+=4;n-=4;if(!len||len>n){bad=true;break;}
    msg=b[0];prompt.assign(b,b+len);
    if(msg==MSG_NEW_TURN)turn++;
    if(msg==MSG_NEW_PHASE&&len>=3){uint16_t v;memcpy(&v,b+1,2);phase=v;}
    if(msg==MSG_RETRY)bad=true;
    if(msg==MSG_DAMAGE&&len==6){uint32_t v;memcpy(&v,b+2,4);if(b[1]==1)damage+=v;else bad=true;}
    if(msg==MSG_WIN&&len>=3)winner=b[1];
    b+=len;n-=len;
   }
   if(bad||s.errors||s.miss||status==OCG_DUEL_STATUS_AWAITING||status==OCG_DUEL_STATUS_END||winner>=0)return;
  }
  bad=true;
 };
 process();
 for(;choices<40&&winner<0&&!bad&&status==OCG_DUEL_STATUS_AWAITING;choices++){
  std::vector<uint32_t> response;
  auto rd32=[&](size_t off){uint32_t v=0;memcpy(&v,prompt.data()+off,4);return v;};
  if(msg==MSG_SELECT_IDLECMD&&prompt.size()>=6&&prompt[1]==0){
   size_t off=2;bool valid=true;
   for(int j=0;j<6&&valid;j++){if(off+4>prompt.size()){valid=false;break;}auto n=rd32(off);off+=4;size_t each=6+(j==2?1:4)+(j==5?9:0);if(n>180||n>(prompt.size()-off)/each){valid=false;break;}off+=n*each;}
   if(valid&&off+3==prompt.size()&&prompt[off])response={6};
  }else if(msg==MSG_SELECT_BATTLECMD&&prompt.size()>=10&&prompt[1]==0){
   auto n=rd32(2);size_t off=6+19ull*n;
   if(n<=180&&off+4<=prompt.size()){auto m=rd32(off);off+=4;if(m<=180&&m<=(prompt.size()-off)/8&&off+8*m+2==prompt.size())for(uint32_t i=0;i<m;i++)if(rd32(off+i*8)==900000008){response={(i<<16)|1u};attacks++;break;}}
  }else if(msg==MSG_SELECT_CARD&&prompt.size()>=15&&prompt[1]==0&&rd32(3)==1&&rd32(7)>=1){
   auto n=rd32(11);if(n<=180&&n<=(prompt.size()-15)/14)for(uint32_t i=0;i<n;i++)if(rd32(15+i*14)==900000090){response={0,1,i};break;}
  }else if(msg==MSG_SELECT_CHAIN&&prompt.size()>=16&&prompt[3]==0){response={0xffffffffu};}
  if(response.empty()){std::cerr<<"Unexpected normal prompt "<<msg<<" phase "<<phase<<" turn "<<turn<<"\n";bad=true;break;}
  OCG_DuelSetResponse(d,response.data(),uint32_t(response.size()*4));process();
 }
 bool pass=winner==0&&turn==1&&damage==800&&attacks==1&&!bad&&!s.errors&&!s.miss;
 std::cout<<(pass?"PASS":"UNVERIFIED")<<" winner="<<winner<<" turn="<<turn<<" damage="<<damage<<" attacks="<<attacks<<" choices="<<choices<<" errors="<<s.errors<<" misses="<<s.miss<<"\n";
 OCG_DestroyDuel(d);return pass?0:1;
 
}
