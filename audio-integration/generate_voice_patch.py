#!/usr/bin/env python3
# Generate the additive client-only voice patch against precisely the pinned source.
import csv, difflib, pathlib, sys
from routes import ROUTES, PHASES, SPECIAL
src=pathlib.Path(sys.argv[1])
out=pathlib.Path(sys.argv[2]);out.mkdir(exist_ok=True,parents=True)
orig={n:(src/'gframe'/n).read_text() for n in ['duelclient.cpp','sound_manager.h','sound_manager.cpp']}
new=dict(orig)
def replace(n,a,b):
    if new[n].count(a)!=1: raise ValueError((n,a,new[n].count(a)))
    new[n]=new[n].replace(a,b,1)
def case_edit(msg,a,b):
    n='duelclient.cpp'; s=new[n]
    st=s.index('\tcase MSG_'+msg+': {',s.index('int DuelClient::ClientAnalyze('))
    try:end=s.index('\n\tcase MSG_',st+1)
    except ValueError:end=len(s)
    block=s[st:end]
    if block.count(a)!=1:raise ValueError((msg,a,block.count(a)))
    new[n]=s[:st]+block.replace(a,b,1)+s[end:]
# Named audio events are checked only against fixed, compiled-in names. No code/data access.
replace('sound_manager.h','\tvoid RefreshChantsList();','\tvoid RefreshChantsList();\n\tbool PlayVoiceEvent(const char* key, int side = -1);')
replace('sound_manager.cpp','void SoundManager::PlaySoundEffect(SFX sound) {','''bool SoundManager::PlayVoiceEvent(const char* key, int side) {
    if(!IsUsable() || !soundsEnabled || !key || !*key) return false;
    // Fixed ASCII keys, never card names or user-controlled paths.
    const std::string name(key);
    if(name.find_first_not_of("abcdefghijklmnopqrstuvwxyz0123456789_") != std::string::npos) return false;
    try {
        const auto play = [&](const std::string& stem) {
            for(const auto& ext : mixer->GetSupportedSoundExtensions()) {
                const auto path = epro::format(EPRO_TEXT("{}{}.{}"), Utils::ToPathString("./sound/voice/"), Utils::ToPathString(stem), ext);
                if(Utils::FileExists(path) && mixer->PlaySound(Utils::ToUTF8IfNeeded(path))) return true;
            }
            return false;
        };
        if(side >= 0 && side < 2 && play(std::string(side == 0 ? "self/" : "opponent/") + name)) return true;
        return play(name);
    } catch(...) {
        // A missing/broken optional clip must never abort a duel.
        return false;
    }
}
void SoundManager::PlaySoundEffect(SFX sound) {''')
# Route side variants to the currently displayed local perspective using the existing LocalPlayer.
# The hook is non-consuming: no BufferIO reads, no changed response bytes.
route_cases='\n'.join(f'    case MSG_{m}: return {{"{k}", {o}}};' for m,k,o in ROUTES)
phase_cases='\n'.join(f'    case PHASE_{m}: return "{k}";' for m,k in PHASES)
header='''// SPDX-License-Identifier: AGPL-3.0-or-later
// DM + GX optional cues: included after the client's original protocol constants.
#pragma once
namespace dmgx_voice {
struct Cue { const char* key; int controllerOffset; };
inline Cue route(unsigned message) {
    switch(message) {
''' + route_cases + '''
    default: return {nullptr,-1};
    }
}
inline const char* phase(unsigned id) {
    switch(id) {
''' + phase_cases + '''
    default: return nullptr;
    }
}
inline int controller(Cue cue, const uint8_t* data, uint32_t length) {
    return cue.controllerOffset >= 0 && data && static_cast<uint32_t>(cue.controllerOffset) < length
        && data[cue.controllerOffset] < 2 ? data[cue.controllerOffset] : -1;
}
}
'''
(out/'voice_routes.h').write_text(header)
# Place include adjacent to existing audio wrapper so constants are already available.
# namespace is already ygo here; header is intentionally included there.
replace('duelclient.cpp','inline void Play(SoundManager::SFX sound) {','''#include "dmgx_voice_routes.h"
inline bool PlayDMGXVoice(const char* key, int side = -1) {
    return key && !mainGame->dInfo.isCatchingUp && gSoundManager && gSoundManager->PlayVoiceEvent(key, side);
}
inline void Play(SoundManager::SFX sound) {''')
replace('duelclient.cpp','\tswitch(curMsg) {\n\tcase MSG_RETRY:', '''    // All cues are optional and do not alter original protocol parsing or game state.
    static int voiceTurn = -1;
    bool voicePlayed = false;
    const auto localSide = [&](int side) { return side < 0 || side > 1 ? -1 : static_cast<int>(mainGame->LocalPlayer(side)); };
    const auto cue = dmgx_voice::route(curMsg);
    const int voiceSide = localSide(dmgx_voice::controller(cue, pbuf, len));
    const auto routeVoice = [&] { return PlayDMGXVoice(cue.key, voiceSide); };
    if(curMsg == MSG_START) voiceTurn = -1;
    if(curMsg == MSG_NEW_TURN && len >= 1) {
        voiceTurn = pbuf[0] < 2 ? pbuf[0] : -1;
        const int side = localSide(voiceTurn);
        if(side >= 0) voicePlayed = PlayDMGXVoice(side == 0 ? "nextturn" : "opponent_turn");
    } else if(curMsg == MSG_NEW_PHASE && len >= 2) {
        const unsigned phase = unsigned(pbuf[0]) | (unsigned(pbuf[1]) << 8);
        voicePlayed = PlayDMGXVoice(dmgx_voice::phase(phase), localSide(voiceTurn));
    } else if(curMsg == MSG_WIN && len >= 1) {
        const int side = localSide(pbuf[0]);
        voicePlayed = PlayDMGXVoice(side < 0 ? "duel_draw" : side == 0 ? "duel_win" : "duel_lose");
    } else if(curMsg != MSG_SUMMONING && curMsg != MSG_SPSUMMONING && curMsg != MSG_FLIPSUMMONING &&
              curMsg != MSG_CHAINING && curMsg != MSG_ATTACK) {
        voicePlayed = routeVoice();
    }
\tswitch(curMsg) {
\tcase MSG_RETRY:''')
# Standard sounds are fallback only, but card-specific chants retain precedence.
import re
s=new['duelclient.cpp']; st=s.index('int DuelClient::ClientAnalyze('); end=s.index('\nvoid DuelClient::',st) if '\nvoid DuelClient::' in s[st:] else len(s)
body=s[st:end]
# only replace in ClientAnalyze up to its last case
body=re.sub(r'(?m)^(\s*)Play\(SoundManager::SFX::([A-Z_]+)\);',r'\1if(!voicePlayed) Play(SoundManager::SFX::\2);',body)
new['duelclient.cpp']=s[:st]+body+s[end:]
for msg,old in [
 ('SUMMONING','if(!PlayChant(SoundManager::CHANT::SUMMON, code))'),
 ('SPSUMMONING','if(!code || !PlayChant(SoundManager::CHANT::SUMMON, code))'),
 ('FLIPSUMMONING','if(!PlayChant(SoundManager::CHANT::SUMMON, code))'),
 ('CHAINING','if (!PlayChant(SoundManager::CHANT::ACTIVATE, code))')]:
    case_edit(msg,old,old[:-1]+' && !routeVoice())' if msg!='SPSUMMONING' else 'if((!code || !PlayChant(SoundManager::CHANT::SUMMON, code)) && !routeVoice())')
# Replace attack's original cue/SFX at the point where target information is available.
case_edit('ATTACK','''\t\tif(!PlayChant(SoundManager::CHANT::ATTACK, mainGame->dField.attacker->code))
\t\t\tif(!voicePlayed) Play(SoundManager::SFX::ATTACK);
\t\tif(mainGame->dInfo.isCatchingUp)
\t\t\treturn true;
\t\tCoreUtils::loc_info info2 = CoreUtils::ReadLocInfo(pbuf, mainGame->dInfo.compat_mode);
\t\tconst bool is_direct = info2.location == 0;''','''        if(mainGame->dInfo.isCatchingUp)
            return true;
        CoreUtils::loc_info info2 = CoreUtils::ReadLocInfo(pbuf, mainGame->dInfo.compat_mode);
        const bool is_direct = info2.location == 0;
        if(!PlayChant(SoundManager::CHANT::ATTACK, mainGame->dField.attacker->code) &&
           !(is_direct && PlayDMGXVoice("direct_attack", info1.controler)) && !routeVoice())
            Play(SoundManager::SFX::ATTACK);''')
case_edit('MOVE','''\t\tif (previous.location != current.location) {
\t\t\tif (reason & REASON_DESTROY)
\t\t\t\tif(!voicePlayed) Play(SoundManager::SFX::DESTROYED);
\t\t\telse if (current.location & LOCATION_REMOVED)
\t\t\t\tif(!voicePlayed) Play(SoundManager::SFX::BANISHED);
\t\t}''','''        if (previous.location != current.location) {
            if (reason & REASON_DESTROY) {
                if(!PlayDMGXVoice("destroy_card", previous.controler)) Play(SoundManager::SFX::DESTROYED);
            } else if (current.location & LOCATION_REMOVED) {
                if(!PlayDMGXVoice("banish_card", current.controler)) Play(SoundManager::SFX::BANISHED);
            } else if(current.location & LOCATION_OVERLAY) PlayDMGXVoice("attach_material", current.controler);
            else if(current.location == LOCATION_GRAVE) PlayDMGXVoice("send_to_grave", current.controler);
            else if(current.location == LOCATION_HAND && previous.location != LOCATION_DECK) PlayDMGXVoice("return_to_hand", current.controler);
            else if(current.location == LOCATION_DECK && previous.location) PlayDMGXVoice("return_to_deck", current.controler);
        }''')
# Avoid dangling-else by using a single statement (do/while) rather than a nested if.
new['duelclient.cpp']=new['duelclient.cpp'].replace('if(!voicePlayed) Play(SoundManager::SFX::','if(!voicePlayed) Play(SoundManager::SFX::') # reviewed below
# Reconstruct explicit braces around all fallback statements to avoid dangling else.
new['duelclient.cpp']=re.sub(r'if\(!voicePlayed\) Play\(SoundManager::SFX::([A-Z_]+)\);',r'{ if(!voicePlayed) Play(SoundManager::SFX::\1); }',new['duelclient.cpp'])
diff=''
for f in orig:diff+=''.join(difflib.unified_diff(orig[f].splitlines(True),new[f].splitlines(True),fromfile='a/gframe/'+f,tofile='b/gframe/'+f))
diff+=''.join(difflib.unified_diff([],header.splitlines(True),fromfile='/dev/null',tofile='b/gframe/dmgx_voice_routes.h'))
(out/'voice-events.patch').write_text(diff)
with (out/'VOICE_EVENT_MAP.csv').open('w',encoding='utf-8-sig',newline='') as f:
    writer=csv.writer(f);writer.writerow(['event','side','filepath','trigger'])
    def emit(k,s,t):
        writer.writerow([k,'any','sound/voice/'+k+'.wav',t])
        if s:
            for side in ['self','opponent']:writer.writerow([k,side,'sound/voice/'+side+'/'+k+'.wav',t])
    for m,k,o in ROUTES:emit(k,o>=0,'MSG_'+m)
    for m,k in PHASES:emit(k,True,'MSG_NEW_PHASE / PHASE_'+m)
    for k,s in SPECIAL:emit(k,s,'Parsed event')
print('Generated patch and voice map')
