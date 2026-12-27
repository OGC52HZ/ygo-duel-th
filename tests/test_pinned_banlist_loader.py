#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-or-later
"""Host-only witness for the exact pinned ordinary LFList loader and real list metadata.

No network, gameplay, malformed-input probing, or private data publication.
"""
import argparse,json,subprocess,tempfile
from pathlib import Path
PRE=r'''#include <cstdint>
#include <string>
#include <string_view>
#include <fstream>
#include <iostream>
#include <vector>
#include <unordered_map>
#include <cassert>
using namespace std::string_view_literals;
namespace epro { using path_string=std::string; }
using FileStream=std::ifstream;
struct BufferIO {
 static std::wstring DecodeUTF8(std::string_view s) {
   std::wstring r; for(unsigned char c:s){assert(c<128);r.push_back(wchar_t(c));}return r;
 }
};
struct LFList {
 std::wstring listName;uint32_t hash=0;bool whitelist=false;std::unordered_map<uint32_t,int32_t> content;
};
struct DeckManager {
 std::vector<LFList> _lfList;
 bool LoadLFListSingle(const epro::path_string& path);
};
'''
POST=r'''int main(int argc,char** argv){
 for(int i=1;i<argc;++i){
  DeckManager d; assert(d.LoadLFListSingle(argv[i]));assert(d._lfList.size()==1);
  auto& l=d._lfList[0]; std::string label(l.listName.begin(),l.listName.end());
  std::cout<<label<<"\t"<<l.hash<<"\t"<<l.content.size()<<"\t"<<l.whitelist<<"\n";
 }
}
'''
def main():
    p=argparse.ArgumentParser()
    p.add_argument('--client-source',type=Path,required=True)
    p.add_argument('--lists',type=Path,required=True)
    p.add_argument('--report',type=Path,required=True)
    a=p.parse_args()
    assert subprocess.check_output(['git','hash-object',str(a.client_source)],text=True).strip()=='09245d1cac17035902ad6ba3a4559360db203640'
    s=a.client_source.read_text(encoding='utf-8')
    start=s.index('bool DeckManager::LoadLFListSingle(');end=s.index('bool DeckManager::LoadLFListFolder(',start)
    actual=s[start:end];assert actual.count('lflist.hash = 0x7dfcee6a;')==1
    meta=json.loads(a.report.read_text())['files']
    assert len(meta)==8
    with tempfile.TemporaryDirectory() as t:
        d=Path(t);cpp=d/'test.cpp';exe=d/'test'
        cpp.write_text(PRE+actual+POST)
        subprocess.run(['g++','-std=c++17','-O2','-Wall','-Wextra','-Werror',str(cpp),'-o',str(exe)],check=True)
        out=subprocess.check_output([str(exe),*[str(a.lists/x['file']) for x in meta]],text=True).splitlines()
    expect=['%s\t%d\t%d\t%d'%(x['label'],x['source_hash_uint32'],x['distinct_ids'],x['whitelist']) for x in meta]
    assert out==expect,(out,expect)
    print('PASS exact pinned loader function on eight local list inputs; distinct counts, hash and whitelist agree with independent metadata')
    print('Host-only source witness; no game or Android runtime test and no rights clearance.')
if __name__=='__main__':main()
