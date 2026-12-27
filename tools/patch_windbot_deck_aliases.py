#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Fix stock WindBot deck filename aliases for cross-engine selection.

Pinned client uses AI_<display deck id> for its cross-engine override; the
pinned WindBot executor attributes specify eight names that differ. Lucky's
AI_Test is generic user-deck engine metadata, not a packaged stock deck.
No protocol, network operations, YDK decoder, or private deck data changed.
"""
import argparse
from pathlib import Path

HEADER=r'''#pragma once
#include <string>
#include <string_view>

namespace ygo {
namespace gto_windbot {
inline std::wstring ResolveStockDeckFile(std::wstring_view deck) {
    // Correspond exactly to ProjectIgnis/windbot bffe6b62679c8b2fafea8f59740e03a132517da4
    // DeckAttribute(name, file) exceptions to the original AI_<name> rule.
    if (deck == L"Blue-Eyes") return L"AI_BlueEyes";
    if (deck == L"Level VIII") return L"AI_Level8";
    if (deck == L"Lucky") return L"AI_Test"; // generic engine requires selected user deck
    if (deck == L"MathMech") return L"AI_Mathmech";
    if (deck == L"Rank V") return L"AI_Rank5";
    if (deck == L"TimeThief") return L"AI_Timethief";
    if (deck == L"Toadally Awesome") return L"AI_ToadallyAwesome";
    if (deck == L"Zexal Weapons") return L"AI_ZexalWeapons";
    return std::wstring(L"AI_") + std::wstring(deck);
}
} // namespace gto_windbot
} // namespace ygo
'''
def apply(root):
    client=root/'deps'/'edopro' if (root/'deps'/'edopro'/'gframe').is_dir() else root
    frame=client/'gframe'; game=frame/'game.cpp'; header=frame/'gto_windbot_deck_file.h'
    assert not header.exists(), 'patch already applied'
    text=game.read_text(encoding='utf-8')
    inc='#include "game.h"'
    old='bot.deckfile = epro::format(L"AI_{}", bot.deck);'
    assert text.count(inc)==1 and text.count(old)==1, 'pinned client anchor mismatch'
    updated=text.replace(inc,inc+'\n#include "gto_windbot_deck_file.h"').replace(
        old,'bot.deckfile = gto_windbot::ResolveStockDeckFile(bot.deck);')
    header.write_text(HEADER,encoding='utf-8')
    game.write_text(updated,encoding='utf-8')
    print('Resolved exact WindBot stock deck aliases; unrelated deck names unchanged')
def main():
    p=argparse.ArgumentParser();p.add_argument('upstream',type=Path);a=p.parse_args()
    apply(a.upstream)
if __name__=='__main__':main()
