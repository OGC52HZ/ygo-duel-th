// SPDX-License-Identifier: AGPL-3.0-or-later
// Original pinned OCGCore two-team host gate; separate from FFA; no UI/network claim.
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
#include <stdexcept>
#include <string>
#include <vector>
using cardlist_type=std::vector<uint32_t>;
namespace epro {using path_string=std::string;}
using FileStream=std::ifstream;
#include "ydk_parser.inc"

static void require(bool ok,const std::string& msg){if(!ok)throw std::runtime_error(msg);}
struct CardInfo {uint32_t id{},alias{},type{},level{},attribute{},scope{};uint64_t setcode{},race{};int32_t atk{},def{};};
struct Deck {cardlist_type main,extra,side;bool operator==(const Deck& o)const{return main==o.main&&extra==o.extra&&side==o.side;}};
using Catalog=std::map<uint32_t,CardInfo>;
static Catalog loadCatalog(const std::filesystem::path& p){
    std::ifstream in(p);require(bool(in),"catalogue missing");Catalog result;std::string line;
    while(std::getline(in,line)){std::istringstream r(line);CardInfo c;int64_t set;
        require(bool(r>>c.id>>c.alias>>set>>c.type>>c.atk>>c.def>>c.level>>c.attribute>>c.race>>c.scope),"catalogue malformed");
        c.setcode=static_cast<uint64_t>(set);require(result.emplace(c.id,c).second,"duplicate catalogue ID");
    }return result;
}
static Deck importDeck(const std::filesystem::path& p){
    Deck d;require(LoadCardList(p.string(),&d.main,&d.extra,&d.side),"original parser failure");return d;
}
static void exportDeck(const std::filesystem::path& p,const Deck& d){
    std::ofstream out(p);require(bool(out),"fixture roundtrip output failed");
    out<<"#created by host parser fixture\n#main\n";for(auto i:d.main)out<<i<<"\n";
    out<<"#extra\n";for(auto i:d.extra)out<<i<<"\n";
    out<<"!side\n";for(auto i:d.side)out<<i<<"\n";
}
// Independent strict deck/mapping validator. Not full EDOPro CheckDeck/LFList or UI.
static const CardInfo* resolve(const Catalog& c,uint32_t id,const std::map<uint32_t,uint32_t>& mappings){
    auto it=c.find(id);if(it!=c.end())return &it->second;
    auto m=mappings.find(id);if(m==mappings.end())return nullptr;
    it=c.find(m->second);return it==c.end()?nullptr:&it->second;
}
static bool extraType(uint32_t t){return t&(TYPE_FUSION|TYPE_SYNCHRO|TYPE_XYZ|TYPE_LINK);}
static bool validate(const Deck& d,const Catalog& c,const std::map<uint32_t,uint32_t>& m={}){
    if(d.main.size()<40||d.main.size()>60||d.extra.size()>15||d.side.size()>15)return false;
    std::map<uint32_t,unsigned> copies;
    for(auto pile:{&d.main,&d.extra,&d.side})for(auto id:*pile){
        auto card=resolve(c,id,m);if(!card||card->scope<1||card->scope>3||(card->type&TYPE_TOKEN))return false;
        if((pile==&d.main&&extraType(card->type))||(pile==&d.extra&&!extraType(card->type)))return false;
        auto canonical=card->alias?card->alias:card->id;
        if(++copies[canonical]>3)return false;
    }
    return true;
}
static void deckTests(const std::filesystem::path& fixture,const std::filesystem::path& out,const Catalog& cards,std::array<Deck,4>& decks){
    for(int i=0;i<4;i++){
        decks[i]=importDeck(fixture/("seat"+std::to_string(i)+".ydk"));
        require(decks[i].main.size()==40&&decks[i].extra.empty()&&decks[i].side.size()==5&&validate(decks[i],cards),"valid private YDK");
        auto p=out/("roundtrip"+std::to_string(i)+".ydk");exportDeck(p,decks[i]);require(importDeck(p)==decks[i],"exact original parser roundtrip changed piles/order");
    }
    Catalog c=cards;Deck d=decks[0];uint32_t base=d.main[0],other=d.main[1],aliasId=0x7fffff01,oldId=0x7fffff02,extraId=0x7fffff03;
    require(!c.count(aliasId)&&!c.count(oldId)&&!c.count(extraId),"synthetic test ID collision");
    auto alias=c.at(base);alias.id=aliasId;alias.alias=base;c[aliasId]=alias;
    auto extra=c.at(base);extra.id=extraId;extra.type=TYPE_MONSTER|TYPE_FUSION;c[extraId]=extra;
    Deck bad=d;bad.main[1]=base;bad.main[2]=aliasId;bad.main[3]=aliasId;
    require(!validate(bad,c),"alias split bypassed 3 copies");
    bad.main[3]=other;require(validate(bad,c),"3 canonical copies rejected");
    bad=d;bad.main[0]=oldId;require(!validate(bad,c),"unknown ID accepted without map");
    require(validate(bad,c,{{oldId,base}}),"explicit absent-ID fallback failed");
    require(resolve(c,aliasId,{{aliasId,other}})->id==aliasId,"present source ID overridden by mapping");
    bad=d;bad.main[1]=extraId;require(!validate(bad,c),"extra type accepted in main");
    Deck ex=d;ex.extra={extraId};require(validate(ex,c),"valid extra pile rejected");
    auto p=out/"synthetic-extra-roundtrip.ydk";exportDeck(p,ex);require(importDeck(p)==ex,"extra pile roundtrip failed");
    bad=d;bad.main.resize(39);require(!validate(bad,c),"short main accepted");
    bad=d;bad.side.resize(16,base);require(!validate(bad,c),"oversized side accepted");
    std::cout<<"PASS original pinned extracted YDK text parser roundtrip (four 40-main/5-side fixtures and synthetic extra)\n";
    std::cout<<"PASS independent deck validation: 40-60/0-15/0-15, type, missing ID, absent-ID fallback, present-ID precedence, aliases share three-copy limit\n";
}
struct Source {const Catalog* cards;unsigned reads=0,missing=0,errors=0,scripts=0;};
static void dataReader(void* p,uint32_t code,OCG_CardData* d){
    auto& s=*static_cast<Source*>(p);*d={};d->code=code;++s.reads;
    auto it=s.cards->find(code);if(it==s.cards->end()){++s.missing;return;}
    const auto& c=it->second;d->alias=c.alias;d->type=c.type;d->attack=c.atk;d->defense=c.def;
    d->level=c.level&255;d->lscale=(c.level>>24)&255;d->rscale=(c.level>>16)&255;d->attribute=c.attribute;d->race=c.race;
    d->setcodes=new uint16_t[5]{};unsigned j=0;for(unsigned k=0;k<4;k++){auto x=uint16_t(c.setcode>>(16*k));if(x)d->setcodes[j++]=x;}
}
static void done(void*,OCG_CardData* d){delete[] d->setcodes;}
static int noCardScripts(void* p,OCG_Duel,const char*){++static_cast<Source*>(p)->scripts;return 0;} // actual Normal fixture has no card effects
static void log(void* p,const char* msg,int type){if(type==OCG_LOG_TYPE_ERROR){++static_cast<Source*>(p)->errors;std::cerr<<"CORE ERROR "<<msg<<"\n";}}
struct Reader {const uint8_t* p;size_t n;template<class T>T get(){require(n>=sizeof(T),"truncated core wire");T r;std::memcpy(&r,p,sizeof(T));p+=sizeof(T);n-=sizeof(T);return r;}void skip(size_t k){require(n>=k,"truncated core skip");p+=k;n-=k;}};
static uint32_t queryCode(OCG_Duel d,int team,uint32_t loc,uint32_t seq){
    OCG_QueryInfo q{QUERY_CODE,static_cast<uint8_t>(team),loc,seq,0};uint32_t n=0;
    auto data=static_cast<const uint8_t*>(OCG_DuelQuery(d,&n,&q));if(!data||!n)return 0;
    Reader r{data,n};while(r.n){auto z=r.get<uint16_t>();require(z>=4&&z<=r.n,"query TLV");Reader item{r.p,z};if(item.get<uint32_t>()==QUERY_CODE)return item.get<uint32_t>();r.skip(z);}return 0;
}
static std::vector<uint32_t> zone(OCG_Duel d,int t,uint32_t loc){
    unsigned n=loc==LOCATION_MZONE?7:OCG_DuelQueryCount(d,t,loc);
    std::vector<uint32_t> v;for(unsigned i=0;i<n;i++){auto c=queryCode(d,t,loc,i);if(c)v.push_back(c);}return v;
}
static void intResponse(OCG_Duel d,int32_t v){OCG_DuelSetResponse(d,&v,4);}
struct MainPrompt {uint32_t summonCount=0;std::vector<uint32_t> summon;bool battle=false,end=false;};
static MainPrompt mainPrompt(const std::vector<uint8_t>& m){
    Reader r{m.data()+2,m.size()-2};MainPrompt p;
    for(int j=0;j<6;j++){auto n=r.get<uint32_t>();require(n<512,"idle command count");if(j==0)p.summonCount=n;
        for(unsigned i=0;i<n;i++){auto code=r.get<uint32_t>();r.skip(2);r.skip(j==2?1:4);if(j==5)r.skip(9);if(j==0)p.summon.push_back(code);}
    }p.battle=r.get<uint8_t>()!=0;p.end=r.get<uint8_t>()!=0;r.get<uint8_t>();require(!r.n,"idle payload leftover");return p;
}
struct BattlePrompt {unsigned attacks;bool end;};
static BattlePrompt battlePrompt(const std::vector<uint8_t>& m){
    Reader r{m.data()+2,m.size()-2};auto n=r.get<uint32_t>();r.skip(n*19);auto a=r.get<uint32_t>();r.skip(a*8);r.get<uint8_t>();bool end=r.get<uint8_t>()!=0;require(!r.n,"battle payload leftover");return {a,end};
}
static unsigned physicalIndex(int team,int seat){return team*2+seat;}
struct HostTrace {std::vector<std::vector<uint8_t>> packets,responses;};
struct Game {
    HostTrace* trace{};
    Source source; OCG_Duel d{}; std::array<int,2> size{},active{},lp{8000,8000},swaps{},reset{};
    std::array<Deck,4>& decks; bool relay{};
    int turns=0,current=-1,winner=-2,attacker=-1;std::vector<uint8_t> prompt;
    std::array<bool,4> visited{},summoned{};std::array<std::vector<uint32_t>,2> fieldExpected;
    uint32_t pendingSummon=0;int pendingTeam=-1;bool chosenNormalThisTurn=false,battleEntered=false;
    Game(const Catalog& c,std::array<Deck,4>& de,int a,int b,bool re,int att,HostTrace* tr=nullptr):trace(tr),source{&c},size{a,b},active{0,re?0:b-1},decks(de),relay(re),attacker(att){
        OCG_DuelOptions o{};o.seed[0]=1;o.seed[1]=2;o.seed[2]=3;o.seed[3]=4;
        o.flags=DUEL_MODE_MR5|DUEL_PSEUDO_SHUFFLE|(relay?DUEL_RELAY:0);o.team1={8000,5,1};o.team2={8000,5,1};
        o.cardReader=dataReader;o.payload1=&source;o.cardReaderDone=done;o.payload4=&source;
        o.scriptReader=noCardScripts;o.payload2=&source;o.logHandler=log;o.payload3=&source;
        require(OCG_CreateDuel(&d,&o)==OCG_DUEL_CREATION_SUCCESS&&d,"create original duel");
        for(int t=0;t<2;t++)for(int j=0;j<size[t];j++){
            int seat=(t==1&&!relay)?(j+size[t]-1)%size[t]:j;const auto& deck=decks[physicalIndex(t,seat)];
            // exact GenericDuel insertion order: reverse main/extra, core duelist index j.
            for(auto it=deck.main.rbegin();it!=deck.main.rend();++it){
                OCG_NewCardInfo c{static_cast<uint8_t>(t),static_cast<uint8_t>(j),*it,static_cast<uint8_t>(t),LOCATION_DECK,0,POS_FACEDOWN_DEFENSE};
                OCG_DuelNewCard(d,&c);
            }
            require(deck.extra.empty(),"normal-only native fixture must not imply Extra effect support");
        }
        for(int t=0;t<2;t++)require(OCG_DuelQueryCount(d,t,LOCATION_DECK)==40,"active initial deck count");
        OCG_StartDuel(d);
    }
    ~Game(){if(d)OCG_DestroyDuel(d);}
    bool belongs(int team,int seat,uint32_t code){const auto& v=decks[physicalIndex(team,seat)].main;return std::find(v.begin(),v.end(),code)!=v.end();}
    void checkHand(int t){
        auto hand=zone(d,t,LOCATION_HAND);require(hand.size()==OCG_DuelQueryCount(d,t,LOCATION_HAND),"hand query count");
        for(auto code:hand)require(belongs(t,active[t],code),"active hand not in expected physical duelist deck");
    }
    void parse(const uint8_t* data,uint32_t n){
        Reader batch{data,n};
        while(batch.n){
            auto len=batch.get<uint32_t>();require(len>0&&len<=batch.n,"core frame size");
            const auto* p=batch.p;if(trace)trace->packets.emplace_back(p,p+len);Reader r{p,len};auto msg=r.get<uint8_t>();
            switch(msg){
                case MSG_RETRY:throw std::runtime_error("core rejected host response");
                case MSG_NEW_TURN:{int t=r.get<uint8_t>();require(t==0||t==1,"nonstandard team ID");
                    require(t==(turns%2),"turn team order");++turns;current=t;chosenNormalThisTurn=false;battleEntered=false;break;}
                case MSG_TAG_SWAP:{int t=r.get<uint8_t>();require(t<2&&size[t]>1,"unexpected team swap");active[t]=(active[t]+1)%size[t];++swaps[t];
                    auto dc=r.get<uint32_t>(),ec=r.get<uint32_t>();r.get<uint32_t>();auto hc=r.get<uint32_t>();r.get<uint32_t>();
                    require(dc<=40&&ec==0&&hc<=40,"tag swap counts");
                    for(unsigned i=0;i<hc;i++){auto code=r.get<uint32_t>();r.get<uint32_t>();require(belongs(t,active[t],code),"tag swap hand wrong physical duelist");}
                    require(r.n==0,"unexpected tag wire");break;
                }
                case MSG_DAMAGE:{auto t=r.get<uint8_t>();auto x=r.get<uint32_t>();require(t<2,"damage team");lp[t]=std::max(0,lp[t]-static_cast<int>(x));break;}
                case MSG_RECOVER:{auto t=r.get<uint8_t>();auto x=r.get<uint32_t>();require(t<2,"recover team");lp[t]+=x;break;}
                case MSG_LPUPDATE:{auto t=r.get<uint8_t>();auto x=r.get<uint32_t>();require(t<2,"LP team");lp[t]=x;if(x==8000)++reset[t];break;}
                case MSG_WIN:winner=r.get<uint8_t>();break;
                case MSG_SELECT_IDLECMD:case MSG_SELECT_BATTLECMD:case MSG_SELECT_CHAIN:case MSG_SELECT_PLACE:case MSG_SELECT_POSITION:case MSG_SELECT_YESNO:case MSG_SELECT_EFFECTYN:case MSG_SELECT_CARD:
                    prompt.assign(p,p+len);break;
                default:break;
            }
            batch.skip(len);
        }
    }
    void checkSummon(){
        if(!pendingSummon)return;
        auto z=zone(d,pendingTeam,LOCATION_MZONE);
        require(std::find(z.begin(),z.end(),pendingSummon)!=z.end(),"actual normal summon absent");
        if(attacker<0){fieldExpected[pendingTeam].push_back(pendingSummon);summoned[physicalIndex(pendingTeam,active[pendingTeam])]=true;}
        pendingSummon=0;pendingTeam=-1;
    }
    void checkSharedField(){
        if(attacker>=0)return;for(int t=0;t<2;t++){auto z=zone(d,t,LOCATION_MZONE),want=fieldExpected[t];std::sort(z.begin(),z.end());std::sort(want.begin(),want.end());require(z==want,"team field not persistent across physical-seat hand swap");}
    }
    void send(const void* data,uint32_t len){if(trace){auto p=static_cast<const uint8_t*>(data);trace->responses.emplace_back(p,p+len);}OCG_DuelSetResponse(d,data,len);}
    void answer(int32_t v){send(&v,4);}
    bool respond(){
        require(prompt.size()>=2,"missing core prompt");int t=prompt[1];require(t>=0&&t<2,"nonstandard response team");
        switch(prompt[0]){
        case MSG_SELECT_IDLECMD:{
            require(current==t,"main prompt wrong team");checkHand(t);checkSummon();checkSharedField();
            visited[physicalIndex(t,active[t])]=true;auto p=mainPrompt(prompt);
            if(attacker<0&&turns>=9)return false; // enough tag rotations, no artificial winner
            bool summon=attacker<0?!summoned[physicalIndex(t,active[t])]:t==attacker&&!chosenNormalThisTurn;
            if(summon&&p.summonCount&&zone(d,t,LOCATION_MZONE).size()<5){
                require(belongs(t,active[t],p.summon.front()),"summon option wrong duelist");
                pendingSummon=p.summon.front();pendingTeam=t;chosenNormalThisTurn=true;answer(0);return true;
            }
            if(attacker>=0&&t==attacker&&p.battle&&!battleEntered){battleEntered=true;answer(6);return true;}
            require(p.end,"no end command");answer(7);return true;
        }
        case MSG_SELECT_BATTLECMD:{auto p=battlePrompt(prompt);require(attacker==t,"unexpected battle prompt");
            if(p.attacks){answer(1);return true;}require(p.end,"battle cannot end");answer(3);return true;}
        case MSG_SELECT_CHAIN:{Reader r{prompt.data()+2,prompt.size()-2};r.get<uint8_t>();bool forced=r.get<uint8_t>();
            require(!forced,"unexpected forced chain on normal-only fixture");answer(-1);return true;}
        case MSG_SELECT_PLACE:{Reader r{prompt.data()+2,prompt.size()-2};auto count=r.get<uint8_t>();auto flags=r.get<uint32_t>();
            require(count==1,"expected single placement");for(unsigned j=0;j<5;j++)if(!(flags&(1u<<j))){uint8_t resp[3]{static_cast<uint8_t>(t),LOCATION_MZONE,static_cast<uint8_t>(j)};send(resp,3);return true;}
            throw std::runtime_error("no legal own monster zone");}
        case MSG_SELECT_POSITION:{Reader r{prompt.data()+2,prompt.size()-2};r.get<uint32_t>();auto flags=r.get<uint8_t>();require(flags&POS_FACEUP_ATTACK,"attack position unavailable");answer(POS_FACEUP_ATTACK);return true;}
        case MSG_SELECT_CARD:{Reader r{prompt.data()+2,prompt.size()-2};r.get<uint8_t>();auto min=r.get<uint32_t>(),max=r.get<uint32_t>(),count=r.get<uint32_t>();require(min<=max&&min<=count&&count<512,"invalid select-card bounds");
            std::vector<int32_t> resp{0,static_cast<int32_t>(min)};for(unsigned i=0;i<count;i++){auto code=r.get<uint32_t>();auto con=r.get<uint8_t>(),loc=r.get<uint8_t>();r.skip(8);
                if(i<min){require(loc==LOCATION_HAND&&con==t&&belongs(t,active[t],code),"unexpected non-hand selection in normal-only fixture");resp.push_back(static_cast<int32_t>(i));}}
            require(r.n==0,"select-card payload leftover");send(resp.data(),static_cast<uint32_t>(resp.size()*4));return true;}
        case MSG_SELECT_YESNO:answer(1);return true;
        default:throw std::runtime_error("unsupported normal fixture prompt "+std::to_string(prompt[0]));
        }
    }
    void run(){
        bool stopped=false;for(int i=0;i<10000;i++){
            prompt.clear();auto status=OCG_DuelProcess(d);uint32_t n=0;auto data=static_cast<const uint8_t*>(OCG_DuelGetMessage(d,&n));parse(data,n);
            require(source.missing==0&&source.errors==0,"core callback error/missing data");
            if(winner>=0){require(attacker>=0&&winner==attacker,"unexpected duel winner");stopped=true;break;}
            if(status==OCG_DUEL_STATUS_AWAITING){if(!respond()){stopped=true;break;}}
            else if(status==OCG_DUEL_STATUS_END)throw std::runtime_error("core ended without winner");
        }require(stopped,"host core processing limit");
        if(attacker<0){
            checkSummon();checkSharedField();
            for(int t=0;t<2;t++)for(int seat=0;seat<size[t];seat++)require(visited[physicalIndex(t,seat)]&&summoned[physicalIndex(t,seat)],"physical seat did not receive actual turn/summon");
            for(int t=0;t<2;t++)require(size[t]==1?swaps[t]==0:swaps[t]>=2,"tag swap count");
            std::cout<<"PASS original tag "<<size[0]<<"v"<<size[1]<<": turns="<<turns<<" swaps="<<swaps[0]<<","<<swaps[1]<<" all physical chairs used, shared field persisted\n";
        }else{
            int loser=1-attacker;require(winner==attacker,"battle win not completed");
            if(relay&&size[loser]>1)require(swaps[loser]==size[loser]-1&&reset[loser]>=1,"relay replacement/LP reset missing");
            if(!relay){for(int t=0;t<2;t++){require(size[t]==1?swaps[t]==0:swaps[t]>0,"unexpected/missing tag swaps in completed duel");for(int seat=0;seat<size[t];seat++)require(visited[physicalIndex(t,seat)],"tag full duel missed a physical chair");}require(reset[0]==0&&reset[1]==0,"tag team should not have relay LP reset");}
            std::cout<<"PASS original "<<(relay?"relay":size[0]==1&&size[1]==1?"single":"tag")<<" "<<size[0]<<"v"<<size[1]<<": actual battle winner="<<winner<<" turns="<<turns<<" swaps="<<swaps[0]<<","<<swaps[1]<<" LP resets="<<reset[0]<<","<<reset[1]<<"\n";
        }
    }
};
#ifndef STANDARD_QA_NO_MAIN
int main(int argc,char** argv){
    try{
        require(argc==3,"usage: standard_team_smoke private-fixture output-dir");
        std::filesystem::path fixture=argv[1],out=argv[2];std::filesystem::create_directories(out);
        auto cards=loadCatalog(fixture/"cards.tsv");std::array<Deck,4> decks;deckTests(fixture,out,cards,decks);
        int major=-1,minor=-1;OCG_GetVersion(&major,&minor);require(major==OCG_VERSION_MAJOR&&minor==OCG_VERSION_MINOR,"API version mismatch");
        std::cout<<"OCGCore API "<<major<<"."<<minor<<" actual original host\n";
        for(auto [a,b]:std::array<std::pair<int,int>,3>{{{1,1},{1,2},{2,2}}}){Game g(cards,decks,a,b,false,-1);g.run();}
        {Game g(cards,decks,1,1,false,0);g.run();}
        {Game g(cards,decks,1,2,false,0);g.run();}
        {Game g(cards,decks,2,2,false,1);g.run();}
        {Game g(cards,decks,1,2,true,0);g.run();}
        {Game g(cards,decks,2,2,true,1);g.run();}
        std::cout<<"PASS standard host suite; NOT original client UI, network, Android, AI, Replay or Spectator\n";return 0;
    }catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}
}

#endif
