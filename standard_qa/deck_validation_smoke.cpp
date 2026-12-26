// SPDX-License-Identifier: AGPL-3.0-or-later
// Compile the exact original DeckManager validation methods, not a replacement validator.
// Test-only DataManager lookup and class declaration; no client GUI, sockets, or real card DB.
#include "ocgapi_constants.h"
#include <algorithm>
#include <cstdint>
#include <cstring>
#include <functional>
#include <iostream>
#include <map>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>
#include "deck.h"
#include "deck_types.inc"

namespace ygo {
struct FixtureDataManager {
    std::map<uint32_t,CardDataC> cards;
    const CardDataC* GetCardData(uint32_t code) const {
        auto it=cards.find(code);return it==cards.end()?nullptr:&it->second;
    }
    const CardDataC* GetMappedCardData(uint32_t code) const {return GetCardData(code);}
};
static FixtureDataManager* gDataManager;
class DeckManager {
    mutable std::unordered_map<uint32_t,CardDataC*> dummy_entries;
    bool load_dummies{false}; // actual original server stops dummy loading
    const CardDataC* GetDummyOrMappedCardData(uint32_t code) const;
public:
    ~DeckManager(){ClearDummies();}
    void ClearDummies();
    static int TypeCount(const Deck::Vector&, uint32_t);
    static int CountLegends(const Deck::Vector&, uint32_t);
    static DeckError CheckDeckContent(const Deck&, LFList const*, DuelAllowedCards, uint32_t, bool);
    static DeckError CheckDeckSize(const Deck&, const DeckSizes&);
    static uint32_t LoadDeckFromBuffer(Deck&, uint32_t*, uint32_t, uint32_t, RITUAL_LOCATION=RITUAL_LOCATION::DEFAULT);
    static uint32_t LoadDeck(Deck&,const cardlist_type&,const cardlist_type&,const cardlist_type* =nullptr,RITUAL_LOCATION=RITUAL_LOCATION::DEFAULT);
    static bool LoadSide(Deck&,uint32_t*,uint32_t,uint32_t,bool);
};
static DeckManager* gdeckManager;
#include "deck_methods.inc"
}
using namespace ygo;
static void require(bool ok,const char* msg){if(!ok)throw std::runtime_error(msg);}
static unsigned checks=0;
static void check(bool ok,const char* msg){require(ok,msg);++checks;}
static constexpr uint32_t base=900100000;
static void card(FixtureDataManager& dm,uint32_t code,uint32_t type,uint32_t scope=3,uint32_t alias=0){
    auto& c=dm.cards[code];c={};c.code=code;c.alias=alias;c.type=type;c.ot=scope;
}
static bool sameDeck(const Deck& a,const Deck& b){return a.main==b.main&&a.extra==b.extra&&a.side==b.side;}
static std::vector<uint32_t> buffer(const Deck& d){
    std::vector<uint32_t> ids;
    for(auto pile:{&d.main,&d.extra,&d.side})for(auto c:*pile)ids.push_back(c->code);
    return ids;
}
int main(int argc,char** argv){
    try{
        require(argc==2,"usage mode baseline|fixed");
        std::string mode=argv[1];require(mode=="baseline"||mode=="fixed","invalid mode");
        FixtureDataManager dm;DeckManager mgr;gDataManager=&dm;gdeckManager=&mgr;
        for(uint32_t i=0;i<60;i++)card(dm,base+i,TYPE_MONSTER|TYPE_NORMAL);
        card(dm,base+100,TYPE_MONSTER|TYPE_FUSION);
        card(dm,base+101,TYPE_MONSTER|TYPE_LINK);
        card(dm,base+102,TYPE_MONSTER|TYPE_RITUAL,SCOPE_RUSH);
        card(dm,base+103,TYPE_MONSTER|TYPE_NORMAL,SCOPE_OCG);
        card(dm,base+104,TYPE_MONSTER|TYPE_NORMAL,SCOPE_TCG);
        card(dm,base+105,TYPE_MONSTER|TYPE_NORMAL,SCOPE_CUSTOM);
        card(dm,base+106,TYPE_MONSTER|TYPE_NORMAL,SCOPE_LEGEND|3);
        card(dm,base+107,TYPE_MONSTER|TYPE_NORMAL,SCOPE_LEGEND|3);
        card(dm,base+108,TYPE_MONSTER|TYPE_NORMAL,3,base);
        card(dm,base+109,TYPE_SKILL,SCOPE_SPEED);
        card(dm,base+110,TYPE_SKILL,SCOPE_SPEED);
        card(dm,base+150,TYPE_MONSTER|TYPE_NORMAL);
        cardlist_type main,side;for(unsigned i=0;i<40;i++)main.push_back(base+i);
        for(unsigned i=40;i<45;i++)side.push_back(base+i);
        main.push_back(base+100);main.push_back(base+101);
        Deck original;
        check(DeckManager::LoadDeck(original,main,side)==0,"LoadDeck valid fixture");
        check(original.main.size()==40&&original.extra.size()==2&&original.side.size()==5,"original pile classification");
        const DeckSizes standard{{40,60},{0,15},{0,15}};
        const LFList unlimited{0,L"N/A",{},false};
        auto content=[&](const Deck& d,const LFList* list=nullptr,DuelAllowedCards allowed=DuelAllowedCards::ALLOWED_CARDS_OCG_TCG,uint32_t forbidden=0,bool ritual=false){return DeckManager::CheckDeckContent(d,list?list:&unlimited,allowed,forbidden,ritual).type;};
        check(content(original)==DeckError::NONE,"original legal OCG/TCG content");
        check(DeckManager::CheckDeckSize(original,standard).type==DeckError::NONE,"original size");
        auto d=original;d.main.pop_back();check(DeckManager::CheckDeckSize(d,standard).type==DeckError::MAINCOUNT,"short main");
        d=original;while(d.extra.size()<16)d.extra.push_back(d.extra[0]);check(DeckManager::CheckDeckSize(d,standard).type==DeckError::EXTRACOUNT,"extra size");
        d=original;while(d.side.size()<16)d.side.push_back(d.side[0]);check(DeckManager::CheckDeckSize(d,standard).type==DeckError::SIDECOUNT,"side size");
        check(content(original,&unlimited,DuelAllowedCards::ALLOWED_CARDS_OCG_TCG,TYPE_LINK)==DeckError::FORBTYPE,"forbidden link");
        d=original;d.main[0]=dm.GetCardData(base+103);check(content(d,&unlimited,DuelAllowedCards::ALLOWED_CARDS_TCG_ONLY)==DeckError::OCGONLY,"OCG-only rejected TCG");
        d=original;d.main[0]=dm.GetCardData(base+104);check(content(d,&unlimited,DuelAllowedCards::ALLOWED_CARDS_OCG_ONLY)==DeckError::TCGONLY,"TCG-only rejected OCG");
        d=original;d.main[0]=dm.GetCardData(base+105);check(content(d)==DeckError::UNOFFICIALCARD,"custom scope rejected");
        d=original;d.main[1]=dm.GetCardData(base);d.main[2]=dm.GetCardData(base+108);d.side[0]=dm.GetCardData(base+108);
        check(content(d)==DeckError::CARDCOUNT,"alias copy limit across piles");
        LFList forbiddenList{1,L"Fixture",{{base,0}},false};check(content(original,&forbiddenList)==DeckError::LFLIST,"forbidden banlist");
        LFList whiteList{2,L"Fixture whitelist",{{base,3}},true};check(content(original,&whiteList)==DeckError::LFLIST,"whitelist missing entry rejected");
        d=original;d.main[0]=dm.GetCardData(base+106);d.main[1]=dm.GetCardData(base+107);
        check(content(d,&unlimited,DuelAllowedCards::ALLOWED_CARDS_ANY)==DeckError::TOOMANYLEGENDS,"two legends");
        d=original;d.main.push_back(dm.GetCardData(base+109));d.main.push_back(dm.GetCardData(base+110));
        check(content(d,&unlimited,DuelAllowedCards::ALLOWED_CARDS_ANY)==DeckError::TOOMANYSKILLS,"two skills");
        d=original;d.extra.push_back(dm.GetCardData(base+102));
        check(content(d,&unlimited,DuelAllowedCards::ALLOWED_CARDS_ANY,0,true)==DeckError::NONE,"Rush ritual extra accepted");
        check(content(d,&unlimited,DuelAllowedCards::ALLOWED_CARDS_ANY,0,false)==DeckError::EXTRACOUNT,"ritual extra rejected ordinary");
        // Legal Main/Side exchange and order changes must still pass.
        auto swapped=original;std::swap(swapped.main[0],swapped.side[0]);std::reverse(swapped.main.begin(),swapped.main.end());
        auto ids=buffer(swapped);d=original;
        check(DeckManager::LoadSide(d,ids.data(),42,5,false),"legal side accepted");
        check(sameDeck(d,swapped),"legal side exact resulting piles");
        // Invalid same-count replacement and changed extra pile size must reject without mutation.
        auto changed=swapped;changed.side[0]=dm.GetCardData(base+55);ids=buffer(changed);d=original;
        check(!DeckManager::LoadSide(d,ids.data(),42,5,false)&&sameDeck(d,original),"changed pool rejected unchanged");
        ids=buffer(original);std::swap(ids[40],ids[42]);d=original;
        check(!DeckManager::LoadSide(d,ids.data(),42,5,false)&&sameDeck(d,original),"changed extra count rejected unchanged");
        // Appended distinct code: sorted original key/value prefix unchanged, but new multiset differs.
        auto expanded=original;expanded.side.push_back(dm.GetCardData(base+150));ids=buffer(expanded);d=original;
        bool accepted=DeckManager::LoadSide(d,ids.data(),42,6,false);
        std::cout<<"OBSERVED appended-new-ID accepted="<<accepted<<" side_after="<<d.side.size()<<"\n";
        if(mode=="baseline"){check(accepted&&sameDeck(d,expanded),"expected pinned original baseline defect not reproduced");}
        else{check(!accepted&&sameDeck(d,original),"patched method must reject expanded side without mutating");}
        std::cout<<"PASS "<<mode<<" "<<checks<<" original method assertions; no full client/server or Android claim\n";
        return 0;
    }catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}
}

