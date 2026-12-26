#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Extract unchanged original EDOPro DeckManager methods for a synthetic host test."""
import argparse, hashlib, pathlib, subprocess

PIN = "a56b9bbb4b28ead5b69f2faf0040d35f9314982a"
FILES = {
"deck_manager.cpp":"80034e77b93ece12eeb59ae638abe39108e367c3162206c0fe81f2b64e0a308c",
"deck.h":"1da506b52013155a816ad31ed2fe60f5adba16ed909920944b884534c3914239",
"deck_manager.h":"dd64267179239f9e95dfacda0bfa0bfb519a7e9da491f797efcfe4e1097ed865",
"data_manager.h":"72faca060ca701729afa5d3bccf71f65fbdf1fc8538016f259b351c9dd20cdb1",
"network.h":"9c2e82d31d61b7a012fa356d7ccb1236afd2d15abd6bd72622a21a534d783ce7",
"netserver.cpp":"da6f159cbd050ffcb9b2cf9a5c2c7ff1e8c8c136596b0de186e7df7ad44a1607",
}
def excerpt(src,start,end):
    assert src.count(start)==1 and src.count(end)==1, (start,end)
    a=src.index(start); b=src.index(end,a)
    return src[a:b]

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--client",required=True,type=pathlib.Path)
    p.add_argument("--out",required=True,type=pathlib.Path)
    a=p.parse_args()
    assert subprocess.check_output(["git","-C",str(a.client),"rev-parse","HEAD"],text=True).strip()==PIN
    src={}
    for f,expected in FILES.items():
        b=subprocess.check_output(["git","-C",str(a.client),"show",f"HEAD:gframe/{f}"])
        assert hashlib.sha256(b).hexdigest()==expected,f
        src[f]=b.decode()
        print(f,expected)
    a.out.mkdir()
    headers=excerpt(src["data_manager.h"],"#define SCOPE_OCG ","struct OCG_CardData;")
    headers+="\nnamespace ygo {\n"
    headers+=excerpt(src["data_manager.h"],"struct CardDataC {","struct CardString {")
    headers+=excerpt(src["network.h"],"struct DeckSizes {","struct HostInfo {")
    headers+=excerpt(src["network.h"],"enum ERROR_TYPE : uint8_t {","struct JoinError {")
    headers+=excerpt(src["deck_manager.h"],"using banlist_content_t =","class DeckManager {")
    headers+="}\n"
    methods=excerpt(src["deck_manager.cpp"],"const CardDataC* DeckManager::GetDummyOrMappedCardData","bool DeckManager::LoadLFListSingle")
    methods+=excerpt(src["deck_manager.cpp"],"int DeckManager::TypeCount","static bool LoadCardList")
    methods+=excerpt(src["deck_manager.cpp"],"uint32_t DeckManager::LoadDeck(Deck& deck","bool DeckManager::SaveDeck(epro::path_stringview name, const Deck& deck)")
    methods+=excerpt(src["netserver.cpp"],"bool operator==(const DeckSizes::Sizes& limits","std::unordered_map<bufferevent*, DuelPlayer> NetServer::users;")
    for name,data in [("deck_types.inc",headers),("deck_methods.inc",methods),("deck.h",src["deck.h"])]:
        b=data.encode(); (a.out/name).write_bytes(b); print(name,hashlib.sha256(b).hexdigest())
if __name__=="__main__": main()

