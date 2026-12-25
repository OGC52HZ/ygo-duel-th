// SPDX-License-Identifier: AGPL-3.0-or-later
// Original SingleMode hand-test core setup, not graphical SingleMode.
#define STANDARD_QA_NO_MAIN
#include "standard_team_smoke.cpp"

static void handCase(const Catalog& cards,const Deck& deck,bool noOpponent){
 Source source{&cards};OCG_Duel d{};OCG_DuelOptions o{};
 o.seed[0]=1;o.seed[1]=2;o.seed[2]=3;o.seed[3]=4;
 o.flags=DUEL_MODE_MR5|DUEL_PSEUDO_SHUFFLE|DUEL_ATTACK_FIRST_TURN;
 o.team1={8000,5,1};o.team2={8000,5,1};o.cardReader=dataReader;o.payload1=&source;o.cardReaderDone=done;o.payload4=&source;o.scriptReader=noCardScripts;o.payload2=&source;o.logHandler=log;o.payload3=&source;
 require(OCG_CreateDuel(&d,&o)==OCG_DUEL_CREATION_SUCCESS&&d,"hand-test create");
 try{
  for(int t=0;t<(noOpponent?1:2);t++)for(auto it=deck.main.rbegin();it!=deck.main.rend();++it){OCG_NewCardInfo c{static_cast<uint8_t>(t),0,*it,static_cast<uint8_t>(t),LOCATION_DECK,0,POS_FACEDOWN_DEFENSE};OCG_DuelNewCard(d,&c);}
  const char script[]="Debug.ReloadFieldEnd()";require(OCG_LoadScript(d,script,sizeof(script)-1," "),"original hand-test Debug.ReLoadFieldEnd setup failed");
  OCG_StartDuel(d);bool first=false,summoned=false,ended=false;int wins=0;uint32_t summon=0;
  for(int i=0;i<1000;i++){
   int status=OCG_DuelProcess(d);uint32_t n=0;auto buf=static_cast<const uint8_t*>(OCG_DuelGetMessage(d,&n));Reader batch{buf,n};std::vector<uint8_t> prompt;
   while(batch.n){unsigned len=batch.get<uint32_t>();require(len&&len<=batch.n,"hand-test message length");auto p=batch.p;auto msg=p[0];
    if(msg==MSG_WIN)++wins;
    if(msg==MSG_SELECT_IDLECMD||msg==MSG_SELECT_PLACE||msg==MSG_SELECT_POSITION||msg==MSG_SELECT_CHAIN)prompt.assign(p,p+len);
    batch.skip(len);
   }
   if(status==OCG_DUEL_STATUS_END){ended=true;break;}
   if(status!=OCG_DUEL_STATUS_AWAITING)continue;
   require(prompt.size()>=2&&prompt[1]<=1,"invalid first hand-test prompt");
   if(prompt[0]==MSG_SELECT_IDLECMD){require(prompt[1]==0,"unexpected opponent main turn");
    auto p=mainPrompt(prompt);
    if(!first){first=true;require(OCG_DuelQueryCount(d,0,LOCATION_HAND)==5,"starting hand not five");
      require(OCG_DuelQueryCount(d,1,LOCATION_HAND)==(noOpponent?0:5),"mirror/no-opponent hand count");
      require(p.summonCount>0,"first hand test summon unavailable");summon=p.summon.front();intResponse(d,0);continue;}
    auto z=zone(d,0,LOCATION_MZONE);require(std::find(z.begin(),z.end(),summon)!=z.end(),"actual hand-test normal summon missing");
    require(p.battle,"first turn battle flag missing");summoned=true;break;
   }
   if(prompt[0]==MSG_SELECT_PLACE){Reader r{prompt.data()+2,prompt.size()-2};require(r.get<uint8_t>()==1,"multi place");auto f=r.get<uint32_t>();bool ok=false;for(unsigned j=0;j<5;j++)if(!(f&(1u<<j))){uint8_t resp[3]{0,LOCATION_MZONE,static_cast<uint8_t>(j)};OCG_DuelSetResponse(d,resp,3);ok=true;break;}require(ok,"place");}
   else if(prompt[0]==MSG_SELECT_POSITION){Reader r{prompt.data()+2,prompt.size()-2};r.get<uint32_t>();require(r.get<uint8_t>()&POS_FACEUP_ATTACK,"attack position");intResponse(d,POS_FACEUP_ATTACK);}
   else if(prompt[0]==MSG_SELECT_CHAIN){require(prompt.size()>3&&!prompt[3],"forced chain");intResponse(d,-1);}
  }
  require(source.missing==0&&source.errors==0,"hand-test native errors");
  if(!first||!summoned||ended){std::cout<<"OBSERVED hand-test "<<(noOpponent?"no-opponent":"mirror")<<" ended="<<ended<<" win_messages="<<wins<<" first_prompt="<<first<<" summon="<<summoned<<"\n";throw std::runtime_error("hand-test core did not reach expected main + summon");}
  std::cout<<"PASS actual original hand-test core "<<(noOpponent?"no-opponent":"mirrored deck")<<": five-card starting hand, actual Normal Summon, first-turn Battle option, MSG_WIN count="<<wins<<"\n";
 }catch(...){OCG_DestroyDuel(d);throw;}
 OCG_DestroyDuel(d);
}
int main(int argc,char** argv){try{require(argc==2,"synthetic fixture");std::filesystem::path f=argv[1];auto cards=loadCatalog(f/"cards.tsv");auto deck=importDeck(f/"seat0.ydk");handCase(cards,deck,false);handCase(cards,deck,true);std::cout<<"PASS hand-test core setup; NOT graphical Test Hand or actual Android\n";return 0;}catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}}
