#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Android fork display identity only; preserve original version/protocol and upstream credits."""
import argparse
import hashlib
from pathlib import Path

def one(text,old,new):
    if text.count(old)!=1:raise ValueError(f"Unexpected branding anchor: {old!r}")
    return text.replace(old,new,1)

def patch(root):
    src=root/"deps/edopro/gframe"
    config=src/"config.h"; game=src/"game.cpp"; gui=src/"utils_gui.cpp"
    before=config.read_text(encoding="utf8")
    old=next(x for x in before.splitlines() if x.startswith("#define EDOPRO_VERSION_STRING "))
    assert 'Project Ignis: EDOPro | ' in old and 'EDOPRO_VERSION_MAJOR' in old
    protocol=[line for line in before.splitlines() if line.startswith(("#define CLIENT_VERSION ","#define GET_","#define EXPAND_VERSION(","#define EDOPRO_VERSION_MAJOR ","#define EDOPRO_VERSION_MINOR ","#define EDOPRO_VERSION_PATCH ","#define EDOPRO_VERSION_STRING_DEBUG "))]
    assert len(protocol)==10,protocol
    updated=one(before,old,'#define EDOPRO_VERSION_STRING L"GTO DUEL V27"')
    assert [line for line in updated.splitlines() if line.startswith(("#define CLIENT_VERSION ","#define GET_","#define EXPAND_VERSION(","#define EDOPRO_VERSION_MAJOR ","#define EDOPRO_VERSION_MINOR ","#define EDOPRO_VERSION_PATCH ","#define EDOPRO_VERSION_STRING_DEBUG "))]==protocol
    original_about=game.read_text(encoding="utf8")
    changed_about=one(original_about,'L"Project Ignis: EDOPro\\n"','L"GTO DUEL V27 (unofficial fork)\\n"\n                                            L"Based on Project Ignis: EDOPro. Upstream credits below.\\n"')
    # No existing author, copyright, trademark, license or acknowledgement is removed.
    for text in ["Copyright (C) 2020-2026 Edoardo Lolletti","GNU AGPLv3","LogicalNonsense","Yu-Gi-Oh! is a trademark","not affiliated with or endorsed"]:
        assert text in original_about and text in changed_about
    original_gui=gui.read_text(encoding="utf8")
    changed_gui=one(original_gui,'params.WindowCaption = EPRO_TEXT("Project Ignis: EDOPro");','params.WindowCaption = EPRO_TEXT("GTO DUEL V27");')
    changed_gui=one(changed_gui,'device->setWindowCaption(L"Project Ignis: EDOPro");','device->setWindowCaption(L"GTO DUEL V27");')
    for path,text in ((config,updated),(game,changed_about),(gui,changed_gui)):
        path.write_text(text,encoding="utf8")
    print("PASS GTO native display and unofficial-fork About identity; original upstream credits and protocol macros retained")
    print("Version/protocol definition SHA256",hashlib.sha256(("\n".join(protocol)+"\n").encode()).hexdigest())

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("upstream",type=Path);patch(p.parse_args().upstream)
