// SPDX-License-Identifier: AGPL-3.0-or-later
// Exercises the real 2-side OCGCore C and Lua APIs; uses synthetic fixture cards,
// not any commercial card art, texts or card scripts.
#include "ocgapi.h"
#include "ocgapi_constants.h"
#include <cstdlib>
#include <cstdio>
#include <cstring>
#include <string>
#include <vector>
#include <iostream>
static void require(bool cond,const char* msg) {
    if(!cond) { std::cerr<<"FAIL "<<msg<<"\n"; std::exit(1); }
}
static void card_data(void*,uint32_t code,OCG_CardData* d) {
    *d={}; d->code=code; d->type=TYPE_MONSTER|TYPE_NORMAL; d->attack=1000; d->defense=1000;
    d->attribute=ATTRIBUTE_EARTH; d->race=RACE_WARRIOR; d->level=4;
}
static int script_reader(void*,OCG_Duel duel,const char* filename) {
    const char* program="self_table.initial_effect=function(c) end";
    if(filename[0]=='c') return OCG_LoadScript(duel,program,static_cast<uint32_t>(std::strlen(program)),filename);
    return 0;
}
static void logger(void*,const char* text,int type) {
    if(type==OCG_LOG_TYPE_ERROR) std::cerr<<"OCGCore Lua: "<<text<<"\n";
}
static void lua_check(OCG_Duel duel,const char* script) {
    require(OCG_LoadScript(duel,script,static_cast<uint32_t>(std::strlen(script)),"dmgx-test.lua")==1,"Lua fixture assertion");
}
static void trace(const void* v,uint32_t n) {
    const auto* data=static_cast<const uint8_t*>(v);
    for(uint32_t i=0;i<n;++i) std::printf("%02x",data[i]);
    std::printf("\n");
}
static void run(uint64_t flags,bool tag) {
    OCG_DuelOptions options{}; options.seed[0]=123; options.seed[1]=456; options.seed[2]=789; options.seed[3]=101;
    options.flags=flags; options.team1={8000,5,1}; options.team2={8000,5,1};
    options.cardReader=card_data; options.scriptReader=script_reader; options.logHandler=logger;
    OCG_Duel duel=nullptr;
    require(OCG_CreateDuel(&duel,&options)==OCG_DUEL_CREATION_SUCCESS && duel,"create real duel");
    lua_check(duel,"assert(Duel.GetLP(0)==8000 and Duel.GetLP(1)==8000 and Duel.GetTurnPlayer()==0)");
#ifdef DMGX_PATCHED_TEST
    lua_check(duel,"assert(Duel.DMGXGetSeatCount()==2); local a=Duel.DMGXGetOpponents(0); assert(#a==1 and a[1]==1); local b=Duel.DMGXGetOpponents(1); assert(#b==1 and b[1]==0); assert(Duel.DMGXGetOpponents(2)==nil and Duel.DMGXGetOpponents(3)==nil and Duel.DMGXGetOpponents(-1)==nil and Duel.DMGXGetOpponents(256)==nil)");
    OCG_NewCardInfo invalid{2,0,100000001,2,LOCATION_DECK,0,POS_FACEDOWN_DEFENSE};
    OCG_DuelNewCard(duel,&invalid);
    invalid.team=0; invalid.con=3;
    OCG_DuelNewCard(duel,&invalid);
    invalid.team=3; invalid.con=0;
    OCG_DuelNewCard(duel,&invalid);
    require(OCG_DuelQueryCount(duel,0,LOCATION_DECK)==0 && OCG_DuelQueryCount(duel,2,LOCATION_DECK)==0,"sentinels cannot create a card or become seats");
    OCG_QueryInfo invalid_query{0,2,LOCATION_MZONE,0,0}; uint32_t l=123;
    require(OCG_DuelQuery(duel,&l,&invalid_query)==nullptr && l==0,"invalid query seat");
#endif
    for(uint8_t team=0;team<2;++team) for(uint8_t duelist=0;duelist<(tag?2:1);++duelist) {
        for(uint32_t i=0;i<40;++i) {
            OCG_NewCardInfo card{team,duelist,100000001u+team*100u+duelist*50u+i,team,LOCATION_DECK,0,POS_FACEDOWN_DEFENSE};
            OCG_DuelNewCard(duel,&card);
        }
    }
    require(OCG_DuelQueryCount(duel,0,LOCATION_DECK)==40 && OCG_DuelQueryCount(duel,1,LOCATION_DECK)==40,"40 cards each");
    lua_check(duel,"assert(Duel.GetFieldGroupCount(0,1,1)==80 and Duel.GetFieldGroup(0,1,0):GetCount()==40); local g=Duel.GetMatchingGroup(function(c,limit) return c:GetCode()<limit end,0,1,1,nil,100000101); assert(g:GetCount()==40)");
#ifdef DMGX_PATCHED_TEST
    lua_check(duel,"assert(Duel.DMGXGetOpponents(4294967296)==nil); assert(Duel.DMGXGetFieldGroupCount(1,1)==40 and Duel.DMGXGetFieldGroupCount(2,1)==40 and Duel.DMGXGetFieldGroupCount(3,1)==80 and Duel.DMGXGetFieldGroupCount(0,1)==0); assert(Duel.DMGXGetFieldGroupCount(4,1)==nil and Duel.DMGXGetFieldGroupCount(-1,1)==nil and Duel.DMGXGetFieldGroupCount(4294967296,1)==nil); local a=Duel.DMGXGetFieldGroup(3,1); assert(a:GetCount()==80); local b=Duel.DMGXGetMatchingGroup(function(c,limit) return c:GetCode()<limit end,3,1,nil,100000101); assert(b:GetCount()==40); local c=Duel.DMGXGetMatchingGroup(function(c) return true end,3,1,a:GetFirst()); assert(c:GetCount()==79)");
#endif
    uint32_t qlen=0; auto* initial=OCG_DuelQueryField(duel,&qlen); trace(initial,qlen);
    OCG_StartDuel(duel);
    std::vector<uint8_t> turns;
    unsigned idle=0;
    for(unsigned step=0;step<500 && idle<4;++step) {
        int status=OCG_DuelProcess(duel); uint32_t len=0;
        const auto* msg=static_cast<const uint8_t*>(OCG_DuelGetMessage(duel,&len));
        trace(msg,len);
        uint8_t waiting=0; uint32_t select_min=0, select_count=0; 
        for(uint32_t off=0;off<len;) {
            require(len-off>=4,"message framing"); uint32_t sz=0; std::memcpy(&sz,msg+off,4); off+=4;
            require(sz>0 && sz<=len-off,"message size");
            uint8_t id=msg[off];
            if(id==MSG_NEW_TURN) { require(sz>=2,"turn size"); turns.push_back(msg[off+1]); }
            if(id==MSG_SELECT_IDLECMD || id==MSG_SELECT_CHAIN) waiting=id;
            if(id==MSG_SELECT_CARD) {
                require(sz>=15,"select card framing"); waiting=id;
                std::memcpy(&select_min,msg+off+3,4); std::memcpy(&select_count,msg+off+11,4);
            }
            require(id!=MSG_RETRY,"unexpected retry");
            off+=sz;
        }
        require(status!=OCG_DUEL_STATUS_END,"unexpected duel end");
        if(status==OCG_DUEL_STATUS_AWAITING) {
            int32_t response;
            if(waiting==MSG_SELECT_IDLECMD) { ++idle; if(idle==4) break; response=7; } 
            else if(waiting==MSG_SELECT_CHAIN) response=-1;
            else if(waiting==MSG_SELECT_CARD) {
                require(select_min<=select_count && select_count<=40,"fixture selection range");
                std::vector<uint32_t> sel{0,select_min};
                for(uint32_t i=0;i<select_min;++i) sel.push_back(i);
                OCG_DuelSetResponse(duel,sel.data(),static_cast<uint32_t>(sel.size()*sizeof(uint32_t)));
                continue;
            }
            else { std::cerr<<"Unknown prompt "<<int(waiting)<<"\n"; require(false,"unexpected response prompt"); response=0; }
            OCG_DuelSetResponse(duel,&response,sizeof(response));
        }
    }
    require(idle==4 && turns==std::vector<uint8_t>({0,1,0,1}),"real turn progression 0/1/0/1");
    require(OCG_DuelQueryCount(duel,0,LOCATION_HAND)>=5 && OCG_DuelQueryCount(duel,1,LOCATION_HAND)>=5,"actual draws");
    lua_check(duel,"assert(Duel.GetLP(0)==8000 and Duel.GetLP(1)==8000 and Duel.GetTurnPlayer()==1 and Duel.GetTurnCount()==4)");
    auto* final=OCG_DuelQueryField(duel,&qlen); trace(final,qlen);
    OCG_DestroyDuel(duel);
    std::cerr<<"PASS real core mode flags="<<flags<<" tag="<<tag<<" (4 turns)\n";
}
int main() { run(DUEL_MODE_MR5,false); run(DUEL_MODE_GOAT,false); run(DUEL_MODE_MR5,true); }
