#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Actual pinned-source cross-engine stock deck alias regression, host-only."""
import argparse
import collections
import json
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile
import sys

def main():
    p=argparse.ArgumentParser()
    p.add_argument('--windbot',type=Path,required=True)
    p.add_argument('--client',type=Path,required=True)
    p.add_argument('--private-base',type=Path)
    a=p.parse_args()
    assert subprocess.check_output(['git','-C',str(a.windbot),'rev-parse','HEAD'],text=True).strip()=='bffe6b62679c8b2fafea8f59740e03a132517da4'
    refs={}
    for f in sorted((a.windbot/'Game/AI/Decks').glob('*.cs')):
        for name,stem in re.findall(r'\[Deck\("([^"\n]+)",\s*"([^"\n]+)"',f.read_text(encoding='utf-8-sig')):
            assert name not in refs
            refs[name]=stem
    assert len(refs)==66
    aliases={k:v for k,v in refs.items() if v!='AI_'+k}
    assert len(aliases)==8 and aliases['Lucky']=='AI_Test'
    original=a.client/'gframe/game.cpp'
    assert subprocess.check_output(['git','hash-object',str(original)],text=True).strip()=='05492f287e8df19e1720e5a854f69451caf1022f'
    with tempfile.TemporaryDirectory() as t:
        root=Path(t);frame=root/'gframe';frame.mkdir()
        shutil.copyfile(original,frame/'game.cpp')
        script=Path(__file__).resolve().parents[1]/'tools/patch_windbot_deck_aliases.py'
        subprocess.run([sys.executable,str(script),str(root)],check=True)
        before=original.read_text(encoding='utf-8')
        after=(frame/'game.cpp').read_text(encoding='utf-8')
        assert after==before.replace('#include "game.h"','#include "game.h"\n#include "gto_windbot_deck_file.h"').replace(
             'bot.deckfile = epro::format(L"AI_{}", bot.deck);','bot.deckfile = gto_windbot::ResolveStockDeckFile(bot.deck);')
        literal=lambda x:'L'+json.dumps(x,ensure_ascii=False)
        tests=['#include "gto_windbot_deck_file.h"','#include <cassert>','#include <iostream>','int main(){','using ygo::gto_windbot::ResolveStockDeckFile;']
        for name,stem in sorted(refs.items()):tests.append(f'assert(ResolveStockDeckFile({literal(name)})=={literal(stem)});')
        for name in ('CustomDeck','Another Custom'):
            tests.append(f'assert(ResolveStockDeckFile({literal(name)})=={literal("AI_"+name)});')
        tests.append('std::cout<<"PASS 66 pinned executor filename mappings + 2 custom fallbacks\\n";}')
        (root/'test.cpp').write_text('\n'.join(tests)+'\n',encoding='utf8')
        subprocess.run(['g++','-std=c++17','-Wall','-Wextra','-Werror','-I',str(frame),str(root/'test.cpp'),'-o',str(root/'test')],check=True)
        subprocess.run([str(root/'test')],check=True)
        repeated=subprocess.run([sys.executable,str(script),str(root)],capture_output=True)
        assert repeated.returncode!=0, 'second application must fail'
    if a.private_base:
        with zipfile.ZipFile(a.private_base) as z:
            assert z.testzip() is None
            pre='assets/defaults/WindBot/'
            names=set(z.namelist())
            configs=json.loads(z.read(pre+'bots.json'))
            counts=collections.Counter()
            for bot in configs:
                k=bot['deck']
                assert k in refs
                if k=='Lucky':
                    counts['generic']+=1
                    continue
                if pre+'Decks/AI_'+k+'.ydk' in names:counts['baseline_stock_file_exists']+=1
                assert pre+'Decks/'+refs[k]+'.ydk' in names
                counts['fixed_stock_file_exists']+=1
            print('Private aggregate only:',dict(counts))
            assert counts['fixed_stock_file_exists']==len(configs)-counts['generic']
    print('Source mapping regression only; no actual native UI, AI duel or APK test.')
if __name__=='__main__':main()
