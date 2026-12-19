// SPDX-License-Identifier: AGPL-3.0-or-later
// Independent native FFA smoke test; uses synthetic fixture cards,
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

static void run(unsigned n) {
    OCG_DuelOptions options{}; options.seed[0]=123; options.seed[1]=456; options.seed[2]=789; options.seed[3]=101;
    options.flags=DUEL_MODE_MR5; options.team1={8000,5,1}; options.team2={8000,5,1};
    options.cardReader=card_data; options.scriptReader=script_reader; options.logHandler=logger;
    OCG_Duel duel=nullptr;
    require(OCG_CreateDuel(&duel,&options)==OCG_DUEL_CREATION_SUCCESS && duel,"create real FFA duel");
    lua_check(duel,n==3?"Debug.SetupDuelists(3,0,1,2)":"Debug.SetupDuelists(4,0,1,2,3)");
    for(unsigned seat=0;seat<n;++seat) {
        auto script="assert(Duel.MPIsAlive("+std::to_string(seat)+") and Duel.MPGetLP("+std::to_string(seat)+")==8000)";
        lua_check(duel,script.c_str());
        for(uint32_t i=0;i<40;++i) {
            OCG_NewCardInfo c{static_cast<uint8_t>(seat),0,100000001u+seat*100u+i,static_cast<uint8_t>(seat),LOCATION_DECK,0,POS_FACEDOWN_DEFENSE};
            OCG_DuelNewCard(duel,&c);
        }
        require(OCG_DuelQueryCount(duel,seat,LOCATION_DECK)==40,"40 cards per independent seat");
    }
    require(OCG_DuelQueryCount(duel,n,LOCATION_DECK)==0,"reject invalid seat");
    OCG_StartDuel(duel);
    unsigned idle=0; bool removed=false;
    std::vector<unsigned> turns;
    for(unsigned step=0;step<1500 && idle<n+3;++step) {
        int status=OCG_DuelProcess(duel); uint32_t len=0;
        const auto* msg=static_cast<const uint8_t*>(OCG_DuelGetMessage(duel,&len));
        uint8_t waiting=0; uint32_t select_min=0,select_count=0;
        for(uint32_t off=0;off<len;) {
            require(len-off>=4,"message framing"); uint32_t sz=0; std::memcpy(&sz,msg+off,4); off+=4;
            require(sz>0 && sz<=len-off,"message size");
            uint8_t id=msg[off];
            if(id==MSG_NEW_TURN) { require(sz>=2,"turn size"); turns.push_back(msg[off+1]); }
            if(id==MSG_SELECT_IDLECMD || id==MSG_SELECT_CHAIN) waiting=id;
            if(id==MSG_SELECT_CARD) { require(sz>=15,"select framing"); waiting=id;
                std::memcpy(&select_min,msg+off+3,4); std::memcpy(&select_count,msg+off+11,4); }
            require(id!=MSG_RETRY,"unexpected retry");
            off+=sz;
        }
        require(status!=OCG_DUEL_STATUS_END,"unexpected end");
        if(status!=OCG_DUEL_STATUS_AWAITING) continue;
        int32_t answer=0;
        if(waiting==MSG_SELECT_IDLECMD) {
            unsigned expected=idle<n+1?idle%n:idle==n+1?1:(n==3?0:2);
            // After idle n+1 (seat 1 in second cycle), remove the next seat (n-1).
            // For n=3 skip seat 2; for n=4 seat 2 still plays.
            auto check="assert(Duel.MPTurnSeat()=="+std::to_string(expected)+")";
            lua_check(duel,check.c_str());
            std::cout<<"FFA "<<n<<" idle "<<idle<<" expected seat "<<expected<<std::endl;
            require(OCG_DuelQueryCount(duel,expected,LOCATION_HAND)>=5,"seat's initial hand");
            if(idle==n+1) {
                auto lose="Debug.SurrenderDuelist("+std::to_string(n-1)+"); assert(not Duel.MPIsAlive("+std::to_string(n-1)+")); assert(Duel.MPGetLP("+std::to_string(n-1)+")==nil)";
                lua_check(duel,lose.c_str()); removed=true;
                for(unsigned p=0;p<n-1;++p) {
                    auto alive="assert(Duel.MPIsAlive("+std::to_string(p)+") and Duel.MPGetLP("+std::to_string(p)+")==8000)";
                    lua_check(duel,alive.c_str());
                }
            }
            ++idle; if(idle==n+3) break; answer=7;
        } else if(waiting==MSG_SELECT_CHAIN) answer=-1;
        else if(waiting==MSG_SELECT_CARD) {
            require(select_min<=select_count && select_count<=40,"fixture selection range");
            std::vector<uint32_t> sel{0,select_min};
            for(uint32_t i=0;i<select_min;++i) sel.push_back(i);
            OCG_DuelSetResponse(duel,sel.data(),static_cast<uint32_t>(sel.size()*sizeof(uint32_t))); continue;
        } else { std::cerr<<"Unknown prompt "<<int(waiting)<<"\n"; require(false,"unexpected response prompt"); }
        OCG_DuelSetResponse(duel,&answer,sizeof(answer));
    }
    require(removed && idle==n+3,"completed turn and surrender fixture");
    for(unsigned seat=0;seat<n-1;++seat) require(OCG_DuelQueryCount(duel,seat,LOCATION_HAND)>=5,"other seats continue");
    OCG_DestroyDuel(duel);
    std::cout<<"PASS real "<<n<<"-seat FFA initial decks, LP, hands, turn rotation and one eliminated seat"<<std::endl;
}

static void battle(unsigned n) {
    OCG_DuelOptions opt{}; opt.seed[0]=11; opt.seed[1]=22; opt.seed[2]=33; opt.seed[3]=44;
    opt.flags=DUEL_MODE_MR5; opt.team1={8000,5,1}; opt.team2={8000,5,1};
    opt.cardReader=card_data; opt.scriptReader=script_reader; opt.logHandler=logger;
    OCG_Duel d=nullptr; require(OCG_CreateDuel(&d,&opt)==OCG_DUEL_CREATION_SUCCESS,"battle duel create");
    lua_check(d,n==3?"Debug.SetupDuelists(3,0,1,2)":"Debug.SetupDuelists(4,0,1,2,3)");
    for(uint8_t p=0;p<n;++p) for(unsigned i=0;i<40;++i) {
        OCG_NewCardInfo c{p,0,100000001u+p*100u+i,p,LOCATION_DECK,0,POS_FACEDOWN_DEFENSE}; OCG_DuelNewCard(d,&c);
    }
    OCG_NewCardInfo attacker{0,0,100001001,0,LOCATION_MZONE,2,POS_FACEUP_ATTACK};
    OCG_DuelNewCard(d,&attacker);
    require(OCG_DuelQueryCount(d,0,LOCATION_MZONE)==1,"attacker established");
    OCG_StartDuel(d);
    bool attack_started=false, attacked=false, damaged=false, checked=false;
    unsigned idle=0;
    for(unsigned step=0;step<1500 && !checked;++step) {
        int status=OCG_DuelProcess(d); uint32_t len=0;
        const auto* msg=static_cast<const uint8_t*>(OCG_DuelGetMessage(d,&len));
        uint8_t waiting=0; int32_t choice=-1;
        for(uint32_t off=0;off<len;) {
            require(len-off>=4,"battle framing"); uint32_t sz=0; std::memcpy(&sz,msg+off,4); off+=4;
            require(sz>0 && sz<=len-off,"battle message size"); uint8_t id=msg[off];
            require(id!=MSG_RETRY,"battle retry");
            if(id==MSG_SELECT_IDLECMD || id==MSG_SELECT_CHAIN || id==MSG_SELECT_BATTLECMD || id==MSG_SELECT_YESNO) waiting=id;
            if(id==MSG_SELECT_OPTION) {
                waiting=id; require(sz>=3,"option count framing"); unsigned count=msg[off+2];
                require(sz>=3+8*count,"option value framing");
                for(unsigned j=0;j<count;++j) { uint64_t v=0; std::memcpy(&v,msg+off+3+j*8,8); if(v==(0xFFFF0000u|(n-1))) choice=j; }
                require(choice>=0,"all living enemy seats offered for direct attack");
            }
            if(id==201) { require(sz>=2 && msg[off+1]==n-1,"attack targets chosen real seat"); attacked=true; }
            if(id==MSG_DAMAGE) { require(sz>=6 && msg[off+1]==n-1,"damage targets chosen real seat"); damaged=true; }
            off+=sz;
        }
        require(status!=OCG_DUEL_STATUS_END,"unexpected battle end");
        if(status!=OCG_DUEL_STATUS_AWAITING) continue;
        if(attacked && damaged) {
            for(unsigned p=0;p<n;++p) {
                std::string q="assert(Duel.MPGetLP("+std::to_string(p)+")=="+(p==n-1?"7000":"8000")+")";
                lua_check(d,q.c_str());
            }
            checked=true; break;
        }
        int32_t answer=0;
        if(waiting==MSG_SELECT_IDLECMD) {
            unsigned expected=idle%n; auto q="assert(Duel.MPTurnSeat()=="+std::to_string(expected)+")"; lua_check(d,q.c_str());
            answer=idle==n?6:7; ++idle;
        } else if(waiting==MSG_SELECT_BATTLECMD && !attack_started) { answer=1; attack_started=true; }
        else if(waiting==MSG_SELECT_CHAIN) answer=-1;
        else if(waiting==MSG_SELECT_OPTION) answer=choice;
        else if(waiting==MSG_SELECT_YESNO) answer=1;
        else { std::cerr<<"Battle prompt "<<int(waiting)<<"\n"; require(false,"unhandled battle prompt"); }
        OCG_DuelSetResponse(d,&answer,sizeof(answer));
    }
    require(checked && attacked && damaged,"real battle damage verified");
    OCG_DestroyDuel(d); std::cout<<"PASS real "<<n<<"-seat direct attack hits selected opponent only: 8000 -> 7000"<<std::endl;
}
int main() { run(3); run(4); battle(3); battle(4); }

