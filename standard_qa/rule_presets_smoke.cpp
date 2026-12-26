// SPDX-License-Identifier: AGPL-3.0-or-later
// Actual pinned original OCGCore mode regression; synthetic Normal rows only.
#define STANDARD_QA_NO_MAIN
#include "standard_team_smoke.cpp"
struct Mode {const char* name;uint64_t flags;unsigned deckSize,startHand,firstHand,summons;bool standby,main2;};
static void modeCase(const Catalog& cards,const std::array<Deck,4>& decks,const Mode& mode){
    OCG_Duel d{};Source source{&cards};OCG_DuelOptions o{};
    o.seed[0]=1;o.seed[1]=2;o.seed[2]=3;o.seed[3]=4;
    o.flags=mode.flags|DUEL_PSEUDO_SHUFFLE;
    o.team1={8000,mode.startHand,1};o.team2={8000,mode.startHand,1};
    o.cardReader=dataReader;o.payload1=&source;o.cardReaderDone=done;o.payload4=&source;
    o.scriptReader=noCardScripts;o.payload2=&source;o.logHandler=log;o.payload3=&source;
    require(OCG_CreateDuel(&d,&o)==OCG_DUEL_CREATION_SUCCESS&&d,"create mode");
    try{
        for(int team=0;team<2;team++){
            const auto& deck=decks[team*2].main;
            require(deck.size()>=mode.deckSize,"fixture deck short");
            for(auto i=mode.deckSize;i>0;i--){
                OCG_NewCardInfo c{uint8_t(team),0,deck[i-1],uint8_t(team),LOCATION_DECK,0,POS_FACEDOWN_DEFENSE};
                OCG_DuelNewCard(d,&c);
            }
            require(OCG_DuelQueryCount(d,team,LOCATION_DECK)==mode.deckSize,"mode deck count");
        }
        OCG_StartDuel(d);
        int turn=0,player=-1;unsigned summons=0;uint16_t phase=0;
        bool first=false,afterSummons=false,battle=false,m2=false,finished=false;
        unsigned start=0,third=0;
        std::array<unsigned,4> standby{};
        for(int i=0;i<2000&&!finished;i++){
            auto status=OCG_DuelProcess(d);uint32_t n=0;
            auto buf=static_cast<const uint8_t*>(OCG_DuelGetMessage(d,&n));Reader batch{buf,n};std::vector<uint8_t> prompt;
            while(batch.n){
                auto len=batch.get<uint32_t>();require(len&&len<=batch.n,"mode packet frame");
                Reader r{batch.p,len};auto msg=r.get<uint8_t>();
                if(msg==MSG_RETRY)throw std::runtime_error("native rejected mode command");
                if(msg==MSG_WIN)throw std::runtime_error("unexpected mode winner");
                if(msg==MSG_NEW_TURN){player=r.get<uint8_t>();++turn;require(turn<=3&&player==(turn-1)%2,"turn order");}
                if(msg==MSG_NEW_PHASE){phase=r.get<uint16_t>();require(turn>0&&turn<=3,"phase turn");
                    if(phase==PHASE_STANDBY)++standby[turn];
                    if(phase==PHASE_MAIN2){require(turn==2,"unexpected main phase 2");m2=true;}
                }
                switch(msg){
                case MSG_SELECT_IDLECMD:case MSG_SELECT_BATTLECMD:case MSG_SELECT_PLACE:case MSG_SELECT_POSITION:case MSG_SELECT_CHAIN:
                    prompt.assign(batch.p,batch.p+len);break;
                default:break;
                }
                batch.skip(len);
            }
            require(source.missing==0&&source.errors==0,"core data/error callback");
            require(status!=OCG_DUEL_STATUS_END,"core ended before expected gate");
            if(status!=OCG_DUEL_STATUS_AWAITING)continue;
            require(prompt.size()>=2&&prompt[1]<2,"missing/unrecognized native prompt");
            auto t=prompt[1];
            if(prompt[0]==MSG_SELECT_IDLECMD){
                require(t==player,"idle prompt wrong player");auto p=mainPrompt(prompt);
                if(turn==1){
                    require(phase==PHASE_MAIN1,"first turn phase");
                    if(!first){start=OCG_DuelQueryCount(d,0,LOCATION_HAND);require(start==mode.firstHand,"first main hand="+std::to_string(start));first=true;}
                    require(zone(d,0,LOCATION_MZONE).size()==summons,"actual field summon count");
                    if(summons<mode.summons){require(p.summonCount,"expected normal summon option");++summons;intResponse(d,0);continue;}
                    // Rush deliberately makes two summons; ordinary rules reject another normal summon.
                    require((p.summonCount>0)==(mode.summons==2),"normal summon limit mismatch");
                    afterSummons=true;require(p.end,"end unavailable");intResponse(d,7);continue;
                }
                if(turn==2){
                    if(phase==PHASE_MAIN1){require(!battle&&p.battle,"second turn battle unavailable");intResponse(d,6);continue;}
                    require(phase==PHASE_MAIN2&&mode.main2&&battle&&p.end,"main2 idle mismatch");intResponse(d,7);continue;
                }
                require(turn==3&&phase==PHASE_MAIN1,"third turn phase");
                third=OCG_DuelQueryCount(d,0,LOCATION_HAND);
                require(third==(mode.summons==2?5:mode.firstHand),"third-turn hand="+std::to_string(third));
                require(zone(d,0,LOCATION_MZONE).size()==mode.summons,"summoned field persistence");
                finished=true;continue;
            }
            if(prompt[0]==MSG_SELECT_PLACE){
                Reader r{prompt.data()+2,prompt.size()-2};require(r.get<uint8_t>()==1,"multi place");auto f=r.get<uint32_t>();
                bool ok=false;for(unsigned j=0;j<5;j++)if(!(f&(1u<<j))){
                    uint8_t resp[3]{t,LOCATION_MZONE,uint8_t(j)};OCG_DuelSetResponse(d,resp,3);ok=true;break;
                }require(ok,"no legal zone");
            }else if(prompt[0]==MSG_SELECT_POSITION){
                Reader r{prompt.data()+2,prompt.size()-2};r.get<uint32_t>();require(r.get<uint8_t>()&POS_FACEUP_ATTACK,"attack position unavailable");intResponse(d,POS_FACEUP_ATTACK);
            }else if(prompt[0]==MSG_SELECT_CHAIN){
                require(prompt.size()>3&&!prompt[3],"forced chain with Normal-only fixture");intResponse(d,-1);
            }else if(prompt[0]==MSG_SELECT_BATTLECMD){
                require(turn==2&&t==1&&!battle,"battle turn mismatch");battle=true;
                Reader r{prompt.data()+2,prompt.size()-2};auto activate=r.get<uint32_t>();r.skip(activate*19);
                auto attacks=r.get<uint32_t>();r.skip(attacks*8);bool available=r.get<uint8_t>()!=0,end=r.get<uint8_t>()!=0;
                require(!r.n&&available==mode.main2&&end,"battle exit choices mismatch");
                intResponse(d,available?2:3);
            }else throw std::runtime_error("unexpected prompt");
        }
        require(first&&afterSummons&&battle&&finished&&m2==mode.main2,"mode gate unfinished");
        for(int i=1;i<=3;i++)require(standby[i]==unsigned(mode.standby),"standby phase mismatch");
        std::cout<<"PASS "<<mode.name<<" first_hand="<<start<<" normal_summons="<<summons
                 <<" turn3_hand="<<third<<" standby="<<standby[1]<<","<<standby[2]<<","<<standby[3]
                 <<" main2="<<m2<<" actual_field="<<zone(d,0,LOCATION_MZONE).size()<<"\n";
    }catch(...){OCG_DestroyDuel(d);throw;}
    OCG_DestroyDuel(d);
}
int main(int argc,char** argv){
 try{
    require(argc==2,"synthetic fixture directory");std::filesystem::path f=argv[1];
    auto cards=loadCatalog(f/"cards.tsv");std::array<Deck,4> decks;
    for(int i=0;i<4;i++)decks[i]=importDeck(f/("seat"+std::to_string(i)+".ydk"));
    // Hand and deck-size presets from pinned client's menu_handler.cpp 966–1035.
    const std::array<Mode,8> modes{{
        {"MR1",DUEL_MODE_MR1,40,5,6,1,true,true},
        {"MR2",DUEL_MODE_MR2,40,5,6,1,true,true},
        {"MR3",DUEL_MODE_MR3,40,5,5,1,true,true},
        {"MR4",DUEL_MODE_MR4,40,5,5,1,true,true},
        {"MR5",DUEL_MODE_MR5,40,5,5,1,true,true},
        {"GOAT",DUEL_MODE_GOAT,40,5,6,1,true,true},
        {"Speed",DUEL_MODE_SPEED,20,4,4,1,true,false},
        {"Rush",DUEL_MODE_RUSH,40,4,5,2,false,false}
    }};
    for(auto& mode:modes){try{modeCase(cards,decks,mode);}catch(const std::exception& e){throw std::runtime_error(std::string(mode.name)+": "+e.what());}}
    std::cout<<"PASS 8 original native mode presets (synthetic gameplay; no client UI, effect cards or Android)\n";
    return 0;
 }catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}
}

