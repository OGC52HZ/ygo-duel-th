#!/usr/bin/env python3
"""Optional perspective/phase voice routing for pinned EDOPro. No media included."""
import pathlib
import sys

HEADER = r'''// DMGX optional event voices; independent C++17 routing.
#pragma once
#include <cstdint>
namespace ygo::dmgx_voice {
enum class Event : std::uint8_t {
    None, GenericTurn, GenericPhase, TurnMine, TurnOpponent,
    Draw, Standby, Main1, Battle, Main2, End, Win, Lose
};
constexpr bool HasPerspective(bool replay, bool single, std::uint8_t type,
                              int team1, int team2) {
    // Ordinary one-v-one and local single-player/test: LocalPlayer() identifies self.
    // Tag/relay, replay and spectator need explicit per-seat routing, not team-as-self.
    return !replay && type < 7 && (single || (team1 == 1 && team2 == 1));
}
constexpr Event Turn(bool perspective, std::uint8_t local_player) {
    return !perspective || local_player > 1 ? Event::GenericTurn
         : local_player == 0 ? Event::TurnMine : Event::TurnOpponent;
}
constexpr Event Phase(std::uint16_t phase, bool perspective, std::uint8_t local_turn) {
    switch(phase) {
        case 0x01: return Event::Draw;
        case 0x02: return Event::Standby;
        case 0x04: return Event::Main1;
        case 0x08: return Event::Battle; // Battle start only; no repeated sub-step voice
        case 0x100: return Event::Main2;
        case 0x200: return perspective && local_turn == 0 ? Event::End : Event::GenericPhase;
        default: return Event::GenericPhase;
    }
}
constexpr Event Result(bool perspective, std::uint8_t local_winner,
                       bool already_announced, bool catchup) {
    return !perspective || already_announced || catchup || local_winner > 1
         ? Event::None : local_winner == 0 ? Event::Win : Event::Lose;
}
} // namespace ygo::dmgx_voice
'''
def replace_once(text, old, new, label):
    if text.count(old) != 1:
        raise RuntimeError(f"{label}: expected one source anchor, found {text.count(old)}")
    return text.replace(old, new, 1)

def main():
    root = pathlib.Path(sys.argv[1] if len(sys.argv)>1 else "upstream")
    client = root/"deps"/"edopro" if (root/"deps"/"edopro"/"gframe").is_dir() else root
    p = client/"gframe"
    files = {k:(p/k).read_text() for k in ("sound_manager.h","sound_manager.cpp","game.h","duelclient.cpp","game.cpp")}
    if (p/"dmgx_voice_routing.h").exists():
        raise RuntimeError("voice routing already applied")
    def edit(k, old, new): files[k]=replace_once(files[k],old,new,k)
    edit("sound_manager.h", "\t\tCHAT,\n\t\tSFX_TOTAL_SIZE",
         "\t\tCHAT,\n\t\tVOICE_TURN_MINE,\n\t\tVOICE_TURN_OPPONENT,\n\t\tVOICE_DP,\n\t\tVOICE_SP,\n\t\tVOICE_M1,\n\t\tVOICE_BP,\n\t\tVOICE_M2,\n\t\tVOICE_EP,\n\t\tVOICE_WIN,\n\t\tVOICE_LOSE,\n\t\tSFX_TOTAL_SIZE")
    edit("sound_manager.h", "void PlaySoundEffect(SFX sound);",
         "bool HasSoundEffect(SFX sound) const;\n\tvoid PlaySoundEffect(SFX sound, SFX fallback = SFX_TOTAL_SIZE);")
    edit("sound_manager.cpp", '{CHAT, EPRO_TEXT("./sound/chatmessage.{}"sv)}',
        '''{CHAT, EPRO_TEXT("./sound/chatmessage.{}"sv)},
        {VOICE_TURN_MINE, EPRO_TEXT("./sound/turn_mine.{}"sv)},
        {VOICE_TURN_OPPONENT, EPRO_TEXT("./sound/opponent_turn.{}"sv)},
        {VOICE_DP, EPRO_TEXT("./sound/phase_dp.{}"sv)},
        {VOICE_SP, EPRO_TEXT("./sound/phase_sp.{}"sv)},
        {VOICE_M1, EPRO_TEXT("./sound/phase_m1.{}"sv)},
        {VOICE_BP, EPRO_TEXT("./sound/phase_bp.{}"sv)},
        {VOICE_M2, EPRO_TEXT("./sound/phase_m2.{}"sv)},
        {VOICE_EP, EPRO_TEXT("./sound/phase_ep.{}"sv)},
        {VOICE_WIN, EPRO_TEXT("./sound/voice_win.{}"sv)},
        {VOICE_LOSE, EPRO_TEXT("./sound/voice_lose.{}"sv)}''')
    edit("sound_manager.cpp", '''void SoundManager::PlaySoundEffect(SFX sound) {
\tif(!IsUsable())
\t\treturn;
\tif(!soundsEnabled) return;
\tif(sound >= SFX::SFX_TOTAL_SIZE) return;
\tconst auto& soundfile = SFXList[sound];
\tif(soundfile.empty()) return;
\tmixer->PlaySound(soundfile);
}''', '''bool SoundManager::HasSoundEffect(SFX sound) const {
\treturn sound < SFX::SFX_TOTAL_SIZE && !SFXList[sound].empty();
}
void SoundManager::PlaySoundEffect(SFX sound, SFX fallback) {
\tif(!IsUsable() || !soundsEnabled) return;
\tif(HasSoundEffect(sound) && mixer->PlaySound(SFXList[sound])) return;
\tif(fallback != sound && HasSoundEffect(fallback))
\t\tmixer->PlaySound(SFXList[fallback]);
}''')
    edit("game.h", "\tint turn;\n\tuint8_t curMsg;",
         "\tint turn;\n\tuint8_t voice_turn_player{0xff};\n\tbool voice_result_announced{false};\n\tuint8_t curMsg;")
    edit("duelclient.cpp", '#include "duelclient.h"', '#include "duelclient.h"\n#include "dmgx_voice_routing.h"')
    edit("duelclient.cpp", '''inline void Play(SoundManager::SFX sound) {
\tif(!mainGame->dInfo.isCatchingUp)
\t\tgSoundManager->PlaySoundEffect(sound);
}''','''inline void Play(SoundManager::SFX sound, SoundManager::SFX fallback = SoundManager::SFX_TOTAL_SIZE) {
\tif(!mainGame->dInfo.isCatchingUp)
\t\tgSoundManager->PlaySoundEffect(sound, fallback);
}
inline bool VoicePerspective() {
\tconst auto& d = mainGame->dInfo;
\treturn dmgx_voice::HasPerspective(d.isReplay, d.isSingleMode, d.player_type, d.team1, d.team2);
}
inline void PlayVoiceEvent(dmgx_voice::Event event) {
\tusing V = dmgx_voice::Event;
\tusing S = SoundManager::SFX;
\tswitch(event) {
\tcase V::None: break;
\tcase V::GenericTurn: Play(S::NEXT_TURN); break;
\tcase V::GenericPhase: Play(S::PHASE); break;
\tcase V::TurnMine: Play(S::VOICE_TURN_MINE, S::NEXT_TURN); break;
\tcase V::TurnOpponent: Play(S::VOICE_TURN_OPPONENT, S::NEXT_TURN); break;
\tcase V::Draw: Play(S::VOICE_DP, S::PHASE); break;
\tcase V::Standby: Play(S::VOICE_SP, S::PHASE); break;
\tcase V::Main1: Play(S::VOICE_M1, S::PHASE); break;
\tcase V::Battle: Play(S::VOICE_BP, S::PHASE); break;
\tcase V::Main2: Play(S::VOICE_M2, S::PHASE); break;
\tcase V::End: Play(S::VOICE_EP, S::PHASE); break;
\tcase V::Win:
\t\tif(gSoundManager->HasSoundEffect(S::VOICE_WIN)) gSoundManager->StopMusic();
\t\tPlay(S::VOICE_WIN); break;
\tcase V::Lose:
\t\tif(gSoundManager->HasSoundEffect(S::VOICE_LOSE)) gSoundManager->StopMusic();
\t\tPlay(S::VOICE_LOSE); break;
\t}
}''')
    edit("duelclient.cpp", "\t\tmainGame->dInfo.turn = 0;\n\t\tmainGame->dInfo.is_shuffling = false;",
         "\t\tmainGame->dInfo.turn = 0;\n\t\tmainGame->dInfo.voice_turn_player = 0xff;\n\t\tmainGame->dInfo.voice_result_announced = false;\n\t\tmainGame->dInfo.is_shuffling = false;")
    edit("duelclient.cpp", '''\tcase MSG_NEW_TURN: {
\t\tPlay(SoundManager::SFX::NEXT_TURN);
\t\t/*const auto player = */mainGame->LocalPlayer(BufferIO::Read<uint8_t>(pbuf));''','''\tcase MSG_NEW_TURN: {
\t\tconst auto raw_player = BufferIO::Read<uint8_t>(pbuf);
\t\tconst auto local_player = raw_player < 2 ? mainGame->LocalPlayer(raw_player) : uint8_t{0xff};
\t\tmainGame->dInfo.voice_turn_player = local_player;
\t\tPlayVoiceEvent(dmgx_voice::Turn(VoicePerspective(), local_player));''')
    edit("duelclient.cpp", '''\tcase MSG_NEW_PHASE: {
\t\tPlay(SoundManager::SFX::PHASE);
\t\tconst auto phase = BufferIO::Read<uint16_t>(pbuf);''','''\tcase MSG_NEW_PHASE: {
\t\tconst auto phase = BufferIO::Read<uint16_t>(pbuf);
\t\tPlayVoiceEvent(dmgx_voice::Phase(phase, VoicePerspective(), mainGame->dInfo.voice_turn_player));''')
    edit("duelclient.cpp", '''\t\tuint8_t player = BufferIO::Read<uint8_t>(pbuf);
\t\tuint8_t type = BufferIO::Read<uint8_t>(pbuf);
\t\tstd::unique_lock<epro::mutex> lock(mainGame->gMutex);
\t\tmainGame->showcarddif = 110;''','''\t\tuint8_t player = BufferIO::Read<uint8_t>(pbuf);
\t\tuint8_t type = BufferIO::Read<uint8_t>(pbuf);
\t\tstd::unique_lock<epro::mutex> lock(mainGame->gMutex);
\t\tconst auto local_winner = player < 2 ? mainGame->LocalPlayer(player) : uint8_t{0xff};
\t\tauto& info = mainGame->dInfo;
\t\tPlayVoiceEvent(dmgx_voice::Result(VoicePerspective(), local_winner, info.voice_result_announced, info.isCatchingUp));
\t\tinfo.voice_result_announced = true;
\t\tmainGame->showcarddif = 110;''')
    edit("game.cpp", '''\t\t\tif (showcardcode == 1 || showcardcode == 3)
\t\t\t\tgSoundManager->PlayBGM(SoundManager::BGM::WIN, gGameConfig->loopMusic);
\t\t\telse if (showcardcode == 2)
\t\t\t\tgSoundManager->PlayBGM(SoundManager::BGM::LOSE, gGameConfig->loopMusic);''','''\t\t\tif (showcardcode == 1) {
\t\t\t\tif(!gSoundManager->HasSoundEffect(SoundManager::SFX::VOICE_WIN))
\t\t\t\t\tgSoundManager->PlayBGM(SoundManager::BGM::WIN, gGameConfig->loopMusic);
\t\t\t}
\t\t\telse if (showcardcode == 2) {
\t\t\t\tif(!gSoundManager->HasSoundEffect(SoundManager::SFX::VOICE_LOSE))
\t\t\t\t\tgSoundManager->PlayBGM(SoundManager::BGM::LOSE, gGameConfig->loopMusic);
\t\t\t}
\t\t\telse if (showcardcode == 3) { /* Draw: no false victory music/voice. */ }''')
    # Validate every anchor first; only then write.
    for k, text in files.items(): (p/k).write_text(text)
    (p/"dmgx_voice_routing.h").write_text(HEADER)
    print("DMGX optional voice routing applied to",client)

if __name__ == "__main__":
    main()
