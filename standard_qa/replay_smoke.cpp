// SPDX-License-Identifier: AGPL-3.0-or-later
// Host-only exact original Replay codec + deterministic native old-mode replay.
#define STANDARD_QA_NO_MAIN
#include "standard_team_smoke.cpp"
#include "replay.h"
#include "common.h"

using ygo::Replay;using ygo::ExtendedReplayHeader;
static const uint64_t flags=DUEL_MODE_MR5|DUEL_PSEUDO_SHUFFLE;
static void name(Replay& r,const std::u16string& n){std::array<uint16_t,20> data{};require(n.size()<20,"fixture name bound");std::copy(n.begin(),n.end(),data.begin());r.WriteData(data.data(),40,false);}
static void names(Replay& r){r.Write<uint32_t>(1,false);name(r,u"ผู้เล่น 1");r.Write<uint32_t>(1,false);name(r,u"Player 2");}
static ExtendedReplayHeader header(uint32_t id){auto h=ExtendedReplayHeader::CreateDefaultHeader(id,1234567);h.seed[0]=1;h.seed[1]=2;h.seed[2]=3;h.seed[3]=4;return h;}
static std::vector<uint8_t> writeOld(const std::array<Deck,4>& decks,const HostTrace& tr,const std::filesystem::path& out){
    Replay r;r.BeginRecord(false);auto h=header(REPLAY_YRP1);r.WriteHeader(h);names(r);
    r.Write<uint32_t>(8000,false);r.Write<uint32_t>(5,false);r.Write<uint32_t>(1,false);r.Write<uint64_t>(flags,false);
    for(int seat:{0,2}){
        const auto& deck=decks[seat];r.Write<uint32_t>(deck.main.size(),false);for(auto i=deck.main.rbegin();i!=deck.main.rend();++i)r.Write<uint32_t>(*i,false);
        r.Write<uint32_t>(deck.extra.size(),false);for(auto i=deck.extra.rbegin();i!=deck.extra.rend();++i)r.Write<uint32_t>(*i,false);
    }
    r.Write<uint32_t>(0,false); // no custom rule card
    for(const auto& b:tr.responses){require(b.size()>0&&b.size()<256,"response too long for format");r.Write<uint8_t>(b.size(),false);r.WriteData(b.data(),b.size(),false);}
    r.EndRecord();Replay::SetReplayFolder(out.string());r.SaveReplay("host-old");
    auto buf=r.GetSerializedBuffer();require(!buf.empty()&&(r.pheader.base.flag&REPLAY_COMPRESSED),"original compression");
    return buf;
}
static void verifyNames(Replay& r){const auto& names=r.GetPlayerNames();require(names.size()==2&&names[0]==L"ผู้เล่น 1"&&names[1]==L"Player 2","UTF16 names did not roundtrip");require(r.GetPlayersCount(0)==1&&r.GetPlayersCount(1)==1,"player count");}
static void verifyOld(Replay& r,const std::array<Deck,4>& decks,const HostTrace& tr){
    verifyNames(r);require(r.IsOldReplayMode()&&r.CanBePlayedInOldMode()&&r.IsExportable(),"old replay flags");
    require(r.params.start_lp==8000&&r.params.start_hand==5&&r.params.draw_count==1&&r.params.duel_flags==flags,"old parameters");
    require(r.pheader.seed[0]==1&&r.pheader.seed[1]==2&&r.pheader.seed[2]==3&&r.pheader.seed[3]==4,"seed mismatch");
    const auto& parsed=r.GetPlayerDecks();require(parsed.size()==2&&r.GetRuleCards().empty(),"old decks/rules");
    require(parsed[0].main_deck==cardlist_type(decks[0].main.rbegin(),decks[0].main.rend())&&parsed[1].main_deck==cardlist_type(decks[2].main.rbegin(),decks[2].main.rend()),"old deck exact order");
    r.Rewind();ygo::ReplayResponse* res=nullptr;
    for(const auto& b:tr.responses)require(r.GetNextResponse(res)&&res->length==b.size()&&res->response==b,"old response mismatch");
    require(!r.GetNextResponse(res),"extra response");r.Rewind();require(r.GetNextResponse(res)&&res->response==tr.responses.front(),"rewind");r.Rewind();
}
static void reconstruct(Replay& r,const Catalog& cards,std::array<Deck,4> decks,const HostTrace& original){
    // Rebuild physical deck order from the actual decoded old replay. Replay writes reverse insertion order.
    auto& parsed=r.GetPlayerDecks();decks[0].main.assign(parsed[0].main_deck.rbegin(),parsed[0].main_deck.rend());decks[2].main.assign(parsed[1].main_deck.rbegin(),parsed[1].main_deck.rend());
    HostTrace reconstructed;Game g(cards,decks,1,1,false,0,&reconstructed);r.Rewind();size_t responses=0;bool won=false;
    for(int step=0;step<10000;step++){
        g.prompt.clear();int status=OCG_DuelProcess(g.d);uint32_t n=0;auto data=static_cast<const uint8_t*>(OCG_DuelGetMessage(g.d,&n));g.parse(data,n);
        if(g.winner>=0){require(g.winner==0,"replay reconstructed wrong winner");won=true;break;}
        require(status!=OCG_DUEL_STATUS_END,"replay stopped early");
        if(status==OCG_DUEL_STATUS_AWAITING){ygo::ReplayResponse* res=nullptr;require(r.GetNextResponse(res),"recorded response missing");g.send(res->response.data(),res->length);responses++;}
    }
    require(won&&responses==original.responses.size()&&reconstructed.packets==original.packets&&reconstructed.responses==original.responses,"deterministic native replay diverged");
    ygo::ReplayResponse* res=nullptr;require(!r.GetNextResponse(res),"unconsumed replay response");
    std::cout<<"PASS original YRP1 decoded responses reproduced exact native packet sequence and winner: "<<responses<<" responses, "<<original.packets.size()<<" packets\n";
}
static std::vector<uint8_t> writeStream(const HostTrace& tr,const std::vector<uint8_t>& old,const std::filesystem::path& out){
    Replay r;r.BeginRecord(false);auto h=header(REPLAY_YRPX);r.WriteHeader(h);names(r);r.Write<uint64_t>(flags,false);
    for(const auto& packet:tr.packets){require(!packet.empty(),"empty native packet");r.WritePacket(CoreUtils::Packet(packet[0],packet.data()+1,packet.size()-1));}
    r.WritePacket(CoreUtils::Packet(OLD_REPLAY_MODE,old.data(),old.size()));
    r.EndRecord();Replay::SetReplayFolder(out.string());r.SaveReplay("host-stream");return r.GetSerializedBuffer();
}
static void verifyStream(Replay& r,const HostTrace& tr,int turns){
    verifyNames(r);require(r.IsStreamedReplay()&&r.HasPlayableYrp()&&r.IsExportable(),"stream/embedded replay flags");
    require(r.packets_stream.size()==tr.packets.size()&&r.GetTurnsCount()==turns,"stream counts");
    for(size_t i=0;i<tr.packets.size();i++){const auto& p=r.packets_stream[i];require(p.message==tr.packets[i][0]&&p.buffer==std::vector<uint8_t>(tr.packets[i].begin()+1,tr.packets[i].end()),"stream packet mismatch index="+std::to_string(i)+" msg="+std::to_string(p.message)+" expected="+std::to_string(tr.packets[i].size()-1)+" got="+std::to_string(p.buffer.size()));}
    require(r.GetPlayerDecks().size()==2,"stream embedded decks");r.Rewind();
}
static void negative(const std::vector<uint8_t>& stream){
    Replay bad;auto trunc=std::vector<uint8_t>(stream.begin(),stream.begin()+8);require(!bad.OpenReplayFromBuffer(std::move(trunc)),"truncated header accepted");
    auto malformed=stream;malformed[0]=0;malformed[1]=0;require(!bad.OpenReplayFromBuffer(std::move(malformed)),"invalid replay ID accepted");
    auto corrupted=stream;require(corrupted.size()>sizeof(ExtendedReplayHeader),"compressed payload absent");corrupted[sizeof(ExtendedReplayHeader)]^=0xff;
    require(!bad.OpenReplayFromBuffer(std::move(corrupted)),"corrupt compressed replay accepted");
    std::cout<<"PASS original replay rejects truncated header, invalid ID and damaged compression\n";
}
int main(int argc,char** argv){
    try{
        require(argc==3,"usage: replay_smoke synthetic-fixture output-dir");std::filesystem::path fixture=argv[1],out=argv[2];std::filesystem::create_directories(out);
        auto cards=loadCatalog(fixture/"cards.tsv");std::array<Deck,4> decks;for(int i=0;i<4;i++)decks[i]=importDeck(fixture/("seat"+std::to_string(i)+".ydk"));
        HostTrace tr;int turns=0;{Game g(cards,decks,1,1,false,0,&tr);g.run();turns=g.turns;}
        auto old=writeOld(decks,tr,out);Replay oldDecoded;require(oldDecoded.OpenReplayFromBuffer(std::vector<uint8_t>(old)),"old replay parse");verifyOld(oldDecoded,decks,tr);
        Replay oldFile;require(oldFile.OpenReplay((out/"host-old.yrpX").string()),"old replay file read");verifyOld(oldFile,decks,tr);
        std::cout<<"PASS original YRP1 write/LZMA compressed buffer and file read, UTF16 names, exact deck/seed/params/responses, rewind\n";
        reconstruct(oldDecoded,cards,decks,tr);
        auto stream=writeStream(tr,old,out);Replay streamDecoded;require(streamDecoded.OpenReplayFromBuffer(std::vector<uint8_t>(stream)),"stream replay parse");verifyStream(streamDecoded,tr,turns);
        Replay streamFile;require(streamFile.OpenReplay((out/"host-stream.yrpX").string()),"stream replay file read");verifyStream(streamFile,tr,turns);
        verifyOld(*streamFile.yrp,decks,tr);
        std::cout<<"PASS original YRPX stream write/compress/read, byte-identical actual native packets and embedded old replay, turn count="<<turns<<"\n";
        negative(stream);std::cout<<"PASS original replay host codec; NOT graphical ReplayMode or Android\n";return 0;
    }catch(const std::exception& e){std::cerr<<"FAIL "<<e.what()<<"\n";return 1;}
}
