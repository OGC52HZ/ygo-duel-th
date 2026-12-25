// SPDX-License-Identifier: AGPL-3.0-or-later
// Separate JNI bridge for the pinned multiplayer engine; never links legacy OCGCore.
#include <jni.h>
#include "ocgapi.h"
#include "ocgapi_constants.h"
#include <algorithm>
#include <array>
#include <cstdint>
#include <cstring>
#include <memory>
#include <mutex>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <vector>

namespace {
struct Reader {
    const uint8_t* p; size_t n;
    template<class T> T get() {
        if(n<sizeof(T)) throw std::runtime_error("truncated engine buffer");
        T v; std::memcpy(&v,p,sizeof(T)); p+=sizeof(T); n-=sizeof(T); return v;
    }
    void skip(size_t k) { if(k>n) throw std::runtime_error("truncated engine field"); p+=k; n-=k; }
};
struct Seat { int lp=8000,deck=0,hand=0,grave=0,banish=0,extra=0; };
struct Card { int code=0,pos=0,atk=0,def=0,visible=0,hidden=0; bool present=false; };
struct Room {
    JNIEnv* env=nullptr; jobject source=nullptr;
    jmethodID readCard=nullptr,readScript=nullptr;
    OCG_Duel duel=nullptr; unsigned seats=0; int turn=-1,phase=0,winner=-2,alive=0,placeSeat=-1,status=OCG_DUEL_STATUS_CONTINUE;
    std::vector<uint8_t> prompt; std::vector<jint> cues; unsigned cueSeq=0,promptSeq=0; bool fatal=false;
    std::string error;
    void fail(const std::string& s) { fatal=true; if(error.empty()) error=s; }
    ~Room(){ if(duel) OCG_DestroyDuel(duel); if(source&&env) env->DeleteGlobalRef(source); }
};
std::mutex mu; std::unordered_map<jlong,std::unique_ptr<Room>> rooms; jlong nextRoom=1;
void raise(JNIEnv* e,const std::string& s) { if(!e->ExceptionCheck()) e->ThrowNew(e->FindClass("java/lang/IllegalStateException"),s.c_str()); }
Room& get(JNIEnv* e,jlong id){auto it=rooms.find(id);if(it==rooms.end())throw std::runtime_error("invalid FFA room");it->second->env=e;return *it->second;}
void done(void*,OCG_CardData* d){delete[] d->setcodes;d->setcodes=nullptr;}
void card(void* ptr,uint32_t code,OCG_CardData* d){
    auto& s=*static_cast<Room*>(ptr); auto* e=s.env; *d={};d->code=code;
    auto a=(jlongArray)e->CallObjectMethod(s.source,s.readCard,static_cast<jint>(code));
    if(e->ExceptionCheck()){e->ExceptionClear();s.fail("card database callback failed");return;}
    if(!a||e->GetArrayLength(a)!=8){if(a)e->DeleteLocalRef(a);s.fail("card missing from database: "+std::to_string(code));return;}
    jlong v[8];e->GetLongArrayRegion(a,0,8,v);e->DeleteLocalRef(a);
    d->alias=v[0];uint64_t sc=v[1];d->type=v[2];d->attack=v[3];d->defense=v[4];
    int32_t lv=v[5]; d->level=lv<0?-(lv&255):lv&255;d->lscale=(uint32_t(lv)>>24)&255;d->rscale=(uint32_t(lv)>>16)&255;
    d->race=v[6];d->attribute=v[7];if(d->type&TYPE_LINK){d->link_marker=d->defense;d->defense=0;}
    if(sc){d->setcodes=new uint16_t[5]{};unsigned j=0;for(unsigned k=0;k<4;++k){auto x=uint16_t(sc>>(16*k));if(x)d->setcodes[j++]=x;}}
}
int script(void* ptr,OCG_Duel duel,const char* name){
    auto& s=*static_cast<Room*>(ptr);auto* e=s.env;
    jstring n=e->NewStringUTF(name);auto a=(jbyteArray)e->CallObjectMethod(s.source,s.readScript,n);e->DeleteLocalRef(n);
    if(e->ExceptionCheck()){e->ExceptionClear();s.fail("script reader failed");return 0;}
    if(!a)return 0;jsize z=e->GetArrayLength(a);if(z<=0||z>8*1024*1024){e->DeleteLocalRef(a);return 0;}
    auto b=e->GetByteArrayElements(a,nullptr);
    int r=OCG_LoadScript(duel,reinterpret_cast<const char*>(b),static_cast<uint32_t>(z),name);
    e->ReleaseByteArrayElements(a,b,JNI_ABORT);e->DeleteLocalRef(a);return r;
}
void log(void* ptr,const char* message,int type){auto& s=*static_cast<Room*>(ptr);if(type==OCG_LOG_TYPE_ERROR)s.fail(std::string("Lua: ")+message);}
bool isPrompt(uint8_t x){
    switch(x){case MSG_SELECT_BATTLECMD:case MSG_SELECT_IDLECMD:case MSG_SELECT_EFFECTYN:case MSG_SELECT_YESNO:
    case MSG_SELECT_OPTION:case MSG_SELECT_CARD:case MSG_SELECT_CHAIN:case MSG_SELECT_PLACE:case MSG_SELECT_POSITION:
    case MSG_SELECT_TRIBUTE:case MSG_SORT_CHAIN:case MSG_SELECT_COUNTER:case MSG_SELECT_SUM:case MSG_SELECT_DISFIELD:
    case MSG_SORT_CARD:case MSG_SELECT_UNSELECT_CARD:case MSG_ROCK_PAPER_SCISSORS:case MSG_ANNOUNCE_RACE:
    case MSG_ANNOUNCE_ATTRIB:case MSG_ANNOUNCE_CARD:case MSG_ANNOUNCE_NUMBER:return true;default:return false;}
}
// Public cue IDs are paired with FfaCueCatalog.java. No card code, hidden location,
// private prompt or raw message ever enters this bounded cross-network event queue.
void cue(Room& s,int key,int actor=-1){
    if(actor>=static_cast<int>(s.seats)||actor<0)actor=-1;
    if(s.cues.size()>=384)s.cues.erase(s.cues.begin(),s.cues.begin()+3);
    s.cues.insert(s.cues.end(),{static_cast<jint>(++s.cueSeq),key,actor});
}
void publicCue(Room& s,const uint8_t* p,size_t n){
    if(!n)return;
    auto actor=[&](size_t offset){return n>offset?static_cast<int>(p[offset]):-1;};
    switch(p[0]){
    case MSG_START:cue(s,0);break;
    case MSG_NEW_TURN:cue(s,1,actor(1));break;
    case MSG_NEW_PHASE:if(n>=3){switch(p[1]|(p[2]<<8)){
        case 1:cue(s,2,s.turn);break;case 2:cue(s,3,s.turn);break;case 4:cue(s,4,s.turn);break;
        case 8:cue(s,5,s.turn);break;case 256:cue(s,6,s.turn);break;case 512:cue(s,7,s.turn);break;
        default:break;}}break;
    case MSG_SUMMONING:cue(s,8,actor(5));break;
    case MSG_SPSUMMONING:cue(s,9,actor(5));break;
    case MSG_FLIPSUMMONING:cue(s,10,actor(5));break;
    case MSG_CHAINING:cue(s,11,actor(5));break;
    case MSG_CHAINED:cue(s,12);break;
    case MSG_CHAIN_SOLVING:cue(s,13);break;
    case MSG_CHAIN_END:cue(s,14);break;
    case MSG_CHAIN_NEGATED:cue(s,15);break;
    case MSG_DRAW:cue(s,16,actor(1));break;
    case MSG_DAMAGE:cue(s,17,actor(1));break;
    case MSG_RECOVER:cue(s,18,actor(1));break;
    case MSG_PAY_LPCOST:cue(s,19,actor(1));break;
    case MSG_ATTACK:cue(s,20,actor(1));break;
    case MSG_ATTACK_DISABLED:cue(s,21);break;
    case MSG_SET:cue(s,22,actor(5));break;
    case MSG_POS_CHANGE:cue(s,23,actor(5));break;
    case MSG_SHUFFLE_DECK:cue(s,24,actor(1));break;
    case MSG_SHUFFLE_HAND:cue(s,25,actor(1));break;
    case MSG_SHUFFLE_EXTRA:cue(s,26,actor(1));break;
    case MSG_TOSS_COIN:cue(s,27,actor(1));break;
    case MSG_TOSS_DICE:cue(s,28,actor(1));break;
    case MSG_EQUIP:cue(s,29,actor(1));break;
    case MSG_ADD_COUNTER:cue(s,30,actor(3));break;
    case MSG_REMOVE_COUNTER:cue(s,31,actor(3));break;
    case MSG_DAMAGE_STEP_START:cue(s,32);break;
    case MSG_DAMAGE_STEP_END:cue(s,33);break;
    case MSG_WIN:cue(s,34,actor(1));break;
    default:break;
    }
}
void advance(Room& s) {
    for(int step=0;step<20000&&!s.fatal;++step){
        s.status=OCG_DuelProcess(s.duel);
        uint32_t n=0;auto data=static_cast<const uint8_t*>(OCG_DuelGetMessage(s.duel,&n));
        Reader r{data,n};bool retry=false,gotPrompt=false;
        while(r.n){auto size=r.get<uint32_t>();if(!size||size>r.n)throw std::runtime_error("bad core message framing");const auto* p=r.p;
            auto id=p[0];
            publicCue(s,p,size);
            if(id==MSG_NEW_TURN&&size>=2){s.turn=p[1];}
            if(id==MSG_NEW_PHASE&&size>=3){s.phase=p[1]|(p[2]<<8);}
            if(id==MSG_WIN&&size>=2){s.winner=p[1]==255?-1:p[1];}
            if(id==200&&size>=2&&p[1]<s.seats)s.alive&=~(1<<p[1]);
            if(id==MSG_HINT&&size>=11&&p[1]==0xF0&&p[3]<s.seats)s.placeSeat=p[3];
            if(id==MSG_RETRY)retry=true;
            if(isPrompt(id)){if(size<2||p[1]>=s.seats)throw std::runtime_error("invalid core response seat");s.prompt.assign(p,p+size);gotPrompt=true;}
            r.skip(size);
        }
        // MSG_WIN is authoritative even when the FFA core returns CONTINUE.
        if(s.winner>=-1){s.status=OCG_DUEL_STATUS_END;s.prompt.clear();return;}
        if(s.status==OCG_DUEL_STATUS_END){s.prompt.clear();return;}
        if(s.status==OCG_DUEL_STATUS_AWAITING){if(!gotPrompt&&!retry){s.fail("engine waiting on an unsupported message");return;}if(s.prompt.empty()){s.fail("engine retry without prompt");return;}++s.promptSeq;return;}
        if(gotPrompt){s.fail("unexpected core prompt before waiting");return;}
    }
    if(!s.fatal)s.fail("engine processing limit reached");
}
std::vector<Seat> querySeats(Room& s) {
    uint32_t n=0;auto p=static_cast<const uint8_t*>(OCG_DuelQueryField(s.duel,&n));Reader r{p,n};
    r.get<uint32_t>();std::vector<Seat> out(s.seats);
    for(auto& a:out){a.lp=static_cast<int>(r.get<uint32_t>());for(int k=0;k<15;++k)if(r.get<uint8_t>())r.skip(5);
        a.deck=r.get<uint32_t>();a.hand=r.get<uint32_t>();a.grave=r.get<uint32_t>();a.banish=r.get<uint32_t>();a.extra=r.get<uint32_t>();r.get<uint32_t>();}
    return out;
}
Card queryCard(Room& s,unsigned seat,uint32_t loc,unsigned seq){
    OCG_QueryInfo q{QUERY_CODE|QUERY_POSITION|QUERY_ATTACK|QUERY_DEFENSE|QUERY_IS_PUBLIC|QUERY_IS_HIDDEN,static_cast<uint8_t>(seat),loc,seq,0};
    uint32_t n=0;auto p=static_cast<const uint8_t*>(OCG_DuelQuery(s.duel,&n,&q));Card c;if(!p||!n)return c;c.present=true;Reader r{p,n};
    while(r.n){auto z=r.get<uint16_t>();if(z<4||z>r.n)throw std::runtime_error("invalid query TLV");Reader item{r.p,z};auto field=item.get<uint32_t>();
        switch(field){case QUERY_CODE:c.code=item.get<uint32_t>();break;case QUERY_POSITION:c.pos=item.get<uint32_t>();break;case QUERY_ATTACK:c.atk=item.get<int32_t>();break;case QUERY_DEFENSE:c.def=item.get<int32_t>();break;case QUERY_IS_PUBLIC:c.visible=item.get<uint8_t>();break;case QUERY_IS_HIDDEN:c.hidden=item.get<uint8_t>();break;default:break;}r.skip(z);}
    return c;
}
void appendCard(std::vector<jint>& out,Card c,unsigned owner,int viewer,unsigned loc,unsigned seq){
    bool reveal=c.present&&!c.hidden&&(static_cast<int>(owner)==viewer||((loc==LOCATION_MZONE||loc==LOCATION_SZONE||loc==LOCATION_GRAVE||loc==LOCATION_REMOVED||loc==LOCATION_EXTRA||loc==LOCATION_HAND)&&c.visible));
    // Deck and opponent extra deck identities are never disclosed. Only own hand/field, public field and grave/banished cards.
    if(loc==LOCATION_DECK||loc==LOCATION_EXTRA)reveal=false;
    out.insert(out.end(),{static_cast<jint>(owner),static_cast<jint>(loc),static_cast<jint>(seq),c.present?1:0,reveal?c.code:0,c.present?c.pos:0,reveal?c.atk:0,reveal?c.def:0});
}
jintArray ints(JNIEnv* e,const std::vector<jint>& x){auto a=e->NewIntArray(x.size());if(a&&!x.empty())e->SetIntArrayRegion(a,0,x.size(),x.data());return a;}
jbyteArray bytes(JNIEnv* e,const std::vector<uint8_t>& x){auto a=e->NewByteArray(x.size());if(a&&!x.empty())e->SetByteArrayRegion(a,0,x.size(),reinterpret_cast<const jbyte*>(x.data()));return a;}
}
extern "C" {
JNIEXPORT jlong JNICALL Java_io_github_edo9300_edopro_ffa_NativeFfa_create(JNIEnv* e,jclass,jobject source,jint n,jlongArray seed,jobjectArray decks,jobjectArray extras){
    std::lock_guard<std::mutex> lock(mu);try{
        if(n<3||n>4||!source||!seed||e->GetArrayLength(seed)!=4||!decks||!extras||e->GetArrayLength(decks)!=n||e->GetArrayLength(extras)!=n)throw std::runtime_error("invalid room setup");
        auto s=std::make_unique<Room>();s->env=e;s->source=e->NewGlobalRef(source);s->seats=n;s->alive=(1<<n)-1;
        auto cls=e->GetObjectClass(source);s->readCard=e->GetMethodID(cls,"readCard","(I)[J");s->readScript=e->GetMethodID(cls,"readScript","(Ljava/lang/String;)[B");e->DeleteLocalRef(cls);
        if(!s->readCard||!s->readScript)throw std::runtime_error("invalid source");
        OCG_DuelOptions o{};jlong v[4];e->GetLongArrayRegion(seed,0,4,v);for(int k=0;k<4;++k)o.seed[k]=static_cast<uint64_t>(v[k]);
        o.flags=DUEL_MODE_MR5;o.team1={8000,5,1};o.team2={8000,5,1};o.cardReader=card;o.payload1=s.get();o.cardReaderDone=done;o.payload4=s.get();o.scriptReader=script;o.payload2=s.get();o.logHandler=log;o.payload3=s.get();
        if(OCG_CreateDuel(&s->duel,&o)!=OCG_DUEL_CREATION_SUCCESS||!s->duel)throw std::runtime_error("could not create native FFA duel");
        // Load real shared script libraries in the same order as the normal client.
        // Card scripts may use GetID(), aux, constants and summoning helpers.
        for(const char* library:{"constant.lua","utility.lua"}){
            if(!script(s.get(),s->duel,library)||s->fatal)
                throw std::runtime_error(s->error.empty()?std::string("Missing or incompatible Lua library: ")+library:s->error);
        }
        // Never mask a failed bootstrap by creating an incomplete duel.
        const char guard[]="assert(type(GetID)=='function' and type(aux)=='table', 'Lua shared library incomplete')";
        if(!OCG_LoadScript(s->duel,guard,sizeof(guard)-1,"dmgx_bootstrap_check.lua")||s->fatal)
            throw std::runtime_error(s->error.empty()?"Lua bootstrap failed":s->error);
        std::string setup=n==3?"Debug.SetupDuelists(3,0,1,2)":"Debug.SetupDuelists(4,0,1,2,3)";
        if(!OCG_LoadScript(s->duel,setup.data(),setup.size(),"dmgx_setup.lua"))throw std::runtime_error("FFA setup failed");
        for(int i=0;i<n;++i)for(int extra=0;extra<2;++extra){
            auto a=(jintArray)e->GetObjectArrayElement(extra?extras:decks,i);if(!a)throw std::runtime_error("missing deck");auto z=e->GetArrayLength(a);
            if(extra?(z>15):(z<40||z>60)){e->DeleteLocalRef(a);throw std::runtime_error("illegal deck size");}
            std::vector<jint> cards(z);e->GetIntArrayRegion(a,0,z,cards.data());e->DeleteLocalRef(a);
            for(auto id:cards){if(id<=0)throw std::runtime_error("invalid card id");OCG_NewCardInfo c{static_cast<uint8_t>(i),0,static_cast<uint32_t>(id),static_cast<uint8_t>(i),static_cast<uint32_t>(extra?LOCATION_EXTRA:LOCATION_DECK),0,POS_FACEDOWN_DEFENSE};OCG_DuelNewCard(s->duel,&c);if(s->fatal)throw std::runtime_error(s->error);}
        }
        if(s->fatal)throw std::runtime_error(s->error);OCG_StartDuel(s->duel);advance(*s);if(s->fatal)throw std::runtime_error(s->error);
        auto id=nextRoom++;rooms.emplace(id,std::move(s));return id;
    }catch(const std::exception& x){raise(e,x.what());return 0;}
}
JNIEXPORT jintArray JNICALL Java_io_github_edo9300_edopro_ffa_NativeFfa_snapshot(JNIEnv* e,jclass,jlong id,jint viewer){
    std::lock_guard<std::mutex> lock(mu);try{
        auto& s=get(e,id);if(viewer<0||viewer>=static_cast<int>(s.seats))throw std::runtime_error("invalid viewer");
        auto a=querySeats(s);std::vector<jint> out{static_cast<jint>(s.seats),s.turn,s.phase,s.winner,s.alive,s.status,static_cast<jint>(s.promptSeq),s.prompt.empty()?-1:s.prompt[1],s.prompt.empty()?0:s.prompt[0],s.fatal?1:0,s.placeSeat};
        for(auto& p:a)out.insert(out.end(),{p.lp,p.deck,p.hand,p.grave,p.banish,p.extra});
        size_t mark=out.size();out.push_back(0);int count=0;
        for(unsigned p=0;p<s.seats;++p){for(unsigned loc:{LOCATION_MZONE,LOCATION_SZONE,LOCATION_HAND,LOCATION_GRAVE,LOCATION_REMOVED}){
            unsigned lim=loc==LOCATION_MZONE?7:loc==LOCATION_SZONE?8:loc==LOCATION_HAND?a[p].hand:loc==LOCATION_GRAVE?a[p].grave:a[p].banish;
            if(lim>512)throw std::runtime_error("query zone exceeds safety bound");
            if(loc==LOCATION_HAND&&static_cast<int>(p)!=viewer)continue; // disclose counts only
            for(unsigned j=0;j<lim;++j){appendCard(out,queryCard(s,p,loc,j),p,viewer,loc,j);++count;}
        }}out[mark]=count;return ints(e,out);
    }catch(const std::exception& x){raise(e,x.what());return nullptr;}
}
JNIEXPORT jintArray JNICALL Java_io_github_edo9300_edopro_ffa_NativeFfa_cues(JNIEnv* e,jclass,jlong id){
    std::lock_guard<std::mutex> lock(mu);try{return ints(e,get(e,id).cues);}catch(const std::exception& x){raise(e,x.what());return nullptr;}
}
JNIEXPORT jbyteArray JNICALL Java_io_github_edo9300_edopro_ffa_NativeFfa_prompt(JNIEnv* e,jclass,jlong id,jint viewer){
    std::lock_guard<std::mutex> lock(mu);try{auto& s=get(e,id);return bytes(e,!s.prompt.empty()&&s.prompt[1]==viewer?s.prompt:std::vector<uint8_t>{});}catch(const std::exception& x){raise(e,x.what());return nullptr;}
}
JNIEXPORT void JNICALL Java_io_github_edo9300_edopro_ffa_NativeFfa_respond(JNIEnv* e,jclass,jlong id,jint seat,jint seq,jbyteArray payload){
    std::lock_guard<std::mutex> lock(mu);try{auto& s=get(e,id);if(s.fatal||!payload||s.status!=OCG_DUEL_STATUS_AWAITING||s.prompt.empty()||s.prompt[1]!=seat||static_cast<unsigned>(seq)!=s.promptSeq)throw std::runtime_error("stale or unauthorized response");
        auto n=e->GetArrayLength(payload);if(n<1||n>4096)throw std::runtime_error("response length");std::vector<jbyte> b(n);e->GetByteArrayRegion(payload,0,n,b.data());OCG_DuelSetResponse(s.duel,b.data(),n);s.placeSeat=-1;advance(s);if(s.fatal)throw std::runtime_error(s.error);
    }catch(const std::exception& x){raise(e,x.what());}
}
#if !defined(__ANDROID__)
// Host-only fixture probe. Never expose material identities over the room protocol.
JNIEXPORT jintArray JNICALL Java_io_github_edo9300_edopro_ffa_FfaExtraDeckTest_overlayCodes(JNIEnv* e,jclass,jlong id,jint seat,jint boss){
    std::lock_guard<std::mutex> lock(mu);try{
        auto& s=get(e,id);
        if(seat<0||seat>=static_cast<int>(s.seats))throw std::runtime_error("invalid probe seat");
        for(unsigned seq=0;seq<7;++seq){
            auto c=queryCard(s,seat,LOCATION_MZONE,seq);
            if(!c.present||c.code!=boss)continue;
            OCG_QueryInfo q{QUERY_OVERLAY_CARD,static_cast<uint8_t>(seat),LOCATION_MZONE,seq,0};
            uint32_t n=0;auto data=static_cast<const uint8_t*>(OCG_DuelQuery(s.duel,&n,&q));Reader r{data,n};
            while(r.n){
                auto z=r.get<uint16_t>();if(z<4||z>r.n)throw std::runtime_error("invalid overlay TLV");
                Reader item{r.p,z};auto field=item.get<uint32_t>();
                if(field==QUERY_OVERLAY_CARD){
                    auto count=item.get<uint32_t>();if(count>64||item.n!=count*4)throw std::runtime_error("invalid overlay count");
                    std::vector<jint> codes;for(unsigned k=0;k<count;++k)codes.push_back(static_cast<jint>(item.get<uint32_t>()));return ints(e,codes);
                }
                r.skip(z);
            }
            return ints(e,{});
        }
        throw std::runtime_error("probe boss not in monster zone");
    }catch(const std::exception& x){raise(e,x.what());return nullptr;}
}
#endif
JNIEXPORT jstring JNICALL Java_io_github_edo9300_edopro_ffa_NativeFfa_error(JNIEnv* e,jclass,jlong id){
    std::lock_guard<std::mutex> lock(mu);try{return e->NewStringUTF(get(e,id).error.c_str());}catch(const std::exception& x){raise(e,x.what());return nullptr;}
}
JNIEXPORT void JNICALL Java_io_github_edo9300_edopro_ffa_NativeFfa_close(JNIEnv* e,jclass,jlong id){
    std::lock_guard<std::mutex> lock(mu);auto it=rooms.find(id);if(it!=rooms.end()){it->second->env=e;rooms.erase(it);}
}
}

