// Original synthetic bounded Single Mode source-control test.
#include "ocgapi.h"
#include "ocgapi_constants.h"
#include <fstream>
#include <string>
#include <iostream>
#include <cstring>
#include <cstdint>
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
 OCG_DestroyDuel(d);return ok?0:1;
}
