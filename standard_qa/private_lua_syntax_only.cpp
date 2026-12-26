// SPDX-License-Identifier: AGPL-3.0-or-later
#include "lua.h"
#include "lauxlib.h"
#include <filesystem>
#include <iostream>
#include <vector>
#include <algorithm>
int main(int argc,char**argv) {
 if(argc!=2) return 2;
 auto L=luaL_newstate(); if(!L)return 2;
 namespace fs=std::filesystem;
 std::vector<fs::path> scripts;
 for(auto& e:fs::recursive_directory_iterator(argv[1])) if(e.is_regular_file()&&e.path().extension()==".lua") scripts.push_back(e.path());
 std::sort(scripts.begin(),scripts.end());
 size_t passed=0,failed=0;
 for(auto& p:scripts) {
  // Text-only syntax load; never execute a chunk and never open Lua libraries.
  if(luaL_loadfilex(L,p.c_str(),"t")==LUA_OK) ++passed;
  else {++failed; std::cerr<<p.filename().string()<<" status "<<lua_type(L,-1)<<"\n";}
  lua_settop(L,0);
 }
 lua_close(L);
 std::cout<<"syntax_only files="<<scripts.size()<<" passed="<<passed<<" failed="<<failed<<"\n";
 return failed||scripts.empty()?1:0;
}
